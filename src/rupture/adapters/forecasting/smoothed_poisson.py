"""The time-independent floor: smoothed past epicentres and a Gutenberg-Richter tail.

RESEARCH, NOT AN ALERT. It is the simplest model a forecast ledger can seal (ADR-0081) and has
never been fitted to beat anything.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import numpy as np
from scipy.special import ndtr

from rupture.adapters.forecasting.grid import build_lattice
from rupture.adapters.forecasting.leakage import assert_all_before
from rupture.domain import Catalog, FitResult, ForecastGrid, Region, snapshot_hash, utc_now


class SmoothedPoisson:
    """Time-independent floor: past epicentres smoothed in space, Gutenberg-Richter in magnitude.

    Deterministic. It is refitted mechanically from the sealed history at every issue, so it has
    no parameters to publish beyond the four below. The defaults are round numbers and have NOT
    been tuned or tested against anything.
    """

    model_id = "smoothed-poisson"
    model_version = "1"

    def __init__(
        self,
        region: Region,
        *,
        training_start: datetime,
        mc: float,
        sigma_deg: float = 0.15,
        uniform_weight: float = 0.05,
    ) -> None:
        self.region = region
        self.training_start = training_start
        self.mc = mc
        self.sigma_deg = sigma_deg
        self.uniform_weight = uniform_weight
        self._fit: FitResult | None = None

    def fit(self, catalog: Catalog, region: Region, cutoff: datetime) -> FitResult:
        width = region.magnitude_bin_width
        used = catalog.before(cutoff).earthquakes().at_least(self.mc - width / 2)
        mags = [e.mw for e in used.events if e.mw is not None]
        years = (cutoff - self.training_start).total_seconds() / (365.25 * 86400)
        if len(mags) < 2 or years <= 0:
            msg = f"smoothed-poisson needs at least two events before {cutoff.isoformat()}"
            raise ValueError(msg)
        excess = float(np.mean(mags)) - (self.mc - width / 2)  # Aki-Utsu with binned magnitudes
        params = {"beta": 1.0 / excess, "annual_rate": len(mags) / years}
        self._fit = FitResult(
            model_id=self.model_id,
            model_version=self.model_version,
            region_id=region.id,
            fit_cutoff=cutoff,
            training_start=self.training_start,
            training_catalog_hash=used.event_hash(),
            n_events=len(mags),
            mc=self.mc,
            parameters=params,
            parameter_snapshot_hash=snapshot_hash(params),
            converged=True,
            fitted_at=utc_now(),
        )
        return self._fit

    def parameter_snapshot(self) -> dict[str, Any]:
        return {} if self._fit is None else dict(self._fit.parameters)

    def forecast(self, history: Catalog, issue_time: datetime, horizon: timedelta) -> ForecastGrid:
        assert_all_before(history, issue_time, what="the history of a smoothed-poisson forecast")
        region, fit = self.region, self.fit(history, self.region, issue_time)
        width, lat = region.magnitude_bin_width, build_lattice(region)
        used = history.earthquakes().at_least(self.mc - width / 2).events
        lon0 = np.asarray([c[0] for c in lat.origins])
        lat0 = np.asarray([c[1] for c in lat.origins])
        mass = np.zeros(lat.n_cells)
        for i in range(0, len(used), 256):  # the chunk bounds memory on a national catalogue
            ex = np.asarray([e.longitude for e in used[i : i + 256]])[:, None]
            ey = np.asarray([e.latitude for e in used[i : i + 256]])[:, None]
            sx = self.sigma_deg / np.cos(np.radians(ey))
            sy, dh = self.sigma_deg, region.cell_size_deg
            inx = ndtr((lon0 + dh - ex) / sx) - ndtr((lon0 - ex) / sx)
            iny = ndtr((lat0 + dh - ey) / sy) - ndtr((lat0 - ey) / sy)
            mass += (inx * iny).sum(axis=0)
        share = mass / mass.sum()
        space = (1 - self.uniform_weight) * share + self.uniform_weight / lat.n_cells
        beta = fit.parameters["beta"]
        edges = np.asarray(region.magnitude_bin_edges())
        above = np.exp(-beta * (edges - (self.mc - width / 2)))
        upper = np.append(above[1:], 0.0)
        years = horizon.total_seconds() / (365.25 * 86400)
        counts = np.outer(space, (above - upper) * fit.parameters["annual_rate"] * years)
        return ForecastGrid(
            id=ForecastGrid.make_id(self.model_id, region.id, issue_time, horizon),
            region_id=region.id,
            model_id=self.model_id,
            model_version=self.model_version,
            parameter_snapshot_hash=fit.parameter_snapshot_hash,
            fit_cutoff=fit.fit_cutoff,
            training_catalog_hash=fit.training_catalog_hash,
            issue_time=issue_time,
            horizon=horizon,
            cell_size_deg=region.cell_size_deg,
            cell_origins=lat.origins,
            magnitude_bin_edges=region.magnitude_bin_edges(),
            magnitude_bin_width=width,
            expected_counts=tuple(tuple(float(v) for v in row) for row in counts),
            created_at=utc_now(),
        )
