"""Checkpoint 3: run the cleaning rules on the full export and report the cleaning ledger.

Run: .venv/bin/python -m analysis.cp3_cleaning_check [--export DIR] [--until YYYY-MM-DD]
Writes analysis/output/clean/{poll_slots.csv.gz,gaps.csv,days.csv} and
analysis/output/cp3/{cp3_cleaning_check.json,cp3_cleaning_check.md,manifest.json}.
"""

import argparse
import json
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from .clean import (DISRUPTED, LEDGER_STEPS, MAX_FILL_SLOTS, apply_policy, clean, load_polls, select_polls,
                    taxonomy)
from .load import LINES, OUTPUT, ROOT, STATE, latest_export, load_export, provenance

SNAPSHOT = ROOT / ".dashboard-output" / "snapshot.json"
SEED = 20261127
DECISIONS = ("filled", "missing_short_disagree", "missing_long", "missing_day_edge", "missing_whole_day")
LENGTH_BINS = [0, 8, 30, 60, 180, 1198, 1200]
LENGTH_LABELS = ["2-8 min", "10-30 min", "32-60 min", "1-3 hours", "over 3 hours", "whole day"]


def disrupted_share(status, slots):
    cats = status.map(taxonomy)
    result = {}
    for line in LINES:
        own = cats[slots["line"] == line]
        open_ = own[~own.isin(["missing", "service_closed"])]
        result[line] = round(float(open_.isin(DISRUPTED).mean()), 5) if len(open_) else None
    return result


def slot_rule_check(state_rows, window, snapshot):
    """Compare nearest-slot filing (used here) with the dashboard's round-down rule.

    The round-down rule must still reproduce snapshot.json exactly, so CP2 stays valid.
    """
    nearest, floor = load_polls(state_rows, "nearest"), load_polls(state_rows, "floor")
    kept_n, ledger_n = select_polls(nearest, window)
    kept_f, ledger_f = select_polls(floor, window)
    moved = nearest["is_poll"] & (nearest["slot"] != floor["slot"])
    early = (floor.loc[moved, "slot"] + 1) * 120 - floor.loc[moved, "ts"].dt.tz_localize(None).astype(
        "datetime64[us]").astype("int64") / 1e6
    published = {(r["line"], r["date"]): r["observed"] for r in snapshot["daily"]}
    mine = kept_f.groupby(["line", "service_date"]).size()
    mine = {(l, d.isoformat()): int(n) for (l, d), n in mine.items()}
    shared = mine.keys() & published.keys()
    return {
        "pollsFiledInNextSlot": int(moved.sum()),
        "shareOfPolls": round(float(moved.sum() / nearest["is_poll"].sum()), 4),
        "maxSecondsEarly": round(float(early.max()), 3) if len(early) else None,
        "byLine": {line: {"roundDownObserved": ledger_f[line]["observedSlots"],
                          "roundDownDuplicates": ledger_f[line].get("duplicate in two-minute slot", 0),
                          "nearestObserved": ledger_n[line]["observedSlots"],
                          "nearestDuplicates": ledger_n[line].get("duplicate in two-minute slot", 0)}
                   for line in LINES},
        "roundDownVsSnapshot": {
            "lineDaysCompared": len(shared),
            "observedMismatches": sum(mine[k] != published[k] for k in shared),
            "lineDaysOnlyInSnapshot": sorted(f"{l} {d}" for l, d in published.keys() - mine.keys()),
        },
    }


def summarise(result, snapshot):
    slots, gaps, days, window = result["slots"], result["gaps"], result["days"], result["window"]
    out = {"window": {"firstCompleteDay": {k: v.isoformat() for k, v in window["first"].items()},
                      "sharedFirstDay": window["sharedFirst"].isoformat(),
                      "lastCompleteDay": window["last"].isoformat(),
                      "latestPollInExport": window["latestPoll"].isoformat(),
                      "maxFillSlots": MAX_FILL_SLOTS},
           "ledger": result["ledger"]}

    outcome = {}
    for line in LINES:
        own = slots[slots["line"] == line]
        counts = own["imputation_status"].value_counts()
        long_scope = gaps[(gaps["line"] == line) & (gaps["decision"] == "missing_long")]
        outcome[line] = {
            "days": int(own["service_date"].nunique()), "expectedSlots": len(own),
            "observed": int(counts.get("observed", 0)),
            **{d: int(counts.get(d, 0)) for d in DECISIONS},
            "usableShare": round(float(own["status"].notna().mean()), 4),
            "observedShare": round(float(own["observed"].mean()), 4),
            "longMissingSlotsByScope": {k: int(v) for k, v in
                                        long_scope.groupby("scope")["missing_slots"].sum().items()},
        }
    out["slotOutcomes"] = outcome
    caused = gaps[gaps["known_cause"] != ""]
    out["knownCauses"] = {f"{c}|{l}": {"gaps": int(len(g)), "slots": int(g["missing_slots"].sum())}
                          for (c, l), g in caused.groupby(["known_cause", "line"])}

    month = pd.to_datetime(slots["service_date"]).dt.strftime("%Y-%m")
    monthly = slots.assign(month=month, usable=slots["status"].notna()).groupby(["month", "line"]).agg(
        usable=("usable", "mean"), observed=("observed", "mean"), slots=("slot", "size"))
    out["monthly"] = {f"{m}|{l}": {k: round(float(v), 4) for k, v in row.items()}
                      for (m, l), row in monthly.iterrows()}

    gaps = gaps.assign(length_bin=pd.cut(gaps["missing_minutes"], LENGTH_BINS, labels=LENGTH_LABELS))
    out["gapLengths"] = {line: {str(b): {"gaps": int(len(g)), "slots": int(g["missing_slots"].sum())}
                                for b, g in gaps[gaps["line"] == line].groupby("length_bin", observed=False)}
                         for line in LINES}

    bounded = gaps[gaps["left_status"].notna() & gaps["right_status"].notna()]
    slot_rule = bounded["missing_slots"] <= MAX_FILL_SLOTS
    poll_rule = bounded["poll_to_poll_minutes"] <= 10
    agree = bounded["left_status"] == bounded["right_status"]
    out["tenMinuteDefinition"] = {
        "boundedGaps": len(bounded),
        "shortBySlotsOnly": int((slot_rule & ~poll_rule).sum()),
        "shortByPollTimeOnly": int((~slot_rule & poll_rule).sum()),
        "fillDecisionWouldChange": int(((slot_rule != poll_rule) & agree).sum()),
        "slotsAffected": int(bounded.loc[(slot_rule != poll_rule) & agree, "missing_slots"].sum()),
        "examples": bounded.loc[slot_rule != poll_rule, ["gap_id", "missing_slots", "poll_to_poll_minutes"]]
        .head(5).to_dict("records"),
    }

    filled = gaps[gaps["decision"] == "filled"]
    filled_slots = slots[slots["imputation_status"] == "filled"]
    out["filled"] = {
        "gaps": len(filled), "slots": int(filled["missing_slots"].sum()),
        "byStatus": {k: int(v) for k, v in filled.groupby("left_status")["missing_slots"].sum().items()},
        "slotsWithReasonCarried": int((filled_slots["reason_imputation"] == "carried").sum()),
        "slotsWithReasonChangedAcrossGap": int((filled_slots["reason_imputation"] == "reason_changed").sum()),
    }
    disagree = gaps[gaps["decision"] == "missing_short_disagree"]
    out["disagreements"] = {
        "gaps": len(disagree), "slots": int(disagree["missing_slots"].sum()),
        "byLine": {k: int(v) for k, v in disagree["line"].value_counts().items()},
        "transitions": [{"from": a, "to": b, "gaps": int(n)} for (a, b), n in
                        disagree.groupby(["left_status", "right_status"]).size().sort_values(ascending=False).items()],
    }
    sample = filled.sample(n=min(10, len(filled)), random_state=SEED).sort_values("gap_id")
    out["spotCheckFilled"] = [_gap_record(g) for g in sample.to_dict("records")]
    out["longestGaps"] = {line: _gap_record(gaps[gaps["line"] == line].sort_values(
        ["missing_slots", "gap_id"], ascending=[False, True]).iloc[0].to_dict()) for line in LINES}
    longest_partial = gaps[gaps["decision"] != "missing_whole_day"]
    out["longestGapsWithinADay"] = {line: _gap_record(longest_partial[longest_partial["line"] == line]
                                                      .sort_values(["missing_slots", "gap_id"], ascending=[False, True])
                                                      .iloc[0].to_dict()) for line in LINES}

    band = slots.groupby(["line", "time_band"]).agg(observed=("observed", "mean"),
                                                    usable=("status", lambda s: s.notna().mean()))
    out["missingByTimeBand"] = {f"{l}|{b}": {"missingAfterFill": round(1 - float(r["usable"]), 4),
                                             "missingBeforeFill": round(1 - float(r["observed"]), 4)}
                                for (l, b), r in band.iterrows()}
    out["taxonomy"] = {line: {k: int(v) for k, v in slots.loc[slots["line"] == line, "category"]
                              .value_counts().items()} for line in LINES}

    raw_only = slots["status"].where(slots["observed"])
    out["fillEffectOnDisruptedShare"] = {
        "observedOnly": disrupted_share(raw_only, slots),
        "primary": disrupted_share(apply_policy(slots, result["gaps"], "primary"), slots),
        **{policy: disrupted_share(apply_policy(slots, result["gaps"], policy), slots)
           for policy in ("locf", "nocb", "midpoint")},
    }

    low = days[days["low_coverage"]]
    out["lowCoverageDays"] = [{"line": r.line, "date": r.service_date.isoformat(), "weekday": r.weekday,
                               "observed": int(r.observed), "bankHoliday": bool(r.bank_holiday)}
                              for r in low.itertuples()]
    out["bankHolidayCoverage"] = [{"line": r.line, "date": r.service_date.isoformat(),
                                   "observedShare": round(float(r.observed_share), 3)}
                                  for r in days[days["bank_holiday"]].itertuples()]

    return out


def _gap_record(gap):
    def fmt(ts):
        return None if ts is None or pd.isna(ts) else pd.Timestamp(ts).tz_convert("Europe/London").strftime("%H:%M:%S")
    return {"gapId": gap["gap_id"], "line": gap["line"], "date": str(gap["service_date"]),
            "from": gap["from_local"], "to": gap["to_local"], "missingSlots": int(gap["missing_slots"]),
            "decision": gap["decision"], "scope": gap["scope"],
            "before": f"{gap['left_status']} at {fmt(gap['left_ts'])}" if gap["left_status"] else None,
            "after": f"{gap['right_status']} at {fmt(gap['right_ts'])}" if gap["right_status"] else None,
            "sameReason": (gap["left_reason"] == gap["right_reason"]) if gap["left_status"] and gap["right_status"] else None}


def _pct(x):
    return "n/a" if x is None else f"{100 * x:.1f}%"


def to_markdown(s):
    w = s["window"]
    out = ["# CP3 cleaning ledger", "",
           "## Analysis window (from the full export)",
           f"- Latest poll in export: {w['latestPollInExport']}; last complete service day: "
           f"**{w['lastCompleteDay']}**",
           "- First complete service day: " + ", ".join(f"{k} {v}" for k, v in w["firstCompleteDay"].items()),
           f"- Shared dates for line comparisons start {w['sharedFirstDay']}",
           f"- Gap rule: fill only runs of at most {w['maxFillSlots']} missing slots (polls either side at most "
           "10 minutes apart on the slot grid), on the same service day, with the same status either side.", "",
           "## Ledger: where every raw row went", "| Step | " + " | ".join(LINES) + " |",
           "|---" * (len(LINES) + 1) + "|"]
    for step in ("rawRows", *[x for x in LEDGER_STEPS if x != "other partition"], "observedSlots", "accountedFor"):
        out.append(f"| {step} | " + " | ".join(
            f"{s['ledger'][l].get(step, 0):,}" if step != "accountedFor" else str(s["ledger"][l][step])
            for l in LINES) + " |")

    out += ["", "## Slot outcomes (expected = 600 per service day)",
            "| Line | Days | Expected | Observed | Filled | Short gap, statuses differ | Long gap | "
            "Start/end of day | Whole day | Usable after fill | Observed before fill |",
            "|---|---|---|---|---|---|---|---|---|---|---|"]
    for line, o in s["slotOutcomes"].items():
        out.append(f"| {line} | {o['days']} | {o['expectedSlots']:,} | {o['observed']:,} | {o['filled']:,} | "
                   f"{o['missing_short_disagree']:,} | {o['missing_long']:,} | {o['missing_day_edge']:,} | "
                   f"{o['missing_whole_day']:,} | {_pct(o['usableShare'])} | {_pct(o['observedShare'])} |")
    out += ["", "Long-gap missing slots by whether other lines were missing too:"]
    for line, o in s["slotOutcomes"].items():
        out.append(f"- {line}: " + ", ".join(f"{k} {v:,}" for k, v in o["longMissingSlotsByScope"].items()))

    out += ["", "Gaps with a known cause (from the monitor code history):"]
    out += [f"- {k.split('|')[1]}: {v['gaps']} gaps, {v['slots']:,} slots - {k.split('|')[0]}"
            for k, v in s["knownCauses"].items()] or ["- none"]

    months = sorted({k.split("|")[0] for k in s["monthly"]})
    out += ["", "## Usable share by month (after fill; observed before fill in brackets)",
            "| Month | " + " | ".join(LINES) + " |", "|---" * (len(LINES) + 1) + "|"]
    for m in months:
        cells = []
        for line in LINES:
            v = s["monthly"].get(f"{m}|{line}")
            cells.append(f"{_pct(v['usable'])} ({_pct(v['observed'])})" if v else "-")
        out.append(f"| {m} | " + " | ".join(cells) + " |")

    out += ["", "## Gap lengths (number of gaps / missing slots)", "| Length | " + " | ".join(LINES) + " |",
            "|---" * (len(LINES) + 1) + "|"]
    for label in LENGTH_LABELS:
        out.append(f"| {label} | " + " | ".join(
            f"{s['gapLengths'][l][label]['gaps']:,} / {s['gapLengths'][l][label]['slots']:,}" for l in LINES) + " |")

    t = s["tenMinuteDefinition"]
    out += ["", "## What \"10 minutes\" means (tested)",
            f"- Gaps with a poll on both sides: {t['boundedGaps']:,}",
            f"- Short on the slot grid but over 10 minutes poll-to-poll: {t['shortBySlotsOnly']:,}",
            f"- Short poll-to-poll but over 4 slots on the grid: {t['shortByPollTimeOnly']:,}",
            f"- Fill decisions that would change between definitions: {t['fillDecisionWouldChange']:,} gaps, "
            f"{t['slotsAffected']:,} slots"]

    f = s["filled"]
    out += ["", "## Filled gaps",
            f"- {f['gaps']:,} gaps, {f['slots']:,} slots filled. By status: "
            + ", ".join(f"{k} {v:,}" for k, v in f["byStatus"].items()),
            f"- Reason text the same either side (carried): {f['slotsWithReasonCarried']:,} slots; reason "
            f"text changed across the gap (status filled, reason left blank): "
            f"{f['slotsWithReasonChangedAcrossGap']:,} slots", "",
            "### Spot check: 10 random filled gaps (seed %d)" % SEED,
            "| Gap | Missing | Before | After | Same reason |", "|---|---|---|---|---|"]
    for g in s["spotCheckFilled"]:
        out.append(f"| {g['line']} {g['date']} {g['from']}-{g['to']} | {g['missingSlots']} | {g['before']} | "
                   f"{g['after']} | {g['sameReason']} |")

    d = s["disagreements"]
    out += ["", "## Short gaps where the status changed (left missing)",
            f"- {d['gaps']:,} gaps, {d['slots']:,} slots. By line: "
            + ", ".join(f"{k} {v}" for k, v in d["byLine"].items()),
            "- Every example is listed in `analysis/output/clean/gaps.csv` (decision = "
            "missing_short_disagree). Transitions:", "", "| Before | After | Gaps |", "|---|---|---|"]
    out += [f"| {t['from']} | {t['to']} | {t['gaps']} |" for t in d["transitions"]]

    out += ["", "## Longest gaps", "| Line | Longest overall | Longest within a day (not whole day) |",
            "|---|---|---|"]
    for line in LINES:
        a, b = s["longestGaps"][line], s["longestGapsWithinADay"][line]
        out.append(f"| {line} | {a['date']} {a['from']}-{a['to']}, {a['missingSlots']} slots, {a['scope']} | "
                   f"{b['date']} {b['from']}-{b['to']}, {b['missingSlots']} slots, {b['scope']}; "
                   f"before: {b['before']}; after: {b['after']} |")

    out += ["", "## Missing share by time band (after fill; before fill in brackets)",
            "| Line | Morning peak | Evening peak | Off-peak |", "|---|---|---|---|"]
    for line in LINES:
        cells = [s["missingByTimeBand"][f"{line}|{b}"] for b in ("am_peak", "pm_peak", "off_peak")]
        out.append(f"| {line} | " + " | ".join(
            f"{_pct(c['missingAfterFill'])} ({_pct(c['missingBeforeFill'])})" for c in cells) + " |")

    out += ["", "## Status taxonomy (observed + filled slots)"]
    for line, counts in s["taxonomy"].items():
        out.append(f"- {line}: " + ", ".join(f"{k} {v:,}" for k, v in counts.items()))

    e = s["fillEffectOnDisruptedShare"]
    out += ["", "## Does gap filling change the disruption share? (disrupted / open slots)",
            "| Line | Observed only | Primary fill | Also fill differing: before | after | midpoint |",
            "|---|---|---|---|---|---|"]
    for line in LINES:
        out.append(f"| {line} | " + " | ".join(_pct(e[p][line]) for p in
                                               ("observedOnly", "primary", "locf", "nocb", "midpoint")) + " |")

    out += ["", "## Days under 50% observed", "| Line | Date | Day | Observed slots | Bank holiday |",
            "|---|---|---|---|---|"]
    out += [f"| {d['line']} | {d['date']} | {d['weekday']} | {d['observed']} | {d['bankHoliday']} |"
            for d in s["lowCoverageDays"]]
    out += ["", "Bank-holiday coverage: " + ", ".join(
        f"{b['line']} {b['date']} {_pct(b['observedShare'])}" for b in s["bankHolidayCoverage"])]

    r = s["slotRule"]
    c = r["roundDownVsSnapshot"]
    out += ["", "## Which slot does a poll belong to? (nearest vs the dashboard's round-down)",
            f"- {r['pollsFiledInNextSlot']:,} polls ({_pct(r['shareOfPolls'])}) arrived just before the even minute "
            f"(at most {r['maxSecondsEarly']} s early). Rounding down files them in the previous slot, which "
            "creates a false duplicate there and a false gap in their own slot. This analysis files each poll "
            "in its nearest slot.",
            "| Line | Round-down: observed / duplicates | Nearest: observed / duplicates |", "|---|---|---|"]
    out += [f"| {l} | {v['roundDownObserved']:,} / {v['roundDownDuplicates']:,} | "
            f"{v['nearestObserved']:,} / {v['nearestDuplicates']:,} |" for l, v in r["byLine"].items()]
    out += ["", "### Cross-check: the round-down rule still reproduces snapshot.json",
            f"- Line-days compared: {c['lineDaysCompared']:,}; observed-count mismatches: {c['observedMismatches']}",
            f"- In snapshot but not the analysis (partial first days): {c['lineDaysOnlyInSnapshot']}"]
    return "\n".join(out) + "\n"


def write_outputs(result, destination, extra_slot_columns=()):
    destination.mkdir(parents=True, exist_ok=True)
    slots = result["slots"]
    columns = ["line", "service_date", "slot_start", "local_time", "hour", "time_band", "status", "category",
               "severity", "reason", "imputation_status", "reason_imputation", "gap_id", "ts"]
    columns += list(extra_slot_columns)
    slots[columns].rename(columns={"ts": "source_timestamp"}).to_csv(
        destination / "poll_slots.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})
    result["gaps"].to_csv(destination / "gaps.csv", index=False)
    result["days"].to_csv(destination / "days.csv", index=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--export", type=Path, help="Export directory (default: latest in .analysis-data)")
    parser.add_argument("--until", type=date.fromisoformat, help="Last service day (default: last complete day)")
    args = parser.parse_args()
    export_dir = (args.export or latest_export()).resolve()
    manifest, tables = load_export(export_dir)
    result = clean(tables[STATE], args.until)
    snapshot = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    summary = summarise(result, snapshot)
    summary["slotRule"] = slot_rule_check(tables[STATE], result["window"], snapshot)
    write_outputs(result, OUTPUT / "clean")
    destination = OUTPUT / "cp3"
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "cp3_cleaning_check.json").write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    (destination / "manifest.json").write_text(json.dumps({
        **provenance(export_dir, manifest), "window": summary["window"], "seed": SEED}, indent=2), encoding="utf-8")
    markdown = to_markdown(summary)
    (destination / "cp3_cleaning_check.md").write_text(markdown, encoding="utf-8")
    print(markdown)


if __name__ == "__main__":
    main()
