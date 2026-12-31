# ADR-0093 — ETAS and ETAS-I under one declared maximum magnitude, in the fit and in the forecast

- **Status:** proposed
- **Date:** 2026-12-30 (UTC)
- **If accepted, supersedes for the two new models only:** decisions 3 (`alpha >= beta` is refused) and 4 (`m_max` is refused) of
  [ADR-0073](0073-etas-i-issuance-and-likelihood.md), and decision 8 of [ADR-0089](0089-calculated-comparison-runs.md). All three keep
  holding for `etas-i-mizrahi`. ADR-0073's decision 2, no log-likelihood under ETAS-I, holds for the new models too.
- **Related:** [ADR-0066](0066-etas-i.md), [ADR-0077](0077-etas-expected-counts.md), [ADR-0079](0079-magnitude-cap-and-source-weight.md),
  [ADR-0080](0080-magnitude-tail-declared-corner.md) (proposes a taper instead of a maximum), [ADR-0082](0082-inference-under-clustering.md)
- **Code:** `rupture.adapters.forecasting.etas_bounded`, hooks in `etas_mizrahi.py`, `rupture.pipelines.etas_i_comparison`,
  `rupture.pipelines.etas_i_bounded_check`
- **What has run:** SYNTHETIC catalogues and one committed fixture. No registration, no fit and no score of real test data.

## Context

ETAS-I against ETAS is refused in Türkiye at a branching-ratio ceiling of 1.0. The law fitted at 2022-01-01 has ratio 1.044 without a
maximum magnitude, and ETAS-I refuses a maximum, because its weights assume that magnitudes have no upper limit. ADR-0089 gave the
bounded source weight and said that the fit has to change with it.

## Where the fit assumes an unbounded law

Magnitudes above `m0 = m_ref - dm/2` are exponential with rate `beta`. With a maximum they stop at `X = m_max + dm/2 - m0`. `Mc(t)`
stands `D` above `m_ref`. A parent of magnitude `m` has `e^{alpha (m - m_ref)}` aftershocks, `alpha = a - rho gamma`. Let

    F(r, D) = (1 - e^{-rX}) / (e^{-rD} - e^{-rX}),   F(0, D) = X / (X - D).

It is the integral of `e^{-rx}` over `[0, X]` divided by the one over `[D, X]`. For whole bins the ratio is the same, exactly.

| Place | Package | With a maximum |
|---|---|---|
| Source weight `xi + 1`: all triggering over that of events reaching `Mc(t)`. Expectation step, issuance | `e^{(beta - alpha) D}` | `F(beta - alpha, D)` |
| Target weight `zeta + 1`: one over the probability of being recorded. Expectation step, hence `mu`, the aftershock counts, and the background map | `e^{beta D}` | `F(beta, D)` |
| `beta` | Tinti & Mulargia (1987), closed form | maximum likelihood for bins cut off at both ends, solved numerically |
| Convergence check (rupture's, ADR-0073; the package has none) | refuses `alpha >= beta` | no such limit |
| Branching ratio | infinite for `alpha >= beta`; the package's own `dm_max` form leaves out the factor `1 / (1 - e^{-beta X})` | `TriggeringLaw` with the maximum, as ADR-0077 has it |

- **ADR-0089's formula is right, and it is not the whole change.** The target weight and `beta` need the maximum too.
- The maximisation step has no magnitude law in it. The forecast's own magnitudes and aftershock generations already took a maximum.
- **Plain ETAS with a constant `Mc` has both weights equal to 1.** A maximum then moves only `beta`; its other nine parameters stay the same bits.
- As `X` grows, `beta` and the target weight return to the package's. So do the source weight and the branching ratio if `alpha < beta`; otherwise
  the package's factor is not a limit of anything and the branching ratio grows without bound.

**At and above `alpha = beta`.** Without a maximum the largest events do most of the triggering and both integrals diverge. With one, the
weight at equality is `X / (X - D)`. Above it, the weight lies between 1 and that: large events do most of the triggering, and they are
recorded, so less is missing. The weight, the branching ratio and the forecast are finite and no fit is refused for it. The result then
depends strongly on the declared maximum, so the diagnostics carry `alpha_at_or_above_beta`.

## Can the pinned package do it?

**No, not through any argument.** Its expectation step calls two module functions, `responsibility_factor` and `observation_factor`, by name.
The weights could be smuggled in by feeding it a false completeness `D' = ln(F) / (beta - alpha)`, which is undefined at `alpha = beta`
and would make the stored completeness untrue. Replacing the functions at run time would change every other model in the process.

So `BoundedCalculation` **subclasses** the package's calculation and overrides its expectation step. Nothing is patched. The override
repeats the package's step for a homogeneous background, so an upgrade of the package has to be checked against it. A test does that: with the
package's own weights the override returns the package's numbers bit for bit.

## Decision (proposed)

1. **Two models of their own**, `etas-mizrahi-bounded` and `etas-i-mizrahi-bounded`, from `BoundedETAS(m_max=...)`. The maximum is required and
   has no default. It is in `model_version`, in the fit's diagnostics, and in the grid's `id` and notes. No command-line option selects them;
   the comparison runner and the adapter do.
2. **One maximum per model.** A fit made with another maximum, or with none, is refused when it is loaded and again when it is used.
   `MizrahiETAS(m_max=...)`, which bounds the forecast only, stays as it was and is not one of these models.
3. **A contradicted maximum is refused.** An event above it in the training data or in a forecast's history stops the run.
4. **The comparison runner accepts a maximum and applies it to both arms**, so that they differ in ETAS-I alone. The registration must name the
   two bounded ids, and the unbounded ids without a maximum. It refuses arms with different maxima, arms bounded in the forecast only, a
   maximum off the magnitude grid or below the smallest target, and a catalogue with an event above it, before any window is scored.
5. **The unbounded models do not change by a bit**, in the fit or in the forecast.

## Evidence

The beds, rules and marks were committed in `2fa0f8c` before any of the code, in
[the plan](../../experiments/_drafts/etas-i-bounded-synthetic-plan.md). Record:
[`docs/evidence/etas_i_bounded_synthetic.json`](../evidence/etas_i_bounded_synthetic.json). **Everything in this section is SYNTHETIC.** The
generator shares no code with the package. Bed `below` has `alpha / beta` 0.79, as in Türkiye, and a maximum of 6.5; bed `above` has 1.10 and
6.0. About a quarter of the events are missed, far more than in a real network.

**As declared:**

| Mark | What | `below` | `above`, or both |
|---|---|---|---|
| W1 | Weight, brute force, 30 cases | both beds | **fail**: 7 standard errors are above 0.005 (largest 0.0059). No case is off, largest abs(z) 1.98 |
| W2 | Source weight in the process, over the truth | 0.997 ± 0.002, pass | 0.999 ± 0.002, pass |
| W2 | Target weight, the same | 1.000 ± 0.002, pass | 1.000 ± 0.003, pass |
| W2 control | The unbounded source weight | 0.940 ± 0.002, rejected | 0.782 ± 0.001, rejected |
| R1 | `beta` against the truth, tolerance 2 % | +0.4 % ± 0.8 %, **unresolved** | +0.7 % ± 0.7 %, **unresolved** |
| R2 | ln branching ratio, against a fit that saw every event, tolerance 0.10 | +0.021 ± 0.019, pass | −0.014 ± 0.019, pass |
| R3 | ln `mu`, the same | +0.004 ± 0.003, pass | +0.004 ± 0.002, pass |
| R4 | Usable bounded fits | 24 of 24, pass | 23 of 24, pass |
| R5 | Error of R2, bounded against unbounded | 0.095 against 0.109, pass | 0.107 against 0.105, pass, **on 3 catalogues only** |
| C1 | Calculated against simulated total | z = −0.87, pass | z = 1.62, standard error 1.58 %, **unresolved** |
| C2 | The same per cell, mean squared t | 1.56, pass | 1.82, limit 1.8, **fail** |
| C3 | Control: unbounded source weights | z = 3.97, pass | z = 3.99, pass |
| L1 | Fits as the maximum grows | both beds | largest parameter gap 2.0e-6 at maximum 25, pass |
| L2 | Total as the maximum grows | both beds | gap 15 % at 7, 3.5 % at 10, 6.6e-11 at 40, shrinking at each step, pass |

L1 and L2 were declared for bed `below` only.

- **R1 is too weak to decide.** With 24 catalogues the noise of `beta` itself is 0.8 %. The fit that saw every event is off by as much (+0.4 % and
  +1.0 %), and the bounded fit differs from it by 0.0 % ± 0.3 % and −0.4 % ± 0.4 %.
- **R5 says almost nothing in `above`.** Unbounded ETAS-I is refused at `alpha >= beta` by design, so 21 of its 24 fits are unusable, and the
  three left are those with a low `alpha`. The comparison also needs the fit that saw every event, which the plan did not say.
- **In `below` the unbounded ETAS-I recovers nearly as well** (+0.034 ± 0.022 against +0.021 ± 0.019). There the maximum matters for the
  branching ratio and the forecast, not for whether parameters are recovered. What matters far more is correcting for missed events at all: plain ETAS is
  off by −0.164 ± 0.006 and −0.243 ± 0.015.

**Follow-ups, added after those failures.** They do not replace the verdicts above.

| Follow-up | Rule | `below` | `above` |
|---|---|---|---|
| W1 with 16 million draws a case, fresh stream | as W1 | both beds | 30 of 30 cases hold, largest abs(z) 2.80, largest standard error 0.0029 |
| C1 and C2 with 24,000 continuations, fresh seeds | as C1 and C2 | z = −0.54, mean t² 0.92 | z = −0.05, mean t² 1.79: holds, barely, with one cell 4.7 standard errors low |
| The same against 1,000,000 continuations of the batched simulator (ADR-0083), separate code | committed before it ran: total within 3 standard errors, mean t² at most 1.3, no cell beyond 4.5 | z = 1.71, mean t² 1.20, largest 3.2 | z = 1.03, mean t² 0.73, largest 2.4 |

**C2 was a badly designed mark for `above`, and its failure stands.** Nearly empty cells there depend on rare large clusters. A small sample usually
misses them and then also understates its own error, so C2 cannot tell a right calculation from a wrong one at 6,000 continuations. All four fresh
sets of that size exceeded 1.8 too (1.87 to 3.14). An independent review agent found the same: the mark is exceeded in 34 of 40 samples of that size
drawn from a simulator whose total agrees with the calculation (that run is not committed). Two halves of the 24,000 also shared part of their deviations
(`cross_product` 0.87, which has no error of its own). What decides is the last row. The worst cell's gap of a third would have been at least 12
standard errors there, because every cell is resolved to 2.6 % or better. A smaller error would not show. That simulator takes the sources and their
weights from the same issuance, so it tests the calculation given the weights; W1 and W2 test the weights.

**A defect found on the way.** The summary first compared the maxima of L2 in text order (10 before 7) and would have said "fail". The committed test caught
it, and it was fixed. No run depended on it.

**A wrong maximum** (no mark; 6 catalogues a bed, fitted and issued with it). Expected events in the 30 days after the last day, as a multiple of
those under the true maximum: median, smallest and largest of the 6.

| Maximum too high by | `below`: ETAS-I | `below`: ETAS | `above`: ETAS-I | `above`: ETAS |
|---|---|---|---|---|
| 0.5 | 1.03 (1.03 to 1.18) | 1.01 (1.01 to 1.02) | 1.20 (1.07 to 1.45) | 1.06 (1.03 to 1.10) |
| 1.0 | 1.06 (1.05 to 1.48) | 1.02 (1.02 to 1.04) | 1.56 (1.16 to 3.06) | 1.14 (1.06 to 1.22) |
| 2.0 | 1.11 (1.07 to 2.93) | 1.03 (1.02 to 1.06) | 4.51 (1.38 to 2 million) | 1.31 (1.12 to 1.63) |

At 2.0 too high, 5 of the 6 ETAS-I laws in `above` and 1 of the 6 in `below` are supercritical, and so is 1 in `above` at 1.0. A ceiling of 1.0 would
refuse those.

**The declared maximum does not cancel in the comparison.** It moves ETAS-I more than ETAS, because it also sets how much the missed events are
thought to have triggered. With `alpha` well below `beta` the effect is usually 3 to 11 % and was once much larger; at or above `beta` it can decide the
result. Set 0.5 too low, the maximum was contradicted by an event, and refused, in 2 and 3 of the 6 catalogues. About a quarter of the events are
missed here, so these figures are not Türkiye's.

**Code versions.** W1, W2, C1 to C3, L1, L2 and the first one or two recovery catalogues ran before `main` was merged (`df77a8c`), the rest after. The merge changed the
synthetic generator. All 48 recovery catalogues are the same bytes before and after, and W2 and the first fit, run again on the merged code, gave
identical files.

**Exact checks (unit suite).**

- Unbounded ETAS and ETAS-I give the same fit and the same forecast as the code at `66da50e`, field by field, on a synthetic catalogue and on the
  committed California fixture. Simulated and calculated forecasts are both compared. The fits on the fixture stop after three iterations, to save time in CI.
- At `D = 0`, where nothing is missed, both weights are exactly 1. The first CI run found that they were not on one processor, where two library functions
  round differently, so a maximum moved the last digits of every parameter of plain ETAS. It is fixed. On the machine that made the evidence
  the weight was already exactly 1 in 200,000 random cases, so the evidence was not run again.
- Changing, adding or removing events at or after the cutoff changes no bit of a bounded fit or forecast.
- A run of the comparison from a registration to a `result.json`, with a maximum of 7.5 in both arms.

## What stays approximate

- Everything ADR-0073 lists. In particular the triggering borrowed for missed events is spread over too wide an area, and ETAS-I still has no likelihood.
- `Mc(t)` is a law declared for southern California. Its coefficients were not estimated for Türkiye.
- A hard maximum is a strong claim. ADR-0080 proposes a taper instead. ETAS-I under a taper would need the same two weights as integrals
  over that law. That is not built.

## What this does and does not do for Türkiye

From committed fits only (`reports/simulation-noise/work/913dfdf1a508/`, and the ETAS-I fit beside the drafts). At 2022-01-01 no training event was
recorded under a raised `Mc(t)`, so ETAS-I and ETAS have the same parameters, and the bounded fit follows from the stored one by
arithmetic (`etas_i_bounded_check.bounded_reading`). For plain ETAS the same holds at every cutoff.

| Maximum | 2022-01-01, **both arms**: `beta` | Branching ratio | Direct aftershocks within 30 days | 2023-01-01, plain ETAS only | 2024 to 2026, plain ETAS only |
|---|---:|---:|---:|---:|---:|
| none | 2.0895 | **1.044** | 0.567 | **1.016** | 0.804–0.811 |
| 9.5 | 2.0891 | 0.947 | 0.515 | 0.931 | 0.796–0.803 |
| 9.0 | 2.0885 | 0.923 | 0.502 | 0.909 | 0.792–0.799 |
| 8.5 | 2.0871 | 0.894 | 0.486 | 0.882 | 0.785–0.793 |
| 8.0 | 2.0834 | 0.858 | 0.466 | 0.849 | 0.776–0.784 |
| 7.8 | 2.0807 | 0.842 | 0.458 | 0.834 | 0.771–0.779 |

**It does:** let the comparison be declared with a maximum, with both arms treated alike, and bring the 2022 law of both arms below 1 for every maximum above.

**It does not:**

- **show that the run will be accepted.** The ETAS-I fits at 2023 to 2026 do not exist, with or without a maximum. Whether they converge, and stay
  below a ceiling, is unknown until they are made, and those with 2023 in their history are where the two models differ;
- **add information to the test.** The arms are identical until February 2023 enters the history, and at most 49 of 217 targets, all from one
  sequence, can carry a difference (`RELEASE_STATUS.md`). No interval or p-value is available (ADR-0082);
- **say anything about real earthquakes.** Nothing real was fitted or scored here.

## For the owner

**1. Accept or reject this ADR.**

**2. Which maximum, if any, the Türkiye comparison declares.** Nothing here chooses one. The choice affects ETAS-I more than ETAS (above), so it is
part of what is compared. Türkiye's `alpha / beta` is 0.79 at 2022-01-01, like bed `below`.

| Choice | For | Against |
|---|---|---|
| No maximum, and a ceiling above 1.044 | Uses the models as published. The mean over 30 days is still finite | The law is supercritical: over a long enough time it predicts unlimited aftershocks. Later ETAS-I fits may be higher |
| 7.8 | Smallest that the run accepts | It is the size of the February 2023 mainshock, which is in the scored period. Choosing it for that reason is the leakage ADR-0080 describes |
| 8.0 to 8.5 | Lowest branching ratios after that. The corner magnitudes ADR-0080 lists for the region's plate-boundary classes are 7.64, 8.01 and 8.46 | A corner is where rates fall off, not a maximum. A source has to be named, and dated before 2022 |
| 9.0 | Nearly the top of the region's magnitude grid (8.95). Leaves more room under 1.0 than 9.5 and assumes less than 8.5 | A grid convention, not a statement about the Earth |
| 9.5 | Weakest claim | 0.947 leaves the least room under a ceiling of 1.0 |
| Wait for the taper of ADR-0080 | No magnitude is impossible | ETAS-I does not support it yet |

A maximum below 7.8 would be refused because of an event that a forecaster in January 2022 could not have known. The refusal itself therefore tells
something about the test period. The reason for the chosen maximum should be written in the registration and use nothing later than 2021.

**3. The two ceilings.** At 1.0 the branching-ratio ceiling admits both arms at 2022 for every maximum above; a refusal at a later cutoff would
leave no result at all. A higher ceiling makes that less likely and admits laws that grow without limit. Direct aftershocks within 30 days are
0.46 to 0.52 at 2022 and up to 0.65 for plain ETAS at 2024 to 2026, so 1.0, which ADR-0077 recommends, is not close.

**4. Whether to make the later ETAS-I fits before registering.** They would show whether the run is possible. They read training data only, but they do
include February 2023, and they need the owner's yes.
