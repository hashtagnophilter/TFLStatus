"""Render the final reliability report from the current analysis results."""

import numpy as np
import pandas as pd

from .panels import COMPARED, LINE_NAMES, TIERS, TIER_NAMES

BAND_NAMES = {"am_peak": "Morning peak", "pm_peak": "Evening peak", "off_peak": "Off-peak"}


def _one(frame, **conditions):
    selected = frame
    for column, value in conditions.items():
        selected = selected[selected[column] == value]
    if len(selected) != 1:
        raise ValueError(f"Expected one report row for {conditions}, found {len(selected)}")
    return selected.iloc[0]


def _pct(value, digits=1):
    return "not available" if not np.isfinite(value) else f"{100 * value:.{digits}f}%"


def _num(value, digits=1):
    return "not available" if not np.isfinite(value) else f"{value:,.{digits}f}"


def _points(value, digits=1):
    return "not available" if not np.isfinite(value) else f"{100 * value:+.{digits}f} points"


def _fraction(numerator, denominator, digits=1):
    if not denominator:
        return "not available"
    return f"{int(numerator):,}/{int(denominator):,} ({_pct(numerator / denominator, digits)})"


def _ranges(value, day_low, day_high, week_low, week_high, fmt):
    return (f"{fmt(value)} (D {fmt(day_low)} to {fmt(day_high)}; "
            f"W {fmt(week_low)} to {fmt(week_high)})")


def _weekly(value, low, high, fmt=_num):
    return f"{fmt(value)} (W {fmt(low)} to {fmt(high)})"


def _table(headers, rows):
    return ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |",
            *["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows]]


def _rank_names(value):
    for key, name in LINE_NAMES.items():
        value = value.replace(key, name)
    return value


def _share_row(row, label):
    return [label, _fraction(row["disrupted_slots"], row["eligible_slots"]),
            _ranges(row["estimate"], row["day_low"], row["day_high"], row["week_low"], row["week_high"], _pct)]


def _daily_row(row, label, days_column, average_prefix, median_prefix):
    days = int(row[days_column])
    return [label, f"{days:,}", _num(100 * row["daily_share_sum"]),
            _ranges(row[average_prefix], row[f"{average_prefix}_low"], row[f"{average_prefix}_high"],
                    row[f"{average_prefix}_week_low"], row[f"{average_prefix}_week_high"], _pct),
            _ranges(row[median_prefix], row[f"{median_prefix}_low"], row[f"{median_prefix}_high"],
                    row[f"{median_prefix}_week_low"], row[f"{median_prefix}_week_high"], _pct),
            _fraction(row["zero_days"], days, 0)]


def _commute_row(label, odds, duration):
    windows, days = int(odds["windows"]), int(odds["days"])
    if (windows != duration["windows"] or days != duration["days"]
            or int(odds["hit_windows"]) + int(duration["zero_windows"]) != windows):
        raise ValueError(f"Commute odds and durations do not reconcile for {label}")
    return [
        label, BAND_NAMES[odds["band"]], f"{days:,}",
        f"{int(odds['hit_windows']):,}/{windows:,}: "
        + _ranges(odds["share"], odds["low"], odds["high"], odds["week_low"], odds["week_high"], _pct)
        + (f"; about 1 in {_num(odds['one_in'])} windows" if odds["share"] > 0 else ""),
        f"{int(duration['disrupted_minutes_total']):,}/{windows:,}",
        _ranges(duration["mean_minutes"], duration["mean_low"], duration["mean_high"],
                duration["mean_week_low"], duration["mean_week_high"], _num),
        _ranges(duration["median_minutes"], duration["median_low"], duration["median_high"],
                duration["median_week_low"], duration["median_week_high"], _num),
        _fraction(duration["zero_windows"], windows, 0),
    ]


def _difference_row(label, row):
    full = _ranges(row["estimate"], row["low"], row["high"], row["week_low"], row["week_high"], _points)
    first = _ranges(row["feb_jun"], row["feb_jun_low"], row["feb_jun_high"],
                    row["feb_jun_week_low"], row["feb_jun_week_high"], _points)
    second = _ranges(row["jul_nov"], row["jul_nov_low"], row["jul_nov_high"],
                     row["jul_nov_week_low"], row["jul_nov_week_high"], _points)
    return [label, full, first, second, f"{row['verdict']} / {row['week_verdict']}"]


def _verdict_reading(row):
    day, week = row["verdict"], row["week_verdict"]
    if day == week == "replicated":
        return "The direction and uncertainty checks held in both halves, but this was not an independent study."
    if day == week == "same direction in both halves, weaker in one":
        return "The direction was the same in both halves, but the evidence was weaker in one."
    if day == week == "seen in one period only":
        return "The pattern did not hold in the same direction in both halves."
    if day == week == "no clear difference":
        return "The planned checks did not establish a clear difference."
    if day == week == "insufficient data":
        return "There were too few usable data for the planned checks."
    return f"The day-block verdict was '{day}' and the week-block verdict was '{week}'; see the detailed checks."


def render(findings, result, export_dir):
    window = result["window"]
    first, last, shared = window["first"]["metropolitan"], window["last"], window["sharedFirst"]
    met_days = int(((result["days"]["line"] == "metropolitan")).sum())
    shared_days = int(((result["days"]["line"] == "metropolitan")
                       & (result["days"]["service_date"] >= shared)).sum())
    ranking = findings["lines"]["ranking"]
    distribution, shares, pairs = ranking["distribution"], ranking["shares"], ranking["pairs"]
    bands = findings["time"]["bands"]
    no_service_bands = findings["time"]["no_service_bands"]
    met, quality = findings["met_sections"], findings["quality"]
    met_circle = _one(pairs, tier="any", a="metropolitan", b="circle")
    met_bakerloo = _one(pairs, tier="any", a="metropolitan", b="bakerloo")
    bakerloo_evening = _one(bands["differences"], line="bakerloo", tier="any", a="pm_peak", b="off_peak")
    circle_evening = _one(bands["differences"], line="circle", tier="any", a="pm_peak", b="off_peak")
    met_morning = _one(bands["differences"], line="metropolitan", tier="any", a="am_peak", b="pm_peak")
    met_any = _one(shares, line="metropolitan", tier="any")
    circle_any = _one(shares, line="circle", tier="any")
    bakerloo_pm = _one(bands["shares"], line="bakerloo", tier="any", band="pm_peak")
    bakerloo_off = _one(bands["shares"], line="bakerloo", tier="any", band="off_peak")
    watford_selector = {"line": "metropolitan", "journey": "Watford - Baker Street",
                        "band": "am_peak", "scenario": "primary"}
    watford_odds = _one(met["journeys_shared"], **watford_selector)
    watford_minutes = _one(met["journey_minutes_shared"], **watford_selector)
    met_morning_windows = _one(findings["lines"]["commutes"], line="metropolitan",
                               journey="whole line", band="am_peak")
    _commute_row("Watford - Baker Street", watford_odds, watford_minutes)
    if (watford_odds["days"] != met_morning_windows["days"]
            or watford_odds["windows"] != met_morning_windows["windows"]):
        raise ValueError("Watford and whole-line commute populations do not match")
    hc_coverage = _one(quality["coverage"]["overall"], line="hammersmith-city")
    lines = [
        "# TfL reliability findings",
        "",
        "This report is generated from the full historical export, not the dashboard snapshot. "
        f"Line comparisons cover {shared_days:,} shared weekdays, {shared} to {last}; Metropolitan-only "
        f"analyses cover {met_days:,} weekdays from {first} to {last}. Collection is 05:00 to 01:00 "
        "the following day, London time. Any partial final service day in the export is excluded.",
        "",
        "**What this measures:** TfL-reported line status during the collection window. It does not measure "
        "individual train punctuality, extra passenger travel time, passenger numbers or weekend service. "
        "A line counts as disrupted if TfL reports disruption *anywhere* on it. The longer, branching "
        "Metropolitan line has more places where that can happen; do not treat its whole-line score as "
        "a passenger-to-passenger ranking.",
        "",
        "For statuses tracked as disruption, the core measure removes strike-only and "
        "planned-closure-only time from both the disrupted time and the time it is divided by. "
        "Strike recovery, late engineering finishes and mixed causes stay in. Some other status "
        "codes remain in the denominator without being counted as disruption; their treatment and "
        "a sensitivity check are explained below. Missing time is unknown, not Good Service. "
        "Each two-minute slot is observed or cautiously filled as described below.",
        "",
        "**Reading the ranges:** D and W are 95% ranges obtained by resampling whole service days and "
        "whole weeks respectively. They show uncertainty from the observed mix of days or weeks, but "
        "cannot repair systematic missing data or guarantee future performance. Differences are in "
        "percentage points, not percent increases. The two-halves check is internal to this same dataset, "
        "not independent confirmation.",
        "",
        "For a time-band share, the numerator is eligible two-minute checks with disruption in that "
        "band; the denominator is all eligible checks in that band. If a disruption crosses from "
        "off-peak into peak, each check stays in the band when it occurred; its start time does not "
        "move checks between bands. To estimate uncertainty, the analysis resamples whole days or "
        "weeks and recalculates the shares and their difference, keeping checks from the same period "
        "together rather than treating each as independent. The range is the middle 95% of those "
        "recalculated differences.",
        "",
        "## Main stories",
        "",
        "**Something, somewhere on the line:** On the shared weekdays, the Metropolitan line's "
        f"core-disruption share was {_pct(met_any['estimate'])}, versus {_pct(circle_any['estimate'])} "
        f"on Circle. Metropolitan minus Circle was "
        f"{_ranges(met_circle['estimate'], met_circle['low'], met_circle['high'], met_circle['week_low'], met_circle['week_high'], _points)}. "
        f"{_verdict_reading(met_circle)} These are line-wide labels, not a comparison of passengers' "
        "journeys; the Metropolitan line has more branches where a problem can occur.",
        "",
        "**When the Bakerloo line was affected:** The whole-line evening-peak share was "
        f"{_pct(bakerloo_pm['estimate'])}, versus {_pct(bakerloo_off['estimate'])} off-peak; "
        f"the difference was {_ranges(bakerloo_evening['estimate'], bakerloo_evening['low'], bakerloo_evening['high'], bakerloo_evening['week_low'], bakerloo_evening['week_high'], _points)}. "
        f"{_verdict_reading(bakerloo_evening)} The July-onward difference was "
        f"{_ranges(bakerloo_evening['jul_nov'], bakerloo_evening['jul_nov_low'], bakerloo_evening['jul_nov_high'], bakerloo_evening['jul_nov_week_low'], bakerloo_evening['jul_nov_week_high'], _points)}. "
        "A time-of-day association does not establish its cause.",
        "",
        "**A journey is different from a line label:** For the modelled Watford-to-Baker Street "
        "morning journey, "
        f"{int(watford_odds['hit_windows']):,}/{int(watford_odds['windows']):,} complete one-hour "
        f"windows across {int(watford_odds['days']):,} days had at least one reported disruption: "
        f"{_ranges(watford_odds['share'], watford_odds['low'], watford_odds['high'], watford_odds['week_low'], watford_odds['week_high'], _pct)}. "
        f"During the same windows the whole-line label was disrupted in "
        f"{int(met_morning_windows['hit_windows']):,}/{int(met_morning_windows['windows']):,}: "
        f"{_ranges(met_morning_windows['share'], met_morning_windows['low'], met_morning_windows['high'], met_morning_windows['week_low'], met_morning_windows['week_high'], _pct)}. "
        f"The {int(watford_minutes['disrupted_minutes_total']):,} reported disrupted minutes across "
        f"{int(watford_minutes['windows']):,} overlapping windows give an average of "
        f"{_ranges(watford_minutes['mean_minutes'], watford_minutes['mean_low'], watford_minutes['mean_high'], watford_minutes['mean_week_low'], watford_minutes['mean_week_high'], _num)} minutes. "
        f"The middle window had {_ranges(watford_minutes['median_minutes'], watford_minutes['median_low'], watford_minutes['median_high'], watford_minutes['median_week_low'], watford_minutes['median_week_high'], _num)} "
        f"minutes; {_fraction(watford_minutes['zero_windows'], watford_minutes['windows'], 0)} "
        "windows had no recorded disruption. These are status minutes, not extra passenger travel "
        "time. Location-free reports are omitted from this primary route estimate.",
        "",
        "**The important data-quality exception:** Hammersmith & City had "
        f"{_fraction(hc_coverage['usable'], hc_coverage['expected'])} usable slots, and its missing "
        "data are associated with Circle disruption on shared track. It is therefore left out of "
        "line comparisons; its recorded disruption share should not be read as a reliable line ranking.",
        "",
        "## Line-level disruption",
        "",
        "The tiers overlap: a no-service slot is also counted in severe-or-worse and any disruption. "
        "The numerator is disrupted two-minute slots in the tier; the denominator is all eligible slots. "
        "For tracked disruptive statuses, severities use the worse of the stored line status and "
        "the parsed reason text.",
        "",
    ]
    for tier in TIERS:
        lines += [f"### {TIER_NAMES[tier].capitalize()}", ""]
        lines += _table(["Line", "Disrupted / eligible slots", "Pooled share (D; W)"],
                        [_share_row(_one(shares, line=line, tier=tier), LINE_NAMES[line]) for line in COMPARED])
        lines.append("")

    lines += [
        "The numerical ordering alone does not establish that every pair differs. In particular, a "
        "longer or branching line is easier to label disrupted somewhere. Planned and strike-only "
        "disruption is shown separately below rather than treated as reliable service.",
        "",
        "### Average day and middle day",
        "",
        "Each input is a qualifying day's disrupted eligible minutes divided by its eligible minutes. "
        "A day qualifies when at least half the service window is eligible. The average is the sum of "
        "those daily percentages divided by the number of qualifying days shown; the median is the "
        "middle of those same ordered daily percentages (or the average of the two middle values). "
        "The sum column supplies the average's numerator in percentage points. The last column counts "
        "days with no recorded disruption in that tier, not days proven entirely good.",
        "",
    ]
    for tier in TIERS:
        lines += [f"**{TIER_NAMES[tier].capitalize()}**", ""]
        lines += _table(
            ["Line", "Days", "Sum of daily %", "Average day (D; W)", "Median day (D; W)", "Zero days / days"],
            [_daily_row(_one(distribution, line=line, tier=tier), LINE_NAMES[line], "days", "average", "median")
             for line in COMPARED])
        lines.append("")
    lines += [
        "The average and median weight each qualifying day equally, unlike the pooled shares above. "
        "When the average is higher than the median, some higher-disruption days pull the average "
        "above the middle day's value.",
        "",
        "The following are numerical orders, not claims that differences between every pair are established:",
        "",
    ]
    lines += _table(["Tier", "Pooled", "Average day", "Median day"],
                    [[TIER_NAMES[r.tier], _rank_names(r.pooled), _rank_names(r.average_day), _rank_names(r.median_day)]
                     for r in ranking["rankings"].itertuples()])
    met_any_days = _one(distribution, line="metropolitan", tier="any")
    met_top_share = (met_any_days["worst_days_disrupted_slots"]
                     / met_any_days["qualifying_disrupted_slots"])
    lines += [
        "",
        "This is a simple top-decile concentration measure, not a formal index. For each line it "
        "selects about one tenth of the qualifying days, rounded up, with the most any-disruption "
        "two-minute checks (not the highest daily percentages). The final column shows the share "
        "of all recorded core-disruption checks that fell on those selected days; it is a share of "
        "disrupted time, not a share of incidents. For example, on Metropolitan, "
        f"{int(met_any_days['worst_days']):,} of {int(met_any_days['days']):,} qualifying days "
        f"account for {_pct(met_top_share)} of its disrupted checks.",
        "",
    ]
    lines += _table(
        ["Line", "Worst days / qualifying days", "Disrupted slots on those days / all qualifying days"],
        [[LINE_NAMES[line], f"{int(r['worst_days']):,}/{int(r['days']):,}",
          _fraction(r["worst_days_disrupted_slots"], r["qualifying_disrupted_slots"])]
         for line in COMPARED for r in [_one(distribution, line=line, tier="any")]])

    lines += [
        "",
        "## Claim check",
        "",
        "Day and week verdicts are listed separately. A replicated verdict means the comparison had "
        "the same direction with ranges excluding zero in both halves, passed the whole-period check "
        "and the day-based multiple-comparison adjustment. It is an internal consistency check, not "
        "a second study. Section and journey claims have not been tested by half.",
        "",
    ]
    friday = findings["time"]["weekday"]["friday"]
    claim_rows = [
        ["Metropolitan versus Circle", "Any; whole line", f"{met_circle['verdict']} / {met_circle['week_verdict']}",
         "See average-day and median-day orders above"],
        ["Metropolitan versus Bakerloo", "Any; whole line",
         f"{met_bakerloo['verdict']} / {met_bakerloo['week_verdict']}", "See line-day orders above"],
        ["Bakerloo evening versus off-peak", "Any; whole-line time band",
         f"{bakerloo_evening['verdict']} / {bakerloo_evening['week_verdict']}",
         "Compare average and median in the time-band table"],
        ["Circle evening versus off-peak", "Any; whole-line time band",
         f"{circle_evening['verdict']} / {circle_evening['week_verdict']}",
         "Compare average and median in the time-band table"],
        ["Metropolitan morning versus evening", "Any; whole-line time band",
         f"{met_morning['verdict']} / {met_morning['week_verdict']}", "See time-band table"],
        ["Friday versus other weekdays", "Any; whole line",
         "; ".join(f"{LINE_NAMES[r.line]}: {r.verdict}" for r in friday.itertuples()),
         "No separate average/median ranking claimed"],
        ["July versus other months", "Any; Metropolitan whole line", "Selected after inspection; not applicable",
         "Both daily values are shown below"],
        ["Metropolitan sections", "Any; named sections", "Not tested by half",
         "Average and median section orders can differ"],
        ["Metropolitan journey windows", "Any; modelled journey", "Not tested by half",
         "Window means and medians are shown below"],
        ["Episodes and their duration", "Any; line or section episode", "Descriptive; not tested by half",
         "Both means and medians are shown below"],
        ["Hammersmith & City line ranking", "Data quality", "Excluded: missingness is related to disruption",
         "Not applicable"],
    ]
    lines += _table(["Question", "Severity and level", "Both halves? Day / week verdict", "Average versus median"],
                    claim_rows)
    lines += [
        "",
        "The rows below show paired differences for the main comparisons, including both halves. "
        "Positive values mean the first line or period was more often disrupted. The line and "
        "time-band comparisons were each adjusted for their respective families of tests.",
        "",
    ]
    lines += _table(
        ["Comparison", "Whole period (D; W)", "February-June (D; W)", "July onward (D; W)", "Day / week verdict"],
        [_difference_row("Metropolitan - Circle, any", met_circle),
         _difference_row("Metropolitan - Bakerloo, any", met_bakerloo),
         _difference_row("Bakerloo evening - off-peak, any", bakerloo_evening)])

    lines += [
        "",
        "## Time of day",
        "",
        "Morning peak is 06:30-09:30 and evening peak is 16:00-19:00, London time. Off-peak is "
        "the remaining collection time and is much longer than either peak. These tables are "
        "whole-line status, not journey-specific experience.",
        "",
        "For each qualifying line-day and time band, divide disrupted eligible minutes by eligible "
        "minutes in that band; at least half the band must be eligible. Each average divides the "
        "sum of those daily percentages by the displayed number of periods. Each median is the "
        "middle of those ordered percentages. Zero counts are periods with no recorded disruption "
        "in the tier; different band lengths mean those zero counts are not directly comparable.",
        "",
    ]
    all_bands = pd.concat([bands["shares"], no_service_bands["shares"]], ignore_index=True)
    for tier in TIERS:
        lines += [f"### {TIER_NAMES[tier].capitalize()}", ""]
        rows = []
        for line in COMPARED:
            for band in ("am_peak", "pm_peak", "off_peak"):
                r = _one(all_bands, line=line, tier=tier, band=band)
                daily = _daily_row(r, f"{LINE_NAMES[line]} - {BAND_NAMES[band]}", "eligible_days",
                                   "day_average", "day_median")
                rows.append([daily[0], _fraction(r["disrupted_slots"], r["eligible_slots"]),
                             *daily[1:]])
        lines += _table(["Line and band", "Pooled disrupted / eligible", "Periods", "Sum of daily %",
                         "Average period (D; W)", "Median period (D; W)", "Zero periods / periods"], rows)
        lines.append("")
    lines += [
        "The evening-versus-off-peak difference is a comparison of pooled shares, whereas the "
        "average and median describe the distribution of individual periods. An average can be "
        "higher even when the middle period is zero: a minority of badly affected periods can pull "
        "the average up. The no-service band estimates are descriptive, not an additional confirmed "
        "time-of-day finding. A time association does not establish that rush hour caused disruption.",
        "",
    ]
    if (bakerloo_pm["day_average"] > bakerloo_off["day_average"]
            and bakerloo_pm["day_median"] < bakerloo_off["day_median"]):
        lines += [
            "For Bakerloo, the evening average in the table is higher than the off-peak average, "
            "but its median is lower: some badly affected evenings raise the average while the "
            "middle evening remains less affected. Off-peak lasts longer, so its zero-period count "
            "is not directly comparable with the evening count.",
            "",
        ]

    july = findings["time"]["met_july"]
    july_label = pd.Timestamp(july["month"] + "-01").strftime("%B %Y")
    lines += [
        "## Metropolitan: a selected month and named sections",
        "",
        f"**{july_label} is exploratory:** it was selected after inspecting these data, not chosen "
        "in advance as an independent seasonal test. The pooled share was "
        f"{_fraction(july['month_disrupted_slots'], july['month_eligible_slots'])} in that month "
        f"versus {_fraction(july['other_disrupted_slots'], july['other_eligible_slots'])} in the "
        "other Metropolitan months. The difference was "
        f"{_ranges(july['difference']['estimate'], july['difference']['low'], july['difference']['high'], july['difference_week']['low'], july['difference_week']['high'], _points)}. "
        "After removing the three most disrupted days in that month, the remaining pooled share was "
        f"{_fraction(july['without_worst_3_disrupted_slots'], july['without_worst_3_eligible_slots'])}.",
        "",
        "For each qualifying day, its percentage is core-disrupted minutes divided by eligible "
        "minutes. Each average is the displayed sum of daily percentages divided by its displayed "
        "day count; each median is the middle of those ordered daily percentages. This uses all "
        "Metropolitan history, including days before the shared line-comparison window.",
        "",
    ]
    month_rows = []
    for label, item in ((july_label, july["month_daily"]), ("Other months", july["other_daily"])):
        month_rows.append([
            label, f"{item['days']:,}", _num(item["daily_share_sum"] * 100),
            _ranges(item["average"]["estimate"], item["average"]["low"], item["average"]["high"],
                    item["average_week"]["low"], item["average_week"]["high"], _pct),
            _ranges(item["median"]["estimate"], item["median"]["low"], item["median"]["high"],
                    item["median_week"]["low"], item["median_week"]["high"], _pct),
            _fraction(item["zero_days"], item["days"], 0),
        ])
    lines += _table(["Period", "Days", "Sum of daily %", "Average day (D; W)", "Median day (D; W)", "Zero / days"],
                    month_rows)

    section_rows = met["sections"]
    core_unlocated = met["unlocated"]
    parser = met["parser_review"]
    drift = parser["drift"]
    lines += [
        "",
        "### Named sections",
        "",
        "A section is counted only where the reason for that particular poll names it as affected. "
        "Several sections can be named at once, so their times cannot be added to make a line total. "
        "The denominator includes eligible Metropolitan time even when the affected location is "
        "not stated. The primary section estimate is therefore a measure of **named** disruption, "
        "not proof that all unmentioned sections were unaffected.",
        "",
        f"Of Metropolitan core-disruption slots, {_fraction(core_unlocated['unspecified_slots'], core_unlocated['core_slots'])} "
        "had no affected location stated. Partially located clauses and filled checks without a "
        "stable reason add uncertainty. Counting every location-free clause as affecting every "
        "journey is shown as a scenario below; it is not a guaranteed upper bound.",
        "",
        "For each qualifying Metropolitan day, a section's percentage is minutes naming that "
        "section as disrupted divided by all eligible Metropolitan minutes. Each average divides "
        "the displayed sum of daily percentages by the displayed day count; each median is the "
        "middle of those daily percentages. Zero counts mean no disruption was recorded as "
        "naming that section on the qualifying day.",
        "",
    ]
    rows = []
    for section in section_rows["section"].drop_duplicates():
        r = _one(section_rows, section=section, tier="any")
        daily = _daily_row(r, r["name"], "eligible_days", "day_average", "day_median")
        rows.append([daily[0], _fraction(r["disrupted_slots"], r["eligible_slots"]), *daily[1:]])
    lines += _table(["Named section", "Pooled named / eligible", "Days", "Sum of daily %",
                     "Average day (D; W)", "Median day (D; W)", "Zero / days"], rows)
    section_any = section_rows[section_rows["tier"] == "any"]
    top_average = section_any[section_any["day_average"].map(_pct)
                              == _pct(section_any["day_average"].max())]["name"].tolist()
    top_median = section_any[section_any["day_median"].map(_pct)
                             == _pct(section_any["day_median"].max())]["name"].tolist()
    lines += [
        "",
        f"At the table's rounding, the highest observed average is {' / '.join(top_average)}; "
        f"the highest observed median is {' / '.join(top_median)}. This is a descriptive ordering, "
        "not a statistically established winner: the sections were not subjected to an adjusted "
        "pairwise test.",
        "",
        "**Why per-poll reasons matter:** in "
        f"{drift['runsWithReasonChange']:,} of {drift['runs']:,} runs with an unchanged stored "
        "disrupted status, the text changed. The parsed section footprint changed in "
        f"{drift['runsWithFootprintChange']:,} runs; this includes changes in direction or "
        "severity as well as location. The set of named sections itself changed in "
        f"{drift['runsWithSectionSetChange']:,} runs, including "
        f"{drift['runsWithLocatedSectionSetChange']:,} where one named set changed to another. "
        "A delay row that preserves only the first reason cannot reconstruct these changes.",
        "",
        f"The reviewed parser could place at least part of the disruption in "
        f"{_fraction(parser['retainedForSectionAnalysis']['slots'], parser['disruptedSlots'])} "
        "of all disrupted Metropolitan slots, including planned and strike time. "
        f"Reason text indicated a worse tier than the stored status on {parser['tierUpgradedSlots']:,} "
        f"slots; no-service slots rose from {parser['slotsByTier']['no_service']['stored']:,} "
        f"using the stored status alone to {parser['slotsByTier']['no_service']['lineTier']:,} "
        "using the worse of status and text. This comparison excludes the few slots with no reason "
        "and is not restricted to core reliability time.",
    ]
    gold = parser["gold"]
    if gold:
        review, current = gold["atReview"], gold["current"]
        lines += [
            "",
            f"In the reviewed set, the original parser matched {int(round(review['exactMatch'] * review['reasons'])):,} "
            f"of {review['reasons']:,} reasons exactly (nominal 95% Wilson range "
            f"{_pct(review['exactMatch95'][0])} to {_pct(review['exactMatch95'][1])}); "
            "this is a description of a small, stratified review sample, not a representative "
            "confidence interval for all messages or affected time. "
            "After the reviewed typo correction it matches "
            f"{int(round(current['exactMatch'] * current['reasons'])):,} of {current['reasons']:,}. "
            "The corrected result is not an independent accuracy test, because the fix used this same review.",
        ]

    branch_first = _one(met["spread"], start="branch only")
    trunk_first = _one(met["spread"], start="trunk only")
    lines += [
        "",
        "In the full Metropolitan history, among episodes whose first *named* locations were "
        f"branches only, {_fraction(branch_first['spread_count'], branch_first['episodes'])} "
        "later named a trunk section. Among those first naming only trunk sections, "
        f"{_fraction(trunk_first['spread_count'], trunk_first['episodes'])} later named a branch. "
        "The first named location may not be the incident's actual start; a later change in the "
        "wording does not prove that a physical problem spread or caused another problem.",
    ]

    lines += [
        "",
        "## One-hour peak commute windows",
        "",
        "These are modelled windows, not actual passengers or measured extra journey time. Each "
        "window lasts one hour and can start every two minutes from 06:30 to 08:30 in the morning "
        "or 16:00 to 18:00 in the evening, so it finishes inside the peak. Morning Metropolitan "
        "journeys run towards the named central station; evening journeys run in the opposite "
        "direction. Windows with any missing or excluded slot are omitted, but cautious short-gap "
        "fills count as usable. Windows overlap heavily; they are not independent trips.",
        "",
        "The hit share is the number of complete eligible windows with at least one reported "
        "core-disruption slot divided by all complete eligible windows. The average minutes are "
        "the displayed sum of disrupted status minutes across those windows divided by the number "
        "of windows. The median is the middle of those same ordered window durations, not a separate "
        "ratio. The last column shows how many windows recorded zero such minutes. A zero median "
        "means at least half the included windows had zero recorded minutes; it does not prove a "
        "passenger's train was punctual. Since windows overlap, their summed minutes deliberately "
        "count the same clock time in multiple windows.",
        "",
        "### Whole-line windows",
        "",
    ]
    commute_headers = ["Line or journey", "Peak", "Days", "Hit / windows: share (D; W)",
                       "Total minutes / windows", "Average minutes (D; W)", "Median minutes (D; W)",
                       "Zero / windows"]
    odds, minutes = findings["lines"]["commutes"], findings["lines"]["commute_minutes"]
    whole_rows = []
    for line in COMPARED:
        for band in ("am_peak", "pm_peak"):
            selectors = {"line": line, "journey": "whole line", "band": band}
            whole_rows.append(_commute_row(LINE_NAMES[line], _one(odds, **selectors), _one(minutes, **selectors)))
    lines += _table(commute_headers, whole_rows)
    lines += [
        "",
        "### Metropolitan journeys, primary location rule",
        "",
        "These rows use the same shared dates as the whole-line rows above. A journey is hit when "
        "a disruptive reason overlaps its station-to-station route in the relevant direction. "
        "Location-free clauses are excluded from this primary journey match. A station named only "
        "as the cause is not automatically an affected station. In particular, the Chesham route "
        "does not include the separate Chalfont & Latimer-Amersham spur.",
        "",
    ]
    journey_odds, journey_minutes = met["journeys_shared"], met["journey_minutes_shared"]
    journeys = journey_odds["journey"].drop_duplicates()
    journey_rows = []
    for journey in journeys:
        for band in ("am_peak", "pm_peak"):
            selectors = {"line": "metropolitan", "journey": journey, "band": band, "scenario": "primary"}
            journey_rows.append(_commute_row(journey, _one(journey_odds, **selectors),
                                             _one(journey_minutes, **selectors)))
    lines += _table(commute_headers, journey_rows)
    lines += [
        "",
        "The journey values are proxies for the specified routes, not evidence that a traveller "
        "would have been delayed for exactly the minutes shown. Differences between routes have "
        "not been established by an adjusted pairwise comparison.",
        "",
        "### Location-free sensitivity",
        "",
        "This scenario counts location-free disruptive clauses as affecting the entire line, "
        "including location-free clauses in a partly located message. The denominator is the same "
        "complete-window count as in the primary estimate. It is an illustration of sensitivity "
        "to missing locations, not a measurement of where those disruptions actually occurred or "
        "a guaranteed upper bound.",
        "",
    ]
    scenario_rows = []
    for journey in journeys:
        for band in ("am_peak", "pm_peak"):
            selector = {"line": "metropolitan", "journey": journey, "band": band}
            primary = _one(journey_odds, **selector, scenario="primary")
            alternate = _one(journey_odds, **selector, scenario="unlocated messages count as whole line")
            scenario_rows.append([
                journey, BAND_NAMES[band], _fraction(primary["hit_windows"], primary["windows"]),
                _fraction(alternate["hit_windows"], alternate["windows"]),
                _ranges(alternate["share"], alternate["low"], alternate["high"],
                        alternate["week_low"], alternate["week_high"], _pct),
            ])
    lines += _table(["Journey", "Peak", "Primary hit / windows", "Scenario hit / windows",
                     "Scenario share (D; W)"], scenario_rows)

    lines += [
        "",
        "## Episodes, duration and stated causes",
        "",
        "An episode joins consecutive disrupted checks on one line and is split at a service-day "
        "boundary or an unresolved long gap. It is not necessarily a unique real-world incident. "
        "Tier-specific episode counts below count episodes that reached that tier at least once; "
        "the tiers overlap and must not be added together.",
        "",
        "For weekly counts, the average is the displayed episode total divided by the number of "
        "complete five-day weeks. The median is the middle of those individual weekly counts, "
        "including weeks with zero. Its W range resamples complete weeks; a day-resampled median "
        "would not preserve an observed week. The separate per-100-hour rate uses all shared "
        "service days, including partial weeks, divided by eligible hours including cautious fills.",
        "",
    ]
    rates = findings["lines"]["incidents"]["rates"]
    rate_rows = []
    for tier in TIERS:
        for line in COMPARED:
            r = _one(rates, line=line, tier=tier)
            rate_rows.append([
                LINE_NAMES[line], TIER_NAMES[tier],
                f"{int(r['full_week_incidents']):,}/{int(r['full_weeks']):,}",
                _ranges(r["per_week_average"], r["per_week_average_day_low"], r["per_week_average_day_high"],
                        r["per_week_average_low"], r["per_week_average_high"], _num),
                _weekly(r["per_week_median"], r["per_week_median_low"], r["per_week_median_high"]),
                _fraction(r["zero_weeks"], r["full_weeks"], 0),
                f"{int(r['incidents']):,} / {_num(r['eligible_hours'])} h: {_num(r['per_100_hours'])}",
            ])
    lines += _table(["Line", "Episode tier", "Full-week episodes / weeks", "Average / week (D; W)",
                     "Median / week (W)", "Zero weeks / weeks", "Episodes / eligible hours: per 100 h"], rate_rows)
    lines += [
        "",
        "For episode minutes, the numerator is total recorded core-disruption minutes across the "
        "displayed number of episodes; the average divides one by the other. The median is the "
        "middle of those same ordered episode durations. An average above the median means that longer "
        "episodes pull the average up. These are recorded minutes, not necessarily complete elapsed "
        "incidents: some began before collection, crossed the day boundary or ended at a gap.",
        "",
    ]
    duration_rows = []
    for line in COMPARED:
        r = _one(findings["lines"]["incidents"]["durations"], line=line)
        duration_rows.append([
            LINE_NAMES[line], f"{int(r['core_minutes_total']):,}/{int(r['incidents']):,}",
            _ranges(r["average_minutes"], r["average_low"], r["average_high"],
                    r["average_week_low"], r["average_week_high"], _num),
            _ranges(r["median_minutes"], r["median_low"], r["median_high"],
                    r["median_week_low"], r["median_week_high"], _num),
        ])
    lines += _table(["Line", "Recorded minutes / episodes", "Average minutes (D; W)", "Median minutes (D; W)"],
                    duration_rows)
    lines += [
        "",
        "### Metropolitan section episodes",
        "",
        "These cover the full Metropolitan period, not only the shared dates. They end when a "
        "section is no longer named, including when a message stops stating the location; they "
        "are not unique incidents. The average divides displayed core minutes by displayed section "
        "episodes. The median is the middle of those same recorded section-episode durations. "
        "The final column shows how the count changes if a location-free gap is bridged when the "
        "same section is named on both sides within a line episode.",
        "",
    ]
    section_duration, section_counts = met["episode_durations"], met["episodes"]
    section_episode_rows = []
    for r in section_duration.itertuples():
        c = _one(section_counts, section=r.section)
        section_episode_rows.append([
            r.name, f"{int(r.core_minutes_total):,}/{int(r.episodes):,}",
            _ranges(r.mean_minutes, r.mean_low, r.mean_high, r.mean_week_low, r.mean_week_high, _num),
            _ranges(r.median_minutes, r.median_low, r.median_high, r.median_week_low, r.median_week_high, _num),
            f"{int(c['episodes_bridged']):,}",
        ])
    lines += _table(["Section", "Recorded minutes / episodes", "Average minutes (D; W)",
                     "Median minutes (D; W)", "Episodes if bridged"], section_episode_rows)
    lines += [
        "",
        "Where an average exceeds its median, longer recorded section episodes pull the average "
        "above the middle episode. These durations are not additional passenger travel time.",
    ]

    lifecycle_rows = []
    for line in COMPARED:
        r = _one(findings["incidents"]["lifecycle"]["summary"], line=line)
        lifecycle_rows.append([
            LINE_NAMES[line], f"{int(r['incidents']):,}",
            _fraction(r["escalated"], r["incidents"]), _fraction(r["ended_good_service"], r["incidents"]),
            _fraction(r["start_censored"], r["incidents"]), _fraction(r["end_censored"], r["incidents"]),
        ])
    lines += [
        "",
        "### How recorded line episodes evolve",
        "",
        "These shared-date episodes contain core disruption. Worsening means that the worst "
        "reported tier during the episode was worse than its first tier; this can include a "
        "planned or strike-only portion of a mixed episode. An uncertain start or end means it "
        "was already in progress at the service-day boundary or was cut by a missing-data gap. "
        "Ending with Good Service is not a measure of how long a passenger's journey took.",
        "",
    ]
    lines += _table(["Line", "Episodes", "Tier worsened", "Ended with Good Service",
                     "Uncertain start", "Uncertain end"], lifecycle_rows)

    causes = findings["incidents"]["causes"]
    lines += [
        "",
        "### What TfL said and simultaneous disruption",
        "",
        "These are shares of recorded core-disruption minutes assigned to the stated cause groups "
        "in the extracted message phrases. If a message names multiple groups, its minutes are "
        "split equally among them, so the minute totals can be fractional. 'Train cancellations "
        "(no reason given)' means no further reason was found in the extracted phrase, not that "
        "there was no underlying cause. These are stated reasons, not independently verified causes.",
        "",
    ]
    cause_totals = causes.groupby("line")["minutes"].sum()
    cause_order = causes.groupby("cause")["minutes"].sum().sort_values(ascending=False).index
    cause_rows = []
    for cause in cause_order:
        cells = [cause]
        for line in COMPARED:
            matching = causes[(causes["line"] == line) & (causes["cause"] == cause)]
            value = float(matching["minutes"].sum())
            total = float(cause_totals[line])
            cells.append(f"{_num(value)} / {_num(total)} ({_pct(value / total if total else np.nan)})")
        cause_rows.append(cells)
    lines += _table(["Stated group", *[f"{LINE_NAMES[line]}: minutes / core minutes" for line in COMPARED]],
                    cause_rows)
    track = findings["incidents"]["shared_track"]
    city = _one(track, met_condition="Met disrupted on shared City section")
    elsewhere = _one(track, met_condition="Met disrupted elsewhere only")
    lines += [
        "",
        "Circle and Metropolitan share track. Among eligible shared-date minutes when Met named "
        "its City section, Circle was also disrupted in "
        f"{_fraction(city['circle_disrupted_minutes'], city['met_minutes'])} "
        f"(D {_pct(city['low'])} to {_pct(city['high'])}; W {_pct(city['week_low'])} to {_pct(city['week_high'])}); "
        "when Met named only other sections, the corresponding figure was "
        f"{_fraction(elsewhere['circle_disrupted_minutes'], elsewhere['met_minutes'])} "
        f"(D {_pct(elsewhere['low'])} to {_pct(elsewhere['high'])}; W {_pct(elsewhere['week_low'])} "
        f"to {_pct(elsewhere['week_high'])}). This is consistent with shared-track overlap, but "
        "does not prove the same incident caused both reports, establish what fraction was the "
        "same fault or demonstrate a knock-on effect.",
    ]

    lines += [
        "",
        "## Planned closures and strikes",
        "",
        "The raw share counts disruptions in the tracked status categories, including strike-only "
        "and planned-closure-only slots. The core share removes those slots from both numerator and "
        "denominator; it does not relabel them as Good Service. Other status codes are discussed "
        "under data quality below. Both shares use the shared dates.",
        "",
    ]
    planned_rows = []
    for line in COMPARED:
        raw = _one(shares, line=line, tier="raw")
        core = _one(shares, line=line, tier="any")
        excluded = int(raw["eligible_slots"] - core["eligible_slots"])
        planned_rows.append([LINE_NAMES[line], _fraction(raw["disrupted_slots"], raw["eligible_slots"]),
                             _fraction(core["disrupted_slots"], core["eligible_slots"]),
                             _fraction(excluded, raw["eligible_slots"])])
    lines += _table(["Line", "Raw disrupted / usable slots", "Core disrupted / eligible slots",
                     "Strike-only or planned-only / usable slots"], planned_rows)

    coverage = quality["coverage"]["overall"]
    decisions = quality["gaps"]["decisions"]
    filled = decisions[decisions["decision"] == "filled"]
    missing = decisions[decisions["decision"] != "filled"]
    hc_missing = missing[missing["line"] == "hammersmith-city"]
    floor = quality["slot_filing"]
    outages = quality["allLineOutages"]
    gap_sensitivity = findings["sensitivity"]["long_gap_persistence"]
    max_gap_effect = (gap_sensitivity["scenario"] - gap_sensitivity["primary"]).max()
    lines += [
        "",
        "## Data gaps and cleaning",
        "",
        "Coverage below uses each line's own complete service days, so the Metropolitan series "
        "starts earlier than the shared line-comparison window. Observed slots were actually "
        "recorded; usable slots also include cautious fills.",
        "",
    ]
    coverage_rows = []
    for line in (*COMPARED, "hammersmith-city"):
        r = _one(coverage, line=line)
        coverage_rows.append([LINE_NAMES[line], str(window["first"][line]),
                              _fraction(r["observed"], r["expected"]), f"{int(r['filled']):,}",
                              _fraction(r["usable"], r["expected"]), f"{int(r['missing']):,}"])
    lines += _table(["Line", "First complete day", "Observed / expected slots", "Filled slots",
                     "Usable / expected slots", "Missing slots"], coverage_rows)
    lines += [
        "",
        f"Across the four lines, {int(filled['gaps'].sum()):,} short gaps "
        f"({int(filled['slots'].sum()):,} slots) were filled only when both endpoint statuses "
        "agreed and were at most ten minutes apart on the slot grid. "
        f"{int(missing['gaps'].sum()):,} line-specific gaps remain unfilled, including "
        f"{int(hc_missing['gaps'].sum()):,} on Hammersmith & City. A gap on each line counts "
        "separately, not necessarily as a distinct service-wide outage.",
        "",
    ]
    missing_types = {
        "missing_short_disagree": "Short; endpoints disagree",
        "missing_long": "Longer than the fill rule",
        "missing_day_edge": "At a service-day edge",
        "missing_whole_day": "Entire service day",
    }
    lines += _table(["Unfilled gap type", "Line-specific gaps", "Missing slots"],
                    [[label, f"{int(group['gaps'].sum()):,}", f"{int(group['slots'].sum()):,}"]
                     for key, label in missing_types.items()
                     for group in [missing[missing["decision"] == key]]])
    taxonomy = quality["statusTaxonomy"]
    categories = taxonomy["categories"]
    nonstandard = taxonomy["nonstandardSensitivity"]
    lines += [
        "",
        "### Status categories and an important exception",
        "",
        "The table counts two-minute slots over each line's own complete service days, including "
        "cautious fills and missing slots. These are stored status categories, before any "
        "reason-based severity upgrade or strike/closure exclusion.",
        "",
    ]
    category_names = [
        ("good", "Good Service"), ("minor_delays", "Minor Delays"), ("severe_delays", "Severe Delays"),
        ("part_suspended", "Part Suspended"), ("suspended", "Suspended"), ("part_closure", "Part Closure"),
        ("planned_closure", "Planned Closure"), ("special_or_reduced", "Special or Reduced Service"),
        ("service_closed", "Service Closed"), ("unknown", "Other or unknown"), ("missing", "Missing"),
    ]
    category_lines = (*COMPARED, "hammersmith-city")
    for line in category_lines:
        counted = sum(int(_one(categories, line=line)[category]) for category, _ in category_names)
        if counted != int(_one(coverage, line=line)["expected"]):
            raise ValueError(f"Status categories do not account for all slots on {line}")
    lines += _table(
        ["Stored category", *[LINE_NAMES[line] for line in category_lines]],
        [[name, *[f"{int(_one(categories, line=line)[category]):,}" for line in category_lines]]
         for category, name in category_names])
    lines += [
        "",
        "In the primary measure, Special or Reduced Service, Service Closed and unknown status "
        "codes remain eligible in the denominator but are not classified as disruption. They are "
        "not necessarily Good Service: this is a limitation of the current status taxonomy. "
        "Because these codes are not treated as disrupted, their reason text is not used to upgrade "
        "the no-service tier or apply the strike-only exclusion.",
        "",
        f"Across all four lines, {taxonomy['specialOrReducedMentionStrike']:,} of "
        f"{taxonomy['specialOrReducedSlots']:,} Special or Reduced Service slots mention a strike "
        f"or industrial action; {taxonomy['specialOrReducedPlanningStrike']:,} use the phrase "
        "'planning to take strike action'. Such messages can describe forthcoming action rather "
        "than a current interruption. This corrects the earlier assumption that advance strike "
        "notices were absent; no new rule for upcoming strikes has been added. Separately, the "
        "number of slots whose text contains 'no service' without mentioning strikes is "
        f"{taxonomy['specialOrReducedNonStrikeNoService']:,}; that text is not assessed for "
        "severity under the primary treatment of these codes.",
        "",
        "The following shared-date sensitivity shows the effect on the pooled any-disruption "
        "share if all eligible nonstandard slots are removed. A second "
        "mechanical scenario counts all of them as core disruption, even where that is not "
        "justified by their text; it is not a recommended classification or a bound on "
        "missing-data uncertainty. Neither scenario changes the approved primary rules.",
        "",
    ]
    unusual_rows = []
    for line in COMPARED:
        r = _one(nonstandard, line=line)
        if int(r["nonstandard_core_slots"]) or int(r["nonstandard_excluded_slots"]):
            raise ValueError(f"Nonstandard-status treatment has changed for {line}; update the report")
        main = _one(shares, line=line, tier="any")
        if (int(r["core_slots"]) != int(main["disrupted_slots"])
                or int(r["eligible_slots"]) != int(main["eligible_slots"])):
            raise ValueError(f"Nonstandard-status sensitivity does not match primary share for {line}")
        core, eligible, unusual = (int(r["core_slots"]), int(r["eligible_slots"]), int(r["nonstandard_slots"]))
        unusual_rows.append([LINE_NAMES[line], f"{unusual:,}",
                             _fraction(core, eligible, 2), _fraction(core, eligible - unusual, 2),
                             _fraction(core + unusual, eligible, 2)])
    lines += _table(["Line", "Eligible nonstandard slots", "Primary core / eligible",
                     "Remove nonstandard slots", "Count all as core disruption"], unusual_rows)
    lines += [
        "",
        f"In the same analysis window, rounding poll timestamps down produced "
        f"{int(floor['floor_duplicates'].sum()):,} duplicate-slot records, versus "
        f"{int(floor['nearest_duplicates'].sum()):,} using the nearest intended two-minute slot. "
        "Many polls arrive just before the even minute, so rounding down puts them in the previous "
        "slot and creates a false duplicate and gap. This analysis uses nearest-slot filing; "
        "the dashboard's existing rounding has not been changed.",
        "",
        f"There were {outages['periods']:,} periods totalling {_num(outages['hours'])} hours when "
        "none of the three comparison lines had usable data on the shared dates. That alone does "
        "not prove a monitor outage. An older UTC weekend rule also explains some Friday-night gaps.",
        "",
        "If every unfilled gap immediately after disruption is assumed to remain core-disrupted, "
        f"the largest change in a comparison-line pooled share is {_points(max_gap_effect, 2)}. "
        "This is a scenario, not an upper bound: disruption could also begin during other gaps. "
        "The separate CSV recount checks aggregation using the saved slots, but shares the main "
        "status and cause-classification rules.",
    ]

    hc, relation = quality["hcBug"], quality["hcVsCircle"]
    lines += [
        "",
        "### Hammersmith & City: not suitable for ranking",
        "",
        "Missingness is related to disruption on the shared-track Circle line: Hammersmith & City "
        "was missing in "
        f"{_fraction(relation['hcMissingSlotsWhenCircleDisrupted'], relation['circleDisruptedSlots'])} "
        "of usable Circle-disrupted slots versus "
        f"{_fraction(relation['hcMissingSlotsWhenCircleNotDisrupted'], relation['circleNotDisruptedSlots'])} "
        "when Circle was not disrupted. These Circle statuses include planned and strike disruption. "
        f"The day-stratified odds ratio is {_num(relation['stratifiedOddsRatio'])} "
        f"({_num(relation['stratifiedOddsRatioRange'][0])} to {_num(relation['stratifiedOddsRatioRange'][1])}); "
        "an odds ratio is not a multiplier of the percentages.",
        "",
        "The historical monitor source used an invalid Azure table name containing '&' for this "
        "line's delay table. A delay-write failure could prevent the disruption poll from being "
        "saved, which is consistent with the missingness pattern. Current local source uses a "
        "valid name; the deployed version was not checked in this analysis.",
        "",
        f"The recorded disruption share is {_fraction(hc['recordedDisruptedSlots'], hc['usableSlots'])} "
        "of usable Hammersmith & City slots. If selected line-only gaps immediately after Good "
        "Service are assumed to be disrupted, the scenario becomes "
        f"{_fraction(hc['recordedDisruptedSlots'] + hc['selectedGapSlots'], hc['usableSlots'] + hc['selectedGapSlots'])}; "
        "other missing time is left out. This is not an upper bound and does not measure the hidden "
        "disruption. If *all* remaining missing time were instead treated as good or as disrupted, "
        "the mechanical full-window extremes would be "
        f"{_fraction(hc['recordedDisruptedSlots'], hc['expectedSlots'])} to "
        f"{_fraction(hc['recordedDisruptedSlots'] + hc['missingSlots'], hc['expectedSlots'])}, "
        "assuming the short fills are correct. These are not confidence limits. All these Hammersmith "
        "& City figures include planned and strike disruption and are not directly comparable with "
        "the core line shares.",
    ]

    lines += [
        "",
        "## What to improve and how to use this in a dashboard",
        "",
        "1. Preserve raw polls and per-poll reason text. Store all TfL status entries, their "
        "validity and any structured affected locations, rather than only the first status or "
        "the first reason of a delay. Keep the existing historical schema compatible.",
        "2. File polls against the intended nearest slot, retain the original timestamp and mark "
        "every fill. Leave long or disputed gaps unknown, show coverage with every comparison, "
        "and retain sensitivity scenarios instead of silently turning gaps into Good Service.",
        "3. Check the deployed Hammersmith & City configuration before drawing conclusions about "
        "current collection. Ensure a delay-table write failure cannot prevent recording a poll; "
        "alert on missing line-specific checks and failed writes.",
        "4. Review Special/Reduced Service, Service Closed and advance notices explicitly before "
        "changing the core taxonomy; do not silently assume that a notice means either Good Service "
        "or a current interruption.",
        "5. Show line status, severity tiers, journeys, sections and episodes as different views. "
        "Offer pooled time, average and median days, episode rates, peak-window hits and "
        "disrupted minutes together with their denominators and D/W ranges. Clearly label "
        "line-wide status, location uncertainty, planned/strike exclusions and censored episodes.",
        "6. Treat July, route and weekday patterns as exploratory unless the specified checks "
        "support them in later data. Do not label simultaneous disruption as a causal knock-on "
        "without additional incident-level evidence.",
        "",
        "## Reproducing and inspecting the results",
        "",
        f"The export used here is `.analysis-data/{export_dir.name}/`. Run "
        "`.venv/bin/python -m analysis.run_analysis` to rebuild this report and the ignored "
        "`analysis/output/analysis/` directory. "
        "The manifest there records the window, seeds, input hashes, actual analysis-source and "
        "dependency-manifest hashes, installed package versions and the report hash; Git revision "
        "alone does not identify uncommitted code.",
        "",
        "The `tables/` directory contains cleaned poll slots with core, exclusion, severity and "
        "episode flags, gap decisions, per-section affected slots, line and section episodes, "
        "delay-row lineage, coverage metrics and "
        "commute-window counts. The commute table is a **per-day, per-peak histogram**, not one "
        "row per passenger or start time; its duration bins retain the counts needed for the "
        "window means and medians. `findings/` holds the numerical summaries and "
        "`cp6_sanity.md` holds the sensitivity checks. Raw and derived data remain gitignored.",
    ]
    return "\n".join(lines) + "\n"
