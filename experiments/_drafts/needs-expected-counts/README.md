# Drafts that wait for calculated expected counts

Nothing here is registered and nothing here has been scored. Each needs ETAS expected counts that are
calculated, not simulated (ADR-0077). Those are connected since pull request 30: `MizrahiETAS.forecast` takes
`calculated=CalculatedCounts(...)`.

| Draft | Question |
|---|---|
| `etas-i-vs-etas-*.draft.yaml`, `etas_i_comparison.draft.py` | Does ETAS-I place target events better than plain ETAS, on Nepal and on Türkiye? The script simulates and must not be used as it is |
| `vintage-replay-etas-*-after-1d.draft.yaml` | How much skill comes from later revisions of the catalogue, counting only windows after the first mainshock? They replace registrations that were withdrawn unscored |

Registering one is the owner's decision. Fill in the open fields, then add it once as
`experiments/<id>/preregistration.yaml`, before anything is scored.
