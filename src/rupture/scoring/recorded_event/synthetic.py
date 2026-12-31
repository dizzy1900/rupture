"""SYNTHETIC catalogues with known parameters, for checking the engine. Nothing here is data.

An ETAS process is drawn inside a region on the sphere with a capped Gutenberg-Richter magnitude
law, and then seen through a declared detection law. Because the process is simulated, the events
the detection law removes are known, which is what a real catalogue can never offer: the exact
intensity of the recorded events (every event a source) can be computed and the score checked
against it.

Three detection laws:

``hard``
    an event is recorded if and only if its bin reaches the level set by the rows recorded before
    it. No recorded row lies below the curve.
``soft``
    an event is recorded with probability ``Phi((m - c + z * sigma) / sigma)``, ``c`` being the
    raw curve from earlier recorded rows. Recorded rows do lie below the curve, as on real data.
``none``
    everything is recorded. The curve still declares a scoring domain.

The parameters are chosen to make a wrong correction visible, not to resemble a region. The
default curve is far harsher than any real network's.

The generator samples the kernels directly in numpy and shares no code with the ``etas`` package.
With the scorer it shares the expected offspring count (``kappa``), the spatial scale, the Omori
distribution it inverts and the curve-to-level routines of ``rupture.domain``. An error in one of
those would not show as a miscalibrated score; the pair-by-pair reference and the comparison with
the package in ``tests/unit/recorded_event`` are what would find it.
"""

from __future__ import annotations

import heapq
import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

import numpy as np
import numpy.typing as npt
from scipy.special import ndtr

from rupture.domain.completeness import StaiCoefficients
from rupture.domain.recorded_events import (
    RAW_CURVE_FLOOR_BELOW_REFERENCE,
    SYNTHETIC_PREFIX,
    BinnedMagnitudeLaw,
    LevelSteps,
    level_steps,
    snapped_levels,
)
from rupture.scoring.recorded_event.geometry import RegionGeometry
from rupture.scoring.recorded_event.kernels import (
    EtasParameters,
    kappa,
    omori_cdf,
    spatial_scale,
)
from rupture.scoring.recorded_event.score import RecordedCatalogue

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]
BoolArray = npt.NDArray[np.bool_]

Thinning = Literal["hard", "soft", "none"]
Placement = Callable[[np.random.Generator, int], tuple[FloatArray, FloatArray]]
"""Longitudes and latitudes of that many background events, drawn independently."""

SYNTHETIC_CURVE = StaiCoefficients(
    offset=2.0,
    decay=0.75,
    citation="synthetic: declared for the engine's own checks, not measured anywhere",
)
TRUE_PARAMETERS = EtasParameters(
    log10_mu=-5.7,
    log10_k0=-2.98,
    a=2.0,
    log10_c=-2.0,
    omega=0.1,
    log10_tau=2.5,
    log10_d=-1.0,
    gamma=1.0,
    rho=1.0,
)
"""The parameters of ADR-0073's synthetic check: ``alpha = 1.0``, under half of ``beta = ln 10``."""


@dataclass(frozen=True)
class SyntheticSetup:
    """Everything a SYNTHETIC catalogue is drawn from."""

    parameters: EtasParameters
    law: BinnedMagnitudeLaw
    curve: StaiCoefficients
    geometry: RegionGeometry
    auxiliary_days: float
    end_days: float
    thinning: Thinning = "hard"
    sigma: float = 0.0
    z: float = 2.0

    def __post_init__(self) -> None:
        if self.law.kind != "gutenberg-richter":
            msg = "SYNTHETIC catalogues are drawn from an exact Gutenberg-Richter law"
            raise ValueError(msg)
        if not 0.0 < self.auxiliary_days < self.end_days:
            msg = "need 0 < auxiliary_days < end_days"
            raise ValueError(msg)
        if (self.thinning == "soft") != (self.sigma > 0.0):
            msg = "sigma must be positive for soft thinning and zero otherwise"
            raise ValueError(msg)

    @property
    def window(self) -> tuple[float, float]:
        return self.auxiliary_days, self.end_days


def default_setup(thinning: Thinning = "hard", *, sigma: float = 0.0) -> SyntheticSetup:
    """A 4 degree box near the equator, 800 days with 100 auxiliary, bins 3.0 to 7.4."""
    return SyntheticSetup(
        parameters=TRUE_PARAMETERS,
        law=BinnedMagnitudeLaw.gutenberg_richter(
            beta=math.log(10.0), m_ref=3.0, delta_m=0.1, m_top=7.45
        ),
        curve=SYNTHETIC_CURVE,
        geometry=RegionGeometry(((0.0, 1.0), (4.0, 1.0), (4.0, 5.0), (0.0, 5.0))),
        auxiliary_days=100.0,
        end_days=800.0,
        thinning=thinning,
        sigma=sigma,
    )


@dataclass(frozen=True)
class SyntheticCatalogue:
    """One SYNTHETIC realisation: every event, which were recorded, and what each was judged by."""

    setup: SyntheticSetup
    days: FloatArray
    lon: FloatArray
    lat: FloatArray
    bin_index: IntArray
    recorded: BoolArray
    level: IntArray
    raw_curve: FloatArray

    def __len__(self) -> int:
        return int(self.days.size)

    def steps(self) -> LevelSteps:
        """The level over the whole catalogue, from the recorded rows alone."""
        law = self.setup.law
        magnitudes = law.m_ref + law.delta_m * self.bin_index
        return level_steps(
            self.days[self.recorded],
            magnitudes[self.recorded],
            curve=self.setup.curve,
            m_ref=law.m_ref,
            delta_m=law.delta_m,
            window=(0.0, self.setup.end_days),
            max_level=law.top_level,
        )

    def complete(self) -> RecordedCatalogue:
        """Every event, with the recorded ones flagged: what the all-source intensity needs."""
        return RecordedCatalogue(
            days=self.days,
            lon=self.lon,
            lat=self.lat,
            bin_index=self.bin_index,
            level=self.level,
            dataset=f"{SYNTHETIC_PREFIX}-{self.setup.thinning}-complete",
            raw_curve=self.raw_curve,
            recorded=self.recorded,
        )

    def as_recorded(self) -> RecordedCatalogue:
        """Only the recorded rows: all that a real catalogue would hold."""
        keep = self.recorded
        return RecordedCatalogue(
            days=self.days[keep],
            lon=self.lon[keep],
            lat=self.lat[keep],
            bin_index=self.bin_index[keep],
            level=self.level[keep],
            dataset=f"{SYNTHETIC_PREFIX}-{self.setup.thinning}",
            raw_curve=self.raw_curve[keep],
        )


def _uniform_in_region(
    rng: np.random.Generator, geometry: RegionGeometry, n: int
) -> tuple[FloatArray, FloatArray]:
    """Points uniform in area inside the polygon, by rejection from its bounding box."""
    v = geometry.vertices
    west, east = float(v[:, 0].min()), float(v[:, 0].max())
    south, north = float(v[:, 1].min()), float(v[:, 1].max())
    lon = np.empty(0, dtype=np.float64)
    lat = np.empty(0, dtype=np.float64)
    while lon.size < n:
        m = max(64, 2 * (n - lon.size))
        x = west + (east - west) * rng.random(m)
        if geometry.earth_radius_km is None:
            y = south + (north - south) * rng.random(m)
        else:
            s0, s1 = math.sin(math.radians(south)), math.sin(math.radians(north))
            y = np.degrees(np.arcsin(s0 + (s1 - s0) * rng.random(m)))
        ok = geometry.contains(x, y)
        lon, lat = np.concatenate((lon, x[ok])), np.concatenate((lat, y[ok]))
    return lon[:n], lat[:n]


def smoothed_places(  # noqa: PLR0917 - the generator and region, then the map
    rng: np.random.Generator,
    geometry: RegionGeometry,
    n: int,
    lon: FloatArray,
    lat: FloatArray,
    weight: FloatArray,
    *,
    sigma: float,
    share: float,
) -> tuple[FloatArray, FloatArray]:
    """Points from ``(1 - share) / |A| + share * K``, with ``K`` the Gaussian map of ADR-0092.

    A centre is drawn by weight, then a displacement, and both are drawn again when the point falls
    outside. That is ``K``'s normalisation: over the region as a whole, not kernel by kernel."""
    smooth = int(rng.binomial(n, share))
    x, y = _uniform_in_region(rng, geometry, n - smooth)
    chance, radius = weight / weight.sum(), geometry.earth_radius_km
    while x.size < n:
        m = max(64, 2 * (n - x.size))
        j = rng.choice(lon.size, size=m, p=chance)
        distance = sigma * np.sqrt(-2.0 * np.log1p(-rng.random(m)))
        px, py = _displace(lon[j], lat[j], distance, rng.random(m) * 2.0 * math.pi, radius)
        keep = geometry.contains(px, py)
        if radius is not None:  # the ring's true circumference, as for the aftershocks below
            keep &= rng.random(m) < np.sinc(np.minimum(distance / radius / math.pi, 1.0))
        x, y = np.concatenate((x, px[keep])), np.concatenate((y, py[keep]))
    return x[:n], y[:n]


def _displace(
    lon: FloatArray,
    lat: FloatArray,
    distance: FloatArray,
    bearing: FloatArray,
    radius: float | None,
) -> tuple[FloatArray, FloatArray]:
    """The point at ``distance`` kilometres along ``bearing`` (radians from north)."""
    if radius is None:
        return lon + distance * np.sin(bearing), lat + distance * np.cos(bearing)
    p0, l0, ang = np.radians(lat), np.radians(lon), distance / radius
    p1 = np.arcsin(np.sin(p0) * np.cos(ang) + np.cos(p0) * np.sin(ang) * np.cos(bearing))
    l1 = l0 + np.arctan2(
        np.sin(bearing) * np.sin(ang) * np.cos(p0), np.cos(ang) - np.sin(p0) * np.sin(p1)
    )
    return np.degrees(l1), np.degrees(p1)


def _delays(setup: SyntheticSetup) -> tuple[FloatArray, FloatArray]:
    """The Omori distribution on a grid of delays, for drawing by inversion."""
    grid = np.concatenate(([0.0], np.logspace(-9, math.log10(setup.end_days), 40_001)))
    return grid, omori_cdf(setup.parameters, grid)


def _children(  # noqa: PLR0917 - parents by column, then the delays to draw from
    rng: np.random.Generator,
    setup: SyntheticSetup,
    days: FloatArray,
    lon: FloatArray,
    lat: FloatArray,
    bins: IntArray,
    grid: FloatArray,
    cdf: FloatArray,
) -> tuple[FloatArray, FloatArray, FloatArray]:
    """One direct aftershock per row given: those that fall inside the region and the span."""
    p, geometry = setup.parameters, setup.geometry
    radius = geometry.earth_radius_km
    draw = rng.random(days.size)
    in_time = draw < cdf[-1]
    delay = np.interp(np.minimum(draw, cdf[-1]), cdf, grid)
    delta = spatial_scale(p, bins, setup.law.delta_m)
    distance = np.sqrt(delta * (np.power(1.0 - rng.random(days.size), -1.0 / p.rho) - 1.0))
    bearing = rng.random(days.size) * 2.0 * math.pi
    if radius is None:
        on_sphere = np.ones(days.size, dtype=bool)
    else:
        # The kernel is a density per unit area. On the sphere a ring at geodesic distance r
        # has circumference 2 pi Re sin(r / Re), not 2 pi r, so a planar draw is kept with
        # probability sin(r / Re) / (r / Re).
        ang = distance / radius
        capped = np.minimum(ang, math.pi)
        ratio = np.where(ang > 0.0, np.sin(capped) / np.maximum(ang, 1e-300), 1.0)
        on_sphere = (ang < math.pi) & (rng.random(days.size) < ratio)
    x, y = _displace(lon, lat, distance, bearing, radius)
    t = days + delay
    keep = in_time & on_sphere & (t < setup.end_days) & geometry.contains(x, y)
    return t[keep], x[keep], y[keep]


def _draw_process(rng: np.random.Generator, setup: SyntheticSetup) -> tuple[FloatArray, ...]:
    p, law, geometry = setup.parameters, setup.law, setup.geometry
    grid, cdf = _delays(setup)
    pmf = law.probabilities()

    n = int(rng.poisson(p.mu * geometry.area_km2() * setup.end_days))
    days = rng.random(n) * setup.end_days
    lon, lat = _uniform_in_region(rng, geometry, n)
    generations: list[tuple[FloatArray, FloatArray, FloatArray, IntArray]] = []
    while days.size:
        bins = rng.choice(pmf.size, size=days.size, p=pmf).astype(np.int64)
        generations.append((days, lon, lat, bins))
        children = rng.poisson(kappa(p, bins, law.delta_m))
        parent = np.repeat(np.arange(days.size), children)
        days, lon, lat = _children(
            rng, setup, days[parent], lon[parent], lat[parent], bins[parent], grid, cdf
        )
    cols = [np.concatenate(c) for c in zip(*generations, strict=True)] if generations else []
    if not cols:
        empty = np.zeros(0, dtype=np.float64)
        return empty, empty, empty, np.zeros(0, dtype=np.int64)
    order = np.argsort(cols[0], kind="stable")
    return tuple(c[order] for c in cols)


def _observe(
    rng: np.random.Generator, setup: SyntheticSetup, days: FloatArray, bins: IntArray
) -> tuple[BoolArray, IntArray, FloatArray]:
    """Which events are recorded, and the level and raw curve each was judged by.

    Sequential by construction: whether an event is recorded depends on the rows recorded before
    it, and on nothing else.
    """
    law, curve = setup.law, setup.curve
    magnitudes = law.m_ref + law.delta_m * bins
    floor = law.m_ref - RAW_CURVE_FLOOR_BELOW_REFERENCE
    n = days.size
    recorded = np.zeros(n, dtype=bool)
    level = np.zeros(n, dtype=np.int64)
    raw = np.full(n, floor, dtype=np.float64)
    uniform = rng.random(n)
    kept_days = np.empty(n, dtype=np.float64)
    kept_mags = np.empty(n, dtype=np.float64)
    count = 0
    for i in range(n):
        earlier = kept_days[:count] < days[i]
        if earlier.any():
            curve_now = curve.mc_after(
                kept_mags[:count][earlier], days[i] - kept_days[:count][earlier]
            )
            raw[i] = max(floor, float(curve_now.max()))
        level[i] = snapped_levels(
            raw[i], m_ref=law.m_ref, delta_m=law.delta_m, max_level=law.top_level
        )
        if setup.thinning == "none":
            keep = True
        elif setup.thinning == "hard":
            keep = bool(bins[i] >= level[i])
        else:
            margin = magnitudes[i] - raw[i]
            keep = bool(uniform[i] < ndtr((margin + setup.z * setup.sigma) / setup.sigma))
        if keep:
            recorded[i] = True
            kept_days[count], kept_mags[count] = days[i], magnitudes[i]
            count += 1
    return recorded, level, raw


def simulate(rng: np.random.Generator, setup: SyntheticSetup) -> SyntheticCatalogue:
    """One SYNTHETIC catalogue: the whole process, then what the detection law keeps of it."""
    days, lon, lat, drawn = _draw_process(rng, setup)
    bins = np.asarray(drawn, dtype=np.int64)
    recorded, level, raw = _observe(rng, setup, days, bins)
    return SyntheticCatalogue(
        setup=setup,
        days=days,
        lon=lon,
        lat=lat,
        bin_index=bins,
        recorded=recorded,
        level=level,
        raw_curve=raw,
    )


def simulate_recorded_event_etas_i(
    rng: np.random.Generator,
    setup: SyntheticSetup,
    *,
    weight_exponent: float = 1.0,
    place: Placement | None = None,
    history: SyntheticCatalogue | None = None,
) -> SyntheticCatalogue:
    """One SYNTHETIC catalogue drawn from E1's own intensity, for which E1 is exactly right.

    :func:`simulate` draws an ETAS process and hides events from it; E1 only approximates what is
    left. Here a recorded event at level ``l`` has ``w_l**eta * kappa_k`` aftershocks of any
    magnitude in the mean, and one that falls below the level at its instant leaves no trace: it
    is no row and has no aftershocks. That is ``q_l(t) * Lambda_E1(t, x)`` with the law's marks.

    ``place`` puts the background elsewhere than evenly, which makes it E2's intensity where the
    background is E2's. ``history`` is a catalogue of the same process that this one continues from
    its end: its rows come first, and their aftershocks go on.
    """
    if setup.thinning != "hard":
        msg = "E1's own process has the hard detection law"
        raise ValueError(msg)
    p, law, geometry = setup.parameters, setup.law, setup.geometry
    grid, cdf = _delays(setup)
    pmf, floor = law.probabilities(), law.m_ref - RAW_CURVE_FLOOR_BELOW_REFERENCE
    weight = np.power(law.source_weight(p.alpha), weight_exponent)
    begin = 0.0 if history is None else history.setup.end_days
    span = setup.end_days - begin
    n = int(rng.poisson(p.mu * geometry.area_km2() * span))
    at_days = begin + rng.random(n) * span
    where = _uniform_in_region(rng, geometry, n) if place is None else place(rng, n)
    waiting = list(zip(at_days, *where, strict=True))
    rows: list[tuple[float, float, float, int, int, float]] = []
    days: FloatArray = np.empty(0)
    magnitudes: FloatArray = np.empty(0)

    def aftershocks(t: float, x: float, y: float, k: int, level: int) -> list[tuple[Any, ...]]:
        many = int(rng.poisson(weight[level] * float(kappa(p, k, law.delta_m))))
        at = [np.full(many, v) for v in (t, x, y)]
        drawn = _children(rng, setup, at[0], at[1], at[2], np.full(many, k), grid, cdf)
        return list(zip(*drawn, strict=True))

    if history is not None:
        old = (history.days, history.lon, history.lat, history.bin_index, history.level)
        rows = list(zip(*(c.tolist() for c in (*old, history.raw_curve)), strict=True))
        days = history.days
        magnitudes = np.asarray(law.m_ref + law.delta_m * history.bin_index, dtype=np.float64)
        for row in rows:
            waiting += [child for child in aftershocks(*row[:5]) if child[0] >= begin]
    heapq.heapify(waiting)
    while waiting:
        t, x, y = heapq.heappop(waiting)
        earlier = days < t
        raw = floor
        if earlier.any():
            curve_now = setup.curve.mc_after(magnitudes[earlier], t - days[earlier])
            raw = max(floor, float(curve_now.max()))
        level = int(
            snapped_levels(raw, m_ref=law.m_ref, delta_m=law.delta_m, max_level=law.top_level)
        )
        k = int(rng.choice(pmf.size, p=pmf))
        if k < level:
            continue
        rows.append((t, x, y, k, level, raw))
        days = np.append(days, t)
        magnitudes = np.append(magnitudes, law.m_ref + law.delta_m * k)
        for child in aftershocks(t, x, y, k, level):
            heapq.heappush(waiting, child)
    columns = list(zip(*rows, strict=True)) or [()] * 6
    return SyntheticCatalogue(
        setup=setup,
        days=days,
        lon=np.asarray(columns[1], dtype=np.float64),
        lat=np.asarray(columns[2], dtype=np.float64),
        bin_index=np.asarray(columns[3], dtype=np.int64),
        recorded=np.ones(days.size, dtype=bool),
        level=np.asarray(columns[4], dtype=np.int64),
        raw_curve=np.asarray(columns[5], dtype=np.float64),
    )


__all__ = [
    "SYNTHETIC_CURVE",
    "TRUE_PARAMETERS",
    "Placement",
    "SyntheticCatalogue",
    "SyntheticSetup",
    "default_setup",
    "simulate",
    "simulate_recorded_event_etas_i",
    "smoothed_places",
]
