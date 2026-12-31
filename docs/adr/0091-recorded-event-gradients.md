# ADR-0091 — Analytic derivatives of the recorded-event score

- **Status:** proposed
- **Date:** 2026-12-30 (UTC)
- **Extends:** [ADR-0088](0088-fast-recorded-event-score.md), the fast pass, and through it [ADR-0078](0078-recorded-event-log-score.md). The score, its domain, its models and its leakage rule are unchanged

- **Evidence:** `docs/evidence/recorded_event_gradients.json`

## In short

- The fast pass can return the derivative of the score in all nine parameters and in the exponent `η` of the source weight. **One pass with all ten
  costs 1.41 to 1.44 times one without** for E1 on SCEDC_20 before 1998 (63 to 64 s against 44 s of processor time), and 1.70 times for E0.
  The declared limit was 2.
- On SYNTHETIC catalogues they agree with central differences of the exact pass to about 1e-8 or better, at 20 points, and no later row moves a bit of them.
- On SYNTHETIC catalogues drawn from the fitted model, **72 of 72 L-BFGS fits converged**, in 28 to 31 passes at the median, and no parameter's mean
  error reached the declared 4 standard errors. The closest was E0's background rate, at 3.1.
- **No model was fitted to real rows**, and no score or derivative of them was printed or kept. The old scores have the same bits as before.

## Context

A fit of nine parameters by finite differences needs ten passes for each derivative one-sided and 18 central. Track T5 plans hundreds of fits
(`docs/FORECASTER_DESIGN.md` §§ 9 and 11).

## Decision

1. `rupture.scoring.recorded_event.gradient.score_with_slopes` returns the fast pass's own table and its derivatives. `negative_score_per_target` is the
   form a minimiser takes. The pairs are the same; each derivative is one more factor per pair, with no further logarithm or exponential.
2. The compensator's derivatives come from the same sweep, at every level. In `c` and `ω` the mixture's weights are differentiated; in `τ` a second
   state holds each mode's first moment. The kernel mass's are the same boundary integral of another radial function.
3. **The mixture's derivatives check themselves**, as the mixture does: compared with the density's own at 256 delays, and refused beyond 1e-7.
4. A fit takes `ω` within 1e-9 of zero as exactly 0 (see Limits). This was added after the declaration, when check 3 refused the declared edge `ω` = 0.
   *Withdrawn 2026-12-31 by [ADR-0098](0098-omori-integral-at-small-omega.md), which repairs the cause.*
5. `fit`, in the check command, refuses a catalogue not labelled SYNTHETIC. Fitting real rows is another decision.

### What is covered

| Model | Derivatives |
|---|---|
| E0 | all nine parameters |
| E1 | all nine, and `η` |
| E2 | the same ten. **Not** its background map (`w_b`, `σ`): the engine has a uniform background only. Nor the curve's `a_c`, `b_c`, which the score is not fitted by |
| E1s, a clipped weight, the exact method, package equivalence | refused with an error |
| C1 to C3, RP-ETAS-I | none; the engine has no form of them |

The space-integrated rate has no derivative either; the total score does not need it. There is no checkpoint, and no constraint on the branching ratio.

## Declared before the code

Committed in `dbd513f`, before any of the code, and unchanged since.

### Parameters and their transforms

A fit moves ten numbers `x`, each free on the whole line. Derivatives are taken in these.

| `x` | Parameter | Transform |
|---|---|---|
| `ln_mu` | background rate `μ` per day and km² | logarithm |
| `ln_kappa0` | `κ0 = k0 · (π/ρ) · d^(−ρ) · I`, expected direct aftershocks where the exponent is zero | logarithm |
| `alpha` | `α = a − ργ` | none |
| `ln_c` | `c`, days | logarithm |
| `logit_omega` | `ω` | logistic onto (−0.9, 0.99) |
| `ln_tau` | `τ`, days | logarithm |
| `ln_d` | `d`, km² | logarithm |
| `gamma` | `γ` | none |
| `ln_rho` | `ρ` | logarithm |
| `eta` | the exponent `η` on the source weight | none; held at 1 unless a fit frees it |

`I` is the Omori normaliser. The bounds on `ω` lie inside what the fast pass accepts. `κ0` and `α` replace the package's `k0` and
`a` because each kernel is then a density, whose derivative integrates to nothing.

A fit also keeps `x` in a wide box, against overflow in the line search: `c` in [1e-8, 1e2] days, `τ` in [1, 1e8] days,
`d` in [1e-6, 1e4] km², `ρ` in [0.02, 20], `α` in [−3, 8], `γ` in [−3, 5], `η` in [−3, 4], `μ` and `κ0` in [1e-12, 1e3], `logit_omega` in [−12, 12].
**A fit that ends on the box is a failure.**

### Against finite differences (SYNTHETIC)

- Central differences **of the exact pass**, not of the fast one, at steps 1e-2, 1e-3, 1e-4 and 1e-5 in `x`.
- Terms: `ln Λ` at every target; the compensator at every level; the kernel mass of every source (in `ln δ` and `ρ`); the total.
- **Tolerance 1e-6** at the best single step for that term and parameter: in `ln Λ` the worst target; in the compensator the sum over
  levels of the absolute errors, per target; in the kernel mass the worst source; in the total, per target.
- From step 1e-2 to 1e-3 the error of the total has to fall at least 30-fold, unless it is below 1e-8 at 1e-2 already.
- One parameter at a time moved to an edge: `ω` −0.85, 0 and 0.95; `c` 1e-5 and 1 day; `τ` 10 and 1e6 days; `d` 1e-3 and 100 km²;
  `ρ` 0.1, 1 and 2.5; `γ` 0 and 2; `α` 0 and 1.2 `β`; `η` 0 and 1.5. With targets at raised completeness in every case.
- Wrong derivatives have to be refused: each of the ten multiplied by 1.001, and one with the Omori normaliser's own derivative left out.

### No look-ahead

Rows at or after `t` are deleted, altered or appended at 200 instants. No bit of the derivative of `ln Λ`, or of a compensator that ends by `t`,
may change.

### Recovery (SYNTHETIC)

Two arms, each drawn from the model that is fitted, with nothing missing from its description:

- `E0`: every event recorded, nine parameters free;
- `E1`: a process drawn from E1's own intensity with `η = 0.7`, ten parameters free.

12 catalogues an arm, 2,100 days of which 100 auxiliary, three L-BFGS starts each. A start is the truth plus a uniform displacement of up to
±1 in `ln_mu`, `ln_tau`, `ln_d`; ±0.7 in `ln_kappa0`; ±0.5 in `alpha`, `gamma`, `ln_rho`, `logit_omega`, `eta`; ±1.5 in `ln_c`.

- A start **fails** if L-BFGS does not converge within 300 evaluations, it is refused by the engine, it ends on the box, or it ends more than
  0.01 nats in total below the best start of its catalogue.
- Marks: at least 90 % of the starts succeed; every catalogue's best score is at least the score at the truth; and for each parameter the
  mean error over catalogues lies within 4 of its standard errors (scatter / √n) of zero. Bias and scatter are reported for all.

### Cost

One pass with all ten derivatives on SCEDC_20 before 1998-01-01, E1, at `recorded_event_timing`'s declared parameters: **at most twice the
processor time** of a fast pass without them, run next to it on the same machine, and under 8 GB. No score or derivative of real rows is printed.
Finite differences would cost 11 passes one-sided and 20 central.

## Evidence

The SYNTHETIC checks and the timings ran at `ffee62f`.

**Finite differences**, at the generator's parameters with `ρ` = 0.7, `a` = 1.7 (so `α` = 1) and `η` = 0.7, a base point the declaration did not name; one SYNTHETIC catalogue of 146 targets, 17 of them at raised completeness. Largest error over the parameters, each at its best step; limit 1e-6:

| Point | `ln Λ`, worst target | Compensator, summed over levels, per target | Total, per target | Kernel mass, worst source |
|---|---|---|---|---|
| E0, base | 1.4e-10 | 1.3e-11 | 3.0e-11 | 1.2e-10 |
| E1, base | 1.2e-10 | 8.8e-12 | 1.0e-10 | 1.2e-10 |
| E1, worst of the 18 edges | 3.2e-9 (`ω` = 0) | 1.3e-9 (`α` = 1.2 `β`) | 1.4e-9 (`α` = 1.2 `β`) | 1.0e-8 (`ρ` = 0.1) |

All 20 points meet the rule, the 30-fold fall included. All 11 wrong derivatives were refused.

**No look-ahead**, SYNTHETIC: 200 instants on four catalogues, E0 and E1, 44,228 target comparisons and as many of compensators: no bit of a rate,
a compensator or a derivative differs. A unit test repeats it with numpy's functions made to round by position.

**The old scores**: a test loads the engine as it stood at `6a77ae0` from git and compares both methods for E0, E1 and E1s, bit for bit.

**Recovery**, SYNTHETIC, 12 catalogues an arm, 1,274 to 1,623 targets each, 68 to 463 at raised completeness. Errors are fitted minus true, best start:

| Parameter | E0 bias | E0 scatter | In standard errors | E1 bias | E1 scatter | In standard errors |
|---|---|---|---|---|---|---|
| `ln_mu` | −0.032 | 0.036 | −3.1 | −0.002 | 0.041 | −0.1 |
| `ln_kappa0` | −0.029 | 0.054 | −1.8 | +0.016 | 0.060 | +0.9 |
| `alpha` | +0.049 | 0.069 | +2.5 | −0.025 | 0.065 | −1.3 |
| `ln_c` | +0.002 | 0.315 | +0.0 | +0.065 | 0.252 | +0.9 |
| `logit_omega` | −0.005 | 0.066 | −0.3 | +0.001 | 0.054 | +0.1 |
| `ln_tau` | −0.073 | 0.281 | −0.9 | −0.019 | 0.314 | −0.2 |
| `ln_d` | +0.044 | 0.249 | +0.6 | −0.028 | 0.092 | −1.0 |
| `gamma` | +0.001 | 0.168 | +0.0 | −0.052 | 0.114 | −1.6 |
| `ln_rho` | +0.022 | 0.109 | +0.7 | −0.040 | 0.082 | −1.7 |
| `eta` | — | — | — | +0.006 | 0.257 | +0.1 |

- **Failures: none of 72 starts.** Every catalogue's three starts ended within 1e-7 nats of each other in total, and above the score at the truth.
- *Two of the 19 biases exceed 2 standard errors*: E0's `ln_mu` at −3.1 and `alpha` at +2.5. With 12 catalogues, chance gives one beyond 3.1 among 19 roughly one time in six; a
  small-sample bias of the estimator would look the same, and the two were not separated. The bias in `μ` is 3 %.
- The E1 arm is drawn from E1's own intensity, by a sampler written for this. It shows that the fit works. It does not show that E1 recovers the
  parameters of an ETAS process some of whose events were missed; that is a question about E1 and was not asked.

## Cost

One thread, rows before 1998, the Mac mini of ADR-0088, less busy than then. Processor time; the runs of a pair were made one after the other.

| SCEDC_20 pass | Without | With all ten | Ratio | Load | Peak memory, with |
|---|---|---|---|---|---|
| E1 | 44.4 s | 64.0 s | 1.44 | 6 to 7 | 0.47 GB |
| E1, again | 44.4 s | 62.9 s | 1.41 | 6 to 7 | 0.51 GB |
| E0 | 53.7 s | 91.3 s | 1.70 | 6 to 12 | 0.44 GB |

The load rose during the E0 pair, which may be why its ratio is higher. In the E1 passes the pair sum went from 14.8 to 19 ns per pair, the kernel mass from
6.9 to 8.4 s, and the compensator's derivatives added 6.9 s. Passes on the other parts of the training period are in the evidence file.
**ADR-0088's 62 to 72 s was a busier machine**; the same pass took 44 s here, so its costs and these are compared by ratio only.

## Limits

- Derivatives of real rows were computed for timing only and not checked there. Their accuracy rests on finite differences on **one SYNTHETIC catalogue of 146 targets**;
  the catalogues of about 1,500 targets tested the fits. A reviewer's separate check, with its own kernels and 76 random planar cases, found errors up to 1.2e-10; it is not in the evidence file.
- How many passes a fit of real rows needs is unmeasured. The SYNTHETIC starts lay within the declared displacement of the truth.
- **An older flaw in the engine, not repaired here.** For a positive `ω` below about 1e-9, `kernels.omori_normaliser` divides a rounding error by `ω`: it is off by
  2e-8 at 1e-9 and by up to about 20 % near 1e-16. At `ω` = 0 and below it is right. Both scores call it. Repairing it would change their bits there, which this work was
  not to do; no fit or evidence here is near it. *Repaired 2026-12-31 by [ADR-0098](0098-omori-integral-at-small-omega.md), which also found it larger than
  said here where `c / τ` is not small, and that the finite differences at `ω` = 0 above did reach it: the 3.2e-9 there becomes 3.9e-10.*

## Alternatives considered

- **Automatic differentiation.** The engine may import only `rupture.domain`, numpy, scipy and pydantic.
- **Finite differences**, one-sided: ten to eleven passes for each derivative, against 1.4 to 1.7.
- **The package's `k0` and `a`.** With them every kernel's derivative carries a normalisation term. The transforms convert.
