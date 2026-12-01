"""Pure calculations for completed London service weeks."""

from bisect import bisect_left
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta, timezone
from itertools import combinations
from zoneinfo import ZoneInfo

UTC = timezone.utc
LONDON = ZoneInfo("Europe/London")
HOURS = (*range(5, 24), 0)
LINES = (
    ("metropolitan", "Metropolitan", "#9B0056"),
    ("bakerloo", "Bakerloo", "#B36305"),
    ("circle", "Circle", "#FFD300"),
    ("hammersmith-city", "Hammersmith & City", "#F3A9BB"),
)
TRACKED = frozenset({
    "Minor Delays", "Severe Delays", "Part Suspended",
    "Planned Closure", "Suspended", "Part Closure",
})
STATE_FIELDS = ("PartitionKey", "RowKey", "timestamp", "previous_status")
DELAY_FIELDS = (
    "PartitionKey", "RowKey", "timestamp", "start_time", "end_time",
    "severity", "reason", "ended_by", "start_estimated", "end_estimated", "source",
)


def parse_utc(value):
    parsed = datetime.fromisoformat(value) if isinstance(value, str) else value
    if not isinstance(parsed, datetime):
        raise ValueError("A source timestamp is missing or invalid")
    return parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed.astimezone(UTC)


def iso_utc(value):
    return parse_utc(value).isoformat().replace("+00:00", "Z")


def completed_week(now):
    """Return Monday's service date and Saturday's exclusive UTC cutoff."""
    local = parse_utc(now).astimezone(LONDON)
    monday = local.date() - timedelta(days=local.weekday())
    cutoff = datetime.combine(monday + timedelta(days=5), time(1), LONDON)
    if local < cutoff:
        monday -= timedelta(days=7)
        cutoff = datetime.combine(monday + timedelta(days=5), time(1), LONDON)
    return monday, cutoff.astimezone(UTC)


def service_date(timestamp):
    local = parse_utc(timestamp).astimezone(LONDON)
    day = local.date() - timedelta(days=1) if local.hour < 1 else local.date()
    if day.weekday() > 4 or 1 <= local.hour < 5:
        return None
    return day


def week_date(day):
    return day - timedelta(days=day.weekday())


def service_bounds(day):
    return (
        datetime.combine(day, time(5), LONDON).astimezone(UTC),
        datetime.combine(day + timedelta(days=1), time(1), LONDON).astimezone(UTC),
    )


def _weekdays(start, end):
    day = start
    while day <= end:
        if day.weekday() < 5:
            yield day
        day += timedelta(days=1)


def _category(status):
    if status == "Good Service":
        return "good"
    if status == "Service Closed":
        return "closed"
    return "disrupted" if status in TRACKED else "other"


def _daily_row(day, line):
    return {
        "date": day.isoformat(), "week": week_date(day).isoformat(), "line": line,
        "expected": 600, "observed": 0, "good": 0, "disrupted": 0,
        "closed": 0, "other": 0, "statuses": {},
        "hours": [[hour, 30, 0, 0, 0, 0, 0] for hour in HOURS],
        "knownUnknownMinutes": 0,
    }


def _open_end(start, status, observations):
    """An unclosed row is bounded by evidence, not assumed to persist forever."""
    timestamps, records = observations
    position = bisect_left(timestamps, start.timestamp())
    last = start
    found = False
    for timestamp, observed_status in records[position:]:
        if (timestamp - last).total_seconds() > 600:
            break
        if observed_status != status:
            return timestamp, observed_status, False
        last, found = timestamp, True
    return (last + timedelta(minutes=2), "not observed", True) if found else (start, "not observed", True)


def _periods(delay_data, cutoff, first_dates, observations):
    fragments = []
    skipped_open = 0
    for line, rows in delay_data.items():
        if line not in first_dates:
            continue
        for row in rows:
            start = parse_utc(row.get("start_time") or row.get("timestamp"))
            if start >= cutoff:
                continue
            status = row.get("severity", "")
            unknown = status == "Unknown delay (not recorded)"
            if status not in TRACKED and not unknown:
                continue
            raw_end = parse_utc(row["end_time"]) if row.get("end_time") else None
            ended_by = row.get("ended_by", "")
            estimated_end = bool(row.get("end_estimated", False))
            if raw_end is None or raw_end >= cutoff:
                if unknown:
                    end, ended_by, estimated_end = cutoff, "not observed at cutoff", True
                else:
                    end, ended_by, estimated_end = _open_end(start, status, observations[line])
                    end = min(end, cutoff)
                if end <= start:
                    skipped_open += 1
                    continue
            else:
                end = raw_end
            if end < start:
                raise ValueError("A disruption period ends before its start")
            first_day = max(start.astimezone(LONDON).date() - timedelta(days=1), first_dates[line])
            last_day = min(end, cutoff).astimezone(LONDON).date()
            period_id = f"{line}/{row['PartitionKey']}/{row['RowKey']}"
            for day in _weekdays(first_day, last_day):
                window_start, window_end = service_bounds(day)
                clipped_start, clipped_end = max(start, window_start), min(end, window_end, cutoff)
                if clipped_end <= clipped_start:
                    continue
                clipped = clipped_end < end or (end == cutoff and (raw_end is None or raw_end >= cutoff))
                fragments.append({
                    "id": period_id, "fragmentId": f"{period_id}/{day.isoformat()}",
                    "line": line, "status": status, "start": iso_utc(clipped_start),
                    "end": iso_utc(clipped_end),
                    "durationMinutes": round((clipped_end - clipped_start).total_seconds() / 60, 3),
                    "date": day.isoformat(), "week": week_date(day).isoformat(),
                    "reason": row.get("reason", "") or "",
                    "endedBy": "continues beyond service day" if clipped_end < end else ended_by,
                    "startEstimated": bool(row.get("start_estimated", False)),
                    "endEstimated": estimated_end, "clippedStart": clipped_start > start,
                    "clippedEnd": clipped, "unknown": unknown,
                    "source": row.get("source", "monitor"),
                })
    return sorted(fragments, key=lambda p: (p["start"], p["line"], p["id"])), skipped_open


def _union_minutes(intervals):
    end = None
    seconds = 0
    for start, stop in sorted(intervals):
        seconds += max(0, (stop - max(start, end or start)).total_seconds())
        end = max(stop, end or stop)
    return round(seconds / 60, 3)


def build_snapshot(state_data, delay_data, now):
    """Build a portable snapshot without writing storage or assuming missing status."""
    monday, cutoff = completed_week(now)
    friday = monday + timedelta(days=4)
    line_ids = {line for line, _, _ in LINES}
    slots = {line: {} for line in line_ids}
    duplicate_count = 0
    for row in state_data:
        line = row.get("PartitionKey")
        if line not in line_ids:
            continue
        timestamp = parse_utc(row["timestamp"])
        day = service_date(timestamp)
        if timestamp >= cutoff or day is None:
            continue
        status = row.get("previous_status")
        if not isinstance(status, str) or not status:
            raise ValueError("A source observation has no status")
        key = int(timestamp.timestamp()) // 120
        old = slots[line].get(key)
        if old is not None:
            duplicate_count += 1
        if old is None or (timestamp, status) > old:
            slots[line][key] = (timestamp, status)
    populated = {line: min(service_date(ts) for ts, _ in values.values())
                 for line, values in slots.items() if values}
    if not populated:
        raise ValueError("No observations exist before the completed-week cutoff")
    first = min(populated.values())
    first_dates = {line: populated.get(line, first) for line in line_ids}
    daily = {(line, day): _daily_row(day, line) for line in line_ids
             for day in _weekdays(first_dates[line], friday)}
    for line, values in slots.items():
        for timestamp, status in values.values():
            day = service_date(timestamp)
            row = daily[line, day]
            row["observed"] += 1
            category = _category(status)
            row[category] += 1
            row["statuses"][status] = row["statuses"].get(status, 0) + 1
            hour_index = HOURS.index(timestamp.astimezone(LONDON).hour)
            hourly = row["hours"][hour_index]
            hourly[2] += 1
            hourly[{"good": 3, "disrupted": 4, "closed": 5, "other": 6}[category]] += 1
    observations = {}
    for line, values in slots.items():
        records = sorted(values.values())
        observations[line] = ([ts.timestamp() for ts, _ in records], records)
    periods, skipped_open = _periods(delay_data, cutoff, first_dates, observations)
    unknown_intervals = defaultdict(list)
    for period in periods:
        if period["unknown"]:
            unknown_intervals[period["line"], date.fromisoformat(period["date"])].append(
                (parse_utc(period["start"]), parse_utc(period["end"])))
    for key, intervals in unknown_intervals.items():
        daily[key]["knownUnknownMinutes"] = _union_minutes(intervals)

    pairs = []
    for a, b in combinations(sorted(line_ids), 2):
        by_day = defaultdict(Counter)
        for slot in slots[a].keys() & slots[b].keys():
            timestamp, status_a = slots[a][slot]
            _, status_b = slots[b][slot]
            if "Service Closed" in (status_a, status_b):
                continue
            counts = by_day[service_date(timestamp)]
            counts["overlap"] += 1
            counts["aDisrupted"] += status_a in TRACKED
            counts["bDisrupted"] += status_b in TRACKED
            counts["both"] += status_a in TRACKED and status_b in TRACKED
        for day, counts in sorted(by_day.items()):
            pairs.append({"date": day.isoformat(), "week": week_date(day).isoformat(),
                          "a": a, "b": b, **{key: counts[key] for key in
                          ("overlap", "aDisrupted", "bDisrupted", "both")}})

    quality = [
        {"code": "sampling", "title": "Line status, not train punctuality",
         "detail": "Two-minute observations estimate line-wide conditions. Percentages describe observed non-closed status checks, not passenger journeys."},
        {"code": "coverage", "title": "Missing is not Good Service",
         "detail": "Coverage compares observed slots with the weekday 05:00-01:00 London service window. Gaps and pre-collection dates are not filled with good service."},
        {"code": "periods", "title": "Periods are not unique incidents",
         "detail": "A change in severity creates another period. Reasons are TfL's stated reports; keyword groups are not verified root causes."},
        {"code": "estimates", "title": "Historical repairs and unknown H&C periods",
         "detail": "Backfilled or estimated event boundaries are labelled. Known unknown Hammersmith & City disruption is kept separate from observed status percentages."},
    ]
    if duplicate_count:
        quality.append({"code": "deduplicated", "title": "Duplicate observation slots",
                        "detail": f"{duplicate_count} extra observations were deduplicated; the latest timestamp in each two-minute slot wins."})
    if skipped_open:
        quality.append({"code": "unbounded", "title": "Unclosed periods without evidence",
                        "detail": f"{skipped_open} unclosed periods had no matching observation evidence and were omitted, not extended indefinitely."})
    result = {
        "schemaVersion": 1, "generatedAt": iso_utc(now), "cutoffExclusive": iso_utc(cutoff),
        "dataThroughFriday": friday.isoformat(), "defaultWeek": monday.isoformat(),
        "range": {"from": first.isoformat(), "to": friday.isoformat()},
        "weeks": [day.isoformat() for day in _weekdays(week_date(first), friday) if day.weekday() == 0],
        "lines": [{"id": line, "label": label, "color": color,
                   "firstServiceDate": populated[line].isoformat() if line in populated else None}
                  for line, label, color in LINES],
        "daily": sorted(daily.values(), key=lambda row: (row["date"], row["line"])),
        "periods": periods, "pairs": pairs, "quality": quality,
    }
    validate_snapshot(result)
    return result


def validate_snapshot(snapshot):
    cutoff = parse_utc(snapshot["cutoffExclusive"])
    if len({(row["line"], row["date"]) for row in snapshot["daily"]}) != len(snapshot["daily"]):
        raise ValueError("Duplicate daily aggregates")
    for row in snapshot["daily"]:
        if not 0 <= row["observed"] <= row["expected"]:
            raise ValueError("Observed slots exceed the collection window")
        if sum(row[key] for key in ("good", "disrupted", "closed", "other")) != row["observed"]:
            raise ValueError("Status counts do not reconcile")
        if sum(hour[2] for hour in row["hours"]) != row["observed"]:
            raise ValueError("Hourly counts do not reconcile")
        if sum(row["statuses"].values()) != row["observed"]:
            raise ValueError("Status breakdown does not reconcile")
    for period in snapshot["periods"]:
        start, end = parse_utc(period["start"]), parse_utc(period["end"])
        if not start < end <= cutoff or service_date(start) is None:
            raise ValueError("A period is outside the completed service window")
    for pair in snapshot["pairs"]:
        if not 0 <= pair["both"] <= min(pair["aDisrupted"], pair["bDisrupted"]) <= pair["overlap"]:
            raise ValueError("Pairwise overlap counts do not reconcile")
