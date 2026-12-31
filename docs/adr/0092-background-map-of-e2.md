# ADR-0092 — The background map of E2 in the recorded-event score

- **Status:** proposed
- **Date:** 2026-12-30 (UTC)
- **Extends:** [ADR-0091](0091-recorded-event-gradients.md), [ADR-0088](0088-fast-recorded-event-score.md) and [ADR-0078](0078-recorded-event-log-score.md). E0 and E1 are unchanged
- **Evidence:** `docs/evidence/recorded_event_background_map.json`
- **Implements:** `docs/FORECASTER_DESIGN.md` § 4.3, the background of E2

## Context

E2 is E1 with a background that follows a map of past events, `μ(x) = μ0 [(1 − w_b)/|A| + w_b K_σ(x)]`, and with the exponent `η` on the
source weight, which ADR-0091 covers. The engine had a uniform background only. E2 is the first of the comparators that track T5 judges a new model against.

## The readings chosen

The design defines `K_σ` in one sentence: "a Gaussian kernel density over **training-period** events weighted by their background probability
under E1, normalised on `A`, leave-one-out during fitting". Where that leaves a choice, this is the reading, and why.

1. **Normalised on `A` as a whole.** `K_σ(x) = Σ_j π_j g_σ(x, x_j) / Σ_j π_j P_j(σ)`, with `P_j(σ)` the mass of kernel `j` inside the polygon.
   The words describe the density, not each kernel. ADR-0087 does the same on its cells: what falls outside
   is shared over the whole law in proportion. It treats an event near the edge as the triggering kernel does. The other reading divides each kernel by its own `P_j`.
2. **Training-period events are E1's targets in the training window**: recorded, at or above the curve, from its start up to the cutoff, strictly. These are
   the events that have a background probability under E1. § 4.2 excludes rows below the curve as targets and as sources; § 8.1 lists
   the auxiliary period apart from training.
3. **The probabilities are fixed numbers**, `π_j = μ_E1 / Λ_E1(t_j, x_j)` at E1's fitted parameters. The words are "under E1", so they do not
   move while E2 is fitted and have no derivative.
4. **Leave-one-out removes the event from both sums**, so each `K_σ^(−i)` integrates to one over `A` too. It applies to a target that is
   itself in the map, whichever call scores it. A target after the cutoff sees the whole map.
5. **The Gaussian is one in distance on the sphere**, `exp(−r²/2σ²)`, `r` the great-circle distance the engine uses everywhere. `σ` is in kilometres.
6. **Inside training the map sees later training events**, because the design smooths over the whole training period. A
   score of training rows is therefore a fit and no forecast. The engine refuses such a window unless the caller says it is a fit.

Since every map integrates to one, `w_b` and `σ` move no compensator. Their derivatives there are zero by construction.

## Declared before the code

Constants in `rupture.pipelines.recorded_event_map_check` repeat these. None is to be loosened after a run.

**The map integrates to one.** Integral over a slanted five-sided polygon, by a cubature that shares nothing with the engine's boundary integral;
`σ` of 1, 5, 20, 100, 500 and 3,000 km; events within 5 km of the edge included; the whole map and leave-one-out maps: **within 1e-6 of 1**.

**Brute force.** Pair by pair in plain Python, `ln Λ` at every target **within 1e-10**. Fast against exact: `ln Λ` at every target within
1e-9, compensator within 1e-9 per target, every derivative within 1e-7.

**Finite differences**, by ADR-0091's rule: central differences of the exact pass at steps 1e-2 to 1e-5, 1e-6 at the best step, and a 30-fold fall of
the total's error from 1e-2 to 1e-3 unless it is under 1e-8 already. Both the exact and the fast derivatives are judged. A fit moves
`logit w_b` and `ln σ` besides ADR-0091's ten numbers. Base `w_b` = 0.4 and `σ` = 20 km; edges `w_b` 1e-4 and 0.999, `σ` 1, 200 and 2,000 km.
`Λ` is linear in `w_b`, so its derivative has to equal `Λ(1) − Λ(0)` within 1e-9 relative at `w_b` = 0, 0.4 and 1.

**Refused.** Each of the two derivatives times 1.001; the one in `σ` without the normaliser's part; the one in `w_b` with the event's own kernel left in. A map
holding an event at or after its cutoff is refused when it is built, and the look-ahead check has to find one that got past.

**Limits.** At `w_b` = 0 every rate, compensator and derivative of ADR-0091's ten has E1's bits. At `σ` of 1e4, 1e5 and 1e6 km the largest
`|ln Λ_E2 − ln Λ_E1|` falls at least 50-fold a decade and is below 1e-6 at the last.

**No look-ahead, bit for bit.** The whole recipe (E1's pass, the map, E2's pass) is redone each time. (a) 200 instants after the cutoff: rows after them deleted, altered or
appended. (b) 40 times: every row from the cutoff on deleted, altered or joined by others. No value before the change may move, derivatives included.

**E0 and E1** scores, by both methods, and their derivatives keep the bits they had at `f3f587a`.

**Recovery (SYNTHETIC).** 12 catalogues an arm, in the 4° box of `synthetic.default_setup`, hard thinning, drawn from the model's own
intensity with `η` = 0.7. The clustered background is 60 % Gaussian of 10 km about 12 random centres and 40 % uniform.

| Arm | Background | Fit | Marks |
|---|---|---|---|
| `known` | days 0 to 800 clustered; map from days 100 to 800, E1 at the truth; days 800 to 2,800 drawn from E2 with that map, `w_b` 0.6, `σ` 15 km | all 12 on days 800 to 2,800, 3 starts displaced as in ADR-0091 and ±1 in `logit w_b`, ±0.7 in `ln σ` | ADR-0091's: 90 % of starts succeed; best score at least the truth's; every mean error within 4 standard errors |
| `own` | clustered throughout | the design's recipe: E1 on days 100 to 2,100, map, then E2 on the same days with leave-one-out, from E1's optimum, 2 starts | mean `w_b` error within 0.1 and mean `ln σ` error within 0.25 of the oracle's; 90 % of starts succeed |
| `uniform` | uniform throughout | as `own` | E2's best is not more than 0.01 nats below E1's. The rest is reported without a mark |

- *Oracle*: no `σ` is "true" where a map is smoothed from the events themselves. The oracle is the `(w_b, σ)` whose map is closest to the true background density, by
  the integral of `f ln[(1 − w_b)/|A| + w_b K_σ]` over the region, `f` the truth.
- The box is ADR-0091's, with `logit w_b` in [−12, 12] and `σ` in [0.1, 1e4] km. Ending on it is a failure in `known` and `own`. In `uniform` it is an answer.
- `own` and `uniform` also report E2's gain over E1 per target on days 2,100 to 2,800, not used in the fit.

**Cost**, SCEDC_20 before 1998-01-01, E2 at declared parameters, `w_b` 0.5 and `σ` 20 km, fast: **under 120 s** of processor time and 8 GB for a pass, and
**at most twice that pass** with all twelve derivatives. No score or derivative of real rows is printed.

### Changed before the judged run, after trial fits and a review

No mark or tolerance above changed. An earlier version had fitted seven catalogues, of which three were looked at: two of `own` and one of `known`. The judged run draws **new
catalogues** from another random stream, so none of them had been seen.

1. **A failure rule of the code was relaxed.** As first committed (`7d0f12a`) the code failed every start of a catalogue whose E1 ended on its box; the text above did
   not say what happens then. On a clustered background E1 is the wrong model, and its `τ` ran to the edge, 1e8 days. That is still E1's maximum, so the
   recipe now goes on from it. Only that one ending is let through; how often it happens is reported.
2. **A start was added and is judged by nothing.** From such an E1, E2 keeps the endless `τ` and ended 11 and 4 nats below its best score. The two declared starts
   differ in `w_b` and `σ` only, so they agree with each other and the 90 % mark cannot see it. Where E1's `τ` exceeds the length of the fitting
   window, the first declared start is repeated with `τ` at 365 days and reported beside the others.
3. **A departure from the design was corrected.** The first version fitted E1 with `η` free. The design's E1 has `η` = 1 and frees it with the map, for E2. The
   run was stopped, and all three arms start again.

Two choices the text above left out: E1 is started once, from the true parameters; and E2's starts are displaced about `w_b` 0.5 and `σ` 15 km, which is not far from the
answer. The linearity check takes `Λ(1) − Λ(0)` with aftershocks switched off, since they are the same at both ends and swamp the difference; with them in, its rounding
is 1.6e-9, over the limit of 1e-9. This revision was made after seeing that miss.

## Decision

1. `BackgroundMap` holds the events, their weights and the cutoff, and refuses an event at or after it. `SmoothedBackground` adds `w_b` and `σ`;
   `strengthened_etas_i` makes E2; `training_map` makes the map from an E1 pass. All are in `rupture.scoring.recorded_event`.
2. `score_with_slopes` returns E2's twelve derivatives, by the exact and the fast method. The exact method had none before, and E0 and E1 gain them too. Its compensator derivatives
   come from direct quadrature, for small catalogues only.
3. No fit or score of real rows, and no change to the design's decisions.

## Evidence

The SYNTHETIC checks and the timings ran at `af72976`; the evidence file does not record that itself. **Every declared mark is met but one, which is met only in a revised
form**: the derivative in `w_b` against `Λ(1) − Λ(0)`. As declared it misses, 1.6e-9 against 1e-9, by rounding in the reference and not in the derivative.

| Check | Result | Limit |
|---|---|---|
| Integral over the region, `σ` 1 km | 2.0e-7 from 1, set by the check's own cubature | 1e-6 |
| The same, `σ` 5 to 3,000 km; 16 of 40 events within 5 km of the edge | at most 5e-13 | 1e-6 |
| Brute force, `ln Λ` at 137 targets, 82 of them in the map | 2.4e-13 | 1e-10 |
| Fast against exact: `ln Λ`; compensator per target; derivatives | 1.8e-15; 3.5e-14; 8.9e-13 | 1e-9; 1e-9; 1e-7 |
| Finite differences, 6 points by 2 methods: `ln Λ`; total; compensator; kernel mass | 4.6e-09; 1.5e-10; 8.8e-12; 1.2e-10 | 1e-6 |
| Wrong derivatives refused | 4 of 4, by each method | all |
| `Λ` linear in `w_b`, as declared | **1.6e-9, missed** | 1e-9 |
| The same with aftershocks switched off | 1.2e-14 | 1e-9 |
| `w_b` = 0 against E1 | no bit differs | none |
| `σ` of 1e4, 1e5, 1e6 km against E1 | 1.2e-4, 1.2e-6, 1.2e-8 | 50-fold a decade, 1e-6 at the last |
| Rows after 200 instants past the cutoff changed | 0 of 10,868 rates; no compensator or derivative | none |
| Rows from the cutoff on changed, 40 times | 0 of 90,880 values | none |
| A map running past the cutoff | found: 1,076 of 1,076 rates differ | found |

**E0 and E1**: a test loads the engine as it stood at `f3f587a` from git and compares the scores by both methods, the fast derivatives and the generator's draws, bit for bit.

**Recovery, `known`**: 36 of 36 starts succeeded, and all 12 best scores were at least the truth's. Errors are fitted minus true:

| Parameter | Bias | Scatter | In standard errors |
|---|---|---|---|
| `alpha` | +0.001 | 0.072 | +0.0 |
| `eta` | −0.072 | 0.160 | −1.6 |
| `gamma` | +0.046 | 0.115 | +1.4 |
| `ln_c` | −0.043 | 0.249 | −0.6 |
| `ln_d` | −0.051 | 0.126 | −1.4 |
| `ln_kappa0` | +0.031 | 0.050 | +2.2 |
| `ln_mu` | −0.021 | 0.022 | −3.4 |
| `ln_rho` | −0.017 | 0.079 | −0.7 |
| `ln_sigma` | +0.005 | 0.062 | +0.3 |
| `ln_tau` | +0.111 | 0.333 | +1.2 |
| `logit_omega` | +0.005 | 0.058 | +0.3 |
| `logit_w_b` | −0.043 | 0.169 | −0.9 |

`ln_mu` is off by 3.4 standard errors, inside the declared 4 but not comfortably: 2 % low. ADR-0091 saw −3.1 for E0. A small-sample
bias of the estimator is likely and was not separated from chance.

**Recovery, `own`**, the design's recipe on a clustered background: 24 of 24 starts succeeded. `w_b` averages 0.863 against the oracle's 0.873 (error −0.010 ± 0.010), `σ` 9.6 km
against 9.0 (error in `ln σ` +0.068 ± 0.022); the marks are 0.1 and 0.25. Held out, E2 gains 0.210 ± 0.012 nats per target over E1.

**That pass hides a failure of the recipe.** E1 lost its taper (`τ` on the edge of the box) on 9 of 12 catalogues, and had it longer than the fitting window on 11. On all 11, E2 started again
with `τ` at 365 days ended **1.3 to 12.9 nats higher** than from E1's optimum. The declared starts agree with each other at the lower point. `w_b` and `σ` hardly
move (mean errors −0.008 and +0.061), but the aftershock parameters do: the mean error of `ln κ0` falls from +0.20 to +0.03 and of `logit ω` from +0.07 to −0.02.

**A better start does not remove every bias.** With it these mean errors remain, and three would fail the 4 standard errors asked of `known`; no mark covers them here:

| Parameter | Mean error, declared starts | In standard errors | With the reset | In standard errors |
|---|---|---|---|---|
| `ln_rho` | −0.149 | −6.2 | −0.149 | −6.4 |
| `ln_d` | −0.190 | −4.7 | −0.194 | −5.0 |
| `ln_tau` | +11.6 | +11.1 | +0.568 | +4.2 |
| `ln_c` | +0.160 | +3.8 | −0.152 | −2.9 |

`known`, where the map is the true one, shows no such bias. So a smoothed map standing in for the true background is a likely cause, which was not tested.

**Where the background is truly uniform**, E2 is never below E1, which was the only mark, and does not find that the map is useless. `w_b` averages 0.21 and runs from 0.00002 to 1.0; `σ` averages (in logarithm) 188 km and
reached its edge on two catalogues. E2 gains 3.6 nats in the fit (0.3 to 10.1) for three more parameters, one of them `η`, whose true value is 0.7 while E1 holds it at 1. Held
out it gains −0.0004 ± 0.0011 nats per target: nothing. 22 of 24 starts reached the best score; the other two ended 0.8 and 0.02 nats below. A fitted `w_b` of 0.2 is therefore no evidence of a clustered background.

## Cost

SCEDC_20 before 1998: 73,776 rows, 59,035 map events. One thread on a shared, busy Mac mini M4, load 7 to 11, `w_b` 0.5, `σ` 20 km, no score printed.

| E2 pass, processor time | Without | With all twelve | Ratio |
|---|---|---|---|
| First pair | 86.4 s | 100.1 s | 1.16 |
| Second pair | 89.9 s | 126.8 s | 1.41 |

The slowest with derivatives over the fastest without is 1.47, against a limit of 2. Peak memory 0.51 GB. The map takes about 33 s of a pass: 20 s for 1.74e9 pairs and 13 s for
the masses inside the polygon. Making the map takes one E1 pass first, 49 to 54 s. Design §§ 9 and 11 are re-costed from this.

## Consequences

A protocol for a first fit of real rows has to settle three things that this work found and did not decide:

1. **E2 needs more than E1's optimum as a start.** At least one start should reset `τ`, and starts should differ in every parameter. That finds a better score;
   the aftershock parameters stay biased by the amounts above, so they are not to be read as physical values.
2. **`σ` needs a floor tied to location precision.** Two events at the same recorded epicentre, common where coordinates are rounded, see each other at distance zero. As `σ` goes to 0 their
   leave-one-out density grows without limit, and the score with it. This is an argument, not a run: the synthetic places are never equal.
3. **A fitted `w_b` is judged held out**, against E1 with `η` free, not by its size.

## Limits

- Everything about accuracy and recovery is SYNTHETIC, on catalogues of 1,090 to 1,650 targets in a 4° box. How many passes a fit of real rows takes is unmeasured; here the median was 35 to 45.
- **Scores inside training are fits.** The map there holds later events, so E2's in-sample gain over E1 is no forecast skill.
- The integral at `σ` = 1 km is verified only as far as the check's cubature reaches, 2e-7.
- The reviewer found the exact method's compensator derivatives wrong by up to 3e-4 where `c` is about 100 times `τ`. They are repaired and tested there.
- `omori_normaliser` still loses digits for `ω` near 0 (ADR-0091, Limits), and both methods share it. *Repaired 2026-12-31 by [ADR-0098](0098-omori-integral-at-small-omega.md).*

## Alternatives considered

- **Each kernel divided by its own mass inside `A`.** Also integrates to one. It gives an event near the edge full weight on less ground, and differs from the triggering kernel's treatment.
- **Refitting the weights with E2, as the package's own inversion does.** The design says "under E1"; it would also give the weights derivatives.
- **Cutting the sum at a few `σ`.** The fast sum skips blocks beyond 10 `σ` only, where a term is below 2e-22 of its peak, so nothing measurable is lost.
