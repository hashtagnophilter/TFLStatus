"""Metropolitan line station graph and reason-text parser (plan: "How the reason parser works").

parse_reason(text, status) splits TfL's free-text reason into clauses. Each clause has a
severity, a location (route, whole line, rest of line, a single station or unspecified) and an
optional direction. Locations are mapped to commuter sections on the station graph. Station
names that only appear in the cause ("due to a signal failure at Neasden") are kept as cause
locations and never as affected sections.
"""

import re
from collections import deque
from dataclasses import dataclass, field
from functools import lru_cache

# Each section is a path of stations. Stations shared by two sections are junctions.
# Met trains run through West Hampstead-Neasden without stopping; they are kept so a cause
# or location named there maps to the right section.
SECTIONS = {
    "city": ["Aldgate", "Liverpool Street", "Moorgate", "Barbican", "Farringdon",
             "King's Cross St. Pancras", "Euston Square", "Great Portland Street", "Baker Street"],
    "inner_trunk": ["Baker Street", "Finchley Road", "West Hampstead", "Kilburn", "Willesden Green",
                    "Dollis Hill", "Neasden", "Wembley Park"],
    "outer_trunk": ["Wembley Park", "Preston Road", "Northwick Park", "Harrow-on-the-Hill"],
    "uxbridge": ["Harrow-on-the-Hill", "West Harrow", "Rayners Lane", "Eastcote", "Ruislip Manor",
                 "Ruislip", "Ickenham", "Hillingdon", "Uxbridge"],
    "north_trunk": ["Harrow-on-the-Hill", "North Harrow", "Pinner", "Northwood Hills", "Northwood",
                    "Moor Park"],
    "watford": ["Moor Park", "Croxley", "Watford"],
    "amersham": ["Moor Park", "Rickmansworth", "Chorleywood", "Chalfont & Latimer", "Amersham"],
    "chesham": ["Chalfont & Latimer", "Chesham"],
}
SECTION_NAMES = {
    "city": "City (Aldgate - Baker Street)",
    "inner_trunk": "Inner trunk (Baker Street - Wembley Park)",
    "outer_trunk": "Outer trunk (Wembley Park - Harrow)",
    "uxbridge": "Uxbridge branch",
    "north_trunk": "North trunk (Harrow - Moor Park)",
    "watford": "Watford branch",
    "amersham": "Amersham branch",
    "chesham": "Chesham branch",
}
ALL_SECTIONS = tuple(SECTIONS)

# (pattern on normalised text, canonical station, note). Where two names start the same way the
# longer one is listed first (Aldgate East, Ruislip Manor, Northwood Hills).
ALIASES = [
    (r"aldgate east", "Aldgate", "not a Met station; read as Aldgate"),
    (r"aldgate|aldgtate|algate", "Aldgate", ""),
    (r"liverpool street", "Liverpool Street", ""),
    (r"moorgate", "Moorgate", ""),
    (r"barbican", "Barbican", ""),
    (r"farringdon", "Farringdon", ""),
    (r"kings cross(?: st pancras)?", "King's Cross St. Pancras", ""),
    (r"euston square", "Euston Square", ""),
    (r"great portland street", "Great Portland Street", ""),
    (r"baker street", "Baker Street", ""),
    (r"finchley road", "Finchley Road", ""),
    (r"west hampstead", "West Hampstead", "Met trains do not stop here"),
    (r"kilburn", "Kilburn", "Met trains do not stop here"),
    (r"willesden green", "Willesden Green", "Met trains do not stop here"),
    (r"dollis hill", "Dollis Hill", "Met trains do not stop here"),
    (r"neasden", "Neasden", "Met trains do not stop here (depot)"),
    (r"wembley park|wembely park", "Wembley Park", ""),
    (r"preston road", "Preston Road", ""),
    (r"northwick park", "Northwick Park", ""),
    (r"harrow (?:on|in) (?:the )?hill|harrow(?! and wealdstone)", "Harrow-on-the-Hill", ""),
    (r"west harrow", "West Harrow", ""),
    (r"rayners lane", "Rayners Lane", ""),
    (r"eastcote", "Eastcote", ""),
    (r"ruislip manor", "Ruislip Manor", ""),
    (r"ruislip", "Ruislip", ""),
    (r"ickenham", "Ickenham", ""),
    (r"hillingdon", "Hillingdon", ""),
    (r"uxbridge", "Uxbridge", ""),
    (r"north harrow", "North Harrow", ""),
    (r"pinner", "Pinner", ""),
    (r"northwood hills", "Northwood Hills", ""),
    (r"northwood", "Northwood", ""),
    (r"moor park", "Moor Park", ""),
    (r"croxley", "Croxley", ""),
    (r"watford(?! junction)", "Watford", ""),
    (r"rickmansworth", "Rickmansworth", ""),
    (r"chorleywood", "Chorleywood", ""),
    (r"chalfont(?: and latimer)?", "Chalfont & Latimer", ""),
    (r"amersham|amesham", "Amersham", ""),
    (r"chesham", "Chesham", ""),
]
_ALIAS_RE = re.compile("|".join(f"(?P<a{i}>\\b(?:{p})\\b)" for i, (p, _, _) in enumerate(ALIASES)))
STATION = r"\b(?:" + "|".join(p for p, _, _ in ALIASES) + r")\b"
_GLUED_TO_RE = re.compile(r"\b(" + "|".join(p for p, _, _ in ALIASES) + r")to\s")
STATION_LIST = rf"{STATION}(?:\s*(?:/|,|\bor\b)\s*{STATION})*"

# Severity phrases, worst first. Ranks are used to pick the worst clause covering a section.
SEVERITIES = [
    ("no_service", r"\bno (?:metropolitan line )?service\b|\b(?:part )?suspended\b|"
                   r"\bservice is not expected to resume\b|\b(?:part|planned) closure\b|\bline is closed\b|"
                   r"\bno severe(?= between)"),  # TfL typo for "No service between"
    ("severe", r"\bsevere delays?\b"),
    ("reduced", r"\breduced (?:frequency|service|timetable)\b"),
    ("minor", r"\bminors? delays?\b"),
    ("special", r"\bspecial service\b"),
    ("good", r"\bgood service\b"),
]
RANK = {name: i for i, (name, _) in enumerate(reversed(SEVERITIES))}  # good=0 ... no_service=5
DISRUPTIVE = {"no_service", "severe", "reduced", "minor", "special"}
_SEVERITY_RE = re.compile("|".join(f"(?P<{n}>{p})" for n, p in SEVERITIES))
# Everything after one of these is the cause or travel advice, not the affected location.
_CAUSE_RE = re.compile(r"\b(?:due to|while|following|because|as a result|caused by|owing to|to allow|"
                       r"the next|the last|next (?:north|south|east|west)bound|tickets?|customers|"
                       r"for trains to|change at|if you are)\b")
_TRUE_CAUSE_RE = re.compile(r"\b(?:due to|while|following|because|as a result|caused by|owing to)\b")
_ADVICE_RE = re.compile(r"\b(?:the next|the last|next (?:north|south|east|west)bound|tickets?|customers|"
                        r"for trains to|change at|if you are)\b")
_DIRECTION_RE = re.compile(r"\b(north|south|east|west)bound only\b|\bonly (north|south|east|west)bound\b")
_WHOLE_RE = re.compile(r"\b(?:entire|whole|full) (?:of the )?line\b|\ball of the line\b")
_REST_RE = re.compile(r"\brest of (?:the )?line\b|\bon the rest of the\b")
_JOIN = r"(?:and|to)(?:\s+(?:and|to))*"
_ROUTE_RE = re.compile(rf"\bbetween ({STATION_LIST}),? {_JOIN} ({STATION_LIST})|"
                       rf"\b(?:from )?({STATION_LIST}) to ({STATION_LIST})|"
                       rf"(?:delays|service|suspended|closure) ({STATION_LIST}) and ({STATION_LIST})")
# "between Wembley Park/Uxbridge/Watford": first station to each of the others.
_LIST_ROUTE_RE = re.compile(rf"\bbetween ({STATION}(?:\s*/\s*|\s+){STATION_LIST})")
_BARE_DIRECTION_RE = re.compile(r"\b(north|south|east|west)bound\b")
_OUTLOOK_RE = re.compile(r"\bservice is not expected to resume\b")
STATUS_FULL_SUSPENSION = {"Suspended", "Planned Closure"}


def _graph():
    edges = {}
    for section, stations in SECTIONS.items():
        for a, b in zip(stations, stations[1:]):
            edges.setdefault(a, {})[b] = section
            edges.setdefault(b, {})[a] = section
    return edges


GRAPH = _graph()
STATION_SECTIONS = {s: {sec for sec, names in SECTIONS.items() if s in names} for s in GRAPH}
ALL_EDGES = frozenset(tuple(sorted((a, b))) for a, neighbours in GRAPH.items() for b in neighbours)


@lru_cache(maxsize=None)
def route_edges(a, b):
    """Undirected station-to-station edges on the line's unique path."""
    if a == b:
        return frozenset()
    previous, queue = {a: None}, deque([a])
    while queue:
        here = queue.popleft()
        for there in GRAPH[here]:
            if there not in previous:
                previous[there] = here
                queue.append(there)
    if b not in previous:
        raise ValueError(f"No route from {a} to {b}")
    edges, here = set(), b
    while previous[here] is not None:
        edges.add(tuple(sorted((here, previous[here]))))
        here = previous[here]
    return frozenset(edges)


def route_sections(a, b):
    """Sections on the (unique, because the line is a tree) path between two stations."""
    return {GRAPH[x][y] for x, y in route_edges(a, b)}


def normalise(text):
    t = (text or "").lower().replace("\u2019", "'").replace("'", "").replace("&", " and ")
    t = re.sub(r"\bst\.\s*pancras", "st pancras", t)
    t = re.sub(r"\bbaker (?:str|st)\b\.?(?=\s+(?:and|to|or)\b)", "baker street", t)
    t = re.sub(r"\bbaker (?:str|st)\b", "baker street", t)
    t = re.sub(r"[\s\-\u2013]+", " ", t)
    t = re.sub(r"\bservicewhile\b", "service while", t)
    t = _GLUED_TO_RE.sub(r"\1 to ", t)  # "aldgateto baker street" -> "aldgate to baker street"
    return t.strip()


def stations_in(text):
    """[(canonical, raw spelling, note)] in order of appearance."""
    found = []
    for m in _ALIAS_RE.finditer(text):
        index = int(m.lastgroup[1:])
        _, canonical, note = ALIASES[index]
        found.append((canonical, m.group(0), note))
    return found


def _station_names(text):
    return [s for s, _, _ in stations_in(text)]


@dataclass
class Clause:
    severity: str
    text: str
    location: str  # route | whole | rest | station | unspecified | failed
    sections: set = field(default_factory=set)
    direction: str = ""
    stations: list = field(default_factory=list)
    note: str = ""
    edges: set = field(default_factory=set)
    points: set = field(default_factory=set)


@dataclass
class Parsed:
    status: str  # full | partial | unspecified | failed | good
    clauses: list
    sections: dict  # section -> worst severity named for it (only disruptive severities)
    unspecified: str  # worst severity of clauses with no location ("" if none)
    worst: str  # worst severity in any clause
    directions: set
    cause_stations: list
    aliases: list  # [(raw, canonical, note)]


def _sentences(text):
    body = re.sub(r"^\s*metropolitan line\s*:\s*", "", text)
    return [s.strip() for s in re.split(r"(?<=[a-z0-9)])\.(?=\s|[a-z]|$)|\n", body) if s.strip()]


def _clauses(sentence):
    hits = list(_SEVERITY_RE.finditer(sentence))
    out = []
    for i, m in enumerate(hits):
        start = 0 if i == 0 else m.start()
        end = hits[i + 1].start() if i + 1 < len(hits) else len(sentence)
        out.append((m.lastgroup, sentence[start:end].strip()))
    return out


def _locate(severity, text):
    cut = _CAUSE_RE.search(text)
    place = text[:cut.start()] if cut else text
    direction = ""
    d = _DIRECTION_RE.search(place)
    if d:
        direction = (d.group(1) or d.group(2)) + "bound"
    clause = Clause(severity, text, "unspecified", direction=direction)
    routes = list(_ROUTE_RE.finditer(place))
    if routes:
        clause.location = "route"
        for r in routes:
            groups = [g for g in r.groups() if g is not None]
            starts, ends = _station_names(groups[0]), _station_names(groups[1])
            if r.group(5):
                clause.note = "read as 'between' (word missing in TfL text)"
            clause.stations += starts + ends
            for a in starts:
                for b in ends:
                    edges = route_edges(a, b)
                    clause.edges.update(edges)
                    clause.sections |= {GRAPH[x][y] for x, y in edges} or STATION_SECTIONS[a]
                    if not edges:
                        clause.points.add(a)
        return clause
    listed = _LIST_ROUTE_RE.search(place)
    if listed:
        names = _station_names(listed.group(1))
        clause.location, clause.stations = "route", names
        clause.note = "list without 'and': read as first station to each of the others"
        for b in names[1:]:
            edges = route_edges(names[0], b)
            clause.edges.update(edges)
            clause.sections |= {GRAPH[x][y] for x, y in edges}
        return clause
    if _REST_RE.search(place):
        clause.location = "rest"
        return clause
    if _WHOLE_RE.search(place):
        clause.location, clause.sections = "whole", set(ALL_SECTIONS)
        clause.edges = set(ALL_EDGES)
        return clause
    if "between" in place:
        clause.location, clause.note = "failed", "could not read the stations after 'between'"
        return clause
    named = _station_names(place)
    if named:
        clause.location, clause.stations = "station", named
        clause.points = set(named)
        for s in named:
            clause.sections |= STATION_SECTIONS[s]
        if any(len(STATION_SECTIONS[s]) > 1 for s in named):
            clause.note = "junction station: every section meeting there is included"
    return clause


def _cause_text(text):
    """Text of the stated cause: after 'due to'/'while'/..., stopping at travel advice."""
    cause = _TRUE_CAUSE_RE.search(text)
    if not cause:
        return ""
    rest = text[cause.end():]
    advice = _ADVICE_RE.search(rest)
    return rest[:advice.start()] if advice else rest


def parse_reason(text, status=None):
    norm = normalise(text)
    clauses = [_locate(sev, body) for sentence in _sentences(norm) for sev, body in _clauses(sentence)]
    if any(c.location != "unspecified" for c in clauses if c.severity in DISRUPTIVE):
        clauses = [c for c in clauses if not (c.location == "unspecified" and _OUTLOOK_RE.search(c.text))]
    for before, c in zip(clauses, clauses[1:]):
        bare = _BARE_DIRECTION_RE.search(c.text)
        if c.location == "unspecified" and bare and before.location == "route" and before.direction:
            c.location, c.sections, c.stations = "route", set(before.sections), list(before.stations)
            c.edges, c.points = set(before.edges), set(before.points)
            c.direction = bare.group(1) + "bound"
            c.note = "direction only: same stretch as the previous clause"
    for c in clauses:
        if c.text.startswith("no severe between"):
            c.note = "; ".join(filter(None, [c.note, "TfL typo 'No severe between' read as 'No service between'"]))
        if c.location == "unspecified" and c.severity == "no_service" and status in STATUS_FULL_SUSPENSION:
            c.location, c.sections, c.note = "whole", set(ALL_SECTIONS), f"stored status '{status}' covers the whole line"
            c.edges = set(ALL_EDGES)
    # A stretch named for one direction only is still part of "the rest of the line" in the other direction.
    named = set().union(*(c.sections for c in clauses if c.location in {"route", "station", "whole"}
                          and not c.direction)) if clauses else set()
    named_edges = set().union(*(c.edges for c in clauses if c.location in {"route", "whole"}
                                and not c.direction)) if clauses else set()
    for c in clauses:
        if c.location == "rest":
            c.sections = set(ALL_SECTIONS) - named
            c.edges = set(ALL_EDGES) - named_edges
    sections = {}
    for c in clauses:
        if c.severity in DISRUPTIVE:
            for s in c.sections:
                if s not in sections or RANK[c.severity] > RANK[sections[s]]:
                    sections[s] = c.severity
    disruptive = [c for c in clauses if c.severity in DISRUPTIVE]
    located = [c for c in disruptive if c.location in {"route", "station", "whole", "rest"}]
    unlocated = [c for c in disruptive if c.location in {"unspecified", "failed"}]
    if not clauses:
        parse_status = "failed"
    elif not disruptive:
        parse_status = "good"
    elif any(c.location == "failed" for c in disruptive) and not located:
        parse_status = "failed"
    elif not located:
        parse_status = "unspecified"
    elif unlocated or any(c.note.startswith("junction") for c in located):
        parse_status = "partial"
    else:
        parse_status = "full"
    worst_unspecified = max((c.severity for c in unlocated), key=RANK.get, default="")
    worst = max((c.severity for c in clauses), key=RANK.get, default="")
    cut_text = " ".join(_cause_text(c.text) for c in clauses)
    return Parsed(parse_status, clauses, sections, worst_unspecified, worst,
                  {c.direction for c in clauses if c.direction},
                  sorted(set(_station_names(cut_text))),
                  [(raw, canonical, note) for canonical, raw, note in stations_in(norm)])


# Stored TfL status -> severity on the same scale as parsed clauses.
STATUS_SEVERITY = {
    "Good Service": "good", "Minor Delays": "minor", "Severe Delays": "severe", "Reduced Service": "reduced",
    "Part Suspended": "no_service", "Suspended": "no_service", "Part Closure": "no_service",
    "Planned Closure": "no_service", "Special Service": "special", "Service Closed": "good",
}
TIERS = {"any": {"minor", "reduced", "special", "severe", "no_service"}, "severe_or_worse": {"severe", "no_service"},
         "no_service": {"no_service"}}


def tier(severity):
    """Highest tier a severity reaches: no_service > severe_or_worse > any > none."""
    for name in ("no_service", "severe_or_worse", "any"):
        if severity in TIERS[name]:
            return name
    return "none"


def describe(parsed):
    """One-line summary for review tables."""
    parts = [f"{SECTION_NAMES[s].split(' (')[0]}: {v}" for s, v in
             sorted(parsed.sections.items(), key=lambda x: ALL_SECTIONS.index(x[0]))]
    if parsed.unspecified:
        parts.append(f"location not stated: {parsed.unspecified}")
    if parsed.directions:
        parts.append("direction: " + "/".join(sorted(parsed.directions)))
    return "; ".join(parts) or "no disrupted section"


def footprint(parsed):
    """Sorted ((section, direction, severity), ...) for located disruptive clauses.

    direction is "both" unless the clause names one. Used to detect footprint changes.
    """
    worst = {}
    for c in parsed.clauses:
        if c.severity not in DISRUPTIVE:
            continue
        for s in c.sections:
            key = (s, c.direction or "both")
            if key not in worst or RANK[c.severity] > RANK[worst[key]]:
                worst[key] = c.severity
    return tuple(sorted((s, d, v) for (s, d), v in worst.items()))
