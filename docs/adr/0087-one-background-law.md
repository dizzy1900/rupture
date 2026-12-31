# ADR-0087 — One background law for the background and for the parents of its descendants, as an opt-in

- **Status:** proposed; used for new forecasts since 2026-12-31 by [ADR-0096](0096-new-forecasts-calculated-one-law.md)
- **Date:** 2026-12-30 (UTC)
- **Extends:** [ADR-0018](0018-etas-issuance-without-refit.md) (which mixes two laws and says why),
  [ADR-0077](0077-etas-expected-counts.md) (which left the smoothed law for descendants undone)
- **Related:** [ADR-0083](0083-batched-etas-simulator.md) (the batched simulator),
  [ADR-0085](0085-simulation-noise-audit.md) (the audit),
  [INFERENCE_DESIGN](../INFERENCE_DESIGN.md) § 16 stage 3, which waits for this question
- **Code:** `CalculatedCounts.background_parents`, `etas_expected.SmoothedParents`,
  `rupture.pipelines.background_law_check`, `tests/unit/forecasting/test_background_law.py`

No default changes, no published number changes, and nothing was scored.

## Context

An ETAS forecast here has three parts: aftershocks of past events, new background events, and the
aftershocks of those new background events. The issued grid places the second part by a **smoothed
law**, a map built from past background events. It places the third part as if its parents were spread
**uniformly** over the region. ADR-0018 did that so that forecasts could be reproduced from a seed (the
package's smoothed sampler reseeds itself from the operating system) and called the effect second order.

It is not always small. ADR-0085 reports that in the Türkiye window issued 2023-01-26 about 140 nats
of the calculated forecast's score come from descendants of uniformly placed parents.

## What each choice means

**What the fit implies.** The inversion maximises a likelihood whose background rate `μ` is one constant
per km². The fitted model therefore says: uniform background, uniform parents. The smoothed map is not
part of the fit. It is made afterwards, from the probability the fitted model gives each past event of
being background. (The simulators place "uniform" events evenly per square *degree*, which is not quite even per
km²: between 36° and 42° N the density per km² differs by the ratio of the cosines, 9 %.)

| | Background | Parents of its descendants | Consistent with the fit? | One model? |
|---|---|---|---|---|
| **Today's mix** | smoothed | uniform | no | **no** |
| **Smoothed throughout** | smoothed | smoothed | no: `μ` and the triggering parameters were estimated under a uniform rate | yes |
| **Uniform throughout** | uniform | uniform | **yes**, apart from degrees against km² | yes |

**Today's mix is the mean of no ETAS process with these parameters.** In such a process the parents of the background's
descendants *are* the background events. A single law that gave the grid its smoothed background would
have to give the descendants smoothed parents too. So no simulator can reproduce the issued grid, and a
test that compares the grid with simulated catalogues compares two models.

**What a change moves.** The number of background events, and the total number of their descendants over the
whole plane, are the same under all three. Only places change. Going from today's mix to:

- *smoothed throughout* moves the background's descendants towards places with past background events, and
  takes from every other cell part of the even floor they now provide;
- *uniform throughout* discards the map of past events for the background too, which is a much larger change.

## Decision (proposed)

1. **`CalculatedCounts(background_parents="smoothed")`** makes the calculated forecast place the parents of
   background descendants by the law the grid already uses for the background. The default, `"uniform"`, is
   what was done before.
2. **The law, stated once.** Pick a past background event with probability proportional to its weight. Add
   independent normal jitter of `gaussian_scale` **in degrees** (0.1) to its latitude and to its longitude. If the
   place is in no lattice cell, draw both again. So no parent is outside the cells, and the mass that would
   have been is shared over the whole law in proportion. This is `smoothed_background_mass` as a
   density, and it is what the batched simulator does with `background="smoothed"`, whose code did not change.
   - The edge is that of the **lattice cells**, not of the polygon. The package's own sampler, which nothing
     here calls, uses the polygon. The grid can only place background in cells, so the cells are the choice under which
     the background and the parents are one law.
   - Adding the smoothing variance to the kernel, as ADR-0077 suggested, is right only far from the edge. It leaves
     parents outside the region and the checks below reject it.
3. **The simulated path has no such option.** The package's sampler cannot be seeded, and it thins the past events once per
   call, so its law differs slightly. Asking for smoothed parents means asking for the calculated count.
4. **Two ETAS grids made differently cannot be confused.** A smoothed grid carries `smoothed-parents` in its `id`
   and `model_version`, and a sentence in its `notes`. Stores file grids by `id`, so neither overwrites the
   other. `model_id` and `parameter_snapshot_hash` stay, because the fit is the same. The calculation's diagnostics record
   `background_parents`. **This does not yet reach what is built from a grid**: an alarm set, an aftershock forecast or an
   ensemble takes its `id` from the model, and so gets the same `id` under either law (see "What adopting it would require").

## How it is calculated

The descendants of one background event are a mixture of Gaussians (ADR-0077), whatever the parent's place.
Each cell is cut into boxes. A box's share of parents is exact, a product of normal-CDF differences
per past event; only the place inside a box is taken as uniform. Each row of boxes uses its own
east-west scale, as the uniform path does with its strips. Two box sizes are combined to cancel the
leading error. The default is 4 and 8 boxes a side; `rtol` covers the error, because the refinement halves the boxes. The combination can fall below zero where the jitter is far narrower than a
box; such a result is refused, not clipped.

As in ADR-0077, from the second generation on the east-west scale is that of the background parent's row and
not of each later parent. `rtol` does not cover that, and it was not measured separately for background parents.

## Evidence

**The default did not move.** Eight forecasts of the committed California fixture (simulated and calculated, two issue times,
with and without `m_max`) were made with commit `beb1eab` and with this change. Every field but `created_at` is
identical, compared by sha256 on one machine. The unit suite rebuilds the default from the calls it used to make and
requires equal bits, and pins two totals printed by the old commit to 1e-10.

**Against the batched simulator (SYNTHETIC).** Invented past events in two clusters, one along an edge of the region; 20
background events per catalogue, no history, 30 days, maximum magnitude 7.0, 400,000 catalogues. The seed and the limits were
committed (`fdf2df3`) before this run, after a pilot at a tenth of the size with another seed, which was not kept. Record:
`reports/protocol/synthetic/eval/background-law-check.json`.

| Kernel | Calculated, in the lattice | Simulated | t | Largest of 6 groups of cells, abs(t) | Dense cells | Mean t² | Largest abs(t) |
|---|---|---|---|---|---|---|---|
| wide (Türkiye's published values, rounded) | 9.7252 | 9.7342 ± 0.0120 | 0.75 | 1.62 | 460 | 1.03 | 3.73 |
| narrow (California's) | 18.2383 | 18.2400 ± 0.0193 | 0.09 | 2.06 | 484 | 1.06 | 3.15 |
| wide, sloping edge | 9.7055 | 9.7140 ± 0.0115 | 0.74 | 0.92 | 447 | 1.08 | 3.31 |

**The third case was added after a review.** In the first two the edge cluster lies on the side of the lattice's own
bounding rectangle, so they never tested the stepped edge that a sloping polygon side makes: the reviewer removed the rule
that keeps parents in cells and every test still passed. The third puts the cluster on the sloping side. It was committed
(`0735355`) before its full run, with the limits unchanged, but after the unit suite had run it at a twentieth of the size
with the same seed. It shares its random stream with the first case, so the two are not independent evidence.

± is one Monte Carlo standard error, from 40 independent batches. The limits are 4.33 for a total or a group,
1.3 for the mean t² (1.05 is expected) and 6.26 to 6.29 for the largest cell. Cells that expect fewer than 100
events in the whole sample are pooled into one group. A typical dense cell is resolved to 3 % (wide) and 6 % (narrow),
so a smaller error confined to single cells would not show here.

The same comparison rejects the wrong calculations in every case, on every limit: uniform parents (total off by 29, 11 and
32 standard errors, mean t² above 15,000), smoothed parents without the edge rule (111, 157 and 114, mean t² above 150),
and, on the sloping edge, the bounding rectangle taken for the cells (114, mean t² 194).
The edge cluster was placed to make that visible; it says nothing about how much the edge matters in a real region.

**Exact checks (unit suite).** The parents' mass per cell equals the issued background's to 1e-13, also on a lattice with a
hole and a notch. Whole-plane totals are
the same for both placements. The smoothed law tends to the uniform one, which is separate code, both for past events
on a fine grid and for a very wide jitter (every cell within 1e-4). Far from an edge a single Gaussian step matches its
closed form, and jitter taken as equal in km does not. Halving the boxes cuts the error by more than 8 each time. An
event at or after the issue time is refused, and every past event that places parents precedes it.

**How far the three laws differ.** No score, no observation used as a target.

| | California fixture fit, its own history (real) | Türkiye's published parameters, invented history (SYNTHETIC) |
|---|---|---|
| Expected events: from history / background / its descendants | 5.45 / 5.27 / 2.08 | 26.16 / 0.28 / 0.18 |
| **Smoothed throughout** against today's mix: events in a different place | 11.3 % | 0.5 % |
| Cell ratio, smallest / median / largest | 0.020 / 0.24 / 1.30 | 0.21 / 0.99 / 1.34 |
| **Uniform throughout** against today's mix: events in a different place | 31.5 % | 0.9 % |
| Cell ratio, smallest / median / largest | 0.16 / 3.09 / 4.10 | 0.29 / 1.02 / 3.23 |

Counts are for every magnitude in the model over 30 days. The fixture is a small real slice, not the published
California baseline. **On it, half the cells keep less than a quarter of their expected count under the smoothed law**, and the
emptiest falls from 3.9e-4 to 8.5e-6. An earthquake in such a cell would cost the forecast 1.4 nats or more
beyond today's cost, and up to 3.9. One near past background events would cost less.

**Cost.** The smoothed field depends on the issue time, so a schedule cannot reuse it. On the synthetic Türkiye-sized
problem (1,475 cells) a call took about 4 s against 0.1 s for a repeated uniform one, with other work running. California's
14,384 cells were not timed.

## Recommendation

**Smoothed throughout, for new forecasts only, decided together with whether forecasts use the calculated count.**

- It makes the forecast one model, which stage 3 of the inference design needs, and the simulator can already draw from it.
- It keeps the part of the baseline that uses where earthquakes have occurred. Uniform throughout is the only choice the
  fit itself supports, but as a spatial forecast it would be the weaker adversary (a judgement, not a measurement).
- It is still not consistent with the fit. The full answer is to estimate a spatially varying background together
  with the triggering (`free_background` in the package). That is a new baseline and is not attempted here.
- **It should be adopted, or not, on consistency, and not on a score.** The audit has already shown that this choice matters in one
  Türkiye window, so those windows can no longer choose between the laws. The smoothed law may well score *worse* there.

## What adopting it would require

1. The owner's yes on this ADR and on ADR-0077, which it depends on.
2. A registration committed before any real window is scored with it, stating that the 2023-01-26 result was known.
3. Re-issuing every ETAS schedule a new comparison uses, both sides of it: an ensemble contains ETAS too. The
   Türkiye and Nepal catalogues are on the original machine only; California's fit and catalogue have to be rebuilt.
4. Published scores stay, with a dated note beside each table that says which law it used: `ETAS_BASELINE.md`,
   `CHALLENGER_EVALUATION.md`, `RELEASE_STATUS.md`, and ADR-0018 (whose "second order" would be corrected).
5. The callers that issue forecasts (`rupture forecast issue`, the schedule and the replay) would have to pass the
   choice. When this was written none did. `rupture forecast issue` does since ADR-0096; the schedule still does not.
6. The choice carried into what is built from a grid, or an old result could be reused for a new forecast. These name their
   output, or look grids up, without it: `models/alarms/from_forecast.py`, `rescaled_to_total` in
   `services/aftershock/forecaster.py`, `models/ensemble/loglinear.py`, the header of `pipelines/schedule.py`, and the ETAS
   providers in `pipelines/ensemble_protocol.py`.
7. The batched simulator run with `background="smoothed"`. Its default stays the package's law.

## Not tested

- Whether the smoothed law forecasts better or worse. No real window was scored.
- What becomes of the 140 nats. They were measured for the uniform parents only.
- The published Türkiye, Nepal and California fits on their own catalogues, which are not on this machine.
- ETAS-I. The code path is the same, but no ETAS-I forecast was issued with smoothed parents.
- `gaussian_scale` other than 0.1°, in a forecast. The value is the package's default and was never fitted.

## Alternatives considered

- **Leave the mix and document it.** Costs nothing, and stage 3 stays blocked.
- **Uniform throughout.** See the recommendation. It is not offered as an option: it would change the background term of the grid
  as well, which was outside this work.
- **A new `model_id`.** Rejected: a loaded fit must match the model's id, and this is the same fit.
- **The polygon as the edge.** Closer to the package, but the background and the parents would then differ in every cell
  the polygon cuts.

## Consequences

- Nothing changes until a caller asks for it.
- The mix can now be measured in any forecast by issuing it both ways.
