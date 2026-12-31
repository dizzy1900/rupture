# ADR-0080 — The magnitude tail: a declared, dated corner by plate-boundary class, tapered and not truncated

- **Status:** proposed
- **Date:** 2026-12-24 (UTC)
- **Extends:** [ADR-0009](0009-etas-baseline.md) (the pinned `lmizrahi/etas` baseline),
  [ADR-0018](0018-etas-issuance-without-refit.md) (issuance without refit)
- **Related:** [ADR-0056](0056-preregistration-by-git-ancestry.md) (git is the timestamp),
  [ADR-0064](0064-data-vintage-and-the-second-clock.md) (what was knowable when),
  [ADR-0066](0066-etas-i.md) (a declared, cited law as domain code)
- **Code:** `src/rupture/domain/`: `magnitude_law.py` (the law), `magnitude_tail_registry.py` (the
  published values and their dates), `magnitude_tail.py` (the rule)

## Decision

1. **The form is a taper.** Above `m0 = Mc − Δm/2`, magnitudes follow a tapered Gutenberg-Richter
   law. It has a *corner* magnitude and no maximum, so no magnitude is impossible.
2. **One rule for every region.** The law is a mixture sharing the fit's β, with one component per
   PB2002 plate-boundary class (Bird 2003) inside the region polygon, at the corner Bird & Kagan
   (2004) published for that class, weighted by the class's share of step length. A class with no
   published corner is dropped, the rest renormalised, and the dropped share reported. The rule reads
   no regional catalogue, hazard model or fault map.
3. **Every value is dated and a late source is refused.** `declare_tail(region, fit_cutoff)` raises
   `TailSourceLeakageError` if any source it used was usable only after the cutoff.
4. **The alternatives are fixed now**, before anything is scored, and reported beside every forecast.
   A forecast scored under the primary law is always scored under `none`, the unbounded law, as well.
5. **No refit is needed.** A fit made without a maximum may be issued with the declared law, provided
   the law is applied to the simulated magnitudes, the analytic magnitude distribution and the reported
   branching ratio together.

**What changes now: nothing.** The module exists and no forecast uses it. No published number changes:
every catalogue-rate result of the ETAS baseline was produced under the unbounded law, and the aftershock
service's under its own bound at M 9.0.

**What acceptance needs** is listed [below](#what-acceptance-needs): the original PB2002 step file, a
choice between length and event weights, an adapter change, and one pre-registration.

## Context

The baseline draws magnitudes from an unbounded Gutenberg-Richter law, so a simulated continuation can
hold a magnitude 10 and the expected number of triggered events includes its aftershocks. For the stored
Türkiye fit, 12 % of the branching ratio comes from parents above M 9.0 and 18 % from parents above M 8.05.

Three things already behave like a maximum magnitude without anyone having decided that they should:

- `Region.magnitude_max` is 8.95 in all three region files. It is the lower edge of the last bin of a
  CSEP-style grid, which is open above, and not a statement about the Earth;
- the aftershock service passes it as one, which truncates simulated magnitudes at 9.0;
- `risk/event_set.py` uses it as the upper bound of the last bin.

A maximum chosen because it accommodates a scored earthquake, or taken from a paper written to explain
one, is leakage that no score would show. Kahramanmaraş (2023, Mw 7.8) lies inside the ETAS schedule that
starts at the 2022-01-01 cutoff. Gorkha (2015, Mw 7.8) is training data for the Nepal fit and a target
only in the aftershock service's validation.

## The law

    S(m) = exp(−β (m − m0)) · exp(ε − ε · 10^(1.5 (m − m0))),   ε = 10^(1.5 (m0 − m_c))

At the corner `m_c` the rate has fallen to about 1/e of the Gutenberg-Richter rate. This is the form
Werner, Helmstetter, Jackson & Kagan (2009) write out for a Californian ETAS forecast, with a corner from
Bird & Kagan (2004).

A hard maximum is a claim one region's data cannot support, and a forecast that makes it scores minus
infinity the day it is wrong. Kagan & Jackson (2012) set the pre-2011 maxima for the Tōhoku area (about
7.7 on the official map) against the magnitude 9 that occurred, and state that the record of one zone
usually yields only a lower limit on its corner.

## The values

| Class | Corner (Table 5) | Lower | Upper (abstract) | What the upper value is |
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

| Region | PB2002 steps inside the polygon | Length by class (km) | Primary law: weight @ corner |
|---|---|---|---|
| `nepal-himalaya` | 2085–2101 (EU-IN) | CCB 963.3 | 1.000 @ 8.46 |
| `turkiye-eaf` | 3433 (AR-AF), 3444–3455 (AT-AR), 3456–3458 (EU-AR), 3469–3470 (AT-EU), 5470 (AT/AF) | CCB 361.9, CTF 303.0, CRB 79.2 | 0.486 @ 8.46, 0.407 @ 8.01, 0.106 @ 7.64 |
| `california` | 2652 (PA-JF), 2695–2706 (JF\NA), 2866–2899 (NA-PA) | CTF 1082.6, CCB 294.1, SUB 202.6, OTF 55.9, CRB 43.0 | 0.645 @ 8.01, 0.175 @ 8.46, 0.121 @ 9.58, 0.033 @ 6.55, 0.026 @ 7.64 |

The East Anatolian fault is a transform, but PB2002 classes seven of the twelve AT-AR steps as convergent.
The rule takes the published classes. California's one oceanic transform step moves at 55.5 mm/a.

**The CCB corner is fragile, and it is all of the Nepal law and 49 % of the Türkiye one.** The paper says
the 1900–2002 estimate behind it (8.43) has no upper limit and would have been about 0.5 lower without one
earthquake, the Himalayan Assam event of 15 August 1950 (magnitude 8.62). The 1977–2002 estimate without
orogens is 7.48. The published lower bound (8.07) does not span that, so a law with the CCB corner 0.5
lower is one of the alternatives.

**Length is not the natural weight.** A mixture of magnitude laws is a mixture over events, so its weights
should be event shares. From Table 5, for boundaries outside orogens and above one moment threshold, a
kilometre of CCB carried 2.0 times the events of a kilometre of CTF, CRB 0.74 times, SUB 5.1 times and
medium OTF 2.7 times. Length stays primary, though it is not claimed to be more accurate, because:

- it was fixed (commit `37c76c4`) before the event-weighted numbers were known. Event weights make M ≥ 7.8
  more probable for Türkiye (0.78 of the unbounded value against 0.71), and changing the primary law in
  that direction afterwards is the choice hindsight would make;
- the event rates are class means that ignore plate velocity and exclude orogens, and all of the Nepal
  and nearly all of the California length lies in orogens;
- for California they would give 36 % of events to the subduction corner of 9.58, on 203 km of a boundary
  that moves at about half the class's mean velocity.

### Dates

| Source | Published | Usable from | Why |
|---|---|---|---|
| Bird (2003), PB2002 | 2003-03-14 | **2014-07-01** | The copy read is a mirror downloaded in June 2014 "with some very minor updates". A copy said to differ is dated by the copy. |
| Bird & Kagan (2004) | 2004-12 | 2005-01-01 | |
| Werner et al. (2009) | 2009-10-26 | 2009-10-27 | |

The comparison is half-open, like every cutoff in Rupture. The rule therefore answers from 2014-07-01 and
gives the same law at every cutoff it accepts, by construction: the tables are constants. The check trusts
the source key a value carries, so a test pins the corners to the paper's. It does not cover the polygon.

## What is reported beside every forecast

The `TailDeclaration` (laws, weights, dropped share, dated sources) and one row per law from
`TailDeclaration.sensitivity(...)`: `E[exp(α (M − m0))]`, the branching ratio, and `P(M ≥ m | M ≥ m0)` at
M 7.0, 7.5, 8.0, 8.5 and 9.0.

| Label | What it is |
|---|---|
| `class-mixture-taper` | the primary law |
| `none` | unbounded Gutenberg-Richter |
| `corner-lower`, `corner-upper` | every corner at its published lower or upper bound |
| `smallest-class`, `largest-class` | a single taper at the smallest or largest corner present |
| `class-mixture-by-event-rate` | the primary corners, weighted by length times the class's events per km |
| `ccb-without-assam-1950` | the CCB corner 0.5 lower, 7.96; declared where CCB is present |
| `single-transform-corner` | one taper at 8.01, the law Werner et al. (2009) used for California; declared where CTF is present |
| `truncated-at-largest-corner` | a hard bound at the largest corner present; the only law with a maximum |

The rows are arithmetic, so they are mandatory. Scores under laws other than the primary and `none` are
optional; where one was not run the row says "untested". Nepal has one class and no transform, so its nine
labels hold five distinct bounded laws. California's smallest class is the oceanic transform at 6.55, which
marks one end of the mixing choice and is not a credible law for the region.

**If a larger event occurs**, the primary law gave it a small, finite probability and it is scored like any
other. `TailDeclaration.contradicted_by(m)` names the laws that gave it none; only
`truncated-at-largest-corner` can appear there, and its score of minus infinity is published. The event
stays in the target set and no corner is edited. A revised corner needs a source dated before the *next*
cutoff and a superseding ADR.

## Existing fits need no refit

With magnitudes independent of the history, the likelihood is a space-time term conditional on the observed
magnitudes times a magnitude term. The law appears only in the second, so the background rate and the
triggering parameters are the maximum-likelihood estimates under every law here. In the pinned package the
plain-ETAS objective takes no β.

- **β barely moves.** Re-estimated with `MagnitudeLaw.refit_beta`, it shifts by −0.0003 (Türkiye, 0.25 % of
  its standard error) and −0.0007 (Nepal, 0.80 %) under the primary law, and by at most 2.9 % of a standard
  error under any declared one. The stored β is kept; that moves the branching ratio by less than 0.3 %.
- **The stored `diagnostics.branching_ratio` describes the unbounded model.** Under another law it must be
  recomputed, and reported beside the stored one.
- **A truncated law differs.** A fit whose catalogue holds an event above the bound has likelihood zero under
  it. The largest fitted magnitudes are 6.8 and 7.9 against 8.46; `refit_beta` refuses rather than assume it.
- **ETAS-I is not covered.** Its completeness factors integrate the magnitude law up to the current
  completeness. The taper changes the law there by less than 0.04 % up to 1.5 units above `m0` and by 2 to
  6 % at 3 units.

## What the rule does to the stored fits

Arithmetic only, on the rebuilt baselines (`baselines/etas/`, not in git; snapshots `f0b0865d9603` and
`bcd6f66f8bb3`, cutoff 2022-01-01). No California fit is stored, so California has a law and no row.

The branching ratio is a kernel constant times `E[exp(α (M − m0))]`, with α = a − ρ γ. Relative to the
unbounded law, one taper multiplies it by

    1 − (α / β) · e^ε · ε^s · Γ(1 − s, ε),     s = (β − α) / (1.5 ln 10),

and a mixture by the weighted sum. For Nepal α = 1.3098, β = 2.3549, m0 = 4.35 and the stored ratio is
0.6891, so s = 0.3026, ε = 10^(1.5 × (4.35 − 8.46)) = 6.84 × 10⁻⁷, ε^s = 0.01363 and Γ(1 − s, ε) = 1.3021.
The factor is 1 − 0.5562 × 0.01363 × 1.3021 = 0.9901 and the ratio 0.6891 × 0.9901 = **0.6823**. For
Türkiye α = 1.6422, β = 2.0895, m0 = 4.25 and the stored ratio is 1.0438.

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

- **Türkiye is supercritical at its stored parameters, and either of two changes alone removes that**: the
  declared taper (0.888), or keeping the unbounded law and aligning the fit's magnitude cut with its bin edge
  (0.881). Both are arithmetic, not refits. `reports/regional-mc-audit.md` describes the cut: the published
  fits keep events from Mc but assume a bin edge at Mc − 0.05, which biases β low.
- **So part of what a taper seems to remove is that bias.** The share of the Türkiye ratio from parents above
  M 8.05 is 18.3 % at the stored β, 12.0 % with the cut aligned and 4.3 % aligned from 1995. The tail law, the
  cut and the training start belong in one pre-registration.
- **Where the triggering comes from.** For Türkiye, parents above M 8.0 and M 9.0 carry 18.7 % and 12.0 % of
  the unbounded ratio, and 4.0 % and 0.0 % under the primary law. For Nepal: 2.2 % and 0.8 %, then 1.2 % and
  0.0 %.
- **β's own sampling error matters more than the choice among declared laws.** One standard error (0.106, 389
  target events) moves the Türkiye ratio between 0.887 and 1.298 unbounded, and between 0.801 and 0.998 under
  the primary law. The bounded laws span 0.066.
- *Note, 2026-12-31:* the effect on expected counts has been calculated for ten published fits with SYNTHETIC histories
  ([ADR-0100](0100-tapered-magnitudes-in-the-programs.md)); N-tests and information gains remain untested.
- **Untested:** the effect on an expected count, an N-test or an information gain. The direction, fewer
  expected triggered events, is known.

## Hindsight and limits

Every number was in print before the cutoffs in use. The form, the mixing rule and the polygons were chosen
in 2026, knowing that both earthquakes were Mw 7.8 and that Kahramanmaraş broke several segments at once.
That cannot be undone; this is where it had room to act.

- **The form.** The pull is strongest here. A fault-based model for the East Anatolian fault (Gülerce et al.
  2017) lists median characteristic magnitudes of 6.6 to 7.5 outside the Dead Sea fault, with upper bounds
  0.25 higher. A hard maximum read off that table would sit near or below what occurred in 2023, and a taper
  cannot be embarrassed that way. In its defence, the argument for a taper was published in 2012 about another
  earthquake, and the truncated alternative is declared. How that model combines segments was not established.
- **The mixing rule.** Werner et al. (2009) use one corner, the transform one, for all of California. Read that
  way, Türkiye would have a branching ratio of 0.8768 and `P(M ≥ 7.8)` at 0.62 of the unbounded value, against
  0.8884 and 0.71 here. Mixing by step length makes a 7.8 about 15 % more probable than the published recipe
  does, which is the direction hindsight would push. That recipe is declared as `single-transform-corner`.
- **The polygons.** The Nepal and Türkiye polygons were drawn in September 2026 as a "corridor defined by
  rupture". In a one-off calculation that **cannot be reproduced from this repository**, shifting them by 0.25°
  and 0.5° in each direction left Nepal entirely CCB; for Türkiye the CCB weight ran from 0.42 to 0.56, the
  primary branching ratio from 0.887 to 0.891 and `P(M ≥ 7.8)` from 0.70 to 0.74 of its unbounded value.
- **The source family.** For Nepal a regional number existed before 2015: Parajuli et al. (2010) use a maximum
  of M 8.8. A global class corner was chosen because one rule then covers every region. No pre-2015 regional
  number for the East Anatolian fault was found.
- **How much room there was.** `P(M ≥ 7.8 | M ≥ m0)` under the primary law is 0.71 of its unbounded value for
  Türkiye and 0.90 for Nepal. Across the bounded laws it runs from 0.18 to 0.93 and from 0.56 to 0.95. The
  primary law makes both mainshocks *less* probable than the published baseline does. The alternatives do not
  bound choices they do not span, such as another source family or region outline.

Limits of the evidence:

- **The corners may be high.** Bird, Kreemer & Holt (2010) find their forecast, built on these corners, above
  the CMT record beyond M 7.7, by a factor of two at M 9, and say some corners may be too high or the 32-year
  record too short.
- **Orogens.** All of the Nepal step length, 27 % of Türkiye's and 97 % of California's is flagged as inside
  an orogen, where the paper says its plate model is inaccurate. The CRB, CTF, CCB, OCB and SUB corners come
  from catalogues that include orogens; the event rates exclude them, so the event-weighted law applies
  non-orogen rates to orogens.
- **PB2002 was transcribed, not vendored.** About one hundred step rows were read through a text fetch of a
  mirror whose history lists one commit to that file, on 2014-06-13. Each row's length matches its endpoints
  to 0.13 km, and a second pass over the Nepal and Türkiye rows agreed. A step missed by the search would be
  missing from the lengths. Whether the mirror differs from the original is open. The registry holds only
  nine lengths and three orogen shares derived from it; no file is redistributed.
- **Not opened:** Bird (2003) itself, and the electronic supplement of Bird & Kagan (2004).

## Consequences

- Redrawing a region makes `declare_tail` refuse until the lengths, which are bound to the polygon by hash,
  are recomputed. A region outside the three is refused, not defaulted.
- The aftershock service's bound at 9.0 is not one of the declared laws. `docs/AFTERSHOCK.md` says so.
- The first forecast issued under the primary law will differ from its unbounded twin; both are scored.

## What acceptance needs

1. The original `PB2002_steps.dat`, vendored with `provenance.json`, and the clipping code, so that the
   lengths and the polygon shifts above are computed in the repository. `copy_dated_before` goes if the file
   is byte-identical to the 2003 release.
2. A choice of length or event rate as the primary weight, on the grounds above and before any score.
3. An adapter change behind a default that leaves existing fits and reports untouched:
   - simulated magnitudes: pass `MagnitudeLaw.binned_cdf` to the package's `simulate_catalog_continuation` as
     `mfd_zones`, with `zones_from_latlon`. Build the table at 0.01: magnitudes sit at bin centres, which
     raises `E[exp(α (M − m0))]` by 0.2 % at a width of 0.1 and 0.002 % at 0.01. A test already draws
     through the package's own table sampler;
   - the analytic distribution laid over the expected counts: `MagnitudeLaw.bin_probabilities`;
   - the branching ratio: recompute it under the law and report it beside the stored one.

   *Note, 2026-12-31:* [ADR-0100](0100-tapered-magnitudes-in-the-programs.md) (proposed) does this for calculated forecasts and for the batched
   simulator, off by default. The package's simulator, the first item, is still not connected.
4. One pre-registration fixing the tail law, the cut alignment and the training start together.
5. A decision on where the declaration is stored: a sidecar, or a new version of the forecast contract.

## Alternatives considered

- **Leave the law unbounded.** Rejected as primary because 12 % of the Türkiye branching ratio would come from
  parents above M 9. Kept as the mandatory `none` row.
- **A hard maximum.** Rejected as primary (see The law); kept as one alternative so the difference is measured.
- **A regional maximum from the hazard literature.** Rejected: no source family covers the three regions
  before both cutoffs, and choosing among them is where hindsight has the most room.
- **The largest observed magnitude plus an increment.** Rejected: it reads the regional catalogue, so it moves
  when a large event occurs. That is the leak.
- **Moment conservation**, which Kagan & Jackson (2012) prefer. Not rejected on merit. It needs a regional
  geodetic moment rate and coupled thickness, each with its own date, and is the natural successor.
- **One corner per region, by dominant class.** Rejected: Türkiye's two largest classes are 362 and 303 km, so
  a small change of polygon would flip the corner from 8.46 to 8.01. A mixture is continuous in the polygon.
- **Dating PB2002 by its publication.** Rejected until the original is read; it costs nothing at the cutoffs
  in use.

## Sources opened

All on 2026-12-24.

- Bird, P. & Kagan, Y. Y. (2004), BSSA 94(6), 2380–2399, read in full:
  <https://bemlar.ism.ac.jp/zhuang/Refs/Refs/bird2004bssa.pdf>. Record:
  <https://search.isc.ac/Inventory/10/63831.htm>; month: <https://central.scec.org/node/3563>.
- Bird, P. (2003), G-cubed 4(3), 1027. Date: <https://api.crossref.org/works/10.1029/2001GC000252>. Step file,
  columns, licence and history from a mirror (Open Data Commons Attribution License 1.0; none stated for the
  original files):
  <https://raw.githubusercontent.com/fraxen/tectonicplates/master/original/PB2002_steps.dat.txt>,
  <https://raw.githubusercontent.com/fraxen/tectonicplates/master/original/PB2002_steps_desc.txt>,
  <https://raw.githubusercontent.com/fraxen/tectonicplates/master/README.md>,
  <https://api.github.com/repos/fraxen/tectonicplates/commits?path=original/PB2002_steps.dat.txt>.
- Werner, M. J., Helmstetter, A., Jackson, D. D. & Kagan, Y. Y. (2009), arXiv:0910.4981:
  <https://ar5iv.labs.arxiv.org/html/0910.4981> (first 100 000 characters).
- Kagan, Y. Y. & Jackson, D. D. (2012), arXiv:1112.5217: <https://ar5iv.labs.arxiv.org/html/1112.5217>.
- Bird, P., Kreemer, C. & Holt, W. E. (2010), SRL 81(2), 184–194:
  <https://geodesy.unr.edu/publications/Bird_et_al_2010.pdf>.
- Gülerce, Z. et al. (2017), BSSA 107(5), 2353–2366:
  <https://users.metu.edu.tr/kaymakci/papers/Gulerce-EAFZ.pdf>.
- Parajuli, H. R. et al. (2010), Risk Analysis VII, WIT Press:
  <https://www.witpress.com/Secure/elibrary/papers/RISK10/RISK10035FU1.pdf>.
- CSEP forecast conventions: <https://docs.cseptesting.org/concepts/forecasts.html>.
