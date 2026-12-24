# Forecaster design for track T5 — RP-ETAS-I

**Status: a design, written 2026-12-24 (UTC). Nothing in it has been built, fitted or scored.** No
compute job was run to write it. Every number below carries one of four labels, and a number
without a label is a defect in this document:

- **[repo]** — measured in this repository's committed or in-progress evidence; the file is named.
- **[source]** — stated by a source opened while writing this document (§ 15 lists them with URLs).
  Web pages were read through a summarising fetch tool, so a figure tagged this way must be checked
  against the primary PDF before it is quoted anywhere else.
- **[arith]** — arithmetic done for this document from stated assumptions. Not a measurement.
- **[judgement]** — an estimate with no measured basis. Labelled so it cannot be mistaken for one.

Roadmap track T5 (`ROADMAP.md` § 5) asks for a catalogue forecaster that beats **ETAS-I**, not
ETAS. Three designs were proposed for it. This document judges them, chooses one, and specifies it
far enough for an engineer and a seismologist to start work and to know when to stop.

## 0. The decision in one page

**Chosen: RP-ETAS-I** — ETAS-I in which every earthquake's aftershock productivity is a latent
random variable, estimated online from the aftershocks it has produced so far (corrected for the
ones the network could not have recorded) and partially pooled over its neighbourhood. It adds
**four** parameters to ETAS-I, contains ETAS-I exactly when two of them are zero, has a closed-form
compensator and simulates by branching without thinning.

**Why this one.** All three proposals expect about the same thing: a gain over a properly specified
ETAS-I of roughly 0.02 nats per event, with zero well inside the range **[judgement, all three
authors]**. The expected gain therefore does not separate them. What separates them is what a null
would mean and what it would cost:

- RP-ETAS-I tests **one mechanism with one headline parameter**, whose physical basis (scatter in
  productivity between earthquakes of the same magnitude) does not shrink as the catalogue grows
  and is not removed by a completeness field. It makes a sign prediction that can fail (the fitted
  productivity exponent α must rise toward β), and it has two controls that kill it cleanly.
- It can be shown wrong in about **one laptop-day** once the scoring engine exists (§ 11).
- Its null is a bound on a named physical quantity, which is a publishable negative. The other two
  designs' nulls are bounds on a list.

**Taken from the other two, each for a stated reason** (§ 3.3): the strengthened baseline, the
oracle ceiling test, the common predictable scoring domain and the issuance mixture from the
"nested corrections" design; the synthetic negative and confound controls, the engine-equivalence
rung and the summed-exponential mean-rate calculation from the "licensed relaxations" design.

**Rejected** (§ 3.4): magnitude-dependent Omori parameters, a parent-dependent magnitude law, kernel
shape perturbations, hinge terms in the productivity law, soft detection with imputed sources as
part of the core, per-sequence aftershock-zone kernels, the 161-weight network, and any large
neural history encoder. Posterior averaging over global parameters and cross-region priors are
rejected on arithmetic.

**What the reader should expect.** The most likely outcome is that the build stops at stage S2 or
S3 with a measured upper bound **[judgement: roughly three chances in four]**. That is a
deliverable under principle 7. The stages before it (S0–S2) produce the ETAS-versus-ETAS-I
measurement on dense catalogues that the roadmap already calls worth publishing on its own.

**Five things this design needs decided before work starts** are in § 13. One of them is that the
roadmap's success criterion cannot be met as written with data this repository is licensed to use.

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
| ETAS-I can issue forecasts with source weight ξ+1 = exp((β−α)Δ). Its likelihood is refused: the recorded-source substitute under-counts the compensator, ratio 0.9939 ± 0.0003 on synthetic catalogues with 15.9 % of events missed | proposed ADR-0073, worktree `rupture-wt-etasi` (uncommitted edits; not merged) | [repo] |
| Simulated rates have infinite variance at the fitted parameters (α ≥ β/2, no magnitude cap) | same | [repo] |
| At Mc 4.3 the curve stays raised for about an hour after an M7.8; at Mc 2.5, about 12 days. ETAS and ETAS-I are nearly one model on the sparse regions | same | [repo] |
| On dense catalogues the declared curve is contradicted: 64–93 % of the events expected below it in development periods were in fact recorded (ComCat_25 0.70, SCEDC_20 0.64, WHITE_06 0.91) | `rupture-wt-dense/docs/DENSE_BENCHMARK.md` § 3 (untracked; analysis in progress) | [repo] |
| The events on which ETAS and ETAS-I differ sit in 1.0–1.8 effective 30-day windows per validation period (ComCat_25 1.57, SCEDC_20 1.19, WHITE_06 1.03) | `rupture-wt-dense/docs/evidence/dense_benchmark_discrimination.json`, `kish_removed` | [repo] |
| Effective 30-day windows over **all** validation events: ComCat_25 58.7 of 110, SCEDC_20 15.8 of 110, WHITE_06 30.3 of 37 | same, `kish` | [repo] |
| SCEDC_20/25/30 are one file at three cuts. 85 % of SCEDC_25 events (1985–2006) match a ComCat_25 event. QTM (SanJac_10, SaltonSea_10) carries no licence statement that was found | `DENSE_BENCHMARK.md` §§ 2, 4 | [repo] |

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
| Mizrahi, Nandan & Wiemer (2021): California, 244 consecutive 30-day windows, 100,000 simulations each, targets M ≥ 3.1. The detection-probability model gains 0.97 **per window** over ETAS; a variant that keeps ETAS's parameters and only adds small triggers with inflated productivity gains 0.94; a variant with better parameters and no small triggers is not significantly better [source] | `single-study` | 0.97 × 244 / (49,246 / 5.62) ≈ **0.027 nats per event** [arith from their figures]. No intervals reported. At M ≥ 3.5 and above almost no variant beats another. One inversion took 23 h on one core |
| Mizrahi et al. (flETAS): the best of 64 ensembles of free-background and free-productivity models gains 0.12 nats/event over standard ETAS in Southern California (M ≥ 2.0, five years from 2017) and 0.45 in Italy [source] | `single-study` | No intervals. Not against ETAS-I; incompleteness not treated. Free productivity alone did not beat ETAS. Per-event productivity was used in the inversion only: forecasts used one fitted law, so sequence-specific productivity never reached a forecast |
| Marsan & Helmstetter (2017): among directly triggered aftershocks in southern California, productivity at fixed magnitude scatters beyond Poisson with a coefficient of variation of about 1.0–1.1, lognormal in shape [source: abstract record only] | `single-study` | A descriptive result. No forecast test |
| Page et al. (2016): regional mean productivity varies by almost a factor of 10; sequence-specific updating is proposed in a Bayesian form [source: abstract only] | `single-study` | Global, M ≥ 5-class sequences. No ETAS-I |
| van der Elst & Hainzl (2026), ETAS-positive: nearly unbiased parameters from highly incomplete synthetic catalogues; in southern California α approaches b [source: abstract only] | `single-study` | A parameter-recovery result. No forecast-skill test reported |
| Han, Mizrahi & Wiemer (EGU 2026 abstract): residual-based productivity updates give, in the authors' words, a "modest positive information gain" on average; some sequences flip from under- to over-estimation; event-specific elliptic kernels improve pseudo-prospective forecasts [source: abstract only] | `unverified` | A conference abstract with no numbers. The closest prior art to this design, and a warning about it |
| Stockman, Lawson & Werner (2023): a neural point process matches ETAS at input threshold M3 and is not degraded at M1.2 where ETAS is [source: abstract only] | `single-study` | Baseline is plain ETAS. This is the claim T5 exists to test |
| HoTPP benchmark: marked temporal point process models often underperform simple baselines over long horizons and show mode collapse in generated sequences [source: abstract only] | `preprint` | Not seismic. Bears on rollout, which is what CSEP catalogue tests measure |

Works relayed by the workflow that produced the three designs but **not opened here** are not used
as evidence in this document. They are named in § 15 so the next reader can open them.

### 1.3 Three consequences that shape everything below

1. **The reference baseline is mis-specified on exactly the catalogues that matter.** The declared
   curve discards events the dense networks recorded. A model that beats ETAS-I with that curve has
   beaten an inefficient baseline. The baseline has to be repaired first, and the repair is not a
   challenger result.
2. **Where an effect lives decides whether it can be detected.** Anything that acts only while
   Mc(t) is raised rests on one or two effective windows per validation period. No per-dataset
   interval on such an effect is valid. An effect that acts on every moderately large parent in the
   catalogue rests on tens of effective windows.
3. **What carried the published ETAS-I gain was state, not parameters** (the trigger-only variant
   in Mizrahi et al.). A challenger that changes what the model knows about the current sequence is
   aimed at the right place; one that re-shapes a kernel is not.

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
be computed: the information a gamma-mixed offspring count carries over a Poisson one, summed over
a Gutenberg–Richter population with branching ratio 0.8 and coefficient of variation 1.05, is
0.007 nats per event at α/β = 0.40, 0.044 at 0.61, 0.10 at 0.78 and 0.19 at 1.0, counting only
parents expected to have five or more direct aftershocks [arith; reproduces the proposer's
figures independently]. Those are upper limits under known parentage, before subtracting what
ETAS-I already tracks through secondary triggering. Counting every parent, the same calculation
gives 0.11 to 0.23 [arith]: most of the information is in parents too small to learn one at a
time, which is the case for pooling them (level 2). **Verdict: no design is ahead on expected gain;
RP-ETAS-I is the only one whose ceiling is stated.**

**How cheaply it can be shown wrong.** RP-ETAS-I: one parameter to profile, two controls, a
synthetic ceiling; about a laptop-day after the engine. NEST-I: the oracle ceiling is the best
single idea in the three proposals — it can kill a whole frozen-parameter family with a handful of
fits and no simulator. ETAS-L: its licence table needs the score code, the simulator hooks and 200
calibration simulations per block before the first verdict, and a failed licence removes one block
of six. **Verdict: RP-ETAS-I, with NEST-I's oracle test added to it.**

**Identifiability.** RP-ETAS-I has one new degree of freedom in its core and a prediction about a
second (α). Its known confounds are named and each has a control (§ 4.7). NEST-I's productivity
state and background state trade off against each other, and its magnitude-dependent decay trades
off against the completeness curve. ETAS-L is the hardest: time-varying background against
productivity, anisotropy against secondary triggering, and three incompleteness aliases, managed
by a Bonferroni-corrected licence whose null distribution itself has to be simulated.
**Verdict: RP-ETAS-I.**

**Compute.** All three fit on the laptop. ETAS-L budgets 100–200 laptop-hours for a 13-rung ladder
on nine datasets. NEST-I budgets 168 fits. RP-ETAS-I's filter is sequential in time, which rules
out naive automatic differentiation over 10⁹ pair terms and is handled in § 6; its ladder is short.
**Verdict: RP-ETAS-I, narrowly; none needs paid compute.**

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

RP-ETAS-I is chosen. It is not the design with the most ways to win; it is the design whose result,
either way, is a statement about one physical quantity, obtained cheaply, with the fewest ways to
be an artefact. Given that the most probable outcome of T5 is a null — the roadmap says so — the
design that produces the most interpretable null is the right one to build first.

### 3.3 What is taken from the other two, and why each part earns its place

From NEST-I:

1. **The strengthened baseline as the adversary of record** (E2 in § 4.3). This repository's own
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
events below `Mc(t, x)` are neither targets nor sources in the primary analysis.

Version 1 uses Mc(t) only, with a curve **fitted per catalogue on training data** (§ 4.3).
Version 2 swaps in the T2 field Mc(x, t) for every model at once. Version 1 is the weaker version
the roadmap allows and is labelled so wherever it is reported.

### 4.3 The reference ladder

**E0 — plain ETAS.** The pinned package's fit at constant `m_ref`, scored on `𝒟`. Reported beside
every result. Never the comparator.

**E1 — recorded-event ETAS-I.** The plug-in rate of proposed ADR-0073's issuance, used as a
predictive intensity:

```
Λ_E1(t, x) = μ0/|A| + Σ_{j: t_j < t, j ∈ 𝒟}  w_j κ(m_j) h(t − t_j) s(|x − x_j|; m_j)
```

with the source weight generalised to a capped magnitude law, `u = β − α`,
`Δ_j = Mc(t_j, x_j) − m_ref`:

```
w_j = ξ_j + 1 = (1 − e^{−uD}) / (e^{−uΔ_j} − e^{−uD})        →  D/(D − Δ_j)   as u → 0
                                                              →  e^{uΔ_j}       as D → ∞, u > 0
```

This is the ratio of `∫ e^{αm} f(m) dm` over `[m_ref, m_max]` to the same integral over
`[Mc, m_max]`. It is finite for any sign of `u` provided `Δ_j < D`. Proposed ADR-0073 refuses both
a cap and `α ≥ β` because its factor was derived without a cap; this form removes the reason for
both refusals and **must be adopted by an ADR and checked on synthetic catalogues before use**
(§ 13, stage S0).

**E2 — ETAS-I★, the comparator of record.** E1 with three repairs, none of which is a claim:

```
Λ_E2(t, x) = μ(x) + Σ_j  w_j^η κ(m_j) h(t − t_j) s(|x − x_j|; m_j)
μ(x)       = μ0 [ (1 − w_b)/|A| + w_b K_σ(x) ]
```

- `K_σ` is a Gaussian kernel density over **training-period** events weighted by their background
  probability under E1, normalised on `A`, leave-one-out during fitting. Parameters `w_b`, `σ`.
- `η` is a calibration exponent on the source weight (null value 1). With `μ0` and `κ0` refitted it
  absorbs the plug-in's known compensator bias, so a challenger cannot win by fixing it.
- The Mc(t) curve `Mc(t) = M − a_c − b_c log10(t days)` has its two coefficients fitted to each
  catalogue on training data. Its construction belongs to the T2 owner and to the dense-benchmark
  work, which lists it as blocking. This design fixes only the acceptance contract: fitted on
  training data alone; on the validation period, the b-value of events above the curve inside
  raised episodes within 0.1 of the quiet-time b-value; and the recovery ratio below the curve
  (as defined in `DENSE_BENCHMARK.md` § 3) at or below 0.5. The two thresholds are proposed
  defaults for the T2 owner to confirm before any fit.

E2 − E1 is reported as a **baseline repair**, in those words, and never as a forecasting gain.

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
prior mean, frozen at its origin time:

```
M_j = (1 + ψ_U Σ_k ω_jk N_k(t_j−)) / (1 + ψ_U Σ_k ω_jk L_k(t_j)),     k over events with t_k < t_j
ω_jk = 2^{−(t_j − t_k)/H} · exp(−|x_j − x_k|² / 2ℓ²)
```

`M_j` is clipped to `[1/4, 4]`; how often the clip binds is reported, and a clip binding on more
than 1 % of events is a stop condition (stage S4).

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

Set `ψ = 0` and `ψ_U = 0`. Then `M_j = 1` and `Ŵ_j(t) = 1` for every source at every time, and
`Λ_RP = Λ_E2` identically. Set also `η = 1`, `w_b = 0`, the declared Helmstetter coefficients and
`D → ∞`, and `Λ_RP = Λ_E1`, the ETAS-I of ADR-0066 with the issuance weights of proposed ADR-0073.
Where no event was recorded under a raised Mc, `w_j = 1` everywhere and `Λ_E1 = Λ_E0`.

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
| RP level 1 | ψ | 1 |
| RP level 2 | ψ_U, ℓ, H | 3 |
| RP level 3 (optional) | ψ_μ, H_μ | 2 |

The registered challenger has **16 likelihood-fitted parameters against the comparator's 12**. No
network weights.

### 4.7 What the model predicts, and what would contradict it

These are written down before any fit and go into the registration.

| Prediction | Confound | Control |
|---|---|---|
| With ψ free, the fitted α rises toward β relative to E2's | none known that produces a rise | the synthetic set with W ≡ 1 must show no rise |
| The gain over E2 is concentrated on parents expected to have five or more direct aftershocks. At α/β = 0.78 that is m ≥ m_ref + 1.9, about 1.6 % of events; at 0.40 it is m ≥ m_ref + 2.7, about 0.3 % [arith] | secondary triggering already tracks a sequence's activity | **R3-shuffle**: give each source the `N_j` history of a random source of similar magnitude and age. The gain must vanish; if it does not, the filter is acting as a global rate correction |
| Thinning the exposure by `q` matters inside raised episodes | a wrong Mc(t) curve looks like low productivity | **R3-noq**: remove `q` from `L_j` only. If R3 and R3-noq tie, the completeness interaction is not real |
| A better productivity exponent alone does not reproduce the gain | α biased low without ψ | **R1b**: E2 with α fixed to β. If R1b matches R3, random productivity adds nothing |
| Pooling helps most in swarms and least in isolated mainshock sequences | a time-varying background | report level 2's gain separately for the two; level 3 is fitted only afterwards |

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
the same law is tested, not assumed (§ 7.3, stage S5).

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
- Where `Mc` is raised — 0.1 % to 0.3 % of the development period on the three primary datasets
  [repo] — use 8-point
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
pairs, circular, at block lengths 1, 2, 3, 5 and 8. **A claim needs every length to exclude zero.**

## 6. Training

All fitting uses events before the training cutoff only.

1. **β** by truncated Gutenberg–Richter maximum likelihood on training events above `Mc`, with the
   binning correction. Shared.
2. **E0 and E1** through the pinned package's inversion (the baseline of record, ADR-0009,
   ADR-0066). E1 is then polished by maximising its recorded-event score with L-BFGS on
   unconstrained transforms, so that the comparator is not handicapped by having been fitted to a
   different objective from the one it is scored on. E0 is left as the package produced it.
3. **E2** by L-BFGS from E1 with `w_b`, `σ`, `η` added. Gradients are analytic and the pair pass is
   parallel over targets, since no weight depends on the pass.
4. **RP-ETAS-I.** The filter is sequential: `p_ij` needs `Λ(t_i)`, which needs every `Ŵ_j(t_i)`,
   which needs the responsibilities of earlier events. One evaluation is a single time-ordered pass
   over events with an inner loop over active sources. Reverse-mode differentiation through 10⁸–10⁹
   sequential pair terms does not fit in 16 GB. So:
   - profile `ψ` over `{0, 1/30, 0.1, 0.2, 0.5, 1, 2}` with `(κ0, α)` re-optimised at each value;
   - then optimise `(ψ, ψ_U, ℓ, H, κ0, α)` by a derivative-free method (BOBYQA or Nelder–Mead),
     with the other parameters held at E2's;
   - then alternate once: refit the remaining core parameters by L-BFGS with the per-pair weights
     `Ŵ_j(t_i)` held fixed from the last pass, and repeat the six-parameter search.
   Budget: at most 400 sequential passes per dataset per fit.
5. **Regularisation.** A quadratic penalty on `(ψ, ψ_U)` toward zero, its single strength chosen on
   time-forward folds inside the training period.
6. **Constraints.** `n_br ≤ 0.98` at the declared `m_max`; `M_j ∈ [1/4, 4]`.
7. **Selection, then freeze.** Level 2's `(ψ_U, ℓ, H)` are chosen on training data and looked at on
   the validation period **once**.
8. **Before the test read**, every model is refitted on training plus validation by the identical
   recipe with no hyperparameter changed, as the benchmark does for its own ETAS [source].

Leakage controls, each a unit test against real catalogue timestamps rather than a sentence:

- changing any event at or after `t` leaves `Λ(t, ·)` bit-identical;
- `N_j`, `M_j` and `p_ij` use pre-event values; ties in time are resolved by strict inequality;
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
   pooled prior-mean field of level 2 evaluated on a grid at `T`, and then steps 2 and 4 repeat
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

For simulated events, parentage is known, so step 4 samples the latent-variable model exactly and
offspring counts are negative binomial. The scored filter approximates that model's density through
soft attribution. Stage S5 measures the gap on synthetic catalogues and stops the build if it is
large.

**Declared fallback** if it is: freeze every `Ŵ_j` and the field `M(·; T)` at the issue instant and
simulate Poisson offspring with those weights. Within the day that is an ordinary linear Hawkes
process, its analytic day log-density is exactly the law being simulated, and the price is that
nothing is learned within the day.

### 7.4 The deterministic expected count

With weights fixed at `T`, the expected rate is linear in them. Approximating
`h(τ) ≈ Σ_{k=1..32} a_k r_k e^{−r_k τ}` and writing `S_k(t)` for the expected value of the k-th
exponential state:

```
dS/dt = A S + b,      A = −diag(r) + n_br (a ∘ r) 1ᵀ,      b = n_br μ̄ (a ∘ r)
E[N(T, T + h)] = ∫_T^{T+h} ( μ̄ + 1ᵀ S(t) ) dt
```

solved by one 32 × 32 matrix exponential, with `Σ a_k = 1`, `S(T)` set from the historical sources
and their `Ŵ_j(T)`, and the kernel mass that falls outside `A` folded into `n_br`. The mean exists
whenever `n_br` is finite. For `(t + c)^{−p}` on `t ∈ [10⁻⁶, 2 × 10⁴]` days with `c = 0.01`,
log-spaced quadrature of the Gamma integral gives a maximum relative error of about 1 × 10⁻² with
16 terms, 1 × 10⁻³ with 24 and 2 × 10⁻⁴ with 32 at `p = 1.05` [arith; one value of `c`, no taper,
pointwise only]. It must be rechecked at the fitted parameters, with the taper and on the integral.
Per-cell rates are the job of the deterministic rate calculation being built in
`rupture-wt-expect`, which had no commits when this was written. Here the calculation has one use:
**the simulator's mean count must agree with it** (stage S5).

### 7.5 The issued mixture

For issuance — not for the claim — the forecast is a Bayes mixture of frozen experts:
E2 with prior weight 1/2, and RP level 1 and RP levels 1+2 with 1/4 each. Weights are posterior
weights from recorded-event scores up to the issue instant. To simulate a day, draw an expert with
its current weight and simulate that expert. The mixture's total log score over any period is at
least E2's minus ln 2: 3.0 × 10⁻⁵ nats per event over ComCat_25's 23,059 test events, 4.8 × 10⁻⁵
over SCEDC_20's 14,351 [arith]. That inequality is asserted in code on every dataset. If it fails,
there is a bug or a leak.

## 8. Evaluation

### 8.1 Datasets, and what the licence rule does to the success criterion

| Dataset | Use | Licence position under ADR-0062 [repo: `DENSE_BENCHMARK.md` § 2] |
|---|---|---|
| ComCat_25 | **primary** | USGS public-domain statement; bytes may be committed |
| SCEDC_20 | **primary** | SCEDC grants use and reproduction, not redistribution: score it, commit no bytes. Contains quarry blasts (4.9 % of matched 1985–2013 rows) |
| WHITE_06 | **primary**, after its Mc(t) is fitted | CC BY 4.0 |
| SCEDC_25, SCEDC_30 | nested sensitivity checks on the same earthquakes | as SCEDC_20 |
| SanJac_10, SaltonSea_10 | **excluded** | No licence statement found for QTM. Under ADR-0062 decision 1 that is `no-explicit-grant` and cannot be used in anything published until the rights holder is asked and the asking is recorded |
| synthetic pair | controls only | generator is MIT; no statement on the data |
| Japan_Deprecated | excluded | incomplete at its stated Mc (quiet-time b = 0.23) |

The roadmap's success criterion is an interval excluding zero on **5 of 7** datasets. With the two
QTM sets excluded, five of seven can be reached only by counting all three cuts of one SCEDC file.
That would be one set of southern Californian earthquakes counted three times, plus a California
catalogue that shares 85 % of them. **The criterion cannot be met honestly as written.** § 13
proposes a replacement over the three primary sets; until the roadmap is amended this design
registers one experiment per dataset and makes no programme-level claim.

All three primary sets are Californian. Agreement among them is not three independent
confirmations and is never described as such.

### 8.2 What is reported for every scored period

- Paired recorded-event gain per event of RP-ETAS-I over **E2** (the claim), and of every rung over
  E2, E1 and E0, temporal and spatial parts separately, with block-bootstrap intervals at five
  block lengths.
- The same table by sequence: El Mayor–Cucapah and Ridgecrest separately, and every M ≥ 6 sequence.
- For the E1-against-E0 contrast, which lives in one or two effective windows per period, **no
  per-dataset interval is claimed**; it is reported per sequence and pooled over sequences.
- The controls of § 4.7 and the two synthetic controls.
- The leaky ablation, labelled.

### 8.3 The detectable effect, stated before the result

Minimum detectable effect at 80 % power, two-sided 5 %: `MDE = 2.80 × SE`, with `SE` taken from the
widest of the five block intervals. Before any model exists the only available form is the planning
one, `MDE ≈ 2.80 · s / √K`, with `K` the Kish effective number of 30-day windows in the validation
period [repo] and `s` the between-window standard deviation of the per-event gain, **which is
unknown**:

| | K | s = 0.05 | s = 0.10 | s = 0.20 |
|---|---|---|---|---|
| ComCat_25 | 58.7 | 0.018 | 0.037 | 0.073 |
| WHITE_06 | 30.3 | 0.025 | 0.051 | 0.102 |
| SCEDC_20 | 15.8 | 0.035 | 0.071 | 0.141 |

All entries are nats per event and all are [arith] from an assumed `s`. For scale, detecting the
0.027 nats per event that ETAS-I gains over ETAS in Mizrahi et al. would need 108 effective windows
at `s = 0.10` and 27 at `s = 0.05` [arith]. Test-period `K` is deliberately unread and will be
lower wherever one sequence dominates. Stage S2 replaces this table with measured values, and the
registration is refused if the measured figure is too large to be useful (stage S6).

**This design is not powered for its own central guess, and says so.** At an MDE of 0.04 a true
gain of 0.02 nats per event would be found about 29 % of the time [arith: Φ(0.02/SE − 1.96) with
SE = 0.04/2.80]. The registered experiment can certify a gain at the top of the planning range and
can bound one at the bottom. It cannot distinguish a gain of 0.02 from zero unless `s` turns out
near 0.05.

### 8.4 Consistency tests on simulated catalogues

For E0, E1, E2 and RP-ETAS-I: 10,000 recorded-event catalogues per issue day; the catalogue-based
number, spatial, magnitude and pseudo-likelihood tests and the calibration test (uniformity of the
observed quantiles across days). Pass rates are reported over the whole period and inside the
El Mayor–Cucapah and Ridgecrest windows.

Two rules guard against a hollow pass:

- **A wider forecast passes the number test more easily.** Latent productivity widens the count
  distribution. So calibration is judged by the uniformity test and sharpness by the log score;
  a higher pass rate alone is never reported as an improvement.
- **Every test ships its power** (ADR-0055 decision 4): the rejection rate of each test when E2's
  forecasts are scored on catalogues simulated from RP-ETAS-I at its fitted parameters, and the
  reverse. A test that cannot tell the two models apart has not been passed by either.

pyCSEP remains the scorer of record (ADR-0010, ADR-0061). If its per-catalogue Python loop is too
slow for 8 × 10⁷ catalogues per model, vectorised statistics are written and must reproduce
pyCSEP's on 50 sampled days before they are trusted.

### 8.5 Declared secondary analyses

Run whatever the primary shows, and reported with it:

1. Mc(x, t) from T2 in place of Mc(t), for every model at once.
2. The curve raised and lowered by 0.3 magnitude units. A conclusion that changes sign is reported
   as depending on the completeness law.
3. Soft detection: a two-parameter detection function replacing the hard mask, given to E2 and to
   RP-ETAS-I alike, on all events above `m_ref`.
4. Sources restricted to `m ≥ m_ref + 0.5` with unchanged targets, to see whether any gain comes
   from small events.
5. The published detection-probability ETAS-I (`lmizrahi/petai`, MIT) on ComCat_25 as an external
   reference, **if** it fits in memory here, which is unverified. Not blocking.

## 9. Compute plan for one 16 GB laptop

**Every figure in this section is [arith] from an assumed unit cost. Nothing was timed.** The first
action of each stage is a timing test with a go/no-go, and those tests are stop rules in § 10.

Sizes [repo, benchmark files as counted in `DENSE_BENCHMARK.md`]:

| | Development events | All events | Event pairs, all | Test days | Test events |
|---|---|---|---|---|---|
| ComCat_25 | 70,374 | 92,263 | 4.3 × 10⁹ | 4,764 | 23,059 |
| SCEDC_20 | 117,290 | 130,424 | 8.5 × 10⁹ | 2,191 | 14,351 |
| WHITE_06 | 34,556 | 58,636 | 1.7 × 10⁹ | 1,461 | 26,914 |

**Memory.** Pairs are never stored. A chunk of 2 × 10⁶ pairs with ten float64 columns is 160 MB.
Per-source state (`N_j`, `L_j`, `M_j`, cached masses) is tens of megabytes. Target: peak resident
memory under 8 GB in every stage.

**One likelihood pass.** Assume the 100 km rule keeps 10–30 % of pairs on the two regional sets and
all of them on WHITE_06, whose whole region is smaller than the radius. At an assumed 40 ns per
retained pair in compiled code: roughly 20–50 s single-threaded on ComCat_25, 35–100 s on SCEDC_20,
70 s on WHITE_06. E2's pass parallelises over the laptop's cores; RP-ETAS-I's does not.

**Fits.**

| Work | Passes | Laptop-hours |
|---|---|---|
| E2, three datasets, training and training+validation | 6 fits × 300 parallel passes | 5–20 |
| RP-ETAS-I, three datasets, both periods, with controls (R3, R1b, shuffle, noq, R4) | about 30 fits × ≤ 400 sequential passes | 60–250 |
| E0 and E1 through the pinned package | 6 fits each | **unknown** — see below |

The package fits are the risk. The benchmark reports 9.0 h (ComCat), 13.7 h (SCEDC_20) and 3.9 h
(White) for plain ETAS on a 32-core server CPU [source], and the package builds its pair table in
memory. Whether SCEDC_20's table fits in 16 GB is **unverified**. Upstream 4.0 reports its example
inversion about eight times faster than before [source]; this repository pins 3.0.0, and moving the
pin is an ADR. Options if SCEDC_20 does not fit, in order of preference: use SCEDC_25 as the
southern Californian primary; fit E1 with this design's own engine once it has reproduced the
package on the smaller sets, recorded by ADR as a change to the baseline of record; rent a machine.

**Simulation.** 8.4 × 10⁷ catalogues and about 6.4 × 10⁸ simulated events per model over the three
test periods. The stock simulator cannot do this: at the benchmark's reported median of 85 s per
100 catalogues per day [source], ComCat_25 alone is about 11,000 hours. A batched simulator that
advances all 10,000 catalogues per array pass handles about 5 × 10⁴ events on an ordinary ComCat
day; at an assumed 0.05–0.5 s per day that is 0.1–1.2 h per model for ordinary days.
Ridgecrest-class days can reach 10⁷ simulated events and are processed in batches under the memory
target. Budget: 6 h per model, four models. Storage: counts, cell sums and quantiles only — a few
gigabytes.

**Total.** About 100–300 laptop-hours spread over the stages, plus the package fits.

**Paid compute.** None is proposed. Two contingencies would need the owner's approval first, and
neither figure is a quote:

- one day of a 64 GB, 16-vCPU cloud instance for the SCEDC_20 package fit, at an assumed
  US$0.5–1 per hour: **about US$12–25**;
- the published detection-probability model on three datasets at the authors' 23 h per single-core
  inversion [source]: feasible here over three days if memory allows, or **about US$15–50** on a
  rented machine under the same assumption.

If the simulator misses its timing target the remedy is fewer issue instants (a pre-registered
7-day schedule), not rented machines.

## 10. Staged build

Each stage ends in a number compared with a threshold fixed here. "Stop" means stop and publish
what was measured, with its bound.

| Stage | Builds | Proceed only if | Otherwise |
|---|---|---|---|
| **S0** Preconditions (about a week) | Numerical regression of the pinned variable-completeness inversion against upstream 4.1.0 on the ADR-0066 fixture. The capped source weight of § 4.3 checked on 2,000 synthetic catalogues with the generator of proposed ADR-0073. The ADRs of § 13 | (a) no fitted parameter differs by more than 1 % relative and b by more than 0.01 between pinned and upstream; (b) issuance ratio with the capped weight within 0.02 of 1 **and** within 3 standard errors, for `0 < Δ ≤ 1` and, now that the variance is finite, for `Δ > 1` | (a) re-pin by ADR and withdraw the ADR-0066 fixture table before anything else; (b) no cap means no finite-variance simulation: stop |
| **S1** Scoring engine (2–3 weeks) | Recorded-event score for E0 and E1; compensator; pair sums; leakage tests | (a) per-event log rates equal to the pinned package's to 1e-8 relative at `Δ ≡ 0` on the fixture; (b) doubling every quadrature order moves the score by less than 1e-4 nats per event; (c) far-field lumping error below 1e-3 in `ln Λ` on 1,000 random targets against brute force; (d) perturbing any event at or after `t` leaves `Λ(t)` bit-identical; (e) on 200 thinned synthetic catalogues, E1 with `η` fitted on the first 80 % has a held-out compensator ratio within 0.005 of 1 and within 3 standard errors, and time-rescaling KS rejections at the 0.05 level in 2–9 % of catalogues; (f) one pass on SCEDC_20 development data in under 120 s with peak memory under 8 GB | fix; for (f), tighten the cutoff and re-pass (c), or replace SCEDC_20 by SCEDC_25 |
| **S2** References and power (1–2 weeks) | E0, E1, E2 fitted on training, scored once on validation, on the three primary sets. The per-sequence E1-against-E0 table. Measured `s` and MDE | (a) positive control: on 20 synthetic catalogues with at least 10 % of events removed by the declared law, E1 beats E0 with an interval excluding zero and recovers at least 50 % of E0's loss against the true model; (b) the measured MDE of the E2-against-E1 contrast, widest block length, is at most 0.05 nats per event on at least one primary set | (a) E1 is not a working incompleteness baseline: stop and repair it; (b) no dataset can certify an effect at the top of the planning range: **stop the track here** and publish the E0/E1/E2 measurement with its bounds |
| **S3** The decisive experiment (about a week) | § 11 | § 11's rule says proceed | stop and publish the bound |
| **S4** Honest fit (about a week) | Levels 1 and 2 fitted on training, scored once on validation, with every control | (a) gain over E2 positive on ComCat_25 and on one other primary set, with every block length excluding zero on at least one; (b) R3 beats R3-shuffle and R1b, the interval of each difference excluding zero on at least one set; (c) the fitted α under RP-ETAS-I is not below E2's; (d) on the two synthetic controls no gain: upper 95 % bound below 0.005; (e) `M_j` clip binds on under 1 % of events | stop. A gain that survives (a) and fails (b) or (d) is published as an artefact with its mechanism |
| **S5** Simulator and consistency tests on validation (2–3 weeks) | Batched simulator; recorded-event thinning; tests; power | (a) median time per issue day at most 0.5 s for 10,000 catalogues on ComCat_25, peak memory under 8 GB; (b) simulated mean count within 2 % of the deterministic count and within 3 standard errors; (c) the filter scored on 200 catalogues simulated from the latent-variable model: KS rejections in 2–9 %; (d) vectorised statistics reproduce pyCSEP's on 50 days to within Monte Carlo error; (e) RP-ETAS-I's validation pass rate on each of the number, spatial and pseudo-likelihood tests not more than 2 percentage points below E2's, and its calibration test not rejected where E2's is not | (a) move to the 7-day schedule; (c) adopt the frozen fallback of § 7.3 and repeat S4 with it; (e) not registered — publish the validation result as a likelihood gain that fails consistency |
| **S6** Registration and the single test read (about a week) | The registration of § 12 committed and pushed; refit on training plus validation; one read of the test period | registration is refused if the measured MDE for the RP-against-E2 contrast on the dataset exceeds 0.04 nats per event | publish the validation-period result with the MDE; do not read the test period for a claim that could not have been certified |
| **S7** Extensions (conditional) | Level 3 background; the anisotropy question of § 14 | only after S6 has been read, each with its own registration | — |

The thresholds 0.02 (relevance), 0.04 and 0.05 (power) are choices, anchored on the 0.027 nats per
event that separates ETAS-I from ETAS in the one published measurement [source, arith]. They are
fixed by the commit of this file and are not to be moved after a result is seen.

A readout that is free once S2's fits exist, and is **not** a gate: among sources expected to have
five or more direct aftershocks, the dispersion of the package's attributed counts against their
expectations, compared with its distribution over 200 catalogues simulated from the E1 fit. It says
whether over-dispersion is visible at all before any filter is written.

## 11. The cheapest decisive experiment

**Question.** Once ETAS-I has reacted to the events it sees, does learning each sequence's
productivity add information? ETAS-I already adapts: a productive sequence produces more events and
each one raises the rate. No published number separates the two effects.

It needs stage S1's engine and the level-1 filter, about one to two engineering weeks beyond S1,
and about **one laptop-day** of compute [arith]. No simulator for forecasting and no test-period
data are involved.

**Part A — synthetic ceiling.** Simulate 20 catalogues of about 20,000 events at each of two
settings, α/β = 0.40 (the published California fit) and 0.78 (the ETAS-I fixture fit), both capped,
both thinned by the declared law. One family has `W ≡ 1`; the other has **lognormal** `W` with
coefficient of variation 1.05. Lognormal is deliberate: the model assumes gamma and should not be
handed its own assumption. Fit E2's form and level 1 on the first 80 % of each; score the rest.

**Part B — one-parameter profile on real development data.** ComCat_25 (train 1981–1998, validate
1998–2007) and SCEDC_20 (train 1985–2005, validate 2005–2014). Profile `ψ` on the grid of § 6 with
`(κ0, α)` refitted; score level 1, R1b, R3-shuffle and R3-noq once on validation.

**Part C — oracle ceiling.** Fit levels 1 and 2 **on the validation period itself**. This is
deliberately leaky and is labelled so in every file it touches. For a family with fixed feature
definitions and frozen parameters, no training procedure can score higher on that period than the
maximum over parameters on that period. Compare it with the honest E2 (fitted on training) and with
E2 fitted on validation.

**The rule, fixed by the commit of this file.**

- **Stop** if any of these holds:
  - Part A, lognormal family: the upper 95 % bound of the mean gain is below 0.02 nats per event at
    **both** settings. Then ETAS-I's own feedback absorbs productivity scatter of the published
    size, and that is the finding.
  - Part A, `W ≡ 1` family: level 1 loses more than 0.001 nats per event, or fits `ψ > 0.1`. Then
    the filter invents scatter and nothing downstream can be believed until it does not.
  - Part B: the fitted `ψ` is at most 1/30 on both datasets.
  - Part C: the oracle's gain over honest E2 is below 0.02 nats per event on both datasets. Then
    nothing in this family, however trained, reaches the relevance threshold on those periods.
  - Part B: the upper 95 % bound of level 1's honest gain, widest block length, is below 0.02 on
    both.
- **Proceed** to S4 if Part A passes, level 1's honest gain is positive on both datasets with every
  block length excluding zero on at least one, and it beats both R1b and R3-shuffle.
- **Otherwise undecided**: run Part B once on WHITE_06 and apply the same rules. Still undecided
  means stop, with the oracle ceiling and the detectable effect published as the result.

**Limits.** The ceiling holds for these features, with frozen parameters, on these two periods. It
does not bound a different family or weekly refitting. ComCat_25 and SCEDC_20 overlap heavily, so
agreement between them is one confirmation, not two. The experiment can kill the idea; passing it
supports nothing beyond permission to continue.

## 12. Draft pre-registration

Nothing under `experiments/` was created. The block below has open fields and would not pass
`validate-prereg`. Under ADR-0056 decision 6 any registration on this benchmark is **weak**: the
data is public, predates every possible registration, and its test period contains two of the most
studied sequences in California.

```yaml
# ============================================================================================
# DRAFT — NOT REGISTERED. This is not a pre-registration. It is not under experiments/, it has
# open fields, and no result may cite it. Copy it into experiments/<id>/preregistration.yaml
# only after stages S0-S5 of docs/FORECASTER_DESIGN.md have passed and every OPEN field is closed.
# ============================================================================================
experiment_id: rp-etas-i-vs-etas-i-star-comcat25          # OPEN
hypothesis: >-
  On the recorded events of the EarthquakeNPP ComCat_25 test period (2007-01-01 to 2020-01-17),
  RP-ETAS-I (levels 1 and 2, parameters frozen after one refit on 1981-2007) has positive
  recorded-event log-score gain per event over ETAS-I* (E2) fitted on the same data by the same
  recipe.
arm: >-
  OPEN. The verdict uses a continuous-time point-process log score, for which no scorer is
  registered (ADR-0055 decision 2 would report NOT_IMPLEMENTED). The consistency tests use the
  simulated_catalogues arm. A scorer registration must precede this file.
region_id: earthquakenpp-california                        # OPEN: no region record exists
magnitude_min: 2.5
magnitude_max: 8.95                                        # OPEN: the m_max of every model; fix it
magnitude_scale: >-
  OPEN. The benchmark publishes no magnitude type. See ADR-0075 (proposed, dense worktree) item 4.
lead_time: 0d
horizon: 1d                                                # issued 00:00 UTC daily
scoring_rule: >-
  Paired recorded-event log-score gain per target event on the domain m >= Mc(t), pooled over
  30-day windows, compensator differences included (FORECASTER_DESIGN.md section 5.5). 95 percent
  circular moving-block bootstrap over windows at block lengths 1, 2, 3, 5 and 8 (ADR-0065).
  Targets, input catalogue, beta, m_max and Mc(t) are identical for every model. Temporal and
  spatial parts reported separately; the magnitude part cancels by construction.
reference_baseline: >-
  ETAS-I* (E2): recorded-event ETAS-I with a training-fitted Mc(t) curve, a training-period
  smoothed background and a calibration exponent. Reported beside it and not used for the
  verdict: recorded-event ETAS-I with the declared Helmstetter curve (E1), and plain ETAS from
  lmizrahi/etas at the pinned commit (E0).
completeness: >-
  Mc(t) only, coefficients (OPEN) fitted on 1981-1998 and checked on 1998-2007. This is the
  weaker version the roadmap permits; the Mc(x, t) rerun is a declared secondary analysis.
predicted_signatures:
  - fitted alpha under RP-ETAS-I is not below fitted alpha under E2
  - the gain of RP level 1 exceeds that of the shuffled-history control and of E2 with alpha = beta
consistency_tests: >-
  10,000 recorded-event catalogues per issue day for E0, E1, E2 and RP-ETAS-I; catalogue-based
  number, spatial, magnitude and pseudo-likelihood tests and the calibration test, alpha 0.05;
  pass rates over the whole period and within the El Mayor-Cucapah and Ridgecrest windows
  (OPEN: window definitions); each test's power against the other model reported.
as_of: OPEN                                         # the dense draft uses 2026-07-14T18:04:55Z
data_vintage: >-
  Datasets/ComCat/ComCat_catalog.csv at EarthquakeNPP commit 26d18048 (OPEN: full sha256). Per-event
  availability times unknown. Public data already scored by others: retrospective, and under
  ADR-0056 decision 6 this registration is weak (data predates registration).
statistical_power:
  alpha: 0.05
  target_power: 0.8
  effect: >-
    OPEN. To be the measured minimum detectable effect from the 1998-2007 validation period at
    the widest block length. Planning value 0.037 nats per event if the between-window standard
    deviation is 0.10, which is an assumption. Registration is refused if the measured value
    exceeds 0.04.
failure_criterion: >-
  Any one of: (1) the block-bootstrap interval for the gain over E2 includes or lies below zero at
  any of the five block lengths; (2) RP-ETAS-I's daily pass rate on the number, spatial or
  pseudo-likelihood test is below E2's over the whole test period, or within the El Mayor-Cucapah
  window, or within the Ridgecrest window; (3) the shuffled-history control gains as much as the
  model. Then RP-ETAS-I is not shown to beat ETAS-I* on this catalogue, and the result is
  published with its minimum detectable effect and the per-sequence table.
secondary_analyses_declared:
  - Mc(x, t) from T2 in place of Mc(t), all models
  - the Mc(t) curve shifted by plus and minus 0.3
  - soft detection given to E2 and to RP-ETAS-I
  - sources restricted to m >= 3.0 with unchanged targets
  - the issued Bayes mixture, with the ln 2 bound asserted
  - a deliberately leaky fit, labelled as an ablation
test_data_paths: []                                 # OPEN: DVC pointer, committed after this file
```

Companion registrations for SCEDC_20 and WHITE_06 would differ only in region, dates, thresholds
and vintage.

## 13. Decisions this design needs before work starts

None of these is made by this document.

1. **A recorded-event log score for ETAS-I.** Proposed ADR-0073 decision 2 refuses an ETAS-I
   likelihood, correctly. This design needs a differently named, differently scoped quantity
   (§ 5.2) admitted by ADR, with the plug-in's measured bias written into the same ADR.
2. **A capped source weight, and `α ≥ β` permitted under it** (§ 4.3). Proposed ADR-0073 decisions
   3 and 4 refuse both. The capped form is derived here and unchecked.
3. **Thinning simulated catalogues to recorded events for consistency tests** (§ 7.1 step 5).
   Proposed ADR-0073 defers it because it changes what a forecast grid means. For a recorded-event
   claim it is required.
4. **The T5 success criterion.** Proposed replacement, for the roadmap's owner to accept, change or
   reject: *a block-bootstrap interval excluding zero at every block length on ComCat_25 and on at
   least one of SCEDC_20 and WHITE_06, the third not significantly negative, with consistency pass
   rates at or above ETAS-I★'s including the two named sequences; all three sets stated to be
   Californian and overlapping.* Also for decision: whether to ask SCEDC for an explicit grant on
   the QTM catalogue.
5. **A registered scorer for the point-process log score** (ADR-0055 decision 2), and whether the
   pin on `lmizrahi/etas` moves to 4.1.0 for speed and seeded simulation, which changes the
   baseline of record and is its own ADR.

## 14. How this most likely fails

In order of likelihood [judgement].

1. **ETAS-I already does most of it.** Many small events jointly track a sequence's activity. If α
   stays low when `ψ` is freed, the learnable parents are a fraction of a per cent of events and the
   ceiling is about 0.007 nats per event [arith]. Part A of § 11 is built to find this in a day.
2. **Real but too small to certify.** A gain of 0.02 is below the planning MDE on every dataset
   unless the between-window spread is under about 0.05. The outcome is then "positive, interval
   includes zero", which is not a win and is not reported as one.
3. **Productivity is not constant within a sequence.** Han, Mizrahi & Wiemer report sequences that
   switch from under- to over-estimation. A fixed `W_j` then reacts late and overshoots. A
   forgetting factor on `N_j` and `L_j` is the obvious patch and an obvious way to overfit; it is
   not in this design.
4. **Wrong attribution.** The kernel is isotropic and aftershock zones are not, so children are
   credited to the wrong parent and `N_j` is corrupted. If S4's spatial part is flat while
   attribution errors are visible, the next thing to examine is an event-specific elliptic kernel —
   **given to E2 first**, because it is a baseline question before it is a challenger question.
5. **Incompleteness leaks into productivity.** If the fitted curve is still too high, exposure is
   too small early in a sequence and `Ŵ_j` is too large. R3-noq and the ± 0.3 shift are the checks.
6. **A consistency pass that is only width.** § 8.4.
7. **The baseline moves.** If S0 finds the pinned inversion differs from upstream, or the fitted
   curve changes E1 materially, every difference is re-measured from S2.

**What a null publishes.** Not "we saw nothing": the E0/E1/E2 gains per sequence on dense
catalogues; the synthetic ceiling for productivity scatter of the published size at two values of
α/β; the oracle ceiling on two real validation periods; and the detectable effect at which each
was measured.

**What a success would and would not be.** It would be "a hierarchical ETAS with online latent
productivity beats a strengthened ETAS-I, by this much, on these Californian catalogues". It would
not be a machine-learning result in the sense the roadmap's framing has in mind, and it would not
by itself discharge or trigger T5's abandon condition, which is about whether gains *over plain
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

**Read in this repository and its worktrees:** `ROADMAP.md` § 5 and §§ 9–10, `RESEARCH_LANDSCAPE.md`
§§ 3.2–3.3, `reports/CHALLENGER_EVALUATION.md`, `ETAS_BASELINE.md`, ADR-0055, 0056, 0059, 0060,
0062, 0065, 0066; proposed ADR-0073 in `rupture-wt-etasi` (working copy, with uncommitted edits);
`docs/DENSE_BENCHMARK.md` and `docs/evidence/dense_benchmark_discrimination.json` in
`rupture-wt-dense` (untracked there); the pinned `etas` 3.0.0 `inversion.py`.

**Relayed by the workflow that produced the three designs and not opened here** — not used as
evidence above, listed so they can be checked: Grimm et al. (2022) on anisotropic and incomplete
ETAS; the body of Nandan et al. on magnitude-dependent Omori kernels; Fusion (arXiv:2608.18791) and
its unequal input cutoffs; QuakeGen (arXiv:2607.24109); Mancini et al. (2022); Werner et al.
(arXiv:0910.4981); Kamranzad et al. (2025); MAGNET (arXiv:2408.02129); S2P2 (arXiv:2412.19634);
Lin (2011) on random-effects ETAS; Omi et al. (2015); Llenos & Michael (2019); Page & van der Elst
(2022); the Petrillo and Bountzis ETASI codes.
