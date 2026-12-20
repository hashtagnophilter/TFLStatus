"""Build chart-ready severity views from the existing line-ranking output."""

import argparse
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ANALYSIS = ROOT / "output" / "analysis"
DEFAULT_SHARES = ANALYSIS / "findings" / "lines" / "ranking" / "shares.csv"
DEFAULT_MANIFEST = ANALYSIS / "manifest.json"
DEFAULT_OUTPUT = ROOT / "output" / "storyboard" / "severity_views.csv"
LINES = ("metropolitan", "bakerloo", "circle")
TIERS = {
    "any": "Any disruption",
    "severe": "Severe delays or worse",
    "no_service": "No service on at least part of line",
}
RANGE_FIELDS = ("day_low", "day_high", "week_low", "week_high")


def build_views(shares, start_date, end_date):
    selected = {}
    for row in shares:
        key = (row["line"], row["tier"])
        if key[0] not in LINES or key[1] not in TIERS:
            continue
        if key in selected:
            raise ValueError(f"Duplicate line and severity: {key}")
        count, eligible = int(row["disrupted_slots"]), int(row["eligible_slots"])
        if eligible <= 0 or count < 0 or count > eligible:
            raise ValueError(f"Invalid slot counts: {key}")
        selected[key] = row

    for line in LINES:
        if any((line, tier) not in selected for tier in TIERS):
            raise ValueError(f"Missing severity for {line}")
        denominators = {int(selected[(line, tier)]["eligible_slots"]) for tier in TIERS}
        counts = [int(selected[(line, tier)]["disrupted_slots"]) for tier in TIERS]
        if len(denominators) != 1 or not counts[0] >= counts[1] >= counts[2]:
            raise ValueError(f"Inconsistent severity counts for {line}")

    result = []
    for view in ("all_three_lines", *LINES):
        for tier, label in TIERS.items():
            lines = LINES if view == "all_three_lines" else (view,)
            source = [selected[(line, tier)] for line in lines]
            count = sum(int(row["disrupted_slots"]) for row in source)
            eligible = sum(int(row["eligible_slots"]) for row in source)
            ranges = {
                f"{field}_percent": 100 * float(source[0][field]) if len(source) == 1 else ""
                for field in RANGE_FIELDS
            }
            result.append({
                "view": view,
                "severity": tier,
                "severity_label": label,
                "disrupted_checks": count,
                "eligible_checks": eligible,
                "share_percent": 100 * count / eligible,
                **ranges,
                "start_date": start_date,
                "end_date": end_date,
            })
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shares", type=Path, default=DEFAULT_SHARES)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    with args.shares.open(newline="", encoding="utf-8") as source:
        shares = list(csv.DictReader(source))
    with args.manifest.open(encoding="utf-8") as source:
        window = json.load(source)["window"]
    rows = build_views(shares, window["sharedFirst"], window["last"])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as destination:
        writer = csv.DictWriter(destination, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} rows to {args.output}")


if __name__ == "__main__":
    main()
