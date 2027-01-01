"""The predictability budget of a known ETAS law, without simulation (ADR-0105, proposed).

The budget is the information gain of a law over the homogeneous Poisson process of the same mean
rate: ``G = E[lambda ln(lambda / mean)] / mean`` nats an event. **It is the predictability of the
law it is calculated from.** Under ETAS it says nothing about physics that ETAS leaves out.

:func:`temporal_budget` and :func:`space_time_budget` calculate it from the parameters. ``lambda``
at an instant is a sum over clusters begun by a Poisson background, so its Laplace transform is
``exp(-s mu - mu * integral of W)``, where ``1 - W(u; s) = E exp(-s * (what a cluster begun a time u
ago adds to lambda))`` solves ::

    1 - W(u) = sum_k p_k exp(-kappa_k * [ s h(u) + integral_0^u h(v) W(u - v) dv ])

and, with ``s_k`` the spatial density, the same with ``W(u, r)`` smoothed over the plane. Then ::

    E[lambda ln(lambda / l)] = integral of (E[lambda] exp(-s l) - E[lambda exp(-s lambda)]) d ln s

No random number is drawn. The process begins empty at a declared time before the window, so a
law with a branching ratio of one or more has a budget too, for that window.

:func:`realised_budget` reads the gain a scored catalogue shows, and :func:`rank_among` is the
over-performance test of ADR-0105. The module imports :mod:`rupture.domain` and this package only.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt
from scipy.special import hyp2f1

from rupture.domain.recorded_events import BinnedMagnitudeLaw
from rupture.scoring.recorded_event.kernels import (
    EtasParameters,
    kappa,
    omori_cdf,
    omori_density,
    spatial_density,
    spatial_scale,
)
from rupture.scoring.recorded_event.score import ScoreTable

FloatArray = npt.NDArray[np.float64]


class BranchingError(ValueError):
    """The branching ratio is too far above one for the age mesh; nothing is returned."""


_GLX, _GLW = np.polynomial.legendre.leggauss(6)


@dataclass(frozen=True)
class Meshes:
    """Steps of the calculation, all in natural logarithms. ``halved`` is the refinement test."""

    age: float = 0.2
    distance: float = 0.1  # 0.2 was 0.8 % too high for the published California fit
    transform: float = 0.35
    window_nodes: int = 6
    tolerance: float = 1e-8

    def halved(self) -> Meshes:
        return Meshes(
            self.age / 2, self.distance / 2, self.transform / 2, 2 * self.window_nodes,
            self.tolerance / 10,
        )  # fmt: skip


MOST_IN_ONE_STEP = 0.95
"""The mean rate is solved step by step, and the last step of age holds a share of the direct
aftershocks. The step divides by one minus that share times the branching ratio: past this limit the
answer is inaccurate, and past one it has the wrong sign."""


@dataclass(frozen=True)
class Budget:
    """``mean_rate`` is events a day (per km2 for a point of the plane); gains are nats an event."""

    mean_rate: float
    per_event: float

    @property
    def per_day(self) -> float:
        """Nats a day, per km2 for a point of the plane."""
        return self.mean_rate * self.per_event


# ------------------------------------------------------------------------------- interpolation
def _cubic(nodes: FloatArray, at: FloatArray, last: int) -> FloatArray:
    """Rows of weights that interpolate a function on ``nodes[: last + 1]`` at ``at``."""
    out = np.zeros((at.size, nodes.size))
    many = min(4, last + 1)
    first = np.clip(np.searchsorted(nodes, at) - many // 2, 0, last + 1 - many)
    index = first[:, None] + np.arange(many)
    x = nodes[index]
    rows = np.arange(at.size)
    for a in range(many):
        w = np.ones(at.size)
        for b in range(many):
            if b != a:
                w *= (at - x[:, b]) / (x[:, a] - x[:, b])
        out[rows, index[:, a]] += w
    return out


def _panels(edges: FloatArray) -> tuple[FloatArray, FloatArray]:
    """Gauss-Legendre points and weights on every panel between ``edges``."""
    half = 0.5 * np.diff(edges)
    middle = 0.5 * (edges[1:] + edges[:-1])
    points = middle[:, None] + half[:, None] * _GLX
    return points.ravel(), (half[:, None] * _GLW).ravel()


class _Ages:
    """Ages ``c (exp(y) - 1)`` with even ``y``, and the convolution with the Omori density."""

    def __init__(self, p: EtasParameters, longest: float, step: float) -> None:
        self.c = p.c
        top = math.log1p(longest / p.c)
        self.y = np.linspace(0.0, top, max(6, math.ceil(top / step) + 1))
        self.u = p.c * np.expm1(self.y)
        n = self.y.size
        self.convolution = np.zeros((n, n))
        for i in range(1, n):
            whole, middle = float(self.u[i]), 0.5 * float(self.u[i])
            edges = np.append(self.u[self.u < middle], middle)
            v, dv = _panels(edges)
            # near v = 0 the kernel is sharp; near v = u the function is
            for delay, age in ((v, whole - v), (whole - v, v)):
                weight = omori_density(p, delay) * dv
                self.convolution[i] += weight @ _cubic(self.y, np.log1p(age / self.c), i)

    def integral_to(self, limit: float) -> FloatArray:
        """Weights that integrate a function of age from 0 to ``limit``."""
        edges = np.append(self.u[self.u < limit], limit)
        points, weights = _panels(edges)
        return np.asarray(
            weights @ _cubic(self.y, np.log1p(points / self.c), self.y.size - 1), dtype=np.float64
        )


class _Plane:
    """Distances, and the smoothing of a radial function by each magnitude's spatial density."""

    def __init__(self, delta: FloatArray, rho: float, step: float) -> None:
        self.r0 = 0.2 * math.sqrt(float(delta.min()))
        farthest = math.sqrt(float(delta.max())) * 10.0 ** (3.0 / rho)
        top = math.log1p(farthest / self.r0)
        self.y = np.linspace(0.0, top, math.ceil(top / step) + 1)
        self.r = self.r0 * np.expm1(self.y)
        points, weights = _panels(self.r)
        self.area = (weights * 2.0 * math.pi * points) @ self._weights(points)
        # (1 - z)**(nu - 1/2) F(nu/2, (nu+1)/2; 1; z) is bounded: tabulated in ln(1 - z)
        nu = 1.0 + rho
        self._log_gap = np.linspace(-46.0, 0.0, 4601)
        self._table = hyp2f1(1.0 - nu / 2, (1.0 - nu) / 2, 1.0, -np.expm1(self._log_gap))
        self.smooth = np.stack([self._matrix(float(d), rho) for d in delta])

    def _weights(self, r: FloatArray) -> FloatArray:
        return _cubic(self.y, np.log1p(r / self.r0), self.y.size - 1)

    def _matrix(self, delta: float, rho: float) -> FloatArray:
        """``(S W)(r_i) = integral W(r') s(|r_i - r'|) dA'``, as weights on ``W``'s nodes."""
        n, nu = self.r.size, 1.0 + rho
        out = np.zeros((n, n))
        steps = math.sqrt(delta) * np.concatenate(([0.0], 2.0 ** np.arange(-3.0, 12.0)))
        for i, r in enumerate(self.r.tolist()):
            edges = np.unique(np.concatenate((self.r, r + steps, np.maximum(r - steps, 0.0))))
            x, w = _panels(edges[edges <= self.r[-1]])
            total = r * r + x * x + delta
            # a**2 - b**2 over a**2, with no cancellation
            gap = ((r - x) ** 2 + delta) * ((r + x) ** 2 + delta) / total**2
            shape = np.interp(np.log(gap), self._log_gap, self._table)
            ring = 2.0 * rho * delta**rho * total**-nu * gap ** (0.5 - nu) * shape
            out[i] = (w * x * ring) @ self._weights(x)
        return out


# ------------------------------------------------------------------------------- the two budgets
def _transform_nodes(largest_rate: float, floor_rate: float, step: float) -> FloatArray:
    low, high = math.log(1e-3 / largest_rate), math.log(50.0 / floor_rate)
    return np.exp(np.linspace(low, high, math.ceil((high - low) / step) + 1))


def _window(window: tuple[float, float], nodes: int) -> tuple[FloatArray, FloatArray]:
    if not 0.0 <= window[0] < window[1]:
        msg = "the window must begin at or after the process does, and have a length"
        raise ValueError(msg)
    x, w = np.polynomial.legendre.leggauss(nodes)
    lo, hi = window
    return 0.5 * (hi + lo) + 0.5 * (hi - lo) * x, 0.5 * w


def _combine(  # noqa: PLR0917 - what every budget ends with
    background: float,
    s: FloatArray,
    lost: FloatArray,
    slope: FloatArray,
    mean_offspring: FloatArray,
    share: FloatArray,
) -> Budget:
    """From cluster integrals to ``t`` (rows) for each ``s`` (columns) to the window's budget."""
    mean = background * (1.0 + mean_offspring)
    whole = float(share @ mean)
    damped = np.exp(-background * (s + lost)) * background * (1.0 + slope)
    integrand = share @ (mean[:, None] * np.exp(-s * whole) - damped)
    step = math.log(s[1] / s[0])
    # below the first node the integrand is proportional to s
    integral = step * (float(integrand.sum()) - 0.5 * float(integrand[0])) + float(integrand[0])
    return Budget(mean_rate=whole, per_event=integral / whole)


def _check_step(branching: float, ages: _Ages) -> None:
    held = branching * float(np.max(np.diag(ages.convolution)))
    if not held < MOST_IN_ONE_STEP:
        msg = f"a branching ratio of {branching:.3f} needs a finer age mesh ({held:.2f} in a step)"
        raise BranchingError(msg)


def _law(p: EtasParameters, law: BinnedMagnitudeLaw, share: float) -> tuple[FloatArray, FloatArray]:
    pmf = law.probabilities()
    return pmf, share * kappa(p, np.arange(pmf.size), law.delta_m)


def temporal_budget(
    p: EtasParameters,
    law: BinnedMagnitudeLaw,
    *,
    background_per_day: float,
    window: tuple[float, float],
    kept: float = 1.0,
    meshes: Meshes | None = None,
) -> Budget:
    """The budget of the times alone. ``window`` is in days since the process began empty.

    ``kept`` scales the productivity: the mean share of an event's aftershocks inside a region."""
    mesh = meshes or Meshes()
    pmf, count = _law(p, law, kept)
    ages = _Ages(p, window[1], mesh.age)
    h = omori_density(p, ages.u)
    s = _transform_nodes(float(count.max() * h[0]) + background_per_day, background_per_day,
                         mesh.transform)  # fmt: skip
    n = ages.y.size
    w, d, m = np.zeros((n, s.size)), np.zeros((n, s.size)), np.zeros(n)
    branching = float(pmf @ count)
    _check_step(branching, ages)
    a = ages.convolution
    for i in range(n):
        m[i] = branching * (h[i] + a[i, :i] @ m[:i]) / (1.0 - branching * a[i, i])
        before = s * h[i] + a[i, :i] @ w[:i]
        guess = w[i - 1] if i else -np.expm1(-before)
        for _ in range(500):
            exponent = count[:, None] * (before + a[i, i] * guess)
            new = pmf @ -np.expm1(-exponent)
            done = bool(np.max(np.abs(new - guess)) < mesh.tolerance)
            guess = new
            if done:
                break
        w[i] = guess
        carried = (pmf * count) @ np.exp(-count[:, None] * (before + a[i, i] * guess))
        d[i] = carried * (h[i] + a[i, :i] @ d[:i]) / (1.0 - carried * a[i, i])
    times, share = _window(window, mesh.window_nodes)
    upto = np.stack([ages.integral_to(float(t)) for t in times])
    return _combine(background_per_day, s, upto @ w, upto @ d, upto @ m, share)


def space_time_budget(
    p: EtasParameters,
    law: BinnedMagnitudeLaw,
    *,
    window: tuple[float, float],
    kept: float = 1.0,
    meshes: Meshes | None = None,
) -> Budget:
    """The budget of times and places together, at a point of the plane with an even background.

    Its reference is even in time and place. What it exceeds :func:`temporal_budget` by, for a
    region's background, is the space part for that region."""
    mesh = meshes or Meshes()
    pmf, count = _law(p, law, kept)
    delta = spatial_scale(p, np.arange(pmf.size), law.delta_m)
    ages, plane = _Ages(p, window[1], mesh.age), _Plane(delta, p.rho, mesh.distance)
    h = omori_density(p, ages.u)
    density = np.stack([spatial_density(plane.r**2, dl, p.rho) for dl in delta])  # (k, r)
    largest = float(np.max(count * density[:, 0]) * h[0]) + p.mu
    s = _transform_nodes(largest, p.mu, mesh.transform)
    n = ages.y.size
    w = np.zeros((n, s.size, plane.r.size))
    d = np.zeros_like(w)
    m = np.zeros(n)
    branching = float(pmf @ count)
    _check_step(branching, ages)
    a, turn = ages.convolution, plane.smooth.transpose(0, 2, 1)
    weight = (pmf * count)[:, None, None]
    for i in range(n):
        m[i] = branching * (h[i] + a[i, :i] @ m[:i]) / (1.0 - branching * a[i, i])
        direct = h[i] * density[:, None, :]
        w_before, d_before = (
            np.tensordot(a[i, :i], x[:i], axes=1) if i else np.zeros_like(x[0]) for x in (w, d)
        )
        w_now, d_now = (w[i - 1], d[i - 1]) if i else (w[0], d[0])
        for _ in range(500):
            exponent = count[:, None, None] * (
                s[:, None] * direct + (w_before + a[i, i] * w_now)[None] @ turn
            )
            w_new = np.tensordot(pmf, -np.expm1(-exponent), axes=1)
            settled = float(np.max(np.abs(w_new - w_now)))
            w_now = w_new
            if settled < mesh.tolerance or a[i, i] == 0.0:
                break
        carried = weight * np.exp(-exponent)
        for _ in range(500):
            d_new = np.sum(carried * (direct + (d_before + a[i, i] * d_now)[None] @ turn), axis=0)
            settled = float(np.max(np.abs(d_new - d_now)) / max(float(np.max(d_new)), 1e-300))
            d_now = d_new
            if settled < mesh.tolerance or a[i, i] == 0.0:
                break
        w[i], d[i] = w_now, d_now
    times, share = _window(window, mesh.window_nodes)
    upto = np.stack([ages.integral_to(float(t)) for t in times])
    return _combine(p.mu, s, upto @ (w @ plane.area), upto @ (d @ plane.area), upto @ m, share)


# ------------------------------------------------------------------------------- magnitudes
def two_state_magnitude_part(
    active: npt.ArrayLike, quiet: npt.ArrayLike, share_active: float
) -> float:
    """Nats an event known about magnitudes when a share of events come in a known state, each state
    with its own magnitude law, over the one law of all events together."""
    a, q = np.asarray(active, dtype=np.float64), np.asarray(quiet, dtype=np.float64)
    mixed = share_active * a + (1.0 - share_active) * q
    return float(
        share_active * np.sum(a * np.log(a / mixed))
        + (1.0 - share_active) * np.sum(q * np.log(q / mixed))
    )


def share_with_a_recent_event(
    p: EtasParameters,
    branching: float,
    *,
    background_per_day: float,
    recent_days: float,
    window: tuple[float, float],
    meshes: Meshes | None = None,
) -> float:
    """The share of a window's events with another event at most ``recent_days`` before them, where
    every event has ``branching`` direct aftershocks in the mean whatever its magnitude.

    ``W`` is now the chance that a cluster of age ``u`` has an event in the last ``recent_days``:
    1 at smaller ages. Past them it obeys the same equation, begun at that age."""
    mesh = meshes or Meshes()
    ages = _Ages(p, window[1], mesh.age)  # age past ``recent_days``
    late = omori_density(p, ages.u + recent_days)
    recent = omori_cdf(p, ages.u + recent_days) - omori_cdf(p, ages.u)
    n, a = ages.y.size, ages.convolution
    _check_step(branching, ages)
    h = omori_density(p, ages.u)
    w, d, m = np.zeros(n), np.zeros(n), np.zeros(n)
    for i in range(n):
        m[i] = branching * (h[i] + a[i, :i] @ m[:i]) / (1.0 - branching * a[i, i])
        before = recent[i] + float(a[i, :i] @ w[:i])
        guess = before
        for _ in range(500):
            new = -math.expm1(-branching * (before + a[i, i] * guess))
            done = abs(new - guess) < mesh.tolerance
            guess = new
            if done:
                break
        w[i] = guess
        carried = branching * math.exp(-branching * (before + a[i, i] * guess))
        d[i] = carried * (late[i] + a[i, :i] @ d[:i]) / (1.0 - carried * a[i, i])
    times, share = _window(window, mesh.window_nodes)
    alone = mean = 0.0
    for t, weight in zip(times.tolist(), share.tolist(), strict=True):
        past = ages.integral_to(t - recent_days)
        none = math.exp(-background_per_day * (recent_days + float(past @ w)))
        alone += weight * none * background_per_day * (1.0 + float(past @ d))
        mean += weight * background_per_day * (1.0 + float(ages.integral_to(t) @ m))
    return 1.0 - alone / mean


# ------------------------------------------------------------------------------- one catalogue
@dataclass(frozen=True)
class RealisedBudget:
    """A model's gain over the Poisson process with the catalogue's own rate, nats a target."""

    targets: int
    total: float
    time: float
    space: float


def realised_budget(table: ScoreTable, *, area_km2: float) -> RealisedBudget:
    """What one scored window shows. A sample of the budget, not the budget: its mean over
    catalogues of the model's own law is the budget, if the parameters are the true ones."""
    n = table.n_targets
    if n == 0:
        msg = "a catalogue without targets shows no gain"
        raise ValueError(msg)
    # The Poisson process is thinned by the same levels. An even background is exposed to the
    # window's days at each level times the share of magnitudes let through.
    days = float(np.sum(table.windows[:, 1] - table.windows[:, 0]))
    background = float(np.sum(table.background_exposure_by_level))
    exposed = days * float(np.sum(table.background_part())) / background
    log_rate = math.log(n / exposed)
    q = table.log_thinning()
    poisson = float(np.sum(q)) + n * log_rate - n
    time = (table.temporal() - poisson) / n
    space = table.spatial() / n + math.log(area_km2)
    return RealisedBudget(targets=n, total=time + space, time=time, space=space)


def rank_among(value: float, synthetics: Sequence[float]) -> int:
    """How many of the model's own synthetics score at least as high as the data: 0 flags
    over-performance, at a level of ``1 / (len(synthetics) + 1)`` if the parameters are true."""
    return int(np.sum(np.asarray(synthetics, dtype=np.float64) >= value))


__all__ = [
    "BranchingError",
    "Budget",
    "Meshes",
    "RealisedBudget",
    "rank_among",
    "realised_budget",
    "share_with_a_recent_event",
    "space_time_budget",
    "temporal_budget",
    "two_state_magnitude_part",
]
