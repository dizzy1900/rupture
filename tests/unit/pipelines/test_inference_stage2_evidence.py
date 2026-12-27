"""The committed stage 2 result says what its committed counts and the frozen file say."""

from __future__ import annotations

import json
import tarfile
from pathlib import Path

from rupture.pipelines.inference_stage2 import Store, render
from rupture.scoring.calibration.stage2_frozen import load_stage2
from rupture.scoring.calibration.stage2_judge import Judge

ROOT = Path(__file__).resolve().parents[3]
FOLDER = ROOT / "experiments" / "_inference-calibration"


def test_the_committed_counts_give_the_committed_verdicts(tmp_path: Path) -> None:
    result = json.loads((FOLDER / "2026-12-26-stage-2.result.json").read_text("utf-8"))
    frozen = load_stage2(ROOT)
    assert result["label"] == "SYNTHETIC"
    assert result["frozen_file"]["git_blob"] == frozen.blob  # the plan is as it was

    with tarfile.open(FOLDER / "stage-2-chunks.tar.gz") as archive:
        archive.extractall(tmp_path, filter="data")
    store = Store(tmp_path / "stage-2-chunks", frozen.blob, result["code"]["engine_sha256"], "")
    judge = Judge(frozen, store.load)

    made = {
        "rows": judge.rows(),
        "positive_controls": judge.controls,
        "predictions": judge.predictions(),
    }
    assert json.loads(render(made)) == {name: result[name] for name in made}
    assert result["not_finished"] == []
