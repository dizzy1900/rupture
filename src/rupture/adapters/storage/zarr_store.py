"""zarr persistence for :class:`~rupture.domain.ForecastGrid` (``GridStore`` port; ADR-0012).

Layout: ``<root>/<region_id>/<model_id>/<forecast_id>.zarr`` holding an xarray Dataset with dims
``cell`` and ``magnitude_bin``; every non-array field of the grid is kept verbatim as the JSON
attribute ``rupture_forecast_grid`` so the round trip is exact. A STAC item is written alongside
(``<forecast_id>.stac.json``) and the per-directory ``collection.json`` is refreshed.

A calculated grid also carries a :class:`~rupture.domain.ForecastCalculation` (ADR-0077): its
scalars as the JSON attribute ``rupture_forecast_calculation`` and its per-cell parts as arrays
named ``calculation_<field>``. They are in the grid's own store so that saving a grid again can
never leave the record of another one beside it. Readers of the grid ignore them.

zarr v3 through xarray runs its store I/O on an asyncio loop, and Python's event loop creates an
AF_UNIX ``socketpair`` for its self-pipe; that is why the unit suite runs with
``--allow-unix-socket`` next to ``--disable-socket``. It is local inter-thread signalling, not
network access.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path

import numpy as np
import xarray as xr

from rupture.adapters.storage import stac
from rupture.domain import ForecastCalculation, ForecastGrid

GRID_ATTR = "rupture_forecast_grid"
CALCULATION_ATTR = "rupture_forecast_calculation"
CALCULATION_PREFIX = "calculation_"
_ARRAY_FIELDS = {"expected_counts", "cell_origins", "magnitude_bin_edges"}


class ZarrGridStore:
    def __init__(self, root: Path) -> None:
        self.root = Path(root)

    def path_for(self, grid: ForecastGrid) -> Path:
        return self.root / grid.region_id / grid.model_id / f"{grid.id}.zarr"

    def save(self, grid: ForecastGrid, calculation: ForecastCalculation | None = None) -> str:
        parts = {} if calculation is None else calculation.per_cell()
        if any(len(values) != len(grid.cell_origins) for values in parts.values()):
            msg = "the calculation has not one value per cell of the grid it is saved with"
            raise ValueError(msg)
        path = self.path_for(grid)
        path.parent.mkdir(parents=True, exist_ok=True)
        origins = np.asarray(grid.cell_origins, dtype=np.float64)
        ds = xr.Dataset(
            {"expected_counts": (("cell", "magnitude_bin"), grid.counts())},
            coords={
                "cell_lon": ("cell", origins[:, 0]),
                "cell_lat": ("cell", origins[:, 1]),
                "magnitude_bin_edge": (
                    "magnitude_bin",
                    np.asarray(grid.magnitude_bin_edges, dtype=np.float64),
                ),
            },
            attrs={
                GRID_ATTR: grid.model_dump_json(exclude=_ARRAY_FIELDS),
                "forecast_id": grid.id,
                "region_id": grid.region_id,
                "model_id": grid.model_id,
                "issue_time": grid.issue_time.isoformat(),
                "window_end": grid.window_end.isoformat(),
                "description": (
                    "Expected event counts per cell and magnitude bin over the horizon. "
                    "Rupture research output, not an operational alert."
                ),
            },
        )
        if calculation is not None:
            ds.attrs[CALCULATION_ATTR] = json.dumps(calculation.diagnostics, sort_keys=True)
            for name, values in parts.items():
                ds[CALCULATION_PREFIX + name] = ("cell", np.asarray(values, dtype=np.float64))
        ds.to_zarr(path, mode="w", zarr_format=3, consolidated=False)
        stac.write_item(grid, path)
        stac.refresh_collection(path.parent)
        return str(path)

    def load(self, forecast_id: str) -> ForecastGrid:
        path = self._find(forecast_id)
        ds = xr.open_zarr(path, zarr_format=3, consolidated=False)
        try:
            meta = json.loads(str(ds.attrs[GRID_ATTR]))
            counts = np.asarray(ds["expected_counts"].values, dtype=np.float64)
            lons = np.asarray(ds["cell_lon"].values, dtype=np.float64)
            lats = np.asarray(ds["cell_lat"].values, dtype=np.float64)
            edges = np.asarray(ds["magnitude_bin_edge"].values, dtype=np.float64)
        finally:
            ds.close()
        meta["cell_origins"] = [[float(a), float(b)] for a, b in zip(lons, lats, strict=True)]
        meta["magnitude_bin_edges"] = [float(e) for e in edges]
        meta["expected_counts"] = counts.tolist()
        return ForecastGrid.model_validate(meta)

    def load_calculation(self, forecast_id: str) -> ForecastCalculation | None:
        ds = xr.open_zarr(self._find(forecast_id), zarr_format=3, consolidated=False)
        try:
            if CALCULATION_ATTR not in ds.attrs:
                return None
            fields = {
                str(name).removeprefix(CALCULATION_PREFIX): ds[name].values.tolist()
                for name in ds.data_vars
                if str(name).startswith(CALCULATION_PREFIX)
            }
            diagnostics = json.loads(str(ds.attrs[CALCULATION_ATTR]))
        finally:
            ds.close()
        return ForecastCalculation.model_validate(
            {"cell_error": None, **fields, "diagnostics": diagnostics}
        )

    def list_ids(
        self, *, region_id: str | None = None, model_id: str | None = None
    ) -> Iterable[str]:
        pattern = f"{region_id or '*'}/{model_id or '*'}/*.zarr"
        return sorted(p.name[: -len(".zarr")] for p in self.root.glob(pattern) if p.is_dir())

    def _find(self, forecast_id: str) -> Path:
        hits = [p for p in self.root.glob(f"*/*/{forecast_id}.zarr") if p.is_dir()]
        if not hits:
            msg = f"forecast {forecast_id!r} not found under {self.root}"
            raise FileNotFoundError(msg)
        if len(hits) > 1:
            msg = f"forecast {forecast_id!r} is ambiguous: {hits}"
            raise FileExistsError(msg)
        return hits[0]
