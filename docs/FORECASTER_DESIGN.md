# Forecaster design for track T5 — RP-ETAS-I

**Status: proposed, not accepted. No model in it has been fitted to or scored on a real catalogue.**
Written 2026-12-24 and last revised 2026-12-25 (UTC). Every number below carries one of four labels,
and a number without a label is a defect in this document:

- **[repo]** — measured in this repository's evidence; the file is named, with its branch where it is
  not on `main`.
- **[source]** — stated by a source opened while writing this document (§ 15 lists them with URLs).
  Web pages were read through a summarising fetch tool, so a figure tagged this way must be checked
  against the primary PDF before it is quoted anywhere else.
- **[arith]** — arithmetic done for this document from stated assumptions. Not a measurement.
- **[judgement]** — an estimate with no measured basis. Labelled so it cannot be mistaken for one.

Roadmap track T5 (`ROADMAP.md` § 5) asks for a catalogue forecaster that beats **ETAS-I**, not
ETAS. Three designs were proposed for it. This document judges them, chooses one, and specifies it
far enough for an engineer and a seismologist to start work and to know when to stop. The review
did not change which design is chosen. It changed what is built first, what the challenger has to
beat, which data may be touched before the registered read, and what may be written if it wins.

**What exists on 2026-12-25.** Parts of stages S0 and S1 (§ 10) are built on other branches. None is
merged. A branch listed without a pull request had not been pushed to GitHub on that date.

| Part | Where | State |
|---|---|---|
| ETAS-I issuance (E1p's weights) | proposed ADR-0073, pull request 11 (`feat/comparators-and-etas-i`) | built; checked on SYNTHETIC catalogues |
| Dense-benchmark audit and loader | proposed ADR-0075, `feat/dense-benchmark` | built; no model scored |
| S0(a) pinned package against upstream 4.1.0 | `feat/recorded-event-scoring`, commit `c246003` | within tolerance on ComCat_25 1988–1989 and a SYNTHETIC catalogue, not on the fixture the gate names (§ 13 item 9) |
| S0(b) capped source weight | draft ADR-0079, `wip/recorded-event-scoring` | derived; its synthetic results are not written up |
| S0(c) calendar-cut loader | `feat/recorded-event-scoring` | built; it also refuses everything from 1998-01-01, so that validation cannot be read by accident |
| Mc(t) curve for ComCat_25 | `feat/recorded-event-scoring` | fitted on D-fit, checked on D-score; fails the criterion of § 4.3 as far as that can be evaluated (§ 13 item 10) |
| S1 recorded-event score for E0 and E1 | proposed ADR-0078, `feat/recorded-event-scoring` | built. **S1(e) is not met** on SYNTHETIC catalogues: held-out compensator ratio 1.0119 ± 0.0075 against a tolerance of 0.005 |
| S2(a) positive control | proposed ADR-0078 | **not met** on SYNTHETIC catalogues at true parameters: E1 scores below E0 (§ 13 item 11). Untested on fitted models, which is how the gate is stated |
| Deterministic expected counts (§ 7.4) | proposed ADR-0077, `feat/etas-expected-rate` | built for ETAS and ETAS-I; nothing calls it |
| Batched simulator (S5) | `feat/batched-etas-simulator` | written; its declared checks have not been run |
| Completeness field Mc(x, t) | proposed ADR-0074, `feat/completeness-field` | estimated from data after the cut, so not usable here (§ 16.3) |
| E2, C1, C2, C3, P, RP-ETAS-I | — | not built |

## 0. The decision in one page

**Recommendation: build the reference ladder and three simple adaptive comparators now. Build
RP-ETAS-I only if a gate at stage S2 says there is room for it. On the productivity exponents
published for California the room is at or below this design's own relevance threshold.**

**Chosen challenger: RP-ETAS-I** — a hard-threshold ETAS-I in which every earthquake's aftershock
productivity is a latent random variable, estimated online from the aftershocks it has produced so
far (corrected for the ones the network could not have recorded) and partially pooled over its
neighbourhood. It adds **four** parameters to **E2**, the strengthened ETAS-I defined in § 4.3, and
equals E2 exactly when two of them are zero. E2 is this repository's model. It is not ETAS-I as
published by Mizrahi et al. (2021) and it is not the ADR-0066 fit; § 4.5 lists what separates
them. The compensator is closed form and the model simulates by branching without thinning.

**Why this one of the three.** All three proposals expect about the same thing: a gain over a
properly specified ETAS-I of roughly 0.02 nats per event, with zero well inside the range
**[judgement, all three authors]**. What separates them is how early each can be stopped and what
a null would mean:

- RP-ETAS-I tests **one mechanism with one headline parameter**, and its ceiling can be computed
  from the baseline's own fit (§ 3.1). It can therefore be stopped **before any of it is written**.
- After that gate, a three-arm synthetic experiment and one score on a training fold decide it,
  for about 50–100 core-hours (§ 11). The first version of this document said "one laptop-day".
  That was wrong.
- Its null bounds the forecast value of per-source productivity state. Whether that is also a
  bound on *physical* productivity scatter depends on a synthetic control that has not been run
  (§ 11, Part A, arm A3).

The first version gave one more reason: a sign prediction for the productivity exponent α. It is
withdrawn (§ 4.7).

**What an adversarial review changed** (§ 16 gives each objection and what was done with it):

1. **One calendar cut.** No fit, score, oracle, curve check or gate uses any Californian event at
   or after 2007-01-01 before the registered read, from any catalogue. The first version scored
   and fitted on SCEDC_20's 2005–2014, which lies inside ComCat_25's test period and contains
   El Mayor–Cucapah. That was a leak across catalogue names (§ 8.1).
2. **A simpler change to ETAS-I gets the first chance.** Three adaptive comparators with no
   per-event state are built before the filter. RP-ETAS-I must beat the best of them, not a
   baseline frozen for 13 years (§ 4.3).
3. **A ceiling gate before the filter is written.** At the exponents published for California
   (α/β = 0.41–0.46, branching ratio 0.93–0.95) the known-parentage ceiling on learnable parents
   is 0.014–0.022 nats per event **[arith]**, against a relevance threshold of 0.02 and before
   anything is subtracted (§ 3.1). Stage S2 measures α/β on ComCat_25 and stops level 1 if the
   ceiling is below the threshold.
4. **Power is stated through the whole chain of gates** (§ 8.3). If the between-window spread is
   0.10 nats per event, a true gain of 0.02 reaches a registered positive claim about 2 times in
   100 and a true gain of 0.05 about 78 times in 100 **[arith]**.
5. **Pooling may not make the simulated process supercritical** (§ 4.4). At published branching
   ratios that leaves it 3–5 % of upward room.
6. **"Beats ETAS-I" is a sentence this design may not write** unless the published
   detection-probability model is scored beside it and beaten. Otherwise the claim is "beats a
   hard-threshold ETAS-I variant" (§ 8.2).

**What the reader should expect.** The most likely outcome is that the build stops at the S2
ceiling gate or in S3, with a measured bound **[judgement: about four chances in five, roughly
half of them at the S2 gate]**. That is a deliverable under principle 7. Stages S0–S2 produce the
ETAS-versus-ETAS-I measurement on a dense catalogue that the roadmap already calls worth publishing
on its own, and an adaptive reference that every later catalogue challenger will have to beat.

**Fifteen decisions this design needs** are in § 13. Three matter most. The roadmap's success
criterion cannot be met as written with data this repository is licensed to use. On synthetic
catalogues ETAS-I scores *below* plain ETAS on the score chosen here, so the comparator set may be
missing its strongest member. And proposed ADR-0082 would not allow the interval this design's
verdict rests on until that interval is shown to hold its level.

## 1. What is known, and how well

### 1.1 From this repository

| Fact | Source | Label |
|---|---|---|
| Three challengers (neural point process, gridded ConvLSTM, log-linear ensemble) were scored against plain ETAS; none was promoted. The neural point process gained +0.394 nats/event in Türkiye with 1 paired-T win in 10 windows and lost 0.346 in Nepal | `reports/CHALLENGER_EVALUATION.md` | [repo] |
| The only positive result (Türkiye ensemble, +0.335) came from the smoothed-seismicity spatial field: flattening that field collapses the gain to +0.032 | same | [repo] |
| Türkiye's 55 windows carry 1.8 effective windows (Kish); 160 of 217 target events are one sequence | ADR-0065 | [repo] |
| A fit across the cutoff manufactures +0.31 to +2.16 nats/event of apparent skill | `CLAUDE.md`, challenger report | [repo] |
| ETAS-I here is a declared Mc(t) curve (Helmstetter et al. 2006 coefficients) passed to the pinned package's variable-completeness inversion. It is **not** the rate-dependent detection model of Mizrahi et al. (2021) | ADR-0066 | [repo] |
| On the 1,425-event California fixture, ETAS-I moves b from 0.869 to 1.012. From the same table, α/β (α = a − ργ) moves from 0.64 to 0.78 | ADR-0066 table; ratio is [arith] | [repo] / [arith] |
| This repository's own California fit, plain ETAS at constant Mc 2.7 on 55,828 events from 1976 to 2022: a = 1.8227, γ = 1.5036, ρ = 0.6419, β = 2.1374, so α = 0.858 and α/β = 0.40, at branching ratio 0.953. It was fitted across the calendar cut of § 8.1, so it is context only and never an input to a gate | `ETAS_BASELINE.md` § Published fits; ratio is [arith] | [repo] / [arith] |
| ETAS-I can issue forecasts with source weight ξ+1 = exp((β−α)Δ). Its likelihood is refused: the recorded-source substitute under-counts the compensator, ratio 0.9939 ± 0.0003 on synthetic catalogues with 15.9 % of events missed | proposed ADR-0073 (pull request 11) | [repo] |
| Simulated rates have infinite variance at the fitted parameters (α ≥ β/2, no magnitude cap) | same | [repo] |
| At Mc 4.3 the curve stays raised for about an hour after an M7.8; at Mc 2.5, about 12 days. ETAS and ETAS-I are nearly one model on the sparse regions | same | [repo] |
| The declared curve is not what the dense catalogues record. *Retention*, how often an event below the curve is recorded relative to one at or above it, is 0.39 or 0.51 on ComCat_25, 0.31 or 0.38 on SCEDC_20 and 0.69 or 0.88 on WHITE_06, over training plus validation. The two values in each pair come from two choices of b. So ComCat_25 and SCEDC_20 are heavily censored below the curve, and the hard cut still drops events that were recorded. This replaces an earlier "recovery ratio", withdrawn by its source because it overstated what is recorded (old values in § 16.3) | `DENSE_BENCHMARK.md` § 3 (branch `feat/dense-benchmark`) | [repo] |
| Before the cut, the declared curve is also too low in places. On ComCat_25's 1990–1998, b above the curve is 0.23 below the quiet-time b [0.19, 0.38] and events in the first bin at the curve are 0.71 ± 0.08 of the number expected. A curve fitted on 1981–1990 passes that branch's acceptance rules on 1990–1998, but discards 4,697 of 19,689 rows there | `docs/evidence/completeness_curve_comcat25.json` (branch `feat/recorded-event-scoring`) | [repo] |
| The events on which ETAS and ETAS-I differ sit in 1.0–1.8 effective 30-day windows per validation period (ComCat_25 1.57, SCEDC_20 1.19, WHITE_06 1.03) | `docs/evidence/dense_benchmark_discrimination.json` (branch `feat/dense-benchmark`), `kish_removed` | [repo] |
| Effective 30-day windows over **all** validation events: ComCat_25 58.7 of 110, SCEDC_20 15.8 of 110, WHITE_06 30.3 of 37 | same, `kish` | [repo] |
| SCEDC_20/25/30 are one file at three cuts. 85 % of SCEDC_25 events (1985–2006) match a ComCat_25 event. QTM (SanJac_10, SaltonSea_10) carries no licence statement that was found | `DENSE_BENCHMARK.md` §§ 2, 4 | [repo] |
| ComCat_25's validation period (1998–2007) holds 24 independent M ≥ 5 sequences and 2 at M ≥ 6; training plus validation hold 113 and 20 | same file, `sequences`, rule 100 km / 30 d | [repo] |
| Several figures above describe data at or after 2007-01-01: SCEDC_20's published validation period is 2005–2014, and every WHITE_06 development event is from 2009–2017. They were counted, not modelled, and under the calendar cut of § 8.1 **none of those counts is used for a gate, a threshold or a planning figure below**. The fitted exponents are different: this repository's California fit and the published ones both run past the cut, and §§ 3.1 and 8.3 plan on the published ones. § 16.3 records every exposure | `DENSE_BENCHMARK.md` § 1; `ETAS_BASELINE.md` | [repo] |

One further check was made by reading, because all three designs named it as blocking. In the
pinned `etas` 3.0.0 at commit `097f08b6`, every line of `inversion.py` that uses `zeta_plus_1`
(lines 380, 494–495, 603–604, 1749–1750, 1825–1843) has a counterpart of the same form in upstream
`main` as fetched on 2026-12-24 (lines 698, 895, 1044, 1130, 2753, 2829–2847). Upstream's changelog
lists a fix to that factor among changes made between January 2023 and November 2026 [source]. So
the pinned commit *appears* to carry the fixed form. That is a reading of nine places, not a diff
of the file and not a numerical test; stage S0 replaces it with one.

### 1.2 From the literature

Tags follow ADR-0058. "Not against ETAS-I" is repeated on purpose: **no opened source scores any
model against an incompleteness-aware ETAS other than the papers that introduce one.**

| Finding | Status | Scope that travels with it |
|---|---|---|
| EarthquakeNPP: five neural point processes on California catalogues, none beats ETAS overall. Daily tests from 10,000 simulated catalogues, pass rates for number / spatial / pseudo-likelihood: ETAS 95.8 / 92.0 / 97.6 % (ComCat), 92.6 / 88.3 / 95.9 % (SCEDC), 88.3 / 86.6 / 90.8 % (White); DSTPP on SCEDC 27.4 / 6.1 / 0.8 % [source] | `negative-result` | Baseline is plain ETAS. The largest relative losses are in the El Mayor–Cucapah and Ridgecrest sequences. Three of the five models were left out of catalogue-based testing because simulating them was impractical |
| Mizrahi, Nandan & Wiemer (2021): California, 244 consecutive 30-day windows, 100,000 simulations each, targets M ≥ 3.1, **every model retrained at the start of each window**. The detection-probability model (PETAI) gains 0.97 **per window** over ETAS; a variant that keeps ETAS's parameters and only adds small triggers with inflated productivity gains 0.94; a variant with better parameters and no small triggers is not significantly better. For the first two the authors report p-values "of virtually 0" against their null [source] | `single-study` | 0.97 × 244 / (49,246 / 5.62) ≈ **0.027 nats per event** [arith from their figures]. That figure is for M ≥ 3.1 targets in 30-day simulated windows, against a null fitted at constant Mc 3.1 that has no M 2.5–3.1 sources at all. It is **not** the gain of ETAS-I over ETAS where both share a reference magnitude, and it anchors no threshold for a continuously updated score. No intervals reported. At M ≥ 3.5 and above almost no variant beats another. One inversion took 23 h on one core |
| The same paper's parameter table, California 1970–2019, for constant Mc, time-varying Mc and PETAI in that order: productivity exponent a − ργ of 1.03, 0.95, 1.09 against β of 2.33, 2.32, 2.37; branching ratio 0.94, 0.95, 0.93; log10 c (days) −2.97, −2.52, −2.85; ω −0.05, −0.02, −0.06; log10 τ (days) 4.03, 3.57, 3.92 [source: Table 1, read through a summarising fetch that reconstructed the column headers] | `single-study` | α/β = **0.44, 0.41, 0.46** [arith]. Handling incompleteness did not move α toward β in this analysis. The fetch also reports the authors suspecting ρ is overestimated, which would bias a − ργ low; unverified against the PDF. Between 33 % and 40 % of this Omori kernel's mass falls within one day [arith, numerical integration] |
| Mizrahi et al. (flETAS): the best of 64 ensembles of free-background and free-productivity models gains 0.12 nats/event over standard ETAS in Southern California (M ≥ 2.0, five years from 2017) and 0.45 in Italy. Parameters were re-estimated every 7 days in Southern California and every day in Italy [source] | `single-study` | No intervals. Not against ETAS-I; incompleteness not treated. Free productivity alone did not beat ETAS. Per-event productivity was used in the inversion only: forecasts used one fitted law, so sequence-specific productivity never reached a forecast. Both published comparisons refit as they go; a baseline frozen for 13 years is weaker than either |
| Marsan & Helmstetter (2017): among directly triggered aftershocks in southern California, productivity at fixed magnitude scatters beyond Poisson with a coefficient of variation of about 1.0–1.1, lognormal in shape [source: abstract record only] | `single-study` | A descriptive result. No forecast test |
| Page et al. (2016): regional mean productivity varies by almost a factor of 10; sequence-specific updating is proposed in a Bayesian form [source: abstract only] | `single-study` | Global, M ≥ 5-class sequences. No ETAS-I |
| van der Elst & Hainzl (2026), ETAS-positive: nearly unbiased parameters from highly incomplete synthetic catalogues; in southern California α approaches b [source: abstract only] | `single-study` | A parameter-recovery result. No forecast-skill test reported |
| Han, Mizrahi & Wiemer (EGU 2026 abstract): residual-based productivity updates give, in the authors' words, a "modest positive information gain" on average; some sequences flip from under- to over-estimation; event-specific elliptic kernels improve pseudo-prospective forecasts **and reduce bias in ETAS parameters, mainly the productivity law** [source: abstract only] | `unverified` | A conference abstract with no numbers. The closest prior art to this design, and two warnings about it: adaptive productivity gained little, and a spatial-kernel error biases the very parameter this design's first version treated as its signature |
| Hainzl et al. (2008), electronic supplement: in simulations with true α = 1 and extended ruptures, fits that use space with isotropic kernels clearly underestimate α, less so when the spatial scale grows correctly with magnitude [source: supplement page, read through a summarising fetch] | `single-study` | Synthetic. An isotropic kernel biases α low; so repairing the kernel, or absorbing its error some other way, raises α with no productivity scatter at all |
| Stockman, Lawson & Werner (2023): a neural point process matches ETAS at input threshold M3 and is not degraded at M1.2 where ETAS is [source: abstract only] | `single-study` | Baseline is plain ETAS. This is the claim T5 exists to test |
| HoTPP benchmark: marked temporal point process models often underperform simple baselines over long horizons and show mode collapse in generated sequences [source: abstract only] | `preprint` | Not seismic. Bears on rollout, which is what CSEP catalogue tests measure |

Works relayed by the workflow that produced the three designs but **not opened here** are not used
as evidence in this document. They are named in § 15 so the next reader can open them.

### 1.3 Five consequences that shape everything below

1. **The reference baseline's completeness curve is wrong on the catalogues that matter.** It
   discards some events the networks recorded and, on ComCat_25, events are missing above it too
   (§ 1.1). How far that weakens ETAS-I as a baseline is untested. Until it is known, a model that
   beats ETAS-I with that curve may only have beaten a poor curve. So the curve is repaired first,
   and the repair is not a challenger result.
2. **Where an effect lives decides whether it can be detected.** Anything that acts only while
   Mc(t) is raised rests on one or two effective windows per validation period. No per-dataset
   interval on such an effect is valid. An effect that acts on every moderately large parent in the
   catalogue rests on more: tens of sequences, though fewer than a count of effective windows over
   all events suggests (§ 8.3).
3. **What carried the published ETAS-I gain was state, not parameters** (the trigger-only variant
   in Mizrahi et al.). A challenger that changes what the model knows about the current sequence is
   aimed at the right place; one that re-shapes a kernel is not.
4. **A catalogue's name is not a firewall.** ComCat_25 and SCEDC hold largely the same Californian
   earthquakes, and WHITE_06 records part of the same region in the same years. A model scored on
   one catalogue's validation years has seen another catalogue's test earthquakes. The cut has to be a calendar date applied
   to all of them (§ 8.1).
5. **Published comparisons refit as they go.** Both Mizrahi et al. papers retrain every window
   [source]. A challenger that updates online has to be compared with a baseline that also adapts,
   or any slow drift in rate or productivity is counted as the challenger's skill.

## 2. The three designs

| | ETAS-L, "licensed relaxations" | NEST-I, "nested corrections" | RP-ETAS-I, "random productivity" |
|---|---|---|---|
| Idea | ETAS-I plus up to 18 scalar relaxations in six blocks, each admitted only if a score test on training data licenses it | ETAS-I plus 14 nested parameters in five terms and an optional 161-weight network, issued through a Bayes mixture that keeps ETAS-I as an expert | ETAS-I plus a gamma-distributed productivity per event, filtered online, pooled in space and time |
| New parameters | ≤ 18 | 14 (+161) | 1 core, 3 pooling, 2 optional |
| Its author's own odds | about one in four of meeting the roadmap's 5-of-7 rule | a certified gain over a properly specified ETAS-I "unlikely" | 10 % or less of meeting 5-of-7 |
| Its cheapest test | a licence table from ETAS-I residuals; one to two engineering weeks plus 200 calibration simulations per block | an oracle ceiling: fit the family on the validation period itself; eight fits, no simulation | a synthetic ceiling plus a one-parameter profile; about a day |

## 3. The judgement

### 3.1 Criterion by criterion

**Chance of a real gain over ETAS-I.** The three authors' central guesses over a properly
specified ETAS-I are 0.05 (range 0.02–0.10), 0.02 (0.00–0.05) and 0.02 (0–0.06) nats per event
[judgement, theirs]. None rests on a measurement, because nothing of this kind has been scored
against ETAS-I. ETAS-L has the widest net and therefore the best chance that *something* is
positive — and pays for it twice: each block spends the same small pool of independent windows,
and three of its six blocks (magnitude-dependent c, the parent-dependent magnitude law, early
productivity) have the same signature as missed aftershocks, by its own account. NEST-I's author
expects most of any gain to be a baseline repair. RP-ETAS-I is the narrowest, and its ceiling can
be computed. The table gives the information a gamma-mixed offspring count carries over a Poisson
one with the same mean, averaged over a capped Gutenberg–Richter population (b = 1,
`m_max = m_ref + 6.45`, coefficient of variation 1.05), in nats per event [arith, recomputed for
the revision; the reviewer's independent figures agree to within 0.004]:

| α/β | Branching ratio | Ceiling, parents expected to have ≥ 5 direct aftershocks | Share of events that are such parents | Ceiling, every parent | Where the values come from |
|---|---|---|---|---|---|
| 0.41 | 0.95 | 0.014 | 0.5 % | 0.15 | Mizrahi et al. (2021), California 1970–2019, time-varying Mc — the method closest to ADR-0066 [source] |
| 0.44 | 0.94 | 0.019 | 0.6 % | 0.15 | same table, constant Mc |
| 0.46 | 0.93 | 0.022 | 0.7 % | 0.15 | same table, detection-probability model |
| 0.41–0.46 | 0.80 | 0.009–0.016 | 0.3–0.5 % | 0.11 | the same exponents at the branching ratio the first version assumed |
| 0.61 | 0.80 | 0.050 | 1.1 % | 0.14 | an interpolation point from the proposer's brief |
| 0.78 | 0.80 | 0.12 | 1.5 % | 0.18 | the ADR-0066 fixture's exponent [repo] |
| 0.78 | 0.968 | 0.15 | 1.8 % | 0.23 | the same, at the fixture's own branching ratio |
| 1.00 | 0.80 | 0.24 | 1.1 % | 0.27 | α = β |

The first version quoted 0.007, 0.044, 0.10 and 0.19 for the 0.80 rows. The recomputation is up to
a quarter higher, a matter of magnitude cap and bin width that changes no conclusion.

Every entry is an upper limit under known parentage, before subtracting what ETAS-I already tracks
through secondary triggering and what a simple adaptive correction tracks (§ 4.3). **The planning
base case is the top three rows**: there the ceiling on learnable parents is 0.014–0.022, at or
near the 0.02 relevance threshold before anything is subtracted. This repository's own plain-ETAS
fit to California (§ 1.1) gives α/β = 0.40 at branching ratio 0.953, a ceiling of 0.013 [arith]. It
is consistent with them and not independent of them: the same `etas` package, largely the same
earthquakes. All four fits include earthquakes after 2007-01-01, so they are planning context and
no gate reads them. The 0.78 rows come from a 1,425-event, two-year fixture
dominated by Ridgecrest, whose fit has a branching ratio of 0.968 [repo: ADR-0066]. The first
version leaned on them; they are an outlier. Which row ComCat_25 at Mc 2.5 with a training-fitted
curve sits on is **untested**, and the published evidence is not unanimous (§ 16, rebuttal 1).
Stage S2 measures it before any filter is written. The every-parent column is larger in every row
because most of the information is in parents too small to learn one at a time. With parentage
latent, the single child of a small parent cannot be attributed to it, so that column is reachable
only by pooling — and the simple regional comparator C3 already pools. **Verdict: no design is
ahead on expected gain; RP-ETAS-I is the only one whose ceiling can be stated, and at the published
values the ceiling is at the threshold.**

**How cheaply it can be shown wrong.** RP-ETAS-I: one number from the baseline's fit (the S2 gate)
can stop it before it is written; after that, a three-arm synthetic experiment and one score on a
training fold, about 50–100 core-hours (§ 11). NEST-I: the oracle ceiling is the best single idea
in the three proposals — it can kill a whole frozen-parameter family with a handful of fits and no
simulator. ETAS-L: its licence table needs the score code, the simulator hooks and 200 calibration
simulations per block before the first verdict, and a failed licence removes one block of six.
**Verdict: RP-ETAS-I, with NEST-I's oracle test added to it.** The first version's "about a
laptop-day" was wrong by a factor of two to four in core-hours, and three of its stop rules could
not fire at plausible variances (§ 16).

**Identifiability.** RP-ETAS-I has one new degree of freedom in its core. The first version also
claimed a prediction about a second — that the fitted α rises toward β — and listed no confound
for it. That was wrong on three counts. With parentage known, a Poisson fit of the mean is
consistent for α whatever the scatter in `W`, so scatter alone implies no bias; any bias has to
come through latent parentage, and its sign was never derived. α is reported to be biased low by
isotropic kernels fitted to extended ruptures [source: Hainzl et al. 2008 supplement] and to be
corrected by event-specific elliptic kernels [source: EGU26-12197 abstract], so a rise has a known
confound. And one published analysis reports α approaching b after handling incompleteness alone
[source: van der Elst & Hainzl abstract]. The α shift is now a reported quantity whose sign Part A
of § 11 measures on three synthetic truths. The design's other confounds are named and each has a
control (§ 4.7). NEST-I's productivity state and background state trade off against each other,
and its magnitude-dependent decay trades off against the completeness curve. ETAS-L is the
hardest: time-varying background against productivity, anisotropy against secondary triggering,
and three incompleteness aliases, managed by a Bonferroni-corrected licence whose null distribution
itself has to be simulated. **Verdict: RP-ETAS-I, by a smaller margin than the first version
claimed.**

**Compute.** All three fit on the laptop. ETAS-L budgets 100–200 laptop-hours for a 13-rung ladder
on nine datasets. NEST-I budgets 168 fits. RP-ETAS-I's filter is sequential in time, which rules
out naive automatic differentiation over 10⁹ pair terms and is handled in § 6; its ladder is short.
**Verdict: RP-ETAS-I, narrowly; none needs paid compute to be built.** Scoring the published
detection-probability model beside it may (§ 9), and that decides what a win may be called.

**CSEP tests in large sequences.** All three are cluster processes and simulate by branching, which
is the property the neural models in EarthquakeNPP lacked. Two things matter beyond that. First,
ETAS itself under-predicts the largest rate excursions [source: EarthquakeNPP]; a model that learns
within a sequence that this sequence is unusually productive is aimed at that failure. Second, a
latent-productivity model widens the count distribution, which makes the number test easier to
pass without adding skill — a risk the proposer names and that § 8.4 controls. NEST-I's freeze of
all state at the issue instant makes the simulated law and the scored law the same object, which is
a real virtue and is kept as the fallback. ETAS-L's imputed unrecorded sources make the two
disagree in a way its own author lists as a failure mode. **Verdict: RP-ETAS-I, with NEST-I's
freeze as the declared fallback.**

### 3.2 The choice

RP-ETAS-I is chosen as the challenger. It is not the design with the most ways to win; it is the
design whose result is a statement about one mechanism, that can be stopped earliest, with the
fewest ways to be an artefact. Given that the most probable outcome of T5 is a null — the roadmap
says so — the design that produces the most interpretable null soonest is the right one to put
first.

The review (§ 16) removed one of the reasons first given for it, the sign prediction, and weakened
another: what a null means physically now depends on Part A's third arm. Neither change favours
ETAS-L or NEST-I. Both spread the same few independent sequences over more parameters, so the
power arithmetic of § 8.3 is worse for them, and neither has a ceiling that a baseline fit can
check. What the review did change is the order of work. The reference ladder and three simple
adaptive comparators are built first, and on the published Californian values the likeliest
outcome is that they are the whole deliverable.

### 3.3 What is taken from the other two, and why each part earns its place

From NEST-I:

1. **The strengthened baseline as the adversary of record** (E2 in § 4.3; since the review, with
   three adaptive versions of it standing beside it). This repository's own
   one positive result was a smoothed spatial field correcting a baseline, and the dense analysis
   shows the declared curve is wrong for these catalogues. Without this rung a win is a repair.
2. **The oracle ceiling test** (§ 11, part C). It bounds from above what any frozen-parameter member
   of the family can score on a period, at the cost of one deliberately leaky fit that is never
   reported as a result.
3. **One predictable scoring domain for every model** (§ 4.2), so that plain ETAS, ETAS-I and the
   challenger are scored on identical targets.
4. **Numerical gates before any real score**: quadrature doubling, a brute-force check of the
   far-field approximation, and a null-simulation check. An error of 0.01 nats per event in a
   compensator is the size of the effect being sought.
5. **The Bayes mixture, as an issuance guard and a bug detector only** (§ 7.5). Its total log score
   cannot fall more than ln 2 below the comparator's. It is *not* the scientific claim, because a
   forecaster that cannot lose visibly hides negative results.
6. **Thinning each simulated catalogue by its own Mc(t)** before the consistency tests, because the
   observed catalogue was thinned the same way.

From ETAS-L:

1. **The two synthetic controls**: the whole ladder on a catalogue whose truth is ETAS, and on one
   whose truth is ETAS plus thinning. A model that finds productivity scatter in either is
   measuring an artefact.
2. **The engine-equivalence rung**: with every new parameter at its null value the engine must
   reproduce the baseline's per-event log rates to a declared tolerance before anything else is
   believed.
3. **The summed-exponential form of the Omori kernel, for one job only**: the deterministic expected
   count (§ 7.4), which exists whenever the branching ratio is finite even where the simulated
   variance is not. It is not used in the likelihood, where it would put an approximation between
   the engine and the pinned package.
4. **The design-effect arithmetic for the detectable effect** (§ 8.3).

### 3.4 What is rejected, and why

| Rejected | From | Reason |
|---|---|---|
| Magnitude-dependent c and ω; time-kernel shape terms | ETAS-L R1, NEST-I N3 | The signature is the one short-term incompleteness produces. The effect would live in raised episodes, where a validation period holds one to two effective windows [repo]. The supporting forecast evidence was relayed, not opened here, and by the relaying authors' account was measured against an ETAS with no incompleteness term |
| Parent-dependent magnitude law | ETAS-L R5 | Same alias. It also invalidates the ξ factor, which assumes magnitudes independent of history |
| Hinge terms in the productivity law | ETAS-L R2a | A parameter change, not a state change; the parameter-only variant in Mizrahi et al. (2021) was a null [source] |
| Soft detection with imputed unrecorded sources, as part of the core | ETAS-L R0 | Needs a sampler conditioned on what was recorded (proposed ADR-0073 defers exactly this) and a stochastic EM nobody has validated. Kept as a declared secondary analysis applied to every model at once (§ 8.5) |
| Zone-level self-exciting background as a core term | ETAS-L R3, NEST-I N2 (time-varying part) | Trades off against productivity. Kept as an optional later stage with its own registration (§ 4.4, level 3) |
| Aftershock-zone kernels learned per mainshock; line-source anisotropy | NEST-I N5, ETAS-L R4 | Informed by a handful of mainshocks per dataset (ComCat_25 validation holds two M ≥ 6 sequences [repo]). If anisotropy matters it must be given to the baseline as well, so it is a baseline question first. Named in § 14 as the next mechanism to examine |
| The 161-weight network | NEST-I N6 | No evidence for it. Its own proposer prices it at 0.06 to 0.6 nats per event of estimation cost if clustered sample sizes are the right ones |
| A neural history encoder (state-space, attention, Mamba-type) | roadmap text | No such model has beaten ETAS under catalogue-based testing [source: EarthquakeNPP]; this repository's two neural challengers did not [repo]; sampling such a model for catalogue-based tests is by thinning where it is possible at all; there is no CUDA here. If § 11 shows no headroom for a nested family, a network multiplying the same terms has none either |
| Score-test licences with simulated null distributions as the admission rule | ETAS-L | Replaced by the ceiling test and the synthetic controls, which answer the same question for one mechanism at a fraction of the cost |
| Posterior averaging over global parameters | RP-ETAS-I, own part 1 | The plug-in penalty is about k/2n: with nine parameters and 10⁴–10⁵ events, under 0.001 nats per event [arith]. Not worth a rung |
| Hierarchical priors across datasets | RP-ETAS-I, own part 2 | The datasets are not independent regions [repo] |
| The mixture as the model entered for the claim | NEST-I, RP-ETAS-I | See § 3.3 item 5 |

This design also departs from the roadmap's own description of what T5 builds. It is
magnitude-marked, has full-history memory and takes Mc(x, t) as an explicit input, as the roadmap
asks. It has **no neural non-stationary background**. If this design is accepted, that paragraph of
`ROADMAP.md` should be amended rather than left to disagree with what is built.

## 4. The model

### 4.1 Data and notation

Recorded events `(t_i, x_i, m_i)`, `i = 1..n`, in time order, inside a region `A`. `m_ref` is the
reference magnitude (the network's long-run completeness; bin convention as in ADR-0066 decision
8). `m_max` is a declared cap, the same in every model; `D = m_max − m_ref`. `β = b ln 10`.

Magnitudes are truncated Gutenberg–Richter and independent of history:

```
f(m) = β e^{−β(m − m_ref)} / (1 − e^{−βD}),          m_ref ≤ m ≤ m_max
```

`β` is estimated once on training data from events above the completeness field and is **shared by
every model in the ladder**. It is not a challenger degree of freedom.

Kernels are normalised densities. In time (the pinned package's tapered Omori form):

```
h(τ) = e^{−(τ + c)/τ0} (τ + c)^{−(1+ω)} / [ τ0^{−ω} Γ(−ω, c/τ0) ],        τ > 0
H(τ) = ∫_0^τ h = 1 − Γ(−ω, (τ + c)/τ0) / Γ(−ω, c/τ0)
```

with `Γ(·,·)` the upper incomplete gamma function. In space:

```
s(r; m) = (ρ/π) δ(m)^ρ / (r² + δ(m))^{1+ρ},           δ(m) = d e^{γ(m − m_ref)}
mass within radius R:  1 − (δ / (R² + δ))^ρ
```

Productivity — the expected number of direct aftershocks at or above `m_ref`, over all time and
space, of an event of magnitude `m`:

```
κ(m) = κ0 e^{α(m − m_ref)}
```

In the package's parameters:

```
α = a − ργ,          κ0 = k0 · (π/ρ) d^{−ρ} · e^{c/τ0} τ0^{−ω} Γ(−ω, c/τ0)
```

That mapping is derived here from the kernel as written in the pinned `inversion.py` and is
**confirmed only when the equivalence test of stage S1 passes**.

Branching ratio:

```
n_br = κ0 · β/(β − α) · (1 − e^{−(β−α)D}) / (1 − e^{−βD})          (α ≠ β)
     = κ0 · βD / (1 − e^{−βD})                                      (α = β)
```

### 4.2 Completeness and the scoring domain

`Mc(t, x) ≥ m_ref` is the completeness field: the network field from T2 where it exists, raised by
the short-term curve of every earlier recorded event (ADR-0066 decision 4), read at the vintage
available when it is used (ADR-0060 decision 6). It is **predictable**: its value at `t` depends
only on events recorded strictly before `t`. Write `Δ(t, x) = Mc(t, x) − m_ref`.

The fraction of events recordable at `(t, x)`:

```
q(t, x) = (e^{−βΔ(t,x)} − e^{−βD}) / (1 − e^{−βD})
```

The **scoring domain** is

```
𝒟 = { (t, x, m) :  x ∈ A,  m ≥ Mc(t, x) }
```

Because `𝒟` is fixed by the past, any model's intensity restricted to it is a proper density for
the events that fall in it. Every model in the ladder is scored on `𝒟` and only on `𝒟`. Recorded
events below `Mc(t, x)` are neither targets nor sources in the primary analysis. That throws away
events the network did record: 24 % of ComCat_25's rows in 1990–1998 under the first fitted curve
(§ 1.1). The published detection-probability model keeps them as sources,
which is one reason § 8.2 requires it beside any sentence that says "beats ETAS-I".

Version 1 uses Mc(t) only, with a curve **fitted per catalogue on training data** (§ 4.3).
Version 2 swaps in the T2 field Mc(x, t) for every model at once. Version 1 is the weaker version
the roadmap allows and is labelled so wherever it is reported.

### 4.3 The reference ladder

Four references, three adaptive comparators and one external model. The challenger's claim is
measured against the comparators (§ 5.5). The references say what kind of ETAS-I was beaten.

**E0 — plain ETAS.** The pinned package's fit at constant `m_ref`, scored on `𝒟`. Reported beside
every result. Never the comparator.

**E1p — package ETAS-I, the ADR-0059 reference of record.** The ADR-0066 inversion with the
declared Helmstetter curve, exactly as the pinned package fits it and **not refitted to anything**,
scored on `𝒟` with the issuance weights of proposed ADR-0073:

```
Λ_E1p(t, x) = μ0/|A| + Σ_{j: t_j < t, j ∈ 𝒟}  e^{(β−α)Δ_j} κ(m_j) h(t − t_j) s(|x − x_j|; m_j)
```

with `Δ_j = Mc(t_j, x_j) − m_ref`. It exists only where the package's fit has `α < β`. Where it
does not, proposed ADR-0073 refuses the weight and E1p is reported as unavailable, in those words.

**E1 — recorded-event ETAS-I.** The same form with the source weight generalised to the capped
magnitude law that every model here shares. With `u = β − α`:

```
Λ_E1(t, x) = μ0/|A| + Σ_{j: t_j < t, j ∈ 𝒟}  w_j κ(m_j) h(t − t_j) s(|x − x_j|; m_j)

w_j = ξ_j + 1 = (1 − e^{−uD}) / (e^{−uΔ_j} − e^{−uD})        →  D/(D − Δ_j)   as u → 0
                                                              →  e^{uΔ_j}       as D → ∞, u > 0
```

This is the ratio of `∫ e^{αm} f(m) dm` over `[m_ref, m_max]` to the same integral over
`[Mc, m_max]`. It is finite for any sign of `u` provided `Δ_j < D`. Proposed ADR-0073 refuses both
a cap and `α ≥ β` because its factor was derived without a cap; this form removes the reason for
both refusals and **must be adopted by an ADR and checked on synthetic catalogues before use**
(§ 13, stage S0). E1's parameters start from E1p's and are then polished on E1's own
recorded-event score (§ 6). After that polish E1 is no longer the package's ETAS-I inversion, and
`E1 − E1p` is reported so the size of the step is visible.

**E2 — ETAS-I★, the strengthened hard-threshold reference.** E1 with three repairs, none of which
is a claim:

```
Λ_E2(t, x) = μ(x) + Σ_j  w_j^η κ(m_j) h(t − t_j) s(|x − x_j|; m_j)
μ(x)       = μ0 [ (1 − w_b)/|A| + w_b K_σ(x) ]
```

- `K_σ` is a Gaussian kernel density over **training-period** events weighted by their background
  probability under E1, normalised on `A`, leave-one-out during fitting. Parameters `w_b`, `σ`.
- `η` is a calibration exponent on the source weight (null value 1). With `μ0` and `κ0` refitted it
  absorbs the plug-in's known compensator bias, so a challenger cannot win by fixing it. With
  `η ≠ 1` the weight is a calibration and no longer the expectation that proposed ADR-0073's
  argument rests on.
- The Mc(t) curve `Mc(t) = M − a_c − b_c log10(t days)` has its two coefficients fitted to each
  catalogue. Its construction belongs to the T2 owner and to the dense-benchmark work, which lists
  it as blocking. This design fixes only the acceptance contract: fitted on **D-fit** and accepted
  on **D-score**, both inside the training period (§ 8.1); the b-value of events above the curve
  inside raised episodes within 0.1 of the quiet-time b-value; and the recovery ratio below the
  curve (as defined in `DENSE_BENCHMARK.md` § 3) at or below 0.5, pooled over every raised episode
  in D-score. **That last criterion cannot be evaluated as written**, because its source has
  withdrawn the ratio; it is open (§ 13 item 10). The validation period neither accepts nor chooses a curve: the events that would
  inform the choice sit in 1.6 effective windows there [repo], which cannot tell one curve from
  another. The two thresholds are proposed defaults for the T2 owner to confirm before any fit.

E2 is a repository-specific model. `E2 − E1` is reported as a **baseline repair**, in those words,
and never as a forecasting gain.

**Three adaptive comparators.** E2's parameters are frozen at the end of its fitting period — in
the registered experiment, at the end of 2006 for a 13-year test. RP-ETAS-I updates continuously.
Against a frozen baseline, any drift in rate or productivity, and any benefit of simply reacting
to the recent past, would be scored as evidence for latent productivity. Each model below is E2
plus one adaptive device with **no per-event state**. They are built before the filter.

- **C1 — periodic refit.** E2 with `μ0` and `κ0` re-estimated at every 30-day boundary from all
  events before that boundary, every other parameter fixed. No new parameter. Refitting all
  parameters every window, as the published comparisons do, costs one package inversion per window
  and is beyond the laptop; § 9 prices it.
- **C2 — one global online multiplier.** Every source's productivity is multiplied by

  ```
  G(t) = (1 + ψ_G N_tot(t−)) / (1 + ψ_G L_tot(t))
  ```

  where `N_tot = Σ_i Σ_j p_ij` is the sum of triggered responsibilities and `L_tot = Σ_j L_j` the
  recordable expected triggered count (notation of § 4.4). Both sums are multiplied by
  `2^{−1 d / H_G}` at each daily issue instant, so the multiplier forgets. Without forgetting it
  converges to a constant and is C1 again. Two parameters, `ψ_G` and `H_G`. Between events its
  compensator has the closed form of § 5.1.
- **C3 — a regional online multiplier.** Level 2 of § 4.4 with `ψ = 0`: every new source takes
  the pooled, forgetful ratio of attributed to expected aftershocks in its neighbourhood as a
  fixed multiplier. Three parameters, `ψ_U`, `ℓ`, `H`.

**C★** is whichever of E2, C1, C2 and C3 has the highest total score on the period being scored.
RP-ETAS-I's claim is its gain over C★. **If RP-ETAS-I does not beat C★, the comparator is the
result**: it is adopted as the catalogue reference, published as a baseline improvement, and the
filter is taken no further.

**P — the published detection-probability ETAS-I** (`lmizrahi/petai`, MIT; Mizrahi et al. 2021),
on ComCat_25. It keeps recorded events below a hard threshold as sources and models detection as a
function of the current rate. It is fitted by its own code and scored on `𝒟` through this design's
engine. Whether it fits in 16 GB here is unverified (§ 9). It is not a gate on building anything;
it is a condition on what may be written (§ 8.2).

### 4.4 RP-ETAS-I

Each source `j` carries a latent productivity multiplier `W_j`. Given `W_j`, its direct
aftershocks are Poisson with mean `W_j · w_j^η κ(m_j)` times the kernel mass. Write `ψ = 1/φ` for
the prior variance.

```
prior:        W_j ~ Gamma(shape M_j/ψ, rate 1/ψ)            mean M_j, variance ψ M_j
```

**Level 1 — the online filter.** Two running quantities per source:

```
exposure      L_j(t) = w_j^η κ(m_j) ∫_{t_j}^{t} h(u − t_j) [ ∫_A q(u, x) s(|x − x_j|; m_j) dx ] du
attributed    N_j(t−) = Σ_{i ∈ 𝒟: t_j < t_i < t}  p_ij
responsibility  p_ij = w_j^η Ŵ_j(t_i) κ(m_j) h(t_i − t_j) s(|x_i − x_j|; m_j) / Λ(t_i, x_i)
```

`L_j(t)` is the number of **recordable** aftershocks expected from source `j` up to `t` per unit of
productivity. The `q` inside it is the point of the design: aftershocks the network could not have
recorded do not count as evidence that the sequence is unproductive. `p_ij` is computed with the
values in force just before `t_i`. The filtered productivity is the posterior mean under the
gamma–Poisson model:

```
Ŵ_j(t) = (M_j + ψ N_j(t−)) / (1 + ψ L_j(t))
```

**Level 2 — pooling.** A new event inherits the measured productivity of its neighbourhood as its
prior mean. The pooled field is computed **once a day, at the 00:00 UTC issue instant `T`**, and
every source born during that day reads it:

```
M(x; T)   = (1 + ψ_U Σ_k ω_k(x, T) N_k(T−)) / (1 + ψ_U Σ_k ω_k(x, T) L_k(T)),    k: t_k < T
ω_k(x, T) = 2^{−(T − t_k)/H} · exp(−|x − x_k|² / 2ℓ²)
M_j       = clip( M(x_j; T_j),  1/4,  min(4, 0.98 / n_br) ),    T_j: the issue instant at or before t_j
```

Freezing the field for the day makes the scored model and the simulator read the same `M`
(§ 7.3). The first version updated `M_j` at the source's own origin time, which the simulator
could not reproduce.

**The upper clip is a criticality constraint.** A simulated event draws its productivity with mean
`M`, so the local branching ratio is `n_br · M`. The first version constrained `n_br ≤ 0.98` only
at `M = 1` and clipped `M` at 4, which permits a local ratio of 3.9. At the published Californian
branching ratios of 0.93–0.95, `M = 4` gives a ratio of 1.2–1.5 **inside the one-day window
alone**, because 33–40 % of the kernel's mass falls within a day [arith from the published
parameters, § 1.2]: simulated counts would grow during exactly the sequences under test. The
constraint is now `n_br · M ≤ 0.98` at every issue instant.

Its price is stated plainly. With `n_br` at 0.93–0.95 the field can lower productivity by a factor
of four and raise it by **3–5 %**. Level 2 and C3 can express "this region is less productive
than average" fully and "more productive" hardly at all, unless the fitted branching ratio is well
below the published ones. That is a property of a near-critical fit, not an accident of the clip:
no region of a stationary process can sit above critical. A transient, locally supercritical
episode — a swarm — is outside what levels 1 and 2 can represent, and is level 3's subject. How
often each side of the clip binds is reported. If the upper side binds on more than 10 % of
sources in D-score, level 2 is acting as a one-sided correction and is described as one wherever
it is reported.

The same constraint applies to C2: `n_br · G(T) ≤ 0.98`. A single source's `Ŵ_j` is not capped:
one unusually productive earthquake does not reproduce itself, because its aftershocks draw their
own productivity from the field.

**The intensity.**

```
Λ_RP(t, x) = μ(x) V(t, x) + Σ_{j: t_j < t, j ∈ 𝒟}  w_j^η Ŵ_j(t) κ(m_j) h(t − t_j) s(|x − x_j|; m_j)
```

`V ≡ 1` in the registered model.

**Level 3 — background state (optional, not in the registered model).** The same filter applied to
background counts, updated only at issue instants:

```
V(t, x) = (1 + ψ_μ O(t, x)) / (1 + ψ_μ E(t, x))
```

with `O` the exponentially forgotten (half-life `H_μ`), kernel-smoothed sum of background
probabilities of past events and `E` the same smoothing of the expected background count. It is
kept apart because background and productivity trade off, and it is aimed at swarm-dominated data.
It needs its own registration.

### 4.5 Nesting

**RP-ETAS-I nests E2, and nothing else in the ladder without further conditions.** Set `ψ = 0`
and `ψ_U = 0`. Then `M_j = 1` and `Ŵ_j(t) = 1` for every source at every time, and `Λ_RP = Λ_E2`
identically. With `ψ = 0` alone, `Λ_RP = Λ_C3`.

| To reach | Further conditions | Caveat |
|---|---|---|
| E1 | `η = 1`, `w_b = 0`, and the declared Helmstetter coefficients in place of the fitted curve | E1 has been polished on the recorded-event score, so it is still not the package's fit |
| E1p | all of the above, **and** `D → ∞`, **and** the package's own unpolished parameters | The limit `D → ∞` exists only for `α < β`. If `α ≥ β` is permitted under the cap (§ 13 item 2) and a fit lands there, E2 has no uncapped counterpart |
| E0 | additionally, no event recorded under a raised `Mc`, so that `w_j = 1` everywhere | — |
| P | not nested | P has a rate-dependent detection probability and keeps sub-threshold sources |

The first version said the model "contains ETAS-I exactly when two of them are zero". It contains
E2. **A win over E2, or over C★, is therefore not yet a win over the adversary T5 names.** § 8.2
says what else has to be reported and what may be written.

The implementation parameterises by `ψ` and `ψ_U`, not by their reciprocals, so that the null is an
interior-reachable boundary value and **the `ψ = ψ_U = 0` code path is the same code**. The first
unit test asserts per-event log rates equal to E2's to 1e-10.

Nesting protects the fitted likelihood, not the forecast. A nested model can lose out of sample;
this repository's own challenger, built to degenerate toward ETAS, lost 0.346 nats per event in
Nepal [repo].

### 4.6 Parameters

| Block | Parameters | Count |
|---|---|---|
| ETAS-I core | μ0, κ0, α, c, ω, τ0, d, γ, ρ (β shared, fitted separately) | 9 |
| E2 repairs | w_b, σ, η; the curve coefficients a_c, b_c are fitted by their own criterion, not by the forecast likelihood | 3 (+2) |
| C1 | none: a refit schedule for μ0 and κ0 | 0 |
| C2 | ψ_G, H_G | 2 |
| C3, which is RP level 2 alone | ψ_U, ℓ, H | 3 |
| RP level 1 | ψ | 1 |
| RP level 3 (optional) | ψ_μ, H_μ | 2 |

The registered challenger (levels 1 and 2) has **16 likelihood-fitted parameters**. Its
comparators have 12 (E2 and C1), 14 (C2) and 15 (C3). No network weights.

### 4.7 What is reported, what is predicted, and what would contradict it

**The α shift is reported, not predicted.** The first version predicted that with `ψ` free the
fitted α rises toward β, and listed "none known" as the confound. § 3.1 gives the three reasons
that was wrong. A latent `W_j` under an isotropic kernel can absorb a spatial-kernel error just as
it can absorb real scatter, so a rise in α does not identify random productivity, and no stage
gates on it. Part A of § 11 measures the shift, with its standard error, under three synthetic
truths. What it finds decides what a fitted `ψ > 0` on real data may be called:

| Part A finds | Then a fitted `ψ > 0` on real data |
|---|---|
| `ψ ≈ 0` and no α shift under `W ≡ 1` with elongated aftershock zones; `ψ > 0` under lognormal `W` | may be read as productivity scatter, with that evidence cited beside it |
| `ψ > 0.1`, or an α shift beyond two standard errors, under `W ≡ 1` with elongated zones | is **not** a measurement of physical productivity scatter. It is reported as "an online per-source multiplier", and a null is a bound on that device's forecast value, not on productivity scatter. An event-specific kernel has to be given to E2 before any physical reading is offered |

What is still predicted, written down before any fit. **One contrast is primary at each stage**
(§ 5.5). Everything else is reported with its interval and carries no significance requirement.

| Prediction | Confound | What is reported |
|---|---|---|
| RP-ETAS-I gains over C★ (**the primary contrast**) | a simpler adaptive device captures the same gain | the gain over each of E2, C1, C2 and C3 |
| The gain is concentrated on parents expected to have five or more direct aftershocks. At the published Californian values that is m ≥ m_ref + 2.1 to 2.3, 0.5–0.7 % of events; at α/β = 0.78 it is m ≥ m_ref + 1.7 to 1.8, 1.5–1.8 % [arith] | secondary triggering already tracks a sequence's activity | the gain split by parent class |
| Per-source history is what does the work | — | **R3-shuffle**, as a bug check only: each source is given the `N_j` history of a random source of similar magnitude and age. Another source's history is noise, so nearly any working filter beats it, and beating it does not show the filter is more than a rate correction — C2 and C3 test that. If the shuffled model scores at least as high as the real one, something is broken and the build stops |
| Thinning the exposure by `q` matters inside raised episodes | a wrong Mc(t) curve looks like low productivity | **R3-noq**: remove `q` from `L_j` only |
| A better productivity exponent alone does not reproduce the gain | α biased low for any of the reasons in § 3.1 | **R1b**: E2 with α fixed to β |
| Pooling helps most in swarms and least in isolated mainshock sequences | a time-varying background; the one-sided clip of § 4.4 | level 2's gain over level 1, and C3's over E2, separately for the two |

## 5. The likelihood with incompleteness

### 5.1 The score

For any model in the ladder with all-magnitude rate `Λ(t, x)`, the recorded-event intensity on `𝒟`
is `1{m ≥ Mc(t,x)} f(m) Λ(t, x)`. Over a period `[T0, T1)`:

```
LL = Σ_{i ∈ 𝒟} [ ln Λ(t_i, x_i) + ln f(m_i) ]  −  ∫_{T0}^{T1} ∫_A q(t, x) Λ(t, x) dx dt
```

For RP-ETAS-I the triggering part of the compensator is closed form between updates. Over an
interval `[a, b)` in which `N_j` does not change:

```
∫_a^b Ŵ_j dL_j = (M_j + ψ N_j) · (1/ψ) · ln[ (1 + ψ L_j(b)) / (1 + ψ L_j(a)) ]
               → M_j (L_j(b) − L_j(a))                                           as ψ → 0
```

so

```
LL_RP = Σ_i ln Λ_RP(t_i, x_i) + Σ_i ln f(m_i)
        − ∫∫ q μ V dx dt
        − Σ_j Σ_{intervals of j} (M_j + ψ N_j)/ψ · ln[(1 + ψ L_j(b)) / (1 + ψ L_j(a))]
```

with `log1p` and a series in `ψ L` near the null. No Monte Carlo term appears anywhere.

### 5.2 What this score is, and what it is not

It **is** a proper logarithmic score. `Λ_RP`, `Λ_E2`, `Λ_E1` and `Λ_E0` are each a non-negative
function of the recorded past, so each defines a point process on `𝒟` and the log score ranks them
honestly on identical targets. Summed over a forecast day it is the log-density of that day's
recorded catalogue under the model's law as issued at the start of the day.

It **is not** the likelihood of the ETAS-I generative model. That likelihood needs a sum over
events nobody recorded, and proposed ADR-0073 rightly refuses the recorded-source substitute under
that name. The plug-in under-counts the compensator by 0.6 % on harshly thinned synthetics [repo].
A rate bias `δ` costs about `δ²/2` per event: 1.9 × 10⁻⁵ nats at 0.61 % [arith], three orders below
the effect sought, and `η`, `μ0` and `κ0` are free in E2 so that even this is not left on the table.

It is also not exact for RP-ETAS-I's own latent-variable model. With parentage known, `Ŵ_j` is the
exact conditional mean and the score is the exact likelihood. With parentage latent, `N_j` uses
soft responsibilities and the filter is an approximation to that model's intractable density. The
score remains proper for the filter as a forecaster; whether the filter and the simulator describe
the same law is tested, not assumed (§ 7.3; § 11, Part A).

Naming follows from this. The method would be called `recorded_event_log_score`, never
`log_likelihood`, and E1 is "recorded-event ETAS-I", never "the ETAS-I likelihood".

### 5.3 Decomposition

With `R(t, x) = q(t, x) Λ(t, x)` and `R̄(t) = ∫_A R dx`:

```
LL =   [ Σ_i ln R̄(t_i) − ∫ R̄ dt ]                  temporal
     +  Σ_i ln[ R(t_i, x_i) / R̄(t_i) ]              spatial
     +  Σ_i ln[ f(m_i) / q(t_i, x_i) ]               magnitude
```

All models share `β`, `m_max` and `Mc`, so the magnitude term is identical across the ladder and
**cancels exactly in every paired gain**. Temporal and spatial parts are reported separately.

### 5.4 Numerics

- Where `Mc` is at background (`q = 1`), every time integral is closed form through `H`.
- Where `Mc` is raised — 0.13 % of ComCat_25's 1981–2007 [repo] — use 8-point
  Gauss–Legendre in log time between consecutive events. Under Mc(x, t), tile `A` and use polar
  quadrature per tile.
- Kernel mass inside the polygon `A`: 64 rays from each source with the closed-form radial mass.
  Every model gets the same correction, including E0.
- Pair sums: exact for sources within `max(100 km, 20 √δ(m_j))` of the target; farther sources are
  lumped by 0.1° cell and magnitude bin.
- Float64 on the CPU.

### 5.5 The paired gain and its interval

The gain of model A over model B on a scored window `w` must include the compensators:

```
G_w = Σ_{i ∈ w} [ ln Λ_A(i) − ln Λ_B(i) ]  −  [ C_A(w) − C_B(w) ]
gain per event = Σ_w G_w / Σ_w n_w
```

Windows are 30 days. The interval is the moving-block bootstrap of ADR-0065 over `(G_w, n_w)`
pairs, circular, at block lengths 1, 2, 3, 5 and 8. **A claim needs every length to exclude
zero**, so the standard error used in every power statement is the one implied by the widest of
the five.

**The primary contrast.** Model A is RP-ETAS-I. Model B is C★, the highest-scoring of E2, C1, C2
and C3 on the period concerned. The choice of C★ is recomputed inside every bootstrap replicate,
so the interval is for the statistic "RP-ETAS-I minus the best comparator" and not for a
comparator picked after the fact. There is one such contrast per stage, on ComCat_25. Every other
difference is reported with its interval and carries no significance requirement.

**Windows are not the unit the gain lives on.** The gain is expected on a fraction of a per cent
of events, the offspring of a few tens of large parents (§ 4.7). Blocks of up to eight windows
keep most sequences whole, but a count of effective windows over *all* events (§ 8.3) overstates
the sample for this contrast. Two rules follow. The standard error is always taken from the
contrast's own `G_w` series, never from an event count. And every interval is computed a second
time with **whole sequences as the resampling unit** — sequences as the dense-benchmark evidence
defines them (largest first, 100 km and 30 days), each carrying all of its windows, with the
remaining windows resampled singly. Where the two intervals disagree, the wider is the result.

## 6. Training

All fitting uses events before the training cutoff only, and nothing at or after the calendar cut
of § 8.1.

1. **β** by truncated Gutenberg–Richter maximum likelihood on training events above `Mc`, with the
   binning correction. Shared.
2. **E0 and E1p** through the pinned package's inversion (the baseline of record, ADR-0009,
   ADR-0066), and left exactly as the package produced them. **E1** starts from E1p and is
   polished by maximising its recorded-event score with L-BFGS on unconstrained transforms, so
   that the models above it are not helped merely by having been fitted to the objective they are
   scored on. `E1 − E1p` is reported.
3. **E2** by L-BFGS from E1 with `w_b`, `σ`, `η` added. Gradients are analytic and the pair pass is
   parallel over targets, since no weight depends on the pass.
4. **C1, C2, C3.** C1 needs no search: with the kernels fixed, `μ0` and `κ0` at a boundary are the
   fixed point of two ratios of sums the engine already holds (background and triggered
   responsibilities over their exposures), a few passes per boundary. C2: `(ψ_G, H_G)` on a
   5 × 4 grid and a two-parameter polish, about 50 sequential passes. C3: a derivative-free search
   over `(ψ_U, ℓ, H)`, about 80 sequential passes. `κ0` is re-optimised alongside each, because a
   multiplier and `κ0` trade off.
5. **RP-ETAS-I.** The filter is sequential: `p_ij` needs `Λ(t_i)`, which needs every `Ŵ_j(t_i)`,
   which needs the responsibilities of earlier events. One evaluation is a single time-ordered pass
   over events with an inner loop over active sources. Reverse-mode differentiation through 10⁸–10⁹
   sequential pair terms does not fit in 16 GB. So:
   - profile `ψ` over `{0, 0.1, 0.3, 1, 3}` with `(κ0, α)` re-optimised at each value by a
     two-parameter simplex warm-started from the neighbouring grid point: about 20 passes a value,
     **100 passes**;
   - then optimise `(ψ, ψ_U, ℓ, H, κ0, α)` by BOBYQA, which needs 13 passes to initialise and, to
     a tolerance of 10⁻³ nats in the total, on the order of 15 per parameter: **about 100 passes**;
   - then alternate once: refit the remaining core parameters by L-BFGS with the per-pair weights
     `Ŵ_j(t_i)` held fixed from the last pass (**about 100 passes, parallel**, because nothing in
     them is sequential), and repeat the six-parameter search (**about 100**).

   **Budget: about 300 sequential and 100 parallel passes a fit, with a hard cap of 600
   sequential.** The counts are estimates [judgement]. The first version's "at most 400" did not
   add up: seven profile points each re-optimising two parameters, two six-parameter searches and
   an L-BFGS refit do not fit in 400 passes. A fit that reaches the cap is recorded as not
   converged and is not scored. Level 1 alone, as § 11 uses it, needs the profile and a
   three-parameter polish: about 150 sequential passes.
6. **Regularisation.** A quadratic penalty on `(ψ, ψ_U)` toward zero, its single strength chosen on
   time-forward folds inside the training period.
7. **Constraints.** `n_br ≤ 0.98` at the declared `m_max`; `n_br · M ≤ 0.98` and `M ≥ 1/4` at
   every issue instant (§ 4.4); `n_br · G ≤ 0.98` for C2.
8. **Selection, then freeze.** Every choice — which levels are in the model, `(ψ_U, ℓ, H)`, the
   regularisation strength, the fallback of § 7.3, the Mc(t) curve — is made on D-fit and D-score,
   inside the training period (§ 8.1). The validation period is read **once**, by models that are
   already frozen, and nothing is changed after it (§ 10, S4 and S5).
9. **Before the test read**, every model is refitted on training plus validation by the identical
   recipe with no hyperparameter changed, as the benchmark does for its own ETAS [source]. After
   that refit E2, C2, C3 and RP-ETAS-I keep their parameters for the whole test period. C1 goes
   on re-estimating `μ0` and `κ0` every 30 days from past data, which is its definition.

Leakage controls, each a unit test against real catalogue timestamps rather than a sentence:

- **the calendar cut across catalogues**: for every real Californian catalogue this design loads
  (ComCat_25, SCEDC_20/25/30, WHITE_06, and the QTM sets should they ever be licensed), the loader
  used in stages S0–S5 returns no event with origin time at or after 2007-01-01T00:00:00Z. The
  test asserts `max(origin_time) < cut` on the real files, asserts that a request crossing the cut
  raises unless it names a registration whose commit is an ancestor of the test-data commit
  (ADR-0056), and asserts that the split table the code reads equals the table in § 8.1;
- changing any event at or after `t` leaves `Λ(t, ·)` bit-identical;
- `N_j`, `p_ij`, `G` and the field `M(·; T)` use pre-event or pre-issue values; ties in time are
  resolved by strict inequality;
- C1's refit at a boundary uses events strictly before the boundary;
- `K_σ` uses training-period events only and is leave-one-out inside training;
- `Mc(t, x)` is read as of the instant it is used;
- a deliberately leaky fit — `Ŵ_j` computed from the whole catalogue including the future — is run
  and labelled as an ablation, to state what hindsight would have been worth.

## 7. Simulation and issuance

### 7.1 One forecast

Issue instants are 00:00 UTC daily; the horizon is one day. At issue instant `T`:

1. **Historical sources.** For each source with non-negligible remaining mass in `[T, T + 1 d)`,
   draw `W_j ~ Gamma(shape (M_j + ψ N_j(T))/ψ, rate (1 + ψ L_j(T))/ψ)`. Sources below the mass
   threshold use the posterior mean, and the variance so neglected is reported.
2. **Their aftershocks.** Count ~ Poisson(`W_j w_j^η κ(m_j) [H(T + 1 − t_j) − H(T − t_j)] S_j`),
   with `S_j` the kernel mass inside `A`; times by inverse CDF of the truncated `h`; locations from
   `s` (radial inverse CDF, uniform azimuth); magnitudes by inverse CDF of `f`.
3. **Background.** Poisson with mean `μ0 · 1 d` (times `V` if level 3 is on), located from `μ(x)`.
4. **Generations.** Each new event `k` draws `W_k ~ Gamma(M(x_k; T)/ψ, 1/ψ)`, where `M(·; T)` is the
   pooled prior-mean field of level 2 evaluated on a grid at `T` and clipped as in § 4.4 — the same
   field the scored model reads for that day — and then steps 2 and 4 repeat
   inside the window. Simulated events have `w = 1`: they are the whole process, not a recorded
   subset (proposed ADR-0073).
5. **Recording.** Apply the declared Mc law to the simulated catalogue itself, on top of history,
   and drop what falls below. The tests of § 8.4 use these recorded-event catalogues, and the
   observed catalogue is masked by the same law. Every model, E0 included, is treated identically.

All 10,000 catalogues are advanced together, one array pass per generation.

### 7.2 The cap

`m_max` is declared before any run and is the same for every model. Without it the offspring count
has infinite variance wherever `α ≥ β/2`. That holds at the published Türkiye and Nepal fits
[repo: proposed ADR-0073] and at the ETAS-I fixture fit (α = 1.81 against β/2 = 1.17 [arith from
ADR-0066's table]), and there the seed can decide a result.

### 7.3 Is the simulator the model that was scored?

Three gaps. Each is closed or measured.

1. **The pooled field.** The first version let the scored filter update `M_j` during the day while
   the simulator froze `M(·; T)`, and then said the simulator "samples the latent-variable model
   exactly". That was not true of level 2. The scored model now reads the field frozen at the
   issue instant as well (§ 4.4), so both use the same `M`.
2. **Soft attribution.** For simulated events parentage is known, so given the field, step 4
   samples the latent-variable model exactly and offspring counts are negative binomial. The
   scored filter approximates that model's density through soft attribution. Part A of § 11
   measures the gap on synthetic catalogues, before the validation period is read, and chooses
   between the filter and the fallback below.
3. **The references have the same kind of gap.** E1, E2 and the comparators are scored with
   plug-in weights on *recorded* sources, and simulated as the *full* process and then thinned.
   Those are not the same law either. The plug-in's compensator bias is small on average
   [repo: 0.6 %], but nobody has checked it day by day inside a large sequence. Stage S5 runs the
   same check on E1, E2 and C★ as on the filter.

**Declared fallback** if the filter fails its check: freeze every `Ŵ_j` and the field `M(·; T)`
at the issue instant and simulate Poisson offspring with those weights. Within the day that is an
ordinary linear Hawkes process, its analytic day log-density is exactly the law being simulated,
and the price is that nothing is learned within the day.

### 7.4 The deterministic expected count

With weights fixed at `T`, the expected rate is linear in them. Approximating
`h(τ) ≈ Σ_{k=1..32} a_k r_k e^{−r_k τ}` and writing `S_k(t)` for the expected value of the k-th
exponential state:

```
dS/dt = A S + b,      A = −diag(r) + n̄ (a ∘ r) 1ᵀ,      b = n̄ μ̄ (a ∘ r)
E[N(T, T + h)] = ∫_T^{T+h} ( μ̄ + 1ᵀ S(t) ) dt
```

solved by one 32 × 32 matrix exponential, with `Σ a_k = 1`, `S(T)` set from the historical sources
and their `Ŵ_j(T)`, and the kernel mass that falls outside `A` folded into `n̄`. The mean exists
whenever `n̄` is finite.

**`n̄` is a scalar, and that limits what this calculation can check.** It is exact only where one
number multiplies the productivity of every simulated event: `n̄ = n_br` for E0, E1, E2, C1 and RP
level 1, and `n̄ = n_br · G(T)` for C2. With level 2 or C3 the multiplier is the field `M(x; T)`,
the system is space-dependent, and the scalar count cannot be expected to match the simulator to
2 %. For those two models stage S5 checks only that the simulated mean lies between the scalar
counts computed at the smallest and the largest clipped `M` over the cells that carry 99 % of
`S(T)`. An exact per-cell count exists for ETAS and ETAS-I (proposed ADR-0077, branch
`feat/etas-expected-rate`) but takes one branching ratio for the whole region. Until it accepts a
field, the level-2 simulator's mean is bracketed, not verified.

For `(t + c)^{−p}` on `t ∈ [10⁻⁶, 2 × 10⁴]` days with `c = 0.01`, log-spaced quadrature of the
Gamma integral gives a maximum relative error of about 1 × 10⁻² with 16 terms, 1 × 10⁻³ with 24
and 2 × 10⁻⁴ with 32 at `p = 1.05` [arith; one value of `c`, no taper, pointwise only]. It must be
rechecked at the fitted parameters, with the taper and on the integral. Here the calculation has
one use: **the simulator's mean count must agree with it** (stage S5).

### 7.5 The issued mixture

For issuance — not for the claim — the forecast is a Bayes mixture of frozen experts:
E2 with prior weight 1/2, and RP level 1 and RP levels 1+2 with 1/4 each. Weights are posterior
weights from recorded-event scores up to the issue instant. To simulate a day, draw an expert with
its current weight and simulate that expert. The mixture's total log score over any period is at
least E2's minus ln 2: 3.0 × 10⁻⁵ nats per event over ComCat_25's 23,059 test events [arith]. That
inequality is asserted in code on every dataset. If it fails, there is a bug or a leak.

## 8. Evaluation

### 8.1 Datasets, the calendar cut, and what the licence rule does to the success criterion

**The cut.** `T* = 2007-01-01T00:00:00Z`, the start of ComCat_25's published test period.
**Before the registered read of stage S6, no model, reference, comparator, oracle, curve fit,
curve check, hyperparameter choice, power calculation or gate may use any real Californian event
with origin time at or after `T*`, from any catalogue.**

The first version broke this without noticing. It scored and gated on SCEDC_20's published
validation period, 2005–2014, and deliberately fitted an oracle there. That period covers the
first seven years of ComCat_25's test period. The two catalogues hold largely the same
earthquakes: 85 % of SCEDC_25's 1985–2006 events match a ComCat_25 event within 2 s and 20 km
[repo], and although the match rate after 2006 is unmeasured there is no reason to expect it to be
low. And the period contains El Mayor–Cucapah (April 2010), one of the two sequences the draft
registration's failure criterion names. The WHITE_06 rerun was worse: every WHITE_06 event is from
2008 or later [repo: `DENSE_BENCHMARK.md` § 1]. The design described the overlap as
"non-independent confirmation". It was contamination.

Splits under the cut. Dates are 1 January, 00:00 UTC.

| Dataset | Auxiliary | D-fit | D-score | Training, for the validation read | Validation, read once | Test, the registered read |
|---|---|---|---|---|---|---|
| ComCat_25 | 1971–1981 | 1981–1990 | 1990–1998 | 1981–1998 | 1998–2007 | 2007 to 2020-01-17 |
| SCEDC_20 | 1981–1985 | 1985–1990 | 1990–1998 | 1985–1998 | 1998–2007 | 2007 to 2020 |
| WHITE_06 | — | — | — | — | — | not before the read above, and then under its own registration |

- ComCat_25's training, validation and test boundaries are the benchmark's own. **D-fit and
  D-score are a time-forward fold inside its training period.** Every choice is made there, so
  that the validation period is read once and by frozen models.
- **SCEDC_20 is re-split.** The benchmark's split (train to 2005, validate to 2014, test from
  2014) cannot be used under the cut. Scores on SCEDC here are therefore **not comparable** with
  the benchmark's published SCEDC table, and that is said wherever one is reported.
- **WHITE_06 has no data before the cut.** It leaves every stage before the registered read.
  Afterwards it can carry a separately registered replication at a much lower completeness, with
  the recipe frozen and its Mc(t) curve fitted by the frozen procedure on its own training years.
  Its 2017–2021 test years overlap ComCat_25's test period around San Jacinto, so it would be a
  replication on partly the same earthquakes, read after the main result is known, and it is
  labelled that way.
- Synthetic catalogues are not subject to the cut.
- The effective number of windows in D-score, and in SCEDC_20's 1998–2007, is **untested**.
  Stage S2 counts both.

What has already been seen past the cut, and where, is recorded in § 16.

**Roles and licences.**

| Dataset | Use | Licence position under ADR-0062 [repo: `DENSE_BENCHMARK.md` § 2] |
|---|---|---|
| ComCat_25 | **primary** | USGS public-domain statement; bytes may be committed |
| SCEDC_20 | **a sensitivity analysis on largely the same earthquakes**, read in the same registered read as ComCat_25 and never counted as a second confirmation | SCEDC grants use and reproduction, not redistribution: score it, commit no bytes. Contains quarry blasts (4.9 % of matched 1985–2013 rows) |
| SCEDC_25, SCEDC_30 | nested checks on the same file, same split as SCEDC_20 | as SCEDC_20 |
| WHITE_06 | a later replication only (see above) | CC BY 4.0 |
| SanJac_10, SaltonSea_10 | **excluded** | No licence statement found for QTM. Under ADR-0062 decision 1 that is `no-explicit-grant` and cannot be used in anything published until the rights holder is asked and the asking is recorded. Both sets also lie wholly after the cut |
| synthetic pair | controls only | generator is MIT; no statement on the data |
| Japan_Deprecated | excluded | incomplete at its stated Mc (quiet-time b = 0.23) |

The roadmap's success criterion is an interval excluding zero on **5 of 7** datasets. With the two
QTM sets excluded and one calendar cut, there is **one** primary Californian test (ComCat_25), one
sensitivity analysis on the same earthquakes at a lower threshold and with another network's
magnitudes (SCEDC), and one later replication (WHITE_06). Counting the three SCEDC cuts would be
one set of southern Californian earthquakes counted three times. **The criterion cannot be met
honestly as written.** § 13 proposes a replacement; until the roadmap is amended this design
registers one joint experiment and makes no programme-level claim.

Everything here is Californian. Nothing in this design is evidence about any other region.

### 8.2 What is reported for every scored period

**Three contrasts, with equal prominence** — the same table, the same sentence:

1. **RP-ETAS-I against C★**, and against E2. The mechanism: does per-source latent productivity
   add anything to a hard-threshold ETAS-I that already adapts, and how much of the gain over a
   frozen E2 did the simple comparators take?
2. **RP-ETAS-I against E1p.** The ADR-0059 reference: the unpolished ETAS-I of ADR-0066. This is
   the contrast the scorer registry requires (ADR-0055 decision 3).
3. **RP-ETAS-I against P**, on ComCat_25. The published model.

**The wording rule.** A sentence saying RP-ETAS-I "beats ETAS-I" requires contrast 3 to have been
run and its interval to exclude zero. If P was not run — it did not fit in memory and no rented
machine was approved — or was run and not beaten, the claim is limited, everywhere it appears, to
**"beats a hard-threshold ETAS-I variant (ETAS-I★) and its adaptive versions"**, followed either
by what P scored or by the words "the published detection-probability model was not run".

As written, neither sentence requires RP-ETAS-I to beat plain ETAS (E0). Whether it must is open
(§ 13 item 11). Until it is decided, any claim states the gain over E0 in the same sentence.

Also reported:

- the paired recorded-event gain per event of every rung over E2, E1, E1p and E0, temporal and
  spatial parts separately, with block-bootstrap intervals at five block lengths and the
  sequence-level interval of § 5.5;
- the same table by sequence: El Mayor–Cucapah and Ridgecrest separately, and every M ≥ 6
  sequence;
- for the E1-against-E0 contrast, which lives in one or two effective windows per period, **no
  per-dataset interval**; it is reported per sequence and pooled over sequences;
- the controls of § 4.7, the two synthetic controls, and the α shift with its standard error;
- how often each side of the level-2 clip binds;
- the leaky ablation, labelled.

### 8.3 The detectable effect, stated before the result

**The relevance threshold, 0.02 nats per event, is a decision value, not a measurement.** It is
the gain at which this design proposes the repository would replace its catalogue reference with
the challenger: a 2 % improvement in the geometric-mean probability assigned to each recorded
earthquake, about 460 nats over ComCat_25's 23,059 test events [arith]. The first version called
it "anchored" on the 0.027 nats per event of Mizrahi et al. (2021). That figure is a different
quantity (§ 1.2) and anchors nothing here. The value is for the roadmap's owner to confirm or
replace before S2 starts (§ 13). After that it is not moved.

**Planning arithmetic.** Minimum detectable effect in a single test at 80 % power, two-sided 5 %:
`MDE = 2.80 × SE`. Before any model exists, `SE ≈ s / √K`, with `K` the Kish effective number of
30-day windows [repo] and `s` the between-window standard deviation of the per-event gain, **which
is unknown**. Only one period this design may touch has a measured `K`:

| | K | s = 0.05 | s = 0.10 | s = 0.20 |
|---|---|---|---|---|
| ComCat_25, validation 1998–2007 | 58.7 | 0.018 | 0.037 | 0.073 |
| ComCat_25, D-score 1990–1998 | untested | | | |
| SCEDC_20, validation 1998–2007 | untested | | | |

Entries are nats per event and [arith] from an assumed `s`.

**These figures are optimistic, for a reason the first version missed.** `K` counts all events.
The gain is expected on the offspring of parents with five or more expected direct aftershocks:
0.5–0.7 % of events at the published Californian values (§ 4.7). ComCat_25's validation period
holds 24 independent M ≥ 5 sequences and two at M ≥ 6 [repo]. The sample for this contrast is
tens of sequences, not 58.7 windows, and its `s` will be larger than that of a contrast spread
evenly over events.

How much larger depends on α/β, in the wrong direction. Under the known-parentage idealisation,
with parents treated as independent, the contrast's own detectable effect over ComCat_25's 23,059
test events is 0.016–0.019 nats per event at α/β = 0.41–0.46, and **0.09 to 0.26 at α/β = 0.78**
(branching ratio 0.8 in both cases),
depending on the largest magnitude present (`m_ref + 4.7` to `m_ref + 6.45`) [arith; the
reviewer's 0.055–0.086 is reproduced at its upper end]. The variance sits in the few largest
parents. So where the mechanism would be strongest the contrast is noisiest, and a fixed ceiling
on the MDE — the first version refused registration above 0.04 — would have refused exactly the
case with the most to find. That rule is replaced below.

**The chain of gates.** A positive claim needs three scores in a row on three disjoint periods:
D-score (proceed if `ĝ ≥ SE`), validation (register if `ĝ − SE ≥ 1.96 SE`), test (claim if the
interval excludes zero). The probability of reaching a registered positive claim, if the three
estimates are independent and normal with the same standard error [arith]:

| SE | which is | Single-test MDE | Bound a null gives (1.96 SE) | True gain 0.01 | 0.02 | 0.05 | 0.10 |
|---|---|---|---|---|---|---|---|
| 0.0065 | s = 0.05 at K = 58.7 | 0.018 | 0.013 | 0.02 | 0.46 | 1.00 | 1.00 |
| 0.013 | s = 0.10 at K = 58.7 | 0.037 | 0.026 | 0.001 | 0.02 | 0.78 | 1.00 |
| 0.026 | s = 0.20 at K = 58.7, or s = 0.10 at K = 15 | 0.073 | 0.051 | < 0.001 | 0.001 | 0.06 | 0.78 |

With no true gain the chain produces a claim fewer than once in 10⁵ tries. The entries are upper
limits on the probability of a claim: they leave out the S2 ceiling gate, Part A, the oracle test
and the consistency tests, each of which can also stop the build. The consistency part could matter
most: the draft registration compares pass rates up to 18 times with no tolerance (§ 13 item 13),
so the chance of a claim at a gain of 0.05 is below the 0.78 shown, by an amount nobody has
computed. For comparison, the first
version's chain at its own registration limit reached a claim at a true gain of 0.02 about 8 times
in 100, before its two further significance requirements [arith: 0.29²]. It did not say so.

**Read plainly.** This design can certify a gain of 0.05 if `s` is 0.10 or less, and a gain of
0.10 unless `s` is well above 0.20. **It cannot certify its own central guess of 0.02** unless `s`
is near 0.05, and then about half the time. A null bounds the gain below the 0.02 threshold only
if `s < 0.078` on ComCat_25 [arith: 0.02 √58.7 / 1.96]. At `s = 0.10` a null says "below 0.026",
which does not exclude a relevant effect.

**What S2 replaces this with.** The table is a normal approximation with an assumed `s`. Stage S2
measures the per-window series of the comparator contrasts on D-score and reruns the chain by
simulation, with **whole sequences as the resampling unit** and a true gain of 0.01, 0.02, 0.05
and 0.10 injected in proportion to each window's expected offspring of learnable parents, which is
where the model says the gain is. It has to include the registration's consistency criterion, which
the table omits. The simulated probabilities are published before S3 starts, and
one of them is a gate (S2(c)). No compute job was allowed in writing this document, so that
simulation is not here.

**The registration rule** (stage S6). The registration states the power of the test read at the
*shrunk* validation estimate `ĝ_V − SE_V`, taking the test period's standard error to be no
smaller than the validation period's; no credit is taken for the longer test period, because two
sequences dominate it. Registration is refused if that power is below 0.5, which is the condition
`ĝ_V ≥ 2.96 SE_V`. It also states the bound a null would give, `1.96 SE`. A refusal publishes the
validation result with both numbers.

### 8.4 Consistency tests on simulated catalogues

For E0, E1, E2, C★ and RP-ETAS-I: 10,000 recorded-event catalogues per issue day; the
catalogue-based number, spatial, magnitude and pseudo-likelihood tests and the calibration test
(uniformity of the observed quantiles across days). Pass rates are reported over the whole period
and inside the El Mayor–Cucapah and Ridgecrest windows.

Two rules guard against a hollow pass:

- **A wider forecast passes the number test more easily.** Latent productivity widens the count
  distribution. So calibration is judged by the uniformity test and sharpness by the log score;
  a higher pass rate alone is never reported as an improvement.
- **Every test ships its power** (ADR-0055 decision 4): the rejection rate of each test when C★'s
  forecasts are scored on catalogues simulated from RP-ETAS-I at its fitted parameters, and the
  reverse. A test that cannot tell the two models apart has not been passed by either.

pyCSEP remains the scorer of record (ADR-0010, ADR-0061). If its per-catalogue Python loop is too
slow for about 10⁸ catalogues per model, vectorised statistics are written and must reproduce
pyCSEP's on 50 sampled days before they are trusted.

### 8.5 Declared secondary analyses

Run whatever the primary shows, and reported with it:

1. Mc(x, t) from T2 in place of Mc(t), for every model at once.
2. The curve raised and lowered by 0.3 magnitude units. A conclusion that changes sign is reported
   as depending on the completeness law.
3. Soft detection: a two-parameter detection function replacing the hard mask, given to E2, to the
   comparators and to RP-ETAS-I alike, on all events above `m_ref`.
4. Sources restricted to `m ≥ m_ref + 0.5` with unchanged targets, to see whether any gain comes
   from small events.
5. E2 with **all** parameters refitted every 30 days on ComCat_25, as the published comparisons
   do, **if** rented compute is approved (§ 9). C1 is the affordable stand-in, and how far it
   falls short of a full refit is otherwise unknown.

The published detection-probability model is no longer in this list. The first version had it
here as "not blocking". It is now contrast 3 of § 8.2 and decides the wording of any claim.

## 9. Compute plan for one 16 GB laptop

**Every figure in this section is [arith] from an assumed unit cost. Nothing was timed.** The first
action of each stage is a timing test with a go/no-go, and those tests are stop rules in § 10.

Sizes [repo, benchmark files as counted in `DENSE_BENCHMARK.md`]:

| | Development events | All events | Event pairs, all | Test days | Test events |
|---|---|---|---|---|---|
| ComCat_25 | 70,374 | 92,263 | 4.3 × 10⁹ | 4,764 | 23,059 |
| SCEDC_20 | 117,290 | 130,424 | 8.5 × 10⁹ | 2,191 | 14,351 |
| WHITE_06 | 34,556 | 58,636 | 1.7 × 10⁹ | 1,461 | 26,914 |

The SCEDC_20 and WHITE_06 rows use the benchmark's own splits. Under § 8.1 SCEDC_20's test period
is 2007–2020 (4,748 issue days) and WHITE_06 is not used before the registered read. SCEDC_20's
test-event count under the new split is deliberately not counted: counting it reads data past
the cut.

**Memory.** Pairs are never stored. A chunk of 2 × 10⁶ pairs with ten float64 columns is 160 MB.
Per-source state (`N_j`, `L_j`, `M_j`, cached masses) is tens of megabytes. Target: peak resident
memory under 8 GB in every stage.

**One likelihood pass.** Assume the 100 km rule keeps 10–30 % of pairs on the two regional sets.
At an assumed 40 ns per retained pair in compiled code: roughly 20–50 s single-threaded on
ComCat_25 and 35–100 s on SCEDC_20 over all their events, and proportionally less on the pre-cut
periods that every stage before S6 uses. **The 40 ns is untimed, and it has to cover more than a
kernel product.** In a filter pass every retained pair also needs `L_j(t_i)`, an incomplete-gamma
evaluation. The plan is to tabulate `H` on a log-time grid once per pass and interpolate, with the
interpolation error held to stage S1's gate (b). If that does not hold, the unit cost rises
several-fold and every figure below rises with it. Stage S1(f) times it. E2's pass parallelises
over the laptop's cores; a filter pass (C2, C3, RP-ETAS-I) does not.

**Fits.** In **core-hours**. Elapsed time is core-hours divided by the number of cores a parallel
pass actually uses, and by one for a sequential pass.

| Work | Passes | Core-hours |
|---|---|---|
| E2, two datasets, three fitting periods (D-fit, training, training plus validation) | 6 fits × 300 parallel passes | 10–40 |
| C1, C2 and C3, the same six | about 130 sequential passes a set for C2 and C3 together; C1 negligible | 5–20 |
| RP-ETAS-I levels 1 and 2 with R1b, shuffle and noq, the same six | about 20 fits × (300 sequential + 100 parallel) passes | 50–200 |
| § 11's experiment | see § 11 | 50–100 |
| E0 and E1p through the pinned package | 6 fits each | **unknown** — see below |
| P on ComCat_25 | 2 fits at the authors' 23 h per single-core inversion [source] | about 46, if it fits in memory |

The package fits are the risk. The benchmark reports 9.0 h (ComCat), 13.7 h (SCEDC_20) and 3.9 h
(White) for plain ETAS on a 32-core server CPU [source], and the package builds its pair table in
memory. Whether SCEDC_20's table fits in 16 GB is **unverified**. Upstream 4.0 reports its example
inversion about eight times faster than before [source]; this repository pins 3.0.0, and moving the
pin is an ADR. Options if SCEDC_20 does not fit, in order of preference: use SCEDC_25 as the
southern Californian sensitivity set; fit E1 with this design's own engine once it has reproduced
the package on the smaller sets, recorded by ADR as a change to the baseline of record; rent a
machine.

**Simulation.** About 9.5 × 10⁷ catalogues per model over the two test periods of § 8.1 (4,764 and
4,748 issue days) [arith]; the number of simulated events is of order 10⁹ and was not recomputed
for the new split. The stock simulator cannot do this: at the benchmark's reported median of 85 s
per 100 catalogues per day [source], ComCat_25 alone is about 11,000 hours. A batched simulator that
advances all 10,000 catalogues per array pass handles about 5 × 10⁴ events on an ordinary ComCat
day; at an assumed 0.05–0.5 s per day that is 0.1–1.2 h per model for ordinary days.
Ridgecrest-class days can reach 10⁷ simulated events and are processed in batches under the memory
target. Budget: 6 h per model, five models (E0, E1, E2, C★ and RP-ETAS-I). Storage: counts, cell
sums and quantiles only — a few gigabytes.

**Total.** Roughly 200–450 core-hours over the stages if every stage runs, simulation included,
plus the package fits [arith]. If the S2 gate stops level 1: about 15–60, or 60–110 with the
published model. The first version said "100–300 laptop-hours" and, for § 11, "one laptop-day".
The second was wrong, and the first blurred an hour of one core with an hour of the laptop.

**Paid compute.** None is proposed. Three contingencies would need the owner's approval first, and
no figure is a quote:

- one day of a 64 GB, 16-vCPU cloud instance for the SCEDC_20 package fit, at an assumed
  US$0.5–1 per hour: **about US$12–25**;
- the published detection-probability model (P) on ComCat_25, two fits at the authors' 23 h per
  single-core inversion [source]: feasible here over two days if memory allows, which is
  unverified; otherwise one day of the same instance, **about US$12–25**. Without P no result
  here may be described as beating ETAS-I (§ 8.2);
- E2 with all parameters refitted every 30 days over ComCat_25's test period, as the published
  comparisons do: 159 inversions [arith: 4,764 days / 30]. At the benchmark's 9.0 h on a 32-core
  server [source] that is about 1,400 server-hours; at an assumed US$1.5–3 per hour for such a
  machine, **about US$2,100–4,300**. If upstream 4.x's reported eightfold speed-up held on this
  catalogue it would be about US$270–540, and warm-starting each refit from the last should cut
  it further. Neither is tested. Not proposed; C1 stands in for it.

If the simulator misses its timing target the remedy is fewer issue instants (a pre-registered
7-day schedule), not rented machines.

## 10. Staged build

Each stage ends in a number compared with a threshold fixed here. "Stop" means stop and publish
what was measured, with its bound. No stage before S6 touches an event at or after 2007-01-01
(§ 8.1), and only S4 and S5 touch the validation period.

| Stage | Builds | Proceed only if | Otherwise |
|---|---|---|---|
| **S0** Preconditions (about a week) | Numerical regression of the pinned variable-completeness inversion against upstream 4.1.0 on the ADR-0066 fixture. The capped source weight of § 4.3 checked on 2,000 synthetic catalogues with the generator of proposed ADR-0073. The calendar-cut loader and its test (§ 6). The ADRs of § 13 | (a) no fitted parameter differs by more than 1 % relative and b by more than 0.01 between pinned and upstream; (b) issuance ratio with the capped weight within 0.02 of 1 **and** within 3 standard errors, for `0 < Δ ≤ 1` and, now that the variance is finite, for `Δ > 1`; (c) the calendar-cut test passes on the real ComCat_25, SCEDC and WHITE_06 files | (a) re-pin by ADR and withdraw the ADR-0066 fixture table before anything else; (b) no cap means no finite-variance simulation: stop; (c) nothing else starts until it does |
| **S1** Scoring engine (2–3 weeks) | Recorded-event score for E0, E1p and E1; compensator; pair sums; leakage tests | (a) per-event log rates equal to the pinned package's to 1e-8 relative at `Δ ≡ 0` on the fixture; (b) doubling every quadrature order, and halving the spacing of every interpolation table, moves the score by less than 1e-4 nats per event; (c) far-field lumping error below 1e-3 in `ln Λ` on 1,000 random targets against brute force; (d) perturbing any event at or after `t` leaves `Λ(t)` bit-identical; (e) on 200 thinned synthetic catalogues, E1 with `μ0`, `κ0` and the exponent `η` of § 4.3 fitted on the first 80 % has a held-out compensator ratio within 0.005 of 1 and within 3 standard errors, and time-rescaling KS rejections at the 0.05 level in 2–9 % of catalogues; (f) one pass on SCEDC_20's pre-cut data in under 120 s with peak memory under 8 GB, **and the measured cost per retained pair, incomplete-gamma work included, is written down and §§ 9 and 11 are re-costed from it** | fix; for (f), tighten the cutoff and re-pass (c), or replace SCEDC_20 by SCEDC_25 |
| **S2** References, comparators, and the two gates on the challenger (2–3 weeks) | E0, E1p, E1, E2, C1, C2 and C3 fitted on D-fit and scored on D-score, ComCat_25 and SCEDC_20. E2 fitted on the whole training period (not scored on validation). P fitted on ComCat_25 training if it fits in memory. The per-sequence E1-against-E0 table. The effective number of windows and of sequences in D-score. The gate-chain simulation of § 8.3 | (a) positive control: on 20 synthetic catalogues with at least 10 % of events removed by the declared law, E1 beats E0 with an interval excluding zero and recovers at least 50 % of E0's loss against the true model; (b) **the ceiling gate**: at E2's fitted α/β, branching ratio and β on ComCat_25 training, the known-parentage ceiling of § 3.1 for parents with five or more expected direct aftershocks is at least 0.02 nats per event; (c) **the power gate**: in the gate-chain simulation, a true gain equal to that ceiling reaches a registered claim at least half the time | (a) E1 is not a working incompleteness baseline: stop and repair it; (b) **level 1 is not written**: publish the ladder, the comparators, the fitted α/β and the ceiling; (c) even the most the mechanism could deliver cannot be certified on this catalogue: stop the challenger and publish the same things with the simulated power. In both cases the reference measurement continues under the dense-benchmark registration, which this design does not own |
| **S3** The decisive experiment (1–2 weeks of engineering, about 50–100 core-hours) | § 11, on synthetic catalogues and on D-fit / D-score only | § 11's rule says proceed | stop and publish the bound |
| **S4** The validation read, part 1: the score (about a week) | The configuration frozen in S3, fitted on training (1981–1998), scored **once** on validation (1998–2007), with every comparator and control | (a) on ComCat_25, the primary contrast has power at least 0.5 at its shrunk estimate: `ĝ_V ≥ 2.96 SE_V` (§ 8.3); (b) on the two synthetic controls no gain: upper 95 % bound below 0.005; (c) the shuffled-history model scores below the real one | stop. A gain that passes (a) and fails (b) is published as an artefact with its mechanism. Nothing is refitted or reconfigured after this read |
| **S5** The validation read, part 2: simulator and consistency tests (2–3 weeks) | Batched simulator; recorded-event thinning; tests; power. The models are the ones frozen before S4; S5 can stop the build and cannot change them | (a) median time per issue day at most 0.5 s for 10,000 catalogues on ComCat_25, peak memory under 8 GB; (b) simulated mean count within 2 % of the deterministic count and within 3 standard errors for E0, E1, E2, C1, C2 and RP level 1, and inside the bracket of § 7.4 for C3 and level 2; (c) E1, E2 and C★, each scored on 200 thinned catalogues simulated from its own full process: time-rescaling KS rejections in 2–9 %; (d) vectorised statistics reproduce pyCSEP's on 50 days to within Monte Carlo error; (e) RP-ETAS-I's validation pass rate on each of the number, spatial and pseudo-likelihood tests not more than 2 percentage points below C★'s or E2's, and its calibration test not rejected where theirs is not | (a) move to the 7-day schedule; (c) a reference that fails is a baseline defect: stop and repair it before any claim against it; (e) not registered — publish the validation result as a likelihood gain that fails consistency |
| **S6** Registration and the single test read (about a week) | The registration of § 12 committed and pushed, carrying the measured power at the shrunk gain and the bound a null would give; refit on training plus validation (to 2007); one read of the test period, ComCat_25 and SCEDC_20 together | the rule of S4(a) held, and every OPEN field is closed | publish the validation-period result with the power and the bound; do not read the test period |
| **S7** Extensions (conditional) | A WHITE_06 replication; level 3 background; the anisotropy question of § 14 | only after S6 has been read, each with its own registration | — |

The thresholds — 0.02 for relevance, 0.5 for power at the shrunk gain, one standard error for the
S3 futility rule — are choices. They are fixed by the commit of this file and are not to be moved
after a result is seen. § 8.3 says what the first is and is not based on.

**What changed in this table, and why** (§ 16): S4's old condition (c), that the fitted α not fall
below E2's, is gone, because the sign was never derived. S4's old conditions on two further
significant contrasts are gone: one primary contrast per stage. The fixed refusal above an MDE of
0.04 is replaced by a rule on power at the estimated gain. S5's filter check moved to S3 so that
the choice between the filter and its fallback is made before validation is read. S4 and S5 are
now two parts of one read by frozen models, where the first version let S3, S4 and S5 each act on
the same validation period.

A readout that is free once S2's fits exist, and is **not** a gate: among sources expected to have
five or more direct aftershocks, the dispersion of the package's attributed counts against their
expectations, compared with its distribution over 200 catalogues simulated from the E1 fit. It says
whether over-dispersion is visible at all before any filter is written.

## 11. The cheapest decisive experiment

**Question.** Once a hard-threshold ETAS-I has reacted to the events it sees, *and* has been given
a simple way to adapt, does learning each source's productivity add information? ETAS-I already
adapts: a productive sequence produces more events and each one raises the rate. A global or
regional multiplier adapts further. No published number separates these effects from per-source
learning.

**It starts only if both S2 gates passed.** It needs S1's engine, S2's comparators and the level-1
filter: one to two engineering weeks beyond S2, and about **50–100 core-hours** [arith, from § 9's
untimed unit cost; Part A is about 40 of them]. On the laptop's performance cores that is two to
four days, not the one the first version claimed. No forecasting simulator is involved. **No event
at or after 2007-01-01 is involved, and no event of the validation period.**

**Part A — three synthetic truths, one setting.** At E2's fitted parameters on ComCat_25 training
— the measured α/β, not the two assumed values of the first version — simulate 16 catalogues of
about 20,000 events for each of three truths, all capped and all thinned by the declared law:

- **A1: `W ≡ 1`, isotropic kernel.** The negative control.
- **A2: lognormal `W`, coefficient of variation 1.05, isotropic kernel.** Lognormal on purpose:
  the model assumes gamma and should not be handed its own assumption.
- **A3: `W ≡ 1`, elongated aftershock zones.** Parents above the learnable threshold scatter
  their direct aftershocks about a line of random strike whose length follows a declared magnitude
  scaling, with the same mass as the isotropic kernel. The confound control.

On each catalogue fit E2, C2, C3 and level 1 — all with the isotropic kernel — on the first 80 %
and score the rest. Reported per arm: the fitted `ψ`; **the α shift (level 1's α minus E2's) and
its standard error across catalogues**; level 1's gain over C★; and, on A2, the time-rescaling KS
rejection rate of the filter scored on catalogues from its own model, which is the check of
§ 7.3 item 2.

**Part B — the filter on a training fold.** ComCat_25 (primary) and SCEDC_20 (sensitivity): fit on
D-fit, score on D-score (1990–1998). Models: E2, C1, C2, C3, level 1, levels 1 and 2, and the
controls R1b, R3-shuffle and R3-noq. One primary contrast, on ComCat_25: the better of the two RP
configurations against C★. The configuration chosen here is the one frozen for S4.

**Part C — oracle ceiling, on D-score.** Fit levels 1 and 2 **on D-score itself**. This is
deliberately leaky inside the training period and is labelled so in every file it touches. For a
family with fixed feature definitions and frozen parameters, no training procedure can score
higher on a period than the maximum over parameters on that period. Compare it with the honest C★
(fitted on D-fit) and with E2 fitted on D-score. The first version ran this on the validation
period, which made validation a fitted period before it was a gate.

**The rule, fixed by the commit of this file.**

- **Stop** if any of these holds:
  - A1: level 1 loses more than 0.001 nats per event to E2, or fits `ψ > 0.1`. Then the filter
    invents scatter and nothing downstream can be believed until it does not.
  - A2: the upper 95 % bound of level 1's mean gain over C★ is below 0.02 nats per event. Then
    ETAS-I's own feedback and a simple multiplier absorb productivity scatter of the published
    size, and that is the finding. With 16 catalogues of about 4,000 scored events each, the bound
    sits about 0.008 above the mean at the published exponents [arith, known-parentage
    idealisation], so this rule fires when the mean gain is below about 0.012.
  - A2: the filter's KS rejection rate on its own model's catalogues is outside 2–9 % **and** the
    frozen fallback of § 7.3 also fails the gain rule above. If only the filter fails, the
    fallback becomes the model and Parts B and C are run with it.
  - Part B: the profile's maximum is at `ψ = 0` on ComCat_25.
  - Part B, futility: on ComCat_25 the primary contrast's estimate is below one standard error
    (`ĝ_D < SE_D`, from the wider of the block and sequence intervals). With no true gain this
    stops the build 84 times in 100; at a true gain of two standard errors it stops it 16 times
    in 100 [arith].
  - Part B: the shuffled-history model scores at least as high as the real one. That is a defect,
    not a finding.
  - Part C: the oracle's gain over the honest C★ is below 0.02 nats per event on ComCat_25. Then
    nothing in this family, however trained, reaches the relevance threshold on that period.
- **A3 does not stop the build. It decides what may be said** (§ 4.7).
- **Proceed** to S4 otherwise, with the RP configuration and the filter-or-fallback choice frozen.
- There is no "undecided" branch. The first version had one, and it reran Part B on WHITE_06,
  every event of which lies after the cut.

**What was removed.** The first version stopped if the upper 95 % bound of the honest gain was
below 0.02 on both datasets. With an estimate of exactly zero that needs `s < 0.078` on ComCat_25
and `s < 0.041` on SCEDC_20, against a middle planning value of 0.10 [arith]: it could not fire.
It is replaced by the futility rule above, which can. The first version's proceed rule asked for
two further significant contrasts (over R1b and over the shuffle); they are now reported without a
significance requirement.

**Limits.** The oracle ceiling holds for these features, with frozen parameters, on one eight-year
fold. It does not bound a different family. SCEDC_20 is a sensitivity analysis on largely the same
earthquakes, so agreement with ComCat_25 is one result, not two. How many large sequences D-score
holds is untested until S2 counts them; if it is a handful, Part B is weak in both directions and
its standard error will say so. The experiment can kill the idea; passing it supports nothing
beyond permission to continue.

## 12. Draft pre-registration

Nothing under `experiments/` was created. The block below has open fields and would not pass
`validate-prereg`. Under ADR-0056 decision 6 any registration on this benchmark is **weak**: the
data is public, predates every possible registration, and its test period contains two of the most
studied sequences in California. It is weaker still here, because this repository has already
fitted ETAS across the whole test period and scored forecasts on Ridgecrest (§ 16.3).

```yaml
# ============================================================================================
# DRAFT — NOT REGISTERED. This is not a pre-registration. It is not under experiments/, it has
# open fields, and no result may cite it. Copy it into experiments/<id>/preregistration.yaml
# only after stages S0-S5 of docs/FORECASTER_DESIGN.md have passed and every OPEN field is closed.
# The interval in scoring_rule is itself open: proposed ADR-0082 (section 13 item 14).
# ============================================================================================
experiment_id: rp-etas-i-vs-adaptive-etas-i-star-california      # OPEN
hypothesis: >-
  On the recorded events of the EarthquakeNPP ComCat_25 test period (2007-01-01 to 2020-01-17),
  RP-ETAS-I (configuration frozen at stage S3; parameters frozen after one refit on 1981-2007) has
  positive recorded-event log-score gain per event over the best of four hard-threshold ETAS-I
  comparators fitted on the same data by the same recipe: ETAS-I* frozen (E2); E2 with mu0 and
  kappa0 re-estimated every 30 days from past data (C1); E2 with one global online productivity
  multiplier (C2); E2 with a regional online productivity multiplier (C3).
arm: >-
  OPEN. The verdict uses a continuous-time point-process log score, for which no scorer is
  registered (ADR-0055 decision 2 would report NOT_IMPLEMENTED). The consistency tests use the
  simulated_catalogues arm. A scorer registration must precede this file.
region_id: earthquakenpp-california                        # OPEN: no region record exists
magnitude_min: 2.5
magnitude_max: 8.95                                        # OPEN: the m_max of every model; fix it
magnitude_scale: >-
  OPEN. The benchmark publishes no magnitude type. See ADR-0075 (proposed) decision 4.
lead_time: 0d
horizon: 1d                                                # issued 00:00 UTC daily
calendar_cut: >-
  2007-01-01T00:00:00Z across every Californian catalogue. No fit, score, oracle, curve check,
  hyperparameter choice or gate of this experiment used any event at or after it before this
  file's commit. The repository had already used later Californian data, as recorded in
  FORECASTER_DESIGN.md section 16.3:
  (1) plain ETAS was fitted to California 1976-2022, across this whole test period, and its
  parameters and branching ratio were published (docs/ETAS_BASELINE.md); six 30-day windows of
  January to June 2022 were scored from it (docs/BASELINE_RESULTS.md);
  (2) ADR-0066 fitted ETAS and ETAS-I to California 2018-2019 with Ridgecrest inside the window;
  (3) ETAS forecasts and alarm sets were scored on six 30-day Californian windows from 2019-07-01,
  the first of which contains Ridgecrest (RELEASE_STATUS.md), and test fixtures of two other
  models were fitted to the same 2018-2019 slice;
  (4) the published California exponents this design was planned on come from fits to 1970-2019;
  (5) event counts, effective-window counts and completeness ratios for SCEDC to 2014, WHITE_06
  2009-2017 and the two QTM sets 2009-2016 were computed in the dense-benchmark analysis, with no model fitted or scored;
  (6) ADR-0074 fitted and scored completeness models, not forecasts, on ComCat California 2017 and
  on the first 14 days of Ridgecrest 2019.
  Nothing from any of these may choose, start, bound or accept anything here.
scoring_rule: >-
  Paired recorded-event log-score gain per target event on the domain m >= Mc(t), pooled over
  30-day windows, compensator differences included (FORECASTER_DESIGN.md section 5.5). The
  comparator is the highest-scoring of E2, C1, C2 and C3 on the test period, re-chosen inside
  every bootstrap replicate. 95 percent circular moving-block bootstrap over windows at block
  lengths 1, 2, 3, 5 and 8 (ADR-0065), and a second interval resampling whole sequences; the wider
  is the result. Targets, input catalogue, beta, m_max and Mc(t) are identical for every model.
  Temporal and spatial parts reported separately; the magnitude part cancels by construction.
reference_baseline: >-
  For the verdict: the best of E2, C1, C2 and C3. Reported with equal prominence and not used for
  the verdict: package ETAS-I as fitted under ADR-0066 with the declared Helmstetter curve,
  unpolished (E1p, the ADR-0059 reference); the published detection-probability ETAS-I
  (lmizrahi/petai) if it was run (OPEN: state whether it was); recorded-event ETAS-I (E1); plain
  ETAS from lmizrahi/etas at the pinned commit (E0).
claim_wording: >-
  "Beats ETAS-I" may be written only if the interval for the gain over the published
  detection-probability model also excludes zero. Otherwise: "beats a hard-threshold ETAS-I
  variant (ETAS-I*) and its adaptive versions", with the published model's score or the statement
  that it was not run.
completeness: >-
  Mc(t) only, coefficients (OPEN) fitted on 1981-1990 and accepted on 1990-1998. This is the
  weaker version the roadmap permits; the Mc(x, t) rerun is a declared secondary analysis.
reported_not_predicted:
  - fitted alpha under RP-ETAS-I minus fitted alpha under E2, with its standard error
  - the gain over each of E2, C1, C2, C3, and over E2 with alpha = beta
  - the shuffled-history control, as a defect check
  - how often each side of the level-2 clip binds
consistency_tests: >-
  10,000 recorded-event catalogues per issue day for E0, E1, E2, the best comparator and
  RP-ETAS-I; catalogue-based number, spatial, magnitude and pseudo-likelihood tests and the
  calibration test, alpha 0.05; pass rates over the whole period and within the El Mayor-Cucapah
  and Ridgecrest windows (OPEN: window definitions); each test's power against the other model
  reported.
sensitivity_read_in_the_same_read: >-
  SCEDC_20 under this repository's split (train 1985-1998, validate 1998-2007, test 2007-2020),
  which is not the benchmark's. Largely the same earthquakes as ComCat_25. It cannot rescue or
  overturn the verdict; a sign disagreement is reported as a dependence on network and threshold.
as_of: OPEN                                         # the dense draft uses 2026-07-14T18:04:55Z
data_vintage: >-
  Datasets/ComCat/ComCat_catalog.csv at EarthquakeNPP commit 26d18048 (OPEN: full sha256). Per-event
  availability times unknown. Public data already scored by others: retrospective, and under
  ADR-0056 decision 6 this registration is weak (data predates registration).
statistical_power:
  alpha: 0.05
  target_power: 0.8
  effect: >-
    OPEN. Three numbers, all measured on the 1998-2007 validation period: the validation estimate
    and its standard error (wider of block and sequence intervals); the power of this read at the
    shrunk estimate (estimate minus one standard error), taking the test standard error to be no
    smaller than the validation one; and the bound a null would give (1.96 standard errors).
    Registration is refused if that power is below 0.5.
failure_criterion: >-
  OPEN: condition (2) has no tolerance, while stage S5(e) allows 2 percentage points on the same
  tests (FORECASTER_DESIGN.md section 13 item 13); and whether failing to beat plain ETAS (E0) is
  a failure (item 11).
  Any one of: (1) the interval for the gain over the best comparator includes or lies below zero
  at any of the five block lengths or in the sequence-level interval; (2) RP-ETAS-I's daily pass
  rate on the number, spatial or pseudo-likelihood test is below the best comparator's or E2's
  over the whole test period, or within the El Mayor-Cucapah window, or within the Ridgecrest
  window; (3) the shuffled-history control scores at least as high as the model. Then RP-ETAS-I is
  not shown to beat an adaptive hard-threshold ETAS-I on this catalogue; the best comparator is
  adopted as the reference, and the result is published with its bound and the per-sequence table.
secondary_analyses_declared:
  - Mc(x, t) from T2 in place of Mc(t), all models
  - the Mc(t) curve shifted by plus and minus 0.3
  - soft detection given to E2, the comparators and RP-ETAS-I
  - sources restricted to m >= 3.0 with unchanged targets
  - E2 with all parameters refitted every 30 days, if rented compute was approved
  - the issued Bayes mixture, with the ln 2 bound asserted
  - a deliberately leaky fit, labelled as an ablation
test_data_paths: []                                 # OPEN: DVC pointer, committed after this file
```

There is no separate companion registration for SCEDC_20: it is read in the same read, as a
sensitivity analysis. A WHITE_06 replication would be a later file of its own (§ 8.1).

## 13. Decisions this design needs before work starts

None of these is made by this document. Items 9 to 15 are conflicts found in §§ 4, 5, 10 and 12 after
other branches had begun to build from them. The definitions and gates there are unchanged, and each
conflict is stated here until the owner settles it.

1. **A recorded-event log score for ETAS-I.** Proposed ADR-0073 decision 2 refuses an ETAS-I
   likelihood, correctly. This design needs a differently named, differently scoped quantity
   (§ 5.2). Proposed ADR-0078 defines it, builds it and states the plug-in's measured bias; it
   awaits acceptance.
2. **A capped source weight, and `α ≥ β` permitted under it** (§ 4.3). Proposed ADR-0073 decisions
   3 and 4 refuse both. Draft ADR-0079 proposes the capped form of § 4.3 for the recorded-event
   score only; its synthetic check is not written up. If `α ≥ β` is permitted and
   a fit lands there, the uncapped package ETAS-I (E1p) cannot be scored and contrast 2 of § 8.2
   has no reference; the ADR has to say what replaces it.
3. **Thinning simulated catalogues to recorded events for consistency tests** (§ 7.1 step 5).
   Proposed ADR-0073 defers it because it changes what a forecast grid means. For a recorded-event
   claim it is required.
4. **The T5 success criterion.** Proposed replacement, for the roadmap's owner to accept, change or
   reject: *on ComCat_25, a gain over the best adaptive hard-threshold ETAS-I comparator whose
   interval excludes zero at every block length and at sequence level, with consistency pass rates
   at or above the comparator's including the two named sequences; SCEDC_20 read alongside as a
   sensitivity analysis on the same earthquakes; the words "beats ETAS-I" reserved for a result
   that also beats the published detection-probability model.* Also for decision: whether to ask
   SCEDC for an explicit grant on the QTM catalogue.
5. **A registered scorer for the point-process log score** (ADR-0055 decision 2), and whether the
   pin on `lmizrahi/etas` moves to 4.1.0 for speed and seeded simulation, which changes the
   baseline of record and is its own ADR.
6. **The calendar cut, and who reads the test period first.** The cut of § 8.1 departs from the
   benchmark's SCEDC split and from the split policy of proposed ADR-0075; it
   needs to be adopted there too, or the two will disagree. Separately, the dense-benchmark draft
   registration (ETAS-I against ETAS on ComCat_25) reads the **same** 2007–2020 test period. If
   that read happens first, this design's registration is written by people who have seen where
   the references fail in the test period, and it is weaker for it. Either the two are read in one
   registered read, or the later registration says in its own text that a reference read preceded
   it.
7. **The relevance threshold.** 0.02 nats per event is this design's proposed decision value
   (§ 8.3). It drives the S2 ceiling gate, so the owner should confirm or replace it before S2.
8. **Rented compute for the published model and for full periodic refits** (§ 9). Without the
   first, no result here can be described as beating ETAS-I. Without the second, C1 stands in for
   what the published comparisons do, and the gap is unknown.
9. **Two gates name data the cut forbids.** S0(a) and S1(a) run on the ADR-0066 fixture, which is
   ComCat California 2018–2019. § 8.1 allows no gate to read it. **§ 8.1 governs**: no builder should
   run either gate on that fixture. The scoring branch has already substituted ComCat_25 1988–1989
   and a SYNTHETIC catalogue for S0(a), and a SYNTHETIC catalogue for S1(a). Proposed wording for
   both: "on ComCat_25 1988–1989 and a SYNTHETIC catalogue".
10. **The acceptance rule for the Mc(t) curve.** § 4.3 requires a recovery ratio at or below 0.5 by a
    definition its source has withdrawn. Reading the limit against retention instead would reject
    the curve fitted so far: on D-score, retention below it is 0.92 [0.67, 1.04], and below the
    declared curve 0.45 [0.18, 0.59] [repo: `completeness_curve_comcat25.json`]. The scoring branch
    replaced the limit, before reading D-score, with a test of the count below the curve against
    the number expected from the events above it (0.80 to 1.25). The fitted curve passes that and
    the b-value rule; the declared curve fails both. The T2 owner chooses. The choice also decides
    how many recorded events the domain discards: 24 % of D-score's rows under the fitted curve.
11. **Plain ETAS as an adversary.** § 4.3 keeps E0 out of C★ on the assumption that E1 and E2 are at
    least as strong. Proposed ADR-0078 reports the opposite on SYNTHETIC catalogues at the true
    parameters, with no fit: E1 minus E0 is −0.0039 nats per target [−0.0048, −0.0030] when nothing
    below the curve is recorded, and −0.063 [−0.073, −0.054] when detection falls off gradually. If
    that survives fitting, a model could beat C★ and lose to plain ETAS. Either E0 joins the
    comparator set or beating E0 becomes a condition of any claim. ADR-0078 decision 9 proposes
    that the comparator of record be whichever of E0 and E1 scores higher in training. The same
    decision has to fix E0's sources: § 4.2 says events below the curve are not sources, § 4.3
    calls E0 the package fit, and ADR-0078 lets E0 keep every recorded event.
12. **C2 inside the day.** § 4.3 lets the multiplier `G(t)` move at every event, and the score uses
    that. § 7.4 computes C2's expected count with `G` frozen at the issue instant, and the
    criticality limit is enforced only there. A simulator that updates `G` within the day can fail
    S5(b) with correct code; one that freezes it simulates a different law from the one scored.
    Either `G` is frozen for the day, as the pooled field is, or C2 is checked against a bracket in
    S5(b), as C3 is.
13. **The consistency criterion in the registration.** Condition (2) of § 12's failure criterion
    fails RP-ETAS-I if its pass rate is lower by any amount than C★'s or E2's, on any of three
    tests, over any of three periods: up to 18 comparisons with no tolerance. S5(e) allows
    2 percentage points for the same tests on validation. In the two short sequence windows one
    discordant day decides it. It needs a tolerance, or a paired test on discordant days.
14. **Whether the interval may be used at all.** The verdict rests on a block-bootstrap interval
    excluding zero (§ 5.5). Proposed ADR-0082 (pull request 13) finds that no interval for a mean gain has been
    shown to hold its level on schedules like this repository's, and would publish none, and use
    no "beats", until one passes a calibration test. If it is accepted, that calibration has to
    cover this design's contrast before S2's power gate can be computed.
15. **The size of the S1(e) check.** The scoring branch ran it on 200 catalogues of about 530 targets.
    The standard error, 0.0075, is larger than the 0.005 tolerance, so the run could neither pass
    nor fail the gate cleanly. It needs more or larger catalogues, not a wider tolerance.

## 14. How this most likely fails

In order of likelihood [judgement].

1. **The ceiling gate fires.** If ComCat_25's fitted α/β is near the published 0.41–0.46, parents
   that can be learned one at a time are about half a per cent of events and the most they can be
   worth is 0.014–0.022 nats per event [arith]. Level 1 is then never written. This is the base
   case. **A stop here is conditional and must be worded so.** E2's kernel is isotropic, which is
   reported to bias α low (§ 3.1), and the ceiling rises steeply with α/β. It also assumes a
   productivity scatter of 1.05 taken from an abstract. The stop would say "no room at the exponent
   an isotropic kernel gives", not "no room for learning productivity".
2. **A simple comparator takes the gain.** Whatever a frozen E2 loses over years is recovered by
   re-estimating two parameters or by one multiplier, and the per-source filter adds nothing
   measurable beyond it. The comparator is then the result.
3. **ETAS-I already does most of it.** Many small events jointly track a sequence's activity.
   Part A's arm A2 is built to find this.
4. **Real but too small to certify.** § 8.3: a true gain of 0.02 reaches a claim about 2 times in
   100 at a between-window spread of 0.10. The outcome is then "positive, interval includes zero",
   which is not a win and is not reported as one; and a null there does not exclude 0.02 either.
5. **`ψ` measures the kernel, not the earthquakes.** Aftershock zones are elongated and the kernel
   is isotropic, so children are credited to the wrong parent and a per-source multiplier absorbs
   the error. Part A's arm A3 measures this. If it happens, the next thing to build is an
   event-specific elliptic kernel — **given to E2 first**, because it is a baseline question
   before it is a challenger question.
6. **Productivity is not constant within a sequence.** Han, Mizrahi & Wiemer report sequences that
   switch from under- to over-estimation. A fixed `W_j` then reacts late and overshoots. A
   forgetting factor on `N_j` and `L_j` is the obvious patch and an obvious way to overfit; it is
   not in this design.
7. **Pooling is one-sided.** At a near-critical fit the field can lower productivity but barely
   raise it (§ 4.4). If the regions that matter are the unusually productive ones, level 2 and C3
   cannot follow them.
8. **Incompleteness leaks into productivity.** If the fitted curve is still too high, exposure is
   too small early in a sequence and `Ŵ_j` is too large. R3-noq and the ± 0.3 shift are the checks.
9. **A consistency pass that is only width.** § 8.4.
10. **The baseline moves.** If S0 finds the pinned inversion differs from upstream, or the fitted
    curve changes E1 materially, every difference is re-measured from S2.

**What a null publishes.** Not "we saw nothing": the E0, E1p, E1 and E2 gains per sequence on a
dense catalogue; what three simple adaptive devices add to a frozen hard-threshold ETAS-I; the
fitted α/β and the ceiling it implies, with the ceiling at α = β (control R1b) beside it, so that a
reader can see how much of a stop is owed to the fitted exponent; if S3 ran, the synthetic gain under three truths and the
oracle ceiling on a real fold; and the power and the bound at which each was measured. § 8.3 says
in advance how tight that bound can be: below the relevance threshold only if the between-window
spread is under about 0.08.

**What a success would and would not be.** It would be "a hierarchical ETAS with online latent
productivity beats a strengthened hard-threshold ETAS-I and three adaptive versions of it, by this
much, on Californian catalogues", and "beats ETAS-I" only under the wording rule of § 8.2. It
would not be a machine-learning result in the sense the roadmap's framing has in mind, and it would
not by itself discharge or trigger T5's abandon condition, which is about whether gains *over plain
ETAS* survive ETAS-I. Stage S2's measurement bears on that condition directly; this model bears on
what, if anything, lies beyond it.

## 15. Sources

**Opened on 2026-12-24 for this document** (through a summarising fetch tool unless marked "raw"):

- Stockman, Lawson & Werner, EarthquakeNPP, arXiv:2410.08226v3 — <https://arxiv.org/html/2410.08226v3>
  (Table 2 pass rates; Table 5 training times; Table 6 simulation times; appendix on the synthetic
  catalogues). `negative-result`.
- Mizrahi, Nandan & Wiemer (2021), arXiv:2105.00888 — <https://ar5iv.labs.arxiv.org/html/2105.00888>.
  `single-study`.
- Mizrahi et al., the flETAS and question-driven-ensemble paper, arXiv:2207.06247v3 —
  <https://arxiv.org/html/2207.06247v3>. `single-study`.
- `lmizrahi/etas` changelog (raw) — <https://raw.githubusercontent.com/lmizrahi/etas/main/CHANGELOG.md>;
  and `etas/inversion.py` on `main` (raw) —
  <https://raw.githubusercontent.com/lmizrahi/etas/main/etas/inversion.py>.
- Marsan & Helmstetter (2017), JGR 122(7), abstract record —
  <https://agris.fao.org/search/en/records/65df99a60f3e94b9e5da59d2>. `single-study`.
- Page, van der Elst, Hardebeck, Felzer & Michael (2016), BSSA, abstract —
  <https://www.usgs.gov/publications/three-ingredients-improved-global-aftershock-forecasts-tectonic-region-time-dependent>.
  `single-study`.
- van der Elst & Hainzl (2026), BSSA, abstract —
  <https://www.usgs.gov/publications/etas-positive-extracting-unbiased-epidemic-type-aftershock-models-incomplete>.
  `single-study`.
- Han, Mizrahi & Wiemer, EGU26-12197, abstract —
  <https://meetingorganizer.copernicus.org/EGU26/EGU26-12197.html>. `unverified`.
- Stockman, Lawson & Werner (2023), arXiv:2301.09948, abstract — <https://arxiv.org/abs/2301.09948>.
  `single-study`.
- Karpukhin, Shipilov & Savchenko, HoTPP, arXiv:2406.14341, abstract —
  <https://arxiv.org/abs/2406.14341>. `preprint`.
- Nandan, Ouillon & Sornette, arXiv:2104.04592, abstract only — <https://arxiv.org/abs/2104.04592>.
  The abstract supports only that large Californian earthquakes are preferentially triggered by
  large ones; it does not state the forecast comparison attributed to the paper in the design
  briefs, and that comparison is not relied on here.

**Opened or re-opened on 2026-12-24 for the revision** (all through the summarising fetch):

- Hainzl et al. (2008), BSSA 98(4), electronic supplement to article 2007256 —
  <https://www.seismosoc.org/Publications/BSSA_html/bssa_98-4/2007256-esupp>. `single-study`.
  Only the supplement page was read, not the article.
- Mizrahi, Nandan & Wiemer (2021), the ar5iv page above, read again in two parts for its
  parameter table, its training protocol and its significance statements.
- The flETAS paper above, for how often parameters were re-estimated.
- The EGU26-12197 abstract above, for what it says about elliptic kernels and parameter bias.

**Read in this repository:** `ROADMAP.md` § 5 and §§ 9–10, `RESEARCH_LANDSCAPE.md`
§§ 3.2–3.3, `reports/CHALLENGER_EVALUATION.md`, `ETAS_BASELINE.md`, ADR-0055, 0056, 0059, 0060,
0062, 0065, 0066; the pinned `etas` 3.0.0 `inversion.py`; and, on the branches listed under the status
table at the top, proposed ADRs 0073, 0074, 0075, 0077, 0078, 0079 (draft) and 0082, with
`docs/DENSE_BENCHMARK.md` and the evidence files named in § 1.1. Read again on 2026-12-25:
`BASELINE_RESULTS.md` and `RELEASE_STATUS.md`.

**Relayed by the workflow that produced the three designs and not opened here** — not used as
evidence above, listed so they can be checked: Grimm et al. (2022) on anisotropic and incomplete
ETAS; the body of Nandan et al. on magnitude-dependent Omori kernels; Fusion (arXiv:2608.18791) and
its unequal input cutoffs; QuakeGen (arXiv:2607.24109); Mancini et al. (2022); Werner et al.
(arXiv:0910.4981); Kamranzad et al. (2025); MAGNET (arXiv:2408.02129); S2P2 (arXiv:2412.19634);
Lin (2011) on random-effects ETAS; Omi et al. (2015); Llenos & Michael (2019); Page & van der Elst
(2022); the Petrillo and Bountzis ETASI codes.

## 16. Review record: what was objected to, what changed, and what is rebutted

An adversarial review of the first version of this document (commit `93f029b`) returned the
verdict **revise**: one fatal objection, six major and one minor. All eight are accepted in
substance. This section records what was done with each, four points on which the objections are
themselves wrong or incomplete, and what had already been seen past the calendar cut.

### 16.1 Dispositions

| # | Severity | Objection, in brief | Disposition | Where |
|---|---|---|---|---|
| 1 | fatal | The staged build read the registered test set before registration, through SCEDC_20's 2005–2014 validation period and through WHITE_06. Validation was scored, fitted and gated on more than once. The Mc(t) curve was accepted on a period that cannot choose between curves | **Accepted in full; the leak was wider than stated** (rebuttal 4). One calendar cut for all Californian catalogues; SCEDC re-split; WHITE_06 removed from every stage before the read; every choice moved to a fold inside training; validation read once, by frozen models; a cross-catalogue leakage test | §§ 4.3, 6, 8.1, 10, 11 |
| 2 | major | The α sign prediction was not derived and its confound column was wrong | **Accepted.** Prediction withdrawn; the old S4(c) removed; Part A gains a third arm (`W ≡ 1` with elongated zones); the physical reading of `ψ`, and of a null, is conditional on that arm | §§ 3.1, 4.7, 11 |
| 3 | major | A simpler change to ETAS-I may capture the gain; a baseline frozen for 13 years is weak; the shuffle control proves little | **Accepted**, with one strengthening (rebuttal 3). Comparators C1, C2 and C3 are built first and RP-ETAS-I must beat the best of them; the shuffle is demoted to a defect check | §§ 4.3, 4.7, 5.5 |
| 4 | major | The experiment cannot detect the gain it expects; several gates cannot fire; the fixed 0.04 refusal fires against success | **Accepted.** The probability of a claim through the whole chain is stated at four true gains; one primary contrast per stage; the futility rule is replaced by one that can fire; registration depends on power at the shrunk estimate; the bound a null gives is stated. The sequence-resampled simulation is specified, not run (rebuttal 2) | §§ 5.5, 8.3, 10, 11 |
| 5 | major | The motivating ceiling leaned on an unrepresentative exponent | **Accepted, with a correction to the arithmetic** (rebuttal 1). Published values are the planning base case; 0.78 is presented as a fixture outlier; a ceiling gate at S2 precedes the filter; Part A runs at the fitted value | §§ 0, 3.1, 10, 11 |
| 6 | major | Level 2 can make the process supercritical; the scalar deterministic count cannot check it; the scored and simulated laws differ; the references were not checked | **Accepted, in the strict form.** `n_br · M ≤ 0.98` at every issue instant; the field frozen for the day in the scored model; the count check restricted to scalar models, with a bracket for the others; the simulator check extended to E1, E2 and C★ | §§ 4.4, 7.3, 7.4, 10 |
| 7 | major | The model nests E2, not ETAS-I; a win over E2 is not a win over the adversary T5 names | **Accepted.** §§ 0 and 4.5 corrected; E1p added as the unpolished ADR-0059 reference; three contrasts with equal prominence; a wording rule tied to the published model | §§ 0, 4.3, 4.5, 8.2, 12 |
| 8 | minor | Compute claims optimistic; the 0.027 anchor stretched; the Mizrahi row omitted the reported significance | **Accepted.** § 11 re-costed in core-hours pending a timing test; Part A cut to one setting; § 6 budgeted step by step; the threshold restated as a decision value; the row corrected | §§ 1.2, 6, 8.3, 9, 11 |

### 16.2 Rebuttals

Four points. None changes a disposition above.

1. **"Put the published 0.41–0.46 as the base case": accepted as the planning case, not as
   established.** The objections do not agree with each other here. Objection 2 cites the
   ETAS-positive abstract as evidence that α comes out near b once incompleteness is handled;
   objection 5 cites Mizrahi et al.'s table as evidence that handling incompleteness does not move
   α. Both are single studies with different methods, and only the second was read beyond its
   abstract. So the base case is one group's table, and S2 measures the quantity. Next, the
   objection's ceilings (0.009–0.015) take the published exponents but keep the first version's
   assumed branching ratio of 0.8. At the branching ratios in the same published table
   (0.93–0.95) the ceilings are 0.014, 0.019 and 0.022 [arith]: at the threshold, and below it in
   two columns of three. The gate is right either way. Last, and unverified against the PDF: the
   summarising fetch reports the authors suspecting their ρ is overestimated, which would bias
   `a − ργ` low.
2. **"State the joint probability ... simulated through all the gates with whole sequences as the
   resampling unit": specified, not run.** It needs per-window series that do not exist before S2,
   and this revision was limited to reading and arithmetic. § 8.3 gives the normal-approximation
   table and says in which direction it errs. The simulation is an S2 deliverable, and one of its
   outputs is a gate.
3. **Comparator (b) as written would not have been an adversary.** A multiplier
   `(1 + ψ N_total)/(1 + ψ L_total)` over running totals converges to a constant as the totals
   grow, and is then a slow re-estimate of κ0 — comparator (a) again. C2 is given a forgetting
   half-life so that it tracks drift, which is what the objection wanted from it.
4. **The 64–91 % figure does not describe E2, and the contamination was wider than objection 1
   says.** The share of sub-threshold events that were in fact recorded (objection 7) was measured
   for the declared Helmstetter curve, so it describes E1p and E1. E2's curve is fitted and its
   contract allows at most half. The point about the published model stands regardless, and the
   wording rule was adopted. In the other direction, objection 1 names WHITE_06's validation years
   as falling inside the test dates. **All** of WHITE_06 does, training years included, so it had
   to leave the pre-registration stages altogether and not merely lose its gates.

One figure in the objections was only partly reproduced: a parent-to-parent MDE of 0.055–0.086 at
α/β = 0.78. The same idealisation here gives 0.086 with magnitudes capped at `m_ref + 4.7` and up
to 0.26 at the declared cap [arith]. The conclusion drawn from it — that a fixed refusal blocks
registration where the effect is largest — holds more strongly at the larger figure.

### 16.3 What has already been seen past the cut

- **By this repository's California baseline.** The largest exposure, and one this record left out
  until 2026-12-25. `ETAS_BASELINE.md` publishes plain ETAS fitted to 55,828 Californian events from
  1976 to 2022-01-01: every parameter, the log-likelihood and the branching ratio of 0.953. That fit
  spans the entire ComCat_25 test period. `BASELINE_RESULTS.md` publishes six 30-day windows scored
  from it, issued from 2022-01-01 to 2022-05-31, after the test period ends.
- **By the ETAS-I work.** ADR-0066 fitted ETAS and ETAS-I to 1,425 Californian events of 2018–2019,
  with the training cutoff chosen so that Ridgecrest lies inside the window, and published both
  parameter sets.
- **By the 2018–2019 California fixture.** `RELEASE_STATUS.md` records plain ETAS fitted at
  2019-07-01, refitted without revised records, and ETAS forecasts and alarm sets scored on six
  30-day windows from that date. The first window contains Ridgecrest and 123 of the 130 targets.
  The committed neural-point-process test fixture was fitted at the same cutoff, and unit tests fit
  the one-neuron comparator to Ridgecrest after the M7.1 (`reports/MODEL_CARD_one_neuron.md`).
- **By the published exponents.** Mizrahi et al.'s California parameters, the planning base case of
  §§ 3.1 and 8.3, come from a 1970–2019 fit, so they were estimated partly on test-period
  earthquakes. They are the reason the S2 ceiling gate exists. The 0.02 relevance threshold was also
  first justified by a gain from the same paper (0.027 nats per event, § 1.2); it now stands as a
  decision value (§ 8.3) and its number did not change.
- **By the dense-benchmark analysis** (`feat/dense-benchmark`): event counts,
  effective-window counts, raised-episode counts, sequence counts and completeness recovery
  ratios over SCEDC's 1985–2014, WHITE_06's 2009–2017 and the two QTM sets' 2009–2016. No model
  was fitted or scored. Its ComCat_25 figures stop at 2007. The recovery ratios quoted here were
  0.70 (ComCat_25), 0.64 (SCEDC_20) and 0.91 (WHITE_06), given as "64–93 %". They have since
  been withdrawn and replaced by retention estimates over the same periods (§ 1.1), which are the
  same exposure.
- **By the completeness-field work** (ADR-0074, `feat/completeness-field`): completeness
  models, not forecasts, were fitted and scored on ComCat California 2017 and on the first 14 days of
  Ridgecrest 2019, and one curve offset was tuned there. None of it may choose or accept anything here.
- **By the first version of this document**: it quoted those figures (effective windows of 15.8
  and 30.3; recovery of 0.79 and 0.91; 14 M ≥ 5 sequences in SCEDC_20's 2005–2014) and used
  WHITE_06's recovery ratio as part of the case for refitting the Mc(t) curve. ComCat_25's own
  pre-cut ratio of 0.70 supports that conclusion without it.
- **By everyone**: El Mayor–Cucapah and Ridgecrest are among the most studied sequences in
  California. No registration on this test period can show blindness, and the draft says so.

The event, window and sequence counts, the completeness figures, and the 2019 and 2022 scores are
used for no gate, threshold or planning number. **The fitted exponents are used for planning**: §§ 3.1
and 8.3 state the expected ceiling and power at values estimated partly with post-cut data. The S2
gate that acts on the ceiling reads only E2's own fit to 1981–1998. All of these figures stay in the
document, marked, because deleting them would hide the exposure.
