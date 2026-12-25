# ADR-0074 — A completeness field estimated from the catalogue, and what it could not show

- **Status:** accepted
- **Date:** 2026-12-24 (UTC)
- **Implements:** [ADR-0060](0060-completeness-as-a-field.md) decision 1, in the weaker,
  catalogue-derived form ROADMAP section T2 allows for. The station-based form is still unbuilt.
- **Related:** [ADR-0066](0066-etas-i.md) (the Mc(t) curve reused here),
  [ADR-0019](0019-target-thresholds-and-california-magnitude-policy.md) (reported California
  magnitudes taken as Mw)

## Context

`CompletenessField` has existed as a type with nothing to fill it, and T5 and T6 wait on it. This ADR
records the first estimator, the composition with Mc(t), and the checks both were put through.

**The construction is circular.** It infers what the catalogue is missing from the catalogue. That
works only by assuming that the Gutenberg-Richter law holds below the magnitude where counts roll
over, so a real change in the magnitude distribution and a loss of detection look the same to it.
Station metadata, pick residuals and noise spectra would break the circle; rupture ingests none.
Every field produced here says so in its `notes`.

**It is not the first.** Helmstetter & Werner (arXiv:0910.4981, sections 3.3 and 6.3, read there)
estimated a spatial threshold for California from the mode of a smoothed magnitude distribution, and
used the same Mc(t) curve beside it. They report being unsatisfied with the estimate's performance.
The ROADMAP sentence "nobody ships Mc as a field" is about shipping it with a catalogue, not about
having computed one.

## Decision

1. **Estimator** (`rupture.pipelines.completeness_field`). For each cell of a regular grid, take the
   nearest `n_nearest` earthquakes to its centre within `max_radius_km` (defaults 150 and 100 km, at
   least 50) and run an existing named estimator, maximum curvature or b-value stability. Only events
   with `window_start <= origin_time < window_end` are read.
2. **Resolution is on the cell.** `CompletenessCell` gains optional `n_neighbourhood` and
   `neighbourhood_radius_km`. The radius, not the cell size, is the resolution. `n_events` keeps its
   meaning: events inside the cell.
3. **Null has a reason.** `unknown_reason` is one of `too_few_events`, `method_refused`,
   `at_catalogue_floor`. The third is the one that matters: a catalogue queried at M >= 3 has its
   fullest bin at the cut wherever the network does better, and reporting that bin as Mc would
   publish the query. The caller declares the lowest fully sampled bin, or it is inferred
   conservatively.
4. **The interval** is a percentile bootstrap over the neighbourhood's events. It covers sampling
   noise only.
5. **Composition** (`rupture.domain.completeness_xt`). `CompletenessXT.at(lon, lat, time)` returns
   the larger of the background and the curve from any earlier earthquake in reach. It raises
   `CompletenessLeakageError` for a time before the field's window ends. An unknown background stays
   unknown; the curve alone is reported as a lower bound. The spatial reach is the aftershock
   service's sequence radius, which is an assumption about detection that nothing here measures.
6. **b-positive** (`rupture.pipelines.b_positive`) is a cross-check on b, not an Mc estimator. The
   paper (van der Elst 2021) is not open access and **was not read**. The formula comes from two
   sources that restate it: Lippiello & Petrillo (arXiv:2306.09574, equations 15 and 20) and
   SeismoStats (arXiv:2511.04521 and its source), whose worked example is a unit test.
7. **Not wired in.** No gate, forecast, or `Region.mc` reads any of this.

## What was measured

All numbers are in `reports/COMPLETENESS_FIELD.json`, produced by
`tests/fixtures/completeness/run_validation.py`. The regional windows and settings were committed
before that script first ran on real data (commit `640b675`), and the Ridgecrest check before its own
run. The `post_hoc` block was written after seeing the results and is exploration. A unit test
(`tests/unit/completeness/test_evidence.py`) reruns the five `real` splits whose slices are in the
repository and compares them with that file.

**Two of the inputs are not in this repository.** The California 2017 and Ridgecrest 2019 slices are
almost entirely solutions contributed by regional networks (net codes `ci`, `nc`, `nn`, `uu`), which
the USGS public-domain statement does not separately cover, and no redistribution grant was found.
The branch was rebuilt without them before it was published, so these commits carry new hashes
(`640b675` was `7589515`); apart from the two data files their contents are the same. Commits
`640b675` to `9f7771c` still expect those files under `tests/fixtures/completeness/`, so their
California 2017 test fails there; `00544f8` is the first commit that downloads them instead. The
evidence file was computed from the original cuts and has not been changed since. To repeat it:

    uv run python -m tests.fixtures.completeness.download california-2017
    uv run python -m tests.fixtures.completeness.download ridgecrest-2019
    uv run python -m tests.fixtures.completeness.run_validation real

then the same with `ridgecrest`, `post_hoc` and `synthetic`. A rerun writes
`reports/COMPLETENESS_FIELD.rerun.json`, never the committed file. ComCat revises records, so a new
download is not the original cut and its numbers may differ. The download command prints both digests
and both counts, and a catalogue read from a new download is labelled as one. The query, digests and
counts of the originals are in `tests/fixtures/completeness/recorded_cuts.json`.

### Known answer (SYNTHETIC)

A step in Mc from 1.5 to 2.5, ten recorded events on the low side for each one on the high side,
10 catalogues, 0.5 degree cells, 150 nearest events. **With gradual detection "true Mc" here means
the magnitude at which 97.7 % of events are recorded** (two sigma above the 50 % point). "One side"
means the neighbourhood does not reach the step; "astride" means it does, split by the side the cell
centre is on. Each entry is the mean error, then the coverage of a nominal 95 % interval.

| Estimator | Detection | One side | Astride, well monitored (true Mc 1.5) | Astride, poorly monitored (true Mc 2.5) | `mc_high` below true Mc, poorly monitored |
|---|---|---|---|---|---|
| maximum curvature | sharp | +0.24, 0 % | +0.22, 0 % | -0.26, 13 % | 43 % |
| maximum curvature | gradual (sigma 0.2) | -0.09, 98 % | -0.07, 99 % | **-0.58, 53 %** | **47 %** |
| b-value stability | sharp | +0.01, 100 % | +0.01, 100 % | -0.63, 38 % | 62 % |
| b-value stability | gradual (sigma 0.2) | -0.36, 0.5 % | -0.31, 2 % | -1.06, 0 % | 100 % |

- **On the poorly monitored side of a step the field is too optimistic, and its upper bound does not
  repair that.** The better monitored side supplies most of the nearest events and pulls the estimate
  down. On the well monitored side the step does little harm. Pooled,
  the two sides read -0.41 and 68 %, which hides where the error is.
- Away from the step, the maximum-curvature interval covers the magnitude of 97.7 % detection in 98 %
  of cells when detection is gradual. That is a statement about this definition of completeness. The
  same intervals cover the magnitude of 99.4 % detection in 88 % of cells and that of 99.9 % in 60 %.
  A consumer who needs nearly every event recorded should not read `mc_high` as that threshold,
  even far from a boundary.
- b-value stability is accurate only with sharp detection away from the step, and even there returned
  no estimate in a third of the cells. With gradual detection it returned none in over half.

### Held out in time (real)

Does a field estimated on an earlier window describe later recorded magnitudes better than one
regional threshold? The score is the mean difference in log probability per later event under a
Gutenberg-Richter law thinned by a detection function, fitted on the earlier window only. The
regional threshold is free in that fit, so the adversary is the best single number the earlier window
supports. Intervals are 95 %, resampling blocks of time. Maximum curvature, field minus scalar:

| Slice (ComCat) | Earlier / later | Known cells | Later events scored | Field minus scalar, nats/event | Later window's own field minus scalar |
|---|---|---|---|---|---|
| California M >= 0.5 | 2017 H1 / 2017 H2 | 110 of 176 | 8 583 of 10 005 | **+0.089 [+0.078, +0.101]** | +0.097 [+0.083, +0.110] |
| California M >= 3.0 | 2018-01 to 2019-07-04 / to 2020-01 | 0 of 176 | none | not computable | |
| Nepal M >= 3.8, quiet | 2005-2010 / 2011 to 2015-04 | 1 of 45 | none | not computable | |
| Nepal M >= 3.8, Gorkha | 2005 to 2015-04-25 / 46 days | 28 of 45 | 225 of 255 | -0.146 [-0.203, -0.009] | -0.020 [-0.059, +0.027] |
| Turkiye M >= 3.8, quiet | 2013-2020 / 2021 to 2023-02 | 25 of 35 | 42 of 47 | -0.003 [-0.044, +0.046] | not computable |
| Turkiye M >= 3.8, 2023 sequence | 2013 to 2023-02-06 / 42 days | 30 of 35 | 464 of 473 | -0.054 [-0.084, +0.014] | -0.040 [-0.113, -0.006] |

- **California 2017: the field is better than the scalar**, and recovers most of what the later
  window's own field achieves. A second reading weighs cells alike: on the 100 cells known in
  both halves the mean absolute difference from the later estimate is 0.16 for the field, 0.24 for the
  best constant the earlier window supports for this error (1.3, the median of the earlier field's own
  cells) and 0.37 for the pooled regional estimate (1.0), which the densest cells dominate and which
  is a weak adversary here. With b-value stability the likelihood gain is +0.048 [+0.036, +0.060]
  over 57 cells.
- **Nepal and Turkiye: the field is no better, and in the Gorkha split it is worse.** The later
  window's own field does not beat the scalar there either, so the test has no power on these slices:
  they neither support a field nor show that completeness is uniform. In the Gorkha split 27 of the
  28 known cells have an interval reaching the lowest usable bin, and the median neighbourhood
  radius is 293 km. **These two regions do not have a usable completeness field.**
- **The M >= 3.0 California slice yields nothing**, as it should: the query, not the network, sets
  its lower edge. It could not answer the question, so the 2017 slice was added.
- California 2017 is one quiet year split in half. Other years and dense regions are untested.

### The time argument (real)

ComCat M >= 1.5 for 14 days from 2019-07-04 around Ridgecrest, background and detection model from
2017 only, scored from the M 6.4 on 9 782 events:

- **Mc(x, t) with the default curve did not describe the recorded magnitudes better than Mc(x)**:
  -0.138 nats/event [-0.407, +0.207] overall. By period: worse on day 0 to 1 (-0.069
  [-0.093, -0.015], 1 145 events), undecided on days 1 to 3 (-0.201 [-0.846, +0.733]) and worse on
  days 3 to 14 (-0.097 [-0.131, -0.060]). The first day is where the curve should help most, but it
  holds only 4 of the six-hour blocks that are resampled, too few for its interval to be reliable;
  days 1 to 3 hold 8 and days 3 to 14 hold 42.
- **73 % of the recorded earthquakes lie below the Mc(x, t) it returns, against 54 % expected if it
  were right** and detection were as fitted to 2017: an excess of 0.19 [0.16, 0.22], present in each
  period (71 against 55 % on day 0 to 1, 85 against 58 % on days 1 to 3, 63 against 49 % after that).
  The 73 % alone would mean little, because detection is gradual and small earthquakes are many, so
  over half of what is recorded lies below a *correct* threshold too. The excess suggests that the
  level is too high. It leans on the 2017 detection width still holding during a sequence, which was
  not checked.
- Taken together: inconclusive overall, evidence against the default curve on days 3 to 14, an
  unfavourable but weakly supported first day, and no support for the curve in any period.
- Exploratory, tuned on the scored data: lowering the curve by 0.5 (offset 5.0 in place of 4.5) turns
  the difference into +0.242 [+0.022, +0.492], and the share recorded below it (0.319)
  is then close to the share expected (0.315). The trigger cut (3.5, 5.0 or 6.0) hardly matters. This
  suggests that the shape is useful and the level is wrong for this catalogue. It is not a
  measurement of a new coefficient, and the default is unchanged.

Gorkha and the 2023 Turkiye sequence give +0.020 [0.000, +0.043] and +0.005 [0.000, +0.008] for the
composition over the background, on slices cut near M 3.8. Neither is evidence for it.

### b-positive (real)

California 2017, first and second half. Above the regional Mc of 1.0 the ordinary b is 0.761 +/- 0.010
and 0.795 +/- 0.009; b-positive, differencing within cells, gives 0.931 +/- 0.016 and 0.935 +/- 0.014.
The gap says 1.0 is too low for the region as a whole. Holding each event to its own cell's Mc
(exploratory) gives 0.893 +/- 0.014 and 0.899 +/- 0.013, closing most but not all of it.

### A defect in maximum curvature on converted magnitudes

Scordilis (2006) turns the 0.1 mb lattice into a 0.085 Mw lattice, so about every sixth 0.1 bin
(3 in 17) collects two mb values, and maximum curvature picks the fullest bin. On SYNTHETIC mb
catalogues of 300 events the error of maximum curvature on converted Mw runs from **-0.18 to +0.18** as the true
threshold moves from mb 4.3 to 4.5, with zero scatter at mb 4.1 and 4.2, where a bootstrap would
report a width of nothing. Estimating on mb and converting the answer gives -0.06 to -0.07 throughout.
On the Nepal slice before Gorkha the two routes give Mw 5.1 and 4.6. Most magnitudes in the Nepal and
Turkiye slices are converted mb, so their fields above are affected. Rerunning those two splits in
native mb (exploratory) still showed no gain (-0.054 and -0.011), but both Nepal fits stopped on
the upper edge of the search box (b = 4.48, flagged `at_bound` in the evidence file), so the Nepal
figure is not a maximum-likelihood comparison and should not be used.

The published regional Mc for both regions uses the same estimator on catalogues that also contain
converted magnitudes. Whether it is affected was **not** tested.

## Consequences

- The method can be used by T5 and T6 in a densely recorded region. Nothing here unblocks them for
  Nepal or Turkiye.
- **The Californian results above may not inform T5.** They fit completeness models to earthquakes from
  2017 and 2019, and the T5 design reserves every Californian event at or after 2007-01-01, from any
  catalogue, for one registered test (`docs/FORECASTER_DESIGN.md` § 8.1). No field, curve offset,
  setting or threshold from this record may choose, tune or accept anything in T5. A field for T5 must
  be re-estimated on earlier data, and a T5 registration must list this exposure.
- `contracts/catalog.v0.json` gains three optional properties and one enum, and a cell's Mc and
  interval may go down to -2, the smallest Mw an event may carry, where the limit was 0. Older
  payloads validate; a consumer pinned to the older schema will reject cells that use either change.
- ETAS-I (ADR-0066) uses the same curve. It discards events below it. Discarding recorded events
  below a correct threshold is what a completeness cut does; if the level is too high, as the excess at
  Ridgecrest suggests, it discards more than it needs to. The effect on a fit was not measured here.
- **`mc_high` is not a safe threshold near a completeness boundary**, and nothing in the field marks
  the cells concerned. A neighbourhood radius that reaches cells with a clearly different Mc is a
  warning sign, but no such flag was built or tested. T5 and T6 should leave cells near a change in
  Mc out, or add a margin they have tested, instead of relying on the interval.

## Failure criterion

(In California, use years before 2007 until the registered T5 test has been read.)

If a held-out comparison like the one above, in two further dense regions or years, does not repeat
the California gain with an interval above zero, this estimator is describing 2017 and should be
withdrawn as an input to T5. ADR-0060's own criterion, stable ETAS parameters across catalogue
versions, is untouched by anything here and remains untested.

## Alternatives considered

- **Fixed-radius or in-cell counts only.** Rejected: sparse cells go null and dense ones waste data.
  The cost of adapting is the boundary bias measured above.
- **Smooth the field.** Helmstetter & Werner do. Rejected for now: it hides the noise the interval is
  meant to show and widens the boundary bias.
- **Fill null cells from the regional scalar.** Rejected: unknown is null.
- **Estimate on native magnitudes and convert the answer.** Better on converted mb by the test above.
  Deferred, because a slice mixing scales needs a rule for which scale a cell is estimated in.
- **Refit the Mc(t) offset on Ridgecrest and make it the default.** Rejected: it was found by looking
  at the data it would be judged on.
