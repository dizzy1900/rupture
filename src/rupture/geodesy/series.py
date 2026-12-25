"""A network of GNSS positions on one regular time grid, and the injection of a slip signal.

A :class:`NetworkSeries` remembers what has been injected into it. That is not bookkeeping: it is
how :mod:`rupture.geodesy.detectability` can refuse to build a null from a series that contains
the signal it is about to look for.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta

import numpy as np
from numpy.typing import NDArray

from rupture.domain.observation import GnssPosition
from rupture.geodesy.ramp import Ramp

FloatArray = NDArray[np.float64]
BoolArray = NDArray[np.bool_]


@dataclass(frozen=True, slots=True)
class Injection:
    """What was added, so it can be reported and refused."""

    moment_n_m: float
    origin_index: int
    ramp: Ramp


@dataclass(frozen=True, slots=True)
class NetworkSeries:
    """Positions in metres, shape ``(n_epochs, n_stations, 3)`` as east, north, up; NaN if absent.

    Epoch ``i`` covers ``[start + i * step, start + (i + 1) * step)``. ``breaks[i, s]`` marks an
    epoch during which station ``s`` may have a discontinuity (an antenna change, a nearby
    earthquake): no window for that station may contain it.
    """

    station_ids: tuple[str, ...]
    latitude_deg: FloatArray
    longitude_deg: FloatArray
    start: datetime
    step: timedelta
    positions_m: FloatArray
    breaks: BoolArray
    synthetic: bool
    injections: tuple[Injection, ...] = field(default=())

    def __post_init__(self) -> None:
        n = len(self.station_ids)
        if self.positions_m.ndim != 3 or self.positions_m.shape[1:] != (n, 3):
            msg = f"positions must be (epochs, {n}, 3), got {self.positions_m.shape}"
            raise ValueError(msg)
        if self.breaks.shape != self.positions_m.shape[:2]:
            msg = f"breaks must be {self.positions_m.shape[:2]}, got {self.breaks.shape}"
            raise ValueError(msg)
        if self.latitude_deg.shape != (n,) or self.longitude_deg.shape != (n,):
            msg = "one latitude and one longitude per station are required"
            raise ValueError(msg)
        if len(set(self.station_ids)) != n:
            msg = f"duplicate station ids in {self.station_ids}"
            raise ValueError(msg)
        if self.start.tzinfo is None:
            msg = "start must be timezone-aware UTC"
            raise ValueError(msg)
        if self.step <= timedelta(0):
            msg = "step must be positive"
            raise ValueError(msg)

    @property
    def n_epochs(self) -> int:
        return int(self.positions_m.shape[0])

    @property
    def step_days(self) -> float:
        return self.step / timedelta(days=1)

    def index_of(self, instant: datetime) -> int:
        """Number of whole epochs between ``start`` and ``instant`` (floor)."""
        return math.floor((instant - self.start) / self.step)

    def select(self, station_ids: Sequence[str]) -> NetworkSeries:
        """The same series restricted to some stations, in the order given."""
        index = [self.station_ids.index(s) for s in station_ids]
        return replace(
            self,
            station_ids=tuple(station_ids),
            latitude_deg=self.latitude_deg[index],
            longitude_deg=self.longitude_deg[index],
            positions_m=self.positions_m[:, index],
            breaks=self.breaks[:, index],
        )


def network_from_positions(
    positions: Mapping[str, Iterable[GnssPosition]],
    coordinates: Mapping[str, tuple[float, float]],
    *,
    step: timedelta = timedelta(days=1),
    breaks: Mapping[str, Iterable[datetime]] | None = None,
    max_horizontal_sigma_m: float | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> NetworkSeries:
    """Grid real positions. Nothing is interpolated: an absent epoch stays absent.

    ``max_horizontal_sigma_m`` drops an epoch on its *formal* sigma, never on its position. A
    position-based outlier test would be allowed to delete the signal being searched for.
    """
    ids = tuple(sorted(positions))
    missing = [s for s in ids if s not in coordinates]
    if not ids or missing:
        msg = f"no stations, or no coordinates for {missing}"
        raise ValueError(msg)
    rows = {
        s: sorted(
            (
                p
                for p in positions[s]
                if (start is None or p.valid_time >= start) and (end is None or p.valid_time < end)
            ),
            key=lambda p: p.valid_time,
        )
        for s in ids
    }
    empty = [s for s in ids if not rows[s]]
    if empty:
        msg = f"stations with no positions in the requested span: {empty}"
        raise ValueError(msg)
    first = min(r[0].valid_time for r in rows.values())
    last = max(r[-1].valid_time for r in rows.values())
    n = round((last - first) / step) + 1
    grid = np.full((n, len(ids), 3), np.nan)
    broken = np.zeros((n, len(ids)), dtype=np.bool_)
    for column, station in enumerate(ids):
        for p in rows[station]:
            offset = (p.valid_time - first) / step
            i = round(offset)
            if abs(offset - i) > 1e-6:
                msg = f"{station} at {p.valid_time.isoformat()} is off the {step} grid"
                raise ValueError(msg)
            if not math.isnan(grid[i, column, 0]):
                msg = f"{station} has two positions for {p.valid_time.isoformat()}"
                raise ValueError(msg)
            if max_horizontal_sigma_m is not None and (
                max(p.sigma_e, p.sigma_n) > max_horizontal_sigma_m
            ):
                continue
            grid[i, column] = (p.east_m, p.north_m, p.up_m)
        for instant in (breaks or {}).get(station, ()):
            i = math.floor((instant - first) / step)
            if 0 <= i < n:
                broken[i, column] = True
    return NetworkSeries(
        station_ids=ids,
        latitude_deg=np.array([coordinates[s][0] for s in ids], dtype=np.float64),
        longitude_deg=np.array([coordinates[s][1] for s in ids], dtype=np.float64),
        start=first,
        step=step,
        positions_m=grid,
        breaks=broken,
        synthetic=False,
    )


def inject(
    series: NetworkSeries,
    unit_displacement: FloatArray,
    ramp: Ramp,
    *,
    moment_n_m: float,
    origin_index: int,
) -> NetworkSeries:
    """Add ``moment * unit_displacement * ramp`` to a copy, the origin at the *start* of an epoch.

    ``unit_displacement`` is ``(n_stations, 3)`` metres per N m, for example
    :meth:`rupture.geodesy.okada.RectangularFault.unit_displacement`.
    """
    if unit_displacement.shape != (len(series.station_ids), 3):
        msg = f"unit displacement must be ({len(series.station_ids)}, 3)"
        raise ValueError(msg)
    edges = np.asarray(
        (np.arange(series.n_epochs + 1) - origin_index) * series.step_days, dtype=np.float64
    )
    history = ramp.mean_released(edges[:-1], edges[1:])
    signal = moment_n_m * history[:, None, None] * unit_displacement[None, :, :]
    return replace(
        series,
        positions_m=series.positions_m + signal,
        injections=(*series.injections, Injection(moment_n_m, origin_index, ramp)),
    )
