"""How a fit of E0, E1 or E2 to the recorded-event score is begun, bounded and climbed (ADR-0097).

The SYNTHETIC check (:mod:`rupture.pipelines.first_fit_check`) and a fit of real rows use this one
module, so what was tested is what runs. The starts and the floors were declared in
``experiments/_first-fit/synthetic-plan.md`` before this code. Nothing here reads a catalogue.
"""

from __future__ import annotations

import math
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

import numpy as np
import numpy.typing as npt
from scipy.optimize import minimize

from rupture.domain.recorded_events import BinnedMagnitudeLaw, LevelSteps
from rupture.scoring.recorded_event.geometry import RegionGeometry
from rupture.scoring.recorded_event.gradient import (
    ALPHA,
    ETA,
    KAPPA0,
    MAP_SLOPES,
    MU,
    OMEGA_RANGE,
    SHARE,
    SIGMA,
    SLOPES,
    TAU,
    map_to_unconstrained,
    negative_score_per_target,
)
from rupture.scoring.recorded_event.gradient import (
    D as DISTANCE,
)
from rupture.scoring.recorded_event.model import IntensityModel
from rupture.scoring.recorded_event.score import RecordedCatalogue

FloatArray = npt.NDArray[np.float64]
Model = Literal["E0", "E1", "E2"]
Box = tuple[tuple[float, float], ...]
_LN = math.log

# ADR-0091's box, then ADR-0092's two entries.
WIDE_BOX: Box = (
    (_LN(1e-12), _LN(1e3)),
    (_LN(1e-12), _LN(1e3)),
    (-3.0, 8.0),
    (_LN(1e-8), _LN(1e2)),
    (-12.0, 12.0),
    (0.0, _LN(1e8)),
    (_LN(1e-6), _LN(1e4)),
    (-3.0, 5.0),
    (_LN(0.02), _LN(20.0)),
    (-3.0, 4.0),
    (-12.0, 12.0),
    (_LN(0.1), _LN(1e4)),
)
SIGMA_FLOOR_KM = 2.0
"""The horizontal error SCEDC gives its quality B locations."""
D_FLOOR_KM2 = 0.1
"""A kernel 0.32 km wide. EarthquakeNPP moves coincident epicentres apart by up to 0.28 km."""


def box_with(sigma_km: float, d_km2: float) -> Box:
    """:data:`WIDE_BOX` with other lower ends for ``sigma`` and ``d``."""
    box = list(WIDE_BOX)
    box[DISTANCE] = (_LN(d_km2), box[DISTANCE][1])
    box[SIGMA] = (_LN(sigma_km), box[SIGMA][1])
    return tuple(box)


FIT_BOX = box_with(SIGMA_FLOOR_KM, D_FLOOR_KM2)
FREE: Mapping[str, range] = {"E0": range(ETA), "E1": range(ETA), "E2": range(SIGMA + 1)}
"""What each model moves. E0 has no source weight and E1 holds its exponent at 1."""

MAX_EVALUATIONS = 300
SAME_MAXIMUM = 0.01
"""Two starts of one fit agree if their scores, summed over all targets, differ by no more."""
FUNCTION_TOLERANCE, GRADIENT_TOLERANCE = 1e-12, 1e-6

GENERIC_TAU_DAYS = 365.0
DISPLACEMENT = np.array([1.0, 0.7, 0.5, 1.5, 0.5, 1.0, 1.0, 0.5, 0.5])
"""ADR-0091's, without ``eta``."""
SIGNS = np.array([1.0, -1.0, 1.0, -1.0, 1.0, -1.0, 1.0, -1.0, 1.0])
MAP_STARTS = {"g": (1.0, 0.3, 30.0), "p": (0.5, 0.15, 60.0), "m": (0.8, 0.8, 5.0)}
"""``eta``, ``w_b`` and ``sigma`` in kilometres."""
AFTER_E1 = (1.0, 0.5, 15.0)


def ln_kappa0_for(branching: float, alpha: float, law: BinnedMagnitudeLaw) -> float:
    """``ln kappa0`` at which an event has ``branching`` direct aftershocks in the mean."""
    return math.log(branching / mean_productivity(alpha, law))


def mean_productivity(alpha: float, law: BinnedMagnitudeLaw) -> float:
    """``sum_k p_k exp(alpha (k + 1/2) delta_m)``: the branching ratio over ``kappa0``."""
    p = law.probabilities()
    middle = (np.arange(p.size) + 0.5) * law.delta_m
    return float(np.sum(p * np.exp(alpha * middle)))


def declared_start(
    name: str, model: Model, *, targets: int, days: float, area_km2: float, law: BinnedMagnitudeLaw
) -> FloatArray:
    """Start ``g``, ``p`` or ``m``. Of the data it uses the number of targets and the law."""
    alpha, (low, high) = 1.1, OMEGA_RANGE
    x = np.array(
        [
            _LN(0.5 * targets / (days * area_km2)),
            ln_kappa0_for(0.5, alpha, law),
            alpha,
            _LN(0.003),
            _LN((0.0 - low) / (high - 0.0)),
            _LN(GENERIC_TAU_DAYS),
            _LN(0.5),
            1.2,
            _LN(0.6),
        ]
    )
    x += {"g": 0.0, "p": 1.0, "m": -1.0}[name] * SIGNS * DISPLACEMENT
    eta, share, sigma = MAP_STARTS[name]
    if model != "E2":
        return np.append(x, 1.0)
    return np.concatenate((x, [eta], map_to_unconstrained(share, sigma)))


def start_after_e1(e1: npt.ArrayLike, *, reset_tau: bool) -> FloatArray:
    """Start ``a`` of E2, and ``b``, which gives the taper back."""
    eta, share, sigma = AFTER_E1
    x = np.concatenate((np.asarray(e1, dtype=np.float64), map_to_unconstrained(share, sigma)))
    x[ETA] = eta
    if reset_tau:
        x[TAU] = _LN(GENERIC_TAU_DAYS)
    return x


@dataclass(frozen=True)
class Scored:
    """What a score is taken of: rows, law, curve, region and one window."""

    catalogue: RecordedCatalogue
    law: BinnedMagnitudeLaw
    steps: LevelSteps
    geometry: RegionGeometry
    window: tuple[float, float]

    @property
    def targets(self) -> int:
        days = self.catalogue.days
        lo, hi = self.window
        return int(np.sum(self.catalogue.in_domain() & (days >= lo) & (days < hi)))

    def start(self, name: str, model: Model) -> FloatArray:
        lo, hi = self.window
        return declared_start(
            name,
            model,
            targets=self.targets,
            days=hi - lo,
            area_km2=self.geometry.area_km2(),
            law=self.law,
        )


def names_of(size: int) -> tuple[str, ...]:
    return (SLOPES + MAP_SLOPES)[:size]


def climb(
    model: IntensityModel,
    x0: FloatArray,
    scored: Scored,
    free: Sequence[int],
    box: Sequence[tuple[float, float]] = FIT_BOX,
) -> dict[str, Any]:
    """One L-BFGS run from ``x0`` over the entries ``free``; the others stay at ``x0``.

    ``failure`` says why there is no maximum: the engine refused a point, or L-BFGS stopped early.
    ``on_the_box`` lists parameters that ended on a bound, which is an answer and not a failure.
    ``score`` is the whole score, summed over the targets.
    """
    given = (scored.catalogue, scored.law, scored.steps, scored.geometry, [scored.window])
    index = np.asarray(free, dtype=np.int64)
    evaluations = 0

    def objective(moved: FloatArray) -> tuple[float, FloatArray]:
        nonlocal evaluations
        evaluations += 1
        x = x0.copy()
        x[index] = moved
        value, slope = negative_score_per_target(x, model, *given)
        return value, slope[index]

    began = time.process_time()
    limits = [box[k] for k in free]
    out: dict[str, Any] = {"start": x0.tolist(), "on_the_box": []}
    try:
        found = minimize(
            objective,
            x0[index],
            jac=True,
            method="L-BFGS-B",
            bounds=limits,
            options={
                "maxfun": MAX_EVALUATIONS,
                "maxiter": MAX_EVALUATIONS,
                "ftol": FUNCTION_TOLERANCE,
                "gtol": GRADIENT_TOLERANCE,
                "maxcor": 20,
            },
        )
    except (ValueError, OverflowError, RuntimeError) as error:  # the engine's refusals
        return out | {
            "failure": f"refused: {error}",
            "evaluations": evaluations,
            "processor_seconds": round(time.process_time() - began, 2),
        }
    x = x0.copy()
    x[index] = found.x
    names = names_of(x.size)
    return out | {
        "x": x.tolist(),
        "score": -float(found.fun) * scored.targets,
        "largest_slope_per_target": float(np.max(np.abs(found.jac))),
        "evaluations": evaluations,
        "processor_seconds": round(time.process_time() - began, 2),
        "on_the_box": [
            names[k] for k, (a, b) in zip(free, limits, strict=True) if not a < x[k] < b
        ],
        "failure": None if found.success else f"not converged: {found.message}",
    }


def score_of(fit: Mapping[str, Any]) -> float:
    """A start's score; minus infinity if it failed."""
    return -math.inf if fit["failure"] is not None else float(fit["score"])


def best_of(fits: Mapping[str, Mapping[str, Any]], names: Sequence[str] | None = None) -> str:
    """The start that ended highest, the first one named if several did."""
    return max(names if names is not None else tuple(fits), key=lambda n: score_of(fits[n]))


__all__ = [
    "ALPHA",
    "D_FLOOR_KM2",
    "ETA",
    "FIT_BOX",
    "FREE",
    "KAPPA0",
    "MU",
    "SAME_MAXIMUM",
    "SHARE",
    "SIGMA_FLOOR_KM",
    "Scored",
    "best_of",
    "box_with",
    "climb",
    "declared_start",
    "ln_kappa0_for",
    "mean_productivity",
    "names_of",
    "score_of",
    "start_after_e1",
]
