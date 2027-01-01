# ADR-0109: Told a badly wrong completeness curve, the per-sequence measurement was not found to mislead, by a narrow margin in one condition; a base whose `α` is 0.3 too high does mislead; waiting is still advised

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

Gains are nats a scored target, with 95 % percentile intervals over 7 bases and 21 catalogues, with no limit on productivity unless said. The bar T is 0.0045, fixed before the code. Exponents of row R44 only. Every catalogue is one of the 21 processes of the earlier check, recorded under another law.

1. **Where there is nothing to find and the model is told the wrong curve, almost nothing is shown.** Truth as the fitted gradual law (F): +0.0003 [−0.0002, +0.0009]. Truth as a hard threshold at the higher curve (H), a stress test: +0.0001 [−0.0003, +0.0005]. With a limit of 0.98: +0.0004 [−0.0003, +0.0014] and +0.0002 [−0.0011, +0.0012]. All four are "clearly smaller" by the plan, and all four upper ends are under the programme review's 0.003.
   F, H and the earlier M repeat one another and are not three tests; what is new is the paired change when the truth moves to the higher curve, −0.0002 [−0.0007, −0.0000] under the fitted law.
2. **The effect is found.** Sequences that differ as published, told the wrong curve: 0.0172 [0.0094, 0.0279]; the same catalogues told the right curve: 0.0176 [0.0101, 0.0281]. Their difference, −0.0005 [−0.0018, +0.0009], nets lost signal against false gain and is described only; it is lower in 14 of 21 pairs, so a small loss is indicated and not established.
3. **At the fixed `ψ` that the catalogues with an effect chose most often (0.1), the wrong curve adds nothing above the bar.** F less its right-curve twin: −0.0003 [−0.0013, +0.0007]; H less its twin: +0.0000 [−0.0015, +0.0014]. **With the limit of 0.98, H's is +0.0022 [−0.0003, +0.0044], 0.0001 under T**, above its twin in 17 of 21 pairs (sign test p = 0.007): a ride-along of about 0.002 under the hard law with the limit is indicated.
4. **By the plan's table the outcome is row 3 under both limits: in what was tried, a curve this wrong was not found to make the tool mislead**, with upper ends of 0.0009 (F) and 0.0005 (H) against 0.0045, where a false gain of 0.003 would have passed and R78, the opposite direction, the effect under the hard law and fresh processes were not tried. No rider applies.
   **The headline hangs on finding 3**: had H's interval reached T, the outcome under that limit and the headline would be row 4, "not settled". It does reach T with a basic or normal bootstrap interval, a t interval over the 7 bases, a 99 % interval, the largest catalogue dropped, or any of five bases left out. F, the main case, has no such weakness.
5. **A base whose `α` is 0.3 too high misleads.** With the right curve and nothing to find: +0.0078 [+0.0051, +0.0112] with `α` shifted, +0.0060 [+0.0037, +0.0090] with the other eight parameters fitted again. Both are "comparable". Less the same catalogues with the right base: +0.0073 and +0.0056, above 0 in 20 of 21 pairs.
   The 28 bases fitted here with `α` free ended −0.19 to +0.02 from the truth: nothing tried made such an error, and every misfit moved `α` down.
6. **ETAS-I told this curve is behind plain ETAS told the same curve**, by 0.0120 [0.0058, 0.0213] where there is nothing to find and 0.0148 [0.0063, 0.0254] where there is an effect, both with age factors. So the adapted ETAS-I less plain ETAS is +0.0024 [−0.0043, +0.0102]: not settled. Whether plain ETAS gives at least half of the gain is not settled either.
   Adapting plain ETAS gains 0.0135 [0.0087, 0.0185] where there is an effect and 0.0001 where there is none, so most of the gain is not special to ETAS-I. **About a fifth of it is repair**: one M 5.6 sequence of 12 targets gives 58.9 of the 301.6 nats, and there plain ETAS without adapting is 61.3 nats ahead of ETAS-I's base.
7. **A base fitted on the rows that choose `ψ`** gave no warning in 7 pairs (differences −0.0003 to +0.0009 nats a target over both limits); only 2 and 3 of the pairs adapted at all.
8. All six marks on the new code pass, and all 42 right-curve twins give the committed results of the earlier run.

## Decision proposed

1. **ADR-0106's first reason for waiting is narrowed, not removed.** For this pair of curves, in this direction, with the exponents of R44, the measurement as the runner makes it was not found to mislead, narrowly under the hard law. The other set of exponents, the opposite direction and the effect under the hard law were not run.
2. **The measurement is still not asked for.** This is a judgement, as it was in ADR-0106; the plan says it cannot by itself advise the measurement, so this check could narrow a reason and could not have ended the wait. The reasons now, all known in some form before: a false gain of 0.006 to 0.008 if `α` is 0.3 too high, and no way yet designed for a real run to show that it is not;
   a base 0.012 to 0.015 behind plain ETAS when both are told this curve; and that one read cannot tell 0.018 from 0.02 (6 of 21 single catalogues passed 0.02 at an average of 0.017).
3. **If it is ever made, we lean to correcting plain ETAS, with ETAS-I beside it.** Adapted plain ETAS is ahead of adapted ETAS-I by 0.0112 [0.0071, 0.0152]. But the device on plain ETAS was checked for a false gain in F only (+0.0001 [−0.0006, +0.0009]): not under the hard law and not with `α` too high. The runner corrects ETAS-I only. That change, and the draft registration with it, need the owner's yes; nothing of it is done here.
4. **Before 1990 to 1998 could be read,** beyond what ADR-0106 and the draft already ask: a way to show that the real base's `α` is not too high, or a measurement that does not depend on it (neither is designed); and this check with the exponents of R78.
5. A next SYNTHETIC plan, if the owner wants one, would take roughly 3 to 4 processor hours by the times measured here: R78; `α` wrong by 0.1 and 0.2 in both directions; plain ETAS on the right-curve twins, which the ceiling cut off; and the device on plain ETAS under the hard law and with `α` too high.
6. The runner is not changed and keeps refusing (ADR-0106 decision 5).

## Consequences

- Decision 3 of ADR-0106 is carried out, except plain ETAS on the right-curve catalogues. **How much of ETAS-I's deficit is due to the wrong curve is therefore not judged.** As a description: without the planted M 7.3 sequences, where the curves differ longest, the deficit is 0.008 and 0.011, which is where ADR-0103 had it with the right curve (0.005 and 0.010). If the curve is the cause, declaring the right curve is a remedy beside changing the base.
- ADR-0106's "a gain of 0.018 may be half repair" is partly borne out: about a fifth here, resting on one sequence; "at least half" is not settled by the plan's rule.
- No forecast, score, registration or accepted record changes. The earlier evidence still reproduces: no file it is bound to was changed.

## Alternatives considered

- **Advise the measurement now**, since the plan's outcome is the clean one, its reasons against were all known before, and the `α` error feared is 14 times the largest upward error any fit here made. Refused: the clean outcome holds by 0.0001 in one condition, on 21 processes seen before; finding 5 is a false gain above the bar for which no safeguard is designed; and finding 6 says the corrected model would not be the best one.
- **Drop it.** The check gives no reason to. ADR-0104's question stays: if no decision would differ between 0.008 and 0.018, those years are better kept unread.
- **Finish the fifth part after the ceiling.** Refused: the ceiling was declared, and nothing is added after a result is seen.
- **Thin every cell to fit more worlds.** Refused by the plan: the list was ranked and each rank run whole or not at all.

## Limits

One set of exponents; in R78 the planted M 7.3 weighs about three times as much. In F about a quarter of scored targets lie where the curves differ, in H 11 %, because the hard law removes them. One pair of curves, one direction; the truth may be neither. The fifth rank stopped at the ceiling with 18 of 21 catalogues of one cell and none of the other, and judges nothing. The ceiling was overrun by 54 seconds.
The timing on single debugging draws was too low, which is why that rank was started at all. This check and the earlier one share their 21 processes of each kind and their 7 base slots, and every rule was written with the earlier results known.
In F a false gain of 0.003 would have been called "clearly smaller" in 76 to 96 % of redraws (71 to 97 % in H), so the verdict means "under 0.0045"; it is the intervals that lie under 0.003. By a reviewer's recomputation with the interval redrawn, a false gain of 0.0045 would have passed in about 1 redraw in 10, and the upper ends are nearer 90 % than 97.5 % limits.
`α` too low, and `α` too high by less than 0.3, were not cells. Bases start at the truth and are fitted on 1,600 days. No seismologist or statistician has read this.

## Review

Two agents that did not write the plan attacked its draft before it was committed: 26 findings, answered in plan § 10. The heaviest made the gradual fitted law the main world, gave plain ETAS its own age factors, and read a gain at a fixed `ψ` against the right-curve twin instead of against 0.
The program was written from the plan by an agent that did not write the plan; a slow reference for the drawing and for the plain-ETAS score by another that never saw the program. They disagreed once, on a tie decided by rounding, which was fixed in the program. A reader of the code found four wrong versions no mark would have caught; the marks were rebuilt to go through the counted path. All of this was before any counted unit.

After the result three more attacked it. One recomputed every gain, interval, word and the outcome from the units with its own program and random numbers, and made one counted catalogue again: all agree. One recounted the figures and checked the links. One attacked the statistics. Their 34 findings are answered in the page and here. The heaviest: the headline hangs on the narrow pass, which other intervals do not keep;
a fifth of the effect is repair of ETAS-I on one sequence, where the page had said the equal sizes were chance; F and H repeat M; the power figures were a best case; the difference of the two effects was read as a verdict on inflation, which the plan forbids; "a real run cannot show its `α`" was asserted, not shown; the test held no figure of the owner's page.

**The owner's limit of two calculations at once.** Before the counted run, two agents each started one calculation while their own count of python processes stood above two (7 and 5). For the first, a look afterwards found that only another project's server had matched the count. For the second no later look is recorded, so the limit may have been exceeded once, for the length of one calculation.
