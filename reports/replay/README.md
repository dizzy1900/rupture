# Vintage replays and the coverage of ComCat's stored history

What these files are and how to reproduce them. The decisions are in
[ADR-0072](../../docs/adr/0072-comcat-stored-history-as-a-vintage.md) and the results in
[`RELEASE_STATUS.md`](../../RELEASE_STATUS.md) § Past vintages from ComCat.

| File | Computed from | To reproduce |
|---|---|---|
| `vintage-replay-etas-{turkiye,nepal}-30d.json` | the committed Türkiye and Nepal bundles | check out `23dde09`; later versions refuse to run a scored registration again |
| `comcat-coverage.json`, Türkiye and Nepal | the same bundles | `tests/unit/vintage/test_comcat_history.py` recomputes them offline |
| `comcat-coverage.json`, California and `sample` | two bundles that are **not in the repository** | the commands below |

Regional networks contributed most of the California bundle and of the sample, and no grant to
redistribute their solutions was found, so the files are fetched on demand:

    uv run rupture catalog download-history california-2018-2019
    uv run rupture catalog download-history coverage-sample
    uv run python -m rupture.pipelines.comcat_coverage

Each download is compared with the original cut recorded in `data/raw/comcat_history/manifest.json`.
ComCat revises its records. If a download differs, the report computed from it is written beside the
download and does not replace `comcat-coverage.json`, which stays as it was measured on 2026-12-24.
