# ADR-0088 — A fast pass for the recorded-event score, held to the exact one

- **Status:** proposed
- **Date:** 2026-12-30 (UTC)
- **Extends:** [ADR-0078](0078-recorded-event-log-score.md). The score, its domain, its models and its leakage rule are unchanged
- **Settles:** gates S1(c) and S1(f) of `docs/FORECASTER_DESIGN.md` § 10, and S1(b) for the fast pass, **on rows before 1998-01-01**; S1(d) for the fast pass on SYNTHETIC rows
- **Evidence:** `docs/evidence/recorded_event_fast_path.json`

## In short

- One pass over SCEDC_20 rows before 1998 takes **62 to 72 s of processor time** and 0.40 GB, against limits of 120 s and
  8 GB. The exact pass took 318 s on the same busy machine.
- It is a rearrangement and not a cheaper approximation: every pair is evaluated, and on those rows it agrees
  with the exact pass to 2e-15 in every `ln Λ` and to 2e-14 nats per target in the compensator.
- The exact pass is still the default and still the reference. Its results have the same bits as before.
- No model was fitted. No score, rate or compensator of a real catalogue was printed or kept.

## Context

Track T5 fits models by evaluating this score hundreds of times. The exact pass was timed at 515 s on one Apple
M4 (ADR-0078 § Cost). Two thirds of that was the compensator, which integrates the Omori kernel of every source over
every one of 279,924 level pieces. The design expected the saving to come from lumping distant sources, but that
could touch only the pair sum, less than a quarter of the cost.

## Decision

`EngineOptions(method="fast")` selects the fast pass. `method="exact"` stays the default. The code is
`src/rupture/scoring/recorded_event/fast.py`; it needs numpy and scipy and nothing else.

1. **Time integrals by a mixture of exponentials.** With `p = 1 + ω`,

   ```
   e^{−u/τ} (u + c)^{−p} = e^{−u/τ} / Γ(p) · ∫ s^{p−1} e^{−s(u+c)} ds
   ```

   and under `s = e^y` the trapezoid rule converges geometrically in its spacing. So
   `h(u) = Σ_m w_m e^{−r_m u}` with positive weights: 0.35 is the spacing, and the sum has 159 terms at the timing
   parameters. For each term the sum over sources is one number, which decays between rows and jumps at
   each. One sweep in time order gives every piece of the compensator and every space-integrated rate.
   The cost is rows times terms where it was pieces times sources.
2. **The mixture checks itself.** Each pass compares it with the density at 513 delays from 0 to 359 years and refuses to
   run if any is off by more than 1e-7 relative. It also refuses `ω` so close to −1 that it would need more than 4,096
   terms, and any longer delay. The exact pass has no such limits.
3. **The pair sum keeps every pair.** There is no distance cut and no lumping. It takes one exponential where there
   were two, reuses its arrays, and skips the time mask for source blocks that end before the targets begin.
4. **Kernel mass on long pieces of boundary where they are far.** A piece whose middle is at least two of its
   half-lengths from the source is integrated by one Gauss–Legendre rule along the true curve; a nearer one is halved, up to
   four times; what is still near goes to the exact routine's rule.
5. **The leakage rule of ADR-0078 decision 5 holds.** Every array has a fixed shape, rows keep their place
   whatever follows them, the sweeps are sequential, and there is no matrix product. The span the mixture covers is a
   constant: read from the rows, it would let a later row change the bits of an earlier rate.
6. **`mode="package-equivalence"` refuses the fast method**, because that mode has a distance cut.

## Evidence

The limits are constants in `rupture.pipelines.recorded_event_fast_check`. They were committed in `b1504e5`, before the
fast pass read a real row. They come from the design's gate table and, for the compensator, from
`docs/HANDOVER.md`. One more was added after a review, when the errors it bounds were known: 1e-3 on the log rates of every
target, space-integrated ones included. It guards later changes.

The evidence file is what `--combine` makes of the command's own outputs; it holds counts, costs and errors. The timings,
S1(d) and the unit costs were run at `4282713`, the other checks at `d00bdb5`; no engine file differs between the two.

SCEDC_20 before 1998, 59,035 targets, 54 levels, declared parameters and curve, unless marked SYNTHETIC:

| Check | Limit | E1 | E0 |
|---|---|---|---|
| S1(c): `ln Λ` on 1,000 random targets against a separate brute-force sum | 1e-3 | 1.7e-12 | 1.7e-12 |
| `ln Λ` on every target against the exact pass | 1e-3, set afterwards | 1.8e-15 | 1.8e-15 |
| Compensator against the exact pass, worst level, nats per target | 1e-4 | 1.2e-14 | 1.3e-14 |
| The same, in total | 1e-4 | 1.5e-14 | 1.4e-14 |
| Space-integrated `ln Λ̄` on every target against the exact pass | 1e-3, set afterwards | 1.0e-11 | 1.0e-11 |
| S1(b): quadrature orders doubled, `max_edge` and the mixture's spacing halved, nats per event | 1e-4 | 1.8e-14 | 1.5e-14 |
| S1(d), SYNTHETIC: bits that differ after 200 changes at or after `t`, over E0, E1 and E1s | 0 | 0 of 66,342 rates, 66,342 space-integrated rates and 66,342 compensators | as E1 |

E0 and E1 share their worst brute-force target. Their rates differ at all 1,000, so the two columns are separate
runs. The two sums use different formulas for distance, which presumably explains errors of this size; that was not checked. The brute-force sum takes its kernels and
source weights from the engine's own definitions, so it cannot see an error in those; ADR-0078's comparison with
the pinned package can, for the kernels.

The unit tests repeat the comparison on SYNTHETIC catalogues for E0, E1 and E1s, and repeat S1(d) with numpy's
functions made to round by position and length.

## Cost

One thread, one call, rows before 1998, on a Mac mini (Apple M4, Mac16,10, ten cores, 16 GB) shared with other work and
busy: load is the one-minute average before and after. These runs are the evidence file's.

| SCEDC_20 pass | Processor time | Wall time | Load | Pair sum | Compensator | Kernel mass | Peak memory |
|---|---|---|---|---|---|---|---|
| fast, E1 | 62.7 s | 81.4 s | 25, 21 | 51.0 s | 1.2 s | 10.1 s | 0.40 GB |
| fast, E1, again | 61.8 s | 89.6 s | 19, 16 | 50.3 s | 1.0 s | 10.3 s | 0.39 GB |
| fast, E0 | 72.0 s | 147.2 s | 23, 19 | 59.1 s | 1.1 s | 11.3 s | 0.40 GB |
| exact, E1 | 317.6 s | 467.0 s | 25, 16 | 75.7 s | 210.2 s | 31.6 s | 0.40 GB |

**Processor time on this machine depends on its load.** Earlier the same day the exact pass took 196 s at a load of
4 to 5 and 290 s at 11 to 13, and the fast E1 pass 60 to 67 s at 10 to 14; those runs are not in the evidence file. At like
load the fast pass is 4.4 to 5.1 times faster. **Wall time can pass 120 s on a busy machine**: one run did. The gate does
not say which time it means; this ADR reads it as processor time, as ADR-0078 did. ADR-0078's 515 s was another M4, a laptop
under heavy load; the fast pass was not timed there.

**Cost per retained pair: 20 to 24 ns** in the pair sum, every pair retained. Over the whole SCEDC_20 training pass it is
25 to 28 ns with everything else spread over the pairs. E0 and E1 need no incomplete gamma function per pair. A model that
does would pay 438 ns for the closed form, or 7.6 ns for a linear look-up in a table of 8,192 entries that is right to 2e-8
(one micro-benchmark, not a pass).

| Fast E1 pass | Targets | Pairs | Processor time | Pair sum, per pair |
|---|---|---|---|---|
| ComCat_25, 1981–1990 | 20,676 | 0.52 billion | 22.1 s | 24.3 ns |
| ComCat_25, 1990–1998 | 18,835 | 0.85 billion | 31.5 s | 22.4 ns |
| ComCat_25, 1981–1998 | 39,511 | 1.37 billion | 42.4 s | 21.7 ns |
| SCEDC_20, 1985–1990 | 23,170 | 0.55 billion | 16.3 s | 21.0 ns |
| SCEDC_20, 1990–1998 | 35,865 | 1.92 billion | 52.8 s | 22.3 ns |

## Limits

- **Every real number here is for rows before 1998-01-01**, one declared parameter set and one declared curve. The
  accuracy checks are on SCEDC_20 only; the timings are on it and ComCat_25.
  The design worded S1(f) for rows before 2007. Those may not be read without an ADR of their own.
- Accuracy at other parameters rests on SYNTHETIC tests and on the check of decision 2: `ω` from −0.6 to 0.95,
  `c` from 1e-5 to 1 day and `τ` from 10 to 1e6 days, each within 1e-9 relative.
- **A model whose source weight depends on what the source has already done (C2, C3, RP-ETAS-I) cannot use the sweep
  for that weight.** It needs a time integral per pair. None is built.
- Agreement is looser for a source on the region's edge with a kernel metres wide: on SYNTHETIC rows an independent
  review found up to 4e-7 nats per target in the compensator there. With ordinary kernels near a slanted edge it found up to
  7.5e-8 in the kernel mass, about the exact routine's own quadrature error.
- Halving the spacings does not move the two constants that are not spacings: where the mixture's tails are cut and how
  far is "far". The mixture's self-check covers the first and the comparison with the exact routine the second.
- No gradients. A fit needs them, and what a pass with gradients costs is unmeasured.
- A checkpoint saves the pair sum only. The sweeps are redone on resuming; they take about a second.

## Alternatives considered

- **Lump distant sources by cell and magnitude** (design § 5.4). It would add an error to control, and it is not
  needed to meet the gate.
- **Interpolate a table of the Omori integral.** It still costs one look-up per piece and source.
- **A compiled kernel.** The engine may import only `rupture.domain`, numpy, scipy and pydantic.
- **SCEDC_25 in place of SCEDC_20**, the design's fallback. Not needed.
