"""Incidents: lifecycle, stated causes and co-occurrence between lines (stories 7, 8 and 9).

Causes are TfL's stated reasons, grouped with word-boundary rules. They are not verified causes.
"""

import re

import numpy as np
import pandas as pd

from . import stats
from .incidents import _CAUSE_SPLIT_RE, _CAUSE_START_RE, _CAUSE_STOP_RE, TIER_ORDER
from .met_sections import _SEVERITY_RE, normalise
from .panels import COMPARED

# Checked in order; the first match wins for each stated-cause phrase.
CAUSE_GROUPS = (
    ("strike", r"\bstrike|\bindustrial action"),
    ("engineering overrun", r"\blate finish|\boverrun|\bengineering work"),
    ("signals", r"\bsignal"),
    ("train faults", r"\b(?:faulty|defective|failed) train|\btrain (?:fault|failure)|\bfault train"),
    ("train cancellations (no reason given)", r"\btrain cancell?ations?\b|\bcancell?ations?\b"),
    ("track and infrastructure", r"\btrack|\bpoints? (?:failure|fault)|\bdrain|\binfrastructure|\bpower|\bsewage|"
                                 r"\bceiling|\bplatform equipment|\bvandalism|\bbridge|\bbroken rail|"
                                 r"\bnetwork rail|\bequipment|\bflood"),
    ("fire and security alerts", r"\bfire|\bsecurity alert|\bgas leak|\bsuspect(?:ed)? package|\bsmoke"),
    ("customer and trespass incidents", r"\bcustomer|\bperson|\bpassenger|\btrespass|\bcasualty|\bill\b|\bpolice"),
    ("trees, obstructions, animals and weather", r"\btree|\bobstruction|\bobject|\banimal|\bweather|\bheat|"
                                                 r"\bleaves|\bsnow|\bice\b|\bwind"),
    ("staff shortage", r"\bstaff|\bcrew"),
    ("operational incident (unspecified)", r"\boperational incident"),
)
_GROUP_RES = [(name, re.compile(pattern)) for name, pattern in CAUSE_GROUPS]
NOT_STATED = "no cause stated"
OTHER = "other"
_ACTIVE_RE = re.compile(r"\bwhile we\b|\bwe (?:fix|deal|respond|remove|help|investigate)|\bemergency services (?:deal|respond)|"
                        r"\bnetwork rail fix")
_RECOVERY_RE = re.compile(r"\bearlier\b")


def cause_phrases(text):
    """Stated cause phrases in a reason text (same reader as the cause labels in incidents.py)."""
    norm = normalise(text) if isinstance(text, str) else ""
    phrases = []
    for start in _CAUSE_START_RE.finditer(norm):
        rest = norm[start.end():]
        stops = [m.start() for m in (_CAUSE_STOP_RE.search(rest), _SEVERITY_RE.search(rest)) if m]
        what = rest[:min(stops)] if stops else rest
        phrases += [p for p in (x.strip(" ,;") for x in _CAUSE_SPLIT_RE.split(what)) if p]
    return phrases


def cause_groups(text):
    groups = []
    for phrase in cause_phrases(text):
        name = next((n for n, rx in _GROUP_RES if rx.search(phrase)), OTHER)
        if name not in groups:
            groups.append(name)
    return tuple(groups) or (NOT_STATED,)


def phase(text):
    """Whether a message describes a problem still being fixed or the recovery after it."""
    norm = normalise(text) if isinstance(text, str) else ""
    if _ACTIVE_RE.search(norm):
        return "problem being fixed"
    if _RECOVERY_RE.search(norm):
        return "recovering after an earlier problem"
    return "not stated"


def causes(slots, window, lines=COMPARED):
    """Core minutes per stated-cause group (a slot naming two groups gives each half), and incidents by cause."""
    s = slots[slots["core"] & slots["line"].isin(lines) & (slots["service_date"] >= window["sharedFirst"])]
    texts = s["reason"].dropna().unique()
    group_of = {t: cause_groups(t) for t in texts}
    phase_of = {t: phase(t) for t in texts}
    rows = []
    for line, g in s.groupby("line"):
        counts = g["reason"].value_counts()
        minutes = {}
        for text, n in counts.items():
            groups = group_of[text]
            for name in groups:
                minutes[name] = minutes.get(name, 0) + 2 * n / len(groups)
        blank = int(g["reason"].isna().sum())
        if blank:
            minutes["gap filled (cause from either side)"] = 2 * blank
        total = sum(minutes.values())
        for name, value in minutes.items():
            rows.append({"line": line, "cause": name, "minutes": value, "share": value / total})
    by_cause = pd.DataFrame(rows)
    phases = s.assign(phase=s["reason"].map(phase_of).fillna("not stated")).groupby(["line", "phase"]).size()
    phases = (phases / phases.groupby(level=0).transform("sum")).rename("share").reset_index()
    return by_cause, phases, group_of


def incident_causes(episodes, group_of, window, lines=COMPARED):
    e = episodes[episodes["line"].isin(lines) & (episodes["service_date"] >= window["sharedFirst"])
                 & (episodes["core_minutes"] > 0)].copy()
    e["first_cause"] = [group_of.get(r, cause_groups(r))[0] if isinstance(r, str) and r else NOT_STATED
                        for r in e["first_reason"]]
    out = e.groupby(["line", "first_cause"]).agg(incidents=("episode_id", "size"),
                                                  median_minutes=("core_minutes", "median"),
                                                  average_minutes=("core_minutes", "mean")).reset_index()
    return out


def lifecycle(episodes, slots, flags, window, lines=COMPARED):
    """When incidents start, whether they escalate, and how they end."""
    e = episodes[episodes["line"].isin(lines) & (episodes["service_date"] >= window["sharedFirst"])
                 & (episodes["core_minutes"] > 0)].copy()
    s = slots[slots["episode_id"].isin(e["episode_id"]) & slots["disrupted"]]
    first_tier = s.groupby("episode_id")["line_tier"].first()
    tiers = s.assign(rank=s["line_tier"].map(TIER_ORDER.index))
    worst_pos = tiers.groupby("episode_id")["rank"].idxmax()
    start_pos = tiers.groupby("episode_id").apply(lambda g: g.index[0], include_groups=False)
    e["first_tier"] = e["episode_id"].map(first_tier)
    e["escalated"] = e["worst_line_tier"].map(TIER_ORDER.index) > e["first_tier"].map(TIER_ORDER.index)
    e["minutes_to_worst"] = (e["episode_id"].map(worst_pos) - e["episode_id"].map(start_pos)) * 2
    e["start_hour"] = e["start_local"].str[:2].astype(int)
    summary = e.groupby("line").agg(
        incidents=("episode_id", "size"), escalated=("escalated", "sum"), escalated_share=("escalated", "mean"),
        median_minutes_to_worst_if_escalated=("minutes_to_worst", lambda m: m[e.loc[m.index, "escalated"]].median()),
        start_censored=("start_censored", "sum"), end_censored=("end_estimated", "sum"),
        ended_good_service=("ended_by", lambda x: (x == "Good Service").sum()),
        start_censored_share=("start_censored", "mean"), end_censored_share=("end_estimated", "mean"),
        ended_good_service_share=("ended_by", lambda x: (x == "Good Service").mean()),
        ran_to_end_of_day_share=("ended_by", lambda x: (x == "end of service day (01:00)").mean()),
    ).reset_index()
    # Start rate per hour: incidents starting in the hour per 100 usable (non-excluded) hours in that hour.
    f = flags[flags["line"].isin(lines) & (flags["service_date"] >= window["sharedFirst"])]
    hours = f.groupby(["line", "hour"]).apply(lambda g: (g["usable"] - g["excluded"]).sum() / 30,
                                              include_groups=False)
    starts = e[~e["start_censored"]].groupby(["line", "start_hour"]).size()
    starts.index = starts.index.set_names(["line", "hour"])
    rate = (starts.reindex(hours.index, fill_value=0) / hours * 100).rename("starts_per_100_hours").reset_index()
    by_band = e.groupby(["line", "start_band"])["core_minutes"].agg(["size", "mean", "median"]).reset_index()
    return {"summary": summary, "start_rate": rate, "duration_by_start_band": by_band}


def co_occurrence(slots, window, rng, lines=COMPARED):
    """How often two lines are disrupted at the same time compared with chance.

    Chance is computed within each day (product of the two lines' shares that day), so days that are bad for
    every line (weather, strikes) do not count as a link. Slots must be usable and not excluded on both lines.
    """
    s = slots[slots["line"].isin(lines) & (slots["service_date"] >= window["sharedFirst"])]
    ok = s["imputation_status"].isin(("observed", "filled")) & ~s["excluded"]
    core = s.assign(ok=ok).pivot_table(index=["service_date", "slot_index"], columns="line",
                                       values=["core", "ok"], aggfunc="first")
    rows = []
    for a, b in (("metropolitan", "bakerloo"), ("metropolitan", "circle"), ("bakerloo", "circle")):
        both_ok = core[("ok", a)].fillna(False).astype(bool) & core[("ok", b)].fillna(False).astype(bool)
        x = core.loc[both_ok, [("core", a), ("core", b)]].astype(bool)
        x.columns = ["a", "b"]
        x = x.assign(ab=x["a"] & x["b"]).reset_index()
        day = x.groupby("service_date").agg(n=("a", "size"), a=("a", "sum"), b=("b", "sum"), ab=("ab", "sum"))
        expected_day = day["a"] * day["b"] / day["n"]
        expected_all = day["n"] * (day["a"].sum() / day["n"].sum()) * (day["b"].sum() / day["n"].sum())
        w = stats.resample_weights(day.index.to_numpy(), rng=rng)
        weeks = pd.to_datetime(day.index).strftime("%G-W%V")
        ww = stats.resample_weights(weeks, rng=rng)
        lift_day = stats.summarise(stats.ratio(day["ab"], expected_day),
                                   stats.ratio(day["ab"], expected_day, w))
        lift_week = stats.summarise(lift_day["estimate"], stats.ratio(day["ab"], expected_day, ww))
        rows.append({"a": a, "b": b, "slots": int(day["n"].sum()), "together_minutes": int(day["ab"].sum() * 2),
                     "lift_overall": float(day["ab"].sum() / expected_all.sum()),
                     "lift_within_day": lift_day["estimate"], "low": lift_day["low"], "high": lift_day["high"],
                     "week_low": lift_week["low"], "week_high": lift_week["high"]})
    return pd.DataFrame(rows)


def shared_track(slots, window, rng):
    """Circle disruption alongside Met disruption on the shared City section vs elsewhere on the Met."""
    s = slots[(slots["service_date"] >= window["sharedFirst"])]
    met = s[s["line"] == "metropolitan"].set_index(["service_date", "slot_index"])
    cir = s[s["line"] == "circle"].set_index(["service_date", "slot_index"])
    ok = (met["imputation_status"].isin(("observed", "filled")) & ~met["excluded"]
          & cir["imputation_status"].isin(("observed", "filled")) & ~cir["excluded"])
    met, cir = met[ok], cir[ok]
    city = met["core"] & met["sections"].map(lambda x: "city" in x)
    elsewhere = met["core"] & met["sections"].map(lambda x: bool(x) and "city" not in x)
    unlocated = met["core"] & (met["parse_status"] == "unspecified")
    quiet = ~met["core"]
    circle = cir["core"].astype(bool)
    rows = []
    for name, mask in (("Met disrupted on shared City section", city),
                       ("Met disrupted elsewhere only", elsewhere),
                       ("Met disrupted, location not stated", unlocated),
                       ("Met not disrupted", quiet)):
        frame = pd.DataFrame({"m": mask.to_numpy(), "c": circle.to_numpy() & mask.to_numpy()},
                             index=mask.index).groupby(level=0).sum()
        w = stats.resample_weights(frame.index.to_numpy(), rng=rng)
        weeks = pd.to_datetime(frame.index).strftime("%G-W%V")
        ww = stats.resample_weights(weeks, rng=rng)
        r = stats.summarise(stats.ratio(frame["c"], frame["m"]), stats.ratio(frame["c"], frame["m"], w))
        rw = stats.summarise(r["estimate"], stats.ratio(frame["c"], frame["m"], ww))
        rows.append({"met_condition": name, "met_minutes": int(frame["m"].sum() * 2),
                     "circle_disrupted_minutes": int(frame["c"].sum() * 2),
                     "circle_disrupted_share": r["estimate"], "low": r["low"], "high": r["high"],
                     "week_low": rw["low"], "week_high": rw["high"]})
    return pd.DataFrame(rows)


def analyse(out, flags, window, rng):
    by_cause, phases, group_of = causes(out["slots"], window)
    return {
        "causes": by_cause, "phases": phases,
        "incident_causes": incident_causes(out["episodes"], group_of, window),
        "lifecycle": lifecycle(out["episodes"], out["slots"], flags, window),
        "co_occurrence": co_occurrence(out["slots"], window, rng),
        "shared_track": shared_track(out["slots"], window, rng),
    }
