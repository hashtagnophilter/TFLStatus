"""Data-quality analysis (story 11): coverage, gaps, outages, missingness tests and the H&C diagnosis."""

import numpy as np
import pandas as pd
from statsmodels.stats.contingency_tables import StratifiedTable

from .clean import BANK_HOLIDAYS, MAX_GAP_MINUTES, SLOTS_PER_DAY, load_polls, select_polls
from .panels import COMPARED, add_calendar

LENGTH_BINS = [0, 10, 30, 60, 180, 2398, 2400]
LENGTH_LABELS = ["up to 10 min", "12-30 min", "32-60 min", "1-3 hours", "over 3 hours", "whole day"]
MISSING = ("missing_short_disagree", "missing_long", "missing_day_edge", "missing_whole_day")


def slot_rule_comparison(state_rows, result):
    """Compare nearest-slot and dashboard-style floor filing on the same analysis window."""
    _, floor = select_polls(load_polls(state_rows, slot_rule="floor"), result["window"])
    rows = []
    for line, nearest in result["ledger"].items():
        rows.append({"line": line, "nearest_duplicates": nearest.get("duplicate in two-minute slot", 0),
                     "floor_duplicates": floor[line].get("duplicate in two-minute slot", 0),
                     "nearest_observed": nearest["observedSlots"], "floor_observed": floor[line]["observedSlots"]})
    return pd.DataFrame(rows)


def status_quality(slots, window):
    """Make every status category and the treatment of nonstandard states visible."""
    categories = ("good", "minor_delays", "severe_delays", "part_suspended", "suspended",
                  "part_closure", "planned_closure", "special_or_reduced", "service_closed", "unknown", "missing")
    if slots["category"].isna().any():
        raise ValueError("Null status category")
    unexpected = set(slots["category"]) - set(categories)
    if unexpected:
        raise ValueError(f"Unreported status categories: {sorted(unexpected)}")
    counts = slots.groupby(["line", "category"]).size().unstack(fill_value=0)
    counts = counts.reindex(columns=categories, fill_value=0).reset_index()
    usable = slots["imputation_status"].isin(("observed", "filled"))
    special = slots[usable & slots["category"].eq("special_or_reduced")]
    reason = special["reason"].fillna("")
    strike_mentions = reason.str.contains(r"\b(?:strike|industrial action)\b", case=False)
    planned_strike = reason.str.contains(r"\bplanning to take strike action\b", case=False)
    no_service = reason.str.contains(r"\bno service\b", case=False)
    shared = slots[slots["line"].isin(COMPARED) & (slots["service_date"] >= window["sharedFirst"])]
    rows = []
    for line, g in shared.groupby("line"):
        eligible = g["imputation_status"].isin(("observed", "filled")) & ~g["excluded"]
        unusual = eligible & g["category"].isin(("special_or_reduced", "service_closed", "unknown"))
        unusual_excluded = (g["imputation_status"].isin(("observed", "filled")) & g["excluded"]
                            & g["category"].isin(("special_or_reduced", "service_closed", "unknown")))
        denominator, removed = int(eligible.sum()), int(unusual.sum())
        numerator = int((eligible & g["core"]).sum())
        unusual_core = int((unusual & g["core"]).sum())
        rows.append({"line": line, "core_slots": numerator, "eligible_slots": denominator,
                     "nonstandard_slots": removed, "nonstandard_core_slots": unusual_core,
                     "nonstandard_excluded_slots": int(unusual_excluded.sum()),
                     "primary": numerator / denominator if denominator else np.nan,
                     "excluding_nonstandard": (numerator - unusual_core) / (denominator - removed)
                     if denominator > removed else np.nan,
                     "all_nonstandard_disrupted": (numerator + removed - unusual_core) / denominator
                     if denominator else np.nan})
    return {"categories": counts, "specialOrReducedSlots": int(len(special)),
            "specialOrReducedMentionStrike": int(strike_mentions.sum()),
            "specialOrReducedPlanningStrike": int(planned_strike.sum()),
            "specialOrReducedNonStrikeNoService": int((no_service & ~strike_mentions).sum()),
            "nonstandardSensitivity": pd.DataFrame(rows)}


def coverage(slots):
    """Usable share by line, overall and per time band and month."""
    s = slots.assign(usable=slots["imputation_status"].isin(("observed", "filled")),
                     filled=slots["imputation_status"].eq("filled"))
    rows = []
    for keys, g in [(("line",), s), (("line", "time_band"), s)]:
        agg = g.groupby(list(keys)).agg(expected=("usable", "size"), observed=("observed", "sum"),
                                        filled=("filled", "sum"), usable=("usable", "sum")).reset_index()
        rows.append(agg)
    overall, band = rows
    for frame in (overall, band):
        frame["missing"] = frame["expected"] - frame["usable"]
        frame["usable_share"] = frame["usable"] / frame["expected"]
        frame["observed_share"] = frame["observed"] / frame["expected"]
    monthly = add_calendar(s.groupby(["line", "service_date"]).agg(usable=("usable", "sum")).reset_index())
    monthly = monthly.groupby(["line", "month"])["usable"].agg(["sum", "size"]).reset_index()
    monthly["usable_share"] = monthly["sum"] / (monthly["size"] * SLOTS_PER_DAY)
    return {"overall": overall, "band": band,
            "monthly": monthly.pivot(index="month", columns="line", values="usable_share").reset_index()}


def gap_profile(gaps):
    g = gaps.copy()
    g["length"] = pd.cut(g["missing_minutes"], LENGTH_BINS, labels=LENGTH_LABELS)
    left = g[g["decision"].isin(MISSING)]
    by_length = (left.groupby(["line", "length"], observed=False)
                 .agg(gaps=("gap_id", "size"), hours=("missing_minutes", lambda m: m.sum() / 60)).reset_index())
    by_scope = (left.groupby(["line", "scope"]).agg(gaps=("gap_id", "size"),
                                                    hours=("missing_minutes", lambda m: m.sum() / 60)).reset_index())
    decisions = g.groupby(["line", "decision"]).agg(gaps=("gap_id", "size"),
                                                    slots=("missing_slots", "sum")).reset_index()
    known = left[left["known_cause"].fillna("") != ""].groupby("line").agg(
        gaps=("gap_id", "size"), hours=("missing_minutes", lambda m: m.sum() / 60)).reset_index()
    return {"by_length": by_length, "by_scope": by_scope, "decisions": decisions, "known_cause": known}


def all_line_outages(slots, lines=COMPARED):
    """Periods when none of the compared lines was observed (shared dates only)."""
    s = slots[slots["line"].isin(lines)]
    usable = s.assign(u=s["imputation_status"].isin(("observed", "filled")))
    first = usable.groupby("line")["service_date"].min().max()
    u = usable[usable["service_date"] >= first]
    pivot = u.pivot_table(index=["service_date", "slot_index"], columns="line", values="u", aggfunc="first")
    none = ~pivot.fillna(False).astype(bool).any(axis=1)
    frame = none.reset_index(name="none")
    frame["run"] = (frame["none"] & ~frame["none"].shift(fill_value=False)
                    | (frame["slot_index"] == 0) & frame["none"]).cumsum().where(frame["none"])
    runs = frame.dropna(subset=["run"]).groupby("run").agg(service_date=("service_date", "first"),
                                                           start=("slot_index", "min"), slots=("slot_index", "size"))
    runs["minutes"] = runs["slots"] * 2
    return {"periods": int(len(runs)), "hours": float(runs["minutes"].sum() / 60),
            "over_10_min": int((runs["minutes"] > MAX_GAP_MINUTES).sum()),
            "longest_minutes": int(runs["minutes"].max()) if len(runs) else 0,
            "days_affected": int(runs["service_date"].nunique())}


def disruption_at_gap_start(slots, gaps):
    """Do long single-line gaps start during disruption more often than that line's usual disrupted share?"""
    rows = []
    long_gaps = gaps[gaps["decision"].isin(("missing_long",)) & gaps["scope"].eq("this line only")]
    for line, g in slots.groupby("line"):
        usable = g[g["imputation_status"].isin(("observed", "filled"))]
        base = usable["disrupted"].mean()
        lg = long_gaps[long_gaps["line"] == line]
        disrupted_left = lg["left_status"].fillna("Good Service").ne("Good Service") & lg["left_status"].notna()
        rows.append({"line": line, "long_single_line_gaps": int(len(lg)),
                     "share_starting_in_disruption": float(disrupted_left.mean()) if len(lg) else np.nan,
                     "usual_disrupted_share": float(base)})
    return pd.DataFrame(rows)


def hc_vs_circle(slots):
    """Is H&C more likely to be missing when Circle is disrupted? Day-stratified odds ratio (Mantel-Haenszel)."""
    keep = ["service_date", "slot_index", "imputation_status", "disrupted", "core"]
    hc = slots.loc[slots["line"] == "hammersmith-city", keep].rename(columns=lambda c: f"hc_{c}")
    ci = slots.loc[slots["line"] == "circle", keep].rename(columns=lambda c: f"ci_{c}")
    both = hc.merge(ci, left_on=["hc_service_date", "hc_slot_index"], right_on=["ci_service_date", "ci_slot_index"])
    both = both[both["ci_imputation_status"].isin(("observed", "filled"))]
    both["hc_missing"] = ~both["hc_imputation_status"].isin(("observed", "filled"))
    tables = []
    for _, d in both.groupby("hc_service_date"):
        t = pd.crosstab(d["ci_disrupted"], d["hc_missing"]).reindex(index=[True, False], columns=[True, False],
                                                                   fill_value=0).to_numpy()
        if (t.sum(axis=0) > 0).all() and (t.sum(axis=1) > 0).all():
            tables.append(t)
    strat = StratifiedTable(tables) if tables else None
    rate = both.groupby("ci_disrupted")["hc_missing"].mean()
    counts = both.groupby("ci_disrupted")["hc_missing"].agg(["sum", "size"])
    observed_hc = both[~both["hc_missing"]]
    circle_dis = observed_hc[observed_hc["ci_disrupted"]]
    return {
        "hcMissingWhenCircleDisrupted": float(rate.get(True, np.nan)),
        "hcMissingWhenCircleNotDisrupted": float(rate.get(False, np.nan)),
        "hcMissingSlotsWhenCircleDisrupted": int(counts.loc[True, "sum"]) if True in counts.index else 0,
        "circleDisruptedSlots": int(counts.loc[True, "size"]) if True in counts.index else 0,
        "hcMissingSlotsWhenCircleNotDisrupted": int(counts.loc[False, "sum"]) if False in counts.index else 0,
        "circleNotDisruptedSlots": int(counts.loc[False, "size"]) if False in counts.index else 0,
        "stratifiedOddsRatio": float(strat.oddsratio_pooled) if strat else np.nan,
        "stratifiedOddsRatioRange": tuple(float(x) for x in strat.oddsratio_pooled_confint()) if strat else None,
        "stratifiedP": float(strat.test_null_odds().pvalue) if strat else np.nan,
        "daysInformative": len(tables),
        "hcDisruptedWhenCircleDisrupted": float(circle_dis["hc_disrupted"].mean()) if len(circle_dis) else np.nan,
        "circleSlotsDisruptedHcObserved": int(len(circle_dis)),
    }


def hc_profile(slots, days, gaps, lineage):
    """Where and when H&C is missing while other lines are recorded."""
    hc = slots[slots["line"] == "hammersmith-city"]
    hc = hc.assign(missing=~hc["imputation_status"].isin(("observed", "filled")))
    only = gaps[(gaps["line"] == "hammersmith-city") & gaps["decision"].isin(MISSING)
                & gaps["scope"].eq("this line only")]
    hourly = hc.groupby("hour")["missing"].mean().rename("missing_share").reset_index()
    weekday = add_calendar(hc.groupby("service_date")["missing"].mean().rename("missing_share").reset_index())
    weekday = weekday.groupby("weekday")["missing_share"].mean().reindex(
        ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]).reset_index()
    monthly = add_calendar(hc.groupby("service_date")["missing"].mean().rename("missing_share").reset_index())
    monthly = monthly.groupby("month")["missing_share"].mean().reset_index()
    hd = days[days["line"] == "hammersmith-city"]
    zero = hd[hd["observed"] == 0]["service_date"].tolist()
    rows = lineage[lineage["line"] == "hammersmith-city"]
    estimates = rows[rows["source"] == "backfill-hc-gap"]
    return {
        "missingShare": float(hc["missing"].mean()),
        "thisLineOnlyHours": float(only["missing_minutes"].sum() / 60),
        "thisLineOnlyGaps": int(len(only)),
        "longestGapHours": float(only["missing_minutes"].max() / 60) if len(only) else 0.0,
        "zeroPollDays": [str(d) for d in zero],
        "zeroPollDaysBankHoliday": [str(d) for d in zero if d in BANK_HOLIDAYS],
        "lowCoverageDays": int(hd["low_coverage"].sum()),
        "lowCoverageFridays": int((hd["low_coverage"] & hd["weekday"].eq("Friday")).sum()),
        "gapEstimateRows": int(len(estimates)),
        "gapEstimateHours": float(pd.to_numeric(estimates["duration_minutes"], errors="coerce").sum() / 60),
        "hourly": hourly, "weekday": weekday, "monthly": monthly,
    }


# Before commit a9bd6e2 the H&C monitor wrote delays to "H&CDelays", an invalid Azure table name. A switch from Good
# Service to one of these statuses raised an error before the poll was saved, and kept doing so until Good Service.
HC_FAILING_STATUSES = ("Minor Delays", "Severe Delays", "Part Suspended", "Planned Closure")


def hc_bug_signature(slots, gaps):
    """Evidence for the H&C table-name fault and conditional missing-data scenarios."""
    rows = []
    for line, g in slots[slots["observed"]].sort_values(["line", "slot"]).groupby("line"):
        previous = g["status"].shift()
        good = previous.eq("Good Service")
        rows.append({"line": line, "good_polls": int(good.sum()),
                     "good_to_failing_status": int((good & g["status"].isin(HC_FAILING_STATUSES)).sum())})
    transitions = pd.DataFrame(rows)
    transitions["per_10000_good_polls"] = transitions["good_to_failing_status"] / transitions["good_polls"] * 1e4
    hc_gaps = gaps[(gaps["line"] == "hammersmith-city") & gaps["decision"].isin(MISSING)
                   & gaps["scope"].eq("this line only")]
    endpoints = pd.crosstab(hc_gaps["left_status"].fillna("start of day"), hc_gaps["right_status"].fillna("end of day"))
    selected = hc_gaps[hc_gaps["left_status"].eq("Good Service")]
    hc = slots[slots["line"] == "hammersmith-city"]
    expected = len(hc)
    usable = hc["imputation_status"].isin(("observed", "filled"))
    recorded = int((hc["disrupted"] & usable).sum())
    selected_slots = int(selected["missing_slots"].sum())
    missing_slots = expected - int(usable.sum())
    return {
        "transitions": transitions,
        "gapEndpoints": endpoints.reset_index(),
        "gapsGoodBothSides": int((selected["right_status"] == "Good Service").sum()),
        "gapsStartingAfterGood": int(len(selected)),
        "thisLineOnlyGaps": int(len(hc_gaps)),
        "recordedDisruptedShare": recorded / int(usable.sum()),
        "selectedGapScenarioShare": (recorded + selected_slots) / (int(usable.sum()) + selected_slots),
        "selectedGapHours": selected_slots * 2 / 60,
        "recordedDisruptedSlots": recorded, "usableSlots": int(usable.sum()),
        "selectedGapSlots": selected_slots, "missingSlots": missing_slots,
        "fullWindowMinimumAssumingFilled": recorded / expected,
        "fullWindowMaximumAssumingFilled": (recorded + missing_slots) / expected,
        "expectedSlots": expected,
    }


def capture_cost(slots):
    """How often the stored status understates the reason text (first-status-only capture)."""
    d = slots[slots["disrupted"]]
    order = {"none": 0, "any": 1, "severe_or_worse": 2, "no_service": 3}
    stored, text = d["stored_tier"].map(order), d["text_tier"].map(order)
    out = d.assign(text_worse=text > stored, text_milder=(text < stored) & (text > 0))
    return out.groupby("line").agg(disrupted_slots=("disrupted", "size"), text_worse=("text_worse", "sum"),
                                   text_milder=("text_milder", "sum")).assign(
        text_worse_share=lambda f: f["text_worse"] / f["disrupted_slots"]).reset_index()


def analyse(result, out):
    slots, gaps, days = out["slots"], result["gaps"], result["days"]
    return {
        "coverage": coverage(slots),
        "statusTaxonomy": status_quality(slots, result["window"]),
        "gaps": gap_profile(gaps),
        "allLineOutages": all_line_outages(slots),
        "gapStartDisruption": disruption_at_gap_start(slots, gaps),
        "hcVsCircle": hc_vs_circle(slots),
        "hc": hc_profile(slots, days, gaps, out["lineage"]),
        "hcBug": hc_bug_signature(slots, gaps),
        "captureCost": capture_cost(slots),
    }
