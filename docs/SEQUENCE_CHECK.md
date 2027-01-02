# Would measuring "adapting to each sequence" mislead us?

**SYNTHETIC catalogues only. No earthquake row was read, fitted or scored, and nothing is registered.** Written 2026-12-31 with proposed
[ADR-0106](adr/0106-sequence-measurement-check.md). [Plan](../experiments/_sequence-measurement/plan.md) and [change of sizes](../experiments/_sequence-measurement/amendment-sizes.md), both committed before the counted run; [evidence](evidence/sequence_check.json).

> **Note, 2027-01-01.** The check this page asks for in decision 2 and § 5 has been run: [SEQUENCE_WRONG_CURVE](SEQUENCE_WRONG_CURVE.md), proposed [ADR-0109](adr/0109-sequence-wrong-curve.md), SYNTHETIC. Told a curve wrong by as much as the two candidates differ, the tool was not found to mislead, for the exponents of R44, on the same 21 simulated processes as here, and by 0.0001 in one condition; a false gain of 0.003 would have passed. A base whose `α` was made 0.3 too high does mislead (0.006 to 0.008 with nothing to find), and ETAS-I told that curve is 0.012 to 0.015 behind plain ETAS. The advice below, to wait, stands; that page gives today's reasons. Nothing else on this page is altered.

> **Added 2027-01-01:** the advice here, to wait, is replaced by [SEQUENCE_GO_OR_STOP](SEQUENCE_GO_OR_STOP.md) ([ADR-0114](adr/0114-sequence-go-or-stop.md), proposed): stop.

## 1. One page for the owner

**The question.** After a large earthquake, a forecast can correct itself from what the sequence has done so far. Track T5 might measure, once, on California 1990 to 1998, how much that gains. We expect little: 0.009 to 0.018 nats an event (0.01 nats is
about 1 % more probability given to each earthquake that happened). Would our tool also show such a gain when there is nothing to find?

**The answer: not in the worlds tried.** We made catalogues in which no sequence differs from another, and ran the whole measurement on them.

| | Gain shown, nats an event |
|---|---|
| Nothing to find, six kinds of catalogue, 21 of each | **−0.0002 to +0.0007** on average; the highest upper limit is 0.0024 |
| The bar fixed beforehand | 0.0045 |
| Sequences made to differ as much as published, one set of exponents | **0.018** on average; range for that average 0.010 to 0.028, which may be too narrow |

This says how the tool behaves. It does not say that real sequences differ.

**The real measurement is made once, and one catalogue is a rough guide.** With nothing to find the tool switched itself off in 90 of 126 catalogues and showed exactly 0. Of the 36 where it stayed on, 4 showed 0.0045 or more and 1 showed 0.009 or more. With real differences single catalogues ran from −0.003 to 0.071: 17 of 21 reached 0.0045, and 3 showed no gain.

**Should the measurement be made?** By the rule we fixed beforehand, it *may be put to you*: one reason to refuse it is gone. **Our advice, which is a judgement and not part of that rule, is: not now.**

- **The curve for missing early events was hardly tested.** All but 2 catalogues used the right curve. The published curve, which the runner would use, **failed this project's own checks on 1990 to 1998**, the very years to be measured. A curve fitted on 1981 to 1990 passed them,
  at the price of dropping 4,697 of 19,689 rows ([evidence](evidence/completeness_curve_comcat25.json)). It lies higher, by 1.6 magnitude units after one hour, 0.9 after a day and 0.5 after a week; we tried 0.3. A wrong curve made false claims in an earlier, simpler check ([ADR-0102](adr/0102-t5-on-whole-sequences.md)).
- **The model being corrected is not the best one.** Plain ETAS that is told the curve beat it by 0.005 to 0.010 ([ADR-0103](adr/0103-fitted-etas-i-and-missing-events.md)). A gain of 0.018 may be half repair.
- **One number could not tell us which side we are on.** 0.02 is proposed as worth acting on. The average in our test was 0.018, yet 8 of 21 single catalogues passed 0.02. And the read spends 1990 to 1998 for good.

**What it would cost.** About 2 to 3 processor hours, ceiling 6: 0.9 to 1.4 for the simpler ETAS-I by the design's estimate, and about 0.7, at most 1.8, for plain ETAS, a figure carried over from another catalogue. The sequences themselves take under a minute. About 2.9 hours more to show the regional correction (C3) beside it, which is not built into the runner. Before it, the first fit
(ADR-0097), 4 to 7 hours. No money and no large download. And the years 1990 to 1998, once.

**What you have to decide**

1. **Make the measurement, wait, or drop it?** We advise waiting. Nothing breaks if you do not answer.
2. **If you wait, may we finish the cheap part first?** It needs no yes: roughly 2 to 4 processor hours on SYNTHETIC catalogues with a wrong curve, by as much as the two curves above differ, with plain ETAS beside it and two smaller gaps closed (§ 5). We would do that next.
3. **Only if you say yes to the measurement:** an upper limit on productivity or none (both passed; we would take none, the simpler); which curve and which base model (another choice than the published curve and E1 needs a change of code); whether it may go ahead while gate S2(a) is undecided; and the other open fields of the
   [draft](../experiments/_drafts/sequence-adaptation/preregistration.draft.yaml). It also needs a registered scorer for this kind of score. The runner refuses until there is one.

## 2. What was run

**The device**, `rupture.scoring.recorded_event.sequences`. A sequence opens at a recorded M ≥ 5.0 more than 100 km from the first event of every open sequence, and lasts 30 days. Nothing later can change that.
*B* is fitted ETAS-I with three factors by age, fitted on earlier sequences and then frozen. *A* multiplies B by `c (1 + ψN)/(1 + ψL)`: `N` is how many events of the sequence so far are credited to triggering, `L` how many were expected. `c` and `ψ` are fitted on earlier sequences; `ψ` = 0 means no adapting.

**The worlds**, in California's benchmark polygon, with 9 years of sequences to fit on and 8 to score, 41 to 49 scored sequences on average and 23 to 69 in a single catalogue, and an M 6.9 and an M 7.3 planted in them:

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

- **Why so little is shown by mistake:** in 90 of these 126 catalogues the earlier sequences already chose `ψ` = 0, and the gain is then zero by construction. In the other 36 the cells average −0.0013 to +0.0021. None of them chose `ψ` above 0.03; 18 of 21 P catalogues chose 0.1 or more.
- A zero can hide something. A reviewer forced `ψ` = 0.01 on five debugging draws of B, R78: 0.0037 on average, nearly all from one draw. The same test gave 0.0002 and 0.0007 in two other cells.
- **Single large sequences make the false gain there is.** In B, R44 one unplanted M 7.0 sequence gave 9.2 of the cell's 12.8 nats. The planted M 7.3 sequences there average 0.0047 on 1,100 targets, just above the bar (0.0045 with the limit), and two of them give nearly all of it.
- The median catalogue of every cell with nothing to find shows 0. For P in R44 it is 0.014.
- All of P's gain comes from times; places add 0.0001.
- [PROGRAMME_REVIEW](PROGRAMME_REVIEW.md) § 4 asked for four worlds and a stricter bar, 0.003 on the upper limit. All six cells are under that bar. **Three of its four worlds were judged; the wrong curve was not.** The review was read after our plan was committed and judges nothing here.
- **A surprise.** The plan expected a false gain in E and B in R78, perhaps above the bar, because long ruptures make the fitted `α` too low. `α` did come out too low in all 14 fits (1.57 to 1.75, truth 1.80). The gain did not follow.

**The run ended at its ceiling**: 4 processor hours, less the half hour the plan keeps for reruns with a mean base. All judged cells are full. P and W in R78, which the plan only describes, got 2 of 8 catalogues, so **they settle nothing**. The program took them in turn, where the plan put P first; no verdict depends on it. No cell needed the rerun with a mean base.

## 4. The marks on the program

| Mark | Result |
|---|---|
| K1 B is A when nothing adapts | exactly 0. Passed |
| K2 a slow program by someone who had not read the device | agrees on 16 sequences in 4 catalogues. Passed |
| K3 no look-ahead | 200 instants, 1.7 million numbers, 0 changed; 214 fits, 0 changed. Passed. Added after a review: an event does not move its own rate, 41 of 41 |
| K4 three versions made to look ahead are caught | in rates **and** in expected counts at 100 of 100, 100 of 100 and 63 of 63 instants. Passed |
| K5 one owner for each target | none owned twice; overlap below 1e-14. Passed |
| K6 right where ETAS-I is right | expected over observed 0.992 ± 0.006 on 681 sequences; the mean of exp(gain) is 2.2 standard errors below 1. Passed |

**The code was changed once after the counted run.** CI refused two things in the device: matrix products in the geometry of the zones, which the engine bans, and one import. The evidence was made by commit `0ac7900`. With the changed code one stored catalogue of each of eight cells was computed again: the same targets, `ψ` and `c`, and no sequence's gain moved by more than 3e-10 nats. All marks were run again and give the same counts. The other counted catalogues were not computed again.

## 5. What this does not show

- **A wrong completeness curve.** Two catalogues, one direction, 0.3 units. Real doubt is up to five times that in the first hour.
- **A base whose `α` is too high.** This was known before the run to give a false gain of 0.005 to 0.008 (plan § 7, `α` 0.3 too high, a test without places). The fitted bases here were wrong by −0.22 to +0.05, so the run never met it. A reviewer's few draws with places agree: seven in R44 averaged about 0.004, two of them above 0.009. A real run has to report its `α`.
- **Fitting everything on the same rows.** Here the base came from other catalogues than those on which `ψ` was chosen. The real run would fit both on 1981 to 1990. Which way that moves the result is not known.
- **Plain ETAS was not run beside it.** The runner would report it; the check did not.
- Two sets of exponents, an even background, the true magnitude law, one shape of rupture, no location errors. Productivity that changes *within* a sequence, which ADR-0102 found adapting picks up, was not tried here.
- Seven bases and 21 catalogues a cell can miss a rare catalogue with a large false gain. Percentile intervals then end too low, and [ADR-0082](adr/0082-inference-under-clustering.md) suspends such intervals for claims on real data. Here they only judge a tool against a bar.
- Bases were fitted on 1,600 days and started at the truth. Two of the 42 (M and E in R44, one each) ended with the taper `τ` on its upper bound, 10⁸ days; both gave a gain of 0. None was replaced and no catalogue was drawn again. A real fit has nine years and does not know where to start.
- No seismologist or statistician has read this.
