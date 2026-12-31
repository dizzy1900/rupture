# DRAFTS, UNREGISTERED: the two registrations for `era-aligned-v2`

One file for each region, because a registration names one region. **Neither is approved, complete or registered, and nothing was run.** The design
and the words for reading the result are in [era-aligned-v2-exploratory.md](../era-aligned-v2-exploratory.md); the runner is described in
[ADR-0094](../../../docs/adr/0094-recipe-comparison-runner.md) (proposed).

In `recipe_run`, the catalogue's event hash, the parts, the arms, the fits, the pairs and the numerical settings are what the runner runs, and it refuses any other value. A test holds the drafts to that. So are the region, the magnitudes of the targets and
the horizon outside it. `as_of` only has to be no earlier than the end of the last window, and `test_data_paths` and `statistical_power` are not compared with the run. **The tails, the ceilings, the background law and the prose are choices.** Any legal value there is run or copied as declared, so check them by eye: `maximum_magnitude` 8.5 for Nepal and 8.0 for Türkiye first, then `unbounded`, and `max_horizon_branching_ratio` 1.0.

## Open fields, for the owner

| Field | What to decide |
|---|---|
| `max_branching_ratio`, one for each tail | A fit whose ratio is not below it stops the whole run. See the table |
| `max_processor_hours`, one for each region | The run stops for good when it is spent. The design draft says 6 for everything; the estimate is in ADR-0094 |
| `judging_rule` | How the result will be read, or that it is a description only. It is copied into the result and never applied by the code |
| `failure_criterion` | The words of the design draft, or others |

**`background_parents` is filled in: `smoothed`**, the law the owner adopted for new forecasts on 2026-12-31 (ADR-0096). That decision does not cover scored experiments, so the owner approves it with this registration. It has no default in the
runner. Another law means changing the design draft too, and approving it again, before the run.

Branching ratios of the committed fits, from their parameters alone (version 2's are version 1's):

| Fit | bounded (8.5 Nepal, 8.0 Türkiye) | unbounded |
|---|---|---|
| Nepal 2022: published, v1, v1+0.1 | 0.681, 0.699, 0.660 | 0.689, 0.700, 0.660 |
| Nepal 2015: published, v1 | 0.665, 0.694 | 0.668, 0.694 |
| Türkiye 2022: published, v1, v1+0.1 | 0.853, 0.816, 0.788 | **1.044**, 0.827, 0.802 |

**With a ceiling of 1.0 on the unbounded tail the Türkiye run is refused**, because the published fit is supercritical there. The choices are to
leave that tail out of the Türkiye registration, or to declare a ceiling above 1.044 for it. Inside 30 days no ratio exceeds 0.57.

## To compute, on the machine that holds the catalogues

`uv run rupture evaluate recipe-inputs --region <region>` prints `catalog_content_hash` and version 2's `recipe_hash` for each arm. It decides
recipes from events before the cutoffs, fits nothing and scores nothing. It refuses a catalogue with another event hash. Version 2's hash covers its two alarms, which
need the catalogue, so it could not be filled in here.

## Then

1. Fill every `<<`, remove the header, and commit the file once as `experiments/<experiment_id>/preregistration.yaml`. This needs the owner's yes.
2. `uv run rupture evaluate recipes --experiment <experiment_id> --work-dir <dir outside git>`, with `--budget` to do it in pieces. Exit code 3 means that stages remain.
