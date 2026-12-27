# ADR-0085 — The published ETAS scores are audited for simulation noise, and are not replaced

- **Status:** proposed
- **Date:** 2026-12-26 (UTC)
- **Uses:** [ADR-0077](0077-etas-expected-counts.md) (the calculated expected count), extended here to
  fits with 0 ≤ ω < 1
- **Related:** [ADR-0018](0018-etas-issuance-without-refit.md),
  [ADR-0056](0056-preregistration-by-git-ancestry.md), [ADR-0082](0082-inference-under-clustering.md)
- **Code:** `src/rupture/pipelines/simulation_noise.py`, `rupture evaluate simulation-noise`
- **Registrations:** `experiments/simulation-noise-turkiye-eaf/`,
  `experiments/simulation-noise-nepal-himalaya/`

## Context

A published ETAS forecast is the mean of 1,000 simulated continuations. For the Türkiye and Nepal fits
the number of aftershocks of a random event has no finite variance, so that mean can be far from the
quantity it estimates. ADR-0077 calculates the quantity. Every challenger here was compared with the
simulated version, so the question is how much of the published scores is simulation noise.

## Decision

1. **Published scores stay.** The audit's figures are printed beside them. Nothing is re-run into its place.
2. **The comparison was registered before it ran.** D is the calculated minus the simulated joint
   Poisson log-likelihood per target event, summed over the windows that rebuild exactly. |D| ≥ 0.05
   nats/event is called material. The rule, the secondary figures and what was already known are in the
   two registrations.
3. **Only windows that rebuild exactly count.** Records have been revised since publication, so the refits
   at 2025-01-01 and 2026-01-01 differ from the published ones. Those windows are reported apart.
4. **California is left out.** Its fit and catalogue are not on the machine that ran this.
5. **Neither arm is a better model.** Both are the same fit. A higher score for one is not skill.

## What changed after registration

Before any score was read, and none of it reaches D:

- The 20 extra seeds draw aftershock delays through a faster inverse of the same law. The same uniform
  draws give the same delays to within the solver's tolerance. The exact rebuild still uses the package's own.
- A repeat that gives no rate to a cell holding a target scores minus infinity. Such seeds are counted and
  left out of the mean, not averaged.
- The code version is recorded for each window. The 49 windows finished before that change were labelled afterwards.

Known when registering, beyond what the registrations say: for the windows of 2022 without target events,
ADR-0077's published totals already fixed the difference (6 windows in Türkiye, 7 in Nepal). The extra seeds
draw 100 continuations per call to the package, where the published run drew one.

## Results

Run on 2026-12-26, all 220 windows (55 per schedule, two schedules, two regions). An independent recount
agrees with every figure it checks (`reports/simulation-noise/check_result.py`). The registered answer is
**material in both regions**.

D is calculated minus published, in nats per target event. Positive means the calculated forecast scores higher.

| | Türkiye | Nepal |
|---|---|---|
| **D, windows that rebuild exactly (registered)** | **+1.124** (35 windows, 207 events) | **+0.060** (32 windows, 26 events) |
| D without the busiest window | +0.259 (without 2023-01-26, 160 events) | −0.057 (without 2023-09-23, 7 events) |
| D, windows that do not rebuild | +0.490 (20 windows, 10 events) | −0.043 (23 windows, 43 events) |
| Score of 20 other seeds minus calculated | mean −1.09, from −1.30 to −0.67 | mean −0.29, from −0.60 to +0.06 |
| Expected events, simulated / calculated | 107.5 / 108.9 | 21.5 / 21.4 |
| D with 100 continuations (the NTPP's ETAS arm) | +1.523 (44 windows, 207 events) | +0.816 (32 windows, 26 events) |
| The same without the busiest window | +0.459 | +0.755 |

**Türkiye is mostly one window.** The one issued 2023-01-26 supplies 220 of the 233 nats. The calculated
forecast expects 0.54 events there against 160 observed, and still fails all five tests.

**Pass or fail.** Nine verdicts of the published schedule change on the windows that rebuild, all from fail to
pass. Türkiye: S in 2022-07-30, 2022-11-27, 2023-03-27 and 2024-07-19, L in 2022-01-31, CL in 2023-02-25.
Nepal: S in 2022-01-01, S and CL in 2023-10-23. In the 100-continuation arm 9 change in Türkiye and 7 in Nepal,
also all from fail to pass.

**The challengers.** Their gains against both forecasts are in
[CHALLENGER_EVALUATION](../../reports/CHALLENGER_EVALUATION.md#against-the-calculated-etas-forecast). In
Türkiye all three go from positive to negative. For the NTPP and the ensemble that sign rests on the 2023-01-26
window: without it (post hoc) they stay positive, while the gridded model is negative either way. Only the benchmark
side was replaced; the ensemble's own ETAS part is still simulated.

The remaining registered secondary figures are in each `result.json`.

### Is the gap really simulation noise? (post hoc, not registered)

Checked afterwards by a reviewer who had not written the audit
([script](../../reports/simulation-noise/convergence-check.py),
[figures](../../reports/simulation-noise/convergence-check.json)). The answer is yes in both regions.

- **An independent estimator gives the same D**, within 0.002, in both regions and both schedules.
- **The simulated score climbs to the calculated one as simulations are added.** In the 2023-01-26 window the
  mean gap is −203 nats at 1,000 continuations, −17 at 64,000 and about −4 at one million. The gaps in
  the two Nepal windows examined close too.
- **Why it happens.** In the 2023-01-26 window 120 of the 160 events fell in cells that no simulated event had
  reached, so the forecast there was only its background rate.
- **Nepal's published run was a lucky one.** Over 1,000 fresh runs of the same size on these windows, the mean D is
  +0.31 (90 % of them between +0.05 and +0.54), and 95 % are at or above +0.05. So +0.060 is below that average, and
  the −0.057 is luck. The same check puts Türkiye's mean at +1.02 (+0.63 to +1.24), so +1.124 is ordinary. These
  ranges are the spread between simulation runs, not confidence intervals. The fresh runs use a separate random
  stream per window, where the published run used one seed throughout.
- **With the ensemble's own ETAS calculated too**, and its published weights kept, its gain is about +0.05 in
  Türkiye, an approximation, and +0.08 in Nepal.

### What this does not show

- That ETAS has skill, foresaw February 2023, or beats or refutes a challenger. Both arms are one fitted model.
- A typical size for the effect. D depends on a few events and has no interval or p-value.
- That the calculated forecast is the true rate. It is what this fitted model implies, choices included. In the
  2023-01-26 window about 140 nats of its score come from descendants of background events placed uniformly
  (ADR-0018), and a maximum magnitude of 9.0 would lower its score by about 20 nats.
- Anything about California.

## Consequences

- The published ETAS scores and the gains measured against them stay as they were. The documents that report them
  carry a dated note.
- **A gain over a simulated forecast is not evidence until the simulation error is shown to be small.** In the
  2023-01-26 window that would take several hundred thousand continuations, not a thousand. A new comparison
  should use the calculated count, or report how the score moves with more simulations.
- An ensemble that contains ETAS needs the same treatment on both sides.
- Low spatial pass rates of the baseline are partly simulation noise: on the windows that rebuild, S goes from 15
  to 19 of 22 in Türkiye and from 10 to 12 of 12 in Nepal.
- Issuing still simulates. Changing that is ADR-0077's decision, not this one's.
