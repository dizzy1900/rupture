# ADR-0078 — The recorded-event log score: what is scored where a catalogue is incomplete, and what it is not

- **Status:** proposed
- **Date:** 2026-12-25 (UTC)
- **Keeps:** [ADR-0073](0073-etas-i-issuance-and-likelihood.md) decision 2 (an ETAS-I log-likelihood is refused). Nothing here lifts it.
- **Implements:** stage S1 of `docs/FORECASTER_DESIGN.md` (branch `feat/forecaster-design`, commit `2ad30ff`), as amended by the two calendar decisions recorded below
- **Uses:** [ADR-0065](0065-block-bootstrap-intervals.md) (block-bootstrap intervals), [ADR-0075](0075-earthquakenpp-adapter-and-split-policy.md) (the dense benchmark and its splits)
- **Evidence:** `docs/evidence/recorded_event_engine_checks.json`. **Every number in this ADR is SYNTHETIC unless it says otherwise**

## Context

ADR-0073 made ETAS-I issuable and kept its likelihood refused: the exact form sums over events
nobody recorded, and the obvious substitute is biased. Track T5 still has to compare plain ETAS
with ETAS-I on a dense catalogue in which completeness drops after every large event, and a
comparison needs one number per model computed by one rule.

This ADR defines that number, names it so that it cannot be mistaken for a likelihood, records the
code that computes it, and reports what was measured about it on SYNTHETIC catalogues. One of
those measurements is a negative result about ETAS-I itself, and it is stated in § The result that
matters.

No real catalogue was scored. The only fitting done is three numbers per SYNTHETIC catalogue (two
scales and the weight exponent) for one check; no model of record was fitted. The curve and the
magnitude law are inputs.

## Definition

Magnitudes lie on a grid of width `δ` from `m_ref`; bin `k` holds `m_ref + kδ`.

**The magnitude law** is a pmf `p_k` over bins, shared by every model. Its tail is
`q_l = Σ_{k≥l} p_k` and its productivity tail is `A_l(α) = Σ_{k≥l} p_k e^{αkδ}`, with
`α = a − ργ`.

**The level** `l(t)` is the lowest bin the curve declares complete at `t`. It is a function of the
rows recorded *strictly before* `t` and of nothing else: each earlier row `j` contributes
`m_j − a_c − b_c log10(t − t_j)`, the largest contribution is floored at `m_ref` and snapped up to
the grid. Because it looks only backwards, `1{k ≥ l(t)}` is known just before `t`.

**The domain.** A *target* is a recorded row inside the window and the region whose bin is at or
above its level, `k_i ≥ l(t_i)`. Rows below the curve are never targets. Whether they are *sources*
is each model's business.

**The score** of model `M` on a window `W = [T0, T1)` and region `A`:

```
S_M(W) = Σ_targets [ ln Λ_M(t_i, x_i) + ln p_{k_i} ]  −  C_M(W)
C_M(W) = ∫_W q_{l(t)} · Λ̄_M(t) dt
Λ̄_M(t) = μ0·|A| + Σ_{j: t_j < t} ω_j · κ_j · P_j · h(t − t_j)
Λ_M(t,x) = μ0 + Σ_{j: t_j < t} ω_j · κ_j · h(t − t_j) · s_j(|x − x_j|)
```

`κ_j` is the expected number of direct aftershocks of source `j`, `h` the normalised tapered Omori
density, `s_j` the normalised spatial density and `P_j` the share of `s_j` that lies inside `A`.
These are the pinned `etas` package's kernel factored as a count times two densities. The mark
term `Σ ln p_{k_i}` is the same for every model and cancels from every difference.

**The models** differ only in which recorded rows are sources and in the weight `ω_j`:

| Name | Sources | Weight | Status |
|---|---|---|---|
| **E0**, plain ETAS | every recorded row | 1 | reference |
| **E1**, recorded-event ETAS-I | rows at or above the curve | `w_l = A_0(α) / A_l(α)` for the level `l` the row was judged by | reference |
| **E1s**, soft recorded-event ETAS-I | every recorded row | `W(t_j) = A_0(α) / Σ_k p_k π_k(t_j) e^{αkδ}` | **secondary** |
| all-source | every event, recorded or not | 1 | SYNTHETIC only; no real catalogue has these rows |

`π_k(t)` is the probability, under a soft detection law fitted elsewhere, that an event in bin `k`
at `t` is recorded. `W` is derived, not tuned: `π_k(t)` depends only on earlier rows and
magnitudes are independent of the past, so `E[1{recorded}·W(t)·κ_k] = Σ_k p_k κ_k`, the
complete-process mean. With a hard law `π_k = 1{k ≥ l}` it is `w_l` exactly, and the code asserts
that E1s then equals E1. The other unbiased weight, `1/π_k` per row, tends to 1 for every recorded
row in the hard limit and compensates for nothing; requiring reduction to E1 selects `W`. E1s has
the same domain, targets, thinning and compensator routine as E0 and E1.

**Gains.** `G(A, B) = (S_A − S_B) / N` in nats per target. Three derived forms are computed from
the same table: `G^(1)`, each model first rescaled by its own best global factor; `G^(L)`, by its
own best factor per level; and the leverage `L = (C_A − C_B)/N`, which is how far `G` moves per
unit relative error in a common thinning.

## What it is, and what it is not

It **is** a one-step-ahead logarithmic score for forecasts of recorded events on the domain the
curve declares: for each model, the partial log-likelihood of the in-domain events given the whole
recorded catalogue as history. Using sub-curve rows as history keeps it proper. It assumes every
event above the curve is recorded.

It is **not**:

- **the likelihood of the ETAS-I generative model.** That needs a sum over unrecorded events.
  ADR-0073 refuses it and `log_likelihood()` still refuses under ETAS-I. No function, class,
  argument or variable in `rupture.scoring.recorded_event` or `rupture.domain.recorded_events` has
  `likelihood` in its name, and a test fails if one appears;
- **the pinned package's EM objective**, nor ADR-0046's quantity. It agrees with the package only
  in the special mode and case described under decision 7;
- **comparable across curves, magnitude laws, regions or catalogues**, or with any published
  benchmark value. The domain changes with the curve, so a score under one curve and a score under
  another are scores of different events;
- **a measure of how well a model forecasts earthquakes that occur.** It scores the rows a network
  recorded;
- **the model of Mizrahi et al. (2021)**, which estimates a rate-dependent detection probability
  jointly with the triggering parameters (`lmizrahi/petai`). E1 is this repository's ETAS-I: a
  *declared* `Mc(t)` curve. Neither is to be called by the other's name. Nothing here implements,
  reproduces or is compared with that model.

## Decision

1. **The quantity is `recorded_event_log_score`**, in `src/rupture/scoring/recorded_event/`, with
   its record types in `src/rupture/domain/recorded_events.py`. The package imports `rupture.domain`,
   numpy and scipy and nothing else; a test walks its imports.
2. **One formula and one compensator routine serve every model.** A model is a source set and a
   weight rule (`IntensityModel`). Nothing a model supplies can change the targets, the thinning or
   the region.
3. **E1s is built and is secondary.** It appears beside E0 and E1 in the positive control. No claim
   is to rest on it alone.
4. **The curve and the magnitude law are injected.** The engine fits neither. It refuses a
   catalogue whose stated levels disagree with the level function it is given, except within
   1e-9 day of a step edge.
5. **Leakage is excluded by construction and asserted on bits.** A source is used only if its
   time, in integer nanoseconds, is strictly less than the target's, so of two rows with one
   timestamp neither is a source or a curve trigger for the other. Every pair sum is done in
   arrays of one fixed shape, sources in blocks in time order, short blocks padded with rows that
   contribute an exact zero, block sums added in sequence. No row at or after `t` can change the
   shape of an array, the position of a pair in it or the order of an addition.
6. **One calendar, enforced in the engine.** A catalogue is either SYNTHETIC by name, with no
   calendar, or it states its origin and how far it was read. For every other dataset name, known
   or not, the engine refuses a claimed read past **1998-01-01**, a row at or after it, and a
   scoring window that ends after it (`ReadLimitError`; no number is returned). This is the start
   of ComCat_25's validation period, applied to all Californian data because the benchmark's
   datasets hold largely the same earthquakes. The 2007-01-01 cut is the loader's
   (`rupture.pipelines.recorded_event_data`); moving either is a decision for its own ADR.
7. **Agreement with the pinned package is a test, in a mode used for nothing else.**
   `mode="package-equivalence"` reproduces the package's conventions: its distance cut, a
   compensator over the whole plane, its region area. The exact mode has no distance cut and
   integrates each kernel over the region. The comparison runs on a SYNTHETIC catalogue, because
   the committed ADR-0066 fixture is Californian 2018–2019 and may not be read by anything that
   tests this score.
8. **Acceptance thresholds are constants in `checks.py`, pinned by a test.** A threshold that is
   not met is reported as not met. Two are, below.
9. **E1 is not presumed to be the stronger reference** *(proposed; the owner decides)*. On this
   score, at true parameters, on catalogues built from ETAS-I's own assumptions, E1 scores below
   E0. Until that is overturned by fitted models on real training data, a result reported against
   E1 is also reported against E0, and the comparator of record is whichever scores higher on the
   training period. See the next section.
10. **Evaluations that outlast one command are checkpointed.** `Checkpoint` keeps partial block
    sums on disk under a fingerprint of every input; a resumed evaluation returns the same bits as
    an uninterrupted one, and a test asserts it.

11. **How a gain is reported.** `G`, `G^(1)`, `G^(L)`, `L` and the calibration ratios in raised steps
    are reported together. A positive `G` with `G^(L) ≤ 0` is described as a level effect, not as
    skill at placing events. A gain is claimed only if its lower interval bound exceeds `e_q·|L|`,
    where `e_q` is the upper bound of the *out-of-fold* relative error of the thinning, never its
    in-sample value (which is zero by construction) and never its point value. That bound holds at
    fixed intensities. For fitted models the threshold is instead the largest change in the gain
    when every model is refitted under a law perturbed by `e_q`. That refit has not been built, so
    no fitted gain can be claimed yet.

## The result that matters

SYNTHETIC. ADR-0073's generator and parameters (`α = 1.0`, `β = ln 10`), a 4° box, bins 3.0 to
7.4, 800 days of which 100 are auxiliary, curve offset 2.0 and decay 0.75, seed 20261227, 200
catalogues per arm, every model at the **true** parameters, no fit. Intervals are 95 % percentile
intervals over catalogues.

**Hard thinning by the scoring curve** (106,636 targets; 15.4 % of events missed; 10.4 % of
targets in raised steps; largest E1 weight 18.4):

| Comparison | Gain, nats per target | 95 % interval | Temporal part |
|---|---|---|---|
| all-source over E0 | +0.0917 ± 0.0062 | [+0.0803, +0.1042] | +0.0075 ± 0.0006 |
| **E1 over E0** | **−0.0039 ± 0.0005** | [−0.0048, −0.0030] | −0.0000 ± 0.0003 |
| E1 weight to the power 0.25, over E0 | +0.0009 ± 0.0001 | [+0.0007, +0.0011] | +0.0006 ± 0.0001 |
| E1 weight to the power 0.5, over E0 | +0.0009 ± 0.0002 | [+0.0005, +0.0013] | +0.0010 ± 0.0001 |
| E1 weight to the power 0.75, over E0 | −0.0005 ± 0.0003 | [−0.0011, +0.0001] | +0.0009 ± 0.0002 |
| E1 weights shuffled between sources, over E1 | −0.0023 ± 0.0006 | [−0.0034, −0.0012] | −0.0021 ± 0.0004 |
| E1 weights inverted, over E1 | −0.0043 ± 0.0009 | [−0.0060, −0.0026] | −0.0034 ± 0.0005 |

E1 is ahead of E0 in 24 % of catalogues. E1 recovers **−4.2 % [−5.5 %, −3.2 %]** of E0's loss
against the all-source model.

**Soft thinning** by a probit law of width 0.2 magnitude units around the same curve, with rows
recorded below the curve (108,809 targets; 7.8 % of events missed; 0.079 recorded sub-curve rows
per target):

| Comparison | Gain, nats per target | 95 % interval |
|---|---|---|
| all-source over E0 | +0.0257 ± 0.0020 | [+0.0219, +0.0299] |
| E1 over E0 | −0.0632 ± 0.0050 | [−0.0732, −0.0539] |
| in-domain sources at unit weight, over E0 | −0.0582 ± 0.0049 | [−0.0683, −0.0492] |
| **E1s over E0** | **−0.0028 ± 0.0006** | [−0.0041, −0.0019] |
| E1s over E1 | +0.0604 ± 0.0050 | [+0.0509, +0.0705] |

The sum of `W·κ` over recorded rows, over the sum of `κ` over all events, is 1.007 ± 0.006: the E1s
weight is unbiased for productivity, as derived.

What these say, and only on catalogues of this kind:

- **The design's stage S2(a) is not met at true parameters.** It asks that E1 beat E0 with an
  interval excluding zero and recover at least 50 % of E0's loss against the true model. E1 does
  neither, and E1s does neither (it recovers −11 % [−16 %, −7 %]). The gate is restored unchanged;
  it was not replaced by one E1 could pass. The design states it for *fitted* models, which this
  work did not fit, so the design's stop rule is the owner's to apply once they are.
- **The full source weight lowers this score; part of it raises it.** A quarter or a half of the
  exponent gains about 0.001 nats per target over E0, with intervals excluding zero. The 200
  held-out fits of § Checks put the exponent at 0.32 on average (standard deviation 0.34 across
  catalogues).
- **The weights are not arbitrary.** Shuffled or inverted weights score below E1, intervals
  excluding zero. So the weights carry information about *which* sources stand for missing
  events, and still cost more than they return at full strength. A plausible reason, not tested:
  the weight is unbiased for the number of missing aftershocks and puts all of them at the
  recorded event's own time and place.
- **Discarding sub-curve rows is what costs E1 most where detection is soft.** E1 loses 0.063
  to E0, and 0.058 of that is already lost by the same sources at unit weight.

**Limits.** Catalogues of about 530 targets; a harsh curve; a square region; true parameters; one
parameter set. Nothing here says what fitted models do, what happens in a sequence large enough
for many recorded sources to share a correction, or what happens on a real catalogue. Those are
untested.

## The measured bias

ADR-0073 said the plug-in compensator, a sum over recorded sources each standing for the missed
ones, expects too few recorded events, and did not say by how much. On 2,000 SYNTHETIC catalogues
with hard thinning, at true parameters:

| Quantity | Value |
|---|---|
| E1 compensator over the all-source compensator | **0.99388 ± 0.00024** |
| E1 compensator over the recorded count | 0.9956 ± 0.0010 |
| all-source compensator over the recorded count | 1.0017 ± 0.0010 |

The E1 compensator is low by 0.61 % ± 0.02 %. That is inside the 0.02 tolerance set before the run
and is 25 standard errors from zero: a real bias of known sign and, on these catalogues, known
size. It belongs to this generator and curve. It is not a correction to apply to anything else.

## Checks

Thresholds were fixed before the runs. SYNTHETIC throughout.

| Check | Threshold | Measured | Verdict |
|---|---|---|---|
| All-source compensator over count, 200 hard-thinned catalogues | within 0.01 of 1 and 3 standard errors | 1.0022 ± 0.0031 | met |
| Time-rescaling residuals of the all-source intensity, KS at 0.05 | rejects in 2–9 % of catalogues | 5.5 % | met |
| PC-1: all-source over E0 | ≥ 0.03 nats, interval excludes zero; temporal part likewise positive | +0.0917 [+0.0803, +0.1042]; +0.0075 [+0.0063, +0.0088] | met |
| PC-2: all-source against itself halved in raised steps | within 3 standard errors and 15 % of `(c − 1 − ln c)·E[C_raised]/N` | 0.01940 ± 0.00113 against 0.02030 (−4.4 %) | met |
| Complete catalogues: E0 compensator over count | within 0.01 of 1 and 3 standard errors | 1.0017 ± 0.0032 | met |
| Complete catalogues: E1 over E0 | below zero, interval excludes zero | −0.0844 [−0.0947, −0.0750] | met |
| Complete catalogues: E0 time-rescaling, KS at 0.05 | (reported) | 9.0 % of catalogues, the upper edge of the 2–9 % range used above | reported |
| Plug-in bias, 2,000 catalogues | within 0.02 of 1; quoted whatever it is | 0.99388 ± 0.00024 | met |
| **Design S1(e): held-out compensator over count for E1 with `μ0`, `κ0` and the weight exponent fitted on the first 80 %** | within 0.005 of 1 and 3 standard errors | **1.0119 ± 0.0075** | **not met** |
| Design S1(e): held-out time-rescaling, KS at 0.05 | rejects in 2–9 % of catalogues | 3.5 % | met |
| **Design S2(a) at true parameters** | E1 beats E0, recovers ≥ 50 % of E0's loss | −0.0039; −4.2 % | **not met** |
| Leakage: 200 random instants on 4 catalogues, rows at or after `t` deleted, altered or appended; E0, E1, E1s | zero differing bits | 0 of 29,768 levels, 0 of 66,342 rates, 0 of 66,342 temporal rates, 0 of 66,342 compensator windows | met |
| Kernel mass in a polygon against brute force on the sphere, 200 sources, 50 within 5 km of the boundary | absolute error ≤ 1e-6; doubling moves `Σκ·P` by < 1e-8 relative | 2.0e-8; 9.4e-12 | met |
| Every quadrature order doubled, densification halved | score moves by < 1e-6 nats per target | 1.9e-15 at most, over 5 catalogues and 3 models | met |

**S1(e) is not met, and the threshold stands.** The estimate is 1.6 standard errors from 1, so it
is inside the three-standard-error condition and outside the 0.005 one. At this catalogue size the
standard error of 200 catalogues is itself larger than the tolerance, so this run could not have
resolved the criterion either way; that is a property of the run, not a reason to move the
number. The fitted scales average 1.02 for the background and 1.04 for triggering on about 425
fitted targets per catalogue, which is the direction a small-sample fit would push the held-out
compensator. Whether that is the cause is untested.

The unit tests in `tests/unit/recorded_event/` assert, on smaller seeded SYNTHETIC catalogues:
agreement with a pair-by-pair reference that integrates every Omori interval by `scipy.quad`;
agreement with the pinned package (below); E1 bit-identical to E0 where no level is raised; E1s
equal to E1 under a hard law; the all-source model equal to E0 on a complete catalogue; window
additivity; the scaling identity; the thinning invariances **at fixed intensities** (they say
nothing about what a thinning error does once it also moves the weights and a fit); the refusals
of decision 6; that the leakage check and the refinement check each fail when handed something
that should fail.

## What is approximate

- **The first-order sphere correction** to the radial kernel mass, used by the brute-force
  reference; the engine's own boundary integral is done in an azimuthal-equidistant plane about
  each source. The two agree to 2.0e-8 on the 200 sources above.
- **Bit-identity under changes at or after `t`** rests on one stated assumption: numpy's
  elementwise functions return the same value for the same input wherever it sits in an array.
  The pair sums do not need it. The kernel-mass and compensator passes use variable-length masked
  arrays and do. The leakage check exercises both and found no differing bit.
- **In the soft arm**, an event just above the hard curve is detected with probability `Φ(2)`,
  0.977, not 1, so the all-source intensity times `q` is slightly miscalibrated there by
  construction (0.9973 ± 0.0028 over the count).
- **Every event above the curve is assumed recorded.** Where that fails, a model fitted on this
  score can absorb the shortfall through the Omori `c`. This is a property of the curve, which is
  not this ADR's to accept.

## Cost

One exact pass of E1 over ComCat_25 rows before 1998-01-01, single thread, on a shared laptop. These
are the only real rows the engine has read. Parameters and curve were declared for timing (the
Helmstetter curve, no fit), and no score, rate or compensator was printed or kept as a result.

| | |
|---|---|
| Rows; sources; targets; level pieces | 55,633; 54,333; 39,511; 197,319 |
| Processor time, whole pass including kernel mass and start-up | 277 s |
| Wall time inside the engine, machine heavily loaded | 64 s kernel mass + 293 s sums |
| Peak memory | 0.17 GB |
| Calls | 2, resumed from a checkpoint |

The limit set beforehand was one call of at most 240 s and 2 GB, or a split into resumable calls each
within 5 minutes. **One call does not meet 240 s; the split does**, except that the first call, given
a 200 s budget for the sums, took 397 s of wall time under load for 202 s of processor time. That a
resumed pass returns the same bits is asserted on SYNTHETIC catalogues, not on this one. A polish of
300 such passes would take about 23 processor hours per model, so fitting needs the fast path and
gradients that are not built.

The kernel mass was also checked at 200 of these source positions, 50 of them within 5 km of the
boundary of the benchmark's own polygon: largest error against brute force 8.5e-8 (limit 1e-6),
and doubling the quadrature moves `Σκ·P` by 1.7e-12 relative (limit 1e-8).

## Objections raised against the specification, and how each was settled

| | Objection | Settled by |
|---|---|---|
| F1 | The fitted positive control could be passed by wrong weights; the design's S2(a) had been swapped for a gate E1 could pass | S2(a) is restored unchanged and reported as not met at true parameters. Shuffled and inverted weights and the exponent profile sit in the same table as E1. The engine takes any weight vector (`source_weight_override`), so the fitted controls can carry the same negative controls. The fitted gates (E1 − E0-R among them) were **not run** here |
| F2 | Two gates named a fixture of Californian earthquakes from 2018–2019 | The package comparison runs on a SYNTHETIC catalogue. The tests live in their own directory so that the scoring `conftest.py`, which loads that fixture, is never imported. A test parses every engine module and test and fails on any reference to `tests/fixtures/forecasting`, the benchmark loader or a CSV |
| F3, F4, F6, F7 | The curve, the magnitude law and their acceptance: tautological thinning check, no fold inside training, a width grid that stopped at its maximum, reasoning that rested on a withdrawn statistic | Not this ADR's. The engine takes the law and the curve as inputs and fits neither; `ScoreTable.with_thinning` rescoring under a perturbed law is what the out-of-fold check needs from it. The fold (fit 1981–1990, accept on 1990–1998) and the estimator are the curve track's |
| F5 | The code guard enforced 2007 where the decision needs 1998, per dataset | Decision 6: 1998-01-01 for every dataset name that is not SYNTHETIC, at construction and at the scoring window, tested for ComCat_25, SCEDC_20, SCEDC_25, SCEDC_30, WHITE_06 and an undeclared name |
| F8 | E1s was required and absent, and hard-thinned controls could not tell it from E1 | E1s is built. The soft-thinning arm records rows below the curve, so the two source rules select different rows and the models separate by 0.060 nats per target |
| F9 | "A thinning error cannot create a difference" holds only at fixed intensities | The invariance tests and this ADR say "at fixed intensities". The perturbation test that re-polishes every model under a tilted law needs fits and was **not run** |
| F10 | Finite-difference polishing would stop before convergence and decide the sign of differences of 0.001 nats | No polish was built, so no polished number exists to be wrong. Analytic gradients and the two-start convergence rule remain to be built before any fitted comparison is reported |

## What was not built

- **No fit of a model**: not E0-R (E0's form fitted on this score), not polished E1 or E1s, not the
  design's E2. The S1(e) check above refits two scales and an exponent and nothing else. Therefore
  none of the fitted controls (PC-3, PC-4, the three-way split on fitted models).
- **No fast path.** `mode="fast"` raises. Every number comes from the exact pass, so the
  fast-against-reference check has nothing to compare.
- **No analytic gradients.**
- **No score of any real catalogue**, in-sample or otherwise; training rows were read for § Cost
  only. The validation period, 1998–2007, was not read.
- **The random-productivity model** is out of scope and absent.

## Consequences

- T5 has one scoring rule for E0, E1 and E1s that cannot read past a row's own instant and cannot
  be pointed at the validation period by accident.
- The reference the design calls "the incompleteness baseline" is, on this evidence, not known to
  be better than plain ETAS on the score built for it. A challenger that beats E1 alone has shown
  less than the design assumed. Decision 9 is the proposed guard.
- Two design gates are open and reported as such: S1(e), not met as stated on small catalogues,
  and S2(a), not met at true parameters and not yet run on fitted models.
- The engine costs time on a real catalogue; see § Cost.

## Alternatives considered

- **Name it a likelihood and footnote the difference.** Rejected: ADR-0073 refuses that word for a
  reason, and a footnote does not survive being quoted.
- **Sum the compensator over recorded sources with the issuance weight and call the result
  ETAS-I's likelihood.** That is E1's compensator. It is biased by a measured 0.61 % here, and the
  bias has the sign ADR-0073 predicted.
- **Weight each recorded row by `1/π_k`.** Unbiased, undefined below a hard curve, and equal to 1
  above it. It would make E1s differ from E1 where the two should agree.
- **Per-dataset read limits.** Rejected for the reason decision 6 gives.
- **Replace S2(a) by a gate on fitted E1 against true-parameter E1.** Rejected: shuffled and
  inverted weights pass it (objection F1), so it measures the fit and not the model.
