# Audit of the published regional Mc values

Research output, not an operational alert. No model was refitted, no forecast was rescored and no
published value was changed. Written by `reports/regional_mc_audit.py` from
`reports/regional-mc-audit.json`; the numbers in tables are filled in from that file.

## Answer

| Published value | Moved by the converted-magnitude defect? | Verdict |
|---|---|---|
| Nepal 4.40 | Barely: +0.04 on average, at most +0.2 | **Usable since 1995 (4.3 to 4.6). Wrong for 1976 to 1994**, where completeness is about 4.7 to 5.2 |
| Türkiye 4.30 | No net shift; up to 0.3 either way when resampled | **Usable since 1995 (4.3 to 4.6). Wrong for 1976 to 1994**, where completeness is about 4.5 to 5.0 |
| California 2.70 | No: nothing near 2.7 is converted | **Not a completeness estimate.** It is the query floor (2.45) plus the +0.2 correction. As a cut it holds from 1985; for 1976 to 1984 it is about 0.2 too low |

The defect is real but is not what is wrong with these numbers. Three other things are:

1. **One number is applied to 1976 onward.** Of the events expected in the 0.3 magnitude units above
   the published Mc, the catalogues for 1976 to 1994 hold 13 % (Nepal) and 11 % (Türkiye).
   The published fits train on those years.
2. **The published values were estimated on data up to 2026-08-01**, past every fit cutoff and
   across the scored period. The value happens to survive for Türkiye and California. For Nepal the
   published method gives 4.5, not 4.4, before 2022-01-01, on a margin of one event
   (242 in bin 4.3, 241 in bin 4.2).
3. **The fits cut at Mc but assume the lowest bin starts at Mc - 0.05**, which biases every published
   beta low. This is separate from Mc and was found while checking it.

## What produced each value

All three are `maximum_curvature` (fullest 0.1 bin of homogenised Mw, plus 0.2) over 1976-01-01 to
2026-08-01. Shares are for events before 2022-01-01. "Converted" means mb or Ms through Scordilis
(2006). California's magnitudes are mostly network ML and Md taken as Mw (ADR-0019), which is an
assumption and not a conversion: 97 % of all and 100 % of the modal bin.

| Published | Reproduced | Events used that postdate 2022-01-01 | Converted: all | in the modal bin | at or above Mc | Converted values written to 0.1 | Earthquakes with no Mw |
|---|---|---|---|---|---|---|---|
| Nepal 4.40 | 4.40 | 449 of 2,131 | 92.3 % | 97.9 % | 91.8 % | 12 % | 491 |
| Türkiye 4.30 | 4.30 | 1,577 of 2,352 | 47.2 % | 59.1 % | 61.0 % | 14 % | 3,505 |
| California 2.70 | 2.70 | 5,443 of 104,024 | 0.6 % | 0.0 % | 1.0 % | 13 % | 2,870 |

- Most Türkiye earthquakes have no Mw at all (ML or Md only), so its Mw distribution shows where an Mw
  was computed as much as what was detected.
- Below Mw 4.0 no converted value can exist, because the relation starts at mb 3.5. Türkiye's fullest
  bin, 4.1, is just above that step, where converted mb join a population of regional Mw.
- Nepal and Türkiye used the rebuilt catalogues. Above Mc and before the cutoff they are the published
  ones: the training slices hash to the published `training_catalog_hash` values. The published
  catalogues themselves are not recoverable, and below Mc the rebuilt ones may differ. California was
  rebuilt for this audit and gives 65,590 events from
  2.65 against 65,544 published.

## Could the defect have moved them?

The defect needs mb or Ms written to 0.1, which is the case ADR-0074 simulated. In these catalogues most mb
come from the ISC to two decimals, so few values sit on the coarse lattice and the effect is small.
"Repaired" shares each record among the bins its rounding cell overlaps after conversion.

| Before 2022-01-01 | As the pipeline does it | Repaired | Defect's shift, resampled | Resamples it moves | Sliding the bin grid: as is | repaired |
|---|---|---|---|---|---|---|
| Nepal | 4.50 | 4.40 | +0.04 [+0.0, +0.2] | 29 % | 4.33 to 4.55 | 4.31 to 4.46 |
| Türkiye | 4.30 | 4.30 | -0.01 [-0.3, +0.3] | 19 % | 4.25 to 4.59 | 4.25 to 4.58 |
| California | 2.70 | 2.70 | +0.00 [+0.0, +0.0] | 0 % | 2.68 to 2.77 | 2.68 to 2.77 |

A value of 4.30 could have been written to one decimal or two. It is read as one decimal only where
most values from the same scale, agency and year are on the 0.1 lattice.

Mean error of maximum curvature as the true threshold moves from mb 4.0 to 4.7, on SYNTHETIC
catalogues (200 per point):

| SYNTHETIC: share written to 0.1 | Events | As is | Repaired | Native mb, converted |
|---|---|---|---|---|
| 100.0 % | 300 | -0.22 to +0.16 | -0.06 to -0.02 | -0.09 to -0.07 |
| 100.0 % | 1,500 | -0.27 to +0.23 | -0.06 to -0.04 | -0.08 to -0.07 |
| 12.5 % | 300 | -0.07 to -0.01 | -0.05 to -0.03 | -0.09 to -0.06 |
| 12.5 % | 1,500 | -0.10 to +0.00 | -0.05 to -0.04 | -0.08 to -0.07 |

The first two rows are the ADR-0074 case. The last two resemble these catalogues.

## Estimators that do not share the defect

Point estimate and 95 % interval, all in Mw. The interval is the wider of two bootstraps (1000
resamples of single events, and of calendar years). It covers sampling only.

| Estimator, events before 2022-01-01 | Nepal | Türkiye | California |
|---|---|---|---|
| maximum curvature, repaired bins | 4.40 [4.30, 4.50] | 4.30 [4.30, 4.80] | 2.70 [2.70, 2.70] |
| goodness of fit, 90 %, repaired bins | 4.10 [4.10, 4.90] (20 % of resamples: none) | 4.40 [4.20, 4.71] | 2.50 [2.50, 2.50] |
| goodness of fit, 95 %, repaired bins | none [4.20, 5.00] (96 % of resamples: none) | 4.60 [4.30, 4.90] (56 % of resamples: none) | 2.50 [2.50, 2.50] |
| b-value stability, repaired bins | 4.80 [4.30, 4.90] (26 % of resamples: none) | 4.60 [4.40, 4.80] (11 % of resamples: none) | 2.70 [2.50, 4.10] |
| maximum curvature, native mb only | 4.34 [4.26, 4.51] | 4.77 [4.17, 4.77] | no mb near 2.7 |
| goodness of fit, 90 %, native mb only | 4.09 [4.09, 5.03] | 4.86 [4.43, 4.94] (12 % of resamples: none) | no mb near 2.7 |
| goodness of fit, 95 %, native mb only | 4.94 [4.17, 5.11] (61 % of resamples: none) | 4.94 [4.60, 4.94] (79 % of resamples: none) | no mb near 2.7 |
| b-value stability, native mb only | none [4.17, 5.03] (85 % of resamples: none) | none (100 % of resamples: none) | no mb near 2.7 |
| agreement with b-positive, native mb | 4.86 [4.68, 4.94] | 4.60 [4.51, 4.77] | 3.30 [3.20, 3.40] (ML and Md) |
| maximum curvature, native Mw only | 4.20 [3.40, 5.50] | 3.50 [3.50, 4.80] | 3.70 [3.70, 3.90] |

- The estimators disagree by more than their intervals. That is what a mixture of eras looks like, and
  the next section separates them.
- Goodness of fit at 90 % is lenient, and at 95 % it often finds nothing. An independent comparison
  (Wang and others, 2025) reports that most catalogue methods underestimate Mc when it is high.
- b-positive estimates b, not Mc. The row gives the lowest cut whose ordinary b agrees with it at
  95 %; that pairing is ours. California's row differences a mixture of ML and Md, so it is weak.

## Completeness changed, and the published value did not

"Recorded / expected" compares events in the 0.3 units from the published Mc with what those above
imply under b = 1. A steeper law gives values above 1, as in Nepal since 1995. The split years were
chosen after seeing four finer epochs, so this is exploratory; the JSON has all four. For Nepal since
1995 b-positive points higher (4.6), but its interval includes 4.4.

| Era | Events with Mw | Recorded / expected just above published Mc | Lowest cut where that reaches 1 | Maximum curvature, repaired | b-value stability | Maximum curvature, native mb | Agreement with b-positive, native mb |
|---|---|---|---|---|---|---|---|
| Nepal 1976 to 1994 | 159 | 0.13 [0.08, 0.21] | 4.8 | 5.20 [5.10, 5.20] | none [4.80, 4.80] (100 % of resamples: none) | 5.11 [5.03, 5.20] | 4.68 [4.60, 4.86] |
| Nepal 1995 to 2021 | 1,523 | 1.46 [1.25, 1.69] | 4.4 | 4.40 [4.30, 4.50] | 4.30 [4.20, 4.60] (18 % of resamples: none) | 4.34 [4.26, 4.51] | 4.60 [4.26, 5.03] |
| Türkiye 1976 to 1994 | 133 | 0.11 [0.06, 0.19] | 4.6 | 5.00 [4.80, 5.10] | none (100 % of resamples: none) | 4.86 [4.77, 5.11] | 4.51 [4.43, 4.68] |
| Türkiye 1995 to 2021 | 642 | 1.09 [0.87, 1.37] | 4.3 | 4.30 [4.20, 4.60] | 4.30 [4.10, 4.40] | 4.26 [4.17, 4.60] | 4.17 [4.09, 4.34] |
| California 1976 to 1984 | 17,739 | 0.69 [0.66, 0.71] | 2.9 | 2.70 [2.70, 2.70] | 4.10 [2.90, 5.00] |  |  |
| California 1985 to 2021 | 80,842 | 1.08 [1.06, 1.10] | 2.7 | 2.70 [2.70, 2.70] | 2.50 [2.50, 3.80] |  |  |

Nepal's target threshold, 4.7, is also incomplete before 1995: 0.61 [0.43, 0.85] of the
events expected from 4.7 to 5.0. No scored window falls in those years.

**California.** The query stops at 2.45, and the fullest bin is the lowest one. ComCat counts below
that floor, for the enclosing box, show where the distribution really turns over:

| ComCat, California box | Fullest bin | Slope 2.0-2.5 | 2.5-3.0 | 3.0-3.5 |
|---|---|---|---|---|
| 1976 to 1984 | 1.5 | 0.61 ± 0.02 | 0.78 ± 0.03 | 1.07 ± 0.04 |
| 1985 to 1994 | 0.9 | 0.75 ± 0.01 | 0.94 ± 0.02 | 1.20 ± 0.04 |
| 1995 to 2004 | 1.2 | 0.91 ± 0.01 | 0.99 ± 0.03 | 1.07 ± 0.05 |
| 2005 to 2021 | 0.9 | 0.76 ± 0.01 | 0.87 ± 0.02 | 0.87 ± 0.04 |

The fullest bin is far lower than 2.5, but the slope flattens well above it, so 2.7 must not be
lowered on the strength of the mode. The 2.5 to 3.0 slope for 1976 to 1984 is the shortfall behind the
verdict.

## With only the data before each cutoff

Maximum curvature / repaired / b-value stability:

| Fit or refit cutoff | Nepal | Türkiye | California |
|---|---|---|---|
| 2022-01-01 | 4.5 / 4.4 / 4.8 | 4.3 / 4.3 / 4.6 | 2.7 / 2.7 / 2.7 |
| 2023-01-01 | 4.4 / 4.4 / 4.8 | 4.3 / 4.3 / 4.7 | 2.7 / 2.7 / 2.7 |
| 2024-01-01 | 4.4 / 4.3 / 4.8 | 4.3 / 4.3 / 4.6 | 2.7 / 2.7 / 2.6 |
| 2025-01-01 | 4.4 / 4.3 / 4.8 | 4.3 / 4.3 / 4.6 | 2.7 / 2.7 / 2.6 |
| 2026-01-01 | 4.4 / 4.4 / 4.7 | 4.3 / 4.3 / 4.6 | 2.7 / 2.7 / 2.6 |

ADR-0019 set the target thresholds equal to the b-value-stability Mc (Nepal 4.7, Türkiye 4.6), also on
the full window. Before 2022-01-01 the same rule gives 4.8 and 4.6.

## A second defect: the cut and the law disagree

`Catalog.at_least(mc)` keeps `mw >= mc`. The `etas` package then estimates beta, and the forecast
draws magnitudes, as if the lowest bin began at `mc - 0.05`. With magnitudes written to 0.1 the two
agree. With two decimals the lower half of the first bin is missing, and beta comes out low.

| Fit | Published beta | Reproduced here | Published b | b from the bin edge | Events | Branching ratio, all else fixed |
|---|---|---|---|---|---|---|
| Nepal | 2.3549 | 2.3549 | 1.02 | 1.14 ± 0.04 | 761 → 855 | 0.69 → 0.61 |
| Türkiye | 2.0895 | 2.0895 | 0.91 | 0.96 ± 0.05 | 389 → 412 | 1.04 → 0.88 |
| California | 2.1374 | 2.1537 | 0.93 | 1.02 ± 0.00 | 55,804 → 60,912 | 0.95 → 0.90 |

Nepal and Türkiye are reproduced to every published digit, on the published event counts. California
is not (3 % more events here; the cause was not traced). The last column rescales the published
branching ratio by beta / (beta - alpha) with every other parameter held fixed. **It is arithmetic,
not a refit**, and a refit would move the other parameters too.

## Which published results depend on this, and which way they would move

Directions only. Nothing was rescored. The table applies each magnitude law to its own training
window, starting where the forecast starts it, at Mc - 0.05:

| Training window | Events | b | At target: law / recorded | Ratio | Recorded at target per year | M ≥ 6 per year, by the law |
|---|---|---|---|---|---|---|
| Nepal, as published | 761 | 1.02 ± 0.04 | 334 / 370 | 0.90 | 8.5 | 0.36 |
| Nepal, cut aligned | 855 | 1.14 ± 0.04 | 341 / 370 | 0.92 | 8.5 | 0.26 |
| Nepal, cut aligned, from 1995 | 710 | 1.32 ± 0.05 | 245 / 247 | 0.99 | 9.2 | 0.17 |
| Türkiye, as published | 389 | 0.91 ± 0.05 | 187 / 220 | 0.85 | 5.0 | 0.23 |
| Türkiye, cut aligned | 412 | 0.96 ± 0.05 | 191 / 220 | 0.87 | 5.0 | 0.20 |
| Türkiye, cut aligned, from 1995 | 298 | 1.07 ± 0.06 | 126 / 124 | 1.01 | 4.6 | 0.15 |
| California, as published | 55,804 | 0.94 ± 0.01 | 3,394 / 3,020 | 1.12 | 68.6 | 0.93 |
| California, cut aligned | 60,912 | 1.02 ± 0.01 | 2,912 / 3,020 | 0.96 | 68.6 | 0.55 |
| California, cut aligned, from 1985 | 50,505 | 1.04 ± 0.01 | 2,241 / 2,441 | 0.92 | 66.0 | 0.45 |

With the cut aligned and the early years left out, the law and the record agree at the target for Nepal
and Türkiye. That is a consistency check, not independent evidence: the split year was chosen on much
the same counts.

| Result | Uses | Direction |
|---|---|---|
| ETAS fits (`docs/ETAS_BASELINE.md`) | all three Mc | Aligning the cut: b up, branching ratio down. Correcting the early years as well: background rate up for Nepal and Türkiye, where about 119 and 103 events are missing just above Mc in 1976 to 1994 (b = 1) |
| CSEP schedules (`docs/BASELINE_RESULTS.md`) | those fits | Expected counts at the target: up for Nepal and Türkiye, down for California. By the law alone, per year: 7.7 to 9.1, 4.3 to 4.7, and 77 to 66 (California: cut aligned only). The effect on pass rates is unknown |
| Challengers and gains over ETAS (`reports/CHALLENGER_EVALUATION.md`, model cards) | the same Mc, the same baseline | **Unknown sign.** Model and baseline both move |
| Aftershock service (`docs/AFTERSHOCK.md`) | Mc, and b fixed at 1.138 and 1.026 | **Unknown sign overall.** Using earlier data only lowers b, which raises the probability of large aftershocks |
| Nepal event-based loss (`docs/RISK.md`) | the Nepal fit, and b = 1.138 | Event rate up. The b used there already equals the bin-edge value, so its size law would change little |

These follow from the magnitude law and the event counts with the rest of the model held still. A
refit would also move the triggering parameters, and could offset them.

**The aftershock validation used b from the future.** Its b comes from a catalogue that contains the
sequences being forecast. From earlier events only, at the published Mc:

- Gorkha 2015: b = 1.02 ± 0.04, against 1.138 used
  (1.09 at that date's own Mc of 4.5).
- Kahramanmaras 2023: b = 0.94 ± 0.04, against 1.026 used.

These earlier values are themselves lowered by the incomplete decades, so they show that the input
changes, not what it should be.

## Proposed changes, none applied

1. **Repair the estimator.** Give `maximum_curvature` an optional half-width per magnitude and share
   each count among the bins its cell overlaps. `spread_matrix` in the script is that code. It costs a
   few lines, leaves unconverted 0.1 data unchanged, and handles mixed scales, which estimating in
   native mb does not. Record each magnitude's rounding step when it is ingested instead of inferring it.
2. **Refuse to report the query.** Return no estimate, with a reason, when the fullest bin is the
   lowest one the query or the conversion can fill.
3. **Estimate Mc, b and the target threshold on `[start, cutoff)`**, and store the window that was used.
   `_resolve_mc` should refuse a completeness window that ends after the fit cutoff.
4. **Use completeness by era**, or start training in 1995 for Nepal and Türkiye. A start date
   must be fixed before any scoring. This audit saw only data before the cutoff, but it did see it.
5. **Align the cut**: keep `mw >= mc - delta_m / 2` in the training slice and the forecast history.

Items 3 to 5 change published fits, so they need an ADR and a new pre-registered run.

## Limits

- The era result assumes the Gutenberg-Richter law holds just above Mc. A real bend in the size
  distribution would look the same. Two regions changing together in the same years makes a
  recording change the likelier reading, but it is an inference.
- Only 159 Nepal and 133 Türkiye events with Mw fall before 1995, so the early Mc is known only to a
  few tenths.
- Completeness in space, and just after large earthquakes, was not examined.
- The Scordilis relation was taken as given. Its scatter is in no interval.

## Sources opened

- ADR-0074 and its test, branch `feat/completeness-field-estimator`: the defect.
- Wang, Li, Feng and Sornette (2025), <https://arxiv.org/abs/2502.17838>: definitions of the
  goodness-of-fit and stability methods, and their comparison.
- Lippiello and Petrillo, <https://arxiv.org/abs/2306.09574>: b-positive, equations 15 and 20.
- Stallone and Spassiani, <https://arxiv.org/abs/2512.13599> (abstract page): spreading binned magnitudes
  uniformly leaves a detectable residue in exponentiality tests. The repair here spreads uniformly;
  that is adequate for finding a mode, not for such a test.
- Not read: Scordilis (2006), Wiemer and Wyss (2000), Woessner and Wiemer (2005), van der Elst (2021).
  Formulas from them are as restated in the sources above or in this repository.

## Reproduce

```sh
uv run python reports/regional_mc_audit.py build-california --raw RAW --out CALIFORNIA   # network
uv run python reports/regional_mc_audit.py measure --nepal data/catalogs/nepal-himalaya \
    --turkiye data/catalogs/turkiye-eaf --california CALIFORNIA --raw RAW
uv run python reports/regional_mc_audit.py render
```

Seed 20220101. Input checksums are in the JSON. The catalogues are not in git, so a fresh clone has to
build them first, and live sources may have changed.
