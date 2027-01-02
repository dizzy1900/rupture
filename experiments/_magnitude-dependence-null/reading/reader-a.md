# Reader A: "magnitudes depend on the parent" as a procedure

Written 2027-01-01 by the session that leads this work, before it had seen reader B's record. Nothing was computed. No earthquake row, catalogue or data file was opened. Papers are paraphrased; at most 15 words are quoted from any one source.

*Changed 2027-01-01 after a reviewer counted the quoted words:* two quoted phrases of the preprint (seven words) are now paraphrased, so that nine words of it remain quoted.

**SP2026** is Sornette & Petrillo (30 Nov 2026), "Earthquake magnitude dependence: Scale invariance through local broken scaling", arXiv:2611.41350v1 [`single-study`, `preprint`, `contested`].

## A. What I could open, and how

| Source | What | How |
|---|---|---|
| SP2026 | the abstract page, and the HTML full text (main text, End Matter, supplement S1 to S10, Table 2) | through a fetching tool that returns the page's text in parts. About the first 91,000 of 96,000 characters came back as text; the last stretch, after S10, was reported as holding only the site's boilerplate. **I read the tool's extraction, not the page itself.** The PDF came back unreadable and was not used |
| SP2026 | code, data | none linked in the text read. The catalogue it uses is cited, not linked, and was not looked for |
| The rivals and predecessors | **not read by me.** Known to me from the project's literature record of 2026-12-31 only | left to reader B and the search agent, so that one record of them is made apart from this one |

## B. The procedure as steps

*Printed* means the source says it. *Inferred* is my reading. *Silent* means I found nothing.

### B1. Data

1. *Printed.* A relocated Southern Californian catalogue, a rectangle from 33° to 35.5° N and 115.5° to 119.5° W. Local magnitudes reported to 0.01. Events of 1.5 and more; the model's lower edge is 1.495 and a magnitude is scored as the bin of width 0.01 around it.
2. *Printed.* Location-quality rules (horizontal error under 1 km for one location method; under 2 km and a residual under 0.4 s for the others).
3. *Printed.* Development period 2016 to 2022: 15,138 events. The first 300 days are history only. Parameters are estimated on events before 2019-01-01 and then frozen. Scored 2019 to 2022: 9,568 targets. Backcast 2008 to 2015: 15,841 events. Forward 2023 to 2025: 5,986 events. History is updated event by event; nothing is refitted.
4. *Not reconciled in the source:* "2016 to 2018" in one place, "before 2019" in another, and nine three-month training blocks in a third (which would be 27 months, about what is left of three years after 300 days).

### B2. Parents

5. *Printed.* No family tree is built. Every earlier event `i` is a candidate mother of target `j`, with rate
   `q_ij = K exp(α (M_i − 1.5)) h(t_j − t_i) k_i(x_j − x_i)`.
   `h(τ) ∝ (τ + c)^(−p)` on 0 < τ ≤ 300 days. `k_i(r) ∝ D_i^ρ (|r|² + D_i)^(−1−ρ)` out to 50 km, with `D_i = d exp(γ (M_i − 1.5))`.
6. *Printed.* `γ` = 0.8 and `ρ` = 1 are fixed. Estimated: `K` = 0.297, `α` = 0.871, `c` = 2.85 × 10⁻⁴ days, `p` = 0.936, `d` = 0.005 km². The branching ratio is not constrained. (*Inferred:* `h` and `k` are normalised over their truncated supports, so that `K exp(α(M − 1.5))` is a number of events; the printed branching ratio of 0.50 under a plain magnitude law agrees with that.)
7. *Printed.* Background: one rate for each of forty cells of 0.5°, and a smoothed density inside the cell. *Silent:* the smoothing, and how background and triggering are separated in the fit.
8. *Printed.* Weights `w_ij = q_ij / (μ_j + Σ_k q_kj)` and `w_0j = μ_j / (μ_j + Σ_k q_kj)`. They do not use the target's magnitude. The median background weight is 0.0031 and its quartiles are 1.3 × 10⁻⁵ and 0.994: most targets are nearly all one or the other.
9. *Silent:* the objective and the optimiser of the occurrence fit.

### B3. The magnitude laws

Write `a = M − m*` with `m*` = 1.495, and `β₋ = β_a − δ`, `β₊ = β_a + δ`.

10. *Printed.* **Two-branch law** for an offspring of a mother of magnitude `M`: density `exp(−β₋ (u − m*) − 2δ (u − M)₊) / Z(a)` for `u ≥ m*`, with `Z(a) = (1 − exp(−β₋ a))/β₋ + exp(−β₋ a)/β₊`. The slope is `β₋` below the mother's magnitude and `β₊` above. `δ` = 0 is the plain law. Against the plain law with exponent `β_a` its log-ratio is a tent with its top at `u = M`.
11. *Printed.* Exponents: a local exponent `β̃_c` for each cell, regularised toward the region; offspring `β_a = exp(η_a) β̃_c`, background `β_b = exp(η_b) β̃_c`. Fitted `δ` = 0.389 (interval over training blocks 0.166 to 0.578), `η_a` = −0.0560, `η_b` = 0.0194. Regional b = 0.959. *Silent:* the regularisation.
12. *Printed.* **Smooth law**, the main comparison: an offspring exponent `exp(η_a) β̃_c exp(g (M_i − 2.5))` with `g` = −0.1268, so three magnitude parameters as well. *Inferred:* a plain exponential above `m*` with that exponent. *Silent:* whether `η_a` and `η_b` are fitted again for each law.
13. *Printed.* Other comparisons: one local exponent; separate background and offspring exponents; a kink at one fitted magnitude for all mothers; a kink at `s + b M_i` (fitted `s` = −0.185, `b` = 1.094; it adds 2.00 nats); unequal contrasts below and above (0.555 and 0.219).
14. *Printed.* The forecast for target `j` is the mixture `w_0j f_b(m) + Σ_i w_ij f_a(m | M_i)`; the score is the probability of the target's bin, renormalised above the scoring threshold `C`.
15. *Silent:* the fitting objective for the magnitude parameters. *Inferred:* the training log score of that mixture.

### B4. The score

16. *Printed.* For each target, the log of the two-branch probability less the log of the rival's; the gain `G` is the sum over targets, in nats.
17. *Printed.* Standard error: targets within 1 km and 1 day of each other are joined into components (5,309 among the 9,568 targets); the variance is the sum over components of the squared sum of centred differences, times `L/(L − 1)`. It is conditional on the fitted parameters. Components are for the variance only and are not called families.
18. *Printed.* Also: resampling of 16 quarters, and a sign test over quarters (12 of 16 positive against the smooth law).

### B5. Cuts against incompleteness

19. *Printed.* **Dynamic threshold.** `Mc(t) = M − 4.5 − 0.75 log10(t days)` taken at its largest over strictly earlier events within 20 km, plus a margin of 0.2; each target's threshold is the larger of that and `C`, rounded up to a bin; magnitude parameters are refitted on the eligible training targets and the laws renormalised. Leaves 9,421 targets.
20. *Printed.* **Exclusions.** Drop targets within 1 hour of an earlier event of 4 or more within 20 km (9,020 left); or within 1 day, with thresholds of 2.0 (2,466 left).
21. *Printed in part.* **Rate caps**, adapted from a published rate-dependent method: the ten preceding earthquakes, limits of 100 and 200 events a day. *Silent:* the spatial reach, whether a target is dropped or its threshold raised, and how many targets remain.
22. *Printed.* Also: a floor on `d` from location error; the cell with the two swarms removed from history, training and scoring (6,310 targets left); higher thresholds 1.7 and 2.0.

### B6. The authors' own nulls

23. *Printed.* 384 synthetic seven-year catalogues, each put through the whole procedure (refit, then score), with weights estimated without the simulated family tree: 128 with short-term detection loss, 128 with a reporting state, 128 with the two-branch law planted (64 each at `δ` = 0.37 and 0.74) and detection loss. A figure caption says 32 where the text says 128.
24. *Printed.* Detection-loss null: local detection, short-term losses that depend on magnitude, and a blind time of 10 seconds after an equal or larger nearby event. *Silent:* the law, its width, its reach, every constant.
25. *Printed.* Reporting-state null: each cell switches between two states, mean stay seven days; the excess of a magnitude over 1.5 is multiplied by 0.8 in one and by 1.2 in the other.
26. *Silent:* the occurrence parameters of the generators and the number of events or targets in a synthetic catalogue.
27. *Printed.* The 99th percentiles of the gain over the smooth law are 8.12 and 6.89 nats. The median fitted contrast under the nulls is 0.046 and 0.045, which the authors call "small but nonzero". Every planted catalogue exceeds the larger percentile; median fitted `δ` 0.391 and 0.764. The authors limit these rates to their generators and sample sizes.
28. *Not reported:* the mean, the median or the spread of the null gains; any null gain per event; a null with a b-value that differs between places below the cell size; a null with magnitude error; any null after the stricter cuts.

## C. The numbers

Gains of the two-branch law in nats, 2019 to 2022, ± one sequence-clustered standard error (Table 2 of SP2026).

| Analysis | Targets | Over local GR | Over separate GR | Over fixed kink | Over smooth |
|---|---|---|---|---|---|
| Primary | 9,568 | 94.50 ± 31.73 | 84.73 ± 27.38 | 97.95 ± 25.23 | **24.84 ± 10.46** |
| Kink free | 9,568 | 96.50 ± 32.22 | 86.73 ± 27.90 | 99.94 ± 25.76 | 26.84 ± 10.83 |
| Dynamic threshold | 9,421 | 48.50 ± 13.30 | 44.70 ± 11.89 | 63.85 ± 12.97 | 16.00 ± 5.77 |
| Rate cap 100 a day | not printed | 32.25 ± 7.76 | 29.55 ± 7.59 | 47.06 ± 10.51 | 7.55 ± 4.48 |
| Rate cap 200 a day | not printed | 32.47 ± 8.11 | 29.90 ± 8.18 | 47.38 ± 11.07 | 8.25 ± 4.82 |
| Location floor | not printed | 101.42 ± 36.72 | 97.11 ± 34.29 | 118.40 ± 31.62 | 20.99 ± 11.35 |
| Without the swarm cell | 6,310 | 19.45 ± 4.61 | 17.18 ± 4.36 | 14.26 ± 4.20 | 8.68 ± 2.88 |

- Per target over the smooth law: 24.84 / 9,568 = **0.00260** (printed). My arithmetic for the others: 16.00 / 9,421 = 0.00170; 8.68 / 6,310 = 0.00138; the rate caps at least 7.55 / 9,568 = 0.00079 and 8.25 / 9,568 = 0.00086, "at least" because the number of targets left is not printed.
- Exclusion of the first hour after events of 4 and more: 14.87 over 9,020 targets (0.00165). They are 5.7 % of targets and carry 40 % of the primary gain. First day, thresholds 2.0: 3.42 over 2,466.
- Thresholds: 19.50 over 6,216 at 1.7; 11.43 over 3,226 at 2.0. At 2.5 (1,110 targets) between −1.3 and 1.8; at 3.0 (386) between −0.1 and 2.1: no power there, as the authors say.
- Frozen replications: backcast 22.75 ± 7.70 over 15,841 (0.00144 each), of which 17.76 outside the swarm cell; forward 8.82 ± 4.56 over 5,986 (0.00147 each), one-sided p 0.027, of which 8.03 outside the swarm cell; both together 31.57 ± 8.94.
- Two swarms hold 17.4 % of targets and 59.8 % of the primary gain.
- The expected gain per target under the fitted law is printed as 2.6 × 10⁻³, and the summed expected gain as 15.84 nats. (9,568 × 0.0026 would be 24.9, so the two printed figures are not the same quantity; I could not tell from the text which targets the 15.84 covers.)
- Shifting the kink by 0.25 either way costs 14.5 and 15.8 nats.
- Implied chance that an offspring exceeds its mother, against the plain law: 1.54 times at two units above the threshold and 2.25 times at three, for exponent 2.2 and contrast 0.39.

## D. What the authors say about other explanations

- Detection loss bites below the mother's magnitude by an amount that shrinks with time; under a detection that improves with magnitude, the ratio to the plain law cannot fall above the mother's magnitude. So it cannot make the falling side of the tent. (*My note:* it can make a rising side, and the comparison law is smooth in the mother's magnitude, not in the offspring's.)
- A mixture of states gives a smooth, convex log-ratio and no corner.
- They say the argument does not cover combinations of detection, state and magnitude error, and give the two simulated nulls for that.
- A finer b-value grid (0.1°) changes the gain from 24.84 to 25.45.
- The free kink adds 2.00 nats; they note that this does not separate a sharp corner from a narrow crossover.

## E. Open choices a re-implementation has to make

1. The occurrence fit: objective, optimiser, how the background rate of a cell is estimated and smoothed.
2. The regularisation of the local exponent.
3. Whether `η_a` and `η_b` are refitted for each law; the objective of the magnitude fit.
4. The rate caps: reach, drop or raise, what the rate of the preceding ten earthquakes is taken to be.
5. Whether a cut refits the occurrence parameters too, or only the magnitude ones.
6. How a target with no candidate mother is scored (four such targets are mentioned).
7. For a null: every constant of the detection law, and the generator's occurrence parameters.

## F. Earthquakes of the project's reserved years that I have seen results for

California from 1998-01-01 is reserved. **Everything SP2026 shows is inside it**: gains of this method on Southern Californian events of 2008 to 2015, 2016 to 2022 and 2023 to 2025, with the share owed to the Westmorland and Calipatria swarms, a figure for the swarm cell in 2012, and fitted occurrence and magnitude parameters. No single earthquake's result was shown apart from those swarms. I should therefore not choose the rules of a real test of this method on Californian events of those years.
