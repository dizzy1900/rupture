# Plan: a power-first review of the programme

Written 2026-12-31, before the script, before the literature search and before any agent argued for an order.
Inputs allowed: committed counts, published values, arithmetic. **No earthquake row is read, fitted or scored.**

## 1. What each entry must say

The question in one sentence; the largest plausible effect with its source and status tag; the independent units that exist, from
published counts; the smallest effect a fair test finds in 80 % of cases; the cost; what a null is worth. A number nobody has is `unknown`.

## 2. The arithmetic (`programme_power.py`)

One-sided 2.5 % and 80 % power unless a row says otherwise.

- **F1, best case for a gain.** If a model is true and gains `g` nats per independent unit over the baseline, the log ratio of `n` units is close to
  normal with mean `ng` and variance `2ng` (small `g`). The best possible test needs `ng = (z_a + z_b)^2 / 2`. Any real test needs more.
- **F2, alarms.** Exact binomial: smallest probability gain `G` found, for `n` independent targets and an alarm holding share `tau` of the reference.
- **F3, two groups.** Exact one-sided Fisher test: power for `n1` cases and `n0` controls with hit rates `p1`, `p0`.
- **F4, ranking.** Smallest AUC found with `n1` pre-mainshock windows and `n0` background windows (Hanley and McNeil 1982 standard error).
- **F5, scaling.** A committed detectable effect `d` from `n` units needs `n (d/x)^2` units to reach `x`.
- **F6, a clock.** Information a renewal law with coefficient of variation `c` holds over a Poisson law with the same mean, in nats per event, by
  numerical integration, for gamma and lognormal intervals. Known parameters, so an upper limit.

## 3. Marks for the script, fixed now

| Mark | Passes if |
|---|---|
| M1 | F2 gives the committed smallest gains of `docs/COMPARATOR_ONE_NEURON.md` (1.75 for 65 targets at 0.210; 1.48 for 150 at 0.204) within 0.02 |
| M2 | F6 for a gamma law agrees with its closed form within 1e-6, and is 0 at `c` = 1 within 1e-6 |
| M3 | F1 agrees with an exact calculation for two unit normals whose means differ, within 1 % |
| M4 | F5 and the unit conversions return committed figures: 7,400 to 8,700 windows of 30 days are 600 to 710 years within 2 %; 3.9e18 N m is Mw 6.3 within 0.05 |
| M5 | An agent that did not write the script gets every main figure with its own program within 2 % |

A failed mark is reported as failed and not moved.

## 4. The verdicts, by rule

- **go**: the plausible effect is at least the detectable one, a test exists whose error rate has been shown or is exact by construction, and the data can be had.
- **only as a description**: the number is worth having, but no test with a shown error rate exists, or the plausible effect is below the detectable one and the measured value still helps somebody.
- **wait**: below detectable today, or not known, and one named thing would change that (a count, a permission, a person, a published result).
- **stop**: below detectable, nothing within ten years changes it, or a null would teach nothing.

Engineering with no effect to detect gets a verdict on whether anything waiting for it is itself a go.

## 5. How orderings are judged

Agents argue for different orders without seeing each other. A separate agent scores each from 0 to 10 on these, and the weights are fixed now:

| Criterion | Weight |
|---|---|
| Decides: either answer is possible and each would change what the project does | 30 |
| Attainable against detectable | 25 |
| Worth of a null | 15 |
| Time and cost to the first result | 15 |
| Needs nobody outside the project | 10 |
| Free of what is already known about reserved periods | 5 |

Then one agent writes the best case against the winner. "The present order is right" and "nothing on real data is worth running yet" are open results.

## 6. What must not steer

What is known about earthquakes in California from 2007 on, or in the Nepal and Türkiye windows. Where a source rests on them, the review says so.

## 7. Literature search

Four searches, blind to each other: by method, by observable, by group, by rebuttal. Years 2024 to 2026. Each reports what it searched, what it opened (full text, abstract
or search summary only), and searches that found nothing. Status tags are those of `docs/RESEARCH_LANDSCAPE.md` § 1.1.

About ten agents in all, three at once. Under half a processor hour, all of it arithmetic.
