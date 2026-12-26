# A short-term completeness curve for ComCat_25, fitted before 1998

Inputs to the recorded-event score (ADR-0078). Evidence:
[`evidence/completeness_curve_comcat25.json`](evidence/completeness_curve_comcat25.json) and
[`evidence/completeness_curve_synthetic.json`](evidence/completeness_curve_synthetic.json).

**In short.** On targets of 1981–1990 the fitted curve is `Mc(t) = M − 3.6 − 1.25 log10(t days)`,
with a detection width of 0.65 magnitude units. On 1990–1998, which the fit did not use, it passes
the acceptance rules, one of them narrowly, and describes the recorded magnitudes better than the
declared southern Californian curve (4.5, 0.75) by 267 log-likelihood units, 95 % interval
[44, 577]. **This is a confirmation, not a blind test**: the rules were settled after statistics of
the same kind had been computed on rows that include 1990–1998. The curve is not
sharp: the interval on its height one hour after a trigger spans 1.8 units. And it is expensive: a
hard cut at this curve discards 4,697 of the 19,689 rows recorded in 1990–1998 (24 %), although
most events of those sizes were being recorded.

This is a declared Mc(t) curve with coefficients fitted here. It is not the rate-dependent
detection model of Mizrahi, Nandan & Wiemer (2021).

## What was read

ComCat_25 at the benchmark's pinned commit, rows from 1971 to the end of 1997. Nothing at or after
1998-01-01 was read, for any purpose; `rupture.pipelines.recorded_event_data` refuses it in code.
Magnitudes are assumed equal to moment magnitude and binned half up to 0.1, because the file
publishes no magnitude type.

| Fold | Targets | Used for |
|---|---|---|
| fit | 1981–1990, 21,012 rows | the curve, the quiet-time magnitude law, every alternative |
| score | 1990–1998, 19,689 rows | acceptance and every comparison below |

**What was known beforehand.** The curve was fitted on 1981–1990 alone. The rules were not set
blind. Before they were fixed, a review of the specification had fitted a curve on all of 1981–1998
(3.5, 1.25, width 0.70) and reported on those rows a first-bin ratio of 1.04, an anchored count of
0.95 and a recorded share of 0.56, and a first-bin ratio of 1.02 on 1990–1998 for a second curve
(4.0, 1.125, 0.5). Three choices followed: the width grid runs to 2.0 instead of 0.50, the count
below the curve is anchored on the rows above it, and the design's limit of 0.5 on the recorded
share is reported and not applied. Commit 564741e holds the code and the rules and states the
estimate; that it came before the reading of the score fold rests on the author's account. One
comparison, marked below, was added after reading. A blind test would need the validation period and
a registration committed first; neither was used.

## Method

The likelihood of recorded magnitudes given their times, after Ogata & Katsura (1993). An event in
bin `k` is recorded with probability `Φ((m_k − c(t) + 2σ)/σ)`, where `c(t)` is the highest curve
of any earlier recorded row. So the curve is where 97.7 % of events are recorded, and half are
recorded 2σ lower. The magnitude law comes from quiet time: rows with no M ≥ 4 in the 3 days
before and no M ≥ 5.5 in the 30 days before. Intervals re-maximise on resampled 30-day blocks and
take the widest over block lengths 1 to 8.

## The estimate

| | Fit fold | 95 % interval | Refit on 1981–1998 |
|---|---|---|---|
| offset | 3.6 | 2.0 to 4.8 | 3.5 |
| decay | 1.25 | 0.72 to 1.55 | 1.25 |
| width σ | 0.65 | 0.45 to 0.85 | 0.70 |
| height above the trigger, 1 minute | +0.35 | −0.16 to +0.66 | +0.45 |
| height, 1 hour | −1.87 | −2.73 to −0.93 | −1.77 |
| height, 1 day | −3.6 | −4.8 to −2.0 | −3.5 |

The maximum is inside the grid and lies on a ridge: on a finer grid (3.5, 1.20, 0.65), (3.6, 1.25,
0.65) and (3.6, 1.30, 0.65) are within 0.02 log-likelihood units of each other[^r]. Starting the
quiet-time law from a different set of rows, those the declared curve calls quiet, and iterating
leads to the same point. Restricting triggers to within 50, 100, 200 or 400 km leaves the width at
0.65 and changes the log-likelihood by at most 4.3, so distance to the trigger does not explain why
detection falls off so gradually.

**Sensitivity set**, for any comparison that uses the curve: offsets 4.50 and 2.70 (the estimate
∓ 0.90, half the interval at one hour), and the same detection law read at `z` = 1 (offset 4.25)
and `z` = 3 (2.95). A conclusion whose sign differs across them depends on the completeness law.

## Acceptance, on the score fold

| Rule | Limit | Fitted curve | Declared curve |
|---|---|---|---|
| events in the first bin at the curve, over expected | 0.90 to 1.10, within 3 s.e. | 1.08 ± 0.09 | 0.71 ± 0.08 |
| rows below the curve, over expected from those above | 0.80 to 1.25 | 0.92 ± 0.11 | 0.61 ± 0.14 |
| change of b-value above the curve | at most 0.1 | −0.01 ± 0.04 | −0.23 ± 0.06 |
| maximum inside the grid | yes | yes | not fitted |
| **accepted** | all | **yes** | **no** |

- **The first rule is passed narrowly**: 1.08 is 0.24 standard errors from the limit of 1.10. The curve
  refitted on 1981–1998 reads 1.12 on the same rows[^r] and would fail that rule, although it was
  fitted on them. Its acceptance was never claimed, and `read_curve` does not return it.
- **On its own fit fold the same curve fails one rule**: 0.73 ± 0.08 of the rows expected below it.
  The detection law is a simplification, and which way it errs differs between decades.
- The declared curve is too low here. Events are still missing just above it.
- By sequence, the fitted curve does better than the declared one in 8 of the 11 independent
  M ≥ 6 sequences. Landers and Northridge supply 153 of the 267 units.

**The design's own criterion is not met.** It asks that at most half the events below the curve
were recorded. The maximum-likelihood share is 0.92 [0.67, 1.04] below the fitted curve and 0.45
[0.18, 0.59] below the declared one. A curve set 1.3 units above the 50 % point cannot meet it.
The rule was replaced by the anchored count above, after the review's figures were known. The
design's criterion stays failed.

## Missed events, or a lower b-value?

Too few small events can mean that they were missed or that they were rarer. Each reading was
fitted to the fit fold and judged on the score fold.

| Fitted curve minus | Held-out log-likelihood | 95 % interval |
|---|---|---|
| declared curve | +266.5 | +43.5 to +577.0 |
| b lower by a constant inside sequences | +103.9 | +33.7 to +191.8 |
| b lower in proportion to the curve's height | +7.5 | −31.5 to +44.0 |
| both a curve and a lower b | +11.1 | −21.3 to +63.2 |

The declared curve was given a width of 0.25. Between 0.25 and 0.40 the lead over it is 204 to 267
units, and every interval excludes zero[^r]:

| Width of the declared curve | Lead of the fitted curve | 95 % interval |
|---|---|---|
| 0.25 | 266.5 | 43.6 to 570.1 |
| 0.30 | 209.7 | 38.3 to 435.2 |
| 0.35 | 204.2 | 41.9 to 420.8 |
| 0.40 | 214.8 | 46.5 to 437.3 |

**This comparison alone does not separate the curve from a b-value that falls in proportion to its
height.** On the fit fold the two together even did best, by 35 units; that did not carry over.

Two further facts favour missed events. Above the fitted curve nothing should be missing, and
there the changed-b readings do *worse* than the quiet-time law: −13.0 [−26.6, −3.7] for the
proportional one and −25.5 [−55.6, −6.5] for the constant one. *This test was added after the score
fold was read.* And the proportional reading needs a negative b-value, more large events than
small, in the first five minutes after an M 7.3.

## A second failure: the magnitude law is not stationary

The score uses one magnitude law for all times. The quiet-time law of 1981–1990 was compared with
quiet time in 1990–1998. Up to 0.7 units above 2.5 the tail shares agree. At 0.8 to 1.1 units the
later period holds 14 to 18 % **more** than predicted, beyond the declared limit of three standard
errors at all four levels. Part of that is the law's own misfit: against the raw shares of 1981–1990
the later period holds 21 to 24 % more at 0.9 to 1.1 units[^r]. In raised steps no level fails, with
standard errors up to 0.15. Whether earthquakes or magnitude practice changed is not known.

For the reporting rule of ADR-0078, the thinning error `e_q` is therefore 0.18 at its largest
point value and 0.28 at its upper bound in quiet time, and up to 0.47 at the upper bound in raised
steps. It is not zero, as a check on the fitted rows themselves would have said.

## SYNTHETIC checks of the estimator

Forty SYNTHETIC catalogues, each fitted by the recipe above on a coarser grid.

- **Twenty in which small events were lost** by a known law (3.5, 1.25, width 0.6; 5 to 17 % of
  events missing). The curve's height is recovered with a mean absolute error of 0.13 units at one
  minute, 0.05 at one hour and 0.11 at one day, and the 95 % intervals cover the truth in 20, 20 and
  19 of the 20. The declared limits were 0.2 units and 15 of 20: passed. The curve beats the
  best changed-b reading in all twenty, by 11 to 83 units.
- **Twenty in which nothing was lost** and b fell from 1.0 to 0.78 inside sequences. The best
  changed-b reading wins all twenty, by 1 to 37 units. **But the acceptance rules pass a false curve
  in 14 of them.** The three rules that look at the rows pass in all twenty: they have no power
  against this alternative. Only the interior-maximum rule refuses any, six. The rules show that a
  curve is consistent with the rows, not that events are missing. Only the comparison of readings
  bears on that.

On the real fit fold the curve leads the best changed-b reading by 25.8 units on the same measure.
That is inside the range of the first world and outside that of the second. The second world is a
constant change of b, however. The proportional one, which is the harder rival, was not simulated:
a catalogue drawn from its fitted value fills with M ≥ 6 events.

## What this does not show

- Eleven sequences judge the curve, and two of them carry most of the evidence.
- The curve depends on time only. Network geometry, which made coverage differ across the state,
  is not represented.
- Nothing is known about 1998 onwards. Carrying a curve fitted on 1981–1998 into later data is an
  assumption the validation period would have to test.
- No model was scored.

## Reaching the scoring engine

`read_curve` returns the accepted curve with its sensitivity band, and
`rupture.pipelines.recorded_event_inputs.scoring_inputs` turns it, a magnitude law and a set of rows
into what the engine takes. The connection is tested on SYNTHETIC rows. It has not been used on real
ones.

## Reproduce

`python -m rupture.pipelines.completeness_curve_run STAGE --work DIR --benchmark CLONE`, stages
`surface` (parts 0 to 3 of 4, folds `fit` and `train`), `estimate`, `alternatives` (`step`,
`proportional`, `joint`, `distance`, `quiet`), `check`, `above`, `assemble`. The synthetic checks are
`python -m rupture.pipelines.completeness_curve_synthetic`.

[^r]: Computed during the review of this work, on the same rows, by separate code that is not
    committed. Not part of the evidence file and not reproduced by the commands above. Its bootstrap
    draws differ, hence an upper bound of 570 where the evidence file has 577.
