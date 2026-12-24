# The one-neuron spatial aftershock comparator

This is the field's mandatory straw-man for any spatial aftershock or static-stress
classification claim. It is a `ForecastModel` implementation, not a challenger. It has been scored
on two aftershock sequences, and beat plain ETAS on neither (§ Results).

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
| power against G = 2 | 0.96 | > 0.99 |
| smallest gain detectable at 80 % power | 1.75 | 1.48 |
| area skill score (ETAS itself is 0.5) | 0.353 | 0.495 |
| p against random alarms on the same number of cells | 0.12 | 0.0005 |

**Neither beats ETAS, and both tests had the power to see a doubling.** The registered hypothesis,
G above 1, is not supported on either sequence. On Gorkha the alarm caught fewer targets than ETAS
expected there, and the test was not set up to call that direction significant.

On Kahramanmaraş the alarm does beat random alarms covering as many cells. Knowing the distance to
the mainshock is worth something there; ETAS already has it.

Against a spatially uniform reference the same alarms score an area skill of 0.878 and 0.796 and
G = 3.5 (p = 0.014) and 9.0 (p < 0.001). That is a labelled contrast, not a result: it is what
knowing where the mainshock was is worth, and it is why the reference is not uniform.

Limits. Two sequences, both M7.8 continental events. The p-values and power assume independent
targets, which aftershocks are not. The catalogue is the revised one, not the one available a day
after each mainshock. 2 of 67 and 14 of 164 targets fell outside the lattice and were dropped.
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
