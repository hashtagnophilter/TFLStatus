# Understanding resampling and uncertainty

This guide explains the resampling used in the reliability analysis, using the
rush-hour comparisons as examples. The actual figures below use the shared
weekdays from **10 February to 18 December 2026**. They describe TfL-reported
line status, not individual train punctuality or extra passenger journey time.

## In short: why resample?

The 45 recorded weeks provide substantial coverage. If the question is simply
what happened during those weeks, the observed morning-versus-evening
difference answers it; resampling does not change that result. Resampling
helps with a further question: **how much does the overall difference depend
on the particular mix of recorded weeks?** It does this by repeatedly
recalculating the comparison with some weeks selected more than once and
others not selected. [PJ] it is basically factoring in the distribution of the events because only a few weeks or days could be holding most of the disruptions.

For example, imagine a week of severe track damage affected only evenings.
Suppose the observed evening-minus-morning difference was **+20 percentage
points**, but the resampled 95% range was **−5 to +40 points**. Both numbers
are invented. The observed +20 describes the recorded period, including the
real disruption. The wide range crossing zero would suggest that the size,
and even the direction, of the overall difference is sensitive to the mix
of weeks. It would be less convincing to conclude that evenings are
*generally* worse based on the headline number alone.

A wide range does not, by itself, prove that one exceptional week caused the
uncertainty: the underlying weeks need to be examined to establish that.
Neither substantial coverage nor resampling guarantees that the recorded
period represents another year, which may have different disruptions.

## The simple idea

Imagine each recorded week is a box of Lego. One box might contain lots of
disruption; another might contain very little.

We have 45 calendar-week boxes in this dataset, including a partial week at the
start. To see how much our answer depends on the particular weeks we have, we
make a new pretend collection:

1. Pick 45 boxes at random, **putting each box back before picking again**.
   Some weeks may be picked more than once; others may not be picked at all.
2. Recalculate the answer using all the checks in the selected weeks.
3. Repeat this many times. The rush-hour examples below use 10,000 rebuilds.

This is called **resampling** or a **bootstrap**. We are not inventing new
disruptions, changing the recorded history or deleting inconvenient weeks. We
are asking how the summary changes when the observed weeks are given different
weights.

We can do the same thing with whole *days* instead of whole weeks. The main
report calculates both; the examples below use weeks. Keeping a whole day or
week together matters because checks close together are related: a disruption
lasting an hour creates many similar two-minute checks, not 30 independent
events.

## A Metropolitan example

Including all stated reasons, the recorded Metropolitan figures were:

| Period | Disrupted checks / usable checks | Share disrupted |
| --- | ---: | ---: |
| Morning peak | 6,253 / 20,142 | 31% |
| Evening peak | 5,091 / 20,147 | 25% |

These are the figures in the recorded dataset, including cautious short-gap
fills. Morning peak is 06:30–09:30 and evening peak is 16:00–19:00, London
time. No stated-reason filter is applied: for example, customer and trespass
incidents, strikes and planned closures are included.

To compare the periods, subtract the morning share from the evening share.
The result is approximately **−6 percentage points**: in the recorded data,
the evening share was lower. The displayed percentages and the difference are
rounded independently from the original values.

Now rebuild the comparison 10,000 times, each time selecting weeks as
described above. Each selected week brings **both its morning and evening
checks** with it. For each rebuild, add up the disrupted and usable checks
separately for each period, calculate the two shares, and subtract morning
from evening. This gives 10,000 alternative differences.

For an aggregate across lines, a selected week brings all three comparison
lines with it. This keeps disruption shared across lines together instead of
pretending the lines experienced unrelated weeks.

## What does the 95% range mean?

Imagine lining up the 10,000 recalculated differences from smallest to
largest. Set aside the lowest **2.5%** and the highest **2.5%**: roughly
250 results at each end. The middle **95%** gives the resampled range. The
actual calculation uses percentile boundaries, which can fall between two
results.

We set aside the extremes to give a consistent summary of the middle of the
recalculated results without letting a handful of unusually extreme rebuilds
determine both ends. **95% is a conventional choice**, not a magical threshold.
Using a different percentage would generally produce a different range.

Crucially, we set aside **recalculated results, not original checks or
disruptions**. All eligible recorded checks remain in the original result.

For the Metropolitan example, the observed evening-minus-morning difference
was **−6 points**, with a week-resampled 95% range of **−11 to −0.4 points**.
In plain English: when we changed the mix of recorded weeks, the middle of
the recalculated differences ran from a larger negative difference to a much
smaller one. Both ends say the evening share was lower than the morning share,
but by an amount ranging from about 0.4 to 11 points.

The range describes the sensitivity of this method to the mix of recorded
weeks, under its assumptions. In repeated comparable sampling situations, a
well-calibrated 95% confidence-interval procedure is intended to contain the
underlying value about 95% of the time. It does **not** mean there is a 95%
chance that the fixed observed difference is in the range, that 95% of days
fall in it, or that future results will.

## Reading the sign and the size

All the comparisons in this section use **evening minus morning**:

- **Positive:** the evening share was higher.
- **Negative:** the morning share was higher.
- **Zero:** the two shares were equal.

These are *percentage-point* differences. For example, 25% minus 20% is
**5 percentage points**, not a 5% increase. A range can be negative, positive,
or cross zero.

The following examples are **made up**, not TfL results:

| Observed evening minus morning | Example 95% range | How to read it |
| ---: | ---: | --- |
| +4 points | +3 to +5 points | A relatively narrow range: the rebuilds give a fairly consistent positive difference. |
| +4 points | −6 to +14 points | A wide range: the rebuilds are compatible with either period being higher, as well as a much larger evening difference. |
| +0.5 points | −3 to +4 points | The observed difference is small, and the range crosses zero. The data do not establish which period is higher. |
| +0.5 points | +0.2 to +0.8 points | A comparatively precise positive difference, but still small; whether it matters to readers is a separate question. |
| −4 points | −7 to −1 point | A negative range: the morning share is higher throughout the range. |

“Narrow” and “wide” are relative to the question: even a precise difference
may be too small to matter in practice. A range crossing zero does **not**
prove there is no difference. Conversely, an individual range excluding zero
does not by itself establish a strong finding when many comparisons have
been explored.

## The recalculated rush-hour comparisons

The table below compares **evening minus morning**, in percentage points.
Each cell gives the observed difference followed by its **week-resampled 95%
range**. Positive means the evening was higher; negative means the morning
was higher. Percentages and differences are rounded independently, so the
displayed shares may not subtract to the displayed difference.

| Line | All stated reasons | Excluding strike-only and planned-closure-only time |
| --- | ---: | ---: |
| Metropolitan | −6 (−11 to −0.4) | −6 (−12 to −0.5) |
| Bakerloo | +6 (+0.2 to +13) | +6 (just above 0 to +13) |
| Circle | +4 (−2 to +10) | +4 (−2 to +10) |
| **Three-line aggregate** | **+2 (−2 to +5)** | **+1 (−3 to +5)** |

The second column includes all stated reasons for tracked disruption. The
third removes **strike-only** and **planned-closure-only** time from both the
disrupted time and the time being measured; mixed causes and strike recovery
remain. It is not the same as the preview's option to remove entire
strike-labelled episodes.

How to interpret the rows together:

- **Metropolitan:** The observed evening share was lower than the morning
  share under both definitions. However, the wider checks did not establish
  a clear morning-versus-evening finding. For all reasons, the first half of
  the data gave a much less certain result than the second half.
- **Bakerloo:** The observed evening share was higher under both definitions.
  The lower end of the exclusion-view range is positive but very close to
  zero; rounding it to a whole point would conceal that. The wider checks did
  not establish a clear morning-versus-evening finding.
- **Circle:** Evening was numerically higher, but both ranges cross zero, so
  the rebuilds do not rule out a difference in the other direction.
- **Aggregate:** The observed evening share was slightly higher, but the
  ranges cross zero. The aggregate pools eligible checks across the three
  lines; it does not count a moment affecting two lines as one event.

For these exploratory results, the extra checks considered **16 comparisons**:
morning versus evening and evening versus off-peak, for each of the three
lines and their aggregate, under both inclusion rules. The analysis applied
a multiple-comparison adjustment and checked the first and second halves
separately. The displayed ranges are individual, **unadjusted** ranges; the
wider verdict uses those additional checks. That is why a range can be
positive or negative throughout while the overall verdict remains uncertain.
The two-halves check is internal to the same dataset, not an independent
study.

## A stronger contrast: Bakerloo evening versus off-peak

With **all stated reasons included**, Bakerloo was disrupted during 29% of
eligible evening-peak checks and 20% of eligible off-peak checks. The observed
evening-minus-off-peak difference was **+9 points**, with a week-resampled
95% range of **+5 to +13 points**. The rounded shares and difference are
calculated separately.

This comparison also held up under the wider checks and pointed in the same
direction in both halves. It is a more supportable candidate finding than
the morning-versus-evening comparisons above. It remains an association in
reported line status: it does not prove that rush hour caused the disruption.
Off-peak covers more hours than either peak, but each share uses its own
period's eligible time as its denominator.

## What resampling helps with—and what it cannot fix

**Useful for:** showing when a result depends heavily on a few observed days
or weeks; giving context to apparent differences; and avoiding false
precision from treating related two-minute checks as independent. Resampling
the difference directly also preserves the connection between periods on the
same days or weeks.

**Not a cure for:** missing data, biased collection, inaccurate or changing
TfL descriptions, incorrect classifications, unusual events or seasonal
changes. Weeks are not guaranteed to be interchangeable, particularly when
strikes or other exceptional events are concentrated in a few weeks. These
ranges are not forecasts or bounds on every source of error.

Hammersmith & City is not included in the aggregate: its missingness is
associated with disruption. Resampling the records that remain cannot recover
the disruption that was not recorded.

## Sources and calculation notes

- The refreshed input is
  `analysis/output/storyboard/through_20261218/tables/poll_slots.csv.gz`.
  The window and source hashes are in the adjacent `manifest.json`.
- The exploratory rush-hour calculations used 10,000 resamples, random seed
  `20261220`, whole service days and ISO calendar weeks, and paired
  comparisons. This guide shows the week-based ranges; day-based ranges were
  also checked. Small differences from other runs can arise from random
  resampling and rounding.
- The [refreshed findings report](output/storyboard/through_20261218/reliability-findings.md)
  contains the established analysis and its existing day- and week-based
  ranges. The earlier `analysis/reliability-findings.md` ends on 16 December.
- The [working storyboard](storyboard.md) contains the current story and
  definitions, including the treatment of nonstandard statuses and gaps.
