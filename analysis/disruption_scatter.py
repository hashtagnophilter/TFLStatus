"""Generate a local scatter-plot preview from analysed line episodes."""

import argparse
import csv
import gzip
import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ANALYSIS = ROOT / "output" / "analysis"
LINES = ("metropolitan", "bakerloo", "circle")
TIERS = {"any": "minor_other", "severe_or_worse": "severe", "no_service": "no_service"}


def select_episodes(rows, first, last):
    start, end = date.fromisoformat(first), date.fromisoformat(last)
    if start > end:
        raise ValueError("The start date must not be after the end date")
    selected = []
    for row in rows:
        if row["line"] not in LINES:
            continue
        day = date.fromisoformat(row["service_date"])
        minutes = int(row["core_minutes"])
        if start <= day <= end and minutes > 0:
            causes = set(row["cause_labels"].split("+"))
            selected.append({
                "episode_id": row["episode_id"],
                "line": row["line"],
                "date": day.isoformat(),
                "start": row["start_local"],
                "minutes": minutes,
                "elapsed": int(row["elapsed_minutes"]),
                "start_uncertain": row["start_censored"] == "True",
                "end_uncertain": row["end_estimated"] == "True",
                "direct_strike": "strike" in causes,
                "strike_recovery": "strike_recovery" in causes,
            })
    return selected


def attach_composition(episodes, slots, first, last):
    by_id = {}
    for episode in episodes:
        key = episode["episode_id"]
        if not key or key in by_id:
            raise ValueError(f"Missing or duplicate episode ID: {key}")
        episode["composition"] = {tier: 0 for tier in TIERS.values()}
        by_id[key] = episode

    for row in slots:
        if row["line"] not in LINES or not first <= row["service_date"] <= last or row["core"] != "True":
            continue
        episode = by_id.get(row["episode_id"])
        if not episode or episode["line"] != row["line"] or episode["date"] != row["service_date"]:
            raise ValueError(f"Core slot has no matching episode: {row['episode_id']}")
        tier = TIERS.get(row["line_tier"])
        if tier is None:
            raise ValueError(f"Unknown core severity: {row['line_tier']}")
        episode["composition"][tier] += 2

    for episode in episodes:
        if sum(episode["composition"].values()) != episode["minutes"]:
            raise ValueError(f"Episode severity minutes do not reconcile: {episode['episode_id']}")


def render(template, episodes, first, last):
    data = {"episodes": episodes, "first": first, "last": last}
    encoded = json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
    if template.count("__EPISODE_DATA__") != 1:
        raise ValueError("Expected one episode data placeholder")
    return template.replace("__EPISODE_DATA__", encoded)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episodes", type=Path, default=ANALYSIS / "tables" / "line_episodes.csv")
    parser.add_argument("--slots", type=Path, default=ANALYSIS / "tables" / "poll_slots.csv.gz")
    parser.add_argument("--manifest", type=Path, default=ANALYSIS / "manifest.json")
    parser.add_argument("--output", type=Path, default=ROOT / "output" / "storyboard" / "disruption_scatter.html")
    args = parser.parse_args()
    with args.manifest.open(encoding="utf-8") as source:
        window = json.load(source)["window"]
    with args.episodes.open(newline="", encoding="utf-8") as source:
        episodes = select_episodes(csv.DictReader(source), window["sharedFirst"], window["last"])
    if not episodes:
        raise ValueError("No matching episodes found")
    with gzip.open(args.slots, "rt", newline="", encoding="utf-8") as source:
        attach_composition(episodes, csv.DictReader(source), window["sharedFirst"], window["last"])
    template = (ROOT / "disruption_scatter_template.html").read_text(encoding="utf-8")
    page = render(template, episodes, window["sharedFirst"], window["last"])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(page, encoding="utf-8")
    print(f"Wrote {len(episodes)} episodes to {args.output}")


if __name__ == "__main__":
    main()
