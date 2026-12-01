"""Cleaning rules for the reliability analysis (plan rules 0-3, 7 and 8).

Everything is built from the raw export. The output is a complete grid of two-minute
slots for each line and weekday service day (05:00 to 01:00 London), with every slot
labelled observed, filled or missing, plus a ledger of every row dropped on the way.

Gap rule: a run of missing slots is filled only when it is short (the polls either side
are at most 10 minutes apart on the slot grid, i.e. at most 4 missing slots), both
polls are on the same service day, and both report the same status. Anything else
stays missing.
"""

from collections import Counter
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from .load import LINES

LONDON = ZoneInfo("Europe/London")
SLOT_SECONDS = 120
SLOTS_PER_DAY = 600
MAX_GAP_MINUTES = 10
MAX_FILL_SLOTS = MAX_GAP_MINUTES * 60 // SLOT_SECONDS - 1  # 4 missing slots -> polls 10 minutes apart
# A gap is "all lines" if the other lines saw at most 10% of those slots, "this line only" if
# they saw at least 90% (allowing for their own odd missed poll).
SCOPE_ALL_MISSING, SCOPE_THIS_LINE = 0.1, 0.9
# Before commit a9bd6e2 (29 Nov 2026) the monitor skipped runs when the server's UTC clock said
# Saturday. In GMT that is the Friday-night 00:00-01:00 London hour, so it was never collected.
OLD_SATURDAY_RULE_UNTIL = date(2026, 11, 29)
SATURDAY_UTC_CAUSE = "not scheduled: old monitor skipped Saturday (UTC)"
POLL_KEY = r"status_\d+"

TAXONOMY = {
    "Good Service": "good",
    "Minor Delays": "minor_delays",
    "Severe Delays": "severe_delays",
    "Part Suspended": "part_suspended",
    "Suspended": "suspended",
    "Part Closure": "part_closure",
    "Planned Closure": "planned_closure",
    "Special Service": "special_or_reduced",
    "Reduced Service": "special_or_reduced",
    "Service Closed": "service_closed",
}
DISRUPTED = frozenset({"minor_delays", "severe_delays", "part_suspended", "suspended",
                       "part_closure", "planned_closure"})

# England and Wales bank holidays falling on weekdays in the collection period.
BANK_HOLIDAYS = frozenset(date.fromisoformat(d) for d in (
    "2026-01-01", "2026-04-03", "2026-04-06", "2026-05-04", "2026-05-25", "2026-08-31",
    "2026-12-25", "2026-12-28"))

LEDGER_STEPS = (
    "other partition", "not a poll row", "missing status", "before first complete day",
    "after last complete day", "overnight 01:00-05:00", "weekend", "duplicate in two-minute slot",
)


def taxonomy(status):
    if not isinstance(status, str) or not status:
        return "missing"
    return TAXONOMY.get(status, "unknown")


def time_band(minute_of_day):
    """TfL peak: 06:30-09:30 and 16:00-19:00 London; everything else in the window is off-peak."""
    minute = np.asarray(minute_of_day)
    return np.where((minute >= 390) & (minute < 570), "am_peak",
                    np.where((minute >= 960) & (minute < 1140), "pm_peak", "off_peak"))


def service_start(day):
    return datetime.combine(day, time(5), LONDON)


def service_end(day):
    return datetime.combine(day + timedelta(days=1), time(1), LONDON)


def weekdays(first, last):
    day = first
    while day <= last:
        if day.weekday() < 5:
            yield day
        day += timedelta(days=1)


def place(ts, slot_rule="nearest"):
    """(slot number, London hour, service date) for a UTC timestamp series."""
    micros = ts.dt.tz_localize(None).astype("datetime64[us]").astype("int64")
    width = SLOT_SECONDS * 1_000_000
    if slot_rule == "nearest":
        slot = (micros + width // 2) // width
    elif slot_rule == "floor":
        slot = micros // width
    else:
        raise ValueError(f"Unknown slot rule {slot_rule}")
    nominal = pd.to_datetime(slot * SLOT_SECONDS, unit="s", utc=True)
    wall = nominal.dt.tz_convert(LONDON).dt.tz_localize(None)
    return slot, wall.dt.hour, (wall - pd.Timedelta(hours=1)).dt.normalize().dt.date


def load_polls(state_rows, slot_rule="nearest"):
    """Raw TFLState rows as a frame with UTC time, slot number and London service date.

    Polls fire on even minutes but about 5% arrive up to 0.1 s early. "nearest" files each
    poll in the two-minute slot it was meant for; "floor" (the dashboard rule) files an
    early poll in the previous slot, creating a false duplicate and a false gap. Hour and
    service date come from the slot's nominal time so a poll and its slot always agree.
    """
    frame = pd.DataFrame(list(state_rows), columns=[
        "PartitionKey", "RowKey", "timestamp", "previous_status", "reason", "severity"])
    frame.columns = ["line", "row_key", "timestamp", "status", "reason", "severity"]
    frame["row_key"] = frame["row_key"].astype(str)
    frame["is_poll"] = frame["row_key"].str.fullmatch(POLL_KEY)
    frame["ts"] = pd.to_datetime(frame["timestamp"], utc=True, format="ISO8601")
    frame["slot"], frame["hour"], frame["service_date"] = place(frame["ts"], slot_rule)
    frame["reason"] = frame["reason"].fillna("").astype(str).str.strip()
    return frame


def first_complete_day(first_poll):
    """The first weekday whose 05:00 start comes after collection began."""
    day = first_poll.astimezone(LONDON).date() - timedelta(days=1)
    while day.weekday() > 4 or service_start(day) < first_poll:
        day += timedelta(days=1)
    return day


def last_complete_day(latest_poll):
    """The last weekday whose final slot (00:58-01:00) had started before the latest poll."""
    day = latest_poll.astimezone(LONDON).date()
    while day.weekday() > 4 or service_end(day) - timedelta(seconds=SLOT_SECONDS) > latest_poll:
        day -= timedelta(days=1)
    return day


def analysis_window(polls, until=None):
    real = polls[polls["is_poll"] & polls["line"].isin(LINES)]
    latest = real["ts"].max().to_pydatetime()
    last = last_complete_day(latest)
    if until is not None:
        if until > last:
            raise ValueError(f"--until {until} is after the last complete service day in the export ({last})")
        last = until
    first = {line: first_complete_day(real.loc[real["line"] == line, "ts"].min().to_pydatetime())
             for line in LINES}
    return {"first": first, "last": last, "latestPoll": latest,
            "sharedFirst": max(first.values()), "autoLast": last_complete_day(latest)}


def select_polls(polls, window):
    """Apply rule 0 (window) and rule 1 (dedup). Returns (observed slots, ledger)."""
    remaining = polls
    ledger = {line: Counter(rawRows=int((polls["line"] == line).sum())) for line in LINES}
    first = remaining["line"].map(window["first"]).fillna(date.min)
    conditions = (
        ("other partition", ~remaining["line"].isin(LINES)),
        ("not a poll row", ~remaining["is_poll"].astype(bool)),
        ("missing status", remaining["status"].isna() | (remaining["status"] == "")),
        ("before first complete day", remaining["service_date"] < first),
        ("after last complete day", remaining["service_date"] > window["last"]),
        ("overnight 01:00-05:00", remaining["hour"].between(1, 4)),
        ("weekend", pd.to_datetime(remaining["service_date"]).dt.day_of_week >= 5),
    )
    dropped = pd.Series(False, index=remaining.index)
    for step, mask in conditions:
        hit = mask.fillna(False) & ~dropped
        for line, n in remaining.loc[hit, "line"].value_counts().items():
            if line in ledger:
                ledger[line][step] += int(n)
        dropped |= hit
    kept = remaining[~dropped].sort_values(["line", "slot", "ts", "status"])
    deduped = kept.drop_duplicates(["line", "slot"], keep="last")
    for line, n in kept["line"].value_counts().sub(deduped["line"].value_counts(), fill_value=0).items():
        ledger[line]["duplicate in two-minute slot"] += int(n)
    for line in LINES:
        ledger[line]["observedSlots"] = int((deduped["line"] == line).sum())
        ledger[line]["accountedFor"] = (sum(ledger[line][s] for s in LEDGER_STEPS)
                                        + ledger[line]["observedSlots"] == ledger[line]["rawRows"])
    columns = ["line", "service_date", "slot", "ts", "status", "reason", "severity"]
    return deduped[columns].reset_index(drop=True), {line: dict(c) for line, c in ledger.items()}


def build_grid(observed, window):
    """Every expected slot for each line's analysis days, joined to its observation."""
    parts = []
    for line in LINES:
        for day in weekdays(window["first"][line], window["last"]):
            start, end = service_start(day), service_end(day)
            if (end - start).total_seconds() != SLOTS_PER_DAY * SLOT_SECONDS:
                raise ValueError(f"{day}: service window is not 20 hours")
            first_slot = int(start.timestamp()) // SLOT_SECONDS
            parts.append(pd.DataFrame({"line": line, "service_date": day,
                                       "slot": np.arange(first_slot, first_slot + SLOTS_PER_DAY),
                                       "slot_index": np.arange(SLOTS_PER_DAY)}))
    grid = pd.concat(parts, ignore_index=True)
    merged = grid.merge(observed.drop(columns="service_date"), on=["line", "slot"], how="outer", indicator=True)
    if (merged["_merge"] == "right_only").any():
        raise ValueError("Observed polls fall outside the expected slot grid")
    merged = merged.drop(columns="_merge").sort_values(["line", "slot"]).reset_index(drop=True)
    merged["slot_start"] = pd.to_datetime(merged["slot"] * SLOT_SECONDS, unit="s", utc=True)
    wall = merged["slot_start"].dt.tz_convert(LONDON)
    merged["local_time"] = wall.dt.strftime("%H:%M")
    merged["hour"] = wall.dt.hour
    merged["time_band"] = time_band(wall.dt.hour * 60 + wall.dt.minute)
    merged["observed"] = merged["status"].notna()
    return merged


def _cross_line(grid):
    """For each slot: how many other lines are being analysed that day, and how many observed it."""
    pivot = grid.pivot(index="slot", columns="line", values="observed")
    active = pivot.notna().sum(axis=1)
    seen = pivot.fillna(False).astype(bool).sum(axis=1)
    own = grid["observed"].astype(int).to_numpy()
    others_active = grid["slot"].map(active).to_numpy() - 1
    others_seen = grid["slot"].map(seen).to_numpy() - own
    return others_active, others_seen


def find_gaps(grid):
    """One row per run of missing slots, with its endpoints and decision.

    `grid` must be sorted by line and slot (as build_grid returns it) with a 0..n-1 index.
    first_row/last_row/left_row/right_row are row positions in the grid (-1 = no poll).
    """
    others_active, others_seen = _cross_line(grid)
    missing = ~grid["observed"].to_numpy()
    slot_index = grid["slot_index"].to_numpy()
    starts = missing & (np.concatenate(([True], ~missing[:-1])) | (slot_index == 0))
    run = np.where(missing, np.cumsum(starts), 0)
    rows = np.flatnonzero(missing)
    if not len(rows):
        return pd.DataFrame()
    runs = pd.DataFrame({"run": run[rows], "row": rows, "active": others_active[rows],
                         "seen": others_seen[rows], "band": grid["time_band"].to_numpy()[rows]})
    agg = runs.groupby("run").agg(first_row=("row", "min"), last_row=("row", "max"),
                                  active=("active", "sum"), seen=("seen", "sum"))
    bands = runs.drop_duplicates(["run", "band"]).sort_values("band").groupby("run")["band"].agg(",".join)
    first, last = agg["first_row"].to_numpy(), agg["last_row"].to_numpy()
    left = np.where(slot_index[first] > 0, first - 1, -1)
    right = np.where(slot_index[last] < SLOTS_PER_DAY - 1, last + 1, -1)
    length = last - first + 1

    def at(column, positions):
        values = grid[column].to_numpy()[np.maximum(positions, 0)]
        return pd.Series(values, dtype=object).where(positions >= 0, None).to_numpy()

    left_status, right_status = at("status", left), at("status", right)
    left_ts, right_ts = at("ts", left), at("ts", right)
    # Share of the other analysed lines' slots that were observed during this gap.
    active, seen = agg["active"].to_numpy(), agg["seen"].to_numpy()
    others = np.divide(seen, active, out=np.zeros(len(agg)), where=active > 0)
    scope = np.select([active == 0, others <= SCOPE_ALL_MISSING, others >= SCOPE_THIS_LINE],
                      ["only line analysed", "all lines missing", "this line only"], "some lines missing")
    decision = np.select(
        [(left < 0) & (right < 0), (left < 0) | (right < 0), length > MAX_FILL_SLOTS, left_status == right_status],
        ["missing_whole_day", "missing_day_edge", "missing_long", "filled"], "missing_short_disagree")
    both = (left >= 0) & (right >= 0)
    elapsed = np.full(len(agg), np.nan)
    if both.any():
        elapsed[both] = [(b - a).total_seconds() / 60 for a, b in zip(left_ts[both], right_ts[both])]
    line, day = grid["line"].to_numpy()[first], grid["service_date"].to_numpy()[first]
    local = grid["local_time"].to_numpy()
    last_utc = grid["slot_start"].iloc[last]
    known = np.where((right < 0) & (slot_index[first] >= SLOTS_PER_DAY - 31)
                     & (last_utc.dt.day_of_week.to_numpy() == 5)
                     & (pd.Series(day).to_numpy() < OLD_SATURDAY_RULE_UNTIL), SATURDAY_UTC_CAUSE, "")
    return pd.DataFrame({
        "gap_id": [f"{l}/{d.isoformat()}/{i:03d}" for l, d, i in zip(line, day, slot_index[first])],
        "line": line, "service_date": day, "first_slot_index": slot_index[first],
        "missing_slots": length, "missing_minutes": length * 2,
        "from_local": local[first], "to_local": local[last], "decision": decision, "scope": scope,
        "known_cause": known,
        "left_status": left_status, "right_status": right_status,
        "left_reason": at("reason", left), "right_reason": at("reason", right),
        "left_ts": left_ts, "right_ts": right_ts, "poll_to_poll_minutes": elapsed,
        "time_bands": bands.reindex(agg.index).to_numpy(),
        "first_row": first, "last_row": last, "left_row": left, "right_row": right,
    })


def _expand(gaps, mask=None):
    """Row positions covered by the selected gaps, with each row's gap and offset in the gap."""
    chosen = gaps if mask is None else gaps[mask]
    lengths = chosen["missing_slots"].to_numpy()
    gap_pos = np.repeat(np.arange(len(chosen)), lengths)
    offset = np.arange(lengths.sum()) - np.repeat(np.cumsum(lengths) - lengths, lengths)
    return chosen.iloc[gap_pos].reset_index(drop=True), chosen["first_row"].to_numpy()[gap_pos] + offset, offset


def apply_gaps(grid, gaps):
    """Label each slot and fill the agreed short gaps (rule 2). Raw observations are untouched."""
    slots = grid.copy()
    imputation = np.where(slots["observed"], "observed", "").astype(object)
    reason_imputation = imputation.copy()
    gap_id = np.full(len(slots), None, dtype=object)
    status = slots["status"].to_numpy(dtype=object).copy()
    reason = slots["reason"].to_numpy(dtype=object).copy()
    severity = slots["severity"].to_numpy(dtype=object).copy()
    if len(gaps):
        info, rows, _ = _expand(gaps)
        imputation[rows] = info["decision"].to_numpy()
        gap_id[rows] = info["gap_id"].to_numpy()
        info, rows, _ = _expand(gaps, gaps["decision"] == "filled")
        left = info["left_row"].to_numpy()
        same = (info["left_reason"] == info["right_reason"]).to_numpy()
        status[rows] = status[left]
        severity[rows] = severity[left]
        reason[rows] = np.where(same, reason[left], None)
        reason_imputation[rows] = np.where(same, "carried", "reason_changed")
    slots["status"], slots["reason"], slots["severity"] = status, reason, severity
    slots["imputation_status"], slots["reason_imputation"], slots["gap_id"] = imputation, reason_imputation, gap_id
    slots["category"] = slots["status"].map(taxonomy)
    slots["disrupted"] = slots["category"].isin(DISRUPTED)
    return slots


def apply_policy(slots, gaps, policy):
    """Status series under a gap-fill assumption, for sensitivity analysis.

    primary: the cleaned result. locf / nocb: also fill short gaps whose endpoints
    disagree with the status before / after. midpoint: first half before, second half after.
    """
    status = slots["status"].to_numpy(dtype=object).copy()
    if policy not in {"primary", "locf", "nocb", "midpoint"}:
        raise ValueError(f"Unknown policy {policy}")
    if policy != "primary" and len(gaps):
        info, rows, offset = _expand(gaps, gaps["decision"] == "missing_short_disagree")
        before, after = info["left_status"].to_numpy(), info["right_status"].to_numpy()
        if policy == "locf":
            status[rows] = before
        elif policy == "nocb":
            status[rows] = after
        else:
            status[rows] = np.where(offset < info["missing_slots"].to_numpy() // 2, before, after)
    return pd.Series(status, index=slots.index)


def day_table(slots):
    days = slots.groupby(["line", "service_date"]).agg(
        observed=("observed", "sum"),
        filled=("imputation_status", lambda s: int((s == "filled").sum())),
        disrupted=("disrupted", "sum"),
        service_closed=("category", lambda s: int((s == "service_closed").sum())),
    ).reset_index()
    days["missing"] = SLOTS_PER_DAY - days["observed"] - days["filled"]
    days["observed_share"] = days["observed"] / SLOTS_PER_DAY
    days["low_coverage"] = days["observed_share"] < 0.5
    days["bank_holiday"] = days["service_date"].isin(BANK_HOLIDAYS)
    days["weekday"] = pd.to_datetime(days["service_date"]).dt.day_name()
    return days


def clean(state_rows, until=None, slot_rule="nearest"):
    """Run rules 0-3 and return everything the later stages and CP3 need."""
    polls = load_polls(state_rows, slot_rule)
    window = analysis_window(polls, until)
    observed, ledger = select_polls(polls, window)
    grid = build_grid(observed, window)
    gaps = find_gaps(grid)
    slots = apply_gaps(grid, gaps)
    return {"window": window, "ledger": ledger, "slots": slots, "gaps": gaps, "days": day_table(slots)}
