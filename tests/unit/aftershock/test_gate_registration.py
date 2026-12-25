"""The gate is registered, importable, and notices a generic grid at the wrong level.

Running the whole of it is `make validate-aftershock` (about 60 s).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from rupture.domain import ForecastGrid
from rupture.services.aftershock import forecaster as engine
from rupture.services.aftershock.forecaster import AftershockForecaster
from rupture.validation import aftershock as gate
from rupture.validation.registry import GATES

MK_FILE = Path(__file__).resolve().parents[3] / "mk" / "aftershock.mk"


def test_the_gate_name_is_registered() -> None:
    assert "aftershock" in GATES


def test_the_gate_exposes_run() -> None:
    assert callable(gate.run)
    assert gate.RUNTIME_BUDGET_S <= 90.0


def test_the_make_fragment_registers_the_target() -> None:
    text = MK_FILE.read_text(encoding="utf-8")
    assert "VALIDATE_GATES += validate-aftershock" in text
    assert "rupture validate aftershock" in text


def test_a_generic_grid_not_at_the_posterior_level_fails(
    repo_root: Path, fast_forecaster: AftershockForecaster, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert gate._check_generic_path(repo_root, fast_forecaster, []) == []

    rescale = engine.rescaled_to_total

    def ten_percent_high(
        grid: ForecastGrid, *, target: float, above: float, note: str
    ) -> ForecastGrid:
        return rescale(grid, target=1.1 * target, above=above, note=note)

    monkeypatch.setattr(engine, "rescaled_to_total", ten_percent_high)
    failures = gate._check_generic_path(repo_root, fast_forecaster, [])
    assert len(failures) == 1
    assert "events above target, the posterior" in failures[0]
