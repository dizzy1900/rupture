# ADR-0091 — Analytic derivatives of the recorded-event score

- **Status:** proposed
- **Date:** 2026-12-30 (UTC)
- **Extends:** [ADR-0088](0088-fast-recorded-event-score.md), the fast pass, and through it [ADR-0078](0078-recorded-event-log-score.md). The score, its domain, its models and its leakage rule are unchanged

**This commit holds the declaration only. No derivative has been written and nothing has been measured.**

## Declared before the code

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
