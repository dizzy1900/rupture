# Geodetic detectability: how small a precursory slip could this network have seen?

`rupture.geodesy` is an injection-recovery harness (roadmap track T4, ADR-0076). Given a fault
patch, a slip history, real GNSS noise and a false-positive rate, it returns the smallest moment a
declared detector would have found with 80 % power, as a function of lead time and stations.

**It measures a detector.** It does not say whether any earthquake had a precursor. In particular
it is **not a verdict on Bletery & Nocquet (2023)**, whose claim is contested and which nothing
here reproduces, tests or bounds: no earthquake origin time enters this work, and the numbers below
belong to one invented fault in Utah. **No geodesist has reviewed it.** Until one has reviewed the
choices listed at the end, no claim should be made with it.

## What it does

| Step | Module | What is done |
|---|---|---|
| Forward model | `okada.py` | Surface displacement of a uniformly slipping rectangle in an elastic half-space, Okada (1985) equations (24)-(30) |
| Slip history | `ramp.py` | A ramp (linear, exponential, or step) that starts a declared time before the origin, averaged over each position's own interval |
| Network | `series.py` | Real positions on a grid, gaps kept as gaps, NGL's potential steps marked; injected signals are recorded on the series |
| Detector | `detector.py` | Per window: remove offset and trend, optionally subtract a common mode, fit the ramp amplitude, stack channels weighted by predicted displacement over noise. The output is a moment in N m |
| Null and power | `detectability.py` | Threshold from shifted origins on a calibration span; false-positive rate and power on a later span; block-bootstrap interval |
| Synthetic noise | `synthetic.py` | SYNTHETIC white and flicker noise, used only to calibrate the harness |

### Conventions

Okada's frame: `x` along strike, `z` up, medium in `z <= 0`; the fault's lower edge is at `y = 0`,
depth `d`, and the plane rises towards `+y`, so it dips to the right of strike. `U1 > 0` is
left-lateral, `U2 > 0` reverse, `U3 > 0` opening; slip is hanging wall relative to foot wall.
Rupture's frame: east, north, up in metres; strike clockwise from north, dip to the right; rake 0
left-lateral, 90 reverse, -90 normal, 180 right-lateral. `lambda = mu`. Moment is converted to
slip with a rigidity of 30 GPa on a patch of fixed size, so a larger moment means more slip on the
same patch. `Mw = (2/3)(log10 M0 - 9.1)`, as elsewhere in this repository.

Time: epoch `i` covers `[t_i, t_i + step)`. The origin is at the start of an epoch, and a lead of
`k` epochs means the last epoch read ends `k` steps before the origin. Nothing later is read.

### Where the formulas were read

Okada, Y. (1985), *BSSA* 75(4), 1135-1154: the PDF at
<https://www.bosai.go.jp/e/pdf/Okada_1985_BSSA.pdf>, opened 2026-12-24, sha256
`ad4fac7f4ed0da1ff232f792bca470e917bb128f79a2fc5cc08a1100c00efe4d`. Point source: equations
(8)-(12), pp. 1140-1141. Rectangle: (24)-(30), pp. 1143-1145. Singular cases: p. 1148. Check
values: Table 2, p. 1149. The paper is not redistributed here. The rest (least squares, the common
mode as a mean over stations, fractional integration for synthetic noise) is written out in the
code and rests on no cited formula.

## The null, and why it is not white noise

The detector is run at many origins at which nothing is claimed to have happened, **on the same
uninjected series**. That keeps the noise's correlation in time and between stations. The threshold
is the quantile of those values at the declared false-positive rate, per origin, one-sided.

- A null cannot be built from a series that carries an injection: `ContaminatedNullError`. Tests
  commit that bug on purpose and require it to be caught.
- Weights and threshold come from the calibration span only. The false-positive rate and the power
  are measured on a later span.
- Neighbouring windows overlap, so the number of origins is not a sample size. Each result carries
  its number of non-overlapping windows. A declared rate that the calibration span cannot resolve
  is refused, and intervals resample blocks at least one window long.
- A white-noise threshold is computed as a labelled contrast and never used.

Because the statistic is linear in the data, the moment that would just have been detected at each
origin has a closed form. The tests check it against literally injecting the signal.

## Calibration, on SYNTHETIC noise

White plus flicker noise with a shared flicker component, four stations, 30-epoch windows, 200
independent networks per row. The rate is measured on the held-out half.

| Independent windows per span | Declared rate | Realised, this null | Realised, white-noise threshold | 95 % interval covers: moment / rate |
|---|---|---|---|---|
| 40 | 0.05 | 0.0528 ± 0.0010 | 0.0839 ± 0.0009 | 93 % / 96.5 % |
| 40 | 0.10 | 0.1032 ± 0.0013 | 0.1411 ± 0.0011 | 95.5 % / 97 % |
| 24 | 0.05 | 0.0556 ± 0.0014 | 0.0853 ± 0.0012 | 94 % / 93.5 % |

Errors are one standard error of the mean. **The realised rate is slightly above the declared one**,
by 0.3 points at 40 windows and 0.6 points at 24. The excess is more than two standard errors in
every row, so it is real, and it was larger with the shorter calibration span. One network's own rate
scatters by 1.4 to 2.0 points. The moment interval's coverage is of the median over the 200
networks. The white-noise column depends on the noise mixture chosen for the synthetic networks and
is not a property of GNSS data. Reproduce with `python -m rupture.pipelines.detectability_calibration`;
the output is `reports/detectability/calibration-synthetic.json`. A unit test repeats the check on 40
networks.

## DEMONSTRATION on real noise: one hypothetical fault

Real positions from up to 18 stations on the Wasatch Front, Utah, chosen because the network is
dense and NGL lists no earthquake step for these stations in the years used. The fault is
**hypothetical**: a normal-faulting patch 30 x 15 km, dipping 50 degrees west, centred at 10 km
depth under 40.60 N, 111.95 W. It is not a model of the Wasatch fault. Slip is exponential with
three e-folds and the detector is told the right fault and the right ramp, which is the **best
case**. Declared rate 5 % per origin, 80 % power, horizontal components, 1000 bootstrap resamples.
Cells are the minimum detectable **total** moment by the origin time, as Mw, with a 95 % interval.

**Daily positions**, 90-day window, calibrated on 2008-2013, measured on 2014-2019 (about 23
independent windows each). Leads in days.

Ramp starting 10 days before the origin:

| Network and filter | lead 0 | lead 1 | lead 3 | lead 5 | lead 7 |
|---|---|---|---|---|---|
| all stations | 5.72 [5.68, 5.75] | 5.81 [5.77, 5.83] | 5.99 [5.95, 6.02] | 6.19 [6.16, 6.22] | 6.47 [6.44, 6.49] |
| all stations, common mode of stations beyond 60 km removed | 5.54 [5.49, 5.58] | 5.63 [5.59, 5.66] | 5.82 [5.78, 5.85] | 6.04 [6.00, 6.07] | 6.31 [6.28, 6.34] |
| all stations, network common mode removed | 5.54 [5.50, 5.59] | 5.62 [5.59, 5.67] | 5.81 [5.78, 5.86] | 6.04 [6.00, 6.07] | 6.31 [6.28, 6.33] |
| nearest 5 stations | 5.74 [5.69, 5.78] | 5.82 [5.78, 5.86] | 6.01 [5.97, 6.05] | 6.22 [6.18, 6.26] | 6.49 [6.45, 6.52] |
| stations beyond 60 km only | 6.62 [6.59, 6.65] | 6.71 [6.68, 6.74] | 6.90 [6.87, 6.93] | 7.12 [7.09, 7.14] | 7.38 [7.36, 7.40] |

Ramp starting 30 days before the origin:

| Network and filter | lead 0 | lead 3 | lead 7 | lead 14 | lead 21 |
|---|---|---|---|---|---|
| all stations | 5.74 [5.69, 5.78] | 5.83 [5.77, 5.86] | 5.95 [5.89, 5.98] | 6.16 [6.11, 6.19] | 6.42 [6.38, 6.45] |
| all stations, common mode of stations beyond 60 km removed | 5.52 [5.45, 5.57] | 5.60 [5.54, 5.66] | 5.72 [5.66, 5.77] | 5.95 [5.89, 6.00] | 6.24 [6.19, 6.27] |
| all stations, network common mode removed | 5.52 [5.46, 5.56] | 5.61 [5.54, 5.65] | 5.73 [5.66, 5.77] | 5.95 [5.90, 6.00] | 6.23 [6.19, 6.27] |
| nearest 5 stations | 5.76 [5.70, 5.81] | 5.85 [5.79, 5.89] | 5.96 [5.90, 6.00] | 6.17 [6.12, 6.21] | 6.44 [6.39, 6.48] |
| stations beyond 60 km only | 6.62 [6.58, 6.65] | 6.70 [6.67, 6.74] | 6.82 [6.79, 6.85] | 7.05 [7.02, 7.08] | 7.32 [7.29, 7.35] |

**Five-minute positions**, 48-hour window, calibrated on the first half of 2018, measured on the
second (about 90 independent windows each; one origin every 3 hours; 12 stations). Leads in hours.

Ramp starting 6 hours before the origin:

| Network and filter | lead 0 | lead 1 | lead 2 | lead 4 |
|---|---|---|---|---|
| all stations | 6.03 [6.00, 6.07] | 6.19 [6.16, 6.22] | 6.35 [6.32, 6.38] | 6.72 [6.70, 6.76] |
| all stations, common mode of stations beyond 60 km removed | 6.02 [5.98, 6.05] | 6.16 [6.13, 6.20] | 6.32 [6.30, 6.35] | 6.70 [6.68, 6.73] |
| all stations, network common mode removed | 6.01 [5.97, 6.05] | 6.16 [6.12, 6.20] | 6.31 [6.27, 6.35] | 6.69 [6.66, 6.71] |
| nearest 5 stations | 6.11 [6.07, 6.14] | 6.26 [6.23, 6.29] | 6.42 [6.38, 6.45] | 6.79 [6.77, 6.82] |
| stations beyond 60 km only | 7.00 [6.96, 7.03] | 7.15 [7.11, 7.18] | 7.31 [7.28, 7.34] | 7.68 [7.66, 7.71] |

Ramp starting 24 hours before the origin:

| Network and filter | lead 0 | lead 3 | lead 6 | lead 12 |
|---|---|---|---|---|
| all stations | 6.04 [5.99, 6.10] | 6.15 [6.10, 6.21] | 6.25 [6.21, 6.31] | 6.48 [6.45, 6.54] |
| all stations, common mode of stations beyond 60 km removed | 6.04 [6.00, 6.07] | 6.15 [6.11, 6.18] | 6.26 [6.21, 6.29] | 6.48 [6.45, 6.52] |
| all stations, network common mode removed | 6.02 [5.98, 6.06] | 6.13 [6.09, 6.17] | 6.23 [6.20, 6.27] | 6.47 [6.43, 6.51] |
| nearest 5 stations | 6.13 [6.08, 6.18] | 6.24 [6.19, 6.28] | 6.34 [6.29, 6.39] | 6.59 [6.53, 6.64] |
| stations beyond 60 km only | 7.01 [6.97, 7.06] | 7.12 [7.07, 7.17] | 7.22 [7.18, 7.27] | 7.45 [7.41, 7.51] |

All rows, detection curves, station distances, false-positive intervals and source checksums are in
`reports/detectability/demo-wasatch-daily.json` and `demo-wasatch-five-minute.json`.

### What the demonstration shows, and what it does not

- **Lead time is expensive.** With a 10-day ramp, stopping 7 days early raises the minimum
  detectable magnitude from 5.72 to 6.47, because only 8 % of the moment has been released by then.
  This is set mostly by the assumed ramp shape.
- **Near stations carry it.** Using only stations beyond 60 km raises the threshold by about 0.9 to
  1.0 magnitude units at zero lead in both arms.
- **More stations did not help beyond the nearest few.** Daily, zero lead: 6.26, 5.95, 5.65, 5.74,
  5.77, 5.72, 5.72 for the nearest 1, 2, 3, 5, 8, 12, 18. That is a limit of this detector, which
  ignores correlation between stations, and not evidence that density is worthless.
- **Common-mode removal** lowered the daily threshold by 0.16 to 0.23 units, and changed the
  five-minute threshold by at most 0.04. Subtracting the mean of all stations removed 2 to 7 % of
  the injected signal; subtracting the mean of the distant stations removed none (it added 0.5 to 1 %, because
  distant stations move slightly the other way). These fractions belong to this patch and these
  stations and should not be carried to another geometry.
- **The declared rate is not exactly met on real data.** Across the daily configurations 1.2 to
  8.4 % of held-out origins exceeded a nominal 5 % threshold; across the five-minute ones 1.2 to
  6.5 %. In 23 of the 49 five-minute rows the interval excludes 5 %, always from below. The two
  halves of 2018 are different seasons, which is a plausible reason and an untested one.
- **A white-noise threshold would have been wrong by a wide margin**: it would have fired at 7 to
  25 % of origins (daily) and 16 to 28 % (five-minute) at a nominal 5 %.
- **A wrong template costs a little to a lot.** Daily, zero lead: 5.77 with a linear template,
  5.80 with one twice too long, 5.88 with the patch 20 km off and 5 km too deep, against 5.72.
- **This is retrospective.** NGL's final positions lag about 14 days (documented, not measured
  here; ADR-0067), so every daily lead below 14 days could not have been acted on, and the
  five-minute files used were processed years later. The harness's lead is the age of the last
  position used, not the age of the last position *available*.
- A rate of 5 % per origin is many false alarms if run continuously: 0.5 to 1.9 separate episodes a
  year (daily) and 16 to 59 (five-minute).

Reproduce (about 90 MB of downloads, not committed):

```
uv run python -m rupture.pipelines.detectability_demo --cache DIR --arm daily --resamples 1000 \
    --out reports/detectability/demo-wasatch-daily.json
uv run python -m rupture.pipelines.detectability_demo --cache DIR --arm five-minute --resamples 1000 \
    --out reports/detectability/demo-wasatch-five-minute.json
```

NGL reprocesses its series, so a later download will not match the recorded checksums.

### Data, licence and attribution

Positions: Nevada Geodetic Laboratory, Nevada Bureau of Mines and Geology, University of Nevada,
Reno. Cite Blewitt, G., W. C. Hammond, and C. Kreemer (2018), *Eos*, 99,
<https://doi.org/10.1029/2018EO104623>, and the original observations, whose DOIs are listed per
station in the evidence files (NGL lists none for ZLC1). Licence: NGL's
[disclaimer page](https://geodesy.unr.edu/Disclaimer.php) says the NBMG data products policy applies
to its products, and [that policy](https://nbmg.unr.edu/Copyright.html) is CC BY 4.0. Both were read
on 2026-12-24. NGL's page quotes only the policy's warranty disclaimer, so the grant rests on the
linked page. The fixture in `tests/fixtures/geodesy/ngl_wasatch/` is a two-year, five-station cut.

## What a geodesist must review before any claim is made with this

1. **The half-space.** No layering, topography, curvature or viscosity. For a shallow subduction
   source seen from land this can matter more than anything else here.
2. **The patch.** Fixed size, uniform slip, one rake. Moment and slip trade off through the patch
   area, and a real nucleation zone may be far smaller.
3. **Rigidity**, 30 GPa. The moment axis scales with it.
4. **The ramp shape and duration.** They set most of the lead-time dependence. Three e-folds is an
   assumption, not a finding.
5. **Known geometry.** The detector is told where the slip is. Searching over locations or onsets
   raises the threshold and is not implemented.
6. **The noise fit.** Ordinary least squares in time, and a stack that ignores correlation between
   channels. A generalised least-squares detector would do better, so these are not the lowest
   moments the data allow.
7. **The common mode.** An unweighted mean per component, and which stations define it. Sidereal
   filtering, principal components and learned denoisers are not implemented.
8. **Window length and detrending.** The trend is fitted inside the window and absorbs part of a
   slow ramp.
9. **What counts as noise.** Anything not excluded is noise: seasonal loading, hydrology, and any
   real transient. In a region with slow slip events the exclusion list decides the answer.
10. **Steps and outliers.** Windows containing any step NGL lists are dropped; epochs are dropped on
    formal sigma alone (5 mm daily, 50 mm five-minute). Unlisted steps remain.
11. **Day boundaries** in the five-minute series, and its multipath, are left in the noise.
12. **Vertical** positions are supported and were not used.
13. **Stationarity.** The null assumes the calibration years resemble the evaluated ones.
14. **The false-positive rate** is per origin tested, with no correction for repeated looks.
15. **One processing.** Only NGL was used. An independent solution is needed before the noise is
    attributed to the Earth.
16. **Single origins.** Stacking many earthquakes, the form of the contested claim, is not
    implemented.
