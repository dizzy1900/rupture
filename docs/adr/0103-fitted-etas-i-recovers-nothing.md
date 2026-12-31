# ADR-0103: Fitted ETAS-I does not win back what plain ETAS loses to missing events

- **Status:** proposed
- **Date:** 2026-12-31 (UTC)
- **For:** gate S2(a) of [the forecaster design](../FORECASTER_DESIGN.md) § 10, and its § 13 item 11
- **Settles, on SYNTHETIC catalogues:** the step [ADR-0078](0078-recorded-event-log-score.md) marks as inferred and [ADR-0101](0101-gate-chain-and-adaptive-comparators.md) names as untested
- **Uses:** the starts, bounds and order of [ADR-0097](0097-first-fit-protocol.md), the fast pass of [ADR-0088](0088-fast-recorded-event-score.md)
- **Code:** `src/rupture/pipelines/fitted_recovery.py`
- **Evidence:** [`fitted_recovery.json`](../evidence/fitted_recovery.json), by the plan and marks of [`plan.md`](../../experiments/_fitted-recovery/plan.md), committed before the code; its one amendment came before the first counted catalogue
- **What has run:** SYNTHETIC catalogues only. **No earthquake row was read, fitted or scored.** No threshold is changed here

## The answer

**No. Fitted ETAS-I (E1) scores slightly below fitted plain ETAS (E0) on a later span, in both worlds tried and under every declared curve.** It recovers about −4 % and −7 % of the loss, where the gate asks for +50 %.
ADR-0078's inference holds: fitting does not rescue the gate.

| World, declared curve right | Catalogues; events scored | **E1 less E0, nats an event** | Spread over catalogues | E1 ahead in | E0's loss `L` | Share `R` recovered |
|---|---|---|---|---|---|---|
| **A**: ADR-0078's parameters | 96; 44,001 | **−0.0045 [−0.0060, −0.0030]** | 0.011 | 22 of 96 | 0.109 [0.088, 0.133] | −4.2 % [−5.5, −2.9] |
| **P**: published California exponents, branching ratio 0.95 | 96; 56,446 | **−0.0097 [−0.0126, −0.0072]** | 0.016 | 13 of 96 | 0.133 [0.113, 0.155] | −7.3 % [−9.7, −5.2] |

Both were fitted on 1,200 days (about 930 and 870 events) and scored one step ahead on the next 600, parameters frozen. About 15 and 17 % of events are missing. Intervals are 95 %, over whole catalogues.
Against a true model that is itself fitted, so that the cost of estimating parameters is in neither, the shares are the same: −4.4 % and −7.7 %. No single catalogue decides any of this.

**The difference is small.** Both intervals lie inside the design's ±0.02 threshold of relevance. The loss is real but is not E1's to win: most of it is knowing which small events happened, and nobody sees those.

### When the declared curve is wrong by 0.3

| World | Declared 0.3 too low | Declared 0.3 too high |
|---|---|---|
| A, 25 catalogues | −0.0032 [−0.0057, −0.0009] | **−0.153 [−0.245, −0.083]** |
| P, 25 catalogues | −0.0132 [−0.0201, −0.0076] | **−0.170 [−0.229, −0.126]** |

**A curve that is too high hurts E1 badly**: it then falls behind E0 by more than E0 falls behind the true model. E1 throws away recorded events below the declared curve, 13 % (A) and 16 % (P) of them here; E0 keeps them as sources.
That is ADR-0078's soft-detection loss (−0.063 at the truth) again, and larger. It matters for real catalogues: 31 to 51 % of the events below the declared curve *are* recorded in ComCat_25 and SCEDC_20 ([design](../FORECASTER_DESIGN.md) § 1.1).

### Why

- **Fitted, the weight is turned most of the way down.** With its exponent free (E1η), the median fitted exponent is 0.23 (A) and 0.18 (P), where 1 is ETAS-I and 0 is no correction. That model ties with E0: −0.0002 [−0.0007, +0.0003] and −0.0005 [−0.0014, +0.0003]. **So no strength of this weight was found that beats E0.**
- **The bias of fitted E0 costs almost nothing.** Fitted E0 scores −0.003 (A) and +0.001 (P) against E0 at the true parameters. There was little for a better-founded fit to win.
- **The test can see ETAS-I where ETAS-I is right.** On catalogues drawn from E1's own law, fitted E1 beats fitted E0 by 0.0121 [0.0080, 0.0166] (24 catalogues).

**ETAS-I does not repair the exponent either.** Fitted `α` is too high by 0.14 (E0) and 0.10 (E1) in A, and by 0.15 and 0.11 in P, each ± 0.01. With the missing events put back the error is −0.00 ± 0.01 and −0.01 ± 0.01. So `α/β` reads 0.47 to 0.50 where the truth is 0.41 and 0.43.
Gate S2(b) computes its ceiling from a fitted `α/β`, and its threshold lies between the ceilings at 0.44 and 0.46: **an error of this size could pass it falsely.** The curve here is harsh; the size of the error on real rows is unknown.

## Marks

| Mark | Result |
|---|---|
| V1 nothing from the split on changes a fitted bit | **passed**: 0 of 24 refits differ, on 4 catalogues with later rows deleted, altered or added |
| V2 starts agree, nothing left out | **passed**: 384 of 384 fits agree within 0.01 nats, none left out |
| V3 the true model is calibrated and ahead | **passed**: expected over observed 1.005 ± 0.005 and 0.998 ± 0.004 |
| V4 E1 beats E0 at the truth where E1 is right | **passed**: 0.0164 [0.0125, 0.0215], 200 catalogues |
| V5 the same, fitted | **passed**: 0.0121 [0.0080, 0.0166] |
| V6 ADR-0078's figure repeats | **passed**: −0.0031 ± 0.0007 against −0.0039 |

| | G, the gate | S, the sign | M, does it matter |
|---|---|---|---|
| A right; A low | clearly not met | E0 better | no |
| P right | clearly not met | E0 better | no |
| P low | clearly not met | E0 better | open |
| A high; P high | clearly not met | E0 better | **yes** |

By the plan's table: ADR-0078's inference holds; **E1 is not a base to rely on, and E0 has to stand beside it in every comparison.** I had expected the sign to stay unresolved. It did not, because the spread over catalogues was 0.011 to 0.016 and not the 0.02 guessed.

## What gate S2(a) should ask instead (a proposal; the owner decides)

The gate was meant to show that E1 is a working baseline for incomplete catalogues, so that T5's gains are measured over something sound. The evidence supports replacing it by three rules, none of which has a tested threshold:

1. **Fitted E0 is always a comparator.** A T5 claim has to beat it as well as E1 and E2. This is the design's § 13 item 11 and ADR-0078's decision 9, now with fitted evidence.
2. **The base must not be worse than fitted E0** by more than a tolerance the owner sets, on synthetic catalogues with the declared curve right **and** 0.3 wrong either way. With a tolerance of 0.02, E1 would fail on the curve that is too high, and pass everywhere else but one arm (P, too low), which is on the line.
3. **Keep V5 as the instrument's own check**: where E1 is right, fitted E1 beats fitted E0.

"Recover half of the loss" should go. No lower share is proposed in its place: every share here is negative, so any positive one fails too.

**On whether E1 is worth having:** not as a better forecaster, on this evidence. It stays needed as the reference that a claim about incompleteness is measured against, and E2 rests on it. Two repairs suggest themselves and **are untested when fitted**: keeping recorded events below the curve as sources (E1s does; it was close to E0 at the truth), and leaving the exponent free, which E2 has.

## What it means for the first real fit (ADR-0097)

- **The fit's own question is untouched**: whether the fits converge and what they cost. It prints no score, so it cannot show which model is better.
- **It should not be made on the expectation that E1 is the better base.** E2's map is made from E1's fit; that is no problem found here, but E2's exponent will probably come out well below 1. That would be no sign of failure.
- **Do not read `α/β` or the ceiling of S2(b) from it** without a synthetic check of the bias under the curve and magnitudes of the real rows.
- **The effect there may be far smaller.** With Helmstetter's curve and P's parameters from magnitude 2, 0.4 % of events are missing, E0's loss is 0.0013 [0.0004, 0.0024] and E1 less E0 is −0.0005 [−0.0009, −0.0001] (48 catalogues, at the truth, not fitted). Those catalogues are small and hold few large events; the real rows were not looked at.
- **Merging this changes the plan hash of the first fit**, because the hash covers every file of the package. No approval has been given.

## Limits

- **Two parameter sets, one hard detection law, an even background, the true magnitude law, no location error.** Real detection falls off gradually. The spatial kernel of P is a generic one, not a published fit.
- **Catalogues are about 25 times smaller than the first real fit.** The declared look at fits four times as long was not reached. The comparison at true parameters, where size plays no part, has the same sign.
- E2 was not run. E1η stands for it on an even background.
- Under a wrong curve 25 catalogues a world were run of the 40 declared, because the ceiling came first; one start each, begun from the best fit under the right curve.
- **`d`'s floor of 0.1 km² is A's true value.** `d` ended on it in 39 of 96 fits of E0 and 38 of E1. In P, `τ` ended on its upper bound in 29 and 37. Leaving out every catalogue where either did (post hoc), the gain is −0.0051 [−0.0073, −0.0032] in A and −0.0086 [−0.0119, −0.0058] in P.
- In the evidence, the split into raised and quiet steps of `T less E0` under the curve that is too low compares two different level functions and means nothing.
- The intervals resample whole catalogues, which are independent here. ADR-0082's doubts are about windows of one catalogue.

**Compute.** 4.0 processor hours, the ceiling. V1 (about 0.1, not timed exactly) and the half minute of the few-missing description came after it, and debugging took 0.1: about 4.2 in all.
