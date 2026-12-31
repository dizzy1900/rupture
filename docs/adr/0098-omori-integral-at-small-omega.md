# ADR-0098: The Omori integral where omega is near zero

- **Status:** proposed
- **Date:** 2026-12-31 (UTC)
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

## Decision

1. **For `0 < ω < 1e-4`, `upper_gamma` no longer divides by `ω`.** `Γ(a, x)` is entire in `a`, and nothing cancels at `a` ≥ 0. The value at `a = -ω` is the polynomial through
   `a` = 0, `ω`, 2`ω`, 3`ω` and 4`ω`, taken one step further. Its error is `ω^5` times a mean of `ln(t)^5`: under 1e-12 in the box of a fit.
2. **For `|ω|` under 1e-100, `E1(x)` replaces a product that has underflowed.** It is the same number there.
3. Everything else in the engine calls this function or its results, so nothing else needed the repair.
4. **A fit no longer rounds `|ω| < 1e-9` to 0** (ADR-0091, decision 4). That rule only hid the flaw. The fit's own coordinate still moves `ω` in steps of about 2e-16, so it reaches 2e-16 and not 0 itself.
5. `etas_expected._upper_gamma`, the calculated counts, gets the same repair.

**What changes bits:** `ω` in (0, 1e-4); `ω` in (-1e-100, 0) where `gammaincc` underflows; and, in a fit only, `|ω| < 1e-9`, because the engine is now given that `ω` and not 0. In the calculated counts, `ω` in (0, 1e-4) only.

## Declared before the code

*This section is as committed in `7359673`, before the code. One sentence of it is wrong: see "Published numbers".*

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

## Evidence

Checks ran at `58e9a16`, one thread each. **Every mark in the region is met. One mark outside it failed.**

| Worst over the grid | Region | Mark | Outside, `c / τ` ≤ 1 | Mark | Outside, all | Mark |
|---|---|---|---|---|---|---|
| normaliser | 1.3e-12 | 1e-11 | 4.5e-12 | 1e-9 | 4.5e-9 | 1e-7 |
| `omori_cdf` | 1.7e-12 | 1e-11 | 9.7e-12 | 1e-9 | 1.0e-8 | 1e-7 |
| `omori_mass` | 1.2e-10 | 1e-9 | **2.9, failed** | 1e-7 | 4.1e-7 | none |
| derivatives of `ln I`, direct | 9.9e-11 | 1e-9 | 2.3e-11 | none | 4.5e-7 | none |
| the one in `ω`, mixture | 2.3e-11 | 1e-7 | 1.7e-10 | 1e-7 | 2.1e-8 | 1e-7 |

- **The failed mark** is at `ω` = -0.89, `c` = 1e-8 and `τ` = 1e8 days, in code this work does not touch. For a strongly negative `ω` nearly all aftershocks come late, so an early interval holds a tiny share (5e-17 there), and the
  difference of two numbers near 1 cannot resolve it. In a probe of 16 combinations of `ω` from -0.1 to -0.89 with `c` and `τ`, the absolute error stayed under 5e-15 of all aftershocks. That is harmless in a compensator, so it is reported and left.
- **Continuity.** At the switch the normaliser moves by 4.5e-12 where `c ≤ τ` and 4.5e-9 elsewhere; `omori_cdf` by 9.1e-12 and 8.7e-9. At zero neither moves by more than 1.3e-12. The mixture refused no point.
- **Bits.** A unit test finds no difference from `0a039fb` in the kernels, both scores, their derivatives or the generator, on the declared grid.
- **The score's derivative**, SYNTHETIC: all 8 points pass. Worst error 1.9e-9 (`ln Λ`, at 1e-4) against 1e-6.
- **Fits**, SYNTHETIC, true `ω` = 0, 1,558 to 1,698 targets: 16 of 16 converged, none on the box, within 2e-8 nats of each other on each catalogue. 13 of the 16 paths evaluated both signs of `ω`. Along `ω` the score
  leaves its polynomial by at most 2.5e-14 nats per target, and the derivative by 2.1e-10.

**The fits do not show that the repair was needed.** The old engine passes them too, with its rounding of `|ω| < 1e-9`. With that rule switched off (one catalogue, not declared), the start at 1e-16 is refused at its first evaluation, and along the line the old
engine fails at 17 of 97 points: every positive `ω` tried up to 1e-10. So the old fast pass stopped rather than drifted, thanks to the mixture's check of itself. The exact pass has no such check.

**The old engine in the region**, over the same box:

| `ω` | normaliser | `omori_cdf` | mixtures refused, of 56 |
|---|---|---|---|
| 1e-16 | not positive somewhere: it stops | | |
| 1e-12 | 0.95 | 0.47 | 56 |
| 1e-9 | 5e-4 | 8e-4 | 10 |
| 1e-7 | 5e-6 | 5e-6 | 1 |
| 1e-5 | 4e-9 | 1e-7 | 0 |

## Published numbers

**No committed fit has an `ω` in the region**, by a scan of every tracked JSON, YAML, CSV and Parquet file. The smallest positive one is 2.5e-4, in a SYNTHETIC recovery.

**One published check did reach into it**, which the declaration above denies. ADR-0091 took finite differences around `ω` = 0, and its two smallest steps land at 4.7e-5 and 4.7e-6. Its worst error in
`ln Λ`, 3.2e-9 at `ω` = 0, was mostly this flaw: the repaired engine gives 3.9e-10. The limit was 1e-6, so its conclusion stands. Its evidence file is kept as the record of that run. No score, forecast or fit that was published changes.

## The same recurrence elsewhere

- **Calculated counts** (`etas_expected`): the same weakness, now repaired. At one set of parameters the branching ratio was off by 16 % at `ω` = 1e-16, 1.7e-5 at 1e-12 and 6e-9 at 1e-9.
- **The batched simulator**: not affected. It uses `expm1` and `log1p`, and is right to 2e-15 down to 1e-300.
- **The pinned `etas` package**: `upper_gamma_ext` has the flaw, and `etas_objective`, `etas_taper`, `simulation_noise` and `etas_batch_check` call it. So does every plain ETAS fit. It is third-party code behind published fits and is left alone.
  It is off by 6e-9 at `ω` = 1e-9 for `x` = 1e-8, and by 5e-4 for `x` = 100.

## Limits

- Accuracy just outside the region is the old one: up to 5e-9 in the normaliser at `ω` = 1e-4 and `c / τ` = 100, and 5e-12 where `c ≤ τ`.
- Beyond `x` of about 600, where `Γ(-ω, x)` is below 1e-260, the extrapolated value can be wrong by a factor of 11. The old one was wrong by far more. `omori_cdf` cannot see it.
- `etas_expected` still underflows for `ω` in about (-1e-260, 0), and the batched simulator is rough for `ω` below 1e-308. No fit gets there.
- The checks through a fit's coordinate, those of the derivative and the starts, run at the nearest `ω` it can express: 2.2e-16 for 0 and for 1e-16, and just under 1e-4 for 1e-4. The evidence file records each. The walk along `ω` uses exact values.

## Changed after a review

A reviewer who did not write the code recounted the values with a different reference on 6,423 random parameter sets and found all inside the marks. The review found the published check above; that the walk had used rounded values of `ω`, so it was
run again with exact ones; and that the check at the switch allowed 1e-7 where `c ≤ τ`, when the declared sum is 1e-9. It is now judged by that, and passes. No mark was loosened.

## Alternatives considered

- **A series for small `x` and a continued fraction for large `x`.** The textbook way. It needs both branches, a switch in `x` and a series for `ln Γ(1 + a)`, for no accuracy that matters here.
- **Taking a small `ω` as 0.** Wrong by about `ω` times the mean of `|ln t|`: up to about 2e-3 at 1e-4, and it makes a flat step in the score.
- **A switch at 1e-3 or higher.** More accurate just outside, but a committed fit at 2.5e-4 would change bits.
