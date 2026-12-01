"""Join cleaned two-minute slots into incidents (plan rules 5 and 6; checkpoint 5).

Grains, each with its own ID:
- slot: one line, one two-minute slot (from clean.py), now with a severity tier, cause tags and episode ID.
- line episode: consecutive disrupted slots on one line, from the first disrupted slot until a
  non-disrupted status, a gap longer than 10 minutes or the end of the service day. Changes of
  status, reason or location inside it do not start a new episode.
- section episode (Metropolitan only): consecutive slots in which one section is named as
  affected, built independently from the per-slot reason text.
- lineage: every monitor delay-table row mapped to exactly one outcome.
"""

import re

import numpy as np
import pandas as pd

from .clean import DISRUPTED, SLOT_SECONDS, SLOTS_PER_DAY, place, taxonomy
from .met_sections import (ALL_SECTIONS, RANK, STATUS_SEVERITY, _SEVERITY_RE, footprint, normalise, parse_reason,
                           tier)

TIER_ORDER = ("none", "any", "severe_or_worse", "no_service")
SEVERITY_ORDER = ("special", "minor", "reduced", "severe", "no_service")
CLOSURE_STATUSES = frozenset({"Part Closure", "Planned Closure"})
# Time tagged only with these is taken out of reliability measures entirely: out of the disrupted time and out of
# the time it is divided by. Recovery from a strike stays in, as normal disruption.
EXCLUDED = frozenset({"planned", "strike"})
MONTHS = "january|february|march|april|may|june|july|august|september|october|november|december"

# A dated closure notice, e.g. "Thursday 19, Friday 20 ... February, no service between ..."
_DATED_NOTICE_RE = re.compile(rf"\b\d{{1,2}}\b[^.]*?\b(?:{MONTHS})\b|\b(?:{MONTHS})\b[^.]*?\b\d{{1,2}}\b")
_PLANNED_WORDS_RE = re.compile(r"\bplanned (?:engineering|closure|works?)\b")
_STRIKE_RE = re.compile(r"\b(?:strike|industrial) action\b|\bstrikes?\b")
_EARLIER_STRIKE_RE = re.compile(r"\bearlier (?:strike|industrial action)|\b(?:strike|industrial) action earlier\b|"
                                r"\b(?:after|following) (?:the )?(?:strike|industrial action)")
_LATE_RE = re.compile(r"\blate finish\b|\boverrun")
# Stated causes start after one of these words ("due" alone is a common TfL slip for "due to").
_CAUSE_START_RE = re.compile(r"\b(?:due(?! to resume)(?: to)?|while|following(?! stations?)|because of|caused by|"
                             r"owing to|as a result of)\s+")
_CAUSE_STOP_RE = re.compile(r"\.|\btickets?\b|\bservices? (?:are|is|will) (?:operating|running)\b|"
                            r"\b(?:london )?buses\b")
_CAUSE_SPLIT_RE = re.compile(r"\band (?=(?:an?|the|earlier)\b)")


def cause_labels(text, status):
    """(labels, cause_stated) for one reason text.

    labels is a sorted tuple drawn from planned, strike, strike_recovery ("due to earlier strike action"),
    late_finish and unplanned. Several labels mean a mixed incident
    (for example a strike and a signal failure).
    """
    norm = normalise(text) if isinstance(text, str) else ""
    labels = set()
    if (status in CLOSURE_STATUSES and _DATED_NOTICE_RE.search(norm)) or _PLANNED_WORDS_RE.search(norm):
        labels.add("planned")
    stated = False
    for start in _CAUSE_START_RE.finditer(norm):
        rest = norm[start.end():]
        stops = [m.start() for m in (_CAUSE_STOP_RE.search(rest), _SEVERITY_RE.search(rest)) if m]
        what = rest[:min(stops)] if stops else rest
        for part in filter(None, (p.strip(" ,;") for p in _CAUSE_SPLIT_RE.split(what))):
            stated = True
            if _STRIKE_RE.search(part):
                labels.add(_strike_label(part))
            elif _LATE_RE.search(part):
                labels.add("late_finish")
            else:
                labels.add("unplanned")
    if _STRIKE_RE.search(norm) and not labels & {"strike", "strike_recovery", "planned"}:
        labels.add(_strike_label(norm))  # strike named outside a "due to ..." clause
    if not labels:
        labels.add("unplanned")
    return tuple(sorted(labels)), stated


def _strike_label(text):
    if _EARLIER_STRIKE_RE.search(text):
        return "strike_recovery"
    return "strike"


def cause_class(labels):
    return labels[0] if len(labels) == 1 else "mixed"


def _max_tier(a, b):
    return a if TIER_ORDER.index(a) >= TIER_ORDER.index(b) else b


def annotate(slots):
    """Add severity tiers, cause tags and (Metropolitan) parsed sections to every disrupted slot."""
    out = slots.copy()
    key = ["line", "reason", "status"]
    pairs = out.loc[out["disrupted"], key].drop_duplicates()
    parsed = [parse_reason(r, s) if isinstance(r, str) else None for r, s in zip(pairs["reason"], pairs["status"])]
    pairs["text_tier"] = [tier(p.worst) if p else "none" for p in parsed]
    tags = [cause_labels(r, s) for r, s in zip(pairs["reason"], pairs["status"])]
    pairs["cause_labels"] = ["+".join(t[0]) for t in tags]
    pairs["cause_class"] = [cause_class(t[0]) for t in tags]
    pairs["cause_stated"] = [t[1] for t in tags]
    is_met = (pairs["line"] == "metropolitan").to_numpy()
    pairs["parse_status"] = [p.status if (p and m) else ("" if m else "n/a") for p, m in zip(parsed, is_met)]
    pairs["sections"] = [dict(p.sections) if (p and m) else {} for p, m in zip(parsed, is_met)]
    pairs["footprint"] = [footprint(p) if (p and m) else () for p, m in zip(parsed, is_met)]
    pairs["unspecified"] = [p.unspecified if (p and m) else "" for p, m in zip(parsed, is_met)]
    out = out.merge(pairs, on=key, how="left")
    disrupted = out["disrupted"]
    out["stored_tier"] = np.where(disrupted, out["status"].map(STATUS_SEVERITY).map(tier), "none")
    out["text_tier"] = out["text_tier"].where(disrupted, "none")
    out["line_tier"] = [_max_tier(a, b) for a, b in zip(out["stored_tier"], out["text_tier"])]
    for column, empty in (("cause_labels", ""), ("cause_class", ""), ("parse_status", "")):
        out[column] = out[column].where(disrupted, empty).fillna(empty)
    out["cause_stated"] = out["cause_stated"].where(disrupted, False).astype(bool)
    # Filled slots whose message changed across the gap have no text: take the causes from the checks either side
    # (their union if they differ). Such gaps are at most 4 slots and never cross a service day.
    blank = disrupted & out["reason"].isna()
    if blank.any():
        known = out["cause_labels"].where(disrupted & out["reason"].notna())
        group = [out["line"], out["service_date"]]
        before, after = known.groupby(group).ffill(), known.groupby(group).bfill()
        for i in np.flatnonzero(blank):
            sides = [x for x in (before.iat[i], after.iat[i]) if isinstance(x, str)]
            labels = tuple(sorted(set("+".join(sides).split("+")) - {""})) or ("unplanned",)
            out.iat[i, out.columns.get_loc("cause_labels")] = "+".join(labels)
            out.iat[i, out.columns.get_loc("cause_class")] = cause_class(labels)
    out["excluded"] = disrupted & out["cause_labels"].map(lambda s: bool(s) and set(s.split("+")) <= EXCLUDED)
    out["core"] = disrupted & ~out["excluded"]
    for column in ("sections", "footprint"):
        out[column] = [v if isinstance(v, (dict, tuple)) else ({} if column == "sections" else ())
                       for v in out[column]]
    out["unspecified"] = out["unspecified"].fillna("")
    return out


def _bridges(slots, gaps):
    """Short unfilled gaps (<= 10 min) with a disrupted status on both sides stay inside one episode."""
    if not len(gaps):
        return np.zeros(len(slots), dtype=bool)
    both = gaps[(gaps["decision"] == "missing_short_disagree")
                & gaps["left_status"].map(taxonomy).isin(DISRUPTED)
                & gaps["right_status"].map(taxonomy).isin(DISRUPTED)]
    return slots["gap_id"].isin(set(both["gap_id"])).to_numpy()


def _runs(member, slot_index):
    """Run number for each member row (0 for non-members). Runs never cross a service day."""
    member = np.asarray(member, dtype=bool)
    previous = np.concatenate(([False], member[:-1]))
    starts = member & (~previous | (np.asarray(slot_index) == 0))
    return np.where(member, np.cumsum(starts), 0)


def _boundary(slots, row, side):
    """How an episode started or ended, from the slot just outside it."""
    index = slots["slot_index"].to_numpy()
    edge = 0 if side == "start" else SLOTS_PER_DAY - 1
    if index[row] == edge:
        return ("already disrupted at 05:00" if side == "start" else "end of service day (01:00)"), True
    other = row - 1 if side == "start" else row + 1
    imputation = slots["imputation_status"].iat[other]
    if imputation in ("observed", "filled"):
        return slots["status"].iat[other], False
    return "not observed (gap)", True


def line_episodes(slots, gaps):
    """Assign episode IDs to slots and return (slots, episodes)."""
    slots = slots.reset_index(drop=True).copy()
    bridge = _bridges(slots, gaps) & ~slots["disrupted"].to_numpy()
    slots["bridged"] = bridge
    run = _runs(slots["disrupted"].to_numpy() | bridge, slots["slot_index"].to_numpy())
    rows = np.flatnonzero(run)
    first = pd.Series(rows).groupby(run[rows]).min()
    ids = {r: f"{slots['line'].iat[f]}/{slots['service_date'].iat[f].isoformat()}/{slots['slot_index'].iat[f]:03d}"
           for r, f in first.items()}
    slots["episode_id"] = pd.Series(run).map(ids).where(run > 0, None).to_numpy()
    records = []
    for episode_id, g in slots[run > 0].groupby("episode_id", sort=False):
        d = g[g["disrupted"]]
        first_row, last_row = g.index[0], g.index[-1]
        started_after, start_censored = _boundary(slots, first_row, "start")
        ended_by, end_estimated = _boundary(slots, last_row, "end")
        statuses = d["status"].to_numpy()
        reasons = d["reason"].dropna().to_numpy()
        tiers = d["line_tier"].to_numpy()
        labels = sorted(set("+".join(d["cause_labels"]).split("+")) - {""})
        record = {
            "episode_id": episode_id, "line": g["line"].iat[0], "service_date": g["service_date"].iat[0],
            "weekday": pd.Timestamp(g["service_date"].iat[0]).day_name(),
            "start_utc": g["slot_start"].iat[0], "end_utc": g["slot_start"].iat[-1] + pd.Timedelta(seconds=SLOT_SECONDS),
            "start_local": g["local_time"].iat[0], "end_local": slots["local_time"].iat[last_row + 1]
            if g["slot_index"].iat[-1] < SLOTS_PER_DAY - 1 else "01:00",
            "start_band": g["time_band"].iat[0],
            "elapsed_minutes": 2 * len(g), "disrupted_minutes": 2 * len(d), "bridged_minutes": 2 * int(g["bridged"].sum()),
            "am_peak_minutes": 2 * int((d["time_band"] == "am_peak").sum()),
            "pm_peak_minutes": 2 * int((d["time_band"] == "pm_peak").sum()),
            "severe_or_worse_minutes": 2 * int(np.isin(tiers, ("severe_or_worse", "no_service")).sum()),
            "no_service_minutes": 2 * int((tiers == "no_service").sum()),
            "core_minutes": 2 * int(d["core"].sum()),
            "worst_line_tier": max(tiers, key=TIER_ORDER.index),
            "worst_stored_status": max(statuses, key=lambda s: TIER_ORDER.index(tier(STATUS_SEVERITY[s]))),
            "status_sequence": ">".join(s for i, s in enumerate(statuses) if i == 0 or s != statuses[i - 1]),
            "status_changes": int((statuses[1:] != statuses[:-1]).sum()),
            "reason_changes": int((reasons[1:] != reasons[:-1]).sum()) if len(reasons) else 0,
            "first_reason": reasons[0] if len(reasons) else "",
            "cause_labels": "+".join(labels), "cause_class": labels[0] if len(labels) == 1 else "mixed",
            "excluded_minutes": 2 * int(d["excluded"].sum()),
            "started_after": started_after, "start_censored": start_censored,
            "ended_by": ended_by, "end_estimated": end_estimated,
            "filled_minutes": 2 * int((d["imputation_status"] == "filled").sum()),
        }
        if record["line"] == "metropolitan":
            prints = [f for f in d["footprint"] if f]
            record["footprint_changes"] = sum(a != b for a, b in zip(prints, prints[1:]))
            record["unspecified_minutes"] = 2 * int(((d["parse_status"] == "unspecified")).sum())
            record["sections"] = ",".join(s for s in ALL_SECTIONS if any(s in x for x in d["sections"]))
        records.append(record)
    return slots, pd.DataFrame(records)


def section_episodes(slots):
    """Metropolitan section episodes and the long-format section slots they are built from."""
    met = slots[slots["line"] == "metropolitan"].reset_index(drop=True)
    col = {c: met[c].to_numpy(dtype=object) for c in ("episode_id", "service_date", "slot_start", "local_time",
                                                       "time_band", "status", "imputation_status", "parse_status",
                                                       "cause_class")}
    col.update({c: met[c].to_numpy(dtype=bool) for c in ("observed", "disrupted", "core")})
    index = met["slot_index"].to_numpy()
    bridge = met["bridged"].to_numpy()
    episodes, section_rows = [], []
    for section in ALL_SECTIONS:
        severity = np.array([s.get(section, "") for s in met["sections"]], dtype=object)
        affected = severity != ""
        # A bridged gap stays inside a section episode only if the section is affected on both sides.
        left = pd.Series(np.where(bridge, np.nan, affected.astype(float))).ffill().to_numpy()
        right = pd.Series(np.where(bridge, np.nan, affected.astype(float))).bfill().to_numpy()
        member = affected | (bridge & (left == 1) & (right == 1))
        run = _runs(member, index)
        directions = np.array([",".join(sorted({d for s, d, _ in f if s == section})) for f in met["footprint"]],
                              dtype=object)
        rows = np.flatnonzero(run)
        if not len(rows):
            continue
        frame = pd.DataFrame({"row": rows, "run": run[rows]})
        for _, g in frame.groupby("run"):
            r = g["row"].to_numpy()
            first_row, last_row = r[0], r[-1]
            sev = [s for s in severity[r] if s]
            section_id = f"{section}/{col['episode_id'][first_row]}/{met['slot_index'].iat[first_row]:03d}"
            if index[last_row] == SLOTS_PER_DAY - 1:
                ended_by = "end of service day (01:00)"
            elif not col["observed"][last_row + 1] and col["imputation_status"][last_row + 1] != "filled":
                ended_by = "not observed (gap)"
            elif not col["disrupted"][last_row + 1]:
                ended_by = col["status"][last_row + 1]
            elif col["parse_status"][last_row + 1] == "unspecified":
                ended_by = "location not stated"
            else:
                ended_by = "section no longer named"
            dirs = set(",".join(directions[r]).split(",")) - {""}
            episodes.append({
                "section_episode_id": section_id, "section": section, "episode_id": col["episode_id"][first_row],
                "service_date": col["service_date"][first_row], "start_local": col["local_time"][first_row],
                "start_band": col["time_band"][first_row],
                "elapsed_minutes": 2 * len(r), "affected_minutes": 2 * int(affected[r].sum()),
                "am_peak_minutes": 2 * int((affected[r] & (col["time_band"][r] == "am_peak")).sum()),
                "pm_peak_minutes": 2 * int((affected[r] & (col["time_band"][r] == "pm_peak")).sum()),
                "worst_severity": max(sev, key=RANK.get),
                "no_service_minutes": 2 * sum(s == "no_service" for s in sev),
                "severe_or_worse_minutes": 2 * sum(s in ("severe", "no_service") for s in sev),
                "core_minutes": 2 * int((affected[r] & col["core"][r]).sum()),
                "direction": "both" if (not dirs or "both" in dirs) else "+".join(sorted(dirs)),
                "start_censored": index[first_row] == 0, "ended_by": ended_by,
            })
            hit = r[affected[r]]
            section_rows.append(pd.DataFrame({
                "service_date": col["service_date"][hit], "slot_start": col["slot_start"][hit],
                "local_time": col["local_time"][hit], "time_band": col["time_band"][hit],
                "section": section, "severity": severity[hit], "direction": directions[hit],
                "core": col["core"][hit], "cause_class": col["cause_class"][hit],
                "section_episode_id": section_id, "episode_id": col["episode_id"][hit]}))
    section_slots = pd.concat(section_rows, ignore_index=True) if section_rows else pd.DataFrame()
    return pd.DataFrame(episodes), section_slots


def lineage(delay_tables, slots, window):
    """Map every delay-table row to exactly one outcome."""
    frames = []
    for line, rows in delay_tables.items():
        frame = pd.DataFrame(rows)
        frame["line"] = line
        frames.append(frame)
    rows = pd.concat(frames, ignore_index=True)
    rows["source"] = rows.get("source", pd.Series(None, index=rows.index, dtype=object)).fillna("monitor")
    rows["start"] = pd.to_datetime(rows["start_time"], utc=True, format="ISO8601")
    rows["slot"], hour, rows["service_date"] = place(rows["start"])
    rows["hour"] = hour
    end = pd.to_datetime(rows["end_time"], utc=True, format="ISO8601", errors="coerce")
    rows["end_slot"] = np.where(end.notna(), place(end.fillna(rows["start"]))[0], -1)
    rows["duration_minutes"] = pd.to_numeric(rows["duration_minutes"], errors="coerce")
    grid = slots[["line", "slot", "status", "disrupted", "episode_id", "observed"]].rename(
        columns={"status": "slot_status"})
    rows = rows.merge(grid, on=["line", "slot"], how="left")
    first = rows["line"].map(window["first"])
    weekday = pd.to_datetime(rows["service_date"]).dt.day_of_week
    outcome = np.select([
        rows["source"] == "backfill-hc-gap",
        rows["service_date"] < first,
        rows["service_date"] > window["last"],
        weekday >= 5,
        rows["hour"].between(1, 4),
        rows["episode_id"].notna(),
    ], [
        "no poll evidence (H&C gap estimate)",
        "outside window: before line's first complete day",
        "outside window: after last complete day",
        "outside window: weekend",
        "outside window: overnight",
        "mapped to episode",
    ], "in window but start slot not disrupted")
    rows["outcome"] = outcome
    rows["severity_matches_slot"] = np.where(rows["outcome"] == "mapped to episode",
                                             rows["severity"] == rows["slot_status"], None)
    # Episodes the row's polls touch: one for an in-window row; rows that start overnight or at the weekend
    # may continue into the next morning's episode.
    in_episode = slots.dropna(subset=["episode_id"])
    ep_by_slot = dict(zip(zip(in_episode["line"], in_episode["slot"]), in_episode["episode_id"]))
    touched = []
    for line, start, end, outcome_ in zip(rows["line"], rows["slot"], rows["end_slot"], rows["outcome"]):
        if outcome_.startswith("no poll evidence"):
            touched.append(())
            continue
        found = {ep_by_slot.get((line, x)) for x in range(int(start), int(max(end, start + 1)))}
        touched.append(tuple(sorted(found - {None})))
    rows["episodes_spanned"] = [len(t) for t in touched]
    rows["episodes_touched"] = ["+".join(t) for t in touched]
    return rows[["line", "RowKey", "PartitionKey", "source", "severity", "start_time", "end_time", "duration_minutes",
                 "ended_by", "end_estimated", "service_date", "slot", "end_slot", "slot_status", "episode_id",
                 "outcome", "severity_matches_slot", "episodes_spanned", "episodes_touched", "reason"]]


def build(result, delay_tables):
    """Everything CP5 and the later analyses need, from clean() output and the raw delay tables."""
    slots = annotate(result["slots"])
    slots, episodes = line_episodes(slots, result["gaps"])
    sec_episodes, section_slots = section_episodes(slots)
    rows = lineage(delay_tables, slots, result["window"])
    started = rows[rows["outcome"] == "mapped to episode"].groupby("episode_id").size()
    touched = rows[["episode_id", "episodes_touched"]].assign(
        touched=rows["episodes_touched"].str.split("+")).explode("touched")
    carried = touched[touched["touched"].ne("") & touched["touched"].ne(touched["episode_id"])].groupby("touched").size()
    episodes["delay_rows"] = episodes["episode_id"].map(started).fillna(0).astype(int)
    episodes["delay_rows_carried_in"] = episodes["episode_id"].map(carried).fillna(0).astype(int)
    return {"slots": slots, "episodes": episodes, "section_episodes": sec_episodes,
            "section_slots": section_slots, "lineage": rows}
