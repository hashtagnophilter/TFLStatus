# How reliable are TfL lines? Working storyboard

This is a working document for an eventual HTML data story. Headlines, section
order and charts are ideas to discuss, not final decisions.

## Agreed direction

- **Audience:** general readers, including commuters.
- **Starting question:** how reliable are TfL lines? Commuters may feel their
  line is unreliable, but personal experience alone cannot show the wider
  pattern.
- **First perspective:** how often TfL reported disruption somewhere on each
  line. Lead with the share of time, then add the share of days for context.
  Severity and individual routes can follow.
- **Next perspective:** how serious the reported disruption was. Prepare an
  all-line view for Metropolitan, Bakerloo and Circle as well as a view for each
  line, so a future chart could switch between them. The all-line view combines
  their eligible line-checks, rather than counting moments when any line was
  affected.
- **Important perspective:** people on different parts of a line can experience
  different disruption, particularly on the branching Metropolitan line.
- **Stated-reason perspective:** explore the median recorded duration by
  TfL's stated reason across the three comparison lines. Show only groups with
  more than 10 episodes, alongside their counts. Consider visuals separately.
- **Rush hour:** a supporting question to explore as the story develops, not
  necessarily the opening.
- **Line focus:** undecided. Explore the lines first, then choose which examples
  best support the story.
- **Methodology:** explain why the historical dataset was built, how the Azure
  serverless function collected it, and how the design affects the conclusions.
- **Format:** concise journalistic writing alongside charts, with further
  technical detail accessible to interested readers.

## Number formatting

- Round percentages below 10% to one decimal place and percentages of 10% or
  more to whole numbers. Omit a trailing `.0` when the displayed value is whole.
- Round other numerical measures to whole numbers unless their absolute value
  is below 1, in which case use one decimal place. Counts remain whole numbers.
  Clock times, dates and category boundaries retain their precise meaning.
- Round from the underlying values, not previously rounded figures. Independently
  rounded percentages may not add to exactly 100%; explain this where relevant.
  Keep the underlying precision in source data and calculations.

## What the numbers describe

The shared line comparison covers 224 weekdays from 10 February to
18 December 2026. A disrupted check means TfL reported a tracked disruption
somewhere on the line. It is not a measure of train punctuality or a passenger's
extra journey time. Morning peak is 06:30-09:30 and evening peak is 16:00-19:00,
London time; off-peak is the rest of the 05:00-01:00 collection window.

The main measure divides disrupted eligible two-minute checks in a period by
all eligible checks in that period. For tracked disruption statuses, time
attributed only to strikes or planned closures is excluded from both parts.
Missing time is not treated as good service. Some nonstandard statuses receive
different treatment, as explained in the findings report.

## Candidate scenes

### 1. The question: how reliable are TfL lines?

**Purpose:** Start with the gap between a commuter's own experience and the
wider picture: how often did TfL report disruption, and how much can that tell
us about any one journey?

**Draft headline:** How often is disruption reported?

**Draft opening:** Over the weekdays studied, TfL reported disruption somewhere
on the Metropolitan line in 26% of eligible two-minute checks. The equivalent
figures were 19% for Bakerloo and 14% for Circle. These are shares of
recorded or cautiously filled time, not the chances of a particular journey
being delayed.

**Draft follow-up:** Another way to look at frequency is to ask how many days
had any recorded disruption. On the Metropolitan line, 198 of 214 qualifying
days had at least one disruption check. That counts a day with a brief
disruption in the same way as a day with hours of disruption, which is why we
show the share of time first.

**Evidence:** The time figures pool eligible checks on shared weekdays;
the daily figure uses qualifying Metropolitan days with at least half the
service window eligible. Metropolitan versus Circle passed the internal
consistency checks; the numerical ordering alone does not establish a clear
difference between every pair. The report shows day- and week-resampled
uncertainty ranges.

**Possible chart:** An accessible overview of reported disruption, with enough
context to avoid implying that a line-wide figure describes every journey.

**Caveat:** These are whole-line labels. A problem anywhere on a line makes that
line disrupted, even if a particular passenger's route is unaffected. Status
reports measure one aspect of reliability, not punctuality or all aspects of
the passenger experience.

### 2. How serious was the disruption?

**Draft headline:** Not all disruption is equally serious

**Draft explanation:** Combining eligible checks across the three lines,
19% reported some tracked disruption, 8.4% reported severe delays or worse,
and 3% reported no service on at least part of a line. Each check represents
one line at one moment; if two lines are disrupted at the same time, both count.
This is not the percentage of moments when at least one line was disrupted.

| View | Any disruption | Severe delays or worse | No service on at least part |
| --- | ---: | ---: | ---: |
| All three lines combined | 19% | 8.4% | 3% |
| Metropolitan | 26% | 10% | 3.8% |
| Bakerloo | 19% | 9.3% | 2.9% |
| Circle | 14% | 5.7% | 2.4% |

**How to read this:** All three percentages in a row use the same eligible
line-checks as their denominator. The groups overlap: a no-service check also
counts as severe-or-worse and any disruption. Do not add the percentages or
stack them as if they were separate categories. Some of the differences between
lines are uncertain, and longer or branching lines have more places where
disruption can be reported.

**Possible chart:** Allow a reader to switch between the combined view and each
line. Show the nested nature of severity levels clearly rather than using a
stacked bar with overlapping segments.

**Composition experiment:** The same preview also shows one 100% stacked bar
per line, dividing that line's disrupted time into mutually exclusive
minor/other, severe and no-service portions. This is a different denominator
from the severity table above: the bar excludes all non-disrupted eligible time.
The shared strike filter removes whole strike-labelled episodes from this view.

**Duration experiment:** `analysis/output/storyboard/through_20261218/disruption_scatter.html`
offers both a scatter plot (one point per line episode against service date)
and a duration distribution with the dashboard's bands. Both use the same
episodes and line colours; overlapping scatter points may conceal episodes.
An optional shared filter hides entire episodes with a direct strike-action
label, including mixed-cause episodes; recovery-only episodes remain visible.
These charts explore duration, not the severity tiers above.
This refreshed local preview includes data through 18 December; the earlier
preview at `analysis/output/storyboard/disruption_scatter.html` still ends on
16 December.

**Not the complete picture (reason-based filter):** The strike filter depends
on what TfL's messages say. Across the three lines, 39% of disrupted minutes
were described only as train cancellations or delays, with no further reason.
If a strike contributed to disruption described in that way, the filter cannot
identify it. See scene 4 for the full context.

**Data and uncertainty:** The chart-ready file is
`analysis/output/storyboard/through_20261218/severity_views.csv`. Each of its 12 rows has a view,
severity tier, counts, percentage and date range. Individual-line rows also
include the report's 95% day- and week-resampled ranges, expressed as
percentages. Combined-view range fields are blank: they have not been
calculated and must not be interpreted as zero. The generated file is local and
gitignored.

For a plain-English explanation of the ranges and rush-hour comparisons, see
[Understanding resampling and uncertainty](resampling-explained.md).

**Source:** [Line-level disruption](output/storyboard/through_20261218/reliability-findings.md#line-level-disruption)
and `analysis/output/storyboard/through_20261218/findings/lines/ranking/shares.csv`. Severity is
based on the worse of the stored line status and parsed reason text for tracked
disruptions. Missing data, exclusions and nonstandard statuses follow the
definitions above; the figures do not measure passenger delay.

### 3. How did reported service change?

**Purpose:** Show how the line-status picture moved between Good Service and
different disruption severities. Read each matrix from the row to the column.

**Candidate headline:** How did service change between checks?

**Draft narrative:** Of 892 observed changes directly from minor / other
disruption, 727 went to Good Service and 117 went to severe delays. That is
82% and 13% respectively when each is divided by those 892 changes.

Across Metropolitan, Bakerloo and Circle on the shared weekdays, there were
2,632 observed changes between the four categories. The first table shows the
share of **all 2,632 changes**, with counts in brackets:

| From / to | Good Service | Minor / other | Severe | No service* |
| --- | ---: | ---: | ---: | ---: |
| Good Service | — | 25% (665) | 6.2% (163) | 7.4% (196) |
| Minor / other | 28% (727) | — | 4.4% (117) | 1.8% (48) |
| Severe | 4.3% (114) | 9.5% (250) | — | 2.2% (59) |
| No service* | 2.6% (68) | 1.3% (35) | 7.2% (190) | — |

The second table divides each change by all observed changes **from that row's
starting status**. Each row represents 100% before rounding:

| From / to | Changes from status | Good Service | Minor / other | Severe | No service* |
| --- | ---: | ---: | ---: | ---: | ---: |
| Good Service | 1,024 | — | 65% | 16% | 19% |
| Minor / other | 892 | 82% | — | 13% | 5.4% |
| Severe | 423 | 27% | 59% | — | 14% |
| No service* | 293 | 23% | 12% | 65% | — |

The percentages are calculated from the original counts and independently
rounded, so displayed totals may differ from 100%. The diagonal is blank
because unchanged checks are not counted as changes.

**Summary of observed changes:** For this summary, the worsening order is
Good Service → minor / other → severe → no service on at least part of the
line. Moving in the other direction counts as an improvement.

| Classification | Observed changes | Share of observed changes |
| --- | ---: | ---: |
| Status worsened | 1,248 | 47% |
| Status improved | 1,384 | 53% |
| Uncertain | Not measured | — |

Uncertain changes across missing, excluded or unrecognised statuses are not
included in the 2,632 changes; “not measured” does not mean none occurred.
This ordering describes reported line-wide severity, not necessarily whether
conditions improved or worsened for every passenger.

**How to interpret this:** These are changes, not unique incidents or episodes:
one episode may change more than once, and one real-world incident can affect
multiple lines. For example, 13% describes the share of observed changes *from*
minor / other that went directly to severe; it is not the percentage of all
minor-delay episodes that eventually worsened. Statuses describe the line as
a whole, not necessarily the same part of a passenger's journey.

**Method and limits:** A change requires consecutive eligible two-minute checks
on the same line and service day, including cautious short-gap fills. The
calculation does not jump over missing or excluded checks. Strike-only and
planned-closure-only time are excluded; mixed and recovery time can remain.
Special / Reduced Service, Service Closed and unknown statuses are outside
these four categories and are not treated as Good Service. Severity is the
worse of the stored line status and parsed reason text, so a change can also
reflect a change in the message.

*No service means on at least part of the line and can include a whole-line
suspension; it does not distinguish the two. The separate `Service Closed`
status is not included in this taxonomy.

**Source:** `analysis/output/storyboard/through_20261218/tables/poll_slots.csv.gz`,
using the shared-date rules and eligible slots described above. Counts are
saved in `analysis/output/storyboard/through_20261218/status_transition_counts.csv`.

### 4. How long was disruption recorded for different stated reasons?

**Purpose:** Explore whether the middle recorded episode differs depending on
what TfL initially said was happening, while distinguishing the stated reason
from an independently verified cause.

**Candidate headline:** How long did disruption last for different reported
problems?

**Draft narrative:** Across the three lines, episodes initially grouped as
track and infrastructure had a middle recorded duration of 100 minutes, based
on 170 episodes. For train faults, the middle was 68 minutes across 133
episodes. Train cancellations without a further reason were the most common
first category: 428 episodes, with a middle duration of 75 minutes.

These are descriptive comparisons, not proof that one type of problem causes
longer delays. The figures describe line-status disruption, not extra passenger
journey time.

**Working evidence:**

| First stated reason | Episodes | Median recorded minutes |
| --- | ---: | ---: |
| Track and infrastructure | 170 | 100 |
| Signals | 164 | 92 |
| Strike-related wording | 12 | 85 |
| Fire and security alerts | 78 | 81 |
| Train cancellations, no further reason given | 428 | 75 |
| Train faults | 133 | 68 |
| Engineering overrun | 28 | 60 |
| Customer and trespass incidents | 63 | 54 |

**Selection and interpretation:** The comparison combines Metropolitan,
Bakerloo and Circle on the shared weekdays. Include a reason only when it has
more than 10 episodes; this leaves 1,076 of 1,091 episodes in the displayed
groups. The threshold is a presentation choice, not a guarantee of statistical
reliability. In particular, treat the strike-related median based on 12
episodes cautiously. Keep counts next to medians.

Each episode is assigned to the first recognised group in its first available
reason; the median is of the episode's total eligible disruption minutes.
Messages can contain multiple reasons or change over time, so the duration
cannot necessarily be attributed entirely to that first group. Strike-only
minutes are excluded, but mixed episodes and recovery can remain, including in
the strike-related group. This first-reason grouping is not the same as the
preview's filter for a direct strike label at any point in an episode.

Some episodes are cut by collection boundaries or gaps; the same real-world
incident can produce episodes on multiple lines. The three lines also contribute
different numbers of episodes, and a reason's line mix may affect its pooled
median. Investigate these limitations and uncertainty before presenting
comparisons as established findings.

**Not the complete picture: “no reason given”.** TfL's messages often say only
that trains are cancelled or delayed, without saying why. These remain in the
table as “Train cancellations, no further reason given”, but their underlying
cause is unknown and could belong to any of the other groups.

| Measure | No reason given | Share |
| --- | ---: | ---: |
| Episodes, by first message (three lines) | 428 of 1,091 | 39% |
| Disrupted minutes, by each check's message (three lines) | 58,661 of 150,732 | 39% |
| Disrupted minutes: Metropolitan | 22,829 of 65,810 | 35% |
| Disrupted minutes: Bakerloo | 21,513 of 49,176 | 44% |
| Disrupted minutes: Circle | 14,319 of 35,746 | 40% |

The episode measure uses each episode's first message, like the table above.
The minute measure uses the message on every disrupted two-minute check, so
it also captures messages that change during an episode; a check naming two
reason groups gives an equal share of its time to each. Both exclude
strike-only and planned-closure-only time. In practice, the comparisons
between named reasons describe roughly three in five episodes: those where
TfL said something more specific. This differs from the small “no cause
stated” group (4 episodes), where the message contained no recognisable cause
wording at all.

**Source:** `analysis/output/storyboard/through_20261218/tables/line_episodes.csv` and the
first-reason grouping in `analysis/incident_analysis.py`. The existing
`analysis/output/storyboard/through_20261218/findings/incidents/incident_causes.csv` contains
per-line summaries; its medians cannot be averaged to obtain these pooled
medians. The pooled results are saved in
`analysis/output/storyboard/through_20261218/pooled_first_reasons.csv`.

**Visual:** To decide later.

### 5. Explore differences, including rush hour

**Question:** How does disruption vary between lines and times of day, and
which comparisons are most interesting and well supported?

**How disrupted was each period?** Each cell shows the percentage of eligible
time reported disrupted: **all stated reasons / excluding strike-only and
planned-closure-only time**.

| Line | Morning peak | Evening peak | Off-peak |
| --- | ---: | ---: | ---: |
| Metropolitan | 31% / 28% | 25% / 22% | 29% / 26% |
| Bakerloo | 23% / 20% | 29% / 27% | 20% / 17% |
| Circle | 16% / 14% | 20% / 17% | 15% / 13% |
| **Three-line aggregate** | **23% / 21%** | **25% / 22%** | **21% / 19%** |
| Hammersmith & City* | 3.3% / 1.2% | 3.9% / 2.3% | 3.6% / 1.6% |

Each figure divides disrupted checks in that period by eligible checks in that
period; the percentages therefore do not sum to 100%. The aggregate pools
line-checks for Metropolitan, Bakerloo and Circle, so simultaneous disruption
on two lines counts twice. Hammersmith & City is shown separately because its
missingness is associated with disruption; its figures should not be used to
rank lines.

All stated reasons include customer and trespass incidents, strikes and
planned closures. In the comparison, strike-only and planned-closure-only time
is removed from both the numerator and denominator; mixed causes and recovery
remain. Missing checks are not treated as Good Service, and nonstandard
statuses retain the existing taxonomy.

**Boundary rule:** Assign each two-minute check to the period in which it
occurred. For example, an episode from 09:00 to 10:00 contributes 30 minutes
to the morning peak and 30 to off-peak, rather than being assigned entirely
to its start time. Off-peak covers 14 hours of the collection window; each
peak covers three.

**Not the complete picture (exclusion column):** Strike-only and
planned-closure-only time is identified from TfL's message text. With 39% of
disrupted minutes described only as cancellations or delays without a reason,
some strike- or engineering-related time may not be identifiable and so
remains in the exclusion column. See scene 4.

**Existing comparison findings**, excluding strike-only and
planned-closure-only time:

- **Bakerloo:** 27% of eligible evening-peak checks showed disruption, versus
  17% off-peak. The 9 percentage-point difference held up in the report's
  internal checks, but this is not independent confirmation or proof of cause.
  The shares and the difference are rounded independently.
- **Metropolitan:** 28% in the morning, 22% in the evening and 26%
  off-peak are descriptive shares. The tested morning-versus-evening
  comparison did not show a clear difference.
- **Circle:** 17% in the evening and 13% off-peak are descriptive shares;
  the tested evening-versus-off-peak comparison did not show a clear difference.
- **Hammersmith & City:** Excluded from the comparison because its missing
  data are associated with disruption; it deserves a data-quality explanation,
  not a reliability ranking.

**Possible chart:** Compare morning, evening and off-peak for each line, with
uncertainty ranges or other context where needed. Decide the treatment of
ranges when drafting.

**Source:** [Line-level disruption](output/storyboard/through_20261218/reliability-findings.md#line-level-disruption),
[Claim check](output/storyboard/through_20261218/reliability-findings.md#claim-check) and
[Time of day](output/storyboard/through_20261218/reliability-findings.md#time-of-day);
the all-reasons figures are calculated from
`analysis/output/storyboard/through_20261218/tables/poll_slots.csv.gz`.

### 6. What an average can hide

**Question:** Does a high average mean most rush hours are disrupted?

**Candidate example:** Bakerloo's average qualifying evening had 27% of its
eligible time disrupted, while the middle evening had 0%. Some heavily
disrupted evenings pull the average up. This daily average is calculated
differently from the pooled share above; both round to 27%.

**Possible chart:** Show the distribution of qualifying evenings, rather than
only an average. Explore whether another line offers a clearer illustration.

**Caveat:** Off-peak lasts much longer than an evening peak, so their counts of
periods without disruption are not directly comparable.

**Source:** [Time of day](output/storyboard/through_20261218/reliability-findings.md#time-of-day).

### 7. A line is not a journey

**Question:** Can a line-wide alert overstate what happens on a particular
route?

**Candidate example:** On shared dates, 23% of complete modelled morning
Watford-to-Baker Street one-hour windows included a disruption named on that
route, versus 38% with a whole-line disruption label in the same windows.

**Possible chart:** Side-by-side comparison for the same windows. Decide later
whether this example belongs in the main narrative.

**Caveat:** These are overlapping modelled windows, not actual trips or measured
passenger delays. The primary route estimate omits messages that do not state an
affected location; an alternative assumption changes the result.

**Source:** [Main stories](output/storyboard/through_20261218/reliability-findings.md#main-stories) and the journey
analysis in the findings report.

### 8. How the dataset was made

**Question:** How can we study a history when the live status endpoint used
does not supply the historical series needed for this analysis?

**Draft explanation:** An Azure Function was used to collect TfL line-status
updates over time and save them in Azure Table Storage. The current monitor is
designed to request the four lines together every two minutes during the
weekday collection window. The analysis uses an export of the saved records,
not the dashboard snapshot. Each recorded poll includes the reported status,
severity and reason; the analysis uses the per-poll reasons when investigating
where disruption was reported.

**Possible visual:** A small flow diagram: TfL live status -> Azure Function ->
stored checks -> cleaned analysis -> story.

**Methodological implications to explain:**

- Polls are snapshots, so start and end times are approximate; missing
  observations create uncertainty.
- Short gaps are filled cautiously only when the statuses on either side agree;
  longer or uncertain gaps remain missing.
- The monitor stores only the first returned line status, so simultaneous
  additional statuses can be missed. Reason text can provide further detail,
  but it is not a complete passenger-level record.
- Coverage differs by line. In particular, Hammersmith & City had 87% usable
  slots, and its missingness is related to disruption.
- Across the two newly added service days, each line had 17 missing checks out
  of 1,200 expected. All were cautiously filled except one on the Metropolitan
  line, where the statuses on either side differed and the check remains
  unknown.
- The current source code describes the current design; historical collection
  had faults and changes, so do not imply every poll followed today's design.

**Why we used the message as well as the status label:** Each poll records
TfL's short status label, such as “Minor Delays”, and the longer message
text. During data exploration we found the label often understated the
message. For example, a check could be labelled “Minor Delays” while its
message said “No service between Baker Street and Aldgate”. This happens
partly because the monitor stores only the first status TfL returns for a
line; when several apply at once, the first is not always the most serious.

On the shared weekdays, excluding strike-only and planned-closure-only time,
the message indicated a more serious level than the label on 13% of
Metropolitan disrupted checks (4,275 of 32,905), 9.3% of Bakerloo checks
(2,281 of 24,588) and 6.8% of Circle checks (1,221 of 17,873).

| Share of eligible time | Label only | Label and message (used) |
| --- | ---: | ---: |
| Metropolitan: no service on at least part | 1.2% | 3.8% |
| Bakerloo: no service on at least part | 1.4% | 2.9% |
| Circle: no service on at least part | 1.5% | 2.4% |
| Metropolitan: severe delays or worse | 8.3% | 10% |
| Bakerloo: severe delays or worse | 8.4% | 9.3% |
| Circle: severe delays or worse | 5.5% | 5.7% |

**The decision:** For each check, we use whichever is more serious: the
label or the level stated in the message. We chose this because:

- **Label only would understate serious disruption.** It would also reverse
  the no-service ordering: label only puts Circle first and the Metropolitan
  line last; using the message puts the Metropolitan line first. Neither
  ordering on its own establishes a statistically clear difference.
- **Message only would lose information.** Some messages name no severity or
  location, so the label remains the baseline.
- **We do not downgrade TfL's own label.** In the rare cases where the message
  sounded milder than the label (19 Metropolitan, 33 Bakerloo and no Circle
  checks in this view), we kept the label.
- **We checked the message reader.** A reviewed sample of 50 Metropolitan
  messages matched 49 exactly; after fixing the one typo-related error, all
  50 matched. That second result is not an independent test, and Bakerloo and
  Circle messages use the same reader without a separate reviewed sample.

This affects how serious disruption looks, not whether a check counts as
disrupted at all. A practical message for readers: the detail in a status
message can be more informative than the coloured label alone.

**Sources:** `function_app.py`; [Data gaps and
cleaning](output/storyboard/through_20261218/reliability-findings.md#data-gaps-and-cleaning); the findings report's
status and section analyses. Label-versus-message counts are calculated from
`analysis/output/storyboard/through_20261218/tables/poll_slots.csv.gz`
(`stored_tier`, `text_tier` and `line_tier`).

## Candidate additions (placement to decide)

These are added for review; we have not yet decided whether or where they
belong in the story.

### A. A bit bad most days, or fine most days and terrible on a few?

**Purpose:** Show that lines can be unreliable in different ways, which an
average hides.

**Draft narrative:** On the Metropolitan line, only 16 of 214 qualifying days
(7.5%) had no recorded disruption, and the middle day had 20% of its time
disrupted. On Bakerloo and Circle, about 31% of days had no recorded
disruption, and Circle's middle day had just 6.6% disrupted. Yet Circle's
worst 22 days accounted for 38% of all its disrupted time.

| Line | Days with no disruption | Middle (median) day | Average day | Worst ~10% of days' share of disrupted time |
| --- | ---: | ---: | ---: | ---: |
| Metropolitan | 16 of 214 (7.5%) | 20% | 25% | 31% (22 days) |
| Bakerloo | 67 of 216 (31%) | 12% | 19% | 36% (22 days) |
| Circle | 66 of 216 (31%) | 6.6% | 14% | 38% (22 days) |

**How to read this:** Each day's figure is its disrupted eligible time divided
by its eligible time; a day qualifies when at least half its service window is
eligible. The median is the middle day when days are ordered. The final
column selects about a tenth of qualifying days with the most disrupted checks
and shows their share of all disrupted checks on qualifying days. “No
disruption” means none was recorded, not that the day was proven entirely
good. Strike-only and planned-closure-only time is excluded. Day- and
week-resampled ranges for the averages and medians are in the findings report.

**Message:** A commuter on the Metropolitan line is more likely to meet some
disruption on an ordinary day; on Circle, most days were clear but a small
number of very bad days accounted for a large share of the disruption.

**Source:** [Average day and middle day](output/storyboard/through_20261218/reliability-findings.md#average-day-and-middle-day)
and `analysis/output/storyboard/through_20261218/findings/lines/ranking/distribution.csv`.

### B. How often versus how long

**Purpose:** Separate the number of disruptions from how long each lasted.

**Draft narrative:** The Metropolitan line had about twice as many disruption
episodes as Bakerloo or Circle: an average of 12 a week, against about 6. But
its typical episode was shorter: the middle Metropolitan episode lasted 66
minutes, compared with 110 on Bakerloo and 81 on Circle.

| Line | Episodes | Average per full week | Middle episode (minutes) | Average episode (minutes) | Episodes over 3 hours |
| --- | ---: | ---: | ---: | ---: | ---: |
| Metropolitan | 534 | 12 | 66 | 123 | 17% |
| Bakerloo | 273 | 6.1 | 110 | 180 | 34% |
| Circle | 284 | 6.3 | 81 | 126 | 22% |

Episodes lasting more than three hours accounted for 56% of Metropolitan,
73% of Bakerloo and 57% of Circle disrupted minutes.

**How to read this:** An episode is a continuous run of reported disruption on
one line, ending when Good Service returns, a gap exceeds 10 minutes or the
service day ends at 01:00. A change in severity does not start a new episode.
Durations are eligible disruption minutes, excluding strike-only and
planned-closure-only time. Weekly figures use the 44 complete Monday-Friday
weeks. Week-resampled ranges: average episodes per week Metropolitan 11 to 13,
Bakerloo 5.3 to 6.9, Circle 5.3 to 7.4; middle episode Metropolitan 61 to 72,
Bakerloo 94 to 140 and Circle 69 to 92 minutes. These ranges were not used as
formal tests of differences between lines.

**Caveats:** Gaps can split one real incident into two episodes, and episodes
are cut at the end of the service day. One real-world incident can create
episodes on more than one line. Episode boundaries are approximate because
checks are two minutes apart.

**Message:** Metropolitan commuters faced frequent, shorter disruptions;
Bakerloo disruption was less frequent but tended to last longer.

**Source:** `analysis/output/storyboard/through_20261218/findings/lines/incidents/rates.csv`
and `durations.csv` in the same folder.

### C. A July spike, followed by disruption that stayed elevated

**Draft narrative:** Metropolitan disruption rose from 14–22% a month in
February–May to 27% in June and 55% in July. It fell after July, but remained
between 21% and 29% a month through December 18. The month-by-month measure
excludes strike-only and planned-closure-only time.

| Month | Feb | Mar | Apr | May | Jun | Jul | Aug | Sep | Oct | Nov | Dec* |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Disrupted eligible time | 14% | 22% | 17% | 14% | 27% | 55% | 29% | 25% | 21% | 26% | 22% |

*December covers weekdays through December 18 only.

Messages mentioning a track or points fault at Wembley Park accounted for
2,520 of July's 7,520 disrupted two-minute checks, or about 18% of eligible
time. Setting those checks aside would still leave July at 36% disrupted.
This is a descriptive comparison, not a reconstruction of what service would
have been without the fault. The fault coincided with a large part of July's
spike, but it does not by itself explain why disruption remained relatively
high in later months; the data do not establish that it caused the later
disruptions.

**What we checked:** London daily maximum temperatures rose with disruption
when all months were considered, but a within-month comparison was weak and
uncertain; only one TfL message explicitly mentioned heat-related speed
restrictions, in June. A calendar check around Wimbledon and England's World
Cup match days found no consistent event-day pattern. Wimbledon dates
overlapped the Wembley Park fault, so the raw overlap cannot distinguish an
event effect from the service problem. July coverage was normal, and we found
no change in the exported schema, analysis definitions or local monitor-code
history that explained the spike; the deployed version at the time was not
independently verified. These checks do not prove that heat or events had no
effect, but neither was substantiated as an explanation for the continuing
disruption.

**Caveat:** July was singled out after looking at the data. Treat this as an
exploratory lead, not a pre-planned or independently confirmed finding.

**Source and calculation:** The monthly percentages are the Metropolitan
`core` disrupted checks divided by eligible checks for that month in
`analysis/output/storyboard/through_20261218/tables/poll_slots.csv.gz`.
The temperature comparison used daily London historical temperatures from
[Open-Meteo](https://open-meteo.com/en/docs/historical-weather-api). Event
dates were checked against the Wimbledon Championships calendar and FIFA's
2026 World Cup schedule.

## Decisions for our next discussion

1. Review the severity section and decide how to explain its overlapping tiers.
2. Review the stated-reason narrative and its limits before drawing conclusions.
3. Explore the line and time-of-day comparisons together before selecting a
   main example.
4. Decide whether the modelled journey adds clarity or distracts from the
   rush-hour story.
5. Review the exploratory Metropolitan monthly trend and possible explanation.
6. Sketch rough charts alongside the prose; refine their appearance after the
   story and claims are agreed.

## Source data

- Narrative and methods: `analysis/output/storyboard/through_20261218/reliability-findings.md`.
- Time-band results and comparison checks:
  `analysis/output/storyboard/through_20261218/findings/time/bands/shares.csv` and
  `analysis/output/storyboard/through_20261218/findings/time/bands/differences.csv`.
- Shared-date modelled journey results:
  `analysis/output/storyboard/through_20261218/findings/met_sections/journeys_shared.csv`.
- Refreshed export: `.analysis-data/tfl_status_export_20261220_through_20261218/`.
  The original export and the earlier `analysis/reliability-findings.md` are
  preserved; the earlier report ends on 16 December.
- The refreshed export and analysis outputs are local and gitignored; they are
  not embedded in this storyboard. Their input hashes and analysis window are
  recorded in `analysis/output/storyboard/through_20261218/manifest.json`.
