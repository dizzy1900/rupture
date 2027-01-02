# ADR-0107: Counting only events larger than the last one needs no curve, but is left out of the first fit

- **Status:** accepted
- **Date:** 2026-12-31 (UTC)
- **Decided by:** the owner, 2027-01-02 (UTC), who was asked to "mark proposals 0105, 0107, 0108, 0110, 0111 and 0112 as accepted, in one pull request" and answered "Accept all six". No outside expert has read this record, and accepting it allows no run on real earthquakes. Whether somebody opens the paper in a browser stays open
- **For:** the first fit to real rows ([ADR-0097](0097-first-fit-protocol.md)), and the question whether ETAS-positive is a sounder fit than ETAS-I
- **Uses:** the score of [ADR-0078](0078-recorded-event-log-score.md), the starts and bounds of ADR-0097, the two kinds of plain ETAS of [ADR-0103](0103-fitted-etas-i-and-missing-events.md)
- **Code:** `src/rupture/domain/positive_events.py`, `src/rupture/scoring/positive_events.py`, `src/rupture/pipelines/etas_positive*.py`
- **Evidence:** [ETAS_POSITIVE](../ETAS_POSITIVE.md), by [`plan.md`](../../experiments/_etas-positive/plan.md), committed before the code and amended once before any counted catalogue. When it was amended, the direction of P1's bias was roughly known from reviewers' trial fits on other catalogues
- **What has run:** SYNTHETIC catalogues only. **No earthquake row was read, fitted or scored.** ADR-0097 is not changed

## Context

Our fits that allow for missing events are told a completeness curve. Van der Elst & Hainzl (2026, doi 10.1785/0120260082) [`single-study`] propose ETAS-positive, which needs none: each event opens an interval that ends at the next larger one, and only those are counted, up to a margin.
**Their paper could not be opened by us.** What was tested is our construction from their open abstracts ([sources](../../experiments/_etas-positive/sources.md)). No replication or rebuttal was found.

## What was found

Three worlds, 30 catalogues each, 14 to 37 % of events missing. All five marks on the construction passed. **P2** counts every event once for each earlier event whose next larger one it is, and is closest to the abstracts. **P1** counts an event larger than the one just before it. Numbers are P1's unless P2 is named.

1. **The targets need no curve.** With detection the same everywhere and a sharp threshold this holds by construction. The programs confirm it, and that the score is centred on the true law.
2. **Undetected parents still bias the fit.** Direct aftershocks came out about a tenth too many in all three worlds, and `α` 0.14 and 0.12 too high in two (in the third, 0.03, not told from zero). With every parent visible the interval of each error held zero. Plain ETAS told the right curve has the same sources and about the same bias.
3. **Against ETAS-I with the right curve** (E1): more biased in one world, mixed in two (P2: mixed in all three).
4. **Against ETAS-I with a curve 0.3 too low:** less biased in one world, more biased in one, mixed in one (P2: less biased in one, mixed in two). The plan asked for two and none. No better forecast in any world, and worse by 0.007 in the one where it was less biased. **With a curve 0.3 too high:** mixed in all three, with direct aftershocks read worse in two; forecasts better by 0.062 to 0.198 nats an event (P2: 0.049 to 0.190), because ETAS-I drops recorded events.
5. **Against plain ETAS told the right curve** (E0): bias mixed or open in all three worlds, forecasts worse by 0.0074 to 0.0145 (P2: 0.0140 to 0.0275). For P1 that is inside the design's ±0.02 in two worlds and open in the third. Told a curve 0.3 wrong (A and P only, a comparison made after the run), E0 was never found the worse one. World B was not tried.
6. **Against plain ETAS not told any curve** (N, ADR-0103's E0c): less biased in two worlds, mixed in one, forecasts better by 0.014 to 0.058 (P2: 0.008 to 0.045), beyond 0.02 for certain in one. N takes the catalogue as complete; common practice raises the magnitude cut, which was not tried.
7. **Detection that differs from place to place** moved the fit, by more than 3 standard errors. The method assumes it does not.

## Decision

1. **No positive fit in the first fit to real rows.** By the plan's rule both readings, P1 and P2, are *dropped in favour of E1* as estimators: they should neither replace it nor stand beside it. This does not argue for E1 over E0, where ADR-0103 stands.
2. **The positive targets are kept as a yardstick that needs no curve.** A score on them may be *described* beside a declared one. It decides nothing, and it assumes detection that does not differ from place to place.
3. **Any later proposal for a fit without a curve is compared with plain ETAS told the curve**, right and wrong, and not only with ETAS-I or with plain ETAS that takes the catalogue as complete.
4. **The question reopens** if the paper, once read, counts events, treats sources or sets its margin otherwise than we did, or corrects for undetected parents. It also reopens if E0 told a wrong curve does badly where `α` is near `β`.

## Consequences

- ADR-0097, its runner and its hash are untouched, as is every registration.
- The code stays, with its tests. Nothing in the forecasting pipeline calls it.
- The `etas` package's `mc="positive"` is another estimator. In the two worlds with `α`/`β` near 0.4 it put the background 0.27 and 0.37 too high in the log; in the third, 0.09, open. It should not be cited as ETAS-positive.

## Not chosen

- **Standing beside E1 as a check where the curve is doubted.** That was the plan's second row, and its condition was not met. Changing it after the result would be moving a mark.
- **Positive targets with ETAS-I's weighted sources.** It removes much of the bias with the right curve, but then needs the curve. With one too low it still had less bias than P1 in two worlds, but was less biased than ETAS-I with that curve in only one of the two required, and did not forecast better.
- **A larger margin.** The authors use "a small positive magnitude adjustment" and we do not know it. A margin answers gradual detection, which was not simulated.
