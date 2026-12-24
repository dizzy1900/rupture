# Inference under clustering — design

**Status: a design, proposed with [ADR-0082](adr/0082-inference-under-clustering.md). Nothing in
this document is built, and no procedure in it has been applied to a real score.** Written
2026-12-24 (UTC) on `feat/heavy-tail-inference`, branched from `origin/main` at `057c8db`.

Every simulation figure quoted here is **SYNTHETIC**: it comes from an invented toy count model
(Appendix A), was run to check the design's arithmetic, and is not evidence about any model,
region or published result. No published score was recomputed to write this document, and none is
restated as a new result.

This document replaces, for new work, two pieces of machinery: the Poisson consistency tests read
as verdicts (`docs/EVALUATION_PROTOCOL.md` § 4) and the paired T-test, its interval and the
moving-block bootstrap read as inference on information gain (ADR-0040, ADR-0065). It is the
design for Layer 2 of `docs/ROADMAP.md` § 10.1, which has been a requirement without code.

## 0. The choices

| # | Question | Primary procedure | What it can support | What it cannot |
|---|---|---|---|---|
| 1 | Is a forecast consistent with the data? | **PIT-3**: rank each window's observed count in the model's own simulated count distribution, then pool the windows three ways (bias, dispersion, single-window surprise) at a split α (§ 4) | "The issued law is rejected / not rejected, with this power against a factor-of-two rate error" | Any statement when the model declares no count law; any statement about parameters other than those issued |
| 2 | Is forecast A better than baseline B? | **Directed rank test**: rank the observed score difference in the distribution B's own law gives it, pool with an inverse-normal sum, and require the mirror-image test of A not to reject (§ 5) | "B is rejected in the direction of A; A is not rejected in the direction of B; on this schedule" | A confidence interval for the mean information gain. **No valid one exists for this data** (§ 11) |
| 3 | What is the sampling unit? | The **window** is the unit of the test, the **sequence block** the unit of replication, the **region** the unit of external replication; the event is never a unit (§ 6) | From one sequence: a description, and a falsification of a law | From one sequence: anything about the next sequence |
| 4 | What power did the test have? | **History-conditional simulated power** against named alternatives that keep clusters intact (§ 7) | "Had the truth been this alternative on these histories, the test rejects with probability p" | Power over histories that did not occur; power over sequences as a sample |
| 5 | What about windows with no target event? | They are scored like any other: a count of zero in the count test, `-(Λ_A - Λ_B)` in the comparison, with a randomised rank inside the tie (§ 8) | Their exact share of the evidence | A magnitude or spatial verdict, which stays `null` |
| 6 | How are many tests handled? | Declared families, Bonferroni inside the consistency procedure, Holm across regions for published claims, one horizon per pooled statistic (§ 9) | A named window called a failure at a family-wise level | A count of unadjusted per-window rejections read as a rate |
| 7 | What does a model that supplies only a rate grid get? | It declares a **count law** (own simulator, Poisson, borrowed clusters, or none) and is reported accordingly (§ 10) | A ranking on its expected rates; a forward test against a baseline that has a simulator | A consistency verdict with no declared law; a spatial verdict under clustering |

One construction carries all seven rows: a **reference set** of catalogues simulated from the
law under test, and the **rank** of what was observed inside it (§ 3). A rank needs no moments,
so it is indifferent to whether the variance is finite, and under the hypothesis being tested the
ranks of successive windows are independent however strongly the windows themselves depend on
one another. Those two facts are why the design is built on it.

## 1. What fails in the current machinery

Stated once, with what was checked and how.

- **Counts are not Poisson.** For the published Türkiye and Nepal fits the productivity exponent
  over the magnitude exponent gives a direct-offspring tail index `β/α` of 1.27 and 1.80
  (`docs/ETAS_BASELINE.md` parameter table: `α = a - ρ·γ`). Saichev, Helmstetter & Sornette
  derive that for a tail index below 2 the fertility has infinite variance and the total
  progeny a heavier tail still [S1]. A window count is then far more dispersed than a Poisson
  count with the same mean, and without a maximum magnitude its variance does not exist.
- **The per-window Poisson N-test is wrong in both directions at once.** SYNTHETIC, Appendix A:
  in a quiet toy (mean 0.9 per window, variance 3.3 times the mean) it rejects the *true* model
  in 5.0 % of windows, which looks calibrated only because a discrete test at so low a count
  is conservative enough to hide the over-dispersion; in an active toy (mean 30, variance 8.5
  times the mean) it rejects the true model in 42 %. The unmerged report
  `reports/protocol/consistency-power.md` on `feat/connect-finished-components` gives its median
  power against a doubled rate as 0.106. A pass rate built from such a test carries little
  information either way.
- **The T-test has no reference distribution.** Brehmer et al. find its variance estimate
  mis-specified, so that its p-value is not uniform under the null, and recommend a
  Diebold–Mariano test on score differences aggregated over all cells [S2]. That repair assumes
  a finite variance. Frederiksen, Matsui & Pedersen show that with infinite-variance loss
  differences the Diebold–Mariano statistic has a non-Gaussian limit and can reject a true null
  in up to 70 % of cases at a nominal 5 % [S3].
- **No distribution-free repair exists for a mean.** Over the class of all distributions with a
  finite mean, a test of the mean that holds its level has no power; Romano's abstract states
  the Bahadur–Savage consequence as a t-test of size one at every sample size for most
  non-parametric models [S4]. The argument is short enough to give: move a fraction ε of the
  probability to a value of order 1/ε and the mean moves by any amount wanted, while a sample of
  n differs from the original with probability at most nε. So a window bootstrap, a block
  bootstrap, a subsampler or a trimmed mean can only be valid on a *restricted* class, and the
  restriction has to be checked on data that look like ours. SYNTHETIC, Appendix A: at 55 quiet
  windows with a true mean difference of exactly zero, a 95 % t-interval on window totals missed
  the truth 9.5 % of the time and a window bootstrap 10.8 %, and nearly all of those misses
  (9.3 of the 9.5 points) fell on the side that favours the forecast with the lower total.
- **Sign, median and Wilcoxon statistics answer a different question.** In a window with no
  target event the score difference is `-(Λ_A - Λ_B)`, so the forecast with the smaller total
  wins every empty window. Most windows are empty. A statistic that counts wins rewards
  under-forecasting.

What is *not* wrong: the Poisson log score of cell means remains a principled ranking of
expected rates whether or not counts are Poisson [S5]. The information gain keeps its place as
the ranking score. What it loses is its interval.

## 2. Objects

- **Window** `w = 1..W`: `[t_w, t_w + h)` on origin time, `h` = 30 d, as
  `docs/EVALUATION_PROTOCOL.md` §§ 3 and 6 fix it. `H_w` is everything a forecaster may read at
  `t_w`.
- **Target catalogue** `C_w`: the events of the window that pass the protocol's target filter
  (§ 8 of the protocol). `n_w = |C_w|`.
- **Rate grid** of model `m`: `λ_m,w(c, b)`, the expected count in cell `c` and magnitude bin
  `b`; `Λ_m,w` is its sum. Grids used below are exact expected rates (ADR-0077) or carry a
  declared positive floor; a grid averaged from a finite number of continuations has spurious
  zero cells and is not admissible.
- **Law** of model `m` for window `w`: a probability distribution over catalogues of the window
  given `H_w`. A simulator defines one. A rate grid alone does not (§ 10).
- **Reference set** `R_m,w`: `J` catalogues drawn independently from the law of `m` for window
  `w`, each a full continuation of `H_w` — every generation, the background included, magnitudes
  capped by ADR-0080 — passed through the same target filter as `C_w`.
- **Mean score** `S_m,w(C) = Σ_{e ∈ C} log λ_m,w(c_e, b_e) - Λ_m,w`, the Poisson log score of
  the cell means with the model-independent `log n!` terms dropped.
- **Score difference** `D_w(C) = S_A,w(C) - S_B,w(C)`. It is defined for every window. For an
  empty window it is `-(Λ_A,w - Λ_B,w)`.
- **Schedule gain** `T = Σ_w D_w(C_w)`. `T / W` is the gain in nats per window; `T / N` with
  `N = Σ_w n_w` is the Rhoades information gain per event that pyCSEP and the published tables
  use. They are one number in two units. The per-window form is the headline from here on,
  because its denominator is fixed in advance and the per-event denominator is a random count
  dominated by one window.

## 3. The construction: reference set and rank

**The rank.** For a real-valued statistic `x` with observed value `x_w` and reference values
`x_w,1 .. x_w,J`, let `L_w = #{j : x_w,j < x_w}` and `E_w = #{j : x_w,j = x_w}`.

- Conservative one-sided p-values: `p_lo = (1 + L_w + E_w) / (J + 1)` and
  `p_hi = (1 + J - L_w) / (J + 1)`; two-sided `p_two = min(1, 2·min(p_lo, p_hi))`. These never
  equal zero, which a raw proportion can [S6].
- Randomised rank (PIT): `u_w = (L_w + V_w·(E_w + 1)) / (J + 1)` with `V_w` uniform on (0, 1)
  from a recorded seed; winsorised `u*_w = min(max(u_w, 1/(J+1)), J/(J+1))`; `z_w = Φ⁻¹(u*_w)`.

**Why it is exact.** If the observed catalogue is a draw from the law that produced the
reference set, the `J + 1` values are exchangeable, the rank of the observed one with ties
broken at random is uniform on `1..J+1`, and `u_w` is exactly uniform on (0, 1). Nothing in that
sentence mentions a mean or a variance, so the statement holds with or without a maximum
magnitude. This is the standard Monte Carlo test; the derivation of the tie-broken form is ours.

**Why windows pool.** State the null as H0(m): *for every window, the issued law of `m` is the
conditional law of the window's catalogue given the past.* Then `u_w` is uniform given the past,
`u_1 .. u_{w-1}` are functions of the past, and so `u_1 .. u_W` are independent and uniform.
This is the classical property of one-step-ahead density forecasts, credited to Diebold, Gunther
& Tay, with the inverse-normal transform credited to Berkowitz [S7]. All the dependence between
windows — an aftershock sequence running across six of them — is carried by the conditioning.
It holds for non-overlapping windows of one horizon only.

**What the null is, exactly.** H0(m) is about the forecast *as issued*: these parameters, this
cap, this history. A rejection may be the model class, the fit, the cap or the catalogue. The
test is conditional on the simulator and its fixed parameters, which is the limitation Savran et
al. state for the catalogue-based tests this design descends from [S8]. Parameter uncertainty is
not in the reference set, and § 11 says what that costs.

**Size of the reference set.** `J = max(10 000, ⌈6W/α⌉)`. At `J = 10 000` a rank-based tail
probability of 0.025 has a Monte Carlo standard error of 0.0016, and the smallest attainable
`p_two`, `2/(J+1)`, is below the single-window threshold `α/(3W)` of § 4 for `W ≤ 83`.
Reference sets supply ranks and quantiles only. **Means are never taken from them**: a simulated
mean converges slowly under a heavy tail, and expected rates come from ADR-0077.

**Seeds.** Every random stream is derived from a hash: `SHA-256(blob hash of the pre-registration
file ‖ region ‖ issue time ‖ purpose)`, with `purpose` one of `reference`, `pit`, `power`,
`stability`. A seed is therefore fixed by a committed file before any target is read and cannot
be chosen after the fact. The pinned ETAS package draws from numpy's global legacy generator, so
reference sets are generated one window per process.

**Record.** A reference set is written once, as Parquet under `data/simulations/`, DVC-tracked,
with `synthetic: true` in its metadata and on every event, and with: simulator commit, parameter
snapshot hash, maximum magnitude, completeness magnitude, `J`, seed, the hash and the latest
origin time of the conditioning history, and for each event the catalogue index, `parent`,
`generation` and a derived `window_root_id` (the first ancestor born inside the window: a
background event, or a direct offspring of a pre-issue event). The pinned simulator's event
tables carry `parent`, `generation`, `gen_0_parent` and `is_background`, from which
`window_root_id` is derived; that the continuation's returned frame keeps all four is confirmed
in phase 3 of § 16 before anything depends on it. Lineage is what makes § 7 possible without a
second simulation.

## 4. Question 1 — consistency against the model's own count distribution

**Per window.** The statistic is the target count `n`. Record `L_w`, `E_w`, `p_lo`, `p_hi`,
`p_two`, `u_w`, the fraction of reference catalogues with no target event, the reference
quantiles 0.025 / 0.5 / 0.975 and the exact expected count. A per-window `p_two` is a
description. It becomes a verdict only through the third component below.

**Per schedule — PIT-3.** Three components, each tested at `α/3` with `α = 0.05`:

1. **Bias.** `Z_N = W^(-1/2) Σ_w z_w`. Reject if `|Z_N| > Φ⁻¹(1 - α/6) = 2.394`. Positive `Z_N`
   means more events than forecast.
2. **Dispersion.** `Q_N = Σ_w z_w²`, referred to χ² with `W` degrees of freedom. Reject if `Q_N`
   lies outside its `α/6` and `1 - α/6` quantiles (about 33.0 and 83.2 at `W = 55`). High means
   the forecast distribution is too narrow, low means too wide.
3. **Single window.** Reject if any window has `p_two ≤ α/(3W)`. The windows that do are named.

The consistency verdict is `rejected` if any component rejects, with the component and direction
recorded. The single-window component uses the conservative, unrandomised p-value, so naming a
window never depends on a seed. Components 1 and 2 depend on the randomisation; § 5's
seed-stability rule applies to them.

Winsorising caps one window's contribution to `Z_N` at 3.72 and to `Q_N` at 13.8, so a single
impossible window is caught by component 3, where it belongs, and cannot masquerade as a bias.

**Verdict vocabulary.** `rejected` · `not_rejected` · `not_rejected_low_power` (power below 0.8
against a doubled *or* a halved immigrant rate, § 7) · `not_decidable` (no count law, fewer than
12 windows, or an inadmissible grid). Only `not_rejected` counts as support anywhere, and it is
printed with its power beside it.

**Magnitude and space.** Secondary, reported per window and pooled by the bias statistic only.
Magnitude: pyCSEP's `resampled_magnitude_test` or `MLL_magnitude_test` (§ 13), not
`magnitude_test`, whose statistic moves with the count. Space: pyCSEP's spatial statistic
computed against the exact rate grid rather than the mean of the reference catalogues, so that
the observed catalogue and every reference catalogue pass through an identical function; a
result pyCSEP would label `undersampled` is `not_decidable`, never a pass. Neither enters a
verdict unless a pre-registration says so, and then Holm applies over the tests named (§ 9).
The pseudo-likelihood test contains the count and is reported without a verdict.

SYNTHETIC, Appendix A, 55 quiet toy windows: PIT-3 rejected the true model in 3.3 % of schedules
(nominal at most 5 %); it rejected a Poisson reading of the same means in 70 %, a doubled rate
in 93 %, a halved rate in 54 % and a rate 1.25 times too high in 12 %.

## 5. Question 2 — comparing two forecasts

### 5.1 The estimand, and what is not offered

The quantity of interest is `θ`, the expected score difference per window under the true
process. Its point estimate is `T / W`. **No interval and no p-value for `θ` is offered**, in
any region, until a method passes CAL-5 (§ 12) on a bed with this schedule's length and
concentration. The slot that holds `ig_lower` and `ig_upper` today holds `null` and the reason.
In its place the report carries descriptions that claim no coverage:

- the share of `|T|` contributed by the largest window and by the largest sequence block;
- Kish's effective number of windows, as `scoring/blocks.py` computes it;
- the leave-one-sequence-out range of `T / W` (§ 6);
- the moving-block figures of ADR-0065, relabelled a **resampling range**, not an interval.

### 5.2 The directed rank test

A test that is valid here must take its reference distribution from a law, not from the sample.
The baseline has one.

**Forward test, B toward A.** For each window compute `x_w = D_w(C_w)` and
`x_w,j = D_w(C*_w,j)` over B's reference set, with both grids held as issued for that window.
Take the randomised rank `u_w` and `z_w` of § 3, and
`Z_fwd = W^(-1/2) Σ_w z_w`. Reject H0(B) in the direction of A if `Z_fwd ≥ Φ⁻¹(0.95) = 1.645`.

Under H0(B) this has size exactly α (less a term of order 10⁻⁴ from winsorising), for any tail
and any dependence, by § 3. It needs no forecast re-issued on a simulated history, because each
window is conditioned on the history that occurred. It uses B's reference set, which § 4 already
requires. It automatically discounts the effect that defeats sign tests: under B's law a
forecast with a smaller total *is expected* to win most windows, and the rank is taken against
exactly that expectation. And no window can carry it: at `W = 55` the sum must reach 12.2 and
one window supplies at most 3.72, so at least four windows have to agree.

**What a rejection means.** B's law is rejected, and the data depart from it toward A. It does
not mean `θ > 0`. Two forecasts that err in opposite directions can tie on expected score while
each is rejected toward the other.

**Reverse test, A toward B.** The same construction with the roles exchanged: `y_w = -D_w(C_w)`
ranked among `-D_w` over a reference set from **A's declared count law** (§ 10), giving `Z_rev`.
A is rejected toward B if `Z_rev ≥ Φ⁻¹(1 - α_rev)` with `α_rev = 0.20`, that is 0.842. The
level is deliberately loose: here non-rejection is the outcome the challenger wants, so the
test is made easy to fail.

### 5.3 The preference rule

"A is preferred to B in region r on this schedule" requires all of:

- **R1.** `T / W > 0` on the full schedule and on every leave-one-sequence-out subset.
- **R2.** The forward test rejects at one-sided 0.05, on the full schedule and on every
  leave-one-sequence-out subset (each with its own `W`).
- **R3.** The reverse test does not reject at `α_rev = 0.20`.
- **R4.** The reverse test's history-conditional power against the truth being B is at least
  0.90 (§ 7). Below that, the reverse test could not have caught A and R3 is empty: the outcome
  is `preference_not_decidable`.
- **R5. Seed stability.** R2 and R3 are recomputed under 1 000 further randomisation seeds; the
  outcome stands only if at least 95 % agree with the pre-registered seed. This can only remove
  a preference, so it cannot raise the false-preference rate.

Outcomes: `A_preferred` · `B_preferred` (the rule with roles exchanged) · `both_rejected` (each
toward the other: ranked by `T / W` as a description only) · `not_distinguished` (no rejection;
reported with the minimum detectable effect of § 7) · `preference_not_decidable`.

SYNTHETIC, Appendix A, 55 quiet toy windows, challenger forecasting half the baseline's total:
when the baseline was true the rule preferred the challenger in 1.8 % of schedules; when the
challenger was true, in 69 %; when the truth lay between them with the challenger clearly the
worse forecast (baseline 1.25 times too high, challenger 2 times too low), in 3.6 %; in an exact
tie on expected score, in 5.3 %. With `α_rev = 0.05` the worse-challenger figure was 10.6 %,
which is why the level is 0.20. At 12 windows R4 fails and nothing is decidable. These are toy
figures; CAL-6 is the test that counts.

### 5.4 A companion, not a decision

Where both laws give a closed-form predictive probability for the window's catalogue — a
declared-Poisson grid, or a point-process law through the recorded-event score of ADR-0078 — the
product over windows of `p_A / p_B` is a test martingale under H0(B): it starts at one and is
valid at any stopping time [S9]. It is the only statistic here that stays valid when a schedule
is extended after looking, so it is the monitoring statistic for prospective experiments. It is
unbounded in a single window, so it is printed with its largest single-window factor and decides
nothing in this version.

## 6. Question 3 — the sampling unit

- **The event is never a unit.** Events inside a sequence are one another's consequences.
- **The window is the unit of the test.** It is what is issued, and § 3 makes window ranks
  independent *under the law being tested*. That independence is a property of the null, not of
  the Earth.
- **The sequence block is the unit of replication.** Whether a finding would recur is a question
  about sequences, and a schedule contains very few.
- **The region is the unit of external replication.** There are three. Nothing is inferred
  *across* regions; "two of three" is a replication rule.

**Sequence block — definition.** An *anchor* is a target-catalogue earthquake with magnitude at
least the region's target threshold plus 2.0 (pre-registered per region). A block is the window
containing an anchor and the five windows after it (180 days), truncated at the schedule's end;
overlapping blocks merge; an anchor in the 180 days before the first issue time makes the
opening windows it reaches a block. `K` is the number of blocks; windows in no block are
background. The rule reads the target catalogue and nothing else. Block lengths of 3 and 12
windows are reported as sensitivity and decide nothing.

The definition is a convention. It was fixed here without evaluating it against any score, but
not in ignorance: the documents on this branch already say which windows hold the large
sequences. `K` has not been computed for any region.

**What one sequence licenses (`K = 1`).**

- A description: the gain on that block, on the background windows, and their difference.
- A falsification. One observation far in the tail of a predictive distribution is valid
  evidence against that distribution, and components 1 to 3 of § 4 and the forward test of § 5
  are valid at any `K`.
- Not: any statement about expected gain in the next sequence; any interval; the words "in
  general" or "in this region" without the schedule named.

**Scope words.** A result is always "on this schedule (`K` sequence blocks)". The unqualified
regional form needs `K ≥ 5`. That number is a declared convention, not a theorem: below it the
leave-one-out check of R1 and R2 is the only replication there is.

## 7. Question 4 — power and the minimum detectable effect

`(z_α + z_β) × standard error` is withdrawn wherever the standard error came from a t-interval
or a bootstrap width. Power is simulated under the same assumptions as the test.

**Cluster-preserving alternatives.** Given `H_w`, the window's catalogue under an ETAS-type law
is a Poisson cluster process: immigrants (background events and direct offspring of pre-issue
events) arrive as a Poisson process, and each founds an independent cascade. Expected rates are
linear in the immigrant intensity. So the law "immigrant intensity times `k`" has exactly `k`
times the expected rate in every cell with clusters intact, and a draw from it is built from the
stored reference set alone: the union of `⌊k⌋` distinct reference catalogues and one more thinned
by keeping each `window_root_id` cluster with probability `k - ⌊k⌋`. Derived catalogues are
built from disjoint groups, so `J' = ⌊J / ⌈k⌉⌋` of them are independent; `J' ≥ 2 000` is
required. The derivation is ours and CAL-7 checks it.

**History-conditional power.** For an alternative law `P1`, draw for each window one catalogue
from `P1` given the *realised* `H_w`, rank it in the tested law's reference set (excluding the
catalogues it was built from), form the schedule statistic, and repeat 2 000 times. Power is the
rejection fraction, printed with its standard error. It answers: on the histories that occurred,
had each window been drawn from `P1`, how often would this test have rejected? It is not power
over histories that did not occur, and every figure carries the label.

**Mandatory figures.**

- Consistency (§ 4): power of PIT-3 at `k = 2` and `k = 0.5`, and the smallest `k > 1` and
  largest `k < 1` on the grid {1.1, 1.25, 1.5, 2, 3, 5, 10} and reciprocals with power ≥ 0.8.
- Comparison (§ 5): the path `k_w(ε) = 1 + ε·(Λ_A,w / Λ_B,w - 1)`. At `ε = 0` the truth is B; at
  `ε = 1` the truth has A's total in every window with B's shape. Report forward-test power on
  `ε ∈ {0.1, …, 1.0, 1.5, 2}`; the **minimum detectable effect** is the smallest `ε` with power
  ≥ 0.8, quoted also as `θ(ε)` in nats per window from exact rates. If power at `ε = 1` is below
  0.8 the entry reads "not attained: this schedule could not have shown the challenger's totals
  to be right", and that sentence is the bound a null result carries.
- Reverse test: power against the truth being B, for R4.

These are the values `Scorer.power` and `Scorer.minimum_detectable_effect` return for the two
new scorers, which ADR-0055 makes mandatory. "Not attained", with its reason, is a legal value;
a missing one is not.

**Limit.** The path moves totals. A grid-only challenger's *spatial* advantage has no
cluster-preserving alternative, because nothing says how its clusters are laid out. Power
against a spatial alternative is computed by relocating each reference event independently with
probability ε to a cell drawn from A's spatial density, and is labelled as an independent
relocation that breaks clusters.

## 8. Question 5 — windows with no target event

- **Count.** Zero is an observation. `p_lo = (1 + E_w)/(J + 1)` is about the model's own
  probability of an empty window, so an empty window can reject on the low side only when the
  model made emptiness improbable. The record carries that probability; "passes even when
  empty" becomes a printed number, not a hidden property.
- **Pooling.** The randomised rank spreads an empty window uniformly over
  `(0, P_model(n = 0))`. It contributes its exact share, which is small, and never zero.
- **Comparison.** `D_w = -(Λ_A,w - Λ_B,w)`. Every window enters `T` and the forward test, as
  every cell enters the aggregated score of [S2]. A per-event statistic has no place to put an
  empty window, which is one reason it is no longer the headline.
- **Magnitude and space.** Undefined with no event: `passed = null`, as protocol § 5 already
  rules. Unchanged.

## 9. Question 6 — multiple tests

| Family | Members | Control |
|---|---|---|
| Inside one consistency verdict | bias, dispersion, single window | Bonferroni, `α/3` each (§ 4) |
| Naming a window a failure | the `W` windows of one region, model and statistic | `p_two ≤ α/(3W)`; unadjusted per-window p-values are printed as descriptions and their count is not a rate |
| Statistics in one verdict | count always; magnitude and space only if pre-registered | Holm over those named |
| Published per-region claims | the regions named in the pre-registration | Holm on the forward-test p-values |
| "At least two of three regions" | three regional outcomes | no adjustment: an intersection rule; its false-promotion rate is measured in CAL-6 |
| Horizons | 1 d, 7 d, 30 d, 365 d issued at the same times | one horizon per pooled statistic; overlapping windows are one observation and are never pooled |
| Ladders (magnitude × horizon rungs) | every rung issued | one pre-registered primary rung, or Bonferroni over all rungs |
| Schedule length | `W` | fixed in the pre-registration; extending after looking invalidates § 4 and § 5, and only § 5.4 survives it |
| Sensitivity runs | block lengths, seeds, leave-one-out | not tests; they may remove a claim and never add one |

## 10. Question 7 — models that supply only a rate grid

A rate grid states means. Consistency is a statement about a distribution. The gap is closed by
a declaration, in the pre-registration, of one **count law**:

| Count law | The reference set is | What is decidable |
|---|---|---|
| `own_simulator` | the model's own catalogues, `J` per window | everything in §§ 4 and 5 |
| `poisson` | independent Poisson counts on the grid | everything, about that law. In a clustered region expect a rejection: as a distribution the law is wrong, and the report says so in those words |
| `borrowed_cluster:<baseline>` | the baseline's reference set with immigrant intensity scaled window by window to the model's total (§ 7) | the count test and the reverse test, labelled "this model's totals with the baseline's clustering". Nothing about its spatial or magnitude shape |
| `none` | — | consistency `not_decidable`; preference `not_decidable`. The model is still ranked on `T / W`, and the forward test against a baseline with a simulator is still run and reported |

No count law is inferred, defaulted or fitted on behalf of a model. A pooled grid such as a
log-linear ensemble has no simulator, so its authors choose between `poisson`,
`borrowed_cluster` and `none`, before scoring.

**Reporting row for any model.** `T / W` and `T / N`; concentration (largest window, largest
block, Kish); leave-one-sequence-out range; forward `Z` and p; reverse status or the reason
there is none; preference outcome; power and minimum detectable effect; the count law in words;
and the legacy pyCSEP columns of § 13, headed as such.

## 11. Questions with no valid answer on this data

Said plainly, so that a missing number is read as a finding and not as an omission.

1. **A confidence interval for the mean information gain** in Türkiye or Nepal. One window in
   each schedule holds most of the target events and the tail index is below 2. No method is
   known to hold its level there; § 1 gives the reason none can be assumed to.
2. **Whether a challenger will beat ETAS on the next large sequence.** `K` is too small in every
   region. The design can reject a law. It cannot generalise from one sequence.
3. **A spatial consistency verdict for a grid-only model under clustering.** There is no
   clustered spatial law to test it against.
4. **Consistency of a model with no declared count law.** Undecidable by construction.
5. **Anything unconditional on the fitted parameters.** Every reference set fixes them. Until
   refits can be resampled, each rejection reads "of the forecast as issued".
6. **Anything in California at six windows.** Below 12 windows every schedule-level outcome is
   `not_decidable`.
7. **An error rate for the per-window T- and W-test tallies.** They have none, and nothing here
   repairs them. A model that saved no per-event terms cannot enter § 5 until its schedule is
   re-run.
8. **Power "per sequence".** Power here is conditional on the histories that occurred and on
   the alternative named. Nothing estimates power over sequences as a population.
9. **Unconditional power.** CAL-7 measures how far history-conditional power is from it on a
   synthetic bed. On real data only the conditional figure exists.

## 12. Calibration: what must pass before any real score is read

All of it is SYNTHETIC and labelled so in every output. None of it reads a target catalogue.
The procedures of §§ 4, 5 and 7 are not run on real windows until every row below passes and the
result file is committed.

**Beds.**

- **Bed I** (independent draws): the toy count law of Appendix A, capped and uncapped.
- **Bed T** (temporal ETAS, full sequential dependence): a self-exciting process in time and
  magnitude with every generation simulated, at the published 2022 Türkiye and Nepal parameters
  (copied into a committed configuration with their provenance), 20 years of burn-in, then 55
  consecutive 30-day windows with history carried across them. Each window's forecast is the
  true conditional law, `J = 499`. Variants: `quiet` (as simulated) and `aftershock` (an event
  3.2 magnitude units above threshold placed 15 days before the first issue time). Until
  ADR-0080 is merged the cap is the protocol's top bin edge, stated as a stand-in.
- **Bed S** (the real simulator and adapter, synthetic histories it generated itself), for the
  code path, the lineage and a spatial challenger.

Tolerances are three binomial standard errors about the nominal rate at the stated number of
replicates. "≤" rows are conservative procedures, for which only the upper limit binds.

| Id | Bed | What is checked | Replicates | Accept if |
|---|---|---|---|---|
| CAL-0 | S | Simulator agrees with the analytic law where the law is light-tailed: the fraction of reference catalogues holding no simulated event at all, counted before the polygon and target filters, against `exp(-Λ0)` with `Λ0` the exact expected number of immigrants over the simulator's whole domain | 200 windows, `J = 10 000` | absolute difference ≤ 4·sqrt(p(1-p)/J) in at least 198 windows |
| CAL-1 | I | Rank exactness under a heavy tail, capped and uncapped | 20 000, `J = 999` | randomised two-sided rejection at 0.05 in [0.0454, 0.0546]; conservative `p_two` rejection ≤ 0.0546; Kolmogorov distance of `u` from uniform ≤ 0.0115 |
| CAL-2 | T, both variants | PIT-3 size under real sequential dependence | 2 000 schedules | total rejection ≤ 0.0646 and ≥ 0.020; bias and dispersion components each in [0.0081, 0.0253]; lag-one autocorrelation of `z` pooled over replicates within ±0.010 |
| CAL-3 | S | The wrapper: history slicing, half-open window edges, target filter, separate random streams for the pseudo-observation | 1 000 single windows, `J = 999` | randomised two-sided rejection at 0.05 in [0.0293, 0.0707]; no catalogue duplicated between streams |
| CAL-4 | T (totals), S (spatial) | Forward-test size with the baseline true and the challenger (i) half its total, (ii) twice its total, (iii) total pooled log-linearly toward a constant, (iv) spatially sharpened | 2 000 (T), 500 (S) | one-sided rejection at 0.05 in [0.0354, 0.0646] (T) and [0.021, 0.079] (S) |
| CAL-5 | T, both variants | **The bar for any future interval on `θ`.** Two forecasts at 0.5 and 1.756 times the true total tie exactly on expected score. Candidate intervals (t on window totals, Diebold–Mariano, moving block at each ADR-0065 length, subsampling at `⌊1.5√W⌋`) are scored for two-sided miss rate at nominal 0.05 | 2 000 | nothing has to pass. A method may be adopted later only if its miss rate is in [0.0354, 0.0646] on both variants with neither side above 0.040. Until one does, § 5.1 stands |
| CAL-6 | T, both variants, and S | Preference rule, § 5.3, complete with R1–R5: (a) baseline true; (b) truth between, challenger the worse forecast (baseline 1.25×, challenger 0.5×); (c) exact tie; (d) challenger's totals true | 2 000 (T), 500 (S) | (a) ≤ 0.0646; (b) ≤ 0.0646; (c) and (d) reported with no threshold. Applied region by region, the two-of-three rule's false-promotion rate under (a) and under (b) ≤ 0.0646 |
| CAL-7 | T | History-conditional power against full-schedule power, which Bed T can compute directly, at `k = 2` and `k = 0.5`; and cluster superposition and thinning against direct simulation at the scaled intensity | 2 000 | absolute power difference ≤ 0.10; the two constructions' count distributions agree with Kolmogorov distance ≤ 0.02 |
| CAL-8 | I, T | Seed stability of every pooled decision | 1 000 seeds × 200 schedules | under the null, at most 2 % of schedules change outcome in more than 5 % of seeds |

**Positive controls.** A bed that cannot make the old procedures fail is not testing the
problem, and a pass on it counts for nothing. Each calibration run therefore also records, and
requires:

- the per-window Poisson N-test rejects the true model in at least 10 % of `aftershock`-variant
  windows whose expected count is 5 or more (SYNTHETIC toy, active: 42 %);
- the 95 % t-interval on window totals misses the true mean in at least 7.5 % of CAL-5 schedules
  on at least one variant (SYNTHETIC toy, quiet: 9.5 %).

If a control does not fire, the bed is made harder and the change is recorded. The new
procedures are not thereby failed. They are not yet shown to be needed on that bed.

**If CAL-6 (b) fails,** the preference rule is not adopted. The design falls back to what
§ 5.2 alone supports — "the baseline is rejected in the direction of the challenger" — and no
preference is issued for any model.

**Re-run** the suite when the simulator pin, the cap rule, `J`, any α, any statistic or the
block definition changes. The full run is an offline job (`infra/jobs/`); its result file is
committed, and the gate re-asserts every threshold from that file and re-runs a seeded,
reduced-size version to confirm the code still reproduces it.

## 13. What stays compatible with pyCSEP

ADR-0061 is unchanged: adopt, do not fork; the pin stays at 0.8.0.

- **The Poisson tests and the paired T- and W-tests keep being computed**, by the same adapter,
  with the same arithmetic, under their own names. They are what other CSEP experiments report
  and they are how a Rupture result is laid beside one. They move to columns headed "CSEP
  Poisson (legacy; not a verdict)" and decide nothing. `evaluation-result.v0` is not altered;
  new results use new, additive contracts.
- **Reference sets are pyCSEP catalogue forecasts.** They export to the catalogue-forecast
  format, so `number_test`, `spatial_test`, `pseudolikelihood_test`, `resampled_magnitude_test`,
  `MLL_magnitude_test` and `calibration_test` of `csep.core.catalog_evaluations` run on them
  unmodified, and so does a floatCSEP experiment. These functions exist in the pinned 0.8.0;
  that module has no comparison test, which is why § 5 is new code [S10].
- **The count test is the same statistic.** pyCSEP's `delta_1` is `(J - L)/J` and `delta_2` is
  `(L + E)/J`. A unit test asserts both identities exactly on fixtures.
- **Four deliberate differences, each stated in the output:** `(r + 1)/(J + 1)` in place of the
  raw proportion [S6]; a randomised rank in place of a Kolmogorov–Smirnov test on raw `delta_2`,
  which is far from uniform for a true model when most windows hold 0 or 1 events (pyCSEP's
  `calibration_test` is that KS test [S10]; the discrete-PIT problem is the one Czado, Gneiting
  & Held address, as the R `surveillance` documentation cites them [S11]); `undersampled` read
  as `not_decidable`; exact rates in the spatial statistic.
- **New code is written to be offered upstream** (ADR-0061 decision 2): the rank, the pooled
  statistics and the directed test take arrays and return plain records, with no Rupture domain
  type in the module.

## 14. Results already published

**Rule: annotated, never silently recalculated.**

1. No published number is edited, moved or deleted. The evidence files that produce it are not
   rewritten, and `validate-challengers` keeps recomputing the old statistics from them, because
   that is the check that the evidence is intact. Its output gains one line: "legacy statistic;
   see ADR-0082".
2. Each affected claim receives an annotation beside it, from a fixed vocabulary, pointing here.
3. A result under the new procedures is a **new result**: new id, new file under
   `reports/inference/`, new dated section. It is printed next to the old one. It never
   replaces it.
4. The annotation ledger is one committed file, `reports/inference/ANNOTATIONS.md`, listing
   every annotated location, its label and the date. A gate fails if a label appears in a
   document and not in the ledger, or the reverse.

| Label | Meaning |
|---|---|
| `stands` | Arithmetic or description that uses none of the affected tests |
| `stands-as-description` | The point value describes this schedule. No inferential reading is attached |
| `interval-withdrawn` | The interval or p-value is no longer offered. Nothing replaces it yet |
| `verdict-withdrawn` | A decision that rested on the interval or test is withdrawn, pending §§ 4–5 |
| `power-withdrawn` | A detectable-effect or power figure derived from a withdrawn interval, or from independent targets |
| `wording-correction` | A sentence that is wrong whatever the statistics say |
| `pending-reference` | To be examined under §§ 4–5 once reference sets exist. Old and new will both be shown |

**Proposed annotations.** The claims are those of the exposure inventory this design was
commissioned on; the annotations are proposals for the owners of those documents. Nothing below
has been applied, and no figure is restated.

| Claim (locations as in the inventory) | Annotation |
|---|---|
| Türkiye ensemble gain: Student-t interval, t statistic, W-test agreement, "survives" at every block length | point gain `stands-as-description`; interval, t and W `interval-withdrawn`; "survives" `verdict-withdrawn`; block figures relabelled resampling range; `pending-reference` |
| "Promotable in this region"; conditions 1 and 2 met for the Türkiye ensemble | `verdict-withdrawn`. Under § 10 the ensemble has no count law until its authors declare one |
| No challenger is promoted | `stands`. The text should rest it on the point estimates and the missing region, which is what it needs |
| The promotion rule's statistics; "a Californian pass would promote" | not an annotation: a successor to ADR-0040 (§ 15). Until one is accepted no new promotion verdict is issued |
| Minimum detectable effects from t-intervals; "comfortably powered"; the multiple of the detectable effect | `power-withdrawn` |
| Block-based detectable effects | `power-withdrawn`, with the note that they are more likely too small than too large; the direction ("nulls were weak") `stands` |
| Nepal gridded: interval and p-value; the withdrawal of "significantly worse" | interval `interval-withdrawn`; the withdrawal `stands`; the power table line that still says "significant" `wording-correction` |
| Türkiye gridded: full-schedule null; leave-one-window-out interval and "loses heavily" | null `stands-as-description`; leave-out interval `interval-withdrawn`; the mechanism `stands` |
| Nepal ensemble null | `stands-as-description`; interval `interval-withdrawn`; add that a null is not evidence of equality |
| NTPP per-window T- and W-test tallies | `interval-withdrawn` (no error rate in either direction); "not a win" `stands`; "worse than ETAS" in Nepal becomes a point estimate |
| ETAS pass rates of record; failures read as forecast failures | rates `stands-as-description` under the legacy heading; per-window verdicts `pending-reference` |
| Spatial test as ETAS's weakest, and its stated cause; "wins the spatial test" | cause `verdict-withdrawn`; counts `stands-as-description`; `pending-reference`, blocked on the forecast grids |
| Ensemble gain as a calibration correction; ETAS tracking the decay | ratios `stands-as-description`; the size of the correction `pending-reference` |
| Monte Carlo error of simulated totals; "the simulator caps magnitudes" | error formula `interval-withdrawn`; the cap sentence `wording-correction`, subject to its owner confirming the code reading |
| Alarm arm "powered null" and its smallest detectable gain | `power-withdrawn`; the null itself `stands` |
| Trivial-rule p-values against the two references | p-values `interval-withdrawn`; the contrast in gains `stands-as-description` |
| Aftershock service: N-test verdicts by horizon; "consistent by +7 days" | under-forecast ratios `stands-as-description`; "consistent" becomes "not rejected", with overlapping horizons read as one family (§ 9) |
| Gorkha M7.3 "three independent windows" | `wording-correction`: overlapping windows containing one event are one observation on a ladder |
| Leakage percentages and the nats-per-event range | `stands-as-description`, marked as specific to this schedule |
| Expected annual loss interval | `stands`; it states simulation error under Poisson occurrence and the documents already say so |

## 15. What this means for the promotion rule

`src/rupture/models/promotion.py` encodes ADR-0040, and a settled ADR is superseded, not edited.
This design does not change the rule. It states what a successor must contain, and ADR-0082
proposes that no *new* promotion verdict be issued until that successor is accepted — which
must be before the California schedule is extended, because under the present rule one
Californian pass completes a promotion whose Türkiye half rests on a withdrawn interval.

Proposed content for the successor:

- **Condition 1** becomes: the challenger's consistency verdict under its declared count law is
  `not_rejected` (§ 4). `not_rejected_low_power` and `not_decidable` are not met, by the
  existing rule that undecidable is not passed. The comparison of two pass proportions, which
  has no tolerance and no error rate, is dropped.
- **Condition 2** becomes: the outcome of § 5.3 is `A_preferred`.
- **Condition 3** is unchanged: two of three regions, at least 12 consecutive windows each.
- The rule's false-promotion rate is the CAL-6 figure, published with the rule.
- `docs/ROADMAP.md` T5 ("a 95 % interval excluding zero on 5 of 7 datasets") and the 60-month
  scorecard use the same withdrawn object and need the same redefinition by their owner.

It is likely that under this rule several results now read as positive become
`preference_not_decidable`. That would be the rule working: the schedules are short and each
holds about one large sequence.

## 16. Build plan

**Nothing starts until `feat/connect-finished-components` is merged to `main`.** That branch
rewrites `src/rupture/scoring/consistency_power.py` and changes `scoring/__init__.py`,
`commands/evaluate.py` and `docs/EVALUATION_PROTOCOL.md` § 4, and adds
`pipelines/consistency_power.py`. This branch is then rebased on the merged `main`. To keep the
rebase trivial, every new module below is a new file, and the edits to shared files are
append-only and come last.

| Phase | Waits for | Work | Done when |
|---|---|---|---|
| 0 | — | This document and ADR-0082 | committed (this commit) |
| 1 | connect merged; ADR-0082 accepted | `scoring/rank.py` (ranks, randomised PIT, bias, dispersion, single-window, forward and reverse statistics; arrays in, records out); `scoring/sequence_blocks.py`; unit tests | CAL-1 and CAL-8 pass offline; `delta_1`/`delta_2` identities pass against pyCSEP fixtures |
| 2 | phase 1 | Bed T under `scoring/calibration/`, with its committed configuration; the offline job manifest | CAL-2, CAL-4 (T), CAL-5, CAL-6 (T), CAL-7 run; result file committed; both positive controls fire |
| 3 | ADR-0077 and ADR-0080 merged | `pipelines/reference_sets.py`: full continuations with lineage, Parquet with provenance, pyCSEP export; `scoring/cluster_alternatives.py`. Resolve first that the simulator places background events by the same spatial density the issued grid uses — as the adapter reads on this branch, the continuation call passes no background density and the grid uses a smoothed one — or the law and the grid are two different models for every statistic that reads location | CAL-0, CAL-3, CAL-4 (S), CAL-6 (S) pass; a timed pilot of 100 continuations in each region's quietest and most active window gives the cost of `J = 10 000` |
| 4 | phases 2 and 3 | The gate `validate-inference` (`validation/inference.py`, `mk/inference.mk`, a CI step, its name in `GATES` and in `covered`); the contracts `rank-consistency.v0` and `rank-comparison.v0`; registration of the `SIMULATED_CATALOGUES` arm | `make validate-rupture` green with the new gate |
| 5 | phase 4 | The pre-registration, committed before any target is ranked: statistics, α values, `J`, seed rule, anchor thresholds, block length, each model's count law, families, `W` per region | ADR-0056 ancestry check passes |
| 6 | phase 5 | Reference sets for the real windows, then ranks. ETAS consistency first. Comparisons only for models whose grids can be recovered and reproduce the committed per-event log rates to 1e-9; the rest stay `pending-reference` | new results under `reports/inference/`; annotations applied by the documents' owners in their own commits; ledger gate green |
| 7 | phase 2 (CAL-6) | The successor to ADR-0040 and the change to `promotion.py` | accepted before California is extended |
| 8 | phase 6 | Offer the rank module upstream | pull request opened, or the refusal recorded in the module |

Costs to settle in phase 3, not assumed here: reference sets are small (of the order of one
event per catalogue in a quiet window), but their run time is unknown and is dominated by the
windows after a mainshock. The published Türkiye fit has a branching ratio above one, so the run
time there depends entirely on the ADR-0080 cap. Nothing in this plan needs a download, and
phase 3 reports the measured cost before phase 6 spends it.

Out of scope for the first build, with the reason: the alarm arm (its reference distribution
needs the alarm *rule* re-run on every reference catalogue, because a rule that reacts inside
the window is not a fixed set) and the aftershock service's overlapping horizons (§ 9 says how
to read them; rebuilding its evaluation is the service owner's change). Both keep their
annotations until then.

## 17. Risks

- **The preference rule is unproven.** Its reverse test controls nothing exactly when both
  forecasts are wrong. § 12 gives it one bar and a fallback.
- **Reverse power may never reach 0.90 on 55 windows.** Then every comparison in Türkiye and
  Nepal is `preference_not_decidable`, and the remedy is the one ADR-0065 already named: more
  independent sequences.
- **The ideal-forecast null is strict.** A model calibrated on its own inputs but ignoring
  older history can show dependent ranks. The lag-one autocorrelation of `z` is printed for
  that reason.
- **Seeded randomisation in a decision.** Mitigated by the hash-derived seed and R5, not removed.
- **The cap is load-bearing for cost and for means**, though not for the validity of a rank.
- **Borrowed clusters are a strong assumption** about a model that never stated it. It is the
  model's authors who declare it, and the label travels with every figure.

## 18. Sources

Opened while writing this document. Each is cited for what the page opened says and no more.

- [S1] Saichev, Helmstetter & Sornette, "Power law distributions of offspring and generation
  numbers in branching models of earthquake triggering" — abstract.
  <https://arxiv.org/abs/cond-mat/0305007>
- [S2] Brehmer, Kraus, Gneiting, Herrmann & Marzocchi, "Enhancing the statistical evaluation of
  earthquake forecasts — an application to Italy" — first 100 000 characters of the HTML; the
  appendix with rejection rates was not read. <https://arxiv.org/html/2405.10712v2>
- [S3] Frederiksen, Matsui & Pedersen, "Heavy tails and predictive ability testing" — abstract
  and the first 100 000 characters; the size tables were not read.
  <https://arxiv.org/abs/2605.16866>
- [S4] Romano, "On non-parametric testing, the uniform behaviour of the t-test, and related
  problems" — abstract page only; Bahadur & Savage (1956) itself was not opened.
  <https://econpapers.repec.org/RePEc:bla:scjsta:v:31:y:2004:i:4:p:567-584>
- [S5] Brehmer, Gneiting, Herrmann, Marzocchi, Schlather & Strokorb, "Comparative evaluation of
  point process forecasts" — abstract. <https://arxiv.org/abs/2103.11884>
- [S6] Phipson & Smyth, "Permutation p-values should never be zero" — abstract; the formula in
  § 3 is the standard one and its derivation here is ours. <https://arxiv.org/abs/1603.05766>
- [S7] Reserve Bank of Australia RDP 2008-02, § 5, for the attribution of the uniform,
  independent PIT to Diebold et al. (1998) and of the inverse-normal transform to Berkowitz
  (2001); neither original was opened.
  <https://www.rba.gov.au/publications/rdp/2008/2008-02/eva-den-forecasts.html>
- [S8] Savran et al., "Pseudo-prospective evaluation of UCERF3-ETAS forecasts during the 2019
  Ridgecrest sequence" — USGS abstract page only.
  <https://www.usgs.gov/publications/pseudo-prospective-evaluation-ucerf3-etas-forecasts-during-2019-ridgecrest-sequence>
- [S9] Ramdas, Grünwald, Vovk & Shafer, "Game-theoretic statistics and safe anytime-valid
  inference" — abstract. <https://arxiv.org/abs/2210.01948>
- [S10] pyCSEP `csep/core/catalog_evaluations.py` — the `main` branch page, and the installed
  0.8.0 copy read directly.
  <https://github.com/SCECcode/pycsep/blob/main/csep/core/catalog_evaluations.py>
- [S11] R package `surveillance`, `pit()` reference page, for its citation of Czado, Gneiting &
  Held (2009); the paper was not opened.
  <https://surveillance.r-forge.r-project.org/pkgdown/reference/pit.html>

Not opened, and therefore not relied on: Rhoades et al. (2011); Savran et al. (2020) in full;
any paper on bootstrap failure under infinite variance; any source for a few-cluster method.
The literature notes supplied with the task were used as leads. Where this document repeats one
of their claims it has re-opened the source above, with one correction: arXiv 2103.11884 is by
Brehmer and co-authors.

## Appendix A — the SYNTHETIC toy

Run on 2026-12-24 with the standard library only, a few seconds each. **A toy: direct offspring
only, independent windows, invented rates. It checks the design's arithmetic. It says nothing
about any region or model.**

*Count law.* A window holds a Poisson number of roots with mean `ν·k`; each root draws a
magnitude excess from an exponential law with rate β truncated at 3.4 units and contributes a
Poisson number of target events with mean `K·exp(α·excess)`. α = 1.642 and β = 2.089 are the
Türkiye exponents quoted in the task. "Quiet": ν = 3, mean 0.9 per window at `k = 1`, variance
3.3 times the mean. "Active": ν = 30, mean 30, variance 8.5 times the mean. Reference
distributions are pools of 100 000 windows, standing in for `J → ∞`; ranks are winsorised as if
`J = 10 000`. 4 000 schedules of 55 windows per figure unless stated, so a figure near 0.05
carries a standard error of about 0.003.

| Check | Result |
|---|---|
| Poisson N-test rejects the true model, per window | quiet 0.050; active 0.416 |
| PIT-3 rejects the true model (bias, dispersion, window, any) | 0.017, 0.013, 0.003, 0.033 |
| PIT-3 rejects a Poisson reading of the true mean | 0.70 |
| PIT-3 rejects when the truth is `k` = 2, 0.5, 1.25 | 0.93, 0.54, 0.12 |
| Tie pair (forecasts at 0.5× and 1.756× the true mean, θ = 0): 95 % t-interval on window totals misses | quiet 0.095 (0.093 on one side); active 0.062 |
| Same, window bootstrap, 500 schedules × 500 resamples | quiet 0.108; active 0.050 |
| Forward test, baseline true, challenger 0.5× | 0.051 |
| Forward test, challenger (0.5×) true | 0.815 |
| Preference rule, `α_rev` = 0.20: baseline true / challenger true / worse challenger / tie | 0.018 / 0.690 / 0.036 / 0.053 |
| Preference rule, `α_rev` = 0.05, same four | 0.034 / 0.765 / 0.106 / 0.165 |
| Reverse-test power against the truth being the baseline, `α_rev` = 0.20, at 12 / 55 / 110 windows | 0.64 / 0.95 / 1.00 |

In this toy a challenger differs from the baseline only in its total, so the score difference
is a monotone function of the count and the forward test reduces to a one-sided pooled count
test. The preference figures apply R1 on the full schedule, R2 and R3. R4 is the last row, computed
separately; it passes at 55 windows and fails at 12. The leave-one-sequence-out and
seed-stability parts of the rule were not exercised: the toy has no sequences and each figure
used one seed.

The three scripts are `toy1.py`, `toy2.py` and `toy3.py` in
`/private/tmp/claude-501/s/974374025224/scratchpad/infer-design/`, a session directory that will
not outlast the session. Phase 2 of § 16 rebuilds these checks as Bed I under version control;
until then the table above is a record of a run, not a reproducible result.
