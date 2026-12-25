# Stage 1 of the inference calibration: unfinished

SYNTHETIC throughout. `2026-12-24-stage-1.yaml` froze the design and its pass marks before any
calibration code existed, and must not be edited.

`stage-1-chunks.tar.gz` holds the batches finished when the run was paused on 2026-12-25. Rows IMP-1,
CAL-A, PC-2, PC-3, PC-4, CAL-B and CAL-E have stored batches; CAL-CD was part-way and CAL-C-e had not
started. **There is no result yet**: no row may be quoted until `assemble` has judged the finished
set against the frozen limits.

To go on, from the repository root:

    mkdir -p data/interim/stage-1
    tar -xzf experiments/_inference-calibration/stage-1-chunks.tar.gz -C data/interim/stage-1
    mv data/interim/stage-1/stage-1-chunks data/interim/stage-1/chunks
    uv run python -m rupture.scoring.calibration.stage1 run --chunks data/interim/stage-1/chunks --seconds 535

Repeat the last command until it exits 0 (3 means work remains), then run `assemble` with the same
`--chunks`. Stored batches count only while the engine files are unchanged, so do not edit
`scoring/rank.py` or the engine modules in `scoring/calibration/` before it has finished.
`tests/unit/scoring/calibration/test_stage1_evidence.py` checks the result file and skips until it
exists.
