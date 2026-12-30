# ADR-0089 — Comparisons of ETAS forecasts can run on calculated counts, declared field by field, and are described and not judged

- **Status:** proposed
- **Date:** 2026-12-30 (UTC)
- **Uses:** [ADR-0077](0077-etas-expected-counts.md) (the calculated expected count),
  [ADR-0056](0056-preregistration-by-git-ancestry.md) (registration)
- **Related:** [ADR-0072](0072-comcat-stored-history-as-a-vintage.md) (the vintage replay),
  [ADR-0073](0073-etas-i-issuance-and-likelihood.md) (ETAS-I),
  [ADR-0082](0082-inference-under-clustering.md) (every interval is suspended),
  [ADR-0085](0085-simulation-noise-audit.md) (why simulated means are not good enough here), and ADR-0087
  (proposed on another branch: which past events act as parents of background events)
- **Code:** `src/rupture/pipelines/calculated_comparison.py`, `replay.py`, `replay_experiments.py`,
  `etas_i_comparison.py`; `rupture evaluate replay` and `rupture evaluate etas-i`
- **What has run:** SYNTHETIC catalogues only. No experiment is registered and nothing real is scored.

## Context

ADR-0085 measured that the mean of 1,000 simulations moved published ETAS scores by +1.12 nats per target
event in Türkiye (35 windows) and +0.06 in Nepal (32 windows), against the calculated mean of the same fits. The
two comparisons waiting to be registered look for about 0.05 to 0.10. The calculation existed, and no comparison used it.

## Decision

1. **A registration declares the run in a block, `rate_run`.** It holds both models, the cutoffs, the windows, Mc,
   the auxiliary years, the catalogue's hashes, the Mc(t) law and how counts are made. `catalog_event_hash` covers ids and
   times only, so a second hash covers places, magnitudes and types. The runner compares every field with what it
   is about to run. None of the choices about counts has a default. A registration that still holds an open
   `<<` field, with or without the block, is refused. `as_of` is only required not to precede the end of the ETAS-I schedule.
2. **Without the block nothing changes.** A replay registration without one runs simulated, with the seeds and
   simulation counts it always had. The `*-after-1d` replays and ETAS-I against ETAS are refused without one.
3. **A calculated run has no seed.** The plan may not state seeds or simulation counts. The result has no
   simulation-noise figure, and says why: nothing is drawn, so there is none. The error that remains is the
   calculation's stated tolerance. A calculated replay also runs no consistency tests, because those simulate.
4. **It never falls back.** A run is refused, and nothing is written, if a fit did not converge; if the law has no
   mean without a maximum magnitude and none is declared; if the branching ratio, or the direct offspring inside one
   window, is not below its declared ceiling; if the two grids differ in cells, bins, window or cutoff; if a grid
   turns out to be simulated; or if the registration is not committed. All laws are checked before any window is scored.
5. **No floor on a rate.** A target in a bin with zero rate makes its window, and every total that holds it,
   undefined. It is reported as `null` and named. It is not dropped.
6. **The result describes.** It gives the paired difference per window, in total and without the window that holds
   the most targets, and the same for the windows whose two grids differ, each split into a count term and a conditional term. `interval`, `p_value` and `verdict` are
   `null`. The owner's `judging_rule` is copied into the result, and no code acts on it.
7. **The background law is recorded, not chosen.** `background_parents` is `uniform` or `smoothed`. The code of
   ADR-0087 is merged, so both can be run; an adapter without it refuses `smoothed` and does not ignore it.
8. **ETAS-I is calculated without a maximum magnitude only.** See below.

## Why ETAS-I accepts no maximum magnitude

ETAS-I gives each observed source a weight for the smaller events that were missed beside it. The calculation takes
that weight as a factor on the source, so an unbounded ETAS-I fit is supported as it stands. The weight is
`exp((β − α)Δ)`, with Δ the height of Mc(t) above the reference magnitude. That is a ratio of two integrals up to infinity. If the
law stops at X above the reference, it becomes `(1 − e^{−(β−α)X}) / (e^{−(β−α)Δ} − e^{−(β−α)X})`, which is
larger. *(2026-12-30: [ADR-0093](0093-etas-i-declared-maximum.md), proposed, confirms this formula, finds two more places where the fit
needs the maximum, and lifts the refusal of decision 8 for models of its own.)* The parameters were fitted with the unbounded weight too, so changing the forecast alone would not be
enough. It needs the adapter's weight changed and both regions refitted. Bounding plain ETAS alone would make the two
arms differ in more than ETAS-I.

## Consequences

- The Türkiye ETAS-I comparison cannot run with a ceiling of 1.0. Its laws at 2022-01-01 have branching ratio 1.044.
- The Türkiye replay needs a maximum magnitude and a ceiling above 1. Its laws lie between 1.14 and 1.51 for maxima
  from 8.0 to 9.5.
- Two calculated runs of one plan give the same numbers, so a difference is never a seed. It can still be chance in
  the earthquakes, and nothing here measures that.
- The calculated mean is exact only for the declared law. It inherits whatever is wrong with the fit.

## For the owner

Accept or reject this ADR, and fill or refuse the open fields listed in
[the drafts' README](../../experiments/_drafts/needs-expected-counts/README.md).
