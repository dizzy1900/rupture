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
- If the evaluation span's own noise crosses the threshold often enough to reach the target power,
  the result is refused (`ThresholdDoesNotTransferError`). "Not reached" is only ever the opposite
  case: no moment, however large, would have been detected often enough.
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

Each cell gives four numbers: the minimum detectable **total** moment by the origin time, as Mw,
with its 95 % interval; then **the false-positive rate it realised** on the evaluation span, which
is not the declared 5 %; then the slip that moment means on this patch. Two rules for reading them:

- **Do not rank rows that differ by about 0.1 or less.** A row with a high realised rate has a low
  threshold and so a flatteringly small moment. Moving each row's threshold until it realises 5 % on
  the evaluation span shifts its magnitude by up to 0.06 (daily) and 0.11 (five-minute). Those
  shifted values are in the evidence files as `matched_rate_mdm_mw`. They are not held out, so they
  are a check on comparisons and not results.
- **† marks more than 1 m of slip.** That line is a reading aid chosen here, not a physical limit:
  1 m over 450 km² is Mw 6.69, itself a large earthquake. Marked cells extrapolate a linear elastic
  model. Read them as "this network would have missed anything smaller than a large earthquake's
  worth of slip here", not as a capability. Of the 18 cells for stations beyond 60 km, 16 are
  marked, and the largest needs 30.7 m.

**Daily positions**, 90-day window, calibrated on 2008-2013, measured on 2014-2019 (about 23
independent windows each). Leads in days.

Ramp starting 10 days before the origin:

| Network and filter | lead 0 | lead 1 | lead 3 | lead 5 | lead 7 |
| --- | --- | --- | --- | --- | --- |
| all stations | 5.72 [5.68, 5.75]<br>3.9 %, 0.04 m | 5.81 [5.77, 5.83]<br>4.0 %, 0.05 m | 5.99 [5.95, 6.02]<br>4.1 %, 0.09 m | 6.19 [6.16, 6.22]<br>4.7 %, 0.18 m | 6.47 [6.44, 6.49]<br>4.9 %, 0.47 m |
| all stations, network common mode removed | 5.54 [5.50, 5.59]<br>4.9 %, 0.02 m | 5.62 [5.59, 5.67]<br>5.1 %, 0.03 m | 5.81 [5.78, 5.86]<br>5.4 %, 0.05 m | 6.04 [6.00, 6.07]<br>5.5 %, 0.11 m | 6.31 [6.28, 6.33]<br>6.0 %, 0.27 m |
| all stations, common mode of stations beyond 60 km removed | 5.54 [5.49, 5.58]<br>4.7 %, 0.02 m | 5.63 [5.59, 5.66]<br>4.5 %, 0.03 m | 5.82 [5.78, 5.85]<br>4.5 %, 0.05 m | 6.04 [6.00, 6.07]<br>4.8 %, 0.11 m | 6.31 [6.28, 6.34]<br>6.1 %, 0.27 m |
| nearest 5 stations | 5.74 [5.69, 5.78]<br>6.1 %, 0.04 m | 5.82 [5.78, 5.86]<br>6.0 %, 0.05 m | 6.01 [5.97, 6.05]<br>5.8 %, 0.10 m | 6.22 [6.18, 6.26]<br>6.1 %, 0.20 m | 6.49 [6.45, 6.52]<br>6.6 %, 0.50 m |
| stations beyond 60 km only | 6.62 [6.59, 6.65]<br>4.8 %, 0.80 m | 6.71 [6.68, 6.74]<br>5.0 %, 1.1 m † | 6.90 [6.87, 6.93]<br>4.8 %, 2.1 m † | 7.12 [7.09, 7.14]<br>5.0 %, 4.4 m † | 7.38 [7.36, 7.40]<br>4.5 %, 11.1 m † |

Ramp starting 30 days before the origin:

| Network and filter | lead 0 | lead 3 | lead 7 | lead 14 | lead 21 |
| --- | --- | --- | --- | --- | --- |
| all stations | 5.74 [5.69, 5.78]<br>3.1 %, 0.04 m | 5.83 [5.77, 5.86]<br>3.1 %, 0.05 m | 5.95 [5.89, 5.98]<br>3.3 %, 0.08 m | 6.16 [6.11, 6.19]<br>3.4 %, 0.16 m | 6.42 [6.38, 6.45]<br>4.2 %, 0.39 m |
| all stations, network common mode removed | 5.52 [5.46, 5.56]<br>3.0 %, 0.02 m | 5.61 [5.54, 5.65]<br>3.0 %, 0.02 m | 5.73 [5.66, 5.77]<br>3.2 %, 0.04 m | 5.95 [5.90, 6.00]<br>3.9 %, 0.08 m | 6.23 [6.19, 6.27]<br>4.8 %, 0.20 m |
| all stations, common mode of stations beyond 60 km removed | 5.52 [5.45, 5.57]<br>3.3 %, 0.02 m | 5.60 [5.54, 5.66]<br>3.2 %, 0.02 m | 5.72 [5.66, 5.77]<br>3.4 %, 0.04 m | 5.95 [5.89, 6.00]<br>4.0 %, 0.08 m | 6.24 [6.19, 6.27]<br>4.4 %, 0.21 m |
| nearest 5 stations | 5.76 [5.70, 5.81]<br>4.3 %, 0.04 m | 5.85 [5.79, 5.89]<br>4.3 %, 0.05 m | 5.96 [5.90, 6.00]<br>4.8 %, 0.08 m | 6.17 [6.12, 6.21]<br>5.1 %, 0.17 m | 6.44 [6.39, 6.48]<br>5.9 %, 0.42 m |
| stations beyond 60 km only | 6.62 [6.58, 6.65]<br>5.0 %, 0.78 m | 6.70 [6.67, 6.74]<br>4.9 %, 1.1 m † | 6.82 [6.79, 6.85]<br>5.2 %, 1.6 m † | 7.05 [7.02, 7.08]<br>4.7 %, 3.5 m † | 7.32 [7.29, 7.35]<br>5.4 %, 8.9 m † |

Station counts and deliberately wrong templates, zero lead, 10-day ramp:

| Zero lead | Mw, realised rate, slip | Mw if this row's rate were 5 % (not held out) |
| --- | --- | --- |
| nearest 1 | 6.26 [6.23, 6.28]<br>1.2 %, 0.23 m | 6.21 |
| nearest 2 | 5.95 [5.90, 5.98]<br>5.6 %, 0.08 m | 5.95 |
| nearest 3 | 5.65 [5.62, 5.69]<br>8.4 %, 0.03 m | 5.71 |
| nearest 5 | 5.74 [5.69, 5.78]<br>6.1 %, 0.04 m | 5.75 |
| nearest 8 | 5.77 [5.73, 5.80]<br>3.5 %, 0.04 m | 5.75 |
| nearest 12 | 5.72 [5.68, 5.75]<br>4.1 %, 0.04 m | 5.71 |
| nearest 18 | 5.72 [5.68, 5.75]<br>3.9 %, 0.04 m | 5.70 |
| all stations; template ramp linear, injected exponential | 5.77 [5.73, 5.81]<br>4.0 %, 0.04 m | 5.76 |
| all stations; template ramp twice too long | 5.80 [5.76, 5.84]<br>3.9 %, 0.05 m | 5.78 |
| all stations; template patch 20 km north and 5 km deeper | 5.88 [5.84, 5.91]<br>3.0 %, 0.06 m | 5.84 |

**Five-minute positions**, 48-hour window, calibrated on the first half of 2018, measured on the
second (about 90 independent windows each; one origin every 3 hours; 12 stations). Leads in hours.
The spacing of origins was changed from 30 minutes to 3 hours to cut compute, after a run had been
stopped. The settings and the results were first committed together, so the history cannot show which
came first. Neither arm is pre-registered.

Ramp starting 6 hours before the origin:

| Network and filter | lead 0 | lead 1 | lead 2 | lead 4 |
| --- | --- | --- | --- | --- |
| all stations | 6.03 [6.00, 6.07]<br>3.7 %, 0.10 m | 6.19 [6.16, 6.22]<br>3.1 %, 0.18 m | 6.35 [6.32, 6.38]<br>3.4 %, 0.31 m | 6.72 [6.70, 6.76]<br>4.5 %, 1.1 m † |
| all stations, network common mode removed | 6.01 [5.97, 6.05]<br>4.0 %, 0.10 m | 6.16 [6.12, 6.20]<br>4.2 %, 0.16 m | 6.31 [6.27, 6.35]<br>4.3 %, 0.27 m | 6.69 [6.66, 6.71]<br>5.3 %, 0.99 m |
| all stations, common mode of stations beyond 60 km removed | 6.02 [5.98, 6.05]<br>3.7 %, 0.10 m | 6.16 [6.13, 6.20]<br>3.9 %, 0.16 m | 6.32 [6.30, 6.35]<br>3.9 %, 0.29 m | 6.70 [6.68, 6.73]<br>4.6 %, 1.1 m † |
| nearest 5 stations | 6.11 [6.07, 6.14]<br>3.2 %, 0.14 m | 6.26 [6.23, 6.29]<br>3.0 %, 0.23 m | 6.42 [6.38, 6.45]<br>3.0 %, 0.40 m | 6.79 [6.77, 6.82]<br>4.6 %, 1.4 m † |
| stations beyond 60 km only | 7.00 [6.96, 7.03]<br>3.3 %, 2.9 m † | 7.15 [7.11, 7.18]<br>3.5 %, 4.9 m † | 7.31 [7.28, 7.34]<br>3.2 %, 8.7 m † | 7.68 [7.66, 7.71]<br>4.2 %, 30.7 m † |

Ramp starting 24 hours before the origin:

| Network and filter | lead 0 | lead 3 | lead 6 | lead 12 |
| --- | --- | --- | --- | --- |
| all stations | 6.04 [5.99, 6.10]<br>2.1 %, 0.11 m | 6.15 [6.10, 6.21]<br>2.1 %, 0.16 m | 6.25 [6.21, 6.31]<br>2.3 %, 0.22 m | 6.48 [6.45, 6.54]<br>2.6 %, 0.50 m |
| all stations, network common mode removed | 6.02 [5.98, 6.06]<br>2.9 %, 0.10 m | 6.13 [6.09, 6.17]<br>3.0 %, 0.14 m | 6.23 [6.20, 6.27]<br>3.1 %, 0.21 m | 6.47 [6.43, 6.51]<br>3.0 %, 0.47 m |
| all stations, common mode of stations beyond 60 km removed | 6.04 [6.00, 6.07]<br>2.1 %, 0.11 m | 6.15 [6.11, 6.18]<br>2.2 %, 0.15 m | 6.26 [6.21, 6.29]<br>2.2 %, 0.23 m | 6.48 [6.45, 6.52]<br>2.7 %, 0.50 m |
| nearest 5 stations | 6.13 [6.08, 6.18]<br>1.2 %, 0.15 m | 6.24 [6.19, 6.28]<br>1.2 %, 0.21 m | 6.34 [6.29, 6.39]<br>1.4 %, 0.30 m | 6.59 [6.53, 6.64]<br>1.2 %, 0.72 m |
| stations beyond 60 km only | 7.01 [6.97, 7.06]<br>2.7 %, 3.0 m † | 7.12 [7.07, 7.17]<br>2.5 %, 4.4 m † | 7.22 [7.18, 7.27]<br>2.6 %, 6.4 m † | 7.45 [7.41, 7.51]<br>3.0 %, 13.8 m † |

Station counts and deliberately wrong templates, zero lead, 6-hour ramp:

| Zero lead | Mw, realised rate, slip | Mw if this row's rate were 5 % (not held out) |
| --- | --- | --- |
| nearest 1 | 6.59 [6.55, 6.62]<br>6.2 %, 0.71 m | 6.62 |
| nearest 2 | 6.21 [6.17, 6.24]<br>6.5 %, 0.19 m | 6.24 |
| nearest 3 | 6.10 [6.07, 6.13]<br>4.8 %, 0.13 m | 6.10 |
| nearest 5 | 6.11 [6.07, 6.14]<br>3.2 %, 0.14 m | 6.05 |
| nearest 8 | 6.02 [5.99, 6.04]<br>4.3 %, 0.10 m | 6.00 |
| nearest 12 | 6.03 [6.00, 6.07]<br>3.7 %, 0.10 m | 6.00 |
| all stations; template ramp linear, injected exponential | 6.07 [6.04, 6.11]<br>3.3 %, 0.12 m | 6.04 |
| all stations; template ramp twice too long | 6.10 [6.06, 6.13]<br>2.4 %, 0.13 m | 6.04 |
| all stations; template patch 20 km north and 5 km deeper | 6.21 [6.17, 6.25]<br>3.1 %, 0.19 m | 6.17 |

All rows, detection curves, station distances, false-positive intervals and source checksums are in
`reports/detectability/demo-wasatch-daily.json` and `demo-wasatch-five-minute.json`. The five-minute
stations take their coordinates from the daily files, whose checksums are in the daily evidence only;
runs from demonstration version 1.2.0 on list them in both.

### What the demonstration shows, and what it does not

- **Lead time is expensive.** With a 10-day ramp, stopping 7 days early raises the minimum
  detectable magnitude from 5.72 (realised rate 3.9 %, 0.04 m of slip) to 6.47 (4.9 %, 0.47 m),
  because only 8 % of the moment has been released by then. This is set mostly by the assumed ramp
  shape.
- **Near stations carry it.** Using only stations beyond 60 km raises the threshold by about 0.9 to
  1.0 magnitude units at zero lead in both arms, far more than the realised rates can explain.
- **Daily, more stations did not help beyond the nearest three.** The held-out values fall to 5.65
  at three stations and return to 5.72 at eighteen, but the first realised 8.4 % and the last 3.9 %.
  At a matched rate they are 5.71 and 5.70, so eighteen stations are no better than three and no
  worse. Five-minute, going from three to twelve lowers the threshold by 0.07, which is no larger
  than the shifts above. The stack ignores correlation between stations. That is a likely reason
  and was not tested here, so this is not evidence that density is worthless.
- **Common-mode removal** lowered the daily threshold by 0.16 to 0.23 units (0.15 to 0.23 at a
  matched rate). It changed the five-minute threshold by less than 0.04, too little to call an
  effect. Subtracting the mean of all stations removed 2 to 7 % of
  the injected signal; subtracting the mean of the distant stations removed none (it added 0.5 to 1 %, because
  distant stations move slightly the other way). These fractions belong to this patch and these
  stations and should not be carried to another geometry.
- **The declared rate is not exactly met on real data.** Across the daily configurations 1.2 to
  8.4 % of held-out origins exceeded a nominal 5 % threshold; across the five-minute ones 1.2 to
  6.5 %. The interval excludes 5 % in 23 of the 49 five-minute rows and in one of the 60 daily rows
  (the single nearest station, 0.4 to 3.1 %), always from below. The two
  halves of 2018 are different seasons, which is a plausible reason and an untested one.
- **A white-noise threshold would have been wrong by a wide margin**: it would have fired at 7 to
  25 % of origins (daily) and 16 to 28 % (five-minute) at a nominal 5 %.
- **A wrong template costs a little to a lot.** Daily, zero lead: 5.77 with a linear template,
  5.80 with one twice too long, 5.88 with the patch 20 km off and 5 km too deep, against 5.72. Only
  the last is larger than the shifts above (realised rates 4.0, 3.9, 3.0 and 3.9 %).
- **This is retrospective.** NGL's final positions lag about 14 days (documented, not measured
  here; ADR-0067), so no daily lead below 14 days could have been acted on with the final positions
  used here. NGL also documents rapid products at about 24 hours (ADR-0067). Their noise, and so
  their threshold, was not measured. The five-minute files used were processed years later. The
  harness's lead is the age of the last position used, not the age of the last position *available*.
- A rate of 5 % per origin is many false alarms if run continuously: 0.5 to 1.9 separate episodes a
  year (daily) and 16 to 59 (five-minute).

Reproduce (about 90 MB of downloads, not committed):

```
uv run python -m rupture.pipelines.detectability_demo --cache DIR --arm daily --resamples 1000 \
    --out reports/detectability/demo-wasatch-daily.json
uv run python -m rupture.pipelines.detectability_demo --cache DIR --arm five-minute --resamples 1000 \
    --out reports/detectability/demo-wasatch-five-minute.json
uv run python -m rupture.pipelines.detectability_tables reports/detectability/demo-wasatch-daily.json
```

The last command prints the tables above; a unit test holds this page to them.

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
