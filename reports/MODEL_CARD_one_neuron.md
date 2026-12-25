# Model card — `one-neuron-logistic` (mandatory spatial aftershock comparator)

**scored on two aftershock sequences, where nearest-epicentre ranking did not beat plain ETAS; not scored on the 116 CSEP windows.**

DeVries et al. 2018 Nature doi 10.1038/s41586-018-0438-y reported AUC 0.849 on aftershock
location — `rebutted`; Mignan & Broccardo 2019 Nature 574 E1–E3 doi 10.1038/s41586-019-1582-8
matched it with two-parameter logistic AUC 0.85 — `contested`, and Meade et al. Reply Nature 574
E4–E5 doi 10.1038/s41586-019-1583-7 is on the record. In the same comment, a three-parameter
logistic on log distance-to-rupture and log mean slip reached 0.86. Those published AUC figures are
historical and are not recomputed here.

| | |
|---|---|
| Model id | `one-neuron-logistic` (sibling `distance-slip-logistic`) |
| Version | `0.1.0` |
| Type | two-parameter logistic occupancy on log10 distance-to-nearest `mw >= m_main` event; optional third parameter on log10 mean slip when a finite-fault field is supplied |
| Role | **mandatory comparator** for spatial aftershock / static-stress classification claims (ADR-0059), not a challenger and not an operational model |
| Promotion status | **not a candidate** — null on both registered experiments, no protocol windows, no information gain. This card is not machine-read by `make validate-challengers` |
| Licence | Apache-2.0 (this repository) |
| Owner | rupture contributors |
| Written | 2026-09-13 (UTC) |
| Documentation | `docs/COMPARATOR_ONE_NEURON.md` |

## Out of scope

- **Forecasting individual earthquakes deterministically.** Out of scope, permanently.
- Reporting AUC or accuracy. There is no `auc` method. Use `rupture.scoring.refusals`.
- Real-time alerting of any kind.
- A result on the 116 CSEP windows, the three protocol regions, or any published schedule. That
  comparison has not been run.
- A result about Mignan & Broccardo's model. Their input was a stress metric; this one's is distance.

## What it does

Given a catalogue and a hard cutoff, it fits a Bernoulli logistic on the region's lattice:
positives are cells that hosted an event with `origin_time < cutoff` and `mw` at or above the
target threshold. It then issues a `ForecastGrid` of **expected counts**, converting occupancy
`P` by the training-only rule

`expected_count = P * (n_events / n_positive_cells) * (horizon_days / training_days)`.

The AlarmSet helper `alarm_from_logistic` turns a fitted logistic and a declared alarm fraction
`tau` into an `AlarmSet` of the highest-P cells whose **clustering-aware** reference mass equals
`tau`. A uniform Poisson reference is refused.

## Training data

Unit tests fit on the committed ComCat California fixture
(`tests/fixtures/forecasting/comcat-california-2018-2019-m3.geojson`, USGS, public domain) in a
Ridgecrest box after the M7.1, and on the committed Gorkha 30-day slice paired with the USGS NEIC
finite-fault table (`tests/fixtures/risk/scenarios/gorkha2015/complete_inversion.fsp`). Those fits
exist so the leakage assertions fire on real timestamps. They are not results.

No data was synthesised. Every event used has an origin time before the model's cutoff, but two things
from after it did reach the scored runs: Mc and b come from a 1976 to August 2026 window, and one
Gorkha anchor may have entered ComCat 18 days after issue (§ Measured).

The two scored fits use the committed ComCat slices for the Gorkha and Kahramanmaraş aftershock
zones, everything before one day after each mainshock:

| | a | b | training events (Mc) | positive cells | M ≥ 6 anchors |
|---|---|---|---|---|---|
| Gorkha, 1,366 cells | 5.334 | −4.354 | 126 (4.4) | 78 | 7 |
| Kahramanmaraş, 1,510 cells | 5.625 | −4.312 | 300 (4.3) | 169 | 6 |

## Measured

Pre-registered in `experiments/one-neuron-gorkha-2015/` and `experiments/one-neuron-kahramanmaras-2023/`,
whose `result.json` files hold the full scores. Reference: plain ETAS issued at the same instant.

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

**Not evidence of skill:** against a spatially uniform reference the same Gorkha alarm, with the
same 5 hits, scores G = 3.49 (p = 0.014) beside its registered G = 0.37, and the Kahramanmaraş alarm
scores 8.99 beside 1.28. That contrast measures only that aftershocks happen near the mainshock.

> **Note, 2026-12-24 ([ADR-0082](../docs/adr/0082-inference-under-clustering.md), proposed).**
>
> - *The two power rows*: `power-withdrawn`. Power figure withdrawn: it treats target events as
>   independent, and events in a sequence are not (ADR-0082). The nulls themselves stand.
> - *p-values*: `interval-suspended`. Interval and p-value suspended: not shown to hold their
>   nominal level on a schedule of this length and concentration. The point value describes this
>   schedule. See ADR-0082; calibration test CAL-B decides.

- **This tests nearest-epicentre ranking, not the fitted logistic.** With one feature and a negative
  slope the coefficients above do not affect any score in the table.
- **The power and detectable gain are not bounds.** On Gorkha 48 of the 65 targets fall at or after
  the 12 May M7.3. Clustering undermines a null as much as a pass, so neither result should be read as ruling out G = 2.
- **Possible leakage.** Gorkha anchor `us20002bi4` is nearest to 13 of the 30 alarmed cells, and the
  earliest version ComCat retains is dated 18 days after issue.

`docs/COMPARATOR_ONE_NEURON.md` § Results lists every anchor, the ETAS S-test at each horizon and the
other limits.

## How it should be evaluated

AlarmSet arm: Molchan trajectory, area skill score, probability gain `G` at a pre-declared `tau`,
against a clustering-aware ETAS reference and a random alarm set matched on alarm rate and
spatial footprint. See `docs/COMPARATOR_ONE_NEURON.md`.

A spatial ML model that has not been scored against this comparator has not been scored.
