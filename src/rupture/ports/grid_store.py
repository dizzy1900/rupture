"""Port: persistence for forecast grids."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Protocol, runtime_checkable

from rupture.domain import ForecastCalculation, ForecastGrid


@runtime_checkable
class GridStore(Protocol):
    def save(self, grid: ForecastGrid, calculation: ForecastCalculation | None = None) -> str:
        """Persist, with what the calculation knows if there was one; returns a locator."""
        ...

    def load(self, forecast_id: str) -> ForecastGrid: ...

    def load_calculation(self, forecast_id: str) -> ForecastCalculation | None:
        """What was stored beside the grid; ``None`` if it was simulated or predates the record."""
        ...

    def list_ids(
        self, *, region_id: str | None = None, model_id: str | None = None
    ) -> Iterable[str]: ...
