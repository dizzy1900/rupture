# Dense benchmarks for ETAS-I: what EarthquakeNPP holds and where it can discriminate

Roadmap track T5 asks for gains over **ETAS-I**, not ETAS. This document records which public
catalogues could carry that comparison. **No model has been fitted or scored on any of them.**
Every number below is a count or a time interval from development periods (auxiliary, training,
validation); no test-period event was read into an analysis. Adapter and split policy:
[ADR-0075](adr/0075-earthquakenpp-adapter-and-split-policy.md).

Sources opened on 2026-12-24: the [EarthquakeNPP repository](https://github.com/ss15859/EarthquakeNPP)
at commit `26d18048` (README, `Datasets/*/README.md`, `Experiments/ETAS/config/`, job logs, the
CSV files); Stockman, Lawson & Werner, arXiv:2410.08226v3 (Tables 1, 3, 5, appendices A and D);
and the licence pages named in section 2.

**Short answer.** In seven of the ten datasets the declared Mc(t) law removes 2 to 6 % of
development events. That does not buy much independence: those removed events are worth 2 to 6
effective 30-day windows per dataset (section 4), the same order as Türkiye's 1.8 (counted there
over all scored events). And on WHITE_06 and SanJac_10 the law does not describe what the
catalogue records (section 3).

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
Mw above. For QTM and WHITE no type is stated in anything read. The adapter therefore records
`other` and leaves `mw` null.

### Things that differ from what the documentation says

1. **Published counts mostly do not reconcile.** Counting every row before testing start,
   SCEDC_25 (43,221), SCEDC_30 (12,426) and Japan (22,213) match exactly. The others do not:
   ComCat 70,374 against 79,037; SCEDC_20 117,290 against 128,265; SanJac 16,891 against 18,664;
   SaltonSea 41,466 against 44,042; WHITE 34,556 against 38,556. For WHITE and both synthetic
   sets, published train plus test exceeds the rows in the file. The cause is unknown. Upstream
   regenerated five catalogue files on 2026-01-30, but the earlier versions that were counted
   (ComCat, SCEDC, SanJac, WHITE) differ by at most four rows, so that does not explain it. Not
   raised with the authors.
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
| ComCat (and Japan) | "considered to be in the U.S. Public Domain" for USGS-authored or produced data, [usgs.gov copyrights and credits](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits). ComCat also carries contributing networks' solutions, which that sentence does not separately address | 300-row ComCat_25 slice |
| SCEDC | a "non-exclusive, royalty free, non-transferable, worldwide right and license to use, reproduce" and publicly display SCSN public data, [AWS Open Data registry](https://registry.opendata.aws/southern-california-earthquakes/). No redistribution or derivative grant. SCEDC's [citation page](https://scedc.caltech.edu/about/citation.html) states no licence, and `SCEDC/SCEDC-catalogs` has no licence file | none |
| QTM | **none found.** The [SCEDC QTM page](https://scedc.caltech.edu/data/qtm-catalog.html) asks for citation only. The benchmark applies the SCSN statement above to it; that page does not | none |
| WHITE | Creative Commons Attribution 4.0 International, [DataCite record for 10.17632/7ywkdx7c62.1](https://api.datacite.org/dois/10.17632/7ywkdx7c62.1) | 400-row slice |
| synthetic sets | **none found** for the data. The benchmark cites the MIT licence of `lmizrahi/etas`, which covers the generator | none |

## 3. Where ETAS-I and ETAS can differ

Law: Helmstetter et al. (2006), `Mc(t) = M − 4.5 − 0.75 log10(t days)`, as declared in
`rupture.domain.completeness` (ADR-0066; the paper itself was not reopened for this document).
"Removed" is the share of target events that the ETAS-I adapter's cut drops and plain ETAS keeps.
"Recovery" is the number of events actually recorded below Mc(t) over the number a complete
catalogue would have there: 0 means censored as the law says, 1 means no censoring is visible.
Full definitions are in `rupture.pipelines.baseline_discrimination`; full output, with episode,
sequence and window counts under every rule, in
[`evidence/dense_benchmark_discrimination.json`](evidence/dense_benchmark_discrimination.json).

Targets in **training + validation**:

| Dataset | Events | Hours with Mc(t) raised | Events inside | Removed | Recovery |
|---|---|---|---|---|---|
| ComCat_25 | 55,442 | 302 | 7.0 % | 2.6 % | 0.70 |
| SCEDC_20 | 104,917 | 848 | 13.3 % | 4.7 % | 0.64 |
| SCEDC_25 | 38,433 | 184 | 9.1 % | 3.5 % | 0.73 |
| SCEDC_30 | 11,154 | 40 | 6.7 % | 2.4 % | 0.70 |
| SanJac_10 | 15,219 | 33 | 3.4 % | 2.1 % | 0.93 |
| SaltonSea_10 | 39,322 | 139 | 14.0 % | 6.2 % | 0.79 |
| WHITE_06 | 32,360 | 189 | 5.4 % | 3.1 % | 0.91 |
| synthetic_California_25 (**synthetic**) | 43,643 | 85 | 0.4 % | 0.2 % | 1.00 |
| synthetic_incomplete (**synthetic**) | 43,142 | 85 | 0.1 % | 0.1 % | 0.89 |
| Japan_Deprecated | 21,206 | 5,498 | 13.9 % | 0.2 % | 0.05 (not interpretable) |

Targets in **validation only**, the nearest thing to an unseen period:

| Dataset | Events | Hours raised | Removed | Recovery | Episodes ≥ 1 h | Independent M≥6 sequences |
|---|---|---|---|---|---|---|
| ComCat_25 | 14,741 | 48 | 1.8 % | 0.66 | 3 | 2 |
| SCEDC_20 | 23,484 | 233 | 7.4 % | 0.79 | 3 | 1 |
| SCEDC_25 | 10,017 | 51 | 4.7 % | 0.82 | 1 | 1 |
| SCEDC_30 | 3,456 | 11 | 2.9 % | 0.81 | 1 | 1 |
| SanJac_10 | 3,449 | 2 | 0.1 % | 0.58 (5 expected) | 0 | 0 |
| SaltonSea_10 | 2,683 | 2 | 0.3 % | 0.37 (19 expected) | 0 | 0 |
| WHITE_06 | 13,812 | 114 | 4.5 % | 0.91 | 2 | 0 |

**What this says.**

- **The dense catalogues do not show the censoring the law claims.** WHITE_06 and SanJac_10
  record about 90 % as many events below the curve as a complete catalogue would. ETAS-I with this
  curve would discard data that is there, and a model beating it would have beaten a
  mis-specified baseline. The assumption that lower Mc alone gets the question answered is wrong:
  it also needs an Mc(t) that fits the catalogue. A b-value that rises inside sequences would
  raise recovery too, and this diagnostic cannot separate the two.
- **ComCat_25 and SCEDC show partial censoring** (recovery 0.64–0.82), so the law is closer
  there, and still not right.
- **The control behaves.** On the complete synthetic catalogue recovery is 1.00 (103 observed,
  103 expected).
- **The synthetic incomplete set is not a positive control for this law.** Upstream removed events
  with a different curve (`M/2 − 0.25 − log10 t` after M≥5.2, attributed there to Page et al.
  2016). It removed 501 training and validation events (1.1 %); the Helmstetter cut flags 103 of
  the complete catalogue, 75 of them among the 501.
- **Japan is incomplete at 2.5 throughout** (b = 0.23 away from triggers), so neither model's
  completeness assumption holds. Exclude it.

## 4. How much evidence each dataset carries

Kish's effective number of windows, `(Σn)² / Σn²`, training + validation. Türkiye's scored
schedule, for scale: 1.8 of 55 30-day windows.

| Dataset | All events, 30-day | All events, 1-day | Removed events only, 30-day (of non-empty) | Episodes ≥ 1 h | Independent M≥6 sequences |
|---|---|---|---|---|---|
| ComCat_25 | 134 of 317 | 1,296 | 6.0 of 42 | 22 | 20 |
| SCEDC_20 | 77 of 354 | 1,198 | 3.9 of 57 | 19 | 9 |
| SCEDC_25 | 54 of 354 | 580 | 3.8 of 26 | 10 | 9 |
| SanJac_10 | 69 of 86 | 830 | 2.0 of 21 | 2 | 0 |
| SaltonSea_10 | 8 of 86 | 110 | 3.0 of 20 | 13 | 0 |
| WHITE_06 | 74 of 98 | 877 | 2.2 of 21 | 7 | 0 |

The first two columns say how clustered the catalogue is. The third bears on T5. Removed events
are where the two fits see different data; "of 42" counts the windows holding any. ETAS-I also
reweights triggering sources (ADR-0066), so its fitted parameters can differ everywhere, and this
column is not the sample size of a paired test over all targets. It does say how few sequences
inform the correction. In validation alone it is 1.6 (ComCat_25), 1.2 (SCEDC_20), 1.3 (SCEDC_25)
and 1.0 (WHITE_06), so validation cannot choose between Mc(t) laws with any confidence.

Validation windows (30-day, all events): ComCat_25 59 of 110, SCEDC_20 16 of 110, WHITE_06 30 of
37. **Effective windows in the test periods: untested**, deliberately.

Sequence counts use this repository's own rule (largest first; skip anything within 100 km and
30 days of a counted event), not a published declustering method; the JSON gives two other
radius and time settings.

**The dataset names overstate the independent evidence.** SCEDC_20/25/30 are one file at three
cuts. 85 % of SCEDC_25 events from 1985–2006 have a ComCat_25 event within 2 s and 20 km. From
2009–2015, 46 % of SanJac_10 events are matched in WHITE_06 (26 % the other way, WHITE being
larger). ROADMAP T5's "at least 5 of the 7" could be met largely by one set of earthquakes.

## 5. Which to score first

1. **ComCat_25.** Most independent large sequences (20 M≥6 in development), the law comes closest
   (with SCEDC), public domain, and the only real set whose bytes can sit in the repository
   alongside WHITE. Its test period spans El Mayor-Cucapah and Ridgecrest by date.
2. **SCEDC_25**, as a magnitude-type and network sensitivity on largely the same earthquakes, not
   as a second replication. SCEDC_20 has the larger removed share and also the quarry blasts.
3. **WHITE_06**, only after an Mc(t) has been fitted to it on training data. It is the one dense
   set with a redistribution grant.
4. **Not for this question:** SanJac_10 and SaltonSea_10 (validation periods have no episode of an
   hour or more, so nothing can be chosen or checked there; no licence), SCEDC_30 (a subset),
   Japan (incomplete), the synthetic sets (controls only).

**Blocking work before any score**, in order: a magnitude-policy step (ADR-0075 item 4); region
records for the benchmark polygons; an Mc(t) fitted per catalogue on training data; ETAS-I
persistence and issuance (ADR-0066 decisions 7 and 9).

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
scoring_rule: >-
  Paired log-likelihood information gain per target event, pooled; 95 percent moving-block
  bootstrap over 30-day blocks at lengths 1, 2, 3, 5 and 8 (ADR-0065). Targets are all events at
  or above 2.5; both models are scored on the identical target set. CSEP N, S, M, PL reported
  beside it and not used for the verdict.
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
  The interval includes or lies below zero at any block length. Then ETAS-I shows no gain on
  this catalogue and T5 has no harder baseline here than plain ETAS.
test_data_paths: []   # OPEN: add a DVC pointer committed after the registration
```

A companion secondary analysis, declared at the same time: the same comparison with the
Helmstetter coefficients unchanged, reported whatever the primary shows.
