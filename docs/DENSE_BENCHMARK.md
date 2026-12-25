# Dense benchmarks for ETAS-I: what EarthquakeNPP holds and where it can discriminate

Roadmap track T5 asks for gains over **ETAS-I**, not ETAS. This document records which public
catalogues could carry that comparison. **No model has been fitted or scored on any of them.**
Apart from the published split counts and file sizes, every number below is computed from
development periods (auxiliary, training, validation); no test-period event was read into an
analysis. Adapter and split policy:
[ADR-0075](adr/0075-earthquakenpp-adapter-and-split-policy.md).

Sources opened on 2026-12-24: the [EarthquakeNPP repository](https://github.com/ss15859/EarthquakeNPP)
at commit `26d18048` (README, `Datasets/*/README.md`, `Experiments/ETAS/config/`, job logs, the
CSV files); Stockman, Lawson & Werner, arXiv:2410.08226v3 (Tables 1, 3, 5, appendices A, B and D);
and the licence pages named in section 2.

**Short answer.**

- **Independent windows.** Counted the way Türkiye's schedule is (Kish over all target events,
  30-day windows), ComCat_25 carries 134 effective windows of 317 in training and validation and
  SCEDC_25 54 of 354, against 1.8 of 55 for Türkiye. Validation alone gives 59 and 13 of 110. Test
  periods: untested.
- **Where the correction bites is much narrower.** In seven of the ten datasets the declared Mc(t)
  law removes 2 to 6 % of development events, and those removed events are worth only 2 to 6
  effective windows per dataset, so few sequences inform the correction (section 4).
- **The law is not what the catalogues record.** In training and validation, an event below the
  curve is recorded about 0.3 to 0.5 times as often as one above it on ComCat_25 and SCEDC, and 0.7
  to 0.96 times as often on WHITE_06 and SanJac_10. The range within each pair comes from two
  choices of b (section 3).

## 1. The datasets

| Dataset | Origin | Region | Mc | Auxiliary / training / validation / testing / end | Published train / test | Rows in file (size) |
|---|---|---|---|---|---|---|
| ComCat_25 | USGS ComCat | California (RELM/CSEP region) | 2.5 | 1971 / 1981 / 1998 / 2007 / 2020-01-17 | 79,037 / 23,059 | 92,263 (8.8 MB) |
| SCEDC_20, _25, _30 | SCSN catalogue from SCEDC | Southern California | 2.0, 2.5, 3.0 | 1981 / 1985 / 2005 / 2014 / 2020 | 128,265 / 14,351; 43,221 / 5,466; 12,426 / 2,065 | 130,424, one file (12.3 MB) |
| SanJac_10 | QTM template-matched (Ross et al. 2019) | San Jacinto fault zone | 1.0 | 2008 / 2009 / 2014 / 2016 / 2018 | 18,664 / 4,837 | 21,291 (2.0 MB) |
| SaltonSea_10 | QTM | Salton Sea | 1.0 | 2008 / 2009 / 2014 / 2016 / 2018 | 44,042 / 4,393 | 45,570 (4.4 MB) |
| WHITE_06 | Mendeley Data 7ywkdx7c62 v1 (2008–2021) | part of San Jacinto | 0.6 | 2008 / 2009 / 2014 / 2017 / 2021 | 38,556 / 26,914 | 58,636 (5.5 MB) |
| synthetic_California_25 | **simulated** with `etas` from ComCat parameters | California | 2.5 | as ComCat_25 | 117,550 / 43,327 | 90,862 (10.5 MB) |
| synthetic_incomplete_California_25 | the same, events removed | California | 2.5 | as ComCat_25 | 115,115 / 42,932 | 89,744 (10.4 MB) |
| Japan_Deprecated | USGS ComCat | Japan box | 2.5 | 1990 / 1992 / 2007 / 2011 / 2020 | 22,213 / 15,368 | 37,581 (3.2 MB) |

Dates are 1 January 00:00 UTC unless shown. Mc is the value in the benchmark's ETAS config.
Rupture names the two simulated sets `synthetic_*`; upstream calls them
`synthetic_California_25` and `incomplete_California_25`.

**Magnitude type.** No file has a magnitude-type column. The benchmark's README writes "Mw" for
several of them. That is not supportable for SCEDC: joined to the raw SCSN files shipped in the
same repository, the 1985–2013 rows at M≥2.0 carry codes `c` 54,436, `l` 44,107, `h` 4,789,
`n` 1,320, `w` 135, `d` 116, `b` 12, `s` 2. No page defining the codes was readable (SCEDC's
format help returned HTTP 403); SCEDC's change history says Ml is usually preferred below 3.5 and
Mw above. For WHITE, upstream's `Datasets/WHITE/README.md` (lines 57–58) repairs swapped column
headers in the origin file with `rename(columns={'time': 'magnitude', 'Ml': 'time'})`: the origin
header labels the magnitude field `Ml`, not Mw. That is read from upstream's fix; the raw file was
not opened. For QTM no type is stated in anything read. The adapter records `other` for every
dataset and leaves `mw` null.

### Things that differ from what the documentation says

1. **Published counts mostly do not reconcile.** Counting the rows before testing start that pass
   the magnitude cut, SCEDC_25 (43,221), SCEDC_30 (12,426) and Japan (22,213) match exactly. The
   others do not: ComCat 70,374 against 79,037; SCEDC_20 117,290 against 128,265; SanJac 16,891
   against 18,664; SaltonSea 41,466 against 44,042; WHITE 34,556 against 38,556; synthetic complete
   56,916 against 117,550; synthetic incomplete 56,266 against 115,115. For every one of these
   seven, ComCat_25 included, published train plus test also exceeds the rows in the whole file.
   The cause is unknown. Upstream regenerated five catalogue files on 2026-01-30, but the earlier
   versions that were counted (ComCat, SCEDC, SanJac, WHITE) differ by at most four rows, so that
   does not explain it. Not raised with the authors.
2. **SCEDC includes quarry blasts.** 5,147 of 104,911 matched rows (4.9 %) from 1985–2013 are
   typed `qb` in the raw SCSN files (4 more are ambiguous). At recorded M≥2.5 it is 623 rows,
   at M≥3.0, 34. A man-made, daytime source is in the SCEDC_20 training data.
3. **Coordinates are jittered** by up to 0.0025° where epicentres coincide (seeded, upstream
   notebooks).
4. The repository README gives Mc 1.0 for the synthetic sets; the configs and the paper say 2.5.
5. The WHITE Mendeley record is a 2008–2021 catalogue built with a modified version of the White
   et al. (2019) procedure, not the 2019 paper's catalogue.

## 2. Licences of the data

The repository is MIT, worded for "this software and associated documentation files", and pulls
in NSTPP under CC BY-NC 4.0 as a submodule. That is not a grant over the underlying data.

| Data | Statement, and where it is | Bytes committed |
|---|---|---|
| ComCat (and Japan) | "considered to be in the U.S. Public Domain" for USGS-authored or produced data, [usgs.gov copyrights and credits](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits). ComCat also carries contributing networks' solutions, which that sentence does not separately cover, and for which no redistribution grant was found (see below) | none |
| SCEDC | a "non-exclusive, royalty free, non-transferable, worldwide right and license to use, reproduce" and publicly display SCSN public data, [AWS Open Data registry](https://registry.opendata.aws/southern-california-earthquakes/). No redistribution or derivative grant. SCEDC's [citation page](https://scedc.caltech.edu/about/citation.html) states no licence, and `SCEDC/SCEDC-catalogs` has no licence file | none |
| QTM | **none found.** The [SCEDC QTM page](https://scedc.caltech.edu/data/qtm-catalog.html) asks for citation only. The benchmark applies the SCSN statement above to it; that page does not | none |
| WHITE | Creative Commons Attribution 4.0 International, [DataCite record for 10.17632/7ywkdx7c62.1](https://api.datacite.org/dois/10.17632/7ywkdx7c62.1) | 400-row slice |
| synthetic sets | **none found** for the data. The benchmark cites the MIT licence of `lmizrahi/etas`, which covers the generator | none |

**Why no ComCat row is committed.** A 300-row ComCat_25 slice was cut for the tests: 300 consecutive
rows from the 1992 Landers mainshock. 288 of them have the same origin time and magnitude as rows of
the SCEDC file, for which the table above finds no redistribution grant, so the slice is not
published. Its sha256, count and query are in
[`data/raw/earthquakenpp/manifest.json`](../data/raw/earthquakenpp/manifest.json).

**Getting the files.** `rupture catalog fetch-earthquakenpp ComCat_25` (or another dataset of section
1, such as `SCEDC_25`, or `all`) prints the source, size and terms, downloads the file at the pinned
commit into the git-ignored `data/raw/earthquakenpp/`, and refuses it if its sha256 is not the
recorded one. For ComCat_25 it also cuts the 300 rows again and compares them with the recorded
digest. All ten datasets are eight files, about 57 MB. The files are for local use: do not commit
them.

## 3. Where ETAS-I and ETAS can differ

Law: Helmstetter et al. (2006), `Mc(t) = M − 4.5 − 0.75 log10(t days)`, as declared in
`rupture.domain.completeness` (ADR-0066; the paper itself was not reopened for this document).
"Removed" is the share of target events that the ETAS-I adapter's cut drops and plain ETAS keeps.
Full definitions are in `rupture.pipelines.baseline_discrimination`; full output, with episode,
sequence and window counts under every rule, in
[`evidence/dense_benchmark_discrimination.json`](evidence/dense_benchmark_discrimination.json).
That file holds aggregates only and was computed from the pinned files, which are not in this
repository. To reproduce it:

```bash
rupture catalog fetch-earthquakenpp all
python -m rupture.pipelines.baseline_discrimination --local-root data/raw/earthquakenpp \
    --out docs/evidence/dense_benchmark_discrimination.json
```

Targets in **training + validation**:

| Dataset | Events | Hours with Mc(t) raised | Events inside | Removed |
|---|---|---|---|---|
| ComCat_25 | 55,442 | 302 | 7.0 % | 2.6 % |
| SCEDC_20 | 104,917 | 848 | 13.3 % | 4.7 % |
| SCEDC_25 | 38,433 | 184 | 9.1 % | 3.5 % |
| SCEDC_30 | 11,154 | 40 | 6.7 % | 2.4 % |
| SanJac_10 | 15,219 | 33 | 3.4 % | 2.1 % |
| SaltonSea_10 | 39,322 | 139 | 14.0 % | 6.2 % |
| WHITE_06 | 32,360 | 189 | 5.4 % | 3.1 % |
| synthetic_California_25 (**synthetic**) | 43,643 | 85 | 0.4 % | 0.2 % |
| synthetic_incomplete (**synthetic**) | 43,142 | 85 | 0.1 % | 0.1 % |
| Japan_Deprecated | 21,206 | 5,498 | 13.9 % | 0.2 % |

Targets in **validation only**, the nearest thing to an unseen period:

| Dataset | Events | Hours raised | Removed | Episodes ≥ 1 h | Independent M≥6 sequences |
|---|---|---|---|---|---|
| ComCat_25 | 14,741 | 48 | 1.8 % | 3 | 2 |
| SCEDC_20 | 23,484 | 233 | 7.4 % | 3 | 1 |
| SCEDC_25 | 10,017 | 51 | 4.7 % | 1 | 1 |
| SCEDC_30 | 3,456 | 11 | 2.9 % | 1 | 1 |
| SanJac_10 | 3,449 | 2 | 0.1 % | 0 | 0 |
| SaltonSea_10 | 2,683 | 2 | 0.3 % | 0 | 0 |
| WHITE_06 | 13,812 | 114 | 4.5 % | 2 | 0 |

### How much is recorded below the curve

**Retention** `r` is how often an event below Mc(t) is recorded, relative to one at or above it:
0, nothing below the curve is recorded; 1, no censoring is visible. It is the maximum-likelihood
value from `q = r p / (1 − p + r p)`, the chance that a recorded event lies below the curve, where
`p` is the Gutenberg-Richter share of magnitudes under that event's Mc(t). Brackets are 95 %
profile-likelihood intervals. Read them with four limits:

- **It depends on b, and b is not settled.** It is given twice: with b fitted to events while Mc(t)
  is at background, and with b fitted to how far events in raised times exceed their own Mc(t). The
  second b is lower in most rows. That could be a b-value that differs inside sequences, or events
  missing above the curve as well; this analysis cannot separate them.
- It is relative. If events are also lost above the curve, the absolute share recorded below it is
  lower than printed.
- It assumes one `r` at every depth below the curve.
- The intervals treat events as independent and leave out the uncertainty in b, so they are too
  narrow.

An earlier version of this table, in this branch's history, printed the count below the curve over
`Σp` and called it "recovery". That reads `r / (1 − p + r p)`, which is close to 1 whenever `p` is,
and overstated what is recorded. It is withdrawn.

Training + validation:

| Dataset | Below curve / events with raised Mc(t) | b (quiet) | Retention | b (above curve) | Retention |
|---|---|---|---|---|---|
| ComCat_25 | 1,459 of 3,861 | 1.06 | 0.39 [0.36, 0.42] | 0.91 | 0.51 [0.47, 0.55] |
| SCEDC_20 | 4,957 of 13,990 | 1.07 | 0.31 [0.30, 0.33] | 0.96 | 0.38 [0.36, 0.40] |
| SCEDC_25 | 1,376 of 3,504 | 1.11 | 0.34 [0.31, 0.37] | 0.94 | 0.45 [0.42, 0.49] |
| SCEDC_30 | 264 of 750 | 1.06 | 0.32 [0.27, 0.38] | 0.89 | 0.43 [0.36, 0.51] |
| SanJac_10 | 317 of 515 | 1.09 | 0.73 [0.58, 0.91] | 0.92 | 0.96 [0.78, 1.20] |
| SaltonSea_10 | 2,454 of 5,520 | 0.88 | 0.50 [0.46, 0.53] | 0.65 | 0.81 [0.76, 0.86] |
| WHITE_06 | 1,004 of 1,740 | 0.95 | 0.69 [0.61, 0.78] | 0.82 | 0.88 [0.79, 0.99] |
| synthetic_California_25 (**synthetic**) | 103 of 171 | 1.04 | 0.97 [0.67, 1.39] | 1.09 | 0.90 [0.62, 1.29] |
| synthetic_incomplete (**synthetic**) | 28 of 60 | 1.04 | 0.71 [0.40, 1.28] | 1.07 | 0.68 [0.38, 1.22] |
| Japan_Deprecated (not interpretable) | 42 of 2,955 | 0.23 | 0.03 [0.02, 0.04] | 0.30 | 0.02 [0.01, 0.03] |

Validation only:

| Dataset | Below curve / events with raised Mc(t) | b (quiet) | Retention | b (above curve) | Retention |
|---|---|---|---|---|---|
| ComCat_25 | 269 of 765 | 1.07 | 0.35 [0.29, 0.41] | 1.04 | 0.36 [0.30, 0.43] |
| SCEDC_20 | 1,764 of 3,980 | 0.90 | 0.51 [0.48, 0.55] | 0.91 | 0.51 [0.48, 0.55] |
| SCEDC_25 | 477 of 1,115 | 0.98 | 0.47 [0.41, 0.54] | 0.95 | 0.49 [0.43, 0.56] |
| SCEDC_30 | 100 of 229 | 1.00 | 0.47 [0.35, 0.63] | 1.01 | 0.45 [0.34, 0.61] |
| SanJac_10 | 3 of 11 | 1.14 | 0.36 [0.07, 1.41] | 0.57 | 0.92 [0.19, 3.55] |
| SaltonSea_10 | 7 of 40 | 0.99 | 0.15 [0.06, 0.35] | 0.68 | 0.27 [0.10, 0.63] |
| WHITE_06 | 631 of 997 | 1.03 | 0.66 [0.56, 0.78] | 0.96 | 0.75 [0.64, 0.88] |

**What this says.**

- **ComCat_25 and SCEDC are heavily censored below the curve.** Retention is 0.31 to 0.51 under
  either b, in training plus validation and in validation alone. It is not zero: the hard cut also
  drops events that were recorded.
- **WHITE_06 and SanJac_10 are censored less than the hard cut assumes; how much depends on b.**
  WHITE_06 reads 0.69 or 0.88, SanJac_10 0.73 or 0.96. With the second b, SanJac_10's interval
  includes 1, so censoring there is not established, and WHITE_06's training-plus-validation
  interval stops just short of 1.
- **The benchmark paper reports incompleteness in the White catalogue.** The caption of its Figure
  6a (arXiv:2410.08226v3) says a maximum-curvature Mc(t) for the 10 June 2016 Mw 5.2 Borrego Springs
  sequence "reveals more incompleteness immediately following the large earthquake". That sequence
  is inside WHITE_06's validation period, where retention over all raised times is below 1 under
  either b. The sequence was not isolated here.
- **A lower Mc alone does not set up the comparison.** A hard cut at this curve discards recorded
  events, most of all where retention is high; whether that weakens ETAS-I as a baseline is
  untested. An Mc(t) fitted to each catalogue is what section 5 asks for.
- **What checks the estimator.** A unit test thins synthetic Gutenberg-Richter magnitudes at
  retentions 0, 0.1, 0.25, 0.5, 0.75 and 1 and requires each back within 0.03. On the complete
  synthetic catalogue (truth 1) it reads 0.97 [0.67, 1.39]: too wide to detect a moderate error.
- **The synthetic incomplete set has a known truth, and it shows the limit of "relative".**
  Upstream removed events with a different curve (`M/2 − 0.25 − log10 t` after M≥5.2, attributed
  there to Page et al. 2016), 501 of them in training and validation (1.1 %). The Helmstetter cut
  flags 103 events of the complete catalogue; **28 of the 103 survive (0.27)**. Upstream also
  removed 36 of the 68 events at or above the curve while Mc(t) was raised, so the relative
  retention the estimator targets is 0.27 / 0.47 = 0.58. It reads 0.71 [0.40, 1.28]: consistent
  with 0.58, not with the absolute 0.27, and too wide to be a strong test.
- **Japan is incomplete at 2.5 throughout** (b = 0.23 away from triggers), so neither model's
  completeness assumption holds. Exclude it.

## 4. How much evidence each dataset carries

Kish's effective number of windows, `(Σn)² / Σn²`, training + validation. Türkiye's scored
schedule, for scale: 1.8 of 55 30-day windows
([ADR-0065](adr/0065-block-bootstrap-intervals.md)).

| Dataset | All events, 30-day | All events, 1-day | Removed events only, 30-day (of non-empty) | Episodes ≥ 1 h | Independent M≥6 sequences |
|---|---|---|---|---|---|
| ComCat_25 | 134 of 317 | 1,296 | 6.0 of 42 | 22 | 20 |
| SCEDC_20 | 77 of 354 | 1,198 | 3.9 of 57 | 19 | 9 |
| SCEDC_25 | 54 of 354 | 580 | 3.8 of 26 | 10 | 9 |
| SanJac_10 | 69 of 86 | 830 | 2.0 of 21 | 2 | 0 |
| SaltonSea_10 | 8 of 86 | 110 | 3.0 of 20 | 13 | 0 |
| WHITE_06 | 74 of 98 | 877 | 2.2 of 21 | 7 | 0 |

The first column is the like-for-like comparison with Türkiye's 1.8: all target events, 30-day
windows. It is a count on development data, not the effective number of paired differences in a
scored test.

The third column is narrower. Removed events are the ones one likelihood sees and the other does
not; "of 42" counts the windows holding any. It is not the sample size of a paired test over all
targets, because ETAS-I also reweights triggering sources and its fitted parameters can differ
everywhere (ADR-0066 reports `a` moving from 2.18 to 5.21 and b from 0.87 to 1.01 on a
1,425-event California fixture). It does say how few sequences inform the correction. In validation
alone it is 1.6 (ComCat_25), 1.2 (SCEDC_20), 1.3 (SCEDC_25) and 1.0 (WHITE_06), so what validation
says about an Mc(t) law rests on one or two windows.

Validation windows (30-day, all events): ComCat_25 59 of 110, SCEDC_20 16 of 110, SCEDC_25 13 of
110, WHITE_06 30 of 37. **Effective windows in the test periods: untested**, deliberately.

Sequence counts use this repository's own rule (largest first; skip anything within 100 km and
30 days of a counted event), not a published declustering method; the JSON gives two other
radius and time settings.

**The dataset names overstate the independent evidence.** SCEDC_20/25/30 are one file at three
cuts. 85 % of SCEDC_25 events from 1985–2006 have a ComCat_25 event within 2 s and 20 km. From
2009–2015, 46 % of SanJac_10 events are matched in WHITE_06 (26 % the other way, WHITE being
larger). ROADMAP T5's "at least 5 of the 7" could be met largely by one set of earthquakes.

## 5. Which to score first

1. **ComCat_25.** Most independent large sequences (20 M≥6 in development), the most effective
   windows of the sets worth scoring, nearer the hard cut than WHITE_06 or SanJac_10 (retention 0.39
   or 0.51). Its rows cannot be committed (section 2), so a scoring run downloads them. Its test
   period spans El Mayor-Cucapah and Ridgecrest by date.
2. **SCEDC_25**, as a magnitude-type and network sensitivity on largely the same earthquakes, not
   as a second replication. SCEDC_20 has the larger removed share and also the quarry blasts.
3. **WHITE_06**, only after an Mc(t) has been fitted to it on training data. It is the one dense
   set with an explicit redistribution grant.
4. **Not for this question:** SanJac_10 and SaltonSea_10 (validation periods have no episode of an
   hour or more, so there is next to nothing to choose or check an Mc(t) on; no licence), SCEDC_30
   (a subset), Japan (incomplete), the synthetic sets (controls only).

**Blocking work before any score**, in order: a magnitude-policy step (ADR-0075 item 4); region
records for the benchmark polygons; an Mc(t) fitted per catalogue on training data; ETAS-I
persistence and issuance (ADR-0066 decisions 7 and 9); **a declared evaluation measure for targets
under Mc(t)**.

That last one decides what the result means. ETAS-I forecasts the complete rate, the recorded
targets are thinned while Mc(t) is raised, and ADR-0066 records that a like-for-like evaluation
set does not exist yet. Scored against recorded events with no detection term, ETAS-I is charged
for events the network did not record. Two candidates, neither chosen or built:

- score both models only on targets at or above Mc(t), with both integrals cut to match; or
- multiply ETAS-I's rate below Mc(t) by a detection function declared and fitted on training data.

## 6. Compute

Plain-ETAS inversion times reported by the benchmark (arXiv:2410.08226v3 Table 5, CPU AMD EPYC
7543P; not reproduced here): ComCat 9.0 h, SCEDC_20 13.7 h, SCEDC_25 3.2 h, SCEDC_30 0.7 h,
SaltonSea 7.5 h, SanJac 0.5 h, WHITE 3.9 h. So ComCat_25 plus SCEDC_25 is about 12 h per
baseline on that machine; two baselines, about 24 h if ETAS-I costs the same, which ADR-0066
observed only on a 1,425-event fixture. Daily CSEP-style evaluation needs at least 10,000
simulated continuations per test day (4,764 days for ComCat_25, 2,191 for SCEDC_25); cost on our
hardware is **untested**.

## 7. DRAFT pre-registration — NOT REGISTERED

Nothing under `experiments/` was created. The text below is a starting point for a decision, has
open fields, and would not pass `validate-prereg` as written.

```yaml
# DRAFT. NOT A REGISTRATION. Do not copy into experiments/ until every OPEN field is closed.
experiment_id: etas-i-vs-etas-comcat25        # OPEN
hypothesis: >-
  On EarthquakeNPP ComCat_25 test-period events, ETAS-I with an Mc(t) fitted only on 1981-2007
  data has positive information gain per event over plain ETAS fitted on the same data.
arm: rate_forecast
region_id: earthquakenpp-california           # OPEN: no region record exists yet
magnitude_min: 2.5
magnitude_max: 8.95
magnitude_scale: >-
  ComCat preferred magnitude as published by the benchmark (type not published), assumed
  Mw-equivalent on the ADR-0019 precedent                                      # OPEN: decide
lead_time: 1d
horizon: 1d
evaluation_measure: OPEN
  # What each model is scored on while Mc(t) is raised. Either (a) targets at or above Mc(t) only,
  # for both models, both integrals cut to match; or (b) all recorded targets at or above 2.5, with
  # ETAS-I's rate below Mc(t) multiplied by a detection function fitted on 1981-2007 data. State how
  # plain ETAS is treated in the same terms. ETAS-I's complete rate against recorded targets with no
  # detection term is not an option.
scoring_rule: >-
  Paired log-likelihood information gain per target event, pooled; 95 percent moving-block
  bootstrap over 30-day blocks at lengths 1, 2, 3, 5 and 8 (ADR-0065). Both models are scored on
  the identical target set, as fixed by evaluation_measure. CSEP N, S, M, PL reported beside it and
  not used for the verdict.
reference_baseline: >-
  Plain ETAS (lmizrahi/etas at the pinned commit). Any later challenger must beat this AND
  ETAS-I (ADR-0059).
as_of: "2026-07-14T18:04:55Z"
data_vintage: >-
  Datasets/ComCat/ComCat_catalog.csv at EarthquakeNPP commit 26d18048, sha256 5380f71c...;
  per-event availability times unknown. The data is public and has been scored by others: this
  is retrospective and cannot show blindness.
statistical_power:
  alpha: 0.05
  target_power: 0.8
  effect: OPEN    # size from validation-period variance of the paired differences: untested
failure_criterion: >-
  Under the declared evaluation_measure, the interval includes or lies below zero at any block
  length: then no gain of ETAS-I over plain ETAS is shown on this catalogue and measure. It is not
  evidence that no gain exists, nor about other catalogues. If unrecorded events are found to have
  been charged to either model, the result is void, not a failure.
test_data_paths: []   # OPEN: add a DVC pointer committed after the registration
```

A companion secondary analysis, declared at the same time: the same comparison with the
Helmstetter coefficients unchanged, under the same evaluation measure, reported whatever the
primary shows.
