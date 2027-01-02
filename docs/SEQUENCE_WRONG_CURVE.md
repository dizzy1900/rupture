# Does the sequence measurement mislead when it is told a badly wrong completeness curve?

**SYNTHETIC catalogues only. No earthquake row was read, fitted or scored, and nothing is registered.** Written 2027-01-01 with proposed
[ADR-0109](adr/0109-sequence-wrong-curve.md). It carries out decision 3 of proposed [ADR-0106](adr/0106-sequence-measurement-check.md). [Plan](../experiments/_sequence-wrong-curve/plan.md), committed before the code; [amendment](../experiments/_sequence-wrong-curve/amendment.md), committed before the first counted catalogue; [evidence](evidence/sequence_wrong_curve.json).

> **Added 2027-01-01:** the advice here, to wait, is replaced by [SEQUENCE_GO_OR_STOP](SEQUENCE_GO_OR_STOP.md) ([ADR-0114](adr/0114-sequence-go-or-stop.md), proposed): stop.

## 1. One page for the owner

**The question.** Track T5 might measure, once, on California 1990 to 1998, how much a forecast gains by correcting itself from what each aftershock sequence has done so far. The [earlier check](SEQUENCE_CHECK.md) found that our tool shows almost nothing when there is nothing to find.
But it nearly always told the model the right curve for the small aftershocks that go unrecorded in the first hours and days. The real measurement would tell it the published curve, and that curve failed this project's own checks on 1990 to 1998. The curve that passed lies higher: by 1.6 magnitude units after an hour, 0.9 after a day, 0.5 after a week.
So we made catalogues in which the truth is the higher curve, told the model the published one, and ran the whole measurement again.

*Words.* A gain of 0.01 nats is about 1 % more probability given to each earthquake that happened. *Plain ETAS* is the standard model of aftershocks. *ETAS-I* is the version the measurement would correct; it also tries to make up for the earthquakes that went unrecorded. *`α`* is the number in both that says how many more aftershocks a larger earthquake makes. "Lowest to highest" is the 95 % range for an average over 21 catalogues.

| What is true in the catalogues (21 of each) | Gain shown, nats an event | Lowest to highest |
|---|---|---|
| Nothing to find. Small events are lost as the curve that passed says | **+0.0003** | −0.0002 to +0.0009 |
| Nothing to find. Everything under the higher curve is lost, which is harsher than our checks found | **+0.0001** | −0.0003 to +0.0005 |
| The bar fixed beforehand | 0.0045 | |
| Sequences differ as much as published; model told the wrong curve | **+0.0172** | +0.0094 to +0.0279 |
| The same 21 catalogues with the model told the right curve | +0.0176 | +0.0101 to +0.0281 |
| Nothing to find, right curve, but the model's `α` is 0.3 too high (two ways of making such a model) | **+0.0060 and +0.0078** | +0.0037 to +0.0112 |

**1. Does a badly wrong curve make the tool mislead? Not found in what was tried; one condition for saying so was met by a hair.**

- With nothing to find, both kinds of catalogue stay far under the bar, and under the stricter 0.003 of the programme review.
- Our rule, fixed beforehand, had several conditions for "not found to mislead". One of them, in the harsher kind of catalogue with a limit on productivity switched on, was met by 0.0001. Had it failed, the answer would read "not settled". The main kind of catalogue has no such weakness (§ 3).
- These are the same 21 simulated histories as in the earlier check, recorded under another law. So this is not a second independent test. What it adds is what changes when the truth moves to the higher curve: −0.0002 (−0.0007 to −0.0000).
- A false gain of 0.003 could have passed our verdict; only one of 0.0045 or more was likely to be caught (§ 6).
- Not tried: the other published set of model settings (R78), where the largest earthquake weighs about three times as much in the score; a curve wrong in the other direction; a real effect under the harsher law; freshly drawn histories.

**2. Does it still find a real effect? Yes.** With the wrong curve it shows 0.0172 where the right curve gave 0.0176. That comparison cannot separate a false gain from a lost one. Our measure of what the wrong curve adds, once the tool is adapting, is −0.0003 (−0.0013 to +0.0007). A small loss is hinted at (the gain is lower in 14 of 21 catalogues) and not established.

**3. Does plain ETAS explain the gain? Partly, and ETAS-I is the weaker model to correct.**

- Most of the gain is not special to ETAS-I: when we let plain ETAS adapt instead, it gained 0.0135 (0.0087 to 0.0185) where sequences differ, and 0.0001 where they do not.
- The rest of the 0.0172 is repair of ETAS-I. About a fifth of the whole gain comes from one small sequence of 12 events on which ETAS-I fails badly and plain ETAS does not; there, adapting only wins back what plain ETAS has anyway.
- ETAS-I, told this curve, is **behind plain ETAS by 0.012 to 0.015 nats an event**, with or without anything to find. So ETAS-I after adapting is not shown to beat plain ETAS that does not adapt: +0.0024 (−0.0043 to +0.0102). Plain ETAS after adapting beats ETAS-I after adapting by 0.0112 (0.0071 to 0.0152), in 20 of 21 catalogues.
- By our rule fixed beforehand, whether plain ETAS gives at least half of the gain is "not settled".

**4. One thing was found that does mislead: an `α` that is 0.3 too high.** With the right curve and nothing to find, the tool then shows 0.0060 to 0.0078, above the bar. This was known from a simpler test; it is now measured in the real engine. Fitting the model's other numbers again does not remove it.
In these catalogues no fit made that error: the 28 fitted values of `α` ended between 0.19 too low and 0.02 too high. So an error of 0.3 upward is far from anything seen here. But how a real run could show that its `α` is not too high has not been worked out, and only 0.3 was tried.

**5. Fitting the model on the very rows that later choose how much to adapt**, as a real run would: no harm seen. Only 2 or 3 of the 7 pairs of catalogues adapted at all, so this would show only a very large harm.

**Should you still wait? Yes.** This check could narrow one reason for waiting; by its own plan it could not have ended the wait.

- *The curve was hardly tested* (ADR-0106's first reason). Narrowed: for this pair of curves, in this direction, with one set of model settings, the tool was not found to mislead.
- *The model being corrected is not the best one.* Seen again: 0.012 to 0.015 behind plain ETAS when both are told this wrong curve. With the right curve we had measured 0.005 to 0.010. How much of the difference the curve causes was the part of this run that the time limit cut off.
- *One number could not tell 0.018 from 0.02.* Unchanged: with an average of 0.017, 6 of 21 single catalogues passed 0.02.
- *An `α` that is too high.* Known before, now measured: 0.006 to 0.008 of false gain at an error of 0.3.

**Where we may be wrong.** *Too cautious:* the answer by our rule is the clean one; all of these reasons were known in some form before; the `α` error we fear is 14 times the largest upward error any fit here made. *Too confident:* 21 shared histories and 7 fitted models; one set of model settings; a condition met by 0.0001; a fifth of the "real effect" is one sequence on which ETAS-I fails.

**What would still be needed before 1990 to 1998 could be read**

1. A way to show that the real model's `α` is not too high, or a measurement that does not depend on it. Neither is designed.
2. A choice of model to correct. We lean to plain ETAS with ETAS-I beside it. But the tool on plain ETAS was checked for false gain in one kind of catalogue only (+0.0001), not under the harsher law and not with `α` too high. The runner corrects ETAS-I only; changing that is a change of code and of the draft registration. **The runner was not changed here.**
3. The same check with the other set of model settings (R78).
4. As before: a registered scorer for this kind of score, the open fields of the draft, the first fit (ADR-0097), and an answer to whether any decision would differ between a gain of 0.008 and one of 0.018.

**What it cost.** 4.0 processor hours on SYNTHETIC catalogues: 54 seconds over the ceiling. No money, no download. Of eight parts planned, three were left out before the run for lack of room (a real effect under the harsher law; R78 and fresh histories; the opposite direction). Four ran whole. The fifth, plain ETAS on the right-curve catalogues, was cut off by the ceiling and judges nothing.

**What you have to decide**

1. **Make the measurement, wait, or drop it?** We advise waiting. Nothing breaks if you do not answer.
2. **If you wait, may we plan the next cheap part?** SYNTHETIC, a new plan first, roughly 3 to 4 processor hours by the times measured here: R78; `α` wrong by 0.1 and 0.2 in both directions; the part the ceiling cut off; and the tool on plain ETAS under the harsher law and with `α` too high.
3. **If the measurement is ever made, on which model?** We lean to plain ETAS, with ETAS-I beside it. That needs your yes to a change of the runner, and point 2 first.

## 2. What was run

**The device** is `rupture.scoring.recorded_event.sequences`, unchanged, as [SEQUENCE_CHECK](SEQUENCE_CHECK.md) § 2 describes it. *B* is a fitted base with three factors by age. *A* multiplies B by `c (1 + ψN)/(1 + ψL)`; `c` and `ψ` are chosen on the sequences of days 1,000 to 4,287 and scored on later ones. `ψ` = 0 means no adapting. The *gain* is A less B, in nats over scored targets.

**The two curves.** After a recorded event of magnitude `M`, `t` days later, an event has to reach

- **D**, the published curve, which the runner declares as a hard threshold: `M − 4.5 − 0.75 log10 t`;
- **U**, the curve that passed: `M − 3.6 − 1.25 log10 t`. It was fitted as the upper edge of a gradual law: at U 98 % of events are recorded, 1.3 units lower half of them.

**The model is always told D.** Every new catalogue is the same drawn process as the earlier catalogue of the same index, recorded under another law, so differences are paired.

| World | What is true | Recorded under | Rows recorded, of 716,574 events | Scored targets | Of them at instants where U is above D |
|---|---|---|---|---|---|
| **F** (the main case) | all sequences alike | U as fitted, gradual | 703,628; 904 of them under the declared level | 17,530 | 4,300 (25 %) |
| **H** (a stress test) | all alike | U as a hard threshold | 665,181 | 14,870 | 1,629 (11 %) |
| **FP** | each event its own productivity, scatter 1.05 as published | U as fitted | 703,571 of 716,940; 1,000 under the declared level | 17,562 | 4,106 (23 %) |
| M, P (the twins) | as F, as FP | D, the curve the model is told | 711,428; 711,622 | 17,976; 18,065 | 4,736 (26 %); 4,592 (25 %) |
| **A** | as M | D | 711,428 | 17,976 | 4,736 (26 %) |
| **S** | F's catalogues 0 to 6 | U as fitted | | | |

**The stress test scores few targets where the curves differ**: the hard law removes most of them, so H's 11 % is less than half of F's share.

**Bases.** For F and FP, ETAS-I (E1, the runner's base) and plain ETAS (E0: every recorded row a source at weight 1) were each fitted on 7 other catalogues of the same world, told D. H has E1 alone. The twins use the committed bases of the earlier run. A uses M's committed bases with `α` raised by 0.3 (*shifted*; they end 0.29 to 0.34 above the truth, because M's own fits were not exact), and bases fitted again with `α` held at the truth + 0.3 (*refitted*).
S fits E1 on the catalogue's own rows before day 4,287. No fit was refused or replaced. Four of the 35 fitted E1 bases (slot 1 of F, of H and of A's refit, and slot 5 of H) ended with the taper `τ` on its upper bound, as slot 1 of M had in the earlier run; they are kept.

Exponents of row **R44** (`α/β` 0.44, branching ratio 0.94) only. An M 6.9 is planted in the fitted span and an M 7.3 in the scored one.

## 3. Results

T, the bar, is 0.0045 under both limits. Intervals are 95 % percentile ones over 7 bases and 21 catalogues, 10,000 resamples.

**No limit on productivity**

| Cell | Gain, nats a target | 95 % interval | Catalogues at exactly 0 | Largest single catalogue | Plan's verdict |
|---|---|---|---|---|---|
| **F** | +0.0003 | −0.0002, +0.0009 | 13 | 0.0048 | clearly smaller |
| **H** | +0.0001 | −0.0003, +0.0005 | 16 | 0.0026 | clearly smaller |
| M, the twin of both | +0.0005 | −0.0001, +0.0013 | 13 | 0.0051 | (as committed) |
| **FP** | +0.0172 | +0.0094, +0.0279 | 0 | 0.0726 | the effect is found |
| P, its twin | +0.0176 | +0.0101, +0.0281 | 1 | 0.0708 | (as committed) |
| **A**, shifted | +0.0078 | +0.0051, +0.0112 | 0 | 0.0333 | **comparable** |
| **A**, refitted | +0.0060 | +0.0037, +0.0090 | 0 | 0.0299 | **comparable** |

**With a limit of 0.98 on the branching ratio**

| Cell | Gain | 95 % interval | Catalogues at exactly 0 | Largest single catalogue | Plan's verdict |
|---|---|---|---|---|---|
| **F** | +0.0004 | −0.0003, +0.0014 | 13 | 0.0057 | clearly smaller |
| **H** | +0.0002 | −0.0011, +0.0012 | 15 | 0.0054 | clearly smaller |
| M | +0.0006 | −0.0001, +0.0017 | 13 | 0.0069 | |
| **FP** | +0.0163 | +0.0086, +0.0281 | 0 | 0.0785 | the effect is found |
| P | +0.0166 | +0.0091, +0.0282 | 1 | 0.0768 | |
| **A**, shifted | +0.0077 | +0.0050, +0.0111 | 0 | 0.0337 | **comparable** |
| **A**, refitted | +0.0061 | +0.0038, +0.0092 | 0 | 0.0305 | **comparable** |

The limit held at 44 % of FP's targets.

**The outcome by the plan's table is row 3 under both limits**, and the plan wants it said in one sentence:
**In what was tried, a curve this wrong was not found to make the tool mislead: where there is nothing to find it shows +0.0003 under the fitted law and +0.0001 under the hard one, with upper ends of 0.0009 and 0.0005 (0.0014 and 0.0012 with the limit) against a bar of 0.0045; a false gain of 0.003 would have passed this verdict in most redraws and one of 0.0045 in about one in ten (§ 6); and the exponents of R78, the opposite direction, the effect under the hard law and fresh processes were not tried.**
No rider applies. A's verdict and size belong to the same paragraph: **comparable**, so a real run has to show that its `α` is not too high, and how it could do that from its own fit is not designed. A less M on the same rows is +0.0073 [+0.0046, +0.0106] with the shifted base and +0.0056 [+0.0032, +0.0083] with the refitted one.

- **The upper limits are also under 0.003**, the programme review's bar, in F and H under both limits. The 99.5th percentiles of the same resamples are 0.0012 and 0.0018 (F), 0.0007 and 0.0015 (H).
- **Single catalogues.** In F, 1 of 21 shows 0.0045 or more with no limit and 2 with the limit; in H, 0 and 1. None shows 0.009. In A, 14 and 13 of 21 show 0.0045 or more with no limit, and 8 and 5 show 0.009 or more.
- **Why so little is shown:** as in the earlier check, the earlier sequences chose `ψ` = 0 in 13 of F's 21 catalogues and in 16 of H's; none chose more than 0.03 without the limit. Of FP's, 15 chose 0.1 or more. In A all 21 chose `ψ` above 0.
- **F, H and the earlier M are the same 21 processes, so their intervals repeat one another and are not three tests.** F's catalogue gains correlate 0.89 with M's, and the same 13 catalogues are at exactly 0. The rules were written knowing M, and F could hardly have failed them unless the wrong curve itself added a gain.
  What this check adds is the paired change when the truth is moved to the higher curve: F less M is −0.0002 [−0.0007, −0.0000] with no limit and −0.0002 [−0.0005, +0.0000] with it; H less M is −0.0004 [−0.0013, +0.0004] and −0.0004 [−0.0022, +0.0010]. These differences at the chosen `ψ` were worked out after the result at a reviewer's request, from the stored units, and judge nothing.

**The gain at each fixed `ψ`, less the right-curve twin's at the same `ψ`** (nats a target, with the 95 % interval). A zero can hide a gain; this cannot. Adapting where there is nothing to adapt to costs score in both twins alike, so only the difference is read.

No limit:

| `ψ` | F less M | H less M | FP less P | A shifted less M |
|---|---|---|---|---|
| 0.01 | −0.0001 [−0.0004, +0.0002] | −0.0000 [−0.0005, +0.0005] | −0.0010 [−0.0033, +0.0000] | +0.0045 [+0.0034, +0.0058] |
| 0.03 | −0.0001 [−0.0006, +0.0005] | +0.0002 [−0.0008, +0.0011] | −0.0007 [−0.0019, +0.0003] | +0.0089 [+0.0069, +0.0111] |
| **0.1** | **−0.0003 [−0.0013, +0.0007]** | **+0.0000 [−0.0015, +0.0014]** | −0.0005 [−0.0013, +0.0004] | +0.0135 [+0.0108, +0.0163] |
| 0.3 | −0.0007 [−0.0018, +0.0005] | −0.0021 [−0.0037, −0.0005] | −0.0004 [−0.0014, +0.0006] | +0.0166 [+0.0133, +0.0201] |
| 1 | −0.0026 [−0.0043, −0.0010] | −0.0090 [−0.0112, −0.0070] | −0.0011 [−0.0025, +0.0002] | +0.0176 [+0.0140, +0.0213] |

With the limit of 0.98:

| `ψ` | F less M | H less M | FP less P | A shifted less M |
|---|---|---|---|---|
| 0.01 | +0.0001 [−0.0002, +0.0004] | −0.0000 [−0.0007, +0.0006] | −0.0005 [−0.0010, +0.0000] | +0.0044 [+0.0033, +0.0056] |
| 0.03 | +0.0002 [−0.0006, +0.0012] | +0.0006 [−0.0010, +0.0025] | −0.0006 [−0.0015, +0.0004] | +0.0087 [+0.0063, +0.0113] |
| **0.1** | **+0.0010 [−0.0006, +0.0024]** | **+0.0022 [−0.0003, +0.0044]** | −0.0013 [−0.0026, +0.0001] | +0.0103 [+0.0069, +0.0137] |
| 0.3 | +0.0008 [−0.0005, +0.0020] | +0.0003 [−0.0032, +0.0034] | −0.0011 [−0.0023, +0.0002] | +0.0059 [+0.0016, +0.0103] |
| 1 | −0.0026 [−0.0043, −0.0010] | −0.0095 [−0.0142, −0.0052] | −0.0028 [−0.0043, −0.0013] | +0.0034 [−0.0011, +0.0078] |

`ψ` = 0.1 is what FP's catalogues chose most often under both limits, so that row is the plan's *ride-along*: what the wrong curve adds once something real has made the tool adapt. It is "none shown, under T" for F and for H under both limits. (With the limit FP chose 0.1 in 11 catalogues and 0.3 in 8.)

**The narrow pass, on which the headline hangs.** Row 3 needs H's ride-along to be "none shown, under T". With the limit of 0.98 it is +0.0022 [−0.0003, +0.0044], and its upper end is 0.0001 under T. Had it reached T, the outcome under that limit would be row 4, "not settled", and so would the headline.

- **A ride-along of about +0.002 under the hard law with the limit is indicated, not merely possible**: H is above its twin in 17 of 21 pairs (sign test p = 0.007; 0.03 after allowing for the four ride-alongs named beforehand), and up to 0.0044 is inside the interval. Of the 20 fixed-`ψ` rows of F and H it is the only one above its twin in more than 14 of 21 pairs.
- **The pass depends on how the interval is made.** Two reviewers tried others after the result: with other random numbers the percentile interval stays under T in about 98 % of runs; it also holds with equal weights for catalogues and with a BCa interval. It crosses T, which would give row 4, with a basic or a normal bootstrap interval, a t interval over the 7 bases, a 99 % interval, the largest catalogue dropped, or any one of bases 1, 2, 3, 4 or 6 left out.
- The plan fixed the percentile interval, so the outcome stands as row 3. **Read it as: row 3 by a margin that other reasonable choices do not keep, under a law harsher than our checks found.**
- **F, the main case, has no such weakness**: its ride-along with the limit is +0.0010 [−0.0006, +0.0024], above its twin in 14 of 21 pairs, and −0.0003 [−0.0013, +0.0007] without it.
- A ride-along of 0.002 is not small beside what ADR-0106 calls decisive (0.018 against 0.02). It is under the bar because the bar was set at a quarter of the expected effect, before the code.
- At large `ψ` the wrong curve costs score (F and H at `ψ` = 1; H at 0.3 without the limit: "below 0"). No catalogue of F or H chose such a `ψ`.

**`I`, the effect under the wrong curve less the effect under the right one.** −0.0005 [−0.0018, +0.0009] with no limit; −0.0003 [−0.0020, +0.0018] with the limit. The plan describes it and does not judge by it: it nets lost targets and lost signal against false gain.
FP is below P in 14 of 21 pairs with no limit and 13 with it, and all ten rows of FP less P in the tables above are negative; total nats fall by 5 % (301.6 against 318.8) and targets by 3 %. So a small loss is indicated and not established. The plan's measure of inflation is the ride-along of F above.

## 4. Plain ETAS on the same targets

Plain ETAS was fitted on the same base catalogues, told the same curve, and followed over identical targets. *E0f* is plain ETAS with three age factors of its own, so that it is given what B is given. No limit on productivity; with the limit the figures move by about 0.002 at most and no word changes.

| | F, nothing to find | FP, the effect |
|---|---|---|
| The gain from adapting ETAS-I (A less B), as the tool reports it | +0.0003 [−0.0002, +0.0009] | +0.0172 [+0.0094, +0.0279] |
| Plain ETAS with factors less B (`e_f`) | **+0.0120 [+0.0058, +0.0213]** | **+0.0148 [+0.0063, +0.0254]** |
| A less plain ETAS with factors | −0.0117 [−0.0211, −0.0054]: below 0 | +0.0024 [−0.0043, +0.0102]: **not settled** |
| A less plain ETAS without factors (the runner's `over_e0`) | −0.0131 [−0.0219, −0.0067] | +0.0036 [−0.0030, +0.0105] |
| B less plain ETAS without factors | −0.0133 [−0.0221, −0.0071] | −0.0136 [−0.0265, −0.0032] |
| The gain from adapting plain ETAS | +0.0001 [−0.0006, +0.0009] | **+0.0135 [+0.0087, +0.0185]** |

By the plan's words for FP: whether A is ahead of plain ETAS is **not settled**; whether plain ETAS gives at least half of the gain is **not settled** (`e_f` less half the gain: +0.0062 [−0.0011, +0.0131]).

The rest of this section was worked out after the result from the stored units, partly at reviewers' request. It describes and judges nothing.

- **How much of the gain is repair of ETAS-I.** In F the deficit of ETAS-I is there and the tool shows almost nothing, so the deficit alone was not found to make a gain; but in F adapting is switched off in 13 of 21 catalogues, so a repair could hardly show there.
  In FP, adapting ETAS-I gains more than adapting plain ETAS by +0.0036 [−0.0020, +0.0135], in 13 of 21 catalogues. Nearly all of that is one sequence: in catalogue 8 an unplanted M 5.6 with 12 scored targets gives 58.9 of FP's 301.6 nats, a fifth of the effect. On those 12 targets plain ETAS without adapting is 61.3 nats ahead of B, and adapting plain ETAS gains 2.0.
  So there adapting wins back what plain ETAS has anyway. Without catalogue 8 the two gains are 0.0144 and 0.0139. The same sequence gives 56.4 of the right-curve twin's 318.8 nats, so this is ETAS-I on that process, not the wrong curve. **ADR-0106's "may be half repair" is partly borne out: about a fifth here, resting on one sequence.**
- **Adapted plain ETAS less adapted ETAS-I** in FP: +0.0112 [+0.0071, +0.0152], above 0 in 20 of 21 catalogues.
- **Where the deficit of ETAS-I lies.** The planted M 7.3 sequences, after which the curves differ longest, hold 6 % of the targets and 38 % (F) and 32 % (FP) of `e_f`. Without them `e_f` is +0.0079 [+0.0023, +0.0174] in F and +0.0108 [+0.0017, +0.0222] in FP, which is where ADR-0103 had it with the right curve (0.005 and 0.010 in its two worlds).
  That fits the excess being the wrong curve's doing. If so, declaring the right curve would be a remedy beside changing the base; this run does not judge between them.
- **The unfinished fifth part points the same way, and judges nothing.** On the 18 right-curve catalogues that were finished, `e_f` is 0.0061; on the same 18 under the wrong curve it is 0.0148, higher in 16 of 18. No interval, no word: by the amendment an unfinished rank gives no verdict.
- `e_f` came out above what the plan expected (0 to 0.010).
- ETAS-I drops every row under the declared level as a source; plain ETAS keeps them. F has 904 such rows, which the worlds of the earlier check could not have.
- **The tool on plain ETAS was checked for a false gain in F only** (+0.0001 [−0.0006, +0.0009]): not in H, not with `α` too high, not in S.

## 5. A base whose `α` is too high, and a base fitted on the rows that choose `ψ`

**A.** The earlier page knew from a simple test without places that `α` 0.3 too high gives a false gain of 0.005 to 0.008, and that its own fitted bases had never had such an error. Here the error was put in on purpose, in the real engine, with places, on M's 21 catalogues:

| Base | Gain where there is nothing to find | Less M on the same rows, paired | Pairs above 0 |
|---|---|---|---|
| Shifted: `α` + 0.3, the branching ratio kept | +0.0078 [+0.0051, +0.0112] | +0.0073 [+0.0046, +0.0106] | 20 of 21 |
| Refitted: `α` held at 1.325, eight parameters fitted | +0.0060 [+0.0037, +0.0090] | +0.0056 [+0.0032, +0.0083] | 20 of 21 |

With the limit of 0.98: +0.0071 and +0.0055 less M, 19 of 21 pairs. Five of the 7 bases are at or above T by themselves, under either base and either limit. The plan expected 0.000 to 0.004 with the refitted base; it is more.

**Where the fitted `α` ended in this run**, less the truth 1.025: F −0.024 to +0.021; FP −0.185 to +0.019; H −0.098 to −0.074; S −0.048 to +0.002. So everything tried here that is wrong in the model's picture (the curve, scattered productivity) moved the fitted `α` down, not up, and +0.3 is 14 times the largest upward error of the 28 fits.
What could make a real `α` too high by 0.3 is not known to us. **An `α` that is too low by 0.1 to 0.2, which is the direction these fits erred in, was not a cell**; H, whose bases are about 0.08 low, shows +0.0001. How small an upward error is harmless is not known either: only 0.3 was tried.

**S.** On F's catalogues 0 to 6, E1 fitted on the catalogue's own rows before the split, less E1 fitted on another catalogue. Seven differences in nats a target: five at exactly 0, then +0.0002 and −0.0003 with no limit (mean −0.00001); four at exactly 0, then +0.0004, +0.0009 and +0.0003 with the limit (mean +0.0002).
A difference is exactly 0 where adapting was off under both bases, so only 2 and 3 of the 7 pairs say anything. No part of the plan's warning applies. S changes the rows and the length of the fit together and cannot tell them apart.

## 6. What these sizes would have missed

Worked out after the result from the measured spread, as the plan ordered, and labelled so.

- **By the method the amendment fixed** (every catalogue moved by the same amount, the interval's width kept): in F a false gain of 0.0045 would have been called "clearly smaller" in 0.1 % of redraws with no limit and 0.5 % with it; a false gain of 0.003 in 96 % and 76 %. In H: 2 % and 3 % at 0.0045, and 97 % and 71 % at 0.003. **So the verdict alone means "under 0.0045", not "under 0.003"**; it is the interval, which ends at 0.0009 and 0.0014 in F, that lies under 0.003.
- **That method flatters.** A reviewer drew the interval again in every redraw, with its own program; we did not repeat it. Then a false gain of 0.0045 that is the same in every catalogue passes in about 1 redraw in 10. Shaped like the false gain measured in A, about 1 in 20.
  Carried by a kind of catalogue that occurs once in 21, about 1 in 3, because such a catalogue is absent from 21 with probability 0.36; that would need a single catalogue several times more extreme than any seen with nothing to find in either check.
- **The upper ends are nearer 90 % than 97.5 % limits.** With 7 bases, three of them all at zero, the same reviewer's simulation has the two-stage percentile upper end below the true mean in 8 % of samples against a nominal 2.5 %. Sounder intervals for F and H still end at about 0.0015 or lower, well under 0.003.
- **A:** with no false gain at all it would have been called comparable in 2 % (refitted) to 9 % (shifted) of redraws, by the amendment's method.
- The standard errors of the ride-along were 0.0005 to 0.0012, under the 0.0023 above which the plan says its word could hardly have been reached.
- **Shared processes.** F, H and A use the 21 processes of M, and FP those of P (§ 3). This check and the earlier one have together seen 21 processes of each kind and 7 base slots, not twice that. A kind of catalogue that occurs once in 10 is absent from all of them with probability 0.11.
- A less plain ETAS has a standard error of 0.004: it cannot be told from 0 within about 0.008.

## 7. What was left out, and what this does not show

- **Rank 5 is unfinished and judges nothing.** The run stopped at its ceiling with 18 of 21 catalogues of plain ETAS on P and none on M. The one thing said from those 18 units is in § 4, as a description. Finishing it would cost about 0.6 processor hours under a new plan.
- **Left out before the run, by rank:** the effect under hard U (6), so there is no direct measure of inflation under the hard law; F with the exponents of R78, and F on fresh processes (7); the opposite direction, a declared curve above the truth (8).
- **One set of exponents.** In R78 the planted M 7.3 gives about 17 % of scored targets against 6 % here, so the earthquake after which the curves differ most weighs about three times as much.
- **One pair of curves in one direction.** U's own 95 % range at one day is 2.8 units wide; the truth may be neither curve.
- An even background, the true magnitude law, no long ruptures together with the wrong curve, no location error. Productivity that changes within a sequence was not tried. Bases start at the truth and are fitted on 1,600 days.
- Every rule was written with the earlier results known. Intervals are percentile ones and end too low (§ 6; [ADR-0082](adr/0082-inference-under-clustering.md)); here they judge a tool against a bar, not a claim on data.
- **The ceiling was overrun by 54 seconds**: 4.015 processor hours, because the program looks at the clock between units. Ranks 1 to 4, which are all that is judged, took 3.53. Timing on debugging draws and the marks are outside it, as the plan says.
- **The timing was too low.** One draw of each kind gave 3.46 hours for ranks 1 to 5; they would have needed about 4.6, because the fits took 1.3 to 1.8 times as long as the one timing draw of each. So the amendment let rank 5 start, and it could not finish. Ranks 1 to 4 were run first and lost nothing by it. The plan's hours for the ranks left out are too low by as much.
- No seismologist or statistician has read this. It says how the tool behaves on these worlds, not what real sequences do.

## 8. What the plan expected, and the surprises

The plan wrote its expectations down before any gain was seen. Met: F's gain and its count of `ψ` above 0; the twins at `ψ` = 0.1; both ride-alongs with no limit; FP found, its size, `I` and its most frequent `ψ`; the gain from adapting plain ETAS within 0.005 of the gain from adapting ETAS-I; the fitted `α` low under hard U and near the truth under the fitted law; under hard U a first age factor of 0.5 to 0.9 in the middle (median 0.79, range 0.64 to 1.16); A with the shifted base.

Not met:

- **H.** Expected 0 to +0.006 and "not settled or comparable", because hard U removes most targets of the first day after the M 7.3. It is +0.0001 and clearly smaller; `ψ` was above 0 in 5 catalogues where 8 to 16 were expected. "More than half of any gain in the planted sequences" cannot be read: the planted sequences give +3.4 nats and the whole cell +1.5.
- **The outcome.** Expected row 2 or row 4; it is row 3, narrowly (§ 3).
- **`e_f`**, above the expected range in both worlds (§ 4).
- **A with the refitted base**, above the expected range (§ 5).

## 9. The marks on the new code

| Mark | Result |
|---|---|
| N1 the earlier results come back | 8 earlier catalogues drawn again bit for bit (219,803 rows). All 42 twins of the run give the committed choices and counts; the largest difference in a sequence's gain is 9.7e-6 nats, tolerance 1e-5, because the committed bases are stored to 7 digits. Passed |
| N2 a slow drawing by an agent that had not read the program | the same recorded rows on 20 catalogues under three laws. Passed |
| N3 a slow plain-ETAS score by the same agent | factors within 2.3e-9, `e_f` within 3.2e-9 nats, gains at each fixed `ψ` within 1.1e-8, the same `c`. Passed |
| N4 nothing from the split on reaches a fit or a choice | 4 comparisons and 28,515 recorded flags, 0 changed. Passed |
| N5 same targets for both models | a unit that fails it is refused when it is made; none was. Passed |
| N6 the small arithmetic | Passed |

For N2 and N3 the evidence file stores that they passed and the hashes of the two test files; the sizes quoted are from the run of `tests/unit/recorded_event/test_wrong_curve_slow.py` before the counted run, which was run again at the same code after it and passed.

The device was not changed, and its own tests pass as before. The slow program found one real difference before the run: a tie between values of `c` was decided by rounding. The fast program now breaks ties as the plan says.
A reader of the code found four wrong versions that no mark would have caught, because the marks called copies of the program's glue. The marks now go through the code that makes the counted units, and a test holds that each of the four is caught. All of this was before any counted unit ([amendment](../experiments/_sequence-wrong-curve/amendment.md) § 4).

**After the result** three agents that had not written it attacked it. One recomputed every gain, interval, word and the outcome from the stored units with its own program and its own random numbers: all agree, interval ends within 0.0001 to 0.0003. It made one counted catalogue of H again from its stored base and got the stored unit. It found no path by which the truth curve or a row from the split on reaches a fit or a choice.
One recounted the figures of this page and of the notes, and checked the links. One attacked the statistics. Their 34 findings are answered here and in ADR-0109. The heaviest: the headline hangs on the narrow pass, and other intervals do not keep it; a fifth of the effect is repair of ETAS-I on one sequence, where this page had said "by chance"; F and H repeat M and are not new tests;
the power figures were a best case; "no inflation and no loss" read a difference the plan only describes; "a real run cannot show its `α`" was asserted, not shown; and the test held no figure of the first page.

**Reproducing.** `python -m rupture.pipelines.sequence_wrong_curve_marks marks --work DIR`, then `python -m rupture.pipelines.sequence_wrong_curve run --work DIR`, then `python -m rupture.pipelines.sequence_wrong_curve_judge combine --work DIR --n2 passed --n3 passed --stopped --out FILE`.
A unit is bound to the code that made it. The earlier evidence and its stored units are untouched and still reproduce: no file that they are bound to was changed.
