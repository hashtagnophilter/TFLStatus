"""Checkpoint 4: run the Metropolitan section parser over every Met reason and report for review.

Run: .venv/bin/python -m analysis.cp4_section_check [--export DIR] [--until YYYY-MM-DD]
Writes analysis/output/sections/reason_parses.csv and analysis/output/cp4/{cp4_section_check.md,
cp4_section_check.json, review_sample.csv, unlocated_reasons.csv, aliases.csv, manifest.json}.
"""

import argparse
import json
from collections import Counter
from datetime import date
from pathlib import Path

import pandas as pd

from .clean import DISRUPTED, clean
from .load import OUTPUT, STATE, latest_export, load_export, provenance
from .met_sections import (ALL_SECTIONS, DISRUPTIVE, SECTION_NAMES, SECTIONS, STATION_SECTIONS, STATUS_SEVERITY,
                           describe, footprint, normalise, parse_reason, tier)

SEED = 20261127
SAMPLE = {"full": 25, "partial": 10, "unspecified": 10, "failed": 3, "good": 2}
TIER_ORDER = ["none", "any", "severe_or_worse", "no_service"]


def met_slots(result):
    slots = result["slots"]
    met = slots[(slots["line"] == "metropolitan") & slots["status"].notna()].copy()
    met["reason"] = met["reason"].fillna("")
    return met.reset_index(drop=True)


def parse_unique(met):
    """One parse per (reason, stored status) pair seen on a disrupted Met slot."""
    disrupted = met[met["disrupted"] & (met["reason"] != "")]
    pairs = disrupted.groupby(["reason", "status"]).size().rename("slots").reset_index()
    parsed = [parse_reason(r, s) for r, s in zip(pairs["reason"], pairs["status"])]
    pairs["parsed"] = parsed
    pairs["parse_status"] = [p.status for p in parsed]
    pairs["summary"] = [describe(p) for p in parsed]
    pairs["footprint"] = [footprint(p) for p in parsed]
    pairs["parsed_tier"] = [tier(p.worst) for p in parsed]
    pairs["stored_tier"] = pairs["status"].map(STATUS_SEVERITY).map(tier)
    pairs["line_tier"] = [max(a, b, key=TIER_ORDER.index) for a, b in zip(pairs["stored_tier"], pairs["parsed_tier"])]
    pairs["severities"] = [len({c.severity for c in p.clauses if c.severity in DISRUPTIVE}) for p in parsed]
    pairs["directional"] = [bool(p.directions) for p in parsed]
    pairs["cause_stations"] = [", ".join(p.cause_stations) for p in parsed]
    pairs["notes"] = ["; ".join(sorted({c.note for c in p.clauses if c.note})) for p in parsed]
    return pairs


def coverage(pairs):
    by = pairs.groupby("parse_status").agg(reasons=("reason", "size"), slots=("slots", "sum"))
    by["reasonShare"] = by["reasons"] / by["reasons"].sum()
    by["slotShare"] = by["slots"] / by["slots"].sum()
    return {k: {c: (round(float(v), 4) if "Share" in c else int(v)) for c, v in row.items()}
            for k, row in by.iterrows()}


def drift(met, pairs, rng_seed=SEED, examples=10):
    """Runs of the same stored status: how often the reason, and the parsed footprint, change."""
    lookup = {(r, s): f for r, s, f in zip(pairs["reason"], pairs["status"], pairs["footprint"])}
    summaries = {(r, s): d for r, s, d in zip(pairs["reason"], pairs["status"], pairs["summary"])}
    m = met.sort_values("slot").reset_index(drop=True)
    new_run = ((m["status"] != m["status"].shift()) | (m["slot"] != m["slot"].shift() + 1)
               | (m["service_date"] != m["service_date"].shift()))
    m["run"] = new_run.cumsum()
    m = m[m["disrupted"]]
    m["fp"] = [lookup.get((r, s)) for r, s in zip(m["reason"], m["status"])]
    runs = []
    for run_id, g in m.groupby("run"):
        known = g[g["reason"] != ""]
        reasons = known["reason"].drop_duplicates()
        fps = known["fp"].dropna().drop_duplicates()
        located = [f for f in fps if f]
        section_sets = {tuple(sorted({section for section, _, _ in fp})) for fp in fps}
        located_section_sets = {s for s in section_sets if s}
        runs.append({"run": run_id, "status": g["status"].iloc[0], "date": str(g["service_date"].iloc[0]),
                     "start": g["local_time"].iloc[0], "end": g["local_time"].iloc[-1], "slots": len(g),
                     "reasons": len(reasons), "footprints": len(fps),
                     "locatedFootprints": len(located), "sectionSets": len(section_sets),
                     "locatedSectionSets": len(located_section_sets)})
    runs = pd.DataFrame(runs)
    changed = runs[runs["footprints"] > 1]
    worked = []
    for run_id in changed.sample(n=min(examples, len(changed)), random_state=rng_seed).sort_values("date")["run"]:
        g = m[(m["run"] == run_id) & (m["reason"] != "")]
        steps, last = [], None
        for row in g.itertuples():
            if row.fp != last:
                steps.append({"time": row.local_time, "sections": summaries[(row.reason, row.status)],
                              "reason": row.reason})
                last = row.fp
        head = runs[runs["run"] == run_id].iloc[0]
        worked.append({"date": head["date"], "status": head["status"], "from": head["start"], "to": head["end"],
                       "steps": steps})
    return {
        "runs": len(runs), "slotsInRuns": int(runs["slots"].sum()),
        "runsWithReasonChange": int((runs["reasons"] > 1).sum()),
        "runsWithFootprintChange": int(len(changed)),
        "slotsInRunsWithFootprintChange": int(changed["slots"].sum()),
        "runsWithLocatedFootprintChange": int((runs["locatedFootprints"] > 1).sum()),
        "slotsInRunsWithLocatedFootprintChange": int(runs.loc[runs["locatedFootprints"] > 1, "slots"].sum()),
        "runsWithSectionSetChange": int((runs["sectionSets"] > 1).sum()),
        "runsWithLocatedSectionSetChange": int((runs["locatedSectionSets"] > 1).sum()),
        "byStatus": {s: {"runs": int(len(g)), "reasonChanged": int((g["reasons"] > 1).sum()),
                         "footprintChanged": int((g["footprints"] > 1).sum())}
                     for s, g in runs.groupby("status")},
        "examples": worked,
    }


def aliases(pairs):
    rows = Counter()
    reasons = Counter()
    for p, n in zip(pairs["parsed"], pairs["slots"]):
        for raw, canonical, note in set(p.aliases):
            rows[(raw, canonical, note)] += int(n)
            reasons[(raw, canonical, note)] += 1
    table = pd.DataFrame([{"spelling": r, "station": c, "note": n, "reasons": reasons[(r, c, n)], "slots": v}
                          for (r, c, n), v in rows.items()])
    table["variant"] = table["spelling"] != table["station"].map(normalise)
    return table.sort_values(["station", "slots"], ascending=[True, False]).reset_index(drop=True)


def review_sample(pairs):
    picks = []
    for status, n in SAMPLE.items():
        pool = pairs[pairs["parse_status"] == status]
        picks.append(pool.sample(n=min(n, len(pool)), random_state=SEED))
    short = sum(SAMPLE.values()) - sum(len(x) for x in picks)
    if short:  # top up from 'full' so the review always has 50 reasons
        rest = pairs[(pairs["parse_status"] == "full") & ~pairs.index.isin(picks[0].index)]
        picks.insert(1, rest.sample(n=min(short, len(rest)), random_state=SEED + 1))
    sample = pd.concat(picks).reset_index(drop=True)
    sample.insert(0, "id", [f"R{i + 1:02d}" for i in range(len(sample))])
    sample["directions"] = [", ".join(sorted(p.directions)) for p in sample["parsed"]]
    sample["reviewer_correct"] = ""
    sample["reviewer_sections"] = ""
    sample["reviewer_notes"] = ""
    return sample[["id", "parse_status", "status", "slots", "reason", "summary", "directions", "cause_stations",
                   "notes", "reviewer_correct", "reviewer_sections", "reviewer_notes"]]


GOLD = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "met_sections_gold.csv"
UNSTATED = "location not stated"
SHORT_NAMES = {SECTION_NAMES[k].split(" (")[0]: k for k in ALL_SECTIONS}


def read_summary(text):
    """Parse the describe() format back into ({section or UNSTATED: severity}, {directions})."""
    sections, directions = {}, set()
    for part in filter(None, (p.strip() for p in str(text).split(";"))):
        if part == "none" or part == "no disrupted section":
            continue
        name, _, value = (x.strip() for x in part.partition(":"))
        if name == "direction":
            directions |= set(value.split("/"))
        elif name == UNSTATED or name in SHORT_NAMES:
            sections[name] = value
        else:
            raise ValueError(f"Unknown section {name!r} in {text!r}")
    return sections, directions


def score(gold, predicted):
    """Precision/recall of sections (incl. 'location not stated'), severity and direction agreement, exact match."""
    tp = fp = fn = same_severity = same_direction = exact = 0
    for g_text, p_text in zip(gold, predicted):
        (g, gd), (p, pd_) = read_summary(g_text), read_summary(p_text)
        tp += len(g.keys() & p.keys())
        fp += len(p.keys() - g.keys())
        fn += len(g.keys() - p.keys())
        same_severity += sum(g[k] == p[k] for k in g.keys() & p.keys())
        same_direction += gd == pd_
        exact += (g, gd) == (p, pd_)
    n = len(gold)
    low, high = wilson(exact, n)
    return {"reasons": n, "exactMatch": round(exact / n, 4), "exactMatch95": [round(low, 4), round(high, 4)], "sectionPrecision": round(tp / max(1, tp + fp), 4),
            "sectionRecall": round(tp / max(1, tp + fn), 4), "severityAgreement": round(same_severity / max(1, tp), 4),
            "directionAgreement": round(same_direction / n, 4), "sectionsMatched": tp, "extraSections": fp,
            "missedSections": fn}


def wilson(k, n, z=1.96):
    """95% Wilson score interval for a proportion."""
    centre = (k / n + z * z / (2 * n)) / (1 + z * z / n)
    half = z * ((k / n) * (1 - k / n) / n + z * z / (4 * n * n)) ** 0.5 / (1 + z * z / n)
    return centre - half, centre + half


def gold_scores(path=GOLD):
    if not path.exists():
        return None
    gold = pd.read_csv(path, dtype=str, keep_default_na=False)
    now = [describe(parse_reason(r, s)) for r, s in zip(gold["reason"], gold["status"])]
    return {"atReview": score(gold["gold"], gold["parser_at_review"]), "current": score(gold["gold"], now),
            "reviewerCorrect": gold["reviewer_correct"].value_counts().to_dict(),
            "corrections": gold.loc[gold["reviewer_correct"] != "Y", ["id", "parser_at_review", "gold",
                                                                     "reviewer_notes"]].to_dict("records"),
            "stillDifferent": [i for i, g, n in zip(gold["id"], gold["gold"], now) if read_summary(g) != read_summary(n)]}


def summarise(met, pairs):
    disrupted = met[met["disrupted"]]
    no_reason = int((disrupted["reason"] == "").sum())
    located = pairs[pairs["parse_status"].isin(["full", "partial"])]["slots"].sum()
    tiers = pd.crosstab(pairs["stored_tier"], pairs["parsed_tier"], values=pairs["slots"], aggfunc="sum").fillna(0)
    tiers = tiers.reindex(index=TIER_ORDER, columns=TIER_ORDER, fill_value=0).astype(int)
    upgraded = sum(int(tiers.loc[a, b]) for a in TIER_ORDER for b in TIER_ORDER
                   if TIER_ORDER.index(b) > TIER_ORDER.index(a))
    downgraded = sum(int(tiers.loc[a, b]) for a in TIER_ORDER for b in TIER_ORDER
                     if TIER_ORDER.index(b) < TIER_ORDER.index(a))
    weighted = lambda mask: int(pairs.loc[mask, "slots"].sum())
    cause = Counter()
    for stations, n in zip(pairs["cause_stations"], pairs["slots"]):
        for s in filter(None, stations.split(", ")):
            cause[s] += int(n)
    section_slots = Counter()
    for p, n in zip(pairs["parsed"], pairs["slots"]):
        for s in p.sections:
            section_slots[s] += int(n)
    return {
        "metDays": int(met["service_date"].nunique()),
        "firstDay": str(met["service_date"].min()), "lastDay": str(met["service_date"].max()),
        "disruptedSlots": len(disrupted), "disruptedSlotsWithoutReason": no_reason,
        "uniqueReasonStatusPairs": len(pairs), "uniqueReasonTexts": int(pairs["reason"].nunique()),
        "coverage": coverage(pairs),
        "retainedForSectionAnalysis": {"slots": int(located),
                                       "share": round(float(located / max(1, len(disrupted))), 4)},
        "tierCrosstab": {a: {b: int(tiers.loc[a, b]) for b in TIER_ORDER} for a in TIER_ORDER},
        "tierUpgradedSlots": upgraded, "tierDowngradedSlots": downgraded,
        "slotsByTier": {name: {k: int(pairs.loc[pairs[col].map(TIER_ORDER.index) >= TIER_ORDER.index(name), "slots"].sum())
                               for k, col in (("stored", "stored_tier"), ("parsed", "parsed_tier"),
                                              ("lineTier", "line_tier"))} for name in TIER_ORDER[1:]},
        "multiSeveritySlots": weighted(pairs["severities"] > 1),
        "directionalSlots": weighted(pairs["directional"]),
        "slotsWithNotes": weighted(pairs["notes"] != ""),
        "notes": {n: int(g["slots"].sum()) for n, g in pairs[pairs["notes"] != ""].groupby("notes")},
        "causeStations": dict(cause.most_common(20)),
        "slotsBySection": {s: section_slots.get(s, 0) for s in ALL_SECTIONS},
        "drift": drift(met, pairs),
        "gold": gold_scores(),
    }


def _pct(x):
    return f"{100 * x:.1f}%"


def to_markdown(s, alias_table, unlocated, sample):
    out = ["# CP4 Metropolitan section parser review", "",
           f"Met service days {s['firstDay']} to {s['lastDay']} ({s['metDays']} days). Disrupted slots: "
           f"{s['disruptedSlots']:,} ({s['disruptedSlotsWithoutReason']} without reason text, because the reason "
           f"changed across a filled gap). Unique reason texts: {s['uniqueReasonTexts']:,}.", "",
           "## Station graph (check this)", "| Section | Stations, in order |", "|---|---|"]
    out += [f"| {SECTION_NAMES[k]} | {' - '.join(v)} |" for k, v in SECTIONS.items()]
    junctions = sorted(st for st, secs in STATION_SECTIONS.items() if len(secs) > 1)
    out += ["", f"Junctions: {', '.join(junctions)}. The line is a tree, so every pair of stations has exactly "
                "one route; 'ambiguous routes' can only come from a station named on its own at a junction.",
            "West Hampstead, Kilburn, Willesden Green, Dollis Hill and Neasden are served by the Jubilee line; "
            "Met trains run through without stopping. They are included so causes there map to the inner trunk.",
            "", "## Parse coverage", "| Parse status | Unique reasons | Share | Disrupted slots | Share |",
            "|---|---|---|---|---|"]
    for k in ("full", "partial", "unspecified", "failed", "good"):
        c = s["coverage"].get(k, {"reasons": 0, "reasonShare": 0, "slots": 0, "slotShare": 0})
        out.append(f"| {k} | {c['reasons']:,} | {_pct(c['reasonShare'])} | {c['slots']:,} | {_pct(c['slotShare'])} |")
    r = s["retainedForSectionAnalysis"]
    out += ["", "- full: every disruptive clause has a location. partial: some do. unspecified: none do "
                "(e.g. 'Severe delays due to train cancellations'). failed: no readable disruptive clause. "
                "good: text describes good service while the stored status is disrupted.",
            f"- Retained in the primary section analysis (full + partial): {r['slots']:,} slots "
            f"({_pct(r['share'])} of disrupted slots). Unspecified-location time is reported as 'location not "
            "stated' and treated as whole-line only in the sensitivity analysis.",
            f"- Readings that needed a rule beyond the plain grammar: {s['slotsWithNotes']:,} slots"]
    out += [f"  - {k}: {v:,}" for k, v in s["notes"].items()]

    out += ["", "## Severity tier: stored status vs parsed text (disrupted slots)",
            "| Stored \\ Parsed | " + " | ".join(TIER_ORDER) + " |", "|---" * (len(TIER_ORDER) + 1) + "|"]
    for a in TIER_ORDER:
        out.append(f"| {a} | " + " | ".join(f"{s['tierCrosstab'][a][b]:,}" for b in TIER_ORDER) + " |")
    out += [f"- Parsed text is worse than the stored status on {s['tierUpgradedSlots']:,} slots and milder on "
            f"{s['tierDowngradedSlots']:,}. 'none' in the parsed column means the text has no readable severity.",
            "- Line-level tier used from now on = the worse of the stored status and the parsed text "
            "(section-level results use the parsed text only).", "",
            "| Tier reached | Stored status | Parsed text | Line tier (worse of both) |", "|---|---|---|---|"]
    out += [f"| {k} | {v['stored']:,} | {v['parsed']:,} | {v['lineTier']:,} |" for k, v in s["slotsByTier"].items()]
    out += [
            f"- Slots whose text carries two or more different severities (TfL's second status is only in the "
            f"text): {s['multiSeveritySlots']:,}",
            f"- Slots with a direction-only clause (e.g. 'southbound only'): {s['directionalSlots']:,}"]

    out += ["", "## Disrupted slots by section (located clauses only)", "| Section | Slots |", "|---|---|"]
    out += [f"| {SECTION_NAMES[k]} | {v:,} |" for k, v in s["slotsBySection"].items()]

    d = s["drift"]
    out += ["", "## Does the location change while the status stays the same?",
            f"- Runs of one unchanged disrupted status: {d['runs']:,} ({d['slotsInRuns']:,} slots)",
            f"- Runs where the reason text changed: {d['runsWithReasonChange']:,}",
            f"- Runs where the parsed sections changed: {d['runsWithFootprintChange']:,} "
            f"({d['slotsInRunsWithFootprintChange']:,} slots). The delay tables keep only the first reason, so "
            "they miss all of these changes.",
            f"- Of these, runs where one named location changed to a different named location (ignoring switches "
            f"to or from 'location not stated'): {d['runsWithLocatedFootprintChange']:,} "
            f"({d['slotsInRunsWithLocatedFootprintChange']:,} slots)", "", "| Status | Runs | Reason changed | Sections changed |",
            "|---|---|---|---|"]
    out += [f"| {k} | {v['runs']:,} | {v['reasonChanged']:,} | {v['footprintChanged']:,} |"
            for k, v in d["byStatus"].items()]
    out += ["", "### 10 worked examples (random, seed %d)" % SEED]
    for i, e in enumerate(d["examples"], 1):
        out.append(f"{i}. **{e['date']} {e['from']}-{e['to']}, {e['status']}**")
        out += [f"   - {st['time']}: {st['sections']}" for st in e["steps"]]

    out += ["", "## Station spellings read as a different form (aliases)", "| Spelling | Read as | Reasons | Slots | Note |",
            "|---|---|---|---|---|"]
    variants = alias_table[alias_table["variant"] | (alias_table["note"] != "")]
    out += [f"| {r.spelling} | {r.station} | {r.reasons} | {r.slots:,} | {r.note} |" for r in variants.itertuples()]
    out += ["", "## Stated cause locations (top 20, slots)", ", ".join(f"{k} {v:,}" for k, v in s["causeStations"].items())]

    out += ["", "## Reasons without a location (failed, good, and top 25 unspecified)",
            "Full list: `analysis/output/cp4/unlocated_reasons.csv`.", "", "| Status | Stored | Slots | Reason |",
            "|---|---|---|---|"]
    shown = pd.concat([unlocated[unlocated["parse_status"] != "unspecified"],
                       unlocated[unlocated["parse_status"] == "unspecified"].head(25)])
    out += [f"| {r.parse_status} | {r.status} | {r.slots} | {r.reason[:160]} |" for r in shown.itertuples()]

    g = s.get("gold")
    if g:
        out += ["", "## Accuracy against the reviewed reference set (gold set)",
                f"Reviewer verdicts: {g['reviewerCorrect']}. Reference file: `tests/fixtures/met_sections_gold.csv`.", "",
                "| Measure | Parser as reviewed | Parser now |", "|---|---|---|"]
        labels = {"exactMatch": "Whole reason exactly right", "sectionPrecision": "Sections named that were right",
                  "sectionRecall": "Right sections that were found", "severityAgreement": "Severity right (matched sections)",
                  "directionAgreement": "Direction right"}
        out += [f"| {v} | {_pct(g['atReview'][k])} | {_pct(g['current'][k])} |" for k, v in labels.items()]
        out += [f"- Correction {c['id']}: parser said '{c['parser_at_review']}'; reviewer: '{c['gold']}' "
                f"({c['reviewer_notes']})" for c in g["corrections"]]
        lo, hi = g["atReview"]["exactMatch95"]
        out.append(f"- With only {g['atReview']['reasons']} reasons, the 95% range for 'exactly right' (as reviewed) is "
                   f"{_pct(lo)} to {_pct(hi)}. The sample has one row per unique message, stratified by parse status, "
                   "so it is not weighted by how long each message was shown.")
        out.append(f"- Reasons where the current parser still differs from the reference: "
                   f"{', '.join(g['stillDifferent']) or 'none'}")
        out.append("- 'Location not stated' counts as its own section in these scores. The parser was fixed after "
                   "review only for the corrected reason, so 'Parser now' is not an independent test; "
                   "'Parser as reviewed' is the honest accuracy figure.")

    out += ["", "## Review sample: 50 reasons (fill in `analysis/output/cp4/review_sample.csv`)",
            "| ID | Parse | Stored | Slots | Reason | Parsed |", "|---|---|---|---|---|---|"]
    out += [f"| {r.id} | {r.parse_status} | {r.status} | {r.slots} | {r.reason[:200]} | {r.summary}"
            f"{' [' + r.notes + ']' if r.notes else ''} |" for r in sample.itertuples()]
    return "\n".join(out) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--export", type=Path, help="Export directory (default: latest in .analysis-data)")
    parser.add_argument("--until", type=date.fromisoformat, help="Last service day (default: last complete day)")
    args = parser.parse_args()
    export_dir = (args.export or latest_export()).resolve()
    manifest, tables = load_export(export_dir)
    result = clean(tables[STATE], args.until)
    met = met_slots(result)
    pairs = parse_unique(met)
    summary = summarise(met, pairs)
    alias_table = aliases(pairs)
    unlocated = pairs[pairs["parse_status"].isin(["unspecified", "failed", "good"])].sort_values(
        ["parse_status", "slots"], ascending=[True, False])
    sample = review_sample(pairs)

    sections_dir, destination = OUTPUT / "sections", OUTPUT / "cp4"
    sections_dir.mkdir(parents=True, exist_ok=True)
    destination.mkdir(parents=True, exist_ok=True)
    columns = ["reason", "status", "slots", "parse_status", "summary", "footprint", "parsed_tier", "stored_tier", "line_tier",
               "cause_stations", "notes"]
    pairs[columns].to_csv(sections_dir / "reason_parses.csv", index=False)
    unlocated[["parse_status", "status", "slots", "reason", "cause_stations"]].to_csv(
        destination / "unlocated_reasons.csv", index=False)
    alias_table.to_csv(destination / "aliases.csv", index=False)
    review_file = destination / "review_sample.csv"
    if review_file.exists() and pd.read_csv(review_file, dtype=str).get("reviewer_correct", pd.Series()).notna().any():
        print(f"Kept reviewed {review_file} (delete it to draw a new sample)")
    else:
        sample.to_csv(review_file, index=False)
    (destination / "cp4_section_check.json").write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    (destination / "manifest.json").write_text(json.dumps({
        **provenance(export_dir, manifest), "window": {"first": summary["firstDay"], "last": summary["lastDay"]},
        "seed": SEED}, indent=2), encoding="utf-8")
    markdown = to_markdown(summary, alias_table, unlocated, sample)
    (destination / "cp4_section_check.md").write_text(markdown, encoding="utf-8")
    print(markdown)


if __name__ == "__main__":
    main()
