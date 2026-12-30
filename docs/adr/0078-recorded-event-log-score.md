# ADR-0078 — The recorded-event log score: what is scored where a catalogue is incomplete, and what it is not

- **Status:** proposed
- **Date:** 2026-12-25 (UTC)
- **Keeps:** [ADR-0073](0073-etas-i-issuance-and-likelihood.md) decision 2 (an ETAS-I log-likelihood is refused). Nothing here lifts it.
- **Implements:** stage S1 of `docs/FORECASTER_DESIGN.md` (commit `2ad30ff`), as amended by the two calendar decisions recorded below
- **Uses:** [ADR-0065](0065-block-bootstrap-intervals.md) (block-bootstrap intervals), [ADR-0075](0075-earthquakenpp-adapter-and-split-policy.md) (the dense benchmark and its splits)
- **Evidence:** `docs/evidence/recorded_event_engine_checks.json` and, for § Why two gates were not met, `docs/evidence/recorded_event_gate_diagnosis.json`. **Every number in this ADR is SYNTHETIC unless it says otherwise**

## In short

- The score, its compensator and its leakage controls are built and checked on SYNTHETIC
  catalogues. No model was fitted to real rows and no real catalogue was scored.
- **ETAS-I scores below plain ETAS on this score**, at true parameters, on SYNTHETIC catalogues made
  from ETAS-I's own assumptions: −0.0039 nats per target [−0.0048, −0.0030].
- **Three of the design's gates are open**: S1(c) was not run, S1(f) is not met by the exact pass, and S2(a) is not met. The
  two halves of S1(e) come from two runs: the ratio half is met on 4,000 fresh catalogues declared
  beforehand, not on the 200 the gate names, where it was not met; the time-rescaling half is met on
  the original 200. Thresholds are unchanged. § The design's gates lists all of them.
  **Since 2026-12-30 only S2(a) is open:** a fast pass meets S1(c) and S1(f) on rows before 1998
  ([ADR-0088](0088-fast-recorded-event-score.md), proposed).
- **On these catalogues half of plain ETAS's loss, which S2(a) asks for, is not there to be recovered**
  from recorded events. At the true parameters, an estimate that errs high puts the most any forecaster
  could recover at 34 % [31 %, 37 %], averaged over 60 catalogues.

## Context

ADR-0073 made ETAS-I issuable and kept its likelihood refused: the exact form sums over events
nobody recorded, and the obvious substitute is biased. Track T5 still has to compare plain ETAS
with ETAS-I on a dense catalogue in which completeness drops after every large event, and a
comparison needs one number per model computed by one rule.

This ADR defines that number, names it so that it cannot be mistaken for a likelihood, records the
code that computes it, and reports what was measured about it on SYNTHETIC catalogues. One of
those measurements is a negative result about ETAS-I itself (§ The result that matters).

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
own best factor per level; and the leverage `L = Σ_{l≥1} (C_{A,l} − C_{B,l}) / N`, over the raised
levels only, where `C_{M,l}` is the part of the compensator spent at level `l`. `G` moves by `−e·L`
when the thinning in raised steps carries a common relative error `e`. Level 0 is left out because
its thinning is 1 by definition and cannot be wrong.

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
4. **The curve and the magnitude law are injected, and one curve serves everything.** The engine
   fits neither. The level function must start no later than the catalogue's first row, and the
   engine compares it with the level stated for *every* row before the end of the window, targets or
   not and auxiliary rows included: a level wrongly too high would silently drop a target, and a
   wrong level on an earlier row would change its source weight. Within 1e-9 day of a fall of the
   level a row may carry the value of either side. Where a raw curve is given, for E1s, each level must be that
   curve snapped to the grid. **The level function is verified only
   at rows, and the raw curve only to one magnitude bin.** The engine does not see an error between
   rows, where the compensator integrates the level, nor a curve that is wrong everywhere in the
   same way. Callers with recorded rows must therefore go through `scoring_inputs` and not
   assemble a catalogue, a level function and a detection law themselves. `rupture.pipelines.recorded_event_inputs` derives all of it from one curve and one set of
   rows, and refuses a curve or a magnitude law fitted on rows inside the window unless the caller
   states that the window is being fitted. A row outside the region is refused too.
5. **Leakage is excluded by construction and asserted on bits.** A source is used only if its
   time, in integer nanoseconds derived from its day, is strictly less than the target's, so of two
   rows with one timestamp neither is a source or a curve trigger for the other. Every pair sum is
   done in arrays of one fixed shape, sources in blocks in time order, short blocks padded with rows that
   contribute an exact zero, block sums added in sequence. Everything else computed row by row is either looked up in a table
   with one entry per magnitude bin or evaluated in blocks of one fixed length
   (`rupture.domain.fixed_blocks`), and no matrix product is used. No row at or after `t` can change
   the shape of an array, the position of a number in it or the order of an addition.
6. **One calendar, enforced in the engine.** A catalogue is either SYNTHETIC by name, with no
   calendar, or it states its origin and how far it was read. For every other dataset name, known
   or not, the engine refuses a claimed read past **1998-01-01**, a row at or after it, and a
   scoring window that ends after it (`ReadLimitError`; no number is returned). The SYNTHETIC label
   is trusted; the engine cannot detect real rows given that name. The limit is the start
   of ComCat_25's validation period, applied to all Californian data because the benchmark's
   datasets hold largely the same earthquakes. The loader (`rupture.pipelines.recorded_event_data`)
   takes the same constant from `rupture.domain.recorded_events` and adds the 2007-01-01 cut of the
   test period. Moving either is a decision for its own ADR.
7. **Agreement with the pinned package is a test, in a mode used for nothing else.**
   `mode="package-equivalence"` reproduces the package's conventions: its distance cut, a
   compensator over the whole plane, its region area. The exact mode has no distance cut and
   integrates each kernel over the region. The comparison runs on a SYNTHETIC catalogue, because
   the committed ADR-0066 fixture is Californian 2018–2019 and may not be read by anything that
   tests this score. The pinned commit predates upstream's rewrite of its variable-completeness path,
   so it was also compared with release 4.1.0 under a raised curve
   ([`evidence/etas_pin_regression.json`](../evidence/etas_pin_regression.json)): identical at the
   starting parameters, and fitted parameters within 0.11 %, on three stand-in cases (two on
   ComCat_25 rows of 1988–1989, one SYNTHETIC). The published ETAS-I fits were not rerun.
8. **Acceptance thresholds are constants in `pipelines/recorded_event_checks.py`, pinned by a test.** They were taken from the
   design (`2ad30ff`) and from the specification written for this ADR, and were committed together
   with the evidence. The history therefore does not show that they preceded the runs; only those of
   the design can be checked against an earlier commit. A threshold that is not met is reported as
   not met. Two were, below; the ratio half of one, S1(e), was then met by a larger run declared beforehand.
9. **E1 is not presumed to be the stronger reference** *(proposed; the owner decides)*. On this
   score, at true parameters, on catalogues built from ETAS-I's own assumptions, E1 scores below
   E0. Until that is overturned by fitted models on real training data, a result reported against
   E1 is also reported against E0, and the comparator of record is whichever scores higher on the
   training period. See the next section.
10. **Evaluations that outlast one command are checkpointed.** `Checkpoint` keeps partial block
    sums on disk under a fingerprint of every input, the magnitude grid and the engine's own source
    code included; a resumed evaluation returns the same bits as an uninterrupted one, and a test
    asserts it.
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
per target). The last column is the share of the variance that one of the 200 catalogues supplies:

| Comparison | Gain, nats per target | 95 % interval | Largest single share |
|---|---|---|---|
| all-source over E0 | +0.0257 ± 0.0020 | [+0.0219, +0.0299] | 0.19 |
| E1 over E0 | −0.0632 ± 0.0050 | [−0.0732, −0.0539] | 0.13 |
| in-domain sources at unit weight, over E0 | −0.0582 ± 0.0049 | [−0.0683, −0.0492] | 0.15 |
| **E1s over E0** | **−0.0028 ± 0.0006** | [−0.0041, −0.0019] | **0.68** |
| E1s over E1 | +0.0604 ± 0.0050 | [+0.0509, +0.0705] | 0.14 |

**One catalogue (number 112) carries most of the spread of the E1s results.** Without it, E1s over E0
is −0.0023 ± 0.0003 (recomputed from the per-catalogue results, which are not committed). The sign
holds; the size is known to about a factor of two.

The sum of `W·κ` over recorded rows, over the sum of `κ` over all events, is 1.007 ± 0.006, with 0.52
of the variance from the same catalogue. That is consistent with the E1s weight being unbiased for
productivity, which is what the derivation says.

What these say, and only on catalogues of this kind:

- **The design's stage S2(a) is not met at true parameters.** It asks that E1 beat E0 with an
  interval excluding zero and recover at least 50 % of E0's loss against the true model. E1 does
  neither, and E1s does neither: its recovery is negative, roughly −5 to −15 % (−11 ± 2 %, with 0.58
  of the variance from catalogue 112; −9 ± 1 % without it). The design states the gate for *fitted*
  models, which this work did not fit, so the design's stop rule is the owner's to apply once they
  are.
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

SYNTHETIC throughout. Decision 8 says where the thresholds come from.

| Check | Threshold | Measured | Verdict |
|---|---|---|---|
| All-source compensator over count, 200 hard-thinned catalogues | within 0.01 of 1 and 3 standard errors | 1.0022 ± 0.0031 | met |
| Time-rescaling residuals of the all-source intensity, KS at 0.05 | rejects in 2–9 % of catalogues | 5.5 % | met |
| PC-1: all-source over E0 | ≥ 0.03 nats, interval excludes zero; temporal part likewise positive | +0.0917 [+0.0803, +0.1042]; +0.0075 [+0.0063, +0.0088] | met |
| PC-2: calibration of the raised steps, read as the gain of the all-source model over itself halved there; computed from its count and compensator, no halved model is evaluated | within 3 standard errors and 15 % of `(c − 1 − ln c)·E[C_raised]/N` | 0.01940 ± 0.00113 against 0.02030 (−4.4 %) | met |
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

**S1(e) was not met by this run, and the threshold stands.** The estimate is 1.6 standard errors from 1, so it
is inside the three-standard-error condition and outside the 0.005 one. At this catalogue size the
standard error of 200 catalogues is itself larger than the tolerance, so this run could not have
resolved the criterion either way; that is a property of the run, not a reason to move the
number. The fitted scales average 1.02 for the background and 1.04 for triggering on about 425
fitted targets per catalogue, which is the direction a small-sample fit would push the held-out
compensator. That was tested afterwards and is not what the measurement shows: see the next section.

The evidence file of this section was written by the engine as it was before the bit-identity change
of 2026-12-26 (§ What is approximate) and was not regenerated. Six replicates, three per arm,
were recomputed with both: 10 values differ, by at most 1.3e-14 relative.

The unit tests in `tests/unit/recorded_event/` assert, on smaller seeded SYNTHETIC catalogues:
agreement with a pair-by-pair reference that integrates every Omori interval by `scipy.quad`;
agreement with the pinned package to 1e-8 relative in the mode of decision 7 (measured: at most
4.3e-13 over 112 SYNTHETIC targets); E1 bit-identical to E0 where no level is raised; E1s
equal to E1 under a hard law; the all-source model equal to E0 on a complete catalogue; window
additivity; the scaling identity; the thinning invariances **at fixed intensities** (they say
nothing about what a thinning error does once it also moves the weights and a fit); the refusals
of decisions 4 and 6; that the leakage check and the refinement check each fail when handed
something that should fail.

The generator shares four things with the scorer: the expected offspring count, the spatial scale,
the Omori distribution and the curve-to-level routines. The calibration checks above cannot see an
error in any of them. The pair-by-pair reference and the package comparison can, for the first three.

## Why two gates were not met

SYNTHETIC. `rupture.pipelines.recorded_event_gate_diagnosis`; its seeds, sizes and rules were
committed before the runs (`9595bae`), except where said. No threshold was moved.

**S1(e): the run was too small.** The same check on 4,000 fresh catalogues gives a held-out ratio of
**0.9978 ± 0.0017**, inside both conditions (0.005, and three standard errors). The rule was that this
one run decides and that no more catalogues are drawn. It passes without much room: three of its
standard errors are 0.0052. The gate asks for a point value within 0.005, and that is met. Its 95 %
bootstrap interval over catalogues is **[0.9944, 1.0013]**, which crosses 0.995, so the ratio over the
count does not by itself show the compensator to be within 0.005. Over the compensator of the true
intensity, which removes the scatter of the count, it is 0.9986 [0.9969, 1.0004]. The intervals were
not part of the declared rule. The gate names 200 catalogues and this half is met on 4,000; the
time-rescaling half was not repeated and rests on the original 200.

| Held-out compensator over that of the true intensity | 4,000 catalogues, about 430 fitted targets | 500 catalogues, 4 times the fitted span |
|---|---|---|
| E1, scales and exponent fitted | 0.9986 ± 0.0009 | 1.0008 ± 0.0016 |
| all-source model, scales fitted | 0.9993 ± 0.0008 | 1.0014 ± 0.0010 |
| E1, nothing fitted | 0.9943 ± 0.0004 | 0.9941 ± 0.0011 |

- *Established:* no excess is left. The first run's 1.0119 ± 0.0075 lies 1.8 standard errors of the
  difference above the second, which chance explains.
- *Not supported:* that fitting on few events pushes the compensator up. The all-source model, which is
  exactly right, shows no excess either, and nothing falls when the fitted span is 4 times as long
  (−0.0022 ± 0.0018). The fitted triggering scale of E1 averages 1.044 at either length (1.053 at
  the longer), and that of the all-source model 0.997. So E1's is not a small-sample effect.
  It comes with a source weight fitted below full strength: at full strength the scale averages 0.995
  (0.999 at the longer span; from per-catalogue results that are not committed).

**S2(a): half of the loss is not there to be recovered.** The best forecaster restricted to recorded
events issues the average of the true intensity over all sets of missed events that fit the record. A
particle filter estimates its score on catalogues 0 to 59 of the check. Shares are of plain ETAS's loss
against the all-source model:

| Forecaster | Share recovered | 95 % interval |
|---|---|---|
| best forecaster, estimated from below, 400 particles | −3.9 % | [−5.0 %, −2.6 %] |
| **best forecaster, estimated from above, 800 particles** | **34.4 %** | **[31.2 %, 37.2 %]** |
| missed events replaced by their expected number, place and time | −3.9 % | [−5.1 %, −2.6 %] |
| E1 | −3.7 % | [−5.6 %, −2.1 %] |

- *Established, at the true parameters of this process:* on average over catalogues the best forecaster
  that sees recorded events alone recovers less than the gate's 50 %. The estimate from above also gives
  the forecaster the missed events from before the window, so it errs in the gate's favour. It is an
  average: in 3 of the 60 catalogues the estimate from above exceeds one half.
- *Inferred, not run:* the same holds for fitted models, which are what the gate names. A fit to recorded
  events is one more forecaster that sees only those, and on average none beats the one that knows
  the true process. No fitted model was scored. If so, the gate as the design states it cannot be
  expected to pass on such catalogues. What to put in its place is the owner's decision; the
  threshold stays and the gate stays open.
- *The first rule failed and is not used.* The declared rule read the estimate from below, and by it
  the gate is also out of reach. But that estimate lies below plain ETAS (−0.0044 ± 0.0011 nats per
  target), which the best forecaster cannot do on average: 400 particles are too few. The estimate
  from above was added **after that was seen**, with its own rule, and committed before it ran
  (`df35ae1`). Where the best forecaster lies between the two is not known, nor therefore whether
  it beats plain ETAS by a useful amount.
- *Ruled out as the main cause:* that E1 loses because its weights stand on the few events that happened
  to be recorded. Replacing the missed events by their expectation, with no such weights, scores the
  same as E1 (−0.0002 ± 0.0011 nats per target).
- *Suspected, not established:* both forecasters add the average effect of missed events everywhere, while
  in truth it is concentrated in a few clusters. The logarithm then rewards the addition less at
  targets than the compensator charges for it. That fits part-strength weights doing better.
- *No bug was found.* The generator's missed events and those the filter draws agree in number, and, in
  a check that is not committed, in distance and time from the large event before them; given the true missed events the filter
  returns the engine's all-source score. The weights' bookkeeping is held to a probability known
  exactly, and the two estimates to each other on short catalogues with wide kernels.

## The design's gates

Stages S1 and S2(a) of `docs/FORECASTER_DESIGN.md` at `2ad30ff`, § 10.

| Gate | Asks for | State |
|---|---|---|
| S1(a) | per-event log rates equal to the pinned package's to 1e-8 where no level is raised, on the ADR-0066 fixture | met on a SYNTHETIC catalogue in place of the fixture, which lies past the read limit |
| S1(b) | doubling every quadrature order moves the score by less than 1e-4 nats per event | met: 1.9e-15 |
| S1(c) | far-field lumping error below 1e-3 in `ln Λ` on 1,000 random targets | met 2026-12-30 on rows before 1998 by the fast pass of [ADR-0088](0088-fast-recorded-event-score.md), which lumps nothing: 1.7e-12 |
| S1(d) | changing any event at or after `t` leaves `Λ(t)` bit-identical | met on macOS arm64 and in CI on Linux x86-64, SYNTHETIC. It failed in CI on 2026-12-25; the cause is fixed (§ What is approximate), and both CI runs at `216373c` pass |
| S1(e) | fitted E1's held-out compensator within 0.005 of 1 and 3 standard errors; time-rescaling rejections in 2–9 % | ratio half met on 4,000 fresh SYNTHETIC catalogues (0.9978 ± 0.0017 [0.9944, 1.0013]), not on the 200 the gate names, where it was 1.0119 ± 0.0075; time-rescaling half met on the original 200 (3.5 %) |
| S1(f) | one pass on SCEDC_20's rows before the cut in under 120 s and 8 GB, with the cost per retained pair written down | **open: not met by the exact pass.** 515 s and 0.44 GB on rows before 1998 (§ Cost, 2026-12-27). **Met 2026-12-30 by the fast pass** of [ADR-0088](0088-fast-recorded-event-score.md), rows before 1998: 62 to 72 s, 0.40 GB, 20 to 24 ns per pair |
| S2(a) | fitted E1 beats E0 and recovers at least half of E0's loss | **open: not met** at true parameters, not run on fitted models. At true parameters the half it asks for cannot be recovered on average on these catalogues (§ Why two gates were not met) |

## What is approximate

- **The first-order sphere correction** to the radial kernel mass, used by the brute-force
  reference; the engine's own boundary integral is done in an azimuthal-equidistant plane about
  each source. The two agree to 2.0e-8 on the 200 sources above.
- **Bit-identity under changes at or after `t`** no longer assumes that a function returns the
  same bits wherever a number sits in an array. It did until 2026-12-26, and in CI on Linux x86-64
  up to 1 rate, 2 temporal rates and 10 compensators of about 9,700 per arm differed, by at most
  34 units in the last place (about 7e-15). A deliberate look-ahead differs by more than a million.
  **The cause found is one matrix product**, in the detection weights of E1s: BLAS rounds a row by
  its place among the rows and by how many follow. In an x86-64 container the old code differed in
  10 of 7,109 compensators for E1s and in none for E0 or E1; the new code differs in none. numpy's
  own functions showed no dependence on position there, but that processor offered no AVX, and CI's
  may differ. So the code no longer relies on them either: a test makes numpy's elementwise functions
  round by array shape and position and still finds no differing bit. That test fails on the old
  code, on any machine.
- **In the soft arm**, an event just above the hard curve is detected with probability `Φ(2)`,
  0.977, not 1, so the all-source intensity times `q` is slightly miscalibrated there by
  construction (0.9973 ± 0.0028 over the count).
- **Every event above the curve is assumed recorded.** Where that fails, a model fitted on this
  score can absorb the shortfall through the Omori `c`. This is a property of the curve, which is
  not this ADR's to accept.

## Cost

One exact pass of E1 over ComCat_25 rows before 1998-01-01, single thread, on a shared laptop. These
were the only real rows the engine had read until 2026-12-27 (below). Parameters and curve were declared for timing (the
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

**Added 2026-12-27.** The script behind that table was not kept in the repository, so the figure could not be
repeated. `python -m rupture.pipelines.recorded_event_timing` now does it, with the same declared parameters, law
and curve. One exact E1 pass each, single thread, one call, rows before 1998-01-01, on a heavily loaded laptop (Apple M4, Mac16,13);
no score was printed:

| | ComCat_25 | SCEDC_20 |
|---|---|---|
| Rows; sources; targets; level pieces | 55,633; 54,333; 39,511; 197,319 | 73,776; 71,371; 59,035; 279,924 |
| Processor time of `evaluate` (wall time) | 334 s (470 s) | 515 s (633 s) |
| of which the pair sum | 71 s | 118 s |
| of which the compensator over raised levels | 200 s | 339 s |
| of which the kernel mass | 63 s | 58 s |
| Target-source pairs, all evaluated; cost of each in the pair sum | 1.37 billion; 52 ns | 2.47 billion; 48 ns |
| Peak memory | 0.31 GB | 0.44 GB |

The counts for ComCat_25 repeat the first table exactly; the processor time is 20 % higher, and the cause was not
looked for. **A shortcut for distant events can speed up only the pair sum, 21 to 23 % of the pass.** Gate S1(f)
is out of reach without a faster compensator.

**Added 2026-12-30.** [ADR-0088](0088-fast-recorded-event-score.md) (proposed) adds one, as `EngineOptions(method="fast")`.
On a Mac mini M4 the SCEDC_20 pass takes 62 to 72 s of processor time where the exact pass takes 196 to 318 s,
depending on load. Both gates it bears on, S1(c) and S1(f), are met on rows before 1998. The exact pass stays the default
and the reference. The statements in this ADR that there is no fast path, and that S1(c) and S1(f) are open, describe the
state before that date.

The kernel mass was also checked at 200 of these source positions, 50 of them within 5 km of the
boundary of the benchmark's own polygon: largest error against brute force 8.5e-8 (limit 1e-6),
and doubling the quadrature moves `Σκ·P` by 1.7e-12 relative (limit 1e-8).

## What was not built

- **No fit of a model**: not E0-R (E0's form fitted on this score), not polished E1 or E1s, not the
  design's E2. The S1(e) check above refits two scales and an exponent and nothing else. Therefore
  none of the fitted controls (PC-3, PC-4, the three-way split on fitted models).
- **No fast path.** Every number comes from the exact pass, so the fast-against-reference check has
  nothing to compare.
- **No analytic gradients**, and so no polish of a fit. A polish by finite differences would stop
  before convergence and could decide the sign of differences of 0.001 nats.
- **No refit under a perturbed thinning.** Decision 11 needs it before a fitted gain is claimed.
- **No score of any real catalogue**, in-sample or otherwise; training rows were read for § Cost
  only. The validation period, 1998–2007, was not read.
- **The random-productivity model** is out of scope and absent.

## Consequences

- T5 has one scoring rule for E0, E1 and E1s that cannot read past a row's own instant and cannot
  be pointed at the validation period by accident.
- A fitted completeness curve reaches the engine by one call (`scoring_inputs`), tested on SYNTHETIC
  rows only.
- The reference the design calls "the incompleteness baseline" is, on this evidence, not known to
  be better than plain ETAS on the score built for it. A challenger that beats E1 alone has shown
  less than the design assumed. Decision 9 is the proposed guard.
- Three design gates are open: S1(c), S1(f) and S2(a). Fitted comparisons should wait for them, and
  S2(a) needs a decision and not only a run, because its 50 % is out of reach here at true parameters.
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
  inverted weights would pass it too, so it measures the fit and not the model.
