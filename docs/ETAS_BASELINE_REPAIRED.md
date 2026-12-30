# The repaired ETAS baseline, `era-aligned-v1`

A second, named way to configure the Nepal and Türkiye ETAS fits. It repairs three faults in the
published configuration ([ADR-0084](adr/0084-era-aligned-baseline-recipe.md), proposed). The published fits, their
numbers and the defaults are unchanged. Rule and pass marks were committed in `8817415`, before the
first refit in `c02c176`; the marks are an
[unregistered draft](../experiments/_drafts/repaired-baseline-exploratory.md).

> **Not for adoption as designed.** The recipe needs a second version before anyone adopts it, and none
> is designed here. It removed the early years from the map of where earthquakes happen, its era test
> missed an incomplete era (Türkiye 2015), and on synthetic catalogues where completeness improves five
> years before the cutoff it makes b worse than the published recipe does. It scores worse in Nepal on 2015-2021.

**In short**

- At the 2022 cutoff the repairs lower Türkiye's direct offspring within ten years from 0.99 to 0.76
  per event, or from 0.81 to 0.75 with a maximum magnitude of 8.0. Nepal stays at 0.68, and its b goes
  from 1.02 to 1.29.
- The branching ratio (Türkiye 1.044 to 0.827) counts offspring for ever. That part rests on a taper
  time far shorter than the events prefer, and they set no upper limit to it. At the maximum of the
  likelihood all eight fits, Nepal's included, exceed 1. **That any of them is subcritical is not
  established.**
- On SYNTHETIC catalogues with the same defects and known parameters, the repaired recipe recovers b,
  the branching ratio and the background rate. The published recipe does not. Those catalogues have a
  short taper, so they do not test the point above. **With a late step, five years before the cutoff,
  the repair makes b worse**: low by 0.18, against 0.10 for the published recipe.
- On 2015-2021 the repaired Nepal fit scores **worse**: -94.4 nats over 85 windows, -0.70 per target
  event. The six-window Gorkha block accounts for -91.4 of it. Türkiye shows no difference that
  stands out from simulation noise.
- In the one window that decides the Nepal total, the background map accounts for 56 of 81 nats: the
  repair removed the early years from it. That is one sequence and says nothing about others.
- **Türkiye at 2015 is not repaired.** The era test missed an incomplete early era, so the first fault
  is still in that fit, which is the one scored. It also has a parameter at its bound.

> **2026-12-30.** A second version, `era-aligned-v2`, is proposed in [ADR-0090](adr/0090-era-aligned-v2.md). It has run on SYNTHETIC
> catalogues only. This page describes version 1.

## What changed

| Switch | Published | Repaired |
|---|---|---|
| **E** first year of targets | 1978 | T0, found by a test on the share of small events |
| **V** Mc | from the catalogue to 2026-08 | from events before the cutoff |
| **A** training cut | `mw >= Mc`, with the law starting at `Mc - 0.05` | both at `Mc - 0.05` |

Events before T0 still trigger; they are no longer targets. The rule is in ADR-0084.

| Region, cutoff | Mc | T0 | Targets, published | Targets, repaired | b, published | b, repaired |
|---|---|---|---|---|---|---|
| Nepal 2015 | 4.5 | 1994 | 382 | 215 | 0.960 | 1.508 |
| Nepal 2022 | 4.4 | 1995 | 761 | 710 | 1.023 | 1.292 |
| Türkiye 2015 | 4.6 | none | 303 | 204 | 0.882 | 1.184 |
| Türkiye 2022 | 4.3 | 1996 | 389 | 293 | 0.907 | 1.076 |

**What the repair costs.** The early years hold real earthquakes, and the fit now uses them only as
triggers. Their aftershock sequences no longer inform the productivity law. For events of M 5.95 and
above:

| Region, cutoff | Before the cutoff | Still targets | Sources only |
|---|---|---|---|
| Nepal 2015 | 5 | 2 | 1980 M6.54, 1980 M6.25, 1988 M6.84 |
| Nepal 2022 | 11 | 8 | 1980 M6.54, 1980 M6.25, 1988 M6.84 |
| Türkiye 2015 | 5 | 5 | none |
| Türkiye 2022 | 6 | 5 | 1986 M6.03 |

The published recipe keeps all of them as targets.

### Türkiye 2015: the era test missed

The rule found no T0 there and kept every year at Mc 4.6. The early years are short of events at 4.6 and
4.7 all the same:

| Türkiye, events in bin | 4.6 | 4.7 | 4.8 | 4.9 |
|---|---|---|---|---|
| 1976-1995 | 16 | 21 | 25 | 21 |
| 1996-2014 | 30 | 10 | 10 | 14 |

At b = 1.17 bin 4.6 should hold 1.7 times bin 4.8. In the early years it holds 0.64 times. The rule
compares its three lowest bins with everything larger, and this peak sits inside those three, so its
best split reaches a likelihood ratio of only 2.9 against the limit of 7.0.

Two checks for this were tried after the fits (`rule-sensitivity.json`). Neither is adopted.

| Check on the early years of the accepted era | Raised on the four real decisions | False alarms, SYNTHETIC catalogues with no step |
|---|---|---|
| their fullest bin implies an Mc above the adopted one | all four | 64 % to 72 % |
| the era test again, on the lowest bin alone | Türkiye 2015 (ratio 13.7, from 1991), Nepal 2022 (10.8, from 1997) | 2.8 % to 4.8 % |

The first cannot be a gate: the fullest bin of a few dozen events is close to a coin toss. The second is a
candidate for a next version, but it was picked knowing the case it catches. Its alarm for Nepal 2022
says the era kept there, from 1995, may also start too early; nothing here decides whether it does.

## What each repair did

Eight fits per region and cutoff, one for each combination. "First" is the change from the published
recipe with that repair alone; "last" is the change when it completes the set; "mean" averages all
six orders and sums to the whole difference. Where first and last disagree, the repairs interact.

For Türkiye 2015, "E last = 0" means the era repair did not act, because the rule found no T0. It does not
mean the repair had no effect.

**Direct offspring within ten years, above one common magnitude** (4.75 Nepal, 4.65 Türkiye; unbounded
magnitude law). This is the quantity that can be compared between fits with different Mc.

| Region, cutoff | Published | E first / last / mean | V first / last / mean | A first / last / mean | Repaired |
|---|---|---|---|---|---|
| Nepal 2015 | 0.364 | -0.056 / -0.083 / -0.069 | +0.030 / -0.005 / +0.013 | -0.023 / -0.031 / -0.027 | 0.281 |
| Nepal 2022 | 0.446 | -0.045 / -0.059 / -0.050 | +0.001 / 0 / +0.002 | -0.045 / -0.051 / -0.047 | 0.350 |
| Türkiye 2015 | 1.196 | -0.665 / 0 / -0.285 | -0.596 / +0.093 / -0.205 | -0.344 / -0.036 / -0.143 | 0.563 |
| Türkiye 2022 | 0.831 | -0.291 / -0.184 / -0.238 | 0 / 0 / 0 | -0.167 / -0.060 / -0.114 | 0.480 |

**Branching ratio at each fit's own Mc**, 2022 only. Both 2022 corners share one Mc (4.4 Nepal, 4.3
Türkiye). The 2015 corners do not (4.4 and 4.5; 4.3 and 4.6), so their raw ratios are not attributed.

| Region, cutoff | Published | E first / last / mean | V first / last / mean | A first / last / mean | Repaired |
|---|---|---|---|---|---|
| Nepal 2022 | 0.689 | +0.020 / +0.072 / +0.043 | -0.042 / 0 / -0.023 | -0.005 / -0.009 / -0.009 | 0.700 |
| Türkiye 2022 | 1.044 | -0.177 / -0.062 / -0.119 | 0 / 0 / 0 | -0.156 / -0.040 / -0.098 | 0.827 |

**The same ratios with their Mc, within a horizon, and above the common magnitude:**

| Region, cutoff | Recipe | Mc | Within 1 year | Within 10 years | For ever (branching ratio) | For ever, above the common magnitude |
|---|---|---|---|---|---|---|
| Nepal 2015 | published | 4.4 | 0.380 | 0.610 | 0.668 | 0.399 |
| Nepal 2015 | repaired | 4.5 | 0.293 | 0.554 | 0.694 | 0.353 |
| Nepal 2022 | published | 4.4 | 0.592 | 0.677 | 0.689 | 0.454 |
| Nepal 2022 | repaired | 4.4 | 0.595 | 0.680 | 0.700 | 0.360 |
| Türkiye 2015 | published | 4.3 | 1.027 | 1.338 | 1.405 | 1.255 |
| Türkiye 2015 | repaired | 4.6 | 0.436 | 0.631 | 0.681 | 0.608 |
| Türkiye 2022 | published | 4.3 | 0.796 | 0.994 | 1.044 | 0.873 |
| Türkiye 2022 | repaired | 4.3 | 0.599 | 0.759 | 0.827 | 0.522 |

### The branching ratio rests on a taper time with no upper limit

The time kernel is a power law cut off at a taper time tau. The fitted power is close to zero or negative, so
the integral to infinite time is set by tau. The stored parameters do not maximise the stored
`log_likelihood`. The package's optimisation step counts offspring inside the fit window but
normalises their delays over infinite time, which penalises a long tau. Maximising the likelihood
itself sends tau far past any catalogue's length (`taper-profile.json`):

| Region, cutoff | Recipe | log10 tau in days, stored / at maximum | Nats gained | Within 10 years, stored / at maximum | For ever, stored / at maximum |
|---|---|---|---|---|---|
| Nepal 2015 | published | 3.62 / 10.00 | 17.9 | 0.610 / 0.626 | 0.67 / 24.8 |
| Nepal 2015 | repaired | 3.87 / 11.91 | 8.1 | 0.554 / 0.516 | 0.69 / 53.1 |
| Nepal 2022 | published | 3.57 / 11.86 | 21.9 | 0.677 / 0.728 | 0.69 / 2.2 |
| Nepal 2022 | repaired | 3.76 / 12.26 | 13.5 | 0.680 / 0.712 | 0.70 / 1.7 |
| Türkiye 2015 | published | 3.65 / 12.26 | 9.8 | 1.338 / 1.182 | 1.40 / 14.7 |
| Türkiye 2015 | repaired | 3.67 / 12.26 | 6.0 | 0.631 / 0.637 | 0.68 / 19.5 |
| Türkiye 2022 | published | 3.74 / 10.36 | 12.5 | 0.994 / 0.981 | 1.04 / 5.0 |
| Türkiye 2022 | repaired | 3.99 / 9.57 | 7.5 | 0.759 / 0.769 | 0.83 / 2.7 |

The events do speak about tau, in one direction only. They disfavour the stored values. For Türkiye 2022,
holding tau at 10^4.5 days and maximising over the rest costs 2.1 nats (published, ratio 1.23) and 2.2
nats (repaired, ratio 0.94); the stored fits lie 12.5 and 7.5 nats below the maximum. At 10^5 days the
repaired ratio is already 1.05, for 0.7 nats. There is no upper limit: from 10^6 days on, every profile
is within 0.12 nats of its maximum. Nepal is no different. All four of its fits exceed 1 at the maximum,
though the 2022 repaired one is still at 0.97 at 10^6 days, 0.1 nats below it. The two published Türkiye
fits exceed 1 at every tau tried, so for them the taper does not decide the side of 1. A ratio under 1
is not established for any of the eight fits, and neither is a particular value above 1: the last column
is not an estimate of anything.

The ten-year column moves by 0.16 at most: between tau of 10^4 and 10^12 days the repaired Türkiye 2022
fit stays at 0.77 and the published one at 0.98 to 0.99. This is a property of the package and applies to the published fits too.
Nothing was refitted because of it.

**b-value**

| Region, cutoff | Published | E first / last / mean | V first / last / mean | A first / last / mean | Repaired |
|---|---|---|---|---|---|
| Nepal 2015 | 0.960 | +0.312 / +0.412 / +0.363 | +0.073 / +0.086 / +0.081 | +0.069 / +0.136 / +0.104 | 1.508 |
| Nepal 2022 | 1.023 | +0.134 / +0.134 / +0.133 | +0.048 / 0 / +0.023 | +0.096 / +0.135 / +0.114 | 1.292 |
| Türkiye 2015 | 0.882 | +0.137 / 0 / +0.074 | +0.205 / +0.096 / +0.156 | +0.037 / +0.097 / +0.073 | 1.184 |
| Türkiye 2022 | 0.907 | +0.109 / +0.131 / +0.120 | 0 / 0 / 0 | +0.038 / +0.060 / +0.049 | 1.076 |

**Background, events a year above one common magnitude** (4.75 Nepal, 4.65 Türkiye): Nepal 2015 1.74 to
1.07; Nepal 2022 2.32 to 1.99; Türkiye 2015 1.45 to 1.66; Türkiye 2022 1.41 to 0.96.

### Mc raised by 0.1 and 0.2

| Region, cutoff | Mc | Targets | b | Branching ratio |
|---|---|---|---|---|
| Nepal 2015 | 4.5 / 4.6 / 4.7 | 215 / 158 / 143 | 1.508 / 1.580 / 1.596 | 0.694 / 0.719 / 0.672 |
| Nepal 2022 | 4.4 / 4.5 / 4.6 | 710 / 547 / 410 | 1.292 / 1.327 / 1.355 | 0.700 / 0.660 / 0.667 |
| Türkiye 2015 | 4.6 / 4.7 / 4.8 | 204 / 158 / 130 | 1.184 / 1.207 / 1.329 | 0.681 / 0.638 / 0.614 |
| Türkiye 2022 | 4.3 / 4.4 / 4.5 | 293 / 235 / 180 | 1.076 / 1.110 / 1.096 | 0.827 / 0.802 / 0.792 |

### With and without a maximum magnitude

The bound is applied after the fit and changes no parameter. It is a hard top bin, 8.5 for Nepal and
8.0 for Türkiye: the bins nearest the corner magnitudes of Bird & Kagan (2004) for continental
convergent boundaries and transforms. Branching ratios, to infinite time:

| Region, cutoff | Published: unbounded, bounded | Repaired: unbounded, bounded |
|---|---|---|
| Nepal 2015 | 0.668, 0.665 | 0.694, 0.694 |
| Nepal 2022 | 0.689, 0.681 | 0.700, 0.699 |
| Türkiye 2015 | 1.405, 0.921 | 0.681, 0.669 |
| Türkiye 2022 | 1.044, 0.853 | 0.827, 0.816 |

The bound alone brings Türkiye's published fits under 1, at the stored taper. With the bound, the
repairs move the 2022 ratio by only 0.04, and the ten-year offspring by 0.06 (0.812 to 0.749). The two
remedies overlap, so neither should be credited with the whole change.

## Is the recipe right? SYNTHETIC checks

**Recovery.** 16 catalogues per bed from a known ETAS model, with early small events removed the way the
real catalogues lack them. The oracle fit sees the complete catalogue and the true Mc and T0.
Medians over 16:

| SYNTHETIC bed | Quantity | Truth | Oracle | Repaired | Published |
|---|---|---|---|---|---|
| like Nepal 2015 | b | 1.200 | 1.203 | 1.203 | 0.937 |
| | branching ratio | 0.649 | 0.647 | 0.646 | 0.716 |
| like Türkiye 2022 | b | 1.100 | 1.098 | 1.097 | 0.884 |
| | branching ratio | 0.850 | 0.835 | 0.837 | 1.021 |

The published recipe returns a ratio of 1 or more in 8 of the 16 Türkiye-like catalogues, the
repaired one in 1, and so does the oracle. A single fit is still loose: repaired ratios run
from 0.56 to 1.02 there. The model that generated these catalogues is the model being fitted, so this
tests the configuration and not ETAS. Their true tau is 10^3.5 days, which is also where the
optimiser starts, so they say nothing about how the package treats a long taper.

**The rule.** 400 catalogues in each of 34 settings, no ETAS. Without a step it reports one in at most
4.8 %. With a strong step it finds it in at least 93 %. Without a burst, and with no step or one at least
ten years before the cutoff, mean b error is within 0.020; the published recipe is low by 0.09 to 0.27.
With a large aftershock burst and its hours of missing small events, the repaired b is still low, by up
to 0.12. That was tested at the 2022 cutoff only: the simulated burst falls after 2015.

**With a step five years before the cutoff the repair makes b worse.** The rule cannot place T0 less than
ten years before the cutoff. In the two settings with such a step, and no burst:

| SYNTHETIC, step five years before the cutoff | Mean b error, repaired | Mean b error, published | T0 three or more years too early |
|---|---|---|---|
| cutoff 2015 | -0.179 | -0.104 | 345 of 400 |
| cutoff 2022 | -0.176 | -0.105 | 354 of 400 |

Other late steps are not in this evidence. A real network that improved a few years before a cutoff could
be in this case.

**Stability on the real data.** Share of 300 year resamples that give the adopted answer:

| Region, cutoff | Mc | T0 | Arms needed |
|---|---|---|---|
| Nepal 2015 | 95 % | 96 % | no |
| Nepal 2022 | 47 % | 92 % | yes |
| Türkiye 2015 | 39 % | 94 % (no T0) | yes |
| Türkiye 2022 | 51 % | 56 % | yes |

## Pass marks

| Mark | Result |
|---|---|
| A1, A2, A3 rule on SYNTHETIC catalogues | pass |
| **A4** declared failures reproduced at the stated rates | **fail**: 64 % and 66 % against 80 %; 67 % and 68 % against 75 % |
| A5 no event at or after the cutoff changes the recipe | pass |
| B1, B2, B3 counts, beta and edges, all 24 aligned fits | pass |
| B5 the published recipe reproduces the published 2022 hashes | pass, both regions |
| C1 convergence, 40 fits | pass |
| **C2** no parameter at a bound | **fail** for all six Türkiye 2015 fits at Mc 4.6 or above, the repaired one included; pass elsewhere |
| **C3** plausibility bands | **fail** for all 20 Nepal fits and for seven Türkiye 2015 fits, published ones included; see below |
| **C4** branching ratio below 1 | **fail** for the published recipe in Türkiye at both cutoffs, and for V alone (2022) and A alone (2015); pass for every repaired fit. Not evidence of stationarity: it holds at the stored taper only, and at the maximum of the likelihood every fit, Nepal included, is above 1 |
| **C5** at least 60 % of resamples agree | **fail** for three of the four repaired fits |
| D0 to D7 recovery (SYNTHETIC) | pass |
| E1 windows end by 2022-01-01, no later event loaded | pass for the windows. The later rows are read from disk with the file and dropped before any computation |
| E2 five seeds, small differences called unresolved | pass |
| E3 attribution closes | pass |
| E4 no significance statement in the output | pass |

**C3 in the scored Nepal 2015 fit.** Every Nepal fit has `log10_d` above 2. The repaired 2015 fit is
further out: `a` = 4.68 (band 0.5 to 3.5) and `log10_k0` = 5.13 (band -6 to 2). So are both raised arms and
the two other 2015 fits with E on and the published cut. With two large sequences left as targets, `a`,
`log10_k0` and `rho` trade off against each other. A reviewer reported that a separate optimiser, stopped
at the same tolerance of 0.001, gave 4.66, 5.08 and 2.80 against the stored 4.68, 5.13 and 2.82, with the
same productivity exponent `a - rho gamma` of 1.213. **That run is not in this repository**: no code or
output of it is committed, so those three values, and the reading that the parameters are good to about
0.05 at best while the exponent is identified, cannot be checked here. For the six Türkiye 2015 fits at
Mc 4.6 or above the failures are `a` at 0.01, `log10_k0` above 5, `log10_d` above 2 and a negative `gamma`.

## Exploratory comparison, 2015-2021

**Not registered, and not evidence that either recipe forecasts better.** Both recipes are fitted before
2015-01-01 and issue 85 consecutive 30-day forecasts, the last ending 2021-12-25. No event from 2022 on
entered any computation. The score is the joint Poisson log-likelihood on the cell-by-magnitude grid, in
nats, averaged over five seeds of 500 continuations. "Seed SD" is the scatter of the total between
seeds; under twice that, a difference is called unresolved. No test or interval is given, because none is valid with
the events this clustered (ADR-0082). The published recipe also has an unfair advantage: its Mc was estimated on data
that include these windows.

Targets are M 4.75 and above in Nepal, 4.65 and above in Türkiye. On these 85 windows each region has one
sequence block: the window of an M 6 or larger event and the five after it.

| Repaired minus published | Nepal, bounded | Nepal, no bound | Türkiye, bounded | Türkiye, no bound |
|---|---|---|---|---|
| Target events | 135 | 135 | 29 | 29 |
| Forecast events, published / repaired | 91.7 / 81.0 | 91.7 / 81.0 | 35.9 / 32.3 | 40.4 / 32.4 |
| **Total difference** | **-94.4** | **-93.9** | **+0.7** | **+3.8** |
| Per target event | -0.70 | -0.70 | +0.03 | +0.13 |
| Seed SD | 13.4 | 12.2 | 5.4 | 7.8 |
| Total resolved above simulation noise | yes | yes | no | no |
| count / space / magnitude part | -15.5 / -75.8 / -3.2 | -15.9 / -74.8 / -3.2 | +1.1 / +1.0 / -1.4 | +3.6 / +1.5 / -1.3 |
| Largest single window | -81.1 | -80.0 | +1.6 | -2.2 |
| Sequence block | -91.4 (103 events) | -90.8 | -2.9 (12 events) | -2.9 |
| Everything outside the block | -3.1 (32 events) | -3.1 | +3.6 (17 events) | +6.6 |
| Same, scoring the average of the five forecasts | -79.1 | -76.7 | +1.8 | +4.3 |

**Nepal's bounded count part is unresolved**: -15.5 with a seed SD of 7.9. Without the bound it is -15.9
with 7.7, just over the line of two. The space part is resolved in both (seed SD 13.1 and 11.4).

The blocks are Gorkha 2015 (M 7.9, 25 April) and the M 6.8 of 24 January 2020. The last row was added
after the first scoring: averaging scores penalises a noisier forecast, and scoring the average does so
less. With the published thresholds (4.7 and 4.6) the bounded totals are -99.6 and +0.6.

**The Türkiye column does not compare a repaired fit.** Its 2015 fit still trains on an incomplete era.

**One sequence decides Nepal.** The window opened on 1 April 2015, before the mainshock. Both fits
expected 0.3 events; 66 came. The repaired fit expected about a fifth fewer and put less of its rate where
they fell. It still scores higher in 69 of the 85 windows, by tiny amounts, because windows without
events reward a lower rate.

**Most of it comes with the era repair.** One seed, bounded tail, averaged over the orders: E -103.0, V -10.6, A -2.0
of a total -115.6 in Nepal, of which E's space part is -85.1.

**In that window, most of the loss is the background map.** The adapter draws its long-term map of where
earthquakes happen from target events only. Moving the first target year to 1994 took every earlier
epicentre out of that map as well. The window that decides the result was issued before the mainshock, so its
space score rests on that map. For its 66 events, map alone:

| Background map | Published | Repaired |
|---|---|---|
| target events only, as issued | -463.0 (385 events) | -519.2 (218 events) |
| every year, same fit | -456.0 (396 events) | -458.6 (363 events) |

On the map alone the repaired fit is 56.3 nats behind the published one, of 81.1 in that window. Putting
the early years back gains 60.7. Forecasting fewer events (0.27 against 0.34) costs another 14.7, whatever the
map; that is nearly all of the count part called unresolved above. This is one sequence of 66 events and
says nothing about other sequences: outside the block the whole difference is -3.1 nats on 32 events.

**Hypothesis for a second version, untested:** early years should leave the rate and stay in the map, because
an event too early to count still shows where earthquakes occur. The idea came from reading this
score, so it needs a new recipe name and a declaration of its own. This diagnostic was added after the scores.

For Türkiye, E averages +4.4, V -5.8, A +0.2 of -1.3, all below the noise. The Türkiye fit scored here is the one that
fails C2. Its Mc + 0.1 arm, required by C5, scores -11.8 against the published recipe with the same
seed.


## Limits

- The catalogue is as it stood when rebuilt. Later revisions of pre-cutoff events are in it.
- The people who designed the rule had seen these catalogues. It was frozen before it was run on them,
  but not before they were known.
- Six constants are choices: ten reference years, three low bins, the ratio limit of 7.0, the 0.75 odds
  limit, and the 10 and 50 event minimums. The limit of 7.0 was set on SYNTHETIC catalogues. Changing
  them one at a time never moves Mc. It decides T0 in one case: with a low band of one bin instead of
  three, Türkiye 2015 gets T0 = 1991. Elsewhere T0 moves by two years at most. The 0.2 added to maximum
  curvature, the published estimator's own, decides it too: with 0.1, Türkiye 2015 gets Mc 4.5 and
  T0 = 1996. ADR-0084 has the sweep.
- The answer is not stable along the schedule. Run at each 1 January, the rule gives Türkiye Mc 4.8 for
  2008-2013, 4.6 for 2014-2020 and 4.3 from 1996 for 2021-2022. From 2014 to 2020 the fullest bin leads by
  one event or none. Nepal goes from 4.5 to 4.4 at 2021.
- The package keeps targets strictly after T0 and the rule counts from T0. No event falls exactly on
  one here; mark B1 checks it.

## California

The code applies. It was not run. The published fit took 94 minutes for 14 iterations on 55,828
events. At about 9 % more events with the aligned cut, one repaired fit should take 1.5 to 2 hours or
more with the package's own steps, and the eight combinations 13 to 16 hours. That is extrapolated from
[`ETAS_BASELINE.md`](ETAS_BASELINE.md), not measured. The faster optimisation step used here cut a small fit to a sixth of
the time; its gain at that size is untested. The present California catalogue would be refused,
because its fullest bin is its lowest one. It has to be rebuilt with a lower magnitude floor first.

## Reproduce

```
C=<directory of rebuilt catalogues>
python -m rupture.pipelines.repaired_rule_check synthetic --out reports/repaired-baseline/synthetic-rule.json
python -m rupture.pipelines.repaired_rule_check resample --catalogs $C --out reports/repaired-baseline/resampled-years.json
python -m rupture.pipelines.repaired_baseline fit --catalogs $C        # exit 3: run again
python -m rupture.pipelines.repaired_baseline attribute --catalogs $C --out reports/repaired-baseline/attribution.json
python -m rupture.pipelines.repaired_taper --catalogs $C
python -m rupture.pipelines.repaired_sensitivity --catalogs $C
python -m rupture.pipelines.repaired_recovery fit                      # exit 3: run again
python -m rupture.pipelines.repaired_recovery summarise
python -m rupture.pipelines.repaired_compare issue --region nepal-himalaya --catalogs $C   # exit 3: run again
python -m rupture.pipelines.repaired_compare score --region nepal-himalaya --catalogs $C
python -m rupture.pipelines.repaired_compare background --region nepal-himalaya --catalogs $C
```
