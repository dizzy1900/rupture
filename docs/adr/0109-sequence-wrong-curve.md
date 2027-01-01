# ADR-0109: Told a badly wrong completeness curve, the per-sequence measurement was not found to mislead; a base whose `α` is too high does mislead; waiting is still advised, for other reasons

- **Status:** proposed. It registers nothing, accepts nothing and approves no reading of earthquakes
- **Date:** 2027-01-01 (UTC)
- **Carries out:** decision 3 of [ADR-0106](0106-sequence-measurement-check.md), and the fourth world of [PROGRAMME_REVIEW](../PROGRAMME_REVIEW.md) § 4, for one set of exponents
- **Related:** [ADR-0102](0102-t5-on-whole-sequences.md) (the measurement), [ADR-0103](0103-fitted-etas-i-and-missing-events.md) (ETAS-I against plain ETAS), [ADR-0082](0082-inference-under-clustering.md) (intervals)
- **Results:** [SEQUENCE_WRONG_CURVE](../SEQUENCE_WRONG_CURVE.md), whose first page is for the owner
- **Plan and evidence:** [plan](../../experiments/_sequence-wrong-curve/plan.md), committed before the code; [amendment](../../experiments/_sequence-wrong-curve/amendment.md), before the first counted catalogue; [`sequence_wrong_curve.json`](../evidence/sequence_wrong_curve.json)
- **Code:** `src/rupture/pipelines/sequence_wrong_curve{,_judge,_marks}.py`. The device, the runner and everything the earlier evidence is bound to are unchanged
- **What has run:** SYNTHETIC catalogues, 4.0 processor hours. **No earthquake row was read**

## Context

ADR-0106 found that the device which adapts to each sequence shows almost no gain where there is nothing to find, and advised waiting. Its first reason: all but 2 catalogues gave the model the right curve for missing early aftershocks. The published curve, which the runner would declare, failed this project's checks on 1990 to 1998; the curve that passed lies higher by 1.6 magnitude units after an hour, 0.9 after a day and 0.5 after a week, and only 0.3 had been tried.
Its decision 3 asked for the same check with the curve wrong by that much, plain ETAS beside it, a base whose `α` is too high, a base fitted on the rows that choose `ψ`, and the gain at each fixed `ψ`.

## Finding

Gains are nats a scored target, with 95 % percentile intervals over 7 bases and 21 catalogues, with no limit on productivity unless said. The bar T is 0.0045, fixed before the code. Exponents of row R44 only.

1. **Where there is nothing to find and the model is told the wrong curve, almost nothing is shown.** Truth as the fitted gradual law (F): +0.0003 [−0.0002, +0.0009]. Truth as a hard threshold at the higher curve (H), a stress test: +0.0001 [−0.0003, +0.0005]. With a limit of 0.98: +0.0004 [−0.0003, +0.0014] and +0.0002 [−0.0011, +0.0012]. All four are "clearly smaller" by the plan, and all four upper ends are under the programme review's 0.003.
2. **The effect is found at its size.** Sequences that differ as published, told the wrong curve: 0.0172 [0.0094, 0.0279]; the same catalogues told the right curve: 0.0176 [0.0101, 0.0281]; paired difference −0.0005 [−0.0018, +0.0009].
3. **At a fixed `ψ` the wrong curve adds nothing that was shown.** At `ψ` = 0.1, which the catalogues with an effect chose most often, F less its right-curve twin is −0.0003 [−0.0013, +0.0007] and H less its twin +0.0000 [−0.0015, +0.0014]. **One of these passed narrowly:** with the limit of 0.98, H's is +0.0022 [−0.0003, +0.0044], 0.0001 under T.
4. **By the plan's table the outcome is row 3 under both limits: in what was tried, a curve this wrong was not found to make the tool mislead.** No rider applies.
5. **A base whose `α` is 0.3 too high misleads.** With the right curve and nothing to find: +0.0078 [+0.0051, +0.0112] with `α` shifted, +0.0060 [+0.0037, +0.0090] with the other eight parameters fitted again. Both are "comparable". Less the same catalogues with the right base: +0.0073 and +0.0056, above 0 in 20 of 21 pairs.
   The 28 bases fitted here with `α` free ended −0.19 to +0.02 from the truth, so the wrong curve was not found to cause such an error.
6. **ETAS-I told this curve is behind plain ETAS told the same curve**, by 0.0120 [0.0058, 0.0213] where there is nothing to find and 0.0148 [0.0063, 0.0254] where there is an effect, both with age factors. So the adapted ETAS-I less plain ETAS is +0.0024 [−0.0043, +0.0102]: not settled. Whether plain ETAS gives at least half of the gain is not settled either.
   Adapting plain ETAS gains 0.0135 [0.0087, 0.0185] where there is an effect and 0.0001 where there is none: the gain is not special to ETAS-I.
7. **A base fitted on the rows that choose `ψ`** gave no warning in 7 pairs (differences −0.0003 to +0.0009 nats a target over both limits).
8. All six marks on the new code pass, and all 42 right-curve twins give the committed results of the earlier run.

## Decision proposed

1. **ADR-0106's first reason for waiting is narrowed, not removed.** For this pair of curves, in this direction, with the exponents of R44, the measurement as the runner makes it was not found to mislead. The other set of exponents, the opposite direction and the effect under the hard law were not run.
2. **The measurement is still not asked for.** This is a judgement, as it was in ADR-0106; the plan says it cannot by itself advise the measurement. The reasons now are: a false gain of 0.006 to 0.008 from an `α` that is 0.3 too high, which a real run cannot exclude from its own fit; a base that is 0.012 to 0.015 behind plain ETAS; and that one read cannot tell 0.018 from 0.02 (6 of 21 single catalogues passed 0.02 at an average of 0.017).
3. **If it is ever made, the model to correct is plain ETAS, with ETAS-I beside it.** The runner corrects ETAS-I only. That change, and the draft registration with it, need the owner's yes; nothing of it is done here.
4. **Before 1990 to 1998 could be read,** beyond what ADR-0106 and the draft already ask: a way to show that the real base's `α` is not too high, or a measurement that does not depend on it (neither is designed; only 0.3 was tried); and this check with the exponents of R78.
5. A next SYNTHETIC plan, if the owner wants one, would take about 3 processor hours: R78; `α` too high by 0.1 and 0.2; and plain ETAS on the right-curve twins, which the ceiling cut off here.
6. The runner is not changed and keeps refusing (ADR-0106 decision 5).

## Consequences

- Decision 3 of ADR-0106 is carried out, except plain ETAS on the right-curve catalogues. **How much of ETAS-I's deficit is due to the wrong curve is therefore not known**; ADR-0103 had 0.005 to 0.010 with the right curve.
- ADR-0106's "a gain of 0.018 may be half repair" is not confirmed and not refuted: the deficit of ETAS-I and the gain from adapting are of one size, but where there is nothing to find the deficit is there and the tool shows nothing.
- No forecast, score, registration or accepted record changes. The earlier evidence still reproduces: no file it is bound to was changed.

## Alternatives considered

- **Advise the measurement now**, since the plan's outcome is the clean one. Refused: finding 5 is a way to a false gain above the bar that a real run cannot exclude, and finding 6 says the corrected model would not be the best one.
- **Drop it.** The check gives no reason to. ADR-0104's question stays: if no decision would differ between 0.008 and 0.018, those years are better kept unread.
- **Finish the fifth part after the ceiling.** Refused: the ceiling was declared, and nothing is added after a result is seen.
- **Thin every cell to fit more worlds.** Refused by the plan: the list was ranked and each rank run whole or not at all.

## Limits

One set of exponents, in which about a quarter of scored targets lie where the curves differ; in R78 the planted M 7.3 has about three times the hold. One pair of curves, one direction; the truth may be neither. The fifth rank stopped at the ceiling with 18 of 21 catalogues of one cell and none of the other, and judges nothing. The ceiling was overrun by 54 seconds.
The timing on single debugging draws was too low, which is why that rank was started at all. This check and the earlier one share their 21 processes of each kind. A false gain of 0.003 would have been called "clearly smaller" in 76 to 96 % of redraws, so the verdict means "under 0.0045"; it is the intervals that lie under 0.003. Every rule was written with the earlier results known.
Intervals are percentile ones and may end too low. Bases start at the truth and are fitted on 1,600 days. No seismologist or statistician has read this.

## Review

Two agents that did not write the plan attacked its draft before it was committed: 26 findings, answered in plan § 10. The heaviest made the gradual fitted law the main world, gave plain ETAS its own age factors, and read a gain at a fixed `ψ` against the right-curve twin instead of against 0.
The program was written from the plan by an agent that did not write the plan; a slow reference for the drawing and for the plain-ETAS score by another that never saw the program. They disagreed once, on a tie decided by rounding, which was fixed in the program. A reader of the code found four wrong versions no mark would have caught; the marks were rebuilt to go through the counted path. All of this was before any counted unit.
Two agents started a calculation while two others seemed to be running, against the owner's limit of two; a later look found that only another project's server had matched the count.
