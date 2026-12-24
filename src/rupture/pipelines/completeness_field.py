"""The first estimator that fills :class:`~rupture.domain.completeness_field.CompletenessField`.

For every cell of a regular grid it takes the nearest ``n_nearest`` earthquakes to the cell centre
within ``max_radius_km``, runs one of the named scalar estimators of
:mod:`rupture.pipelines.completeness` on their magnitudes, and bootstraps an interval. See ADR-0074.

**What it is.** The catalogue-derived version ROADMAP section T2 describes as the weaker one. It
estimates the catalogue's completeness from the catalogue, assuming the Gutenberg-Richter law holds
below the point where counts roll over: a real change in the magnitude distribution and a loss of
detection look the same to it. The station-based version is unbuilt.

**When a cell is null**, and why (``unknown_reason``):

* fewer than ``min_events`` in reach;
* the estimator returned nothing, or did so on more than half of the bootstrap replicates;
* the estimate sits on the lowest magnitude bin the catalogue fully samples. A catalogue queried at
  M >= 3 has its fullest bin at the cut wherever the network does better than M 3, and
  "Mc = 3.2 everywhere" is then a fact about the query. This is the failure that would otherwise
  look most like a result.

**The interval** is a percentile bootstrap over the events of the neighbourhood, widened outward to
the 0.1 grid and to contain the estimate. It treats events as independent, which a catalogue with
sequences violates, and it measures sampling noise only: not the bias of the estimator, and not the
smearing of a real boundary across ``neighbourhood_radius_km``. On the poorly monitored side of a
SYNTHETIC step ``mc_high`` was below the true Mc in 47 % of cells (ADR-0074), so it is not a safe
threshold there. Neighbouring cells share events, so their estimates are not independent either.

**Converted magnitudes.** Scordilis (2006) maps the 0.1 mb lattice onto a 0.085 Mw lattice, so about
every sixth 0.1 bin (3 in 17) receives two mb values, and maximum curvature looks for the fullest
bin. On a SYNTHETIC catalogue the resulting error ran from -0.18 to +0.18 depending on where the
threshold fell on the lattice, twice with no scatter at all, so the bootstrap interval cannot reveal
it (ADR-0074). The notes count converted magnitudes; treat a field built mostly on them as
unreliable.

**Leakage.** Only events with ``window_start <= origin_time < window_end`` are read.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from itertools import pairwise

import numpy as np
from numpy.typing import NDArray

from rupture.domain import Catalog, EventType, McMethod, Region, utc_now
from rupture.domain.completeness_field import (
    CompletenessCell,
    CompletenessField,
    UnknownMcReason,
)
from rupture.domain.completeness_xt import great_circle_km
from rupture.pipelines.completeness import (
    LOG10_E,
    MAXC_CORRECTION,
    MIN_EVENTS_FOR_B,
    STABILITY_BINS,
    b_value_stability,
    bin_magnitudes,
    maximum_curvature,
)
from rupture.pipelines.magnitudes import SCORDILIS_2006

BBox = tuple[float, float, float, float]
"""``(min_longitude, min_latitude, max_longitude, max_latitude)``."""

MIN_REPLICATE_YIELD = 0.5
SUPPORTED_METHODS = (McMethod.MAXIMUM_CURVATURE, McMethod.B_VALUE_STABILITY)

FloatArray = NDArray[np.float64]


@dataclass(frozen=True, slots=True)
class FieldConfig:
    """Every choice the estimate depends on. All of it is written into the field's notes.

    ``lowest_full_bin`` is the smallest magnitude bin the catalogue samples completely *as a query*,
    whatever the network did. Only the caller knows it. Left None it is taken, conservatively, as
    one bin above the smallest magnitude present in the window: the bin containing a cut is usually
    half empty. Events below it are not used.
    """

    cell_size_deg: float = 0.5
    n_nearest: int = 150
    max_radius_km: float = 100.0
    min_events: int = 50
    method: McMethod = McMethod.MAXIMUM_CURVATURE
    n_bootstrap: int = 200
    confidence: float = 0.95
    delta_m: float = 0.1
    lowest_full_bin: float | None = None
    seed: int = 0

    def __post_init__(self) -> None:
        if self.method not in SUPPORTED_METHODS:
            msg = f"no field estimator for {self.method}; supported: {SUPPORTED_METHODS}"
            raise ValueError(msg)
        if self.min_events < MIN_EVENTS_FOR_B:
            msg = f"min_events must be >= {MIN_EVENTS_FOR_B}"
            raise ValueError(msg)
        if self.n_nearest < self.min_events:
            msg = "n_nearest must be >= min_events, or every cell is unknown by construction"
            raise ValueError(msg)
        if not (self.cell_size_deg > 0 and self.max_radius_km > 0 and self.delta_m > 0):
            msg = "cell_size_deg, max_radius_km and delta_m must be positive"
            raise ValueError(msg)
        if self.n_bootstrap < 1 or not 0.0 < self.confidence < 1.0:
            msg = "n_bootstrap must be >= 1 and confidence must be inside (0, 1)"
            raise ValueError(msg)


@dataclass(frozen=True, slots=True)
class McEstimate:
    """One neighbourhood's answer: an Mc with an interval, or a reason there is none."""

    mc: float | None
    low: float | None
    high: float | None
    reason: UnknownMcReason | None


def estimate_with_interval(
    mags: Sequence[float] | FloatArray,
    config: FieldConfig,
    *,
    lowest_full_bin: float,
    rng: np.random.Generator,
) -> McEstimate:
    """The named estimator on one set of magnitudes, with a percentile-bootstrap interval."""
    arr = np.asarray(mags, dtype=np.float64)
    if arr.size < config.min_events:
        return McEstimate(None, None, None, UnknownMcReason.TOO_FEW_EVENTS)
    point: float | None
    if config.method is McMethod.MAXIMUM_CURVATURE:
        point = maximum_curvature(arr, config.delta_m)
        rolls_over_at = point - MAXC_CORRECTION
    else:
        stable = b_value_stability(arr, config.delta_m)
        point = None if stable is None else round(stable[0], 2)
        rolls_over_at = math.nan if point is None else point
    if point is None:
        return McEstimate(None, None, None, UnknownMcReason.METHOD_REFUSED)
    if rolls_over_at < lowest_full_bin + config.delta_m / 2:
        return McEstimate(None, None, None, UnknownMcReason.AT_CATALOGUE_FLOOR)
    reps = bootstrap_mc(arr, config.method, config.n_bootstrap, config.delta_m, rng)
    ok = reps[np.isfinite(reps)]
    if ok.size < MIN_REPLICATE_YIELD * reps.size:
        return McEstimate(None, None, None, UnknownMcReason.METHOD_REFUSED)
    tail = (1.0 - config.confidence) / 2.0
    low = float(np.quantile(ok, tail, method="lower"))
    high = float(np.quantile(ok, 1.0 - tail, method="higher"))
    return McEstimate(point, round(min(low, point), 2), round(max(high, point), 2), None)


def bootstrap_mc(
    mags: FloatArray,
    method: McMethod,
    n_bootstrap: int,
    delta_m: float,
    rng: np.random.Generator,
) -> FloatArray:
    """Replicate estimates; NaN where a replicate has none.

    Both estimators see only binned magnitudes, so resampling n events with replacement is exactly
    a multinomial draw over the bin counts. That is what makes a field affordable, and it means the
    estimators are re-expressed on count matrices below. Tests hold those equal, replicate by
    replicate, to the scalar functions they stand in for.
    """
    index = np.rint(bin_magnitudes(mags, delta_m) / delta_m).astype(np.int64)
    first = int(index.min())
    counts = np.bincount(index - first)
    draws = rng.multinomial(int(counts.sum()), counts / counts.sum(), size=n_bootstrap)
    if method is McMethod.MAXIMUM_CURVATURE:
        return maxc_from_counts(draws, first, delta_m)
    return stability_from_counts(draws, first, delta_m)


def maxc_from_counts(counts: NDArray[np.int64], first: int, delta_m: float) -> FloatArray:
    """:func:`maximum_curvature` for each row; bin ``j`` is magnitude ``(first + j) * delta_m``."""
    # argmax returns the first maximum, which is the scalar function's lowest-magnitude tie rule
    mode = first + np.argmax(counts, axis=1)
    return np.asarray(np.round(mode * delta_m + MAXC_CORRECTION, 2), dtype=np.float64)


def stability_from_counts(counts: NDArray[np.int64], first: int, delta_m: float) -> FloatArray:
    """:func:`b_value_stability` for each row, or NaN where no cut-off is stable."""
    m = (first + np.arange(counts.shape[1])) * delta_m

    def at_or_above(weights: FloatArray) -> FloatArray:
        summed = np.cumsum((counts * weights)[:, ::-1], axis=1)[:, ::-1]
        return np.asarray(summed, dtype=np.float64)

    shifted = m - m[0]  # keeps the second-moment subtraction well conditioned
    n = at_or_above(np.ones_like(m))
    s1 = at_or_above(shifted)
    s2 = at_or_above(shifted**2)
    with np.errstate(divide="ignore", invalid="ignore"):
        mean = s1 / n
        excess = mean - (shifted - delta_m / 2)
        b = LOG10_E / excess
        spread = np.maximum(s2 - n * mean**2, 0.0)
        sigma = 2.3 * b * b * np.sqrt(spread / (n * (n - 1)))
    b[n < MIN_EVENTS_FOR_B] = np.nan
    out = np.full(counts.shape[0], np.nan)
    n_cut = counts.shape[1] - STABILITY_BINS + 1
    if n_cut < 1:
        return out
    b_ave = np.mean([b[:, k : k + n_cut] for k in range(STABILITY_BINS)], axis=0)
    stable = np.abs(b_ave - b[:, :n_cut]) <= sigma[:, :n_cut]  # NaN compares False
    # the scalar scan starts at the replicate's own smallest magnitude, not the parent sample's
    stable &= np.cumsum(counts, axis=1)[:, :n_cut] > 0
    hit = stable.any(axis=1)
    out[hit] = np.round(m[np.argmax(stable[hit], axis=1)], 2)
    return out


def estimate_completeness_field(
    catalog: Catalog,
    *,
    window_start: datetime,
    window_end: datetime,
    area: Region | BBox,
    config: FieldConfig | None = None,
) -> CompletenessField:
    """Mc(x) over ``area`` from the events of ``[window_start, window_end)``.

    Cells are aligned to whole multiples of ``cell_size_deg``; for a :class:`Region` those whose
    centre is inside the polygon are kept. Events outside ``area`` but within reach of a cell are
    read, because the edge of a region is not the edge of a network. Every cell is returned,
    including the null ones: a field that silently dropped them would hide where it knows nothing.
    """
    cfg = config or FieldConfig()
    window = catalog.between(window_start, window_end)
    quakes = [e for e in window.events if e.event_type is EventType.EARTHQUAKE]
    used = [e for e in quakes if e.mw is not None]
    lon = np.array([e.longitude for e in used], dtype=np.float64)
    lat = np.array([e.latitude for e in used], dtype=np.float64)
    mw = np.array([e.mw for e in used], dtype=np.float64)

    if cfg.lowest_full_bin is not None:
        floor, floor_text = cfg.lowest_full_bin, "declared"
    elif mw.size:
        floor = float(bin_magnitudes(mw, cfg.delta_m).min()) + cfg.delta_m
        floor_text = "inferred as one bin above the smallest magnitude in the window"
    else:
        floor, floor_text = 0.0, "undefined, no events"
    keep = mw >= floor - cfg.delta_m / 2 - 1e-9
    lon, lat, mw = lon[keep], lat[keep], mw[keep]
    converted = sum(
        (e.mw_conversion or "").startswith(SCORDILIS_2006)
        for e, k in zip(used, keep, strict=True)
        if k
    )

    cells: list[CompletenessCell] = []
    half = cfg.cell_size_deg / 2.0
    for i, j in _grid(area, cfg.cell_size_deg):
        west, south = round(i * cfg.cell_size_deg, 6), round(j * cfg.cell_size_deg, 6)
        inside = (
            (lon >= west)
            & (lon < west + cfg.cell_size_deg)
            & (lat >= south)
            & (lat < south + cfg.cell_size_deg)
        )
        distance = great_circle_km(west + half, south + half, lon, lat)
        nearest = np.argsort(distance, kind="stable")[: cfg.n_nearest]
        nearest = nearest[distance[nearest] <= cfg.max_radius_km]
        # seeded per cell, so a cell's interval does not depend on which other cells were asked for
        rng = np.random.default_rng([cfg.seed, i + 1_000_000, j + 1_000_000])
        est = estimate_with_interval(mw[nearest], cfg, lowest_full_bin=floor, rng=rng)
        cells.append(
            CompletenessCell(
                lon=west,
                lat=south,
                mc=est.mc,
                mc_low=est.low,
                mc_high=est.high,
                n_events=int(inside.sum()),
                method=cfg.method,
                n_neighbourhood=int(nearest.size),
                neighbourhood_radius_km=(
                    round(float(distance[nearest].max()), 3) if nearest.size else 0.0
                ),
                unknown_reason=est.reason,
            )
        )
    known = sum(c.mc is not None for c in cells)
    margin = MAXC_CORRECTION if cfg.method is McMethod.MAXIMUM_CURVATURE else 0.0
    censored = sum(
        c.mc_low is not None and c.mc_low - margin < floor + cfg.delta_m / 2 for c in cells
    )
    notes = (
        f"catalogue-derived Mc(x) (ADR-0074), circular: completeness is inferred from the "
        f"catalogue in question, not from stations. Catalogue {catalog.id}; "
        f"nearest {cfg.n_nearest} events within {cfg.max_radius_km:g} km of the cell centre, "
        f"minimum {cfg.min_events}; {cfg.n_bootstrap} iid bootstrap replicates, "
        f"{cfg.confidence:.0%} percentile interval, seed {cfg.seed}; bins {cfg.delta_m:g}; "
        f"lowest full bin {floor:.2f} ({floor_text}); {known} of {len(cells)} cells known, "
        f"{censored} of them with an interval reaching that bin. "
        f"{int(mw.size)} earthquakes used, {len(quakes) - len(used)} without Mw and "
        f"{int((~keep).sum())} below the lowest full bin excluded; {converted} of those used have "
        f"an Mw converted from mb or Ms."
    )
    return CompletenessField(
        region_id=area.id if isinstance(area, Region) else catalog.region_id,
        cell_size_deg=cfg.cell_size_deg,
        cells=tuple(cells),
        estimator=str(cfg.method),
        window_start=window_start,
        window_end=window_end,
        computed_at=utc_now(),
        notes=notes,
    )


def _grid(area: Region | BBox, size: float) -> list[tuple[int, int]]:
    """Integer cell indices covering ``area``, south to north and west to east."""
    west, south, east, north = area.bbox() if isinstance(area, Region) else area
    if not (west < east and south < north):
        msg = f"empty area {(west, south, east, north)}"
        raise ValueError(msg)
    eps = 1e-9
    columns = range(math.floor(west / size + eps), math.ceil(east / size - eps))
    rows = range(math.floor(south / size + eps), math.ceil(north / size - eps))
    out = [(i, j) for j in rows for i in columns]
    if isinstance(area, Region):
        ring = area.closed_ring()
        out = [(i, j) for i, j in out if _inside(ring, (i + 0.5) * size, (j + 0.5) * size)]
    return out


def _inside(ring: Sequence[tuple[float, float]], x: float, y: float) -> bool:
    """Even-odd point-in-polygon test on a closed ring."""
    hit = False
    for (x0, y0), (x1, y1) in pairwise(ring):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            hit = not hit
    return hit
