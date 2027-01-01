# Experiments

A pre-registration is a committed file at `experiments/<id>/preregistration.yaml`. Git
ancestry is the timestamp (ADR-0056). The `validate-prereg` gate reads every such file,
checks the schema, records the file's sha256, and classifies each declared test-data
path, and the catalogue an `alarm_run` is scored on, against the registration's add-commit.

Zero registrations would be a **pass**, not a skip: the gate reports `no experiments registered`.

Scoring goes through the same check. `rupture alarm score --experiment <id>` and
`rupture alarm one-neuron --experiment <id>` refuse to run unless the registration passes and the
alarm is the one registered: region, horizon, minimum magnitude, alarm fraction, alarm model and
version, issue time and reference model. Alpha, target power, the catalogue, the simulation count and
the seed come from the registration and are not options. The score is written to
`experiments/<id>/result.json` with the registration's commit and sha256, and the gate fails a result
that does not match the file beside it. An existing `result.json` is never overwritten: a re-score that
gives the same numbers leaves it alone, and one that does not is refused.

`rupture evaluate replay --experiment <id>` makes the same check, and also requires the registered arm,
region, horizon, minimum magnitude and `as_of` (the first issue time) to be the ones it runs. It writes
`reports/replay/<id>.json` with the plan it ran, and the gate fails a report there that does not name
its registration.

`rupture evaluate simulation-noise --region <r>` makes the same check for `simulation-noise-<r>`, refuses a
catalogue other than the registered one, and never overwrites a result.

`rupture evaluate etas-i --experiment <id>` and `rupture evaluate recipes --experiment <id>` make the same check, compare each field of the
registration's `rate_run` or `recipe_run` block with what they would run, and write `experiments/<id>/result.json` once (ADR-0089 and
ADR-0094, both proposed). They describe a difference and never judge it. `rupture evaluate run` and `rupture evaluate schedule` do **not** ask for a registration.

What this does not check:

- A replay's fit cutoff, number of windows, Mc, auxiliary years, simulation count and seeds. The
  registration states them in prose only; compare them with `plan` in the report.
- The model id is what the alarm file says about itself. An alarm built from the targets and given the
  registered model id would be scored.
- Only the commit that *added* each `test_data_paths` entry is examined. Data edited afterwards,
  committed or not, does not fail the registration. The two aftershock slices are protected
  separately, by the sha256 in their `provenance.json`; the committed ETAS fits are not.

## What is registered

Ten experiments, all **weak**, because the sequences happened years before they were registered.
Two are the one-neuron comparator (`one-neuron-gorkha-2015`, `one-neuron-kahramanmaras-2023`), each
scored once and null (`docs/COMPARATOR_ONE_NEURON.md`).

Two audit the published ETAS scores for simulation noise (`simulation-noise-turkiye-eaf`,
`simulation-noise-nepal-himalaya`, [ADR-0085](../docs/adr/0085-simulation-noise-audit.md)). Both have run
and both came out *material*. They compare one model with itself, so neither outcome is evidence of skill.

The other six are ETAS vintage replays (ADR-0072), all **superseded** (ADR-0056 decision 4):

| Registration | State |
|---|---|
| `vintage-replay-etas-turkiye-30d` | scored once, 2026-12-24: **inconclusive** (unstable fit); superseded |
| `vintage-replay-etas-nepal-30d` | scored once, 2026-12-24: **inconclusive** (too little information, and a change of seed alone moved it by more than the target effect); superseded |
| `vintage-replay-etas-california-30d` | superseded, withdrawn unscored |
| `vintage-replay-etas-california-1d`, `-turkiye-1d`, `-nepal-1d` | superseded, withdrawn unscored |

A review found that their failure criterion treated "interval contains zero" as "no effect", and
that the 30-day schedules put most targets in a window where both arms have the same inputs. The
files stay as written, because a registration is never edited. Replacements named
`vintage-replay-etas-*-after-1d` are drafted in `_drafts/needs-expected-counts/` and not registered. `pipelines/replay.py`
runs them with calculated counts (ADR-0089, proposed) and refuses them without a `rate_run` block. The drafts'
README lists the fields the owner still has to fill. Registering one needs the owner's yes.

Names starting with `_` are ignored (templates, notes). `README.md` is not an experiment.
Do not put a fake experiment here to "have an example" — the YAML below is a template
in a fenced block, not a registration the gate will score.

## File format

Every field is required except `alarm_rate` and `alarm_run` (for `alarm_set` only),
`rate_run` or `recipe_run` (for `rate_forecast` only, and not both), `primary_metric` (required when there is no run block)
and `preregistration_commit` (leave it off: a file cannot name its own add-commit, and
setting it later is an in-place amendment, which fails). Extra keys are forbidden. The document is frozen after its
add-commit: later edits to the same path invalidate it, committed or not. Amendments are a **new** file.

| Field | What it is |
|---|---|
| `experiment_id` | Must match the directory name |
| `hypothesis` | One sentence, written before any result exists |
| `arm` | `rate_forecast` / `simulated_catalogues` / `alarm_set` / `hazard_function` / `state_estimate` |
| `region_id` | Test region id |
| `magnitude_min`, `magnitude_max`, `magnitude_scale` | Closed range and the named scale (e.g. `Mw (ANSS preferred)`) |
| `lead_time`, `horizon` | Durations as `7d` / `12h` / `1w` / `1y`, or ISO-8601 (`P7D`) |
| `alarm_rate` | Declared alarm fraction in `(0, 1]`; required for `alarm_set` |
| `alarm_run` | `alarm_set` only: `alarm_model_id`, `alarm_model_version`, `issue_time`, `reference_model_id`, `catalog` (repository-relative), `n_simulations`, `seed`. `rupture alarm score` refuses a registration without it. The two one-neuron files predate the block; their pipeline transcribes the same facts from their prose |
| `rate_run` | `rate_forecast` only: the count method, background law, maximum magnitude, branching ceilings and judging rule of a comparison with calculated counts (ADR-0089, proposed). `rupture evaluate etas-i` refuses a registration without it; a vintage replay without it simulates. Drafts are in `_drafts/needs-expected-counts/` |
| `recipe_run` | `rate_forecast` only: a comparison of baseline recipes, declared field by field, with no default for any of them (ADR-0094, proposed). `rupture evaluate recipes` refuses a registration without it. Two drafts show the format, in `_drafts/era-aligned-v2/` |
| `primary_metric` | Only without a run block, which fixes the scorer itself: `information_gain_per_event`, `probability_gain_at_declared_alarm_fraction`, `area_skill_score`, or `no_skill_claim` for an audit. The result must repeat it (ADR-0095) |
| `scoring_rule` | How the arm will be scored. Naming AUC, accuracy, F1, RMSE, MAE, the parimutuel score or a random split here, or in the hypothesis, failure criterion, data vintage, stated effect or judging rule, is refused, even to say it is not used: put that in a YAML comment |
| `reference_baseline` | The adversary the claim must beat (ADR-0059). "None", chance or a uniform rate is refused, except under `no_skill_claim` |
| `as_of` | UTC instant for the evaluation vintage (quote it, e.g. `"2026-01-01T00:00:00Z"`) |
| `data_vintage` | Prose description of that vintage |
| `statistical_power` | `alpha`, `target_power`, and `effect` (the named alternative) |
| `failure_criterion` | What result would count as the hypothesis being wrong |
| `test_data_paths` | Repository-relative paths whose *add* commits are C_D. A built catalogue is not in git, so for a rate forecast name the committed ETAS schedule for the region, as `simulation-noise-nepal-himalaya` does. The `alarm_run` catalogue is checked whether or not it is listed. `[]` if the test data does not exist yet (prospective): with no `alarm_run` either, ancestry is then vacuous |
| `preregistration_commit` | Optional, and normally absent. The gate never writes it. When set, it must equal the file's unique add-commit or the gate fails |

Ancestry. An experiment with several data paths takes the weakest label among them:

- **strong** — the registration commit is an ancestor of the data commit.
- **weak (data predates registration)** — the data was already in the tree. Most of what
  rupture can do under the pseudo-prospective protocol is this, and the label says so.
- **unverified (the scored catalogue is not in git)** — the `alarm_run` catalogue has no commit, so
  git cannot show whether it existed before the registration. `data/catalogs/` is git-ignored, so
  every experiment scored from there gets this label at best.
- **vacuous (no test data in git at registration)** — no data path is declared at all.
- **fail** — an in-place amendment, a path with more than one add-commit (deleted and
  re-added), a `preregistration_commit` that is not the add-commit, or registration and
  data on divergent histories (neither commit is an ancestor of the other).
- **error** — git failed, the clone is shallow, or an object is missing (exit 128). A
  shallow clone is an error, not a skip. CI must use `fetch-depth: 0`.

## Template (not a registered experiment)

```yaml
experiment_id: example-template
hypothesis: >
  An ETAS-matched random alarm set has area skill consistent with one half at 7-day
  lead for M ≥ 6 in California.
arm: alarm_set
region_id: california
magnitude_min: 6.0
magnitude_max: 9.0
magnitude_scale: Mw (ANSS preferred)
lead_time: 7d
horizon: 30d
alarm_rate: 0.05
alarm_run:
  alarm_model_id: etas-matched-random
  alarm_model_version: 0.1.0
  issue_time: "2026-02-01T00:00:00Z"
  reference_model_id: etas-mizrahi
  catalog: data/catalogs/california
  n_simulations: 10000
  seed: 1
scoring_rule: molchan_area_skill
reference_baseline: >
  ETAS-derived alarms and a random alarm set matched on alarm rate and spatial footprint
as_of: "2026-04-01T00:00:00Z"
data_vintage: >
  ComCat as retrieved at the as_of instant, after the window closes, and built into
  data/catalogs/california.
statistical_power:
  alpha: 0.05
  target_power: 0.8
  effect: probability gain G=2 against the clustering-aware reference
failure_criterion: >
  Area skill score consistent with 0.5, or a minimum detectable G greater than 2 at
  the declared alarm rate.
test_data_paths: []  # the target catalogue does not exist yet; labelled "unverified", see above
# preregistration_commit: omit; the gate derives C_P from git
```
