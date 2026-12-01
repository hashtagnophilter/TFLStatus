"""Checkpoint 1: verify the raw export before any analysis uses it.

Run: .venv/bin/python -m analysis.cp1_export_check [--export DIR]
Writes analysis/output/cp1/{cp1_export_check.json,cp1_export_check.md,manifest.json}.
Read-only: nothing here contacts Azure.
"""

import argparse
import json
import re
import subprocess
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from dashboard.metrics import TRACKED, parse_utc, service_date

from .load import LINES, OUTPUT, ROOT, STATE, latest_export, load_export, provenance

CACHE = ROOT / ".dashboard-cache"
SNAPSHOT = ROOT / ".dashboard-output" / "snapshot.json"
SECRET_PATTERNS = (b"AccountKey=", b"SharedAccessSignature=", b"DefaultEndpointsProtocol=")

# Severity phrases in TfL reason text. A reason naming a phrase other than its own status
# shows TfL describing more than one severity in one message.
PHRASES = {
    "minor delays": re.compile(r"\bminor delays\b"),
    "severe delays": re.compile(r"\bsevere delays\b"),
    "part suspended": re.compile(r"\bpart suspended\b"),
    "suspended": re.compile(r"(?<!part )\bsuspended\b"),
    "no service": re.compile(r"\bno service\b"),
    "part closure": re.compile(r"\bpart closure\b"),
    "reduced service": re.compile(r"\breduced service\b"),
}
OWN_PHRASES = {
    "Minor Delays": {"minor delays"},
    "Severe Delays": {"severe delays"},
    "Part Suspended": {"part suspended", "no service", "suspended"},
    "Suspended": {"suspended", "no service"},
    "Part Closure": {"part closure", "no service"},
    "Planned Closure": {"part closure", "no service"},
    "Reduced Service": {"reduced service"},
}


def is_poll_row(row):
    """Polls use RowKey status_<epoch>; anything else (e.g. a legacy 'current' pointer) is not a poll."""
    return str(row.get("RowKey", "")).removeprefix("status_").isdigit()


def account_state_rows(rows, cutoff):
    """Classify every state row the way dashboard.metrics.build_snapshot filters it.

    Returns (Counter of outcomes, {slot: (timestamp, status)}). Outcomes sum to len(rows).
    """
    outcomes = Counter()
    slots = {}
    for row in rows:
        if not is_poll_row(row):
            outcomes["not a poll row"] += 1
            continue
        status = row.get("previous_status")
        try:
            timestamp = parse_utc(row.get("timestamp"))
        except (TypeError, ValueError):
            outcomes["invalid timestamp"] += 1
            continue
        if not isinstance(status, str) or not status:
            outcomes["missing status"] += 1
            continue
        if timestamp >= cutoff:
            outcomes["at or after cutoff"] += 1
            continue
        if service_date(timestamp) is None:
            outcomes["outside weekday 05:00-01:00 window"] += 1
            continue
        key = int(timestamp.timestamp()) // 120
        old = slots.get(key)
        if old is None:
            outcomes["kept"] += 1
            slots[key] = (timestamp, status)
        else:
            outcomes["duplicate in two-minute slot"] += 1
            slots[key] = max(old, (timestamp, status))
    return outcomes, slots


def field_completeness(rows):
    present, non_empty = Counter(), Counter()
    for row in rows:
        for key, value in row.items():
            present[key] += 1
            non_empty[key] += value not in (None, "", "[]")
    return {key: {"present": present[key], "nonEmpty": non_empty[key]} for key in sorted(present)}


def reason_by_month(rows):
    months = defaultdict(Counter)
    first_with_field = None
    for row in rows:
        timestamp = row.get("timestamp") or ""
        month = timestamp[:7]
        status = row.get("previous_status")
        has_field = "reason" in row
        reason = (row.get("reason") or "").strip()
        counts = months[month]
        counts["polls"] += 1
        counts["reasonFieldPresent"] += has_field
        if status in TRACKED:
            counts["disrupted"] += 1
            counts["disruptedWithReason"] += bool(reason)
        elif status == "Good Service":
            counts["goodWithReason"] += bool(reason)
        if has_field and (first_with_field is None or timestamp < first_with_field):
            first_with_field = timestamp
    return {month: dict(c) for month, c in sorted(months.items())}, first_with_field


def multi_severity_reasons(rows):
    """Count disrupted polls whose reason text names a severity other than the stored one."""
    result = Counter()
    other = Counter()
    examples = defaultdict(list)
    for row in rows:
        status = row.get("previous_status")
        text = (row.get("reason") or "").strip()
        reason = text.lower()
        if status not in TRACKED or not reason:
            continue
        result["disruptedWithReason"] += 1
        named = {phrase for phrase, pattern in PHRASES.items() if pattern.search(reason)}
        extra = named - OWN_PHRASES.get(status, set())
        if extra:
            result["namesAnotherSeverity"] += 1
            for phrase in extra:
                pair = f"{status} -> {phrase}"
                other[pair] += 1
                if len(examples[pair]) < 2 and text not in examples[pair]:
                    examples[pair].append(text)
    return dict(result), [{"pair": pair, "polls": n, "examples": examples[pair]}
                          for pair, n in other.most_common()]


def severity_codes(rows):
    codes = defaultdict(Counter)
    for row in rows:
        codes[row.get("previous_status")][str(row.get("severity"))] += 1
    return {status: dict(c) for status, c in sorted(codes.items(), key=lambda kv: str(kv[0]))}


def rowkey_mismatches(rows):
    bad = 0
    for row in filter(is_poll_row, rows):
        try:
            epoch = int(row["RowKey"].removeprefix("status_"))
            bad += abs(epoch - parse_utc(row["timestamp"]).timestamp()) > 60
        except (KeyError, ValueError, TypeError):
            bad += 1
    return bad


def time_range(rows, field):
    values = sorted(v for v in (row.get(field) for row in rows) if v)
    return {"min": values[0], "max": values[-1]} if values else None


def delay_profile(rows):
    by_source = defaultdict(Counter)
    for row in rows:
        source = row.get("source") or "monitor"
        counts = by_source[source]
        counts["rows"] += 1
        counts["affectedStopsPresent"] += "affected_stops" in row
        counts["affectedStopsNonEmpty"] += row.get("affected_stops") not in (None, "", "[]")
        counts["reasonNonEmpty"] += bool((row.get("reason") or "").strip())
        counts["noEndTime"] += not row.get("end_time")
        counts["noStartTime"] += not row.get("start_time")
    return {
        "rows": len(rows),
        "startRange": time_range(rows, "start_time"),
        "bySource": {s: dict(c) for s, c in sorted(by_source.items())},
        "severities": dict(Counter(row.get("severity") for row in rows).most_common()),
    }


def compare_cache(state_by_line, delays_by_line, cache_dir):
    """Exact comparison with the private import that built snapshot.json."""
    meta = json.loads((cache_dir / "import.json").read_text(encoding="utf-8"))
    cutoff = parse_utc(meta["cutoffExclusive"])
    upper_key = f"status_{int(cutoff.timestamp())}"
    result = {"cacheCutoff": meta["cutoffExclusive"], "cacheImportedAt": meta["importedAt"],
              "cacheTables": meta["tables"], "state": {}, "delays": {}}
    for line in LINES:
        cached = {}
        with (cache_dir / f"{line}.ndjson").open(encoding="utf-8") as source:
            for text in source:
                row = json.loads(text)
                cached[row["RowKey"]] = row.get("previous_status")
        exported = {row["RowKey"]: row.get("previous_status") for row in state_by_line.get(line, [])
                    if "status_0" <= row["RowKey"] < upper_key}
        shared = cached.keys() & exported.keys()
        result["state"][line] = {
            "cacheRows": len(cached), "cacheCountInImportJson": meta["counts"][line],
            "exportRowsInSameRange": len(exported),
            "onlyInCache": len(cached.keys() - exported.keys()),
            "onlyInExport": len(exported.keys() - cached.keys()),
            "statusMismatches": sum(cached[k] != exported[k] for k in shared),
        }
    cached_delays = json.loads((cache_dir / "delays.json").read_text(encoding="utf-8"))
    upper_date = (cutoff.date().fromordinal(cutoff.date().toordinal() + 1)).isoformat()
    for line in LINES:
        fields = ("severity", "start_time", "end_time", "reason", "ended_by")
        cached = {(r["PartitionKey"], r["RowKey"]): r for r in cached_delays.get(line, [])}
        exported = {(r["PartitionKey"], r["RowKey"]): r for r in delays_by_line.get(line, [])
                    if r["PartitionKey"] < upper_date}
        shared = cached.keys() & exported.keys()
        changed = Counter()
        for key in shared:
            for field in fields:
                if (cached[key].get(field) or "") != (exported[key].get(field) or ""):
                    changed[field] += 1
        result["delays"][line] = {
            "cacheRows": len(cached), "exportRowsInSameRange": len(exported),
            "onlyInCache": len(cached.keys() - exported.keys()),
            "onlyInExport": len(exported.keys() - cached.keys()),
            "fieldsChangedSinceCache": dict(changed),
        }
    return result, cutoff


def secrets_check(export_dir):
    def git(*args):
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True).stdout

    hits = []
    this_file = Path(__file__).resolve()
    own_output = (OUTPUT / "cp1").resolve()
    for path in sorted(Path(export_dir).rglob("*")) + sorted((ROOT / "analysis").rglob("*")):
        resolved = path.resolve()
        if resolved == this_file or own_output in resolved.parents or not path.is_file():
            continue
        if path.suffix in {".json", ".csv", ".py", ".md"}:
            data = path.read_bytes()
            hits += [f"{path.name}: {p.decode()}" for p in SECRET_PATTERNS if p in data]
    # Probe a child path so directory-only ignore rules match even before the folder exists.
    export_probe, output_probe = str(Path(export_dir) / "probe"), str(OUTPUT / "probe")
    ignored = git("check-ignore", export_probe, output_probe).split()
    tracked_or_staged = [line for line in git("status", "--porcelain", "--ignored=no").splitlines()
                         if ".analysis-data" in line or "analysis/output" in line]
    return {
        "secretPatternHits": hits,
        "exportDirIgnored": export_probe in ignored,
        "outputDirIgnored": output_probe in ignored,
        "exportOrOutputVisibleToGit": tracked_or_staged,
    }


def run(export_dir, cache_dir=CACHE, snapshot_path=SNAPSHOT):
    manifest, tables = load_export(export_dir)
    state = tables[STATE]
    state_by_line = defaultdict(list)
    for row in state:
        state_by_line[row.get("PartitionKey")].append(row)
    delays_by_line = {line: tables[line] for line in LINES}

    cache, cutoff = compare_cache(state_by_line, delays_by_line, cache_dir)
    snapshot = json.loads(Path(snapshot_path).read_text(encoding="utf-8"))
    snapshot_observed = Counter()
    for row in snapshot["daily"]:
        snapshot_observed[row["line"]] += row["observed"]

    lines = {}
    for line in LINES:
        rows = state_by_line.get(line, [])
        outcomes, _ = account_state_rows(rows, cutoff)
        reasons, first_reason = reason_by_month(rows)
        multi, multi_detail = multi_severity_reasons(rows)
        lines[line] = {
            "rows": len(rows),
            "timeRange": time_range(rows, "timestamp"),
            "fields": field_completeness(rows),
            "rowKeyTimestampMismatches": rowkey_mismatches(rows),
            "snapshotAccounting": {
                **dict(outcomes),
                "accountedFor": sum(outcomes.values()) == len(rows),
                "keptEqualsSnapshotObserved": outcomes["kept"] == snapshot_observed[line],
                "snapshotObserved": snapshot_observed[line],
            },
            "firstRowWithReasonField": first_reason,
            "reasonByMonth": reasons,
            "multiSeverityReasons": multi,
            "multiSeverityDetail": multi_detail,
            "severityCodes": severity_codes(rows),
        }
    return {
        "generatedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
        "export": {"dir": Path(export_dir).name, "totalEntities": manifest["totalEntities"],
                   "tables": {k: v["tableName"] for k, v in manifest["tables"].items()},
                   "entityCounts": {k: v["entityCount"] for k, v in manifest["tables"].items()}},
        "stateOtherPartitions": {k: len(v) for k, v in state_by_line.items() if k not in LINES},
        "lines": lines,
        "delayTables": {line: delay_profile(tables[line]) for line in LINES},
        "cacheComparison": cache,
        "security": secrets_check(export_dir),
    }, manifest


def _pct(part, whole):
    return f"{100 * part / whole:.1f}%" if whole else "n/a"


def to_markdown(report):
    out = ["# CP1 export check", "", f"Export `{report['export']['dir']}`, "
           f"{report['export']['totalEntities']:,} entities.", "", "## Tables",
           "| Key | Azure table | Rows |", "|---|---|---|"]
    for key, table in report["export"]["tables"].items():
        out.append(f"| {key} | {table} | {report['export']['entityCounts'][key]:,} |")
    if report["stateOtherPartitions"]:
        out += ["", f"Other TFLState partitions: {report['stateOtherPartitions']}"]

    out += ["", "## TFLState per line", "| Line | Rows | First | Last | reason field from | "
            "Disrupted polls with reason | RowKey/time mismatches |", "|---|---|---|---|---|---|---|"]
    for line, info in report["lines"].items():
        months = info["reasonByMonth"].values()
        disrupted = sum(m.get("disrupted", 0) for m in months)
        with_reason = sum(m.get("disruptedWithReason", 0) for m in months)
        out.append(f"| {line} | {info['rows']:,} | {info['timeRange']['min'][:16]} | "
                   f"{info['timeRange']['max'][:16]} | {(info['firstRowWithReasonField'] or 'never')[:16]} | "
                   f"{with_reason:,}/{disrupted:,} ({_pct(with_reason, disrupted)}) | "
                   f"{info['rowKeyTimestampMismatches']} |")

    out += ["", "## Disrupted polls with a reason, by month",
            "| Month | " + " | ".join(LINES) + " |", "|---" * (len(LINES) + 1) + "|"]
    months = sorted({m for info in report["lines"].values() for m in info["reasonByMonth"]})
    for month in months:
        cells = []
        for line in LINES:
            m = report["lines"][line]["reasonByMonth"].get(month, {})
            cells.append(f"{_pct(m.get('disruptedWithReason', 0), m.get('disrupted', 0))} "
                         f"of {m.get('disrupted', 0):,}")
        out.append(f"| {month} | " + " | ".join(cells) + " |")

    out += ["", "## Accounting for every row against snapshot.json",
            "| Line | Kept | Duplicates | Outside window | After cutoff | Non-poll | Invalid | "
            "All rows accounted | Kept = snapshot observed |", "|---|---|---|---|---|---|---|---|---|"]
    for line, info in report["lines"].items():
        a = info["snapshotAccounting"]
        out.append(f"| {line} | {a.get('kept', 0):,} | {a.get('duplicate in two-minute slot', 0):,} | "
                   f"{a.get('outside weekday 05:00-01:00 window', 0):,} | {a.get('at or after cutoff', 0):,} | "
                   f"{a.get('not a poll row', 0)} | "
                   f"{a.get('invalid timestamp', 0) + a.get('missing status', 0):,} | {a['accountedFor']} | "
                   f"{a['keptEqualsSnapshotObserved']} ({a['snapshotObserved']:,}) |")

    c = report["cacheComparison"]
    out += ["", f"## Comparison with the dashboard import (cutoff {c['cacheCutoff']}, "
            f"imported {c['cacheImportedAt']})", "| Line | Cache rows | Export rows, same range | "
            "Only in cache | Only in export | Status differs |", "|---|---|---|---|---|---|"]
    for line, s in c["state"].items():
        out.append(f"| {line} | {s['cacheRows']:,} | {s['exportRowsInSameRange']:,} | {s['onlyInCache']} | "
                   f"{s['onlyInExport']} | {s['statusMismatches']} |")
    out += ["", "| Delay table | Cache rows | Export rows, same range | Only in cache | Only in export | "
            "Fields changed since cache |", "|---|---|---|---|---|---|"]
    for line, s in c["delays"].items():
        out.append(f"| {line} | {s['cacheRows']:,} | {s['exportRowsInSameRange']:,} | {s['onlyInCache']} | "
                   f"{s['onlyInExport']} | {s['fieldsChangedSinceCache'] or 'none'} |")

    out += ["", "## Delay tables", "| Line | Source | Rows | affected_stops non-empty | Reason non-empty | "
            "No end time |", "|---|---|---|---|---|---|"]
    for line, d in report["delayTables"].items():
        for source, s in d["bySource"].items():
            out.append(f"| {line} | {source} | {s['rows']:,} | {_pct(s['affectedStopsNonEmpty'], s['rows'])} | "
                       f"{_pct(s['reasonNonEmpty'], s['rows'])} | {s['noEndTime']} |")

    out += ["", "## Reason text naming another severity",
            "| Line | Disrupted polls with reason | Name another severity |", "|---|---|---|"]
    for line, info in report["lines"].items():
        m = info["multiSeverityReasons"]
        out.append(f"| {line} | {m.get('disruptedWithReason', 0):,} | "
                   f"{m.get('namesAnotherSeverity', 0):,} "
                   f"({_pct(m.get('namesAnotherSeverity', 0), m.get('disruptedWithReason', 0))}) |")
    for line, info in report["lines"].items():
        out += ["", f"**{line}**: top combinations (stored status -> other severity named in the text)"]
        for item in info["multiSeverityDetail"][:4]:
            out.append(f"- {item['pair']}: {item['polls']:,} polls")
            out += [f"  - \"{example[:260]}\"" for example in item["examples"][:1]]

    out += ["", "## Status to severity code (should be one code per status)"]
    for line, info in report["lines"].items():
        out.append(f"- {line}: " + "; ".join(f"{s}: {codes}" for s, codes in info["severityCodes"].items()))

    s = report["security"]
    out += ["", "## Security",
            f"- Secret patterns found in export or analysis code: {s['secretPatternHits'] or 'none'}",
            f"- Export folder gitignored: {s['exportDirIgnored']}; output folder gitignored: "
            f"{s['outputDirIgnored']}",
            f"- Export/output paths visible to git: {s['exportOrOutputVisibleToGit'] or 'none'}"]
    return "\n".join(out) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--export", type=Path, help="Export directory (default: latest in .analysis-data)")
    args = parser.parse_args()
    export_dir = (args.export or latest_export()).resolve()
    report, manifest = run(export_dir)
    destination = OUTPUT / "cp1"
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "cp1_export_check.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (destination / "manifest.json").write_text(
        json.dumps({**provenance(export_dir, manifest), "cacheCutoff": report["cacheComparison"]["cacheCutoff"]},
                   indent=2), encoding="utf-8")
    markdown = to_markdown(report)
    (destination / "cp1_export_check.md").write_text(markdown, encoding="utf-8")
    print(markdown)


if __name__ == "__main__":
    main()
