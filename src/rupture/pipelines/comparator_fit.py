"""The fits of C2 and C3 (ADR-0101). C1 has nothing to fit: it refits itself as it goes.

Both searches begin from the base with its own best ``kappa0``, so a fit can never score below that.
A grid over the adaptive parameters with ``kappa0`` held there gives the start of a Nelder-Mead
polish in which ``kappa0`` moves with the others. Every other parameter of the base stays.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize, minimize_scalar

from rupture.scoring.recorded_event.comparators import (
    BRANCHING_LIMIT,
    GlobalMultiplier,
    GlobalObjective,
    Pass,
    RegionalMultiplier,
    RegionalPass,
    Scales,
)

GLOBAL_GRID = ((0.003, 0.03, 0.3, 3.0), (10.0, 30.0, 100.0, 365.0))
REGIONAL_GRID = ((0.03, 0.3, 3.0), (10.0, 30.0, 100.0), (30.0, 365.0))
PSI, HALF_LIFE, LENGTH = (1e-5, 1e3), (1.0, 1e4), (1.0, 1e3)
"""The search stays inside these. A fit at an edge says so (``at_edge``)."""


@dataclass(frozen=True)
class Fitted:
    """The best point found, its score, and what the search cost."""

    device: GlobalMultiplier | RegionalMultiplier | None
    """None where no value beat the base."""
    scales: Scales
    score: float
    base_score: float
    """The base with its own best ``kappa0``."""
    evaluations: int
    at_edge: bool


Score = Callable[[Sequence[float], float], float]
"""The score at the adaptive parameters (first is ``psi``) and the factor on ``kappa0``."""


def _best_factor(score: Callable[[float], float], branching: float) -> tuple[float, float, int]:
    top = math.log(BRANCHING_LIMIT / branching) - 1e-9
    found = minimize_scalar(
        lambda b: -score(math.exp(b)), bounds=(-4.0, top), method="bounded", options={"xatol": 1e-4}
    )
    return math.exp(float(found.x)), -float(found.fun), int(found.nfev)


def polish(
    score: Score,
    start: Sequence[float],
    factor: float,
    bounds: Sequence[tuple[float, float]],
    *,
    evaluations: int = 400,
) -> tuple[list[float], float, float, int]:
    """Nelder-Mead in the logarithms of the parameters and of the factor on ``kappa0``."""
    low = np.log([b[0] for b in bounds])
    high = np.log([b[1] for b in bounds])

    def cost(at: np.ndarray) -> float:
        if np.any(at[:-1] < low) or np.any(at[:-1] > high):
            return math.inf
        return -score(np.exp(at[:-1]).tolist(), math.exp(float(at[-1])))

    begin = np.log([*start, factor])
    simplex = np.vstack([begin, *(begin + step for step in np.diag([0.7] * len(start) + [0.1]))])
    found = minimize(
        cost, begin, method="Nelder-Mead",
        options={"initial_simplex": simplex, "xatol": 0.01, "fatol": 0.005, "maxfev": evaluations},
    )  # fmt: skip
    at = np.exp(found.x)
    return at[:-1].tolist(), float(at[-1]), -float(found.fun), int(found.nfev)


def _search(
    score: Score,
    grid: Sequence[Sequence[float]],
    bounds: Sequence[tuple[float, float]],
    base: tuple[float, float, int],
) -> tuple[list[float] | None, float, float, int, bool]:
    factor, floor, spent = base
    points = [list(p) for p in itertools.product(*grid)]
    values = [score(p, factor) for p in points]
    at, moved, best, used = polish(score, points[int(np.argmax(values))], factor, bounds)
    total = spent + len(points) + used
    if not best > floor:
        return None, factor, floor, total, False
    edge = any(v < b[0] * 1.05 or v > b[1] / 1.05 for v, b in zip(at, bounds, strict=True))
    return at, moved, best, total, edge


def fit_global(made: Pass) -> Fitted:
    """C2 on the scored windows of ``made``: ``psi``, the half-life and ``kappa0``."""
    objective = GlobalObjective(made)
    base = _best_factor(
        lambda b: objective(GlobalMultiplier(0.0, 1.0), Scales(1.0, b)), made.branching
    )

    def score(at: Sequence[float], b: float) -> float:
        return objective(GlobalMultiplier(*at), Scales(1.0, b))

    at, b, best, spent, edge = _search(score, GLOBAL_GRID, (PSI, HALF_LIFE), base)
    device = None if at is None else GlobalMultiplier(*at)
    return Fitted(device, Scales(1.0, b), best, base[1], spent, edge)


def fit_regional(run: RegionalPass, made: Pass | None = None) -> Fitted:
    """C3 likewise: ``psi``, the length, the half-life and ``kappa0``.

    ``made`` is the base's own pass, if there is one: it finds the best ``kappa0`` at no cost.
    """
    if made is None:
        nothing = RegionalMultiplier(0.0, 1.0, 1.0)
        base = _best_factor(lambda b: run.score(nothing, Scales(1.0, b)), run.made.branching)
    else:
        objective = GlobalObjective(made)
        base = _best_factor(
            lambda b: objective(GlobalMultiplier(0.0, 1.0), Scales(1.0, b)), made.branching
        )

    def score(at: Sequence[float], b: float) -> float:
        return run.score(RegionalMultiplier(*at), Scales(1.0, b))

    at, b, best, spent, edge = _search(score, REGIONAL_GRID, (PSI, LENGTH, HALF_LIFE), base)
    device = None if at is None else RegionalMultiplier(*at)
    return Fitted(device, Scales(1.0, b), best, base[1], spent, edge)


__all__ = ["GLOBAL_GRID", "REGIONAL_GRID", "Fitted", "fit_global", "fit_regional", "polish"]
