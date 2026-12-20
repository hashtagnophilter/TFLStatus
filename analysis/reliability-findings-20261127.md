# TfL reliability findings

This report is generated from the full historical export, not the dashboard snapshot. Line comparisons cover 209 shared weekdays, 2026-02-10 to 2026-11-27; Metropolitan-only analyses cover 224 weekdays from 2026-01-20 to 2026-11-27. Collection is 05:00 to 01:00 the following day, London time. Any partial final service day in the export is excluded.

**What this measures:** TfL-reported line status during the collection window. It does not measure individual train punctuality, extra passenger travel time, passenger numbers or weekend service. A line counts as disrupted if TfL reports disruption *anywhere* on it. The longer, branching Metropolitan line has more places where that can happen; do not treat its whole-line score as a passenger-to-passenger ranking.

For statuses tracked as disruption, the core measure removes strike-only and planned-closure-only time from both the disrupted time and the time it is divided by. Strike recovery, late engineering finishes and mixed causes stay in. Some other status codes remain in the denominator without being counted as disruption; their treatment and a sensitivity check are explained below. Missing time is unknown, not Good Service. Each two-minute slot is observed or cautiously filled as described below.

**Reading the ranges:** D and W are 95% ranges obtained by resampling whole service days and whole weeks respectively. They show uncertainty from the observed mix of days or weeks, but cannot repair systematic missing data or guarantee future performance. Differences are in percentage points, not percent increases. The two-halves check is internal to this same dataset, not independent confirmation.

## Main stories

**Something, somewhere on the line:** On the shared weekdays, the Metropolitan line's core-disruption share was 25.8%, versus 14.0% on Circle. Metropolitan minus Circle was +11.9 points (D +8.4 points to +15.5 points; W +7.6 points to +16.3 points). The direction and uncertainty checks held in both halves, but this was not an independent study. These are line-wide labels, not a comparison of passengers' journeys; the Metropolitan line has more branches where a problem can occur.

**When the Bakerloo line was affected:** The whole-line evening-peak share was 25.0%, versus 15.9% off-peak; the difference was +9.1 points (D +5.4 points to +12.9 points; W +5.3 points to +13.1 points). The direction and uncertainty checks held in both halves, but this was not an independent study. The July-onward difference was +5.0 points (D +0.1 points to +10.1 points; W +0.6 points to +9.9 points). A time-of-day association does not establish its cause.

**A journey is different from a line label:** For the modelled Watford-to-Baker Street morning journey, 2,729/12,037 complete one-hour windows across 201 days had at least one reported disruption: 22.7% (D 18.0% to 27.6%; W 18.1% to 27.7%). During the same windows the whole-line label was disrupted in 4,611/12,037: 38.3% (D 32.6% to 44.4%; W 31.9% to 44.7%). The 103,090 reported disrupted minutes across 12,037 overlapping windows give an average of 8.6 (D 6.4 to 10.9; W 6.1 to 11.4) minutes. The middle window had 0.0 (D 0.0 to 0.0; W 0.0 to 0.0) minutes; 9,308/12,037 (77%) windows had no recorded disruption. These are status minutes, not extra passenger travel time. Location-free reports are omitted from this primary route estimate.

**The important data-quality exception:** Hammersmith & City had 107,741/125,400 (85.9%) usable slots, and its missing data are associated with Circle disruption on shared track. It is therefore left out of line comparisons; its recorded disruption share should not be read as a reliable line ranking.

## Line-level disruption

The tiers overlap: a no-service slot is also counted in severe-or-worse and any disruption. The numerator is disrupted two-minute slots in the tier; the denominator is all eligible slots. For tracked disruptive statuses, severities use the worse of the stored line status and the parsed reason text.

### Any disruption

| Line | Disrupted / eligible slots | Pooled share (D; W) |
| --- | --- | --- |
| Metropolitan | 30,941/119,764 (25.8%) | 25.8% (D 22.8% to 29.1%; W 21.4% to 30.6%) |
| Bakerloo | 21,521/120,601 (17.8%) | 17.8% (D 15.1% to 20.9%; W 14.4% to 22.0%) |
| Circle | 16,957/121,319 (14.0%) | 14.0% (D 11.6% to 16.3%; W 10.8% to 17.5%) |

### Severe delays or worse

| Line | Disrupted / eligible slots | Pooled share (D; W) |
| --- | --- | --- |
| Metropolitan | 12,698/119,764 (10.6%) | 10.6% (D 8.4% to 13.0%; W 8.0% to 13.8%) |
| Bakerloo | 10,329/120,601 (8.6%) | 8.6% (D 6.5% to 11.1%; W 6.0% to 11.7%) |
| Circle | 7,159/121,319 (5.9%) | 5.9% (D 4.5% to 7.5%; W 4.4% to 7.6%) |

### No service on part of line

| Line | Disrupted / eligible slots | Pooled share (D; W) |
| --- | --- | --- |
| Metropolitan | 4,690/119,764 (3.9%) | 3.9% (D 2.5% to 5.7%; W 2.1% to 6.5%) |
| Bakerloo | 3,328/120,601 (2.8%) | 2.8% (D 1.9% to 3.8%; W 1.8% to 3.8%) |
| Circle | 3,005/121,319 (2.5%) | 2.5% (D 1.5% to 3.6%; W 1.5% to 3.7%) |

The numerical ordering alone does not establish that every pair differs. In particular, a longer or branching line is easier to label disrupted somewhere. Planned and strike-only disruption is shown separately below rather than treated as reliable service.

### Average day and middle day

Each input is a qualifying day's disrupted eligible minutes divided by its eligible minutes. A day qualifies when at least half the service window is eligible. The average is the sum of those daily percentages divided by the number of qualifying days shown; the median is the middle of those same ordered daily percentages (or the average of the two middle values). The sum column supplies the average's numerator in percentage points. The last column counts days with no recorded disruption in that tier, not days proven entirely good.

**Any disruption**

| Line | Days | Sum of daily % | Average day (D; W) | Median day (D; W) | Zero days / days |
| --- | --- | --- | --- | --- | --- |
| Metropolitan | 199 | 5,114.2 | 25.7% (D 22.5% to 29.1%; W 21.1% to 30.4%) | 20.5% (D 16.5% to 24.3%; W 14.5% to 25.0%) | 16/199 (8%) |
| Bakerloo | 201 | 3,642.9 | 18.1% (D 15.3% to 21.3%; W 14.6% to 22.3%) | 10.2% (D 7.1% to 15.0%; W 7.3% to 15.0%) | 66/201 (33%) |
| Circle | 201 | 2,796.0 | 13.9% (D 11.7% to 16.3%; W 10.7% to 17.4%) | 6.3% (D 5.5% to 10.5%; W 4.8% to 11.0%) | 64/201 (32%) |

**Severe delays or worse**

| Line | Days | Sum of daily % | Average day (D; W) | Median day (D; W) | Zero days / days |
| --- | --- | --- | --- | --- | --- |
| Metropolitan | 199 | 2,088.7 | 10.5% (D 8.4% to 12.9%; W 7.9% to 13.4%) | 5.3% (D 3.2% to 6.4%; W 3.2% to 6.6%) | 66/199 (33%) |
| Bakerloo | 201 | 1,776.4 | 8.8% (D 6.7% to 11.3%; W 6.3% to 12.0%) | 0.0% (D 0.0% to 1.0%; W 0.0% to 1.7%) | 109/201 (54%) |
| Circle | 201 | 1,184.1 | 5.9% (D 4.4% to 7.5%; W 4.3% to 7.6%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.9%) | 117/201 (58%) |

**No service on part of line**

| Line | Days | Sum of daily % | Average day (D; W) | Median day (D; W) | Zero days / days |
| --- | --- | --- | --- | --- | --- |
| Metropolitan | 199 | 762.9 | 3.8% (D 2.5% to 5.6%; W 2.0% to 6.4%) | 0.0% (D 0.0% to 0.9%; W 0.0% to 1.0%) | 107/199 (54%) |
| Bakerloo | 201 | 601.8 | 3.0% (D 1.9% to 4.4%; W 1.9% to 4.3%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 140/201 (70%) |
| Circle | 201 | 501.1 | 2.5% (D 1.5% to 3.7%; W 1.5% to 3.7%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 151/201 (75%) |

The average and median weight each qualifying day equally, unlike the pooled shares above. When the average is higher than the median, some higher-disruption days pull the average above the middle day's value.

The following are numerical orders, not claims that differences between every pair are established:

| Tier | Pooled | Average day | Median day |
| --- | --- | --- | --- |
| any disruption | Metropolitan > Bakerloo > Circle | Metropolitan > Bakerloo > Circle | Metropolitan > Bakerloo > Circle |
| severe delays or worse | Metropolitan > Bakerloo > Circle | Metropolitan > Bakerloo > Circle | Metropolitan > Bakerloo = Circle |
| no service on part of line | Metropolitan > Bakerloo > Circle | Metropolitan > Bakerloo > Circle | Metropolitan = Bakerloo = Circle |

The worst-days concentration below uses the top tenth of qualifying days, rounded up to a whole day. Its numerator is disruption slots on those days; its denominator is disruption slots on all qualifying days.

| Line | Worst days / qualifying days | Disrupted slots on those days / all qualifying days |
| --- | --- | --- |
| Metropolitan | 20/199 | 9,457/30,296 (31.2%) |
| Bakerloo | 21/201 | 8,181/21,424 (38.2%) |
| Circle | 21/201 | 6,515/16,753 (38.9%) |

## Claim check

Day and week verdicts are listed separately. A replicated verdict means the comparison had the same direction with ranges excluding zero in both halves, passed the whole-period check and the day-based multiple-comparison adjustment. It is an internal consistency check, not a second study. Section and journey claims have not been tested by half.

| Question | Severity and level | Both halves? Day / week verdict | Average versus median |
| --- | --- | --- | --- |
| Metropolitan versus Circle | Any; whole line | replicated / replicated | See average-day and median-day orders above |
| Metropolitan versus Bakerloo | Any; whole line | same direction in both halves, weaker in one / same direction in both halves, weaker in one | See line-day orders above |
| Bakerloo evening versus off-peak | Any; whole-line time band | replicated / replicated | Compare average and median in the time-band table |
| Circle evening versus off-peak | Any; whole-line time band | same direction in both halves, weaker in one / same direction in both halves, weaker in one | Compare average and median in the time-band table |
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
| Metropolitan - Circle, any | +11.9 points (D +8.4 points to +15.5 points; W +7.6 points to +16.3 points) | +5.5 points (D +1.2 points to +9.7 points; W +1.5 points to +9.2 points) | +17.4 points (D +12.0 points to +23.0 points; W +10.6 points to +24.5 points) | replicated / replicated |
| Metropolitan - Bakerloo, any | +8.0 points (D +4.1 points to +12.2 points; W +3.0 points to +13.4 points) | +1.3 points (D -3.5 points to +6.2 points; W -4.1 points to +6.6 points) | +13.9 points (D +7.9 points to +19.9 points; W +6.3 points to +21.9 points) | same direction in both halves, weaker in one / same direction in both halves, weaker in one |
| Bakerloo evening - off-peak, any | +9.1 points (D +5.4 points to +12.9 points; W +5.3 points to +13.1 points) | +13.7 points (D +8.2 points to +19.7 points; W +8.2 points to +19.5 points) | +5.0 points (D +0.1 points to +10.1 points; W +0.6 points to +9.9 points) | replicated / replicated |

## Time of day

Morning peak is 06:30-09:30 and evening peak is 16:00-19:00, London time. Off-peak is the remaining collection time and is much longer than either peak. These tables are whole-line status, not journey-specific experience.

For each qualifying line-day and time band, divide disrupted eligible minutes by eligible minutes in that band; at least half the band must be eligible. Each average divides the sum of those daily percentages by the displayed number of periods. Each median is the middle of those ordered percentages. Zero counts are periods with no recorded disruption in the tier; different band lengths mean those zero counts are not directly comparable.

### Any disruption

| Line and band | Pooled disrupted / eligible | Periods | Sum of daily % | Average period (D; W) | Median period (D; W) | Zero periods / periods |
| --- | --- | --- | --- | --- | --- | --- |
| Metropolitan - Morning peak | 5,162/18,068 (28.6%) | 201 | 5,748.2 | 28.6% (D 23.9% to 33.4%; W 23.2% to 33.9%) | 13.3% (D 1.1% to 22.2%; W 0.0% to 22.2%) | 87/201 (43%) |
| Metropolitan - Evening peak | 4,048/18,005 (22.5%) | 200 | 4,486.4 | 22.4% (D 17.9% to 27.4%; W 16.8% to 28.4%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 116/200 (58%) |
| Metropolitan - Off-peak | 21,731/83,691 (26.0%) | 199 | 5,130.8 | 25.8% (D 22.5% to 29.3%; W 21.0% to 31.0%) | 19.8% (D 14.5% to 24.0%; W 13.8% to 26.2%) | 23/199 (12%) |
| Bakerloo - Morning peak | 3,560/18,171 (19.6%) | 202 | 3,958.6 | 19.6% (D 15.3% to 24.2%; W 14.2% to 25.4%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 132/202 (65%) |
| Bakerloo - Evening peak | 4,538/18,131 (25.0%) | 202 | 5,078.4 | 25.1% (D 20.5% to 30.1%; W 19.5% to 30.9%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 2.8%) | 116/202 (57%) |
| Bakerloo - Off-peak | 13,423/84,299 (15.9%) | 200 | 3,170.6 | 15.9% (D 12.9% to 19.1%; W 12.4% to 20.1%) | 7.2% (D 2.9% to 10.6%; W 3.1% to 10.5%) | 76/200 (38%) |
| Circle - Morning peak | 2,586/18,331 (14.1%) | 204 | 2,875.4 | 14.1% (D 10.5% to 18.1%; W 9.1% to 19.6%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 145/204 (71%) |
| Circle - Evening peak | 3,306/18,239 (18.1%) | 203 | 3,691.0 | 18.2% (D 13.8% to 22.6%; W 13.6% to 23.3%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 134/203 (66%) |
| Circle - Off-peak | 11,065/84,749 (13.1%) | 201 | 2,603.6 | 13.0% (D 10.7% to 15.5%; W 9.8% to 16.4%) | 6.4% (D 3.6% to 8.8%; W 1.9% to 9.0%) | 75/201 (37%) |

### Severe delays or worse

| Line and band | Pooled disrupted / eligible | Periods | Sum of daily % | Average period (D; W) | Median period (D; W) | Zero periods / periods |
| --- | --- | --- | --- | --- | --- | --- |
| Metropolitan - Morning peak | 1,946/18,068 (10.8%) | 201 | 2,168.2 | 10.8% (D 7.8% to 14.4%; W 7.6% to 14.1%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 147/201 (73%) |
| Metropolitan - Evening peak | 1,865/18,005 (10.4%) | 200 | 2,055.8 | 10.3% (D 7.1% to 13.9%; W 6.6% to 14.2%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 159/200 (80%) |
| Metropolitan - Off-peak | 8,887/83,691 (10.6%) | 199 | 2,093.4 | 10.5% (D 8.3% to 13.1%; W 7.7% to 13.7%) | 4.0% (D 1.9% to 5.7%; W 1.4% to 6.7%) | 78/199 (39%) |
| Bakerloo - Morning peak | 1,364/18,171 (7.5%) | 202 | 1,517.5 | 7.5% (D 4.6% to 10.7%; W 3.9% to 11.7%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 175/202 (87%) |
| Bakerloo - Evening peak | 1,591/18,131 (8.8%) | 202 | 1,777.9 | 8.8% (D 5.7% to 12.0%; W 5.6% to 12.4%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 164/202 (81%) |
| Bakerloo - Off-peak | 7,374/84,299 (8.7%) | 200 | 1,726.3 | 8.6% (D 6.4% to 11.1%; W 6.1% to 11.9%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 118/200 (59%) |
| Circle - Morning peak | 912/18,331 (5.0%) | 204 | 1,014.9 | 5.0% (D 2.8% to 7.3%; W 2.8% to 7.5%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 178/204 (87%) |
| Circle - Evening peak | 1,450/18,239 (7.9%) | 203 | 1,616.6 | 8.0% (D 5.3% to 10.9%; W 5.1% to 10.9%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 164/203 (81%) |
| Circle - Off-peak | 4,797/84,749 (5.7%) | 201 | 1,133.1 | 5.6% (D 4.2% to 7.2%; W 4.0% to 7.3%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 127/201 (63%) |

### No service on part of line

| Line and band | Pooled disrupted / eligible | Periods | Sum of daily % | Average period (D; W) | Median period (D; W) | Zero periods / periods |
| --- | --- | --- | --- | --- | --- | --- |
| Metropolitan - Morning peak | 764/18,068 (4.2%) | 201 | 850.9 | 4.2% (D 2.4% to 6.4%; W 2.1% to 7.3%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 172/201 (86%) |
| Metropolitan - Evening peak | 687/18,005 (3.8%) | 200 | 724.5 | 3.6% (D 1.7% to 6.0%; W 1.5% to 6.4%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 182/200 (91%) |
| Metropolitan - Off-peak | 3,239/83,691 (3.9%) | 199 | 752.6 | 3.8% (D 2.4% to 5.7%; W 2.1% to 6.4%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 122/199 (61%) |
| Bakerloo - Morning peak | 521/18,171 (2.9%) | 202 | 579.5 | 2.9% (D 1.1% to 4.9%; W 1.1% to 5.1%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 186/202 (92%) |
| Bakerloo - Evening peak | 477/18,131 (2.6%) | 202 | 504.4 | 2.5% (D 1.1% to 4.3%; W 1.1% to 4.2%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 188/202 (93%) |
| Bakerloo - Off-peak | 2,330/84,299 (2.8%) | 200 | 511.9 | 2.6% (D 1.7% to 3.6%; W 1.7% to 3.6%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 146/200 (73%) |
| Circle - Morning peak | 379/18,331 (2.1%) | 204 | 422.2 | 2.1% (D 0.7% to 3.8%; W 0.7% to 3.8%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 194/204 (95%) |
| Circle - Evening peak | 414/18,239 (2.3%) | 203 | 460.7 | 2.3% (D 0.9% to 4.0%; W 0.8% to 4.0%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 187/203 (92%) |
| Circle - Off-peak | 2,212/84,749 (2.6%) | 201 | 526.9 | 2.6% (D 1.6% to 3.8%; W 1.6% to 3.7%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 159/201 (79%) |

The evening-versus-off-peak difference is a comparison of pooled shares, whereas the average and median describe the distribution of individual periods. An average can be higher even when the middle period is zero: a minority of badly affected periods can pull the average up. The no-service band estimates are descriptive, not an additional confirmed time-of-day finding. A time association does not establish that rush hour caused disruption.

For Bakerloo, the evening average in the table is higher than the off-peak average, but its median is lower: some badly affected evenings raise the average while the middle evening remains less affected. Off-peak lasts longer, so its zero-period count is not directly comparable with the evening count.

## Metropolitan: a selected month and named sections

**July 2026 is exploratory:** it was selected after inspecting these data, not chosen in advance as an independent seasonal test. The pooled share was 7,520/13,785 (54.6%) in that month versus 24,438/114,889 (21.3%) in the other Metropolitan months. The difference was +33.3 points (D +22.0 points to +45.3 points; W +18.2 points to +50.7 points). After removing the three most disrupted days in that month, the remaining pooled share was 5,733/11,985 (47.8%).

For each qualifying day, its percentage is core-disrupted minutes divided by eligible minutes. Each average is the displayed sum of daily percentages divided by its displayed day count; each median is the middle of those ordered daily percentages. This uses all Metropolitan history, including days before the shared line-comparison window.

| Period | Days | Sum of daily % | Average day (D; W) | Median day (D; W) | Zero / days |
| --- | --- | --- | --- | --- | --- |
| July 2026 | 23 | 1,254.7 | 54.6% (D 43.9% to 65.7%; W 41.4% to 68.6%) | 47.3% (D 35.7% to 67.9%; W 37.7% to 67.9%) | 0/23 (0%) |
| Other months | 191 | 4,033.0 | 21.1% (D 18.3% to 24.0%; W 17.7% to 24.6%) | 16.5% (D 13.2% to 20.5%; W 12.7% to 21.3%) | 21/191 (11%) |

### Named sections

A section is counted only where the reason for that particular poll names it as affected. Several sections can be named at once, so their times cannot be added to make a line total. The denominator includes eligible Metropolitan time even when the affected location is not stated. The primary section estimate is therefore a measure of **named** disruption, not proof that all unmentioned sections were unaffected.

Of Metropolitan core-disruption slots, 5,761/31,958 (18.0%) had no affected location stated. Partially located clauses and filled checks without a stable reason add uncertainty. Counting every location-free clause as affecting every journey is shown as a scenario below; it is not a guaranteed upper bound.

For each qualifying Metropolitan day, a section's percentage is minutes naming that section as disrupted divided by all eligible Metropolitan minutes. Each average divides the displayed sum of daily percentages by the displayed day count; each median is the middle of those daily percentages. Zero counts mean no disruption was recorded as naming that section on the qualifying day.

| Named section | Pooled named / eligible | Days | Sum of daily % | Average day (D; W) | Median day (D; W) | Zero / days |
| --- | --- | --- | --- | --- | --- | --- |
| City (Aldgate - Baker Street) | 8,007/128,674 (6.2%) | 214 | 1,312.2 | 6.1% (D 4.4% to 8.1%; W 4.2% to 8.7%) | 0.0% (D 0.0% to 1.7%; W 0.0% to 2.3%) | 116/214 (54%) |
| Inner trunk (Baker Street - Wembley Park) | 9,463/128,674 (7.4%) | 214 | 1,553.8 | 7.3% (D 5.0% to 9.9%; W 4.4% to 10.7%) | 0.0% (D 0.0% to 2.0%; W 0.0% to 2.2%) | 113/214 (53%) |
| Outer trunk (Wembley Park - Harrow) | 7,932/128,674 (6.2%) | 214 | 1,298.2 | 6.1% (D 4.2% to 8.3%; W 3.6% to 9.3%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.5%) | 123/214 (57%) |
| Uxbridge branch | 10,156/128,674 (7.9%) | 214 | 1,647.5 | 7.7% (D 6.2% to 9.5%; W 5.9% to 9.7%) | 2.8% (D 1.1% to 4.8%; W 1.1% to 4.8%) | 92/214 (43%) |
| North trunk (Harrow - Moor Park) | 6,186/128,674 (4.8%) | 214 | 1,007.0 | 4.7% (D 3.6% to 6.1%; W 3.3% to 6.3%) | 0.0% (D 0.0% to 0.0%; W 0.0% to 0.0%) | 123/214 (57%) |
| Watford branch | 9,843/128,674 (7.6%) | 214 | 1,617.6 | 7.6% (D 6.1% to 9.2%; W 5.6% to 9.8%) | 2.5% (D 1.3% to 4.1%; W 0.0% to 4.5%) | 92/214 (43%) |
| Amersham branch | 9,502/128,674 (7.4%) | 214 | 1,561.5 | 7.3% (D 5.9% to 8.7%; W 5.6% to 9.2%) | 4.2% (D 2.2% to 5.2%; W 2.0% to 5.5%) | 77/214 (36%) |
| Chesham branch | 8,324/128,674 (6.5%) | 214 | 1,364.7 | 6.4% (D 5.1% to 7.9%; W 4.8% to 8.3%) | 3.0% (D 1.1% to 4.4%; W 0.5% to 4.5%) | 90/214 (42%) |

At the table's rounding, the highest observed average is Uxbridge branch; the highest observed median is Amersham branch. This is a descriptive ordering, not a statistically established winner: the sections were not subjected to an adjusted pairwise test.

**Why per-poll reasons matter:** in 359 of 969 runs with an unchanged stored disrupted status, the text changed. The parsed section footprint changed in 225 runs; this includes changes in direction or severity as well as location. The set of named sections itself changed in 190 runs, including 129 where one named set changed to another. A delay row that preserves only the first reason cannot reconstruct these changes.

The reviewed parser could place at least part of the disruption in 31,130/37,152 (83.8%) of all disrupted Metropolitan slots, including planned and strike time. Reason text indicated a worse tier than the stored status on 6,644 slots; no-service slots rose from 3,962 using the stored status alone to 9,692 using the worse of status and text. This comparison excludes the few slots with no reason and is not restricted to core reliability time.

In the reviewed set, the original parser matched 49 of 50 reasons exactly (nominal 95% Wilson range 89.5% to 99.7%); this is a description of a small, stratified review sample, not a representative confidence interval for all messages or affected time. After the reviewed typo correction it matches 50 of 50. The corrected result is not an independent accuracy test, because the fix used this same review.

In the full Metropolitan history, among episodes whose first *named* locations were branches only, 27/288 (9.4%) later named a trunk section. Among those first naming only trunk sections, 46/124 (37.1%) later named a branch. The first named location may not be the incident's actual start; a later change in the wording does not prove that a physical problem spread or caused another problem.

## One-hour peak commute windows

These are modelled windows, not actual passengers or measured extra journey time. Each window lasts one hour and can start every two minutes from 06:30 to 08:30 in the morning or 16:00 to 18:00 in the evening, so it finishes inside the peak. Morning Metropolitan journeys run towards the named central station; evening journeys run in the opposite direction. Windows with any missing or excluded slot are omitted, but cautious short-gap fills count as usable. Windows overlap heavily; they are not independent trips.

The hit share is the number of complete eligible windows with at least one reported core-disruption slot divided by all complete eligible windows. The average minutes are the displayed sum of disrupted status minutes across those windows divided by the number of windows. The median is the middle of those same ordered window durations, not a separate ratio. The last column shows how many windows recorded zero such minutes. A zero median means at least half the included windows had zero recorded minutes; it does not prove a passenger's train was punctual. Since windows overlap, their summed minutes deliberately count the same clock time in multiple windows.

### Whole-line windows

| Line or journey | Peak | Days | Hit / windows: share (D; W) | Total minutes / windows | Average minutes (D; W) | Median minutes (D; W) | Zero / windows |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Metropolitan | Morning peak | 201 | 4,611/12,037: 38.3% (D 32.6% to 44.4%; W 31.9% to 44.7%); about 1 in 2.6 windows | 198,196/12,037 | 16.5 (D 13.5 to 19.4; W 13.1 to 19.9) | 0.0 (D 0.0 to 0.0; W 0.0 to 0.0) | 7,426/12,037 (62%) |
| Metropolitan | Evening peak | 201 | 3,499/12,029: 29.1% (D 23.8% to 34.6%; W 22.9% to 35.6%); about 1 in 3.4 windows | 156,208/12,029 | 13.0 (D 10.2 to 16.1; W 9.6 to 16.8) | 0.0 (D 0.0 to 0.0; W 0.0 to 0.0) | 8,530/12,029 (71%) |
| Bakerloo | Morning peak | 202 | 3,213/12,234: 26.3% (D 20.9% to 32.0%; W 20.1% to 33.1%); about 1 in 3.8 windows | 150,508/12,234 | 12.3 (D 9.5 to 15.3; W 8.7 to 15.9) | 0.0 (D 0.0 to 0.0; W 0.0 to 0.0) | 9,021/12,234 (74%) |
| Bakerloo | Evening peak | 202 | 3,741/12,087: 31.0% (D 25.1% to 36.8%; W 23.8% to 38.0%); about 1 in 3.2 windows | 179,884/12,087 | 14.9 (D 11.8 to 18.1; W 11.4 to 18.7) | 0.0 (D 0.0 to 0.0; W 0.0 to 0.0) | 8,346/12,087 (69%) |
| Circle | Morning peak | 204 | 2,366/12,347: 19.2% (D 14.7% to 24.2%; W 13.3% to 25.8%); about 1 in 5.2 windows | 102,188/12,347 | 8.3 (D 6.0 to 10.7; W 5.2 to 11.7) | 0.0 (D 0.0 to 0.0; W 0.0 to 0.0) | 9,981/12,347 (81%) |
| Circle | Evening peak | 203 | 2,897/12,214: 23.7% (D 18.5% to 28.9%; W 17.8% to 29.8%); about 1 in 4.2 windows | 132,254/12,214 | 10.8 (D 8.3 to 13.7; W 7.9 to 13.9) | 0.0 (D 0.0 to 0.0; W 0.0 to 0.0) | 9,317/12,214 (76%) |

### Metropolitan journeys, primary location rule

These rows use the same shared dates as the whole-line rows above. A journey is hit when a disruptive reason overlaps its station-to-station route in the relevant direction. Location-free clauses are excluded from this primary journey match. A station named only as the cause is not automatically an affected station. In particular, the Chesham route does not include the separate Chalfont & Latimer-Amersham spur.

| Line or journey | Peak | Days | Hit / windows: share (D; W) | Total minutes / windows | Average minutes (D; W) | Median minutes (D; W) | Zero / windows |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Amersham - Baker Street | Morning peak | 201 | 2,849/12,037: 23.7% (D 19.0% to 28.5%; W 18.5% to 29.4%); about 1 in 4.2 windows | 106,594/12,037 | 8.9 (D 6.5 to 11.0; W 6.4 to 11.9) | 0.0 (D 0.0 to 0.0; W 0.0 to 0.0) | 9,188/12,037 (76%) |
| Amersham - Baker Street | Evening peak | 201 | 2,112/12,029: 17.6% (D 13.2% to 21.9%; W 13.1% to 22.3%); about 1 in 5.7 windows | 81,040/12,029 | 6.7 (D 4.8 to 8.9; W 4.6 to 9.2) | 0.0 (D 0.0 to 0.0; W 0.0 to 0.0) | 9,917/12,029 (82%) |
| Chesham - Baker Street | Morning peak | 201 | 2,933/12,037: 24.4% (D 19.4% to 29.6%; W 19.5% to 29.7%); about 1 in 4.1 windows | 108,548/12,037 | 9.0 (D 6.7 to 11.4; W 6.4 to 11.9) | 0.0 (D 0.0 to 0.0; W 0.0 to 0.0) | 9,104/12,037 (76%) |
| Chesham - Baker Street | Evening peak | 201 | 2,137/12,029: 17.8% (D 13.4% to 22.4%; W 13.0% to 23.4%); about 1 in 5.6 windows | 82,504/12,029 | 6.9 (D 4.8 to 9.0; W 4.7 to 9.4) | 0.0 (D 0.0 to 0.0; W 0.0 to 0.0) | 9,892/12,029 (82%) |
| Harrow-on-the-Hill - Aldgate | Morning peak | 201 | 1,939/12,037: 16.1% (D 11.6% to 21.0%; W 11.2% to 21.2%); about 1 in 6.2 windows | 78,696/12,037 | 6.5 (D 4.4 to 8.7; W 4.2 to 9.4) | 0.0 (D 0.0 to 0.0; W 0.0 to 0.0) | 10,098/12,037 (84%) |
| Harrow-on-the-Hill - Aldgate | Evening peak | 201 | 1,161/12,029: 9.7% (D 6.3% to 13.2%; W 6.2% to 13.2%); about 1 in 10.4 windows | 48,182/12,029 | 4.0 (D 2.3 to 5.9; W 2.3 to 5.9) | 0.0 (D 0.0 to 0.0; W 0.0 to 0.0) | 10,868/12,029 (90%) |
| Uxbridge - Baker Street | Morning peak | 201 | 2,520/12,037: 20.9% (D 16.0% to 26.0%; W 15.8% to 26.3%); about 1 in 4.8 windows | 102,216/12,037 | 8.5 (D 6.1 to 10.9; W 6.0 to 11.2) | 0.0 (D 0.0 to 0.0; W 0.0 to 0.0) | 9,517/12,037 (79%) |
| Uxbridge - Baker Street | Evening peak | 201 | 1,549/12,029: 12.9% (D 9.1% to 17.1%; W 9.1% to 16.7%); about 1 in 7.8 windows | 67,418/12,029 | 5.6 (D 3.7 to 8.0; W 3.9 to 7.6) | 0.0 (D 0.0 to 0.0; W 0.0 to 0.0) | 10,480/12,029 (87%) |
| Watford - Baker Street | Morning peak | 201 | 2,729/12,037: 22.7% (D 18.0% to 27.6%; W 18.1% to 27.7%); about 1 in 4.4 windows | 103,090/12,037 | 8.6 (D 6.4 to 10.9; W 6.1 to 11.4) | 0.0 (D 0.0 to 0.0; W 0.0 to 0.0) | 9,308/12,037 (77%) |
| Watford - Baker Street | Evening peak | 201 | 1,593/12,029: 13.2% (D 9.2% to 17.0%; W 9.0% to 17.9%); about 1 in 7.6 windows | 66,262/12,029 | 5.5 (D 3.7 to 7.6; W 3.4 to 8.2) | 0.0 (D 0.0 to 0.0; W 0.0 to 0.0) | 10,436/12,029 (87%) |

The journey values are proxies for the specified routes, not evidence that a traveller would have been delayed for exactly the minutes shown. Differences between routes have not been established by an adjusted pairwise comparison.

### Location-free sensitivity

This scenario counts location-free disruptive clauses as affecting the entire line, including location-free clauses in a partly located message. The denominator is the same complete-window count as in the primary estimate. It is an illustration of sensitivity to missing locations, not a measurement of where those disruptions actually occurred or a guaranteed upper bound.

| Journey | Peak | Primary hit / windows | Scenario hit / windows | Scenario share (D; W) |
| --- | --- | --- | --- | --- |
| Amersham - Baker Street | Morning peak | 2,849/12,037 (23.7%) | 3,487/12,037 (29.0%) | 29.0% (D 23.8% to 34.8%; W 23.2% to 35.2%) |
| Amersham - Baker Street | Evening peak | 2,112/12,029 (17.6%) | 2,619/12,029 (21.8%) | 21.8% (D 16.8% to 27.2%; W 16.4% to 27.5%) |
| Chesham - Baker Street | Morning peak | 2,933/12,037 (24.4%) | 3,571/12,037 (29.7%) | 29.7% (D 24.2% to 35.3%; W 23.6% to 35.6%) |
| Chesham - Baker Street | Evening peak | 2,137/12,029 (17.8%) | 2,622/12,029 (21.8%) | 21.8% (D 16.9% to 27.0%; W 16.5% to 27.5%) |
| Harrow-on-the-Hill - Aldgate | Morning peak | 1,939/12,037 (16.1%) | 2,624/12,037 (21.8%) | 21.8% (D 16.8% to 27.2%; W 16.5% to 27.1%) |
| Harrow-on-the-Hill - Aldgate | Evening peak | 1,161/12,029 (9.7%) | 1,729/12,029 (14.4%) | 14.4% (D 10.1% to 18.9%; W 10.0% to 18.8%) |
| Uxbridge - Baker Street | Morning peak | 2,520/12,037 (20.9%) | 3,170/12,037 (26.3%) | 26.3% (D 21.0% to 32.0%; W 20.5% to 32.0%) |
| Uxbridge - Baker Street | Evening peak | 1,549/12,029 (12.9%) | 2,084/12,029 (17.3%) | 17.3% (D 12.7% to 22.0%; W 12.5% to 22.6%) |
| Watford - Baker Street | Morning peak | 2,729/12,037 (22.7%) | 3,363/12,037 (27.9%) | 27.9% (D 22.7% to 33.4%; W 22.1% to 33.5%) |
| Watford - Baker Street | Evening peak | 1,593/12,029 (13.2%) | 2,169/12,029 (18.0%) | 18.0% (D 13.4% to 23.0%; W 12.5% to 24.3%) |

## Episodes, duration and stated causes

An episode joins consecutive disrupted checks on one line and is split at a service-day boundary or an unresolved long gap. It is not necessarily a unique real-world incident. Tier-specific episode counts below count episodes that reached that tier at least once; the tiers overlap and must not be added together.

For weekly counts, the average is the displayed episode total divided by the number of complete five-day weeks. The median is the middle of those individual weekly counts, including weeks with zero. Its W range resamples complete weeks; a day-resampled median would not preserve an observed week. The separate per-100-hour rate uses all shared service days, including partial weeks, divided by eligible hours including cautious fills.

| Line | Episode tier | Full-week episodes / weeks | Average / week (D; W) | Median / week (W) | Zero weeks / weeks | Episodes / eligible hours: per 100 h |
| --- | --- | --- | --- | --- | --- | --- |
| Metropolitan | any disruption | 491/41 | 12.0 (D 10.8 to 13.3; W 10.4 to 13.5) | 12.0 (W 10.0 to 14.0) | 0/41 (0%) | 498 / 3,992.1 h: 12.5 |
| Bakerloo | any disruption | 248/41 | 6.0 (D 5.2 to 6.9; W 5.2 to 6.9) | 6.0 (W 5.0 to 7.0) | 0/41 (0%) | 253 / 4,020.0 h: 6.3 |
| Circle | any disruption | 256/41 | 6.2 (D 5.4 to 7.1; W 5.2 to 7.4) | 6.0 (W 4.0 to 7.0) | 1/41 (2%) | 261 / 4,044.0 h: 6.5 |
| Metropolitan | severe delays or worse | 221/41 | 5.4 (D 4.7 to 6.2; W 4.5 to 6.4) | 5.0 (W 4.0 to 6.0) | 1/41 (2%) | 225 / 3,992.1 h: 5.6 |
| Bakerloo | severe delays or worse | 135/41 | 3.3 (D 2.7 to 3.9; W 2.7 to 3.9) | 3.0 (W 3.0 to 4.0) | 3/41 (7%) | 136 / 4,020.0 h: 3.4 |
| Circle | severe delays or worse | 131/41 | 3.2 (D 2.6 to 3.8; W 2.5 to 4.0) | 3.0 (W 1.0 to 4.0) | 4/41 (10%) | 131 / 4,044.0 h: 3.2 |
| Metropolitan | no service on part of line | 122/41 | 3.0 (D 2.4 to 3.5; W 2.3 to 3.7) | 2.0 (W 2.0 to 3.0) | 2/41 (5%) | 125 / 3,992.1 h: 3.1 |
| Bakerloo | no service on part of line | 86/41 | 2.1 (D 1.6 to 2.6; W 1.6 to 2.7) | 2.0 (W 1.0 to 2.0) | 9/41 (22%) | 86 / 4,020.0 h: 2.1 |
| Circle | no service on part of line | 64/41 | 1.6 (D 1.1 to 2.0; W 1.1 to 2.0) | 1.0 (W 1.0 to 2.0) | 10/41 (24%) | 64 / 4,044.0 h: 1.6 |

For episode minutes, the numerator is total recorded core-disruption minutes across the displayed number of episodes; the average divides one by the other. The median is the middle of those same ordered episode durations. An average above the median means that longer episodes pull the average up. These are recorded minutes, not necessarily complete elapsed incidents: some began before collection, crossed the day boundary or ended at a gap.

| Line | Recorded minutes / episodes | Average minutes (D; W) | Median minutes (D; W) |
| --- | --- | --- | --- |
| Metropolitan | 61,882/498 | 124.3 (D 108.3 to 142.2; W 103.9 to 150.1) | 67.0 (D 62.0 to 72.0; W 60.0 to 74.0) |
| Bakerloo | 43,042/253 | 170.1 (D 149.8 to 192.4; W 145.1 to 198.3) | 108.0 (D 92.0 to 122.0; W 92.0 to 122.0) |
| Circle | 33,914/261 | 129.9 (D 114.6 to 146.6; W 110.5 to 150.7) | 80.0 (D 70.0 to 92.0; W 68.0 to 93.0) |

### Metropolitan section episodes

These cover the full Metropolitan period, not only the shared dates. They end when a section is no longer named, including when a message stops stating the location; they are not unique incidents. The average divides displayed core minutes by displayed section episodes. The median is the middle of those same recorded section-episode durations. The final column shows how the count changes if a location-free gap is bridged when the same section is named on both sides within a line episode.

| Section | Recorded minutes / episodes | Average minutes (D; W) | Median minutes (D; W) | Episodes if bridged |
| --- | --- | --- | --- | --- |
| City (Aldgate - Baker Street) | 16,014/182 | 88.0 (D 66.6 to 115.3; W 64.1 to 120.9) | 46.0 (D 38.0 to 62.0; W 36.0 to 62.0) | 162 |
| Inner trunk (Baker Street - Wembley Park) | 18,926/187 | 101.2 (D 74.7 to 132.9; W 67.7 to 142.1) | 46.0 (D 36.0 to 59.0; W 36.0 to 59.0) | 167 |
| Outer trunk (Wembley Park - Harrow) | 15,864/161 | 98.5 (D 70.9 to 133.6; W 65.2 to 138.8) | 44.0 (D 36.0 to 57.0; W 36.0 to 60.0) | 143 |
| Uxbridge branch | 20,312/223 | 91.1 (D 77.0 to 106.0; W 77.4 to 106.8) | 60.0 (D 54.0 to 68.0; W 54.0 to 68.0) | 200 |
| North trunk (Harrow - Moor Park) | 12,372/157 | 78.8 (D 64.9 to 95.7; W 63.2 to 98.1) | 54.0 (D 40.0 to 62.0; W 40.0 to 64.0) | 138 |
| Watford branch | 19,686/227 | 86.7 (D 74.7 to 100.8; W 70.7 to 106.7) | 54.0 (D 46.0 to 64.0; W 43.0 to 66.0) | 206 |
| Amersham branch | 19,004/275 | 69.1 (D 59.9 to 80.2; W 58.6 to 82.3) | 52.0 (D 46.0 to 56.0; W 48.0 to 56.0) | 257 |
| Chesham branch | 16,648/224 | 74.3 (D 63.4 to 87.1; W 62.2 to 89.2) | 54.0 (D 48.0 to 60.0; W 48.0 to 60.0) | 206 |

Where an average exceeds its median, longer recorded section episodes pull the average above the middle episode. These durations are not additional passenger travel time.

### How recorded line episodes evolve

These shared-date episodes contain core disruption. Worsening means that the worst reported tier during the episode was worse than its first tier; this can include a planned or strike-only portion of a mixed episode. An uncertain start or end means it was already in progress at the service-day boundary or was cut by a missing-data gap. Ending with Good Service is not a measure of how long a passenger's journey took.

| Line | Episodes | Tier worsened | Ended with Good Service | Uncertain start | Uncertain end |
| --- | --- | --- | --- | --- | --- |
| Metropolitan | 498 | 56/498 (11.2%) | 430/498 (86.3%) | 27/498 (5.4%) | 68/498 (13.7%) |
| Bakerloo | 253 | 39/253 (15.4%) | 202/253 (79.8%) | 11/253 (4.3%) | 49/253 (19.4%) |
| Circle | 261 | 48/261 (18.4%) | 215/261 (82.4%) | 18/261 (6.9%) | 44/261 (16.9%) |

### What TfL said and simultaneous disruption

These are shares of recorded core-disruption minutes assigned to the stated cause groups in the extracted message phrases. If a message names multiple groups, its minutes are split equally among them, so the minute totals can be fractional. 'Train cancellations (no reason given)' means no further reason was found in the extracted phrase, not that there was no underlying cause. These are stated reasons, not independently verified causes.

| Stated group | Metropolitan: minutes / core minutes | Bakerloo: minutes / core minutes | Circle: minutes / core minutes |
| --- | --- | --- | --- |
| train cancellations (no reason given) | 20,898.0 / 61,882.0 (33.8%) | 17,287.0 / 43,042.0 (40.2%) | 13,767.0 / 33,914.0 (40.6%) |
| track and infrastructure | 14,391.3 / 61,882.0 (23.3%) | 7,427.0 / 43,042.0 (17.3%) | 8,062.0 / 33,914.0 (23.8%) |
| signals | 11,115.3 / 61,882.0 (18.0%) | 9,063.0 / 43,042.0 (21.1%) | 2,737.0 / 33,914.0 (8.1%) |
| train faults | 4,877.0 / 61,882.0 (7.9%) | 2,282.0 / 43,042.0 (5.3%) | 4,272.0 / 33,914.0 (12.6%) |
| fire and security alerts | 5,390.3 / 61,882.0 (8.7%) | 2,027.0 / 43,042.0 (4.7%) | 2,398.0 / 33,914.0 (7.1%) |
| customer and trespass incidents | 1,896.0 / 61,882.0 (3.1%) | 1,266.0 / 43,042.0 (2.9%) | 1,754.0 / 33,914.0 (5.2%) |
| operational incident (unspecified) | 132.0 / 61,882.0 (0.2%) | 2,896.0 / 43,042.0 (6.7%) | 0.0 / 33,914.0 (0.0%) |
| engineering overrun | 1,693.0 / 61,882.0 (2.7%) | 524.0 / 43,042.0 (1.2%) | 682.0 / 33,914.0 (2.0%) |
| strike | 1,230.0 / 61,882.0 (2.0%) | 258.0 / 43,042.0 (0.6%) | 164.0 / 33,914.0 (0.5%) |
| no cause stated | 72.0 / 61,882.0 (0.1%) | 0.0 / 43,042.0 (0.0%) | 62.0 / 33,914.0 (0.2%) |
| trees, obstructions, animals and weather | 90.0 / 61,882.0 (0.1%) | 0.0 / 43,042.0 (0.0%) | 0.0 / 33,914.0 (0.0%) |
| other | 65.0 / 61,882.0 (0.1%) | 6.0 / 43,042.0 (0.0%) | 0.0 / 33,914.0 (0.0%) |
| gap filled (cause from either side) | 32.0 / 61,882.0 (0.1%) | 6.0 / 43,042.0 (0.0%) | 16.0 / 33,914.0 (0.0%) |

Circle and Metropolitan share track. Among eligible shared-date minutes when Met named its City section, Circle was also disrupted in 5,454/15,406 (35.4%) (D 22.5% to 49.1%; W 25.5% to 44.1%); when Met named only other sections, the corresponding figure was 5,038/35,464 (14.2%) (D 10.2% to 18.8%; W 9.2% to 19.6%). This is consistent with shared-track overlap, but does not prove the same incident caused both reports, establish what fraction was the same fault or demonstrate a knock-on effect.

## Planned closures and strikes

The raw share counts disruptions in the tracked status categories, including strike-only and planned-closure-only slots. The core share removes those slots from both numerator and denominator; it does not relabel them as Good Service. Other status codes are discussed under data quality below. Both shares use the shared dates.

| Line | Raw disrupted / usable slots | Core disrupted / eligible slots | Strike-only or planned-only / usable slots |
| --- | --- | --- | --- |
| Metropolitan | 36,135/124,958 (28.9%) | 30,941/119,764 (25.8%) | 5,194/124,958 (4.2%) |
| Bakerloo | 25,892/124,972 (20.7%) | 21,521/120,601 (17.8%) | 4,371/124,972 (3.5%) |
| Circle | 20,612/124,974 (16.5%) | 16,957/121,319 (14.0%) | 3,655/124,974 (2.9%) |

## Data gaps and cleaning

Coverage below uses each line's own complete service days, so the Metropolitan series starts earlier than the shared line-comparison window. Observed slots were actually recorded; usable slots also include cautious fills.

| Line | First complete day | Observed / expected slots | Filled slots | Usable / expected slots | Missing slots |
| --- | --- | --- | --- | --- | --- |
| Metropolitan | 2026-01-20 | 131,388/134,400 (97.8%) | 2,480 | 133,868/134,400 (99.6%) | 532 |
| Bakerloo | 2026-02-09 | 122,860/126,000 (97.5%) | 2,712 | 125,572/126,000 (99.7%) | 428 |
| Circle | 2026-02-10 | 122,210/125,400 (97.5%) | 2,764 | 124,974/125,400 (99.7%) | 426 |
| Hammersmith & City | 2026-02-10 | 105,139/125,400 (83.8%) | 2,602 | 107,741/125,400 (85.9%) | 17,659 |

Across the four lines, 9,772 short gaps (10,558 slots) were filled only when both endpoint statuses agreed and were at most ten minutes apart on the slot grid. 407 line-specific gaps remain unfilled, including 239 on Hammersmith & City. A gap on each line counts separately, not necessarily as a distinct service-wide outage.

| Unfilled gap type | Line-specific gaps | Missing slots |
| --- | --- | --- |
| Short; endpoints disagree | 101 | 117 |
| Longer than the fill rule | 205 | 13,507 |
| At a service-day edge | 99 | 4,221 |
| Entire service day | 2 | 1,200 |

### Status categories and an important exception

The table counts two-minute slots over each line's own complete service days, including cautious fills and missing slots. These are stored status categories, before any reason-based severity upgrade or strike/closure exclusion.

| Stored category | Metropolitan | Bakerloo | Circle | Hammersmith & City |
| --- | --- | --- | --- | --- |
| Good Service | 96,685 | 99,253 | 104,326 | 104,374 |
| Minor Delays | 22,383 | 12,728 | 10,163 | 807 |
| Severe Delays | 10,806 | 9,921 | 5,505 | 1,794 |
| Part Suspended | 1,496 | 1,775 | 660 | 23 |
| Suspended | 696 | 653 | 4,284 | 707 |
| Part Closure | 1,771 | 1,200 | 0 | 0 |
| Planned Closure | 0 | 0 | 0 | 0 |
| Special or Reduced Service | 25 | 30 | 30 | 30 |
| Service Closed | 6 | 12 | 6 | 6 |
| Other or unknown | 0 | 0 | 0 | 0 |
| Missing | 532 | 428 | 426 | 17,659 |

In the primary measure, Special or Reduced Service, Service Closed and unknown status codes remain eligible in the denominator but are not classified as disruption. They are not necessarily Good Service: this is a limitation of the current status taxonomy. Because these codes are not treated as disrupted, their reason text is not used to upgrade the no-service tier or apply the strike-only exclusion.

Across all four lines, 109 of 115 Special or Reduced Service slots mention a strike or industrial action; 109 use the phrase 'planning to take strike action'. Such messages can describe forthcoming action rather than a current interruption. This corrects the earlier assumption that advance strike notices were absent; no new rule for upcoming strikes has been added. Separately, the number of slots whose text contains 'no service' without mentioning strikes is 1; that text is not assessed for severity under the primary treatment of these codes.

The following shared-date sensitivity shows the effect on the pooled any-disruption share if all eligible nonstandard slots are removed. A second mechanical scenario counts all of them as core disruption, even where that is not justified by their text; it is not a recommended classification or a bound on missing-data uncertainty. Neither scenario changes the approved primary rules.

| Line | Eligible nonstandard slots | Primary core / eligible | Remove nonstandard slots | Count all as core disruption |
| --- | --- | --- | --- | --- |
| Metropolitan | 31 | 30,941/119,764 (25.83%) | 30,941/119,733 (25.84%) | 30,972/119,764 (25.86%) |
| Bakerloo | 42 | 21,521/120,601 (17.84%) | 21,521/120,559 (17.85%) | 21,563/120,601 (17.88%) |
| Circle | 36 | 16,957/121,319 (13.98%) | 16,957/121,283 (13.98%) | 16,993/121,319 (14.01%) |

In the same analysis window, rounding poll timestamps down produced 26,070 duplicate-slot records, versus 1 using the nearest intended two-minute slot. Many polls arrive just before the even minute, so rounding down puts them in the previous slot and creates a false duplicate and gap. This analysis uses nearest-slot filing; the dashboard's existing rounding has not been changed.

There were 19 periods totalling 12.7 hours when none of the three comparison lines had usable data on the shared dates. That alone does not prove a monitor outage. An older UTC weekend rule also explains some Friday-night gaps.

If every unfilled gap immediately after disruption is assumed to remain core-disrupted, the largest change in a comparison-line pooled share is +0.11 points. This is a scenario, not an upper bound: disruption could also begin during other gaps. The separate CSV recount checks aggregation using the saved slots, but shares the main status and cause-classification rules.

### Hammersmith & City: not suitable for ranking

Missingness is related to disruption on the shared-track Circle line: Hammersmith & City was missing in 7,782/20,612 (37.8%) of usable Circle-disrupted slots versus 9,479/104,362 (9.1%) when Circle was not disrupted. These Circle statuses include planned and strike disruption. The day-stratified odds ratio is 4.5 (4.3 to 4.7); an odds ratio is not a multiplier of the percentages.

The historical monitor source used an invalid Azure table name containing '&' for this line's delay table. A delay-write failure could prevent the disruption poll from being saved, which is consistent with the missingness pattern. Current local source uses a valid name; the deployed version was not checked in this analysis.

The recorded disruption share is 3,331/107,741 (3.1%) of usable Hammersmith & City slots. If selected line-only gaps immediately after Good Service are assumed to be disrupted, the scenario becomes 18,046/122,456 (14.7%); other missing time is left out. This is not an upper bound and does not measure the hidden disruption. If *all* remaining missing time were instead treated as good or as disrupted, the mechanical full-window extremes would be 3,331/125,400 (2.7%) to 20,990/125,400 (16.7%), assuming the short fills are correct. These are not confidence limits. All these Hammersmith & City figures include planned and strike disruption and are not directly comparable with the core line shares.

## What to improve and how to use this in a dashboard

1. Preserve raw polls and per-poll reason text. Store all TfL status entries, their validity and any structured affected locations, rather than only the first status or the first reason of a delay. Keep the existing historical schema compatible.
2. File polls against the intended nearest slot, retain the original timestamp and mark every fill. Leave long or disputed gaps unknown, show coverage with every comparison, and retain sensitivity scenarios instead of silently turning gaps into Good Service.
3. Check the deployed Hammersmith & City configuration before drawing conclusions about current collection. Ensure a delay-table write failure cannot prevent recording a poll; alert on missing line-specific checks and failed writes.
4. Review Special/Reduced Service, Service Closed and advance notices explicitly before changing the core taxonomy; do not silently assume that a notice means either Good Service or a current interruption.
5. Show line status, severity tiers, journeys, sections and episodes as different views. Offer pooled time, average and median days, episode rates, peak-window hits and disrupted minutes together with their denominators and D/W ranges. Clearly label line-wide status, location uncertainty, planned/strike exclusions and censored episodes.
6. Treat July, route and weekday patterns as exploratory unless the specified checks support them in later data. Do not label simultaneous disruption as a causal knock-on without additional incident-level evidence.

## Reproducing and inspecting the results

The export used here is `.analysis-data/tfl_status_export_20261130_193544/`. Run `.venv/bin/python -m analysis.run_analysis` to rebuild this report and the ignored `analysis/output/analysis/` directory. The manifest there records the window, seeds, input hashes, actual analysis-source and dependency-manifest hashes, installed package versions and the report hash; Git revision alone does not identify uncommitted code.

The `tables/` directory contains cleaned poll slots with core, exclusion, severity and episode flags, gap decisions, per-section affected slots, line and section episodes, delay-row lineage, coverage metrics and commute-window counts. The commute table is a **per-day, per-peak histogram**, not one row per passenger or start time; its duration bins retain the counts needed for the window means and medians. `findings/` holds the numerical summaries and `cp6_sanity.md` holds the sensitivity checks. Raw and derived data remain gitignored.
