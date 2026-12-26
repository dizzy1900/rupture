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

import math
from dataclasses import dataclass
from typing import Literal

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


def _draw_process(rng: np.random.Generator, setup: SyntheticSetup) -> tuple[FloatArray, ...]:
    p, law, geometry = setup.parameters, setup.law, setup.geometry
    radius = geometry.earth_radius_km
    grid = np.concatenate(([0.0], np.logspace(-9, math.log10(setup.end_days), 40_001)))
    cdf = omori_cdf(p, grid)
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
        draw = rng.random(parent.size)
        in_time = draw < cdf[-1]
        delay = np.interp(np.minimum(draw, cdf[-1]), cdf, grid)
        delta = spatial_scale(p, bins[parent], law.delta_m)
        distance = np.sqrt(delta * (np.power(1.0 - rng.random(parent.size), -1.0 / p.rho) - 1.0))
        bearing = rng.random(parent.size) * 2.0 * math.pi
        if radius is None:
            on_sphere = np.ones(parent.size, dtype=bool)
        else:
            # The kernel is a density per unit area. On the sphere a ring at geodesic distance r
            # has circumference 2 pi Re sin(r / Re), not 2 pi r, so a planar draw is kept with
            # probability sin(r / Re) / (r / Re).
            ang = distance / radius
            capped = np.minimum(ang, math.pi)
            ratio = np.where(ang > 0.0, np.sin(capped) / np.maximum(ang, 1e-300), 1.0)
            on_sphere = (ang < math.pi) & (rng.random(parent.size) < ratio)
        x, y = _displace(lon[parent], lat[parent], distance, bearing, radius)
        t = days[parent] + delay
        keep = in_time & on_sphere & (t < setup.end_days) & geometry.contains(x, y)
        days, lon, lat = t[keep], x[keep], y[keep]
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


__all__ = [
    "SYNTHETIC_CURVE",
    "TRUE_PARAMETERS",
    "SyntheticCatalogue",
    "SyntheticSetup",
    "default_setup",
    "simulate",
]
