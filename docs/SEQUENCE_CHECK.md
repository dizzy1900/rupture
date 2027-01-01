# Would measuring "adapting to each sequence" mislead us?

**SYNTHETIC catalogues only. No earthquake row was read, fitted or scored, and nothing is registered.** Written 2026-12-31 with proposed
[ADR-0106](adr/0106-sequence-measurement-check.md). [Plan](../experiments/_sequence-measurement/plan.md) and [change of sizes](../experiments/_sequence-measurement/amendment-sizes.md), both committed before the counted run; [evidence](evidence/sequence_check.json).

## 1. One page for the owner

**The question.** After a large earthquake, a forecast can correct itself from what the sequence has done so far. Track T5 might measure, once, on California 1990 to 1998, how much that gains. We expect little: 0.009 to 0.018 nats an event (0.01 nats is
about 1 % more probability given to each earthquake that happened). Would our tool also show such a gain when there is nothing to find?

**The answer: not in the worlds tried.** We made catalogues in which no sequence differs from another, and ran the whole measurement on them.

| | Gain shown, nats an event |
|---|---|
| Nothing to find, six kinds of catalogue, 21 of each | **−0.0002 to +0.0007** on average; the highest upper limit is 0.0024 |
| The bar fixed beforehand | 0.0045 |
| Sequences that really differ, as published | **0.018** [0.010, 0.028] |

The real measurement is made once, so single catalogues matter too. With nothing to find, 4 of 126 showed 0.0045 or more, and 1 of 126 showed 0.009 or more. With real differences 17 of 21 reached 0.0045, and 3 of 21 showed no gain.

**Should the measurement be made?** By the rule we fixed beforehand, it *may be put to you*: one reason to refuse it is gone. **Our advice is still: not now.**

- **The curve for missing early events was hardly tested.** All but 2 catalogues used the right curve. On real data nobody knows it: the published curve we would use and the one fitted on 1981 to 1990 differ by 0.9 magnitude units one day after a mainshock. A wrong curve
  made false claims in an earlier, simpler check ([ADR-0102](adr/0102-t5-on-whole-sequences.md)).
- **The model being corrected is not the best one.** Plain ETAS that is told the curve beat it by 0.005 to 0.010 ([ADR-0103](adr/0103-fitted-etas-i-and-missing-events.md)). A gain of 0.018 may be half repair.
- **The likely answer changes nothing.** It is below the 0.02 proposed as worth acting on, and it spends 1990 to 1998 for good.

**What it would cost.** About 1 to 1.5 processor hours for the simpler ETAS-I by the design's estimate, ceiling 6; the sequences themselves take under a minute. About 2.9 hours more to show the regional correction (C3) beside it, which is not built into the runner. Before it, the first fit
(ADR-0097), 4 to 7 hours. No money and no large download. And the years 1990 to 1998, once.

**What you have to decide**

1. **Make the measurement, wait, or drop it?** We advise waiting. Nothing breaks if you do not answer.
2. **If you wait, may we finish the cheap part first?** It needs no yes: about 1 to 2 processor hours on SYNTHETIC catalogues with a wrong curve, too high and too low, and with plain ETAS beside it. We would do that next.
3. **Only if you say yes to the measurement:** an upper limit on productivity or none (both passed; we would take none, the simpler); which curve; whether it may go ahead while gate S2(a) is undecided; and the other open fields of the
   [draft](../experiments/_drafts/sequence-adaptation/preregistration.draft.yaml). It also needs a registered scorer for this kind of score. The runner refuses until there is one.

## 2. What was run

**The device**, `rupture.scoring.recorded_event.sequences`. A sequence opens at a recorded M ≥ 5.0 more than 100 km from the first event of every open sequence, and lasts 30 days. Nothing later can change that.
*B* is fitted ETAS-I with three factors by age, fitted on earlier sequences and then frozen. *A* multiplies B by `c (1 + ψN)/(1 + ψL)`: `N` is how many events of the sequence so far are credited to triggering, `L` how many were expected. `c` and `ψ` are fitted on earlier sequences; `ψ` = 0 means no adapting.

**The worlds**, in California's benchmark polygon, with 9 years of sequences to fit on and 8 to score, 41 to 49 scored sequences each, and an M 6.9 and an M 7.3 planted in them:

| World | What is true | Base fitted to |
|---|---|---|
| M | all sequences alike; early events missing, by the curve the model is told | 7 other M catalogues |
| E | all alike; aftershocks of M ≥ 5 spread along a rupture; nothing missing | 7 other E catalogues |
| B | both | 7 other B catalogues |
| P | as M, but each event has its own productivity, scatter 1.05 as published | 7 other P catalogues |
| W | as M, but the true curve is 0.3 above the one the model is told | M's |
| C | ETAS-I's own law, for checking the program | the truth |

`R44` and `R78` are two published sets of exponents for California (α/β 0.44 and 0.78).

## 3. Results, no limit on productivity

| Cell | Catalogues | Gain, nats a target | 95 % interval | Catalogues where adapting was switched off (gain exactly 0) | Largest single catalogue | Plan's verdict |
|---|---|---|---|---|---|---|
| M, R44 | 21 | +0.0005 | −0.0001, 0.0013 | 13 | 0.0051 | clearly smaller |
| M, R78 | 21 | −0.0001 | −0.0004, 0.0001 | 15 | 0.0003 | clearly smaller |
| E, R44 | 21 | −0.0002 | −0.0005, 0.0000 | 18 | 0.0000 | clearly smaller |
| E, R78 | 21 | +0.0001 | −0.0002, 0.0005 | 16 | 0.0031 | clearly smaller |
| B, R44 | 21 | +0.0007 | −0.0002, 0.0024 | 14 | 0.0108 | clearly smaller |
| B, R78 | 21 | +0.0006 | −0.0001, 0.0018 | 14 | 0.0084 | clearly smaller |
| **P, R44** | 21 | **+0.0176** | 0.0102, 0.0283 | 1 | 0.0708 | the effect is found |
| P, R78 | **2 of 8** | 0.023 | not read | 0 | | described only |
| W, R78 | **2 of 8** | 0.001 | not read | 1 | | described only |

With a limit of 0.98 on the branching ratio nothing changes in the verdicts: the cells with nothing to find give −0.0003 to +0.0006, and P in R44 gives 0.0166 [0.0093, 0.0286]. The limit held at 42 % of P's targets.

- **Why so little is shown by mistake:** in most of these catalogues the earlier sequences already chose `ψ` = 0, and the gain is then zero by construction.
- **In the M 7.3 sequences planted in B, R44**, the false gain was 0.005, above the bar, on 1,100 targets. Those sequences are where a false gain would sit. They are few, so this is a hint.
- The median catalogue of every cell with nothing to find shows 0. For P in R44 it is 0.014.
- All of P's gain comes from times; places add 0.0001.
- PROGRAMME_REVIEW proposed a stricter bar, 0.003 on the upper limit. All six cells are under it too. It was read after our plan was committed and judges nothing here.

**The run ended at its ceiling**, 3.50 processor hours, as the plan has it. All judged cells are full. P and W in R78, which the plan only describes, got 2 of 8 catalogues, so **they settle nothing**. No cell needed the rerun with a mean base.

## 4. The marks on the program

| Mark | Result |
|---|---|
| K1 B is A when nothing adapts | exactly 0. Passed |
| K2 a slow program by someone who had not read the device | agrees on 16 sequences in 4 catalogues. Passed |
| K3 no look-ahead | 200 instants, 1.7 million numbers, 0 changed; 214 fits, 0 changed. Passed. Added after a review: an event does not move its own rate, 41 of 41 |
| K4 three versions made to look ahead are caught | in rates **and** in expected counts at 100 of 100, 100 of 100 and 63 of 63 instants. Passed |
| K5 one owner for each target | none owned twice; overlap below 1e-14. Passed |
| K6 right where ETAS-I is right | expected over observed 0.992 ± 0.006 on 681 sequences; the mean of exp(gain) is 2.2 standard errors below 1. Passed |

## 5. What this does not show

- **A wrong completeness curve.** Two catalogues, one direction, 0.3 units. Real doubt is three times that.
- **Plain ETAS was not run beside it.** The runner would report it; the check did not.
- Two sets of exponents, an even background, the true magnitude law, one shape of rupture, no location errors. Productivity that changes *within* a sequence, which ADR-0102 found adapting picks up, was not tried here.
- Seven bases and 21 catalogues a cell can miss a rare catalogue with a large false gain. Percentile intervals then end too low, and [ADR-0082](adr/0082-inference-under-clustering.md) suspends such intervals for claims on real data. Here they only judge a tool against a bar.
- Bases were fitted on 1,600 days and started at the truth. A real fit has nine years and does not know where to start.
- No seismologist or statistician has read this.
