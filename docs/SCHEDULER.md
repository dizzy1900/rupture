# Scheduler: daily issuance and rolling evaluation

This page describes how rupture's forecasts are issued and scored on a calendar. It is a
description, not an implementation: Prompt 1 ships the commands and the pseudo-prospective runner
(`rupture evaluate schedule`), and ADR-0016 fixes that the scheduler itself is platform glue
around portable job manifests in `infra/jobs/`. the
schedule issues rate forecasts and records how they scored.

## Cadence

| Job | When (UTC) | Command |
|---|---|---|
| Catalogue refresh | daily, 02:00 | `rupture catalog build --region <r> --from <start> --to <today>` |
| Issue forecasts | daily, 03:00, per region and horizon (1 d, 7 d, 30 d) | `rupture forecast issue --model etas --region <r> --horizon <h> --issue <today>T00:00:00Z` (calculated, so no seed: ADR-0096) |
| Score closed windows | daily, 03:30 | `rupture evaluate run --forecast <id>` for every archived forecast whose window closed before the catalogue end and has no result yet. **Needs a committed registration and the owner's yes for calculated forecasts (ADR-0096); the command does not check** |
| Refit | 1 January, 01:00 (before that day's issuance), per region | `rupture forecast fit --model etas --region <r> --cutoff <year>-01-01T00:00:00Z` |
| Schedule report | after each scoring run | `rupture evaluate schedule --region <r> --model etas --from 2022-01-01T00:00:00Z --to <today> --step 30d` (re-uses archived fits and forecasts; re-scores nothing that has a result). It simulates its own forecasts and does not read the calculated ones issued above |

The 365 d horizon is issued at refit boundaries only.

## Daily vintage snapshots: drafted, not enabled

`rupture catalog snapshot --region <r> --store <dir>` stores what each provider served that day
(ADR-0072). Nothing runs it. It waits on one decision: where the store lives.

**The store has to be private.** A California response holds solutions contributed by regional
networks, for which no redistribution grant was found, and any region's may. A public repository or
a Zenodo deposit would publish them, so neither is open until there is such a grant, or a filter
that removes those solutions, which is not written. The same goes for the project's DVC remote if it
gets the public read URL that `docs/DEPLOYMENT.md` recommends: the store then needs a bucket of its
own. The command refuses a store inside a git repository that would track it, which also rules out
committing each day to a private data repository.

It matters most for ISC and GCMT, which serve no past versions, so an uncaptured day is lost for
good. ComCat keeps its own history; a snapshot of it measures how late ComCat serves a change and
which versions it never kept.

**Size.** The three test regions came to about 115 KB compressed on 2026-12-24: ComCat's changed
records 32 KB, the ISC trailing two years 20 KB, the GCMT quick file 63 KB. That is at most
42 MB a year, less in practice because an unchanged response is stored once. A day after a large
earthquake will be bigger; that has not been measured.

| Option | Cost | For | Against |
|---|---|---|---|
| **A. Private S3 bucket with Object Lock, run by AWS Batch** | storage under 1 US cent a month at about 0.023 USD/GB-month, plus a few seconds of Fargate a day (list prices, not checked against a bill) | Write-once storage, reliable schedule | Needs an AWS account, a role and someone to pay and watch it. The timestamp is only as trusted as the account |
| **B. A cron job on a lab machine, pushed to a private DVC remote** | nothing | Works today | Misses every day the machine is off, and a missed day cannot be refilled. No outside timestamp |

A is the more dependable of the two. Whichever is chosen, alert on a non-zero exit. The command
exits 1 when any provider fails or when ComCat's answer is cut off at its row limit, after recording
the failure in the manifest.

## Idempotence

Every job is safe to re-run:

- a forecast is keyed by `ForecastGrid.id = <model>-<region>-<issue>-<horizon>-smoothed-parents`; re-issuing the
  same id overwrites the zarr store and STAC item with the same counts (same fit, same history; a
  simulated grid, whose id lacks the ending, also needs the same seed);
- a fit is keyed by `(region, cutoff)` under `baselines/etas/<region>/`; the refit job skips when
  a converged fit with that cutoff exists *and* its `training_catalog_hash` equals the hash of the
  training slice cut from the catalogue in hand (a mismatch is an error, not a silent reuse);
- scoring writes `reports/eval/<forecast_id>/results-<hash12>.json` plus a `<hash12>/` bundle
  (`target.parquet`, plots, `summary.json`) where `hash12` is the target slice hash; a window
  whose results file for the current target hash exists is skipped and the stored results are
  reused; a revised catalogue gives a new hash and a new file next to the old one (protocol § 9),
  never an overwrite; `latest.json` points at the newest;
- the run log (`data/forecasts/<region>/runs.jsonl`) is append-only; duplicates carry distinct
  `run_id`s and are harmless.

Cron-style triggers therefore need no locking beyond "one instance per region at a time".

## Inputs

- `data/regions/<region>/region.json` — polygon, thresholds, fitted Mc (catalog-engineer).
- `data/catalogs/<region>/` — `events.parquet`, `catalog.meta.json`, `homogenisation_log.jsonl`.
- `baselines/etas/<region>/` — the current fit (`fit_result.json`, `parameters.json`,
  `diagnostics.json`).
- No seed: `forecast issue` calculates, so the same inputs give the same grid (ADR-0096). Only `--counts simulated` takes
  one; the convention for it was the issue date as `yyyymmdd`.

## Refit calendar

Refits happen only at declared boundaries — 1 January 00:00:00 UTC of each year (protocol § 6,
ADR-0015) — using events with `origin_time < boundary`. Each refit is logged as a `refit` run
record with the boundary, the new `parameter_snapshot_hash` and the training catalogue hash, and
`parameters.json` in `baselines/` is DVC-versioned so every past parameter set stays retrievable.
Between boundaries `parameter_snapshot_hash` is constant; the schedule runner fails otherwise. An
out-of-calendar refit (for example after a network change alters Mc) needs an ADR before it runs.

## What is archived

| Artefact | Location | Versioning |
|---|---|---|
| Forecast grids | `data/forecasts/<region>/<model>/<id>.zarr` + `<id>.stac.json`; `collection.json` per directory | DVC |
| Fits | `baselines/etas/<region>/` | DVC |
| Results | `reports/eval/<forecast_id>/results-<hash12>.json`, `latest.json`, `<hash12>/{target.parquet,summary.json,*.png}` | not committed; schedule reports that inform `RELEASE_STATUS.md` are DVC-tracked |
| Schedule aggregates | `reports/eval/schedule-<region>-<model>.json` | DVC |
| Run log | `data/forecasts/<region>/runs.jsonl` | DVC |

Archiving the grid *before* its window opens is what turns the pseudo-prospective replay into a
prospective record; the STAC item's `datetime` is the issue time, and the file's mtime is the
proof.

## Failure handling

- **Catalogue refresh fails** (network, provider outage): issuance still runs on the last good
  catalogue and the run record notes the catalogue build hash used; scoring is deferred, never
  performed against a partial catalogue.
- **Fit does not converge**: the EM loop is capped (default 200 iterations or 30 minutes,
  `MizrahiETAS(max_iterations=, max_seconds=)`), so a stuck inversion returns rather than hangs.
  The fit is persisted with `converged=false` and `diagnostics.converged_reason` naming the cap,
  the refit record says so, issuance refuses to use it and keeps the previous converged fit; the
  on-call reviewer files an ADR if the previous fit is to be kept past the boundary.
- **Issuance fails** (for example the history contains an event at or after the issue time
  because of a clock or timezone error): `LeakageError`, non-zero exit, no grid written. Nothing
  downstream runs for that region that day.
- **The forecast is refused** because the fit has no finite or trustworthy mean, for example more than one direct
  offspring per event inside the horizon (ADR-0077, ADR-0096): non-zero exit with the reason, no grid that day. Nothing
  falls back to a simulation.
- **Scoring fails** for one forecast: that forecast is left without a result and is retried on
  the next run; other forecasts are unaffected.
- **Plots cannot be produced** (headless, missing fonts): the result JSON is still written and
  `summary.json` lists the skipped plots with the reason.
- Every failure is a non-zero exit with the exception text in the job log; there is no silent
  skip.

## Job manifests (`infra/jobs/`, ADR-0016)

| Manifest | Purpose |
|---|---|
| `build-catalog.yaml` | daily catalogue refresh per region |
| `fit-etas.yaml` | yearly refit per region |
| `issue-forecast.yaml` | daily issuance per region and horizon |
| `evaluate-schedule.yaml` | scoring of closed windows and the schedule report |
| `oq-classical.yaml` | hazard runs (hazard-engineer) |

Each manifest carries `name`, `image`, `command`, `inputs`/`outputs` (DVC paths), `resources`,
an informational `schedule` and an `aws:` annotation block. The scheduler that fires them (cron,
AWS Batch/EventBridge, or a laptop `make`) is outside the repository.
