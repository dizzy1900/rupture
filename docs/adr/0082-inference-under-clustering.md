# ADR-0082 — Inference under clustering: ranks in a simulated reference set, and no interval where none is valid

- **Status:** proposed
- **Date:** 2026-12-24 (UTC)
- **Would supersede in part:** [ADR-0065](0065-block-bootstrap-intervals.md) (its intervals become
  a resampling range, not inference; its concentration diagnostics stay)
- **Would require a successor to:** [ADR-0040](0040-promotion-rule-single-encoding.md) (the
  statistic of conditions 1 and 2). This ADR does not change the promotion rule.
- **Related:** [ADR-0010](0010-pycsep-evaluation.md),
  [ADR-0055](0055-hypothesis-sum-type-and-scorer-registry.md) (power is mandatory),
  [ADR-0056](0056-preregistration-by-git-ancestry.md),
  [ADR-0061](0061-interoperate-with-csep-do-not-fork.md), and three records being written on other
  branches and relied on only for what they provide: ADR-0077 (exact expected rates), ADR-0078
  (recorded-event score), ADR-0080 (maximum magnitude)
- **Design:** [`docs/INFERENCE_DESIGN.md`](../INFERENCE_DESIGN.md) holds the definitions, the
  thresholds and the build plan. This record holds the decisions.

## Context

Rupture judges a forecast with Poisson consistency tests on a rate grid and compares two
forecasts by information gain with a Student-t interval, a Wilcoxon companion and a moving-block
bootstrap. Neither fits the models being judged.

The published Türkiye and Nepal fits have a direct-offspring tail index of 1.27 and 1.80. Without
a maximum magnitude a window count has no variance, so a t-interval has no reference
distribution; with one, counts are still far more dispersed than Poisson. A bootstrap of 55
windows in which one window holds most of the target events resamples a tail it has seen once.
And no distribution-free test of a mean exists to fall back on: over all distributions with a
finite mean, a test that holds its level has no power.

`docs/ROADMAP.md` § 10.1 has required catalogue-based, non-Poissonian tests on about 10,000
simulated catalogues since it was written. No code for them exists. An inventory of the published
claims that lean on the current tests found the main negative result — no challenger is promoted
— unaffected, and most of the confident or positive statements exposed.

Nothing in this record or in the design has been applied to a real score.

## Decision

1. **One construction.** A law is tested by simulating `J = max(10 000, ⌈6W/α⌉)` catalogues from
   it for each window, conditional on the history at issue time, and ranking what was observed
   among them. P-values are `(r + 1)/(J + 1)`. A randomised rank with a seed derived from the hash
   of the pre-registration file gives a value that is exactly uniform under the law, with or
   without finite variance. Under the hypothesis that each issued law is the conditional law given
   the past, the ranks of successive non-overlapping windows are independent, and that is the
   only independence anything here uses. Means are never taken from simulations.

2. **Consistency is PIT-3.** The window count is ranked in the model's own simulated count
   distribution, and the schedule is tested three ways at `α/3` each: bias (inverse-normal sum),
   dispersion (sum of squares), and any single window beyond `α/(3W)`. A non-rejection counts as
   support only with power of at least 0.8 against a doubled and against a halved immigrant
   rate; otherwise it is recorded as low-power and decides nothing.

3. **Comparison is a directed rank test, and it does not produce an interval.** The observed
   score difference is ranked in the distribution the baseline's own law gives it, window by
   window, and pooled; the mirror-image test is run from the challenger's declared count law. "A
   is preferred to B on this schedule" needs a positive gain, a forward rejection at 0.05, no
   reverse rejection at 0.20 with reverse power of at least 0.90, all of it holding with each
   sequence block left out and across randomisation seeds. **No confidence interval and no
   p-value for the mean information gain is published**, in any region, until a method has
   passed the calibration bar the design sets for one. The information gain remains the ranking
   score, in nats per window with nats per event beside it.

4. **Units.** The window is the unit of the test, the sequence block (an anchor event's window
   and the five after it) the unit of replication, the region the unit of external replication.
   The event is never a unit. One sequence can falsify a law and can be described; it supports
   no statement about the next sequence. Results are worded "on this schedule (K sequence
   blocks)"; the unqualified regional form needs five blocks, which is a convention.

5. **Power is simulated under the same assumptions**, conditional on the histories that
   occurred, against alternatives that keep clusters intact (immigrant intensity scaled, built
   from the stored catalogues by superposing and thinning whole clusters). Detectable effects
   derived from a t-interval, a bootstrap width or independent targets are withdrawn.

6. **Empty windows are scored like any other.** A count of zero in the count test;
   `-(Λ_A - Λ_B)` in the comparison. Magnitude and spatial results stay `null`.

7. **Multiplicity is declared.** Bonferroni inside the consistency verdict, Holm across regions
   for published claims, one horizon per pooled statistic, overlapping windows treated as one
   observation, and a schedule length fixed before scoring.

8. **A rate grid must declare a count law** — its own simulator, Poisson, the baseline's clusters
   scaled to its totals, or none — in the pre-registration. None is inferred for it. With none,
   consistency and preference are not decidable; it is still ranked, and a baseline with a
   simulator is still tested against it.

9. **Calibration precedes use.** Nine synthetic calibration tests with numeric acceptance
   thresholds, and two positive controls that the old procedures must fail, pass and are
   committed before any procedure here reads a real target. If the preference rule prefers a
   worse challenger more than 6.46 % of the time on the calibration bed, it is not adopted and
   only "the baseline is rejected in the direction of the challenger" is ever stated.

10. **pyCSEP stays the engine and the pin stays 0.8.0.** The Poisson tests and the paired T- and
    W-tests keep being computed, under their own names, as columns for comparison with other
    CSEP experiments, and decide nothing. Reference sets are pyCSEP catalogue forecasts, the
    count statistic is pyCSEP's, and the new module is written to be offered upstream.

11. **Published results are annotated, never silently recalculated.** No published number is
    edited or removed. Each affected claim gets a label from a fixed vocabulary and a pointer; a
    result under this ADR is a new result with a new id, shown beside the old one; one ledger
    file lists every annotation and a gate keeps it in step with the documents.

12. **No new promotion verdict is issued under the present statistics.** The rule in
    `models/promotion.py` continues to recompute the verdicts already published. A successor to
    ADR-0040 adopting decisions 2 and 3 is to be accepted before the California schedule is
    extended.

## Consequences

- Several statements now read as positive or confident will carry `interval-withdrawn`,
  `verdict-withdrawn` or `power-withdrawn`. The non-promotion of all three challengers stands: it
  rests on point estimates and a missing region.
- Some questions get the answer "not decidable on this data", in those words: an interval for
  the mean gain in Türkiye or Nepal, anything about the next large sequence, a spatial verdict
  for a grid-only model under clustering, anything in California at six windows. The design
  lists nine.
- Every test is conditional on the simulator, its fitted parameters and the maximum magnitude.
  A rejection is of the forecast as issued.
- The preference rule is unproven. Where both forecasts are wrong its error rate is measured,
  not guaranteed. Decision 9 is the safeguard.
- Reference sets are new stored artefacts: synthetic, labelled so on every record, DVC-tracked.
  Their compute cost is not yet measured and the build measures it before spending it.
- The work waits for `feat/connect-finished-components` to merge, since that branch rewrites
  the module this one extends, and for ADR-0077 and ADR-0080 before any reference set is drawn.
- `docs/ROADMAP.md` (Layer 1's bootstrap intervals, the T5 criterion, the 60-month scorecard) and
  `docs/EVALUATION_PROTOCOL.md` §§ 4 and 10 describe the superseded objects. Their owners revise
  them when this record is accepted; this record edits neither.

## Alternatives considered

- **Keep the T-test or the block bootstrap and widen it.** Rejected: there is no width to
  widen. The failure is the reference distribution, not its scale.
- **Diebold–Mariano on window totals, or subsampling for infinite variance.** Rejected as a
  primary procedure: the first assumes a finite variance, and the second is an asymptotic method
  whose size at 55 windows nothing opened for this record establishes. Both are scored in
  calibration, and either may be adopted later if it passes.
- **Sign, Wilcoxon, median or trimmed-mean tests.** Rejected: an empty window is won by the
  forecast with the smaller total, so these reward under-forecasting, and none tests the mean.
- **A negative-binomial count test.** Rejected: it needs a variance supplied from outside, and
  for these fits the variance is the quantity that may not exist.
- **Simulate whole schedules and re-issue both forecasts on each.** Exact, and the right check
  on a synthetic bed, where the design uses it. Rejected for real schedules: it needs every
  challenger re-run on tens of thousands of simulated histories, and the window-conditional
  rank gives an exact test without that.
- **A likelihood-ratio e-process as the decision.** Valid under any tail and any stopping rule,
  and kept as a monitoring statistic. Rejected as the decision because one window can make it
  arbitrarily large, which is the property this ADR exists to remove.
- **Wait for more sequences and publish nothing new.** Rejected: the exposed statements are
  published now, and annotating them does not need more data.
