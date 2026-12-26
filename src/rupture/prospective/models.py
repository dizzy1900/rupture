"""What a model must do to be sealed, and the two kinds the ledger can build from its own files.

A forecaster is told three times, not one: when its input was read, when the window opens, and
when it closes. The gap between the first two is hours in which an earthquake can happen that the
model does not know about, and it must not be described as "nothing happened" by accident.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol

from rupture.adapters.forecasting.etas_mizrahi import MizrahiETAS
from rupture.adapters.forecasting.smoothed_poisson import SmoothedPoisson
from rupture.domain import Catalog, FitResult, ForecastGrid, Region
from rupture.ports.forecast_model import ForecastModel
from rupture.prospective.verifier import read_payload

GAP_RULES = ("declared-empty", "difference")


@dataclass(frozen=True, slots=True)
class IssueTimes:
    snapshot: datetime
    start: datetime
    end: datetime


class Forecaster(Protocol):
    """Expected counts over ``[times.start, times.end)`` from events before ``times.snapshot``."""

    def __call__(self, history: Catalog, times: IssueTimes) -> ForecastGrid: ...


@dataclass(frozen=True)
class PortForecaster:
    """Any ``ForecastModel`` behind the ledger's three-time interface.

    ``declared-empty`` issues at the window start with the history as it stood at the snapshot, so
    the unseen hours are treated as quiet. ``difference`` issues from the snapshot over the gap
    plus the window and subtracts the gap alone; that is exact for expected counts but needs a
    model without simulation noise, because the difference must stay positive.
    """

    model: ForecastModel
    gap_rule: str = "declared-empty"
    min_magnitude: float | None = None
    options: Mapping[str, Any] | None = None

    def __call__(self, history: Catalog, times: IssueTimes) -> ForecastGrid:
        if self.gap_rule not in GAP_RULES:
            msg = f"unknown gap rule {self.gap_rule!r}; use one of {GAP_RULES}"
            raise ValueError(msg)
        if self.min_magnitude is not None:
            history = history.at_least(self.min_magnitude)
        opts = dict(self.options or {})
        if self.gap_rule == "declared-empty" or times.snapshot == times.start:
            return self.model.forecast(history, times.start, times.end - times.start, **opts)
        whole = self.model.forecast(history, times.snapshot, times.end - times.snapshot, **opts)
        gap = self.model.forecast(history, times.snapshot, times.start - times.snapshot, **opts)
        left = whole.counts() - gap.counts()
        if not (left > 0).all():
            msg = "the gap forecast exceeds the whole in some bin; this model needs declared-empty"
            raise ValueError(msg)
        return whole.model_copy(
            update={
                "issue_time": times.start,
                "horizon": times.end - times.start,
                "expected_counts": tuple(tuple(float(v) for v in row) for row in left),
            }
        )


def build(root: Path, spec: Mapping[str, Any], region: Region, start: datetime) -> Forecaster:
    """The forecaster a registration describes, from files inside the ledger and nothing else."""
    params = spec["regions"][region.id]
    if spec["type"] == "smoothed-poisson":
        floor = SmoothedPoisson(region, training_start=start, **params)
        return PortForecaster(floor, spec["gap_rule"])
    if spec["type"] == "etas-mizrahi":
        fit = FitResult.model_validate(json.loads(read_payload(root, params["fit"])))
        etas = MizrahiETAS()
        etas.load_fit(fit, region)
        options = {"n_simulations": int(spec["n_simulations"]), "seed": int(spec["seed"])}
        return PortForecaster(etas, spec["gap_rule"], fit.mc, options)
    msg = f"the ledger cannot build a model of type {spec['type']!r}"
    raise ValueError(msg)
