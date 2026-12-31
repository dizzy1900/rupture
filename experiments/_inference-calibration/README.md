# The inference calibration

SYNTHETIC throughout. One frozen file per stage; neither is edited once committed.

## Comparisons of places: run (2026-12-31)

`2026-12-31-spatial-v2.yaml` froze the plan before the code it judges, and must not be edited. `2026-12-31-spatial-v2.result.json` is the
result. It asks whether any test could tell apart two forecasts that differ in where they put events, and tries two methods.
[ADR-0099](../../docs/adr/0099-judging-spatial-comparisons.md) says what it does and does not show. Nothing is adopted by it.

- `2026-12-31-spatial.yaml` is a first plan with a false statement in it. It was replaced before any judged code existed and governs nothing.
- `2026-12-31-spatial-v2.superseded-1.*` is a first run whose accuracy check failed. The code was repaired and every row run again.
- `spatial-v2-chunks.tar.gz` holds the counts behind the result. `tests/unit/pipelines/test_spatial_evidence.py` judges them again.

To recompute them (3.3 CPU-hours), repeat this from a clean commit until it exits 0, then run `assemble` with the same `--chunks`:

    uv run python -m rupture.pipelines.spatial_calibration run --chunks data/interim/spatial/chunks --seconds 400

## Stage 2: run

`2026-12-26-stage-2.yaml` froze stage 2 before any code for it existed, and must not be edited.
`2026-12-26-stage-2.result.json` is the result, judged against it on 2026-12-27. It asks what window counts can show
at all, tries two new one-sided bounds and a support gate, and tests the rank tests on Bed T, where windows
depend on the ones before them. [RELEASE_STATUS](../../RELEASE_STATUS.md) § Inference calibration, stage 2, says
what it does and does not show. Nothing is adopted by it, and it does not re-mark stage 1.

`stage-2-chunks.tar.gz` holds the counts of every batch. A result is written once, so to rebuild it use the
commit just before it was added, and keep the counts outside any repository:

    git worktree add ../stage-2-check 3680079 && cd ../stage-2-check && uv sync
    git show f932b8c:experiments/_inference-calibration/stage-2-chunks.tar.gz | tar -xz -C ..
    uv run python -m rupture.pipelines.inference_stage2 assemble --chunks ../stage-2-chunks
    git show f932b8c:experiments/_inference-calibration/2026-12-26-stage-2.result.json | \
      diff - experiments/_inference-calibration/2026-12-26-stage-2.result.json

To recompute the batches as well, run `run` with an empty folder first. It took 7.7 CPU-hours.

## Stage 1: run

`2026-12-24-stage-1.yaml` froze the design and its pass marks before any
calibration code existed, and must not be edited. `2026-12-24-stage-1.result.json` is the result,
judged against those marks; [RELEASE_STATUS](../../RELEASE_STATUS.md) § Inference calibration says
what it does and does not show. Nothing is adopted by it.

The run was paused on 2026-12-25 and resumed the same day. `stage-1-chunks.tar.gz` holds the 182
batch files finished before the pause and `stage-1-chunks-rest.tar.gz` the 82 finished after it. All 264 carry
the same frozen file, engine hash and commit. They do not record package versions, so `versions` in the
result describes the environment that assembled it.

To reproduce it, from the repository root:

    mkdir -p data/interim/stage-1
    tar -xzf experiments/_inference-calibration/stage-1-chunks.tar.gz -C data/interim/stage-1
    tar -xzf experiments/_inference-calibration/stage-1-chunks-rest.tar.gz -C data/interim/stage-1
    mv data/interim/stage-1/stage-1-chunks data/interim/stage-1/chunks
    uv run python -m rupture.scoring.calibration.stage1 run --chunks data/interim/stage-1/chunks --seconds 535

Repeat the last command until it exits 0 (3 means work remains), then run `assemble` with the same
`--chunks`. Leave out the first four commands to recompute every batch. If `scoring/rank.py` or an
engine module in `scoring/calibration/` changes, the stored batches no longer count and stage 1 has to
be run again; `tests/unit/scoring/calibration/test_stage1_evidence.py` fails until it is.
