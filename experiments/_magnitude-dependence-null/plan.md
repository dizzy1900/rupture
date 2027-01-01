# Plan: how much "dependence on the parent" do independent magnitudes show?

Written 2027-01-01, before any code of this experiment, and rewritten the same day after two agents that had not written it attacked the first draft: one on the statistics, one as a defender of the claim ([plan-review.md](plan-review.md) lists every finding and what was done). **SYNTHETIC throughout.** Inputs: the values printed in one preprint, as [reading/comparison.md](reading/comparison.md) records them, and the completeness curves of [COMPLETENESS_CURVE](../../docs/COMPLETENESS_CURVE.md). No earthquake row is read, fitted or scored, no dataset is downloaded, nothing is registered. Names and conventions that two programs must share are in [formats.md](formats.md).

## 1. The question

Sornette & Petrillo (2026) [`preprint`, `single-study`, `contested`] report that the magnitude of a triggered earthquake depends on the magnitude of the earthquake that triggered it: its distribution is steeper above the mother's magnitude than below it, a "two-branch" law with a corner at the mother's magnitude. In Southern California that law scored 24.84 nats above a smooth mother-dependent law over 9,568 events, 0.0026 nats an event. A talk abstract by Zhuang and others [`unverified`] reports no dependence once gaps in the catalogue are controlled, and gives no size.

**In catalogues whose magnitudes are drawn independently of everything before them, how large a gain does the published procedure report, when early aftershocks are missing, magnitudes carry error and rounding, or the b-value differs from place to place? Is the published gain larger than that? How many events would separate the two?**

The published claim is more than one gain. It is a corner *at the mother's magnitude*, with a fitted contrast near 0.38 that hardly moves under the authors' cuts, found again in two frozen periods. This plan therefore compares at two levels (§ 5): "a gain of that size", and "the published result", which also asks for the contrast and for the loss when the corner is moved.

## 2. What is known before any run

**The published numbers** (gain of the two-branch law in nats, ± the authors' standard error; per event is our division).

| Analysis | Events scored | Over the smooth law | Per event | Fitted contrast | Over separate plain laws |
|---|---|---|---|---|---|
| Primary, 2019 to 2022 | 9,568 | 24.84 ± 10.46 | 0.00260 | 0.389 | 84.73 ± 27.38 |
| Dynamic threshold, refitted | 9,421 | 16.00 ± 5.77 | 0.00170 | 0.374 | 44.70 ± 11.89 |
| First hour after magnitude 4 and more left out | 9,020 | 14.87 | 0.00165 | as primary | not printed |
| Rate cap, 100 a day | not printed | 7.55 ± 4.48 | at least 0.00079 | 0.380 | 29.55 ± 7.59 |
| Rate cap, 200 a day | not printed | 8.25 ± 4.82 | at least 0.00086 | 0.384 | 29.90 ± 8.18 |
| Without the cell of two swarms, refitted | 6,310 | 8.68 ± 2.88 | 0.00138 | | 17.18 ± 4.36 |
| Forward, 2023 to 2025, nothing refitted | 5,986 | 8.82 ± 4.56 | 0.00147 | frozen | not printed |
| Backcast, 2008 to 2015, nothing refitted | 15,841 | 22.75 ± 7.70 | 0.00144 | frozen | not printed |

Which contrast goes with which cap is read from an extract's "respectively" and was not seen on the page.

**What speaks for the claim, as printed.**

- **The corner's place.** With every other parameter held, moving each corner by 0.25 down or up costs 14.5 or 15.8 nats in 2019 to 2022, and 5.14 or 8.89 in the forward period.
- **The contrast does not fall under the cuts**, though the gain does (table).
- **Outside the swarms, in the frozen periods.** In the primary period two swarms hold 17.4 % of the targets and 59.8 % of the gain, and the first hour after events of 4 and more holds 5.7 % of the targets and 40 % of the gain. In the frozen periods it is the other way: 17.76 of the backcast's 22.75 nats and 8.03 of the forward period's 8.82 come from outside the swarm cell; the two together give 31.57 ± 8.94. (Part of the backcast years was used to screen the data, so it is not a clean replication.)
- **The authors ran nulls of their own**: 128 synthetic catalogues with short-term detection loss and 128 with a reporting state that stretches magnitudes, each through their whole procedure. The 99th percentiles of the gain over the smooth law are 8.12 and 6.89 nats, and the median fitted contrasts 0.046 and 0.045. Of 64 catalogues with a contrast of 0.37 planted under detection loss, all exceeded the larger percentile. Those percentiles are for the uncut procedure; no null is printed after a cut, with magnitude error, or with a b-value that differs below the size of a cell. The generators' constants are not printed.
- **An argument from shape.** A detection probability that rises with magnitude cannot make the falling side above the mother's magnitude, and a mixture of exponentials bends one way only and makes no corner. The authors say the argument does not cover combinations of detection, state changes and magnitude error. World R5 (§ 3) is such a combination.
- **The earlier study** (Nandan, Ouillon & Sornette 2019 [`single-study`], in-sample, contrast 0.74) reports three sets of 1,000 catalogues with short-term incompleteness that did not reproduce the dependence. The same study's independent-magnitude null gave fitted contrasts of 0 to 0.16 and a nominal 5 % test that rejected in 7.9 %.

**Two cautions, as printed.** The fitted law itself expects 15.84 nats over those targets; 24.84 were realised. The excess is 9.0 nats, 0.86 of the printed error, so it is not in itself a discrepancy; but a test planned on the realised size would be planned on a lucky draw. And no test is printed for the primary total: it is calibrated against the authors' nulls and a sign count over quarters (p = 0.038); the one-sided normal test is theirs for the forward period and the combined replications only.

**Arithmetic on the printed errors**, assuming that nothing but chance stands behind a null and that the error grows as the square root of the events (§ 6 measures both). A test of size 5 % with power 80 % against zero needs (2.487 × error per root event / gain per event)² scored events:

| Gain per event from | Error per root event from | Events |
|---|---|---|
| the fitted law's own expectation, 0.00166 | primary, 0.107 | about 25,800 |
| primary as realised, 0.00260 | primary, 0.107 | about 10,500 |
| forward, 0.00147 | forward, 0.059 | about 9,900 |
| dynamic threshold, 0.00170 | dynamic threshold, 0.059 | about 7,600 |
| without the swarm cell, 0.00138 | without the swarm cell, 0.036 | about 4,300 |
| rate cap 100 a day | its own | 2.18 times the events the cap leaves: at most 21,000 |

Over nine tenths of the primary variance goes with the swarm cell (10.46² against 2.88²), so the first two rows are set by two swarms. The programme review's "1,500 to about 5,000" used a rule of 4 nats and no scatter.

**What we expect, written before any run.**

- Worlds A1, A3, R1 are exact nulls in every parent arm, by symmetry: the reported magnitude of an event is one draw from one law whatever its parent, and no weight uses the target's magnitude. Expected: the two-branch law over the smooth law near 0, each of them over separate plain laws near −1 nat (an extra parameter fitted on 4,000 targets and scored on 9,600 costs about N_test / 2 N_train), spreads of a few nats. This is a check of the program (mark K3), not a finding about error.
- With missing events or a b-value in patches: a gain of the *smooth* law over separate plain laws, since both tie the sizes of neighbours together; for the two-branch law over the smooth one we do not know.
- We expect the primary 24.84 not to be reached in any null world. We make no prediction for the figures after the cuts.

None of this is evidence; it is here so that a surprise can be told from a result.

## 3. The worlds

A catalogue is 2,369 days of events in a box the size of the authors' rectangle, with their forty cells: 300 days of history, 608 days of training targets, 1,461 scored days. The training span is shortened from the authors' two years so that the **training targets number about 4,050 and the scored ones about 9,570, as published**; the noise of a refitted null depends on that ratio. Every event keeps the index of its true parent. All of it is exact in [formats.md](formats.md) § 2 and § 3.

**Two families of occurrence constants.**

- **Family A, as printed.** The authors' fitted values used as the truth: on average `0.297 exp(0.871 (M − 1.5))` direct aftershocks, delays `(τ + c)^(−p)` with `c` = 25 seconds and `p` = 0.936 up to 300 days, distances their kernel with `d` = 0.005 km² up to 50 km. With these a magnitude 6.5 has 23 direct aftershocks. Such a world has almost no aftershock sequences: about 0.7 % of its targets fall in the first hour after an event of 4 or more, against **5.7 %** in the published catalogue (548 of 9,568, holding 40 % of the gain). Missing early aftershocks cannot be tested where there are hardly any.
- **Family R, "rich", ours.** The same delays and distances, productivity `K_R exp(α_R (M − 1.5))` with a larger `α_R` and `K_R` lowered to keep the same branching ratio (0.49). `α_R` is the one of 1.5, 1.6, 1.7, 1.8 whose share of targets in the first hour after a 4 or more is nearest 5.7 % (§ 7). Nothing else is tuned to the published catalogue.

The background rate is **ours** in both, set so that the scored events number about 9,570 (§ 7); the preprint prints no total.

| World | Family | Magnitudes | What the catalogue shows | Source of the numbers |
|---|---|---|---|---|
| **A1** complete | A | independent, one exponent 2.2 (b = 0.96) | everything, to 0.01 | the plain null |
| **A2** early aftershocks missing, declared curve | A | as A1 | an event is detected with probability `Φ((m − c + 2σ)/σ)`, `c` the highest of `M_i − 4.5 − 0.75 log10(days)` over earlier detected events within 50 km, never above `M_i`; `σ` = 0.2 | the curve the authors' own dynamic threshold assumes; width, reach and the limit at `M_i` are ours. The nearest we have to the authors' first null |
| **A3** error and rounding | A | as A1 | reported = true + 0.1 Z, rounded to 0.1 and scored in bins of 0.1; events of true magnitude 1.0 to 1.5 exist, trigger nothing, and can be lifted over the threshold | sizes ours |
| **A4** b in patches | A | independent given the place: the exponent of a patch of about 10 km is `2.2 exp(0.1 Z)` | everything | **our construction, no published value.** The method fits one exponent for each cell of about 50 km. The authors report 25.45 nats with cells of 0.1°; variant `fine` (§ 4) is our version of that |
| **A6** reporting state | A | as A1 | each cell switches between two states, mean stay 7 days; the excess over 1.495 is reported times 0.8 or 1.2 | the authors' second null as we read it; its other constants are not printed |
| **A7** swarms | A | independent; swarm events with exponent `2.2 exp(−0.2)` | everything | **our construction.** Three bursts in one cell, one in the training days and two in the scored ones, each about 830 events with its descendants: the size of the two swarms that hold 60 % of the published primary gain |
| **R1** complete, with sequences | R | as A1 | everything | |
| **R2a** early aftershocks missing, declared curve | R | as A1 | as A2 | as A2 |
| **R2b** early aftershocks missing, fitted curve | R | as A1 | the same with `M_i − 3.6 − 1.25 log10(days)`, `σ` = 0.65 | fitted in COMPLETENESS_CURVE to a Californian list of 1981 to 1990 from magnitude 2.5, **used here a unit lower**. Higher than the declared curve for about two months after an event, and far more gradual: an hour after a magnitude 5, a 1.5 is detected with probability 0.31 against 0.97 |
| **R5** together | R | patches as A4 | R2b's detection, then error 0.1, to 0.01; fillers as A3 | the combination the authors' shape argument leaves open |
| **PA39**, **PA74** planted, complete | A | background exponent 2.25; an offspring's magnitude from the two-branch law around its true mother, centre 2.09, contrast 0.39 (published) and 0.74 (the authors' larger one) | everything | the published fitted centre and background |
| **PR39** planted, complete, with sequences | R | as PA39 | everything | |
| **PR39a** planted, declared curve | R | as PA39 | as R2a | |
| **PR39b**, **PR74b** planted, fitted curve | R | as PA39, PA74 | as R2b | |

Worlds of one process are the **same** drawn events seen differently and are compared catalogue by catalogue: A1, A2, A3, A6; R1, R2a, R2b; PR39, PR39a, PR39b. "Independent" means: a magnitude is drawn from the law of its place, and nothing about any other event enters.

**The limit at the mother's magnitude is named here because it matters.** Both detection curves are capped at the trigger's own magnitude, as the repository's curve was fitted (`StaiCoefficients.mc_after`). For the fitted curve the cap holds for the first 114 seconds after an event, in which 8 % of direct aftershocks fall; there, aftershocks smaller than the mother are thinned and larger ones are not. That is a corner at the mother's magnitude put in by a detector. The authors' own null has a blind time of 10 seconds. So the gain of each world is also reported split by where the target sits (§ 5), and no sentence about missing aftershocks rests on the fitted curve alone (§ 9).

**Which way the simplifications push.**

| Likely to add gain a real catalogue would not show | Likely to hide gain a real one would show | Unknown |
|---|---|---|
| the fitted curve used a unit below its range, and its cap at the mother's magnitude; the sizes in A4 and A7; family R's productivity, tuned to one number | family A's lack of sequences, for every fault that acts after large events; no location error; a background that is uniform inside a cell and matches the fitted model's form, so parents are easier to tell than in a real catalogue; detection that depends on time and distance only | the occurrence constants are fitted values of a catalogue that itself has missing events; one error size; one geography (the forty cell shares are drawn once) |

Not run: a b-value that changes in time within a sequence (the published traffic-light claim under another name); a magnitude scale that bends; network changes over years; location error.

## 4. The procedure, and the choices the source leaves open

As printed, with every open choice named ([reading/comparison.md](reading/comparison.md)):

1. **Weights.** Every earlier event within 300 days and 50 km is a candidate mother, weighted by the triggering rate it gives at the target, against the background rate of the target's cell. The weights do not use the target's magnitude.
2. **Occurrence fit**, on the training targets, by maximum likelihood, then frozen. *Open in the source:* the objective and the smoothing of the background. Ours: formats.md § 4, one rate for each cell, which is the generator's own form.
3. **Three magnitude laws**, each a mixture over the candidate mothers with those weights: the two-branch law (`η_a`, `η_b`, `δ`), the smooth law (`η_a`, `η_b`, `g`) and separate plain laws (`η_a`, `η_b`). Each is fitted on the training targets by maximum likelihood and frozen. *Open:* whether `η` is refitted for each law (ours: yes); the regularised local exponent (ours: formats.md § 5); whether `δ` may be negative (ours: yes).
4. **Score.** The sum over the scored days of the log of the two-branch probability of each target's magnitude bin, less the smooth law's. Per event is that sum over the number of targets.
5. **The printed standard error**, from components of targets within 1 km and 1 day. **The normal test** is *our* use of it for the primary period: the gain is more than 1.645 of those errors above zero. The authors apply that test to the forward period; for a window of that length (the first ten quarters, about 6,000 targets) it is theirs. Also their sign count over 16 quarters (12 or more positive), and their own yardstick for the primary total: above 8.12 nats, the 99th percentile of their first null.
6. **The corner moved**: the fitted two-branch law scored with every corner 0.25 lower and 0.25 higher, parameters held, as printed.
7. **Cuts against missing events.**
   - **C1**, the dynamic threshold, printed in full and **refitted as printed**.
   - **C2**, the first hour after an event of 4 or more within 20 km left out: **a subset of the primary scores, not refitted**; the source describes it so and states no refit.
   - **C3a**, **C3b**, the rate cap at 100 and at 200 a day. *Open:* the rule. The source says only that it is adapted from a published method and uses the ten preceding earthquakes; two extracts of the page call the rates local, which we could not see verbatim. Ours: a target is left out if the ten preceding events **within 20 km** came at more than the limit; refitted, inferred from the printed contrasts. 7.55 is compared with C3a only and 8.25 with C3b only.

**Variants**, never a headline alone: `pos` (the contrast may not be negative; under a perfect null it is biased upward by about half a nat, since the two-branch law then pays half the price of its extra parameter and the smooth law all of its own); `fine` (local exponents by patch of about 10 km, in A4 and R5).

**Parents are never observed.** Three arms, on the same catalogues:

- **T**, the true tree: each target's true mother with her true magnitude, or "background". Impossible on real data. Every world.
- **O**, weights from the true occurrence constants: A1, R1 and the complete planted worlds only, where "true" means something.
- **F**, weights from fitted constants: the published procedure, and the arm every headline uses.

In the complete planted worlds, T against O shows what not knowing the parents costs a real gain, and O against F what fitting the triggering model adds to that. In A1 and R1 all three arms are exact nulls (§ 2), so "does soft parentage create a gain where there is none" is answered by symmetry and only checked here. Where events are missing, arm T uses mothers the catalogue never showed, so T against F there mixes unknown parents with lost ones and is reported as that mixture.

## 5. What is reported

For each world and cut, arm F, variant `free`, over whole catalogues:

- **Gain in total and per event**, for the two-branch law over the smooth law (the claim), over separate plain laws, and the smooth law over separate plain laws: mean with its standard error, standard deviation, the 5th, 50th, 95th and largest values **over catalogues**, and the mean number of targets. Never a spread over events.
- **The published figure against it, like with like.** The share of catalogues at or above the published total under the same cut (primary against C0, 16.00 against C1, 14.87 against C2, 7.55 against C3a, 8.25 against C3b), with exact 90 % limits; the same for the published per-event figure where the number of targets is printed (C0, C1, C2); and how many standard deviations the published figure lies above the world's mean. Two levels:
  - **a gain of that size**: the total alone;
  - **the published result**: the total, *and* a fitted contrast at least the published one under that cut, *and*, for the primary, a loss of at least 14.5 and 15.8 nats when the corner is moved down and up.
- **The same shares in the planted worlds**, beside every null share: how often a world in which the law holds at its published size gives at least the published figure, and how often at most. A figure that nulls reach seldom and the planted world often speaks for the claim; one that both reach equally says nothing.
- **The forward figure** (8.82 over 5,986) against the first ten quarters of each catalogue. This is the chance of such a gain in a window of that length with its own refit. It is not the chance of a frozen replication *after* a positive primary result: the joint event is not simulated.
- **Against the authors' own nulls**, as a check of our reading and not a test of theirs: the share of A2 above 8.12 nats and of A6 above 6.89, their median fitted contrasts beside 0.046 and 0.045, the largest gain of each, and the share of PA39 above 8.12 beside the authors' 64 of 64.
- **How realistic each world is on the one count we can check**: the share of targets C1 and C2 remove, beside the published 1.5 % (147 of 9,568) and 5.7 %.
- **Where the gain sits**: the gain and the number of targets within two minutes of an event of 3 or more within 20 km, from there to one hour, and later.
- **How often a dependence is claimed where there is none**: in each null world the share above 8.12 nats (the authors' yardstick), the share in which the normal test fires, over the whole scored span (ours) and over the forward window (theirs), and the sign count. The normal test's error is conditional on the fit, so under a refit its size is not expected to be 5 % even in a perfect world: each world's rate is compared with the complete world of its family, not with 0.05.
- **The printed error against the truth**: the mean of the printed standard error beside the standard deviation of the gain over catalogues.
- **What each fault adds**: the difference in gain between a world and the complete world of its process, catalogue by catalogue (A2, A3, A6 less A1; R2a, R2b less R1), or between the two sets of catalogues where the events differ (A4, A7 against A1; R5 against R1).
- **How often a real one is found, and how often the cuts lose it**: in each planted world, the share of catalogues above the 95th percentile of its matched null (A1 for PA39 and PA74; R1 for PR39; R2a for PR39a; R2b for PR39b and PR74b) under C0 and under each cut; the share above 8.12; the share in which the normal test fires; the share found under C0 and lost under each cut; the targets each cut leaves; the recovered contrast.
- **The fitted contrast** `δ` and slope `g`, by world and cut.
- **What parent assignment does**: the gains of arms T and O beside F, and the differences catalogue by catalogue, as § 4 limits them.

## 6. Events for 80 % power

**First, what was simulated, with no assumption**: at the published size of study (about 9,570 scored and 4,050 training events), the share of catalogues of a planted world that exceed the 95th percentile of its matched null, with exact limits. That is the power of a fair test of this size, in worlds like ours.

**Then an extrapolation, labelled as one.** The whole design is scaled, training and scored events in the same ratio. Under a refit the spread of a null gain is not a square-root law: part of it is the noise of the fitted parameters, which does not grow when the whole design does, and part is per-event noise, which grows as the square root. From the sixteen quarter sums of each catalogue, the variance over catalogues of the gain summed over the first `k` quarters is fitted as `a N_k + b N_k²` (`a`, `b` not negative); at a design `f` times larger the variance is taken as `a N + b N_sim²`. The mean of a planted world is taken to grow in proportion to `N`. The mean of a null world is taken both ways: staying at its simulated total (right for an exact null), and growing in proportion (right for a fault with a real per-event gain); the second is given only where the null's mean is above zero by three standard errors. `N` is the smallest number of scored events at which the planted mean less the null mean is at least 1.645 null standard deviations plus 0.842 planted ones. Where the planted mean is not above the null's by three standard errors of this simulation, the answer is "**not resolved here**"; "no number" is said only if the null's mean per event is at or above the planted one.

**Then the printed scatter**, arithmetic only, as the table of § 2, with the null's mean per event from the worlds subtracted from the gain where it is above zero by three standard errors. The row from the fitted law's own expectation is given first, and the rows set by the swarms are named.

The number of the authors' components for each scored event is given, ours and as published (5,309 for 9,568), with the ratio of the spread over catalogues to the mean printed error. Components are not independent units: dependence through parents reaches 50 km and 300 days.

## 7. Sizes, seeds, cost

- **96 catalogues** for each world. Seeds: formats.md § 6. **Indices 0 to 899 are judged; indices from 900 on are for tuning, timing, tests and development and are never judged.** No judged catalogue is drawn before the program, its tests, the judge and amendment 1 are committed.
- One process, `nice -n 19`, one thread, one result file for each catalogue and world, resumable, each naming its code and this plan with its amendments. Catalogues run in order of index, all worlds for one index before the next, so a stop leaves every world with the same catalogues.
- **Ceiling: 4 processor hours, as CPU time, for tuning, timing, the judged run, its judging and the recount together.**
- **Amendment 1**, committed before any judged catalogue, fixes three things from indices 900 on and nothing else:
  1. `α_R`: for each of 1.5, 1.6, 1.7, 1.8, world R2a is drawn at indices 900 to 923 with a background of 3.40 a day; the value whose median share of scored targets removed by C2 is nearest 5.7 % in ratio is taken.
  2. The background rate of each process: 3.40 × 9,568 over the median number of scored targets at 3.40 a day, indices 900 to 923, in A1, A4, A7, R2a, R5, PA39, PA74, PR39a, PR74b for their processes; two decimals.
  3. The list that fits. Indices 900 and 901 of every world are timed through the whole program. If 96 catalogues of everything do not fit in 3.3 hours, the list is cut in this order until it does: variant `fine` and arm O outside A1 and PA39; PR39a; R2a; A7; 80 catalogues; A6; 64 catalogues; A2; 60 catalogues. If that still does not fit, 60 catalogues of as many of these as fit, in this order: A1, PA39, R2b, PR39b, R5, A3, A4, R1, PA74, PR74b, PR39; the amendment names what was left out, and § 9 says what a missing world takes with it.
- **Stopping rule.** The list is fixed by amendment 1 and runs once. Nothing is extended because of what it shows. If the ceiling stops it early, the complete indices are judged and the number is said.

## 8. Marks, fixed now

| Mark | Passes if |
|---|---|
| K1 slow reference | a second program, written by another agent from this file and formats.md alone, agrees with the study's program on the stored check cases as formats.md § 7 asks, the full-clock case included |
| K2 generator | on indices 900 to 911, each test with p at least 10⁻⁴ or absolute z below 4: direct offspring counted against `K exp(α (M − 1.5))` in four classes of mother magnitude (A0, R0); delays and distances against their laws; magnitudes of background events against theirs, and of offspring by their probability transform under the planted law (A39, A74); events a day in A0 against background over one less the branching ratio; the share not detected against the mean detection probability of the drawn events (A2, R2b); kept events in A3 over A1 against 1.0245 and their mean excess against exponent 2.2; fillers for each event against `exp(0.495 × 2.2) − 1`; stays in A6 against an exponential of mean 7 days; events in a burst against 425 |
| K3 nothing where nothing can be | in A1 with arms T, O and F, and in A3 and R1 with arm F, over the judged catalogues: the mean fitted `δ` and `g` are each within 3 standard errors of 0, and the mean gain of the two-branch law and of the smooth law over separate plain laws is not above 0 by more than 3 standard errors |
| K4 positive controls | with the true tree, the median fitted `δ` is within the larger of 0.08 and three standard errors of the median from 0.39 in PA39, and within the larger of 0.10 and three from 0.74 in PA74; the mean gain over the smooth law in PA39 with the true tree is above 0 by more than 3 standard errors; and with fitted weights in PA74 the normal test fires in at least 80 % of catalogues. **If it fails, the code or the procedure as we read it does not find a planted dependence where it should, and there is no verdict** |
| K5 recount | a program written by an agent that wrote neither the study's program nor the judge recomputes every figure of the result tables from the stored result files: shares and counts exactly, means and spreads within 10⁻⁹ |
| K6 fit | on indices 900 to 905 of A1, R2b and PR39b, a search started far from the truth (`K` 0.1, `α` 1.5, `c` 0.01, `p` 1.2, `d` 0.05, equal cells) ends within 0.1 nats of the same gain over the smooth law in at least 16 of the 18. In the judged run, a world in which more than one fit in ten ends on an edge of the box of its five constants has no words for arm F |
| K7 pruning | on the check cases, dropping candidate mothers of weight under 10⁻⁶ moves no gain by more than 0.01 nats; and in the judged run the log-likelihood on the reduced pairs differs from that on all pairs by less than 1 nat in nine fits of ten |
| K8 enough catalogues | a share enters a word only with at least 60 catalogues behind it |
| K9 recovery | in A1, where the fitted model is the generator, the medians over the judged catalogues of fitted `K`, `α`, `p` and the sum of cell rates are within 20 %, 0.1, 0.05 and 10 % of the truth, and those of `c` and `d` within a factor 2 |

If K1 to K7 or K9 fail there is **no verdict**, only description. A failed mark is not repaired in this plan.

## 9. What will be said, written now

**Words** for `k` of `n` catalogues of a world at or above a published figure, with exact 90 % limits: **"reached"** if the lower limit is at least 0.05 (10 or more of 96); **"not found in n tried"** if `k` is 0, with the upper limit; **"rare"** if `k` is at least 1 and the upper limit is below 0.05 (1 of 96; impossible under 96); **"in between"** otherwise. The number stands beside every word. **Ninety-six catalogues cannot tell a share of 1 % from one of 4 %**, and the authors' own nulls put figures near 8 nats at about 1 %; that is said wherever a figure after a cut is discussed.

**Which worlds carry a headline.** Every headline uses arm F, variant `free`. A word found only in R2b, R5, A4 or A7 is said with "in a world of our own making, or with a curve used outside the range it was fitted on", and does not carry a headline alone. A sentence about missing aftershocks needs R2a and R2b to agree in the word and in the sign of what the fault adds, and is allowed only for worlds whose share of targets removed by C2 is within a factor 2 of 5.7 %; otherwise the worlds are described and the sentence is "not tested at a realistic exposure". If a world was cut from the list, what rested on it is "not run".

**If the check against the authors' nulls fails** (the lower limit of the share of A2 above 8.12, or of A6 above 6.89, is over 3 %; or the upper limit of the share of PA39 above 8.12 is under 95 %), every headline opens: "Our version of the procedure or of the worlds is not the authors': (what differed)."

What each outcome lets us say, each as plainly as the others:

- *No null world has the word "reached" for any published figure*: "Independent magnitudes did not give a gain of the published size more than rarely in any world tried, before or after the authors' cuts. The most was (k of n) in (world) for (figure), upper limit (u)." With the faults named, and "as we built them". This is a point in the claim's favour and takes the same place in the headline as any other outcome would. A "rare" is said within it: "(fault) gave the figure in (k) of 96, no more often than the authors' own nulls suggest".
- *The primary figure is not reached, a figure after a cut is*: "The primary gain is larger than what independent magnitudes gave. The (figure) left after (cut) is not clearly so: (world) gave a gain of that size in (share), and the published result, contrast included, in (share); a world with the law planted at its published size gave at least that figure in (share) and at most in (share)." For the caps: "a local rate cap as we had to guess it; the paper prints neither the rule nor the number of targets left", and the word is used only if C3a and C3b agree. The figure after the dynamic threshold, whose rule is printed in full, comes first. The number of world-and-figure pairs looked at is said.
- *A null world reaches the primary figure*: "A catalogue with independent magnitudes and (fault) gives a gain of the published size this often, and the published result, with its contrast and its losses when the corner is moved, this often." Not: that the published result is that artefact.
- *With every "reached"*: "The joint result, the primary period together with the frozen forward and backcast periods, was not tested here; a world that reaches one figure has not been shown to reach them together."
- *In between*: the numbers, and no word beyond them.
- *What a fault adds is above zero by three standard errors* (eight fault worlds, under C0 and under the cut aimed at the fault: so many tests, said): "(fault) adds (size) an event to the gain, (share) of the published one", whatever the tail does.
- *The normal test fires more often in a world than in the complete world of its family, beyond the 90 % limits of both*: "the published error, used as a 5 % test, fires in (share) of (world), against (share) where nothing is wrong".
- *Planted worlds*: "Where the law holds at its published size, a study of the published size finds it in (share) (above 95 % of matched nulls), and (cut) keeps (share). The published gain is reached there in (share); the realised 24.84 is (ratio) of what that world gives on average."
- *Arms*: "not knowing the parents costs (share) of a real gain" from PA39 and PA74 only.
- *A mark fails*: only what failed.

## 10. What this cannot say

- Whether magnitudes depend on their parents. A world without a dependence cannot show one, and a world with one planted shows only that the method can see it.
- That the authors' nulls are wrong, or what their generators were. Ours are others; A2 and A6 only resemble them.
- Anything about Southern California. In the primary period 60 % of the published gain sits in two swarms and 40 % in the first hour after larger events; in the frozen periods most of it sits outside the swarm cell. A7 is our guess at a swarm and no measurement of either.
- **The joint result.** A primary gain, then a forward and a backward gain from the same frozen fit, with a contrast that holds under the cuts: not simulated together.
- **The gain without the swarm cell** (8.68 ± 2.88 over 6,310): not compared; no world here has that design.
- **What the authors ran and we do not**: the rival with a corner fixed elsewhere (97.95 ± 25.23 over it in the primary period; 47.06 after the cap), of which the moved corner covers a part; the stepwise law (20.45 ± 7.17); their background smoothed inside a cell; their detection model.
- Whether real catalogues miss events as these worlds do, err as A3 does or vary as A4 does. Nothing here was fitted to a catalogue; family A's constants are the authors' printed values and family R's productivity is tuned to one printed count.
- What the abstract's authors did. Their method is not published where we could read it.
- Other statistics of the older debate (differences between successive magnitudes, reshuffling tests). Not run.
- A test with the published parameters frozen, in another region. Here every catalogue refits, as the authors did; a frozen test has less freedom and would need its own null.
- Not simulated, so "not found" does not cover them: location error, a background that clusters inside a cell, a b-value that changes in time, a bent magnitude scale, network changes, a catalogue still being revised, another geography.
