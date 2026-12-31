"""SYNTHETIC catalogues from C2's and C3's own laws, and a slow second calculation of all three.

Neither half uses anything from :mod:`rupture.scoring.recorded_event.comparators` but the records
that hold parameters: the arithmetic is written again from ``docs/FORECASTER_DESIGN.md`` section
4.3, so that a mistake would have to be made twice. Speed does not matter here.
"""

from __future__ import annotations

import heapq
import math
from collections.abc import Callable
from dataclasses import dataclass, field
from itertools import pairwise
from typing import Any

import numpy as np
import numpy.typing as npt
from scipy.optimize import brentq, root

from rupture.domain.completeness import StaiCoefficients
from rupture.domain.recorded_events import (
    RAW_CURVE_FLOOR_BELOW_REFERENCE,
    BinnedMagnitudeLaw,
    level_steps,
    snapped_levels,
)
from rupture.scoring.recorded_event.background import map_masses
from rupture.scoring.recorded_event.comparators import GlobalMultiplier, Problem, RegionalMultiplier
from rupture.scoring.recorded_event.fast import fast_kernel_mass_in_region
from rupture.scoring.recorded_event.geometry import (
    RegionGeometry,
    haversine_km,
    kernel_mass_in_region,
)
from rupture.scoring.recorded_event.kernels import (
    EtasParameters,
    branching_ratio,
    kappa,
    omori_cdf,
    omori_density,
    spatial_scale,
)
from rupture.scoring.recorded_event.model import IntensityModel, WeightRule
from rupture.scoring.recorded_event.score import EngineOptions
from rupture.scoring.recorded_event.synthetic import (
    SyntheticCatalogue,
    SyntheticSetup,
    _children,
    _delays,
    _uniform_in_region,
)

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]
Device = GlobalMultiplier | RegionalMultiplier | None

MAX_EDGE = EngineOptions().max_edge
CEILING = 8.0
"""Largest multiplier a catalogue may be drawn with; a draw that needs more is thrown away."""


class CeilingError(RuntimeError):
    """A draw's multiplier passed :data:`CEILING`."""


def _one(value: float) -> FloatArray:
    return np.array([value], dtype=np.float64)


@dataclass
class _State:
    """The rows so far, what each was credited with and what each was expected to give."""

    p: EtasParameters
    law: BinnedMagnitudeLaw
    curve: StaiCoefficients
    geometry: RegionGeometry
    weight: FloatArray
    device: Device
    delays: tuple[FloatArray, FloatArray]
    """The Omori distribution on the fine grid that the delays are drawn from."""
    first_day: float
    end: float
    now: float = 0.0
    days: FloatArray = field(default_factory=lambda: np.empty(0))
    lon: FloatArray = field(default_factory=lambda: np.empty(0))
    lat: FloatArray = field(default_factory=lambda: np.empty(0))
    magnitude: FloatArray = field(default_factory=lambda: np.empty(0))
    size: FloatArray = field(default_factory=lambda: np.empty(0))
    delta: FloatArray = field(default_factory=lambda: np.empty(0))
    mass: FloatArray = field(default_factory=lambda: np.empty(0))
    own: FloatArray = field(default_factory=lambda: np.empty(0))
    seen: FloatArray = field(default_factory=lambda: np.empty(0))
    expected: FloatArray = field(default_factory=lambda: np.empty(0))
    seen_all: float = 0.0
    expected_all: float = 0.0
    today: float = 1.0
    midnight: tuple[int, FloatArray, FloatArray] = (0, np.empty(0), np.empty(0))

    def __post_init__(self) -> None:
        self.tail = self.law.tail()
        self.branching = branching_ratio(self.p, self.law.probabilities(), self.law.delta_m)

    def advance(self, to: float) -> None:
        """Carry the exposures from ``now`` to ``to``; no row lies between them."""
        cuts = [self.now, *(float(d) for d in range(math.floor(self.now) + 1, math.ceil(to))), to]
        for a, b in pairwise(cuts):
            if b > a >= self.first_day:
                self._expect(a, b)
            if b == math.floor(b) and b >= self.first_day:
                self._new_day(b)
        self.now = to

    def _expect(self, a: float, b: float) -> None:
        if not self.days.size:
            return
        # A row's curve only falls: one that is at the reference now stays there.
        high = self.curve.mc_after(self.magnitude, np.maximum(a - self.days, 1e-7))
        matter = np.asarray(high) > self.law.m_ref
        if not matter.any():
            pieces = [(a, b, 0)]
        else:
            steps = level_steps(
                self.days[matter], self.magnitude[matter], curve=self.curve, m_ref=self.law.m_ref,
                delta_m=self.law.delta_m, window=(a, b), max_level=self.law.top_level,
            )  # fmt: skip
            edges = steps.edges.tolist()
            pieces = list(zip(edges[:-1], edges[1:], steps.level.tolist(), strict=True))
        for start, stop, level in pieces:
            late, early = (np.interp(t - self.days, *self.delays) for t in (stop, start))
            grown = late - early
            part = self.tail[level] * self.size * self.mass * grown
            self.expected = self.expected + part
            self.expected_all += float(part.sum())

    def _new_day(self, day: float) -> None:
        if isinstance(self.device, GlobalMultiplier):
            fade = 0.5 ** (1.0 / self.device.half_life)
            self.seen_all *= fade
            self.expected_all *= fade
            self.today = 1.0
            self.today = min(1.0, 0.98 / (self.branching * self.multiplier()))
        self.midnight = (int(day), self.seen.copy(), self.expected.copy())

    def multiplier(self) -> float:
        """C2's ``G`` now; 1 for the others."""
        if not isinstance(self.device, GlobalMultiplier) or self.now < self.first_day:
            return 1.0
        psi = self.device.psi
        return self.today * (1.0 + psi * self.seen_all) / (1.0 + psi * self.expected_all)

    def field(self, lon: float, lat: float) -> float:
        """C3's ``M`` at a place, from the state at the last 00:00."""
        if not isinstance(self.device, RegionalMultiplier) or self.now < self.first_day:
            return 1.0
        day, seen, expected = self.midnight
        c3, many = self.device, seen.size
        km = _kms(self.geometry, lon, lat, self.lon[:many], self.lat[:many])
        near = np.power(0.5, (day - self.days[:many]) / c3.half_life)
        near = near * np.exp(-(km**2) / (2.0 * c3.length**2))
        above = 1.0 + c3.psi * float(np.sum(near * seen))
        below = 1.0 + c3.psi * float(np.sum(near * expected))
        return float(min(max(above / below, 0.25), 4.0, 0.98 / self.branching))

    def add(  # noqa: PLR0917 - one row
        self, lon: float, lat: float, k: int, level: int, background: float, factor: float
    ) -> float:
        """A row at ``now``: credit its possible parents, then make it a source. Its ``M``."""
        if self.now >= self.first_day and self.days.size:
            before = self.days < self.now
            km = _kms(self.geometry, lon, lat, self.lon, self.lat)
            in_space = (self.p.rho / math.pi) * self.delta**self.p.rho
            in_space = in_space * (km**2 + self.delta) ** (-1.0 - self.p.rho)
            in_time = omori_density(self.p, np.where(before, self.now - self.days, 1.0))
            rate = np.where(before, factor * self.own * self.size * in_time * in_space, 0.0)
            share = rate / (background + rate.sum())
            self.seen = self.seen + share
            self.seen_all += float(share.sum())
        own = self.field(lon, lat)
        bins = np.array([k])
        delta = spatial_scale(self.p, bins, self.law.delta_m)
        # Half-degree pieces: quick for one row, and within 1e-9 of the engine's mass here.
        mass = kernel_mass_in_region(
            _one(lon), _one(lat), delta, self.p.rho, self.geometry, max_edge=0.5
        )
        size = self.weight[level] * kappa(self.p, bins, self.law.delta_m)
        new = {
            "days": self.now, "lon": lon, "lat": lat, "own": own, "seen": 0.0, "expected": 0.0,
            "magnitude": self.law.m_ref + self.law.delta_m * k, "size": float(size[0]),
            "delta": float(delta[0]), "mass": float(mass[0]),
        }  # fmt: skip
        for name, value in new.items():
            setattr(self, name, np.append(getattr(self, name), value))
        return own


def _kms(
    geometry: RegionGeometry, lon: float, lat: float, x: FloatArray, y: FloatArray
) -> FloatArray:
    if geometry.earth_radius_km is None:
        return np.hypot(lon - x, lat - y)
    return haversine_km(lon, lat, x, y, geometry.earth_radius_km)


def _km(geometry: RegionGeometry, lon: float, lat: float, x: float, y: float) -> float:
    if geometry.earth_radius_km is None:
        return math.hypot(lon - x, lat - y)
    p0, p1 = math.radians(lat), math.radians(y)
    half = math.sin((p1 - p0) / 2.0) ** 2
    half += math.cos(p0) * math.cos(p1) * math.sin(math.radians(x - lon) / 2.0) ** 2
    return 2.0 * geometry.earth_radius_km * math.asin(math.sqrt(half))


def simulate_adaptive(
    rng: np.random.Generator,
    setup: SyntheticSetup,
    *,
    weight_exponent: float,
    device: Device = None,
    change: Callable[[float, float], float] | None = None,
) -> tuple[SyntheticCatalogue, FloatArray]:
    """One SYNTHETIC catalogue from a base with a device, and each row's ``M`` or ``G``.

    As ``simulate_recorded_event_etas_i`` of the engine's package: a row at level ``l`` has
    ``w_l**eta * kappa_k`` direct aftershocks in the mean, times the device's multiplier, and an
    event below the level leaves no trace. ``change(t, parent_lon)`` multiplies the rate at ``t`` of
    aftershocks of a parent at that longitude: a truth that no device knows. The device's state
    begins on the first day of the targets.
    """
    if setup.thinning != "hard":
        msg = "the recorded-event process has the hard detection law"
        raise ValueError(msg)
    p, law, geometry = setup.parameters, setup.law, setup.geometry
    grid, cdf = _delays(setup)
    pmf, floor = law.probabilities(), law.m_ref - RAW_CURVE_FLOOR_BELOW_REFERENCE
    weight = np.power(law.source_weight(p.alpha), weight_exponent)
    moving = isinstance(device, GlobalMultiplier) or change is not None
    most = CEILING if moving else 1.0
    n = int(rng.poisson(p.mu * geometry.area_km2() * setup.end_days))
    where = _uniform_in_region(rng, geometry, n)
    days = rng.random(n) * setup.end_days
    # time, lon, lat, height of the mark under the largest multiplier, the parent's longitude
    waiting: list[tuple[float, float, float, float, float]] = [
        (t, x, y, 0.0, math.nan) for t, x, y in zip(days, *where, strict=True)
    ]
    heapq.heapify(waiting)
    state = _State(
        p,
        law,
        setup.curve,
        geometry,
        weight,
        device,
        (grid, cdf),
        setup.auxiliary_days,
        setup.end_days,
    )
    rows: list[tuple[int, int, float, float]] = []
    while waiting:
        t, x, y, height, parent = heapq.heappop(waiting)
        state.advance(t)
        factor = state.multiplier()
        if height > 0.0:
            wanted = factor * (change(t, parent) if change is not None else 1.0)
            if wanted > most:
                raise CeilingError(f"{wanted:.2f}")
            if height > wanted:
                continue
        raw = floor
        if state.days.size:
            curve_now = setup.curve.mc_after(state.magnitude, t - state.days)
            raw = max(floor, float(curve_now.max()))
        level = int(
            snapped_levels(raw, m_ref=law.m_ref, delta_m=law.delta_m, max_level=law.top_level)
        )
        k = int(rng.choice(pmf.size, p=pmf))
        if k < level:
            continue
        own = state.add(x, y, k, level, p.mu, factor)
        rows.append((k, level, raw, own * factor))
        many = int(rng.poisson(most * own * weight[level] * float(kappa(p, k, law.delta_m))))
        at = [np.full(many, v) for v in (t, x, y)]
        drawn = _children(rng, setup, at[0], at[1], at[2], np.full(many, k), grid, cdf)
        for child in zip(*drawn, strict=True):
            mark = most * (1.0 - rng.random()) if moving else 1.0
            heapq.heappush(waiting, (float(child[0]), float(child[1]), float(child[2]), mark, x))
    columns: list[Any] = list(zip(*rows, strict=True)) or [()] * 4
    catalogue = SyntheticCatalogue(
        setup=setup, days=state.days, lon=state.lon, lat=state.lat,
        bin_index=np.asarray(columns[0], dtype=np.int64),
        recorded=np.ones(state.days.size, dtype=bool),
        level=np.asarray(columns[1], dtype=np.int64),
        raw_curve=np.asarray(columns[2], dtype=np.float64),
    )  # fmt: skip
    return catalogue, np.asarray(columns[3], dtype=np.float64)


# --------------------------------------------------------------------------- the slow calculation
@dataclass(frozen=True)
class Slow:
    """What the slow calculation gives: per target ``ln Lambda``, per window the compensator."""

    log_rate: FloatArray
    compensator: FloatArray
    factors: FloatArray
    """C1: ``a, b`` per window. C2: ``G`` per target. C3: ``M`` per row."""


@dataclass
class _Slow:
    """The base's parts, one number at a time."""

    base: IntensityModel
    problem: Problem

    def __post_init__(self) -> None:
        cat, law, p = self.problem.catalogue, self.problem.law, self.base.parameters
        self.p, self.cat, self.tail = p, cat, law.tail()
        if self.base.weights is not WeightRule.LEVEL or self.base.weight_clip is not None:
            msg = "the slow calculation knows bases of E1's and E2's form only"
            raise ValueError(msg)
        weight = law.source_weight(p.alpha)[cat.level] ** self.base.weight_exponent
        self.is_source = cat.in_domain()
        self.size = np.where(self.is_source, weight * kappa(p, cat.bin_index, law.delta_m), 0.0)
        self.delta = spatial_scale(p, cat.bin_index, law.delta_m)
        self.mass = fast_kernel_mass_in_region(
            cat.lon, cat.lat, self.delta, p.rho, self.problem.geometry, nodes=24, max_edge=MAX_EDGE
        )
        self.branching = branching_ratio(p, law.probabilities(), law.delta_m)
        if self.base.background is not None:
            held = self.base.background
            self.map_mass = map_masses(
                held.map.lon, held.map.lat, held.sigma, self.problem.geometry,
                nodes=24, max_edge=MAX_EDGE, fast=False,
            )[0]  # fmt: skip
        lo, hi = self.problem.span
        self.targets = [i for i in range(len(cat)) if self.is_source[i] and lo <= cat.days[i] < hi]
        edges = [e for e in self.problem.steps.edges.tolist() if lo < e < hi]
        ends = [e for window in self.problem.windows for e in window]
        whole = [float(d) for d in range(math.ceil(lo), math.ceil(hi))]
        rows = [float(cat.days[i]) for i in range(len(cat)) if lo < cat.days[i] < hi]
        cuts = sorted({lo, hi, *edges, *ends, *whole, *rows})
        self.pieces = [
            (a, b, float(self.tail[int(self.problem.steps.level_before([b])[0])]))
            for a, b in pairwise(cuts)
        ]

    def ground(self, i: int) -> float:
        """``mu(x)`` at row ``i``."""
        held, p = self.base.background, self.p
        if held is None:
            return p.mu
        there, sigma = held.map, held.sigma
        mass = self.map_mass
        total = whole = 0.0
        for k in range(len(there)):
            if there.row[k] == i:  # an event is left out of its own background
                continue
            km = _km(
                self.problem.geometry,
                float(self.cat.lon[i]), float(self.cat.lat[i]),
                float(there.lon[k]), float(there.lat[k]),
            )  # fmt: skip
            total += float(there.weight[k]) * math.exp(-(km**2) / (2.0 * sigma**2))
            whole += float(there.weight[k]) * float(mass[k])
        smooth = total / (2.0 * math.pi * sigma**2) / whole
        area = self.problem.geometry.area_km2()
        return p.mu * ((1.0 - held.share) + held.share * area * smooth)

    def parts(self, i: int) -> FloatArray:
        """``v_j`` at row ``i`` for every row ``j``."""
        cat, p = self.cat, self.p
        out = np.zeros(len(cat), dtype=np.float64)
        for j in range(i):
            if not self.is_source[j] or cat.time_ns[j] >= cat.time_ns[i]:
                continue
            km = _km(
                self.problem.geometry,
                float(cat.lon[i]), float(cat.lat[i]), float(cat.lon[j]), float(cat.lat[j]),
            )  # fmt: skip
            u = (int(cat.time_ns[i]) - int(cat.time_ns[j])) / 86_400e9
            space = (p.rho / math.pi) * self.delta[j] ** p.rho
            space *= (km * km + self.delta[j]) ** (-1.0 - p.rho)
            out[j] = self.size[j] * float(omori_density(p, _one(u))[0]) * space
        return out

    def grown(self, a: float, b: float) -> FloatArray:
        """Aftershocks inside the region from ``a`` to ``b`` that each row should have."""
        days = self.cat.days
        born = days < b
        late = omori_cdf(self.p, np.where(born, b - days, 0.0))
        early = omori_cdf(self.p, np.maximum(np.where(born, a - days, 0.0), 0.0))
        return np.asarray(np.where(born, self.size * self.mass * (late - early), 0.0))

    def area(self) -> float:
        return self.p.mu * self.problem.geometry.area_km2()

    def window_of(self, day: float) -> int:
        for k, (a, b) in enumerate(self.problem.windows):
            if a <= day < b:
                return k
        return -1


def slow_periodic_refit(base: IntensityModel, problem: Problem) -> Slow:
    """C1: the two factors from the two equations that say the score is at its top."""
    s = _Slow(base, problem)
    ground = {i: s.ground(i) for i in s.targets}
    trig = {i: math.fsum(s.parts(i).tolist()) for i in s.targets}
    spent = [
        (a, q * s.area() * (b - a), q * math.fsum(s.grown(a, b).tolist())) for a, b, q in s.pieces
    ]
    factors, log_rate = [], []
    out = np.zeros(len(problem.windows))
    for k, (start, end) in enumerate(problem.windows):
        past = [i for i in s.targets if s.cat.days[i] < start]
        x, y = np.array([ground[i] for i in past]), np.array([trig[i] for i in past])
        e0 = math.fsum(v for t, v, _ in spent if t < start)
        e1 = math.fsum(v for t, _, v in spent if t < start)
        a, b = _top(x, y, e0, e1, 0.98 / s.branching) if past else (1.0, 1.0)
        factors.append((a, b))
        log_rate += [
            math.log(a * ground[i] + b * trig[i]) for i in s.targets if start <= s.cat.days[i] < end
        ]
        out[k] = math.fsum(a * u + b * v for t, u, v in spent if start <= t < end)
    return Slow(np.array(log_rate), out, np.array(factors))


def _top(x: FloatArray, y: FloatArray, e0: float, e1: float, most: float) -> tuple[float, float]:
    def slopes(at: FloatArray) -> list[float]:
        a, b = np.exp(at)
        rate = a * x + b * y
        return [float(np.sum(a * x / rate)) - a * e0, float(np.sum(b * y / rate)) - b * e1]

    best = None
    for begin in ((0.0, 0.0), (-1.0, 0.5), (0.7, -1.5), (0.3, -4.0)):
        found = root(slopes, np.array(begin), tol=1e-13)
        if np.max(np.abs(slopes(found.x))) < 1e-7:
            best = np.exp(found.x)
            break
    if best is not None and best[1] <= most:
        return float(best[0]), float(best[1])
    if best is None:  # no top inside: one of the two factors is zero
        rate_only = x.size / e0
        if float(np.sum(y / (rate_only * x))) <= e1:
            return rate_only, 0.0
        b = min(x.size / e1, most)
        if b < most:
            return 0.0, b
    held = brentq(
        lambda a: float(np.sum(x / (a * x + most * y))) - e0, 1e-14, x.size / e0, xtol=1e-14
    )
    return float(held), most


def slow_global(base: IntensityModel, problem: Problem, c2: GlobalMultiplier) -> Slow:
    """C2: the state walked forward piece by piece, the compensator by numerical integration."""
    s = _Slow(base, problem)
    nodes, weights = np.polynomial.legendre.leggauss(16)
    cat, psi = s.cat, c2.psi
    fade = 0.5 ** (1.0 / c2.half_life)
    n = expected = 0.0
    today = 1.0
    log_rate, factors = [], []
    out = np.zeros(len(problem.windows))
    by_day: dict[float, list[int]] = {}
    for i in s.targets:
        by_day.setdefault(float(cat.days[i]), []).append(i)
    live = s.is_source
    for a, b, q in s.pieces:
        if a == math.floor(a):
            n, expected = n * fade, expected * fade
            today = min(1.0, 0.98 / (s.branching * (1.0 + psi * n) / (1.0 + psi * expected)))
        g = today * (1.0 + psi * n) / (1.0 + psi * expected)
        for i in by_day.get(a, []):  # every row at this instant sees the same state
            triggered = g * math.fsum(s.parts(i).tolist())
            rate = s.ground(i) + triggered
            n += triggered / rate
            if s.window_of(a) >= 0:
                log_rate.append(math.log(rate))
                factors.append(g)
        # G(t) R(t) over the piece, in y = ln(t - a + c), six panels of sixteen nodes
        born = live & (cat.days < b)
        days, size = cat.days[born], (s.size * s.mass)[born]
        before = omori_cdf(s.p, a - days)
        edges = np.linspace(math.log(s.p.c), math.log(b - a + s.p.c), 7)
        total = 0.0
        for lo, hi in pairwise(edges):
            for z, w in zip(nodes, weights, strict=True):
                span = math.exp(0.5 * (hi + lo) + 0.5 * (hi - lo) * z)
                t = a + max(span - s.p.c, 0.0)
                so_far = q * float(np.sum(size * (omori_cdf(s.p, t - days) - before)))
                now = q * float(np.sum(size * omori_density(s.p, t - days)))
                height = today * (1.0 + psi * n) / (1.0 + psi * (expected + so_far)) * now
                total += 0.5 * (hi - lo) * w * span * height
        k = s.window_of(a)
        if k >= 0:
            out[k] += q * s.area() * (b - a) + total
        expected += q * math.fsum(s.grown(a, b).tolist())
    return Slow(np.array(log_rate), out, np.array(factors))


def slow_regional(base: IntensityModel, problem: Problem, c3: RegionalMultiplier) -> Slow:
    """C3: each source's multiplier from its definition, in a loop over the sources before it."""
    s = _Slow(base, problem)
    cat, rows = s.cat, len(s.cat)
    first = problem.first_day
    limits = (0.25, min(4.0, 0.98 / s.branching))
    m = np.ones(rows)
    shares: list[tuple[float, FloatArray]] = []
    log_rate = []
    wanted = set(s.targets)
    for i in range(rows):
        t = float(cat.days[i])
        if i in wanted:
            parts = m * s.parts(i)
            rate = s.ground(i) + math.fsum(parts.tolist())
            shares.append((t, parts / rate))
            if s.window_of(t) >= 0:
                log_rate.append(math.log(rate))
        if not s.is_source[i] or t < first:
            continue
        day = float(math.floor(t))
        seen, expected = np.zeros(rows), np.zeros(rows)
        for when, share in shares:
            if when < day:
                seen = seen + share
        for a, b, q in s.pieces:
            if a < day:
                expected = expected + q * s.grown(a, b)
        above = below = 1.0
        for j in range(rows):
            if s.is_source[j] and cat.days[j] < day:
                km = _km(
                    problem.geometry,
                    float(cat.lon[i]), float(cat.lat[i]), float(cat.lon[j]), float(cat.lat[j]),
                )  # fmt: skip
                near = 0.5 ** ((day - cat.days[j]) / c3.half_life)
                near *= math.exp(-(km**2) / (2.0 * c3.length**2))
                above += c3.psi * near * seen[j]
                below += c3.psi * near * expected[j]
        m[i] = min(max(above / below, limits[0]), limits[1])
    out = np.zeros(len(problem.windows))
    for a, b, q in s.pieces:
        k = s.window_of(a)
        if k >= 0:
            out[k] += q * (s.area() * (b - a) + math.fsum((m * s.grown(a, b)).tolist()))
    return Slow(np.array(log_rate), out, m)


__all__ = [
    "CEILING",
    "CeilingError",
    "Slow",
    "simulate_adaptive",
    "slow_global",
    "slow_periodic_refit",
    "slow_regional",
]
