"""Refresh the legacy standalone dashboard from a completed reliability analysis.

Run ``.venv/bin/python -m analysis.build_legacy_dashboard`` after running the
analysis. The public HTML contains aggregates only, not the private poll export.
"""

import argparse
import hashlib
import html
import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
ANALYSIS = ROOT / "analysis" / "output" / "analysis"
DASHBOARD = ROOT / "tfl_status_dashboard.html"
LINES = ("metropolitan", "bakerloo", "circle")
BANDS = {"am_peak": "Morning peak (06:30–09:30)",
         "pm_peak": "Evening peak (16:00–19:00)", "off_peak": "Off-peak"}
TIERS = {"any": "Minor / other", "severe_or_worse": "Severe delays",
         "no_service": "No service on part of line"}
DATA_START = "// BEGIN REVIEWED ANALYSIS DATA"
DATA_END = "// END REVIEWED ANALYSIS DATA"


def build_payload(slots, episodes, shares, bands, causes, start, end):
    """Aggregate reviewed slots using the report's shared dates and core rules."""
    slots = slots[
        slots["line"].isin(LINES)
        & slots["service_date"].between(start, end)
    ].copy()
    slots["eligible"] = slots["imputation_status"].isin(("observed", "filled")) & ~slots["excluded"]
    slots["weekday"] = pd.to_datetime(slots["service_date"]).dt.day_of_week
    slots["week"] = pd.to_datetime(slots["service_date"]).dt.strftime("%G-W%V")
    if slots.duplicated(["line", "service_date", "slot_index"]).any():
        raise ValueError("Duplicate analysed slots")
    if (slots["core"] & ~slots["eligible"]).any():
        raise ValueError("Core disruption outside eligible slots")

    daily = slots.groupby(["line", "service_date"], as_index=False).agg(
        eligible=("eligible", "sum"), core=("core", "sum"),
        missing=("imputation_status", lambda values: (~values.isin(("observed", "filled"))).sum()),
    )
    weekly = slots.groupby(["line", "week"], as_index=False).agg(
        eligible=("eligible", "sum"), core=("core", "sum"))
    weekly_trend = {
        line: [{"week": row.week, "pct": round(100 * row.core / row.eligible, 1) if row.eligible else None,
                "total": int(row.eligible)} for row in weekly[weekly.line == line].itertuples()]
        for line in LINES
    }
    hourly = slots.groupby(["line", "weekday", "hour"], as_index=False).agg(
        eligible=("eligible", "sum"), core=("core", "sum"))
    heatmap = {
        line: [{"x": int(row.hour), "y": int(row.weekday),
                "v": round(100 * row.core / row.eligible, 1) if row.eligible else None,
                "eligible": int(row.eligible)} for row in hourly[hourly.line == line].itertuples()]
        for line in LINES
    }
    reliability = {}
    for line in LINES:
        selected = shares[(shares["line"] == line) & (shares["tier"] == "any")]
        if len(selected) != 1:
            raise ValueError(f"Missing or duplicate reported share for {line}")
        report = selected.iloc[0]
        line_slots = slots[slots["line"] == line]
        if int(line_slots["eligible"].sum()) != int(report["eligible_slots"]) or \
                int(line_slots["core"].sum()) != int(report["disrupted_slots"]):
            raise ValueError(f"Slot totals do not reconcile with the report for {line}")
        denominator = int(report["eligible_slots"])
        breakdown = {
            label: round(100 * int((line_slots["core"] & (line_slots["line_tier"] == tier)).sum()) / denominator, 1)
            for tier, label in TIERS.items()
        }
        reliability[line] = {
            "disrupted_pct": round(float(report["estimate"]) * 100, 1),
            "eligible": denominator, "disrupted": int(report["disrupted_slots"]),
            "dayRange": [round(float(report["day_low"]) * 100, 1), round(float(report["day_high"]) * 100, 1)],
            "weekRange": [round(float(report["week_low"]) * 100, 1), round(float(report["week_high"]) * 100, 1)],
            "breakdown": breakdown,
        }
    peak = {}
    for line in LINES:
        peak[line] = {}
        for band, label in BANDS.items():
            rows = bands[(bands["line"] == line) & (bands["tier"] == "any") & (bands["band"] == band)]
            if len(rows) != 1:
                raise ValueError(f"Missing or duplicate band for {line}/{band}")
            band_slots = slots[(slots["line"] == line) & (slots["time_band"] == band)]
            report = rows.iloc[0]
            if (int(band_slots["core"].sum()) != int(report["disrupted_slots"])
                    or int(band_slots["eligible"].sum()) != int(report["eligible_slots"])):
                raise ValueError(f"Slot totals do not reconcile with the time band for {line}/{band}")
            peak[line][label] = round(float(report["estimate"]) * 100, 1)

    joined = slots.pivot(index=["service_date", "slot_index"], columns="line", values=["eligible", "core"])
    correlation = {}
    for a in LINES:
        correlation[a] = {}
        for b in LINES:
            if a == b:
                continue
            valid = joined["eligible"][a].fillna(False).astype(bool) & joined["eligible"][b].fillna(False).astype(bool)
            a_core = joined["core"][a].fillna(False).astype(bool)
            b_core = joined["core"][b].fillna(False).astype(bool)
            denominator = int((valid & a_core).sum())
            correlation[a][b] = (round(100 * int((valid & a_core & b_core).sum()) / denominator, 1)
                                 if denominator else None)

    causes = causes[causes["line"].isin(LINES)]
    selected_episodes = episodes[
        episodes["line"].isin(LINES) & episodes["service_date"].between(start, end) & (episodes["core_minutes"] > 0)
    ]
    for line in LINES:
        minutes = int(slots.loc[slots["line"] == line, "core"].sum()) * 2
        if abs(float(causes.loc[causes["line"] == line, "minutes"].sum()) - minutes) > 0.01:
            raise ValueError(f"Stated-reason minutes do not reconcile for {line}")
        if int(selected_episodes.loc[selected_episodes["line"] == line, "core_minutes"].sum()) != minutes:
            raise ValueError(f"Episode minutes do not reconcile for {line}")
    causes = causes.groupby("cause")["minutes"].sum().sort_values(ascending=False)
    bins = (0, 10, 20, 30, 40, 50, 60, 90, 120)
    streaks = {line: {str(lower): int(((selected_episodes["line"] == line)
                  & (selected_episodes["core_minutes"] >= lower)
                  & ((selected_episodes["core_minutes"] < bins[i + 1]) if i + 1 < len(bins) else True)).sum())
                      for i, lower in enumerate(bins)} for line in LINES}
    ordered = slots.sort_values(["line", "service_date", "slot_index"])
    previous = ordered.shift()
    adjacent = (ordered["line"].eq(previous["line"])
                & ordered["service_date"].eq(previous["service_date"])
                & ordered["slot_index"].eq(previous["slot_index"] + 1)
                & ordered["core"] & previous["core"].fillna(False).astype(bool)
                & ordered["episode_id"].notna()
                & ordered["episode_id"].eq(previous["episode_id"])
                & ordered["line_tier"].ne(previous["line_tier"]))
    transitions = ordered.loc[adjacent, ["line", "line_tier"]].copy()
    transitions["previous"] = previous.loc[adjacent, "line_tier"].map(TIERS)
    transitions["current"] = transitions["line_tier"].map(TIERS)
    if transitions[["previous", "current"]].isna().any().any():
        raise ValueError("Unrecognised core disruption tier")
    transitions["label"] = transitions["previous"] + " → " + transitions["current"]
    grouped = transitions.groupby(["line", "label"]).size()
    escalations = {line: {label: int(count) for (key, label), count in grouped.items() if key == line}
                   for line in LINES}

    line_daily = {line: {row.service_date: int(row.core * 2)
                         for row in daily[daily.line == line].itertuples()} for line in LINES}
    by_day = daily.groupby("service_date", as_index=False).agg(core=("core", "sum"), missing=("missing", "sum"))
    calendar = [{"date": row.service_date, "value": int(row.core * 2), "missing": int(row.missing)}
                for row in by_day.itertuples()]
    return {
        "weeklyTrend": weekly_trend, "heatmapData": heatmap,
        "causeLabels": list(causes.index), "causeValues": [round(float(value), 1) for value in causes],
        "peakOffpeak": peak, "correlation": correlation, "calendarData": calendar,
        "lineDailyData": line_daily, "streakDist": streaks, "escalations": escalations,
        "reliability": reliability, "allWeeks": sorted(weekly["week"].unique().tolist()),
        "range": {"from": start, "to": end},
    }


def refresh(analysis_dir=ANALYSIS, dashboard=DASHBOARD):
    manifest = json.loads((analysis_dir / "manifest.json").read_text(encoding="utf-8"))
    report = ROOT / manifest["report"]["path"]
    if hashlib.sha256(report.read_bytes()).hexdigest() != manifest["report"]["sha256"]:
        raise ValueError("Analysis manifest does not match the reviewed report")
    read = lambda path: pd.read_csv(analysis_dir / path)
    slots = pd.read_csv(analysis_dir / "tables/poll_slots.csv.gz", usecols=[
        "line", "service_date", "slot_index", "hour", "time_band", "imputation_status",
        "excluded", "core", "line_tier", "episode_id",
    ])
    payload = build_payload(slots, read("tables/line_episodes.csv"),
                            read("findings/lines/ranking/shares.csv"),
                            read("findings/time/bands/shares.csv"),
                            read("findings/incidents/causes.csv"),
                            manifest["window"]["sharedFirst"], manifest["window"]["last"])
    payload["reportSha256"] = manifest["report"]["sha256"]
    coverage = read("findings/quality/coverage/overall.csv")
    hc = coverage[coverage["line"] == "hammersmith-city"]
    if len(hc) != 1 or not 0 <= hc.iloc[0]["usable"] <= hc.iloc[0]["expected"]:
        raise ValueError("Invalid Hammersmith & City coverage")
    payload["hammersmithCityCoverage"] = {
        "usable": int(hc.iloc[0]["usable"]), "expected": int(hc.iloc[0]["expected"]),
        "pct": round(100 * hc.iloc[0]["usable"] / hc.iloc[0]["expected"], 1),
    }
    data = json.dumps(payload, ensure_ascii=True, separators=(",", ":"), allow_nan=False).replace("</", "<\\/")
    block = (f"{DATA_START}\nconst reviewedData = {data};\n"
             "const {weeklyTrend, heatmapData, causeLabels, causeValues, peakOffpeak, correlation, "
             "calendarData, lineDailyData, streakDist, escalations, reliability, allWeeks} = reviewedData;\n"
             f"{DATA_END}")
    page = dashboard.read_text(encoding="utf-8")
    if DATA_START in page and DATA_END in page:
        pattern = re.escape(DATA_START) + r".*?" + re.escape(DATA_END)
    else:
        pattern = r"const weeklyTrend = .*?;\nconst allWeeks = .*?;"
    result, replacements = re.subn(pattern, lambda _: block, page, count=1, flags=re.DOTALL)
    if replacements != 1:
        raise ValueError("Could not locate the dashboard data block")
    report_href = html.escape("./" + manifest["report"]["path"], quote=True)
    result, replacements = re.subn(
        r'(<a href=")[^"]+(" style="color:#a5b4fc">Read the analysis</a>)',
        lambda match: match.group(1) + report_href + match.group(2), result,
    )
    if replacements != 1:
        raise ValueError("Could not locate the dashboard report link")
    dashboard.write_text(result, encoding="utf-8")
    return payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analysis-dir", type=Path, default=ANALYSIS)
    parser.add_argument("--dashboard", type=Path, default=DASHBOARD)
    args = parser.parse_args()
    payload = refresh(args.analysis_dir, args.dashboard)
    print(f"Refreshed {args.dashboard}: {payload['range']['from']} to {payload['range']['to']}")


if __name__ == "__main__":
    main()
