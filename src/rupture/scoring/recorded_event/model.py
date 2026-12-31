"""Which recorded rows a model uses as sources, and what each one stands for.

Every model scored here has the same form::

    Lambda_M(t, x) = mu0 + sum over its sources j with t_j < t of
                           omega_j * kappa_j * h(t - t_j) * s_j(|x - x_j|)

and differs only in the source set and the weight ``omega_j``:

``E0`` plain ETAS
    Every recorded row is a source at weight 1. It takes the catalogue as complete.
``E1`` recorded-event ETAS-I
    Only rows at or above the curve are sources, each at ``w_l = A_0(alpha) / A_l(alpha)`` for the
    level ``l`` it was judged by: the expected productivity of an event of any magnitude over
    that carried by the magnitudes the domain admits at that level.
``E1s`` soft recorded-event ETAS-I (**secondary**)
    Every recorded row is a source, at ``W(t_j) = A_0(alpha) / sum_k p_k * pi_k(t_j) *
    exp(alpha * k * delta_m)``, where ``pi_k(t)`` is the probability, under a soft detection law,
    that an event in bin ``k`` at ``t`` is recorded. It keeps the rows E1 discards. With a hard
    law, ``pi_k = 1{k >= l}``, it is E1 exactly.
``E2`` strengthened recorded-event ETAS-I
    E1 with its weight raised to a power ``eta`` and, in place of the constant ``mu0``, a background
    that partly follows a map of training events (:mod:`.background`, ADR-0092).

**Why one weight per instant and not one per magnitude.** ``pi_k(t)`` depends only on rows
recorded strictly before ``t`` and magnitudes are independent of the past, so for an event at
``t`` of unknown magnitude::

    E[ 1{recorded} * W(t) * kappa_k ] = W(t) * sum_k p_k * pi_k(t) * kappa_k = sum_k p_k * kappa_k

The other unbiased choice, ``1 / pi_k`` per recorded row, is undefined in the hard limit where
``pi_k`` is zero below the curve and one above it, and there it would compensate for nothing.
Requiring the soft model to reduce to E1 selects ``W``.

**What the weight does not do.** It matches the expected *number* of direct aftershocks. The
spatial kernel also widens with magnitude, and the recorded rows are larger on average than the
events they stand for, so the weighted sum is not unbiased for the spatial density. That is true
of E1 and E1s alike.

``weight_exponent`` raises the weight to a power (1 is the model as derived, 0 switches it off);
``weight_clip`` caps it. Both exist for sensitivity runs and negative controls. E2 is the one model
of record that uses the first; none uses the second.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum

import numpy as np
import numpy.typing as npt
from scipy.special import ndtr

from rupture.domain.fixed_blocks import in_fixed_blocks
from rupture.domain.recorded_events import BinnedMagnitudeLaw, CompletenessCurve
from rupture.scoring.recorded_event.background import SmoothedBackground
from rupture.scoring.recorded_event.kernels import EtasParameters

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]
BoolArray = npt.NDArray[np.bool_]

Detection = Callable[[FloatArray], FloatArray]
"""Probability that an event is recorded, given ``magnitude - raw curve`` in magnitude units."""

HARD_MARGIN_TOLERANCE = 1e-10
WEIGHT_BLOCK = 512
"""Rows whose detection weights are computed together: always exactly this many."""


class SourceRule(StrEnum):
    ALL_ROWS = "all-rows"
    """Every recorded row."""
    IN_DOMAIN = "in-domain"
    """Recorded rows at or above the curve."""
    EVERY_EVENT = "every-event"
    """Recorded or not. Exists only on SYNTHETIC catalogues, where the missed events are known."""


class WeightRule(StrEnum):
    UNIT = "unit"
    LEVEL = "level"
    DETECTION = "detection"


@dataclass(frozen=True, slots=True)
class IntensityModel:
    """One member of the ladder: parameters, a source rule and a weight rule."""

    name: str
    parameters: EtasParameters
    sources: SourceRule
    weights: WeightRule = WeightRule.UNIT
    weight_exponent: float = 1.0
    weight_clip: float | None = None
    background: SmoothedBackground | None = None
    """None is the uniform background."""

    def __post_init__(self) -> None:
        if not self.name:
            msg = "a model needs a name"
            raise ValueError(msg)
        if self.weight_clip is not None and not self.weight_clip >= 1.0:
            msg = f"weight_clip must be at least 1, got {self.weight_clip}"
            raise ValueError(msg)
        if self.weights is WeightRule.LEVEL and self.sources is not SourceRule.IN_DOMAIN:
            msg = (
                "level weights stand for the events below the curve, so rows below the curve "
                "cannot also be sources; use WeightRule.DETECTION to keep them"
            )
            raise ValueError(msg)


def all_source_intensity(parameters: EtasParameters, name: str = "all-source") -> IntensityModel:
    """Every event a source, recorded or not: the exact intensity, on SYNTHETIC catalogues only."""
    return IntensityModel(name=name, parameters=parameters, sources=SourceRule.EVERY_EVENT)


def plain_etas(parameters: EtasParameters, name: str = "E0") -> IntensityModel:
    """E0: every recorded row a source at weight 1."""
    return IntensityModel(name=name, parameters=parameters, sources=SourceRule.ALL_ROWS)


def recorded_event_etas_i(parameters: EtasParameters, name: str = "E1") -> IntensityModel:
    """E1: in-domain rows as sources, at the capped level weight."""
    return IntensityModel(
        name=name, parameters=parameters, sources=SourceRule.IN_DOMAIN, weights=WeightRule.LEVEL
    )


def strengthened_etas_i(
    parameters: EtasParameters,
    background: SmoothedBackground,
    *,
    eta: float = 1.0,
    name: str = "E2",
) -> IntensityModel:
    """E2: E1 with a smoothed background and the exponent ``eta`` on the source weight."""
    return IntensityModel(
        name=name,
        parameters=parameters,
        sources=SourceRule.IN_DOMAIN,
        weights=WeightRule.LEVEL,
        weight_exponent=eta,
        background=background,
    )


def soft_recorded_event_etas_i(parameters: EtasParameters, name: str = "E1s") -> IntensityModel:
    """E1s, declared secondary: every row a source, weighted by its instant's detection law."""
    return IntensityModel(
        name=name,
        parameters=parameters,
        sources=SourceRule.ALL_ROWS,
        weights=WeightRule.DETECTION,
    )


def probit_detection(curve: CompletenessCurve) -> Detection:
    """``Phi((margin + z * sigma) / sigma)``, the curve's soft law; the hard law at sigma 0."""
    if curve.sigma == 0.0:
        return hard_detection()
    sigma, z = curve.sigma, curve.z

    def detect(margin: FloatArray) -> FloatArray:
        return np.asarray(ndtr((margin + z * sigma) / sigma), dtype=np.float64)

    return detect


def hard_detection() -> Detection:
    """Recorded if and only if the magnitude reaches the curve."""

    def detect(margin: FloatArray) -> FloatArray:
        return np.asarray(margin >= -HARD_MARGIN_TOLERANCE, dtype=np.float64)

    return detect


def detection_weight(
    raw_curve: npt.ArrayLike, law: BinnedMagnitudeLaw, alpha: float, detection: Detection
) -> FloatArray:
    """``W = A_0(alpha) / sum_k p_k * pi_k * exp(alpha * k * delta_m)`` at each raw-curve value."""
    raw = np.atleast_1d(np.asarray(raw_curve, dtype=np.float64))
    p = law.probabilities()
    k = np.arange(p.size, dtype=np.float64)
    productivity = p * np.exp(alpha * k * law.delta_m)
    out = np.empty(raw.size, dtype=np.float64)
    centres = law.bin_centres()
    for first in range(0, raw.size, WEIGHT_BLOCK):
        last = min(raw.size, first + WEIGHT_BLOCK)
        # Always WEIGHT_BLOCK rows, so that a row's weight has the same bits whatever follows it.
        block = np.full(WEIGHT_BLOCK, law.m_ref, dtype=np.float64)
        block[: last - first] = raw[first:last]
        recorded = detection(centres[None, :] - block[:, None])
        if np.any(recorded < 0.0) or np.any(recorded > 1.0):
            msg = "a detection law must return probabilities"
            raise ValueError(msg)
        # Bin by bin, not a matrix product: BLAS adds a row's terms in an order that depends on
        # where the row sits and on how many follow it.
        carried = np.zeros(WEIGHT_BLOCK, dtype=np.float64)
        for k_bin in range(p.size):
            carried += recorded[:, k_bin] * productivity[k_bin]
        with np.errstate(divide="ignore"):
            weight = np.where(carried > 0.0, float(np.sum(productivity)) / carried, np.inf)
        out[first:last] = weight[: last - first]
    return out


def source_selection(
    model: IntensityModel,
    *,
    bin_index: IntArray,
    level: IntArray,
    recorded: BoolArray,
    raw_curve: FloatArray | None,
    law: BinnedMagnitudeLaw,
    detection: Detection | None = None,
) -> tuple[BoolArray, FloatArray]:
    """``(is a source, omega)`` for every row of a catalogue, under ``model``."""
    if model.sources is SourceRule.EVERY_EVENT:
        chosen = np.ones(bin_index.size, dtype=bool)
    elif model.sources is SourceRule.ALL_ROWS:
        chosen = recorded.copy()
    else:
        chosen = recorded & (bin_index >= level)
    alpha = model.parameters.alpha
    if model.weights is WeightRule.UNIT:
        weight = np.ones(bin_index.size, dtype=np.float64)
    elif model.weights is WeightRule.LEVEL:
        weight = law.source_weight(alpha)[level]
    else:
        if raw_curve is None or detection is None:
            msg = (
                f"{model.name}: detection weights need the catalogue's raw curve and a detection "
                "law; neither has a default"
            )
            raise ValueError(msg)
        weight = detection_weight(raw_curve, law, alpha, detection)
    if model.weights is not WeightRule.UNIT:
        if model.weight_exponent != 1.0:
            exponent = model.weight_exponent
            weight = in_fixed_blocks(lambda w: np.power(w, exponent), weight)
        if model.weight_clip is not None:
            weight = np.minimum(weight, model.weight_clip)
    if np.any(~np.isfinite(weight[chosen])):
        msg = f"{model.name}: a source has a non-finite weight (a level no magnitude can reach)"
        raise ValueError(msg)
    return chosen, np.where(chosen, weight, 0.0)
