# Brief 2, for a statistician: if the mean cannot be judged, what should be claimed instead?

*For someone who works on forecast evaluation, scoring rules or anytime-valid inference. Independent of [brief 1](1-statistician-interval.md). Reading: 10 minutes. Answering: about an hour.*

## The question

Two forecasts each give a probability map: for the next 30 days, what share of the events falls in each cell of a grid. We compare them over some 55 windows. The natural measure is the mean log score difference, but events come in clusters of very unequal size,
and no interval we tried for that mean keeps its error rate.

A bounded score can be tested exactly. **Is a claim about a bounded score worth making, when it can favour the forecast with the smaller mean log score? If so, which bounded score, and in what words? If not, is a plain description the honest end?**

## The candidate

For a window with events in cells `c1 ... cn`, and shares `a(c)`, `b(c)` given to those cells by A and B:

    v = average over the window's events of  clip( log(a(c)/b(c)), -2, +2 )

A window without events gives no vote. Start with 1, multiply by `1 + 0.4 v` for each window, and claim "A" if the product **at the end of the schedule** is 40 or more. The level is 2.5 % one-sided.

*Why it is valid (our argument; please check it).* Each vote lies in [-2, 2], so `1 + 0.4 v` is always positive. Given the past, its mean is `1 + 0.4 E[v]`, which is at most `exp(0.4 E[v])`.
Multiply over the windows and use Markov's inequality: if the conditional means of the votes add up to zero or less over the schedule, the product reaches 40 with probability at most 1/40, whatever the clusters look like.

*What it does not say.* It does not say that A has the larger mean log score. It counts a window with one event as much as one with a hundred, and it clips.

*One thing in its favour (also our derivation).* If a single event is drawn from A's own map, the expected clipped log ratio is never negative against any B. So a correct forecast is not punished by clipping. Two wrong forecasts can still be ordered differently from their log scores.

## What we saw, on synthetic earthquakes

| Check | Result |
|---|---|
| False claims when the two forecasts tie, simple simulation with independent clusters | at most 49 in 10,000 (limit 310), over 640 settings |
| The same in a full earthquake simulator, where past events matter | at most 62 in 4,000 (limit 139), over 35 settings |
| **Claims the forecast with the smaller mean log score** | 2.0 to 3.3 % of schedules |
| Finds a correct forecast against a map with no information, after a very large earthquake | 3,957 of 4,000 |
| Finds a correct forecast against a similar one (same model, parameters fitted two years later) | 227 of 4,000 |
| Finds the model we care about against its nearest rival | 0 of 10,000 |

The last line is not only the method's fault: with that pair, even the best possible test succeeds in 4 to 10 % of quiet 55-window schedules.

**A variant that failed.** One vote per *cluster* instead of per window claimed one of two tied forecasts in 320 of 4,000 schedules (limit 139). The first events of clusters lie elsewhere than the later ones, so two maps equally good for all events are not equally good for first events.
The per-window vote leans the same way, less strongly. A longer or busier schedule might break it; we have not tested one.

## What we found in the literature

- **Choe & Ramdas**, "Comparing Sequential Forecasters" (Operations Research 2024, arXiv:2110.00115) [`single-study`; read in part]: valid sequences for average score differences, for bounded scores. For the log score they suggest truncating. They do not say whether the truncated claim is one worth making.
- **Henzi & Ziegel**, "Valid sequential inference on probability forecast performance" (arXiv:2103.08402) [`single-study`; summary only]: e-values whose null is "no better in any period". Rejecting it says less.

## What a useful answer looks like, and what we would do with it

| Answer | What we would do |
|---|---|
| "Yes, with these words" | Let a comparison name this score and those words before it reads any data |
| "Yes, but use score S (a threshold-weighted, normalised or other bounded proper score)" | Build S, test it on the same synthetic schedules, then the same |
| "Only if both are reported, and the claim is dropped when they disagree" | Write that rule down |
| "No. If users care about total log score, describe and do not test" | Drop it, and describe |

**What it would unlock.** One narrow kind of claim, where forecasts differ a good deal in *where* they put events. It will not separate close rivals: the data cannot.

---
*Written 2026-12-31 for an open research project on how far earthquakes can be forecast (<https://github.com/dizzy1900/rupture>). Nothing it produces is a warning. It was drafted with AI agents and no expert has checked it, so doubt it. An answer of a few lines helps, "wrong question" included. We would publish nothing you write without your consent, and would not call it a review or an endorsement.*
