# ADR-0080 — The magnitude tail: a declared, dated corner by plate-boundary class, tapered and not truncated

- **Status:** proposed
- **Date:** 2026-12-24 (UTC)
- **Extends:** [ADR-0009](0009-etas-baseline.md) (the pinned `lmizrahi/etas` baseline),
  [ADR-0018](0018-etas-issuance-without-refit.md) (issuance without refit)
- **Related:** [ADR-0056](0056-preregistration-by-git-ancestry.md) (git is the timestamp),
  [ADR-0064](0064-data-vintage-and-the-second-clock.md) (what was knowable when),
  [ADR-0066](0066-etas-i.md) (the same pattern: a declared, cited law as domain code)
- **Code:** `src/rupture/domain/magnitude_tail.py`, `tests/unit/test_magnitude_tail.py`

## Context

Rupture's ETAS baseline draws magnitudes from an unbounded Gutenberg-Richter law. Nothing in the
forecast path sets `MizrahiETAS(m_max=...)`, so a simulated continuation can contain a magnitude 10
and the expected count of triggered events is an average that includes its aftershocks. Two
derivations made before this ADR put numbers on it for the Türkiye fit, and the arithmetic below
reproduces both from the stored parameters: 12 % of the branching ratio comes from parents above
M 9.0, 18 % from parents above M 8.05, and a hard bound at 8.05 moves the ratio from 1.044 to
0.853.

Three things in the tree already behave like a maximum magnitude without anybody having decided
that they should:

- `Region.magnitude_max` is 8.95 in all three region files. It is the lower edge of the last
  magnitude bin of a CSEP-style grid, whose last bin is open above
  (<https://docs.cseptesting.org/concepts/forecasts.html>). It is not a statement about the Earth.
- The aftershock service passes it as one: `services/aftershock/forecaster.py` builds
  `MizrahiETAS(m_max=region.magnitude_max)`, which truncates simulated magnitudes at 9.0.
- `risk/event_set.py` takes the same number as the upper bound of the last bin when it turns a
  grid into an event set.

Both large earthquakes are scored, in different places. Kahramanmaraş (2023, Mw 7.8) lies inside
the ETAS schedule that starts at the 2022-01-01 cutoff. Gorkha (2015, Mw 7.8; 7.88 in the rebuilt
catalogue) is in the *training* data of that Nepal fit (`docs/EVALUATION_PROTOCOL.md` § 12); it is a
forecast target only in the aftershock service's validation, issued from 2015-04-25, and that service
uses its own bound at 9.0 and not this law. A maximum chosen because it accommodates either
earthquake, or chosen from a paper written to explain one, is leakage of exactly the kind
principle 2 exists to stop, and it would be invisible in any score.

**Scope.** This ADR decides the rule, builds the typed module that holds it, and shows by
arithmetic what it does to the two stored fits. It changes no forecast, refits nothing, rescores
nothing and restates no published number. Every published catalogue-rate result of the ETAS
baseline was produced under the unbounded law, the aftershock service's under its bound at 9.0,
and both stay labelled that way.

## Decision

### 1. The form is a taper, not a truncation

The magnitude law above the lower edge `m0 = Mc − Δm/2` is a tapered Gutenberg-Richter law,

    S(m) = exp(−β (m − m0)) · exp(ε − ε · 10^(1.5 (m − m0))),   ε = 10^(1.5 (m0 − m_c)),

with one parameter beyond β, the **corner magnitude** `m_c`, at which the rate has fallen to 1/e of
the Gutenberg-Richter rate. This is the form Werner, Helmstetter, Jackson & Kagan (2009) write out
for a Californian ETAS forecast, with a corner they take from Bird & Kagan (2004).

A corner is not a maximum. Under this law no magnitude is impossible. That is the reason for the
choice, and it is a reason available before either cutoff: Kagan & Jackson (2012) list the
pre-2011 maximum-magnitude estimates for the Tōhoku area (about 7.7 on the official map) against
the magnitude 9 earthquake that occurred, attribute the miss to maxima set from fault segments and the historical
record, and state that the record of a single zone usually yields only a lower limit on its
corner. A hard maximum is a claim the data of one region cannot support, and a forecast that makes
it scores minus infinity the day it is wrong.

### 2. One rule for every region

> The tail law of a region is a mixture of tapered Gutenberg-Richter laws sharing the fit's β, one
> component per PB2002 plate-boundary step class (Bird 2003) present inside the region polygon,
> each at the corner magnitude Bird & Kagan (2004) published for that class, weighted by the
> class's share of step length inside the polygon. A class with no published corner is dropped,
> the rest renormalised, and the dropped share reported.

Nothing in the rule reads a regional catalogue, a regional hazard model or a regional fault map.
Its inputs are two global products from 2003 and 2004 and the region polygon.

| Class | Corner (Bird & Kagan 2004, Table 5) | Lower | Upper (abstract) | What the upper value is |
|---|---|---|---|---|
| CRB continental rift | 7.64 | 7.38 | 8.40 | 95 % likelihood limit |
| CTF continental transform | 8.01 | 7.80 | 8.48 | 95 % likelihood limit |
| CCB continental convergent | 8.46 | 8.07 | 8.67 | corner at full coupling, β 0.63; no likelihood limit exists |
| OCB oceanic convergent | 8.04 | 7.82 | 8.56 | 95 % likelihood limit |
| SUB subduction | 9.58 | 9.12 | 10.06 | corner at full coupling, β 0.63; no likelihood limit exists |
| OTF oceanic transform, to 39 mm/a | 8.14 | 7.72 | none | |
| OTF, 40 to 68 mm/a | 6.55 | 6.39 | 6.82 | 95 % likelihood limit |
| OTF, from 69 mm/a | 6.63 | 6.46 | 7.01 | 95 % likelihood limit |
| OSR oceanic ridge | not assigned | | | two corners, 5.86 (normal faulting) and 7.39 (other); a step has no mechanism |

**The CCB corner is fragile, and it is all of the Nepal law and 49 % of the Türkiye one.** The
paper's text says the 1900–2002 estimate behind it (8.43) has no upper limit and would have been
about 0.5 lower without one earthquake, the Himalayan Assam event of 15 August 1950 (magnitude
8.62). The 1977–2002 estimate without orogens is 7.48. All of that was in print in 2004, so it is
not leakage; it is a large uncertainty that the published lower bound (8.07) does not span. § 4
therefore declares a law with the CCB corner 0.5 lower.

| Region | PB2002 steps inside the polygon | Length by class (km) | Primary law: weight @ corner |
|---|---|---|---|
| `nepal-himalaya` | 2085–2101 (EU-IN) | CCB 963.3 | 1.000 @ 8.46 |
| `turkiye-eaf` | 3433 (AR-AF), 3444–3455 (AT-AR), 3456–3458 (EU-AR), 3469–3470 (AT-EU), 5470 (AT/AF) | CCB 361.9, CTF 303.0, CRB 79.2 | 0.486 @ 8.46, 0.407 @ 8.01, 0.106 @ 7.64 |
| `california` | 2652 (PA-JF), 2695–2706 (JF\NA), 2866–2899 (NA-PA) | CTF 1082.6, CCB 294.1, SUB 202.6, OTF 55.9, CRB 43.0 | 0.645 @ 8.01, 0.175 @ 8.46, 0.121 @ 9.58, 0.033 @ 6.55, 0.026 @ 7.64 |

The Türkiye row is worth reading. The obvious assignment — the East Anatolian fault is a
transform, so CTF, 8.01 — is not what PB2002 says: it classes seven of the twelve AT-AR steps as
convergent. The rule takes the published classes and does not let whoever writes the registry pick
one. California's one oceanic transform step moves at 55.5 mm/a, so it takes the medium corner.

**Length is not the natural weight.** A mixture of magnitude laws is a mixture over events, so its
weights should be event shares. Table 5 has what that needs, for boundaries outside orogens:
above one moment threshold a kilometre of CCB carried 2.0 times the events of a kilometre of CTF,
CRB 0.74 times, SUB 5.1 times and medium OTF 2.7 times (thresholds aligned with each class's own
β). Length stays the primary weight here, for three reasons, none of them that it is more
accurate:

- it was committed (`37c76c4`) before anyone computed what event weights do. They make M ≥ 7.8 more
  probable for Türkiye (0.78 of the unbounded value against 0.71), and a primary law changed after
  that was known, in that direction, is what § Hindsight warns about;
- the rates are class means that ignore plate velocity and exclude orogens, and all of the Nepal
  and nearly all of the California length lies in orogens;
- for California they would hand 36 % of events to the subduction corner of 9.58 on the strength of
  203 km of a boundary that moves at about half the class's mean velocity.

The event-weighted law is declared in § 4 with its numbers. Which of the two should be primary may
be settled at acceptance, on these grounds and before any forecast is scored; it may not be settled
by scores.

### 3. Every value is dated, and a late source is refused

Each `TailSource` carries the first instant after its stated publication period, and
`declare_tail(region, fit_cutoff)` raises `TailSourceLeakageError` if any source it used is usable
only after the cutoff. The comparison is half-open like every cutoff in Rupture.

| Source | Published | Usable from | Why |
|---|---|---|---|
| Bird (2003), PB2002 | 2003-03-14 | **2014-07-01** | The copy read is a mirror whose README says it was downloaded in June 2014 "with some very minor updates". A copy said to differ is dated by the copy. |
| Bird & Kagan (2004) | 2004-12 | 2005-01-01 | |
| Werner et al. (2009) | 2009-10-26 | 2009-10-27 | |

So the rule answers for any fit cutoff from 2014-07-01 and refuses earlier ones until the original
PB2002 file is read. For every cutoff it answers it gives the same law, **by construction**: the
tables are constants. That equality is tested so that nobody makes a value depend on the cutoff; it
is not evidence that the rule was chosen without hindsight. The check has two more limits. It
trusts the source key a value carries, so a corner edited under an old key passes; a test therefore
pins the corners to the paper's. And it covers the sources, not the region polygon (§ Hindsight).
A test puts a late-dated corner through `declare_tail` and gets the refusal.

### 4. What is reported beside every forecast

A forecast issued from an ETAS fit carries the `TailDeclaration` (the primary law, the class
weights, the dropped share, the sources with their dates) and the output of
`TailDeclaration.sensitivity(...)`: one row per declared law, giving the expectation
`E[exp(α (M − m0))]`, the branching ratio it implies, and `P(M ≥ m | M ≥ m0)` at M 7.0, 7.5, 8.0,
8.5 and 9.0. Ten laws are declared, and the list is fixed here, before anything is scored under
any of them:

| Label | What it is |
|---|---|
| `class-mixture-taper` | the primary law of § 2 |
| `none` | unbounded Gutenberg-Richter, the law every published number of the ETAS baseline used |
| `corner-lower`, `corner-upper` | every corner at its published lower or upper bound |
| `smallest-class`, `largest-class` | a single taper at the smallest or largest corner present |
| `class-mixture-by-event-rate` | the primary corners, weighted by length times the class's events per km (§ 2) |
| `ccb-without-assam-1950` | the primary law with the CCB corner 0.5 lower, 7.96; declared where CCB is present |
| `single-transform-corner` | one taper at 8.01, the law Werner et al. (2009) used for California; declared where CTF is present |
| `truncated-at-largest-corner` | a hard bound at the largest corner present; the only law here with a maximum |

Nepal has one class and no transform, so it has nine labels but only **five distinct bounded laws**:
the smallest-class, largest-class and event-weighted ones coincide with the primary. For California
the smallest class is the oceanic transform at 6.55, which marks one end of the mixing choice and is
not a credible law for the region.

The rows are arithmetic and cost nothing, so they are mandatory. Scores are another matter:
a forecast scored under the primary law must also be scored under `none`, because `none` is what
the published record used and a change of law must not be mistaken for a change of skill. Scores
under the others are optional, and where they were not run the row says "untested".

### 5. If a larger event occurs

Under the primary law there is no maximum to exceed. An event above the largest corner was given a
small, finite probability, and it is scored like any other. `TailDeclaration.contradicted_by(m)`
names the declared laws that gave an observed magnitude zero probability; only
`truncated-at-largest-corner` can appear there. When it does:

- that alternative is reported as contradicted, with the event; its magnitude-resolved
  log-likelihood is minus infinity and is published as such;
- the event stays in the target set and nothing is re-binned;
- no corner or bound is edited. A declaration belongs to its fit cutoff. A revised corner needs a
  source dated before the *next* cutoff and an ADR superseding this one, and the date check
  already refuses a paper written after the event for any cutoff before it.

The gridded forecast loses nothing either way: its last magnitude bin is open above.

### 6. A fit made without a maximum is valid when issued with the declared law

No refit is required, and for the background rate and the triggering parameters this is exact,
not approximately true.

- **Why.** With magnitudes independent of the history — the model before and after this ADR — the
  likelihood of times, places and magnitudes is the product of a space-time term conditional on
  the observed magnitudes and a magnitude term. The magnitude law appears only in the second. The
  background rate and the triggering parameters maximise the first and are therefore the
  maximum-likelihood estimates under every law declared here. The pinned package agrees with the algebra: its plain-ETAS
  objective `neg_log_likelihood(theta, Pij, source_events, mc_min)` takes no β, and β enters the
  expectation step only through two factors that equal 1 when completeness is constant, and a
  logged diagnostic.
- **β is the one parameter the law touches, and it barely moves.** Re-estimated on each fit's own
  target magnitudes with `MagnitudeLaw.refit_beta`, β under the primary law shifts by −0.0003
  (Türkiye, 0.25 % of its standard error) and −0.0007 (Nepal, 0.80 %); the largest shift under any
  declared law is 2.9 % of a standard error. Carrying the stored β moves the branching ratio by
  less than 0.3 % under every law. The stored β is kept.
- **What is *not* valid is the stored diagnostic.** `diagnostics.branching_ratio` describes the
  unbounded model. Issued under another law, the fit's branching ratio is a different number and
  must be recomputed (it is arithmetic) and reported beside the stored one.
- **The law must be applied in all three places or in none:** the magnitudes of simulated events,
  the analytic magnitude distribution laid over the expected counts, and the reported branching
  ratio. Tapering the bins while simulating unbounded parents would be a cosmetic change with an
  honest-looking label.
- **A truncated law is different.** A fit whose own catalogue holds an event above the bound has
  likelihood zero under it. Neither stored fit is in that position for the declared alternative
  (largest fitted magnitudes 6.8 and 7.9 against 8.46), but `refit_beta` refuses rather than
  assume it.
- **ETAS-I is not covered.** Its completeness factors integrate the magnitude law between the
  reference magnitude and the current completeness. The taper changes the law there by less than
  0.04 % up to 1.5 units above `m0` and by 2 to 6 % at 3 units, so a fit made in the hours after a
  very large event is not exactly invariant. No ETAS-I fit is issued today (ADR-0066).

## What the rule does to the stored fits

Arithmetic only, on `baselines/etas/<region>/fit_result.json` of the rebuilt baselines (branch
`feat/etas-i-baseline`, snapshots `f0b0865d9603` and `bcd6f66f8bb3`, both fitted to a cutoff of
2022-01-01). No California fit is stored in any local worktree, so California has a declared law
and no row here.

The branching ratio is a kernel constant times `E[exp(α (M − m0))]`, α = a − ρ γ. Under the
unbounded law the expectation is β / (β − α). Under one taper it is that times

    1 − (α / β) · e^ε · ε^s · Γ(1 − s, ε),     s = (β − α) / (1.5 ln 10),

and a mixture is the weighted sum. So the branching ratio under a law is the stored one times a
ratio that needs α, β, `m0` and the corner, and nothing else.

| | Türkiye (`turkiye-eaf`) | Nepal (`nepal-himalaya`) |
|---|---|---|
| a, ρ, γ | 2.2663, 1.3948, 0.4475 | 2.4577, 1.5855, 0.7240 |
| α = a − ρ γ | 1.6422 | 1.3098 |
| β (b) | 2.0895 (0.907) | 2.3549 (1.023) |
| Mc, m0 | 4.3, 4.25 | 4.4, 4.35 |
| β / (β − α) | 4.6719 | 2.2533 |
| s | 0.1295 | 0.3026 |
| stored branching ratio | 1.0438 | 0.6891 |

Worked for Nepal: ε = 10^(1.5 × (4.35 − 8.46)) = 6.84 × 10⁻⁷, ε^s = 0.01363, Γ(1 − s, ε) = 1.3021,
α / β = 0.5562, so the ratio is 1 − 0.5562 × 0.01363 × 1.3021 = 0.9901 and the branching ratio is
0.6891 × 0.9901 = **0.6823**.

Worked for Türkiye, one component at a time (Γ(1 − s, ε) = 1.0936, α / β = 0.7860):

| Corner | Weight | ε | ε^s | Ratio | Branching ratio alone |
|---|---|---|---|---|---|
| 8.46 | 0.4864 | 4.84 × 10⁻⁷ | 0.15215 | 0.8692 | 0.9073 |
| 8.01 | 0.4072 | 2.29 × 10⁻⁶ | 0.18608 | 0.8401 | 0.8768 |
| 7.64 | 0.1064 | 8.22 × 10⁻⁶ | 0.21956 | 0.8113 | 0.8468 |

Mixture ratio 0.4864 × 0.8692 + 0.4072 × 0.8401 + 0.1064 × 0.8113 = 0.8512; branching ratio
1.0438 × 0.8512 = **0.8884**.

All declared laws:

| Law | Türkiye n | change | Nepal n | change |
|---|---|---|---|---|
| `class-mixture-taper` (primary) | **0.8884** | −0.1553 (−14.9 %) | **0.6823** | −0.0068 (−1.0 %) |
| `none` (stored) | 1.0438 | — | 0.6891 | — |
| `corner-lower` | 0.8665 | −0.1773 | 0.6789 | −0.0102 |
| `corner-upper` | 0.9133 | −0.1305 | 0.6836 | −0.0055 |
| `smallest-class` | 0.8468 | −0.1970 | 0.6823 | −0.0068 |
| `largest-class` | 0.9073 | −0.1365 | 0.6823 | −0.0068 |
| `class-mixture-by-event-rate` | 0.8956 | −0.1482 | 0.6823 | −0.0068 |
| `ccb-without-assam-1950` | 0.8718 | −0.1720 | 0.6776 | −0.0115 |
| `single-transform-corner` | 0.8768 | −0.1669 | not declared | |
| `truncated-at-largest-corner` | 0.8851 | −0.1587 | 0.6797 | −0.0094 |

What these numbers say, and what they do not:

- **At its fitted parameters the Türkiye fit is supercritical only because the law is
  unbounded.** Its stored ratio is above 1; under each of the nine bounded laws it lies between
  0.847 and 0.913. Nepal barely moves. The
  difference is `s`: the closer α is to β, the more of the expected triggering sits in the far
  tail.
- **Where the triggering comes from.** Under the unbounded law, parents above M 8.0 carry 18.7 %
  of the Türkiye branching ratio and parents above M 9.0 carry 12.0 %; under the primary law the
  figures are 4.0 % and 0.0 %. For Nepal: 2.2 % and 0.8 % unbounded, 1.2 % and 0.0 % primary.
- **The choice among declared laws matters less than β's own sampling error.** One standard error
  of β (0.106, 389 target events) moves the unbounded Türkiye ratio between 0.887 and 1.298. Under
  the primary law the same error moves it between 0.801 and 0.998. The whole spread across the
  bounded laws is 0.066.
- **β itself is suspect, and that matters more than the corner.** `reports/regional-mc-audit.md`
  finds that the published fits cut at Mc but assume a bin edge at Mc − 0.05, which biases β low. The
  share of the Türkiye branching ratio from parents above M 8.05 is 18.3 % at the stored β, 12.0 %
  with the cut aligned and 4.3 % aligned from 1995 (arithmetic, other parameters held). So part
  of what a taper seems to remove is that bias, a third of the share by alignment alone. The tail law, the cut and the training start belong in one
  pre-registration, fitted together, with this share reported again afterwards.
- **Checks.** A hard bound at 8.05 gives 0.8533 by the same code, matching the 0.853 derived
  independently before this ADR; the tapered expectation agrees with adaptive quadrature to six
  decimals and with the closed form above to 10⁻⁸ in the tests.
- **Not measured.** What any of this does to an expected count, an N-test or an information gain.
  The direction is known — fewer expected triggered events — and its size is untested. The
  arithmetic is at the stored Mc; with the fitted parameters held fixed, moving `m0` by ±0.2
  moves the Türkiye primary-to-unbounded ratio between 0.837 and 0.864, and a changed Mc means a
  new fit in any case.

## Hindsight: where this is hard

The date check proves that every number was in print before the cutoff. It cannot prove the rule
was chosen without knowledge of what happened. It was written on 2026-12-24 by an author who
knows both earthquakes were Mw 7.8, that Kahramanmaraş ruptured several segments of the East
Anatolian fault at once, and that Gorkha was smaller than the great earthquake Nepal's hazard
literature had been waiting for. That knowledge cannot be removed. What can be done is to say
where it had room to act and how much.

- **The polygon.** The class weights are lengths inside a polygon that did not exist before either
  cutoff. The Nepal and Türkiye polygons were drawn for this project in September 2026, and their own
  descriptions say each is a "corridor defined by rupture" that "includes" the Gorkha sequence or the
  Kahramanmaraş doublet. The date check does not see this. I shifted both
  polygons by 0.25° and 0.5° in each direction. Nepal stayed entirely CCB. For Türkiye the CCB weight ran from 0.42 to 0.56, the primary branching ratio from 0.887 to 0.891 and
  `P(M ≥ 7.8)` from 0.70 to 0.74 of its unbounded value. Small, but not zero, and shifts are not every
  polygon somebody might have drawn.
- **The form.** The strongest pull of hindsight is here. The fault-based hazard model for the East
  Anatolian fault that I opened (Gülerce et al., BSSA, October 2017) lists median characteristic
  magnitudes between 6.6 and 7.5 for its segments other than the Dead Sea fault (7.37 and 7.45
  for the Amanos segment under its two scaling relations) and sets each upper bound at the
  characteristic magnitude plus 0.25. I did not read how it combines segments closely enough to
  state its largest multi-segment magnitude, but a hard maximum read off that table would sit near
  or below what occurred in 2023, and I know that. A taper cannot be embarrassed in that way,
  which is a reason to distrust my preference for it. The defence is that the argument for the
  taper in § 1 was published in 2012 about a different earthquake, and that the truncated
  alternative is declared and reported, not hidden.
- **The source family.** For Nepal, a regional number existed before 2015: Parajuli et al. (2010)
  use a maximum of M 8.8, against a catalogue maximum of 8.2, on palaeoseismic grounds, and note
  that the 1993 national study had no zone above M 8. A 7.8 event does not contradict the 8.8, so
  hindsight about Gorkha has little to act on there — but choosing *between* a regional number
  and a global class corner is a choice made knowing which regional numbers survived. A global
  class corner was chosen because one rule then covers every region; the evidence gathered for
  this ADR found no pre-2015 regional number for the East Anatolian fault at all.
- **The recipe was on the shelf only in part.** Using a Bird & Kagan class corner as a tapered law
  in a forecast is what Werner et al. (2009) did for California and Bird, Kreemer & Holt (2010) for
  the globe. Neither gives this law for Türkiye. Werner et al. use one corner, the continental
  transform one, for all of California, although PB2002 classes part of that boundary as convergent.
  Bird et al. assign a class to each point by the style of its strain rate, not by PB2002 step. Read
  as a strike-slip region, Türkiye would have had a single corner of 8.01: a branching ratio of
  0.8768 and `P(M ≥ 7.8)` at 0.62 of the unbounded value, against 0.8884 and 0.71 here. So the mixing
  by step length, which is mine and is 2026 work, makes a 7.8 about 15 % more probable than the
  published recipe does. That is the direction hindsight would push. The published recipe is declared
  as `single-transform-corner`.
- **How much room it had.** `P(M ≥ 7.8 | M ≥ m0)` under the primary law is 0.71 of its unbounded
  value for Türkiye and 0.90 for Nepal. Across the declared bounded laws it runs from 0.18 to 0.93
  (Türkiye) and 0.56 to 0.95 (Nepal, where the low end is the Assam alternative). So the primary law
  makes the magnitude of both mainshocks *less* probable than the published baseline does, and the
  law that would flatter them most is `none`. The effect on expected counts, which is where a score
  would actually move, is not measured.
- **What the registry itself knows.** The Nepal fit to 2022 contains Gorkha (2015-04-25, the
  largest event in its window). The declaration does not read the fit or the catalogue, so that
  cannot reach it.

An honest summary: every number was in print before both events. The form, the mixing rule and the
polygon are judgement exercised afterwards. The declared alternatives show how much the choices they
span would move: form, corner values, the Assam event, the weights, the single published corner. They
do not bound choices they do not span, such as another source family or another region outline.

## Consequences

- `rupture.domain.magnitude_tail` exists and is used by nothing yet. It is pure numpy and
  pydantic, imports only `domain`, and has 60 offline tests: the dating refusals, the half-open
  boundary, the polygon hash, the closed form, the stored-fit rows above, and the seam below.
- **How the law reaches a simulation.** The pinned package's
  `simulate_catalog_continuation` accepts a magnitude law as a table (`mfd_zones` with
  `zones_from_latlon`). `MagnitudeLaw.binned_cdf` builds the row. A test draws from it through the
  package's own `simulate_magnitudes_from_zone` and recovers the law. Magnitudes from a table sit
  at bin centres, which raises `E[exp(α (M − m0))]` by 0.2 % at a bin width of 0.1 and by 0.002 %
  at 0.01; the table should be built at 0.01.
- The recorded lengths are bound to the committed polygons by hash. Redrawing a region makes
  `declare_tail` refuse until the lengths are recomputed.
- A region outside the three has no declaration and is refused, not defaulted.
- The aftershock service's hard bound at 9.0 is not one of the declared laws. Until it takes a
  declaration it is an undeclared alternative, and `docs/AFTERSHOCK.md` should say so.
- Nothing published changes. The first forecast issued under the primary law will differ from its
  unbounded twin, and § 4 requires both to be scored.

## What was not verified

- **Bird & Kagan (2004) was read in full, as text extracted from the PDF.** Its magnitudes follow
  m = (2/3)(log₁₀ M − 9.05), M in N m (equation 1). Its electronic supplement was not opened.
- **The corners may be high.** Bird, Kreemer & Holt (2010) find their forecast, built on these
  corners, above the CMT record for magnitudes above 7.7, by a factor of two at M 9, and say some
  corners may be too high — or the 32-year record too short.
- **Orogens.** All of the Nepal step length, 27 % of Türkiye's and 97 % of California's is flagged by
  PB2002 as inside an orogen, where the paper says its plate model is known to be inaccurate. The
  corners of CRB, CTF, CCB, OCB and SUB come from 1900–2002 catalogues that include orogens, and the
  text names the Himalayan front among them. The event counts and lengths of Table 5 exclude them, so
  the event-weighted law applies non-orogen rates to orogens. Bird (2003) itself was not opened.
- **PB2002 was transcribed, not vendored.** One hundred step rows were read through a text fetch
  of a third-party mirror, in two independent passes for the Nepal and Türkiye rows that agreed;
  each row's stated length matches the great-circle length of its endpoints to 0.13 km. The mirror's history lists one commit to that file, on 2014-06-13, so the 2014-07-01 date holds.
  Whether the copy differs from the original is still open: a reviewer's request to the author's site
  failed. The whole
  file was searched by coordinate box and by plate pair, through the same lossy reader. A step
  missed by that search would be missing from the lengths.
- **Event weights ignore plate velocity.** Rates per km are class means; no scaling by the local
  velocity was tried.
- **Licences.** The mirror is under the Open Data Commons Attribution License 1.0 and states none
  for the original files. No file was redistributed; the registry holds nine lengths and three
  orogen shares derived from it.

## What acceptance needs

1. The original `PB2002_steps.dat`, vendored as a fixture with `provenance.json`, the lengths
   recomputed from it in code, and `copy_dated_before` removed if it is byte-identical to the
   2003 release.
2. A decision, before any forecast is scored under this law and on the grounds in § 2, on whether
   length or event rate is the primary weight.
3. The adapter change in the integration notes of this branch, behind a default that leaves every
   existing fit and report untouched, as ADR-0066 did for ETAS-I.
4. One pre-registration that fixes the tail law, the cut alignment and the training start together
   (`reports/regional-mc-audit.md`).
5. A decision by the architect on where the declaration and its rows are stored beside a
   forecast: a sidecar file, or a field in a new version of the forecast contract.

## Alternatives considered

- **Leave the law unbounded.** Simple, and what upstream does by default. Rejected as the primary
  because 12 % of the Türkiye branching ratio would continue to come from parents above M 9, and
  because the fit is supercritical only by virtue of it. Kept as the mandatory `none` row.
- **A hard maximum.** Rejected as primary for the reason in § 1; kept as one declared alternative
  so that the difference is measured, not argued.
- **A regional maximum from the hazard literature.** Rejected: no single source family covers the
  three regions before both cutoffs, the values are hard maxima, and choosing among them is where
  hindsight has the most room.
- **The largest observed magnitude plus an increment.** Rejected: it reads the regional catalogue,
  so it moves when a large event occurs, which is the definition of the leak.
- **Moment conservation**, which Kagan & Jackson (2012) prefer. Not rejected on merit. It needs a
  regional geodetic moment rate and a coupled thickness, each a regional judgement with its own
  date; the evidence gathered for this ADR lists a whole-arc Himalayan estimate dated 2016, after
  Gorkha (not opened here). It is the natural successor once the geodetic sources are in the tree, by a
  superseding ADR.
- **One corner per region, by dominant class.** Rejected: Türkiye's two largest classes are 362
  and 303 km, so a small change to the polygon would flip the corner from 8.46 to 8.01. A mixture
  is continuous in the polygon.
- **Dating PB2002 by its publication (2003).** Rejected for now: the copy read says it differs
  from the original. Under-claiming the date costs nothing at the cutoffs in use.

## Sources opened

All on 2026-12-24. A source not listed here was not relied on.

- Bird, P. & Kagan, Y. Y. (2004), BSSA 94(6), 2380–2399. Full paper:
  <https://bemlar.ism.ac.jp/zhuang/Refs/Refs/bird2004bssa.pdf>. Abstract and record:
  <https://search.isc.ac/Inventory/10/63831.htm>; publication month:
  <https://central.scec.org/node/3563>.
- Bird, P. (2003), G-cubed 4(3), 1027. Dates: <https://api.crossref.org/works/10.1029/2001GC000252>.
  Step file, column description and licence, from a mirror:
  <https://raw.githubusercontent.com/fraxen/tectonicplates/master/original/PB2002_steps.dat.txt>,
  <https://raw.githubusercontent.com/fraxen/tectonicplates/master/original/PB2002_steps_desc.txt>,
  <https://raw.githubusercontent.com/fraxen/tectonicplates/master/README.md>. Its history:
  <https://api.github.com/repos/fraxen/tectonicplates/commits?path=original/PB2002_steps.dat.txt>.
- Werner, M. J., Helmstetter, A., Jackson, D. D. & Kagan, Y. Y. (2009), arXiv:0910.4981:
  <https://ar5iv.labs.arxiv.org/html/0910.4981> (first 100 000 characters).
- Kagan, Y. Y. & Jackson, D. D. (2012), arXiv:1112.5217:
  <https://ar5iv.labs.arxiv.org/html/1112.5217>.
- Bird, P., Kreemer, C. & Holt, W. E. (2010), SRL 81(2), 184–194:
  <https://geodesy.unr.edu/publications/Bird_et_al_2010.pdf>.
- Gülerce, Z. et al. (2017), BSSA 107(5), 2353–2366:
  <https://users.metu.edu.tr/kaymakci/papers/Gulerce-EAFZ.pdf>.
- Parajuli, H. R. et al. (2010), Risk Analysis VII, WIT Press:
  <https://www.witpress.com/Secure/elibrary/papers/RISK10/RISK10035FU1.pdf>.
- CSEP forecast conventions: <https://docs.cseptesting.org/concepts/forecasts.html>.
