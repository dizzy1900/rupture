# ADR-0098: The Omori integral where omega is near zero

- **Status:** proposed
- **Date:** 2026-12-30 (UTC)
- **Extends:** [ADR-0091](0091-recorded-event-gradients.md) and [ADR-0078](0078-recorded-event-log-score.md). The models, the score's definition and its leakage rule are unchanged
- **Evidence:** `docs/evidence/omori_small_omega.json`

## Context

`kernels.upper_gamma(-ω, x)` is `Γ(-ω, x)`. For `ω > 0` it takes one step of the recurrence, `(Γ(1 - ω, x) - x^(-ω) e^(-x)) / (-ω)`. As `ω` falls to
zero the two terms meet and the division blows their rounding error up. ADR-0091 and ADR-0092 list this as a known flaw. The Omori normaliser, its distribution
function, its mass over an interval, both scores, their derivatives and the generator of SYNTHETIC catalogues all go through this one function.

**Measured on the old code before this plan**, with a scratch quadrature that agrees with `E1` to 1e-15 or better; largest relative error of `Γ(-ω, x)`:

| `ω` | `x` up to 0.01 | `x` = 0.5 to 3 | `x` = 100 |
|---|---|---|---|
| 1e-16 | 0.2 | 4 | 4e3 |
| 1e-12 | 1e-5 | 2e-3 | 1 |
| 1e-9 | 2e-8 | 9e-7 | 5e-4 |
| 1e-6 | 2e-11 | 2e-9 | 1e-6 |
| 1e-4 | 1e-13 | 4e-11 | 5e-9 |
| 1e-3 | 2e-14 | 1e-12 | 1e-10 |

So the flaw is wider than the two ADRs say: `x` is `c / τ` in the normaliser, and they looked at small `x` only. Below zero there is a second, much smaller hole:
`Γ(a, x)` for tiny `a > 0` is `gammaincc · Γ(a)`, and `gammaincc` underflows. At `ω` = -1e-300 and `x` = 30 the answer is 0.

## Declared before the code

**Reference.** `Γ(-ω, x) = ∫ exp(-ω y - e^y) dy` from `ln x`, by 30-point Gauss-Legendre panels at 40 digits in `mpmath` (in the lock file already). Every term is positive, so
nothing cancels at any `ω`. It is checked against `E1` at `ω` = 0 and, at `ω` = ±1e-3, ±0.1 and ±0.5, against `mpmath`'s own `gammainc`: within 1e-14. It shares no code with the engine.

**Region.** `(0, 1e-4)` is the region to repair. `ω` = 1e-4 is the switch: the smallest positive `ω` of any committed fit is 2.5e-4, so no committed number lies in the region.

**Grid.** `ω`: 0; and with both signs 1e-300, 1e-200, 1e-100, 1e-50, 1e-30, 1e-20, 1e-18, 1e-17, 3e-17, 1e-16, 3e-16, 1e-15, 1e-14, ... , 1e-6 by decades, 1e-5, 3e-5, 9.9e-5, the switch and its neighbour below, 1.01e-4,
3e-4, 1e-3, 1e-2, 0.1, 0.5 and 0.89; also 0.98. `c`: 1e-8, 1e-5, 1e-3, 1e-2, 0.1, 1, 10 and 100 days. `τ`: 1, 10, 100, 1e3, 1e4, 1e6 and 1e8 days. That is the box of a fit (ADR-0091).

**Marks**, worst case over the grid. "Region" is `|ω| < 1e-4`, zero included. "Outside" is code this work does not touch, so its marks only say what is left there.

| Quantity | Region | Outside, `c / τ` ≤ 1 | Outside, all |
|---|---|---|---|
| normaliser, relative | 1e-11 | 1e-9 | 1e-7 |
| `omori_cdf`, absolute; `u` of 0 and 1e-6 to 1e5 days | 1e-11 | 1e-9 | 1e-7 |
| `omori_mass`, relative; intervals from 0, 1e-3, 1, 100 and 1e4 days, `1e-9` to 1e4 times `a + c` long, `(a + c) / τ` ≤ 100 | 1e-9 | 1e-7, `(a + c) / τ` ≤ 1 | reported |
| `d ln I / dω`, `/ d ln c`, `/ d ln τ`, direct (`normaliser_slopes`), absolute | 1e-9 | reported | reported |
| the same in `ω` from the mixture (`omori_slopes`), absolute | 1e-7 or a refusal | the same | the same |

A refusal by the mixture's own check is counted and reported. It must not be more frequent in the region than at `ω` = 0.

**Continuity.** From one side of the switch to the other, and from -1e-300 to 0 to 1e-300, the normaliser (relative) and `omori_cdf` (absolute) move by at most the sum of the marks of the two sides.

**Bits.** The engine of `main` at `0a039fb` is loaded from git, as in ADR-0092. On the grid, for `ω` ≤ 0 and `ω` ≥ 1e-4, `upper_gamma`, the normaliser, the distribution function, the mass and the derivatives have the
same bits, except where `gammaincc` underflows (`ω` in (-1e-100, 0)). The scores of E0 and E1 by both methods, their derivatives and the generator's draws have the same bits at `ω` of -0.3, 0, 1e-4 and 0.1.

**Derivative of the score across zero** (SYNTHETIC), by ADR-0091's rule and its catalogue: central differences of the exact pass, at `ω` of -3e-5, -1e-12, 0, 1e-16, 1e-12, 1e-9, 3e-5 and 1e-4, E1, every parameter: 1e-6 at the best step. Its steps cross zero and the switch.

**An optimiser through zero** (SYNTHETIC). Four catalogues of 2,100 days drawn from E0 at the generator's parameters with `ω` = 0. Four L-BFGS starts each, displaced as in ADR-0091 except in `ω`, which starts at -0.3, +0.3, 1e-16 and 1e-10.

- All 16 converge, none on the box, and each ends within 0.01 nats of the best of its catalogue.
- On every catalogue at least one path evaluates `ω` on both sides of zero.
- Along `ω` through each optimum, the others held in a fit's coordinates, at 41 even points on [-1e-3, 1e-3] and at the grid's `ω` inside it, the score per target departs from a polynomial of degree 5 by at most 1e-9, and its derivative in `ω` from that polynomial's by at most 1e-5.
- The old engine is walked over the same line and reported beside it.

**Elsewhere.** `etas_expected._upper_gamma` holds the same recurrence. It gets the same repair only if every committed `ω` it is used at lies outside the region. Its bits outside have to stay.
