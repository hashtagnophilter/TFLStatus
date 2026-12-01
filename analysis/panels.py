"""Analysis-ready tables built from the incident output (incidents.build).

Measures follow the confirmed definitions:
- usable time = observed or filled two-minute slots; missing slots are never treated as Good Service;
- excluded time = slots tagged only as strike or planned closure; they leave both parts of a reliability share;
- core disruption = disrupted and not excluded, split into tiers: any, severe or worse, no service.
"""

from functools import lru_cache

import numpy as np
import pandas as pd

from .clean import SLOTS_PER_DAY
from .met_sections import ALL_SECTIONS, DISRUPTIVE, parse_reason, route_edges

COMPARED = ("metropolitan", "bakerloo", "circle")
BANDS = ("am_peak", "pm_peak", "off_peak")
LINE_NAMES = {"metropolitan": "Metropolitan", "bakerloo": "Bakerloo", "circle": "Circle",
              "hammersmith-city": "Hammersmith & City"}
TIERS = ("any", "severe", "no_service")
TIER_NAMES = {"any": "any disruption", "severe": "severe delays or worse", "no_service": "no service on part of line"}
SEVERE_TIERS = ("severe_or_worse", "no_service")
FIRST_HALF_END = pd.Timestamp("2026-06-30").date()

# A commute is a one-hour journey starting at any two-minute slot that lets it finish inside the peak.
COMMUTE_SLOTS = 30
PEAK_SLOTS = {"am_peak": (45, 135), "pm_peak": (330, 420)}  # slot_index range [start, end) from 05:00 London
COMMUTE_MINUTES = tuple(range(0, COMMUTE_SLOTS * 2 + 1, 2))
COMMUTE_HISTOGRAM_COLUMNS = tuple(f"windows_{minutes}m" for minutes in COMMUTE_MINUTES)
INBOUND = {"southbound", "eastbound"}
OUTBOUND = {"northbound", "westbound"}
JOURNEYS = {
    "Amersham - Baker Street": ("Amersham", "Baker Street"),
    "Chesham - Baker Street": ("Chesham", "Baker Street"),
    "Watford - Baker Street": ("Watford", "Baker Street"),
    "Uxbridge - Baker Street": ("Uxbridge", "Baker Street"),
    "Harrow-on-the-Hill - Aldgate": ("Harrow-on-the-Hill", "Aldgate"),
}
JOURNEY_EDGES = {name: route_edges(*ends) for name, ends in JOURNEYS.items()}
JOURNEY_STATIONS = {name: frozenset(station for edge in edges for station in edge)
                    for name, edges in JOURNEY_EDGES.items()}


def slot_flags(slots):
    """One row per line and slot with 0/1 measure columns."""
    s = slots
    usable = s["imputation_status"].isin(("observed", "filled")).to_numpy()
    tier = s["line_tier"].to_numpy()
    core = s["core"].to_numpy(dtype=bool)
    return pd.DataFrame({
        "line": s["line"].to_numpy(), "service_date": s["service_date"].to_numpy(),
        "slot_index": s["slot_index"].to_numpy(), "hour": s["hour"].to_numpy(), "band": s["time_band"].to_numpy(),
        "usable": usable.astype(int), "excluded": s["excluded"].to_numpy(dtype=int),
        "raw": s["disrupted"].to_numpy(dtype=int),
        "any": core.astype(int),
        "severe": (core & np.isin(tier, SEVERE_TIERS)).astype(int),
        "no_service": (core & (tier == "no_service")).astype(int),
    })


def add_calendar(frame):
    dates = pd.to_datetime(frame["service_date"])
    frame["weekday"] = dates.dt.day_name()
    frame["month"] = dates.dt.strftime("%Y-%m")
    frame["week"] = dates.dt.strftime("%G-W%V")
    frame["half"] = np.where(frame["service_date"] <= FIRST_HALF_END, "Feb-Jun", "Jul-Nov")
    return frame


def panel(flags, by=("line", "service_date", "band")):
    """Counts per group; `den` is the reliability denominator (usable time minus excluded time)."""
    out = flags.groupby(list(by), sort=True)[["usable", "excluded", "raw", *TIERS]].sum().reset_index()
    out["den"] = out["usable"] - out["excluded"]
    return add_calendar(out)


def day_panel(flags):
    return panel(flags, ("line", "service_date"))


def _matrix(frame, value, dates):
    m = frame.pivot(index="service_date", columns="slot_index", values=value)
    return m.reindex(index=dates, columns=range(SLOTS_PER_DAY)).fillna(0).to_numpy(dtype=bool)


def _windows(ok, hit, band, include_minutes=False):
    """Per day: complete windows, windows hit, and optionally counts by disrupted minutes."""
    start, end = PEAK_SLOTS[band]
    ok_cum = np.concatenate([np.zeros((len(ok), 1)), np.cumsum(ok, axis=1)], axis=1)
    hit_cum = np.concatenate([np.zeros((len(hit), 1)), np.cumsum(hit, axis=1)], axis=1)
    starts = np.arange(start, end - COMMUTE_SLOTS + 1)
    full = (ok_cum[:, starts + COMMUTE_SLOTS] - ok_cum[:, starts]) == COMMUTE_SLOTS
    hit_slots = hit_cum[:, starts + COMMUTE_SLOTS] - hit_cum[:, starts]
    complete, hit_count = full.sum(axis=1), (full & (hit_slots > 0)).sum(axis=1)
    if not include_minutes:
        return complete, hit_count
    histogram = np.column_stack([(full & (hit_slots == n)).sum(axis=1) for n in range(COMMUTE_SLOTS + 1)])
    return complete, hit_count, histogram


def _commute_frame(line, journey, band, dates, ok, hit):
    complete, hits, histogram = _windows(ok, hit, band, include_minutes=True)
    return pd.DataFrame({"line": line, "journey": journey, "band": band, "service_date": dates,
                         "windows": complete, "hit": hits,
                         **{name: histogram[:, i] for i, name in enumerate(COMMUTE_HISTOGRAM_COLUMNS)}})


def line_commutes(flags, lines=COMPARED, tier="any"):
    """Commute windows per line, day and peak, at line level (disruption anywhere on the line)."""
    rows = []
    for line in lines:
        f = flags[flags["line"] == line]
        dates = sorted(f["service_date"].unique())
        ok = _matrix(f, "usable", dates) & ~_matrix(f, "excluded", dates)
        hit = _matrix(f, tier, dates)
        for band in PEAK_SLOTS:
            rows.append(_commute_frame(line, "whole line", band, dates, ok, hit))
    return add_calendar(pd.concat(rows, ignore_index=True))


def _direction_ok(direction, band, any_direction):
    if any_direction or direction in ("both", ""):
        return True
    return direction in (INBOUND if band == "am_peak" else OUTBOUND)


@lru_cache(maxsize=16384)
def _journey_parse(reason, status):
    return parse_reason(reason, status)


def _clause_hits_journey(clause, clauses, edges, stations, band, any_direction):
    if clause.location != "rest":
        return (_direction_ok(clause.direction, band, any_direction)
                and (bool(clause.edges & edges) or bool(clause.points & stations)))
    for candidate in (("am_peak", "pm_peak") if any_direction else (band,)):
        if not _direction_ok(clause.direction, candidate, False):
            continue
        named = set().union(*(c.edges for c in clauses if c.location in {"route", "whole"}
                              and c.direction and _direction_ok(c.direction, candidate, False)))
        if (clause.edges & edges) - named:
            return True
    return False


@lru_cache(maxsize=131072)
def _met_journey_hit(reason, status, journey, band, any_direction=False, tier="any", unspecified_whole_line=False):
    if not isinstance(reason, str) or not reason.strip():
        return unspecified_whole_line
    parsed = _journey_parse(reason, status)
    allowed = {"severe", "no_service"} if tier == "severe" else DISRUPTIVE
    if unspecified_whole_line and parsed.unspecified in allowed:
        return True
    edges, stations = JOURNEY_EDGES[journey], JOURNEY_STATIONS[journey]
    return any(c.severity in allowed
               and _clause_hits_journey(c, parsed.clauses, edges, stations, band, any_direction)
               for c in parsed.clauses)


def met_journey_commutes(slots, unspecified_whole_line=False, any_direction=False, tier="any"):
    """Commute windows for typical Metropolitan journeys (inbound in the morning, outbound in the evening).

    A slot hits a journey only if a parsed clause overlaps its station edges or names one of its stations in that
    direction. Location-free clauses are left out (primary) or treated as whole-line (sensitivity).
    """
    met = slots[slots["line"] == "metropolitan"]
    dates = sorted(met["service_date"].unique())
    flags = slot_flags(met)
    ok = _matrix(flags, "usable", dates) & ~_matrix(flags, "excluded", dates)
    core = met["core"].to_numpy(dtype=bool).copy()
    if tier == "severe":
        core &= np.isin(met["line_tier"].to_numpy(), SEVERE_TIERS)
    reasons, statuses = met["reason"].to_numpy(), met["status"].to_numpy()
    rows = []
    for journey in JOURNEYS:
        for band in PEAK_SLOTS:
            hit = np.zeros(len(met), dtype=bool)
            for i in np.flatnonzero(core):
                hit[i] = _met_journey_hit(reasons[i], statuses[i], journey, band, any_direction, tier,
                                          unspecified_whole_line)
            frame = flags.assign(hit=hit.astype(int))
            rows.append(_commute_frame("metropolitan", journey, band, dates, ok, _matrix(frame, "hit", dates)))
    return add_calendar(pd.concat(rows, ignore_index=True))


def section_flags(slots):
    """Metropolitan slot x section flags (core time only), joined to the line's denominator."""
    met = slots[slots["line"] == "metropolitan"].reset_index(drop=True)
    flags = slot_flags(met)
    records = []
    for section in ALL_SECTIONS:
        severity = np.array([s.get(section, "") for s in met["sections"]], dtype=object)
        affected = (severity != "") & met["core"].to_numpy(dtype=bool)
        records.append(flags.assign(
            section=section,
            any=affected.astype(int),
            severe=(affected & np.isin(severity, ("severe", "no_service"))).astype(int),
            no_service=(affected & (severity == "no_service")).astype(int)))
    return pd.concat(records, ignore_index=True)
