"""An independent recount of a SYNTHETIC baseline-recipe run (mark T1 of the runner's plan).

Written from the definitions in ADR-0084, ADR-0087 and ADR-0090 with plain loops. It takes the
catalogue, the fitted parameters and the declared settings, and shares with the runner only
``expected_triggered_counts``, which has its own checks (ADR-0077) and is fed a source table built
here, and the region's lattice and polygon. It imports none of the runner's modules and none of the
model classes.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

import numpy as np

from rupture.adapters.forecasting.etas_expected import (
    BackgroundParents,
    SmoothedParents,
    SourceTable,
    expected_triggered_counts,
)
from rupture.adapters.forecasting.grid import build_lattice, region_polygon
from rupture.domain import Catalog, Region

RADIUS = 6378.1


@dataclass(frozen=True)
class Source:
    time: datetime
    lat: float
    lon: float
    magnitude: float  # the centre of its bin


def _tenth(magnitude: float) -> int:
    return math.floor(round(magnitude * 100) / 10 + 0.5)


def _sources(catalog: Catalog, region: Region, at: datetime, mc: float, aligned: bool) -> list:
    west, east = (f(p[0] for p in region.polygon) for f in (min, max))
    south, north = (f(p[1] for p in region.polygon) for f in (min, max))
    out = []
    for e in catalog.events:
        enough = _tenth(e.mw) >= round(mc * 10) if aligned else e.mw >= mc
        inside = west <= e.longitude <= east and south <= e.latitude <= north
        if e.origin_time < at and enough and inside:
            # the published recipe leaves rounding to the package, whose floating-point division
            # puts some magnitudes on a bin's edge (4.35) in the bin below (ADR-0084, repair A)
            tenth = _tenth(e.mw) if aligned else math.floor(e.mw / 0.1 + 0.5)
            out.append(Source(e.origin_time, e.latitude, e.longitude, tenth / 10))
    return sorted(out, key=lambda s: s.time)


def _km(a: Source, b: Source) -> float:
    la, lb = math.radians(a.lat), math.radians(b.lat)
    half = math.sin((la - lb) / 2) ** 2
    half += math.cos(la) * math.cos(lb) * math.sin(math.radians(a.lon - b.lon) / 2) ** 2
    return 2 * RADIUS * math.asin(math.sqrt(half))


def _background_chance(events: list, i: int, p: dict[str, float], lower: float) -> float:
    """mu / lambda at event i. Pairs beyond 100 rupture lengths (Wells-Coppersmith) are dropped."""
    mu, rate = 10 ** p["log10_mu"], 0.0
    for source in events:
        days = (events[i].time - source.time) / timedelta(days=1)
        if days <= 0:
            continue
        r = _km(events[i], source)
        if r > 100 * 10 ** (0.59 * source.magnitude - 2.44):
            continue
        above = source.magnitude - lower
        rate += (
            10 ** p["log10_k0"]
            * math.exp(p["a"] * above)
            * math.exp(-days / 10 ** p["log10_tau"])
            / (days + 10 ** p["log10_c"]) ** (1 + p["omega"])
            / (r * r + 10 ** p["log10_d"] * math.exp(p["gamma"] * above)) ** (1 + p["rho"])
        )
    return mu / (mu + rate)


def _phi(x: float) -> float:
    return 0.5 * math.erfc(-x / math.sqrt(2))


def cell_rates(
    catalog: Catalog,
    region: Region,
    at: datetime,
    days: float,
    fit: dict[str, Any],
    *,
    aligned: bool,
    targets_from: datetime | None,
    every_year: bool,
    m_max: float | None,
    smoothed: bool = False,
) -> np.ndarray:
    """Expected events per cell above ``mc - 0.05``. ``targets_from`` None: two years after start"""
    p, mc = fit["parameters"], fit["mc"]
    events = _sources(catalog, region, at, mc, aligned)
    start = targets_from or events[0].time + timedelta(days=2 * 365.25)
    mapped = [i for i, e in enumerate(events) if every_year or e.time > start]
    lattice, size = build_lattice(region), region.cell_size_deg
    mass = np.zeros(lattice.n_cells)
    weights = [_background_chance(events, i, p, mc - 0.05) for i in mapped]
    for i, w in zip(mapped, weights, strict=True):
        for k, (lon, lat) in enumerate(lattice.origins):
            east = _phi((lon + size - events[i].lon) / 0.1) - _phi((lon - events[i].lon) / 0.1)
            north = _phi((lat + size - events[i].lat) / 0.1) - _phi((lat - events[i].lat) / 0.1)
            mass[k] += w * east * north
    parents: BackgroundParents | SmoothedParents
    if smoothed:
        lats, lons = (np.array([getattr(events[i], k) for i in mapped]) for k in ("lat", "lon"))
        parents = SmoothedParents(lats, lons, np.array(weights), 0.1, fit["area_km2"])
    else:
        parents = BackgroundParents(region_polygon(region), fit["area_km2"])
    triggered = expected_triggered_counts(
        p,
        SourceTable.from_columns(
            [e.time for e in events],
            [e.lon for e in events],
            [e.lat for e in events],
            [e.magnitude for e in events],
        ),
        lattice,
        at,
        timedelta(days=days),
        m_ref=mc,
        delta_m=0.1,
        m_max=m_max,
        background=parents,
    ).triggered
    return triggered + 10 ** p["log10_mu"] * fit["area_km2"] * days * mass / mass.sum()


def bin_share(  # noqa: PLR0917
    j: int, lowest: float, beta: float, mc: float, m_max: float | None, top: int
):
    """Share of the magnitude law that starts at ``mc - 0.05`` in target bin ``j``; ``top`` open."""

    def above(m: float) -> float:
        if m_max is None:
            return math.exp(-beta * (m - mc + 0.05))
        end = math.exp(-beta * (m_max + 0.05 - mc + 0.05))
        return max(math.exp(-beta * (m - mc + 0.05)) - end, 0.0) / (1 - end)

    low = lowest + 0.1 * j
    return above(low) - (0.0 if j == top else above(low + 0.1))


def score(  # noqa: PLR0917
    rates: np.ndarray,
    catalog: Catalog,
    region: Region,
    at: datetime,
    days: float,
    beta: float,
    mc: float,
    m_max: float | None,
    lowest: float,
) -> tuple[float, float, int]:
    """Sum of log expected counts over the targets, the total, and the number of targets."""
    top = round((region.magnitude_max - lowest) / 0.1)
    size, logs, n = region.cell_size_deg, 0.0, 0
    origins = build_lattice(region).origins
    for e in catalog.events:
        if not (at <= e.origin_time < at + timedelta(days=days)) or e.mw < lowest:
            continue
        cell = [
            k
            for k, (lon, lat) in enumerate(origins)
            if lon <= e.longitude < lon + size and lat <= e.latitude < lat + size
        ]
        j = min((round(e.mw * 100) - round(lowest * 100)) // 10, top)
        logs += math.log(rates[cell[0]] * bin_share(j, lowest, beta, mc, m_max, top))
        n += 1
    total = float(rates.sum()) * sum(
        bin_share(j, lowest, beta, mc, m_max, top) for j in range(top + 1)
    )
    return logs, total, n
