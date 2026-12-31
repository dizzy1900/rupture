# Inference under clustering — design

**Status: proposed with [ADR-0082](adr/0082-inference-under-clustering.md), which is not accepted.
No procedure described here has been applied to a real score.** Stage 1 of the build (§ 16) ran
ahead of acceptance and finished on 2026-12-25, on SYNTHETIC catalogues: no interval method and no
preference rule passed ([RELEASE_STATUS](../RELEASE_STATUS.md) § Inference calibration). Stage 2 finished on
2026-12-27, also SYNTHETIC: the rank tests held their level on dependent windows, one bound of two was not ruled out,
and support is out of reach at 110 windows too.
Written 2026-12-24 (UTC).

**The problem.** Rupture judges a forecast with tests that treat earthquakes as independent.
They are not: in the Türkiye schedule one 30-day window holds 160 of the 217 target events. Such a
test can reject a correct model and pass a wrong one, and an interval built the same way has not
been shown to cover what it claims to cover.

**What is proposed.**

1. **Consistency** (§ 4). Simulate many catalogues from the model itself, and ask where the observed
   count ranks among them. No Poisson assumption is made.
2. **Comparison** (§ 5). Report which forecast scores higher on this schedule, and whether the data
   reject either forecast's own law. Nothing more.
3. **No rule for "A is better than B" and no confidence interval for the information gain**, until a
   method passes a calibration test that a correct program can fail (§ 12).
4. **Published results keep their numbers** and gain a label saying what is suspended (§ 14).

**What it costs.** For now Rupture has no inferential way to say that one forecast beats another,
and at 55 windows even a correct model is not expected to earn a verdict of support (§§ 4, 11).

**What to do next.** Design stage 3 (§ 16): build the reference sets with the real simulator and check them. It
needs the owner's answer to § 19, item 1 (what doubled clustering means for a full ETAS law), and ADR-0077 and ADR-0080
accepted. Two results of stage 2 shape it. On a quiet 55-window schedule window counts
alone cannot reliably show a factor of two between totals, so no such method is to be proposed for one. And a rejection on a
schedule known to hold a very large earthquake is not evidence at its nominal rate.

Each stage is judged by its own frozen file, `experiments/_inference-calibration/2026-12-24-stage-1.yaml` and
`2026-12-26-stage-2.yaml`. Neither is judged again. Where a file and this page differ, the file governs its stage.

**What to read.** §§ 0, 11 and 19 give the choices, the limits and the open questions. §§ 3 to 7
and 12 are reference for whoever builds or checks the tests. § 16 is the build plan.

This is the design for Layer 2 of `docs/ROADMAP.md` § 10.1. For new work it replaces the Poisson
consistency tests read as verdicts (`docs/EVALUATION_PROTOCOL.md` § 4), and the paired T-test and
moving-block bootstrap read as inference (ADR-0040, ADR-0065). Every simulation figure is
**SYNTHETIC**: it comes from invented toy count models (Appendix A), was run to check the design's
arithmetic, and is not evidence about any model, region or published result.

## 0. The choices

| # | Question | Primary procedure | What it can support | What it cannot |
|---|---|---|---|---|
| 1 | Is a forecast consistent with the data? | **Three-component rank test**: rank each window's observed count in the model's own simulated count distribution, then pool the windows three ways (location of ranks, dispersion, single-window surprise) at a split α (§ 4) | "The issued law is rejected / not rejected, with this power against rate errors and against dispersion errors, and this sharpness" | Support for a law from a non-rejection that had no power against a wider or narrower law; any statement when the model declares no count law |
| 2 | Is forecast A better than baseline B? | **Ranking score** `T / W`, and a **score-difference rank test** of each forecast's law (§ 5.2). **No preference rule** (§ 5.3) | "A scores higher on this schedule"; "B's issued law is rejected by the score-difference statistic"; the same for A | "A is preferred to B" as an inferential statement; a confidence interval for the mean information gain — **none has been shown to hold its level on this data, and none is offered until one passes CAL-B** (§ 11) |
| 3 | What is the sampling unit? | The **window** is the unit of the test, the **sequence block** the unit of replication, the **region** the unit of external replication; the event is never a unit (§ 6) | From one sequence: a description, and a falsification of a law | From one sequence: anything about the next sequence |
| 4 | What power did the test have? | **History-conditional simulated power** against named alternatives that keep clusters intact: rate errors and dispersion errors (§ 7) | "Had the truth been this alternative on these histories, the test rejects with probability p" | Power over histories that did not occur; power over sequences as a sample |
| 5 | What about windows with no target event? | They are scored like any other: a count of zero in the count test, `-(Λ_A - Λ_B)` in the comparison, each with the score its tied rank interval gives it (§ 8) | Their exact share of the evidence | A magnitude or spatial verdict, which stays `null` |
| 6 | How are many tests handled? | Declared families, Bonferroni inside the consistency procedure, Holm across regions for separate claims, a partial-conjunction level for "two of three", one horizon per pooled statistic (§ 9) | A named window called a failure at a family-wise level | A count of unadjusted per-window rejections read as a rate |
| 7 | What does a model that supplies only a rate grid get? | It declares a **count law** (own simulator, Poisson, borrowed clusters, or none) and is reported accordingly (§ 10) | A ranking on its expected rates; a test of a baseline that has a simulator | A consistency verdict with no declared law; a spatial verdict under clustering |

One construction carries all seven rows: a **reference set** of catalogues simulated from the
law under test, and the **rank** of what was observed inside it (§ 3). A rank needs no moments,
so a rank test of a *law* is indifferent to whether the variance is finite. That is its
strength and its limit: it tests the whole law, so it can reject a law whose mean is exactly
right, and it says nothing direct about a mean.

## 1. What fails in the current machinery

Stated once, with what was checked and how. The capped case (a maximum magnitude, ADR-0080) and
the uncapped case are kept apart throughout, because they fail differently.

> **Note, 2026-12-31.** Wherever this document speaks of a cap or a maximum magnitude from ADR-0080: that ADR proposes a **taper** and
> rejects a maximum as the primary law. Every moment is finite under either, so the argument holds for both, but the numbers here were
> made with a hard maximum. The 8.46 of stage 2 is a stand-in, below the 1950 Assam earthquake (8.62). Accepting ADR-0080
> therefore does not by itself give stage 3 a law its simulator can draw. *Later the same day:* the simulator can draw the taper if asked
> ([ADR-0100](adr/0100-tapered-magnitudes-in-the-programs.md), proposed); what else stage 3 waits for is listed there.

- **Counts are not Poisson.** For the published Türkiye and Nepal fits the productivity exponent
  over the magnitude exponent gives a direct-offspring tail index `β/α` of 1.27 and 1.80
  (`docs/ETAS_BASELINE.md` parameter table: `α = a - ρ·γ`). Saichev, Helmstetter & Sornette
  derive that for a tail index below 2 the fertility has infinite variance and the total
  progeny a heavier tail still [S1]. *Uncapped*, a window count has no variance (on the whole plane; inside
  a region this holds, of the ten published refits, for Türkiye 2022 and 2023 only, corrected 2026-12-31,
  [ADR-0077](adr/0077-etas-expected-counts.md)). *Capped*, the
  variance is finite and every moment exists, and what remains is slow convergence: a count far
  more dispersed than a Poisson count with the same mean.
- **The per-window Poisson N-test is wrong in both directions at once.** SYNTHETIC, Appendix A:
  in a quiet toy (mean 0.9 per window, variance 3.3 times the mean) it rejects the *true* model
  in 5.0 % of windows, which looks calibrated only because a discrete test at so low a count
  is conservative enough to hide the over-dispersion; in an active toy (mean 30, variance 8.5
  times the mean) it rejects the true model in 42 %. The report
  `reports/protocol/consistency-power.md` gives its median
  power against a doubled rate as 0.106. A pass rate built from such a test carries little
  information either way.
- **The T-test's reference distribution is not established.** Brehmer et al. find its variance
  estimate mis-specified and recommend a Diebold–Mariano test on score differences aggregated
  over all cells; in their simulation with overlapping seven-day windows, 186 of 400 two-sided
  T-test p-values fell outside (0.05, 0.95), a rate of 0.465 against a nominal 0.10 [S2, appendix
  B.3]. That failure comes from their setting's dependence and is not a heavy-tail result. The
  Diebold–Mariano repair assumes a finite variance. Frederiksen, Matsui & Pedersen show that with
  infinite-variance loss differences its statistic has a non-Gaussian limit, and their Table 1
  gives its rejection rate of a true null at a nominal 5 % and `n = 1 000` as 35.2 % at tail
  index 1.3 and 11.1 % at 1.7 when the innovations are skewed, and between 4.9 % and 7.6 % when
  they are symmetric. They propose subsampling, described as valid whatever the tail; in the same
  table it rejects 15.3 % at index 1.3, skewed, and approaches 5 % as `n` grows [S3]. Their
  smallest `n` is 1 000, so none of this settles 55 windows. It shows where the risk lies: in
  skewed, heavy-tailed differences, which is what one dominant sequence produces.
- **No distribution-free repair exists for a mean, and a restricted one has to be checked.**
  Over the class of all distributions with a finite mean, a test of the mean that holds its
  level has no power; Romano's abstract states the Bahadur–Savage consequence as a t-test of
  size one at every sample size for most non-parametric models, and also a positive result:
  the rejection probability converges uniformly over a large family under a weak
  uniform-integrability-type condition [S4]. The argument for the negative half is short: move
  a fraction ε of the probability to a value of order 1/ε and the mean moves by any amount
  wanted, while a sample of `n` differs from the original with probability at most `nε`. So a
  t-interval, a bootstrap, a subsampler or a trimmed mean can be valid only on a *restricted*
  class, and whether 55 windows of this data sit inside it is an empirical question.
  SYNTHETIC, Appendix A, true mean difference exactly zero, 95 % t-interval on window score
  differences:

  | Toy bed | 55 windows | 110 windows |
  |---|---|---|
  | quiet (mean 0.9), capped | misses 9.7 % (9.3 points on one side) | 8.4 % |
  | active (mean 30, variance 3.3 × mean), capped | 5.1 % | 5.3 % |
  | active (mean 30, variance 8.5 × mean), capped | 6.2 % | not run |
  | quiet, **uncapped** | 30.6 % | 31.2 % |
  | active, **uncapped** | 38.2 % | 37.8 % |

  The capped active rows are inside the band a calibrated interval would have to meet. The
  capped quiet rows are not, and a window bootstrap did no better there (10.8 % quiet, 5.0 %
  active). The failure is real where windows are quiet and one sequence dominates, it is not
  universal, and with a cap it is a matter of degree.
- **The same argument binds any rule that prefers one forecast to another.** "A has the higher
  expected score" is a statement about a mean. A rule that announces it, has power, and is not
  tied to a declared class of laws must have an uncontrolled error somewhere. § 5.3 shows one
  such rule failing.
- **Sign, median and Wilcoxon statistics answer a different question.** In a window with no
  target event the score difference is `-(Λ_A - Λ_B)`, so the forecast with the smaller total
  wins every empty window. Most windows are empty. A statistic that counts wins rewards
  under-forecasting. A pooled *rank* statistic has a milder form of the same defect, which is
  what § 5.3 found.

What is *not* wrong: the Poisson log score of cell means remains a principled ranking of
expected rates whether or not counts are Poisson [S5]. The information gain keeps its place as
the ranking score. What it does not have, yet, is an interval shown to hold its level here.

## 2. Objects

- **Window** `w = 1..W`: `[t_w, t_w + h)` on origin time, `h` = 30 d, as
  `docs/EVALUATION_PROTOCOL.md` §§ 3 and 6 fix it. `H_w` is everything a forecaster may read at
  `t_w`.
- **Target catalogue** `C_w`: the events of the window that pass the protocol's target filter
  (§ 8 of the protocol). `n_w = |C_w|`.
- **Rate grid** of model `m`: `λ_m,w(c, b)`, the expected count in cell `c` and magnitude bin
  `b`; `Λ_m,w` is its sum. Grids used below are exact expected rates (ADR-0077; calculated, but
  off by up to about 0.3 % in a single cell, note of 2026-12-31) or carry a
  declared positive floor; a grid averaged from a finite number of continuations has spurious
  zero cells and is not admissible.
- **Law** of model `m` for window `w`: a probability distribution over catalogues of the window
  given `H_w`. A simulator defines one. A rate grid alone does not (§ 10).
- **Reference set** `R_m,w`: `J` catalogues drawn independently from the law of `m` for window
  `w`, each a full continuation of `H_w` — every generation, the background included, magnitudes
  capped by ADR-0080 (which proposes a taper, not a cap: note in § 1) — passed through the same
  target filter as `C_w`.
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
- **Rank interval.** The observation's rank among the `J + 1` values is tied over
  `(a_w, b_w)` with `a_w = L_w / (J + 1)` and `b_w = (L_w + E_w + 1) / (J + 1)`.
- **Seed-free scores (primary).** The mean and the mean square of a standard normal score over
  the rank interval:
  `z̄_w = [φ(Φ⁻¹(a_w)) - φ(Φ⁻¹(b_w))] / (b_w - a_w)` and
  `q̄_w = 1 + [Φ⁻¹(a_w)·φ(Φ⁻¹(a_w)) - Φ⁻¹(b_w)·φ(Φ⁻¹(b_w))] / (b_w - a_w)`,
  with the terms at 0 and 1 equal to zero. They are deterministic functions of the data and the
  reference set. Because `b_w - a_w ≥ 1/(J + 1)`, both are bounded with no winsorising: at
  `J = 10 000`, `|z̄_w| ≤ 3.96` and `q̄_w ≤ 15.7`; at `J = 999`, 3.37 and 11.4.
- **Randomised scores (fallback).** `u_w = a_w + V_w·(b_w - a_w)` with `V_w` uniform on (0, 1)
  from a recorded seed, winsorised to `[1/(J+1), J/(J+1)]`, and `z_w = Φ⁻¹(u_w)`. `z̄_w` and
  `q̄_w` are the averages of `z_w` and `z_w²` over `V_w`.

**What is exact, and what is not.** If the observed catalogue is a draw from the law that
produced the reference set, the `J + 1` values are exchangeable, the rank of the observed one
with ties broken at random is uniform on `1..J+1`, and `u_w` is exactly uniform on (0, 1).
Nothing in that sentence mentions a mean or a variance. This is the standard Monte Carlo test;
the derivation of the tie-broken form is ours. The seed-free scores give that exactness up in
exchange for removing the noise the randomisation adds to every tied window, which in a quiet
schedule is nearly every window. Whether the exchange is worth it is decided by calibration
(CAL-A), not here. SYNTHETIC, Appendix A: at 55 quiet windows the seed-free form had power 0.71
against a halved rate where the randomised form had 0.55, at the same total size (0.033).

**Why windows pool.** State the null as H0(m): *for every window, the issued law of `m` is the
conditional law of the window's catalogue given the past.* Then `u_w` is uniform given the past,
`u_1 .. u_{w-1}` are functions of the past, and so `u_1 .. u_W` are independent and uniform.
This is the classical property of one-step-ahead density forecasts, credited to Diebold, Gunther
& Tay, with the inverse-normal transform credited to Berkowitz [S7]. All the dependence between
windows — an aftershock sequence running across six of them — is carried by the conditioning.
It holds for non-overlapping windows of one horizon only. Under H0(m) the seed-free scores are
martingale differences with a known conditional variance; they are not independent in general,
because a window's law depends on the windows before it.

**Reference distribution of a pooled seed-free statistic.** A pooled statistic `Σ_w s_w` (with
`s_w` either `z̄_w` or `q̄_w - 1`) is referred to its **law-product reference**: `B_ref = 100 000`
schedules, each built by drawing one reference catalogue per window, independently across
windows, and scoring it exactly as the observation was scored, in the pooled set of `J + 1`
values of its window. P-values are `(1 + r)/(B_ref + 1)`. When windows are independent this is
the null distribution up to terms of order `1/J`. Under sequential dependence it is an
approximation: the realised laws are held fixed, where under H0(m) they would move with each
redraw. It is preferred to a normal reference because it carries the skewness of a sum
dominated by empty windows. SYNTHETIC, Appendix A, in a toy where a window's rate depends on
the previous window's count, at a nominal two-sided 0.0167 per component and a total of at most
0.05:

| Dependent toy, 55 windows | Location | Dispersion | Any component |
|---|---|---|---|
| quiet, law-product reference | 0.013 | 0.011 | 0.023 |
| quiet, stronger dependence, law-product | 0.012 | 0.013 | 0.021 |
| active (mean 6), law-product | 0.014 | 0.025 | 0.040 |
| the same three, normal reference: dispersion on its high side alone (nominal 0.0083) | — | 0.014, 0.017, 0.019 | 0.029, 0.026, 0.039 |

The totals hold. The dispersion component in the active toy sits 2.5 standard errors above its
nominal level here; a larger rerun gave 0.019 and does not repeat it (Appendix A, table 9). CAL-A
is the test that counts, on Bed T.

**What the null is, exactly.** H0(m) is about the forecast *as issued*: these parameters, this
cap, this history. A rejection may be the model class, the fit, the cap or the catalogue. Every
test here is conditional on the simulator and its fixed parameters. That is a statement about
this construction. Savran et al., whose catalogue-based tests it descends from, say in their
abstract only that accounting for uncertainty in the model parameters could improve test results
in future experiments [S8]. Parameter uncertainty is not in the reference set, and § 11 says what
that costs.

**Size of the reference set.** Every threshold below is a function of `J`, `W` and α, and is
computed from them, never copied from this page.

- Base size `J₀ = max(10 000, ⌈6W/α⌉)`. At `J₀ = 10 000` a rank-based tail probability of 0.025
  has a Monte Carlo standard error of 0.0016.
- **Extension for a window near the single-window threshold.** The threshold of § 4 is
  `τ = α/(3W)`, which is 0.000303 at `W = 55`. At `J = 10 000` only a window with *no* reference
  catalogue as extreme as the observation can reach it, so whether a window with a true tail
  probability near 10⁻⁴ is named would depend on the reference draw. Therefore any window whose
  base-stage `p_two ≤ 10τ` has its reference set extended to
  `J₁ = max(100 000, ⌈60W/α⌉)`, the first stage included, and the single-window decision is
  taken on the extended set, where at least nine reference catalogues may be as extreme. A
  window that was not extended cannot be named. This keeps the level: the windows named are a
  subset of those with `p_two ≤ τ` in the full `J₁` set. Under the null about `10α/3 ≈ 0.17`
  windows per schedule are extended, and they are the expensive ones.
- Reference sets supply ranks and quantiles only. **Means of counts or scores are never taken
  from them**: a simulated mean converges slowly under a heavy tail, and expected rates come from
  ADR-0077.

**Seeds.** Every random stream is derived from a hash: `SHA-256(blob hash of the pre-registration
file ‖ region ‖ issue time ‖ purpose)`, with `purpose` one of `reference`, `extension`, `pool`,
`power`, and, only if the randomised fallback is in use, `pit` and `stability`. A seed is
therefore fixed by a committed file before any target is read and cannot be chosen after the
fact. Naming a window does not depend on the `pit` stream; it does depend on the reference draw,
which is what the extension bounds. A pooled decision depends on the `pool` stream only through
Monte Carlo error, which is printed; a p-value within four of its standard errors of a threshold
has `B_ref` multiplied by ten. The pinned ETAS package draws from numpy's global legacy
generator, so reference sets are generated one window per process.

**Record.** A reference set is written once, as Parquet under `data/simulations/`, DVC-tracked,
with `synthetic: true` in its metadata and on every event, and with: simulator commit, parameter
snapshot hash, maximum magnitude, completeness magnitude, `J`, seed, the hash and the latest
origin time of the conditioning history, and for each event the catalogue index, `parent`,
`generation` and a derived `window_root_id` (the first ancestor born inside the window: a
background event, or a direct offspring of a pre-issue event). The pinned simulator's event
tables carry `parent`, `generation`, `gen_0_parent` and `is_background`, from which
`window_root_id` is derived; that the continuation's returned frame keeps all four is confirmed
in stage 3 of § 16 before anything depends on it. Lineage is what makes § 7 possible without a
second simulation.

## 4. Question 1 — consistency against the model's own count distribution

**Per window.** The statistic is the target count `n`. Record `L_w`, `E_w`, `p_lo`, `p_hi`,
`p_two`, `z̄_w`, `q̄_w`, the fraction of reference catalogues with no target event, the reference
quantiles 0.025 / 0.5 / 0.975, the exact expected count, and the **sharpness**: the width of the
central 95 % count range beside the width a Poisson law with the same mean would have. A
per-window `p_two` is a description. It becomes a verdict only through the third component.

**Per schedule — three components**, each tested at `α/3` with `α = 0.05`:

1. **Location of ranks.** `Z̄ = Σ_w z̄_w`, two-sided against its law-product reference. It is
   *not* a test of the total and is not labelled "bias". A law with exactly the right mean and
   too little clustering puts most windows below its own median and shifts `Z̄` down: SYNTHETIC,
   Appendix A, with the mean exact and one third of the roots at three times the yield, this
   component rejected on its low side in 9.4 % of quiet schedules against a nominal 0.8 %. The
   ratio of the observed total to the exact expected total is therefore printed beside it, and
   the direction is reported as "ranks low" or "ranks high", never as "fewer" or "more events
   than forecast".
2. **Dispersion.** `Q̄ = Σ_w (q̄_w - 1)`, two-sided against its law-product reference. High
   means the forecast distribution is too narrow, low means too wide.
3. **Single window.** Reject if any window has `p_two ≤ α/(3W)` on its extended reference set
   (§ 3). The windows that do are named.

The consistency verdict is `rejected` if any component rejects, with the component and side
recorded.

**If CAL-A fails for a component,** that component reverts to its randomised form —
`Z_N = W^(-1/2) Σ_w z_w` against `Φ⁻¹(1 - α/6) = 2.394`, or `Q_N = Σ_w z_w²` against χ² with `W`
degrees of freedom — with the seed-stability rule of CAL-G applied to it, and the report says
which form was used.

**Verdict vocabulary.**

- `rejected`.
- `not_rejected` — and power of at least 0.8 against **every** mandatory alternative of § 7: the
  immigrant rate doubled and halved, *and* the same mean with clustering halved and with
  clustering doubled. Only this verdict counts as support anywhere. **A schedule of 55 windows
  cannot earn it** (owner's decision, 2026-12-26). How that is applied is our reading: at 55 windows or
  fewer it is withheld by rule, whatever the powers. At any other length it is issued only once rows on
  Bed I *and* on Bed T, at that length and a comparable expected count per window, have shown that a true
  law usually earns it and a wrong one does not. None has.
- `not_rejected_low_power` — not rejected, with one or more of those powers below 0.8, each
  listed.
- `not_decidable` — no count law, fewer than 12 windows, or an inadmissible grid.

Every verdict is printed with all its power figures and with the schedule's median sharpness.

**Why the dispersion gate, and what it costs.** Without it a test of a law against its own spread
favours vague laws. SYNTHETIC, Appendix A, mean 6 per window, 55 windows: a forecast law with the
right mean and a variance 7.7 times the mean, against a truth at 3.2, has power 1.00 and 1.00
against a doubled and a halved rate, and is rejected in only 23 % of schedules (32 % in randomised
form). A gate on rate errors alone would record the rest as support. The cost of closing this is
that support becomes rare. In the same toy the *true* law has power 0.84 against a Poisson truth
and 0.38 against a doubled yield per root, but 0.14 against `half_clustered` and 0.09 against
`grouped_2`, the two alternatives the gate uses; in the quiet toy it has 0.72 against a halved rate
and 0.05 against either of those two. **At 55 windows, at every mean tried from 0.9 to 30 events,
the expected verdict for a correct law is `not_rejected_low_power`** (Appendix A, table 4). That is
intended. Fifty-five such windows do not distinguish a law from one with half or twice its
clustering, and the vocabulary now says so instead of rounding it up to support. § 15 states what this
does to the promotion rule.

**What changed on 2026-12-26.** The paragraph above describes the gate stage 1 was judged by, whose
fourth alternative was `grouped_2`. That is a much smaller change than doubled clustering (§ 7), so the
gate was harder to pass than was meant. The owner replaced it by doubled clustering. This does not put
support within reach: in stage 1 (SYNTHETIC, `J₀`) a true law had power 0.13 to 0.36 against doubled
yield and 0.07 to 0.27 against `half_clustered` at 55 windows, 0.20 to 0.57 and 0.12 to 0.57 at 110, and
0.8 is needed against both. Those figures are for means of 0.9 and 6 events a window; 30 was not run.
Hence the rule above. **110 windows are not enough either, even at 30 events a window** (stage 2, row GATE-110,
SYNTHETIC). The true law earned the verdict in none of 2 000 schedules at either exponent set. Against
`half_clustered` the power is 0.73 (Türkiye) and 0.26 (Nepal). Against doubled clustering, the owner's choice, it is
0.84 and 0.63, so that alternative alone would let Türkiye through and not Nepal. Longer schedules cannot be tested yet: `scoring/rank.py`
overflows, with an error, from about 130 windows at their `J₀` (by arithmetic).

**Magnitude and space.** Secondary, reported per window and pooled by the location statistic
only. Magnitude: pyCSEP's `resampled_magnitude_test` or `MLL_magnitude_test` (§ 13), not
`magnitude_test`, whose statistic moves with the count. Space: pyCSEP's spatial statistic
computed against the exact rate grid rather than the mean of the reference catalogues, so that
the observed catalogue and every reference catalogue pass through an identical function; a
result pyCSEP would label `undersampled` is `not_decidable`, never a pass. Neither enters a
verdict unless a pre-registration says so, and then Holm applies over the tests named (§ 9).
The pseudo-likelihood test contains the count and is reported without a verdict.

## 5. Question 2 — comparing two forecasts

### 5.1 The estimand, and what is not offered

The quantity of interest is `θ`, the expected score difference per window under the true
process. Its point estimate is `T / W`. **No interval and no p-value for `θ` is offered**, in
any region, until a method passes CAL-B (§ 12) on beds with this schedule's length and
concentration. That is a statement about what has been shown, not about what is possible: with
a maximum magnitude the variance is finite, the t-interval held its level in the active toy,
and CAL-B is written so that the t-interval, the moving-block interval, Diebold–Mariano and
subsampling can each be adopted on the merits. Until then the slot that holds `ig_lower` and
`ig_upper` today holds `null` and the reason, and the report carries descriptions that claim no
coverage:

- the share of `|T|` contributed by the largest window and by the largest sequence block;
- Kish's effective number of windows, as `scoring/blocks.py` computes it;
- the leave-one-sequence-out range of `T / W` (§ 6);
- the moving-block figures of ADR-0065, relabelled a **resampling range**, not an interval.

**After stage 1.** All eight candidates failed CAL-B (SYNTHETIC), so the paragraph above stands. All
eight missed too often in quiet cells. None failed for being too wide, so the owner's decision that a
wide interval is acceptable if labelled *conservative* rescues none of them, and none is run again.

The failures had a direction. When the challenger forecasts more than the baseline, one unseen large
cluster would raise the gain, so an upper limit is unsafe and a lower limit is not. Stage 2 therefore
judged two **one-sided** bounds. **`INT-TS` failed and is not adopted. `INT-BET` is not ruled out.**

- `INT-TS`: the t bound, printed only on the side an unseen cluster cannot reach. The other end is open
  and is printed as open. Its method and its side were chosen after reading stage 1, so only the fresh
  run can count for it.
- `INT-BET`: a betting bound on the baseline's scale. What it bounds is the *largest* ratio, over the
  windows, of the true expected count to the baseline's. For that, its level follows from Markov's
  inequality under any clustering, tail or dependence. It bounds `θ` only if the truth is the baseline's
  forecast at one common scale; if the baseline misses one sequence it can overstate `θ` by any amount.
  The derivation is ours.

A bound on `θ` needs a challenger whose rate is one factor times the baseline's in every cell of a
window, never below 1 (or, for `INT-TS`, never above 1), by construction and declared before any target
is read. The factor may differ between windows. A challenger that moves rate from place to place gets
neither, and no bound here can favour a challenger that forecasts less than the baseline. `INT-TS` is
judged by whether it covers the true `θ`, for the tied pair and for five others in which `θ` varies
between windows, because a pair tied in every window hides the case where a large count makes the
standard error *smaller*. Six pairs are examples, not a proof. That is where it failed: with a ratio that
varies, on the concentrated bed, it missed in up to 4.84 % of schedules against a limit of 3.1 %.

`INT-BET` missed in at most 0.28 % of schedules and is called *conservative*. On quiet, concentrated and Bed T
schedules it would show a factor of two in only 5 to 21 % of cases, so there it is *uninformative*. Read as a
bound on `θ` it was wrong in up to 32 % of schedules when the baseline was too high in busy windows.

A bound that holds its level is printed with its lowest and highest measured miss rate and an upper
bound for its worst cell. It is called *conservative* only if every judged cell is clearly below nominal,
and *uninformative at a factor of two* where it would seldom detect one. Even adopted, a bound is worded
as a bound: it is not a preference rule (§ 5.3).

Stage 2 first asks whether the task is possible (row `CEIL-I`): how often the best conceivable test,
told both laws exactly, could show from window counts alone that the better forecast is better. Where that
row does not close the question, it is no evidence that a valid method exists. **On the quiet bed it closed
it**, at both exponent sets and in both directions: 38 to 62 % at best, where 80 % was asked, with the clustering
known exactly. So no later file proposes a method that reads window counts alone, for forecasts that differ
in total on such schedules. An error of about 3.2 times too high is not excluded.

### 5.2 The score-difference rank test

A test that is valid whatever the tail must take its reference distribution from a law, not from
the sample. The baseline has one.

**Test of B's law.** For each window compute `x_w = D_w(C_w)` and `x_w,j = D_w(C*_w,j)` over
B's reference set, with both grids held as issued for that window. Take the seed-free score
`z̄_w` of § 3 and pool `Z̄_D = Σ_w z̄_w` against its law-product reference, one-sided on the high
side, at the level § 9 assigns (0.05 for a single pre-registered claim).

Under H0(B) the randomised form of this has size exactly α for any tail and any dependence, by
§ 3; the seed-free form has it to the accuracy CAL-A measures. It needs no forecast re-issued on
a simulated history, because each window is conditioned on the history that occurred. It uses
B's reference set, which § 4 already requires. And no single window can carry it: one window
contributes at most 3.96 at `J = 10 000`, against a threshold of roughly 11 to 12 at `W = 55`.

**What a rejection means, and the only wording allowed.** "B's issued law is rejected by the
score-difference statistic." It is a rejection of a law. It is **not** reported as "in the
direction of A", and it does not mean `θ > 0`. When the challenger differs from the baseline
mainly in its total, `D_w` is a monotone function of the count and this is a one-sided location
test of B's ranks, which § 4 shows can reject a law whose mean is exactly right. Two forecasts
that err in opposite directions can also tie on expected score while each is rejected by the
other's statistic.

**Test of A's law.** The same construction with the roles exchanged, from **A's declared count
law** (§ 10), at the same level. Reported the same way.

**Outcomes.** A two-by-two description and nothing more: `B_law_rejected` or not, `A_law_rejected`
or not, each with its p-value, its power on the path of § 7 and the count law it used. With
`T / W`, its concentration figures and the leave-one-sequence-out range, that is the whole
comparison record.

### 5.3 No preference rule is adopted

An obvious rule would say "A is preferred to B" when the gain is positive (R1), the test of B
rejects at 0.05 (R2) and the test of A does not reject at 0.20 (R3). An earlier draft of this
design proposed it, with further gates. **It is withdrawn.** It stays defined here because
positive control PC-3 runs it, and because the way it fails is worth knowing.

*The defect.* The rule infers a statement about a mean from the location of ranks. If the
baseline's mean is right and the truth is more clustered than the baseline's law, most windows
hold fewer events than the baseline's median, the pooled rank statistic goes negative, the
baseline is rejected, and any challenger with a smaller total is not. This is the defect § 1
holds against sign tests, in a milder form.

*SYNTHETIC evidence, Appendix A.* Baseline mean exactly right; challenger at 0.79 times the
baseline, strictly worse on expected score; truth with the baseline's mean and different
clustering. Share of schedules in which the challenger was preferred under the seed-free
analogue of R1 to R3, 1 000 schedules per cell:

| Truth (same mean as the baseline) | mean 0.9, W = 55 | mean 6, W = 55 | mean 3, W = 110 |
|---|---|---|---|
| the baseline's own law | 0.041 | 0.040 | 0.021 |
| half the roots, twice the yield | 0.142 | 0.134 | 0.156 |
| one third the roots, three times the yield | 0.253 | 0.222 | 0.262 |
| one fifth the roots, five times the yield | 0.394 | 0.278 | 0.330 |
| productivity exponent 1.95 in place of 1.642 | 0.136 | 0.170 | 0.176 |
| cap 1.5 magnitude units higher | 0.105 | 0.179 | 0.184 |
| twice the roots, half the yield | 0.014 | 0.002 | 0.002 |

A second failure needs no wrong tail. With the clustering exactly right and both forecasts wrong,
in the quiet toy at 55 windows, the same rule preferred the worse forecast in up to 18.4 % of
schedules (baseline 1.26 times too high, challenger 0.71 times).

*What follows.* Until a preference rule passes CAL-C (b) and CAL-D, the words "preferred",
"better than" and "beats", read as inference, are not used of any pair of forecasts. "Scores
higher on this schedule" remains available as a description of `T / W`.

### 5.4 The candidate that calibration will judge

A preference claim can have a controlled error only inside a declared class of laws. The
candidate makes the class explicit and inverts tests over it. It is **not adopted**; it is what
CAL-C and CAL-D will be run on.

**Family.** `Φ(B) = { (k, d) }`: the baseline's law for each window with its immigrant intensity
multiplied by one common factor `k` (§ 7), `k` on a geometric grid from 0.2 to 5 with ratio
`10^(1/20) ≈ 1.122`, crossed with a pre-registered set `𝒟` of clusterings at the same mean
(§ 7): as issued, half clustered, Poisson, immigrants in groups of two and of three, and any
re-simulated member the pre-registration names.

**Retained scales.** Each member `(k, d)` is tested with the three-component count test of § 4
against its own reference distribution, at level `α_F`. `K = { k : some d ∈ 𝒟 is not rejected }`.

**Decision.** With `a_w = Σ_cells λ_B,w·log(λ_A,w / λ_B,w)` and `c_w = Λ_A,w - Λ_B,w` from exact
rates, a truth with the baseline's shape at scale `k` has `θ(k) = (1/W) Σ_w (k·a_w - c_w)`.

- `A_preferred_in_family` if `θ(k) > 0` for every `k ∈ K`;
- `B_preferred_in_family` if `θ(k) < 0` for every `k ∈ K`;
- `not_distinguished` otherwise;
- `family_rejected` if `K` is empty: no law of the family fits, and nothing is inferred;
- `not_decidable` if `K` reaches an end of the grid, or if the pre-registration claims a
  *spatial* advantage for A, because the family fixes B's shape. A shape dimension is a later
  extension with its own calibration row.

**Guarantee, and its edge.** If the truth is a member `(k₀, d₀)` of the family, with the baseline's
shape, `k₀` is retained with probability at least `1 - α_F` (to the accuracy with which the member
test holds its level, which CAL-A measures), so a wrong preference has probability at most `α_F`.
This is test inversion and the derivation is ours. It needs no reverse test, no power gate and no
seed rule. It says nothing when the truth is outside the family, and the by-product `{ θ(k) : k ∈ K
}` is a confidence set for `θ` *conditional on the family* and is never printed without those
words.

**First SYNTHETIC runs, Appendix A**, `α_F = 0.05`, 1 000 schedules per cell (400 where marked).
They used 21 scales from 0.316 to 3.16, centred on 1, and did not apply the end-of-grid rule.

| Check | Result |
|---|---|
| Tail right, both forecasts wrong, 10 cells, quiet, W = 55: worse forecast preferred | at most 0.001 in every cell (withdrawn rule: up to 0.184) |
| The same grid, mean 6, W = 55 | at most 0.003 |
| Truth outside the family, baseline mean exact, challenger 0.79 ×: two / three / five times the yield; exponent 1.95; cap +1.5. Mean 6, W = 55 (400 schedules) | 0.025 / 0.090 / 0.188; 0.037; 0.025 |
| The same, mean 3, W = 110 | 0.017 / 0.087 / 0.204; 0.027; 0.020 |
| The same, mean 0.9, W = 55 | 0.007 / 0.028 / 0.083; 0.005; 0.003 |
| With two re-simulated members added (two and three times the yield), mean 6, W = 55 | 0.002 / 0.013 / 0.120; 0.002; 0.000 |
| The same, mean 3, W = 110 | 0.001 / 0.008 / 0.141; 0.003; 0.005 |
| Power: truth is the challenger exactly, baseline at 2.0 / 1.41 / 0.63 / 0.50 times the truth. Mean 6, W = 55 | 0.995 / 0.44 / 0.50 / 0.88; with the two extra members 0.93 / 0.07 / 0.52 / 0.89 |
| The same, quiet, W = 55 | 0.29 / 0.03 / 0.11 / 0.26; with the two extra members 0.09 / 0.01 / 0.10 / 0.25 |

Read plainly: inside the family the error is controlled, as the argument says it must be. One
step outside it is not: a truth with five times the yield defeats both families tried, and
three times the yield defeats the smaller one. Widening the family buys control at the points
added and costs power, steeply in quiet schedules. **On these runs the candidate would fail
CAL-D as CAL-D is written.** That is the expected outcome of stage 1 and the design is built to
survive it: § 5.2 and § 5.3 need no preference rule.

**Outcome.** It passed CAL-C (b) and failed CAL-D in stage 1, at worst naming the worse forecast in
34.7 % of schedules (SYNTHETIC). It is not adopted and is not carried to Bed T. Stage 2 has no
preference candidate.

### 5.5 A companion, not a decision

Where both laws give a closed-form predictive probability for the window's catalogue — a
declared-Poisson grid, or a point-process law through the recorded-event score of ADR-0078 — the
product over windows of `p_A / p_B` is a test martingale under H0(B): it starts at one and is
valid at any stopping time [S9]. It is the only statistic here that stays valid when a schedule
is extended after looking, so it is the monitoring statistic for prospective experiments. It is
unbounded in a single window, so it is printed with its largest single-window factor and decides
nothing in this version.

### 5.6 Added 2026-12-31: forecasts that differ in where they put events

SYNTHETIC, proposed with [ADR-0099](adr/0099-judging-spatial-comparisons.md), judged by `experiments/_inference-calibration/2026-12-31-spatial-v2.yaml`. For
ETAS-I against ETAS as fitted for Nepal, and if each cluster is one place drawn from the forecast map, no test of the places of target events reaches power 0.8 at 55 or 110 windows
on quiet, six-a-window or concentrated schedules. By the frozen rule no later file proposes one there. The assumption is only roughly true; counting every event as independent leads to
the same answer. A vote per new cluster fails: the events that start a window's clusters do not follow
the window's average map. A vote per window is not ruled out at 55 windows. It is weak, says nothing about `θ`, and is not adopted.

## 6. Question 3 — the sampling unit

- **The event is never a unit.** Events inside a sequence are one another's consequences.
- **The window is the unit of the test.** It is what is issued, and § 3 makes window ranks
  independent *under the law being tested*. That independence is a property of the null, not of
  the Earth.
- **The sequence block is the unit of replication.** Whether a finding would recur is a question
  about sequences, and a schedule contains very few.
- **The region is the unit of external replication.** There are three. Nothing is inferred
  *across* regions; "two of three" is a replication rule with its own level (§ 9).

**Sequence block — definition.** An *anchor* is a target-catalogue earthquake with magnitude at
least the region's target threshold plus 2.0 (pre-registered per region). A block is the window
containing an anchor and the five windows after it (180 days), truncated at the schedule's end;
overlapping blocks merge; an anchor in the 180 days before the first issue time makes the
opening windows it reaches a block. `K_seq` is the number of blocks; windows in no block are
background. The rule reads the target catalogue and nothing else. Block lengths of 3 and 12
windows are reported as sensitivity and decide nothing.

The definition is a convention. It was fixed here without evaluating it against any score, but
not in ignorance: the documents on this branch already say which windows hold the large
sequences. `K_seq` has not been computed for any region.

**What one sequence licenses (`K_seq = 1`).**

- A description: the gain on that block, on the background windows, and their difference.
- A falsification. One observation far in the tail of a predictive distribution is valid
  evidence against that distribution, and the tests of §§ 4 and 5.2 are valid at any `K_seq`.
- Not: any statement about expected gain in the next sequence; any interval; the words "in
  general" or "in this region" without the schedule named.

**Scope words.** A result is always "on this schedule (`K_seq` sequence blocks)". The unqualified
regional form needs `K_seq ≥ 5`. That number is a declared convention, not a theorem: below it
the leave-one-sequence-out range is the only replication there is, and it is a description.

## 7. Question 4 — power and the minimum detectable effect

`(z_α + z_β) × standard error` is not used wherever the standard error came from a t-interval or
a bootstrap width that has not passed CAL-B. Power is simulated under the same assumptions as
the test.

**Cluster-preserving rate alternatives.** Given `H_w`, the window's catalogue under an ETAS-type
law is a Poisson cluster process: immigrants (background events and direct offspring of
pre-issue events) arrive as a Poisson process, and each founds an independent cascade. Expected
rates are linear in the immigrant intensity. So the law "immigrant intensity times `k`" has
exactly `k` times the expected rate in every cell with clusters intact, and a draw from it is
built from the stored reference set alone: the union of `⌊k⌋` distinct reference catalogues and
one more thinned by keeping each `window_root_id` cluster with probability `k - ⌊k⌋`. Derived
catalogues are built from disjoint groups, so `J' = ⌊J / ⌈k⌉⌋` of them are independent, and
`J' ≥ 2 000` is required. At `J = 10 000` that allows `k ≤ 5`. The grid is therefore
**{1.1, 1.25, 1.5, 2, 3, 5} and their reciprocals**; a factor of ten is not computed, and the
report says so. The derivation is ours and IMP-7 checks it.

**Dispersion alternatives, at the same mean.** Each is built from the stored reference set and
the exact expected count `Λ` (ADR-0077):

| Name | Construction | What it stands for |
|---|---|---|
| `poisson_same_mean` | a Poisson count with mean `Λ` (count statistic only) | clusters absent |
| `half_clustered` | a reference catalogue thinned by cluster with probability ½, plus an independent Poisson count with mean `Λ/2` (count statistic only) | clustering halved |
| `doubled_clustering` | not built from stored catalogues; see below | clustering doubled (in the gate since 2026-12-26) |
| `grouped_c`, `c` = 2, 3 | immigrants arrive in groups: draw `c × Poisson(M/c)` whole root clusters without replacement from the pooled clusters of a disjoint block of reference catalogues, `M` the exact expected number of immigrants | clustering raised |

`M` is the mean of a Poisson count, so it is light-tailed; it is taken from ADR-0077 where that
provides it and otherwise from the pooled number of roots, which is the one simulated mean this
design permits.

**`grouped_2` is not doubled clustering.** For independent clusters of size `Y`, a window count has
variance-to-mean ratio `F = E[Y²]/E[Y]`, and grouping in `c`s raises it only to `F + (c - 1)·E[Y]`.
In the toy that is 3.25 to 3.55, where doubling the yield gives 5.5. As a rise in clustering, the
excess over 1, that is 13 % at the Türkiye exponents and 37 % at Nepal's. After a mainshock, when
thousands of immigrants are direct aftershocks, the change is weaker still. It was the gate's fourth
alternative in stage 1. Since 2026-12-26 it is reported and gates nothing.

**`doubled_clustering`** is the owner's replacement. "Clustering" here means the excess of the
variance-to-mean ratio over 1. On Bed I it is half the roots with twice the yield, which doubles the
excess exactly. A full ETAS law has no such exact counterpart, because offspring have offspring:
doubling every event's productivity multiplies the excess of a window with background only by about 22
at the published Türkiye constants and 16 at Nepal's (closed form, maximum magnitude 8.46). The proposed
definition there is by effect: multiply the productivity of every event inside the window by one factor
per fit, chosen so that the excess of a window with background only doubles (1.2387 and 1.2853 at those
constants), and rescale the immigrants of each window to keep its expected count exact. This is
**proposed and untested**, no row of stage 2 uses it, and the owner has not confirmed it (§ 19, item 1).
It needs its own simulated reference sets.

**History-conditional power.** For an alternative law `P1`, draw for each window one catalogue
from `P1` given the *realised* `H_w`, rank it in the tested law's reference set (excluding the
catalogues it was built from), form the schedule statistic, and repeat 2 000 times. Power is the
rejection fraction, printed with its standard error. It answers: on the histories that occurred,
had each window been drawn from `P1`, how often would this test have rejected? It is not power
over histories that did not occur, and every figure carries the label.

**Mandatory figures.**

- Consistency (§ 4): power at `k = 2` and `k = 0.5`; against `half_clustered` and
  `doubled_clustering` (`grouped_2` until 2026-12-26, and in stage 1); and, reported without a gate,
  against `poisson_same_mean`, `grouped_2` and `grouped_3`. Until CAL-F has been run, every power
  figure is printed as "conditional; not calibrated against full-schedule power". Also the smallest
  `k > 1` and largest `k < 1` on the grid with power ≥ 0.8.
- Comparison (§ 5.2): the geometric path `k_w(ε) = (Λ_A,w / Λ_B,w)^ε`, which is positive for
  every ε. At `ε = 0` the truth is B; at `ε = 1` the truth has A's total in every window with
  B's shape. Report the power of the test of B's law on `ε ∈ {0.1, …, 1.0, 1.5, 2}`, limited to
  values at which every `k_w` lies in `[0.2, 5]`; a value outside is reported as "not available
  at this `J`" with the windows that exclude it. The **minimum detectable effect** is the
  smallest ε with power ≥ 0.8, quoted also as `θ(ε)` in nats per window from exact rates. If
  power at `ε = 1` is below 0.8 the entry reads "not attained: this schedule could not have
  shown the challenger's totals to be right", and that sentence is the bound a null result
  carries.

These are the values `Scorer.power` and `Scorer.minimum_detectable_effect` return for the two
new scorers, which ADR-0055 makes mandatory. "Not attained" and "not available", each with its
reason, are legal values; a missing one is not.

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
- **Pooling.** An empty window's rank interval is `(0, P_model(n = 0))` and its seed-free score
  is the mean normal score over that interval: a fixed, slightly negative number that needs no
  random draw. It contributes its exact share, which is small, and never zero.
- **Comparison.** `D_w = -(Λ_A,w - Λ_B,w)`. Every window enters `T` and the score-difference
  test, as every cell enters the aggregated score of [S2]. A per-event statistic has no place to
  put an empty window, which is one reason it is no longer the headline.
- **Magnitude and space.** Undefined with no event: `passed = null`, as protocol § 5 already
  rules. Unchanged.

## 9. Question 6 — multiple tests

| Family | Members | Control |
|---|---|---|
| Inside one consistency verdict | location of ranks, dispersion, single window | Bonferroni, `α/3` each (§ 4) |
| Naming a window a failure | the `W` windows of one region, model and statistic | `p_two ≤ α/(3W)` on the extended reference set; unadjusted per-window p-values are printed as descriptions and their count is not a rate |
| Statistics in one verdict | count always; magnitude and space only if pre-registered | Holm over those named |
| Separate per-region claims | the regions named in the pre-registration, each claim published on its own | Holm on the regional p-values |
| "In at least two of three regions" | three regional p-values | **partial conjunction**: the second-smallest regional p-value must be at most `α/2`. Not an intersection rule; see below |
| Horizons | 1 d, 7 d, 30 d, 365 d issued at the same times | one horizon per pooled statistic; overlapping windows are one observation and are never pooled |
| Ladders (magnitude × horizon rungs) | every rung issued | one pre-registered primary rung, or Bonferroni over all rungs |
| Schedule length | `W` | fixed in the pre-registration; extending after looking invalidates § 4 and § 5.2, and only § 5.5 survives it |
| Sensitivity runs | block lengths, leave-one-out, seeds where the fallback is in use | not tests; they may remove a claim and never add one |

**Two of three.** This is not an intersection rule, and it needs an adjusted level. If a claim is
truly right in one region, a false "two of three" needs only one false rejection in the other two:
`1 - 0.95² = 9.75 %` at a per-region level of 5 %. The claim "true in at least two regions" is
false exactly when at most one region is truly non-null; then two p-values at or below `t` require
at least one true-null p-value at or below `t`, which has probability at most `2t` in the worst
arrangement (two true nulls and one certain rejection), and at most `1.5t` when all three are null.
Hence `t = α/2`. The derivation is ours. The alternative that needs no adjustment is to require all
three regions.

**Which level governs a published statement.** Always the adjusted one. The unadjusted 0.05 of
§ 5.2 applies only to a pre-registration with one region and one claim. A pre-registration that
names three regions and publishes each region's result as its own claim uses Holm. One that
publishes a single "two of three" claim uses `α/2` on the second-smallest p-value. It states
which in advance and cannot use both.

## 10. Question 7 — models that supply only a rate grid

A rate grid states means. Consistency is a statement about a distribution. The gap is closed by
a declaration, in the pre-registration, of one **count law**:

| Count law | The reference set is | What is decidable |
|---|---|---|
| `own_simulator` | the model's own catalogues, `J` per window | everything in §§ 4 and 5.2 |
| `poisson` | independent Poisson counts on the grid | everything, about that law. In a clustered region expect a rejection: as a distribution the law is wrong, and the report says so in those words |
| `borrowed_cluster:<baseline>` | the baseline's reference set with immigrant intensity scaled window by window to the model's total (§ 7), within `[0.2, 5]` | the count test and the test of the model's law, labelled "this model's totals with the baseline's clustering". Nothing about its spatial or magnitude shape |
| `none` | — | consistency `not_decidable`. The model is still ranked on `T / W`, and the test of a baseline that has a simulator is still run and reported |

No count law is inferred, defaulted or fitted on behalf of a model. A pooled grid such as a
log-linear ensemble has no simulator, so its authors choose between `poisson`,
`borrowed_cluster` and `none`, before scoring.

**Reporting row for any model.** `T / W` and `T / N`; concentration (largest window, largest
block, Kish); leave-one-sequence-out range; the two law-level test results of § 5.2 or the
reason one is missing; power and minimum detectable effect; the count law in words; sharpness;
and the legacy pyCSEP columns of § 13, headed as such.

## 11. Questions with no answer on this data yet

Said plainly, so that a missing number is read as a finding and not as an omission. "No answer
yet" and "no answer possible" are different and are marked.

1. **A confidence interval for the mean information gain** in Türkiye or Nepal. *Not shown, not
   impossible.* No interval has been shown to hold its level at 55 windows with one window
   holding most of the targets; with a cap the obstacle is slow convergence, and CAL-B can
   admit a method. Stage 1 admitted none of eight. Of stage 2's two one-sided bounds one failed; the other
   is not ruled out, and says little on schedules this quiet (§ 5.1).
2. **Which of two forecasts is better in expectation.** *No rule yet* (§ 5.3). A rule tied to a
   declared family is specified and has not passed (§ 5.4). A rule valid over all laws cannot
   exist (§ 1).
3. **Whether a challenger will beat ETAS on the next large sequence.** `K_seq` is too small in
   every region. The design can reject a law. It cannot generalise from one sequence.
4. **Support for any law on a 55-window schedule.** *Cannot be earned at this length*, by rule since
   2026-12-26 (§ 4). The SYNTHETIC evidence behind the rule: at means of 0.9 to 30 events per window a
   correct law reads `not_rejected_low_power`.
5. **A spatial consistency verdict for a grid-only model under clustering.** There is no
   clustered spatial law to test it against.
6. **Consistency of a model with no declared count law.** Undecidable by construction.
7. **Anything unconditional on the fitted parameters.** Every reference set fixes them. Until
   refits can be resampled, each rejection reads "of the forecast as issued".
8. **Anything in California at six windows.** Below 12 windows every schedule-level outcome is
   `not_decidable`.
9. **An error rate for the per-window T- and W-test tallies.** They have none, and nothing here
   repairs them. A model that saved no per-event terms cannot enter § 5 until its schedule is
   re-run.
10. **Power over sequences, and unconditional power.** Power here is conditional on the
    histories that occurred and on the alternative named. CAL-F measures how far that is from
    full-schedule power on a synthetic bed. On real data only the conditional figure exists.

## 12. Calibration: what must pass before any real score is read

All of it is SYNTHETIC and labelled so in every output. None of it reads a target catalogue.
The procedures of §§ 4, 5 and 7 are not run on real windows until every blocking row below
passes and the result file is committed.

**This section is the plan stage 1 was cut from.** For stage 2, `experiments/_inference-calibration/2026-12-26-stage-2.yaml`
governs. It changes the following, and its reasons are in the file.

| Subject | Below, and in stage 1 | Stage 2 |
|---|---|---|
| Intervals (CAL-B) | miss rate in [0.0354, 0.0646], neither side above 0.040; eight methods | no lower limit; two new one-sided bounds, nominal 0.025, at most 310 misses in 10 000 schedules (Bed I) and 139 in 4 000 (Bed T), a looser mark than three standard errors because there are 96 cells and no re-run; clustering halved, doubled and with a higher cap as well as right; `INT-TS` also on five pairs that do not tie, where expected counts vary |
| Before any interval | — | `CEIL-I`: the best power any method that reads window counts could have |
| Support gate (CAL-E) | `grouped_2`; passed only because the verdict was never issued | `doubled_yield`; run only on Bed I at 110 windows and 30 events a window. A true law must first earn the verdict in half of the schedules, with an undecided band. Laws with half and twice the yield are reported and not judged, because they pass that gate by construction |
| Single-window component (IMP-2) | ≤ 0.044 in the production run of 200 | at most 90 of 4 000 (0.0225), judged in `IMP-RANK` |
| Bed T reference sets | `J = 999`, plus 200 schedules at `J₀` | `J₀` throughout, 4 000 schedules, 55 windows only |
| Bed T maximum magnitude | the protocol's top bin edge until ADR-0080 is merged | 8.46, the one hard maximum ADR-0080 lists; a stand-in |
| Bed T `aftershock` variant | large event 15 days before the first issue | 0.05 days before it, so that the first window is busy |
| Schedules one sequence dominates | not measured | `DOM-T`: how often a true law is rejected on schedules that hold an event 3.2 units above the target threshold. Chosen by magnitude, because choosing by counts would choose on the test statistics |
| Positive controls | a control's bed judges no candidate | `PC-1` and the new `PC-5` read schedules that also judge one; no decision depends on whether a control fires |
| CAL-C, CAL-D, CAL-E and CAL-F on Bed T; IMP-7 | planned | not run: no preference candidate, no gate at 55 windows; IMP-7 moves to stage 3 |

Bed T's altered-parameter truths are not used either. As written below, one of them does not exist: at
the published Türkiye constants a branching ratio raised by 0.15 passes 1, and there is then no
stationary rate to hold.

**Frozen first.** The beds, their cells, the seed rule, every replicate count and every
threshold below are written to one committed file before any calibration code is run, and the
gate checks by git ancestry (ADR-0056) that the file precedes the result. A bed is never
changed after a run. A different bed is a new dated file, and both results are kept.

**Beds.**

- **Bed I** (independent windows, exact count laws): a compound-Poisson count law — a Poisson
  number of roots, each with a truncated-exponential magnitude excess and a Poisson yield
  growing exponentially in it — at the published Türkiye and Nepal exponents, capped. Totals per
  window 0.9, 3, 6 and 30; `W` = 55 and 110; and a **concentrated** variant of 55 windows in
  which 49 have mean 0.9 and six consecutive windows have means 60, 20, 10, 6, 4 and 3, a
  stand-in for a schedule in which one sequence holds most of the targets. Count laws are
  computed exactly by recursion, so `J` is a free parameter here: every row is run with
  reference sets of `J = 999` and of `J = 10 000` drawn from the exact law.
- **Bed I-U**: Bed I with the cap removed, sampled, since an uncapped law has no finite
  recursion. Used for positive controls only, never to judge a candidate, because the
  production setting is capped.
- **Bed T** (temporal ETAS, full sequential dependence): a self-exciting process in time and
  magnitude with every generation simulated, at the published 2022 Türkiye and Nepal parameters
  (copied into a committed configuration with their provenance), 20 years of burn-in, then 55
  consecutive 30-day windows with history carried across them. Each window's forecast is the
  true conditional law. Variants: `quiet` (as simulated) and `aftershock` (an event 3.2
  magnitude units above threshold placed 15 days before the first issue time). Until ADR-0080
  is merged the cap is the protocol's top bin edge, stated as a stand-in. Reference sets here
  are simulated, so `J` costs: pooled components are calibrated at `J = 999`, where the
  single-window component cannot reject (`2/(J+1) > α/(3W)`) and is switched off and said to
  be; one **production run** at `J₀ = 10 000` with the extension rule exercises all three.
  Alternatives on Bed T are simulated directly at the altered parameters, not derived by
  superposition, so the `J' ≥ 2 000` rule of § 7 does not bind there.
- **Bed S** (the real simulator and adapter, synthetic histories it generated itself), for the
  code path, the lineage and a spatial challenger.

**Wrong-tail truths**, used by CAL-D and CAL-E. Each has exactly the forecast's expected count
in every window and a different clustering. Bed I: roots divided by `c` and yield multiplied by
`c`, for `c` = ½, 2, 3, 5; productivity exponent moved by +0.3 and by -0.3 with the yield
constant rescaled; cap moved by +1.5 and by -1.0 magnitude units with the yield constant
rescaled. Bed T: branching ratio moved by ±0.15 with the background rate rescaled to hold the
stationary rate; productivity exponent ±0.3 with the productivity constant rescaled to hold the
branching ratio; cap ±1.0.

Tolerances are three binomial standard errors about the nominal rate at the stated number of
replicates. "≤" rows are conservative procedures, for which only the upper limit binds. A row
judged on a maximum over cells that fails in exactly one cell is re-run once in that cell at
10 000 replicates from a pre-declared second seed and judged at three standard errors there.

**Implementation checks.** A correct program passes these by construction: the observation is
drawn from the law that produced the reference set, so the result follows from exchangeability.
They are blocking because a failure is a bug — in the history slicing, the window edges, the
target filter or the random streams — and those are where leakage enters. They are not evidence
that the method is robust, and nothing in this document cites them as such.

| Id | Bed | What is checked | Replicates | Pass if |
|---|---|---|---|---|
| IMP-0 | S | Simulator agrees with the analytic law where the law is light-tailed: the fraction of reference catalogues holding no simulated event at all, counted before the polygon and target filters, against `exp(-Λ0)` with `Λ0` the exact expected number of immigrants over the simulator's whole domain | 200 windows, `J = 10 000` | absolute difference ≤ 4·sqrt(p(1-p)/J) in at least 198 windows |
| IMP-1 | I, I-U | Randomised rank exactness under a heavy tail, capped and uncapped, at `J = 999` and `J = 10 000` | 20 000 | two-sided rejection at 0.05 in [0.0454, 0.0546]; conservative `p_two` rejection ≤ 0.0546; Kolmogorov distance of `u` from uniform ≤ 0.0115 |
| IMP-2 | T, both variants | Randomised three-component size under sequential dependence, pooled components at `J = 999`; and the production run at `J₀ = 10 000` with extension | 2 000; production run 200 | total ≤ 0.0646 and ≥ 0.020; location and dispersion each in [0.0081, 0.0253]; lag-one autocorrelation of `z` within ±0.010. Production run: total ≤ 0.096, single-window component ≤ 0.044, and every extended window re-ranked on its full set |
| IMP-3 | S | The wrapper: history slicing, half-open window edges, target filter, separate random streams for the pseudo-observation | 1 000 single windows, `J = 999` | randomised two-sided rejection at 0.05 in [0.0293, 0.0707]; no catalogue duplicated between streams |
| IMP-4 | T (totals), S (spatial) | Size of the test of B's law with B true and the challenger (i) half its total, (ii) twice its total, (iii) total pooled log-linearly toward a constant, (iv) spatially sharpened; randomised form | 2 000 (T), 500 (S) | one-sided rejection at 0.05 in [0.0354, 0.0646] (T) and [0.021, 0.079] (S) |
| IMP-7 | T, at `J = 10 000` on 10 windows | Cluster superposition, thinning and grouping against direct simulation at the altered intensity, `k` = 0.5, 2, 5 and `grouped_2` | 2 000 derived against 2 000 direct | count distributions agree with two-sample Kolmogorov distance ≤ 0.052 |

**Merit tests.** A correct program can fail these. Each row states what a failure changes.

| Id | Bed | What is checked | Replicates | Accept if | If it fails |
|---|---|---|---|---|---|
| CAL-A | I (all totals, concentrated), T (both variants) | Size of the **seed-free** components against the law-product reference, and of the seed-free test of B's law | 4 000 (I), 2 000 (T) | total ≤ 0.0603 (I), ≤ 0.0646 (T); each two-sided component ≤ 0.0228 (I), ≤ 0.0253 (T); test of B's law ≤ 0.0603 (I), ≤ 0.0646 (T) | the failing component reverts to its randomised form with CAL-G |
| CAL-B | I capped (quiet, active, concentrated; `W` = 55 and 110), T (both variants) | **The bar for an interval on `θ`.** Two forecasts at 0.5 and 1.756 times the true total tie exactly on expected score. Candidates — t on window differences, Diebold–Mariano, moving block at each ADR-0065 length, subsampling at `⌊1.5√W⌋` — are scored for two-sided miss rate at nominal 0.05 | 2 000 | a method is adopted for schedules of a given length and concentration if its miss rate is in [0.0354, 0.0646] with neither side above 0.040 on **every** judging bed of that length. Nothing has to pass | § 5.1 stands: no interval |
| CAL-C | I (quiet, mean 6, concentrated), T (both variants), S | The comparison under a right tail. (a) B true: reported. (b) **grid** over B at 1.12, 1.26, 1.41, 1.58 and A at 0.50, 0.63, 0.71, 0.79 times the truth, and the mirror-image grid, every cell with `θ < 0`: share of schedules in which any preference outcome names the worse forecast. (c) exact tie and (d) challenger true: reported. (e) three regions, the claim true in one and false in two: rate of a "two of three" outcome | 2 000 (I, T), 500 (S) | (b) the **maximum over cells** ≤ 0.0646; (e) ≤ 0.0646. Every cell is published | no preference rule; and for (e), no "two of three" claim |
| CAL-D | I (totals 0.9, 3, 6, 30; `W` = 55, 110), T (both variants) | **Wrong tail, right mean.** B's mean exact, truth one of the wrong-tail truths above, A at 0.50, 0.63, 0.79, 1.26, 1.58 and 2.0 times B, each strictly worse: share of schedules in which any preference outcome names A | 2 000 | the **maximum over cells** ≤ 0.0646. Every cell is published, with the share of `family_rejected` | no preference rule is adopted, for any model. §§ 5.2 and 5.3 stand as written |
| CAL-E | I (mean 6 and quiet; `W` = 55, 110), T | **A vague or over-sharp law.** The forecast has the truth's mean and the clustering of a wrong-tail truth: share of schedules in which its verdict is `not_rejected`, the only verdict that counts as support | 2 000 | ≤ 0.2268 in every cell in which the forecast's clustering differs from the truth's by a factor of two or more | the power gate of § 4 is not protecting; `not_rejected` is withdrawn as a verdict and only `not_rejected_low_power` is issued |
| CAL-F | T | History-conditional power against full-schedule power, which Bed T can compute directly, at `k = 2`, `k = 0.5` and `grouped_2` | 2 000 | absolute difference ≤ 0.10 | power figures are printed as "conditional; not calibrated against full-schedule power", and no gate uses them |
| CAL-G | I, T | Seed stability, **only for a component that reverted to its randomised form**: 1 000 seeds on each of 200 null schedules | 200 000 | at most 2 % of schedules change outcome in more than 5 % of seeds | that component is reported as a description and leaves the verdict |

**Positive controls.** A suite that cannot make a known-bad procedure fail is not testing the
problem. Each control runs on a frozen bed that judges no candidate, so a control can never
decide a candidate's fate, and no candidate is barred in advance.

| Id | Bed | The known-bad procedure | Must show | First SYNTHETIC run |
|---|---|---|---|---|
| PC-1 | T, `aftershock`, windows with expected count ≥ 5 | per-window Poisson N-test at 0.05 on the true model | rejects ≥ 10 % | toy, active: 42 % |
| PC-2 | I-U, quiet, `W` = 55 | 95 % t-interval on window differences, tie pair | misses ≥ 7.5 % | 30.6 % |
| PC-3 | I, mean 6, `W` = 55, truth with a third of the roots and three times the yield, A at 0.79 | the withdrawn rule of § 5.3 (R1 to R3) | prefers the worse challenger ≥ 10 % | 22 % |
| PC-4 | I, mean 6, `W` = 55, forecast with three times the yield at the right mean | the randomised three-component test with the rate gate only | records support ≥ 50 % | 68 % |

If a control does not fire, that is recorded as "the old procedure was not shown to fail on this
bed". The bed is not altered and the new procedures are not thereby failed.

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
  raw proportion [S6]; a score taken over the tied rank interval in place of a
  Kolmogorov–Smirnov test on raw `delta_2`, which is far from uniform for a true model when
  most windows hold 0 or 1 events (pyCSEP's `calibration_test` is that KS test [S10]; the
  discrete-PIT problem is the one Czado, Gneiting & Held address, as the R `surveillance`
  documentation cites them [S11]); `undersampled` read as `not_decidable`; exact rates in the
  spatial statistic.
- **New code is written to be offered upstream** (ADR-0061 decision 2): the rank, the scores,
  the pooled statistics and the score-difference test take arrays and return plain records,
  with no Rupture domain type in the module.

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

The labels say **suspended**, not withdrawn, where calibration can reinstate the object. That
follows from § 5.1: the published intervals have not been shown to be wrong. They have not been
shown to hold their level, and CAL-B is the test that would show either.

| Label | Meaning | Fixed wording placed beside the claim |
|---|---|---|
| `stands` | Arithmetic or description that uses none of the affected tests | none |
| `stands-as-description` | The point value describes this schedule. No inferential reading is attached | "Describes this schedule. No inferential reading is attached (ADR-0082)." |
| `interval-suspended` | The interval or p-value is not relied on: it has not been shown to hold its nominal level on a schedule of this length and concentration. CAL-B reinstates it or does not | "Interval and p-value suspended: not shown to hold their nominal level on a schedule of this length and concentration. The point value describes this schedule. See ADR-0082; calibration test CAL-B decides." |
| `verdict-suspended` | A decision that rested on a suspended interval, or on a Poisson consistency test read as a verdict, is not relied on. It is not reversed | "Verdict suspended, not reversed: it rested on a statistic whose error rate is not established here. Nothing in this note says the opposite holds (ADR-0082)." |
| `power-suspended` | A detectable-effect or power figure derived from a suspended interval | "Detectable-effect figure suspended with the interval it was derived from (ADR-0082)." |
| `power-withdrawn` | A power figure that assumes independent targets. No calibration reinstates it | "Power figure withdrawn: it treats target events as independent, and events in a sequence are not (ADR-0082)." |
| `wording-correction` | A sentence that is wrong whatever the statistics say | specific to the sentence; listed in the ledger |
| `pending-reference` | To be examined under §§ 4–5 once reference sets exist. Old and new will both be shown | "To be examined against simulated reference sets (ADR-0082). This figure stays; a new result will be printed beside it." |

**Which claims.** `reports/inference/ANNOTATIONS.md` lists every annotated place by document and
section. The notes themselves were added to those pages with it, and no figure was restated. It is
the only list; this page gives the outline and no locations. The gate of rule 4 is not built.

- *Stands:* no challenger is promoted. That rests on point estimates and a missing region.
- *Interval or p-value suspended:* every published interval, t statistic, W-test and win count on
  an information gain, and the alarm arm's p-values.
- *Verdict suspended:* that the Türkiye ensemble "survives" the bootstrap or is "promotable in this
  region", and the aftershock service's "consistent" horizons.
- *Power:* detectable effects taken from an interval are suspended; the alarm arm's "powered null"
  and its smallest detectable gain are withdrawn, because they treat targets as independent.
- *Description only:* point gains, observed-to-expected ratios, ETAS pass rates and leakage figures.
- *Wrong whatever the statistics say:* for example "three independent windows", said of three
  overlapping windows that contain the same event.

## 15. What this means for the promotion rule

`src/rupture/models/promotion.py` encodes ADR-0040, and a settled ADR is superseded, not edited.
This design does not change the rule. ADR-0082 proposes that no *new* promotion verdict be issued
until a successor is accepted — which must be before the California schedule is extended,
because under the present rule one Californian pass completes a promotion whose Türkiye half
rests on a suspended interval. The successor has to deal with the following.

- **Condition 2 has no procedure.** It needs "A is preferred to B", and no preference rule is
  adopted (§ 5.3). There are three honest options, and this design does not choose between them:
  (i) wait for a rule that passes CAL-C and CAL-D; (ii) define the condition at the level of laws —
  B's issued law rejected and A's declared law not, each with its power — and say in its own text
  that this is not a statement about expected gain; (iii) keep a descriptive condition on `T / W`
  and say that promotion is then a convention with no error rate.
- **Condition 1 is out of reach, and more sequences alone do not bring it closer.** If it means
  "the challenger's consistency verdict is `not_rejected`", no challenger can be promoted on the
  present schedules, whatever it is. ADR-0065 names more independent sequences as the remedy. With
  the gate as § 7 defines it that is not enough: SYNTHETIC, power against `grouped_2` is still only
  0.14 to 0.29 at 400 windows, which is 33 years (Appendix A, table 4). The successor should not
  adopt the strict form until § 19 item 1 is settled. (Settled on 2026-12-26: the gate is now doubled
  clustering, and at 55 windows support is withheld by rule. So the strict form cannot be met on the
  present schedules.) The alternative, accepting
  `not_rejected_low_power`, admits wrong laws at a rate the successor should print: SYNTHETIC, mean
  6, 55 windows, a law with twice the yield at the right mean was retained in 92 % of schedules and
  one with three times the yield in 77 %.
- **Condition 3** needs the level of § 9: a "two of three" claim at `α/2` on the second-smallest
  regional p-value, or all three regions.
- The rule's false-promotion rate is whatever CAL-C (e) and CAL-D measure, published with the
  rule. Until they are run it has none.
- `docs/ROADMAP.md` T5 ("a 95 % interval excluding zero on 5 of 7 datasets") and the 60-month
  scorecard use the suspended object and need the same decision from their owner.

### 15.1 Track T5: this design and the forecaster design disagree

`docs/FORECASTER_DESIGN.md` plans a challenger to
ETAS-I and drafts its registration. It does not cite ADR-0082, and the two cannot both be accepted
as written.

| Subject | T5 forecaster design | This design |
|---|---|---|
| What allows "beats" | ADR-0065 moving-block intervals at five lengths, and a whole-sequence bootstrap, all exclude zero (its §§ 5.5, 8.2) | no interval until one passes CAL-B, and no "beats" until a rule passes CAL-C and CAL-D (§§ 5.1, 5.3) |
| Detectable effect | `2.80 × SE` from those intervals; its stage gates use the same SE (its § 8.3) | that formula is not used until the interval behind it passes CAL-B (§ 7) |
| Would CAL-B clear it? | about 158 thirty-day windows, and a comparator re-chosen as the best of four in every replicate | CAL-B covers 55 and 110 windows and one fixed pair of forecasts, so it would not |
| Headline unit | nats per event | nats per window, with per event beside it (§ 2) |
| A sequence | events within 100 km and 30 days, largest first | the window of an event 2.0 units above the target threshold and the five windows after it (§ 6) |
| Issuance and simulation | 4,764 daily windows, 10,000 catalogues each | the rule of § 3 gives `J₀` = 571,680 and `J₁` = 5,716,800 at that `W` |
| Missed small events | simulated and observed catalogues are both masked by Mc(t) (its § 7.1) | not handled (§ 19, item 4) |
| Failing on consistency | daily pass rate below the comparator's | a count of per-window rejections is not a rate (§ 9) |

They agree on the rest that matters here: a declared maximum magnitude, simulation that keeps
clusters whole, the sequence as the unit of replication, power beside every test, and pyCSEP as the
engine. The proposal, for the owner to accept or refuse: ADR-0082 governs what may be *said*, and
T5 keeps its own score and data rules. T5's claim rule then waits for a calibration bed of its own,
with about 158 windows, the best-of-four comparator and resampling by sequence, and its
registration is not committed before that bed has been run.

## 16. Build plan

**The merge this plan waited for is done (2026-12-25).** `feat/connect-finished-components`
rewrote `src/rupture/scoring/consistency_power.py` and changed `scoring/__init__.py`,
`commands/evaluate.py` and `docs/EVALUATION_PROTOCOL.md` § 4, and added
`pipelines/consistency_power.py`. To keep later merges simple, every
new module below is a new file, and the edits to shared files are append-only and come last.

**Deviation, 2026-12-24.** Stage 1 was started before either condition was met.
`feat/connect-finished-components` is not on `main`: the work is cut instead from `d0acc9e`, the
reviewed head of that branch (GitHub pull request 11, open), with this document merged in at
`0265de9`. (Correction, 2026-12-27: `d0acc9e` is on `main`; pull request 11 merged on 2026-12-25.)
ADR-0082 is still proposed and stage 1 does not accept it. If the pull request changes a
module the calibration imports before it merges, stage 1 is run again. Stages 2 onward still wait
as written.

The frozen calibration file is
[`experiments/_inference-calibration/2026-12-24-stage-1.yaml`](../experiments/_inference-calibration/2026-12-24-stage-1.yaml).
It was committed before any calibration code. Where §§ 3, 4, 5, 7 and 12 leave a choice open it
settles it, and its `corrections` list says which figures here were checked and changed. The largest
is not a rounding: on Bed I's law the mandatory power alternative `grouped_2` raises clustering by
13 % (Türkiye) or 37 % (Nepal), not twofold as § 4 describes that alternative.

**Stage 1 is the cheap, decisive one.** Bed I needs count laws and no simulator, so every
question on which the design could still be wrong — the seed-free statistic, the interval, the
preference candidate, the dispersion gate — gets its first real answer in minutes of compute,
before any reference set is drawn.

| Stage | Waits for | Work | Done when |
|---|---|---|---|
| 0 | — | This document and ADR-0082 | committed |
| 1 | connect merged; ADR-0082 accepted | The frozen calibration file. `scoring/rank.py` (ranks, rank intervals, seed-free and randomised scores, the three components, the law-product reference, the score-difference test; arrays in, records out). `scoring/sequence_blocks.py`. `scoring/calibration/bed_i.py` (exact compound-Poisson laws; Beds I and I-U). The candidate of § 5.4 as a calibration-only function. Unit tests | the thresholds below are met or their stated consequences are applied; the result file is committed; the `delta_1`/`delta_2` identities pass against pyCSEP fixtures |
| 2 | stage 1; the stage 2 file committed | `CEIL-I`, `GATE-110` and the two bounds on Bed I; then Bed T; a timed batch before launch. New modules: what reads only counts goes under `scoring/calibration/`; what calls the simulator goes under `pipelines/`, because `scoring` may not import `adapters`. `scoring/rank.py` and stage 1's engine modules are not edited, because that would void stage 1's evidence. (Planned until 2026-12-26: IMP-2, IMP-4 (T), IMP-7, CAL-A to CAL-F and PC-1, all on Bed T) | every row of the stage 2 file is judged or marked `not_run`, its stated consequence is applied, and the result file is committed |
| 3 | ADR-0077 and ADR-0080 accepted by the owner (this said "merged" until 2026-12-27; both are merged and neither is accepted), and § 19 item 1 | `pipelines/reference_sets.py`: full continuations with lineage, the extension rule, Parquet with provenance, pyCSEP export; `scoring/cluster_alternatives.py`. Resolve first that the simulator places background events by the same spatial density the issued grid uses — as the adapter reads on this branch, the continuation call passes no background density and the grid uses a smoothed one — or the law and the grid are two different models for every statistic that reads location. (Note, 2026-12-31: ADR-0087 built the option that makes them agree, and new forecasts use it, ADR-0096) | IMP-0, IMP-3, IMP-4 (S), CAL-C (S) pass; a timed pilot of 100 continuations in each region's quietest and most active window gives the cost of `J₀` and of an extension |
| 4 | stages 2 and 3 | The gate `validate-inference` (`validation/inference.py`, `mk/inference.mk`, a CI step, its name in `GATES` and in `covered`); the contracts `rank-consistency.v0` and `rank-comparison.v0`; registration of the `SIMULATED_CATALOGUES` arm | `make validate-rupture` green with the new gate |
| 5 | stage 4 | The pre-registration, committed before any target is ranked: statistics and their form (seed-free or randomised, as calibration decided), α values, `J₀` and `J₁`, seed rule, anchor thresholds, block length, each model's count law, families and their levels, `W` per region | ADR-0056 ancestry check passes |
| 6 | stage 5 | Reference sets for the real windows, then ranks. ETAS consistency first. Comparisons only for models whose grids can be recovered and reproduce the committed per-event log rates to 1e-9; the rest stay `pending-reference` | new results under `reports/inference/`; annotations applied by the documents' owners in their own commits; ledger gate green |
| 7 | stage 2 | The successor to ADR-0040 and the change to `promotion.py`, choosing among the options of § 15 with the calibration results in hand | accepted before California is extended |
| 8 | stage 6 | Offer the rank module upstream | pull request opened, or the refusal recorded in the module |

**Stage 1 acceptance.** All on Beds I and I-U, at `J = 999` and `J = 10 000`.

| Row | Threshold | Consequence if not met |
|---|---|---|
| IMP-1 | randomised two-sided rejection in [0.0454, 0.0546]; conservative `p_two` ≤ 0.0546; Kolmogorov distance ≤ 0.0115; 20 000 replicates | a bug; stage 1 is not done |
| pyCSEP identities | `delta_1 = (J - L)/J` and `delta_2 = (L + E)/J` exactly, on fixtures | a bug |
| CAL-A on I | total ≤ 0.0603; each two-sided component ≤ 0.0228; test of B's law ≤ 0.0603; 4 000 schedules per cell | on Bed I the law-product reference is the null distribution, so a failure here is a bug. The merit test is the same row on Bed T, in stage 2 |
| CAL-B on I | per method and schedule length: miss rate in [0.0354, 0.0646], neither side above 0.040, on quiet, active and concentrated | that method is not adopted at that length. No method has to pass |
| CAL-C (b) on I | maximum over the grid cells ≤ 0.0646 | no preference rule |
| CAL-D on I | maximum over cells ≤ 0.0646 | no preference rule. **Expected on the first runs**; stage 1 is then done with § 5.3 as its outcome, and the candidate is not carried to Bed T |
| CAL-E on I | `not_rejected` issued for a law twice or half as clustered in ≤ 0.2268 of schedules, every cell | `not_rejected` is withdrawn as a verdict |
| PC-2, PC-3, PC-4 | ≥ 7.5 %, ≥ 10 %, ≥ 50 % | recorded; the bed is not altered |

Costs to settle in stage 3, not assumed here: reference sets are small (of the order of one
event per catalogue in a quiet window), but their run time is unknown and is dominated by the
windows after a mainshock, which are also the windows the extension rule is most likely to
reach. The published Türkiye fit has a branching ratio above one, so the run time there depends
entirely on the ADR-0080 cap (a taper: note in § 1). Bed T's two runs are each about 1.1 × 10⁸ window simulations (2 000
schedules × 55 windows × 999, and 200 × 55 × 10 000); the pilot measures the time before either
is launched. Nothing in this plan needs a download.

**Stage 2's cost, 2026-12-26.** The batched simulator of ADR-0083 has made those two runs one: 16 000
schedules at `J₀`, 8.8 × 10⁹ simulated windows. The whole of stage 2 is estimated at 10 CPU-hours on one
thread, plausibly 6 to 15, and near 23 at worst if the dearest configuration has to be re-run. This comes
from timings on inputs that belong to no bed. Its file ends the run at 30 CPU-hours, whatever has been
seen by then. It took 7.7.

Out of scope for the first build, with the reason: the alarm arm (its reference distribution
needs the alarm *rule* re-run on every reference catalogue, because a rule that reacts inside
the window is not a fixed set) and the aftershock service's overlapping horizons (§ 9 says how
to read them; rebuilding its evaluation is the service owner's change). Both keep their
annotations until then.

## 17. Risks

§ 19 lists the open questions. These are limits that no answer there removes.

- **There may never be a preference rule, and support may be unattainable for years.** Every rule
  with power is valid only on a declared class of laws, and the classes that 55 windows can test
  are narrow. The design does not depend on either.
- **The ideal-forecast null is strict.** A model calibrated on its own inputs but ignoring
  older history can show dependent ranks. The lag-one autocorrelation of the scores is printed
  for that reason.
- **The cap is load-bearing** for cost, for means, and for whether an interval on `θ` can ever be
  admitted. It is not load-bearing for the validity of a rank test of a law.
- **Borrowed clusters are a strong assumption** about a model that never stated it. It is the
  model's authors who declare it, and the label travels with every figure.

## 18. Sources

Opened while writing this document. Each is cited for what the page opened says and no more.

- [S1] Saichev, Helmstetter & Sornette, "Power law distributions of offspring and generation
  numbers in branching models of earthquake triggering" — abstract.
  <https://arxiv.org/abs/cond-mat/0305007>
- [S2] Brehmer, Kraus, Gneiting, Herrmann & Marzocchi, "Enhancing the statistical evaluation of
  earthquake forecasts — an application to Italy" — the HTML, including appendix B.3: 400
  replicates per setting, a two-sided CSEP T-test at nominal 0.10, 85 p-values below 0.05 and
  101 above 0.95 with all (overlapping) forecasts. The Diebold–Mariano histograms there are
  described as uniform, with no rate given. <https://arxiv.org/html/2405.10712v2>
- [S3] Frederiksen, Matsui & Pedersen, "Heavy tails and predictive ability testing" — abstract,
  and § 5 with Table 1 in the HTML of version 3: an AR(1) with stable innovations, tail indices
  1.1 to 1.9, symmetric and skewed, `n` from 1 000 to 100 000, 10 000 replications, nominal 5 %.
  <https://arxiv.org/abs/2605.16866>, <https://arxiv.org/html/2605.16866v3>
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
  Ridgecrest sequence" — USGS abstract page only. It is cited for two things it says: that the
  metrics compare simulated catalogues with observations and so drop the Poisson assumption,
  and that accounting for parameter uncertainty could improve future results.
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
Bahadur & Savage (1956); any source for partial-conjunction testing, for the non-randomised PIT
or for test inversion over a model family — the arguments for those three in §§ 3, 5.4 and 9
are written out and are ours.

## 19. Open questions

Items 1 to 3 are points where this page was ambiguous or wrong. The stage 1 file picked one reading of
each. **The owner decided items 1 and 2 on 2026-12-26**, knowing stage 1's results. Their text is kept as
the record of what stage 1 was judged by; the decision follows it.

1. **What "clustering doubled" means in the gate of § 4.** The gate needs power of 0.8 against
   `grouped_2`, which raises the toy's variance-to-mean ratio from 3.25 to 3.55, not to about 5.5
   (§ 7). SYNTHETIC, for the correct law at means of 0.9 to 30 events a window, power against it
   was 0.05 to 0.09 at 55 windows and 0.14 to 0.29 at 400 (Appendix A, table 4). So `not_rejected`
   could hardly ever be issued, and CAL-E, which counts how often it is issued for a wrong law,
   would pass without testing anything. The file keeps `grouped_2` as the gate, publishes a
   doubled-yield gate beside it, and requires the rate for the true law to be printed, so an empty
   pass is visible. **Still to decide:** move the gate to the doubled yield, or keep `grouped_2`
   under an honest name and state that support is out of reach. In the same table a doubled-yield
   gate passes at 400 windows for means of 3 and above, and still not at 110. Outside Bed I it
   needs its own simulated reference sets.

   **Decided 2026-12-26.** The gate is tested against doubled clustering (doubled yield), and a
   55-window schedule cannot earn "supported" (§ 4, which also says what in the rule is ours). **Still open:** what doubled clustering means for a
   full ETAS law. § 7 proposes a definition by effect, because a literal doubling of productivity is a
   change of about 16 to 22 times. It has to be confirmed before design stage 3 builds the alternative.
2. **How CAL-B groups its beds, and what its lower limit is for.** § 12 adopts an interval for "a
   given length and concentration" but judges it on "every judging bed of that length". The file
   takes the second reading: a method must pass quiet, active and concentrated beds of a length
   together. The t-interval missed 9.7 % on quiet toy schedules, so it is likely to be barred
   everywhere at 55 windows, although it held its level on active ones. **Still to decide:** whether
   an interval may be too wide. A miss rate below 0.0354 fails the band, so an interval that is
   safe but conservative is refused.

   **Decided 2026-12-26.** An interval may be too wide: a method with a low miss rate is acceptable if it
   is labelled conservative. This is judged on a fresh run with new seeds and a new frozen file, and
   stage 1 is not re-marked. It would not have changed stage 1, where no method failed for being too
   wide. The decision did not cover the grouping, which stays as it was: a method must hold its level on
   every judged bed of a length, and is not adopted for one set of exponents or for busy schedules only.
   When the word "conservative" is earned was not decided by the owner either: § 5.1 states our rule.
3. **The candidate's scale grid.** A grid stepped from 0.2 by `10^(1/20)`, as § 5.4 words it, does
   not contain 1, the baseline's own scale, and so its guarantee would not cover the baseline being
   right. The file centres it on 1: `10^(j/20)` for `j` = -14 to 14.
4. **Daily issuance and incomplete catalogues.** This design is for 30-day windows at magnitudes
   where the recorded catalogue is complete. For daily windows the reference-set rule of § 3 asks
   for far more simulation than anyone plans (§ 15.1). And after a large mainshock a network misses
   small events, so a correct law would rank low unless simulated and observed catalogues are
   thinned by the same Mc(t). Neither case is specified.
5. **Whether any preference rule can pass CAL-D.** The candidate fails outside its family on the
   first runs. A wider family may pass at a power cost that makes it useless on 55 windows. The
   design assumes the answer is no.
6. **What a clustering family is for a full ETAS law.** The toy's "fewer roots, higher yield" has
   no exact counterpart in a law with a branching ratio near one. Productivity-rescaled members
   need their own reference sets and an exact-rate calculation to hold the mean.
7. **The reference distribution of the seed-free statistics under real sequential dependence.**
   Measured on Bed T, where every component held its level over schedules fixed in advance (stage 2, row
   `RANK-T`). On schedules that hold a very large earthquake a true law is rejected far more often than
   nominal (row `DOM-T`, Türkiye exponents): 23 % for the total against 5 %. The real simulator is still to be checked (design stage 3).
8. **A shape dimension for the comparison.** Everything in § 5.4 is about totals. A challenger
   whose advantage is spatial has no calibrated comparison beyond the test of B's law.

   **Tried 2026-12-31** (§ 5.6, ADR-0099, SYNTHETIC). For ETAS-I against ETAS in Nepal it is out of reach on quiet and concentrated schedules. One method failed; one is not ruled
   out for larger differences and is not adopted.
9. **Compute.** The cost of `J₀` and of an extension on real histories is unmeasured. Stage 2 took
   7.7 CPU-hours (§ 16).
10. **The tolerance when a row is a maximum over many cells.** The single re-run rule of § 12 is a
    convention. Stage 2 keeps it for implementation checks only.
11. **What fitting does to the level.** Every bed tests a law whose parameters are known. A correct model
    fitted to a few hundred events may be rejected more often than 5 %, and no row measures it. It needs
    its own frozen file, and an answer before a rejection on real data is read as more than "of the
    forecast as issued" (§ 3).

## Appendix A — the SYNTHETIC toys

[`docs/evidence/inference_toys.py`](evidence/inference_toys.py) runs them, and
[`docs/evidence/inference_toys.md`](evidence/inference_toys.md) is its committed output. The
script's opening note gives the command. They are toys: direct offspring only, invented rates, no
catalogue read. They check the design's arithmetic and say nothing about any region or model. Bed I
of § 12 replaces them.

*Count law.* A window holds a Poisson number of roots. Each root draws a magnitude excess from an
exponential law with rate β, truncated at 3.4 units, and contributes a Poisson number of target
events with mean `K·exp(α·excess)`. α = 1.642 and β = 2.089 are the Türkiye exponents of
`docs/ETAS_BASELINE.md`. With a mean yield of 0.3 per root the variance is 3.25 times the mean at
any total. "Quiet" is a mean of 0.9 a window. "Active" is a mean of 30, at a yield of 0.3 or, where
the variance is given as 8.5 times the mean, of 1.

*How the figures in the text relate to the committed output.* The text quotes the first runs, of
1 000 to 4 000 schedules, whose scripts were not committed. The committed script is a
separate implementation with a recorded seed and more schedules. Of 95 figures
quoted here and rerun there, 93 agree within 2.3 standard errors of their difference. The other two
are the candidate's wrong preferences in the quiet toy at three and five times the yield: 0.011 and
0.052 in the rerun, against 0.028 and 0.083 in § 5.4. The rerun uses the full scale grid and the
end-of-grid rule, which the first runs did not, and that is the likely reason. No conclusion
changes: the candidate still fails outside its family (table 6).

*What the toys do not do.* Every pooled test uses a normal reference and not the law-product
reference, except in table 9. Ranks are taken in the exact law, not in `J` draws. Nothing was run
for the candidate on dependent windows, at the Nepal exponents, on the concentrated bed, or with
space or magnitude.
