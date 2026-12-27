"""The timing command reports costs and counts, and no score. SYNTHETIC rows only."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from rupture.adapters.catalogs.earthquakenpp import LOCAL_DIR
from rupture.pipelines import recorded_event_timing as timing
from tests.unit.pipelines.conftest import N_INSIDE, synthetic_lines, write_benchmark


@pytest.mark.parametrize("model", ["E0", "E1"])
def test_a_pass_is_timed_and_no_score_is_shown(
    model: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    write_benchmark("ComCat_25", synthetic_lines(), tmp_path / LOCAL_DIR, monkeypatch)
    monkeypatch.chdir(tmp_path)
    assert timing.main(["--dataset", "ComCat_25", "--model", model]) == 0
    shown = json.loads(capsys.readouterr().out)
    assert set(shown) == {
        "dataset",
        "model",
        "rows",
        "sources",
        "targets",
        "pairs",
        "level_pieces",
        "processor_seconds",
        "wall_seconds",
        "processor_seconds_by_part",
        "peak_memory_gb",
    }
    assert shown["rows"] == N_INSIDE
    assert 0 < shown["targets"] <= N_INSIDE
    parts = shown["processor_seconds_by_part"]
    assert set(parts) == set(timing.PARTS)
    assert sum(parts.values()) > 0.0
    assert sum(parts.values()) <= shown["processor_seconds"] + 0.05
