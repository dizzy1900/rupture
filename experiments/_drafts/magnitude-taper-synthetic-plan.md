# How the tapered magnitude law is checked, on SYNTHETIC catalogues

Committed before any of the code it judges exists. The `validate-prereg` gate ignores this folder. Nothing here reads a real
catalogue, nothing real is fitted or scored, and nothing here is a registration.

**Seen before writing this.** The code for the unbounded and the hard-maximum law; ADR-0080's arithmetic; and the review of
2026-12-31, whose trial draw from a table took about 160 ns and whose temporal sums put the effect of the taper on background descendants at
−12 % (Türkiye 2022) and −0.7 % (Nepal 2022) in 30 days. No code for the tapered law in either program has been written or run.

## The claim under test

Magnitudes of simulated events are `m0 + x` with `P(X > x) = exp(−βx) Σ_c w_c exp(ε_c (1 − 10^(1.5x)))`, `ε_c = 10^(1.5 (m0 − corner_c))`:
the law of `rupture.domain.magnitude_law`, as ADR-0080 proposes it.

- **Calculation** (ADR-0077): with `f` the density of `X`, `n = κ0 ∫ e^{αx} f(x) dx` and `Z(p) = κ0 ∫ e^{αx} f(x) ν̂_x(p) dx`. Nothing else in it
  depends on the magnitudes of simulated events, except the split of the counts over magnitude bins.
- **Batched simulator** (ADR-0083): the one uniform that gives an event its magnitude is put through the inverse of the tapered law.
- `α ≥ β` is allowed, because every moment is finite.

## Beds

Rounded published kernels from `rupture.pipelines.etas_batch_check`; its region, histories and seed of the histories.

| Bed | Kernel | Corners | Why |
|---|---|---|---|
| `turkiye` | `STRIKE_SLIP` | ADR-0080's primary law for `turkiye-eaf`, a mixture of three | the case in use |
| `nepal` | `THRUST` | ADR-0080's primary law for `nepal-himalaya`, 8.46 | the case in use |
| `low` | `STRIKE_SLIP` | half at 6.5, half at 7.5 | the taper acts within reach of the samples |
| `above` | `STRIKE_SLIP` with `a` raised to `α = 1.10 β`, `k0` set for a branching ratio of 0.6 | 6.5 | no unbounded twin exists |

Problems: `sequence` (magnitude 7.8 half a day before, 7 days) for `turkiye`, `low` and `above`; `quiet month` for `nepal`.

## Seeds

Simulations 2027010101. Draws 2027010102. Power of the controls 2027010201 to 2027010220. Seeds 1 and 2 are for pilots, which may set
run time and nothing else. Each judged run is made once.

## Marks

`p` is two-sided and the limit is ADR-0083's, 1e-4.

| Mark | What | Passes if |
|---|---|---|
| U1 | The unbounded law and the hard maximum: 42 forecasts of the committed fixture, before and after | every field equal but `created_at`, rates bit for bit |
| U2 | The same for the simulator: events and problem fingerprints of `sequence`, `quiet month` and one smoothed background, hard maximum; `sequence` unbounded | same bytes |
| L1 | Calculation with one corner at 60, `STRIKE_SLIP` and `THRUST`, against the unbounded one, 30 days | `n`, `n_H`, `M` and the whole-plane totals within 1e-9; every cell within 1e-6 |
| L2 | The gap in the lattice total as the corner goes 8, 9, 10, 12, 16 | shrinks at every step |
| L3 | Simulator with the corner at 30 against the unbounded one, same seed, 20,000 catalogues of `sequence` | the same events in the same cells, magnitudes within 1e-9 |
| I1 | `n` under the primary law, ten published fits, against the closed form of ADR-0080 with the incomplete gamma function | within 1e-8; and ADR-0080's table for the 2022 fits to its four decimals |
| I2 | Every later generation, cell by cell, one source, against the inversion at real frequencies of the ADR-0077 suite with its own magnitude quadrature, four beds | largest cell difference 1e-4, that test's mark |
| N1 | ADR-0077's own checks, four beds: time mesh, inversion, change of the total and of the largest cell under refinement | each at most 1e-4 (`rtol`), and the inversion at most 1e-8 |
| S1 | Simulated against calculated mean counts, as ADR-0083's check `expected` does it: direct offspring, the rest, five blocks of cells, all. 300,000 catalogues a `sequence`, 2,000,000 `quiet month` | all 32 at `p ≥ 1e-4` |
| S2 | Controls for S1: the calculation with the unbounded law (`turkiye`, `nepal`, `low`), and with a hard maximum at the largest corner (`low`) | each rejected by at least one of its eight |
| S3 | Smoothed background parents, by ADR-0087's comparison, sloping edge, corners of `low`, 400,000 catalogues | its limits: total and groups 4.33, mean squared t of dense cells 1.3, its limit for the largest cell |
| D1 | The inverse law at 2,000 uniforms, the smallest and largest possible included, against root finding | within 1e-9 magnitude units, four beds |
| D2 | 20,000,000 draws from the keyed stream, chi-square in bins that expect at least 25 | `p ≥ 1e-4`, four beds |
| D3 | Controls for D2, 20 seeds each: the unbounded law; every corner 0.1 higher; the largest corner alone (`turkiye`, `low`) | each rejected for at least 19 of 20 seeds |
| D4 | The same seed with batches of 7, 1,000 and 10,000, with at most 1,000 live events, and starting at catalogue 5,000 | the same bytes |

**Reported with no mark:** time per draw, per simulated catalogue and per calculation, against the hard maximum and the unbounded law; and the
effect of the taper on expected counts for the ten published fits with SYNTHETIC histories.

**Tests in the suite:** ETAS-I and any source weight other than 1 are refused under a taper, in both programs; so is a taper together with a hard
maximum, a corner at or below `m0`, and a simulated forecast by the package; the default of `rupture forecast issue` is unchanged.

*Corrected before any code or run:* L1 first put the corner at 30. A corner `C` changes `n` by about `e^{−(β−α)(C−m0)}`, which for
`STRIKE_SLIP` at 30 is 1e-5, so a right calculation would have failed. At 60 it is below 1e-10. No limit, bed or seed changed.

## If something fails

It is reported as failed, here and in ADR-0100, and the mark stays. A defect found in the code is fixed, said so, and every mark it could touch is run
again. A follow-up with other seeds or sizes is reported apart and replaces no verdict.

## What happened, 2026-12-31

Added after the runs; nothing above was changed. Results are in ADR-0100.

- **I2 failed at its first run**, on all four beds, by 41 to 82 % in the largest cell. The fault was in the check: its reference used cells 0.04
  degrees away from those the calculation was given. It was corrected and passed at the unchanged limit.
- **D3 was first run without one of its controls**, the unbounded law on `above`. An independent reviewer noticed. It was then run at the
  declared size and seeds.
- After that review the code changed in what it refuses, records and names. The table that magnitudes are drawn from is the same byte for byte, U1 and U2
  were run again, and the other marks stand on the runs made before.
