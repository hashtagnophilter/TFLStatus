"""Run the full reliability analysis from the raw export and generate the findings report.

    .venv/bin/python -m analysis.run_analysis [--export DIR] [--until YYYY-MM-DD]

Tables go to analysis/output/analysis/ (gitignored); the generated report is analysis/reliability-findings.md.
"""

import argparse
import json
import time
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from . import incident_analysis, lines_time, met_analysis, quality, report, sensitivity
from .clean import clean
from .cp3_cleaning_check import write_outputs as write_clean
from .cp4_section_check import met_slots, parse_unique, summarise as parser_review
from .incidents import build
from .load import LINES, OUTPUT, ROOT, STATE, latest_export, load_export, provenance, sha256
from .panels import COMPARED, day_panel, line_commutes, met_journey_commutes, panel, slot_flags

SEED = 20261127
DESTINATION = OUTPUT / "analysis"
MODEL_REPS = 200


def run(export_dir, until=None, log=print):
    started = time.time()
    manifest, tables = load_export(export_dir)
    result = clean(tables[STATE], until)
    out = build(result, {line: tables[line] for line in LINES})
    window = result["window"]
    log(f"cleaned and built in {time.time() - started:.0f} s")

    tables_dir = DESTINATION / "tables"
    write_clean({**result, "slots": out["slots"]}, tables_dir, extra_slot_columns=(
        "slot_index", "disrupted", "excluded", "core", "stored_tier", "text_tier", "line_tier",
        "cause_labels", "cause_class", "cause_stated", "parse_status", "unspecified", "bridged", "episode_id"))
    rng = np.random.default_rng(SEED)
    flags = slot_flags(out["slots"])
    day, band = day_panel(flags), panel(flags)
    shared_day, shared_band = lines_time.shared(day, window), lines_time.shared(band, window)
    commutes = line_commutes(lines_time.shared(flags, window))

    findings = {"quality": quality.analyse(result, out)}
    findings["quality"]["slot_filing"] = quality.slot_rule_comparison(tables[STATE], result)
    log(f"quality done {time.time() - started:.0f} s")
    findings["lines"] = {
        "ranking": lines_time.line_ranking(shared_day, rng),
        "incidents": lines_time.incident_rates(out["episodes"], out["slots"], day, window, rng=rng),
        "commutes": lines_time.commute_odds(commutes, rng),
        "planned_strike": lines_time.planned_strike_effect(shared_day),
    }
    findings["time"] = {
        "bands": lines_time.time_bands(shared_band, rng),
        "hourly": lines_time.hourly_profile(flags, window),
        "weekday": lines_time.weekday_effect(shared_day, rng),
        "monthly": lines_time.monthly(shared_day, rng),
        "met_july": lines_time.month_outlier(day, out["episodes"], rng=rng),
        "model": lines_time.adjusted_model(shared_band, rng, reps=MODEL_REPS),
    }
    log(f"lines and time done {time.time() - started:.0f} s")
    findings["met_sections"] = met_analysis.analyse(out["slots"], out["section_episodes"], rng)
    met_review_slots = met_slots(result)
    findings["met_sections"]["parser_review"] = parser_review(met_review_slots, parse_unique(met_review_slots))
    findings["incidents"] = incident_analysis.analyse(out, flags, window, rng)
    findings["sensitivity"] = sensitivity.analyse(result, out, window, rng, tables_dir / "poll_slots.csv.gz")
    log(f"analyses done {time.time() - started:.0f} s")

    journeys = pd.concat([met_journey_commutes(out["slots"]).assign(scenario="primary"),
                          met_journey_commutes(out["slots"], unspecified_whole_line=True)
                          .assign(scenario="unlocated messages count as whole line")])
    shared_journeys = lines_time.shared(journeys, window)
    findings["met_sections"]["journeys_shared"] = lines_time.commute_odds(
        shared_journeys, rng, group=("line", "journey", "band", "scenario"))
    findings["time"]["no_service_bands"] = lines_time.time_bands(
        shared_band, np.random.default_rng(SEED + 3), tiers=("no_service",))
    findings["met_sections"]["episode_durations"] = met_analysis.episode_durations(
        out["section_episodes"], day[day["line"] == "metropolitan"], np.random.default_rng(SEED + 2))
    minute_rng = np.random.default_rng(SEED + 1)
    findings["lines"]["commute_minutes"] = lines_time.commute_minutes(commutes, minute_rng)
    findings["met_sections"]["journey_minutes"] = lines_time.commute_minutes(
        journeys, minute_rng, group=("line", "journey", "band", "scenario"))
    findings["met_sections"]["journey_minutes_shared"] = lines_time.commute_minutes(
        shared_journeys, minute_rng, group=("line", "journey", "band", "scenario"))
    grains = {"commute_windows": pd.concat([commutes.assign(scenario="primary"), journeys], ignore_index=True),
              "line_episodes": out["episodes"], "section_episodes": out["section_episodes"],
              "section_slots": out["section_slots"], "delay_lineage": out["lineage"],
              "quality_metrics": findings["quality"]["coverage"]}
    return result, out, findings, grains, manifest


def _write(value, path, files):
    """DataFrames to CSV; everything else returned as JSON-ready data."""
    if isinstance(value, pd.DataFrame):
        path.parent.mkdir(parents=True, exist_ok=True)
        value.to_csv(path.with_suffix(".csv"), index=False)
        files.append(str(path.with_suffix(".csv").relative_to(DESTINATION)))
        return f"see {path.with_suffix('.csv').relative_to(DESTINATION)}"
    if isinstance(value, pd.Series):
        return _write(value.reset_index(), path, files)
    if isinstance(value, dict):
        return {str(k): _write(v, path / str(k), files) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_write(v, path / str(i), files) for i, v in enumerate(value)]
    if isinstance(value, (np.integer, np.floating, np.bool_)):
        return _write(value.item(), path, files)
    if isinstance(value, float) and not np.isfinite(value):
        return None
    if isinstance(value, (date, pd.Timestamp)):
        return str(value)
    return value


def _pct(x, digits=1):
    return "n/a" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{100 * x:.{digits}f}%"


def _names(text):
    return text.replace("metropolitan", "Met").replace("bakerloo", "Bakerloo").replace("circle", "Circle")


def _pts(x):
    return f"{100 * x:+.1f} pts"


def cp6_markdown(findings, window):
    names = {"metropolitan": "Met", "bakerloo": "Bakerloo", "circle": "Circle"}
    s = findings["sensitivity"]
    lines = ["# CP6: statistical sanity checks",
             f"Shared dates {window['sharedFirst']} to {window['last']}; Met-only analyses from "
             f"{window['first']['metropolitan']}.", ""]

    lines += ["## 1. Separate aggregation recount",
              "Reliability share recounted from the saved cleaned slots with plain Python (separate aggregation; "
              "the taxonomy and cause-label rules are shared).",
              "| Line | Usable checks | Strike/closure checks removed | Disrupted checks | Recount | Main analysis | Difference |",
              "|---|---|---|---|---|---|---|"]
    lines += [f"| {names[r.line]} | {r.usable:,} | {r.excluded:,} | {r.core:,} | {_pct(r.share, 2)} | {_pct(r.primary, 2)} | "
              f"{r.difference:.1e} |" for r in s["recount"].itertuples()]

    lines += ["", "## 2. Confidence ranges: day blocks vs week blocks vs a formula",
              "| Line | Estimate | Day blocks | Week blocks | Formula (delta method) | Week width / day width |",
              "|---|---|---|---|---|---|"]
    lines += [f"| {names[r.line]} | {_pct(r.estimate)} | {_pct(r.day_low)}-{_pct(r.day_high)} | "
              f"{_pct(r.week_low)}-{_pct(r.week_high)} | {_pct(r.analytic_low)}-{_pct(r.analytic_high)} | "
              f"{r.week_to_day_width:.2f} |" for r in s["intervals"].itertuples()]

    pairs = findings["lines"]["ranking"]["pairs"]
    lines += ["", "## 3. Line differences: whole period, each half, and week blocks",
              "| Tier | Comparison | Difference (day range) | Week range | Holm p | Feb-Jun | Jul-Nov | Verdict |",
              "|---|---|---|---|---|---|---|---|"]
    lines += [f"| {r.tier} | {names[r.a]} - {names[r.b]} | {_pts(r.estimate)} ({_pts(r.low)} to {_pts(r.high)}) | "
              f"{_pts(r.week_low)} to {_pts(r.week_high)} | {r.p_holm:.3f} | {_pts(r.feb_jun)} | {_pts(r.jul_nov)} | "
              f"{r.verdict} |" for r in pairs.itertuples()]

    lines += ["", "## 4. Gap filling",
              "| Scenario | Met | Bakerloo | Circle |", "|---|---|---|---|"]
    lines += [f"| {r.scenario} | {_pct(r.metropolitan, 2)} | {_pct(r.bakerloo, 2)} | {_pct(r.circle, 2)} |"
              for r in s["gaps"].itertuples()]
    lines += ["", "Scenario: treat every unfilled gap immediately after disruption as entirely core-disrupted. "
              "This is not an upper bound: disruption could also begin in other gaps.",
              "| Line | Gaps | Extra minutes | Main | Scenario |", "|---|---|---|---|---|"]
    lines += [f"| {names[r.line]} | {r.gaps} | {r.extra_minutes:,} | {_pct(r.primary, 2)} | {_pct(r.scenario, 2)} |"
              for r in s["long_gap_persistence"].itertuples()]

    lines += ["", "## 5. Dropping groups of days",
              f"Worst week per line: " + ", ".join(f"{names[k]} {v}" for k, v in s["worst_week"].items()),
              "| Scenario | Tier | Days | Met | Bakerloo | Circle | Ranking |", "|---|---|---|---|---|---|---|"]
    lines += [f"| {r.scenario} | {r.tier} | {r.days} | {_pct(r.metropolitan)} | {_pct(r.bakerloo)} | {_pct(r.circle)} | "
              f"{_names(r.ranking)} |"
              for r in s["day_filters"].itertuples()]

    lines += ["", "## 6. Cause decisions and severity source",
              "| Scenario | Met | Bakerloo | Circle | Ranking |", "|---|---|---|---|---|"]
    lines += [f"| {r.scenario} | {_pct(r.metropolitan)} | {_pct(r.bakerloo)} | {_pct(r.circle)} | "
              f"{_names(r.ranking)} |"
              for r in s["decisions"].itertuples()]

    lines += ["", "## 7. Bank holidays", "| Line | Bank-holiday days | Share on bank holidays | Other days |",
              "|---|---|---|---|"]
    lines += [f"| {names[r.line]} | {r.bank_holiday_days} | {_pct(r.bank_holiday_share)} | {_pct(r.other_days_share)} |"
              for r in s["bank_holidays"].itertuples()]

    met = findings["met_sections"]
    lines += ["", "## 8. Met location assumptions (am peak journeys, one-hour trip)",
              "| Journey | Scenario | Share of windows hit (range) |", "|---|---|---|"]
    j = met["journeys"]
    j = j[j["band"] == "am_peak"] if "band" in j else j
    lines += [f"| {r.journey} | {r.scenario} | {_pct(r.share)} ({_pct(r.low)}-{_pct(r.high)}) |" for r in j.itertuples()]
    lines += ["", "## 9. Ranking stability", "| Family | Tier | Scenarios | Same ranking | Other rankings seen |",
              "|---|---|---|---|---|"]
    lines += [f"| {r.family} | {r.tier} | {r.scenarios} | {r.same_ranking} | {_names(r.other_rankings) or '-'} |"
              for r in s["stability"].itertuples()]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--export", type=Path, help="Export directory (default: latest in .analysis-data)")
    parser.add_argument("--until", type=date.fromisoformat, help="Last service day (default: last complete day)")
    args = parser.parse_args()
    export_dir = (args.export or latest_export()).resolve()
    result, out, findings, grains, manifest = run(export_dir, args.until)

    DESTINATION.mkdir(parents=True, exist_ok=True)
    files = []
    summary = _write(findings, DESTINATION / "findings", files)
    for name, frame in grains.items():
        _write(frame, DESTINATION / "tables" / name, files)
    window = {k: ({line: str(day) for line, day in v.items()} if isinstance(v, dict) else str(v))
              for k, v in result["window"].items()}
    (DESTINATION / "findings.json").write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    markdown = cp6_markdown(findings, result["window"])
    (DESTINATION / "cp6_sanity.md").write_text(markdown, encoding="utf-8")
    report_path = ROOT / "analysis" / "reliability-findings.md"
    report_path.write_text(report.render(findings, result, export_dir), encoding="utf-8")
    files += ["tables/poll_slots.csv.gz", "tables/gaps.csv", "tables/days.csv",
              "findings.json", "manifest.json", "cp6_sanity.md"]
    (DESTINATION / "manifest.json").write_text(json.dumps({
        **provenance(export_dir, manifest), "window": window, "seed": SEED, "modelBootstrapReps": MODEL_REPS,
        "commuteBootstrapSeed": SEED + 1, "sectionEpisodeBootstrapSeed": SEED + 2,
        "noServiceBandBootstrapSeed": SEED + 3,
        "outputFiles": sorted(files), "report": {"path": str(report_path.relative_to(ROOT)),
                                                 "sha256": sha256(report_path)}}, indent=2), encoding="utf-8")
    print(markdown)


if __name__ == "__main__":
    main()
