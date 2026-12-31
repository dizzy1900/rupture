# ADR-0082 — Inference under clustering: ranks in a simulated reference set, no preference rule, and no interval until one is shown to hold its level

- **Status:** proposed
- **Date:** 2026-12-24 (UTC)
- **Would supersede in part:** [ADR-0065](0065-block-bootstrap-intervals.md) (its intervals become
  a resampling range until a calibration test admits them; its concentration diagnostics stay)
- **Would require a successor to:** [ADR-0040](0040-promotion-rule-single-encoding.md) (the
  statistic of conditions 1 and 2, and the level of condition 3). This ADR does not change the
  promotion rule or propose what the successor should say.
- **Related:** [ADR-0010](0010-pycsep-evaluation.md),
  [ADR-0055](0055-hypothesis-sum-type-and-scorer-registry.md) (power is mandatory),
  [ADR-0056](0056-preregistration-by-git-ancestry.md),
  [ADR-0061](0061-interoperate-with-csep-do-not-fork.md), and three records being written on other
  branches and relied on only for what they provide: ADR-0077 (exact expected rates), ADR-0078
  (recorded-event score), ADR-0080 (maximum magnitude)
- **Design:** [`docs/INFERENCE_DESIGN.md`](../INFERENCE_DESIGN.md) holds the definitions, the
  thresholds, the build plan and, in its § 19, what is still open. This record holds the
  decisions. An earlier draft proposed a preference rule and was revised after review (`77d2336`).
- **Revised:** 2026-12-26, after stage 1 of the calibration, by two decisions of the owner. They change
  decisions 2 and 4 below. The status is unchanged.

## Context

Rupture judges a forecast with Poisson consistency tests on a rate grid and compares two
forecasts by information gain with a Student-t interval, a Wilcoxon companion and a moving-block
bootstrap. Neither is established for the models being judged.

The published Türkiye and Nepal fits have a direct-offspring tail index of 1.27 and 1.80. Without
a maximum magnitude a window count has no variance and a t-interval has no reference
distribution. With one (ADR-0080) the variance is finite and the question becomes whether 55
windows, one of which holds most of the target events, are enough for any interval to hold its
level. That is not known. SYNTHETIC: in a capped toy a 95 % t-interval missed a true mean of
zero 9.7 % of the time on quiet windows and 5.1 % on active ones; uncapped, 31 % and 38 %.

> **Note, 2026-12-31.** Two corrections, neither of which changes a decision. (1) *"Without a maximum magnitude a window count has no
> variance"* holds on the whole plane. Inside a region it holds for the Türkiye fits of 2022 and 2023, and not for Nepal's or the later
> Türkiye ones ([ADR-0077](0077-etas-expected-counts.md), amendment of 2026-12-31). Their variance is finite but rests on magnitudes far beyond any
> recorded, so the caution about t-intervals stands. (2) **ADR-0080 supplies no maximum magnitude**, here or in the list above: it
> proposes a taper, under which every moment is finite too, and rejects a maximum as the primary law. ADR-0077's rates are calculated, and not exact in
> a single cell.

Three things are known. A Poisson count test rejects a correct clustered model and passes wrong
ones. No test of a mean holds its level over all distributions with a finite mean, so any
interval, and any rule that prefers one forecast to another on expected score, is valid only on
a restricted class that has to be declared and checked. And a rank test of a *law* is valid
under any tail, but it tests the whole law: it can reject a law whose mean is exactly right.

`docs/ROADMAP.md` § 10.1 has required catalogue-based, non-Poissonian tests on about 10,000
simulated catalogues since it was written. No code for them exists. The main negative result — no
challenger is promoted — does not lean on the current tests. Most of the confident or positive
published statements do; `reports/inference/ANNOTATIONS.md` lists them.

Nothing in this record or in the design has been applied to a real score.

## Decision

1. **One construction, seed-free by default.** A law is tested by simulating
   `J₀ = max(10 000, ⌈6W/α⌉)` catalogues from it for each window, conditional on the history at
   issue time, and ranking what was observed among them. P-values are `(r + 1)/(J + 1)`. A tied
   rank is scored by the mean normal score over its tie interval, which needs no random draw;
   pooled scores are referred to a reference built by redrawing every window from its own
   reference set. The randomised rank, which is exactly uniform under the law with or without
   finite variance, is kept as the fallback for any component whose seed-free form fails
   calibration. A window near the single-window threshold has its reference set extended to at
   least 100 000 before it can be named. Means of counts or scores are never taken from
   simulations.

2. **Consistency is a three-component rank test, and a non-rejection is support only with power
   against dispersion errors.** The window count is ranked in the model's own simulated count
   distribution, and the schedule is tested at `α/3` each on the location of ranks, their
   dispersion, and any single window beyond `α/(3W)`. The first component is not a test of the
   total and is not called bias; the ratio of observed to expected total is printed beside it.
   `not_rejected` requires power of at least 0.8 against a doubled and a halved immigrant rate
   **and** against the same mean with clustering halved and doubled; otherwise the verdict is
   `not_rejected_low_power`, which decides nothing. A sharpness figure is printed with every
   verdict. On schedules of the present length a correct law is expected to receive
   `not_rejected_low_power` (SYNTHETIC toys). That is accepted. The design's construction for
   "clustering doubled" is much weaker than its name, and support may be out of reach at any
   realistic length. The frozen calibration file keeps it for stage 1 and publishes a doubled-yield
   gate beside it.

   **Revised 2026-12-26 (owner).** The gate is tested against doubled clustering (doubled yield), which
   replaces the weaker construction stage 1 was judged by. **A schedule of 55 windows cannot earn
   support.** Applied here as follows, which is our reading and not the owner's words: `not_rejected` is
   not issued at 55 windows or fewer, whatever the powers; at any other length it waits for calibration
   rows on Bed I and on Bed T, at that length and a comparable expected count per window, in which a true
   law usually earns it and a wrong one does not. None has shown that. What doubled clustering means for a full ETAS law is proposed in
   the design's § 7 and not yet confirmed.

3. **Comparison reports a ranking score and two law-level tests. No preference rule is adopted.**
   The observed score difference is ranked in the distribution each forecast's own law gives it,
   window by window, and pooled. The only wording allowed for a rejection is "B's issued law is
   rejected by the score-difference statistic"; it is not said to be in the direction of the other
   forecast and it is not a statement about expected gain. The obvious rule — positive gain, B's
   law rejected, A's law not — preferred a strictly worse challenger in a large share of SYNTHETIC
   schedules when the baseline's mean was right and its clustering wrong, and in up to 18 % with
   the clustering right and both forecasts wrong; the design's § 5.3 has the table. A candidate
   that controls the error inside a declared family of laws is specified in the design; on first
   runs it holds inside the family and fails outside it (up to 20 %). It is adopted only if it
   passes the blocking calibration rows, and the design assumes it will not. Until a rule passes,
   "preferred", "better than" and "beats" are not used as inference of any pair of forecasts. The
   information gain remains the ranking score, in nats per window with nats per event beside it.

4. **No interval or p-value for the mean information gain is published until a method passes
   calibration.** No interval has been shown to hold its level on a schedule of this length and
   concentration; none has been shown to be impossible. The t-interval, the moving-block interval,
   Diebold–Mariano and subsampling are candidates on equal terms, and each is adopted at a given
   schedule length if it holds its level on every judging bed of that length. Until then the slot
   holds `null` and the reason, and the report carries concentration figures and a
   leave-one-sequence-out range.

   **Revised 2026-12-26 (owner).** An interval may be too wide: a method with a low miss rate is
   acceptable if it is labelled conservative. Only a fresh run, with new seeds and a new frozen file, can
   admit one. Stage 1 is not re-marked, and this would not have changed it: all eight of its methods
   failed by missing too often. Stage 2 judged two new one-sided bounds, which apply only where the
   challenger's rate is one factor times the baseline's in each window. One failed. The other is not ruled
   out: it missed in at most 0.28 % of schedules, and would seldom show a factor of two on quiet ones. The rule for when a
   bound is called conservative is ours (design § 5.1).

5. **Units.** The window is the unit of the test, the sequence block (an anchor event's window
   and the five after it) the unit of replication, the region the unit of external replication.
   The event is never a unit. One sequence can falsify a law and can be described; it supports
   no statement about the next sequence. Results are worded "on this schedule (K sequence
   blocks)"; the unqualified regional form needs five blocks, which is a convention.

6. **Power is simulated under the same assumptions**, conditional on the histories that
   occurred, against alternatives that keep clusters intact: the immigrant intensity scaled by a
   factor between one fifth and five, and the same mean with clustering lowered or raised, all
   built from the stored catalogues. A detectable effect derived from an interval that has not
   passed calibration is suspended; one derived from independent targets is withdrawn.

7. **Empty windows are scored like any other.** A count of zero in the count test;
   `-(Λ_A - Λ_B)` in the comparison. Magnitude and spatial results stay `null`.

8. **Multiplicity is declared.** Bonferroni inside the consistency verdict; Holm across regions
   when each region's claim is published separately; for one claim of "at least two of three
   regions", the second-smallest regional p-value at `α/2`, because that claim is not an
   intersection; one horizon per pooled statistic; overlapping windows treated as one
   observation; a schedule length fixed before scoring. The adjusted level always governs a
   published statement.

9. **A rate grid must declare a count law** — its own simulator, Poisson, the baseline's clusters
   scaled to its totals, or none — in the pre-registration. None is inferred for it. With none,
   consistency is not decidable; it is still ranked, and a baseline with a simulator is still
   tested.

10. **Calibration precedes use, and it is able to fail.** The beds, cells, replicate counts and
    thresholds are committed before any calibration code runs. Implementation checks, which a
    correct program passes by construction, are blocking and are not cited as evidence of
    robustness. Merit tests, which a correct program can fail, each carry a stated consequence:
    the seed-free statistics' size under sequential dependence; the level of each candidate
    interval; any preference rule on a grid with the tail right and on a bed with the mean right
    and the tail wrong, judged on the maximum over cells; the rate at which a law twice too wide
    or too narrow is recorded as supported; conditional against full-schedule power. Positive
    controls run on beds that judge no candidate, so no candidate is barred in advance. The
    first build stage runs every merit test that needs no simulator.

11. **pyCSEP stays the engine and the pin stays 0.8.0.** The Poisson tests and the paired T- and
    W-tests keep being computed, under their own names, as columns for comparison with other
    CSEP experiments, and decide nothing. Reference sets are pyCSEP catalogue forecasts, the
    count statistic is pyCSEP's, and the new module is written to be offered upstream.

12. **Published results are annotated, never silently recalculated, and no new promotion verdict
    is issued under the present statistics.** No published number is edited or removed. Each
    affected claim gets a label from a fixed vocabulary and fixed wording; intervals, the
    verdicts that rest on them and the detectable effects derived from them are **suspended**,
    not withdrawn, because calibration may reinstate them. A result under this ADR is a new
    result with a new id, shown beside the old one; one ledger file lists every annotation and a
    gate keeps it in step with the documents. The rule in `models/promotion.py` continues to
    recompute the verdicts already published. A successor to ADR-0040 is to be accepted before
    the California schedule is extended.

## Consequences

- Several statements now read as positive or confident will carry `interval-suspended`,
  `verdict-suspended`, `power-suspended` or `power-withdrawn`. The non-promotion of all three
  challengers stands: it rests on point estimates and a missing region.
- **Rupture has, for now, no inferential way to say that one forecast is better than another.**
  It can rank them on a schedule and it can reject a law. That is what the evidence supports.
- **No challenger can be promoted on the present schedules** if the successor to ADR-0040 keeps a
  consistency condition that means support. Waiting for more sequences does not by itself fix this:
  SYNTHETIC, power against the design's raised-clustering alternative is still only 0.14 to 0.29 at
  400 thirty-day windows. The successor must either wait for a gate that a correct law can pass
  (design § 19, item 1) or accept a weaker condition in plain words. This record does not decide.
  Since 2026-12-26 support is withheld at 55 windows by rule, so waiting means waiting for a longer
  schedule and for a calibration at its length.
- Some questions get the answer "no answer on this data yet", in those words: an interval for
  the mean gain in Türkiye or Nepal, which of two forecasts is better in expectation, anything
  about the next large sequence, anything in California at six windows. The design's § 11 lists
  them all and marks which are "not yet" and which are "not possible".
- **The T5 forecaster design cannot be accepted beside this record as both are written.** Its
  claim rule and its power figures use the intervals suspended here. The design's § 15.1 lists the
  differences and proposes that this record governs what may be said.
- Every test is conditional on the simulator, its fitted parameters and the maximum magnitude.
  A rejection is of the forecast as issued.
- Reference sets are new stored artefacts: synthetic, labelled so on every record, DVC-tracked.
  Their compute cost is not yet measured and the build measures it before spending it.
- The work waited for `feat/connect-finished-components`, which rewrote the module this one
  extends and merged on 2026-12-25. It still waits for ADR-0077 and
  ADR-0080 before any reference set is drawn. The first build stage needs neither. It was started
  (it is now on `main`), with its calibration file frozen, before both the merge and the
  acceptance of this record. It accepts nothing.
- Stage 2 (`experiments/_inference-calibration/2026-12-26-stage-2.yaml`) finished on 2026-12-27. The rank tests of
  decision 1 held their level on dependent windows. At the Türkiye exponents they reject a true law far more
  often than nominal on schedules that hold a very large earthquake. Support is not available at 110 windows, even at 30 events a window.
  It is SYNTHETIC and adopts nothing. No row in it measures what fitting a model does to these tests.
- `docs/ROADMAP.md` (Layer 1's bootstrap intervals, the T5 criterion, the 60-month scorecard) and
  `docs/EVALUATION_PROTOCOL.md` §§ 4 and 10 describe the suspended objects. Their owners revise
  them when this record is accepted; this record edits neither.

## Alternatives considered

- **Keep the T-test or the block bootstrap as they are.** Not adopted now, and not ruled out:
  neither has been shown to hold its level on a schedule of this length and concentration, and
  in the capped toy the t-interval held it on active windows and not on quiet ones. Both are
  candidates in calibration and either may be reinstated there.
- **Diebold–Mariano on window totals, or subsampling.** Not adopted as a primary procedure. The
  first assumes a finite variance. The second is described by its authors as valid whatever the
  tail, asymptotically; their own table has it rejecting a true null in 15 % of cases at a tail
  index of 1.3 with skewed innovations and 1 000 observations, and their smallest sample is
  1 000 where a schedule has 55. Both are candidates in calibration.
- **A preference rule from the two law tests** (B's law rejected, A's law not). Rejected on the
  evidence in decision 3.
- **A preference rule tied to a declared family of laws.** The candidate. Not adopted until it
  passes; see decision 3.
- **Sign, Wilcoxon, median or trimmed-mean tests.** Rejected: an empty window is won by the
  forecast with the smaller total, so these reward under-forecasting, and none tests the mean.
- **A negative-binomial count test.** Rejected: it needs a variance supplied from outside, and
  for these fits the variance is the quantity in doubt.
- **A randomised rank as the primary statistic.** Exact, and kept as the fallback. Not primary
  because it adds noise to every empty window and then needs a rule to police that noise; in
  the quiet toy it had power 0.55 against a halved rate where the seed-free form had 0.71.
- **Simulate whole schedules and re-issue both forecasts on each.** Exact, and the right check
  on a synthetic bed, where the design uses it. Rejected for real schedules: it needs every
  challenger re-run on tens of thousands of simulated histories.
- **A likelihood-ratio e-process as the decision.** Valid under any tail and any stopping rule,
  and kept as a monitoring statistic. Rejected as the decision because one window can make it
  arbitrarily large.
- **Wait for more sequences and publish nothing new.** Rejected: the exposed statements are
  published now, and annotating them does not need more data.
