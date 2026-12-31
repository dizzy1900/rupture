"""ETAS and ETAS-I with one declared maximum magnitude, in the fit and in the forecast (ADR-0093).

``MizrahiETAS(m_max=...)`` bounds the *forecast* only: its parameters are fitted as if magnitudes
had no upper limit, and its ETAS-I refuses a maximum. :class:`BoundedETAS` declares the maximum once
and uses it everywhere the package assumes an unbounded law. Magnitudes above ``m0 = m_ref -
delta_m / 2`` are exponential with rate ``beta`` and stop at ``X = m_max + delta_m / 2 - m0``. Four
things change, and all come from one function, :func:`completeness_factor`, or from the same law:

* the **source** weight ``xi + 1`` (expectation step, and issuance): all triggering over the
  triggering of events that reach ``Mc(t)``;
* the **target** weight ``zeta + 1`` (expectation step, hence ``mu``, the aftershock counts and the
  background map): one over the probability that an event reaches ``Mc(t)``;
* ``beta``: :func:`bounded_beta`, maximum likelihood for binned magnitudes cut at both ends;
* the **branching ratio**, which now exists for every ``alpha``. ``alpha >= beta`` is not refused.

The maximisation step has no magnitude law in it and stays the package's. For plain ETAS both
weights are 1, so only ``beta`` and what follows from it move; the other nine parameters are those
of the unbounded fit.

**The package is not patched.** It offers no argument for either weight: its expectation step calls
two module functions by name. :class:`BoundedCalculation` subclasses the package's calculation and
replaces that one method. With the package's own weights it returns the package's numbers bit for
bit, which a test checks.

These are models of their own: ``etas-mizrahi-bounded`` and ``etas-i-mizrahi-bounded``, with the
maximum in ``model_version``, in the fit's diagnostics and in the grid's ``id``. A fit made with one
maximum is refused by a model with another. Nothing here chooses a maximum.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from datetime import datetime, timedelta
from typing import Any

import numpy as np
import numpy.typing as npt
from etas import inversion as etas_inversion
from scipy.optimize import brentq

from rupture.adapters.forecasting.etas_expected import ExpectedRateError, TriggeringLaw
from rupture.adapters.forecasting.etas_mizrahi import (
    MC_TOLERANCE,
    MODEL_ID_BOUNDED,
    MODEL_ID_INCOMPLETE_BOUNDED,
    CalculatedCounts,
    MizrahiETAS,
)
from rupture.adapters.forecasting.grid import Lattice
from rupture.domain import Catalog, FitResult, ForecastCalculation, ForecastGrid, Region

FloatArray = npt.NDArray[np.float64]


def completeness_factor(rate: float, above_ref: npt.ArrayLike, span: float) -> FloatArray:
    """``int_0^X e^{-rate x} dx / int_D^X e^{-rate x} dx``, for ``D = above_ref`` and ``X = span``.

    With ``rate = beta - alpha`` it is the ETAS-I source weight ``xi + 1``; with ``rate = beta`` the
    target weight ``zeta + 1``. The same ratio holds for continuous magnitudes and for whole bins.
    It is finite for every ``rate``: ``X / (X - D)`` at zero, and between 1 and that below zero,
    where the largest events do most of the triggering and are recorded. As ``X`` grows it tends to
    ``e^{rate D}`` for a positive rate, which is the package's factor.
    """
    above = np.asarray(above_ref, dtype=np.float64)
    if not np.all((above > -MC_TOLERANCE) & (above < span - MC_TOLERANCE)):
        msg = f"completeness must lie between the reference magnitude and the maximum ({span=})"
        raise ValueError(msg)
    if rate == 0.0:
        return np.asarray(span / (span - above), dtype=np.float64)
    whole, reached = math.expm1(-rate * span), np.expm1(-rate * (span - above))
    weight = np.exp(rate * above) * whole / reached
    # Nothing is missed at the reference magnitude: exactly 1, whatever two ``expm1`` round to.
    # On some processors the scalar and the vector one differ in the last bit.
    return np.asarray(np.where(above == 0.0, 1.0, weight), dtype=np.float64)


def bounded_beta(steps: npt.ArrayLike, bins: npt.ArrayLike, delta_m: float) -> float:
    """Maximum-likelihood ``beta`` of binned magnitudes between each one's ``Mc`` and the maximum.

    ``steps`` counts bins above the event's own completeness bin and ``bins`` how many bins its
    range holds. The mean of ``steps`` is matched to its expectation, averaged over the events.
    With no maximum the solution is the package's (Tinti & Mulargia, 1987).
    """
    k, n = np.asarray(steps, dtype=np.float64), np.asarray(bins, dtype=np.float64)
    if k.size == 0 or np.any(k < 0.0) or np.any(k > n - 1.0):
        msg = "every magnitude must lie between its completeness and the declared maximum"
        raise ValueError(msg)
    mean = float(k.mean())
    if not 0.0 < mean < float(np.mean((n - 1.0) / 2.0)):
        msg = (
            "no positive beta fits these magnitudes under the declared maximum: they are all in "
            "their lowest bin, or spread as evenly as if every size were equally common"
        )
        raise ValueError(msg)

    def excess(x: float) -> float:
        # n / (e^{nx} - 1), written so that a long range does not overflow
        cut = n * np.exp(-n * x) / -np.expm1(-n * x)
        return 1.0 / math.expm1(x) - float(cut.mean()) - mean

    upper = math.log1p(1.0 / mean)  # the unbounded solution; a maximum can only lower beta
    lower = 1e-6
    if excess(upper) >= 0.0:  # the maximum is too far away to matter in floating point
        return upper / delta_m
    if excess(lower) <= 0.0:
        msg = "beta is zero to within rounding under the declared maximum"
        raise ValueError(msg)
    return float(brentq(excess, lower, upper, xtol=1e-15, rtol=1e-14)) / delta_m


class BoundedCalculation(etas_inversion.ETASParameterCalculation):  # type: ignore[misc]
    """The package's inversion with the two completeness weights and ``beta`` of a bounded law."""

    def __init__(self, metadata: dict[str, Any], *, m_max: float) -> None:
        super().__init__(metadata)
        if self.free_background or self.free_productivity or self.bg_term is not None:
            msg = "only the homogeneous-background ETAS this repository fits has a bounded form"
            raise ValueError(msg)
        self.m_max = m_max
        self._beta_given = isinstance(metadata.get("beta"), float)

    @property
    def span(self) -> float:
        """``X``: the declared maximum's upper edge above the lower edge of the reference bin."""
        return float(self.m_max) - float(self.m_ref) + float(self.delta_m)

    def prepare(self) -> None:
        super().prepare()
        if not self._beta_given:
            targets = self.target_events
            width = float(self.delta_m)
            level = targets["mc_current"].to_numpy(dtype=np.float64)
            steps = np.rint((targets["magnitude"].to_numpy(dtype=np.float64) - level) / width)
            bins = np.rint((self.m_max - level) / width) + 1.0
            self.beta = bounded_beta(steps, bins, width)

    def source_factor(self, theta: npt.ArrayLike, above_ref: npt.ArrayLike) -> FloatArray:
        """``xi + 1`` at a parameter vector in the package's order."""
        t = etas_inversion.parameter_array2dict(theta)
        alpha = float(t["a"]) - float(t["rho"]) * float(t["gamma"])
        return completeness_factor(float(self.beta) - alpha, above_ref, self.span)

    def target_factor(self, above_ref: npt.ArrayLike) -> FloatArray:
        """``zeta + 1``: how many events each recorded target stands for."""
        return completeness_factor(float(self.beta), above_ref, self.span)

    def expectation_step(self, theta: Any, mc_min: float) -> tuple[Any, ...]:
        """The package's expectation step for a homogeneous background, with this law's weights."""
        mu = np.power(10, theta[0])
        pairs = self.distances.copy()
        pairs["gij"] = etas_inversion.triggering_kernel(
            [
                pairs["time_distance"],
                pairs["spatial_distance_squared"],
                pairs["source_magnitude"],
                None,
            ],
            [theta, mc_min],
        )
        pairs["xi_plus_1"] = self.source_factor(theta, pairs["source_completeness_above_ref"])
        pairs["zeta_plus_1"] = self.target_factor(pairs["target_completeness_above_ref"])
        targets = self.target_events.copy()
        targets["mu"] = mu
        pairs["tot_rates"] = 0
        pairs["tot_rates"] = (
            pairs["tot_rates"]
            .add((pairs["gij"] * pairs["xi_plus_1"]).groupby(level=1).sum())
            .add(targets["mu"])
        )
        pairs["Pij"] = pairs["gij"].div(pairs["tot_rates"])
        rates = pairs.groupby(level=1).first()["tot_rates"].reindex(targets.index)
        rates = rates.fillna(targets["mu"])

        targets["P_triggered"] = 0
        targets["P_triggered"] = (
            targets["P_triggered"].add(pairs["Pij"].groupby(level=1).sum()).fillna(0)
        )
        targets["P_background"] = targets["mu"].div(rates)
        targets["zeta_plus_1"] = self.target_factor(targets["mc_current_above_ref"])
        n_hat = (targets["P_background"] * targets["zeta_plus_1"]).sum()

        sources = self.source_events.copy()
        sources["l_hat"] = (pairs["Pij"] * pairs["zeta_plus_1"]).groupby(level=0).sum()
        sources["l_hat"] = sources["l_hat"].fillna(0)
        return pairs, targets, sources, n_hat, 0


class BoundedETAS(MizrahiETAS):
    """Plain ETAS, or ETAS-I with ``incompleteness``, under one declared maximum magnitude.

    ``m_max`` is a bin centre and must lie on the catalogue's magnitude grid. An event above it, in
    the training catalogue or in the history of a forecast, contradicts the declaration and is
    refused. Every other argument is :class:`MizrahiETAS`'s.
    """

    def __init__(self, *, m_max: float, **settings: Any) -> None:
        if not math.isfinite(m_max):
            msg = f"a declared maximum magnitude must be a finite number, got {m_max}"
            raise ValueError(msg)
        super().__init__(m_max=float(m_max), **settings)
        plain = self.incompleteness is None
        self.model_id = MODEL_ID_BOUNDED if plain else MODEL_ID_INCOMPLETE_BOUNDED
        self.model_version = f"{type(self).model_version}+{self.tag}"

    @property
    def maximum(self) -> float:
        if self.m_max is None:
            msg = "the declared maximum magnitude was removed from this model"
            raise ValueError(msg)
        return self.m_max

    @property
    def tag(self) -> str:
        return f"mmax{self.maximum!r}"

    # ------------------------------------------------------------------ fit and state
    def load_fit(self, fit: FitResult, region: Region) -> None:
        if fit.model_id == self.model_id:  # the parent refuses any other id
            self._refuse_other_maximum(fit)
        super().load_fit(fit, region)

    def _require_fit(self) -> tuple[FitResult, Region, Lattice]:
        held = super()._require_fit()
        self._refuse_other_maximum(held[0])  # again: ``m_max`` is an ordinary attribute
        return held

    def _refuse_other_maximum(self, fit: FitResult) -> None:
        fitted = fit.diagnostics.get("maximum_magnitude")
        tagged = fit.model_version.endswith(f"+{self.tag}")
        if fitted != self.maximum or not tagged:
            msg = (
                f"the fit ({fit.model_id}, {fit.model_version}) was made with maximum magnitude "
                f"{fitted}, this model declares {self.maximum}; both must use the same one"
            )
            raise ValueError(msg)

    def _calculation(self, metadata: dict[str, Any]) -> Any:
        return BoundedCalculation(metadata, m_max=self.maximum)

    def _metadata(
        self, catalog: Catalog, region: Region, mc: float, **window: Any
    ) -> dict[str, Any]:
        """The package's inputs, after checking the catalogue against the declared maximum."""
        largest, width = self.maximum, region.magnitude_bin_width
        above = (largest - mc) / width
        if above < 1.0 - MC_TOLERANCE or abs(above - round(above)) > MC_TOLERANCE:
            msg = (
                f"maximum magnitude {largest} must lie a whole number of {width} bins above "
                f"the reference magnitude {mc}"
            )
            raise ValueError(msg)
        over = [e.id for e in catalog.events if e.mw is not None and e.mw >= largest + width / 2]
        if over:
            msg = (
                f"{len(over)} event(s) lie above the declared maximum magnitude {largest}, which "
                f"the catalogue therefore contradicts: {', '.join(over[:3])}"
            )
            raise ValueError(msg)
        return super()._metadata(catalog, region, mc, **window)

    def _undefined_correction(self, calc: Any) -> str | None:
        return None  # with a maximum the weights exist for every alpha

    def _law_diagnostics(self, calc: Any, parameters: Mapping[str, float]) -> dict[str, Any]:
        out: dict[str, Any] = {"maximum_magnitude": self.maximum}
        try:
            law = TriggeringLaw.from_fit(
                parameters, m_ref=float(calc.m_ref), delta_m=float(calc.delta_m), m_max=self.maximum
            )
        except ExpectedRateError as exc:
            return out | {
                "branching_ratio": None,
                "branching_ratio_note": f"branching ratio undefined: {exc}",
            }
        theta = etas_inversion.parameter_dict2array(calc.theta)
        weights = calc.source_factor(theta, calc.source_events["source_completeness_above_ref"])
        return out | {
            "branching_ratio": law.branching_ratio,
            "branching_ratio_note": "direct aftershocks per event under the declared maximum",
            "alpha_at_or_above_beta": law.alpha >= law.beta,
            "largest_source_weight": float(weights.max()),
            "largest_target_weight": float(calc.target_events["zeta_plus_1"].max()),
        }

    def _responsibility(self, calc: Any, sources: Any) -> FloatArray | int:
        if self.incompleteness is None:
            return 1
        theta = etas_inversion.parameter_dict2array(calc.theta)
        out: FloatArray = calc.source_factor(theta, sources["source_completeness_above_ref"])
        return out

    # ------------------------------------------------------------------ forecast
    def _issue(
        self,
        history: Catalog,
        issue_time: datetime,
        horizon: timedelta,
        *,
        n_simulations: int = 100,
        seed: int | None = None,
        superpose: int = 1,
        calculated: CalculatedCounts | None = None,
    ) -> tuple[ForecastGrid, ForecastCalculation | None]:
        """As for :class:`MizrahiETAS`; the grid's ``id`` and notes name the maximum."""
        grid, record = super()._issue(
            history,
            issue_time,
            horizon,
            n_simulations=n_simulations,
            seed=seed,
            superpose=superpose,
            calculated=calculated,
        )
        law = f"; maximum magnitude {self.maximum} in the fit and in the forecast (ADR-0093)"
        named = {"id": f"{grid.id}-{self.tag}", "notes": f"{grid.notes}{law}"}
        return grid.model_copy(update=named), record


__all__ = ["BoundedCalculation", "BoundedETAS", "bounded_beta", "completeness_factor"]
