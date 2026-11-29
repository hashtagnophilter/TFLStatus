"""One-off backfill of the per-line delay tables from TFLState history.

The live monitor only ever recorded the end of single-poll delays, never
tracked Suspended/Part Closure, and lost Hammersmith & City data while the
delay table name was invalid. TFLState holds every 2-minute poll, so delay
periods can be rebuilt from it with the same rule the live monitor now uses:
a delay starts at the first poll showing a delay status and ends at the first
poll showing a different status, or at last poll + 2 min when polling paused.

Usage (dry run by default; writes a CSV preview to backfill_backups/<ts>/):
    STORAGE_CONNECTION_STRING=... python backfill_delays.py
    STORAGE_CONNECTION_STRING=... python backfill_delays.py --apply

--apply first saves a JSON backup of every delay table, then merges/upserts.
Re-running is safe: rows already backfilled produce no further actions.
TFLState itself is never modified.
"""

import argparse
import csv
import json
import os
import sys
from bisect import bisect_left
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from azure.core.exceptions import ResourceNotFoundError
from azure.data.tables import TableServiceClient, UpdateMode

from function_app import DELAY_STATUSES, MAX_POLL_GAP, NOT_OBSERVED, POLL_INTERVAL, delay_tables

HC_LINE = "hammersmith-city"
HC_GAP_SEVERITY = "Unknown delay (not recorded)"
# The invalid 'H&CDelays' table name was fixed in the deployment of 11 Nov 2026.
HC_BUG_FIXED = datetime(2026, 11, 11, 2, 0)
HC_GAP_MAX = timedelta(hours=20)
REFERENCE_LINES = ("metropolitan", "circle")
BACKUP_DIR = Path(__file__).resolve().parent / "backfill_backups"


def build_segments(polls, run_time):
    """Group (timestamp, status, reason) polls, sorted by time, into runs of one status.

    A run ends at the first poll with a different status (ended_by = that status)
    or, when the next poll is more than MAX_POLL_GAP later, at last poll + POLL_INTERVAL
    (ended_by = NOT_OBSERVED, estimated). The final run is left open (end None)
    unless it is already older than MAX_POLL_GAP at run_time.
    """
    segments = []
    current = None
    for ts, status, reason in polls:
        if current is not None:
            gap = ts - current["last"]
            if gap <= MAX_POLL_GAP and status == current["status"]:
                current["last"] = ts
                continue
            if gap <= MAX_POLL_GAP:
                current.update(end=ts, ended_by=status, end_estimated=False)
            else:
                current.update(end=current["last"] + POLL_INTERVAL, ended_by=NOT_OBSERVED, end_estimated=True)
            segments.append(current)
        current = {"status": status, "start": ts, "last": ts, "reason": reason or ""}
    if current is not None:
        if run_time - current["last"] > MAX_POLL_GAP:
            current.update(end=current["last"] + POLL_INTERVAL, ended_by=NOT_OBSERVED, end_estimated=True)
        else:
            current.update(end=None, ended_by=None, end_estimated=None)
        segments.append(current)
    return segments


def find_hc_gaps(hc_times, reference_times):
    """H&C polling gaps (MAX_POLL_GAP < gap < HC_GAP_MAX, before the fix) while every reference line kept polling."""
    gaps = []
    for previous, following in zip(hc_times, hc_times[1:]):
        gap = following - previous
        if not (MAX_POLL_GAP < gap < HC_GAP_MAX) or previous >= HC_BUG_FIXED:
            continue
        if all(_polled_between(times, previous + POLL_INTERVAL, following - POLL_INTERVAL) for times in reference_times):
            gaps.append((previous, following))
    return gaps


def plan_line_actions(line_id, polls, delay_rows, run_time, hc_gaps=()):
    """Return (actions, stats) for one line. Pure: no storage access."""
    segments = build_segments(polls, run_time)
    rows_by_start = {}
    stats = Counter()
    for row in delay_rows:
        start = _parse(row.get("start_time"))
        if start is None:
            stats["rows_without_start_skipped"] += 1
        elif start in rows_by_start:
            stats["duplicate_start_rows_skipped"] += 1
        else:
            rows_by_start[start] = row
    status_after = {ts: status for ts, status, _ in polls}

    actions = []
    matched = set()
    for seg in segments:
        row = rows_by_start.get(seg["start"])
        if row is not None:
            matched.add(seg["start"])
        if seg["end"] is None:
            if row is not None or seg["status"] in DELAY_STATUSES:
                stats["still_open_skipped"] += 1
            continue
        duration = _minutes(seg["start"], seg["end"])
        if row is None:
            if seg["status"] in DELAY_STATUSES:
                actions.append(_insert_action(line_id, seg["start"], seg["end"], seg["status"], seg["reason"],
                                              seg["ended_by"], seg["end_estimated"], "backfill"))
            continue
        if not row.get("end_time"):
            actions.append(_merge_action("fill_end", row, {
                "end_time": seg["end"].isoformat(),
                "duration_minutes": duration,
                "ended_by": seg["ended_by"],
                "end_estimated": seg["end_estimated"],
                "source": "backfill",
            }))
            continue
        recorded_end = _parse(row["end_time"])
        fixed = {"duration_minutes": _minutes(seg["start"], recorded_end)}
        if not row.get("ended_by"):
            fixed["ended_by"] = seg["ended_by"] if recorded_end == seg["end"] else status_after.get(recorded_end, NOT_OBSERVED)
            fixed["end_estimated"] = bool(row.get("end_estimated", False))
        if any(row.get(k) != v for k, v in fixed.items()):
            actions.append(_merge_action("fix_rounding", row, fixed))

    for previous, following in hc_gaps:
        start = previous + POLL_INTERVAL
        if start in rows_by_start:
            continue
        action = _insert_action(line_id, start, following, HC_GAP_SEVERITY, "",
                                status_after.get(following, NOT_OBSERVED), False, "backfill-hc-gap")
        action["entity"]["start_estimated"] = True
        actions.append(action)

    stats["unmatched_existing_rows"] = len(set(rows_by_start) - matched - {p + POLL_INTERVAL for p, _ in hc_gaps})
    stats.update(a["action"] for a in actions)
    return actions, stats


def _insert_action(line_id, start, end, severity, reason, ended_by, end_estimated, source):
    entity = {
        "PartitionKey": start.strftime("%Y-%m-%d"),
        "RowKey": f"{line_id}_{_epoch(start)}",
        "timestamp": start.isoformat(),
        "start_time": start.isoformat(),
        "end_time": end.isoformat(),
        "duration_minutes": _minutes(start, end),
        "severity": severity,
        "description": severity,
        "reason": reason,
        "affected_stops": "[]",
        "ended_by": ended_by,
        "end_estimated": end_estimated,
        "source": source,
    }
    return {"action": "insert_hc_gap" if source == "backfill-hc-gap" else "insert_missed", "entity": entity}


def _merge_action(name, row, changes):
    return {"action": name, "entity": {"PartitionKey": row["PartitionKey"], "RowKey": row["RowKey"], **changes},
            "severity": row.get("severity"), "start_time": row.get("start_time")}


def _polled_between(times, start, end):
    i = bisect_left(times, start)
    return i < len(times) and times[i] <= end


def _minutes(start, end):
    return max(0, round((end - start).total_seconds() / 60))


def _parse(value):
    if not value:
        return None
    parsed = datetime.fromisoformat(value) if isinstance(value, str) else value
    return parsed.astimezone(timezone.utc).replace(tzinfo=None) if parsed.tzinfo else parsed


def _epoch(naive_utc):
    return int(naive_utc.replace(tzinfo=timezone.utc).timestamp())


def _load_polls(service, line_id):
    rows = service.get_table_client("TFLState").query_entities(
        query_filter=f"PartitionKey eq '{line_id}'", select=["timestamp", "previous_status", "reason"])
    polls = [(_parse(r["timestamp"]), r.get("previous_status"), r.get("reason") or "") for r in rows]
    polls.sort(key=lambda p: p[0])
    return polls


def _jsonable(row):
    return {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in dict(row).items()}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apply", action="store_true", help="write changes (default is a dry run)")
    parser.add_argument("--met-table", default=os.environ.get("TABLE_NAME", "MetLineDelays"),
                        help="Metropolitan delay table (default: TABLE_NAME or MetLineDelays)")
    args = parser.parse_args(argv)

    connection_string = os.environ.get("STORAGE_CONNECTION_STRING", "")
    if "AccountName=" not in connection_string:
        sys.exit("Set STORAGE_CONNECTION_STRING to the production storage account connection string.")

    service = TableServiceClient.from_connection_string(connection_string)
    tables = {**delay_tables(), "metropolitan": args.met_table}
    existing = {t.name for t in service.list_tables()}
    missing = [t for t in tables.values() if t not in existing]
    if missing:
        sys.exit(f"Delay table(s) not found: {', '.join(missing)}. Use --met-table / TABLE_NAME if needed.")

    run_time = datetime.now(timezone.utc).replace(tzinfo=None)
    out_dir = BACKUP_DIR / run_time.strftime("%Y%m%dT%H%M%SZ")
    out_dir.mkdir(parents=True, exist_ok=True)

    print("Reading TFLState and delay tables...", flush=True)
    polls = {line_id: _load_polls(service, line_id) for line_id in tables}
    rows = {line_id: list(service.get_table_client(t).list_entities()) for line_id, t in tables.items()}
    hc_gaps = find_hc_gaps([p[0] for p in polls[HC_LINE]],
                           [[p[0] for p in polls[line]] for line in REFERENCE_LINES])

    all_actions = []
    for line_id, table in tables.items():
        actions, stats = plan_line_actions(line_id, polls[line_id], rows[line_id], run_time,
                                           hc_gaps if line_id == HC_LINE else ())
        print(f"{line_id:17} {table:15} rows={len(rows[line_id]):5}  " +
              "  ".join(f"{k}={v}" for k, v in sorted(stats.items())))
        all_actions.extend((table, a) for a in actions)

    preview = out_dir / "planned_actions.csv"
    with preview.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["table", "action", "PartitionKey", "RowKey", "severity", "start_time", "end_time",
                         "duration_minutes", "ended_by", "end_estimated"])
        for table, a in all_actions:
            e = a["entity"]
            writer.writerow([table, a["action"], e["PartitionKey"], e["RowKey"], e.get("severity", a.get("severity")),
                             e.get("start_time", a.get("start_time")), e.get("end_time"), e.get("duration_minutes"),
                             e.get("ended_by"), e.get("end_estimated")])
    print(f"{len(all_actions)} actions; preview written to {preview}")

    if not args.apply:
        print("Dry run only. Re-run with --apply to write.")
        return 0

    for line_id, table in tables.items():
        (out_dir / f"{table}.json").write_text(json.dumps([_jsonable(r) for r in rows[line_id]]))
    print(f"Backed up {len(tables)} delay tables to {out_dir}", flush=True)

    done = Counter()
    for table, a in all_actions:
        client = service.get_table_client(table)
        if a["action"].startswith("insert"):
            client.upsert_entity(a["entity"], mode=UpdateMode.MERGE)
        else:
            try:
                client.update_entity(a["entity"], mode=UpdateMode.MERGE)
            except ResourceNotFoundError:
                print(f"  skipped missing row {table} {a['entity']['PartitionKey']}/{a['entity']['RowKey']}")
                continue
        done[a["action"]] += 1
    print("Applied:", dict(done))
    return 0


if __name__ == "__main__":
    sys.exit(main())
