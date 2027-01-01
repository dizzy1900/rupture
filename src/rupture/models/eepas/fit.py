"""Maximum-likelihood fits of the models in :mod:`rupture.models.eepas.rates`.

EEPAS is fitted the way its authors describe: the map first, then five numbers together by a
downhill simplex within the published ranges, with the rest fixed. The lagged ETAS is fitted to
all events above the input threshold by a gradient method. A fit is given the window it may use
and never sees an event at or after its end.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, fields, replace

import numpy as np
from scipy.optimize import minimize

from rupture.models.eepas.rates import (
    AREA,
    C_DAYS,
    GAMMA,
    LAG,
    M_INPUT,
    M_TARGET,
    REACH,
    Catalog,
    FloatArray,
    LaggedEtas,
    Ppe,
    Precursors,
    Q,
    Transient,
    near_kernel,
    omori_density,
    omori_share,
    pairs_all,
    pairs_near,
)

LOWER = (1.0, 1.0, 0.1, 0.2, 0.0)
UPPER = (1.5, 2.0, 10.0, 0.6, 1.0)
"""Published ranges of aM, aT, sigma_A and b_A; mu is a share."""

STARTS = ((1.25, 1.5, 3.0, 0.40, 0.3), (1.40, 1.2, 5.0, 0.35, 0.6))
_REFUSED = 1e12


@dataclass(frozen=True)
class Fitted[T]:
    model: T
    log_likelihood: float
    converged: bool


@dataclass(frozen=True)
class MagnitudeFit:
    """``beta`` of the targets, and ``beta_eep`` from the ratio of counts at both thresholds."""

    beta: float
    beta_eep: float


def fit_magnitudes(catalog: Catalog, end: float) -> MagnitudeFit:
    m = catalog.m[catalog.t < end]
    large = m[m >= M_TARGET]
    inputs = np.count_nonzero(m >= M_INPUT)
    return MagnitudeFit(
        beta=1.0 / float(np.mean(large - M_TARGET)),
        beta_eep=math.log(inputs / large.size) / (M_TARGET - M_INPUT),
    )


def _log_sum(rate: FloatArray) -> float:
    return float(np.log(rate).sum()) if np.all(rate > 0.0) else -math.inf


def fit_ppe(
    catalog: Catalog, start: float, end: float, *, beta: float, m_from: float = M_TARGET
) -> Fitted[Ppe]:
    """``a, d, s`` by a simplex in their logarithms."""
    sources = catalog.window(0.0, end, M_INPUT)
    targets = sources.window(start, end, M_TARGET)
    pairs = pairs_all(sources, targets, m_min=m_from)
    size = float(np.log(beta * np.exp(-beta * (targets.m - M_TARGET))).sum())

    def model(x: FloatArray) -> Ppe:
        return Ppe(a=math.exp(x[0]), d=math.exp(x[1]), s=math.exp(x[2]), m_from=m_from)

    def loss(x: FloatArray) -> float:
        if not (-14.0 < x[0] < 5.0 and 0.0 < x[1] < 7.0 and -45.0 < x[2] < -14.0):
            return _REFUSED
        ppe = model(x)
        value = _log_sum(ppe.place_rate(sources, pairs)) - ppe.count(sources, start, end)
        return -value if math.isfinite(value) else _REFUSED

    share = 0.1 * targets.t.size / max(1.0, float(np.count_nonzero(sources.m >= m_from)))
    first = np.array([math.log(0.4 if m_from == M_TARGET else 0.02), math.log(45.0), 0.0])
    first[2] = math.log(share / AREA)
    best = minimize(loss, first, method="Nelder-Mead", options={**_SIMPLEX, "xatol": 1e-3})
    return Fitted(model(best.x), size - float(best.fun), bool(best.success))


_SIMPLEX = {"xatol": 1e-4, "fatol": 1e-5, "maxiter": 1500, "maxfev": 1500}


@dataclass(frozen=True)
class TransientProblem:
    """What the EEPAS likelihood needs: the background at the targets and its expected count."""

    sources: Catalog
    targets: Catalog
    precursors: Precursors
    background: FloatArray
    background_count: float
    start: float
    end: float
    beta: float
    weights: FloatArray | None = None

    def model(self, x: tuple[float, ...] | FloatArray) -> Transient:
        mean = 1.0 if self.weights is None else float(self.weights.mean())
        a_m, a_t, sigma_a, b_a, mu = (float(v) for v in x)
        return Transient(a_m, a_t, sigma_a, b_a, mu, self.beta, self.weights, mean)

    def log_likelihood(self, model: Transient) -> float:
        rate = model.mu * self.background + model.density(
            self.sources, self.targets, self.precursors
        )
        count = model.mu * self.background_count + model.count(self.sources, self.start, self.end)
        return _log_sum(rate) - count


def fit_transient(problem: TransientProblem) -> Fitted[Transient]:
    """The published stage: ``aM, aT, sigma_A, b_A, mu`` together, from two starts."""
    low, high = np.asarray(LOWER), np.asarray(UPPER)
    # Pairs too far apart at the widest kernel the ranges allow add less than exp(-60) of a peak.
    every = problem.precursors
    near = every.r2 < 120.0 * UPPER[2] ** 2 * np.power(10.0, UPPER[3] * every.m)
    columns = {f.name: getattr(every, f.name)[near] for f in fields(every)}
    whole, problem = problem, replace(problem, precursors=Precursors(**columns))

    def loss(u: FloatArray) -> float:
        # the simplex moves in the unit cube; outside it the nearest point pays for its distance
        inside = np.clip(u, 0.0, 1.0)
        value = problem.log_likelihood(problem.model(low + inside * (high - low)))
        if not math.isfinite(value):
            return _REFUSED
        return -value + 100.0 * float(np.abs(u - inside).sum())

    rough = {**_SIMPLEX, "xatol": 2e-2, "fatol": 3e-2}
    found = [
        minimize(loss, (np.asarray(x) - low) / (high - low), method="Nelder-Mead", options=rough)
        for x in STARTS
    ]
    first = np.clip(min(found, key=lambda f: float(f.fun)).x, 0.0, 1.0)
    corners = np.vstack([first, first + np.diag(np.where(first > 0.5, -0.15, 0.15))])
    fine = {**_SIMPLEX, "xatol": 1e-3, "fatol": 1e-4, "initial_simplex": corners}
    best = minimize(loss, first, method="Nelder-Mead", options=fine)
    model = problem.model(low + np.clip(best.x, 0.0, 1.0) * (high - low))
    return Fitted(model, whole.log_likelihood(model), bool(best.success))


# --------------------------------------------------------------------------- the lagged ETAS
_ETAS_BOUNDS = (
    (-12.0, 3.0),  # ln A
    (math.log(3.0), math.log(400.0)),  # ln D
    (-60.0, -14.0),  # ln S
    (-12.0, 3.0),  # ln kappa
    (0.0, 3.0),  # alpha
    (math.log(0.005), math.log(2.0)),  # ln(p - 1)
    (math.log(2.0), math.log(200.0)),  # ln z0
)


def _kernel_slope(r2: FloatArray, z: FloatArray | float) -> FloatArray:
    """d ln(near_kernel) / d ln z."""
    x, y = r2 / np.square(z), REACH**2 / np.square(z)
    lost = np.power(1.0 + y, 1.0 - Q)
    norm = 2.0 * y * (1.0 - Q) * np.power(1.0 + y, -Q) / (1.0 - lost)
    return np.asarray(-2.0 + 2.0 * Q * x / (1.0 + x) - norm)


def etas_objective(
    catalog: Catalog, start: float, end: float, *, trigger: bool
) -> Callable[[FloatArray], tuple[float, FloatArray]]:
    """Minus the log likelihood of times and places above ``M_INPUT``, with its gradient."""
    sources = catalog.window(0.0, end, M_INPUT)
    targets = sources.window(start, end, M_INPUT)
    pairs = pairs_near(sources, targets)
    excess = sources.m[pairs.source] - M_INPUT
    past = np.searchsorted(sources.t, targets.t - LAG, side="left").astype(np.float64)
    use = sources.t < end - LAG
    t, all_excess = sources.t[use], sources.m[use] - M_INPUT
    elapsed = float(np.log(end / np.maximum(start, t + LAG)).sum())
    first, last = np.maximum(start - t, LAG), end - t

    def value(x: FloatArray) -> tuple[float, FloatArray]:
        a, d, s = np.exp(x[:3])
        near = near_kernel(pairs.r2, float(d))
        by_a = a * pairs.total(near) / targets.t
        by_s = s * past / targets.t
        rate = by_a + by_s
        by_d = a * pairs.total(near * _kernel_slope(pairs.r2, float(d))) / targets.t
        columns = [by_a, by_d, by_s]
        count = (a + AREA * s) * elapsed
        slopes = [a * elapsed, 0.0, AREA * s * elapsed]
        if trigger:
            kappa, alpha, tail = math.exp(x[3]), float(x[4]), math.exp(x[5])
            p, z = 1.0 + tail, math.exp(x[6]) * np.exp(GAMMA * excess)
            each = (
                kappa
                * np.exp(alpha * excess)
                * omori_density(pairs.age, p)
                * near_kernel(pairs.r2, z)
            )
            total = pairs.total(each)
            rate = rate + total
            columns += [
                total,
                pairs.total(each * excess),
                pairs.total(each * (1.0 - tail * np.log1p(pairs.age / C_DAYS))),
                pairs.total(each * _kernel_slope(pairs.r2, z)),
            ]
            mass = kappa * np.exp(alpha * all_excess)
            late = omori_share(last, p) - omori_share(first, p)
            log_last, log_first = np.log1p(last / C_DAYS), np.log1p(first / C_DAYS)
            turn = tail * (
                np.exp(-tail * log_last) * log_last - np.exp(-tail * log_first) * log_first
            )
            count += float(mass @ late)
            slopes += [
                float(mass @ late),
                float((mass * all_excess) @ late),
                float(mass @ turn),
                0.0,
            ]
        if not np.all(rate > 0.0):
            return _REFUSED, np.zeros_like(x)
        gradient = np.asarray([float((c / rate).sum()) for c in columns]) - np.asarray(slopes)
        return count - float(np.log(rate).sum()), -gradient

    return value


def fit_etas(
    catalog: Catalog, start: float, end: float, *, static: LaggedEtas | None = None
) -> Fitted[LaggedEtas]:
    """The static map alone, or, given one to start from, the map and the triggering together."""
    trigger = static is not None
    value = etas_objective(catalog, start, end, trigger=trigger)
    if static is None:
        starts = [np.array([math.log(0.8), math.log(30.0), math.log(0.1 / AREA)])]
    else:
        base = [math.log(static.a), math.log(static.d), math.log(static.s)]
        starts = [
            np.array([*base, math.log(kappa), alpha, math.log(tail), math.log(20.0)])
            for kappa, alpha, tail in ((0.1, 1.0, 0.2), (0.5, 1.5, 0.06))
        ]
    bounds = _ETAS_BOUNDS if trigger else _ETAS_BOUNDS[:3]
    low = np.asarray([b[0] for b in bounds])
    high = np.asarray([b[1] for b in bounds])
    found = [
        minimize(
            value,
            np.clip(x, low, high),
            jac=True,
            method="L-BFGS-B",
            bounds=bounds,
            options={"maxiter": 400, "ftol": 1e-10, "gtol": 1e-4},
        )
        for x in starts
    ]
    best = min(found, key=lambda f: float(f.fun))
    x = best.x
    model = LaggedEtas(*(float(v) for v in np.exp(x[:3])))
    if trigger:
        model = LaggedEtas(
            model.a,
            model.d,
            model.s,
            kappa=math.exp(x[3]),
            alpha=float(x[4]),
            p=1.0 + math.exp(x[5]),
            z0=math.exp(x[6]),
        )
    return Fitted(model, -float(best.fun), bool(best.success))


def above_target(beta_eep: float) -> float:
    """Share of events above ``M_INPUT`` that are above ``M_TARGET``, by Gutenberg-Richter."""
    return math.exp(-beta_eep * (M_TARGET - M_INPUT))


def fit_mixture(
    rates: tuple[FloatArray, FloatArray], counts: tuple[float, float]
) -> tuple[float, float]:
    """Factors ``u, v >= 0`` that maximise the likelihood of ``u rates[0] + v rates[1]``.

    The likelihood is concave, and the expectation-maximisation steps used here climb it.
    """
    n = rates[0].size
    u, v = 0.5 * n / counts[0], 0.5 * n / counts[1]
    for _ in range(2000):
        share = u * rates[0] / (u * rates[0] + v * rates[1])
        new = float(share.sum()) / counts[0], float((1.0 - share).sum()) / counts[1]
        done = abs(new[0] - u) * counts[0] < 1e-6 * n
        u, v = new
        if done:
            break
    return u, v
