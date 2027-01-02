# Architecture decision records

One file per decision. A settled ADR is not relitigated in a PR; write a new ADR that supersedes
it and update the Status of the old one. Format: Status / Date / Context / Decision /
Consequences / Alternatives considered. All dates UTC.

`accepted (amended <date>)` means the decision stands and a later ADR changes how it must be read;
the amending ADRs are named in a dated Amendment section at the foot of the file. ADR-0053 to
ADR-0062 record the 2026-09-04 re-aim at earthquake prediction. Numbering runs from 0053 because
0051 and 0052 were already taken; 0036–0038 were never issued (the numbers were consumed by a
parallel-branch renumbering) and the gap is left rather than back-filled. 0068–0070 were
reserved for parallel worktrees and never issued; that gap is left the same way.

| ADR | Title | Status |
|---|---|---|
| [0001](0001-self-contained-repo-conventions.md) | Self-contained repository conventions | accepted |
| [0002](0002-hexagonal-architecture.md) | Hexagonal architecture (ports and adapters) | accepted (amended 2026-09-13) |
| [0003](0003-python-toolchain.md) | Python 3.12, uv, ruff, mypy --strict, pytest with sockets disabled | accepted |
| [0004](0004-catalogue-sources-obspy-comcat-geojson.md) | Catalogue sources: obspy FDSN for ComCat and ISC; ComCat GeoJSON to keep `type`; libcomcat optional | accepted |
| [0005](0005-isc-gem-csv-ingestion.md) | ISC-GEM CSV ingestion via a manual, form-gated download | accepted |
| [0006](0006-gcmt-ndk-parser.md) | In-house GCMT NDK parser | accepted |
| [0007](0007-gem-global-active-faults.md) | GEM Global Active Faults as the fault database (CC-BY-SA-4.0) | accepted |
| [0008](0008-openquake-source-models-per-region.md) | OpenQuake source models per region: ESHM20 for Türkiye; California and Nepal gaps | accepted |
| [0009](0009-etas-baseline.md) | ETAS baseline is the `etas` package (Mizrahi et al.) at a pinned commit | accepted (amended 2026-09-04) |
| [0010](0010-pycsep-evaluation.md) | pycsep 0.8.0 for CSEP tests and containers | accepted (amended 2026-09-04) |
| [0011](0011-openquake-docker.md) | OpenQuake engine via the pinned Docker image `openquake/engine:3.26.2` | accepted |
| [0012](0012-data-layer.md) | Data layer: GeoParquet, zarr, STAC, pydantic v2, DVC | accepted |
| [0013](0013-contracts-json-schema.md) | Contracts as versioned JSON Schema exported from pydantic | accepted |
| [0014](0014-serac-coordination.md) | Coordination with the sibling `serac` by shared schema files | accepted |
| [0015](0015-pseudo-prospective-evaluation.md) | Pseudo-prospective evaluation with a hard 2022-01-01 cutoff | accepted (amended 2026-09-04) |
| [0016](0016-deployment-docker-image-and-job-manifests.md) | Deployment unit is a plain Docker image; portable job manifests with `aws:` annotations | accepted |
| [0017](0017-catalogue-homogenisation-rules.md) | Catalogue homogenisation rules: precedence, association windows, magnitude conversions | accepted |
| [0018](0018-etas-issuance-without-refit.md) | Issuing ETAS forecasts from a stored fit without refitting | accepted (amended 2026-12-31) |
| [0019](0019-target-thresholds-and-california-magnitude-policy.md) | Target thresholds follow the published Mc; California magnitude policy | accepted (amended 2026-09-04) |
| [0020](0020-ground-motion-two-adapters.md) | A `GroundMotionEngine` port with two adapters | accepted |
| [0021](0021-avoided-loss-v1-serac-reconciliation.md) | Avoided loss v1 — reconciliation with the sibling `serac` | accepted |
| [0022](0022-leakage-engineering-for-learned-models.md) | Leakage engineering for learned models | accepted (amended 2026-09-04) |
| [0023](0023-tracker-adapters.md) | Experiment tracking adapters | accepted |
| [0024](0024-hydropower-damage-state-decomposition.md) | Hydropower damage-state decomposition, and what is published versus assumed | accepted |
| [0025](0025-avoided-loss-intervention-models-and-scenarios.md) | Intervention models, the replacement-cost basis, and how the scenarios are built | accepted |
| [0026](0026-usgs-ground-failure-models.md) | USGS ground-failure models: which two, and where their coefficients come from | accepted |
| [0027](0027-serac-slope-units.md) | serac slope units: the file contract, the fixture-fallback rule, and the threshold | accepted |
| [0028](0028-operational-aftershock-forecast-service.md) | Operational aftershock forecast service: sequence window, refit schedule, fixed b, Poisson summary | accepted |
| [0029](0029-neural-point-process-challenger-and-shared-dataset-layer.md) | The C1a challenger is a neural-kernel Hawkes process, on a shared dataset layer | accepted |
| [0030](0030-openquake-runner-design.md) | OpenQuake runner: docker CLI via subprocess, demo-first validation, skip semantics | accepted |
| [0031](0031-gridded-spatio-temporal-challenger.md) | C1b is a small ConvLSTM over rasterised seismicity plus static covariates | accepted |
| [0032](0032-log-linear-ensemble.md) | The ensemble is a log-linear pool, weights fitted on a validation window, rates floored relatively | accepted |
| [0033](0033-gsim-coefficient-provenance-and-licence.md) | GSIM coefficient provenance and the AGPL question | accepted |
| [0034](0034-cite-published-titles-verbatim.md) | The banned-language allowlist admits published paper titles | superseded |
| [0035](0035-models-data-seam.md) | The `models/data` seam between the two challengers | accepted |
| [0039](0039-gem-exposure-licence.md) | GEM's global exposure and vulnerability models are not openly licensed | accepted |
| [0040](0040-promotion-rule-single-encoding.md) | Condition 2 of the promotion rule is the schedule-pooled paired T-test, and the rule is encoded once | accepted (amended 2026-09-04) |
| [0041](0041-what-the-challenger-evaluation-does-not-cover.md) | What the challenger evaluation does not cover, and why it was not approximated | accepted |
| [0042](0042-stochastic-event-sets-and-expected-annual-loss.md) | Stochastic event sets from F1, and expected annual loss | accepted |
| [0043](0043-gsim-logic-tree-and-openquake-event-based.md) | A GSIM logic tree, and the engine's event-based path | accepted |
| [0044](0044-shutdown-warning-time-and-the-anchored-pair-crossing.md) | The automated shutdown depends on warning time, and the anchored pair crosses | accepted |
| [0045](0045-one-http-service-and-an-executed-refit-schedule.md) | One HTTP service, the grid over HTTP, and a refit schedule something actually runs | accepted |
| [0046](0046-etas-log-likelihood.md) | The ETAS log-likelihood rupture persists | accepted (amended 2026-12-24) |
| [0047](0047-classical-psha-job-derived-from-the-source-model-manifest.md) | A classical PSHA job is derived from the source-model manifest, not written by hand | accepted |
| [0048](0048-licence-and-ci-platform.md) | Apache-2.0 as the repository licence, GitHub Actions as the CI platform, and a gate-coverage ratchet | accepted |
| [0049](0049-report-figures-from-committed-evidence.md) | Report figures are rendered from committed evidence, never from a model | accepted (amended 2026-09-13) |
| [0050](0050-learned-ground-failure-hook.md) | a documented hook for a learned global ground-failure model, not trained here | accepted |
| [0051](0051-chamoli-ronti-scenario.md) | the Chamoli / Ronti scenario case: how a scenario without a published answer is built | accepted |
| [0052](0052-cascade-exposure-geoparquet.md) | CascadeExposure as GeoParquet: geometry, and the caveat in the file's metadata | accepted |
| [0053](0053-rupture-targets-earthquake-prediction.md) | Rupture targets earthquake prediction: what was removed, what was kept, and what would make it the wrong call | accepted |
| [0054](0054-latency-aware-observation-sources.md) | Observation sources are latency-aware: `available_as_of(t)`, not `before(t)` | accepted |
| [0055](0055-hypothesis-sum-type-and-scorer-registry.md) | A hypothesis is a sum type, and every arm has a registered scorer | accepted |
| [0056](0056-preregistration-by-git-ancestry.md) | Pre-registration is enforced mechanically, by git ancestry | accepted (amended 2026-12-24) |
| [0057](0057-prospective-open-benchmark.md) | A continuously-running prospective open benchmark | proposed |
| [0058](0058-evidence-status-vocabulary.md) | The evidence-status vocabulary, and the `negative-result` category it was missing | accepted |
| [0059](0059-reference-baseline-set.md) | The reference baseline set, and ETAS-I for any sub-completeness claim | accepted |
| [0060](0060-completeness-as-a-field.md) | Completeness is a field, Mc(x, t), and it ships with every catalogue | accepted |
| [0061](0061-interoperate-with-csep-do-not-fork.md) | Interoperate with CSEP and the existing benchmarks; do not fork them | accepted |
| [0062](0062-third-party-licence-quarantine.md) | No explicit grant means all rights reserved: the third-party licence quarantine | accepted (amended 2026-12-25) |
| [0063](0063-alarm-scorer-implementation.md) | The alarm scorer: reference-first, powered, and written to be upstreamed | accepted |
| [0064](0064-data-vintage-and-the-second-clock.md) | Data vintage is a property of every observation, and it is measured before it is enforced | accepted |
| [0065](0065-block-bootstrap-intervals.md) | Intervals resample blocks of windows, because earthquakes are not independent | accepted |
| [0066](0066-etas-i.md) | ETAS-I: a declared Mc(t), an opt-in inversion, and a fit that is not a forecast | accepted (amended 2026-12-24) |
| [0067](0067-ngl-gnss-observation-source.md) | NGL GNSS as the first continuous ObservationSource | accepted (amended 2026-12-24) |
| [0071](0071-reporting-and-adapter-family-contracts.md) | Import-linter contracts for reporting and the remaining adapter families | accepted (amended 2026-09-27) |
| [0072](0072-comcat-stored-history-as-a-vintage.md) | ComCat's stored product history is a past vintage, from March 2013 | accepted |
| [0073](0073-etas-i-issuance-and-likelihood.md) | ETAS-I can be issued; its likelihood is still refused, and why | proposed |
| [0074](0074-catalogue-derived-completeness-field.md) | A completeness field estimated from the catalogue, and what it could not show | accepted |
| [0075](0075-earthquakenpp-adapter-and-split-policy.md) | EarthquakeNPP is read at a pinned commit; its split dates are kept, its counts are not | proposed (item 10 accepted) |
| [0076](0076-geodetic-detectability-harness.md) | A geodetic detectability harness: linear, held out, and calibrated on its own noise | proposed |
| [0077](0077-etas-expected-counts.md) | The ETAS expected count is calculated, not simulated | proposed; in use for new forecasts (0096) |
| [0078](0078-recorded-event-log-score.md) | The recorded-event log score: what is scored where a catalogue is incomplete, and what it is not | proposed |
| [0079](0079-magnitude-cap-and-source-weight.md) | Source weights come from a bounded magnitude law, and α ≥ β is admitted under one | proposed |
| [0080](0080-magnitude-tail-declared-corner.md) | The magnitude tail: a declared, dated corner by plate-boundary class, tapered and not truncated | proposed |
| [0081](0081-prospective-forecast-ledger.md) | A small ledger of forecasts sealed before the earthquakes | proposed |
| [0082](0082-inference-under-clustering.md) | Inference under clustering: ranks in a simulated reference set, no preference rule, and no interval until one is shown to hold its level | proposed |
| [0083](0083-batched-etas-simulator.md) | Many ETAS continuations drawn together from the package's law | proposed |
| [0084](0084-era-aligned-baseline-recipe.md) | A regional ETAS recipe that decides its own inputs before the cutoff | proposed (not for adoption as designed) |
| [0085](0085-simulation-noise-audit.md) | The published ETAS scores are audited for simulation noise, and are not replaced | proposed |
| [0086](0086-models-do-not-import-pipelines.md) | Models do not import pipelines, without exceptions | proposed |
| [0087](0087-one-background-law.md) | One background law for the background and for the parents of its descendants, as an opt-in | proposed; in use for new forecasts (0096) |
| [0088](0088-fast-recorded-event-score.md) | A fast pass for the recorded-event score, held to the exact one | proposed |
| [0089](0089-calculated-comparison-runs.md) | Comparisons of ETAS forecasts can run on calculated counts, declared field by field, and are described and not judged | proposed |
| [0090](0090-era-aligned-v2.md) | `era-aligned-v2`: the early years leave the rate and stay in the map, and nothing else changes | proposed |
| [0091](0091-recorded-event-gradients.md) | Analytic derivatives of the recorded-event score | proposed |
| [0092](0092-background-map-of-e2.md) | The background map of E2 in the recorded-event score | proposed |
| [0093](0093-etas-i-declared-maximum.md) | ETAS and ETAS-I under one declared maximum magnitude, in the fit and in the forecast | proposed |
| [0094](0094-recipe-comparison-runner.md) | A runner that compares baseline recipes on calculated counts, and refuses what was not registered | proposed |
| [0095](0095-refuse-metrics-that-reward-no-skill.md) | A metric is refused when a forecast with no skill can score well on it | proposed |
| [0096](0096-new-forecasts-calculated-one-law.md) | New ETAS forecasts are calculated, with one smoothed background law | accepted |
| [0097](0097-first-fit-protocol.md) | The protocol for the first fit of E0, E1 and E2 to real rows: starts, floors, stops, and what it may not be used to claim | proposed |
| [0098](0098-omori-integral-at-small-omega.md) | The Omori integral is extrapolated, not divided, where omega is just above zero | proposed |
| [0099](0099-judging-spatial-comparisons.md) | Judging forecasts that differ in where they put events: on simulated quiet schedules, out of reach for ETAS-I with the Nepal fits; one method fails, one is not ruled out | proposed |
| [0100](0100-tapered-magnitudes-in-the-programs.md) | Tapered magnitudes in the calculated counts and the batched simulator, as an option | proposed |
| [0101](0101-gate-chain-and-adaptive-comparators.md) | The gates of the T5 forecaster could seldom be passed as written, in simulation; the adaptive comparators C1, C2 and C3 are built | proposed |
| [0102](0102-t5-on-whole-sequences.md) | T5 asks whether adapting to each sequence pays, and may end in a measurement, not a win | proposed |
| [0103](0103-fitted-etas-i-and-missing-events.md) | In two synthetic worlds, telling the fit about missing events helps and ETAS-I's source weight does not; what gate S2(a) could ask instead | proposed |
| [0104](0104-programme-order-by-power.md) | The programme is ordered by what can be detected, and a claim needs an exact test or stays a description | proposed |
| [0105](0105-predictability-budget.md) | The predictability budget describes ETAS; no way was found to measure what is left beyond it, so gains are reported in pairs alone | accepted |
| [0106](0106-sequence-measurement-check.md) | On synthetic catalogues the per-sequence measurement of T5 shows almost no false gain; it may be put to the owner, and waiting is advised | proposed |
| [0107](0107-positive-targets.md) | Counting only events larger than the last one needs no completeness curve, but is left out of the first fit | accepted |
| [0108](0108-eepas-null.md) | EEPAS is to be scored against a sharp fixed map and lagged ETAS, not PPE alone; no test on the 19 published earthquakes (SYNTHETIC study, one mark failed, no verdict) | accepted |
| [0109](0109-sequence-wrong-curve.md) | Told a badly wrong completeness curve, the per-sequence measurement of T5 was not found to mislead, narrowly in one condition; a base whose `α` is 0.3 too high does mislead; waiting is still advised (SYNTHETIC) | proposed |
| [0110](0110-waveform-index-reading-and-null.md) | The 45-minute waveform index could not be repeated from its main text, earlier papers and code; a later test first repeats the authors' values and is judged against a plain count (reading, and a SYNTHETIC study with one mark failed and no verdict) | accepted |
| [0111](0111-practice-worlds.md) | Practice worlds, made-up catalogues with a known law, are an optional first step for a new model; on them the repository's network finds one planted pattern of two and shows no false gain (SYNTHETIC) | accepted |
| [0112](0112-traffic-light-null.md) | With a b that never changes, the traffic-light procedure's colours depend on an unprinted value rule, on the length of the sequence and on missing early aftershocks; a later test fixes the rule beforehand (reading, and a SYNTHETIC study with all marks met) | accepted |
| [0113](0113-pretrained-network.md) | A network trained beforehand on made-up catalogues finds both planted patterns from 125 events, as plain models told the same do, keeps a lead only where it learned the catalogue's gaps, and loses outside what it practised; it does not go to real earthquakes (SYNTHETIC) | proposed |
| [0114](0114-sequence-go-or-stop.md) | T5's one measurement on 1990 to 1998 is not made: no use for the number was found and one reading cannot tell well enough, though the tool did not mislead in what was tried; only a named use reopens it (SYNTHETIC) | proposed |
| [0115](0115-magnitude-dependence-null.md) | With independent magnitudes the published gain for a parent-dependent magnitude law did not come out in plain invented catalogues and came out seldom in sequence-rich ones, with or without the law planted; no verdict, one mark failed; a real test sets its threshold from its own null (SYNTHETIC) | proposed |
| [0116](0116-ledger-weaknesses.md) | The forecast ledger (still off) judges place only, counts as disclosed only what follows in the chain, and lets a registration say what quitting means; amends 0081 | proposed |
| [0117](0117-told-beforehand.md) | One plain model told beforehand beats fitted ETAS when events are few, as the models before it do; told wrong it loses to an ETAS told no range in four of six laws, and its warning is silent where it loses; no told model is a comparator for a real region yet (SYNTHETIC) | proposed |
| [0118](0118-search-by-cases.md) | A search by where independent cases are many found no experiment on real earthquakes that could be a go; a review counts cases first, and a blind count that prints only "enough" or "not enough" becomes a defined step; adds to 0104 (a reading; no earthquake read or counted) | proposed |
| [0120](0120-larger-aftershock-chance.md) | The aftershock table's chance of an equal or larger earthquake is read as the USGS software averages it; one zone-robust test of it passed the marks on made-up worlds, for ties up to one half, and fails where zones are not independent of each other; the blind count is not asked for, since no use is named (SYNTHETIC; no earthquake read or counted) | proposed |
