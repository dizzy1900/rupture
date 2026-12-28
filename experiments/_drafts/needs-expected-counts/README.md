# Drafts that wait for calculated expected counts

Nothing here is registered and nothing here has been scored. Each needs ETAS expected counts that are
calculated, not simulated (ADR-0077). `MizrahiETAS.forecast` takes `calculated=CalculatedCounts(...)` since pull
request 30, but no runner for these experiments passes it yet: `pipelines/replay.py` still simulates.

| Draft | Question |
|---|---|
| `etas-i-vs-etas-*.draft.yaml`, `etas_i_comparison.draft.py` | Does ETAS-I place target events better than plain ETAS, on Nepal and on Türkiye? The script simulates and must not be used as it is |
| `vintage-replay-etas-*-after-1d.draft.yaml` | How much skill comes from later revisions of the catalogue, counting only windows after the first mainshock? They replace registrations that were withdrawn unscored |

`etas-i-fits/` holds the two ETAS-I fits at 2022-01-01 (`docs/ETAS_BASELINE.md` § ETAS-I): fitted values and
counts, no earthquake rows. The plain ETAS fits they would be compared with are under
`reports/simulation-noise/work/*/etas/<region>/fits/`. To use an ETAS-I fit, copy it to
`baselines/etas-i/<region>/fit_result.json`. The catalogues they were fitted to are not public, so these fits
cannot be repeated exactly.

Registering one is the owner's decision. All five name a bootstrap interval that is suspended (ADR-0082), and nothing
has been adopted to replace it, so the owner also has to choose how the result is judged
([HANDOVER](../../../docs/HANDOVER.md), "Waiting for the owner"). Then write the runner, fill in the open fields and add it once as
`experiments/<id>/preregistration.yaml`, before anything is scored.
