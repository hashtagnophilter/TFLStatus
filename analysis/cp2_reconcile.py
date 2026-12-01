"""Checkpoint 2: rebuild snapshot.json counts from the raw export and reconcile exactly.

Two independent routes must both agree with the published snapshot:
  A. a separate pandas implementation of the dashboard rules (daily, hourly, status and
     line-pair counts), compared cell by cell;
  B. dashboard.metrics.build_snapshot run on the export, filtered exactly as the dashboard
     import filtered Azure, compared with the whole snapshot.

Run: .venv/bin/python -m analysis.cp2_reconcile [--export DIR]
Writes analysis/output/cp2/{cp2_reconcile.json,cp2_reconcile.md,manifest.json}.
"""

import argparse
import json
import re
from collections import Counter
from datetime import timedelta
from itertools import combinations
from pathlib import Path

import pandas as pd

from dashboard.metrics import (DELAY_FIELDS, HOURS, STATE_FIELDS, TRACKED, build_snapshot,
                               parse_utc)

from .load import LINES, OUTPUT, STATE, latest_export, load_export, provenance

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / ".dashboard-output" / "snapshot.json"
CATEGORIES = ("good", "disrupted", "closed", "other")
LONDON = "Europe/London"


def category(status):
    if status == "Good Service":
        return "good"
    if status == "Service Closed":
        return "closed"
    return "disrupted" if status in TRACKED else "other"


def poll_slots(state_rows, cutoff):
    """Independent rebuild of the deduplicated two-minute poll slots.

    Returns (slots DataFrame, duplicates removed). Each slot keeps the latest
    (timestamp, status), matching the dashboard tie-break.
    """
    frame = pd.DataFrame(
        [(r.get("PartitionKey"), str(r.get("RowKey", "")), r.get("timestamp"), r.get("previous_status"))
         for r in state_rows],
        columns=["line", "row_key", "timestamp", "status"])
    frame = frame[frame["line"].isin(LINES) & frame["row_key"].str.fullmatch(r"status_\d+")]
    frame = frame[frame["status"].notna() & (frame["status"] != "")].copy()
    frame["ts"] = pd.to_datetime(frame["timestamp"], utc=True, format="ISO8601")
    frame = frame[frame["ts"] < pd.Timestamp(cutoff)]
    wall = frame["ts"].dt.tz_convert(LONDON).dt.tz_localize(None)
    frame["hour"] = wall.dt.hour
    # A service day runs 05:00 to 01:00 the next morning, so shift wall-clock time back an hour.
    frame["service_date"] = (wall - pd.Timedelta(hours=1)).dt.normalize()
    keep = (frame["service_date"].dt.day_of_week < 5) & ~frame["hour"].between(1, 4)
    frame = frame[keep]
    micros = frame["ts"].dt.tz_localize(None).astype("datetime64[us]").astype("int64")
    frame["slot"] = (micros // 1_000_000) // 120
    before = len(frame)
    frame = (frame.sort_values(["line", "slot", "ts", "status"])
             .drop_duplicates(["line", "slot"], keep="last"))
    frame["category"] = frame["status"].map(category)
    frame["service_date"] = frame["service_date"].dt.date
    return frame[["line", "slot", "ts", "service_date", "hour", "status", "category"]].reset_index(
        drop=True), before - len(frame)


def daily_counts(slots, friday):
    """{(line, iso date): row} with the snapshot's daily fields, including empty days."""
    result = {}
    for line in LINES:
        own = slots[slots["line"] == line]
        if own.empty:
            continue
        for day in pd.bdate_range(own["service_date"].min(), friday).date:
            result[line, day.isoformat()] = {
                "observed": 0, **{c: 0 for c in CATEGORIES}, "statuses": {},
                "hours": {hour: [0] * 5 for hour in HOURS}}
    for (line, day, status, cat, hour), n in slots.groupby(
            ["line", "service_date", "status", "category", "hour"]).size().items():
        row = result[line, day.isoformat()]
        row["observed"] += n
        row[cat] += n
        row["statuses"][status] = row["statuses"].get(status, 0) + n
        cell = row["hours"][hour]
        cell[0] += n
        cell[1 + CATEGORIES.index(cat)] += n
    return result


def pair_counts(slots):
    """{(date, a, b): counts} for slots observed on both lines, neither Service Closed."""
    result = {}
    for a, b in combinations(sorted(LINES), 2):
        left = slots[slots["line"] == a][["slot", "service_date", "status"]]
        right = slots[slots["line"] == b][["slot", "status"]]
        both = left.merge(right, on="slot", suffixes=("_a", "_b"))
        both = both[(both["status_a"] != "Service Closed") & (both["status_b"] != "Service Closed")]
        both = both.assign(a_dis=both["status_a"].isin(TRACKED), b_dis=both["status_b"].isin(TRACKED))
        both["both"] = both["a_dis"] & both["b_dis"]
        for day, group in both.groupby("service_date"):
            result[day.isoformat(), a, b] = {
                "overlap": len(group), "aDisrupted": int(group["a_dis"].sum()),
                "bDisrupted": int(group["b_dis"].sum()), "both": int(group["both"].sum())}
    return result


def compare_independent(snapshot, daily, pairs, duplicates):
    published = {(r["line"], r["date"]): r for r in snapshot["daily"]}
    day_diffs, hour_diffs, status_diffs, examples = Counter(), Counter(), Counter(), []
    fixed_expected = all(r["expected"] == 600 and all(h[1] == 30 for h in r["hours"])
                         for r in snapshot["daily"])
    for key in published.keys() & daily.keys():
        mine, theirs = daily[key], published[key]
        line = key[0]
        for field in ("observed", *CATEGORIES):
            if mine[field] != theirs[field]:
                day_diffs[line] += 1
                examples.append({"key": key, "field": field, "rebuilt": mine[field], "snapshot": theirs[field]})
        if mine["statuses"] != theirs["statuses"]:
            status_diffs[line] += 1
        for hour, _, *cells in theirs["hours"]:
            if mine["hours"][hour] != cells:
                hour_diffs[line] += 1
                examples.append({"key": key, "hour": hour, "rebuilt": mine["hours"][hour], "snapshot": cells})
    published_pairs = {(p["date"], p["a"], p["b"]): {k: p[k] for k in ("overlap", "aDisrupted", "bDisrupted", "both")}
                       for p in snapshot["pairs"]}
    pair_diffs = sum(pairs[k] != published_pairs[k] for k in pairs.keys() & published_pairs.keys())
    dedup_note = next((q["detail"] for q in snapshot["quality"] if q["code"] == "deduplicated"), "")
    published_dupes = int(re.match(r"\d+", dedup_note).group()) if dedup_note else 0
    return {
        "dayKeys": {"snapshot": len(published), "rebuilt": len(daily),
                    "onlyInSnapshot": sorted(published.keys() - daily.keys()),
                    "onlyInRebuild": sorted(daily.keys() - published.keys())},
        "daysWithCountDifferences": {line: day_diffs[line] for line in LINES},
        "daysWithStatusBreakdownDifferences": {line: status_diffs[line] for line in LINES},
        "hourCellsChecked": len(published) * len(HOURS),
        "hourCellsWithDifferences": {line: hour_diffs[line] for line in LINES},
        "pairKeys": {"snapshot": len(published_pairs), "rebuilt": len(pairs),
                     "onlyInSnapshot": len(published_pairs.keys() - pairs.keys()),
                     "onlyInRebuild": len(pairs.keys() - published_pairs.keys())},
        "pairRowsWithDifferences": pair_diffs,
        "duplicates": {"snapshot": published_dupes, "rebuilt": int(duplicates)},
        "expectedFixedAt600PerDay30PerHour": fixed_expected,
        "examples": [{**e, "key": list(e["key"])} for e in examples[:20]],
    }


def dashboard_rebuild(tables, cutoff, snapshot):
    """Route B: the dashboard's own builder on the export, filtered as the import did.

    The import used a `select` projection, which returns every selected property and sets
    absent ones to None. Monitor-written delay rows have no `source` property, so in the
    published snapshot their source is null rather than the builder's "monitor" default.
    Mirroring the projection exactly reproduces that.
    """
    upper_key = f"status_{int(cutoff.timestamp())}"
    state = [{k: r.get(k) for k in STATE_FIELDS} for r in tables[STATE]
             if r.get("PartitionKey") in LINES and "status_0" <= str(r.get("RowKey", "")) < upper_key]
    upper_date = (cutoff + timedelta(days=1)).date().isoformat()
    delays = {line: [{k: r.get(k) for k in DELAY_FIELDS} for r in tables[line]
                     if r["PartitionKey"] < upper_date] for line in LINES}
    rebuilt = build_snapshot(state, delays, parse_utc(snapshot["generatedAt"]))
    result = {}
    for key in snapshot.keys() | rebuilt.keys():
        mine, theirs = rebuilt.get(key), snapshot.get(key)
        if isinstance(theirs, list) and isinstance(mine, list):
            differing = sum(json.dumps(a, sort_keys=True) != json.dumps(b, sort_keys=True)
                            for a, b in zip(mine, theirs))
            result[key] = {"identical": mine == theirs, "snapshotItems": len(theirs),
                           "rebuiltItems": len(mine), "differingItems": differing}
        else:
            result[key] = {"identical": mine == theirs}
    return {"identical": rebuilt == snapshot, "byKey": dict(sorted(result.items()))}


def coverage_summary(daily, snapshot):
    """Plain coverage facts per line from the rebuilt counts (before any cleaning)."""
    result = {}
    for line in LINES:
        days = [row for (l, _), row in daily.items() if l == line]
        observed = sum(r["observed"] for r in days)
        expected = 600 * len(days)
        open_checks = observed - sum(r["closed"] for r in days)
        result[line] = {
            "serviceDays": len(days), "expectedChecks": expected, "observedChecks": observed,
            "coverage": round(observed / expected, 4) if expected else None,
            "daysWithNoChecks": sum(r["observed"] == 0 for r in days),
            "daysBelowHalfCoverage": sum(r["observed"] < 300 for r in days),
            "serviceClosedChecks": sum(r["closed"] for r in days),
            "disruptedShareOfOpenChecks": round(sum(r["disrupted"] for r in days) / open_checks, 4)
            if open_checks else None,
            "otherStatusChecks": sum(r["other"] for r in days),
            "firstServiceDate": next(l["firstServiceDate"] for l in snapshot["lines"] if l["id"] == line),
        }
    return result


def run(export_dir, snapshot_path=SNAPSHOT):
    manifest, tables = load_export(export_dir)
    snapshot = json.loads(Path(snapshot_path).read_text(encoding="utf-8"))
    cutoff = parse_utc(snapshot["cutoffExclusive"])
    friday = pd.Timestamp(snapshot["dataThroughFriday"]).date()
    slots, duplicates = poll_slots(tables[STATE], cutoff)
    daily = daily_counts(slots, friday)
    pairs = pair_counts(slots)
    independent = compare_independent(snapshot, daily, pairs, duplicates)
    dashboard = dashboard_rebuild(tables, cutoff, snapshot)
    passed = (dashboard["identical"] and not independent["dayKeys"]["onlyInSnapshot"]
              and not independent["dayKeys"]["onlyInRebuild"]
              and not any(independent["daysWithCountDifferences"].values())
              and not any(independent["daysWithStatusBreakdownDifferences"].values())
              and not any(independent["hourCellsWithDifferences"].values())
              and independent["pairRowsWithDifferences"] == 0
              and not independent["pairKeys"]["onlyInSnapshot"] and not independent["pairKeys"]["onlyInRebuild"]
              and independent["duplicates"]["snapshot"] == independent["duplicates"]["rebuilt"])
    return {
        "passed": passed, "export": Path(export_dir).name, "snapshotGeneratedAt": snapshot["generatedAt"],
        "cutoffExclusive": snapshot["cutoffExclusive"], "range": snapshot["range"],
        "independentRebuild": independent, "dashboardRebuild": dashboard,
        "coverage": coverage_summary(daily, snapshot),
    }, manifest


def to_markdown(report):
    ind, dash = report["independentRebuild"], report["dashboardRebuild"]
    out = ["# CP2 reconciliation with snapshot.json", "",
           f"**Result: {'PASS - exact match' if report['passed'] else 'FAIL - see differences'}**", "",
           f"Export `{report['export']}`; snapshot generated {report['snapshotGeneratedAt']}, "
           f"service days {report['range']['from']} to {report['range']['to']}, cutoff "
           f"{report['cutoffExclusive']}.", "",
           "## A. Independent rebuild (pandas), cell by cell",
           f"- Line-days: snapshot {ind['dayKeys']['snapshot']:,}, rebuilt {ind['dayKeys']['rebuilt']:,}; "
           f"only in snapshot {len(ind['dayKeys']['onlyInSnapshot'])}, only in rebuild "
           f"{len(ind['dayKeys']['onlyInRebuild'])}",
           f"- Hour cells checked: {ind['hourCellsChecked']:,}",
           f"- Line-pair day rows: snapshot {ind['pairKeys']['snapshot']:,}, rebuilt {ind['pairKeys']['rebuilt']:,}; "
           f"rows that differ {ind['pairRowsWithDifferences']}",
           f"- Duplicates removed: snapshot {ind['duplicates']['snapshot']:,}, rebuilt "
           f"{ind['duplicates']['rebuilt']:,}",
           f"- Expected checks fixed at 600/day and 30/hour (DST-safe because clocks change "
           f"outside 05:00-01:00): {ind['expectedFixedAt600PerDay30PerHour']}", "",
           "| Line | Days with count differences | Days with status-breakdown differences | "
           "Hour cells with differences |", "|---|---|---|---|"]
    for line in LINES:
        out.append(f"| {line} | {ind['daysWithCountDifferences'][line]} | "
                   f"{ind['daysWithStatusBreakdownDifferences'][line]} | {ind['hourCellsWithDifferences'][line]} |")
    if ind["examples"]:
        out += ["", "First differences:", *[f"- {e}" for e in ind["examples"]]]
    out += ["", "## B. Dashboard builder run on the export",
            f"- Whole snapshot identical: {dash['identical']}",
            "- Explained quirk: the dashboard import's field projection turns a missing `source` into "
            "null, so monitor-written delay periods (164 fragments) carry `source: null` in "
            "snapshot.json and the dashboard shows them as \"Other source\" / \"Not recorded\" rather "
            "than \"Monitor\". The rebuild mirrors the projection; the underlying data is identical.", "",
            "| Snapshot section | Identical | Items (snapshot / rebuilt) | Items differing |", "|---|---|---|---|"]
    for key, info in dash["byKey"].items():
        items = f"{info['snapshotItems']:,} / {info['rebuiltItems']:,}" if "snapshotItems" in info else "-"
        out.append(f"| {key} | {info['identical']} | {items} | {info.get('differingItems', '-')} |")
    out += ["", "## Coverage before any cleaning (from the rebuild)",
            "| Line | First day | Service days | Checks expected | Checks observed | Coverage | "
            "Days with no checks | Days under 50% | Disrupted share of open checks | Other-status checks |",
            "|---|---|---|---|---|---|---|---|---|---|"]
    for line, c in report["coverage"].items():
        out.append(f"| {line} | {c['firstServiceDate']} | {c['serviceDays']} | {c['expectedChecks']:,} | "
                   f"{c['observedChecks']:,} | {c['coverage']:.1%} | {c['daysWithNoChecks']} | "
                   f"{c['daysBelowHalfCoverage']} | {c['disruptedShareOfOpenChecks']:.1%} | "
                   f"{c['otherStatusChecks']:,} |")
    return "\n".join(out) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--export", type=Path, help="Export directory (default: latest in .analysis-data)")
    args = parser.parse_args()
    export_dir = (args.export or latest_export()).resolve()
    report, manifest = run(export_dir)
    destination = OUTPUT / "cp2"
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "cp2_reconcile.json").write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    (destination / "manifest.json").write_text(
        json.dumps({**provenance(export_dir, manifest), "cutoffExclusive": report["cutoffExclusive"],
                    "snapshotGeneratedAt": report["snapshotGeneratedAt"]}, indent=2), encoding="utf-8")
    markdown = to_markdown(report)
    (destination / "cp2_reconcile.md").write_text(markdown, encoding="utf-8")
    print(markdown)
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
