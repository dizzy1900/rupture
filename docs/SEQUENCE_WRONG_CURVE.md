# Does the sequence measurement mislead when it is told a badly wrong completeness curve?

**SYNTHETIC catalogues only. No earthquake row was read, fitted or scored, and nothing is registered.** Written 2027-01-01 with proposed
[ADR-0109](adr/0109-sequence-wrong-curve.md). It carries out decision 3 of proposed [ADR-0106](adr/0106-sequence-measurement-check.md). [Plan](../experiments/_sequence-wrong-curve/plan.md), committed before the code; [amendment](../experiments/_sequence-wrong-curve/amendment.md), committed before the first counted catalogue; [evidence](evidence/sequence_wrong_curve.json).

## 1. One page for the owner

**The question.** Track T5 might measure, once, on California 1990 to 1998, how much a forecast gains by correcting itself from what each aftershock sequence has done so far. The [earlier check](SEQUENCE_CHECK.md) found that our tool shows almost nothing when there is nothing to find.
But it nearly always told the model the right curve for the small aftershocks that go unrecorded in the first hours and days. The real measurement would tell it the published curve, and that curve failed this project's own checks on 1990 to 1998. The curve that passed lies higher: by 1.6 magnitude units after an hour, 0.9 after a day, 0.5 after a week.
So we made catalogues in which the truth is the higher curve, told the model the published one, and ran the whole measurement again. A gain of 0.01 nats is about 1 % more probability given to each earthquake that happened.

| What is true in the catalogues (21 of each) | Gain shown, nats an event | Range for that average |
|---|---|---|
| Nothing to find. Small events are lost as the curve that passed says | **+0.0003** | −0.0002 to +0.0009 |
| Nothing to find. Everything under the higher curve is lost, which is harsher than our checks found | **+0.0001** | −0.0003 to +0.0005 |
| The bar fixed beforehand | 0.0045 | |
| Sequences differ as much as published; model told the wrong curve | **0.0172** | 0.0094 to 0.0279 |
| The same 21 catalogues with the model told the right curve | 0.0176 | 0.0101 to 0.0281 |
| Nothing to find, right curve, but the model's productivity exponent `α` is 0.3 too high | **0.0060 to 0.0078** | 0.0037 to 0.0112 |

**1. Does a badly wrong curve make the tool mislead? Not found in what was tried.** Both kinds of catalogue with nothing to find stay far under the bar, and under the stricter 0.003 of the programme review. One side reading passed narrowly (§ 3). Not tried: the other published set of exponents, where three times as much of the score lies where the curve is wrong, and a curve wrong in the other direction.

**2. Does it still find a real effect? Yes, at its size.** With the wrong curve it shows 0.0172 where the right curve gave 0.0176. The difference, catalogue by catalogue, is −0.0005 (range −0.0018 to +0.0009): no inflation and no loss is shown.

**3. Does plain ETAS explain the gain? Not settled, and it points at the wrong base.**

- The gain is not special to the model being corrected. When we let plain ETAS adapt instead, it gained 0.0135 (0.0087 to 0.0185) where sequences differ and 0.0001 where they do not.
- But the model the runner corrects, ETAS-I, told this curve, is **behind plain ETAS by 0.012 to 0.015 nats an event**, with or without anything to find. That is about as much as the whole gain. So ETAS-I after adapting is not shown to beat plain ETAS that does not adapt: +0.0024, range −0.0043 to +0.0102.
- A gain of 0.017 over ETAS-I would be a true reading of what adapting adds. It would not show a forecast better than plain ETAS.

**4. One thing was found that does mislead: an `α` that is too high.** With the right curve, nothing to find, and `α` 0.3 above the truth, the tool shows 0.0060 to 0.0078, above the bar, and 13 or 14 of 21 single catalogues show 0.0045 or more. Fitting the model's other parameters again does not remove it.
None of the 28 bases fitted here with `α` free came out that wrong (−0.19 to +0.02 from the truth), so the wrong curve was not found to cause it. But a real run cannot show from its own fit that its `α` is right.

**5. Fitting the model on the very rows that later choose how much to adapt**, as a real run would: no harm seen in 7 pairs of catalogues (differences −0.0003 to +0.0009). Seven pairs show only a large harm.

**Should you still wait? Yes. The reasons have changed.** ADR-0106 advised waiting for three reasons.

- *The curve was hardly tested.* This is now narrowed: for this pair of curves, in this direction, with one set of exponents, the tool was not found to mislead.
- *The model being corrected is not the best one.* Confirmed, and larger than we wrote: 0.012 to 0.015 behind plain ETAS here.
- *One number could not tell 0.018 from 0.02.* Unchanged: with an average of 0.017, 6 of 21 single catalogues passed 0.02.
- **New:** a false gain of 0.006 to 0.008 from an `α` that is too high, now measured in the real engine.

**What would still be needed before 1990 to 1998 could be read**

1. A way to show that the real model's `α` is not too high, or a measurement that does not depend on it. Neither is designed. Only an error of 0.3 was tried; how small an error is harmless is not known.
2. A choice of base. We would now correct plain ETAS and report ETAS-I beside it. The runner corrects ETAS-I only; changing that is a change of code and of the draft registration. **The runner was not changed here.**
3. The same check with the other set of exponents (R78), about 1.2 processor hours, SYNTHETIC.
4. As before: a registered scorer for this kind of score, the open fields of the draft, the first fit (ADR-0097), and an answer to whether any decision would differ between a gain of 0.008 and one of 0.018.

**What it cost.** 4.0 processor hours on SYNTHETIC catalogues, which was the ceiling. No money, no download. Of the five parts planned, four are whole. The fifth, plain ETAS on the right-curve catalogues, was cut off by the ceiling and judges nothing: so **we cannot say how much of ETAS-I's deficit is due to the wrong curve**.

**What you have to decide**

1. **Make the measurement, wait, or drop it?** We advise waiting. Nothing breaks if you do not answer.
2. **If you wait, may we plan the next cheap part?** SYNTHETIC, roughly 3 processor hours, a new plan first: the other set of exponents; `α` too high by 0.1 and 0.2; and the part the ceiling cut off. It would say how wrong `α` may be, and whether the deficit of ETAS-I comes from the curve.
3. **If the measurement is ever made, on which model?** We advise plain ETAS, with ETAS-I beside it. That needs your yes to a change of the runner.

## 2. What was run

**The device** is `rupture.scoring.recorded_event.sequences`, unchanged, as [SEQUENCE_CHECK](SEQUENCE_CHECK.md) § 2 describes it. *B* is a fitted base with three factors by age. *A* multiplies B by `c (1 + ψN)/(1 + ψL)`; `c` and `ψ` are chosen on the sequences of days 1,000 to 4,287 and scored on later ones. `ψ` = 0 means no adapting. The *gain* is A less B, in nats over scored targets.

**The two curves.** After a recorded event of magnitude `M`, `t` days later, an event has to reach

- **D**, the published curve, which the runner declares as a hard threshold: `M − 4.5 − 0.75 log10 t`;
- **U**, the curve that passed: `M − 3.6 − 1.25 log10 t`. It was fitted as the upper edge of a gradual law: at U 98 % of events are recorded, 1.3 units lower half of them.

**The model is always told D.** Every new catalogue is the same drawn process as the earlier catalogue of the same index, recorded under another law, so differences are paired.

| World | What is true | Recorded under | Rows recorded, of 716,574 events | Scored targets |
|---|---|---|---|---|
| **F** (the main case) | all sequences alike | U as fitted, gradual | 703,628; 904 of them under the declared level | 17,530 |
| **H** (a stress test) | all alike | U as a hard threshold | 665,181 | 14,870 |
| **FP** | each event its own productivity, scatter 1.05 as published | U as fitted | 703,571 of 716,940; 1,000 under the declared level | 17,562 |
| M, P (the twins) | as F, as FP | D, the curve the model is told | 711,428; 711,622 | 17,976; 18,065 |
| **A** | as M | D | 711,428 | 17,976 |
| **S** | F's catalogues 0 to 6 | U as fitted | | |

About a quarter of F's scored targets (4,300) fall at instants where U is above D.

**Bases.** For F and FP, ETAS-I (E1, the runner's base) and plain ETAS (E0: every recorded row a source at weight 1) were each fitted on 7 other catalogues of the same world, told D. H has E1 alone. The twins use the committed bases of the earlier run. A uses M's committed bases with `α` raised by 0.3 (*shifted*), and bases fitted again with `α` held at the truth + 0.3 (*refitted*).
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

**The outcome by the plan's table is row 3 under both limits: "In what was tried, a curve this wrong was not found to make the tool mislead."** The plan wants its sizes, what would have passed unseen and what was not tried in the same breath; they are in this section, § 6 and § 7. No rider applies. A's verdict belongs to the same paragraph: **comparable, so a real run has to show that its `α` is not too high, which its own fit cannot show.**

- **The upper limits are also under 0.003**, the programme review's bar, in F and H under both limits. The 99.5th percentiles of the same resamples are 0.0012 and 0.0018 (F), 0.0007 and 0.0015 (H).
- **Single catalogues.** In F, 1 of 21 shows 0.0045 or more with no limit and 2 with the limit; in H, 0 and 1. None shows 0.009. In A, 14 and 13 of 21 show 0.0045 or more with no limit, and 8 and 5 show 0.009 or more.
- **Why so little is shown:** as in the earlier check, the earlier sequences chose `ψ` = 0 in 13 of F's 21 catalogues and in 16 of H's; none chose more than 0.03 without the limit. Of FP's, 15 chose 0.1 or more. In A all 21 chose `ψ` above 0.
- **The wrong curve hardly moved what was chosen.** F and its twin M both have 13 catalogues at exactly 0.

**The gain at each fixed `ψ`, less the right-curve twin's at the same `ψ`** (no limit; nats a target, with the 95 % interval). A zero can hide a gain; this cannot. Adapting where there is nothing to adapt to costs score in both twins alike, so only the difference is read.

| `ψ` | F less M | H less M | FP less P | A shifted less M |
|---|---|---|---|---|
| 0.01 | −0.0001 [−0.0004, +0.0002] | −0.0000 [−0.0005, +0.0005] | −0.0010 [−0.0033, +0.0000] | +0.0045 [+0.0034, +0.0058] |
| 0.03 | −0.0001 [−0.0006, +0.0005] | +0.0002 [−0.0008, +0.0011] | −0.0007 [−0.0019, +0.0003] | +0.0089 [+0.0069, +0.0111] |
| **0.1** | **−0.0003 [−0.0013, +0.0007]** | **+0.0000 [−0.0015, +0.0014]** | −0.0005 [−0.0013, +0.0004] | +0.0135 [+0.0108, +0.0163] |
| 0.3 | −0.0007 [−0.0018, +0.0005] | −0.0021 [−0.0037, −0.0005] | −0.0004 [−0.0014, +0.0006] | +0.0166 [+0.0133, +0.0201] |
| 1 | −0.0026 [−0.0043, −0.0010] | −0.0090 [−0.0112, −0.0070] | −0.0011 [−0.0025, +0.0002] | +0.0176 [+0.0140, +0.0213] |

`ψ` = 0.1 is what FP's catalogues chose most often under both limits, so that row is the plan's *ride-along*: what the wrong curve adds once something real has made the tool adapt. It is "none shown, under T" for F and for H under both limits.

- **The narrow pass.** With the limit of 0.98 the ride-along is +0.0010 [−0.0006, +0.0024] in F and **+0.0022 [−0.0003, +0.0044] in H**, with H above its twin in 17 of 21 pairs. Its upper end is 0.0001 under T. Had it been at T, the outcome under that limit would have been row 4, "not settled", and so would the headline.
  So under the harsh law with the limit on, a ride-along of about 0.002 is not excluded. That is half of what H's ride-along would need for the plan to call it misleading, and H is harsher than our checks found.
- At large `ψ` the wrong curve costs score (F and H at `ψ` = 1, H at 0.3 without the limit: "below 0"). No catalogue of F or H chose such a `ψ`.
- For FP, every `ψ` is "none shown, under T" except `ψ` = 1 with the limit (−0.0028 [−0.0043, −0.0013], "below 0"), which no catalogue chose.

**`I`, the effect under the wrong curve less the effect under the right one** (described, not a verdict on inflation): −0.0005 [−0.0018, +0.0009] with no limit, FP above P in 7 of 21 pairs; −0.0003 [−0.0020, +0.0018] with the limit, 8 of 21.

## 4. Plain ETAS on the same targets

Plain ETAS was fitted on the same base catalogues, told the same curve, and followed over identical targets. *E0f* is plain ETAS with three age factors of its own, so that it is given what B is given. No limit on productivity; with the limit the figures move by less than 0.002 and no word changes.

| | F, nothing to find | FP, the effect |
|---|---|---|
| The gain from adapting ETAS-I (A less B), as the tool reports it | +0.0003 [−0.0002, +0.0009] | +0.0172 [+0.0094, +0.0279] |
| Plain ETAS with factors less B (`e_f`) | **+0.0120 [+0.0058, +0.0213]** | **+0.0148 [+0.0063, +0.0254]** |
| A less plain ETAS with factors | −0.0117 [−0.0211, −0.0054]: below 0 | +0.0024 [−0.0043, +0.0102]: **not settled** |
| A less plain ETAS without factors (the runner's `over_e0`) | −0.0131 [−0.0219, −0.0067] | +0.0036 [−0.0030, +0.0105] |
| B less plain ETAS without factors | −0.0133 [−0.0221, −0.0071] | −0.0136 [−0.0265, −0.0032] |
| The gain from adapting plain ETAS | +0.0001 [−0.0006, +0.0009] | **+0.0135 [+0.0087, +0.0185]** |

- By the plan's words for FP: whether A is ahead of plain ETAS is **not settled**; whether plain ETAS gives at least half of the gain is **not settled** (`e_f` less half the gain: +0.0062 [−0.0011, +0.0131]).
- **The deficit of ETAS-I is not what the tool reports as a gain.** In F the deficit is there, 0.012, and the tool shows 0.0003. So the 0.017 in FP is not a repair of that deficit; it is of the same size by chance. This sentence is a description, not one of the plan's verdicts.
- `e_f` came out above what the plan expected (0 to 0.010). ADR-0103 had fitted plain ETAS ahead of fitted ETAS-I by 0.003 to 0.013 when both are told the right curve. Whether the wrong curve adds to it was the fifth part of the run, which the ceiling cut off (§ 7).
- ETAS-I drops every row under the declared level as a source; plain ETAS keeps them. F has 904 such rows, which the worlds of the earlier check could not have.

## 5. A base whose `α` is too high, and a base fitted on the rows that choose `ψ`

**A.** The earlier page knew from a simple test without places that `α` 0.3 too high gives a false gain of 0.005 to 0.008, and that its own fitted bases had never met it. In the real engine, with places, on M's 21 catalogues:

| Base | Gain where there is nothing to find | Less M on the same rows, paired | Pairs above 0 |
|---|---|---|---|
| Shifted: `α` + 0.3, the branching ratio kept | +0.0078 [+0.0051, +0.0112] | +0.0073 [+0.0046, +0.0106] | 20 of 21 |
| Refitted: `α` held at 1.325, eight parameters fitted | +0.0060 [+0.0037, +0.0090] | +0.0056 [+0.0032, +0.0083] | 20 of 21 |

With the limit of 0.98: +0.0071 and +0.0055 less M, 19 of 21 pairs. Five of the 7 bases are at or above T by themselves, under either base and either limit. The plan expected 0.000 to 0.004 with the refitted base; it is more.

**Where the fitted `α` ended in this run**, less the truth 1.025: F −0.024 to +0.021; FP −0.185 to +0.019; H −0.098 to −0.074; S −0.048 to +0.002. So a wrong curve, as far as tried, makes the fitted `α` too low if anything. What could make a real `α` too high by 0.3 is not known to us; nothing tried here did.

**S.** On F's catalogues 0 to 6, E1 fitted on the catalogue's own rows before the split, less E1 fitted on another catalogue. Seven differences in nats a target: four at exactly 0, then +0.0002 and −0.0003 with no limit (mean −0.00001); four at 0, then +0.0004, +0.0009 and +0.0003 with the limit (mean +0.0002).
No part of the plan's warning applies. S changes the rows and the length of the fit together and cannot tell them apart.

## 6. What these sizes would have missed

Worked out after the result from the measured spread, as the plan ordered, and labelled so:

- **F:** a false gain of 0.0045 would have been called "clearly smaller" in 0.1 % of redraws with no limit and 0.5 % with it; a false gain of 0.003 in 96 % and 76 %. **So the verdict alone means "under 0.0045", not "under 0.003"**; it is the interval, which ends at 0.0009 and 0.0014, that lies under 0.003.
- **H:** 0.0045 would have passed in 2 % and 3 % of redraws.
- **A:** with no false gain at all it would have been called comparable in 2 % (refitted) to 9 % (shifted) of redraws.
- The standard errors of the ride-along were 0.0005 to 0.0012, under the 0.0023 above which the plan says its word could hardly have been reached.
- **Shared processes.** F, H and A use the 21 processes of M, and FP those of P. This check and the earlier one have together seen 21 processes of each kind, not 42. A kind of catalogue that occurs once in 10 is absent from all of them with probability 0.11.
- A less plain ETAS has a standard error of 0.004: it cannot be told from 0 within about 0.008.

## 7. What was left out, and what this does not show

- **Rank 5 is unfinished and judges nothing.** The run stopped at its ceiling with 18 of 21 catalogues of plain ETAS on P and none on M. By the amendment an unfinished rank gives no figure here. The 18 units are in the evidence file; no sentence of this page rests on them. Finishing it would cost about half a processor hour under a new plan.
- **Left out before the run, by rank:** the effect under hard U (6); F with the exponents of R78, and F on fresh processes (7); the opposite direction, a declared curve above the truth (8).
- **One set of exponents.** In R78 the planted M 7.3 gives about 17 % of scored targets against 6 % here, so a wrong curve has about three times the hold.
- **One pair of curves in one direction.** U's own 95 % range at one day is 2.8 units wide; the truth may be neither curve.
- An even background, the true magnitude law, no long ruptures together with the wrong curve, no location error. Productivity that changes within a sequence was not tried. Bases start at the truth and are fitted on 1,600 days.
- Every rule was written with the earlier results known. Intervals are percentile ones and may end too low ([ADR-0082](adr/0082-inference-under-clustering.md)); here they judge a tool against a bar, not a claim on data.
- **The ceiling was overrun by 54 seconds**: 4.015 processor hours, because the program looks at the clock between units. Ranks 1 to 4, which are all that is judged, took 3.53. Timing on debugging draws and the marks are outside it, as the plan says.
- **The timing was too low.** One draw of each kind gave 3.46 hours for ranks 1 to 5; they would have needed about 4.6, because the fits took 1.3 to 1.8 times as long as the one timing draw of each. So the amendment let rank 5 start, and it could not finish. Ranks 1 to 4 were run first and lost nothing by it.
- No seismologist or statistician has read this. It says how the tool behaves on these worlds, not what real sequences do.

## 8. What the plan expected, and the surprises

The plan wrote its expectations down before any gain was seen. Met: F's gain and its count of `ψ` above 0; the twins at `ψ` = 0.1; both ride-alongs; FP found, its size, `I` and its most frequent `ψ`; the gain from adapting plain ETAS within 0.005 of the gain from adapting ETAS-I; the fitted `α` low under hard U and near the truth under the fitted law; A with the shifted base.

Not met:

- **H.** Expected 0 to +0.006 and "not settled or comparable", because hard U removes most targets of the first day after the M 7.3. It is +0.0001 and clearly smaller; `ψ` was above 0 in 5 catalogues where 8 to 16 were expected.
- **The outcome.** Expected row 2 or row 4; it is row 3.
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

The device was not changed, and its own tests pass as before. The slow program found one real difference before the run: a tie between values of `c` was decided by rounding. The fast program now breaks ties as the plan says.
A reader of the code found four wrong versions that no mark would have caught, because the marks called copies of the program's glue. The marks now go through the code that makes the counted units, and a test holds that each of the four is caught. All of this was before any counted unit ([amendment](../experiments/_sequence-wrong-curve/amendment.md) § 4).

**Reproducing.** `python -m rupture.pipelines.sequence_wrong_curve_marks marks --work DIR`, then `python -m rupture.pipelines.sequence_wrong_curve run --work DIR`, then `python -m rupture.pipelines.sequence_wrong_curve_judge combine --work DIR --n2 passed --n3 passed --stopped --out FILE`.
A unit is bound to the code that made it. The earlier evidence and its stored units are untouched and still reproduce: no file that they are bound to was changed.
