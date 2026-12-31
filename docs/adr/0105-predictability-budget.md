# ADR-0105: The predictability budget describes ETAS; what is left beyond it cannot be measured

- **Status:** proposed
- **Date:** 2026-12-31 (UTC)
- **Related:** [ROADMAP](../ROADMAP.md) T3 deliverable 3 and § 10.1 Layer 4; [ADR-0055](0055-hypothesis-sum-type-and-scorer-registry.md); [ADR-0078](0078-recorded-event-log-score.md) (the score); [ADR-0082](0082-inference-under-clustering.md) (intervals suspended); [ADR-0104](0104-programme-order-by-power.md)
- **Results:** [PREDICTABILITY_BUDGET](../PREDICTABILITY_BUDGET.md), whose first page is for the owner
- **Plan and evidence:** [plan](../../experiments/_predictability-budget/plan.md), committed before the code; [first run](../evidence/predictability_budget.json); [repaired run](../evidence/predictability_budget_repaired.json)
- **What has run:** SYNTHETIC catalogues. No earthquake row was read, and nothing was registered

## Context

The roadmap wants each gain reported as a share of the predictability that is left beyond ETAS, and says to drop the idea if estimates spread over a factor of ten. Nobody had tested that here.

## Finding

1. The information rate of ETAS over an even Poisson process can be calculated without simulation. It agrees with simulation for four laws, three of them with the numbers of published fits. The first run failed this check through a coarse mesh; the repair was declared first and checked on new simulations.
2. When ETAS is the true law, one catalogue of 300 events (or 1,000, for the simplest estimate) gives it within 25 % nine times in ten. The roadmap's failure criterion is not met.
3. What is left beyond ETAS stays invisible. With a richer law worth 0.09 nats an event, the over-performance diagnostic flagged 1 of 40 catalogues of 1,000 events and 0 of 12 of 3,000. The estimated gap scattered by more than the gap at 1,000 events, and by six tenths of it at 3,000.
4. A paired score found the same richer law in 40 of 40.

## Decision proposed

1. **Gain is reported as a paired difference, never as a share of a remaining budget.** Layer 4 of § 10.1, the last part of deliverable 3 and success criterion (b) of T3 are dropped.
2. **The budget may be reported as a description of a fitted model**, with its region, window, reference and order of parts, and with the words "under ETAS". It is not called a ceiling.
3. **A catalogue that is not flagged by the over-performance diagnostic is not evidence that a model is complete.** The diagnostic may be used to catch gross faults.
4. **No run on real earthquakes**, and so no draft: the number could not be read as anything about the Earth.

## Consequences

- The code stays as a small module of `rupture.scoring` that nothing else calls. No forecast, score or registration changes.
- Rupture has no estimate of how far prediction could go. Only a better forecast can show that something was left.

## Alternatives considered

- **Drop the code too.** The roadmap's criterion would allow it only if the estimates were unstable, and they were not.
- **Keep the share and flag it as provisional.** A denominator that cannot be seen would make small gains look large or small at will.
- **A sharper diagnostic**, for instance by part, or with more synthetics. Not tried. More synthetics would not reduce the scatter of the one real catalogue.

## Limits

One richer law, at most 3,000 events for it, an even background, a known magnitude law and no missing events in the main cells. The truth for a finite square is approximate, by up to 5 % at 300 events. Harte and Vere-Jones (2005), who applied an entropy score to ETAS, could not be opened. No statistician has read this.
