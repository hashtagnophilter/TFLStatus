# TfL reliability findings

This report is generated from the full historical export, not the dashboard snapshot. Line comparisons cover 222 shared weekdays, 2026-02-10 to 2026-12-16; Metropolitan-only analyses cover 237 weekdays from 2026-01-20 to 2026-12-16. Collection is 05:00 to 01:00 the following day, London time. Any partial final service day in the export is excluded.

**What this measures:** TfL-reported line status during the collection window. It does not measure individual train punctuality, extra passenger travel time, passenger numbers or weekend service. A line counts as disrupted if TfL reports disruption *anywhere* on it. The longer, branching Metropolitan line has more places where that can happen; do not treat its whole-line score as a passenger-to-passenger ranking.

For statuses tracked as disruption, the core measure removes strike-only and planned-closure-only time from both the disrupted time and the time it is divided by. Strike recovery, late engineering finishes and mixed causes stay in. Some other status codes remain in the denominator without being counted as disruption; their treatment and a sensitivity check are explained below. Missing time is unknown, not Good Service. Each two-minute slot is observed or cautiously filled as described below.

**Reading the ranges:** D and W are 95% ranges obtained by resampling whole service days and whole weeks respectively. They show uncertainty from the observed mix of days or weeks, but cannot repair systematic missing data or guarantee future performance. Differences are in percentage points, not percent increases. The two-halves check is internal to this same dataset, not independent confirmation.

For a time-band share, the numerator is eligible two-minute checks with disruption in that band; the denominator is all eligible checks in that band. If a disruption crosses from off-peak into peak, each check stays in the band when it occurred; its start time does not move checks between bands. To estimate uncertainty, the analysis resamples whole days or weeks and recalculates the shares and their difference, keeping checks from the same period together rather than treating each as independent. The range is the middle 95% of those recalculated differences.

## Main stories

**Something, somewhere on the line:** On the shared weekdays, the Metropolitan line's core-disruption share was 25.7%, versus 13.7% on Circle. Metropolitan minus Circle was +12.0 points (D +8.8 points to +15.4 points; W +8.0 points to +16.5 points). The direction and uncertainty checks held in both halves, but this was not an independent study. These are line-wide labels, not a comparison of passengers' journeys; the Metropolitan line has more branches where a problem can occur.

**When the Bakerloo line was affected:** The whole-line evening-peak share was 26.0%, versus 16.7% off-peak; the difference was +9.3 points (D +5.7 points to +13.1 points; W +5.7 points to +13.3 points). The direction and uncertainty checks held in both halves, but this was not an independent study. The July-onward difference was +5.9 points (D +1.2 points to +10.8 points; W +1.3 points to +11.0 points). A time-of-day association does not establish its cause.

**A journey is different from a line label:** For the modelled Watford-to-Baker Street morning journey, 2,944/12,830 complete one-hour windows across 214 days had at least one reported disruption: 22.9% (D 18.4% to 27.7%; W 18.2% to 28.0%). During the same windows the whole-line label was disrupted in 4,931/12,830: 38.4% (D 32.9% to 44.0%; W 32.4% to 44.6%). The 112,426 reported disrupted minutes across 12,830 overlapping windows give an average of 8.8 (D 6.7 to 11.0; W 6.5 to 11.3) minutes. The middle window had 0.0 (D 0.0 to 0.0; W 0.0 to 0.0) minutes; 9,886/12,830 (77%) windows had no recorded disruption. These are status minutes, not extra passenger travel time. Location-free reports are omitted from this primary route estimate.

**The important data-quality exception:** Hammersmith & City had 115,540/133,200 (86.7%) usable slots, and its missing data are associated with Circle disruption on shared track. It is therefore left out of line comparisons; its recorded disruption share should not be read as a reliable line ranking.

## Line-level disruption

The tiers overlap: a no-service slot is also counted in severe-or-worse and any disruption. The numerator is disrupted two-minute slots in the tier; the denominator is all eligible slots. For tracked disruptive statuses, severities use the worse of the stored line status and the parsed reason text.

### Any disruption

| Line | Disrupted / eligible slots | Pooled share (D; W) |
| --- | --- | --- |
| Metropolitan | 32,789/127,561 (25.7%) | 25.7% (D 22.7% to 28.9%; W 21.6% to 30.5%) |
| Bakerloo | 23,850/128,399 (18.6%) | 18.6% (D 15.7% to 21.5%; W 15.1% to 22.5%) |
| Circle | 17,674/129,118 (13.7%) | 13.7% (D 11.6% to 16.0%; W 10.6% to 17.0%) |

### Severe delays or worse

| Line | Disrupted / eligible slots | Pooled share (D; W) |
| --- | --- | --- |
| Metropolitan | 13,282/127,561 (10.4%) | 10.4% (D 8.3% to 12.6%; W 7.9% to 13.3%) |
| Bakerloo | 11,601/128,399 (9.0%) | 9.0% (D 7.0% to 11.2%; W 6.7% to 11.9%) |
| Circle | 7,408/129,118 (5.7%) | 5.7% (D 4.4% to 7.3%; W 4.2% to 7.4%) |

### No service on part of line

| Line | Disrupted / eligible slots | Pooled share (D; W) |
| --- | --- | --- |
| Metropolitan | 4,881/127,561 (3.8%) | 3.8% (D 2.4% to 5.4%; W 2.1% to 6.1%) |
| Bakerloo | 3,682/128,399 (2.9%) | 2.9% (D 1.9% to 3.9%; W 2.0% to 3.8%) |
| Circle | 3,100/129,118 (2.4%) | 2.4% (D 1.5% to 3.5%; W 1.4% to 3.4%) |

The numerical ordering alone does not establish that every pair differs. In particular, a longer or branching line is easier to label disrupted somewhere. Planned and strike-only disruption is shown separately below rather than treated as reliable service.

### Average day and middle day

Each input is a qualifying day's disrupted eligible minutes divided by its eligible minutes. A day qualifies when at least half the service window is eligible. The average is the sum of those daily percentages divided by the number of qualifying days shown; the median is the middle of those same ordered daily percentages (or the average of the two middle values). The sum column supplies the average's numerator in percentage points. The last column counts days with no recorded disruption in that tier, not days proven entirely good.

**Any disruption**

| Line | Days | Sum of daily % | Average day (D; W) | Median day (D; W) | Zero days / days |
| --- | --- | --- | --- | --- | --- |
| Metropolitan | 212 | 5,422.3 | 25.6% (D 22.6% to 28.9%; W 21.3% to 29.9%) | 20.4% (D 16.2% to 24.3%; W 15.1% to 25.2%) | 16/212 (8%) |
| Bakerloo | 214 | 4,031.1 | 18.8% (D 16.0% to 21.7%; W 15.2% to 22.8%) | 11.7% (D 7.7% to 15.8%; W 7.6% to 16.3%) | 67/214 (31%) |
| Circle | 214 | 2,915.5 | 13.6% (D 11.4% to 15.9%; W 10.6% to 16.9%) | 6.4% (D 5.6% to 9.7%; W 5.2% to 10.5%) | 66/214 (31%) |

**Severe delays or worse**

| Line | Days | Sum of daily % | Average day (D; W) | Median day (D; W) | Zero days / days |
| --- | --- | --- | --- | --- | --- |
| Metropolitan | 212 | 2,186.1 | 10.3% (D 8.3% to 12.7%; W 7.8% to 13.2%) | 5.3% (D 3.2% to 6.4%; W 3.2% to 6.5%) | 71/212 (33%) |
| Bakerloo | 214 | 1,988.4 | 9.3% (D 7.2% to 11.6%; W 6.7% to 12.4%) | 0.0% (D 0.0% to 2.2%; W 0.0% to 2.5%) | 112/214 (52%) |
| Circle | 214 | 1,225.6 | 5.7% (D 4.3% to 7.2%; W 4.3% to 7.3%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.4%) | 123/214 (57%) |

**No service on part of line**

| Line | Days | Sum of daily % | Average day (D; W) | Median day (D; W) | Zero days / days |
| --- | --- | --- | --- | --- | --- |
| Metropolitan | 212 | 794.7 | 3.7% (D 2.5% to 5.5%; W 2.1% to 6.0%) | 0.0% (D 0.0% to 0.7%; W 0.0% to 0.9%) | 116/212 (55%) |
| Bakerloo | 214 | 660.8 | 3.1% (D 2.0% to 4.4%; W 2.0% to 4.4%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 147/214 (69%) |
| Circle | 214 | 516.9 | 2.4% (D 1.5% to 3.5%; W 1.5% to 3.5%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 158/214 (74%) |

The average and median weight each qualifying day equally, unlike the pooled shares above. When the average is higher than the median, some higher-disruption days pull the average above the middle day's value.

The following are numerical orders, not claims that differences between every pair are established:

| Tier | Pooled | Average day | Median day |
| --- | --- | --- | --- |
| any disruption | Metropolitan > Bakerloo > Circle | Metropolitan > Bakerloo > Circle | Metropolitan > Bakerloo > Circle |
| severe delays or worse | Metropolitan > Bakerloo > Circle | Metropolitan > Bakerloo > Circle | Metropolitan > Bakerloo = Circle |
| no service on part of line | Metropolitan > Bakerloo > Circle | Metropolitan > Bakerloo > Circle | Metropolitan = Bakerloo = Circle |

This is a simple top-decile concentration measure, not a formal index. For each line it selects about one tenth of the qualifying days, rounded up, with the most any-disruption two-minute checks (not the highest daily percentages). The final column shows the share of all recorded core-disruption checks that fell on those selected days; it is a share of disrupted time, not a share of incidents. For example, on Metropolitan, 22 of 212 qualifying days account for 31.4% of its disrupted checks.

| Line | Worst days / qualifying days | Disrupted slots on those days / all qualifying days |
| --- | --- | --- |
| Metropolitan | 22/212 | 10,103/32,144 (31.4%) |
| Bakerloo | 22/214 | 8,716/23,753 (36.7%) |
| Circle | 22/214 | 6,730/17,470 (38.5%) |

## Claim check

Day and week verdicts are listed separately. A replicated verdict means the comparison had the same direction with ranges excluding zero in both halves, passed the whole-period check and the day-based multiple-comparison adjustment. It is an internal consistency check, not a second study. Section and journey claims have not been tested by half.

| Question | Severity and level | Both halves? Day / week verdict | Average versus median |
| --- | --- | --- | --- |
| Metropolitan versus Circle | Any; whole line | replicated / replicated | See average-day and median-day orders above |
| Metropolitan versus Bakerloo | Any; whole line | same direction in both halves, weaker in one / same direction in both halves, weaker in one | See line-day orders above |
| Bakerloo evening versus off-peak | Any; whole-line time band | replicated / replicated | Compare average and median in the time-band table |
| Circle evening versus off-peak | Any; whole-line time band | no clear difference / no clear difference | Compare average and median in the time-band table |
| Metropolitan morning versus evening | Any; whole-line time band | no clear difference / no clear difference | See time-band table |
| Friday versus other weekdays | Any; whole line | Metropolitan: no clear difference; Bakerloo: no clear difference; Circle: no clear difference | No separate average/median ranking claimed |
| July versus other months | Any; Metropolitan whole line | Selected after inspection; not applicable | Both daily values are shown below |
| Metropolitan sections | Any; named sections | Not tested by half | Average and median section orders can differ |
| Metropolitan journey windows | Any; modelled journey | Not tested by half | Window means and medians are shown below |
| Episodes and their duration | Any; line or section episode | Descriptive; not tested by half | Both means and medians are shown below |
| Hammersmith & City line ranking | Data quality | Excluded: missingness is related to disruption | Not applicable |

The rows below show paired differences for the main comparisons, including both halves. Positive values mean the first line or period was more often disrupted. The line and time-band comparisons were each adjusted for their respective families of tests.

| Comparison | Whole period (D; W) | February-June (D; W) | July onward (D; W) | Day / week verdict |
| --- | --- | --- | --- | --- |
| Metropolitan - Circle, any | +12.0 points (D +8.8 points to +15.4 points; W +8.0 points to +16.5 points) | +5.5 points (D +1.4 points to +9.8 points; W +1.5 points to +9.0 points) | +17.1 points (D +12.3 points to +21.8 points; W +11.4 points to +23.3 points) | replicated / replicated |
| Metropolitan - Bakerloo, any | +7.1 points (D +3.2 points to +11.0 points; W +2.0 points to +12.3 points) | +1.3 points (D -3.6 points to +6.2 points; W -4.2 points to +6.5 points) | +11.7 points (D +5.8 points to +17.6 points; W +4.2 points to +19.1 points) | same direction in both halves, weaker in one / same direction in both halves, weaker in one |
| Bakerloo evening - off-peak, any | +9.3 points (D +5.7 points to +13.1 points; W +5.7 points to +13.3 points) | +13.7 points (D +8.2 points to +19.5 points; W +8.2 points to +19.4 points) | +5.9 points (D +1.2 points to +10.8 points; W +1.3 points to +11.0 points) | replicated / replicated |

## Time of day

Morning peak is 06:30-09:30 and evening peak is 16:00-19:00, London time. Off-peak is the remaining collection time and is much longer than either peak. These tables are whole-line status, not journey-specific experience.

For each qualifying line-day and time band, divide disrupted eligible minutes by eligible minutes in that band; at least half the band must be eligible. Each average divides the sum of those daily percentages by the displayed number of periods. Each median is the middle of those ordered percentages. Zero counts are periods with no recorded disruption in the tier; different band lengths mean those zero counts are not directly comparable.

### Any disruption

| Line and band | Pooled disrupted / eligible | Periods | Sum of daily % | Average period (D; W) | Median period (D; W) | Zero periods / periods |
| --- | --- | --- | --- | --- | --- | --- |
| Metropolitan - Morning peak | 5,529/19,238 (28.7%) | 214 | 6,156.0 | 28.8% (D 24.3% to 33.4%; W 23.7% to 34.2%) | 13.9% (D 1.1% to 22.8%; W 1.1% to 22.8%) | 92/214 (43%) |
| Metropolitan - Evening peak | 4,279/19,175 (22.3%) | 213 | 4,743.0 | 22.3% (D 18.0% to 26.8%; W 16.8% to 28.1%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 122/213 (57%) |
| Metropolitan - Off-peak | 22,981/89,148 (25.8%) | 212 | 5,428.5 | 25.6% (D 22.5% to 29.0%; W 21.0% to 30.2%) | 19.6% (D 14.5% to 23.9%; W 13.7% to 24.8%) | 24/212 (11%) |
| Bakerloo - Morning peak | 3,852/19,340 (19.9%) | 215 | 4,283.7 | 19.9% (D 15.6% to 24.4%; W 14.8% to 25.3%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 140/215 (65%) |
| Bakerloo - Evening peak | 5,022/19,301 (26.0%) | 215 | 5,616.2 | 26.1% (D 21.3% to 31.3%; W 21.1% to 32.1%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 3.3%) | 122/215 (57%) |
| Bakerloo - Off-peak | 14,976/89,758 (16.7%) | 213 | 3,540.4 | 16.6% (D 13.6% to 19.6%; W 13.0% to 20.5%) | 7.9% (D 4.0% to 12.1%; W 4.0% to 12.1%) | 78/213 (37%) |
| Circle - Morning peak | 2,612/19,501 (13.4%) | 217 | 2,904.3 | 13.4% (D 10.2% to 17.1%; W 8.7% to 18.4%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 156/217 (72%) |
| Circle - Evening peak | 3,414/19,409 (17.6%) | 216 | 3,811.0 | 17.6% (D 13.6% to 21.9%; W 12.7% to 22.7%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 144/216 (67%) |
| Circle - Off-peak | 11,648/90,208 (12.9%) | 214 | 2,742.4 | 12.8% (D 10.7% to 15.1%; W 9.5% to 16.0%) | 6.6% (D 3.7% to 8.6%; W 2.4% to 8.8%) | 78/214 (36%) |

### Severe delays or worse

| Line and band | Pooled disrupted / eligible | Periods | Sum of daily % | Average period (D; W) | Median period (D; W) | Zero periods / periods |
| --- | --- | --- | --- | --- | --- | --- |
| Metropolitan - Morning peak | 2,029/19,238 (10.5%) | 214 | 2,260.4 | 10.6% (D 7.5% to 13.9%; W 7.5% to 14.0%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 159/214 (74%) |
| Metropolitan - Evening peak | 1,928/19,175 (10.1%) | 213 | 2,125.8 | 10.0% (D 6.7% to 13.4%; W 6.6% to 13.9%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 169/213 (79%) |
| Metropolitan - Off-peak | 9,325/89,148 (10.5%) | 212 | 2,197.7 | 10.4% (D 8.2% to 12.6%; W 7.7% to 13.3%) | 4.0% (D 1.9% to 5.7%; W 1.4% to 6.4%) | 84/212 (40%) |
| Bakerloo - Morning peak | 1,485/19,340 (7.7%) | 215 | 1,652.6 | 7.7% (D 4.9% to 10.7%; W 4.2% to 11.5%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 185/215 (86%) |
| Bakerloo - Evening peak | 1,876/19,301 (9.7%) | 215 | 2,094.6 | 9.7% (D 6.6% to 13.0%; W 6.2% to 13.8%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 173/215 (80%) |
| Bakerloo - Off-peak | 8,240/89,758 (9.2%) | 213 | 1,932.5 | 9.1% (D 7.0% to 11.4%; W 6.6% to 12.1%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.1%) | 123/213 (58%) |
| Circle - Morning peak | 912/19,501 (4.7%) | 217 | 1,014.9 | 4.7% (D 2.7% to 7.1%; W 2.6% to 7.0%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 191/217 (88%) |
| Circle - Evening peak | 1,529/19,409 (7.9%) | 216 | 1,704.3 | 7.9% (D 5.3% to 10.6%; W 5.3% to 10.8%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 175/216 (81%) |
| Circle - Off-peak | 4,967/90,208 (5.5%) | 214 | 1,173.6 | 5.5% (D 4.1% to 7.0%; W 3.9% to 7.2%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 133/214 (62%) |

### No service on part of line

| Line and band | Pooled disrupted / eligible | Periods | Sum of daily % | Average period (D; W) | Median period (D; W) | Zero periods / periods |
| --- | --- | --- | --- | --- | --- | --- |
| Metropolitan - Morning peak | 778/19,238 (4.0%) | 214 | 866.4 | 4.0% (D 2.3% to 6.0%; W 2.0% to 6.9%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 184/214 (86%) |
| Metropolitan - Evening peak | 687/19,175 (3.6%) | 213 | 724.5 | 3.4% (D 1.6% to 5.6%; W 1.4% to 6.0%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 195/213 (92%) |
| Metropolitan - Off-peak | 3,416/89,148 (3.8%) | 212 | 794.8 | 3.7% (D 2.3% to 5.4%; W 2.1% to 6.0%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 131/212 (62%) |
| Bakerloo - Morning peak | 581/19,340 (3.0%) | 215 | 646.2 | 3.0% (D 1.4% to 5.0%; W 1.2% to 5.0%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 198/215 (92%) |
| Bakerloo - Evening peak | 549/19,301 (2.8%) | 215 | 584.4 | 2.7% (D 1.2% to 4.4%; W 1.3% to 4.4%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 198/215 (92%) |
| Bakerloo - Off-peak | 2,552/89,758 (2.8%) | 213 | 564.8 | 2.7% (D 1.8% to 3.6%; W 1.8% to 3.6%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 155/213 (73%) |
| Circle - Morning peak | 379/19,501 (1.9%) | 217 | 422.2 | 1.9% (D 0.6% to 3.5%; W 0.7% to 3.6%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 207/217 (95%) |
| Circle - Evening peak | 414/19,409 (2.1%) | 216 | 460.7 | 2.1% (D 0.8% to 3.7%; W 0.9% to 3.8%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 200/216 (93%) |
| Circle - Off-peak | 2,307/90,208 (2.6%) | 214 | 549.5 | 2.6% (D 1.6% to 3.7%; W 1.7% to 3.6%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 166/214 (78%) |

The evening-versus-off-peak difference is a comparison of pooled shares, whereas the average and median describe the distribution of individual periods. An average can be higher even when the middle period is zero: a minority of badly affected periods can pull the average up. The no-service band estimates are descriptive, not an additional confirmed time-of-day finding. A time association does not establish that rush hour caused disruption.

For Bakerloo, the evening average in the table is higher than the off-peak average, but its median is lower: some badly affected evenings raise the average while the middle evening remains less affected. Off-peak lasts longer, so its zero-period count is not directly comparable with the evening count.

## Metropolitan: a selected month and named sections

**July 2026 is exploratory:** it was selected after inspecting these data, not chosen in advance as an independent seasonal test. The pooled share was 7,520/13,785 (54.6%) in that month versus 26,286/122,686 (21.4%) in the other Metropolitan months. The difference was +33.1 points (D +21.7 points to +45.7 points; W +17.9 points to +49.6 points). After removing the three most disrupted days in that month, the remaining pooled share was 5,733/11,985 (47.8%).

For each qualifying day, its percentage is core-disrupted minutes divided by eligible minutes. Each average is the displayed sum of daily percentages divided by its displayed day count; each median is the middle of those ordered daily percentages. This uses all Metropolitan history, including days before the shared line-comparison window.

| Period | Days | Sum of daily % | Average day (D; W) | Median day (D; W) | Zero / days |
| --- | --- | --- | --- | --- | --- |
| July 2026 | 23 | 1,254.7 | 54.6% (D 43.6% to 66.1%; W 41.8% to 68.6%) | 47.3% (D 35.7% to 67.9%; W 37.7% to 67.9%) | 0/23 (0%) |
| Other months | 204 | 4,341.1 | 21.3% (D 18.5% to 24.0%; W 18.0% to 24.9%) | 16.5% (D 13.7% to 20.5%; W 12.9% to 21.0%) | 21/204 (10%) |

### Named sections

A section is counted only where the reason for that particular poll names it as affected. Several sections can be named at once, so their times cannot be added to make a line total. The denominator includes eligible Metropolitan time even when the affected location is not stated. The primary section estimate is therefore a measure of **named** disruption, not proof that all unmentioned sections were unaffected.

Of Metropolitan core-disruption slots, 5,859/33,806 (17.3%) had no affected location stated. Partially located clauses and filled checks without a stable reason add uncertainty. Counting every location-free clause as affecting every journey is shown as a scenario below; it is not a guaranteed upper bound.

For each qualifying Metropolitan day, a section's percentage is minutes naming that section as disrupted divided by all eligible Metropolitan minutes. Each average divides the displayed sum of daily percentages by the displayed day count; each median is the middle of those daily percentages. Zero counts mean no disruption was recorded as naming that section on the qualifying day.

| Named section | Pooled named / eligible | Days | Sum of daily % | Average day (D; W) | Median day (D; W) | Zero / days |
| --- | --- | --- | --- | --- | --- | --- |
| City (Aldgate - Baker Street) | 8,349/136,471 (6.1%) | 227 | 1,369.3 | 6.0% (D 4.4% to 8.0%; W 4.1% to 8.3%) | 0.0% (D 0.0% to 2.2%; W 0.0% to 2.2%) | 123/227 (54%) |
| Inner trunk (Baker Street - Wembley Park) | 9,645/136,471 (7.1%) | 227 | 1,584.2 | 7.0% (D 5.0% to 9.3%; W 4.3% to 10.1%) | 0.0% (D 0.0% to 1.5%; W 0.0% to 2.0%) | 123/227 (54%) |
| Outer trunk (Wembley Park - Harrow) | 8,077/136,471 (5.9%) | 227 | 1,322.3 | 5.8% (D 4.0% to 7.9%; W 3.5% to 8.8%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 133/227 (59%) |
| Uxbridge branch | 10,443/136,471 (7.7%) | 227 | 1,695.3 | 7.5% (D 6.0% to 9.1%; W 5.8% to 9.2%) | 2.7% (D 1.0% to 4.3%; W 1.2% to 4.3%) | 98/227 (43%) |
| North trunk (Harrow - Moor Park) | 6,515/136,471 (4.8%) | 227 | 1,061.8 | 4.7% (D 3.5% to 6.0%; W 3.4% to 6.1%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 132/227 (58%) |
| Watford branch | 10,763/136,471 (7.9%) | 227 | 1,771.0 | 7.8% (D 6.4% to 9.4%; W 5.9% to 10.0%) | 2.8% (D 1.5% to 4.5%; W 0.0% to 4.5%) | 96/227 (42%) |
| Amersham branch | 10,272/136,471 (7.5%) | 227 | 1,689.9 | 7.4% (D 6.1% to 8.8%; W 5.8% to 9.3%) | 4.2% (D 2.8% to 5.2%; W 2.1% to 5.7%) | 81/227 (36%) |
| Chesham branch | 8,855/136,471 (6.5%) | 227 | 1,453.2 | 6.4% (D 5.2% to 7.9%; W 4.9% to 8.1%) | 2.8% (D 0.5% to 4.3%; W 0.0% to 4.4%) | 98/227 (43%) |

At the table's rounding, the highest observed average is Watford branch; the highest observed median is Amersham branch. This is a descriptive ordering, not a statistically established winner: the sections were not subjected to an adjusted pairwise test.

**Why per-poll reasons matter:** in 377 of 1,019 runs with an unchanged stored disrupted status, the text changed. The parsed section footprint changed in 237 runs; this includes changes in direction or severity as well as location. The set of named sections itself changed in 201 runs, including 138 where one named set changed to another. A delay row that preserves only the first reason cannot reconstruct these changes.

The reviewed parser could place at least part of the disruption in 32,880/39,000 (84.3%) of all disrupted Metropolitan slots, including planned and strike time. Reason text indicated a worse tier than the stored status on 6,786 slots; no-service slots rose from 4,028 using the stored status alone to 9,883 using the worse of status and text. This comparison excludes the few slots with no reason and is not restricted to core reliability time.

In the reviewed set, the original parser matched 49 of 50 reasons exactly (nominal 95% Wilson range 89.5% to 99.7%); this is a description of a small, stratified review sample, not a representative confidence interval for all messages or affected time. After the reviewed typo correction it matches 50 of 50. The corrected result is not an independent accuracy test, because the fix used this same review.

In the full Metropolitan history, among episodes whose first *named* locations were branches only, 30/313 (9.6%) later named a trunk section. Among those first naming only trunk sections, 48/130 (36.9%) later named a branch. The first named location may not be the incident's actual start; a later change in the wording does not prove that a physical problem spread or caused another problem.

## One-hour peak commute windows

These are modelled windows, not actual passengers or measured extra journey time. Each window lasts one hour and can start every two minutes from 06:30 to 08:30 in the morning or 16:00 to 18:00 in the evening, so it finishes inside the peak. Morning Metropolitan journeys run towards the named central station; evening journeys run in the opposite direction. Windows with any missing or excluded slot are omitted, but cautious short-gap fills count as usable. Windows overlap heavily; they are not independent trips.

The hit share is the number of complete eligible windows with at least one reported core-disruption slot divided by all complete eligible windows. The average minutes are the displayed sum of disrupted status minutes across those windows divided by the number of windows. The median is the middle of those same ordered window durations, not a separate ratio. The last column shows how many windows recorded zero such minutes. A zero median means at least half the included windows had zero recorded minutes; it does not prove a passenger's train was punctual. Since windows overlap, their summed minutes deliberately count the same clock time in multiple windows.

### Whole-line windows

| Line or journey | Peak | Days | Hit / windows: share (D; W) | Total minutes / windows | Average minutes (D; W) | Median minutes (D; W) | Zero / windows |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Metropolitan | Morning peak | 214 | 4,931/12,830: 38.4% (D 32.9% to 44.0%; W 32.4% to 44.6%); about 1 in 2.6 windows | 213,170/12,830 | 16.6 (D 13.8 to 19.7; W 13.4 to 20.0) | 0.0 (D 0.0 to 0.0; W 0.0 to 0.0) | 7,899/12,830 (62%) |
| Metropolitan | Evening peak | 214 | 3,808/12,822: 29.7% (D 24.6% to 35.1%; W 23.9% to 36.0%); about 1 in 3.4 windows | 166,780/12,822 | 13.0 (D 10.2 to 15.8; W 9.9 to 16.6) | 0.0 (D 0.0 to 0.0; W 0.0 to 0.0) | 9,014/12,822 (70%) |
| Bakerloo | Morning peak | 215 | 3,457/13,021: 26.5% (D 21.5% to 32.1%; W 20.2% to 33.6%); about 1 in 3.8 windows | 163,066/13,021 | 12.5 (D 9.7 to 15.5; W 9.0 to 15.9) | 0.0 (D 0.0 to 0.0; W 0.0 to 0.0) | 9,564/13,021 (73%) |
| Bakerloo | Evening peak | 215 | 4,133/12,880: 32.1% (D 26.5% to 37.9%; W 25.5% to 39.3%); about 1 in 3.1 windows | 200,194/12,880 | 15.5 (D 12.6 to 18.8; W 12.2 to 19.3) | 0.0 (D 0.0 to 0.0; W 0.0 to 0.0) | 8,747/12,880 (68%) |
| Circle | Morning peak | 217 | 2,392/13,140: 18.2% (D 13.7% to 23.0%; W 12.6% to 25.3%); about 1 in 5.5 windows | 102,680/13,140 | 7.8 (D 5.7 to 10.1; W 5.0 to 11.1) | 0.0 (D 0.0 to 0.0; W 0.0 to 0.0) | 10,748/13,140 (82%) |
| Circle | Evening peak | 216 | 3,009/13,007: 23.1% (D 18.3% to 28.4%; W 17.5% to 29.1%); about 1 in 4.3 windows | 136,716/13,007 | 10.5 (D 7.9 to 13.2; W 7.7 to 13.6) | 0.0 (D 0.0 to 0.0; W 0.0 to 0.0) | 9,998/13,007 (77%) |

### Metropolitan journeys, primary location rule

These rows use the same shared dates as the whole-line rows above. A journey is hit when a disruptive reason overlaps its station-to-station route in the relevant direction. Location-free clauses are excluded from this primary journey match. A station named only as the cause is not automatically an affected station. In particular, the Chesham route does not include the separate Chalfont & Latimer-Amersham spur.

| Line or journey | Peak | Days | Hit / windows: share (D; W) | Total minutes / windows | Average minutes (D; W) | Median minutes (D; W) | Zero / windows |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Amersham - Baker Street | Morning peak | 214 | 3,009/12,830: 23.5% (D 18.8% to 28.3%; W 18.6% to 29.0%); about 1 in 4.3 windows | 112,302/12,830 | 8.8 (D 6.6 to 11.0; W 6.3 to 11.6) | 0.0 (D 0.0 to 0.0; W 0.0 to 0.0) | 9,821/12,830 (77%) |
| Amersham - Baker Street | Evening peak | 214 | 2,313/12,822: 18.0% (D 13.8% to 22.5%; W 13.5% to 22.5%); about 1 in 5.5 windows | 87,288/12,822 | 6.8 (D 4.9 to 9.0; W 4.7 to 9.1) | 0.0 (D 0.0 to 0.0; W 0.0 to 0.0) | 10,509/12,822 (82%) |
| Chesham - Baker Street | Morning peak | 214 | 3,093/12,830: 24.1% (D 19.5% to 28.9%; W 19.2% to 29.4%); about 1 in 4.1 windows | 114,256/12,830 | 8.9 (D 6.8 to 11.1; W 6.4 to 11.7) | 0.0 (D 0.0 to 0.0; W 0.0 to 0.0) | 9,737/12,830 (76%) |
| Chesham - Baker Street | Evening peak | 214 | 2,301/12,822: 17.9% (D 13.6% to 22.6%; W 13.3% to 22.7%); about 1 in 5.6 windows | 87,534/12,822 | 6.8 (D 4.9 to 9.0; W 4.7 to 9.3) | 0.0 (D 0.0 to 0.0; W 0.0 to 0.0) | 10,521/12,822 (82%) |
| Harrow-on-the-Hill - Aldgate | Morning peak | 214 | 1,964/12,830: 15.3% (D 11.3% to 19.5%; W 10.8% to 20.4%); about 1 in 6.5 windows | 79,346/12,830 | 6.2 (D 4.3 to 8.3; W 3.9 to 8.7) | 0.0 (D 0.0 to 0.0; W 0.0 to 0.0) | 10,866/12,830 (85%) |
| Harrow-on-the-Hill - Aldgate | Evening peak | 214 | 1,241/12,822: 9.7% (D 6.5% to 13.3%; W 6.5% to 13.4%); about 1 in 10.3 windows | 50,652/12,822 | 4.0 (D 2.3 to 5.7; W 2.3 to 5.9) | 0.0 (D 0.0 to 0.0; W 0.0 to 0.0) | 11,581/12,822 (90%) |
| Uxbridge - Baker Street | Morning peak | 214 | 2,573/12,830: 20.1% (D 15.8% to 24.8%; W 15.2% to 25.1%); about 1 in 5.0 windows | 103,636/12,830 | 8.1 (D 5.9 to 10.4; W 5.6 to 10.8) | 0.0 (D 0.0 to 0.0; W 0.0 to 0.0) | 10,257/12,830 (80%) |
| Uxbridge - Baker Street | Evening peak | 214 | 1,626/12,822: 12.7% (D 8.8% to 16.7%; W 9.1% to 16.3%); about 1 in 7.9 windows | 69,488/12,822 | 5.4 (D 3.7 to 7.4; W 3.7 to 7.2) | 0.0 (D 0.0 to 0.0; W 0.0 to 0.0) | 11,196/12,822 (87%) |
| Watford - Baker Street | Morning peak | 214 | 2,944/12,830: 22.9% (D 18.4% to 27.7%; W 18.2% to 28.0%); about 1 in 4.4 windows | 112,426/12,830 | 8.8 (D 6.7 to 11.0; W 6.5 to 11.3) | 0.0 (D 0.0 to 0.0; W 0.0 to 0.0) | 9,886/12,830 (77%) |
| Watford - Baker Street | Evening peak | 214 | 1,651/12,822: 12.9% (D 9.3% to 16.7%; W 8.8% to 17.4%); about 1 in 7.8 windows | 67,794/12,822 | 5.3 (D 3.5 to 7.2; W 3.2 to 7.7) | 0.0 (D 0.0 to 0.0; W 0.0 to 0.0) | 11,171/12,822 (87%) |

The journey values are proxies for the specified routes, not evidence that a traveller would have been delayed for exactly the minutes shown. Differences between routes have not been established by an adjusted pairwise comparison.

### Location-free sensitivity

This scenario counts location-free disruptive clauses as affecting the entire line, including location-free clauses in a partly located message. The denominator is the same complete-window count as in the primary estimate. It is an illustration of sensitivity to missing locations, not a measurement of where those disruptions actually occurred or a guaranteed upper bound.

| Journey | Peak | Primary hit / windows | Scenario hit / windows | Scenario share (D; W) |
| --- | --- | --- | --- | --- |
| Amersham - Baker Street | Morning peak | 3,009/12,830 (23.5%) | 3,683/12,830 (28.7%) | 28.7% (D 23.6% to 34.3%; W 23.2% to 34.4%) |
| Amersham - Baker Street | Evening peak | 2,313/12,822 (18.0%) | 2,860/12,822 (22.3%) | 22.3% (D 17.8% to 27.1%; W 16.6% to 28.3%) |
| Chesham - Baker Street | Morning peak | 3,093/12,830 (24.1%) | 3,767/12,830 (29.4%) | 29.4% (D 24.2% to 34.7%; W 23.9% to 35.3%) |
| Chesham - Baker Street | Evening peak | 2,301/12,822 (17.9%) | 2,826/12,822 (22.0%) | 22.0% (D 17.3% to 27.0%; W 16.7% to 28.1%) |
| Harrow-on-the-Hill - Aldgate | Morning peak | 1,964/12,830 (15.3%) | 2,685/12,830 (20.9%) | 20.9% (D 16.1% to 26.3%; W 15.9% to 25.9%) |
| Harrow-on-the-Hill - Aldgate | Evening peak | 1,241/12,822 (9.7%) | 1,820/12,822 (14.2%) | 14.2% (D 10.4% to 18.5%; W 10.2% to 18.5%) |
| Uxbridge - Baker Street | Morning peak | 2,573/12,830 (20.1%) | 3,259/12,830 (25.4%) | 25.4% (D 20.1% to 30.6%; W 20.1% to 30.7%) |
| Uxbridge - Baker Street | Evening peak | 1,626/12,822 (12.7%) | 2,201/12,822 (17.2%) | 17.2% (D 12.7% to 21.8%; W 12.4% to 22.2%) |
| Watford - Baker Street | Morning peak | 2,944/12,830 (22.9%) | 3,614/12,830 (28.2%) | 28.2% (D 23.0% to 33.5%; W 22.9% to 33.6%) |
| Watford - Baker Street | Evening peak | 1,651/12,822 (12.9%) | 2,267/12,822 (17.7%) | 17.7% (D 13.3% to 22.4%; W 12.6% to 23.1%) |

## Episodes, duration and stated causes

An episode joins consecutive disrupted checks on one line and is split at a service-day boundary or an unresolved long gap. It is not necessarily a unique real-world incident. Tier-specific episode counts below count episodes that reached that tier at least once; the tiers overlap and must not be added together.

For weekly counts, the average is the displayed episode total divided by the number of complete five-day weeks. The median is the middle of those individual weekly counts, including weeks with zero. Its W range resamples complete weeks; a day-resampled median would not preserve an observed week. The separate per-100-hour rate uses all shared service days, including partial weeks, divided by eligible hours including cautious fills.

| Line | Episode tier | Full-week episodes / weeks | Average / week (D; W) | Median / week (W) | Zero weeks / weeks | Episodes / eligible hours: per 100 h |
| --- | --- | --- | --- | --- | --- | --- |
| Metropolitan | any disruption | 517/43 | 12.0 (D 10.9 to 13.2; W 10.6 to 13.5) | 12.0 (W 10.0 to 14.0) | 0/43 (0%) | 530 / 4,252.0 h: 12.5 |
| Bakerloo | any disruption | 260/43 | 6.0 (D 5.3 to 6.9; W 5.3 to 6.9) | 6.0 (W 5.0 to 7.0) | 0/43 (0%) | 269 / 4,280.0 h: 6.3 |
| Circle | any disruption | 272/43 | 6.3 (D 5.5 to 7.2; W 5.3 to 7.4) | 6.0 (W 5.0 to 7.0) | 1/43 (2%) | 279 / 4,303.9 h: 6.5 |
| Metropolitan | severe delays or worse | 230/43 | 5.3 (D 4.7 to 6.2; W 4.4 to 6.3) | 5.0 (W 4.0 to 6.0) | 1/43 (2%) | 235 / 4,252.0 h: 5.5 |
| Bakerloo | severe delays or worse | 144/43 | 3.3 (D 2.7 to 4.0; W 2.7 to 4.0) | 3.0 (W 3.0 to 4.0) | 3/43 (7%) | 148 / 4,280.0 h: 3.5 |
| Circle | severe delays or worse | 138/43 | 3.2 (D 2.6 to 3.8; W 2.5 to 3.9) | 3.0 (W 2.0 to 4.0) | 4/43 (9%) | 139 / 4,303.9 h: 3.2 |
| Metropolitan | no service on part of line | 126/43 | 2.9 (D 2.4 to 3.5; W 2.3 to 3.6) | 2.0 (W 2.0 to 3.0) | 2/43 (5%) | 130 / 4,252.0 h: 3.1 |
| Bakerloo | no service on part of line | 91/43 | 2.1 (D 1.7 to 2.6; W 1.6 to 2.6) | 2.0 (W 1.0 to 2.0) | 9/43 (21%) | 93 / 4,280.0 h: 2.2 |
| Circle | no service on part of line | 69/43 | 1.6 (D 1.2 to 2.0; W 1.2 to 2.1) | 1.0 (W 1.0 to 2.0) | 10/43 (23%) | 70 / 4,303.9 h: 1.6 |

For episode minutes, the numerator is total recorded core-disruption minutes across the displayed number of episodes; the average divides one by the other. The median is the middle of those same ordered episode durations. An average above the median means that longer episodes pull the average up. These are recorded minutes, not necessarily complete elapsed incidents: some began before collection, crossed the day boundary or ended at a gap.

| Line | Recorded minutes / episodes | Average minutes (D; W) | Median minutes (D; W) |
| --- | --- | --- | --- |
| Metropolitan | 65,578/530 | 123.7 (D 108.6 to 141.1; W 104.2 to 145.9) | 66.0 (D 62.0 to 72.0; W 62.0 to 72.0) |
| Bakerloo | 47,700/269 | 177.3 (D 156.3 to 199.3; W 152.3 to 204.5) | 110.0 (D 96.0 to 134.0; W 95.0 to 138.0) |
| Circle | 35,348/279 | 126.7 (D 113.0 to 141.8; W 107.5 to 146.7) | 80.0 (D 70.0 to 92.0; W 68.0 to 92.0) |

### Metropolitan section episodes

These cover the full Metropolitan period, not only the shared dates. They end when a section is no longer named, including when a message stops stating the location; they are not unique incidents. The average divides displayed core minutes by displayed section episodes. The median is the middle of those same recorded section-episode durations. The final column shows how the count changes if a location-free gap is bridged when the same section is named on both sides within a line episode.

| Section | Recorded minutes / episodes | Average minutes (D; W) | Median minutes (D; W) | Episodes if bridged |
| --- | --- | --- | --- | --- |
| City (Aldgate - Baker Street) | 16,698/189 | 88.3 (D 67.7 to 114.7; W 65.5 to 120.5) | 48.0 (D 39.0 to 63.0; W 38.0 to 64.0) | 169 |
| Inner trunk (Baker Street - Wembley Park) | 19,290/191 | 101.0 (D 76.0 to 131.4; W 67.9 to 140.0) | 46.0 (D 36.0 to 60.0; W 36.0 to 60.0) | 171 |
| Outer trunk (Wembley Park - Harrow) | 16,154/165 | 97.9 (D 71.2 to 129.7; W 63.5 to 135.2) | 46.0 (D 36.0 to 59.0; W 36.0 to 60.0) | 147 |
| Uxbridge branch | 20,886/233 | 89.6 (D 77.4 to 104.0; W 76.7 to 104.8) | 60.0 (D 54.0 to 68.0; W 54.0 to 68.0) | 210 |
| North trunk (Harrow - Moor Park) | 13,030/164 | 79.5 (D 65.2 to 96.8; W 64.4 to 99.5) | 54.0 (D 42.0 to 64.0; W 42.0 to 68.0) | 145 |
| Watford branch | 21,526/241 | 89.3 (D 76.9 to 103.8; W 72.3 to 108.3) | 54.0 (D 48.0 to 64.0; W 44.0 to 66.0) | 220 |
| Amersham branch | 20,544/293 | 70.1 (D 61.2 to 81.1; W 60.0 to 82.6) | 52.0 (D 48.0 to 58.0; W 48.0 to 58.0) | 275 |
| Chesham branch | 17,710/232 | 76.3 (D 65.4 to 88.9; W 64.0 to 90.9) | 55.0 (D 48.0 to 62.0; W 48.0 to 61.0) | 214 |

Where an average exceeds its median, longer recorded section episodes pull the average above the middle episode. These durations are not additional passenger travel time.

### How recorded line episodes evolve

These shared-date episodes contain core disruption. Worsening means that the worst reported tier during the episode was worse than its first tier; this can include a planned or strike-only portion of a mixed episode. An uncertain start or end means it was already in progress at the service-day boundary or was cut by a missing-data gap. Ending with Good Service is not a measure of how long a passenger's journey took.

| Line | Episodes | Tier worsened | Ended with Good Service | Uncertain start | Uncertain end |
| --- | --- | --- | --- | --- | --- |
| Metropolitan | 530 | 61/530 (11.5%) | 459/530 (86.6%) | 28/530 (5.3%) | 71/530 (13.4%) |
| Bakerloo | 269 | 47/269 (17.5%) | 211/269 (78.4%) | 11/269 (4.1%) | 56/269 (20.8%) |
| Circle | 279 | 50/279 (17.9%) | 231/279 (82.8%) | 19/279 (6.8%) | 46/279 (16.5%) |

### What TfL said and simultaneous disruption

These are shares of recorded core-disruption minutes assigned to the stated cause groups in the extracted message phrases. If a message names multiple groups, its minutes are split equally among them, so the minute totals can be fractional. 'Train cancellations (no reason given)' means no further reason was found in the extracted phrase, not that there was no underlying cause. These are stated reasons, not independently verified causes.

| Stated group | Metropolitan: minutes / core minutes | Bakerloo: minutes / core minutes | Circle: minutes / core minutes |
| --- | --- | --- | --- |
| train cancellations (no reason given) | 22,829.0 / 65,578.0 (34.8%) | 20,282.0 / 47,700.0 (42.5%) | 14,121.0 / 35,348.0 (39.9%) |
| track and infrastructure | 15,067.3 / 65,578.0 (23.0%) | 7,925.0 / 47,700.0 (16.6%) | 8,356.0 / 35,348.0 (23.6%) |
| signals | 11,784.3 / 65,578.0 (18.0%) | 9,243.0 / 47,700.0 (19.4%) | 2,851.0 / 35,348.0 (8.1%) |
| train faults | 5,211.0 / 65,578.0 (7.9%) | 3,126.0 / 47,700.0 (6.6%) | 4,582.0 / 35,348.0 (13.0%) |
| fire and security alerts | 5,422.3 / 65,578.0 (8.3%) | 2,057.0 / 47,700.0 (4.3%) | 2,430.0 / 35,348.0 (6.9%) |
| customer and trespass incidents | 1,950.0 / 65,578.0 (3.0%) | 1,372.0 / 47,700.0 (2.9%) | 1,926.0 / 35,348.0 (5.4%) |
| operational incident (unspecified) | 132.0 / 65,578.0 (0.2%) | 2,896.0 / 47,700.0 (6.1%) | 0.0 / 35,348.0 (0.0%) |
| engineering overrun | 1,693.0 / 65,578.0 (2.6%) | 524.0 / 47,700.0 (1.1%) | 754.0 / 35,348.0 (2.1%) |
| strike | 1,230.0 / 65,578.0 (1.9%) | 258.0 / 47,700.0 (0.5%) | 164.0 / 35,348.0 (0.5%) |
| no cause stated | 72.0 / 65,578.0 (0.1%) | 0.0 / 47,700.0 (0.0%) | 148.0 / 35,348.0 (0.4%) |
| trees, obstructions, animals and weather | 90.0 / 65,578.0 (0.1%) | 0.0 / 47,700.0 (0.0%) | 0.0 / 35,348.0 (0.0%) |
| other | 65.0 / 65,578.0 (0.1%) | 11.0 / 47,700.0 (0.0%) | 0.0 / 35,348.0 (0.0%) |
| gap filled (cause from either side) | 32.0 / 65,578.0 (0.0%) | 6.0 / 47,700.0 (0.0%) | 16.0 / 35,348.0 (0.0%) |

Circle and Metropolitan share track. Among eligible shared-date minutes when Met named its City section, Circle was also disrupted in 5,772/16,090 (35.9%) (D 23.1% to 49.0%; W 26.1% to 44.1%); when Met named only other sections, the corresponding figure was 5,358/38,280 (14.0%) (D 10.1% to 18.4%; W 9.6% to 19.4%). This is consistent with shared-track overlap, but does not prove the same incident caused both reports, establish what fraction was the same fault or demonstrate a knock-on effect.

## Planned closures and strikes

The raw share counts disruptions in the tracked status categories, including strike-only and planned-closure-only slots. The core share removes those slots from both numerator and denominator; it does not relabel them as Good Service. Other status codes are discussed under data quality below. Both shares use the shared dates.

| Line | Raw disrupted / usable slots | Core disrupted / eligible slots | Strike-only or planned-only / usable slots |
| --- | --- | --- | --- |
| Metropolitan | 37,983/132,755 (28.6%) | 32,789/127,561 (25.7%) | 5,194/132,755 (3.9%) |
| Bakerloo | 28,221/132,770 (21.3%) | 23,850/128,399 (18.6%) | 4,371/132,770 (3.3%) |
| Circle | 21,329/132,773 (16.1%) | 17,674/129,118 (13.7%) | 3,655/132,773 (2.8%) |

## Data gaps and cleaning

Coverage below uses each line's own complete service days, so the Metropolitan series starts earlier than the shared line-comparison window. Observed slots were actually recorded; usable slots also include cautious fills.

| Line | First complete day | Observed / expected slots | Filled slots | Usable / expected slots | Missing slots |
| --- | --- | --- | --- | --- | --- |
| Metropolitan | 2026-01-20 | 139,120/142,200 (97.8%) | 2,545 | 141,665/142,200 (99.6%) | 535 |
| Bakerloo | 2026-02-09 | 130,592/133,800 (97.6%) | 2,778 | 133,370/133,800 (99.7%) | 430 |
| Circle | 2026-02-10 | 129,942/133,200 (97.6%) | 2,831 | 132,773/133,200 (99.7%) | 427 |
| Hammersmith & City | 2026-02-10 | 112,871/133,200 (84.7%) | 2,669 | 115,540/133,200 (86.7%) | 17,660 |

Across the four lines, 10,029 short gaps (10,823 slots) were filled only when both endpoint statuses agreed and were at most ten minutes apart on the slot grid. 414 line-specific gaps remain unfilled, including 240 on Hammersmith & City. A gap on each line counts separately, not necessarily as a distinct service-wide outage.

| Unfilled gap type | Line-specific gaps | Missing slots |
| --- | --- | --- |
| Short; endpoints disagree | 104 | 120 |
| Longer than the fill rule | 205 | 13,507 |
| At a service-day edge | 103 | 4,225 |
| Entire service day | 2 | 1,200 |

### Status categories and an important exception

The table counts two-minute slots over each line's own complete service days, including cautious fills and missing slots. These are stored status categories, before any reason-based severity upgrade or strike/closure exclusion.

| Stored category | Metropolitan | Bakerloo | Circle | Hammersmith & City |
| --- | --- | --- | --- | --- |
| Good Service | 102,634 | 104,722 | 111,408 | 111,519 |
| Minor Delays | 23,673 | 13,913 | 10,631 | 1,286 |
| Severe Delays | 11,298 | 10,975 | 5,681 | 1,957 |
| Part Suspended | 1,562 | 1,865 | 674 | 31 |
| Suspended | 696 | 653 | 4,343 | 711 |
| Part Closure | 1,771 | 1,200 | 0 | 0 |
| Planned Closure | 0 | 0 | 0 | 0 |
| Special or Reduced Service | 25 | 30 | 30 | 30 |
| Service Closed | 6 | 12 | 6 | 6 |
| Other or unknown | 0 | 0 | 0 | 0 |
| Missing | 535 | 430 | 427 | 17,660 |

In the primary measure, Special or Reduced Service, Service Closed and unknown status codes remain eligible in the denominator but are not classified as disruption. They are not necessarily Good Service: this is a limitation of the current status taxonomy. Because these codes are not treated as disrupted, their reason text is not used to upgrade the no-service tier or apply the strike-only exclusion.

Across all four lines, 109 of 115 Special or Reduced Service slots mention a strike or industrial action; 109 use the phrase 'planning to take strike action'. Such messages can describe forthcoming action rather than a current interruption. This corrects the earlier assumption that advance strike notices were absent; no new rule for upcoming strikes has been added. Separately, the number of slots whose text contains 'no service' without mentioning strikes is 1; that text is not assessed for severity under the primary treatment of these codes.

The following shared-date sensitivity shows the effect on the pooled any-disruption share if all eligible nonstandard slots are removed. A second mechanical scenario counts all of them as core disruption, even where that is not justified by their text; it is not a recommended classification or a bound on missing-data uncertainty. Neither scenario changes the approved primary rules.

| Line | Eligible nonstandard slots | Primary core / eligible | Remove nonstandard slots | Count all as core disruption |
| --- | --- | --- | --- | --- |
| Metropolitan | 31 | 32,789/127,561 (25.70%) | 32,789/127,530 (25.71%) | 32,820/127,561 (25.73%) |
| Bakerloo | 42 | 23,850/128,399 (18.57%) | 23,850/128,357 (18.58%) | 23,892/128,399 (18.61%) |
| Circle | 36 | 17,674/129,118 (13.69%) | 17,674/129,082 (13.69%) | 17,710/129,118 (13.72%) |

In the same analysis window, rounding poll timestamps down produced 28,042 duplicate-slot records, versus 5 using the nearest intended two-minute slot. Many polls arrive just before the even minute, so rounding down puts them in the previous slot and creates a false duplicate and gap. This analysis uses nearest-slot filing; the dashboard's existing rounding has not been changed.

There were 20 periods totalling 12.7 hours when none of the three comparison lines had usable data on the shared dates. That alone does not prove a monitor outage. An older UTC weekend rule also explains some Friday-night gaps.

If every unfilled gap immediately after disruption is assumed to remain core-disrupted, the largest change in a comparison-line pooled share is +0.11 points. This is a scenario, not an upper bound: disruption could also begin during other gaps. The separate CSV recount checks aggregation using the saved slots, but shares the main status and cause-classification rules.

### Hammersmith & City: not suitable for ranking

Missingness is related to disruption on the shared-track Circle line: Hammersmith & City was missing in 7,782/21,329 (36.5%) of usable Circle-disrupted slots versus 9,479/111,444 (8.5%) when Circle was not disrupted. These Circle statuses include planned and strike disruption. The day-stratified odds ratio is 4.5 (4.3 to 4.7); an odds ratio is not a multiplier of the percentages.

The historical monitor source used an invalid Azure table name containing '&' for this line's delay table. A delay-write failure could prevent the disruption poll from being saved, which is consistent with the missingness pattern. Current local source uses a valid name; the deployed version was not checked in this analysis.

The recorded disruption share is 3,985/115,540 (3.4%) of usable Hammersmith & City slots. If selected line-only gaps immediately after Good Service are assumed to be disrupted, the scenario becomes 18,700/130,255 (14.4%); other missing time is left out. This is not an upper bound and does not measure the hidden disruption. If *all* remaining missing time were instead treated as good or as disrupted, the mechanical full-window extremes would be 3,985/133,200 (3.0%) to 21,645/133,200 (16.2%), assuming the short fills are correct. These are not confidence limits. All these Hammersmith & City figures include planned and strike disruption and are not directly comparable with the core line shares.

## What to improve and how to use this in a dashboard

1. Preserve raw polls and per-poll reason text. Store all TfL status entries, their validity and any structured affected locations, rather than only the first status or the first reason of a delay. Keep the existing historical schema compatible.
2. File polls against the intended nearest slot, retain the original timestamp and mark every fill. Leave long or disputed gaps unknown, show coverage with every comparison, and retain sensitivity scenarios instead of silently turning gaps into Good Service.
3. Check the deployed Hammersmith & City configuration before drawing conclusions about current collection. Ensure a delay-table write failure cannot prevent recording a poll; alert on missing line-specific checks and failed writes.
4. Review Special/Reduced Service, Service Closed and advance notices explicitly before changing the core taxonomy; do not silently assume that a notice means either Good Service or a current interruption.
5. Show line status, severity tiers, journeys, sections and episodes as different views. Offer pooled time, average and median days, episode rates, peak-window hits and disrupted minutes together with their denominators and D/W ranges. Clearly label line-wide status, location uncertainty, planned/strike exclusions and censored episodes.
6. Treat July, route and weekday patterns as exploratory unless the specified checks support them in later data. Do not label simultaneous disruption as a causal knock-on without additional incident-level evidence.

## Reproducing and inspecting the results

The export used here is `.analysis-data/tfl_status_export_20261217_211129/`. Run `.venv/bin/python -m analysis.run_analysis` to rebuild this report and the ignored `analysis/output/analysis/` directory. The manifest there records the window, seeds, input hashes, actual analysis-source and dependency-manifest hashes, installed package versions and the report hash; Git revision alone does not identify uncommitted code.

The `tables/` directory contains cleaned poll slots with core, exclusion, severity and episode flags, gap decisions, per-section affected slots, line and section episodes, delay-row lineage, coverage metrics and commute-window counts. The commute table is a **per-day, per-peak histogram**, not one row per passenger or start time; its duration bins retain the counts needed for the window means and medians. `findings/` holds the numerical summaries and `cp6_sanity.md` holds the sensitivity checks. Raw and derived data remain gitignored.
