"""What a recorded-event score needs to know about magnitudes and completeness (ADR-0078).

A catalogue records an earthquake only if the network could see it, and for minutes to days after
a large event it cannot see small ones. A score for *recorded* events therefore needs three
declared objects, each frozen before anything is scored, and this module holds them:

* :class:`BinnedMagnitudeLaw`, a probability mass function over magnitude bins, shared by every
  model in a comparison. Its tail ``q_l`` is the share of all events at or above bin ``l``.
* :class:`CompletenessCurve`, a declared Mc(t) law in the family of
  :class:`~rupture.domain.completeness.StaiCoefficients` with the spread of a soft detection law
  fitted around it.
* the **level** ``l(t)``: the curve at ``t``, floored at the reference magnitude and snapped up
  onto the bin grid, expressed in bins above the reference. It is a function of the rows recorded
  strictly before ``t`` and of nothing else, which is what makes the score proper.

Nothing here estimates anything from a real catalogue except
:meth:`BinnedMagnitudeLaw.from_quiet_training`, which is handed bin indices by a caller that has
already applied the calendar guard. Pure numpy and pydantic, like the rest of ``rupture.domain``.

**Names.** This is a declared Mc(t) curve. It is not the rate-dependent detection model of
Mizrahi, Nandan & Wiemer (2021), whose code is ``lmizrahi/petai``; the two are different models and
neither is called by the other's name anywhere in this repository.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal

import numpy as np
import numpy.typing as npt
from pydantic import Field, model_validator

from rupture.domain.common import RuptureModel, UTCDatetime
from rupture.domain.completeness import (
    SNAP_TOLERANCE,
    StaiCoefficients,
    snap_mc_up,
    stai_mc_current,
    stai_mc_steps,
)

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]

WORKFLOW_READ_END = datetime(1998, 1, 1, tzinfo=UTC)
"""No row of a real catalogue at or after this instant may be read, fitted on or scored.

It is the start of ComCat_25's validation period, and it applies to every real dataset whatever
its name, because the Californian catalogues hold largely the same earthquakes. The loader and the
scoring engine both take it from here. Moving it is the decision to use the validation period:
that needs its own ADR, not an edit made in passing."""

SYNTHETIC_PREFIX = "SYNTHETIC"
"""A simulated catalogue's name starts with this. It has no calendar, so the limit above does not
apply to it. The label is trusted: nothing can tell a mislabelled real catalogue from its rows."""

PMF_TOLERANCE = 1e-12
RAW_CURVE_FLOOR_BELOW_REFERENCE = 1.5
"""Magnitude units below ``m_ref`` at which the raw curve is floored when it is read per event.

The floor exists only so that a trigger's influence has a finite expiry. A soft detection law read
this far below the reference is within rounding of certain detection."""


class BinnedMagnitudeLaw(RuptureModel):
    """A probability mass function over magnitude bins ``k = 0..K``.

    Not :class:`rupture.domain.magnitude_law.MagnitudeLaw`, the continuous tail of ADR-0080.

    Bin ``k`` is centred on ``m_ref + k * delta_m``, the convention of the pinned ``etas`` package
    (``m = delta_m * floor(m_raw / delta_m + 1/2)``). The law is capped: there is no mass above bin
    ``K``. With a cap every source weight below is finite whatever the sign of ``beta - alpha``
    (ADR-0079 owns the cap; this class only carries it).
    """

    m_ref: float = Field(description="Centre of bin 0.")
    delta_m: float = Field(gt=0.0, description="Bin width, magnitude units.")
    pmf: tuple[float, ...] = Field(min_length=1, description="P(bin = k), k = 0..K. Sums to 1.")
    kind: Literal["gutenberg-richter", "training-empirical"]
    beta_tail: float | None = Field(
        default=None,
        description="Natural-log Gutenberg-Richter slope of the parametric part, per magnitude.",
    )
    n_empirical_bins: int = Field(
        default=0, ge=0, description="Leading bins whose mass is an observed share."
    )
    fitted_before: UTCDatetime | None = Field(
        default=None, description="No row at or after this instant informed the law."
    )

    @model_validator(mode="after")
    def _check(self) -> BinnedMagnitudeLaw:
        p = np.asarray(self.pmf, dtype=np.float64)
        if not np.all(np.isfinite(p)) or np.any(p < 0.0):
            msg = "pmf entries must be finite and non-negative"
            raise ValueError(msg)
        if abs(float(np.sum(p)) - 1.0) > PMF_TOLERANCE:
            msg = f"pmf sums to {float(np.sum(p))!r}, not 1"
            raise ValueError(msg)
        if self.n_empirical_bins > p.size:
            msg = "n_empirical_bins exceeds the number of bins"
            raise ValueError(msg)
        if self.kind == "training-empirical" and self.fitted_before is None:
            msg = "a training-empirical law must say which instant it was fitted before"
            raise ValueError(msg)
        return self

    @property
    def top_level(self) -> int:
        """``K``, the index of the last bin."""
        return len(self.pmf) - 1

    def probabilities(self) -> FloatArray:
        return np.asarray(self.pmf, dtype=np.float64)

    def bin_centres(self) -> FloatArray:
        return np.asarray(self.m_ref + self.delta_m * np.arange(len(self.pmf)), dtype=np.float64)

    def tail(self) -> FloatArray:
        """``q_l = P(bin >= l)`` for ``l = 0..K``. ``q_0`` is exactly 1 and ``q`` never rises."""
        q = np.cumsum(self.probabilities()[::-1])[::-1].copy()
        q[0] = 1.0
        return np.asarray(np.minimum.accumulate(q), dtype=np.float64)

    def productivity_tail(self, alpha: float) -> FloatArray:
        """``A_l(alpha) = sum_{k >= l} p_k * exp(alpha * k * delta_m)``."""
        k = np.arange(len(self.pmf), dtype=np.float64)
        terms = self.probabilities() * np.exp(alpha * k * self.delta_m)
        return np.asarray(np.cumsum(terms[::-1])[::-1], dtype=np.float64)

    def source_weight(self, alpha: float) -> FloatArray:
        """``w_l = A_0(alpha) / A_l(alpha)``: what one in-domain source at level ``l`` stands for.

        The expected productivity of an event of any magnitude, over the expected productivity
        carried by the events that reach level ``l``. ``w_0`` is exactly 1 and ``w`` never falls.
        A level no magnitude can reach has an infinite weight; no source can sit there.
        """
        tail = self.productivity_tail(alpha)
        with np.errstate(divide="ignore"):
            w = np.where(tail > 0.0, tail[0] / np.where(tail > 0.0, tail, 1.0), np.inf)
        w[0] = 1.0
        return np.asarray(np.maximum.accumulate(w), dtype=np.float64)

    @classmethod
    def gutenberg_richter(
        cls,
        *,
        beta: float,
        m_ref: float,
        delta_m: float,
        m_top: float,
        first_bin_fraction: float = 1.0,
    ) -> BinnedMagnitudeLaw:
        """Truncated Gutenberg-Richter mass on bins from ``m_ref - delta_m/2`` up to ``m_top``.

        ``first_bin_fraction`` is the upper share of the first bin that the catalogue holds. A file
        with no row below 2.50 on a 0.1 grid holds half of the bin centred on 2.5; treating that
        bin as whole misstates every tail above it.
        """
        if not beta > 0.0:
            msg = f"beta must be positive, got {beta}"
            raise ValueError(msg)
        if not 0.0 < first_bin_fraction <= 1.0:
            msg = f"first_bin_fraction must lie in (0, 1], got {first_bin_fraction}"
            raise ValueError(msg)
        n = (m_top - (m_ref - delta_m / 2.0)) / delta_m
        n_bins = round(n)
        if n_bins < 1 or abs(n - n_bins) > 1e-6:
            msg = f"m_top={m_top} is not a bin edge above m_ref={m_ref} on the {delta_m} grid"
            raise ValueError(msg)
        lower = np.arange(n_bins, dtype=np.float64) * delta_m
        upper = lower + delta_m
        lower[0] = (1.0 - first_bin_fraction) * delta_m
        mass = np.exp(-beta * lower) - np.exp(-beta * upper)
        pmf = mass / float(np.sum(mass))
        return cls(
            m_ref=m_ref,
            delta_m=delta_m,
            pmf=_normalised(pmf),
            kind="gutenberg-richter",
            beta_tail=beta,
        )

    @classmethod
    def from_quiet_training(
        cls,
        bin_index: npt.ArrayLike,
        *,
        m_ref: float,
        delta_m: float,
        m_top: float,
        min_tail_count: int = 1000,
        fitted_before: UTCDatetime,
    ) -> BinnedMagnitudeLaw:
        """Observed shares below ``K_e``, a truncated Gutenberg-Richter tail from ``K_e`` up.

        ``bin_index`` are the bins of rows recorded in quiet time, chosen and guarded by the
        caller. ``K_e`` is the largest bin whose tail still holds ``min_tail_count`` rows; below it
        ``p_k = n_k / n``. From ``K_e`` to the cap the mass ``n_{>=K_e} / n`` is spread by a
        truncated Gutenberg-Richter law whose slope is the binned maximum-likelihood estimate on
        those rows.
        """
        k = np.asarray(bin_index, dtype=np.int64)
        n = (m_top - (m_ref - delta_m / 2.0)) / delta_m
        n_bins = round(n)
        if n_bins < 1 or abs(n - n_bins) > 1e-6:
            msg = f"m_top={m_top} is not a bin edge above m_ref={m_ref} on the {delta_m} grid"
            raise ValueError(msg)
        if k.ndim != 1 or k.size == 0 or int(k.min()) < 0 or int(k.max()) >= n_bins:
            msg = f"bin_index must be one-dimensional, non-empty and within 0..{n_bins - 1}"
            raise ValueError(msg)
        counts = np.bincount(k, minlength=n_bins).astype(np.float64)
        tail_counts = np.cumsum(counts[::-1])[::-1]
        if tail_counts[0] < min_tail_count:
            msg = f"{int(tail_counts[0])} rows are fewer than min_tail_count={min_tail_count}"
            raise ValueError(msg)
        k_e = int(np.flatnonzero(tail_counts >= min_tail_count).max())
        total = float(tail_counts[0])
        theta = _truncated_geometric_rate(counts[k_e:])
        steps = np.arange(n_bins - k_e, dtype=np.float64)
        shape = np.exp(-theta * steps)
        pmf = np.concatenate(
            (counts[:k_e] / total, (tail_counts[k_e] / total) * shape / float(np.sum(shape)))
        )
        return cls(
            m_ref=m_ref,
            delta_m=delta_m,
            pmf=_normalised(pmf),
            kind="training-empirical",
            beta_tail=theta / delta_m,
            n_empirical_bins=k_e,
            fitted_before=fitted_before,
        )


def _normalised(pmf: FloatArray) -> tuple[float, ...]:
    """Remove the last ulp of drift so the validator's sum is exact to its tolerance."""
    p = np.asarray(pmf, dtype=np.float64)
    p = p / math.fsum(p.tolist())
    return tuple(float(v) for v in p)


def _truncated_geometric_rate(counts: FloatArray) -> float:
    """Maximum-likelihood ``theta`` of ``p_j ∝ exp(-theta * j)`` on ``j = 0..J``, by bisection.

    The score equation is ``mean(j) = E_theta[j]`` and the right-hand side falls as ``theta``
    rises, so bisection is exact to the tolerance and needs nothing outside numpy.
    """
    j = np.arange(counts.size, dtype=np.float64)
    total = float(np.sum(counts))
    if counts.size < 2 or total <= 0.0:
        msg = "a tail slope needs at least two bins and one row"
        raise ValueError(msg)
    observed = float(np.sum(j * counts)) / total

    def expected(theta: float) -> float:
        w = np.exp(-theta * j)
        return float(np.sum(j * w) / np.sum(w))

    lo, hi = 1e-9, 50.0
    if observed >= expected(lo) or observed <= expected(hi):
        msg = f"mean bin offset {observed:.4f} has no interior maximum-likelihood slope"
        raise ValueError(msg)
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if expected(mid) > observed:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


class CompletenessCurve(RuptureModel):
    """A declared Mc(t) curve and the soft detection law fitted around it.

    ``coefficients`` give the hard curve that defines the scoring domain. ``sigma`` and ``z`` say
    how detection falls off below it in the estimation model: an event of magnitude ``m`` at an
    instant where the raw curve is ``c`` is recorded with probability
    ``Phi((m - c + z * sigma) / sigma)``, so the hard curve sits ``z`` standard deviations above
    the magnitude detected half the time. ``sigma = 0`` is the hard law itself.
    """

    coefficients: StaiCoefficients
    sigma: float = Field(ge=0.0, description="Spread of the detection law, magnitude units.")
    z: float = Field(default=2.0, description="Standard deviations the hard curve sits above 50 %.")
    fitted_before: UTCDatetime | None = Field(
        default=None, description="No row at or after this instant informed the curve."
    )
    band_low: StaiCoefficients | None = Field(
        default=None, description="Lower curve of the sensitivity set."
    )
    band_high: StaiCoefficients | None = Field(
        default=None, description="Upper curve of the sensitivity set."
    )
    evidence_path: str | None = Field(
        default=None, description="Repository path of the evidence file the fit wrote."
    )


@dataclass(frozen=True, slots=True)
class LevelSteps:
    """The level ``l(t)`` over a window, as steps: ``level[s]`` on ``(edges[s], edges[s+1]]``.

    ``edges`` has one more entry than ``level``, starts at the window's start and ends at its end.
    Consecutive pieces differ in level. The level at an edge that is a trigger's own instant is
    the one *before* it: a row never raises the threshold it is judged by.
    """

    edges: FloatArray
    level: IntArray

    def __post_init__(self) -> None:
        if self.edges.ndim != 1 or self.level.ndim != 1 or self.edges.size != self.level.size + 1:
            msg = "edges must be one longer than level"
            raise ValueError(msg)
        if self.level.size == 0 or np.any(np.diff(self.edges) <= 0.0):
            msg = "a step function needs at least one piece and strictly increasing edges"
            raise ValueError(msg)
        if np.any(self.level < 0):
            msg = "levels are bins above the reference and cannot be negative"
            raise ValueError(msg)

    def __len__(self) -> int:
        return int(self.level.size)

    @property
    def window(self) -> tuple[float, float]:
        return float(self.edges[0]), float(self.edges[-1])

    def level_before(self, days: npt.ArrayLike) -> IntArray:
        """The level just before each instant (the left limit). Instants must lie in the window."""
        t = np.asarray(days, dtype=np.float64)
        if np.any(t <= self.edges[0]) or np.any(t > self.edges[-1]):
            msg = "instants must lie inside the window, after its start"
            raise ValueError(msg)
        return np.asarray(self.level[np.searchsorted(self.edges, t, side="left") - 1])


def _coefficients(curve: StaiCoefficients | CompletenessCurve) -> StaiCoefficients:
    return curve.coefficients if isinstance(curve, CompletenessCurve) else curve


def _check_reference(m_ref: float, delta_m: float) -> None:
    if abs(float(snap_mc_up(m_ref, delta_m)) - m_ref) > SNAP_TOLERANCE:
        msg = f"m_ref={m_ref} is not on the delta_m={delta_m} grid"
        raise ValueError(msg)


def snapped_levels(
    raw_curve: npt.ArrayLike, *, m_ref: float, delta_m: float, max_level: int | None = None
) -> IntArray:
    """Curve values as levels: floored at ``m_ref``, snapped up onto the bin grid, in bins."""
    raw = np.maximum(np.asarray(raw_curve, dtype=np.float64), m_ref)
    level = np.rint((snap_mc_up(raw, delta_m) - m_ref) / delta_m).astype(np.int64)
    level = np.maximum(level, 0)
    return level if max_level is None else np.minimum(level, max_level)


def event_levels(
    days: npt.ArrayLike,
    magnitudes: npt.ArrayLike,
    *,
    curve: StaiCoefficients | CompletenessCurve,
    m_ref: float,
    delta_m: float,
    max_level: int | None = None,
) -> IntArray:
    """The level each row was judged by: the curve from **strictly earlier** rows, in bins.

    ``l_i = ceil((max(m_ref, max_{t_j < t_i} c_j(t_i)) - m_ref) / delta_m - 1e-9)``, capped at
    ``max_level``. Every row handed in is a trigger, whether or not it is itself above the curve
    (ADR-0066 decision 4). Rows sharing an instant never see each other. The route is the one the
    ETAS adapter uses for ``mc_current``: :func:`~rupture.domain.completeness.stai_mc_current`,
    then :func:`~rupture.domain.completeness.snap_mc_up`.
    """
    _check_reference(m_ref, delta_m)
    raw = stai_mc_current(days, magnitudes, background_mc=m_ref, coefficients=_coefficients(curve))
    return snapped_levels(raw, m_ref=m_ref, delta_m=delta_m, max_level=max_level)


def event_raw_curve(
    days: npt.ArrayLike,
    magnitudes: npt.ArrayLike,
    *,
    curve: StaiCoefficients | CompletenessCurve,
    m_ref: float,
    floor_below_reference: float = RAW_CURVE_FLOOR_BELOW_REFERENCE,
) -> FloatArray:
    """The unsnapped curve each row was judged by, floored well below the reference.

    A soft detection law needs the curve itself, not the level: it says how likely a row was to be
    recorded given how far it sat from the curve. Strictly earlier rows only, as for
    :func:`event_levels`.
    """
    if not floor_below_reference > 0.0:
        msg = "the floor must lie below the reference magnitude"
        raise ValueError(msg)
    return stai_mc_current(
        days,
        magnitudes,
        background_mc=m_ref - floor_below_reference,
        coefficients=_coefficients(curve),
    )


def level_steps(
    days: npt.ArrayLike,
    magnitudes: npt.ArrayLike,
    *,
    curve: StaiCoefficients | CompletenessCurve,
    m_ref: float,
    delta_m: float,
    window: tuple[float, float],
    max_level: int | None = None,
) -> LevelSteps:
    """The level over ``window`` in continuous time, as an exact step function.

    Built on :func:`~rupture.domain.completeness.stai_mc_steps`. Rows at or after the window's end
    are dropped before anything is computed: they cannot change the level inside it, and leaving
    them out makes that true of the arithmetic as well as of the mathematics.
    """
    _check_reference(m_ref, delta_m)
    t = np.asarray(days, dtype=np.float64)
    m = np.asarray(magnitudes, dtype=np.float64)
    lo, hi = float(window[0]), float(window[1])
    if not hi > lo:
        msg = f"window must have positive length, got [{lo}, {hi})"
        raise ValueError(msg)
    earlier = t < hi
    raised = stai_mc_steps(
        t[earlier],
        m[earlier],
        background_mc=m_ref,
        delta_m=delta_m,
        window=(lo, hi),
        coefficients=_coefficients(curve),
    )
    edges = [lo]
    levels: list[int] = []

    def push(end: float, level: int) -> None:
        if end <= edges[-1]:
            return
        if levels and levels[-1] == level:
            edges[-1] = end
            return
        edges.append(end)
        levels.append(level)

    above = np.rint(raised.above_background / delta_m).astype(np.int64)
    if max_level is not None:
        above = np.minimum(above, max_level)
    for start, end, level in zip(raised.start, raised.end, above, strict=True):
        push(float(start), 0)
        push(float(end), int(level))
    push(hi, 0)
    return LevelSteps(
        edges=np.asarray(edges, dtype=np.float64), level=np.asarray(levels, dtype=np.int64)
    )


__all__ = [
    "PMF_TOLERANCE",
    "RAW_CURVE_FLOOR_BELOW_REFERENCE",
    "SYNTHETIC_PREFIX",
    "WORKFLOW_READ_END",
    "BinnedMagnitudeLaw",
    "CompletenessCurve",
    "LevelSteps",
    "event_levels",
    "event_raw_curve",
    "level_steps",
    "snapped_levels",
]
