# Reader B: the second reading, made apart

Written 2027-01-01 by a second AI agent that did not see reader A's record. It was given the search agent's reading list ([sources.md](sources.md)) and the same rules: only what is lawfully open, no dataset, at most 15 words quoted from any one source. Its record is kept as it was returned; nothing in it was checked by the lead session except where [comparison.md](comparison.md) says so.

*Changed 2027-01-01 after a reviewer counted the quoted words:* eight section headings and labels of the preprint that stood in quotation marks are now described in our words, so that 12 words of it remain quoted. Nothing else in this record was changed; git keeps it as it was returned.

**The 2026 preprint was opened and read in full** (arXiv HTML v1: main text, End Matter, Supplement S1–S10, both tables, all figure captions; the PDF was also searched for data/code statements). Figures themselves were not seen, so values that exist only as plotted curves are missing.

**Evidence marks.** [D] = I read the source's own text. [F] = full text read through a summarising fetch tool, so numbers need checking. [A] = abstract only. [S] = search summary only. Within the recipe: STATES (with location), INFERRED (mine), SILENT → OPEN.

---

## Part 1. The 2026 preprint as a recipe [D throughout]

### A. Data

1. **Catalogue.** Hauksson–Yang–Shearer waveform-relocated Southern California catalogue, 1981–2025 release. STATES (End Matter, the paragraph on the data and how it was implemented).
2. **Region.** Rectangle 33°–35.5°N, 115.5°–119.5°W. STATES (same place). Depth limit: SILENT.
3. **Location quality.** Keep GrowClust relocations with horizontal error < 1 km; for other location methods require horizontal error < 2 km and travel-time residual < 0.4 s. STATES (S9, where the data are selected).
4. **Magnitude.** Local magnitude M_L ≥ 1.5, reported to 0.01; lower edge m* = 1.495. STATES (Eq. 1–2 text; the data paragraph).
   - What happens to events whose magnitude is not typed M_L: SILENT. S9 (on the replication with frozen fits) mentions an unchanged magnitude harmonisation that is defined nowhere. OPEN: drop them; keep the catalogue value; link to network M_L.
5. **Periods.** STATES (End Matter; S9):
   - Development 2016–2022; first 300 days are history only.
   - All parameters estimated on events before 1 Jan 2019.
   - Development evaluation 2019–2022 (16 quarters).
   - Backcast 2008–2015 and forward 2023–2025, same frozen fits, history updated event by event, 300 days of prior history "in each period".
   - OPEN: whether those 300 days precede each period or are its first 300 days.
   - The backcast is not clean: the authors say part of 2008–2015 was used to screen completeness and pair counts (S9).
6. **Counts.** STATES:
   - 15,138 development events with M_L ≥ 1.5.
   - 9,568 evaluation targets in 2019–2022, forming 5,309 linked components.
   - 15,841 backcast targets; 5,986 forward targets.
   - Training target count: SILENT. INFERRED: 15,138 − 9,568 = 5,570 pre-2019 events including the history-only days; S9 speaks of nine three-month training blocks, so training targets run from about late Oct 2016 to Dec 2018.
   - Component counts for backcast and forward periods: SILENT.

### B. Parents

1. **No mother is assigned.** Every strictly earlier event is a candidate mother with a soft weight; the target's predictive magnitude law is a mixture. STATES (Eq. 4–5; the closing section on what stays open says the test does not identify individual pairs).
   - w_ij = q_ij / (μ_j + Σ_k q_kj); background weight w_0j = μ_j / (μ_j + Σ_k q_kj). Weights never use the target's magnitude.
2. **Triggering rate.** STATES (End Matter):
   - q_ij = K·exp[α(M_i − 1.5)]·h(t_j − t_i)·k_i(x_j − x_i).
   - h(τ) ∝ (τ + c)^(−p), normalised on 0 < τ ≤ 300 days.
   - k_i(r) ∝ D_i^ρ (|r|² + D_i)^(−1−ρ), truncated at 50 km, D_i = d·exp[γ(M_i − 1.5)].
   - Fixed: γ = 0.8, ρ = 1. Estimated: K = 0.297, α = 0.871, c = 2.85×10⁻⁴ d, p = 0.936, d = 0.005 km². No uncertainties given.
   - α is free; branching ratio is not constrained below one.
   - Exact normalising constants of the truncated kernels: INFERRED (unit integral over the truncated support).
3. **Background.** One rate in each of forty 0.5° cells plus a kernel-smoothed density inside each cell. STATES (End Matter). Kernel type, bandwidth, estimator, and whether events are weighted by background probability: SILENT → OPEN.
4. **How the occurrence model is fitted.** On pre-2019 events. Objective, algorithm (direct likelihood or EM), and whether jointly with magnitudes: SILENT. INFERRED two-stage: S9 refits magnitude laws "at fixed occurrence weights".
5. **"Background event".** There is no such class. Only w_0j exists. STATES (S9): median w_0j = 0.0031, quartiles 1.30×10⁻⁵ and 0.994. Four targets have no candidate mother.
6. **Minimum mother magnitude H.** H = 1.5 in the primary run; variants H ∈ {1.5, 2.0, 2.5}. STATES (Table 1).
7. **Weight variants.** Isotropic (primary), locally elliptical, doubled spatial scales. STATES that they exist (End Matter); their definitions are SILENT.
8. **Linked components** (≤ 1 km and ≤ 1 day) are used only for standard errors, never as genealogy. STATES (S2).

### C. The model

All densities are for u ≥ m*, with a = M − m*. β values are natural-log exponents.

1. **Two-branch law (Eq. 1–2).** STATES.
   - f(u | M) = exp[−β₋(u − m*) − 2δ·max(u − M, 0)] / Z(a).
   - Z(a) = (1 − e^(−β₋a))/β₋ + e^(−β₋a)/β₊, with β± = β_a ± δ.
   - Log-density continuous; slope jumps from −β₋ to −β₊ at u = M. δ = 0 gives GR.
   - Relative to GR with β_a it is a symmetric tent c(a) − δ|u − M| (Eq. 3).
   - A mother below m* would give a pure β₊ exponential (Eq. S4); not used in the primary run.
2. **Local exponents.** β̃_c is estimated per 0.5° cell from training magnitudes with a regional regularisation. STATES (End Matter). Estimator and regularisation strength: SILENT. Whether the cell is the target's or the mother's: SILENT → OPEN.
3. **Parameters of the two-branch model (three).** STATES (S9, on further magnitude controls):
   - Background exponent β_b = e^(η_b)·β̃_c, η_b = 0.0194.
   - Offspring central exponent β_a = e^(η_a)·β̃_c, η_a = −0.0560.
   - Common δ = 0.389, 95% training-block interval 0.166–0.578.
   - No intervals for η_a, η_b. Regional training b = 0.959. Regional β̂₋ ≈ 1.70, β̂_b ≈ 2.25 (S10).
4. **Background density f_b.** INFERRED exponential from m* with exponent β_b; the paper only calls it a normalised GR density.
5. **Smooth mother-dependent competitor (Eq. 11).** STATES: single GR law with exponent β_s(M_i) = e^(η_a)·β̃_c·exp[g(M_i − 2.5)]; three magnitude parameters. Fitted g = −0.1268. Its own η_a, η_b values: SILENT.
6. **Local GR competitor.** One GR law with the local exponent. INFERRED zero fitted magnitude parameters.
7. **Separate GR competitor.** Distinct background and offspring exponents. INFERRED two multipliers. Fitted values: SILENT.
8. **Fixed-kink competitor.** Two-branch law with one common fitted kink magnitude κ. Fitted κ and its δ: SILENT.
9. **Extra competitors (S9).**
   - Stepwise: offspring exponent free in each 0.5-unit bin of mother magnitude.
   - Adaptive: a local Gamma distribution on the exponent updated from earlier neighbours' magnitude excesses, giving a Lomax predictive; two weightings (scaled to effective neighbour number, unscaled). Neighbour definition and priors: SILENT.
   - Asymmetric: central slope tied to background slope, separate δ₋, δ₊.
   - Free anchor: kink at κ_i = s + b·M_i.
10. **Upper cut.** None; normalisation runs to infinity (Eq. 6). STATES.
11. **Binning (Eq. 6).** STATES. Each target is scored by the probability the whole mixture gives to its bin [m − 0.005, m + 0.005), divided by the mixture mass above C − 0.005, where C is the scoring cut.

### D. The fit

1. Occurrence parameters fitted on pre-2019 data, then frozen. STATES.
2. Magnitude parameters fitted on training targets with occurrence weights fixed; objective INFERRED to be the summed log bin-probability of Eq. 6 (the paper says only "estimated" and "training log score").
3. Out of sample, every parameter is held fixed; only the history grows. STATES (S2).
4. Refits happen only in named variants: C = H = 2.0; dynamic threshold; removal of cell 7; block-bootstrap intervals (nine three-month blocks resampled 200 times, local slopes recomputed, weights fixed). STATES (Table 1 caption; S9).
5. Rows with C > H (1.7, 2.0 with H = 1.5): INFERRED no refit, only renormalisation by Eq. 6.

### E. Cuts against incompleteness

| Device | Rule | Effect on gain over the smooth law (2019–2022) |
|---|---|---|
| Raised scoring cut | C = 1.7, 2.0 (H = 1.5) | 19.50 on 6,216; 11.43 on 3,226 |
| Raised cut for both | C = H = 2.0, all refitted | 12.15 on 3,226 |
| Higher cuts | C = 2.5, 3.0, H ∈ {1.5, 2.0, 2.5} | −1.3 to 1.8 on 1,110; −0.1 to 2.1 on 386; authors call these uninformative |
| (a) First-hour exclusion | Drop targets within 1 h of an earlier M_L ≥ 4 within 20 km, C = 1.5 | 14.87 on 9,020 |
| (b) First-day exclusion | Same with 1 day, C = H = 2.0 | 3.42 on 2,466 |
| Dynamic threshold | See below | 16.00 ± 5.77 on 9,421; δ̂ = 0.374 |
| Rate cap 100/day | See below | 7.55 ± 4.48; δ̂ = 0.380 |
| Rate cap 200/day | See below | 8.25 ± 4.82; δ̂ = 0.384 |

- **Dynamic threshold.** STATES (S9): take the maximum over strictly earlier events within 20 km of M − 4.5 − 0.75·log10(t in days) (Eq. 9); add 0.2; take the larger of that and C; round up to a reported bin. Refit magnitude laws on eligible training targets and renormalise each mixture over the target's own range. A target is dropped only if its magnitude is below its threshold.
- **Rate caps.** STATES only that they are adapted from Hainzl (2016, SRL), use the ten preceding earthquakes, and limits of 100 and 200 events per day. How the rate is computed, over what area, and whether targets are dropped or thresholds raised: SILENT → OPEN. Remaining N: SILENT.
- **Not used:** positive differences, b-positive. The paper cites the positive-difference literature but applies neither.
- **Share near large events.** The 548 first-hour targets (5.7%) supply 40% of the primary gain. STATES (S9).

### F. The score

1. **Statistic.** G_A = Σ_j [ln P_two-branch,j(m_j) − ln P_A,j(m_j)], total nats over evaluation targets (Eq. 7). Per-event value G/N also given.
2. **Standard error.** STATES (Eq. S10): link targets separated by ≤ 1 km and ≤ 1 day into connected components; variance = L/(L−1) × Σ over components of the squared sum of (d_j − mean d). Nothing is resampled. Conditional on fitted parameters; estimation uncertainty excluded (authors say so). Epicentral or hypocentral distance: SILENT.
3. **Tests.** STATES:
   - One-sided normal approximation: forward period p = 0.0265 (also printed 0.027); backcast + forward combined 31.57 ± 8.94, p = 0.0002.
   - Sign test on quarters: 12 of 16 positive against smooth, p = 0.038; 13 of 16 against fixed kink, p = 0.011.
   - Quarter resampling: 2,000 resamples of the 16 quarters, used for ranges of per-event gain.
   - No p-value is printed for the development total. My arithmetic: 24.84/10.46 = 2.37, one-sided ≈ 0.009.
4. **Kink-shift placebo.** Moving every kink by −0.25 or +0.25 costs 14.5 or 15.8 nats in 2019–2022 and 5.14 or 8.89 in 2023–2025; zero shift is best of five positions in all periods. Other shift values are figure-only.
5. **Free anchor.** Training fit ŝ = −0.185 [−0.85, 0.79], b̂ = 1.094 [0.71, 1.50], the latter hitting the search bound (search −4 ≤ s ≤ 1, 0 ≤ b ≤ 1.5). Out of sample it adds only 2.00 nats (26.84).
6. **Synthetic nulls with independent magnitudes and incompleteness: yes, run** (S9, on calibration against observation).
   - 384 seven-year synthetic catalogues, each fitted separately with the same chronology; weights estimated without the simulated genealogy.
   - Null 1 (128 catalogues): local detection, short-term magnitude-dependent losses, and a 10-second blind time after equal or larger nearby events.
   - Null 2 (128 catalogues): each spatial cell switches between two reporting states, mean residence seven days, scaling the magnitude excess above 1.5 by 0.8 or 1.2.
   - Result: 99th percentiles of G are 8.12 and 6.89 nats; neither set reaches 24.84. Median fitted δ under the nulls is 0.046 and 0.045, small but not zero. Mean shift profiles are not exactly flat.
   - Power runs (64 + 64 catalogues) with a true two-branch law at δ = 0.37 and 0.74 under the short-term-loss detector: all exceed the larger null percentile; median δ̂ = 0.391 and 0.764.
   - SILENT: generator parameters (rates, b, detection-curve constants, what "nearby" means), medians and means of G under the nulls (figure-only), and any null for the 3-year forward period or for the stricter cuts.
   - My observation, not the authors': the rate-capped gains (7.55, 8.25) and the forward gain (8.82) are about the size of the null 99th percentiles, but those nulls were calibrated for the 7-year primary design, so the comparison is not like for like.
7. **Other self-checks.**
   - Pair statistics (S9): a two-branch fit on forward pairs within 5 km and 7 days gives half-contrast 0.15; 80.4% of those pairs start in the Brawley cell; pair count is 6.45 times the matched ETAS median; a near–far contrast of first larger partners has the sign opposite to the two-branch expectation. The authors do not use these for inference.
   - Magnitude-difference histogram (S4): for mothers M ≥ 2.5, the zero-difference bin holds 26.88 weighted counts against 16.82 expected, about 60% excess; null bands from 32 catalogues per null, pointwise only.
   - Expected gain under the fitted two-branch law: 15.84 nats, against 24.84 realised (S5).

### G. Every number

**Gains of the two-branch law, 2019–2022, total nats ± sequence SE (Table 2):**

| Analysis | Local GR | Separate GR | Fixed kink | Smooth |
|---|---|---|---|---|
| Primary (N = 9,568) | 94.50 ± 31.73 | 84.73 ± 27.38 | 97.95 ± 25.23 | 24.84 ± 10.46 |
| Free anchor | 96.50 ± 32.22 | 86.73 ± 27.90 | 99.94 ± 25.76 | 26.84 ± 10.83 |
| Dynamic threshold (N = 9,421) | 48.50 ± 13.30 | 44.70 ± 11.89 | 63.85 ± 12.97 | 16.00 ± 5.77 |
| Rate cap 100/day | 32.25 ± 7.76 | 29.55 ± 7.59 | 47.06 ± 10.51 | 7.55 ± 4.48 |
| Rate cap 200/day | 32.47 ± 8.11 | 29.90 ± 8.18 | 47.38 ± 11.07 | 8.25 ± 4.82 |
| Location-error floor | 101.42 ± 36.72 | 97.11 ± 34.29 | 118.40 ± 31.62 | 20.99 ± 11.35 |
| Without cell 7 (N = 6,310) | 19.45 ± 4.61 | 17.18 ± 4.36 | 14.26 ± 4.20 | 8.68 ± 2.88 |

**Threshold table (Table 1), gains over fixed kink / smooth / per event ×10⁻³:**

| Selection | N | G_fixed | G_smooth | Per event |
|---|---|---|---|---|
| C = 1.5 | 9,568 | 97.95 | 24.84 | 2.60 |
| C = 1.7 | 6,216 | 58.01 | 19.50 | 3.14 |
| C = 2.0 | 3,226 | 30.44 | 11.43 | 3.54 |
| C = H = 2.0 | 3,226 | 18.13 | 12.15 | 3.77 |
| C = 1.5 (a) | 9,020 | 54.17 | 14.87 | 1.65 |
| C = H = 2.0 (b) | 2,466 | 6.22 | 3.42 | 1.39 |
| C = 2.5 | 1,110 | −2.1 to 3.5 | −1.3 to 1.8 | n/a |
| C = 3.0 | 386 | −2.2 to −0.9 | −0.1 to 2.1 | n/a |

**Other periods (gain over smooth).**
- Backcast 2008–2015: 22.75 ± 7.70 on 15,841 (4.99 inside cell 7, 17.76 outside).
- Forward 2023–2025: 8.82 ± 4.56 on 5,986 (8.03 from outside cell 7).
- Per-event values for these are not printed; my arithmetic gives about 1.4×10⁻³ and 1.5×10⁻³.
- Stated likelihood ratios: 6×10¹⁰ (2019–2022) and 6.6×10³ (2023–2025).

**Other competitors and variants (2019–2022).**
- Stepwise-in-mother-magnitude: 20.45 (SE 7.17).
- Adaptive Lomax: 52.23 (SE 13.42) scaled, 65.57 (SE 23.07) unscaled.
- Local b on a 0.1° grid: 25.45.
- Swarm-specific occurrence models: 11.47 and 3.48 nats under the preferred Westmorland and Calipatria specifications.
- Per-event ranges at C = H = 2.0: all targets 3.77 [0.26, 6.29]; outside first hour 2.04 [−0.05, 4.09]; outside first day 1.39 [−0.58, 3.32] (×10⁻³).
- Positive in all nine combinations of three cuts and three weight specifications; the individual values are not printed.

**Where the gain sits.**
- The two swarms hold 17.4% of targets and 59.8% of the gain.
- By highest-weight candidate mother: +30.87 nats for targets above it, −10.34 below, +4.31 at equality.
- Asymmetric fit: δ̂₋ = 0.555 (0.275–0.811), δ̂₊ = 0.219 (0.025–0.371).

**Exceedance ratio.** Chance that a direct offspring exceeds its mother, relative to GR: R(a) = e^(δa) / (β₊·Z(a)) (Eq. S27).
- For (β_a, δ) = (2.2, 0.39): 1.09, 1.54, 2.25 at a = 1, 2, 3.
- For (2.35, 0.74), the Nandan 2019 values: 1.21, 2.33, 4.82.
- I re-derived 1.54 from the formula.

**Cascade numbers (K = 0.3, β_a = 2.2, δ = 0.39).** GR branching ratio 0.50 (α = 0.87) and 0.94 (α = 1.5); two-branch first-generation ratio rises from 0.45 to 0.58 and from 0.71 to 1.75.

### H. Non-physical explanations the authors discuss

- **Short-term incompleteness.** A monotone detection function can only raise the observed-to-GR log-ratio with magnitude, so it cannot make the falling side of the tent; its roll-over sits at least 2.1 units below the mother after one minute (S3). They still concede the null-simulated δ is not zero.
- **Persistent reporting states, calibration changes, unresolved b heterogeneity.** Mixtures of exponentials are log-convex and smooth, so they cannot make a concave corner (S3). The authors state this argument does not cover arbitrary combinations of detection, state changes and magnitude errors.
- **Magnitude error.** Not modelled; named only in that caveat.
- **Rounding.** Handled by 0.01-bin probabilities; no test of coarser or uneven rounding.
- **b varying in space.** Local cell exponents, a 0.1° variant, the stepwise and adaptive competitors.
- **Location error.** A floor on d (twice the mean squared horizontal error; √d from 0.071 to 0.278 km).
- **Swarms and occurrence misspecification.** Cell-7 removal and swarm-specific productivity/background models.
- **Other admissions.** Sharp kink is not distinguished from a narrow crossover; the fitted occurrence model is not self-similar (α̂ = 0.87 against β̂₋ ≈ 1.70); isotropic kernels may bias α; standard errors ignore parameter uncertainty.
- **No data or code availability statement** anywhere in the text.

---

## Part 2. The talk abstract and the rivals

**Zhuang, Petrillo, Zhan & Wu (2025), Academia Sinica talk abstract [D].**
- Parents: ETAS stochastic declustering, events above completeness.
- Second test: history-dependent modulated neural network against a history-independent one, scored by per-event information gain.
- Result: no statistically significant dependence once incompleteness is controlled. No numbers, catalogues, thresholds or synthetic tests are given.

**Zhan et al. (2026), "Negligible magnitude dependence in real seismicity".** Paper not found.
- Review description [D, second-hand]: synthetic experiments verified the method; California catalogues show no significant dependence under conservative incompleteness treatment.
- ISM seminar abstract (23 Oct 2025) [F]: on synthetics the network detects real correlation, and also learns false dependence from short-term incompleteness and missing background events; real-catalogue gains are attributed to those; positive differences also show none. No sizes.

**Zhuang & Sornette (2026), review, arXiv:2607.26918 [D, magnitude section only].**
- Strong, useful dependence judged unlikely; subtle effects not excluded.
- The authors' stated disagreement concerns whether the incompleteness treatment in Nandan et al. (2019) is rigorous enough. The reading list attributes it to Taroni's treatment; the text does not say that.

**Lippiello, de Arcangelis & Godano (2024), arXiv:2404.15706v1 [D].**
- Pairs: successive events; positive differences q between events closer than d₀ = 20 km; then successive q's within 1 h.
- Statistic: conditional exceedance probability minus its mean over 1,000 reshuffles, error bars 2σ.
- Cut: threshold on q (0 to 1); completeness of differences about 0.4. Catalogues: Southern California 1981–Mar 2022, Northern California 1984–2021.
- Result: barely above 2σ at zero threshold, growing to threshold 0.75; values figure-only.
- Null: in v1 it is analytic (i.i.d. GR times an error-function detection curve) plus reshuffling. No ETAS or incompleteness simulation appears in v1. The review says incomplete ETAS simulations; that would be in the published version, which I did not read.

**Taroni (2024), GJI [F].**
- Pairs: consecutive events. Tests: runs test and Pearson correlation, Bonferroni threshold 0.00125.
- Cut: drop 24 h after each M ≥ 6; completeness 3.3 (1985–2001) and 3.5 (2002–2022).
- Result: nothing significant with the cut (p = 0.31, 0.15, 0.47, 0.01); three of four significant without it.
- No synthetic null. Code and catalogues on GitHub.

**Xiong et al. (2023), Nat. Commun. [F].**
- Pairs: successive events; difference-probability against shuffles, and ECDF-pair bins.
- Cut: completeness by maximum curvature and b-stability, exclusion after M ≥ 6, minimum inter-event time (2 min California).
- Result: up to +26% in the largest ECDF bin for Southern California.
- Synthetics: GR draws, ETAS, removed small events, magnitude smearing; none gave significant clustering, per the summary. No sizes given.

**Petrillo & Zhuang (2023), arXiv:2307.01432v1 [D].**
- Parents: stochastic declustering probabilities ρ_ij; background removed; 706,266 weighted pairs at m ≥ 3 (Amatrice–Norcia 2016 machine-learning catalogue).
- Statistic: ρ-weighted distribution of the difference of magnitude ECDF ranks against the triangular law of independence.
- Cut: threshold at 3, chosen from a curve-collapse diagnostic.
- Result: independence not rejected at m ≥ 3; concentration below 3, attributed to missing events. No effect size, no p-value in the text.
- Synthetic: a two-layer OFC physical model (complete by construction); no incompleteness simulation.

**Petrillo & Zhuang (2022), meta-analysis [D, through the incompleteness section].**
- 29 papers, 49% find correlation, 51% reject.
- No association between the verdict and whether incompleteness was considered (χ² = 0.363). No effect sizes could be pooled.

**Nandan, Ouillon & Sornette (2019), arXiv:1901.03901 [D, selected passages].**
- Parents: EM-estimated triggering probabilities in a generalised ETAS; California ANSS, about 25,000 events, 0.1 bins, through May 2017.
- Statistic: in-sample likelihood ratio (Wilks) between five nested models; δ = 0.74.
- Synthetic null, independent magnitudes: 10,000 ETAS catalogues; the simple model was wrongly rejected in 7.9% (at 0.05) and 2.6% (at 0.01) of cases; spurious δ between 0 and 0.16.
- Incompleteness nulls: 1,000 catalogues each for short-term incompleteness alone (median 73% of events removed), plus finite faults, plus spatially variable parameters; none reproduced the dependence of b on mainshock magnitude.
- Incompleteness was simulated as a null but not removed from the real-data fit.

**Nandan, Ouillon & Sornette (2022), arXiv:2104.04592v2 [D, selected passages].**
- 368 pseudo-prospective 30-day tests from 1990, ANSS California, Mc = 3, four models, 25 settings.
- The best model has both a magnitude-dependent Omori kernel and the kinked law; the kink alone (Model 3) underperforms ETAS at low thresholds.
- Fitted values a = 1.1, β₁ = 1.6, β₂ = 3.1, β_bkg = 2.4; crossover near M 6.3. No incompleteness null seen in the passages read.

**Mikami & Hatano (2026), arXiv:2612.16266v1 [D].**
- Pairs: consecutive events; preceding magnitude in five quantile groups.
- Statistics: conditional b, conditional CDF difference, KL divergence relative to GR, against 1,000 shuffles.
- Cut (Southern California 1981–2018, threshold 2.0): exclude intervals where m − 4.5 − 0.75·log10 t ≥ threshold after m ≥ 6; inter-event time > 120 s; stricter variant with m ≥ 5, slope 0.7, minimum 24 h.
- Result: relative gain 10⁻³–10⁻²; Hakone up to about 0.1 bit per event; Wakayama within 2σ. Authors admit residual incompleteness cannot be ruled out.
- Nulls: shuffles and an OFC model. No independent-magnitude incompleteness simulation.

**Berman et al. (2026), arXiv:2408.02129v2 [D, selected passages].**
- No parents; LSTM on history gives a magnitude density, compared with GR variants.
- About 0.07 bit per event averaged over Southern California, Japan, New Zealand; about 0.15 in a Japan sub-region.
- Cut: score conditioned on a time-varying completeness (b-stability in 300-event windows; also the Helmstetter formula) or a 0.1° spatial completeness map.
- Southern California split: train to Feb 2009, validate to May 2016, test to end 2019.
- No synthetic null seen.

**Stallone & Marzocchi (2019), GJI [F, first 100k characters].**
- Parents: nearest-neighbour declustering with a Gaussian-mixture threshold.
- Tests: KS, b-value bootstrap, Kendall τ.
- Differences vanish for Southern California after incompleteness controls; Japan partly persists.
- One ETAS synthetic (7,955 events) showed no spurious dependence (KS p = 0.33; τ = −0.19, p = 0.19). No incompleteness imposed on it.

**Lippiello et al. (2008), arXiv:0709.1792 [D, first half].**
- Successive pairs, m ≥ 3, NCEDC 1974–2002; reshuffle null with 10⁴ realisations.
- Difference about 0.07, roughly 8σ, at 10 km; next event similar but smaller. No incompleteness simulation in the part read.

**Abstract-only or summary-only items.**
- Davidsen & Green (2011) [A]: correlations attributed largely or wholly to incompleteness combined with Omori decay. No numbers.
- Spassiani & Sebastiani (2016, two papers) [A]: mean triggered magnitude rises linearly with mother magnitude.
- Gossett et al. (2024) [A, via fetch]: clustering decays with distance and log time, absent in ETAS synthetics.
- Sornette (2026), arXiv:2610.35159 [A]: source of the four-model swarm comparison.

**Third-party pilot** (GitHub issue 861 [F]; repository README [D]). One author, not a replication of the paper's design.
- Sharp break gains 71.18 nats over one slope, 35.38 over a slope linear in trigger magnitude, and 0.28 over a 0.20-wide transition, on 8,727 targets in 2019–2022.
- It documents choices the paper leaves open: blank magnitude-type fields for non-GrowClust rows, network M_L linkage, a count-based cell background, explicit kernel normalisation.

---

## List 1. Open choices a re-implementation must make

1. Treatment of events without an M_L type; the undefined magnitude harmonisation.
2. Depth filter; exact catalogue file and revision date.
3. Whether the 300 history days precede each replication period or are its first 300 days.
4. Exact start of training targets; exact training count.
5. Background: kernel, bandwidth, estimator, whether declustered, cell numbering.
6. Occurrence fit: objective, algorithm, starting values, whether background and triggering are joint.
7. Kernel normalisations on the truncated time and space supports.
8. Local exponent estimator and the strength of the regional regularisation; which cell (target's or mother's) supplies the exponent.
9. Form of f_b; fitted values of every competitor (smooth η's, separate-GR multipliers, fixed κ and its δ).
10. Optimiser and bounds for the magnitude fit; whether the objective is exactly Eq. 6.
11. Definitions of the elliptical and doubled-scale weights.
12. Rate caps: rate formula, spatial scope, drop-or-raise rule.
13. Dynamic threshold: which earlier events count (magnitude floor, look-back).
14. Components: epicentral or 3-D distance; built on targets only or all events.
15. Null generators: underlying process and parameters, detection curves, what "nearby" means, simulated magnitude floor, state-switching law.
16. The five shift values; the quantile level of the quarter-resampling ranges.
17. Adaptive competitor: neighbour rule, prior, weight scaling.
18. Any upper magnitude bound (the paper uses none).

## List 2. Reserved earthquakes seen (values withheld here)

**California, 1998 onward.**
- Sornette & Petrillo: aggregate results for Southern California 2008–2015, 2019–2022 and 2023–2025, with fits on 2016–2018. Named: the Westmorland and Calipatria swarms (called the 2020 and 2021 Brawley swarms), the Brawley spatial cell (the seventh), and that cell in calendar 2012. First-hour and first-day windows after M_L ≥ 4 events were also seen in aggregate.
- Third-party pilot: aggregate results for Southern California 2019–2022, including windows near M ≥ 4 events.
- Berman et al.: Ridgecrest 2019 foreshock and mainshock results, and the post-mainshock period; aggregate Southern California test results 2016–2019. Hector Mine 1999 and Baja California 2010 are named in a table without individual results.
- Lippiello et al. 2024: aggregate Southern California to March 2022 and Northern California to 2021.
- Taroni 2024: aggregate Southern California 2002–2022, and 1985–2001 which overlaps 1998–2001.
- Mikami & Hatano: aggregate Southern California to 2018.
- Nandan 2019: aggregate California to May 2017.
- Nandan 2022: aggregate California tests to 2020; parameter jumps named at Hector Mine and El Mayor.
- Stallone & Marzocchi: aggregate Southern California to 2014.
- Xiong et al.: Southern California 1985–2001 per the summary.
- Lippiello 2008: 1974–2002.
- Zhan et al. and Gossett et al.: California catalogues, years not seen, verdict only.

**Nepal and Türkiye, 2022 onward.** None in any source read.

## List 3. Could not open, or read only partly

- **Could not open:** Corrado, Herrmann & Marzocchi 2025 (publisher 403; EGU24 abstract page down, Copernicus site outage); Lippiello et al. 2012 (repository 403); Hainzl 2016 SRL (GFZ repository timed out), so the rate-cut recipe could not be checked against its source; Davidsen & Green 2011 full text (paywalled); Zhan et al. 2026 paper (not found); Sornette & Zhuang 2026 Comment (not found; the preprint does cite it as reference 22, a preprint).
- **Not attempted:** Davidsen, Kwiatek & Dresen 2012; van der Elst 2021; Helmstetter et al. 2006; Hainzl 2016 JGR and 2022; Lippiello & Petrillo 2024; Prabowo & Petrillo 2026; Herrmann & Marzocchi 2021; Lennartz et al. 2008; the ETH repository; the pith.science machine review; the published PRL versions of Lippiello 2024 and Petrillo & Zhuang 2023; pilot code files other than one README.
- **Abstract only:** Davidsen & Green 2011; Spassiani & Sebastiani (both); Gossett et al. 2024; Sornette arXiv:2610.35159; Zhan et al. via a seminar listing (first 100k characters of that page, through a summariser).
- **Through a summarising tool, numbers unverified:** Taroni 2024; Xiong et al. 2023; Stallone & Marzocchi 2019 (first 100k of 166k characters; supporting information unseen); GitHub issue 861.
- **Read directly but only in part:** Nandan 2019 and 2022 (keyword-selected passages; tables and figures unseen); Berman et al. (selected passages; supplementary result tables unseen); Lippiello 2008 (first half); the meta-analysis (to the incompleteness section); the review (magnitude section only).
- **Figures of the 2026 preprint** (Figs 1–4, S1–S3) were not viewed; only captions and text.