# Drafts of comparisons with calculated expected counts

Nothing here is registered and nothing here has been scored. Both arms of each draft use expected counts that are
calculated, not simulated (ADR-0077). The runners exist and have run on SYNTHETIC catalogues only
([ADR-0089](../../../docs/adr/0089-calculated-comparison-runs.md), proposed). They refuse every one of these
experiments until its registration is committed.

| Draft | Question | Runner |
|---|---|---|
| `etas-i-vs-etas-{nepal-himalaya,turkiye-eaf}` | Does ETAS-I place target events better than plain ETAS? | `rupture evaluate etas-i --experiment <id> --work-dir <dir>` |
| `vintage-replay-etas-{nepal,turkiye,california}-after-1d` | How much skill comes from later revisions of the catalogue, counting only windows after the first mainshock? They replace registrations withdrawn unscored | `rupture evaluate replay --experiment <id>` |

`etas_i_comparison.draft.py` is the first draft of the ETAS-I runner. It simulates, is replaced, and must not be used.

## What the owner still has to choose

Each choice is a `<<OWNER: ...>>` field in the drafts. A registration that still holds one is refused.

| Field | In | The choice |
|---|---|---|
| `rate_run.catalog_content_hash` | ETAS-I drafts | Not a choice, but only a machine that holds the private catalogue can compute it (below) |
| `rate_run.background_parents` | all five | `uniform`, as published, or `smoothed` (ADR-0087, proposed). Both can be run since pull request 38. The owner chose `smoothed` for new forecasts (ADR-0096), which decides nothing here. Every result records it |
| `rate_run.maximum_magnitude` | three replays | A number, or `unbounded`. The ETAS-I drafts say `unbounded`. A number is possible there too since ADR-0093 (proposed), and changes three fields together (below) |
| `rate_run.max_branching_ratio` | all five | The ceiling below which a fitted law must lie. 1.0 refuses every supercritical law |
| `rate_run.max_horizon_branching_ratio` | all five | The same for direct offspring inside one window. ADR-0077 recommends 1.0 |
| `rate_run.judging_rule` | all five | How the result will be read, or that it is a description only. No interval method is available (ADR-0082). The text is copied into the result and no code acts on it |
| `failure_criterion`, first sentence | all five | What would count against the hypothesis, or that nothing can yet |

The owner also decides whether to register each one at all.

## Two of them cannot run at a ceiling of 1.0

These are branching ratios of fits that already exist, from their stored parameters. Nothing was scored.

| Fit | No maximum | Maximum 9.5 | 9.0 | 8.5 | 8.0 |
|---|---:|---:|---:|---:|---:|
| Nepal, ETAS, 2022-01-01 to 2026-01-01 (5 fits) | 0.689–0.712 | 0.686–0.708 | 0.684–0.705 | 0.681–0.701 | 0.675–0.694 |
| Nepal, ETAS-I, 2022-01-01 | 0.642 | needs a refit | needs a refit | needs a refit | needs a refit |
| Türkiye, ETAS, 2022-01-01 | **1.044** | 0.946 | 0.922 | 0.891 | 0.853 |
| Türkiye, ETAS, 2023-01-01 | **1.016** | 0.931 | 0.908 | 0.880 | 0.844 |
| Türkiye, ETAS, 2024-01-01 to 2026-01-01 (3 fits) | 0.804–0.811 | 0.796–0.803 | 0.791–0.799 | 0.785–0.793 | 0.775–0.783 |
| Türkiye, ETAS-I, 2022-01-01, maximum in the fit too (ADR-0093) | **1.044** | 0.947 | 0.923 | 0.894 | 0.858 |
| Replay, Nepal, both arms | 0.814 | 0.812 | 0.811 | 0.808 | 0.803 |
| Replay, Türkiye, today's catalogue | **3.920** | **1.494** | **1.381** | **1.264** | **1.141** |
| Replay, Türkiye, as of 2023-02-01 | **4.124** | **1.510** | **1.396** | **1.276** | **1.151** |

- **`etas-i-vs-etas-turkiye-eaf`:** without a maximum the laws at 2022-01-01 and 2023-01-01 are supercritical. Every
  maximum in the table brings both arms below 1 at 2022-01-01. Since ADR-0093 (proposed) the runner accepts a maximum. Three
  fields then change together: `maximum_magnitude`, `model_id: etas-i-mizrahi-bounded` and
  `reference_model_id: etas-mizrahi-bounded`. Both arms are refitted with the maximum. A maximum below 7.8, the
  size of the February 2023 mainshock, is refused; choosing 7.8 because of that earthquake would be leakage. The ETAS-I fits after 2022 have not been made, with or without a
  maximum, so a ceiling of 1.0 may still refuse the run. The alternative is a `max_branching_ratio` above 1.044 without one.
- **`vintage-replay-etas-turkiye-after-1d`:** both fits stay supercritical at every maximum in the table. It needs a
  maximum magnitude **and** a `max_branching_ratio` above 1. The direct offspring inside one day are then below 1.

A supercritical law still has a finite calculated mean over a finite window. The ceiling is a judgement about which
laws to trust, not a limit of the arithmetic.

## Before registering

1. The two ETAS-I comparisons need the catalogues whose event hashes are in their drafts. They are not public and are
   not in the repository. `catalog_event_hash` covers event ids and times only, so the content hash, which also
   covers places, magnitudes and types, has to be computed there and filled in. **Check first that the catalogue is
   the one behind the published fits**, because nothing in the runner does: make the plain ETAS fit at 2022-01-01 in a
   scratch folder and compare its `parameter_snapshot_hash` with the published one, Nepal `bcd6f66f8bb3...`, Türkiye
   `f0b0865d9603...` (first window of `reports/protocol/<region>/eval/schedule-<region>-etas-mizrahi.json`). If they
   differ, do not register.

   ```bash
   uv run rupture forecast fit --region <region> --cutoff 2022-01-01T00:00:00Z --catalog data/catalogs/<region> --max-seconds 21600 --baselines <scratch>
   ```

   Then the hash:

   ```bash
   uv run python -c "import sys; from pathlib import Path; from rupture.pipelines.io import load_catalog; from rupture.pipelines.calculated_comparison import catalogue_content_hash as h; print(h(load_catalog(Path(sys.argv[1]))))" data/catalogs/<region>
   ```
2. The California replay needs `rupture catalog download-history california-2018-2019`, about 466 MB, never committed.
3. Replace the open fields, delete the draft header, and commit the file once as
   `experiments/<id>/preregistration.yaml`, before anything is scored. It can never be edited afterwards.

`etas-i-fits/` holds the two ETAS-I fits at 2022-01-01 (`docs/ETAS_BASELINE.md` § ETAS-I): fitted values and
counts, no earthquake rows. The plain ETAS fits beside them are under
`reports/simulation-noise/work/*/etas/<region>/fits/`. The runner makes its own fits in `--work-dir`, and uses one it
finds there only if the catalogue, region, model, cutoff and every fit setting recorded beside it are the ones it needs.
