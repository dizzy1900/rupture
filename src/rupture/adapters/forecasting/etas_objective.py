"""Two steps of the ``etas`` package, computed on arrays instead of a table of every pair.

:func:`optimise` is the EM optimisation step, with the objective, optimiser, bounds, tolerance and
starting point of ``ETASParameterCalculation.optimize_parameters``. The package recomputes five
elementary functions over every source-target pair on each call. Written out, the pair sum needs
two of them, one depending only on ``c`` and one only on ``(d, gamma)``, so most calls inside a
finite-difference gradient need neither.

The value differs from the package's only in the order of floating-point additions. That is
enough to change the last digits of a fit and so its hash, which is why nothing published uses
this and the published recipe is always refitted with the package's own step (ADR-0084 reports
the largest parameter difference between the two). Only what this repository fits is supported: a
homogeneous background, no free productivity, no fixed parameters.

:func:`background_probabilities` is the expectation step's chance that each target is a background
event, which is all that issuing a forecast from a stored fit takes from that step. The package
builds a table with one row per source and target first, and that table is most of the cost of an
issuance.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import numpy.typing as npt
from etas import inversion as etas_inversion
from scipy.optimize import minimize

FloatArray = npt.NDArray[np.float64]


class PairObjective:
    """``etas.inversion.neg_log_likelihood`` at fixed responsibilities."""

    def __init__(self, pij: Any, source_events: Any, m_low: float) -> None:
        weight = (pij["Pij"] * pij["zeta_plus_1"]).to_numpy(dtype=np.float64)
        used = weight > 0.0
        self._weight = weight[used]
        self._time = pij["time_distance"].to_numpy(dtype=np.float64)[used]
        self._square = pij["spatial_distance_squared"].to_numpy(dtype=np.float64)[used]
        above = pij["source_magnitude"].to_numpy(dtype=np.float64)[used] - m_low
        # magnitudes are binned, so exp(gamma m) is needed for a few dozen values, not every pair
        self._levels, self._level_of = np.unique(above, return_inverse=True)
        self._total = float(self._weight.sum())
        self._weighted_magnitude = float(self._weight @ above)
        self._weighted_time = float(self._weight @ self._time)
        self._sources = [
            source_events[name].to_numpy(dtype=np.float64)
            for name in (
                "source_magnitude",
                "pos_source_to_start_time_distance",
                "source_to_end_time_distance",
            )
        ]
        self._offspring = source_events["l_hat"].to_numpy(dtype=np.float64)
        self._m_low = m_low
        self._time_sums: dict[float, float] = {}
        self._space_sums: dict[tuple[float, float], float] = {}

    def _log_time(self, c: float) -> float:
        if c not in self._time_sums:
            self._time_sums[c] = float(self._weight @ np.log(self._time + c))
        return self._time_sums[c]

    def _log_space(self, d: float, gamma: float) -> float:
        key = (d, gamma)
        if key not in self._space_sums:
            reach = d * np.exp(gamma * self._levels)
            self._space_sums[key] = float(
                self._weight @ np.log(self._square + reach[self._level_of])
            )
        return self._space_sums[key]

    def __call__(self, theta: FloatArray) -> float:
        _k0, _a, log10_c, omega, log10_tau, log10_d, gamma, rho = theta
        c, tau, d = 10.0**log10_c, 10.0**log10_tau, 10.0**log10_d
        expected = etas_inversion.expected_aftershocks(self._sources, [theta, self._m_low])
        aftershocks = float(np.sum(etas_inversion.ll_aftershock_term(self._offspring, expected)))
        constant = (
            omega * np.log(tau)
            - np.log(etas_inversion.upper_gamma_ext(-omega, c / tau))
            + np.log(rho)
            + rho * np.log(d)
            - np.log(np.pi)
        )
        pairs = (
            self._total * constant
            + rho * gamma * self._weighted_magnitude
            - (1.0 + rho) * self._log_space(d, gamma)
            - (1.0 + omega) * self._log_time(c)
            - (self._weighted_time + c * self._total) / tau
        )
        return -float(aftershocks + pairs)


def optimise(calc: Any, theta: Any) -> Any:
    """One M-step from ``theta``, as ``calc.optimize_parameters(theta)`` would take it."""
    if calc.free_productivity or calc.free_background or calc.bg_term is not None:
        msg = "only the homogeneous-background ETAS this repository fits is supported"
        raise ValueError(msg)
    if calc.fixed_parameters:
        msg = "fixed parameters are not supported"
        raise ValueError(msg)
    m_low = calc.m_ref - calc.delta_m / 2.0
    result = minimize(
        PairObjective(calc.pij, calc.source_events, m_low),
        x0=theta[2:],
        bounds=etas_inversion.RANGES[2:],
        tol=1e-12,
    )
    mu = calc.n_hat / (calc.area * calc.timewindow_length)
    return np.array([np.log10(mu), None, *result.x])


def background_probabilities(
    events: Any, is_target: npt.NDArray[np.bool_], theta: Any, m_low: float, reach_multiple: float
) -> FloatArray:
    """``mu / lambda`` at each target, from ``events`` in time order.

    ``theta`` is the package's parameter array. Completeness is constant, so both of the
    package's completeness factors are 1. Pairs farther apart than ``reach_multiple`` subsurface
    rupture lengths are dropped, as the package drops them.
    """
    days = events["time"].to_numpy(dtype="datetime64[ns]").astype(np.int64) / 86_400e9
    lat = np.radians(events["latitude"].to_numpy(dtype=np.float64))
    lon = np.radians(events["longitude"].to_numpy(dtype=np.float64))
    magnitude = events["magnitude"].to_numpy(dtype=np.float64)
    reach = etas_inversion.coppersmith(magnitude, 4)["SSRL"] * reach_multiple
    triggered = np.zeros(int(is_target.sum()))
    t_days, t_lat, t_lon = days[is_target], lat[is_target], lon[is_target]
    for j in range(days.size):
        first = int(np.searchsorted(t_days, days[j], side="right"))
        if first == t_days.size:
            break
        square = np.square(etas_inversion.haversine(lat[j], t_lat[first:], lon[j], t_lon[first:]))
        rate = etas_inversion.triggering_kernel(
            [t_days[first:] - days[j], square, magnitude[j], None], [theta, m_low]
        )
        triggered[first:] += np.where(square <= reach[j] ** 2, rate, 0.0)
    mu = 10.0 ** float(theta[0])
    return np.asarray(mu / (mu + triggered), dtype=np.float64)
