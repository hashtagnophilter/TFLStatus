"""Checkpoint 5: join slots into incidents, tag causes and account for every delay-table row.

Run: .venv/bin/python -m analysis.cp5_incident_check [--export DIR] [--until YYYY-MM-DD]
Writes analysis/output/incidents/{line_episodes.csv, section_episodes.csv, lineage.csv, slots_enriched.csv.gz,
section_slots.csv.gz} and analysis/output/cp5/{cp5_incident_check.md, cp5_incident_check.json,
strike_closure_dates.csv, manifest.json}.
"""

import argparse
import json
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from .clean import clean
from .incidents import build
from .load import LINES, OUTPUT, STATE, latest_export, load_export, provenance
from .met_sections import ALL_SECTIONS

SEED = 20261127
SHARED_FROM = date(2026, 2, 10)
USABLE = ("observed", "filled")
CLASSES = ("unplanned", "late_finish", "strike_recovery", "mixed", "strike", "planned")


def _pct(x):
    return f"{100 * x:.1f}%"


def _minutes(values):
    v = pd.Series(values, dtype=float)
    return {"n": int(len(v)), "mean": round(float(v.mean()), 1) if len(v) else None,
            "median": float(v.median()) if len(v) else None, "p90": float(v.quantile(0.9)) if len(v) else None,
            "max": float(v.max()) if len(v) else None}


def reconcile(out, cp4_json):
    slots, episodes, sections = out["slots"], out["episodes"], out["section_episodes"]
    lines = {}
    for line in LINES:
        s, e = slots[slots["line"] == line], episodes[episodes["line"] == line]
        lines[line] = {"disruptedSlotMinutes": 2 * int(s["disrupted"].sum()),
                       "episodeDisruptedMinutes": int(e["disrupted_minutes"].sum()),
                       "bridgedMinutes": int(e["bridged_minutes"].sum()),
                       "elapsedMinusDisrupted": int((e["elapsed_minutes"] - e["disrupted_minutes"]).sum()),
                       "coreSlotMinutes": 2 * int(s["core"].sum()), "episodeCoreMinutes": int(e["core_minutes"].sum())}
        lines[line]["exact"] = (lines[line]["disruptedSlotMinutes"] == lines[line]["episodeDisruptedMinutes"]
                                and lines[line]["bridgedMinutes"] == lines[line]["elapsedMinusDisrupted"]
                                and lines[line]["coreSlotMinutes"] == lines[line]["episodeCoreMinutes"])
    by_section = sections.groupby("section")["affected_minutes"].sum()
    cp4 = json.loads(cp4_json.read_text())["slotsBySection"] if cp4_json.exists() else {}
    section_rows = {k: {"sectionEpisodeMinutes": int(by_section.get(k, 0)), "cp4Minutes": 2 * cp4[k] if k in cp4 else None}
                    for k in ALL_SECTIONS}
    for v in section_rows.values():
        v["exact"] = v["sectionEpisodeMinutes"] == v["cp4Minutes"]
    return {"lines": lines, "sections": section_rows,
            "allExact": all(v["exact"] for v in lines.values()) and all(v["exact"] for v in section_rows.values())}


def lineage_summary(out, raw_counts):
    rows, episodes, slots = out["lineage"], out["episodes"], out["slots"]
    table = rows.groupby(["outcome", "line"]).size().unstack(fill_value=0).reindex(columns=LINES, fill_value=0)
    mapped = rows[rows["outcome"] == "mapped to episode"]
    runs = episodes["status_changes"] + 1
    accounted = episodes["delay_rows"] + episodes["delay_rows_carried_in"]
    # Row duration vs our disrupted minutes over the same polls.
    disrupted = set(zip(slots.loc[slots["disrupted"], "line"], slots.loc[slots["disrupted"], "slot"]))
    usable = set(zip(slots.loc[slots["imputation_status"].isin(USABLE), "line"],
                     slots.loc[slots["imputation_status"].isin(USABLE), "slot"]))
    ours, unusable = [], []
    for line, start, end in zip(mapped["line"], mapped["slot"], mapped["end_slot"]):
        span = range(int(start), int(end if end > start else start + 1))
        ours.append(2 * sum((line, x) in disrupted for x in span))
        unusable.append(2 * sum((line, x) not in usable for x in span))
    diff = mapped["duration_minutes"].to_numpy() - np.array(ours)
    gap = np.array(unusable)
    explained_by_gaps = (np.abs(diff) <= 2) | ((diff > 0) & (diff <= gap + 2))
    biggest = mapped.assign(ours=ours, diff=diff, missing=gap).loc[~explained_by_gaps].reindex(
        columns=["line", "start_time", "end_time", "duration_minutes", "ours", "missing", "ended_by", "end_estimated"])
    no_rows = episodes[(episodes["delay_rows"] == 0) & (episodes["delay_rows_carried_in"] == 0)]
    return {
        "rawRows": raw_counts, "rowsAccounted": int(len(rows)), "everyRowOnce": int(len(rows)) == sum(raw_counts.values())
        and not rows.duplicated(["line", "RowKey"]).any(),
        "byOutcome": {k: {line: int(v) for line, v in r.items()} for k, r in table.iterrows()},
        "bySource": {f"{a} / {b}": int(n) for (a, b), n in mapped.groupby(["line", "source"]).size().items()},
        "severityMatchesSlot": {"yes": int((mapped["severity_matches_slot"] == True).sum()),  # noqa: E712
                                "no": int((mapped["severity_matches_slot"] == False).sum())},  # noqa: E712
        "rowsSpanningMoreThanOneEpisode": rows.loc[rows["episodes_spanned"] > 1,
                                                   ["line", "start_time", "end_time", "outcome", "episodes_touched"]
                                                   ].to_dict("records"),
        "outsideRowsCarriedIntoEpisodes": int((rows["outcome"].str.startswith("outside")
                                               & (rows["episodes_touched"] != "")).sum()),
        "episodes": int(len(episodes)),
        "episodesWhereRowsEqualStatusRuns": int((accounted == runs).sum()),
        "episodesWithRowsCarriedIn": int((episodes["delay_rows_carried_in"] > 0).sum()),
        "episodesWithoutAnyRow": no_rows[["episode_id", "status_sequence", "disrupted_minutes"]].to_dict("records"),
        "rowMinutes": {"rows": int(len(mapped)), "within2": int((np.abs(diff) <= 2).sum()),
                       "rowLongerByMissingTime": int(((diff > 2) & explained_by_gaps).sum()),
                       "unexplained": int((~explained_by_gaps).sum()),
                       "rowTotal": int(mapped["duration_minutes"].sum()), "oursTotal": int(sum(ours))},
        "unexplainedRows": biggest.head(15).to_dict("records"),
    }


def episode_summary(out):
    e, se = out["episodes"], out["section_episodes"]
    by_line = {}
    for line in LINES:
        g = e[e["line"] == line]
        by_line[line] = {
            "episodes": int(len(g)), "minutes": _minutes(g["disrupted_minutes"]),
            "coreEpisodes": int((g["core_minutes"] > 0).sum()),
            "coreMinutes": _minutes(g.loc[g["core_minutes"] > 0, "core_minutes"]),
            "startCensored": int(g["start_censored"].sum()), "endEstimated": int(g["end_estimated"].sum()),
            "withStatusChange": int((g["status_changes"] > 0).sum()),
            "withReasonChange": int((g["reason_changes"] > 0).sum()),
            "endedBy": {k: int(v) for k, v in g["ended_by"].value_counts().items()},
            "worstTier": {k: int(v) for k, v in g["worst_line_tier"].value_counts().items()},
        }
    met = e[e["line"] == "metropolitan"]
    by_section = {}
    for section in ALL_SECTIONS:
        g = se[se["section"] == section]
        by_section[section] = {"episodes": int(len(g)), "minutes": _minutes(g["affected_minutes"]),
                               "endedBy": {k: int(v) for k, v in g["ended_by"].value_counts().items()},
                               "direction": {k: int(v) for k, v in g["direction"].value_counts().items()}}
    return {"byLine": by_line, "metFootprintChanges": int((met["footprint_changes"] > 0).sum()),
            "metEpisodesNamingNoSection": int((met["sections"] == "").sum()), "bySection": by_section}


def cause_summary(out):
    slots = out["slots"]
    d = slots[slots["disrupted"]]
    minutes = (2 * d.groupby(["line", "cause_class"]).size()).unstack(fill_value=0).reindex(
        index=LINES, columns=list(CLASSES), fill_value=0)
    labels = d[["line"]].assign(label=d["cause_labels"].str.split("+")).explode("label")
    label_minutes = (2 * labels.groupby(["line", "label"]).size()).unstack(fill_value=0).reindex(index=LINES,
                                                                                                fill_value=0)
    no_cause = 2 * d[d["cause_class"].eq("unplanned") & ~d["cause_stated"]].groupby("line").size()
    shared = slots[(slots["service_date"] >= SHARED_FROM) & slots["imputation_status"].isin(USABLE)]
    share = {}
    for line in LINES:
        g = shared[shared["line"] == line]
        kept = g[~g["excluded"]]
        share[line] = {"usableSlots": int(len(g)), "excludedSlots": int(g["excluded"].sum()),
                       "anyDisruption": float(g["disrupted"].mean()), "core": float(kept["core"].mean()),
                       "coreSevereOrWorse": float((kept["core"] & kept["line_tier"].isin(["severe_or_worse", "no_service"])).mean()),
                       "coreNoService": float((kept["core"] & (kept["line_tier"] == "no_service")).mean())}
    mixed = d[d["cause_class"] == "mixed"].groupby(["line", "cause_labels", "reason"]).size().rename("slots").reset_index()
    return {"minutesByClass": minutes.to_dict("index"), "minutesByLabel": label_minutes.to_dict("index"),
            "excludedMinutes": {k: 2 * int(v) for k, v in d.groupby("line")["excluded"].sum().items()}, "unplannedNoStatedCauseMinutes": no_cause.to_dict(),
            "disruptionShareSharedDates": share,
            "mixed": mixed.sort_values("slots", ascending=False).to_dict("records")}


def tier_summary(out):
    d = out["slots"][out["slots"]["disrupted"]]
    order = ["any", "severe_or_worse", "no_service"]
    stored = (2 * d.groupby(["line", "stored_tier"]).size()).unstack(fill_value=0).reindex(index=LINES, columns=order,
                                                                                          fill_value=0)
    line = (2 * d.groupby(["line", "line_tier"]).size()).unstack(fill_value=0).reindex(index=LINES, columns=order,
                                                                                      fill_value=0)
    return {"stored": stored.to_dict("index"), "line": line.to_dict("index"),
            "upgradedMinutes": {k: 2 * int(v) for k, v in (d["line_tier"] != d["stored_tier"]).groupby(d["line"]).sum().items()}}


def strike_closure_dates(out):
    slots = out["slots"]
    labels = slots["cause_labels"].str.split("+").map(set)
    d = slots[slots["disrupted"] & labels.map(lambda x: bool(x & {"strike", "strike_recovery", "planned"}))].copy()
    kinds = labels[d.index]
    d["kind"] = np.select([kinds.map(lambda x: "planned" in x), kinds.map(lambda x: "strike" in x)],
                          ["planned closure", "strike"], "strike recovery")
    rows = []
    for (day, kind, line), g in d.groupby(["service_date", "kind", "line"]):
        g = g.sort_values("slot")
        rows.append({"service_date": day, "weekday": pd.Timestamp(day).day_name(), "kind": kind, "line": line,
                     "minutes": 2 * len(g), "first": g["local_time"].iat[0], "last": g["local_time"].iat[-1],
                     "example": g["reason"].value_counts().index[0][:220]})
    return pd.DataFrame(rows)


def examples(out, n=6):
    e = out["episodes"]
    pool = e[(e["status_changes"] >= 2) & (e["cause_class"] == "unplanned")]
    picks = pool.sample(min(n, len(pool)), random_state=SEED).sort_values("episode_id")
    return picks[["episode_id", "start_local", "end_local", "disrupted_minutes", "status_sequence", "worst_line_tier",
                  "cause_labels", "started_after", "ended_by", "delay_rows", "delay_rows_carried_in"]].to_dict("records")


def summarise(out, result, raw_counts, cp4_json):
    window = result["window"]
    return {"window": {"first": {k: str(v) for k, v in window["first"].items()}, "last": str(window["last"]),
                       "sharedFrom": str(SHARED_FROM)},
            "reconcile": reconcile(out, cp4_json), "lineage": lineage_summary(out, raw_counts),
            "episodes": episode_summary(out), "causes": cause_summary(out), "tiers": tier_summary(out),
            "examples": examples(out)}


def _mins(m):
    return f"{m['mean']} / {m['median']:g}" if m["n"] else "-"


def to_markdown(s, dates):
    names = {"metropolitan": "Met", "bakerloo": "Bakerloo", "circle": "Circle", "hammersmith-city": "H&C"}
    r, ln, ep, c, t = s["reconcile"], s["lineage"], s["episodes"], s["causes"], s["tiers"]
    out = ["# CP5 incident check", "",
           f"Windows: Met from {s['window']['first']['metropolitan']}, Bakerloo from {s['window']['first']['bakerloo']}, "
           f"Circle and H&C from {s['window']['first']['circle']}, all to {s['window']['last']}. Shares on shared dates "
           f"use {s['window']['sharedFrom']} onwards. H&C is shown for completeness only.", "",
           "## 1. Minutes reconcile exactly", "| Line | Disrupted minutes (slots) | In episodes | Bridged short gaps | "
           "Core minutes (slots = episodes) | Exact |", "|---|---|---|---|---|---|"]
    out += [f"| {names[k]} | {v['disruptedSlotMinutes']:,} | {v['episodeDisruptedMinutes']:,} | {v['bridgedMinutes']} | "
            f"{v['coreSlotMinutes']:,} = {v['episodeCoreMinutes']:,} | {'yes' if v['exact'] else 'NO'} |"
            for k, v in r["lines"].items()]
    out += ["", "| Met section | Section-episode minutes | CP4 minutes | Exact |", "|---|---|---|---|"]
    out += [f"| {k} | {v['sectionEpisodeMinutes']:,} | {v['cp4Minutes'] if v['cp4Minutes'] is None else format(v['cp4Minutes'], ',')} | "
            f"{'yes' if v['exact'] else 'NO'} |" for k, v in r["sections"].items()]

    out += ["", "## 2. Every delay-table row accounted for exactly once",
            f"Rows in export: {sum(ln['rawRows'].values()):,}; rows in lineage: {ln['rowsAccounted']:,}; "
            f"each once: {'yes' if ln['everyRowOnce'] else 'NO'}.", "",
            "| Outcome | " + " | ".join(names[k] for k in LINES) + " |", "|---" * (len(LINES) + 1) + "|"]
    out += [f"| {k} | " + " | ".join(str(v[line]) for line in LINES) + " |" for k, v in ln["byOutcome"].items()]
    rm = ln["rowMinutes"]
    out += ["", f"- Severity on the row equals our slot's status at its start: {ln['severityMatchesSlot']['yes']:,} yes, "
                f"{ln['severityMatchesSlot']['no']} no.",
            f"- {ln['outsideRowsCarriedIntoEpisodes']} rows that start overnight carry on into the next morning's episode "
            f"({ln['episodesWithRowsCarriedIn']} episodes).",
            f"- Rows touching more than one episode: {len(ln['rowsSpanningMoreThanOneEpisode'])}"]
    out += [f"  - {x['line']} {x['start_time'][:16]} to {str(x['end_time'])[:16]} ({x['outcome']}): {x['episodes_touched']}"
            for x in ln["rowsSpanningMoreThanOneEpisode"]]
    out += [f"- Episodes where delay rows (starting in it or carried in) = status changes + 1: "
            f"{ln['episodesWhereRowsEqualStatusRuns']:,} of {ln['episodes']:,}.",
            f"- Episodes with no delay row at all: {len(ln['episodesWithoutAnyRow'])}",
            f"- Row length vs our disrupted minutes over the same checks ({rm['rows']:,} rows): within 2 minutes "
            f"{rm['within2']:,}; row longer only because checks are missing inside it {rm['rowLongerByMissingTime']:,}; "
            f"other {rm['unexplained']}. Totals: rows {rm['rowTotal']:,} min, ours {rm['oursTotal']:,} min."]
    if ln["unexplainedRows"]:
        out += ["", "| Line | Row start (UTC) | Row min | Our min | Missing min | Ended by |", "|---|---|---|---|---|---|"]
        out += [f"| {x['line']} | {x['start_time'][:16]} | {x['duration_minutes']:g} | {x['ours']} | {x['missing']} | "
                f"{x['ended_by']} |" for x in ln["unexplainedRows"]]

    out += ["", "## 3. Line episodes (an unbroken run of disruption on one line)",
            "Minutes are average / median.", "",
            "| Line | Episodes | Minutes | Core episodes | Core minutes | Began before 05:00 or after a gap | "
            "End estimated | Status changed | Reason changed |", "|---|---|---|---|---|---|---|---|---|"]
    out += [f"| {names[k]} | {v['episodes']} | {_mins(v['minutes'])} | {v['coreEpisodes']} | {_mins(v['coreMinutes'])} | "
            f"{v['startCensored']} | {v['endEstimated']} | {v['withStatusChange']} | {v['withReasonChange']} |"
            for k, v in ep["byLine"].items()]
    out += ["", "How episodes ended:"]
    out += [f"- {names[k]}: " + ", ".join(f"{a} {b}" for a, b in v["endedBy"].items()) for k, v in ep["byLine"].items()]
    out += ["", f"Met episodes whose affected sections changed: {ep['metFootprintChanges']}; Met episodes that never name "
                f"a section: {ep['metEpisodesNamingNoSection']}.", "",
            "| Met section | Section episodes | Minutes (avg / median) | Directions | How they ended |", "|---|---|---|---|---|"]
    out += [f"| {k} | {v['episodes']} | {_mins(v['minutes'])} | "
            + ", ".join(f"{a} {b}" for a, b in v["direction"].items()) + " | "
            + ", ".join(f"{a} {b}" for a, b in v["endedBy"].items()) + " |" for k, v in ep["bySection"].items()]

    out += ["", "## 4. Cause tags (disrupted minutes)",
            "| Line | " + " | ".join(CLASSES) + " | of which no cause stated |", "|---" * (len(CLASSES) + 2) + "|"]
    out += [f"| {names[k]} | " + " | ".join(f"{v[cl]:,}" for cl in CLASSES)
            + f" | {c['unplannedNoStatedCauseMinutes'].get(k, 0):,} |" for k, v in c["minutesByClass"].items()]
    out += ["", "- strike_recovery = 'due to (the) earlier strike action'; it counts as normal disruption.",
            "- Excluded from reliability (strike-only or planned-closure-only time, taken out of both the disrupted "
            "time and the time it is divided by): " + ", ".join(f"{names[k]} {v:,} min" for k, v in c["excludedMinutes"].items()),
            "", "### Share of time disrupted, shared dates (from 10 Feb)",
            "Raw = all disruption over all usable time. Reliability = core disruption over usable time with strike "
            "and planned-closure time removed.", "",
            "| Line | Raw | Reliability: any | Severe or worse | No service | Time removed |", "|---|---|---|---|---|---|"]
    out += [f"| {names[k]} | {_pct(v['anyDisruption'])} | {_pct(v['core'])} | {_pct(v['coreSevereOrWorse'])} | "
            f"{_pct(v['coreNoService'])} | {_pct(v['excludedSlots'] / v['usableSlots'])} |"
            for k, v in c["disruptionShareSharedDates"].items()]
    out += ["", "### Mixed-cause messages (all)", "| Line | Labels | Slots | Reason |", "|---|---|---|---|"]
    out += [f"| {names[x['line']]} | {x['cause_labels']} | {x['slots']} | {x['reason'][:200]} |" for x in c["mixed"]]

    out += ["", "## 5. Severity tiers: stored status vs line tier (worse of stored and text), minutes",
            "| Line | Highest is minor: stored / line | Highest is severe | Highest is no service | Minutes moved up |",
            "|---|---|---|---|---|"]
    out += [f"| {names[k]} | {v['any']:,} / {t['line'][k]['any']:,} | {v['severe_or_worse']:,} / "
            f"{t['line'][k]['severe_or_worse']:,} | {v['no_service']:,} / {t['line'][k]['no_service']:,} | "
            f"{t['upgradedMinutes'].get(k, 0):,} |" for k, v in t["stored"].items()]
    out += ["", "Each minute is counted once, under its highest tier. 'Moved up' = minutes where the message text "
                "is worse than the stored status (e.g. stored Severe Delays, text says no service on part of the line)."]

    out += ["", "## 6. Strike and planned-closure dates (please confirm)",
            "| Date | Day | Kind | Met | Bakerloo | Circle | H&C | Times (Met or first line) |", "|---|---|---|---|---|---|---|---|"]
    for (day, kind), g in dates.groupby(["service_date", "kind"]):
        mins = {r.line: r.minutes for r in g.itertuples()}
        first = g.set_index("line").reindex(LINES).dropna(subset=["first"]).iloc[0]
        out.append(f"| {day} | {pd.Timestamp(day).day_name()[:3]} | {kind} | "
                   + " | ".join(str(mins.get(line, "")) for line in LINES) + f" | {first['first']}-{first['last']} |")
    out += ["", "Minutes per line; full detail and example wording in `analysis/output/cp5/strike_closure_dates.csv`."]

    out += ["", "## 7. Worked examples (random unplanned episodes with 2+ status changes)"]
    out += [f"- **{x['episode_id']}** {x['start_local']}-{x['end_local']}, {x['disrupted_minutes']} min: {x['status_sequence']}; "
            f"worst {x['worst_line_tier']}; started after {x['started_after']}; ended by {x['ended_by']}; "
            f"delay rows {x['delay_rows']} (+{x['delay_rows_carried_in']} carried in)" for x in s["examples"]]
    return "\n".join(out) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--export", type=Path, help="Export directory (default: latest in .analysis-data)")
    parser.add_argument("--until", type=date.fromisoformat, help="Last service day (default: last complete day)")
    args = parser.parse_args()
    export_dir = (args.export or latest_export()).resolve()
    manifest, tables = load_export(export_dir)
    result = clean(tables[STATE], args.until)
    delay_tables = {line: tables[line] for line in LINES}
    out = build(result, delay_tables)
    summary = summarise(out, result, {k: len(v) for k, v in delay_tables.items()},
                        OUTPUT / "cp4" / "cp4_section_check.json")
    dates = strike_closure_dates(out)

    incidents_dir, destination = OUTPUT / "incidents", OUTPUT / "cp5"
    incidents_dir.mkdir(parents=True, exist_ok=True)
    destination.mkdir(parents=True, exist_ok=True)
    out["episodes"].to_csv(incidents_dir / "line_episodes.csv", index=False)
    out["section_episodes"].to_csv(incidents_dir / "section_episodes.csv", index=False)
    out["lineage"].to_csv(incidents_dir / "lineage.csv", index=False)
    out["section_slots"].to_csv(incidents_dir / "section_slots.csv.gz", index=False)
    slots = out["slots"].drop(columns=["sections"]).assign(footprint=out["slots"]["footprint"].map(
        lambda f: ";".join(f"{a}:{b}:{c}" for a, b, c in f)))
    slots.to_csv(incidents_dir / "slots_enriched.csv.gz", index=False)
    dates.to_csv(destination / "strike_closure_dates.csv", index=False)
    (destination / "cp5_incident_check.json").write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    (destination / "manifest.json").write_text(json.dumps({
        **provenance(export_dir, manifest), "window": summary["window"], "seed": SEED}, indent=2), encoding="utf-8")
    markdown = to_markdown(summary, dates)
    (destination / "cp5_incident_check.md").write_text(markdown, encoding="utf-8")
    print(markdown)


if __name__ == "__main__":
    main()
