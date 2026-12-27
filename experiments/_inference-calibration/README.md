# The inference calibration

SYNTHETIC throughout. One frozen file per stage; neither is edited once committed.

## Stage 2: specified, not run

`2026-12-26-stage-2.yaml` freezes stage 2: Bed I again, for two new one-sided bounds and a support gate,
and Bed T, where windows depend on the ones before them. It must be committed before any code for it
exists. There is no stage 2 result. It does not re-mark stage 1.

## Stage 1: run

`2026-12-24-stage-1.yaml` froze the design and its pass marks before any
calibration code existed, and must not be edited. `2026-12-24-stage-1.result.json` is the result,
judged against those marks; [RELEASE_STATUS](../../RELEASE_STATUS.md) § Inference calibration says
what it does and does not show. Nothing is adopted by it: every procedure still has to pass on Bed T
(stage 2), which has not run.

The run was paused on 2026-12-25 and resumed the same day. `stage-1-chunks.tar.gz` holds the 182
batch files finished before the pause; the 82 added after it are not in the repository. All 264 carry
the same frozen file, engine hash and commit. They do not record package versions, so `versions` in the
result describes the environment that assembled it.

To reproduce it, from the repository root:

    mkdir -p data/interim/stage-1
    tar -xzf experiments/_inference-calibration/stage-1-chunks.tar.gz -C data/interim/stage-1
    mv data/interim/stage-1/stage-1-chunks data/interim/stage-1/chunks
    uv run python -m rupture.scoring.calibration.stage1 run --chunks data/interim/stage-1/chunks --seconds 535

Repeat the last command until it exits 0 (3 means work remains), then run `assemble` with the same
`--chunks`. Leave out the first three commands to recompute every batch. If `scoring/rank.py` or an
engine module in `scoring/calibration/` changes, the stored batches no longer count and stage 1 has to
be run again; `tests/unit/scoring/calibration/test_stage1_evidence.py` fails until it is.
