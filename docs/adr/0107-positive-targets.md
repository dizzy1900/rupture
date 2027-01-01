# ADR-0107: Counting only events larger than the last one needs no curve, but is left out of the first fit

- **Status:** proposed
- **Date:** 2026-12-31 (UTC)
- **For:** the first fit to real rows ([ADR-0097](0097-first-fit-protocol.md)), and the question whether ETAS-positive is a sounder fit than ETAS-I
- **Uses:** the score of [ADR-0078](0078-recorded-event-log-score.md), the starts and bounds of ADR-0097, the two kinds of plain ETAS of [ADR-0103](0103-fitted-etas-i-and-missing-events.md)
- **Code:** `src/rupture/domain/positive_events.py`, `src/rupture/scoring/positive_events.py`, `src/rupture/pipelines/etas_positive*.py`
- **Evidence:** [ETAS_POSITIVE](../ETAS_POSITIVE.md), by [`plan.md`](../../experiments/_etas-positive/plan.md), committed before the code and amended once before any counted catalogue
- **What has run:** SYNTHETIC catalogues only. **No earthquake row was read, fitted or scored.** ADR-0097 is not changed

## Context

Our fits that allow for missing events are told a completeness curve. Van der Elst & Hainzl (2026, doi 10.1785/0120260082) [`single-study`] propose ETAS-positive, which needs none: an event counts only if it is larger than an earlier one, up to a margin.
**Their paper could not be opened by us.** What was tested is our construction from their open abstracts ([sources](../../experiments/_etas-positive/sources.md)). No replication or rebuttal was found.

## What was found

Three worlds, 30 catalogues each, 14 to 37 % of events missing. All five marks on the construction passed.

1. **The targets need no curve.** With detection the same everywhere and a sharp threshold, no event larger than the last recorded one was missing, and the score is centred on the true law.
2. **Undetected parents still bias the fit.** Direct aftershocks came out about a tenth too many in all three worlds, and `α` 0.14 and 0.12 too high in two (in the third, 0.03, not told from zero). With every parent visible the interval of each error held zero.
3. **Against ETAS-I with the right curve** (E1): more biased in one world, undecided in two.
4. **Against ETAS-I with a curve 0.3 too low:** less biased in one world, more biased in one, undecided in one. The plan asked for two and none. **With a curve 0.3 too high:** bias undecided in all three, forecasts better by 0.062 to 0.198 nats an event, because ETAS-I drops recorded events.
5. **Against plain ETAS told the right curve** (E0): bias undecided in all three worlds, forecasts worse by 0.0074 to 0.0145. Told a curve 0.3 wrong (A and P only, a comparison made after the run), E0 was never found the worse one. World B was not tried.
6. **Against plain ETAS not told any curve** (N, ADR-0103's E0c): less biased in two worlds, undecided in one, forecasts better by 0.014 to 0.058.
7. **Detection that differs from place to place** moved the fit, by more than 3 standard errors. The method assumes it does not.

## Decision (proposed)

1. **No positive fit in the first fit to real rows.** By the plan's rule both readings, P1 and P2, are *dropped in favour of E1* as estimators: they should neither replace it nor stand beside it. This does not argue for E1 over E0, where ADR-0103 stands.
2. **The positive targets are kept as a yardstick that needs no curve.** A score on them may be *described* beside a declared one. It decides nothing, and it assumes detection that does not differ from place to place.
3. **Any later proposal for a fit without a curve is compared with plain ETAS told the curve**, right and wrong, and not only with ETAS-I or with plain ETAS that takes the catalogue as complete.
4. **The question reopens** if the paper, once read, counts events, treats sources or sets its margin otherwise than we did, or corrects for undetected parents. It also reopens if E0 told a wrong curve does badly where `α` is near `β`.

## Consequences

- ADR-0097, its runner and its hash are untouched, as is every registration.
- The code stays, with its tests. Nothing in the forecasting pipeline calls it.
- The `etas` package's `mc="positive"` is another estimator. In the two worlds near published exponents it put the background 0.27 and 0.37 too high in the log. It should not be cited as ETAS-positive.

## Not chosen

- **Standing beside E1 as a check where the curve is doubted.** That was the plan's second row, and its condition was not met. Changing it after the result would be moving a mark.
- **Positive targets with ETAS-I's weighted sources.** It removes much of the bias with the right curve, but then needs the curve. With one too low it helped in one world of the two required.
- **A larger margin.** The authors use "a small positive magnitude adjustment" and we do not know it. A margin answers gradual detection, which was not simulated.
