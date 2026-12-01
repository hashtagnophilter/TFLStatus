"""Checkpoint 6: statistical sanity and sensitivity checks on the headline line comparison."""

import csv
import gzip
from collections import defaultdict

import numpy as np
import pandas as pd

from . import stats
from .clean import BANK_HOLIDAYS, DISRUPTED, apply_policy, taxonomy
from .incidents import EXCLUDED, cause_labels
from .panels import COMPARED, SEVERE_TIERS, TIERS, day_panel, slot_flags
from .lines_time import shared

LONG_GAP_DECISIONS = ("missing_long", "missing_short_disagree", "missing_day_edge")


def shares(day, tier="any"):
    return {line: stats.ratio(day.loc[day["line"] == line, tier], day.loc[day["line"] == line, "den"])
            for line in COMPARED}


def order(values):
    return " > ".join(sorted(values, key=values.get, reverse=True))


def _labels(rows, cache):
    """Cause labels per row; a gap-filled row with no text takes the union of the nearest texts either side."""
    known = []
    for row in rows:
        if row["reason"]:
            key = (row["reason"], row["status"])
            if key not in cache:
                cache[key] = set(cause_labels(row["reason"], row["status"])[0])
            known.append(cache[key])
        else:
            known.append(None)
    out, last = [], None
    for i, value in enumerate(known):
        if value is not None:
            last = value
            out.append(value)
            continue
        nxt = next((v for v in known[i + 1:] if v is not None), None)
        out.append(((last or set()) | (nxt or set())) or {"unplanned"})
    return out


def independent_recount(poll_slots_path, first_date):
    """Recount saved slots with plain Python, sharing the taxonomy and cause rules with the main analysis."""
    days = defaultdict(list)
    with gzip.open(poll_slots_path, "rt", newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row["line"] in COMPARED and row["service_date"] >= first_date:
                days[(row["line"], row["service_date"])].append(row)
    usable, excluded, core, cache = defaultdict(int), defaultdict(int), defaultdict(int), {}
    for (line, _), rows in days.items():
        rows = [r for r in rows if r["imputation_status"] in ("observed", "filled")]
        usable[line] += len(rows)
        hit = [r for r in rows if taxonomy(r["status"]) in DISRUPTED]
        for labels in _labels(hit, cache):
            if labels <= EXCLUDED:
                excluded[line] += 1
            else:
                core[line] += 1
    return {line: {"usable": usable[line], "excluded": excluded[line], "core": core[line],
                   "share": core[line] / (usable[line] - excluded[line])} for line in COMPARED}


def ratio_se(num, den):
    """Delta-method standard error of a ratio of sums over independent days (an analytic check on the bootstrap)."""
    num, den = np.asarray(num, float), np.asarray(den, float)
    r = num.sum() / den.sum()
    resid = num - r * den
    n = len(num)
    return float(np.sqrt(n / (n - 1) * (resid ** 2).sum()) / den.sum())


def interval_checks(day, rng):
    rows = []
    for line in COMPARED:
        d = day[day["line"] == line]
        by_day = stats.bootstrap_ratio(d["any"], d["den"], d["service_date"], rng=rng)
        by_week = stats.bootstrap_ratio(d["any"], d["den"], d["week"], rng=rng)
        se = ratio_se(d["any"], d["den"])
        rows.append({"line": line, "estimate": by_day["estimate"],
                     "day_low": by_day["low"], "day_high": by_day["high"],
                     "week_low": by_week["low"], "week_high": by_week["high"],
                     "analytic_low": by_day["estimate"] - 1.96 * se, "analytic_high": by_day["estimate"] + 1.96 * se,
                     "week_to_day_width": (by_week["high"] - by_week["low"]) / (by_day["high"] - by_day["low"])})
    return pd.DataFrame(rows)


def gap_scenarios(result, slots, window):
    """Raw disrupted share of known checks under each gap rule, and reliability share on observed checks only."""
    clean_slots = result["slots"].reset_index(drop=True)
    s = slots.reset_index(drop=True)
    same = ["line", "service_date", "slot_index"]
    if len(clean_slots) != len(s) or not clean_slots[same].equals(s[same]):
        raise ValueError("cleaned and enriched slots are not aligned")
    keep = (s["line"].isin(COMPARED) & (s["service_date"] >= window["sharedFirst"])).to_numpy()
    rows = []
    for policy in ("primary", "locf", "nocb", "midpoint"):
        cat = apply_policy(clean_slots, result["gaps"], policy).map(taxonomy)
        frame = pd.DataFrame({"line": s["line"], "dis": cat.isin(DISRUPTED)})[keep & cat.ne("missing").to_numpy()]
        rows.append({"scenario": f"raw share, gap rule {policy}", **frame.groupby("line")["dis"].mean().to_dict()})
    obs = s[keep & (s["imputation_status"] == "observed").to_numpy()]
    g = obs.groupby("line").apply(lambda x: x["core"].sum() / (len(x) - x["excluded"].sum()), include_groups=False)
    rows.append({"scenario": "reliability share, observed checks only (no filling)", **g.to_dict()})
    return pd.DataFrame(rows)


def long_gap_persistence_scenario(result, day, window):
    """Scenario: treat unfilled gaps immediately after disruption as entirely core-disrupted."""
    gaps = result["gaps"]
    after = gaps[gaps["decision"].isin(LONG_GAP_DECISIONS) & gaps["left_status"].map(taxonomy).isin(DISRUPTED)
                 & (gaps["service_date"] >= window["sharedFirst"]) & gaps["line"].isin(COMPARED)]
    extra = after.groupby("line")["missing_slots"].sum()
    rows = []
    for line in COMPARED:
        d = day[day["line"] == line]
        add = int(extra.get(line, 0))
        rows.append({"line": line, "gaps": int((after["line"] == line).sum()), "extra_minutes": 2 * add,
                     "primary": d["any"].sum() / d["den"].sum(),
                     "scenario": (d["any"].sum() + add) / (d["den"].sum() + add)})
    return pd.DataFrame(rows)


def day_filters(day):
    """Shares and ranking per tier after dropping groups of days."""
    low = day.groupby("service_date")["usable"].transform("min") < 300
    struck = day.groupby("service_date")["excluded"].transform("max") > 0
    weekly = day.groupby(["line", "week"])["any"].sum()
    worst_week = {line: week for line, week in weekly.groupby(level=0).idxmax().map(lambda x: x[1]).items()}
    scenarios = {
        "primary (all shared days)": day,
        "drop days where any line has under 50% usable checks": day[~low],
        "drop days with any strike or planned-closure time": day[~struck],
        "drop bank holidays": day[~day["service_date"].isin(BANK_HOLIDAYS)],
        "drop each line's worst week": day[day["week"] != day["line"].map(worst_week)],
        "drop July": day[day["month"] != "2026-07"],
        "Feb-Jun only": day[day["half"] == "Feb-Jun"],
        "Jul-Nov only": day[day["half"] == "Jul-Nov"],
    }
    rows = []
    for name, d in scenarios.items():
        for tier in TIERS:
            sh = shares(d, tier)
            rows.append({"scenario": name, "tier": tier, "days": d["service_date"].nunique(), **sh, "ranking": order(sh)})
    return pd.DataFrame(rows), worst_week


def decision_scenarios(slots, window):
    """Ranking under alternative treatments of the confirmed cause decisions and of the severity source."""
    s = slots[slots["line"].isin(COMPARED) & (slots["service_date"] >= window["sharedFirst"])]
    usable = s["imputation_status"].isin(("observed", "filled"))
    labels = s["cause_labels"].fillna("").map(lambda x: set(x.split("+")) - {""})
    none = pd.Series(False, index=s.index)
    rows = []

    def add(name, hit, excluded):
        g = pd.DataFrame({"line": s["line"], "hit": hit, "den": usable & ~excluded}).groupby("line").sum()
        sh = (g["hit"] / g["den"]).to_dict()
        rows.append({"scenario": name, **sh, "ranking": order(sh)})

    add("primary", s["core"], s["excluded"])
    add("raw: strike and closure time counted as disruption", s["disrupted"], none)
    for label, text in (("strike_recovery", "strike recovery"), ("late_finish", "late finishes")):
        extra = s["disrupted"] & labels.map(lambda x, l=label: l in x)
        add(f"also remove {text}", s["core"] & ~extra, s["excluded"] | extra)
    mixed = s["disrupted"] & labels.map(len).gt(1)
    add("also remove mixed-cause messages", s["core"] & ~mixed, s["excluded"] | mixed)
    stored = s["status"].map(taxonomy)
    add("severe or worse, text-aware (primary)", s["core"] & s["line_tier"].isin(SEVERE_TIERS), s["excluded"])
    add("severe or worse, stored status only", s["core"] & stored.isin(
        ("severe_delays", "part_suspended", "suspended", "part_closure", "planned_closure")), s["excluded"])
    add("no service, text-aware (primary)", s["core"] & s["line_tier"].eq("no_service"), s["excluded"])
    add("no service, stored status only", s["core"] & stored.isin(
        ("part_suspended", "suspended", "part_closure", "planned_closure")), s["excluded"])
    return pd.DataFrame(rows)


def bank_holidays(day):
    rows = []
    for line in COMPARED:
        d = day[day["line"] == line]
        flag = d["service_date"].isin(BANK_HOLIDAYS)
        rows.append({"line": line, "bank_holiday_days": int(flag.sum()),
                     "bank_holiday_share": stats.ratio(d.loc[flag, "any"], d.loc[flag, "den"]),
                     "other_days_share": stats.ratio(d.loc[~flag, "any"], d.loc[~flag, "den"])})
    return pd.DataFrame(rows)


def stability(*tables):
    """How many scenarios keep the primary ranking, per tier."""
    rows = []
    for name, table in tables:
        for tier, g in (table.groupby("tier") if "tier" in table else [("any", table)]):
            primary = g["ranking"].iloc[0]
            rows.append({"family": name, "tier": tier, "scenarios": len(g),
                         "same_ranking": int((g["ranking"] == primary).sum()), "primary_ranking": primary,
                         "other_rankings": "; ".join(sorted(set(g["ranking"]) - {primary}))})
    return pd.DataFrame(rows)


def analyse(result, out, window, rng, poll_slots_path):
    slots = out["slots"]
    day = shared(day_panel(slot_flags(slots)), window)
    primary = shares(day)
    recount = independent_recount(poll_slots_path, str(window["sharedFirst"]))
    filters, worst_week = day_filters(day)
    decisions = decision_scenarios(slots, window)
    return {
        "recount": pd.DataFrame([{"line": line, **v, "primary": primary[line],
                                  "difference": v["share"] - primary[line]} for line, v in recount.items()]),
        "intervals": interval_checks(day, rng),
        "gaps": gap_scenarios(result, slots, window),
        "long_gap_persistence": long_gap_persistence_scenario(result, day, window),
        "day_filters": filters, "worst_week": worst_week,
        "decisions": decisions,
        "bank_holidays": bank_holidays(day),
        "stability": stability(("day filters", filters),
                               ("cause decisions (any)", decisions.iloc[:5].assign(tier="any"))),
    }
