# How ETAS-I with a declared maximum magnitude is checked, on SYNTHETIC catalogues

Committed before any of the code it judges exists. The `validate-prereg` gate ignores this folder. Nothing here reads
a real catalogue, and nothing here is a registration.

**Seen before writing this.** Thirty catalogues per bed (seed 99) were drawn to set the event counts, and one was fitted
with the *existing* unbounded ETAS-I to time it: 844 events, 10 iterations, 8.4 s. Its parameters were not looked at.
ADR-0079's evidence on the source weight in the recorded-event score was known.

## The claim under test

Magnitudes above `m0` are exponential with rate `beta` and stop at `X = m_max + dm/2 - m0`. An event is recorded if it
reaches `Mc(t)`, which stands `D` above `m_ref`. With `F(r, D) = (1 - e^{-rX}) / (e^{-rD} - e^{-rX})`, and
`F(0, D) = X / (X - D)`:

- a recorded **source** is weighted by `xi + 1 = F(beta - alpha, D)` (the formula of ADR-0089);
- a recorded **target** is weighted by `zeta + 1 = 1 / P(recorded) = F(beta, D)`, which ADR-0089 does not mention;
- `beta` maximises the likelihood of binned magnitudes cut off at `Mc(t)` below and at the maximum above.

## Beds

The generator is `rupture.scoring.recorded_event.synthetic`, which shares no code with the `etas` package. `m_ref` 3.0,
bins of 0.1, `beta = ln 10`, 1,500 days of which 100 auxiliary, a 4 by 4 degree square, the harsh curve of ADR-0073
(offset 2.0, decay 0.75). `log10_mu` -5.8, `rho` = `gamma` = 1, `log10_d` -1, `log10_c` -2, `omega` 0.1, `log10_tau` 2.5,
`k0` set for a branching ratio of 0.6 under the bed's own maximum.

| Bed | alpha / beta | True maximum | X | Missed |
|---|---|---|---|---|
| `below` | 0.79, Türkiye's | 6.5 | 3.6 | about 23 % |
| `above` | 1.10 | 6.0 | 3.1 | about 28 % |

*Corrected before any run:* X was first written 3.55 and 3.05. By its own definition above it is 6.5 + 0.05 - 2.95 = 3.6, and
3.1. No mark, bed or seed changed.

Seed 20270101; catalogue `i` uses `[seed, bed number, i]`.

## Rules

- **Equivalence rule** (recovery). With mean `d` and standard error `s` over catalogues: *pass* if `|d| + 2s <= tolerance`,
  *fail* if `|d| - 2s > tolerance`, otherwise *unresolved*. Unresolved is reported as unresolved, not as a pass.
- **Ratio rule** (simulation). *Pass* if within 3 standard errors of 1 and within 0.02 of 1, with a standard error of at
  most 0.0067. *Unresolved* if the standard error is larger and it is not outside both. Otherwise *fail*.

## Marks

| Mark | What | Threshold |
|---|---|---|
| W1 | Weight by brute force: draw 4,000,000 continuous magnitudes per case, and divide the total expected aftershocks of all events by those of the recorded ones and by `F`. alpha/beta 0, 0.43, 0.79, 1.00, 1.10; X 2.55 and 3.75; D 0.3, 1.0, 2.0 (30 cases; alpha = 0 is the target weight) | every `|z|` at most 3.5, every standard error at most 0.005 |
| W2 | The same in the process, where recorded events set the threshold for the next: 2,000 catalogues a bed, summed over the primary window, sources and targets with `0 < D <= 1` | ratio rule. Control: the unbounded source weight must fail in both beds. `D > 1` is reported, not judged |
| R1 | Recovery, 24 catalogues a bed. Fits: `oracle` (every event, plain ETAS with the maximum), `bounded` (recorded events, ETAS-I with the maximum), `unbounded` (recorded events, ETAS-I as it is), `plain` (recorded events, plain ETAS with the maximum). `beta` of `bounded` relative to the truth | equivalence rule, 0.02 |
| R2 | `ln n` of `bounded` minus `ln n` of `oracle`, `n` being the branching ratio under the true maximum | equivalence rule, 0.10 |
| R3 | `ln mu`, the same difference | equivalence rule, 0.10 |
| R4 | `bounded` fits that converge with no parameter at a bound | at least 22 of 24 in each bed |
| R5 | Root mean square of the R2 difference: `bounded` against `unbounded`, over catalogues where both are usable | at most 1.10 times, in each bed |
| C1 | Calculated against simulated: triggered total on the lattice, true parameters, recorded history of catalogue 0, issued one day after its largest event recorded between days 300 and 1,400, 30 days | within 3 standard errors, with a standard error of at most 1.5 % |
| C2 | The same per cell, over cells with at least 20 simulated events | mean squared t at most 1.8 |
| C3 | Control: the total calculated with the unbounded source weights | more than 3 standard errors from the simulated one |
| L1 | Fits of catalogue 0 of `below` as the maximum goes 7, 8, 10, 12, 16, 25 | at 25, every parameter within 1e-3 of the unbounded fit's |
| L2 | Total expected count at fixed parameters, same maxima and 40 | gap to the unbounded total shrinks at every step, and is at most 1e-4 of it at 40 |

**Reported with no mark:** `unbounded` and `plain` against `oracle`; `alpha`; `oracle` against the truth (the package has no
correction for aftershocks outside the region, so `n` should come out low for every fit); and **the wrong maximum**: catalogues
0 to 5 of each bed refitted with the maximum set 0.5, 1.0 and 2.0 too high, and too low where the catalogue allows it.

**Tests in the suite, exact:** the unbounded ETAS-I and plain ETAS give the same bytes as at `66da50e`, in fit and in forecast; a
fit is refused by a model with another maximum, and so is an event above the maximum; changing, adding or removing events at or
after the cutoff changes no bit of a bounded fit, nor of a bounded forecast at its issue time.

## If something fails

It is reported as failed, here and in the ADR, and the mark stays. A defect found in the code is fixed, said so, and the whole
check is run again. ADR-0073 already warns that the package's inversion under incompleteness has not been shown to be unbiased, so R2
and R3 can fail with the weights right.

## Outcome (added after the runs; no mark was changed)

**Failed:** W1, on its standard error in 7 of 30 cases, none of them off; and C2 in `above`, 1.82 against 1.8. **Unresolved:** R1 in both beds, and
C1 in `above`. R5 in `above` passes on 3 catalogues only. Everything else passed. Follow-ups with more draws and more continuations
hold, and are reported apart.
Numbers are in [ADR-0093](../../docs/adr/0093-etas-i-declared-maximum.md) § Evidence.
