"""The timing command reports costs and counts, and no score. SYNTHETIC rows only."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from rupture.adapters.catalogs.earthquakenpp import LOCAL_DIR
from rupture.pipelines import recorded_event_timing as timing
from rupture.pipelines.recorded_event_data import RecordedRows, benchmark_region
from rupture.scoring.recorded_event import score
from tests.unit.pipelines.conftest import N_INSIDE, synthetic_lines, write_benchmark


@pytest.mark.parametrize("method", ["exact", "fast", "gradients"])
@pytest.mark.parametrize("model", ["E0", "E1", "E2"])
def test_a_pass_is_timed_and_no_score_is_shown(
    model: str,
    method: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    write_benchmark("ComCat_25", synthetic_lines(), tmp_path / LOCAL_DIR, monkeypatch)
    monkeypatch.chdir(tmp_path)
    how = ["--method", "fast", "--gradients"] if method == "gradients" else ["--method", method]
    assert timing.main(["--dataset", "ComCat_25", "--model", model, *how]) == 0
    shown = json.loads(capsys.readouterr().out)
    extra = {"map_events", "map_pairs", "processor_seconds_to_make_the_map"}
    assert set(shown) == (extra if model == "E2" else set()) | {
        "dataset",
        "model",
        "method",
        "gradients",
        "fold",
        "rows",
        "sources",
        "targets",
        "pairs",
        "level_pieces",
        "processor_seconds",
        "wall_seconds",
        "processor_seconds_by_part",
        "peak_memory_gb",
        "nanoseconds_per_pair",
        "machine",
        "load_average",
        "threads_per_library_call",
        "read_before",
    }
    assert shown["rows"] == N_INSIDE
    assert 0 < shown["targets"] <= N_INSIDE
    parts = shown["processor_seconds_by_part"]
    expected = {"exact": timing.PARTS, "fast": timing.FAST_PARTS}
    added = timing.MAP_PARTS[method] if model == "E2" else ()
    assert set(parts) == {*expected.get(method, timing.GRADIENT_PARTS), *added}
    assert shown["gradients"] is (method == "gradients")
    assert sum(parts.values()) > 0.0
    assert sum(parts.values()) <= shown["processor_seconds"] + 0.05


@pytest.mark.parametrize("model", ["E0", "E1"])
def test_the_counts_are_the_engines_own_and_no_value_is_a_score(
    model: str, rows: RecordedRows, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The window opens part-way through, so warm-up rows and pieces must not be counted."""
    seen: dict[str, Any] = {}

    def spy(*args: Any, **kwargs: Any) -> score.ScoreTable:
        seen["args"], seen["table"] = args, score.evaluate(*args, **kwargs)
        return seen["table"]  # type: ignore[no-any-return]

    monkeypatch.setattr(timing, "evaluate", spy)
    window = (float(rows.days[len(rows) // 2]), float(rows.days[-1]) + 1.0)
    shown = timing.time_one_pass(rows, benchmark_region("ComCat_25"), model=model, window=window)
    _, catalogue, _, steps, _, windows = seen["args"]
    start, *_ = score._pieces(steps, np.asarray(windows, dtype=np.float64))
    assert shown["level_pieces"] == start.size < len(steps)
    kept = [
        float(d)
        for d, b, level in zip(catalogue.days, catalogue.bin_index, catalogue.level, strict=True)
        if b >= level
    ]
    targets = [t for t in kept if window[0] <= t < window[1]]
    assert shown["targets"] == len(targets) < len(kept)
    sources = kept if model == "E1" else catalogue.days.tolist()
    assert shown["sources"] == len(sources)
    assert len(kept) < len(catalogue)
    assert shown["pairs"] == sum(d < t for t in targets for d in sources)
    table = seen["table"]
    scores = [table.total(), table.ground(), table.temporal(), float(table.compensator().sum())]
    values = [v for v in shown.values() if isinstance(v, float)]
    values += shown["processor_seconds_by_part"].values()
    assert not any(abs(v - s) < 0.006 for v in values for s in scores)


def test_a_part_the_engine_no_longer_calls_is_an_error_not_a_zero(
    rows: RecordedRows, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(timing, "PARTS", (*timing.PARTS, "_gone"))
    window = (float(rows.days[-9]), float(rows.days[-1]) + 1.0)
    with pytest.raises(RuntimeError, match="_gone"):
        timing.time_one_pass(rows, benchmark_region("ComCat_25"), model="E1", window=window)


def test_the_folds_split_training_and_read_nothing_later(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    write_benchmark("ComCat_25", synthetic_lines(), tmp_path / LOCAL_DIR, monkeypatch)
    monkeypatch.chdir(tmp_path)
    # The SYNTHETIC rows are all of 1992, so the boundary between the folds is moved among them.
    monkeypatch.setattr(timing, "FIT_END", datetime(1992, 7, 5, tzinfo=UTC))
    read_before = []
    load = timing.load_before_cut

    def spy(*args: Any, **kwargs: Any) -> Any:
        read_before.append(kwargs["before"])
        return load(*args, **kwargs)

    monkeypatch.setattr(timing, "load_before_cut", spy)
    targets = {}
    for fold in ("training", "fit", "score"):
        assert timing.main(["--dataset", "ComCat_25", "--method", "fast", "--fold", fold]) == 0
        targets[fold] = json.loads(capsys.readouterr().out)["targets"]
    assert targets["training"] == targets["fit"] + targets["score"]
    assert read_before == [timing.WORKFLOW_READ_END, timing.FIT_END, timing.WORKFLOW_READ_END]
