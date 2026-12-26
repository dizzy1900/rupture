# DRAFT, UNREGISTERED: pass marks for the repaired ETAS baseline and its exploratory comparison

This is not a pre-registration. It is committed before the first refit so that the history shows
the rule and the marks came first (ADR-0084). It cannot be scored by the `validate-prereg` gate,
which ignores names starting with `_`.

It is weaker than a registration in ways that cannot be repaired. The people who wrote it had read
the audit of these catalogues, and had tabulated their magnitude counts before 2022. The windows
of 2015-2021 are old data. Results are descriptions of those windows.

## The rule and what fixed it

`era-aligned-v1`, `src/rupture/pipelines/baseline_recipe.py`. It is a port of a scratch file with
sha256 `d0d128020cf0d8f173496560cbba60aa26108a5fa433220e3d903b5c6085a5ef`, frozen at
2026-12-25T00:17:37Z and run on the real catalogues once, after that. The port was checked against
that file on 730 SYNTHETIC catalogues and on both real slices at both cutoffs: no difference.

The likelihood-ratio limit was moved once, from 9.0 to 7.0, on SYNTHETIC no-step catalogues, before
any real run. Nothing was changed after the real run, including where its answer is uncomfortable.

## Fits

Three switches: **E** targets start at T0; **V** Mc is estimated before the cutoff; **A** the cut
is the edge of the magnitude law. Eight cells per region and cutoff, plus the repaired cell with
Mc + 0.1 and + 0.2. Cutoffs 2015-01-01 and 2022-01-01. Regions Nepal and Türkiye. The 2022 fits are
read for their parameters only; no forecast is issued from them.

The rule had already been run when this was written, so the inputs of each cell are known:

| Region, cutoff | `---` | V only | E only | E and V |
|---|---|---|---|---|
| Nepal 2015 | Mc 4.4, all years | 4.5, all years | 4.4 from 1995 | 4.5 from 1994 |
| Nepal 2022 | 4.4, all years | 4.5, all years | 4.4 from 1995 | 4.4 from 1995 |
| Türkiye 2015 | 4.3, all years | 4.6, all years | 4.3 from 1996 | 4.6, all years |
| Türkiye 2022 | 4.3, all years | 4.3, all years | 4.3 from 1996 | 4.3 from 1996 |

## Marks

| Mark | Threshold |
|---|---|
| A1 no step (SYNTHETIC) | a split accepted in at most 8 % of 400 catalogues in every bed, seed 20261224 |
| A2 step with early low-band ratio at most 0.2, at least 6 events a year (SYNTHETIC) | found in at least 90 %; T0 three or more years early in at most 8 %, late in at most 6 % |
| A3 b on the step beds without a burst (SYNTHETIC) | repaired: mean error within 0.03; control: published recipe at -0.08 or lower |
| A4 declared failures (SYNTHETIC) | step 5 years before the cutoff: T0 at cutoff - 10 years in at least 80 %; mild second step: T0 at the first step in at least 75 % |
| A5 leakage | editing, adding or deleting events at or after the cutoff changes no byte of the recipe |
| B1 counts | the package's target and source counts equal the recipe's own, exactly |
| B2 beta | the package's beta equals an independent Tinti-Mulargia estimate to 1e-9 |
| B3 edges | training cut, history cut and law edge equal Mc - 0.05 to 1e-9 |
| B5 old recipe | the `---` fits at 2022-01-01 give the published parameter and training-slice hashes |
| C1 convergence | EM change below 0.001 within 200 iterations; a resumed fit matches to 1e-6 |
| C2 bounds | no parameter at a bound, all finite |
| C3 plausibility | every parameter inside the bands of `validation/etas.py`; each one outside is named |
| C4 stationarity | branching ratio in (0, 1) and a - rho gamma < beta |
| C5 stability | share of 300 within-era year resamples that give the adopted Mc and T0. Below 60 % on either, the Mc + 0.1 and + 0.2 arms appear beside every number from that fit |
| D0 to D7 recovery (SYNTHETIC) | below |
| E1 spent period | every scored window ends by 2022-01-01; no event from then on is loaded |
| E2 simulation noise | five seeds; a difference under twice the between-seed standard deviation is "not resolved" |
| E3 attribution | the three averaged shares sum to the whole difference to 1e-9 |
| E4 no verdict | no T-test, W-test, bootstrap interval or Poisson N-test in the output |

A1 to A4 were fixed after the SYNTHETIC runs they describe, so they are regression marks, not
predictions. They were rerun with the port before this file was committed; every rate matches the
earlier runs. **A1, A2 and A3 pass. A4 fails on both parts**: T0 lands exactly ten years before
the cutoff in 64 % and 66 % of catalogues, not 80 %, and at the first of two steps in 67 % and
68 %, not 75 %. The mark misread the earlier runs, which give the same numbers. It stays as
written and counts as failed. What it was meant to declare still holds: with a step five years
before the cutoff the rule admits incomplete years in 86 % and 89 % of catalogues.

The D marks were fixed with no pilot fit. The beds' rates were set from counts alone, on other
random seeds.

**Recovery bed (SYNTHETIC)**, `src/rupture/pipelines/repaired_recovery.py`. Two beds, 16 catalogues
each. Three fits per catalogue: oracle, repaired, published. Marks are on medians over the 16.

| Mark | Threshold |
|---|---|
| D0 | median target count within 20 % of the imitated fit's; early low-band ratio in [0.10, 0.20] |
| D1 b | repaired within 0.03 of the truth |
| D2 branching ratio | repaired - oracle within 0.05 |
| D3 background rate, 0.3 above the true edge | repaired / oracle within [0.85, 1.15] |
| D4 productivity exponent | repaired - oracle within 0.20 |
| D5 positive control | the published recipe must fail D1; otherwise the bed certifies nothing |
| D6 oracle | branching ratio within 0.10 of the truth and b within 0.03; otherwise the package cannot be validated at this sample size and the real fits are labelled so |
| D7 convergence | at least 14 of 16 repaired fits converge with no parameter at a bound |

## The comparison

- Fits at 2015-01-01, no refit. 85 consecutive 30-day windows from then; the last ends 2021-12-25.
- Targets, the same for every fit: magnitude at least 4.75 in Nepal and 4.65 in Türkiye. A second
  table uses the published 4.7 and 4.6.
- Magnitude tail: none, and a hard upper bin of 8.5 (Nepal) and 8.0 (Türkiye). Both always shown.
- Published and repaired corners: 5 seeds, both tails. The other six cells: one seed, bounded tail,
  for the attribution.
- 500 continuations per forecast and seed, so 2,500 for each corner under each tail.
- Score: the joint Poisson log-likelihood on the cell-by-magnitude grid, per window, with its
  count, space and magnitude parts.
- Reported: the difference repaired - published, in total, per window and per target event; the
  largest one and three windows; each sequence block (the window of an M >= 6 event and the five
  after it) with what remains without it; the spread between seeds.
- Wording: "on these 85 windows, K sequence blocks".

If the repaired recipe scores worse, that is the result. The reason to repair is correctness.

## Where this departs from the design it implements

1. **The bounded tail is a number, not ADR-0080's law.** That record is still proposed and its
   review found major faults in it. 8.5 and 8.0 are the bins nearest the corner magnitudes Bird &
   Kagan (2004) give for continental convergent boundaries and transforms, a source older than
   either cutoff. A corner used as a cut-off is cruder than a taper.
2. **The recovery beds imitate Nepal at 2015 and Türkiye at 2022**, the scored fit and the one
   whose branching ratio is in question.
3. **"Within 20 % of the target count" is a mark on the median**, not a filter on catalogues.
   Rejecting catalogues by their count would bias the branching ratio.
4. **The bed adds events below Mc in declared proportions**, because the rule needs a histogram that
   peaks below Mc. They trigger nothing. The rule's own error in Mc is what A1 to A4 measure.
5. **Two of the package's steps are computed on arrays** (`etas_objective.py`): the EM
   optimisation (same function, same optimiser) and the background probabilities at issuance. On
   two small fits of the committed California slice the first moved no parameter by more than
   1.7e-4, where the EM stops at a change of 1e-3, and took about a sixth of the time. It
   changes last digits, so the `---` fits use the package's own step. 500 continuations a seed
   instead of the 1,000 usual here, for the same reason: about 4,400 forecasts on a shared laptop.
6. **The era test is also run in the arms** at the raised Mc, so an arm can move T0.
7. The scratch rule, on a sixth round without agreement, returned the last Mc with the T0 of the
   round before. The port recomputes T0. No catalogue tried reached that case.

## Added after the fits and before any score

Mark C5 failed for the scored Türkiye fit, so its Mc + 0.1 arm is issued too, with one seed and the
bounded tail. The Mc + 0.2 arm is not: its magnitude law starts at 4.75, above the lowest target
of 4.65, so it says nothing about part of what is scored. The repaired Türkiye fit also fails C2
(`a` at its lower bound). It is scored anyway, as the recipe produced it.

## Added after the scores

Two diagnostics, neither of which replaces a declared number: the same difference scored on the
average of the five seeds' rates, and the background map of the first Gorkha window with and without
the years before T0. Results are in `docs/ETAS_BASELINE_REPAIRED.md`.

## Added after an independent review

The marks above are unchanged. Three results are to be read differently.

- **C4** passes for every repaired fit, but only at the stored taper time, which the events do not fix.
  It is not evidence of stationarity.
- **E1** says no event from 2022 on is loaded. The catalogue file is read whole and those rows are
  dropped before any computation. None reaches a choice, a fit or a score.
- The repaired Türkiye 2015 fit still trains on an incomplete early era. The rule missed it.

Two files were added, neither a mark: `taper-profile.json` and `rule-sensitivity.json`.
