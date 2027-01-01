# Plan: would ordinary aftershock clustering give "10 of 11 against 4 of 57"?

Written 2027-01-01, before any code of this experiment. **SYNTHETIC throughout.** Inputs: published parameter values as recorded in [literature.md](../_eepas-null/literature.md) § 4 and in the gate-chain plan, and the paper's printed totals. No earthquake row is read, no waveform is opened, nothing is registered.
The supplement of the paper has not been read. What the paper's main text gives is in [reading/comparison.md](reading/comparison.md).

## 1. The question, and what can be asked of it

Lippiello, Petrillo, Godano & Dal Zilio (2025) [`single-study`] report that an index Q, from the first 45 minutes of ground motion after an earthquake of magnitude 6 or more, was at or above 0.18 for 10 of 11 that were followed by a larger one within 10 days and 50 km ("foreshocks"), and for 4 of 57 others (elsewhere: 7 of 64). The paper compares Q with no aftershock model.

In an ordinary ETAS world nothing announces a larger earthquake. But a sequence that happens to be active has more early aftershocks and more chance of a larger one. **How often does an index computed from the first 45 minutes of such a world split 11 foreshocks from 57 others as well as the published one?** And, the other way: **if a real discriminator of the published size existed, would 8 new cases show it against that background?**

**The index itself cannot be computed**, for a real or a synthetic earthquake: its constant, the rule for its plateau level and the hand count are not in what we read. So every index below is a **stand-in**, built from the printed form of the formula and the envelope model of the same group's earlier papers, with our own choices where the paper is silent. Nothing here is a statement about Q.
The finding can only be: what clustering alone does to indices of this kind.

## 2. The worlds

A **case** is one first earthquake of magnitude `M1` at time 0, and everything it triggers in the next 10 days. Nothing happened before it. `M1` takes the values 6.0, 6.1, …, 7.4 with probabilities proportional to `exp(−β M1)`.

**ETAS worlds.** Events of magnitude at least `m0` trigger. A parent of magnitude `m` has on average `G0 · exp(α (m − m0))` direct offspring of magnitude at least `m0` over all time (times `w` for the first earthquake, see scatter). Delays have density proportional to `(t + c)^(−p)`, times `exp(−t/τ)` where a `τ` is given. Offspring magnitudes are continuous, with density proportional to `exp(−β m)` between `m0` and `m_top`.
Places follow `(r² + d · exp(γ (m − m0)))^(−(1+ρ))` around the parent.

| World | m0 | G0 | α | c (days) | p | τ (days) | d (km²) | γ | ρ | β | m_top | Source |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| GA | 5.0 | 0.3632 | 0.942 | 0.0408 | 1.25 | none | 141 | 0.942 | 0.95 | 2.69 | 8.5 | Chu et al. 2011, trench zone. `G0` from its branching ratio 0.559 as `0.559 (β − α)/β` |
| GB | 5.1 | 0.1909 | 1.70 | 0.0083 | 1.06 | none | 84.64 | 1.00 | 1.03 | ln 10 | 8.5 | arXiv 2310.02560, one global fit. `G0 = A c/(p − 1)` with A = 1.38 |
| GC | 5.5 | 0.14902 | 1.2652 | 0.14099 | 1.2062 | none | 368.1 | 0 | 0.6021 | ln 10 | 8.5 | arXiv 2611.12890, eight subduction margins, without its cuts at 3,650 days and 400 km |
| CR41 | 2.5 | from 0.95 | 0.41 β | 10^−2.52 | 0.98 | 10^3.57 | 0.5 | 1.2 | 0.6 | 2.32 | 8.95 | Mizrahi et al. 2021 as row R41 of the gate-chain plan; places are ADR-0097's generic ones |
| CR78 | 2.5 | from 0.80 | 0.78 β | 10^−2.52 | 0.98 | 10^3.57 | 0.5 | 1.2 | 0.6 | ln 10 | 8.95 | Row R78 of the same plan: a design row with a higher `α`, **not a published fit** |

For the two CR rows `G0` is what gives the stated branching ratio under magnitudes capped at `m0 + 6.45`, as `gate_chain.kappa0_of` computes it. "None" for `τ` is simulated as 10^9 days.

**Small events.** The envelope needs events far below `m0`. They are added as events that trigger nothing: every event of magnitude at least `m0` (the first earthquake included) that occurs before 2,700 s gets a Poisson number of small offspring with mean

    w · G0 · exp(α (m − m0)) · (exp(β (m0 − M_low)) − 1) / (1 − exp(−β (m_top − m0))) · Ω(2700 s − t)

where `Ω(u)` is the share of the delay law before `u`, `w` is 1 except for the first earthquake, and `M_low = min(1.0, M1 − 5.5)`. Their delays follow the delay law cut at 2,700 s after time 0; their magnitudes have density proportional to `exp(−β m)` between `M_low` and `m0`.
This continues each law below its own threshold with the same exponents. It is an extrapolation by 2.5 to 5 magnitude units, it gives small events no aftershocks of their own, and no published fit supports it.

**World PG, no cascade.** Page et al. (2016), generic subduction zones, fitted to whole sequences of 10 days after earthquakes of magnitude 6 or more: events of magnitude at least `M` arrive at a rate `10^(a + b (M1 − M)) · (t + c)^(−p)` a day, with a = −2.09, b = 1, c = 0.018 days, p = 0.88. No event triggers another; the fit already holds the cascade.
Drawn: events of magnitude at least `M_low` in (0, 2,700 s], and events of magnitude at least 5.0 in (2,700 s, 10 days]; magnitudes with density proportional to `10^(−M)` up to 8.5. It has no places: every event counts as within 50 km.

**Scatter between sequences** (worlds GAs, GBs, GCs, PGs). Page et al. report that productivity differs between sequences with a standard deviation of 0.71 in `a` (base 10). We take it at face value, though part of it is fitting noise, so it is an upper end. The first earthquake's own offspring, small ones included, are multiplied by `w = 10^(0.71 Z)`, `Z` standard normal: as it stands in PGs, where the published `a` is a mean of logarithms, and divided by its mean `exp((0.71 ln 10)²/2)` in the ETAS worlds, where the published constant is a mean.
For the simulator `w` takes 20 values, the medians of 20 equally likely slices of that law (rescaled to the stated mean in the ETAS worlds). Later events keep `w = 1`.

That makes ten worlds: GA, GB, GC, PG, their four scatter versions, CR41 and CR78.

**Labels.**
- *Excluded*: an event of magnitude at least `M1 + 0.05` inside (0, 2,700 s]. The paper does not say what it did with these.
- *Foreshock*: not excluded, and an event of magnitude at least `M1 + 0.05` in (2,700 s, 10 days] within 50 km of the first earthquake's epicentre.
- *Other*: the rest.
- Reported beside it: the share that would be foreshocks under "at least as large" (`M1 − 0.05`).

**The simulator** is the batched one of ADR-0083 (`rupture.adapters.forecasting.etas_batch`), with the first earthquake as its one source, no background, and one problem for each pair of `M1` and `w`. The small events, world PG, the labels and the indices are new code.

## 3. The stand-in indices

Conventions, so that two programs can agree. Times `t` in seconds from the first earthquake. Each event `i` in (0, 2,700 s] has a relative size `a_i = M_i − M1`. Distance plays no part: every event is taken to be as far from the station as the first earthquake.

- **Envelope of one event**, from Lippiello et al. (2019, *Nature Communications*), equation 4: `F(x) = log10(x) − 3.5 log10(x + 0.43)` for `x > 0`. Its maximum `F_max` is at `x = 0.172`.
  `h_0(t) = F(t/τ_M)` for the first earthquake; `h_i(t) = a_i + F((t − t_i)/τ_M)` for `t > t_i`, and minus infinity before.
- **Noise floor** `−m`, measured from the first earthquake's peak. ABS: `m = M1 − 1.0` (the same station noise for every case, equal to the peak of a magnitude 1.0 event). REL: `m = 5.5` for every case.
- **Envelope**: `e(t) = max(−m, h_0(t), max_i h_i(t))` at `t = 1, 2, …, 2700`.
- **Plateau above noise** `L`. MIN: the smallest `e(t)` for `t` from `10 τ_M` (rounded up) to 2,700, plus `m`. MED: the median of `e(t)` for `t` from 1,351 to 2,700, plus `m`.
- **Peaks.** A candidate is an event with `a_i > −2`. VIS: it counts if `a_i + F_max` is at least 0.3 above `max(−m, h_0(t_i), max over j with t_j < t_i of h_j(t_i))`, the level when it arrives (Peng et al. 2007). ALL: every candidate counts.
- **Stand-in**: `Qs = n × 10^(−2 L)`, `n` the number of counted peaks. It is 0 when there is none.

| Index | Floor | τ_M (s) | Plateau | Peaks |
|---|---|---|---|---|
| **Qs**, the main one | ABS | 25 | MIN | VIS |
| Qs-rel | REL | 25 | MIN | VIS |
| Qs-11, Qs-58 | ABS | 11, 58 | MIN | VIS |
| Qs-med | ABS | 25 | MED | VIS |
| Qs-all | ABS | 25 | MIN | ALL |
| n2 | a plain count: events with `a_i > −2` | | | |
| n3 | a plain count: events with `a_i > −3` | | | |
| nrec | a count above a level that falls with time: events with `a_i ≥ −4.5 − 0.75 log10(t_i / 86,400 s)` (Helmstetter et al. 2006) | | | |

A case is **flagged** when its index is at or above a threshold, for all nine. The range of `τ_M` is the one the 2019 paper reports (11 to 58 s). The paper's 0.18 is not used: it belongs to a constant we do not have.

## 4. What is measured

For each world and index, from the pool of foreshock cases and the pool of other cases:

1. The share of foreshock cases `h(f)` flagged at the threshold that flags a share `f` of others: the smallest threshold whose false-alarm share is at most `f`, for `f` = 4/57 and 7/64. And the area under the curve of hits against false alarms.
2. **`P_split`**: draw 11 foreshock cases and 57 others at random from the pools. The split is *reached* if some threshold flags at least 10 of the 11 and at most 4 of the 57. Computed exactly from the two pools: with `x` the second smallest of the 11 values, reached if at most 4 of the 57 are at or above `x`. The same for 11 and 64 with at most 7.
3. **`P_fixed`**: the same with the threshold set beforehand at the false-alarm share 4/57 (or 7/64) of the whole pool.
4. 95 % limits by resampling the cases of both pools 400 times.

**What could make the null stronger**, each measured as the change in `P_split` and in `h(4/57)`:

| | Addition | How |
|---|---|---|
| T | threshold chosen on the same events | `P_split` against `P_fixed` |
| M | magnitude | others given the foreshocks' distribution of `M1` (which removes it); others only with `M1 ≥ 6.5`; others only with `M1 < 6.5` |
| R | regions | foreshocks from all usable worlds without scatter in equal parts, others from one world; the largest over that world |
| P | scatter between sequences | the four scatter worlds |
| E | missing early events | `nrec` against `n3`; `Qs` against `Qs-all` |
| H | one free choice made knowing the outcome | the station's noise may be 0.5 lower or higher: foreshocks get the largest of the three `Qs`, others the smallest. **Nothing suggests this was done.** It shows how much room one unblinded choice leaves |

**The other direction.** A test on 8 new foreshock cases with a threshold fixed beforehand: "more hits than clustering gives". Take `h0`, the upper 95 % limit of `h(7/64)`, largest over usable worlds and the nine indices. `k*` is the smallest number of hits with `P(Binomial(8, h0) ≥ k*) ≤ 0.025`. Power is `P(Binomial(8, h1) ≥ k*)` for `h1` = 10/11, 0.587 (the lower 95 % limit of 10 of 11), 0.5 and 0.3. Also for 11 and 20 cases, and with the scatter worlds.
This is arithmetic on simulated rates. It takes the false-alarm share of the fixed threshold as known, which is favourable to the test.

## 5. Sizes, seeds, cost

- **30,000 cases a world.** The envelope is computed for every foreshock case and for the first 6,000 other cases in order of drawing.
- Seeds: `SeedSequence([20270101, world, stream, batch])`, worlds numbered in the order GA, GB, GC, PG, GAs, GBs, GCs, PGs, CR41, CR78. Batches from 900 on are for timing and checks and are never judged.
- One process, `nice -n 10`, one thread, batches that resume, each naming its code and this plan.
- **Ceiling: 2 processor hours of judged runs.** Time one batch of each world first. If the whole would take more, multiply every count by one factor, not below 0.3. If that is not enough, drop CR41, then Qs-11 and Qs-58, and say so.
- **Stopping rule.** The programme is fixed by the timing and runs once. No world is extended because of what it shows.

**Power of this study.** With 900 foreshock cases (30,000 at a share of 3 %) a hit share near 0.5 is known to ± 0.03, and `P_split`, which goes about as its tenth power, to a factor of about 2. That separates 0.05 from 0.001 easily, and cannot tell 0.001 from 0.0003.

## 6. Marks, fixed now

| Mark | Passes if |
|---|---|
| K1 slow reference | a second program, written by another agent from this file alone, gets the same labels and counts exactly, and the same `L` and `Qs` values within 10^−9, on 50 stored cases of each world |
| K2 constants | in every world, the first earthquake's direct offspring of magnitude at least `m0` (PG: at least 5.0) within 10 days, and all small events, against their expected totals: absolute z below 4. Magnitudes and delays of the small events against their laws: p at least 10^−4 |
| K3 usable world | between 1 % and 15 % of first earthquakes are foreshock cases. A world outside is shown and enters no verdict. (The review took 5 to 10 % as the real share.) |
| K4 enough cases | a usable world has at least 300 foreshock cases. Otherwise it is shown and enters no verdict |
| K5 formula | `P_split` from the formula agrees with 200,000 selections drawn one by one, within 4 standard errors, in the three largest cells |

If K1, K2 or K5 fails there is **no verdict**, only description. A failed mark is not repaired in this plan.

## 7. Verdicts, written now

The *plain arm* of a world is: its own pools, threshold chosen on the same events, as the paper did.

- **"Clustering alone gives such a result"**: in some usable world without scatter, for Qs or for one of the three counts, the lower 95 % limit of `P_split` (11, 57) is at least 0.05.
- **"Not found in what was tried"**: for all nine indices and every usable world without scatter, the upper 95 % limit of `P_split` is below 0.001 for both selections, and adding any one of T, M, R, P or E leaves it below 0.01.
- **Otherwise "in between"**, with the cells named.
- H is reported beside the verdict and does not enter it.
- **"Eight cases are enough for the published size"**: power at `h1` = 10/11 is at least 0.80. **"Also for its lower limit"**: at `h1` = 0.587 as well.

Whatever the verdict, it is about these stand-ins in these worlds.

## 8. What this cannot say

- Whether Q works. A world without precursors cannot show a precursor.
- What Q would be in these worlds. The stand-ins share its printed form and differ from it by a constant, by the plateau rule, by a real station's noise and path, and by a person counting peaks.
- Whether real sequences look like these worlds in their first 45 minutes. No world was fitted to early aftershocks, and all continue a law far below the magnitudes it was fitted on.
- Anything about cases from one sequence: every case here stands alone, with no earlier activity.
- The selection of the 68. We copy its sizes, not its regions, years or rejected cases, which we do not know.

## 9. Before the code

An agent that did not write this attacks it. Its findings and our answers go in `plan-review.md`, and changes to this file are committed before any code.
