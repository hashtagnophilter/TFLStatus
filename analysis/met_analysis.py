"""Metropolitan line by section (story 4). Uses Met's full history and section-level (journey-level) measures."""

import numpy as np
import pandas as pd

from . import stats
from .met_sections import ALL_SECTIONS, SECTION_NAMES
from .panels import TIERS, add_calendar, met_journey_commutes, section_flags
from .lines_time import MIN_DAY_SHARE, commute_odds

BRANCHES = ("uxbridge", "watford", "amersham", "chesham")
TRUNK = ("city", "inner_trunk", "outer_trunk", "north_trunk")


def section_panel(slots):
    flags = section_flags(slots)
    out = flags.groupby(["section", "service_date", "band"])[["usable", "excluded", *TIERS]].sum().reset_index()
    out["den"] = out["usable"] - out["excluded"]
    return add_calendar(out)


def section_reliability(panel, rng):
    rows = []
    day = panel.groupby(["section", "service_date"])[["den", *TIERS]].sum().reset_index()
    for section in ALL_SECTIONS:
        d = day[day["section"] == section]
        dates = d["service_date"].to_numpy()
        weeks = pd.to_datetime(d["service_date"]).dt.strftime("%G-W%V")
        for tier in TIERS:
            r = stats.bootstrap_ratio(d[tier], d["den"], dates, rng=rng)
            rw = stats.bootstrap_ratio(d[tier], d["den"], weeks, rng=rng)
            ds = d[d["den"] >= MIN_DAY_SHARE * 600]
            mm = stats.bootstrap_mean_median((ds[tier] / ds["den"]).to_numpy(), ds["service_date"].to_numpy(), rng=rng)
            ds_weeks = pd.to_datetime(ds["service_date"]).dt.strftime("%G-W%V")
            mm_week = stats.bootstrap_mean_median((ds[tier] / ds["den"]).to_numpy(), ds_weeks, rng=rng,
                                                  unit_blocks=weeks)
            rows.append({"section": section, "name": SECTION_NAMES[section], "tier": tier, **r,
                         "week_low": rw["low"], "week_high": rw["high"],
                         "disrupted_slots": int(d[tier].sum()), "eligible_slots": int(d["den"].sum()),
                         "eligible_days": len(ds), "zero_days": int((ds[tier] == 0).sum()),
                         "daily_share_sum": float((ds[tier] / ds["den"]).sum()),
                         "day_average": mm["average"]["estimate"], "day_median": mm["median"]["estimate"],
                         "day_average_low": mm["average"]["low"], "day_average_high": mm["average"]["high"],
                         "day_median_low": mm["median"]["low"], "day_median_high": mm["median"]["high"],
                         "day_average_week_low": mm_week["average"]["low"],
                         "day_average_week_high": mm_week["average"]["high"],
                         "day_median_week_low": mm_week["median"]["low"],
                         "day_median_week_high": mm_week["median"]["high"],
                         "days_without_disruption": float((ds[tier] == 0).mean())})
    out = pd.DataFrame(rows)
    by_band = panel.groupby(["section", "band"])[["den", "any", "severe"]].sum().reset_index()
    by_band["any_share"] = by_band["any"] / by_band["den"]
    by_band["severe_share"] = by_band["severe"] / by_band["den"]
    return {"sections": out, "by_band": by_band}


def unlocated_share(slots):
    met = slots[(slots["line"] == "metropolitan") & slots["core"]]
    return {"core_slots": int(len(met)), "unspecified_slots": int((met["parse_status"] == "unspecified").sum()),
            "unspecified_share": float((met["parse_status"] == "unspecified").mean()),
            "partial_share": float((met["parse_status"] == "partial").mean())}


def episode_durations(section_episodes, days, rng):
    """Recorded core minutes per section episode, with day- and week-block uncertainty."""
    dates = pd.to_datetime(days["service_date"])
    all_dates = days["service_date"].to_numpy()
    all_weeks = dates.dt.strftime("%G-W%V").to_numpy()
    rows = []
    for section in ALL_SECTIONS:
        e = section_episodes[(section_episodes["section"] == section) & (section_episodes["core_minutes"] > 0)]
        values = e["core_minutes"].to_numpy(dtype=float)
        row = {"section": section, "name": SECTION_NAMES[section], "episodes": len(e),
               "core_minutes_total": int(values.sum())}
        if not len(e):
            row.update({name: np.nan for name in ("mean_minutes", "mean_low", "mean_high", "mean_week_low",
                       "mean_week_high", "median_minutes", "median_low", "median_high", "median_week_low",
                       "median_week_high")})
            rows.append(row)
            continue
        weeks = pd.to_datetime(e["service_date"]).dt.strftime("%G-W%V").to_numpy()
        day = stats.bootstrap_mean_median(values, e["service_date"].to_numpy(), rng=rng, unit_blocks=all_dates)
        week = stats.bootstrap_mean_median(values, weeks, rng=rng, unit_blocks=all_weeks)
        for key in ("average", "median"):
            label = "mean" if key == "average" else key
            row[f"{label}_minutes"] = day[key]["estimate"]
            row[f"{label}_low"], row[f"{label}_high"] = day[key]["low"], day[key]["high"]
            row[f"{label}_week_low"], row[f"{label}_week_high"] = week[key]["low"], week[key]["high"]
        rows.append(row)
    return pd.DataFrame(rows)


def journeys(slots, rng):
    """Commute odds for typical journeys under the primary and the sensitivity location/direction rules."""
    scenarios = {
        "primary": {},
        "unlocated messages count as whole line": {"unspecified_whole_line": True},
        "one-way messages count both ways": {"any_direction": True},
    }
    frames = []
    for name, kwargs in scenarios.items():
        c = met_journey_commutes(slots, **kwargs)
        frames.append(commute_odds(c, rng).assign(scenario=name))
    severe = commute_odds(met_journey_commutes(slots, tier="severe"), rng).assign(scenario="primary, severe or worse")
    return pd.concat([*frames, severe], ignore_index=True)


def bridged_counts(slots, section_episodes, day_den):
    """Per-section episode counts after joining across location-free messages."""
    met = slots[(slots["line"] == "metropolitan") & slots["episode_id"].notna()]
    raw = section_episodes[section_episodes["core_minutes"] > 0].groupby("section").size()
    joins = {s: 0 for s in ALL_SECTIONS}
    for _, g in met.groupby("episode_id"):
        status = g["parse_status"].to_numpy()
        sections = g["sections"].to_numpy()
        core = g["core"].to_numpy(dtype=bool)
        for section in ALL_SECTIONS:
            named = np.array([section in s for s in sections]) & core
            starts = np.flatnonzero(named & ~np.concatenate(([False], named[:-1])))
            for start in starts[1:]:
                previous = np.flatnonzero(named[:start])[-1]
                between = status[previous + 1:start]
                if len(between) and np.all(between == "unspecified"):
                    joins[section] += 1
    hundreds = day_den / (30 * 100)  # usable, non-excluded hours in hundreds
    out = pd.DataFrame({"section": ALL_SECTIONS, "name": [SECTION_NAMES[s] for s in ALL_SECTIONS]})
    out["episodes_as_built"] = out["section"].map(raw).fillna(0).astype(int)
    out["episodes_bridged"] = out["episodes_as_built"] - out["section"].map(joins)
    out["per_100_hours_as_built"] = out["episodes_as_built"] / hundreds
    out["per_100_hours_bridged"] = out["episodes_bridged"] / hundreds
    return out


def spread(slots):
    """Do incidents that start on a branch spread to the trunk (and vice versa) within the same line episode?"""
    met = slots[(slots["line"] == "metropolitan") & slots["episode_id"].notna() & slots["core"]]
    rows = []
    for episode_id, g in met.groupby("episode_id"):
        located = [set(s) for s in g["sections"] if s]
        if not located:
            continue
        first = located[0]
        later = set().union(*located[1:]) if len(located) > 1 else set()
        if first <= set(BRANCHES):
            start = "branch only"
            spread_to = bool(later & set(TRUNK))
        elif first <= set(TRUNK):
            start = "trunk only"
            spread_to = bool(later & set(BRANCHES))
        else:
            start = "branch and trunk"
            spread_to = False
        rows.append({"episode_id": episode_id, "start": start, "spread": spread_to,
                     "sections_touched": len(set().union(*located))})
    e = pd.DataFrame(rows)
    summary = e.groupby("start").agg(episodes=("episode_id", "size"), spread_count=("spread", "sum"),
                                     spread_share=("spread", "mean"),
                                     average_sections=("sections_touched", "mean")).reset_index()
    return summary


def analyse(slots, section_episodes, rng):
    panel = section_panel(slots)
    rel = section_reliability(panel, rng)
    met = slots[slots["line"] == "metropolitan"]
    usable = met["imputation_status"].isin(("observed", "filled")).sum() - met["excluded"].sum()
    return {
        **rel,
        "unlocated": unlocated_share(slots),
        "journeys": journeys(slots, rng),
        "episodes": bridged_counts(slots, section_episodes, usable),
        "spread": spread(slots),
    }
