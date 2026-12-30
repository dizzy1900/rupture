"""The command that judges the fast pass can fail, and shows no score. SYNTHETIC rows only."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from typing import Any

import numpy as np
import pytest

from rupture.pipelines import recorded_event_fast_check as check
from rupture.pipelines.recorded_event_data import RecordedRows, benchmark_region
from rupture.scoring.recorded_event import score
from rupture.scoring.recorded_event.score import ScoreTable

REGION = benchmark_region("ComCat_25")
Spoil = Callable[[ScoreTable], ScoreTable]


def _window(rows: RecordedRows) -> tuple[float, float]:
    return float(rows.days[20]), float(rows.days[-1]) + 1.0


def _spoil(monkeypatch: pytest.MonkeyPatch, when: Callable[[Any], bool], spoil: Spoil) -> None:
    def evaluate(*args: Any, options: Any, **kwargs: Any) -> ScoreTable:
        table = score.evaluate(*args, options=options, **kwargs)
        return spoil(table) if when(options) else table

    monkeypatch.setattr(check, "evaluate", evaluate)


def _numbers(value: Any) -> list[float]:
    if isinstance(value, dict):
        return [x for v in value.values() for x in _numbers(v)]
    return [value] if isinstance(value, float) else []


SPOILS: dict[str, Spoil] = {
    "rate": lambda t: replace(t, log_rate=t.log_rate + 2e-3),
    "one rate": lambda t: replace(
        t, log_rate=t.log_rate + 2e-3 * (np.arange(t.n_targets) == t.n_targets // 2)
    ),
    "space-integrated rate": lambda t: replace(t, log_temporal_rate=t.log_temporal_rate + 2e-3),
    "compensator": lambda t: replace(t, exposure_by_level=t.exposure_by_level * 1.01),
    "rate not a number": lambda t: replace(t, log_rate=t.log_rate * np.nan),
    "space-integrated rate not a number": lambda t: replace(
        t, log_temporal_rate=t.log_temporal_rate * np.nan
    ),
    "compensator not a number": lambda t: replace(
        t, exposure_by_level=t.exposure_by_level * np.nan
    ),
}


@pytest.mark.parametrize("model", ["E0", "E1"])
def test_the_fast_pass_is_accepted_and_no_score_is_shown(
    model: str, rows: RecordedRows, monkeypatch: pytest.MonkeyPatch
) -> None:
    tables: list[ScoreTable] = []
    _spoil(monkeypatch, lambda _: True, lambda t: tables.append(t) or t)  # type: ignore[func-returns-value]
    given: dict[str, Any] = {"model": model, "window": _window(rows)}
    errors = check.reference_errors(rows, REGION, **given)
    moved = check.refinement_move(rows, REGION, **given)
    assert errors["passed"]
    assert moved["passed"]
    assert errors["random_targets"] == errors["targets"] > 100
    assert len(tables) == 4
    limits = {1e-3, 1e-4}
    errors_only = [v for v in _numbers(errors) + _numbers(moved["move_nats_per_event"])]
    assert all(v in limits or 0.0 <= v < 1e-8 for v in errors_only), "an error, or a limit"
    assert set(moved) == {
        "dataset",
        "model",
        "targets",
        "options",
        "refined",
        "move_nats_per_event",
        "move_of_the_temporal_part_nats_per_event",
        "limit",
        "passed",
    }
    # No array of rates or exposures: every value is a scalar, a name or a dictionary of them.
    assert not any(isinstance(v, list | tuple | np.ndarray) for v in (errors | moved).values())


@pytest.mark.parametrize("what", SPOILS)
def test_an_error_in_the_fast_pass_is_refused(
    what: str, rows: RecordedRows, monkeypatch: pytest.MonkeyPatch
) -> None:
    _spoil(monkeypatch, lambda o: o.method == "fast", SPOILS[what])
    errors = check.reference_errors(rows, REGION, model="E1", window=_window(rows))
    assert errors["passed"] is False


@pytest.mark.parametrize("what", [w for w in SPOILS if w != "one rate"])
def test_a_score_that_moves_under_refinement_is_refused(
    what: str, rows: RecordedRows, monkeypatch: pytest.MonkeyPatch
) -> None:
    fine = check.FAST.refined()
    _spoil(monkeypatch, lambda o: o == fine, SPOILS[what])
    moved = check.refinement_move(rows, REGION, model="E1", window=_window(rows))
    assert moved["passed"] is False
