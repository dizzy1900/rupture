# Should the sequence measurement be made on real earthquakes? Go or stop

**SYNTHETIC catalogues only. No earthquake row was read, fitted or scored, and nothing is registered.** Written 2027-01-01 with proposed [ADR-0114](adr/0114-sequence-go-or-stop.md). [Plan](../experiments/_sequence-go-or-stop/plan.md), committed before the code; [amendment](../experiments/_sequence-go-or-stop/amendment.md), committed before the first counted catalogue; [evidence](evidence/sequence_go_or_stop.json). It ends the line of [SEQUENCE_CHECK](SEQUENCE_CHECK.md) and [SEQUENCE_WRONG_CURVE](SEQUENCE_WRONG_CURVE.md).

## 1. One page for the owner

**The question.** Track T5 could measure once, on California 1990 to 1998, how much a forecast gains by correcting itself from what each aftershock sequence has done so far. That uses those years up for this question. Two earlier checks on made-up catalogues ended in "wait". This one was built to end in go or stop.

*Words.* A gain of 0.01 is about 1 % more probability given to each earthquake that happened. *Plain ETAS* is the standard model of aftershocks; here it is the model being corrected. Its number *`α`* says how many more aftershocks a larger earthquake makes. Our *line* is 0.0045, half of the smallest gain we expect from real data (0.009 to 0.018).

**What we found**, with 21 new made-up catalogues for each row:

| | Gain shown | Likely range |
|---|---|---|
| Nothing to find | −0.0003 | −0.0008 to +0.0001 |
| Nothing to find, `α` too high by 0.2 | +0.0006 | −0.0006 to +0.0017 |
| Nothing to find, `α` too high by 0.3 | **+0.0058** | +0.0038 to +0.0083 |
| The same, after our repair | −0.0003 | −0.0009 to +0.0001 |
| Sequences differ as published | **+0.0110** | +0.0058 to +0.0164 |
| The same, with more small earthquakes missing | +0.0061 | +0.0022 to +0.0098 |

1. **Can a real run show that its `α` is not too high? Partly.** Before reading the years to be scored, it can ask the sequences it was fitted on which `α` they prefer. That caught an `α` 0.3 too high in 19 of 21 cases and stopped 2 of 42 honest runs. It passed our limits with nothing to spare. It does not see an error of 0.2 reliably.
2. **How large an error misleads? Somewhere between 0.2 and 0.3.** Errors of 0.1 and 0.2, up or down, stayed under the line on average. At 0.2 too high, 2 single catalogues of 21 still reached it.
3. **Is the tool honest on plain ETAS? Yes, in what was tried.** It showed no false gain, and it found the published differences. With more small earthquakes missing, the gain was above zero but not clearly above the line.
4. **Does that hold elsewhere?** Yes for a second set of model numbers, and on new made-up histories.

**So why stop?** Not because the tool misleads. Because of what the number would be used for:

- **Nobody would act on it.** One agent argued for go and one for stop. Neither found an action in this project that is taken at 0.009 to 0.018, is not taken under 0.0045, and needs this measurement. At both values our own design says the same: publish, and leave the later years alone.
- **One reading cannot tell well enough.** We get one try. Where the gain was really there, 15 of 21 single catalogues reached the line; we had asked for 17. So about one reading in four would say "little" although the gain is there. This was a near miss.

**What would reopen it: one thing, and only you can supply it.** Write down, before any reading, who will do what at which gain. A new check would then have to show that one reading can tell. *You may also want the number for its own sake.* That is a fair reason in a project that exists to measure. But it is a different reason from the one tested here, and we do not recommend it: the years cannot be unread, and the number would come without a verdict.

**Recommendation: STOP. Do not make this measurement. Leave 1990 to 1998 unread and close the question.**

## 2. What was run

Everything follows the plan: its worlds, guards, limits and decision table were committed before the code.

- **Worlds.** *F*: nothing to find, small events lost by the gradual law that passed this project's checks. *H*: the same with everything under that curve lost, the harsher law. *FP* and *HP*: the same two with the published differences between sequences. *R44* and *R78* are two sets of exponents; the design calls R78 [an outlier](FORECASTER_DESIGN.md), because it comes from a two-year fixture.
- **The model** is always told the published curve, which is the wrong one here. The tool is unchanged from ADR-0106.
- **Sizes.** 21 catalogues a cell, three to each of 7 fitted models; nine years to fit the tool and the years after them to score. New seeds throughout, except that F in R44 reuses 7 fitted models of the earlier check. FP and HP share their histories, and so do F and H in R44.
- **Cost.** 4.486 processor hours of judged runs, of 5 allowed. Ranks 1 to 7 of 8 ran whole. **Left out for room: rank 8**, models fitted on the same nine years whose sequences the guard reads, as a real run would.

**The marks.** Q2, Q3 and Q4 passed. **Q1 failed as worded**: two of 30 fitted totals of the earlier check came back 2.6e-5 and 4.9e-5 nats off, where 1e-5 was allowed. The cause is that the committed inputs are stored to seven digits; with the full inputs they agree. The amendment fixed that reading before the first counted catalogue.

## 3. The guards

Three were tried. All use only the fit and the sequences before the years to be scored.

- **G1, the fit's own stated error: not good enough alone.** Where sequences differ, the real errors of `α` were about three times the stated ones (ratio 0.29, range 0.14 to 0.43, seven fits).
- **G2, ask the fitted sequences; stop if they want an `α` lower by more than 0.20: works by the plan's counts, at the limit.**

| | Count of 21 | Limit for "works" |
|---|---|---|
| Honest runs stopped, nothing to find | 0 | 4 |
| Honest runs stopped, sequences differ | 2 | 4 |
| `α` 0.3 too high let through, nothing to find | 2 | 2 |
| `α` 0.3 too high let through, sequences differ | 0 | 2 |
| Model refitted with `α` held 0.3 too high, let through | 2 | 2 |

- The two let through in the third and the fifth row are the same two catalogues, so the fifth row is hardly a second confirmation. In a reviewer's redraws of models and catalogues the word "works" held in about 60 %. This is a pass, not a measured error rate.
- At an error of 0.2 the guard would let through 15 of 21 where nothing differs.
- The zero in the fourth row has help: where sequences differ the guard reads `α` about 0.10 too low. If 0.3 is added to the *fitted* `α` there, 5 of 21 pass.
- **G3, do not stop but repair**, by moving `α` to what the sequences prefer: **works.** All three repaired cells with nothing to find are clearly under the line, and the published effect keeps 1.04 of itself. It was shown for an error of 0.3 and no other.

Nothing tried says how an `α` that is too high would come about. All 35 new fits gave one between 0.35 too low and 0.003 too high.

## 4. Every cell

Nats per scored earthquake, 95 % range over models and catalogues. "Reach" counts single catalogues at or above 0.0045; "off" counts those where the tool switched itself off and the gain is exactly 0.

| World | Error of `α` | Gain | Word | Reach | Off |
|---|---|---|---|---|---|
| F, R44 | −0.2 | −0.0001 [−0.0003, 0.0000] | clearly smaller | 0 | 19 |
| F, R44 | −0.1 | −0.0001 [−0.0003, 0.0000] | clearly smaller | 0 | 18 |
| F, R44 | as fitted | −0.0003 [−0.0008, +0.0001] | clearly smaller | 0 | 15 |
| F, R44 | +0.1 | −0.0001 [−0.0005, +0.0004] | clearly smaller | 0 | 9 |
| F, R44 | +0.2 | +0.0006 [−0.0006, +0.0017] | clearly smaller | 2 | 3 |
| F, R44 | +0.3 | +0.0058 [+0.0038, +0.0083] | comparable | 11 | 0 |
| F, R44 | repaired | −0.0003 [−0.0009, +0.0001] | clearly smaller | 0 | 16 |
| F, R44, model refitted with `α` held 0.3 too high | as held | +0.0056 [+0.0035, +0.0082] | comparable | 11 | 0 |
| F, R44, model refitted with `α` held 0.3 too high | repaired | −0.0002 [−0.0004, +0.0001] | clearly smaller | 0 | 16 |
| F, R78 | as fitted | −0.0001 [−0.0004, 0.0000] | clearly smaller | 0 | 19 |
| F, R78 | +0.2 | +0.0017 [+0.0006, +0.0030] | clearly smaller | 2 | 2 |
| F, R78 | repaired | −0.0001 [−0.0004, 0.0000] | clearly smaller | 0 | 19 |
| H, R44 | as fitted | 0.0000 [−0.0001, +0.0001] | clearly smaller | 0 | 17 |
| FP, R44 | as fitted | +0.0110 [+0.0058, +0.0164] | found | 15 | 0 |
| FP, R44 | repaired | +0.0113 [+0.0057, +0.0175] | found | 16 | 0 |
| FP, R78 | as fitted | +0.0386 [+0.0290, +0.0528] | found | 21 | 0 |
| HP, R44 | as fitted | +0.0061 [+0.0022, +0.0098] | not settled | 13 | 0 |

- **"Clearly smaller" means under 0.0045 on average**, not zero. With R78 an error of 0.2 gives a false gain that is above zero, and 2 of 21 single catalogues reach the line. An error of 0.3 was not run in R78, and nothing between 0.2 and 0.3.
- **With nothing to find the tool mostly switches itself off.** That shows it does not switch on without cause. It says little about what it costs when it is on.
- **The harsher law takes about 45 % of the effect** (0.0049 less, range 0.0021 to 0.0080, lower in 19 of 21). What is left is "not settled" against the line, and 21 catalogues were too few to settle an effect of that size.
- **The effect is smaller than the 0.0135 that plain ETAS showed in the earlier check**, and compatible with it: a reviewer puts the difference at −0.0026, range −0.0098 to +0.0046. Over both checks 31 of 42 single catalogues reach the line.

## 5. The value question

The plan asked three things of the measurement. All three fail, and one would have been enough for STOP.

1. **A named action at 0.009 to 0.018 that is not taken under 0.0045: none found.** The [design](FORECASTER_DESIGN_2.md) § 8 says the same for both. The one written action that waits for this number, considering to open later years, waits for 0.02. Where sequences differ as published, 5 of 21 single catalogues passed 0.02, mostly by luck, since the average is 0.011.
2. **An action that cannot be taken as well without the reading: none found.** The nearest is asking every later model to beat the self-correcting one. That can be done today, since the code exists and the reason is known. Closing the line, choosing the base model and the aftershock service's default do not need the reading either.
3. **One catalogue can tell: no, narrowly.** 15 of 21 reached the line where 17 were asked; the plan had given this condition a chance of 0.42. The other half held: none of 21 reached it where there was nothing to find, and none of 21 after repair. Single catalogues with the published effect ran from −0.0102 to +0.0391.

**For go, the strongest argument**, by an agent asked to make it: the tool is no longer the obstacle, a high reading would be real news, and this project exists to measure. The 0.02 is a proposal that the owner never confirmed; setting a lower one first would make "adopt the self-correcting model as the reference" a real action. *Our answer:* true, and only the owner can do it. We did not count it, because choosing the number now, knowing the expected gain, would be choosing the answer. Condition 3 would still fail.

**For stop, the strongest argument**, by another: one draw, scatter as large as the effect, no interval allowed, no cause shown, and no one waiting for it; not reading costs nothing. *Our answer:* accepted, with one reservation. "Costs nothing" holds because no other use of those years is planned either, so what is being kept is only the option.

## 6. What the decision rests on

The table of the plan gives **STOP by row 1** (the value question), and prints row 5 beside it: even with the value question met, this run would not have been a go, because the effect under the harsher law is not settled. Rows 2 and 3, a dishonest tool or no working guard, **do not apply**.

**If it is ever reopened**, after the owner has named a use: (a) a way for one reading to tell, for example more sequences from a lower starting magnitude, which is untested; (b) the effect under the harsher law settled; (c) the guard checked on models fitted on the years it reads; (d) the change of the runner for real rows from ETAS-I to plain ETAS with guard and repair in it. That runner is unchanged and keeps refusing.

## 7. What this cannot show

- These are made-up worlds with two sets of exponents, one pair of curves, an even background and no location errors. Nothing here says what real sequences do.
- Every model fit starts at the truth, and the tool is given the true distribution of magnitudes. A real run has neither.
- How an `α` too high would arise was not found; the error was put in by hand.
- The guard's rates are for models fitted on other catalogues than the ones it reads.
- The ranges rest on 7 models a cell and may be too narrow.
- The author of the plan knew all the earlier results, expected the value question to fail and said so in it. The authors and reviewers are AI agents; no seismologist or statistician has read this.
