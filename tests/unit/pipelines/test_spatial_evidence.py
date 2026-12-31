"""The committed spatial result says what its committed counts and the frozen file say."""

from __future__ import annotations

import json
import tarfile
from pathlib import Path

from rupture.pipelines.spatial_calibration import Judge, Store, render
from rupture.pipelines.spatial_units import Engine

ROOT = Path(__file__).resolve().parents[3]
FOLDER = ROOT / "experiments" / "_inference-calibration"


def test_the_committed_counts_give_the_committed_verdicts(tmp_path: Path) -> None:
    result = json.loads((FOLDER / "2026-12-31-spatial-v2.result.json").read_text("utf-8"))
    engine = Engine(ROOT)
    assert result["label"] == "SYNTHETIC"
    assert result["frozen_file"]["git_blob"] == engine.frozen.blob  # the plan is as it was

    with tarfile.open(FOLDER / "spatial-v2-chunks.tar.gz") as archive:
        archive.extractall(tmp_path, filter="data")
    store = Store(tmp_path / "chunks2", engine.frozen.blob, result["code"]["engine_sha256"])
    judge = Judge(engine, store.load)
    assert not judge.missing
    assert json.loads(render({"rows": judge.rows()})) == {"rows": result["rows"]}
