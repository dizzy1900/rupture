# ADR-0100 — Tapered magnitudes in the calculated counts and the batched simulator, as an option

- **Status:** proposed
- **Date:** 2026-12-31 (UTC)
- **Related:** [ADR-0080](0080-magnitude-tail-declared-corner.md) (proposes the law; not accepted), [ADR-0077](0077-etas-expected-counts.md) (the
  calculation), [ADR-0083](0083-batched-etas-simulator.md) (the simulator), [ADR-0093](0093-etas-i-declared-maximum.md) (the other way to bound
  magnitudes). 0097 and 0099 are reserved for other branches.
- **Code:** `magnitude_tail` in `rupture.adapters.forecasting.etas_expected`, `etas_batch` and `etas_mizrahi`; `exponent`, `hazard` and
  `excess_at` of `rupture.domain.magnitude_law.MagnitudeLaw`; the checks in `rupture.pipelines.etas_tail_check`
- **Plan and evidence:** [the plan](../../experiments/_drafts/magnitude-taper-synthetic-plan.md), committed before the code;
  [the results](../evidence/magnitude_taper_synthetic.json); U1 and U2 [here](../evidence/magnitude_taper_unchanged.json), made by the script beside it
- **What has run:** SYNTHETIC catalogues and parameters of published fits. Nothing was fitted or scored on real events.

## Context

ADR-0080 proposes that simulated magnitudes follow a mixture of tapered Gutenberg-Richter laws. Neither ETAS program could use it: both knew
an exponential law and an exponential law cut at a maximum. So the calculated counts, the simulator meant for their distributions, and the
declared law could not be used together, and stage 3 of the inference work had no law that its simulator could draw.

## Decision

**1. Both programs take an optional `magnitude_tail`**, a `MagnitudeLaw` of kind `tapered`. `None` is the default everywhere, and nothing sets it: no
command, schedule, registration or existing caller. Accepting this ADR does not accept ADR-0080, and does not change what
`rupture forecast issue` does.

**2. One law for magnitudes, three places.** With `x` the magnitude above `m0` and `f` its density:

- *calculation:* `n = κ0 ∫ e^{αx} f(x) dx` and `Z(p) = κ0 ∫ e^{αx} f(x) ν̂_x(p) dx`. Nothing else in ADR-0077 depends on the magnitudes of
  simulated events. The integrals run to 1.3 units above the largest corner, where the taper is below 2 × 10⁻³⁹;
- *simulator:* the one uniform `u` that gives an event its magnitude goes through the inverse of `E(x) = −ln P(X > x)`, read from a table of 32,768 steps
  in `E` with a cubic through values and slopes. The magnitude depends on `u` and the law only, so the stream of ADR-0083 keeps
  its properties;
- *forecast grid:* `MizrahiETAS(magnitude_tail=…)` splits the counts over magnitude bins by the same law, and the grid's `id` and
  `model_version` carry `tapered-<hash>`, the same for one law however it is written; the stored record holds the whole law. The fit is untouched, as ADR-0080 explains. The stored branching ratio still
  describes the unbounded model; the forecast's record holds the one under the taper.

**3. `α ≥ β` is allowed under a taper**, because every moment is finite.

**4. Refused:** a taper together with a maximum magnitude; a corner at or below `m0`, or more than 100 units above it; a taper in the comparison runners; another kind of `MagnitudeLaw`; a taper in the forecast
that the pinned package simulates; and **ETAS-I**. ETAS-I's source weights stand for unrecorded events and assume how their magnitudes are
distributed. ADR-0093 derived them again for a maximum. Under a taper that is not done, so any source weight other than 1 is refused in both programs.

## Evidence

The plan fixed four beds, the seeds and every limit. `turkiye` and `nepal` use ADR-0080's primary laws, `low` has corners of 6.5 and 7.5 so that
the taper acts often, and `above` has `α = 1.10 β`.

| Mark | Limit | Result | |
|---|---|---|---|
| U1 forecasts of the committed fixture, before and after | same bits | 42 of 42 | passed |
| U2 simulator and calculation without a taper, before and after | same bytes | 4 of 4 problems | passed |
| L1 corner at 60 against unbounded | totals 1e-9, cells 1e-6 | 2.5e-11, 3.2e-11 | passed |
| L2 the gap shrinks as the corner rises from 8 to 16 | every step | 13.6 % to 0.26 %; 1.03 % to 1e-7 | passed |
| L3 simulator, corner at 30 against unbounded, same seed | same events, magnitudes 1e-9 | 611,073 events, 4e-15 | passed |
| I1 branching ratios of ten published fits against the incomplete gamma function | 1e-8 | 4e-16; ADR-0080's 0.8884 and 0.6823 reproduced | passed |
| I2 later generations by cell against an inversion at real frequencies | 1e-4 | 8.7e-6 to 1.2e-5 | passed at the second run |
| N1 the calculation's own error checks | 1e-4; inversion 1e-8 | at most 1.1e-5; 5.4e-11 | passed |
| S1 simulated against calculated means, 32 comparisons | p ≥ 1e-4 | smallest p 0.041 | passed |
| S2 wrong laws put through S1 | each rejected | 4 of 4, largest \|z\| 23 to 350 | passed |
| S3 smoothed background parents | ADR-0087's limits | total t −0.37; mean squared t 1.06 | passed |
| D1 the inverse at 2,000 uniforms against root finding | 1e-9 | 6e-15 | passed |
| D2 20 million draws, chi-square | p ≥ 1e-4 | p 0.67, 0.28, 0.42, 0.67 | passed |
| D3 wrong laws put through D2 | 19 of 20 seeds | 20 of 20, ten controls; one was left out of the first run (below) | passed |
| D4 one seed, four ways of cutting the run and one repeat | same bytes | 5 of 5 | passed |

**I2 failed at first on all four beds, by 41 to 82 % in the largest cell.** The fault was in the check: `build_lattice` moves cell edges to multiples of
0.1°, and the second route integrated over the edges before they were moved, 0.04° away. The totals already agreed to 0.14 %. The check now builds its cells where it says they are; the
law's code, the beds and the limit did not change. L1's corner was moved from 30 to 60 before any code existed, because at 30 the taper
itself changes `n` by 1e-5.

**An independent review** found no error in the law or in either program, with derivations and code of its own. It found that D3 had been run without
one of the controls the plan declares, the unbounded law on `above`; it has been run since, at the declared size and seeds, and is
rejected for 20 of 20. It also found that the comparison runners would have accepted a tapered model as an unbounded one. They refuse it now, because
their registrations cannot declare a taper. The rest was in names, notes, extreme inputs and tests. The table of magnitudes is byte for byte
the one the marks were judged with; U1 and U2 were run again on the final code.

**What these checks do not cover.** The table is right to 6e-15 for the beds; at `β` = 0.15, far below any fit here, the review measured 1e-7. I2 shares the module's time solver and constants, as its model in ADR-0077 does; S1 does not. U1, U2 and D4
hold on one machine. The nepal control "corners 0.1 higher" was rejected with p up to 8e-5 against a limit of 1e-4, so D2 can only just see an
error of that size there.

## What the taper does

Expected events of every magnitude in the model, primary law of ADR-0080 against the unbounded law. Parameters are the ten published refits,
**histories and region are synthetic**. *Quiet* is 300 invented events; *sequence* has a magnitude 7.8 half a day before the issue. Direct offspring
of past events do not change at all, because past magnitudes are known.

Reduction in per cent, as the range over both histories and the fits named; 1, 30 and 365 days:

| Fits | later generations of the history: 1 | 30 | 365 | background with descendants: 1 | 30 | 365 | everything: 1 | 30 | 365 |
|---|---|---|---|---|---|---|---|---|---|
| Türkiye 2022 | 17.7–18.1 | 24.3–24.8 | 35.4–36.2 | 4.0 | 10.6 | 21.6 | 4.4–4.5 | 12.1–12.7 | 25.1–26.1 |
| Türkiye 2023 | 16.1–16.4 | 21.8–22.4 | 31.5–32.2 | 3.4 | 9.2 | 18.6 | 3.8–3.9 | 10.5–11.0 | 21.7–22.5 |
| Türkiye 2024 to 2026 | 2.2–2.4 | 3.5–3.9 | 5.0–5.7 | 0.7–0.8 | 1.7–2.0 | 3.0–3.4 | 0.8–0.9 | 2.0–2.4 | 3.5–4.1 |
| Nepal 2022 to 2026 | 1.1–1.5 | 1.4–1.9 | 1.8–2.5 | 0.2–0.3 | 0.5–0.8 | 0.8–1.2 | 0.3–0.4 | 0.6–0.9 | 1.0–1.5 |

The change is always a reduction, grows with the horizon, and is not even over the region: for Türkiye 2022 a cell far from the sources can keep
as little as 34 % of its triggered count. For Türkiye it depends more on the fit year than on anything else, because `α/β` fell from 0.79 to
0.61 between the fits of 2022 and 2026. These are not forecasts, and say nothing about which law is right.

## What it costs

Best of three, one core of a busy laptop, the three laws in turn. Differences of a third between the laws are within what the load does.

| | taper | maximum 8.5 | unbounded |
|---|---|---|---|
| turkiye bed: nanoseconds a magnitude | 33.7 | 7.46 | 8.8 |
| turkiye bed: microseconds a catalogue | 17.4 | 11.7 | 17.6 |
| turkiye bed: seconds a calculation | 0.114 | 0.155 | 0.147 |
| nepal bed: nanoseconds a magnitude | 38.9 | 7.17 | 6 |
| nepal bed: microseconds a catalogue | 12.5 | 9.26 | 7.12 |
| nepal bed: seconds a calculation | 0.187 | 0.214 | 0.187 |

A magnitude costs 25 to 33 ns more than under the other laws, against microseconds for a catalogue. The table takes 0.15 s once for each law and
`β`. The judged simulations made 87 million events in 75 s.

## What still stops stage 3 of the inference work

The missing law was one obstacle of several. What remains:

1. **The owner has not accepted ADR-0077 and ADR-0080.** ADR-0080 lists five things acceptance needs; this ADR supplies most of the third (the
   adapter change), for calculated forecasts only. The vendored PB2002 file, the choice of weights, the joint registration and the place where a
   declaration is stored are open.
2. **What "twice as clustered" means for a full ETAS law** is proposed in INFERENCE_DESIGN §§ 7 and 19 and not confirmed.
3. **The run time is unknown.** The windows after a mainshock dominate it, and the timed pilot needs the private Türkiye and Nepal catalogues.
4. **Bed T was calibrated with the older laws.** If the taper becomes the law, the parts of its evidence that depend on
   magnitudes have to be made again under it.
5. ETAS-I has no taper, so any comparison with ETAS-I needs a maximum (ADR-0093) or that derivation.

## Alternatives considered

| Alternative | Why not |
|---|---|
| Draw the taper as the smaller of an exponential and a Pareto moment | exact and simple, but needs a second uniform and a third for the class, which changes the keyed stream |
| Solve for each magnitude by iteration | exact, but slower by the number of steps; the table is right to 6e-15 |
| A table in magnitude, like the package's | its error sits in the tail, where the counts come from |
| A maximum at the largest corner instead | S2 tells it from the taper easily, and ADR-0080 rejects it |
| A command-line option now | the owner has not chosen the law; an option would invite its use |

## Consequences

- With ADR-0080 accepted, one constructor argument makes calculated forecasts use its law. A default would still be a separate decision.
- A forecast under a taper is a different model from its unbounded twin, and its name says so.
- The simulator no longer needs a placeholder maximum of 8.5 to have a finite variance.
