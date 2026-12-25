# The one-neuron spatial aftershock comparator

This is the field's mandatory straw-man for any spatial aftershock or static-stress
classification claim. It is a `ForecastModel` implementation, not a challenger. On two aftershock
sequences it has been scored as a nearest-epicentre ranking, which does not depend on the fitted
coefficients, and that ranking beat plain ETAS on neither (§ Results). The logistic itself is untested.

DeVries et al. 2018 Nature doi 10.1038/s41586-018-0438-y reported AUC 0.849 on aftershock
location — `rebutted`; Mignan & Broccardo 2019 Nature 574 E1–E3 doi 10.1038/s41586-019-1582-8
matched it with two-parameter logistic AUC 0.85 — `contested`, and Meade et al. Reply Nature 574
E4–E5 doi 10.1038/s41586-019-1583-7 is on the record. In the same comment, a three-parameter
logistic on log distance-to-rupture and log mean slip reached 0.86. Those numbers are historical, and
this repository will not recompute them.

Code: `src/rupture/models/comparators/`. Model card:
`reports/MODEL_CARD_one_neuron.md`. The baseline table is ADR-0059.

## What it is

A Bernoulli logistic on the region's forecast lattice.

```
P_i = 1 / (1 + exp(-(a + b * x_i [+ c * z_i])))
```

- `x_i = log10(distance_km)` from cell *i*'s centre to the nearest training event with
  `mw >= m_main`, clipped to a documented floor (0.1 km). That is the two-parameter form of
  Mignan & Broccardo's one-neuron model, **not their feature**: their single input was a scalar
  stress metric (`docs/RESEARCH_LANDSCAPE.md` § 5), which rupture does not compute. Distance is
  the substitute, because their own result is that the network had rediscovered a distance power
  law. The implementation lives in `OneNeuronAftershockModel`
  (`model_id = one-neuron-logistic`, version `0.1.0`).
- `z_i = log10(mean slip proxy)` only when a finite-fault / `SlipField` is supplied, sampled at
  the cell. Without it the model is the single-feature distance logistic and says so in
  `FitResult.notes`. The sibling `DistanceSlipAftershockModel`
  (`model_id = distance-slip-logistic`) **requires** the slip field and raises
  `MissingSlipFieldError` naming what is missing rather than silently dropping the feature.

On a pooled set of ruptures, Mignan & Broccardo's third parameter was the source's mean slip,
which varies by mainshock. On a single sequence that scalar is absorbed into the intercept. This
implementation therefore samples a spatially varying finite-fault table onto the lattice; a
spatially constant field is refused.

`fit` estimates `a`, `b` (and `c` when slip is present) by maximum likelihood on the training
window. Positives are cells that hosted an event with `origin_time < cutoff` and
`mw >=` the target threshold; negatives are the rest of the region grid. Only events with
`origin_time < cutoff` enter. The adapter calls
`rupture.adapters.forecasting.leakage.assert_all_before`.

There is no `auc` method. Calling `rupture.scoring.refusals.auc` is the response if anyone asks.

## Expected counts, not probabilities

A `ForecastGrid` holds expected **counts**. Occupancy `P_i` is an intermediate. The conversion,
using only training quantities:

```
mean_events_per_positive_cell = n_training_events / n_positive_cells
expected_count_i = P_i * mean_events_per_positive_cell * (horizon_days / training_days)
```

The product is then split across the region's magnitude bins with a Gutenberg–Richter law fitted
on the training magnitudes. Reading `P_i` as a count is a misuse of the artefact; the grid's
`notes` record the conversion.

`forecast` recomputes distances from the history strictly before `issue_time` (falling back to
the training mainshock anchors if the history has none). Productivity is never refit from the
issue window.

## How to score it

Not AUC. Not accuracy. Not a random split over cells.

The repository scores this comparator on the **AlarmSet arm**:

1. Fit `OneNeuronAftershockModel` on `origin_time < cutoff`.
2. Build a **clustering-aware** reference on the same lattice — a fitted ETAS `ForecastGrid`
   converted with `rupture.scoring.reference.from_forecast_grid`. A spatially uniform Poisson
   reference raises `UniformReferenceRefusedError`.
3. Choose an alarm fraction `tau` **before** seeing the targets.
4. Call `rupture.models.comparators.alarm_from_logistic` to emit an `AlarmSet` of the highest-P
   cells whose reference mass equals `tau`.
5. Score with `rupture.scoring.alarm.score_alarm_set`: Molchan trajectory, area skill score,
   probability gain `G` at the declared operating point, matched-random control, and the
   minimum detectable gain.

Area skill weights by events on one axis and by the reference measure on the other. That is the
fix for the class imbalance that let AUC 0.849 conceal a 5.4 % precision.

## What would count as beating it

A spatial machine-learning aftershock model beats this comparator when, on a pre-registered
pseudo-prospective schedule, on the same lattice, cutoff, magnitude threshold and as-of vintage,
it records a higher area skill score against the **same clustering-aware reference**, at a
declared `tau` chosen before the targets, with a positive information-gain or probability-gain
interval that does not rest on independent-event assumptions the aftershocks violate.

Matching that published AUC, or beating Coulomb failure stress, is not a result. Beating this
logistic, and distance-plus-slip when a slip field exists, on the AlarmSet arm, might be.

## Results

Two pre-registered experiments, run on 2026-12-24 with `rupture alarm one-neuron --experiment <id>`:
[Gorkha](../experiments/one-neuron-gorkha-2015/preregistration.yaml) and
[Kahramanmaraş](../experiments/one-neuron-kahramanmaras-2023/preregistration.yaml). Each issues one
alarm a day after the mainshock for the next 30 days, over the cells holding a fifth of the
ETAS-expected events. The reference is the plain ETAS forecast already published for that window in
`reports/aftershock/`. Both registrations are `weak (data predates registration)`.

| | Gorkha 2015 | Kahramanmaraş 2023 |
|---|---|---|
| targets | 65 (M ≥ 4.7) | 150 (M ≥ 4.6) |
| alarm fraction of the ETAS measure | 0.210 | 0.204 |
| targets inside the alarm | 5 | 39 |
| **probability gain G** | **0.37** | **1.28** |
| p(G), one-sided, registered alpha 0.025 | 0.999 | 0.056 |
| power against G = 2, if targets were independent | 0.957 | > 0.99 |
| smallest gain detectable at 80 % power, if independent | 1.75 | 1.48 |
| area skill score (ETAS itself is 0.5) | 0.353 | 0.495 |
| p against random alarms on the same number of cells | 0.12 | 0.0005 |

**Nearest-epicentre ranking does not beat ETAS on either sequence.** That is what was tested, not the
fitted logistic. With one feature and a negative slope, the alarm is simply the cells nearest any
earlier M ≥ 6 epicentre, so the fitted coefficients do not affect G, its p-value or the area skill.
Distance is to point epicentres, not to the rupture, so this says nothing about distance to rupture.

**The power and detectable-gain rows are not bounds on the true gain.** They treat the targets as
independent. On Gorkha 48 of the 65 fall at or after the M7.3 of 12 May, 35 of them within a day of
it, so the verdict depends heavily on where one sub-sequence fell. Clustering undermines a null as
much as a pass, so neither result should be read as ruling out a gain of 2. The registrations attached that caveat only to
a pass. Post hoc, the Gorkha alarm caught 3 of the 17 targets before the M7.3 and 2 of the 48 from
it on. With 17 independent targets the power against G = 2 would be 0.42.

> **Note, 2026-12-24 ([ADR-0082](adr/0082-inference-under-clustering.md), proposed).**
>
> - *Power and detectable gain, 0.42 included*: `power-withdrawn`. Power figure withdrawn: it treats
>   target events as independent, and events in a sequence are not (ADR-0082). The nulls themselves
>   stand.
> - *p-values*: `interval-suspended`. Interval and p-value suspended: not shown to hold their
>   nominal level on a schedule of this length and concentration. The point value describes this
>   schedule. See ADR-0082; calibration test CAL-B decides.

**Gorkha points the other way.** The alarm holds 21 % of what ETAS expected and 8 % of what happened,
so ETAS put too large a *share* near those epicentres. It did not put too many events there: it
expected 1.1 in those 30 cells, where 5 occurred, and 5.3 in the whole zone, where 65 did. The
registered test is one-sided and does not test this direction.

On Kahramanmaraş the alarm does beat random alarms covering as many cells. That is the weaker
control, and an alarm that only finds the active area passes it.

**Not evidence of skill:** against a spatially uniform reference the same Gorkha alarm, with the
same 5 hits, scores G = 3.49 (p = 0.014) beside its registered G = 0.37, and the Kahramanmaraş alarm
scores 8.99 beside 1.28. That contrast measures only that aftershocks happen near the mainshock.

### Anchors, and one that may be leakage

The anchors are every catalogued M ≥ 6 event before issue, with no limit on age or distance. The
registrations' "inside the aftershock zone" is true only of the events the logistic was fitted on.

| sequence | anchor | Mw | origin (UTC) | from mainshock | in zone | alarmed cells nearest to it |
|---|---|---|---|---|---|---|
| Gorkha | `usp000dmht` | 6.3 | 2005-04-07 | 272 km | no | 0 |
| | `usp000gfga` | 6.7 | 2008-08-25 | 319 km | no | 0 |
| | `usp000ghnu` | 6.0 | 2008-09-25 | 314 km | no | 0 |
| | `usp000j88b` | 6.9 | 2011-09-18 | 341 km | no | 0 |
| | `us20002926` (mainshock) | 7.8 | 2015-04-25 06:11 | 0 km | yes | 10 |
| | `us20002bi4` | 6.2 | 2015-04-25 06:15 | 104 km | yes | **13** |
| | `us2000292y` | 6.6 | 2015-04-25 06:45 | 9 km | yes | 7 |
| Kahramanmaraş | `us60007ewc` | 6.7 | 2020-01-24 | 224 km | no | 1 |
| | `us6000jllz` (mainshock) | 7.8 | 2023-02-06 01:17 | 0 km | yes | 7 |
| | `us6000jlm1` | 6.7 | 2023-02-06 01:28 | 11 km | yes | 7 |
| | `us6000jlqa` | 7.5 | 2023-02-06 10:24 | 89 km | yes | 10 |
| | `us6000jm1y` | 6.1 | 2023-02-06 10:26 | 131 km | yes | 10 |
| | `us6000jlrc` | 6.1 | 2023-02-06 12:02 | 103 km | yes | 9 |

**Possible leakage: `us20002bi4` may not have been in ComCat at issue.** The earliest version ComCat
retains (`includesuperseded=true`, retrieved 2026-12-24) is dated 2015-05-14T09:34Z, 18 days after
the issue time of 2015-04-26T06:11Z. ComCat may have dropped earlier versions, so this is not proof.
It is the nearest anchor to 13 of the 30 alarmed cells. The registration disclosed revised magnitudes
and locations, not events that might have been missing. The experiment has not been rescored without
it. Every other in-zone anchor has a retained version from before its issue time.

Smaller events have the same problem, and they feed the ETAS reference too. Of the events between
mainshock and issue, 52 of 89 (Gorkha) and 128 of the 221 with a history (Kahramanmaraş) have no
retained version from before issue. The stored versions behind both statements are committed in
`data/fixtures/comcat_history/` ([ADR-0072](adr/0072-comcat-stored-history-as-a-vintage.md)).

### What was already known at registration

The S-test on the ETAS reference, for the same +1 day issue (`reports/aftershock/`):

| S-test quantile | 1 d | 7 d | 30 d (used) |
|---|---|---|---|
| Gorkha | 0.131 | 0.883 | 0.003 |
| Kahramanmaraş | 0.075 | 0.006 | 0.037 |

The registrations quote only the 30-day values. That horizon was chosen with all of these and the
12 May M7.3 already published in this repository. **The registrations' statement that the S-test
failure "favours the hypothesis" is withdrawn**: a failed S-test does not say where the misplaced
events went, and on Gorkha they went away from the anchors.

The Mc and b behind both the ETAS reference and the logistic fit come from a window of 1976 to August
2026, which includes both sequences. The registrations do not say so. It cannot change the
nearest-epicentre ranking; it can change which cells make up a fifth of the ETAS measure, by an
amount not measured.

### Other limits

Two sequences, both M7.8 continental events. The catalogue is the revised one, not the one available a
day after each mainshock. 2 of 67 and 14 of 164 targets fell outside the lattice and were dropped.
**This is a model on distance, so it says nothing about Mignan & Broccardo's, whose input was a
stress metric.** The distance-plus-slip sibling has not been scored.

## Wiring the orchestrator must do

`rupture alarm one-neuron` runs the two registered experiments; the model registry is untouched. A
later change that scores spatial claims needs to:

- instantiate `OneNeuronAftershockModel` (and `DistanceSlipAftershockModel` when a finite-fault
  table exists) alongside the challenger;
- call `fit(catalog, region, cutoff)` then `forecast(history, issue_time, horizon)` on the same
  lattice the challenger uses;
- persist `FitResult.parameters` (floats) and `parameter_snapshot()` (floats plus the three
  citation DOIs);
- for the AlarmSet arm, pass a clustering-aware ETAS reference into `alarm_from_logistic`;
- refuse to emit a spatial aftershock score whose baseline table does not include this
  comparator (ADR-0059).
