# ADR-0103: In two synthetic worlds, telling the fit about missing events helps and ETAS-I's source weight does not

- **Status:** proposed
- **Date:** 2026-12-31 (UTC)
- **For:** gate S2(a) of [the forecaster design](../FORECASTER_DESIGN.md) § 10, and its § 13 item 11
- **Settles, on SYNTHETIC catalogues:** the step [ADR-0078](0078-recorded-event-log-score.md) marks as inferred and [ADR-0101](0101-gate-chain-and-adaptive-comparators.md) names as untested
- **Uses:** the starts, bounds and order of [ADR-0097](0097-first-fit-protocol.md), the fast pass of [ADR-0088](0088-fast-recorded-event-score.md)
- **Code:** `src/rupture/pipelines/fitted_recovery.py`, `fitted_recovery_followup.py`
- **Evidence:** [`fitted_recovery.json`](../evidence/fitted_recovery.json) by [`plan.md`](../../experiments/_fitted-recovery/plan.md); [`fitted_recovery_e0c.json`](../evidence/fitted_recovery_e0c.json) by [`followup-plan.md`](../../experiments/_fitted-recovery/followup-plan.md). Each plan was committed before its code
- **What has run:** SYNTHETIC catalogues only. **No earthquake row was read, fitted or scored.** No threshold is changed here
- **Title corrected 2026-12-31** to name the worlds; on catalogues drawn from ETAS-I's own law the weight does help (V5). No finding changed

## The question

After a large earthquake a catalogue misses small events. A *completeness curve* says how large an event had to be to be recorded. Gate S2(a) asks that ETAS-I, which corrects for missing events, wins back at least half of the score that plain ETAS *loses* by not seeing them.
Three models are compared, all fitted to the same recorded events and then scored on a later span:

| | Is the fit told the curve? | Do recorded events stand for missed ones? |
|---|---|---|
| **E0c**, plain ETAS that takes the catalogue as complete. The design's definition of E0 (§ 4.3); it stands for the `etas` package's fit | no | no |
| **E0**, plain ETAS fitted on the recorded-event score, as ADR-0097 (departure 8) has it | **yes**: it expects fewer recorded events while the curve is raised | no |
| **E1**, ETAS-I | yes | **yes**, by a weight on each source |

## The answer

**The gate is clearly not met under either definition of plain ETAS.** Beyond that, which plain ETAS is meant decides the sign:

| Nats an event, later span | World **A**: ADR-0078's parameters | World **P**: published California exponents, branching ratio 0.95 |
|---|---|---|
| **E1 less E0c** (32 catalogues) | **+0.017 [+0.013, +0.022]**, ahead in 28 | **+0.022 [+0.015, +0.030]**, ahead in 30 |
| share of E0c's loss recovered | 13 % [9, 19] | 11 % [8, 14] |
| **E1 less E0** (96 catalogues) | **−0.0045 [−0.0060, −0.0030]**, ahead in 22 | **−0.0097 [−0.0126, −0.0072]**, ahead in 13 |
| share of E0's loss recovered | −4.2 % [−5.5, −2.9] | −7.3 % [−9.7, −5.2] |
| E0's loss | 0.109 [0.088, 0.133] | 0.133 [0.113, 0.155] |
| **E0 less E0c** (32 catalogues) | **+0.021 [+0.016, +0.026]** | **+0.035 [+0.028, +0.044]** |

On the same 32 catalogues E1 less E0 is −0.0042 and −0.0128.

**So ETAS-I does beat plain ETAS that takes the catalogue as complete, and telling the fit about the curve is enough to explain all of that gain.** Plain ETAS can be told too, and then it is slightly ahead. The source weight, the part that is ETAS-I's own, costs a little.

Fits used 1,200 days (about 930 and 870 events); scores are one step ahead over the next 600, parameters frozen. About 15 and 17 % of events are missing. Intervals are 95 %, over whole catalogues, whose spread in E1 less E0 is 0.011 and 0.016.
Against a true model that is itself fitted, the shares against E0 are −4.4 % and −7.7 %. No single catalogue decides a sign.

**Is a difference of 0.005 to 0.010 large?** It is inside the design's ±0.02 threshold of relevance. It is not small beside the 0.009 to 0.018 now expected from a T5 that adapts ([ADR-0102](0102-t5-on-whole-sequences.md)): a gain measured over E1 alone could be half made of E1's weakness.

### When the declared curve is wrong by 0.3 (E1 less E0, 25 catalogues each)

| World | The curve claims that more was recorded than really was | The curve claims that less was recorded than really was |
|---|---|---|
| A | −0.0032 [−0.0057, −0.0009] | **−0.153 [−0.245, −0.083]** |
| P | −0.0132 [−0.0201, −0.0076] | **−0.170 [−0.229, −0.126]** |

**A curve that is too high hurts E1 badly**, because E1 throws away recorded events below it, 13 % (A) and 16 % (P) here, and E0 keeps them as sources. The reviewer's own program finds the same cause: dropping those rows at unit weight already costs nearly all of it.
Real catalogues do hold such events: in ComCat_25 and SCEDC_20 an event below the declared curve is recorded 0.31 to 0.51 times as often as one above it ([design](../FORECASTER_DESIGN.md) § 1.1).

**Against E0c, whose fit no curve enters** (post hoc, asked for by the review; stored fits, only scored):

| | A, too low | A, too high | P, too low | P, too high |
|---|---|---|---|---|
| E0 less E0c | +0.007 [0.004, 0.010] | +0.015 [0.010, 0.019] | +0.013 [0.010, 0.016] | +0.024 [0.020, 0.028] |
| E1 less E0c | +0.004 [−0.000, 0.008] | **−0.138 [−0.228, −0.070]** | −0.000 [−0.006, 0.005] | **−0.146 [−0.203, −0.103]** |

So telling the fit about a curve that is wrong by 0.3 still helps plain ETAS. ETAS-I's gain over E0c goes with a curve that is too low, and becomes a large loss with one that is too high.

### What else was seen

- **Fitted, the weight is turned most of the way down.** With its exponent free (*E1η*), the median exponent is 0.23 (A) and 0.18 (P); 1 is ETAS-I, 0 is no weight. That model ties with E0: −0.0002 [−0.0007, +0.0003] and −0.0005 [−0.0014, +0.0003]. At true parameters a quarter or half strength gains about 0.001 (ADR-0078).
- **Fitting widens the gap in P.** E1 less E0 is −0.0031 and −0.0030 at the true parameters, −0.0045 and −0.0097 fitted. Estimation costs E1 0.005 and 0.006, about what it costs the true model; E0 loses 0.003 and gains 0.001. So E0's fitted bias seems to help its score.
- **The programs can see ETAS-I where ETAS-I is right.** On 24 catalogues drawn from E1's own law, fitted E1 beats fitted E0 by 0.0121 [0.0080, 0.0166].
- **How much could be won at all?** ADR-0078 puts the best forecaster that sees only recorded events at 34 % of E0's loss at most, at A's true parameters. This was not worked out for P.

**No fit here reads the exponent right.** Mean fitted `α/β`:

| | Truth | Missing events put back | E0c | E0 | E1 | E1η |
|---|---|---|---|---|---|---|
| A | 0.434 | 0.433 | 0.29 | 0.493 | 0.479 | 0.485 |
| P | 0.410 | 0.405 | 0.29 | 0.475 | 0.460 | 0.467 |

Gate S2(b) computes a ceiling from E2's fitted `α/β`, `β` and branching ratio, and its threshold lies between the ceilings for 0.44 and 0.46. **Errors of this size could pass or fail it falsely.** In P the median fitted branching ratio is 1.10 (E0), 1.00 (E1) and 1.08 (E1η) for a truth of 0.95;
such ratios are partly an artefact of a `τ` that runs away (ADR-0097). The curve here is harsh. The size of these errors on real rows is unknown.

## Marks

| Mark | Result |
|---|---|
| V1 nothing from the split on changes a fitted bit | **passed**: 0 of 24 refits differ, on 4 catalogues with later rows deleted, altered or added (one start, right curve) |
| V2 starts agree, nothing left out | **passed**: 384 of 384 fits within 0.01 nats, none left out |
| V3 the true model is calibrated and ahead | **passed**: expected over observed 1.005 ± 0.005 and 0.998 ± 0.004 |
| V4 E1 beats E0 at the truth where E1 is right | **passed**: 0.0164 [0.0125, 0.0215], 200 catalogues |
| V5 the same, fitted | **passed**: 0.0121 [0.0080, 0.0166] |
| V6 ADR-0078's figure repeats | **passed**: −0.0031 ± 0.0007 against −0.0039 |

| Comparison | G, the gate | S, the sign | M, outside ±0.02? |
|---|---|---|---|
| E1 and E0: A right, A low, P right | clearly not met | E0 better | no |
| E1 and E0: P low | clearly not met | E0 better | open |
| E1 and E0: A high, P high | clearly not met | E0 better | **yes** |
| E1 and E0c: A, P | clearly not met | **E1 better** | open |

I had expected the sign against E0 to stay unresolved. The follow-up was asked for by the review and its answer was largely known when it was declared.

## The review

A fresh agent wrote its own simulator, score and fits, with nothing from this package. It finds E1 less E0 at **−0.0062 ± 0.0011** (A, 40 catalogues) and **−0.0127 ± 0.0031** (P, 24), and E1 less its own E0c at +0.018 ± 0.003 and +0.019 ± 0.007.
It found no leakage and no unequal treatment. **Its main finding was that the draft of this ADR said "plain ETAS" without saying that its fit was told the curve**, and so gave the wrong impression that ETAS-I is worse than ordinary plain ETAS. That is why the follow-up exists.

## What gate S2(a) should ask instead (a proposal; the owner decides)

The gate was to show that the base of T5 handles missing events soundly. The evidence supports asking that directly:

1. **The base beats E0c**, with an interval that excludes zero, with the curve right and 0.3 wrong either way. E0 does in all six cases, E1 only with the right curve.
2. **The base is not worse than E0 by more than a tolerance**, judged by the lower end of the interval, with the curve right and 0.3 wrong either way. The owner sets the tolerance. **E1 fails this at any reasonable value**, because of the curve that is too high. E2 uses the same sources and would probably fail too (not run).
3. **E0 is a comparator in every T5 claim**, whatever the base is.

"Recover half of the loss" should go. No model tried came near it (at most 17 % of E0c's loss, by E0), and at A's true parameters no forecaster that sees only recorded events can recover half of E0's. The limit against E0c was not worked out. No other share is proposed.

**What follows if this is taken up:** E1 is not the base. The candidate is **E0, plain ETAS fitted with the curve**: it is simplest, and nothing tried here beat it. E1s, which weights sources and keeps those below the curve, is the other candidate and is **untested when fitted**.
E1 stays as the reference that is reported beside it.
None of this has been tried on real earthquakes. The tolerance would be chosen after these results were seen, so it needs fresh catalogues.

## What it means for the first real fit (ADR-0097)

- **Its own question is untouched**: whether the fits converge and what they cost. It prints no score, so it cannot show which model is better.
- **Its E0 is already the good kind**, told the curve. It is not the package's plain ETAS, and must not be reported as that.
- **Do not expect E1 to be the better base**, and expect E2's exponent well below 1. That would be no sign of failure.
- **Do not compute the ceiling of S2(b) from it** without a synthetic check of the bias under the curve and magnitudes of the real rows.
- **The effect may be far smaller there.** With Helmstetter's curve and P's parameters from magnitude 2, 0.4 % of events are missing, E0's loss is 0.0013 [0.0004, 0.0024] and E1 less E0 is −0.0005 [−0.0009, −0.0001] (48 catalogues, at the truth, not fitted). Those catalogues are small and hold few large events; the real rows were not looked at.
- **Merging this changes the plan hash of the first fit**, because the hash covers every file of the package. No approval has been given.

## Limits

- **Two parameter sets, one hard detection law, an even background, the true magnitude law, no location error.** Real detection falls off gradually. P's spatial kernel is a generic one, not a published fit.
- E0c stands for the package's fit; the package was not run. It had one start.
- E2 was not run. E1η stands for it on an even background.
- **Catalogues are about 25 times smaller than the first real fit**, and the declared look at longer fits was not reached. The same gap between E1 and E0 is there on the fitted rows themselves (−0.0045 and −0.0099), so it does not come from overfitting.
- **`d`'s floor of 0.1 km² is A's true value.** `d` ended on it in 39 of 96 fits of E0 and 38 of E1. In P, `τ` ended on its upper bound in 29 and 37. Without any such catalogue (post hoc) E1 less E0 is −0.0051 [−0.0073, −0.0032] and −0.0086 [−0.0119, −0.0058].
- In the first evidence file, the raised and quiet parts of `T less E0` under the curve that is too low compare two level functions and mean nothing.
- The intervals resample whole catalogues, which are independent here. ADR-0082's doubts are about windows of one catalogue.

**Departures from the plan.** The 4-hour ceiling stopped the run: 25 of the 40 declared catalogues a world have wrong curves, and none of the longer fits ran. After it, V1 (about 0.1 hours) was run because every verdict needs it; the plan had counted it within the 4. The few-missing description (half a minute) was allowed only if time was left, and none was:
it was run in a second work directory, past the ceiling, and its files copied in. The scores of E0c under a wrong curve were in no plan.

**Compute.** About 4.4 processor hours: 4.0 for the first run, 0.2 for the follow-up, 0.2 for V1, the description and debugging. The review took 0.3 more.
