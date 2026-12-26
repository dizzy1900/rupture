"""How much of a fitted branching ratio rests on the taper time, which the data do not fix.

The branching ratio integrates the time kernel to infinity. The kernel is a power law cut by
``exp(-t / tau)``, and where the fitted power is close to or below zero the integral is set by
``tau``. :func:`offspring_within` stops the integral at a stated horizon instead.

:class:`WindowLikelihood` is the likelihood of ADR-0046, the one stored as
``FitResult.log_likelihood``, as a function of the parameters. The package does not maximise it.
Its optimisation step counts each source's offspring inside the fit window but normalises their
delays over infinite time (``etas.inversion.neg_log_likelihood``), so a long ``tau`` pays for
offspring that fall after the window ends. :meth:`WindowLikelihood.profile` holds ``tau`` and
maximises over the rest, which shows what the events themselves say about it.

This is a diagnostic. No fit, forecast or default uses it.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any

import numpy as np
import numpy.typing as npt
from etas import inversion as etas_inversion
from scipy.optimize import minimize

from rupture.adapters.forecasting.etas_mizrahi import ETAS_RANGES, THETA_KEYS
from rupture.adapters.forecasting.etas_repaired import RecipeETAS
from rupture.adapters.forecasting.leakage import assert_all_before
from rupture.domain import Catalog, Region

FloatArray = npt.NDArray[np.float64]

YEAR_DAYS = 365.25
_TAU = THETA_KEYS.index("log10_tau")


def offspring_within(parameters: Mapping[str, float], days: float) -> float | None:
    """Mean direct offspring per event arriving within ``days``, magnitudes averaged over G-R.

    With ``days`` infinite this is the branching ratio. ``None`` where the average over
    magnitudes does not exist (productivity exponent at or above beta).
    """
    p = parameters
    alpha = p["a"] - p["rho"] * p["gamma"]
    if alpha >= p["beta"]:
        return None
    c, tau, omega = 10.0 ** p["log10_c"], 10.0 ** p["log10_tau"], p["omega"]
    arrived = float(etas_inversion.upper_gamma_ext(-omega, c / tau))
    if math.isfinite(days):
        arrived -= float(etas_inversion.upper_gamma_ext(-omega, (days + c) / tau))
    in_time = tau**-omega * math.exp(c / tau) * arrived
    in_space = math.pi / p["rho"] * 10.0 ** (-p["rho"] * p["log10_d"])
    productivity = 10.0 ** p["log10_k0"] * p["beta"] / (p["beta"] - alpha)
    return float(productivity * in_space * in_time)


class WindowLikelihood:
    """Log-likelihood of a fit's own primary window, at any parameter vector."""

    def __init__(self, model: RecipeETAS, catalog: Catalog, region: Region) -> None:
        fit = model.fit_result
        if fit is None:
            msg = "the model has no fit loaded"
            raise RuntimeError(msg)
        training = model.training_slice(catalog, region, fit.fit_cutoff, fit.mc)
        assert_all_before(training, fit.fit_cutoff, what="likelihood profile")
        if training.event_hash() != fit.training_catalog_hash:
            msg = "the catalogue does not reproduce the fit's training slice"
            raise ValueError(msg)
        metadata = model._metadata(
            training,
            region,
            fit.mc,
            auxiliary_start=datetime.fromisoformat(fit.diagnostics["auxiliary_start"]),
            timewindow_start=datetime.fromisoformat(fit.diagnostics["timewindow_start"]),
            timewindow_end=fit.fit_cutoff,
            name=f"{region.id}:taper",
        )
        self.stored = np.array([fit.parameters[k] for k in THETA_KEYS])
        self.beta = float(fit.parameters["beta"])
        metadata["beta"] = self.beta
        metadata["theta_0"] = {**{k: fit.parameters[k] for k in THETA_KEYS}, "log10_iota": None}
        calc = etas_inversion.ETASParameterCalculation(metadata)
        calc.prepare()
        self._m_low = calc.m_ref - calc.delta_m / 2.0
        pairs, targets, sources, _, _ = calc.expectation_step(
            self._package_theta(self.stored), self._m_low
        )
        self._pairs: list[Any] = [
            pairs[name].to_numpy(dtype=np.float64)
            for name in ("time_distance", "spatial_distance_squared", "source_magnitude")
        ]
        self._n_targets = len(targets)
        self._target_of = targets.index.get_indexer(pairs.index.get_level_values("target_id"))
        self._sources = [
            sources[name].to_numpy(dtype=np.float64)
            for name in (
                "source_magnitude",
                "pos_source_to_start_time_distance",
                "source_to_end_time_distance",
            )
        ]
        self._exposure = float(calc.area) * float(calc.timewindow_length)

    @staticmethod
    def _package_theta(theta: FloatArray) -> Any:
        return np.array([theta[0], None, *theta[1:]])

    def __call__(self, theta: FloatArray) -> float:
        full = self._package_theta(theta)
        mu = 10.0 ** float(theta[0])
        rate = etas_inversion.triggering_kernel([*self._pairs, None], [full, self._m_low])
        intensity = mu + np.bincount(self._target_of, weights=rate, minlength=self._n_targets)
        expected = etas_inversion.expected_aftershocks(self._sources, [theta[1:], self._m_low])
        return float(np.log(intensity).sum() - mu * self._exposure - np.sum(expected))

    def maximise(
        self, start: FloatArray | None = None, log10_tau: float | None = None
    ) -> tuple[FloatArray, float]:
        """The best parameters from ``start``, with the taper held if ``log10_tau`` is given."""
        x0 = np.array(self.stored if start is None else start, dtype=np.float64)
        bounds = [ETAS_RANGES[k] for k in THETA_KEYS]
        if log10_tau is not None:
            x0[_TAU] = log10_tau
            bounds[_TAU] = (log10_tau, log10_tau)

        def cost(theta: FloatArray) -> float:
            value = self(theta)
            return -value if math.isfinite(value) else 1e300

        found = minimize(
            cost,
            x0,
            bounds=bounds,
            method="L-BFGS-B",
            options={"maxiter": 5000, "maxfun": 200_000, "ftol": 1e-13, "gtol": 1e-8},
        )
        return np.asarray(found.x, dtype=np.float64), -float(found.fun)

    def describe(self, theta: FloatArray, log_likelihood: float) -> dict[str, float | None]:
        p = {**dict(zip(THETA_KEYS, map(float, theta), strict=True)), "beta": self.beta}
        return {
            "log10_tau": p["log10_tau"],
            "log_likelihood": log_likelihood,
            "offspring_within_1_year": offspring_within(p, YEAR_DAYS),
            "offspring_within_10_years": offspring_within(p, 10 * YEAR_DAYS),
            "branching_ratio": offspring_within(p, math.inf),
        }

    def profile(self, grid: Sequence[float]) -> dict[str, Any]:
        """The stored point, the free maximum and the maximum at each ``log10_tau`` in ``grid``."""
        free, best = self.maximise()
        return {
            "stored": self.describe(self.stored, self(self.stored)),
            "maximum": self.describe(free, best),
            "profile": [self.describe(*self.maximise(log10_tau=value)) for value in grid],
        }
