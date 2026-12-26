# ADR-0085 — The published ETAS scores are audited for simulation noise, and are not replaced

- **Status:** proposed
- **Date:** 2026-12-26 (UTC)
- **Uses:** [ADR-0077](0077-etas-expected-counts.md) (the calculated expected count), extended here to
  fits with 0 ≤ ω < 1
- **Related:** [ADR-0018](0018-etas-issuance-without-refit.md),
  [ADR-0056](0056-preregistration-by-git-ancestry.md), [ADR-0082](0082-inference-under-clustering.md)
- **Code:** `src/rupture/pipelines/simulation_noise.py`, `rupture evaluate simulation-noise`
- **Registrations:** `experiments/simulation-noise-turkiye-eaf/`,
  `experiments/simulation-noise-nepal-himalaya/`

## Context

A published ETAS forecast is the mean of 1,000 simulated continuations. For the Türkiye and Nepal fits
the number of aftershocks of a random event has no finite variance, so that mean can be far from the
quantity it estimates. ADR-0077 calculates the quantity. Every challenger here was compared with the
simulated version, so the question is how much of the published scores is simulation noise.

## Decision

1. **Published scores stay.** The audit's figures are printed beside them. Nothing is re-run into its place.
2. **The comparison was registered before it ran.** D is the calculated minus the simulated joint
   Poisson log-likelihood per target event, summed over the windows that rebuild exactly. |D| ≥ 0.05
   nats/event is called material. The rule, the secondary figures and what was already known are in the
   two registrations.
3. **Only windows that rebuild exactly count.** Records have been revised since publication, so the refits
   at 2025-01-01 and 2026-01-01 differ from the published ones. Those windows are reported apart.
4. **California is left out.** Its fit and catalogue are not on the machine that ran this.
5. **Neither arm is a better model.** Both are the same fit. A higher score for one is not skill.

## What changed after registration

Before any score was read, and none of it reaches D:

- The 20 extra seeds draw aftershock delays through a faster inverse of the same law. The same uniform
  draws give the same delays to within the solver's tolerance. The exact rebuild still uses the package's own.
- A repeat that gives no rate to a cell holding a target scores minus infinity. Such seeds are counted and
  left out of the mean, not averaged.
- The code version is recorded for each window.

Known when registering, beyond what the registrations say: for the windows of 2022 without target events,
ADR-0077's published totals already fixed the difference (6 windows in Türkiye, 7 in Nepal). The extra seeds
draw 100 continuations per call to the package, where the published run drew one.

## Results

**None yet.** The run was paused on 2026-12-26 with 114 of 220 windows done and no score read. How to
finish it: [reports/simulation-noise](../../reports/simulation-noise/README.md).

## Consequences

To be written with the results. Until then no published figure gains or loses support from this ADR.
