# ADR-0083 — A batched simulator for ETAS continuations

- **Status:** proposed
- **Date:** 2026-12-24 (UTC)
- **Relates to:** [ADR-0009](0009-etas-baseline.md) (the pinned package stays the baseline's source of
  truth), [ADR-0018](0018-etas-issuance-without-refit.md) (how a forecast is issued today),
  [ADR-0073](0073-etas-i-issuance-and-likelihood.md) (per-source weights; its decision 4 is in tension
  with this one, see below)
- **Leaves open:** the magnitude tail. [ADR-0080](0080-magnitude-tail-declared-corner.md) (proposed)
  declares a taper and no maximum, and this simulator can draw only a hard maximum (see Consequences;
  *note, 2026-12-31:* since [ADR-0100](0100-tapered-magnitudes-in-the-programs.md) it can draw the taper if asked)

## Context

Three pieces of work need thousands of simulated catalogues per forecast. A Poisson count test rejects
a correct clustered model far too often, so a forecast has to be tested against its own simulated count
distribution, at about 10,000 catalogues. The CSEP Italy short-term experiment asks for at least 100,000
per one-day forecast. The forecaster design (`docs/FORECASTER_DESIGN.md`,
stage S5) needs 10,000 per issue day in half a second.

`etas.simulation.simulate_catalog_continuation` simulates one catalogue per call through pandas. It
draws every offspring of every past event for all time and then deletes those outside the window.

## Decision

1. `rupture.adapters.forecasting.etas_batch` simulates many continuations together, one array pass per
   generation, with numpy and scipy only. **Nothing calls it yet.** `MizrahiETAS.forecast`, its defaults
   and every published number are unchanged.
2. **It draws from the package's law**, as `MizrahiETAS.forecast` calls the package, and takes a weight
   per observed source (ETAS-I's `ξ + 1`; simulated events carry 1). Intended differences are listed
   below. One that is not listed is a bug.
3. **The maximum magnitude is a required argument.** Without one the simulator refuses `α ≥ β`, where the
   mean count does not exist, and refuses `α ≥ β/2`, where the variance does not, unless told to go on.
   In the second case it reports no standard error.
4. **No event is ever removed silently.** `max_events_per_catalog` is required and may be `None`. A
   catalogue that reaches it is flagged, with a certified lower bound on its size above the cap. Means
   become labelled lower bounds, cell means are refused, and so is export to pyCSEP. Where an event has
   one or more direct offspring inside the window on average, a cap is compulsory.
5. **Every draw is a function of (seed, catalogue, event, slot)** through Threefry-2x64-20. The result is
   bitwise the same for any batch size, memory slice or starting catalogue on one platform. Catalogues
   0 to 9,999 of a 100,000 run are the 10,000 run.
6. **The checks are declared in code** (`rupture.pipelines.etas_batch_check`), with seeds, limits and
   twenty deliberately wrong simulators each of which a named check must reject.

## Why the law is the package's

The package draws `Poisson(w k(m))` offspring for each parent, gives each a tapered Omori delay with
density `f`, and keeps those in the window.

1. **The incomplete gamma functions cancel**: `k(m) f(t) = A(m) (t + c)^(−1−ω) e^(−t/τ)`, with
   `A(m) = k₀ π d^(−ρ) / ρ · e^(α(m − m₀))` and `α = a − ργ`.
2. **Marking.** A Poisson number of independent offspring, each kept only if its delay falls in a set `W`,
   is a Poisson process on `W` with rate `w k f`. So offspring outside the window need not be drawn.
3. **Thinning.** On a window that opens at age `s`, the rate with the taper frozen at `e^(−s/τ)` dominates
   the true one, and their ratio is `e^(−(t − s)/τ) ≤ 1`. Draw from the first, keep with that probability.
4. **Superposition.** The observed sources' processes add. One Poisson total per catalogue, each event
   attributed to a source in proportion to its mass, has the same law as one draw per source.
5. **Nothing left out can matter.** Delays are positive, so an event after the window has no offspring in
   it, and the package discards offspring that precede the issue before giving them any of their own.

Magnitudes, distances and angles use the package's formulas, each parent's own latitude included. Given
the events of one generation, the next has the same law in both, so by induction all generations do.

## Intended differences from the package

| Difference | Effect on the law |
|---|---|
| Keyed Threefry stream in place of numpy's global generator | none; the same seed gives different draws |
| Offspring outside the window are never drawn; sources pooled; delays thinned, not inverted | none (above) |
| Times are float64 days since the issue, strictly inside (0, horizon) | the package rounds to 1 ns |
| Uniforms have 52 bits and exclude 0 and 1 | tails beyond probability 2⁻⁵³ are not reached |
| Two events of one catalogue could share a 64-bit identity and hence their draws | about 3 × 10⁻⁸ for a catalogue of a million events |
| Events with non-finite coordinates are counted and do not trigger | cannot arise for ρ ≥ 0.06; fitted values exceed 1.3 in the two rebuilt regions |
| Refusals and the explicit cap (decisions 3 and 4) | none where it runs without a cap |
| Optional smoothed background placement, drawn from the mixture ADR-0018 integrates | **not the package's call**; off by default |
| Zoned magnitude laws, induced seismicity, gridded background, untapered kernel, approximate times | not supported; the adapter uses none of them |

Two things are inherited, not corrected. Background is uniform per square degree and therefore not per
square kilometre. And the grid the adapter publishes places background by the smoothed law while its
simulated descendants come from uniformly placed parents (ADR-0018), so no single catalogue law, this
one included, reproduces that grid exactly.

## Where the design this was built from was wrong

The design was checked against the package source and against its own arithmetic. Corrections:

- **Its uniforms could equal 1.** `((word >> 11) + 0.5) · 2⁻⁵³` is not representable for the largest
  words and rounds to exactly 1, giving an infinite magnitude or distance. Fifty-two bits do not round.
- **Its Poisson inversion had no exit.** Summed probabilities can stall a rounding error below a uniform
  next to 1. The loop now stops where a further term is negligible.
- **A cap leaves the count distribution exact only for whole catalogues.** The design claimed exactness up
  to the cap without qualification. Inside the lattice it does not hold, because it is unknown where a
  censored catalogue's missing events fell. `cdf_bounds` returns an interval there.
- **It shortened the reach of sources older than the auxiliary start.** None can exist, because the
  package filters them. Such a source is refused instead of modelled.
- **Three of its power scenarios could not see their mistake** in pilot runs. Truncation at 200 events was
  invisible where 0.04 % of catalogues exceed 200, and a central-latitude degree conversion where the
  sources surround that latitude. Both scenarios were strengthened. Productivity from binned magnitudes
  is now tested by position within the bin, where the effect is several per cent and not a fraction of
  one, so a tenth of the parents suffices.

## Evidence

Every count here is **SYNTHETIC**: simulated catalogues, with no observation scored. Seeds, limits and
wrong simulators were committed before the first run that counts (commit `17d4eeb`, with later fixes that change
no limit), and the records are in `reports/protocol/synthetic/eval/etas-batch-check.json`.

**Checks against closed forms.** All fourteen pass at full size, seed 2026122401, rejecting at p < 10⁻⁴: random
stream, Poisson numbers, empty catalogues, attribution, offspring numbers with and without weights,
delays, places, magnitudes, independence, background, and use in a count test. The tightest is on
offspring: 5.09 million direct offspring of 15.0 million simulated parents, 0.023 % below expectation
(z = −0.52).

**Two of the fourteen came later.** A reviewer planted two mistakes that the first twelve all passed: the
taper of a later offspring measured from the issue, and all offspring of one parent at one place. The
checks for them, three wrong simulators and one package comparison were declared in `ff11bca` and first run
at full size on 2026-12-26.

- *Taper.* With fitted tapers of thousands of days nothing above could see where the taper starts, so this
  problem has one of five days in a window of thirty. Of 3.00 million simulated parents, 1.35 million direct
  offspring are expected, and 0.042 % fewer are found (z = −0.49).
- *Siblings.* 1.38 million disjoint pairs with an observed parent and 0.27 million with a simulated one show
  no relation in delay, distance, azimuth or magnitude. The smallest of eight p-values is 0.032.

The first twelve were rerun on the same day, after the fix that stops a censored catalogue at once, and
reproduce every recorded number exactly.

**Twenty wrong simulators.** Each is rejected for 20 of 20 seeds (19 were required): no taper; degree
conversion at the region's centre; productivity from the reference magnitude; magnitudes starting half a
bin high; the maximum without its half bin; weights ignored; weights inherited; `a` for `α`; offspring
drawn for the whole window; triggering stopped at the polygon; the last 2 % of source mass dropped;
silent truncation at 200; one uniform used twice; background per km²; background over the bounding box;
productivity from binned magnitudes; the taper measured from the issue; one place for all offspring of a
simulated event (from the second generation on); one place for all offspring of an observed source; 5 % too
few offspring of simulated events.

**Against the installed package.** Up to 14 assertions per scenario on whole catalogues: count histogram
and tail, first time, gaps, largest magnitude, spread, share in the lattice, generations, and correlation
of direct with later events.

| Scenario | Package continuations | Smallest p | Passed |
|---|---|---|---|
| quiet day | 2,000 | 0.050 | yes |
| half an hour after an M 8.4 | 2,000 | 0.0099 | yes |
| sources with weights | 1,600 | 0.40 | yes |
| small region, events in its lattice | 2,000 | 0.049 | yes |
| background only | 2,000 | 0.0044 | yes |
| rebuilt Nepal fit, 2022-01-01, 768 sources with weights | 1,600 | 0.095 | yes |
| taper of five days, thirty-day window | 2,000 | 0.028 | yes |

One generation of the package's own `generate_aftershocks` was also compared event by event: 1.35 million
direct offspring over 100 runs, against the closed forms used here. Its expected numbers agree to the
tolerance of 10⁻⁶, and numbers, times, distances, azimuths and magnitudes pass with the smallest p at 0.14.

At 1,600 to 2,000 continuations a scenario cannot see a difference in the count distribution smaller than
a few per cent; the closed-form checks carry the finer precision. The samples were cut from 4,000–5,000
before any was drawn, because the package takes 44 to 137 ms per continuation here.

**Against the deterministic calculation** of [ADR-0077](0077-etas-expected-counts.md), which shares no code
with the simulator. The check `expected` compares mean triggered counts inside the lattice: direct
offspring, all other events, and five blocks of cells from the densest to the sparsest. It was committed
(`fb4af43`) before any run with a declared seed. It covers negative ω only, because the calculation does.

| Problem | Catalogues | Direct offspring | All other triggered | All | Smallest p of 8 |
|---|---|---|---|---|---|
| a week after an M 7.8 | 300,000 | +0.050 ± 0.043 % | −0.55 ± 0.23 % | −0.16 ± 0.09 % | 0.018 |
| a quiet month | 2,000,000 | +0.004 ± 0.019 % | +0.03 ± 0.06 % | +0.01 ± 0.03 % | 0.031 |

It passes. The −0.55 % (z = −2.4) had the same sign as the pilot runs, so the three appeal seeds were run
as well, though no rule asked for it. Together they give +0.25 ± 0.14 % (z = +1.8), and all three pass. The
difference is noise, and all four runs are in the record. An earlier comparison by hand on the real cases,
with new seeds on 1 to 4 million catalogues, differed by at most 0.04 %, all with |z| < 0.4.

**What the distributional checks do not see reliably.** A second reviewer planted mistakes in neighbouring
places. A child that reuses its parent's place, and background events that share a place or a time, passed the
closed-form checks. Cousins that share a place were rejected by `places` for only 6 of 10 seeds, and by
accident. The reviewer then put each wrong simulator in the package's place, without running the package:
one or two of the six synthetic scenarios caught each mistake except the cousins, which none did. A unit
test now asserts the property itself: no two events of one catalogue use the same random number for place,
delay or magnitude.

Every source weight is 1 in `expected`; weights are tested by `attribution` and `weighted_offspring`. The
effect limit printed beside a total number of offspring is never stricter than its p-value.

**Why it is needed.** On synthetic sources with a count variance 6.8 times the mean, a two-sided 5 %
Poisson count test rejects the true model 22 % of the time. The model's own simulated distribution
rejects it 3.7 % of the time, below 5 % because counts are discrete.

### Time and memory

Rebuilt Türkiye and Nepal fits (training cutoff 2022-01-01), **declared maximum magnitude 8.5, which is a
placeholder**, no cap. **The table covers `simulate_continuations` and nothing else**; the steps around it
are timed below and cost more. Median wall time of five repeats and peak memory of the
process, about 0.08 GB of which is there before the first simulation. One thread at the lowest priority on
a shared laptop with a load average of 22 to 31, so wall times are pessimistic.

| Case | Catalogues, days, output | Seconds (CPU) | Peak GB | Events | Mean per catalogue | Limits |
|---|---|---|---|---|---|---|
| Türkiye, quiet | 10,000, 1, counts | 0.007 (0.006) | 0.08 | 258 | 0.0258 ± 0.0023 | met |
| Türkiye, quiet | 10,000, 30, counts | 0.017 (0.015) | 0.08 | 9,498 | 0.9498 ± 0.027 | met |
| Türkiye, quiet | 100,000, 1, counts | 0.058 (0.053) | 0.10 | 2,405 | 0.02405 ± 0.00068 | met |
| Türkiye, quiet | 100,000, 1, events | 0.047 (0.046) | 0.10 | 2,405 | 0.02405 ± 0.00068 | met |
| Türkiye, active | 10,000, 1, counts | 0.178 (0.152) | 0.15 | 277,407 | 27.74 ± 0.095 | met |
| Türkiye, active | 10,000, 30, counts | 0.611 (0.496) | 0.28 | 907,378 | 90.74 ± 0.38 | met |
| Türkiye, active | 100,000, 1, counts | 1.928 (1.523) | 0.23 | 2,771,152 | 27.71 ± 0.03 | met |
| Türkiye, active | 100,000, 1, events | 3.337 (2.931) | 0.71 | 2,771,152 | 27.71 ± 0.03 | met |
| Nepal, quiet | 10,000, 1, counts | 0.008 (0.007) | 0.08 | 385 | 0.0385 ± 0.0031 | met |
| Nepal, quiet | 10,000, 30, counts | 0.023 (0.021) | 0.08 | 12,386 | 1.239 ± 0.022 | met |
| Nepal, quiet | 100,000, 1, counts | 0.065 (0.061) | 0.10 | 3,371 | 0.03371 ± 0.00085 | met |
| Nepal, quiet | 100,000, 1, events | 0.070 (0.061) | 0.10 | 3,371 | 0.03371 ± 0.00085 | met |
| Nepal, active | 10,000, 1, counts | 0.045 (0.043) | 0.10 | 74,598 | 7.46 ± 0.04 | met |
| Nepal, active | 10,000, 30, counts | 0.132 (0.122) | 0.12 | 213,476 | 21.35 ± 0.1 | met |
| Nepal, active | 100,000, 1, counts | 0.512 (0.479) | 0.12 | 748,007 | 7.48 ± 0.013 | met |
| Nepal, active | 100,000, 1, events | 0.754 (0.710) | 0.28 | 748,007 | 7.48 ± 0.013 | met |

"Active" is one hour after the M 7.78 of 2023-02-06 for Türkiye and after the M 7.08 of 2025-01-07 for
Nepal. "Quiet" is 2022-01-01. Every declared limit was met: 0.5 s and 1 GB for 10,000 one-day catalogues;
1 GB for 10,000 of thirty days, with no time limit declared; 5 s for 100,000 of one day, with 1 GB for
counts and 2 GB with events. Two synthetic loads also met theirs. With 90,000 sources, 10,000 one-day
catalogues took 0.051 s (limit 0.25). A run of 11.3 million events took 0.64 µs per event (limit 2) and
0.75 GB (limit 1.5).

**Around the simulation.** Median of five repeats for the steps before it and of three for the exports,
2026-12-26, load average 21 to 54. No limit was declared for any of these, so there is no verdict.

| Case | Load region, fit and catalogue | `issuance_state` | Other steps to a problem |
|---|---|---|---|
| Türkiye, quiet | 1.03 s | 2.38 s | 0.03 s |
| Türkiye, active | 1.06 s | 2.07 s | 0.03 s |
| Nepal, quiet | 0.58 s | 4.18 s | 0.06 s |
| Nepal, active | 0.77 s | 6.29 s | 0.06 s |

| Case, one day, with events | Events | To pyCSEP in memory | To csep-ascii | File |
|---|---|---|---|---|
| Türkiye, active, 10,000 | 277,407 | 0.29 s | 0.88 s | 29 MB |
| Türkiye, active, 100,000 | 2,771,152 | 2.13 s | 6.75 s | 292 MB |
| Nepal, active, 10,000 | 74,598 | 0.05 s | 0.11 s | 8 MB |
| Nepal, active, 100,000 | 748,007 | 0.61 s | 1.36 s | 79 MB |

So the half second per issue day that the forecaster design allows is met by the simulation and not by
the whole path. `issuance_state` alone takes 2 to 6 s. It is the adapter's existing code, and every
forecast already pays for it.

The first command for that last load used a size with no declared limit, and the script reported it as
passed. The script now refuses to judge a load without a limit.

## Consequences

- A forecast can be tested against its own count distribution, and an experiment that asks for 100,000
  catalogues per day is within a laptop's reach **for these two regions**. California at magnitude 2.5 has
  not been run on a real catalogue, only on a synthetic load of about its size.
- **More catalogues do not cure heavy tails.** On the quiet days 98 % of one-day catalogues are empty and
  the largest 1 % hold 55 to 65 % of all events, so 10,000 leave the mean uncertain by 8 to 9 %. For mean
  counts the deterministic calculation is the better tool; this one is for distributions.
- **Both rebuilt fits need a maximum magnitude.** `α/β` is 0.79 for Türkiye and 0.56 for Nepal: the mean
  exists without one, but the variance does not, and the simulator refuses by default.
- **ADR-0080 does not supply that maximum.** It proposes a tapered law, a mixture of up to five classes in
  which no magnitude is impossible, and rejects a hard maximum. This simulator draws from a truncated
  exponential only. Until it can draw the tapered law, or ADR-0080 is changed, 8.5 stays a placeholder
  that every count and timing here depends on, and nothing should call this simulator for a forecast.
  *Note, 2026-12-31:* it can draw the tapered law now, if the caller asks for it ([ADR-0100](0100-tapered-magnitudes-in-the-programs.md), proposed). ADR-0080 is not
  accepted, so 8.5 stays the placeholder of the numbers in this ADR.
- **ADR-0073 decision 4 stands in the way of ETAS-I.** It refuses `m_max` where a source has a weight above
  1, and this simulator refuses these fits without it unless the caller acknowledges the infinite variance.
  The simulator itself accepts weights together with a maximum. Which rule gives way is a decision for the
  two ADRs together.
- **Issue dates must not share a seed.** With the same seed, catalogue `i` of two dates uses the same
  numbers and the forecasts are correlated. `derive_seed(run_seed, issue_time, label)` exists for that.
- Bitwise equality holds on one platform. Across platforms `log`, `exp` and `sin` may differ in the last
  digit, and that has not been tested.

## Not built

The tapered magnitude law of ADR-0080 (built since: [ADR-0100](0100-tapered-magnitudes-in-the-programs.md)); a caller in `MizrahiETAS` or on the command line; a `make` gate;
weights that vary between catalogues; time-varying completeness in the output; more than one process.

## Alternatives considered

- **Calling the package in a loop.** At 44 to 137 ms per continuation, 10,000 take 7 to 23 minutes.
- **Copying the package's order of work into arrays.** It draws all offspring for all time and discards
  most of them, so its cost does not depend on how short the window is.
- **Reproducing the package's random numbers.** Its order of draws is an accident of its pandas code, and
  matching it would forbid batching. Equality in law is what a forecast needs and what is tested.
- **Numba, or torch on a GPU.** The first is a new dependency; the second gives up float64 on this machine.
  The limits are met without either.
- **One generator per batch.** Simpler, but results would then depend on batch size, and no catalogue could
  be re-created alone.

> **Note, 2026-12-27 ([ADR-0085](0085-simulation-noise-audit.md)).** *"Nothing calls it yet"* in
> the decision: the later check of the simulation-noise audit now does. No forecast is issued with
> it.
