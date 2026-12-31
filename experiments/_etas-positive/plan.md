# Plan: is ETAS-positive a sounder fit than ETAS-I when events are missing?

Committed 2026-12-31 (UTC), before the code it judges. **SYNTHETIC catalogues only.** No earthquake row is read, fitted or scored, nothing is registered. Results go to proposed ADR-0107.

**The paper could not be read** ([sources](sources.md)). What is tested is our own construction from its stated principle ([derivation](derivation.md)). **A failure here is a failure of our reading, not proof against theirs.**

## What was known before

ADR-0078: at true parameters E1 scores 0.0039 nats an event below E0. ADR-0097: fits start well from two declared starts; its catalogues have no missing events, so they answer nothing here.
Pull request 57 fits E0 and E1 on catalogues A and P below with right and wrong curves. **None of its results was read**, only its plan, its code, how many units are done and their processor time. A time-only simulation of the derivation (its own parameters) set the expectations.

## Catalogues

Drawn by `synthetic.simulate` with pull request 57's worlds, seeds (20270310, the world's number, the index) and spans, so that both can be compared catalogue by catalogue. Rows from day 0; **fitted on** days 100 to 1,300; **scored on** 1,300 to 1,900, one step ahead, parameters frozen.

| World | What | Catalogues |
|---|---|---|
| A | ADR-0073's parameters: `α` = 1.0, `β` = 2.30. Hard detection by the curve `m − 2.0 − 0.75 log10(days)` | 0 to 39 |
| P | near published Californian exponents: `α` = 0.41 `β` = 0.95, `β` = 2.32, `n` = 0.95, `p` = 0.98. The same curve | 0 to 39 |
| A0, P0 | the same events, **nothing missing** | 0 to 39 |
| S | A's events, but an event is hidden only by recorded ones **within 50 km**. The condition behind the method fails | 0 to 23 |

The curve is far harsher than a real network's: about 15 % of events go missing.

## Fits

All by ADR-0097's bounds and L-BFGS settings, with the true magnitude law, from start `g`. On catalogues 0 to 9 of A and P a second start (`p`) for every fit marked *.

| Name | Targets | Sources |
|---|---|---|
| **N** * | every recorded row, no curve | all recorded, weight 1. Plain ETAS as commonly fitted |
| **E0** * | rows above the declared curve, right one | all recorded, weight 1 |
| **E1** * | the same | rows above the curve, weighted |
| **E1 low, E1 high** | declared curve 0.3 below the truth, and 0.3 above | as E1, with that curve |
| **P1** * | larger than the last recorded event by a bin or more | all recorded, weight 1 |
| **P2** * | every event, once for each earlier event whose next larger one it is. **Closest to the authors' abstracts** | all recorded, weight 1 |
| **PW** | as P1 | as the package's `mc="positive"`: P1's targets only, weighted |
| **P1 true, T** | as P1; as E0 | every event, missed ones too. No real fit can do this. They show what undetected parents cost |

In A0 and P0: N, P1, P2, PW. In S: N, E1 with the right curve (applied everywhere, so too cautious), P1, P2.

## Measured

For each catalogue the error, fitted less true, of **`ln μ`**, **`α`** and **`ln n100`**, the direct aftershocks expected within 100 days. `n` itself is not used: ADR-0097 found it unreadable where the taper `τ` is not found. `ln c` and `p` are described, not judged.
The score on the later span, on the rows above the *right* curve for every model, each with its own sources and weights; `g` = gain over E0, nats an event, sums over catalogues. Described: the same on P1's targets, which needs no curve.
Intervals: 95 % percentile, 10,000 resamples of whole catalogues. Also failed fits, processor time, passes, `β` from `k − k_prev`.

40 catalogues: if an error varies by 0.2 between catalogues, its mean is known to ±0.06. **None is added after a result is seen.** Ceiling **4 processor hours**, expected 3.3. Order: A and P by turns, A0 and P0 by turns, S. If the ceiling stops it, what is finished is judged and the rest is named.

## Marks: is the construction right?

| Mark | Passes if |
|---|---|
| V1 | In A and P no event at or above the last recorded bin is missing: exactly 0 |
| V2 | P1 true: on the fitted span, at the true parameters, expected over observed targets within 3 standard errors of 1, in A and in P; and its fitted `ln μ`, `α`, `ln n100` differ from T's by less than 3 standard errors, paired |
| V3 | In A0 and P0, P1 and P2 differ from N by less than 3 standard errors in all three, paired. They should only lose precision |
| V4 | The code's score and slopes agree with a separately written slow reference to 1e-6 relative |
| V5 | At most 5 % of fits fail; the two starts end within 0.01 of each other (whole score) on at least 90 % of the fits begun twice |

If V1, V2 or V4 fails there is no verdict on P1 until the cause is found. If V3 fails for P2 only, P2 is reported as biased where nothing is missing.

## Marks: is it better?

**B, bias**, per parameter, model and world: *recovered* if the interval of the mean error lies within ±0.10, *biased* if it lies wholly outside, otherwise *open*.
**Q, against X**, for P1 and for P2, X each of N, E0, E1, E1 low, E1 high, in A and in P: the difference in root mean square error of each of the three parameters, with its interval over catalogues. *Sounder* if at least two of three are better (interval below 0) and none is worse. *Less sound* the other way round. Otherwise *mixed or open*.
**G, the forecast**: *better*, *worse* or *not resolved* by the interval of the gain over X; it matters only if beyond 0.02, the design's threshold.

| Outcome | What it would mean for the first real fit |
|---|---|
| P1 or P2 sounder than E1 with the **right** curve in A and P, and no forecast loss beyond 0.02 | It could **replace** E1 |
| Not that, but sounder than E1 low **or** E1 high in both worlds | It could **stand beside** E1, as a check where the curve is doubted |
| Neither | **Dropped** as an estimator in favour of E1. If V1 and V2 pass, its targets remain usable as a yardstick that needs no curve |
| A real reason to doubt either of the first two | S: if more than 1 % of the events above the last recorded one are missing there, or a parameter recovered in A is biased in S, the owner is told that the advantage rests on detection being the same everywhere |

**Expected**, so that a surprise shows: V1 to V5 pass; P1's `α` and `n100` too high in A and P, by 0.1 to 0.2; PW biased even in A0 and P0; P1 not sounder than E1 with the right curve; E1 low less sound than E1; the forecast hardly moves.

## What this cannot show

Our reading only; two parameter sets; an even background; one detection law, sharp, with the right decay; the true `β` given to every fit; no location error; about 900 targets. In S detection depends on distance in one simple way. Nothing here says which is better on real earthquakes.
