"""Rates and expected counts of PPE, EEPAS, a static map and a lagged ETAS on a sphere.

Conventions are those of ``experiments/_eepas-null/plan.md``, section 3. Times are days from the
start of the catalogue, distances are chords in km, and a model sees only events older than ``LAG``
at each instant. On a sphere the area element is ``pi d(r^2)`` in the chord ``r``, so the spatial
integrals below are exact.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

import numpy as np
import numpy.typing as npt
from scipy.interpolate import CubicSpline
from scipy.spatial import cKDTree
from scipy.special import ndtr

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]

LN10 = math.log(10.0)
RADIUS = 6371.0
AREA = 4.0 * math.pi * RADIUS**2
LAG = 50.0
M_INPUT, M_TARGET = 5.95, 7.45

B_M, SIGMA_M, B_T, SIGMA_T = 1.0, 0.32, 0.40, 0.23
"""Fixed in the published global fit."""

Q, REACH, GAMMA, C_DAYS = 1.5, 500.0, 0.5, 0.03
"""The lagged ETAS: kernel exponent, its cut in km, growth of its scale, and Omori's c."""

_NODES, _NODE_WEIGHTS = np.polynomial.legendre.leggauss(80)


@dataclass(frozen=True)
class Catalog:
    """Events in order of time; ``xyz`` are unit vectors."""

    t: FloatArray
    m: FloatArray
    xyz: FloatArray

    def __post_init__(self) -> None:
        if not (self.t.size == self.m.size == len(self.xyz)):
            msg = "t, m and xyz must have one row for each event"
            raise ValueError(msg)
        if self.t.size and (np.any(np.diff(self.t) < 0.0) or self.t[0] < 0.0):
            msg = "events must be in order of time and not before day 0"
            raise ValueError(msg)

    def select(self, keep: npt.NDArray[np.bool_]) -> Catalog:
        return Catalog(self.t[keep], self.m[keep], self.xyz[keep])

    def window(self, start: float, end: float, m_min: float) -> Catalog:
        return self.select((self.t >= start) & (self.t < end) & (self.m >= m_min))


@dataclass(frozen=True)
class Pairs:
    """Every (target, past event) pair a model may need. ``target`` and ``source`` are indices."""

    target: IntArray
    source: IntArray
    r2: FloatArray
    age: FloatArray
    n_targets: int
    t_target: FloatArray

    def only(self, keep: npt.NDArray[np.bool_]) -> Pairs:
        return replace(
            self,
            target=self.target[keep],
            source=self.source[keep],
            r2=self.r2[keep],
            age=self.age[keep],
        )

    def total(self, values: FloatArray) -> FloatArray:
        """Sum ``values`` over the sources of each target."""
        return np.bincount(self.target, weights=values, minlength=self.n_targets)


def pairs_all(sources: Catalog, targets: Catalog, *, m_min: float) -> Pairs:
    """All pairs older than the lag, at any distance, with sources of ``m >= m_min``."""
    big = np.flatnonzero(sources.m >= m_min)
    past = sources.t[big][None, :] < targets.t[:, None] - LAG
    i, j = np.nonzero(past)
    return _pairs(sources, targets, i, big[j])


def pairs_near(sources: Catalog, targets: Catalog) -> Pairs:
    """Pairs older than the lag and closer than ``REACH``."""
    tree, reach = cKDTree(sources.xyz), REACH / RADIUS
    near = tree.query_ball_point(targets.xyz, reach)
    counts = np.asarray([len(x) for x in near], dtype=np.int64)
    if counts.sum() == 0:
        empty = np.empty(0, dtype=np.int64)
        return _pairs(sources, targets, empty, empty)
    j = np.concatenate([np.asarray(x, dtype=np.int64) for x in near])
    i = np.repeat(np.arange(len(near), dtype=np.int64), counts)
    keep = sources.t[j] < targets.t[i] - LAG
    out = _pairs(sources, targets, i[keep], j[keep])
    return out.only(out.r2 < REACH**2)


def _pairs(sources: Catalog, targets: Catalog, i: IntArray, j: IntArray) -> Pairs:
    gap = targets.xyz[i] - sources.xyz[j]
    r2 = RADIUS**2 * np.einsum("ij,ij->i", gap, gap)
    return Pairs(i, j, r2, targets.t[i] - sources.t[j], targets.t.size, targets.t)


# --------------------------------------------------------------------------- smoothed maps
@dataclass(frozen=True)
class Ppe:
    """The published map: ``a``, ``d`` (km) and ``s`` (per km^2); ``m_from`` starts its sum."""

    a: float
    d: float
    s: float
    m_from: float = M_TARGET

    def place_rate(self, sources: Catalog, pairs: Pairs) -> FloatArray:
        """Events above ``M_TARGET`` a day and km^2 at each target. ``pairs`` hold ``m_from`` up."""
        excess = sources.m[pairs.source] - self.m_from
        return (
            pairs.total(self.a * excess / (math.pi * (self.d**2 + pairs.r2)) + self.s)
            / pairs.t_target
        )

    def count(self, sources: Catalog, start: float, end: float) -> float:
        """Expected events above ``M_TARGET`` on the whole sphere in ``[start, end)``."""
        use = (sources.m >= self.m_from) & (sources.t < end - LAG)
        mass = (
            self.a * (sources.m[use] - self.m_from) * math.log1p(4.0 * RADIUS**2 / self.d**2)
            + AREA * self.s
        )
        return float(mass @ np.log(end / np.maximum(start, sources.t[use] + LAG)))


# --------------------------------------------------------------------------- EEPAS
@dataclass(frozen=True)
class Precursors:
    """What the EEPAS density needs of each pair, worked out once for all parameters."""

    target: IntArray
    source: IntArray
    r2: FloatArray
    age: FloatArray
    m: FloatArray
    late: FloatArray  # log10(age) - B_T m
    gap: FloatArray  # target magnitude - B_M m

    @classmethod
    def of(cls, sources: Catalog, targets: Catalog, pairs: Pairs) -> Precursors:
        m = sources.m[pairs.source]
        late, gap = np.log10(pairs.age) - B_T * m, targets.m[pairs.target] - B_M * m
        return cls(pairs.target, pairs.source, pairs.r2, pairs.age, m, late, gap)


@dataclass(frozen=True)
class Transient:
    """The precursory part of EEPAS; ``mu`` is the share left to the background."""

    a_m: float
    a_t: float
    sigma_a: float
    b_a: float
    mu: float
    beta: float
    weights: FloatArray | None = field(default=None, repr=False)
    mean_weight: float = 1.0

    @property
    def scale(self) -> float:
        """``eta``, which does not depend on the magnitude because ``B_M`` is 1."""
        return (
            B_M
            * (1.0 - self.mu)
            / self.mean_weight
            * math.exp(-self.beta * (self.a_m + SIGMA_M**2 * self.beta / 2.0))
        )

    def recorded_share(self, m: npt.ArrayLike) -> FloatArray:
        """``Delta(m)``: how much of the precursors of ``m`` lie above ``M_INPUT``."""
        mean = self.a_m + B_M * M_INPUT + SIGMA_M**2 * self.beta
        return np.asarray(ndtr((np.asarray(m, dtype=np.float64) - mean) / SIGMA_M))

    def density(self, sources: Catalog, targets: Catalog, columns: Precursors) -> FloatArray:
        """Rate a day, km^2 and magnitude unit at each target."""
        spread = LN10 * self.b_a * columns.m  # ln variance, less 2 ln sigma_a
        place = columns.r2 * np.exp(-spread) / (2.0 * self.sigma_a**2)
        late = (columns.late - self.a_t) / SIGMA_T
        size = (columns.gap - self.a_m) / SIGMA_M
        value = np.exp(-place - 0.5 * (late * late + size * size) - spread) / columns.age
        if self.weights is not None:
            value *= self.weights[columns.source]
        constant = self.scale / ((2.0 * math.pi) ** 2 * SIGMA_T * LN10 * SIGMA_M * self.sigma_a**2)
        total = np.bincount(columns.target, weights=value, minlength=targets.t.size)
        return np.asarray(constant * total / self.recorded_share(targets.m))

    def magnitude_mass(self, m: FloatArray) -> FloatArray:
        """``integral of g / Delta`` over magnitudes above ``M_TARGET`` for precursors ``m``."""
        knots = np.arange(M_INPUT, max(float(m.max()), M_INPUT + 0.1) + 0.02, 0.01)
        centre = self.a_m + B_M * knots
        low = np.maximum(M_TARGET, centre - 9.0 * SIGMA_M)
        half = 0.5 * np.maximum(centre + 9.0 * SIGMA_M - low, 0.0)
        x = low[:, None] + half[:, None] * (_NODES + 1.0)
        g = np.exp(-0.5 * ((x - centre[:, None]) / SIGMA_M) ** 2)
        mass = half * ((g / self.recorded_share(x)) @ _NODE_WEIGHTS)
        spline = CubicSpline(knots, mass / (SIGMA_M * math.sqrt(2.0 * math.pi)))
        return np.asarray(spline(m), dtype=np.float64)

    def time_mass(self, sources: Catalog, start: float, end: float) -> FloatArray:
        """Share of each event's precursory time density that falls in ``[start, end)``."""
        out = np.zeros(sources.t.size)
        use = sources.t < end - LAG
        t, centre = sources.t[use], self.a_t + B_T * sources.m[use]
        first = np.maximum(start - t, LAG)
        out[use] = ndtr((np.log10(end - t) - centre) / SIGMA_T) - ndtr(
            (np.log10(first) - centre) / SIGMA_T
        )
        return out

    def count(self, sources: Catalog, start: float, end: float) -> float:
        """Expected events above ``M_TARGET`` in ``[start, end)``, without the background."""
        mass = self.time_mass(sources, start, end)
        use = np.flatnonzero(mass > 0.0)
        if use.size == 0:
            return 0.0
        value = mass[use] * self.magnitude_mass(sources.m[use])
        if self.weights is not None:
            value = value * self.weights[use]
        return self.scale * float(value.sum())


# --------------------------------------------------------------------------- static map and ETAS
@dataclass(frozen=True)
class LaggedEtas:
    """A smoothed map of all events above ``M_INPUT`` plus triggering by those older than the lag.

    ``kappa = 0`` is the static map alone. Triggering by events the lag hides is not calculated:
    a fitted ``kappa`` takes up its average.
    """

    a: float
    d: float
    s: float
    kappa: float = 0.0
    alpha: float = 0.0
    p: float = 1.2
    z0: float = 20.0

    def place_rate(self, sources: Catalog, pairs: Pairs) -> FloatArray:
        """Events above ``M_INPUT`` a day and km^2 at each target. ``pairs`` are the near ones."""
        # the floor counts every past event, near or not
        past = np.searchsorted(sources.t, pairs.t_target - LAG, side="left")
        base = self.a * pairs.total(near_kernel(pairs.r2, self.d)) + self.s * past
        rate = base / pairs.t_target
        if self.kappa > 0.0:
            excess = sources.m[pairs.source] - M_INPUT
            rate = rate + self.kappa * pairs.total(
                np.exp(self.alpha * excess)
                * omori_density(pairs.age, self.p)
                * near_kernel(pairs.r2, self.z0 * np.exp(GAMMA * excess))
            )
        return np.asarray(rate, dtype=np.float64)

    def count(self, sources: Catalog, start: float, end: float) -> float:
        """Expected events above ``M_INPUT`` on the sphere in ``[start, end)``."""
        use = sources.t < end - LAG
        t = sources.t[use]
        total = (self.a + AREA * self.s) * float(np.log(end / np.maximum(start, t + LAG)).sum())
        if self.kappa > 0.0:
            late = omori_share(end - t, self.p) - omori_share(np.maximum(start - t, LAG), self.p)
            total += self.kappa * float(np.exp(self.alpha * (sources.m[use] - M_INPUT)) @ late)
        return total


def near_kernel(r2: FloatArray, z: FloatArray | float) -> FloatArray:
    """A power law in distance that integrates to one inside ``REACH``."""
    z2 = np.square(z)
    inside = 1.0 - np.power(1.0 + REACH**2 / z2, 1.0 - Q)
    return np.asarray((Q - 1.0) / (math.pi * z2 * inside) * np.power(1.0 + r2 / z2, -Q))


def omori_density(age: FloatArray, p: float) -> FloatArray:
    return np.asarray((p - 1.0) / C_DAYS * np.power(1.0 + age / C_DAYS, -p))


def omori_share(age: FloatArray, p: float) -> FloatArray:
    return np.asarray(-np.expm1((1.0 - p) * np.log1p(age / C_DAYS)))


# --------------------------------------------------------------------------- aftershock weights
NU, KAPPA_W, P_W, C_W, DELTA_W, SIGMA_U = 0.61, 0.13, 1.2, 0.03, 0.7, 0.006
"""Rhoades and Evison's down-weighting with the values printed for Italy; no global ones exist."""


def aftershock_weights(sources: Catalog, ppe: Ppe, *, beta: float, beta_eep: float) -> FloatArray:
    """How little each event looks like an aftershock of an earlier, larger one (EEPAS-W)."""
    back = ppe.place_rate(sources, pairs_all(sources, sources, m_min=ppe.m_from))
    base = NU * back * beta * np.exp(-beta * (sources.m - M_TARGET))
    shock = np.zeros(sources.t.size)
    child = np.zeros(sources.t.size, dtype=bool)
    for j in np.flatnonzero(sources.m >= M_INPUT + DELTA_W):
        later = np.arange(np.searchsorted(sources.t, sources.t[j], side="right"), sources.t.size)
        later = later[sources.m[later] <= sources.m[j] - DELTA_W]
        child[later] = True
        gap = sources.xyz[later] - sources.xyz[j]
        variance = SIGMA_U**2 * 10.0 ** sources.m[j]
        place = RADIUS**2 * np.einsum("ij,ij->i", gap, gap) / (2.0 * variance)
        near = place < 700.0
        later, place = later[near], place[near]
        shock[later] += (
            KAPPA_W
            * (P_W - 1.0)
            * np.power(sources.t[later] - sources.t[j] + C_W, -P_W)
            * beta_eep
            * np.exp(-beta_eep * (sources.m[later] - sources.m[j]) - place)
            / (2.0 * math.pi * variance)
        )
    both = base + shock
    return np.where(both > 0.0, base / np.where(both > 0.0, both, 1.0), ~child)
