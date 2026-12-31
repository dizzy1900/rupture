"""SYNTHETIC distributional checks of the batched ETAS simulator (ADR-0083, proposed).

``rupture.adapters.forecasting.etas_batch`` claims to draw from the same probability law as the
pinned ``etas`` package. The unit suite tests what can be tested exactly and in seconds. This module
tests the distributions, against closed forms evaluated without the simulator's code and against
the package itself, at sample sizes that take minutes.

Every number here comes from simulated catalogues. The laws resemble the fitted Türkiye and Nepal
parameters so that the hard cases are exercised; nothing here describes either region.

The decision rule, fixed before the first run that counts
---------------------------------------------------------
- One seed: :data:`SEED` for the simulator and :data:`PACKAGE_SEED` for the package's global
  generator (each scenario and part offsets it as :func:`package_sample` states).
- An assertion passes when its p-value is at least :data:`P_LIMIT`. Where an effect-size limit is
  also given, both must hold. No limit moves after a result is seen.
- A failure is investigated. An appeal needs all of :data:`APPEAL_SEEDS` to pass at the same limit
  and is recorded in the ADR.
- **Power comes first.** Each of :data:`MUTANTS` is a deliberately wrong simulator. The check that
  claims to catch it must reject it at ``p < P_LIMIT`` for at least :data:`POWER_NEEDED` of the
  :data:`POWER_SEEDS`; otherwise the check is not evidence and is strengthened before the package
  comparison is run.

Events within one catalogue are dependent, so pooled events are tested only through variates that
are drawn fresh given everything earlier (magnitudes, and the probability-integral transforms of
delay and distance given the parent). Everything else is compared one number per catalogue.

Each command stays under five minutes and two gigabytes on a laptop::

    python -m rupture.pipelines.etas_batch_check list
    python -m rupture.pipelines.etas_batch_check run offspring --out DIR
    python -m rupture.pipelines.etas_batch_check power M9 --out DIR
    python -m rupture.pipelines.etas_batch_check package active --part 0 --out DIR
    python -m rupture.pipelines.etas_batch_check compare active --out DIR
    python -m rupture.pipelines.etas_batch_check collect --out DIR --json FILE
"""

from __future__ import annotations

import argparse
import contextlib
import json
import math
import sys
import time
import warnings
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from functools import cache
from pathlib import Path
from typing import Any, cast
from unittest.mock import patch

import numpy as np
import numpy.typing as npt
import pandas as pd
import shapely
from scipy import stats
from scipy.integrate import quad
from shapely.geometry import Polygon

from rupture.adapters.forecasting import etas_batch as sim
from rupture.adapters.forecasting.etas_expected import (
    BackgroundParents,
    SourceTable,
    expected_triggered_counts,
)
from rupture.adapters.forecasting.etas_mizrahi import smoothed_background_mass
from rupture.adapters.forecasting.grid import Lattice, build_lattice
from rupture.domain import Region
from rupture.domain.region import TectonicSetting

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]

SEED = 2026122401
PACKAGE_SEED = 2026122402
POWER_SEEDS = tuple(range(2026122501, 2026122521))
APPEAL_SEEDS = (2026122411, 2026122412, 2026122413)
P_LIMIT = 1e-4
POWER_NEEDED = 19
SOURCE_SEED = 83  # numpy seed of the synthetic histories, which are the same for every run
ISSUE = datetime(2022, 1, 1, tzinfo=UTC)
NAIVE_ISSUE = datetime(2022, 1, 1)  # noqa: DTZ001 - the package works in naive UTC


# --------------------------------------------------------------------------- assertions
@dataclass(frozen=True)
class Assertion:
    """One declared comparison and its verdict."""

    name: str
    p: float
    detail: dict[str, float | int | str] = field(default_factory=dict)
    effect: float | None = None
    effect_limit: float | None = None

    @property
    def passed(self) -> bool:
        within = self.effect is None or abs(self.effect) <= float(self.effect_limit or 0.0)
        return bool(self.p >= P_LIMIT and within)

    def as_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"name": self.name, "p": self.p, "passed": self.passed, **self.detail}
        if self.effect is not None:
            out |= {"effect": self.effect, "effect_limit": self.effect_limit}
        return out


def _z(name: str, z: float, **detail: Any) -> Assertion:
    return Assertion(name, float(2.0 * stats.norm.sf(abs(z))), {"z": float(z), **detail})


def _ks(name: str, uniforms: FloatArray) -> Assertion:
    r = stats.kstest(uniforms, "uniform")
    return Assertion(name, float(r.pvalue), {"D": float(r.statistic), "n": int(uniforms.size)})


def _rank_correlation(name: str, x: FloatArray, y: FloatArray) -> Assertion:
    r = float(stats.spearmanr(x, y).statistic)
    return _z(name, r * math.sqrt(x.size - 1), n=int(x.size))


def _chi_square(name: str, observed: FloatArray, expected: FloatArray, dof: int) -> Assertion:
    value = float(np.sum((observed - expected) ** 2 / expected))
    return Assertion(name, float(stats.chi2.sf(value, dof)), {"chi2": value, "dof": dof})


def _homogeneity(name: str, a: IntArray, b: IntArray) -> Assertion:
    """Chi-square that two rows of counts come from one law."""
    r = stats.chi2_contingency(np.vstack([a, b]), correction=False)
    return Assertion(name, float(r.pvalue), {"chi2": float(r.statistic), "dof": int(r.dof)})


# --------------------------------------------------------------------------- synthetic problems
def _law(m_ref: float, m_max: float | None, **parameters: float) -> sim.EtasLaw:
    return sim.EtasLaw.from_parameters(parameters, m_ref=m_ref, delta_m=0.1, m_max=m_max)


# Rounded from the published fits (docs/ETAS_BASELINE.md) and, for the third, the ETAS-I fit whose
# omega is positive. m_max is declared for these checks and is not a statement about any fault.
STRIKE_SLIP = dict(log10_mu=-7.19, log10_k0=0.25, a=2.266, log10_c=-2.35, omega=-0.069,
                   log10_tau=3.74, log10_d=1.75, gamma=0.447, rho=1.395, beta=2.089)  # fmt: skip
THRUST = dict(log10_mu=-7.14, log10_k0=1.51, a=2.458, log10_c=-2.49, omega=-0.0029,
              log10_tau=3.57, log10_d=2.18, gamma=0.724, rho=1.585, beta=2.355)  # fmt: skip
POSITIVE_OMEGA = dict(log10_mu=-7.115, log10_k0=2.344, a=3.528, log10_c=-2.735, omega=0.0127,
                      log10_tau=3.59, log10_d=2.18, gamma=0.999, rho=1.98, beta=2.432)  # fmt: skip


@cache
def _lattice(coords: tuple[tuple[float, float], ...], cell: float) -> Lattice:
    region = Region(
        id="synthetic",
        name="synthetic",
        polygon=coords,
        depth_min_km=0.0,
        depth_max_km=50.0,
        tectonic_setting=TectonicSetting.TRANSFORM,
        cell_size_deg=cell,
        target_min_magnitude=4.6,
        magnitude_bin_width=0.1,
    )
    return build_lattice(region)


def _problem(
    law: sim.EtasLaw,
    sources: sim.ObservedSources,
    days: float,
    lon_lat: tuple[tuple[float, float], ...],
    *,
    cell: float = 0.1,
) -> sim.ContinuationProblem:
    from etas.inversion import polygon_surface  # noqa: PLC0415 - the package's own area

    polygon = Polygon([(lat, lon) for lon, lat in lon_lat])
    return sim.ContinuationProblem(
        law=law,
        sources=sources,
        issue_time=ISSUE,
        horizon_days=days,
        polygon_lat_lon=polygon,
        area_km2=float(polygon_surface(polygon)),
        lattice=_lattice(lon_lat, cell),
        magnitude_edges=tuple(round(4.6 + 0.1 * i, 6) for i in range(44)),
        magnitude_width=0.1,
    )


def _history(
    law: sim.EtasLaw,
    n: int,
    ages: tuple[float, float],
    box: tuple[float, float, float, float],
    *,
    weights: tuple[float, ...] = (1.0,),
    extra: tuple[tuple[float, float, float, float, float], ...] = (),
) -> sim.ObservedSources:
    """Synthetic sources with ages log-uniform between ``ages``; ``extra`` rows are appended.

    Each extra row is (age, latitude, longitude, magnitude, weight).
    """
    rng = np.random.default_rng(SOURCE_SEED)
    lat0, lat1, lon0, lon1 = box
    magnitude = np.minimum(law.m0 + 0.05 + rng.exponential(1.0 / law.beta, n), 6.5)
    rows = np.array(extra, dtype=np.float64).reshape(-1, 5)
    columns = (
        np.exp(rng.uniform(math.log(ages[0]), math.log(ages[1]), n)),
        rng.uniform(lat0, lat1, n),
        rng.uniform(lon0, lon1, n),
        np.round(magnitude, 1),
        rng.choice(np.array(weights), n),
    )
    return sim.ObservedSources(*(np.concatenate([c, rows[:, i]]) for i, c in enumerate(columns)))


FIVE_SIDED = ((36.0, 36.0), (40.0, 36.0), (41.0, 38.0), (40.0, 39.5), (36.0, 39.0))
STRIP = ((36.0, 37.0), (40.0, 37.0), (40.0, 37.3), (36.0, 37.3))


@cache
def _old_sources() -> sim.ContinuationProblem:
    """2,000 old, weighted sources and some background, scaled to about one direct event."""
    law = _law(4.3, 8.5, **THRUST)
    src = _history(law, 2000, (500.0, 16_000.0), (36, 39, 36, 40), weights=(1.0, 2.5, 7.0))
    problem = _problem(law, src, 30.0, FIVE_SIDED)
    first = float(problem.first_generation_means().sum())
    k0 = law.k0 * 0.75 / first
    mu = law.mu * 0.25 / problem.background_mean
    return replace(problem, law=replace(law, k0=k0, mu=mu))


@cache
def _sequence(days: float = 7.0) -> sim.ContinuationProblem:
    """A magnitude 7.8 half a day before the issue, in a region its aftershocks leave."""
    law = _law(4.3, 8.5, **STRIKE_SLIP)
    src = _history(
        law, 200, (0.5, 10_000.0), (36, 39, 36, 40), extra=((0.5, 37.2, 37.0, 7.8, 1.0),)
    )
    return _problem(law, src, days, FIVE_SIDED)


@cache
def _uniform_weight() -> sim.ContinuationProblem:
    """Every source carries weight 2.5, so handing it to simulated events would show."""
    problem = _sequence()
    src = problem.sources
    return replace(problem, sources=replace(src, weight=np.full(len(src), 2.5)))


@cache
def _quiet() -> sim.ContinuationProblem:
    law = _law(4.4, 8.5, **THRUST)
    src = _history(law, 300, (0.5, 15_000.0), (36, 39, 36, 40))
    return _problem(law, src, 30.0, FIVE_SIDED)


@cache
def _short_taper() -> sim.ContinuationProblem:
    """A taper of five days in a window of thirty.

    With the fitted values, thousands of days, the taper between a simulated parent and its child
    is 1 to within a per cent or so, and no sample above can tell where it is measured from. Here
    a taper measured from the issue instant, not from the parent, loses offspring in the later
    two thirds of the window by a factor.
    """
    law = replace(_law(4.3, 8.5, **STRIKE_SLIP), omega=0.2, tau=5.0)
    law = replace(law, k0=law.k0 * 0.45 / law.branching_in_window(30.0))
    src = _history(
        law, 200, (0.5, 10_000.0), (36, 39, 36, 40), extra=((0.5, 37.2, 37.0, 7.8, 1.0),)
    )
    return _problem(law, src, 30.0, FIVE_SIDED)


@cache
def _northern() -> sim.ContinuationProblem:
    law = _law(4.3, 7.0, **STRIKE_SLIP)
    law = replace(law, d=5.0, k0=law.k0 * (5.0 / law.d) ** law.rho)  # narrower, as productive
    rows = tuple((0.05 * (i + 1), 64.0 + 0.1 * i, 20.0 + 0.2 * i, 7.0, 1.0) for i in range(20))
    src = _history(law, 0, (1.0, 2.0), (64, 66, 20, 24), extra=rows)
    box = ((19.0, 50.0), (25.0, 50.0), (25.0, 70.0), (19.0, 70.0))
    return _problem(law, src, 7.0, box, cell=0.5)


# --------------------------------------------------------------------------- closed forms
def _rate_integral(law: sim.EtasLaw, magnitude: float, lo: float, hi: float) -> float:
    """Direct offspring between two delays, by adaptive quadrature of the published kernel."""
    amplitude = (
        law.k0
        * math.exp(law.a * (magnitude - law.m0))
        * math.pi
        * (law.d * math.exp(law.gamma * (magnitude - law.m0))) ** (-law.rho)
        / law.rho
    )

    def kernel(log_t: float) -> float:
        t = math.exp(log_t)
        return float(t * t ** (-1.0 - law.omega) * math.exp(-(t - law.c) / law.tau))

    value, _ = quad(
        kernel, math.log(lo + law.c), math.log(hi + law.c), epsabs=0.0, epsrel=1e-11, limit=200
    )
    return float(amplitude * value)


def _package_theta(law: sim.EtasLaw) -> list[float]:
    return [
        math.log10(law.k0),
        law.a,
        math.log10(law.c),
        law.omega,
        math.log10(law.tau),
        math.log10(law.d),
        law.gamma,
        law.rho,
    ]


def package_expected(law: sim.EtasLaw, event: tuple[Any, Any, Any]) -> FloatArray:
    """The package's own expected offspring of (magnitude, from, to)."""
    from etas.inversion import expected_aftershocks  # noqa: PLC0415

    return np.asarray(expected_aftershocks(event, [_package_theta(law), law.m0]), dtype=np.float64)


def _survival(law: sim.EtasLaw, delay: FloatArray | float) -> FloatArray:
    """Unnormalised survival function of the package's delay density."""
    from etas.inversion import upper_gamma_ext  # noqa: PLC0415

    return np.asarray(upper_gamma_ext(-law.omega, (np.asarray(delay) + law.c) / law.tau))


def _delay_uniforms(
    law: sim.EtasLaw, delay: FloatArray, lo: FloatArray | float, hi: FloatArray | float
) -> FloatArray:
    start, stop = _survival(law, lo), _survival(law, hi)
    return np.asarray((start - _survival(law, delay)) / (start - stop))


def _offsets(table: sim.EventTable, parent: IntArray, child: IntArray) -> tuple[Any, Any]:
    """Distance (km) and azimuth of children from their parents, by the package's haversine."""
    return _offsets_from(
        table.latitude[parent],
        table.longitude[parent],
        table.latitude[child],
        table.longitude[child],
    )


def _offsets_from(
    lat0: FloatArray, lon0: FloatArray, lat1: FloatArray, lon1: FloatArray
) -> tuple[FloatArray, FloatArray]:
    from etas.inversion import haversine  # noqa: PLC0415

    here = np.radians(lat0)
    per_lon = haversine(here, here, np.radians(0.0), np.radians(1.0))
    per_lat = haversine(np.radians(lat0 - 0.5), np.radians(lat0 + 0.5), 0.0, 0.0)
    north, east = (lat1 - lat0) * per_lat, (lon1 - lon0) * per_lon
    return np.hypot(north, east), np.arctan2(east, north) / (2.0 * math.pi) % 1.0


def _radius_uniforms(law: sim.EtasLaw, r: FloatArray, parent_magnitude: FloatArray) -> FloatArray:
    scale = law.d * np.exp(law.gamma * (parent_magnitude - law.m0))
    return np.asarray(-np.expm1(-law.rho * np.log1p(r**2 / scale)))


def _magnitude_uniforms(law: sim.EtasLaw, m: FloatArray) -> FloatArray:
    top = 1.0 if law.m_upper is None else 1.0 - math.exp(-law.beta * (law.m_upper - law.m0))
    return np.asarray((1.0 - np.exp(-law.beta * (m - law.m0))) / top)


# --------------------------------------------------------------------------- wrong simulators
Transform = Callable[[sim.ContinuationProblem], sim.ContinuationProblem]
Patches = Callable[[sim.ContinuationProblem], dict[str, Any]]


@dataclass(frozen=True)
class Mutant:
    """A simulator with one mistake, and the check that must notice it."""

    mistake: str
    caught_by: str
    transform: Transform | None = None
    patches: Patches | None = None
    truncate: int | None = None


def _relaw(**changes: Callable[[sim.EtasLaw], float]) -> Transform:
    def apply(problem: sim.ContinuationProblem) -> sim.ContinuationProblem:
        new: dict[str, Any] = {name: change(problem.law) for name, change in changes.items()}
        return replace(problem, law=replace(problem.law, **new))

    return apply


def _resource(change: Callable[[sim.ContinuationProblem], sim.ObservedSources]) -> Transform:
    return lambda problem: replace(problem, sources=change(problem))


def _without_smallest_mass(problem: sim.ContinuationProblem) -> sim.ObservedSources:
    mass = problem.first_generation_means()
    order = np.argsort(mass)
    keep = np.sort(order[np.cumsum(mass[order]) > 0.02 * mass.sum()])
    s = problem.sources
    return sim.ObservedSources(
        *(getattr(s, n)[keep] for n in ("age_days", "latitude", "longitude", "magnitude", "weight"))
    )


def _bounding_box_area(problem: sim.ContinuationProblem) -> sim.ContinuationProblem:
    polygon = problem.polygon_lat_lon
    return replace(problem, area_km2=problem.area_km2 * polygon.envelope.area / polygon.area)


def _raw_a(problem: sim.ContinuationProblem) -> dict[str, Any]:
    offspring, mass = sim._offspring_mean, sim._dominating_mass
    extra = problem.law.a - problem.law.alpha

    def wrong_offspring(law: sim.EtasLaw, m: FloatArray, left: FloatArray) -> FloatArray:
        return np.asarray(offspring(law, m, left) * np.exp(extra * (m - law.m0)))

    def wrong_mass(law: sim.EtasLaw, src: sim.ObservedSources, days: float) -> FloatArray:
        return np.asarray(mass(law, src, days) * np.exp(extra * (src.magnitude - law.m0)))

    return {"_offspring_mean": wrong_offspring, "_dominating_mass": wrong_mass}


def _central_latitude(problem: sim.ContinuationProblem) -> dict[str, Any]:
    lat0, _, lat1, _ = problem.polygon_lat_lon.bounds
    fixed = float(sim._km_per_degree_lon(np.array([(lat0 + lat1) / 2.0]))[0])
    return {"_km_per_degree_lon": lambda latitude: np.full(np.shape(latitude), fixed)}


def _late_magnitudes(_: sim.ContinuationProblem) -> dict[str, Any]:
    original = sim._magnitude
    return {"_magnitude": lambda law, u: original(replace(law, m0=law.m0 + 0.05), u)}


def _wrap_offspring(change: Callable[..., FloatArray]) -> Patches:
    def build(problem: sim.ContinuationProblem) -> dict[str, Any]:
        original = sim._offspring_mean
        return {"_offspring_mean": lambda law, m, left: change(original, problem, law, m, left)}

    return build


def _binned(m: FloatArray, m0: float) -> FloatArray:
    return np.asarray(m0 + 0.05 + 0.1 * np.floor((m - m0) / 0.1 + 1e-9))


def _confined(problem: sim.ContinuationProblem) -> dict[str, Any]:
    original = sim._BatchRun._settle

    def settle(self: sim._BatchRun, new: Any) -> Any:
        rows = original(self, new)
        inside = shapely.contains_xy(problem.polygon_lat_lon, rows.latitude, rows.longitude)
        return rows.take(np.asarray(inside, dtype=np.bool_))

    return {"_BatchRun._settle": settle}


def _shared_uniform(_: sim.ContinuationProblem) -> dict[str, Any]:
    original = sim._Stream.uniforms

    def uniforms(self: sim._Stream, catalog: Any, event: Any, tag: int, index: Any = 0) -> Any:
        u, v = original(self, catalog, event, tag, index)
        if tag == sim._TAG_ATTRIBUTE and isinstance(index, int) and index == sim._MARK:
            u, _ = original(self, catalog, event, tag, sim._DELAY)
        return u, v

    return {"_Stream.uniforms": uniforms}


def _uniform_per_area(problem: sim.ContinuationProblem) -> dict[str, Any]:
    polygon = problem.polygon_lat_lon

    def place(self: sim._BatchRun, ids: Any, event: Any, attempt: int) -> Any:
        lat0, lon0, lat1, lon1 = polygon.bounds
        u, v = self.stream.uniforms(ids, event, sim._TAG_LOCATION, attempt)
        s0, s1 = math.sin(math.radians(lat0)), math.sin(math.radians(lat1))
        lat, lon = np.degrees(np.arcsin(s0 + u * (s1 - s0))), lon0 + v * (lon1 - lon0)
        return lat, lon, shapely.contains_xy(polygon, lat, lon)

    return {"_BatchRun._uniform_place": place}


def _taper_from_issue(_: sim.ContinuationProblem) -> dict[str, Any]:
    original = sim._BatchRun._child_proposals

    def child_proposals(self: sim._BatchRun, rows: Any, row: Any, ordinal: Any) -> Any:
        event, time_days, _ = original(self, rows, row, ordinal)
        ids = self.ids[rows.batch[row]]
        _, v = self.stream.uniforms(ids, event, sim._TAG_ATTRIBUTE, sim._DELAY)
        return event, time_days, np.asarray(v < sim._keep_probability(self.law, time_days))

    return {"_BatchRun._child_proposals": child_proposals}


def _siblings_together(observed: bool) -> Patches:
    """Every child of one parent lands where the first of them does."""

    def build(_: sim.ContinuationProblem) -> dict[str, Any]:
        original = sim._BatchRun._settle

        def settle(self: sim._BatchRun, new: Any) -> Any:
            mine = new.parent_source >= 0 if observed else new.generation > 1
            child = np.flatnonzero(mine)
            if child.size:
                parent = (new.parent_source if observed else new.parent_event)[child]
                family = np.stack([new.batch[child].astype(np.uint64), parent.astype(np.uint64)])
                _, first, member = np.unique(family, axis=1, return_index=True, return_inverse=True)
                source = child[first][member.reshape(-1)]
                latitude, longitude = new.latitude.copy(), new.longitude.copy()
                latitude[child], longitude[child] = new.latitude[source], new.longitude[source]
                new = replace(new, latitude=latitude, longitude=longitude)
            return original(self, new)

        return {"_BatchRun._settle": settle}

    return build


MUTANTS: dict[str, Mutant] = {
    "M1": Mutant("no taper", "zero", _relaw(tau=lambda law: 1e12)),
    "M2": Mutant("degrees at the region's central latitude", "places", patches=_central_latitude),
    "M3": Mutant(
        "productivity and width referred to m_ref",
        "offspring",
        _relaw(
            k0=lambda law: law.k0 * math.exp(-0.05 * law.a),
            d=lambda law: law.d * math.exp(-0.05 * law.gamma),
        ),
    ),
    "M4": Mutant("magnitudes start at m_ref", "magnitudes", patches=_late_magnitudes),
    "M5": Mutant(
        "upper bound without the half bin",
        "magnitudes",
        _relaw(m_upper=lambda law: float(law.m_upper or 0.0) - 0.05),
    ),
    "M6": Mutant(
        "source weights ignored",
        "attribution",
        _resource(lambda p: replace(p.sources, weight=np.ones(len(p.sources)))),
    ),
    "M7": Mutant(
        "source weights inherited by simulated events",
        "weighted_offspring",
        patches=_wrap_offspring(
            lambda f, p, law, m, left: float(p.sources.weight[0]) * f(law, m, left)
        ),
    ),
    "M8": Mutant("exp(a m) in place of exp(alpha m)", "offspring", patches=_raw_a),
    "M9": Mutant(
        "offspring numbers for the whole window, not what is left of it",
        "offspring",
        patches=_wrap_offspring(
            lambda f, p, law, m, left: f(law, m, np.full(np.shape(m), p.horizon_days))
        ),
    ),
    "M10": Mutant("events outside the polygon do not trigger", "offspring", patches=_confined),
    "M11": Mutant(
        "sources carrying the last 2 % of mass dropped", "zero", _resource(_without_smallest_mass)
    ),
    "M12": Mutant("catalogues silently cut at 200 events", "compare:active", truncate=200),
    "M13": Mutant("one uniform for delay and magnitude", "absent", patches=_shared_uniform),
    "M14": Mutant("background uniform per km^2", "background", patches=_uniform_per_area),
    "M15": Mutant("background rate from the bounding box", "zero", _bounding_box_area),
    "M16": Mutant(
        "productivity from the binned magnitude",
        "offspring",
        patches=_wrap_offspring(lambda f, p, law, m, left: f(law, _binned(m, law.m0), left)),
    ),
    "M17": Mutant(
        "taper measured from the issue, not from the parent", "taper", patches=_taper_from_issue
    ),
    "M18": Mutant(
        "second and later generation offspring of one simulated event share a place",
        "siblings",
        patches=_siblings_together(observed=False),
    ),
    "M19": Mutant(
        "offspring of one observed source share a place",
        "siblings",
        patches=_siblings_together(observed=True),
    ),
    "M20": Mutant(
        "simulated events have 5 % too few offspring",
        "expected",
        patches=_wrap_offspring(lambda f, p, law, m, left: 0.95 * f(law, m, left)),
    ),
}


def _simulate(
    problem: sim.ContinuationProblem,
    n: int,
    seed: int,
    mutant: Mutant | None = None,
    *,
    first: int = 0,
    keep_events: bool = True,
    background: sim.BackgroundMode = "uniform_degrees",
    batch_size: int = sim.DEFAULT_BATCH,
) -> Iterator[sim.SimulationResult]:
    """Batches from the simulator, or from a wrong one."""
    wrong = problem
    changes: dict[str, Any] = {}
    if mutant is not None:
        wrong = mutant.transform(problem) if mutant.transform else problem
        changes = mutant.patches(problem) if mutant.patches else {}
    with contextlib.ExitStack() as stack:
        for name, value in changes.items():
            owner, _, attribute = name.rpartition(".")
            target = getattr(sim, owner) if owner else sim
            stack.enter_context(patch.object(target, attribute, value))
        yield from sim.iter_batches(
            wrong,
            n_catalogs=n,
            seed=seed,
            first_catalog=first,
            max_events_per_catalog=None,
            keep_events=keep_events,
            background=background,
            batch_size=batch_size,
        )


def _pairs(result: sim.SimulationResult) -> tuple[sim.EventTable, IntArray, IntArray]:
    """Row numbers of (parent, child) for every child whose parent was simulated."""
    table = result.table
    if table is None:
        msg = "events were not kept"
        raise ValueError(msg)
    child = np.flatnonzero(table.parent_event_id != 0)
    order = np.argsort(table.event_id, kind="stable")
    ids = table.event_id[order]
    parent = order[np.searchsorted(ids, table.parent_event_id[child])]
    if not np.array_equal(table.event_id[parent], table.parent_event_id[child]):
        msg = "a parent is missing from the event table"
        raise RuntimeError(msg)
    return table, parent, child


# --------------------------------------------------------------------------- checks
Check = Callable[[int, "Mutant | None", float], list[Assertion]]


def check_zero(seed: int, mutant: Mutant | None, scale: float) -> list[Assertion]:
    """P(no event) is ``exp(-(direct offspring + background))`` exactly."""
    problem = _old_sources()
    exponent = _exact_first_generation(problem).sum() + problem.background_mean
    n, empty = int(2_000_000 * scale), 0
    for result in _simulate(problem, n, seed, mutant, keep_events=False):
        empty += int(np.count_nonzero(result.events == 0))
    p0 = math.exp(-exponent)
    test = stats.binomtest(empty, n, p0)
    limit = 0.004 if scale == 1.0 else 0.004 / math.sqrt(scale)
    return [
        Assertion(
            "empty catalogues",
            float(test.pvalue),
            {"observed": empty / n, "exact": p0, "n": n},
            -math.log(empty / n) / exponent - 1.0,
            limit,
        )
    ]


@cache
def _exact_cached(key: str) -> FloatArray:
    problem = _old_sources()
    src, days = problem.sources, problem.horizon_days
    rows = zip(src.weight, src.magnitude, src.age_days, strict=True)
    return np.array([w * _rate_integral(problem.law, m, a, a + days) for w, m, a in rows])


def _exact_first_generation(problem: sim.ContinuationProblem) -> FloatArray:
    return _exact_cached(problem.fingerprint())


def check_attribution(seed: int, mutant: Mutant | None, scale: float) -> list[Assertion]:
    """Direct offspring per group of sources (age decile by weight) are independent Poisson."""
    problem = _old_sources()
    src = problem.sources
    mean = _exact_first_generation(problem)
    decile = np.argsort(np.argsort(src.age_days)) * 10 // len(src)
    group = decile * 3 + np.searchsorted([1.0, 2.5, 7.0], src.weight)
    n = int(2_000_000 * scale)
    seen = np.zeros(30)
    for result in _simulate(problem, n, seed, mutant):
        table = result.table
        if table is not None:
            j = table.parent_source[table.parent_source >= 0]
            seen += np.bincount(group[j], minlength=30)
    want = n * np.bincount(group, weights=mean, minlength=30)
    return [
        _chi_square("events per source group", seen, want, 30),
        _z("direct offspring", float((seen.sum() - want.sum()) / math.sqrt(want.sum()))),
    ]


def _offspring(
    problem: sim.ContinuationProblem, parents: int, seed: int, mutant: Mutant | None
) -> list[Assertion]:
    law, days = problem.law, problem.horizon_days
    shape = (5, 4, 3, 3, 2)
    seen, want = np.zeros(math.prod(shape)), np.zeros(math.prod(shape))
    done = 0
    for result in _simulate(problem, 10**8, seed, mutant, batch_size=500):
        table, parent, _ = _pairs(result)
        m, t = table.magnitude, table.time_days
        excess = (m - law.m0) / 0.1
        strata = np.ravel_multi_index(
            (
                np.searchsorted([0.3, 0.8, 1.5, 2.5], m - law.m0),
                np.minimum(4.0 * (excess - np.floor(excess)), 3).astype(np.int64),
                np.minimum(3.0 * t / days, 2).astype(np.int64),
                np.minimum(table.generation, 2),
                np.asarray(
                    shapely.contains_xy(problem.polygon_lat_lon, table.latitude, table.longitude)
                ).astype(np.int64),
            ),
            shape,
        )
        mean = package_expected(law, (m, np.zeros(m.size), days - t))
        want += np.bincount(strata, weights=mean, minlength=want.size)
        seen += np.bincount(strata[parent], minlength=want.size)
        done += len(table)
        if done >= parents:
            break
    enough = want >= 100.0
    observed = np.append(seen[enough], seen[~enough].sum())
    expected = np.append(want[enough], want[~enough].sum())
    used = expected > 0.0
    ratio = float(seen.sum() / want.sum() - 1.0)
    se = 1.0 / math.sqrt(want.sum())
    return [
        _chi_square("offspring per stratum", observed[used], expected[used], int(used.sum())),
        Assertion(
            "all offspring",
            float(2.0 * stats.norm.sf(abs(ratio) / se)),
            {"parents": done, "expected": float(want.sum()), "z": ratio / se},
            ratio,
            max(0.002, 3.9 * se),
        ),
    ]


def check_offspring(seed: int, mutant: Mutant | None, scale: float) -> list[Assertion]:
    """Given its time and magnitude, an event's direct offspring are Poisson with a known mean.

    The mean is the package's own ``expected_aftershocks``. Strata are parent magnitude, position
    within the 0.1 magnitude bin, time, generation, and inside or outside the polygon.
    """
    return _offspring(_sequence(), int(15_000_000 * scale), seed, mutant)


def check_weighted_offspring(seed: int, mutant: Mutant | None, scale: float) -> list[Assertion]:
    """The same where every observed source carries weight 2.5 and simulated events must not."""
    return _offspring(_uniform_weight(), int(3_000_000 * scale), seed, mutant)


def check_delays(seed: int, mutant: Mutant | None, scale: float) -> list[Assertion]:
    """Delays from one source in five regimes, and from simulated parents, are tapered Omori."""
    out = []
    for omega, tau, age, days in (
        (-0.0029, 3743.0, 0.02, 1.0),
        (0.0127, 3896.0, 400.0, 30.0),
        (0.0, 10.0, 5.0, 30.0),
        (0.3, 3162.0, 1e-4, 1.0),
        (-0.5, 30.0, 2000.0, 365.0),
    ):
        law = replace(_law(4.3, 7.0, **THRUST), omega=omega, tau=tau, mu=0.0)
        law = replace(law, k0=law.k0 * 0.01 / law.branching_in_window(days))
        one = sim.ObservedSources(*(np.array([x]) for x in (age, 37.0, 38.0, 6.0, 1.0)))
        problem = _problem(law, one, days, FIVE_SIDED)
        weight = 20.0 / float(problem.first_generation_means()[0])
        problem = replace(problem, sources=replace(one, weight=np.array([weight])))
        times = [
            r.table.time_days[r.table.parent_source >= 0]
            for r in _simulate(problem, int(50_000 * scale), seed, mutant)
            if r.table is not None
        ]
        u = _delay_uniforms(law, age + np.concatenate(times), age, age + days)
        out.append(_ks(f"omega={omega} tau={tau} age={age} days={days}", u))
    out.append(_later_delays(_sequence(), int(70_000 * scale), seed, mutant))
    return out


def _later_delays(
    problem: sim.ContinuationProblem, n: int, seed: int, mutant: Mutant | None
) -> Assertion:
    pooled = []
    for result in _simulate(problem, n, seed, mutant):
        table, parent, child = _pairs(result)
        start = table.time_days[parent]
        delay = table.time_days[child] - start
        pooled.append(_delay_uniforms(problem.law, delay, 0.0, problem.horizon_days - start))
    return _ks("delays from simulated parents", np.concatenate(pooled))


def check_taper(seed: int, mutant: Mutant | None, scale: float) -> list[Assertion]:
    """Offspring numbers and delays from simulated parents where the taper matters.

    The effect limit that ``_offspring`` reports beside its total is never stricter than the
    p-value, so the p-value alone decides.

    The numbers are what can see its origin: an exponential taper measured from anywhere else has
    the same shape after the parent, so the delays of the offspring that remain are unchanged.
    """
    problem = _short_taper()
    return [
        *_offspring(problem, int(3_000_000 * scale), seed, mutant),
        _later_delays(problem, int(15_000 * scale), seed, mutant),
    ]


def _sibling_pairs(family: npt.NDArray[Any], event_id: sim.WordArray) -> tuple[IntArray, IntArray]:
    """Disjoint pairs of rows with the same ``family``.

    Paired in order of identity, which is a random word: in order of time the delays of a pair
    would be ordered, and so related, in a correct simulator too.
    """
    order = np.lexsort((event_id, family))
    f = family[order]
    start = np.concatenate([[True], f[1:] != f[:-1]])
    rank = np.arange(f.size) - np.flatnonzero(start)[np.cumsum(start) - 1]
    first = np.flatnonzero((rank[:-1] % 2 == 0) & ~start[1:])
    return order[first], order[first + 1]


def check_siblings(seed: int, mutant: Mutant | None, scale: float) -> list[Assertion]:
    """Two offspring of one parent take their delays, distances, azimuths and magnitudes apart."""
    problem = _northern()
    law, src, days = problem.law, problem.sources, problem.horizon_days
    families: dict[str, list[FloatArray]] = {"a source": [], "a simulated event": []}
    for result in _simulate(problem, int(40_000 * scale), seed, mutant):
        table, parent, child = _pairs(result)
        start = table.time_days[parent]
        r, azimuth = _offsets(table, parent, child)
        columns = [
            _delay_uniforms(law, table.time_days[child] - start, 0.0, days - start),
            _radius_uniforms(law, r, table.magnitude[parent]),
            azimuth,
            _magnitude_uniforms(law, table.magnitude[child]),
        ]
        a, b = _sibling_pairs(parent, table.event_id[child])
        families["a simulated event"].append(np.array([c[i] for c in columns for i in (a, b)]))
        born = np.flatnonzero(table.parent_source >= 0)
        j, t = table.parent_source[born], table.time_days[born]
        r, azimuth = _offsets_from(
            src.latitude[j], src.longitude[j], table.latitude[born], table.longitude[born]
        )
        columns = [
            _delay_uniforms(law, src.age_days[j] + t, src.age_days[j], src.age_days[j] + days),
            _radius_uniforms(law, r, src.magnitude[j]),
            azimuth,
            _magnitude_uniforms(law, table.magnitude[born]),
        ]
        a, b = _sibling_pairs(table.catalog[born] * len(src) + j, table.event_id[born])
        families["a source"].append(np.array([c[i] for c in columns for i in (a, b)]))
    out = []
    for name, parts in families.items():
        t0, t1, r0, r1, az0, az1, m0, m1 = np.concatenate(parts, axis=1)
        out += [
            _rank_correlation(f"delays of two offspring of {name}", t0, t1),
            _rank_correlation(f"distances of two offspring of {name}", r0, r1),
            _ks(f"azimuths between two offspring of {name}", (az0 - az1) % 1.0),
            _rank_correlation(f"magnitudes of two offspring of {name}", m0, m1),
        ]
    return out


def check_places(seed: int, mutant: Mutant | None, scale: float) -> list[Assertion]:
    """Distances and azimuths at 64 to 66 degrees north, measured at each parent's latitude."""
    problem = _northern()
    law, src = problem.law, problem.sources
    parts = []
    for result in _simulate(problem, int(15_000 * scale), seed, mutant):
        table, parent, child = _pairs(result)
        first = np.flatnonzero(table.parent_source >= 0)
        j = table.parent_source[first]
        r0, az0 = _offsets(table, parent, child)
        r1, az1 = _offsets_from(
            src.latitude[j], src.longitude[j], table.latitude[first], table.longitude[first]
        )
        m = np.concatenate([table.magnitude[parent], src.magnitude[j]])
        parts.append(np.vstack([np.concatenate([r0, r1]), np.concatenate([az0, az1]), m]))
    r, azimuth, m = np.concatenate(parts, axis=1)
    v = _radius_uniforms(law, r, m)
    return [
        _ks("distance", v),
        _ks("azimuth", azimuth),
        _rank_correlation("distance and azimuth", v, azimuth),
        _rank_correlation("distance and parent magnitude", v, m),
    ]


def check_magnitudes(seed: int, mutant: Mutant | None, scale: float) -> list[Assertion]:
    """Magnitudes are a truncated exponential, for background and triggered events alike."""
    out = []
    base = _sequence()
    for label, law in (
        ("m_max 8.5", replace(base.law, mu=base.law.mu * 500.0)),
        ("m_max = m_ref + 1", replace(base.law, m_upper=base.law.m0 + 1.1, mu=base.law.mu * 500.0)),
    ):
        problem = replace(base, law=law)
        parts = [
            (r.table.magnitude, r.table.is_background)
            for r in _simulate(problem, int(50_000 * scale), seed, mutant)
            if r.table is not None
        ]
        m = np.concatenate([p[0] for p in parts])
        background = np.concatenate([p[1] for p in parts])
        u = _magnitude_uniforms(law, m)
        out += [
            _ks(f"{label}, background", u[background]),
            _ks(f"{label}, triggered", u[~background]),
        ]
        top = float(law.m_upper or 0.0)
        outside = int(np.count_nonzero((m < law.m0) | (m >= top)))
        out.append(Assertion(f"{label}, outside the bounds", float(outside == 0), {"n": outside}))
        if label.startswith("m_max ="):
            edges = top - 0.05 * np.arange(6, -1, -1)
            mass = np.diff(_magnitude_uniforms(law, np.asarray(edges, dtype=np.float64))) * m.size
            seen = np.histogram(m, edges)[0].astype(np.float64)
            out.append(_chi_square(f"{label}, top six half bins", seen, mass, 6))
    return out


def check_absent(seed: int, mutant: Mutant | None, scale: float) -> list[Assertion]:
    """Pairs of quantities that must be unrelated are."""
    problem, law = _sequence(), _sequence().law
    parts = []
    for result in _simulate(problem, int(70_000 * scale), seed, mutant):
        table, parent, child = _pairs(result)
        start = table.time_days[parent]
        delay = _delay_uniforms(
            law, table.time_days[child] - start, 0.0, problem.horizon_days - start
        )
        r, _ = _offsets(table, parent, child)
        parts.append(
            np.vstack(
                [
                    table.magnitude[parent],
                    table.magnitude[child],
                    delay,
                    _radius_uniforms(law, r, table.magnitude[parent]),
                ]
            )
        )
    parent_m, child_m, delay, distance = np.concatenate(parts, axis=1)
    return [
        _rank_correlation("parent and child magnitude", parent_m, child_m),
        _rank_correlation("delay and distance", delay, distance),
        _rank_correlation("delay and magnitude", delay, child_m),
        _rank_correlation("distance and magnitude", distance, child_m),
    ]


def check_background(seed: int, mutant: Mutant | None, scale: float) -> list[Assertion]:
    """Background number, times and places, for the package's law and the smoothed one."""
    triangle = ((10.0, 40.0), (30.0, 40.0), (10.0, 60.0))
    empty = sim.ObservedSources(*(np.zeros(0) for _ in range(5)))
    law = replace(_law(4.3, 8.5, **STRIKE_SLIP), k0=0.0)
    problem = _problem(law, empty, 30.0, triangle, cell=1.0)
    problem = replace(problem, law=replace(law, mu=law.mu * 1.5 / problem.background_mean))
    counts, times, places = [], [], []
    for result in _simulate(problem, int(1_000_000 * scale), seed, mutant):
        counts.append(result.events)
        if result.table is not None:
            times.append(result.table.time_days / problem.horizon_days)
            places.append(result.table.latitude)
    out = [_poisson_fit("number", np.concatenate(counts), 1.5), _ks("times", np.concatenate(times))]
    # Uniform in degrees on this triangle: width shrinks linearly from 20 degrees to 0.
    out.append(_ks("latitude", 1.0 - ((60.0 - np.concatenate(places)) / 20.0) ** 2))

    rng = np.random.default_rng(SOURCE_SEED)
    past = sim.SmoothedBackground(
        rng.uniform(36.2, 38.8, 60), rng.uniform(36.2, 39.8, 60), rng.random(60), 0.1
    )
    smooth = _problem(law, empty, 30.0, FIVE_SIDED)
    smooth = replace(
        smooth,
        law=replace(law, mu=law.mu * 5.0 / smooth.background_mean),
        smoothed_background=past,
    )
    cells = np.zeros(smooth.lattice.n_cells)
    for result in _simulate(smooth, int(200_000 * scale), seed, mutant, background="smoothed"):
        if result.table is not None:
            cells += np.bincount(result.table.cell, minlength=cells.size)
    mass = smoothed_background_mass(
        smooth.lattice, past.latitude, past.longitude, past.weight, past.sigma_deg
    )
    want = mass * cells.sum()
    enough = want >= 25.0
    seen = np.append(cells[enough], cells[~enough].sum())
    out.append(
        _chi_square(
            "smoothed cells", seen, np.append(want[enough], want[~enough].sum()), seen.size - 1
        )
    )
    return out


def calculated_counts(problem: sim.ContinuationProblem) -> tuple[FloatArray, FloatArray]:
    """Expected (direct, all other triggered) events per lattice cell, from ADR-0077's calculation.

    It shares no code with the simulator: a Volterra equation in time and a scale mixture in space.
    """
    law, src = problem.law, problem.sources
    names = ("log10_k0", "a", "log10_c", "omega", "log10_tau", "log10_d", "gamma", "rho")
    parameters = dict(zip(names, _package_theta(law), strict=True))
    ages = pd.to_timedelta(np.round(src.age_days * 86_400e9).astype(np.int64), unit="ns")
    polygon = shapely.transform(problem.polygon_lat_lon, lambda xy: xy[:, ::-1])
    found = expected_triggered_counts(
        {**parameters, "log10_mu": math.log10(law.mu), "beta": law.beta},
        SourceTable.from_columns(
            pd.Timestamp(problem.issue_time) - ages,
            src.longitude,
            src.latitude,
            src.magnitude,
            src.weight,
        ),
        problem.lattice,
        problem.issue_time,
        timedelta(days=problem.horizon_days),
        m_ref=law.m0 + 0.05,
        delta_m=0.1,
        m_max=None if law.m_upper is None else law.m_upper - 0.05,
        magnitude_tail=law.magnitude_tail,
        background=BackgroundParents(polygon, problem.area_km2),
    )
    return found.first_generation, found.later_generations + found.background_descendants


# (problem, catalogues at full size). Chosen after pilot runs at a tenth of these sizes with seeds 1
# and 2, for run time and standard error, and committed before any run with a declared seed. The
# calculation covered omega < 0 only at the time (ADR-0085 extended it), which ruled out
# _short_taper. From the second generation on it freezes the east-west scale (ADR-0077), so a small
# excess in single blocks would not by itself convict the simulator.
EXPECTED_CASES: dict[str, tuple[Callable[[], sim.ContinuationProblem], int]] = {
    "sequence": (_sequence, 300_000),
    "quiet month": (_quiet, 2_000_000),
}
EXPECTED_BLOCKS = 5


def check_expected(seed: int, mutant: Mutant | None, scale: float) -> list[Assertion]:
    """Mean counts in the lattice against the deterministic calculation of ADR-0077.

    Every other check looks at one step of the process. This one looks at the sum over all
    generations: the direct offspring, the rest, and blocks of cells that each hold an equal share
    of the calculated total, from the densest cells to the sparsest. One number per catalogue, so
    that dependence within a catalogue is in the standard error.
    """
    out = []
    for name, (build, size) in EXPECTED_CASES.items():
        problem = build()
        direct, later = calculated_counts(problem)
        cells = direct + later
        order = np.argsort(-cells, kind="stable")
        before = np.cumsum(cells[order]) - cells[order]
        share = EXPECTED_BLOCKS * before / cells.sum()
        block = np.empty(cells.size, dtype=np.int64)
        block[order] = np.minimum(share, EXPECTED_BLOCKS - 1).astype(np.int64)
        by_block = np.bincount(block, weights=cells, minlength=EXPECTED_BLOCKS)
        want = np.concatenate([[direct.sum(), later.sum()], by_block, [cells.sum()]])
        n = int(size * scale)
        total, square = np.zeros(want.size), np.zeros(want.size)
        for result in _simulate(problem, n, seed, mutant):
            table = result.table
            if table is None:
                continue
            use = np.flatnonzero((table.cell >= 0) & (table.generation > 0))
            row = table.catalog[use] - result.first_catalog
            part = np.where(table.parent_source[use] >= 0, 0, 1)
            counts = np.zeros((result.n_catalogs, want.size))
            for column in (part, 2 + block[table.cell[use]], np.full(use.size, want.size - 1)):
                np.add.at(counts, (row, column), 1.0)
            total += counts.sum(axis=0)
            square += (counts**2).sum(axis=0)
        mean = total / n
        error = np.sqrt((square / n - mean**2) / (n - 1))
        labels = [
            "direct offspring",
            "all other triggered events",
            *(f"block {i + 1} of {EXPECTED_BLOCKS}" for i in range(EXPECTED_BLOCKS)),
            "all triggered events",
        ]
        out += [
            _z(
                f"{name}: {label}",
                float((m - w) / se),
                simulated=float(m),
                calculated=float(w),
                standard_error=float(se),
                catalogues=n,
            )
            for label, m, se, w in zip(labels, mean, error, want, strict=True)
        ]
    return out


def _poisson_fit(name: str, x: IntArray, mean: float) -> Assertion:
    lo, hi = (int(stats.poisson.ppf(q, mean)) for q in (25.0 / x.size, 1.0 - 25.0 / x.size))
    k = np.arange(lo, hi)
    mass = np.concatenate(
        [
            [stats.poisson.cdf(lo, mean)],
            stats.poisson.pmf(k[1:], mean),
            [stats.poisson.sf(hi - 1, mean)],
        ]
    )
    seen = np.bincount(np.clip(x, lo, hi) - lo, minlength=mass.size).astype(np.float64)
    return _chi_square(name, seen, mass * x.size, mass.size - 1)


def check_stream(seed: int, _mutant: Mutant | None, scale: float) -> list[Assertion]:
    """The keyed uniforms are uniform, and unrelated between catalogues, slots and seeds."""
    m = 1_000_000
    n = max(int(10_000_000 * scale), m + 1)
    stream = sim._Stream.from_seed(seed)
    ids = np.arange(n, dtype=np.uint64)
    u, v = stream.uniforms(ids, 7, sim._TAG_ATTRIBUTE, 0)
    want = np.full(1000, n / 1000.0)
    out = [
        _chi_square(
            f"uniform, word {i}",
            np.bincount((w * 1000.0).astype(np.int64), minlength=1000).astype(np.float64),
            want,
            999,
        )
        for i, w in enumerate((u, v))
    ]
    small = ids[:m]
    base = u[:m]
    other = sim._Stream.from_seed(seed + 1)
    ordinals, _ = stream.uniforms(
        np.zeros(m + 1, dtype=np.uint64), 7, 1, np.arange(m + 1, dtype=np.uint64)
    )
    for name, x, y in (
        ("neighbouring catalogues", u[:m], u[1 : m + 1]),
        ("two words of a block", base, v[:m]),
        ("two slots of an event", base, stream.uniforms(small, 7, sim._TAG_ATTRIBUTE, 1)[0]),
        ("neighbouring children", ordinals[:-1], ordinals[1:]),
        ("neighbouring seeds", base, other.uniforms(small, 7, sim._TAG_ATTRIBUTE, 0)[0]),
    ):
        out.append(_z(name, float(np.corrcoef(x, y)[0, 1]) * math.sqrt(m)))
    return out


def check_poisson(seed: int, _mutant: Mutant | None, scale: float) -> list[Assertion]:
    """Poisson numbers by inversion, from means of 1e-6 to 1e6."""
    n = int(1_000_000 * scale)
    out = []
    for i, mean in enumerate((1e-6, 0.01, 0.5, 3.0, 30.0, 49.999, 50.0, 400.0, 1e4, 1e6)):
        ids = np.arange(n, dtype=np.uint64)
        u, _ = sim._Stream.from_seed(seed).uniforms(ids, 100 + i, sim._TAG_COUNT)
        x = sim._poisson_inverse(u, mean)
        if mean * n < 50.0:
            hits = int(np.count_nonzero(x))
            test = stats.poisson.cdf(hits, n * mean), stats.poisson.sf(hits - 1, n * mean)
            out.append(Assertion(f"mean {mean:g}", min(1.0, 2.0 * float(min(test))), {"n": hits}))
        else:
            out.append(_poisson_fit(f"mean {mean:g}", x, mean))
    return out


def check_use(seed: int, _mutant: Mutant | None, scale: float) -> list[Assertion]:
    """The use this is for: a count test against the forecast's own distribution holds its level.

    2,000 further catalogues play the observations of a 10,000-catalogue forecast. A Poisson test
    with the right mean is run beside it, to show what it does to a correct clustered model.
    """
    problem = _sequence()
    n, held = int(10_000 * scale), 2000
    forecast = np.sort(_window_counts(problem, n, seed))
    seen = _window_counts(problem, held, seed, first=n)
    below = np.searchsorted(forecast, seen, side="left") / n
    upto = np.searchsorted(forecast, seen, side="right") / n
    jitter = np.random.default_rng(seed).random(held)
    pit = below + jitter * (upto - below)
    # P(N >= seen) and P(N <= seen), each tested at 2.5 %.
    own = float(np.mean((1.0 - below < 0.025) | (upto < 0.025)))
    mean = float(forecast.mean())
    high, low = stats.poisson.sf(seen - 1, mean), stats.poisson.cdf(seen, mean)
    poisson = float(np.mean((high < 0.025) | (low < 0.025)))
    return [
        _ks("probability-integral transform", pit),
        Assertion("own-distribution test, 5 % level", 1.0, {"rate": own}, own - 0.05, 0.016),
        Assertion(
            "Poisson test with the same mean rejects over 10 %",
            float(poisson > 0.10),
            {"rate": poisson, "mean": mean, "variance": float(forecast.var())},
        ),
    ]


def _window_counts(
    problem: sim.ContinuationProblem, n: int, seed: int, *, first: int = 0
) -> IntArray:
    batches = _simulate(problem, n, seed, first=first, keep_events=False)
    return np.concatenate([r.events for r in batches])


CHECKS: dict[str, Check] = {
    "stream": check_stream,
    "poisson": check_poisson,
    "zero": check_zero,
    "attribution": check_attribution,
    "offspring": check_offspring,
    "weighted_offspring": check_weighted_offspring,
    "delays": check_delays,
    "taper": check_taper,
    "places": check_places,
    "siblings": check_siblings,
    "magnitudes": check_magnitudes,
    "absent": check_absent,
    "background": check_background,
    "use": check_use,
    "expected": check_expected,
}
# Sample size of a power run as a share of the check's own. A wrong simulator rejected at the
# smaller size would be rejected at the full one.
POWER_SCALE = {
    "offspring": 0.1,
    "weighted_offspring": 0.3,
    "zero": 1.0,
    "attribution": 0.1,
    "expected": 0.1,
}


# --------------------------------------------------------------------------- against the package
@dataclass(frozen=True)
class Scenario:
    problem: Callable[[], sim.ContinuationProblem]
    continuations: int
    parts: int
    scope: sim.Scope = "window"


@cache
def _active() -> sim.ContinuationProblem:
    """Half an hour after a magnitude 8.4, so that catalogues above 200 events are not rare."""
    problem = _sequence()
    age, magnitude = problem.sources.age_days.copy(), problem.sources.magnitude.copy()
    age[-1], magnitude[-1] = 0.02, 8.4
    return replace(problem, sources=replace(problem.sources, age_days=age, magnitude=magnitude))


@cache
def _weighted() -> sim.ContinuationProblem:
    law = _law(4.4, 8.5, **POSITIVE_OMEGA)
    src = _history(
        law,
        100,
        (1.0, 15_000.0),
        (36, 39, 36, 40),
        weights=(1.0, 2.5, 7.0),
        extra=((5.0, 37.5, 38.0, 6.6, 2.5),),
    )
    return _problem(law, src, 30.0, FIVE_SIDED)


@cache
def _narrow() -> sim.ContinuationProblem:
    law = _law(4.3, 8.5, **STRIKE_SLIP)
    law = replace(law, d=law.d * 4.0, k0=law.k0 * 4.0**law.rho)  # wider, equally productive
    src = _history(
        law, 100, (0.5, 10_000.0), (37.0, 37.3, 36, 40), extra=((0.2, 37.15, 38.0, 7.0, 1.0),)
    )
    return _problem(law, src, 30.0, STRIP)


@cache
def _background_only() -> sim.ContinuationProblem:
    law = _law(4.4, 8.5, **THRUST)
    src = _history(law, 20, (1000.0, 15_000.0), (36, 39, 36, 40))
    problem = _problem(law, src, 30.0, FIVE_SIDED)
    return replace(problem, law=replace(law, mu=law.mu * 3.0 / problem.background_mean))


def real_problem(root: Path) -> sim.ContinuationProblem:
    """The rebuilt Nepal ETAS-I fit at 2022-01-01, through the adapter's ``issuance_state``."""
    from rupture.adapters.forecasting.etas_mizrahi import (  # noqa: PLC0415
        MODEL_ID_INCOMPLETE,
        MizrahiETAS,
        incompleteness_for,
        load_fit,
    )
    from rupture.pipelines.io import load_catalog, load_region  # noqa: PLC0415

    region = load_region(root / "data/regions/nepal-himalaya/region.json")
    fit = load_fit(root / "baselines", region.id, MODEL_ID_INCOMPLETE)
    model = MizrahiETAS(incompleteness=incompleteness_for("etas-i"))
    model.load_fit(fit, region)
    catalog = load_catalog(root / "data/catalogs/nepal-himalaya")
    history = MizrahiETAS.training_slice(catalog, region, ISSUE, fit.mc)
    state = model.issuance_state(history, ISSUE)
    return sim.ContinuationProblem.from_issuance(
        state, region, build_lattice(region), ISSUE, timedelta(days=30), m_max=8.5
    )


# (problem, package continuations, parts). The package needs 45 to 140 ms per continuation. These
# samples were first declared at 4,000 to 5,000 and cut before any was drawn, because the shared
# machine could not give the hours; the closed-form checks above carry the precision.
SCENARIOS: dict[str, Scenario] = {
    "quiet": Scenario(_quiet, 2000, 2),
    "active": Scenario(_active, 2000, 2),
    "weighted": Scenario(_weighted, 1600, 2),
    "narrow": Scenario(_narrow, 2000, 2, "lattice"),
    "background": Scenario(_background_only, 2000, 1),
    "short_taper": Scenario(_short_taper, 2000, 2),
}
# The place of a scenario here fixes its package seed. Append only.
PACKAGE_STREAMS = ("quiet", "active", "weighted", "narrow", "background", "real", "short_taper")
REAL = Scenario(lambda: real_problem(Path.cwd()), 1600, 2)


def scenario(name: str, root: Path) -> Scenario:
    return replace(REAL, problem=lambda: real_problem(root)) if name == "real" else SCENARIOS[name]


def _package_inputs(problem: sim.ContinuationProblem) -> dict[str, Any]:
    """Exactly the call ``MizrahiETAS.forecast`` makes."""
    law, src = problem.law, problem.sources
    ages = pd.to_timedelta(np.round(src.age_days * 86_400e9).astype(np.int64), unit="ns")
    frame = pd.DataFrame(
        {
            "time": pd.Timestamp(NAIVE_ISSUE) - ages,
            "latitude": src.latitude,
            "longitude": src.longitude,
            "magnitude": src.magnitude,
            "xi_plus_1": src.weight,
        }
    )
    names = ("log10_k0", "a", "log10_c", "omega", "log10_tau", "log10_d", "gamma", "rho")
    theta: dict[str, Any] = dict(zip(names, _package_theta(law), strict=True))
    theta |= {"log10_mu": math.log10(law.mu), "log10_iota": None}
    return {
        "auxiliary_catalog": frame,
        "auxiliary_start": (frame["time"].min() - pd.Timedelta(days=1)).floor("s").to_pydatetime(),
        "auxiliary_end": NAIVE_ISSUE,
        "polygon": problem.polygon_lat_lon,
        "simulation_end": NAIVE_ISSUE + timedelta(days=problem.horizon_days),
        "parameters": theta,
        "mc": law.m0,
        "m_max": law.m_upper,
        "beta_main": law.beta,
        "background_probs": None,
        "filter_polygon": False,
        "approx_times": False,
    }


Columns = dict[str, npt.NDArray[Any]]


def package_sample(problem: sim.ContinuationProblem, n: int, seed: int) -> Columns:
    """``n`` continuations from the pinned package, one row per event in the window."""
    from etas.simulation import simulate_catalog_continuation  # noqa: PLC0415

    inputs = _package_inputs(problem)
    end = inputs["simulation_end"]
    np.random.seed(seed)  # the package draws from numpy's global legacy generator
    parts: list[Columns] = []
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for number in range(n):
            frame = simulate_catalog_continuation(**inputs)
            if len(frame):
                frame = frame[(frame["time"] >= NAIVE_ISSUE) & (frame["time"] < end)]
            if not len(frame):
                continue
            days = (frame["time"] - pd.Timestamp(NAIVE_ISSUE)) / pd.Timedelta(days=1)
            parts.append(
                {
                    "catalog": np.full(len(frame), number, dtype=np.int64),
                    "time": days.to_numpy(dtype=np.float64),
                    "latitude": frame["latitude"].to_numpy(dtype=np.float64),
                    "longitude": frame["longitude"].to_numpy(dtype=np.float64),
                    "magnitude": frame["magnitude"].to_numpy(dtype=np.float64),
                    "generation": frame["generation"].to_numpy(dtype=np.int64),
                }
            )
    out = {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}
    out["n"] = np.array([n])
    return out


def _table_columns(table: sim.EventTable, first: int) -> Columns:
    return {
        "catalog": table.catalog - first,
        "time": table.time_days,
        "latitude": table.latitude,
        "longitude": table.longitude,
        "magnitude": table.magnitude,
        "generation": table.generation,
    }


def per_catalog(events: Columns, n: int, problem: sim.ContinuationProblem) -> Columns:
    """One number per catalogue, so that the units compared are independent."""
    order = np.lexsort((events["time"], events["catalog"]))
    e = {k: v[order] for k, v in events.items() if k != "n"}
    c, t, generation = e["catalog"], e["time"], e["generation"]
    inside = problem.lattice.cell_indices(e["longitude"], e["latitude"]) >= 0
    size = np.bincount(c, minlength=n)
    first = np.cumsum(size) - size
    out: Columns = {
        "size": size,
        "in_lattice": np.bincount(c[inside], minlength=n),
        "direct": np.bincount(c[generation == 1], minlength=n),
        "later": np.bincount(c[generation >= 2], minlength=n),
    }
    has, two, three = size >= 1, size >= 2, size >= 3
    start = first[has]
    out["first_time"] = t[start]
    out["largest_magnitude"] = np.maximum.reduceat(e["magnitude"], start)
    out["share_in_lattice"] = out["in_lattice"][has] / size[has]
    x = e["longitude"] * np.cos(np.radians(37.5))
    spread = np.zeros(n)
    for column in (x, e["latitude"]):
        total = np.bincount(c, weights=column, minlength=n)
        centre = np.divide(total, size, out=np.zeros(n), where=has)
        spread += np.bincount(c, weights=(column - centre[c]) ** 2, minlength=n)
    out["spread_km"] = 111.3 * np.sqrt(spread[two] / size[two])
    same = c[1:] == c[:-1]
    gap, owner = np.diff(t)[same], c[1:][same]
    order = np.lexsort((gap, owner))
    gap, number = gap[order], np.maximum(size - 1, 0)
    begin = np.cumsum(number) - number
    out["shortest_gap"] = gap[begin[two]]
    lower = gap[begin[three] + (number[three] - 1) // 2]
    upper = gap[begin[three] + number[three] // 2]
    out["median_gap"] = 0.5 * (lower + upper)
    return out


def simulator_sample(
    problem: sim.ContinuationProblem, n: int, seed: int, mutant: Mutant | None = None
) -> Columns:
    parts = []
    for result in _simulate(problem, n, seed, mutant):
        if result.table is not None:
            events = _table_columns(result.table, result.first_catalog)
            parts.append(per_catalog(events, result.n_catalogs, problem))
    out = {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}
    if mutant is not None and mutant.truncate is not None:
        out["size"] = np.minimum(out["size"], mutant.truncate)
    return out


STRUCTURE = (
    "first_time",
    "shortest_gap",
    "median_gap",
    "largest_magnitude",
    "spread_km",
    "share_in_lattice",
)


def compare(reference: Columns, sample: Columns, scope: sim.Scope) -> list[Assertion]:
    """``sample`` (the package, or a wrong simulator in its place) against ``reference``."""
    size = "size" if scope == "window" else "in_lattice"
    big, small = reference[size], sample[size]
    n = small.size
    cuts = np.unique(np.quantile(big, np.linspace(0.0, 1.0, 26)[1:-1], method="inverted_cdf"))
    edges = np.concatenate([[-0.5], cuts + 0.5, [np.inf]])
    expected = np.histogram(big, edges)[0] * n / big.size
    while expected.size > 2 and expected.min() < 20.0:
        i = int(np.argmin(expected))
        drop = i if i > 0 else 1
        edges = np.delete(edges, drop)
        expected = np.histogram(big, edges)[0] * n / big.size
    out = [
        _homogeneity("count histogram", np.histogram(small, edges)[0], np.histogram(big, edges)[0])
    ]
    share = float(np.mean(big == 0))
    if share * n >= 5.0:
        zero = stats.binomtest(int(np.count_nonzero(small == 0)), n, share)
        out.append(Assertion("empty catalogues", float(zero.pvalue), {"reference": share}))
    for q in (0.9, 0.99, 0.999):
        level = float(np.quantile(big, q, method="inverted_cdf"))
        tail = float(np.mean(big > level))
        hits = int(np.count_nonzero(small > level))
        test = stats.binomtest(hits, n, tail)
        out.append(
            Assertion(
                f"more than the {q} quantile",
                float(test.pvalue),
                {"level": level, "expected": tail * n, "observed": hits},
            )
        )
    a, b = np.log1p(small), np.log1p(big)
    se = math.sqrt(float(a.var(ddof=1)) / a.size + float(b.var(ddof=1)) / b.size)
    out.append(
        _z(
            "mean of log(1 + N)",
            float(a.mean() - b.mean()) / se,
            mean_sample=float(small.mean()),
            mean_reference=float(big.mean()),
        )
    )
    for name in STRUCTURE:
        r = stats.ks_2samp(sample[name], reference[name], method="asymp")
        out.append(Assertion(name, float(r.pvalue), {"D": float(r.statistic)}))
    return [*out, *_generations(reference, sample)]


def _generations(reference: Columns, sample: Columns) -> list[Assertion]:
    """The pair (direct, later) per catalogue: right totals with the wrong depth would show."""
    d = np.unique(np.quantile(reference["direct"], [0.25, 0.5, 0.75], method="inverted_cdf"))
    later = np.unique(np.quantile(reference["later"], [0.5, 0.8], method="inverted_cdf"))

    def classes(x: Columns) -> IntArray:
        row = np.searchsorted(d, x["direct"], side="left")
        code = row * (later.size + 1) + np.searchsorted(later, x["later"], side="left")
        return np.bincount(code, minlength=(d.size + 1) * (later.size + 1))

    a, b = classes(sample), classes(reference)
    used = b * (a.sum() / b.sum()) >= 5.0
    a = np.append(a[used], a[~used].sum())
    b = np.append(b[used], b[~used].sum())
    keep = (a + b) > 0
    rho = [float(stats.spearmanr(x["direct"], x["later"]).statistic) for x in (sample, reference)]
    sizes = [x["direct"].size for x in (sample, reference)]
    # 1.06 is the usual inflation of Fisher's variance for a rank correlation.
    se = math.sqrt(sum(1.06 / (n - 3) for n in sizes))
    return [
        _homogeneity("generation classes", a[keep], b[keep]),
        _z("correlation of direct and later", (math.atanh(rho[0]) - math.atanh(rho[1])) / se),
    ]


REFERENCE_CATALOGS = {"active": 200_000, "narrow": 500_000, "short_taper": 200_000}


def reference_sample(name: str, problem: sim.ContinuationProblem) -> Columns:
    return simulator_sample(problem, REFERENCE_CATALOGS.get(name, 1_000_000), SEED)


def package_oracle(n: int) -> list[Assertion]:
    """The closed forms used above, tested on the package itself.

    Weights a thousandfold too large make first-generation events, which are independent of each
    other given the sources, and few of them are needed per call.
    """
    problem = _quiet()
    src, law = problem.sources, replace(problem.law, m_upper=5.0 + problem.law.m0)
    problem = replace(problem, law=law, sources=replace(src, weight=src.weight * 1000.0))
    events = package_first_generation(problem, n, PACKAGE_SEED + 900_000)
    j = events["parent"]
    u = _delay_uniforms(
        law,
        src.age_days[j] + events["time"],
        src.age_days[j],
        src.age_days[j] + problem.horizon_days,
    )
    r, azimuth = _offsets_from(
        src.latitude[j], src.longitude[j], events["latitude"], events["longitude"]
    )
    exact = package_expected(law, (src.magnitude, src.age_days, src.age_days + 30.0)) * 1000.0
    mine = problem.first_generation_means()
    count = float(events["time"].size)
    return [
        _z("number", (count - n * exact.sum()) / math.sqrt(n * exact.sum()), n=int(count)),
        Assertion(
            "expected numbers",
            1.0,
            {},
            float(np.max(np.abs(mine / exact - 1.0))),
            1e-6,
        ),
        _ks("times", u),
        _ks("distances", _radius_uniforms(law, r, src.magnitude[j])),
        _ks("azimuths", azimuth),
        _ks("magnitudes", _magnitude_uniforms(law, events["magnitude"])),
    ]


def package_first_generation(problem: sim.ContinuationProblem, n: int, seed: int) -> Columns:
    """The package's first generation alone, from its own two functions."""
    from etas.simulation import generate_aftershocks, prepare_auxiliary_catalog  # noqa: PLC0415

    inputs = _package_inputs(problem)
    np.random.seed(seed)
    parts = []
    for _ in range(n):
        prepared = prepare_auxiliary_catalog(
            inputs["auxiliary_catalog"], inputs["parameters"], inputs["mc"]
        )
        # The package sorts its sources by time, oldest first; its index then starts at 1.
        order = np.argsort(-problem.sources.age_days, kind="stable")
        born = generate_aftershocks(
            prepared.query("n_aftershocks > 0").copy(),
            0,
            inputs["parameters"],
            inputs["beta_main"],
            inputs["mc"],
            timewindow_end=inputs["simulation_end"],
            timewindow_length=1e9,
            auxiliary_end=NAIVE_ISSUE,
            m_max=inputs["m_max"],
        )
        days = (born["time"] - pd.Timestamp(NAIVE_ISSUE)) / pd.Timedelta(days=1)
        parts.append(
            {
                "time": days.to_numpy(dtype=np.float64),
                "parent": order[born["parent"].to_numpy(dtype=np.int64) - 1],
                "latitude": born["latitude"].to_numpy(dtype=np.float64),
                "longitude": born["longitude"].to_numpy(dtype=np.float64),
                "magnitude": born["magnitude"].to_numpy(dtype=np.float64),
            }
        )
    return {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}


# --------------------------------------------------------------------------- command line
def run_power(name: str, seeds: tuple[int, ...] = POWER_SEEDS) -> dict[str, Any]:
    """How often the named check rejects the named wrong simulator."""
    mutant = MUTANTS[name]
    target = mutant.caught_by
    smallest = []
    if target.startswith("compare:"):
        case = SCENARIOS[target.removeprefix("compare:")]
        problem = case.problem()
        reference = reference_sample(target.removeprefix("compare:"), problem)
        for seed in seeds:
            sample = simulator_sample(problem, case.continuations, seed, mutant)
            smallest.append(min(a.p for a in compare(reference, sample, case.scope)))
        scale = 1.0
    else:
        scale = POWER_SCALE.get(target, 0.2)
        for seed in seeds:
            smallest.append(min(a.p for a in CHECKS[target](seed, mutant, scale)))
    rejected = int(np.count_nonzero(np.array(smallest) < P_LIMIT))
    return {
        "mutant": name,
        "mistake": mutant.mistake,
        "check": target,
        "share_of_full_sample": scale,
        "seeds": len(seeds),
        "rejected": rejected,
        "smallest_p": smallest,
        "largest_p": float(max(smallest)),
        "passed": rejected >= math.ceil(POWER_NEEDED / len(POWER_SEEDS) * len(seeds)),
    }


def _write(out: Path, name: str, payload: dict[str, Any]) -> bool:
    out.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, indent=2, sort_keys=True)
    (out / f"{name}.json").write_text(text + "\n", encoding="utf-8")
    sys.stdout.write(text + "\n")
    return bool(payload["passed"])


def _report(kind: str, name: str, assertions: list[Assertion], began: float) -> dict[str, Any]:
    return {
        "label": "SYNTHETIC",
        "kind": kind,
        "name": name,
        "seconds": round(time.perf_counter() - began, 1),
        "assertions": [a.as_dict() for a in assertions],
        "passed": all(a.passed for a in assertions),
    }


def _joined(parts: list[dict[str, Any]]) -> dict[str, Any]:
    """One record for a mutant whose seeds were split over several commands."""
    whole = dict(parts[0])
    for key in ("seeds", "rejected", "seconds"):
        whole[key] = sum(p[key] for p in parts)
    whole.pop("smallest_p", None)
    whole["largest_p"] = max(p["largest_p"] for p in parts)
    whole["passed"] = whole["seeds"] == len(POWER_SEEDS) and whole["rejected"] >= POWER_NEEDED
    return whole


def _collect(out: Path, target: Path) -> bool:
    def read(pattern: str) -> list[dict[str, Any]]:
        return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(out.glob(pattern))]

    power = read("power-*.json")
    records = [*read("check-*.json"), *read("compare-*.json")]
    records += [_joined([p for p in power if p["name"] == m]) for m in MUTANTS if power]
    whole = {
        "label": "SYNTHETIC: simulated catalogues with declared parameters; no observation enters",
        "rules": {
            "p_limit": P_LIMIT,
            "seed": SEED,
            "package_seed": PACKAGE_SEED,
            "power_seeds": list(POWER_SEEDS),
            "power_needed": POWER_NEEDED,
        },
        "records": records,
        "timings": read("bench-*.json"),
        "passed": all(r["passed"] for r in records),
    }
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(whole, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return bool(whole["passed"])


def _dispatch(args: argparse.Namespace) -> bool:
    began = time.perf_counter()
    out: Path = args.out
    if args.command == "run":
        found = CHECKS[args.name](args.seed, None, 1.0)
        label = args.name if args.seed == SEED else f"{args.name}-{args.seed}"
        return _write(out, f"check-{label}", _report("check", label, found, began))
    if args.command == "power":
        name = args.name if args.of == 1 else f"{args.name}.{args.part}of{args.of}"
        found_by = run_power(args.name, POWER_SEEDS[args.part :: args.of])
        result = {"label": "SYNTHETIC", "kind": "power", "name": args.name, **found_by}
        result["seconds"] = round(time.perf_counter() - began, 1)
        return _write(out, f"power-{name}", result)
    if args.command == "oracle":
        return _write(
            out, "check-oracle", _report("package", "oracle", package_oracle(args.n), began)
        )
    if args.command == "collect":
        return _collect(out, args.json)
    case = scenario(args.name, args.root)
    problem = case.problem()
    if args.command == "package":
        seed = PACKAGE_SEED + 1000 * (PACKAGE_STREAMS.index(args.name) + 1) + args.part
        size = case.continuations // case.parts
        events = package_sample(problem, size, seed)
        out.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(
            out / f"package-{args.name}-{args.part}.npz", **cast(Any, per_part(events, problem))
        )
        sys.stdout.write(f"{size} continuations in {time.perf_counter() - began:.0f} s\n")
        return True
    parts = [dict(np.load(out / f"package-{args.name}-{part}.npz")) for part in range(case.parts)]
    sample = {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}
    found = compare(reference_sample(args.name, problem), sample, case.scope)
    return _write(out, f"compare-{args.name}", _report("package", args.name, found, began))


def per_part(events: Columns, problem: sim.ContinuationProblem) -> Columns:
    return per_catalog(events, int(events["n"][0]), problem)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0] if __doc__ else None)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list")
    for name, choices in (
        ("run", list(CHECKS)),
        ("power", list(MUTANTS)),
        ("package", [*SCENARIOS, "real"]),
        ("compare", [*SCENARIOS, "real"]),
    ):
        sub = commands.add_parser(name)
        sub.add_argument("name", choices=choices)
        sub.add_argument("--out", type=Path, required=True)
        sub.add_argument("--root", type=Path, default=Path.cwd(), help="tree holding DVC data")
        sub.add_argument("--part", type=int, default=0)
        sub.add_argument("--of", type=int, default=1, help="split the power seeds this many ways")
        sub.add_argument("--seed", type=int, default=SEED)
    oracle = commands.add_parser("oracle")
    oracle.add_argument("--n", type=int, default=100)
    oracle.add_argument("--out", type=Path, required=True)
    collect = commands.add_parser("collect")
    collect.add_argument("--out", type=Path, required=True)
    collect.add_argument("--json", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "list":
        rows = {
            "checks": list(CHECKS),
            "power": {k: f"{m.mistake} -> {m.caught_by}" for k, m in MUTANTS.items()},
            "package": {k: s.parts for k, s in {**SCENARIOS, "real": REAL}.items()},
        }
        sys.stdout.write(json.dumps(rows, indent=2) + "\n")
        return 0
    return 0 if _dispatch(args) else 1


if __name__ == "__main__":
    sys.exit(main())
