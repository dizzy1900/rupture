"""The b-positive estimator: a b-value from the magnitude *differences* of successive events.

Van der Elst (2021, JGR Solid Earth 126(2), e2020JB021027) observed that for magnitudes drawn from
the Gutenberg-Richter law the difference between successive events is Laplace distributed with the
same b, and that keeping only the *positive* differences makes the estimate nearly immune to a
detection threshold that rises after a large event and decays: if event i was recorded, a later,
larger event i+1 almost surely was too.

**Where the definition was read.** The paper is not open access (the publisher returned HTTP 403
and Unpaywall lists no open copy on 2026-12-24), so it was **not** read. The estimator was taken
from two sources that restate it:

* Lippiello & Petrillo, arXiv:2306.09574, equation 15, ``b+ = 1 / (ln 10 * <dm>)`` over dm > 0, and
  equation 20, ``b+ = 1 / (ln 10 * (<dm> - dm_min))`` over ``dm > dm_min``;
* the SeismoStats paper, arXiv:2511.04521, and its ``BPositiveBValueEstimator``, which applies the
  binned maximum-likelihood estimator to differences ``>= dm_min``.

For magnitudes on a lattice of step ``delta_m`` the differences are geometric, and maximising that
likelihood gives ``beta = ln(1 + delta_m / (<dm> - dm_min)) / delta_m``, which is what is used here;
it tends to equation 20 as ``delta_m -> 0``. A unit test reproduces the worked example in the
SeismoStats documentation.

**What it does not survive.** The argument needs the threshold at event i+1 to be no higher than the
one event i cleared. A threshold that varies in *space* breaks that when successive events are far
apart (Lippiello & Petrillo restrict to nearby pairs for this reason), so call this on a
neighbourhood, not on a region. It also does not estimate Mc: it is a cross-check on b.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import NDArray

from rupture.pipelines.completeness import MIN_EVENTS_FOR_B, InsufficientDataError


@dataclass(frozen=True, slots=True)
class BPositive:
    """b from positive differences, its uncertainty, and how many differences supported it."""

    b: float
    sigma: float
    n_differences: int
    dm_min: float


def b_positive(
    mags_in_time_order: Sequence[float] | NDArray[np.floating[Any]],
    *,
    delta_m: float = 0.1,
    dm_min: float | None = None,
    min_differences: int = MIN_EVENTS_FOR_B,
) -> BPositive:
    """b-positive for magnitudes **already in time order**; the order is the information.

    ``dm_min`` defaults to one bin, so that a tie is never counted as an increase. ``sigma`` is the
    Shi & Bolt (1982) form applied to the differences; retained differences that share an event are
    not quite independent, so it is slightly optimistic.
    """
    return b_positive_pooled(
        [mags_in_time_order], delta_m=delta_m, dm_min=dm_min, min_differences=min_differences
    )


def b_positive_pooled(
    sequences: Iterable[Sequence[float] | NDArray[np.floating[Any]]],
    *,
    delta_m: float = 0.1,
    dm_min: float | None = None,
    min_differences: int = MIN_EVENTS_FOR_B,
) -> BPositive:
    """One b from several time-ordered sequences, differencing only *within* each.

    Pass one sequence per grid cell to keep successive events close together in space.
    """
    if delta_m <= 0.0:
        msg = "delta_m must be positive"
        raise ValueError(msg)
    floor = delta_m if dm_min is None else dm_min
    if floor < delta_m - 1e-9:
        msg = "dm_min must be at least one magnitude bin, or ties would count as increases"
        raise ValueError(msg)
    # The differences are binned, not the magnitudes: a lattice offset cancels in a difference.
    diffs = [np.diff(np.asarray(m, dtype=float)) for m in sequences]
    steps = np.rint(np.concatenate([np.empty(0), *diffs]) / delta_m)
    floor_steps = round(floor / delta_m)
    kept = steps[steps >= floor_steps] * delta_m
    n = int(kept.size)
    needed = max(2, min_differences)
    if n < needed:
        msg = f"b-positive needs >= {needed} positive differences, have {n}"
        raise InsufficientDataError(msg)
    excess = float(kept.mean()) - floor_steps * delta_m
    if excess <= 1e-12:
        msg = "every retained difference equals dm_min; b is unbounded"
        raise InsufficientDataError(msg)
    b = math.log1p(delta_m / excess) / delta_m / math.log(10.0)
    spread = float(((kept - kept.mean()) ** 2).sum())
    sigma = math.log(10.0) * b * b * math.sqrt(spread / (n * (n - 1)))
    return BPositive(b=b, sigma=sigma, n_differences=n, dm_min=floor)
