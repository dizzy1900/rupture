"""The recorded-event log score: one formula, one compensator routine, for every model (ADR-0078).

For a window ``W = [T0, T1)``, a region ``A``, a magnitude law ``p`` with tail ``q``, and a level
``l(t)`` that depends only on rows recorded strictly before ``t``::

    S_M(W) = sum over targets i of [ ln Lambda_M(t_i, x_i) + ln p_{k_i} ]  -  C_M(W)
    C_M(W) = integral over W of q_{l(t)} * LambdaBar_M(t) dt
    LambdaBar_M(t) = mu0 * |A| + sum_j omega_j * kappa_j * P_j * h(t - t_j)

Targets are the recorded rows in ``W`` whose bin is at or above their level. Rows below the curve
are never targets; whether they are sources is the model's business (:mod:`.model`).

**What this is.** A one-step-ahead logarithmic score for forecasts of recorded events on the
domain the curve declares: for each model, the partial log-likelihood of the in-domain events
given the whole recorded catalogue as history.

**What it is not.** It is not the likelihood of the ETAS-I generative model, which needs a sum
over events nobody recorded and which ADR-0073 refuses for that reason. It is not the pinned
package's EM objective, not ADR-0046's quantity, and not comparable across curves, regions or
with any published benchmark value. Nothing in this package is called a likelihood.

**The two passes.** Everything costly is a sum over (target, earlier source) pairs or over
(level piece, earlier source) pairs. Both are done in arrays of one fixed shape: sources in
blocks of ``source_block`` in time order, targets or pieces in blocks of ``target_block``, short
blocks padded with rows that contribute an exact zero. A target's sum is the sequential sum of
its block sums. Everything else that is computed row by row (kernel masses, detection weights,
positions, the curve itself) either looks its value up in a table with one entry per magnitude bin
or goes through :func:`rupture.domain.fixed_blocks.in_fixed_blocks`. No row at or after a target's
instant can change the shape of an array, the position of a number inside it, or the order of an
addition, so the rate at ``t`` is bit-identical whatever happens at or after ``t``. The tests assert
exactly that, also with numpy's functions made to round by position and length.
"""

from __future__ import annotations

import functools
import hashlib
import json
import math
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Literal

import numpy as np
import numpy.typing as npt

from rupture.domain import fixed_blocks
from rupture.domain.fixed_blocks import in_fixed_blocks
from rupture.domain.recorded_events import (
    SYNTHETIC_PREFIX,
    WORKFLOW_READ_END,
    BinnedMagnitudeLaw,
    LevelSteps,
    snapped_levels,
)
from rupture.scoring.recorded_event.background import BackgroundMap, background_factor
from rupture.scoring.recorded_event.fast import (
    DEFAULT_OMORI_STEP,
    fast_kernel_mass_in_region,
    omori_modes,
    pair_rates,
    swept_masses,
    swept_rates,
)
from rupture.scoring.recorded_event.geometry import (
    DEFAULT_MAX_EDGE_DEG,
    DEFAULT_NODES,
    RegionGeometry,
    kernel_mass_in_region,
)
from rupture.scoring.recorded_event.kernels import (
    MIDPOINT_BELOW,
    EtasParameters,
    coppersmith_cut_km,
    kappa,
    omori_mass,
    omori_normaliser,
    spatial_scale,
)
from rupture.scoring.recorded_event.model import (
    Detection,
    IntensityModel,
    source_selection,
)

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]
BoolArray = npt.NDArray[np.bool_]

NS_PER_DAY = 86_400e9
Mode = Literal["exact", "package-equivalence"]
Method = Literal["exact", "fast"]
"""How the sums are done, not what they are. ``exact`` is the reference, ``fast`` is ADR-0088's."""
EDGE_TOLERANCE_DAYS = 1e-9
"""How close to a fall of the level a row may sit and still carry the level of either side."""
CURVE_TOLERANCE = 1e-9
"""Magnitude units by which a raw curve may differ from the one its row's level was snapped from."""
BOUNDARY_TOLERANCE = 1e-9
"""How far outside the region, in the vertices' units, a row on its edge may round."""
HEAVY_WEIGHT = 10.0
"""Source weights above this are reported: the share of expected offspring they carry."""
_FAR_PAST = -(2**62)
_FAR_FUTURE = 2**62


class ReadLimitError(RuntimeError):
    """A real row at or after :data:`WORKFLOW_READ_END` was about to be scored or read."""


class EvaluationPaused(RuntimeError):  # noqa: N818 - a pause, not an error in the result
    """A checkpointed evaluation ran out of its time budget. Call again to continue."""

    def __init__(self, done: int, total: int) -> None:
        super().__init__(f"paused after {done} of {total} blocks; partial sums are on disk")
        self.done = done
        self.total = total


@dataclass(frozen=True, slots=True)
class EngineOptions:
    """Array shapes and quadrature orders. Results do not depend on the first three by more than
    rounding; they are fixed per run so that the leakage property is exact."""

    source_block: int = 4096
    target_block: int = 128
    piece_block: int = 128
    mass_nodes: int = DEFAULT_NODES
    max_edge: float = DEFAULT_MAX_EDGE_DEG
    omori_rule_scale: float = 1.0
    method: Method = "exact"
    omori_step: float = DEFAULT_OMORI_STEP

    def __post_init__(self) -> None:
        if self.method not in {"exact", "fast"}:
            msg = f"unknown method {self.method!r}"
            raise ValueError(msg)

    def refined(self) -> EngineOptions:
        """Every quadrature order doubled, the boundary densification halved, and the Omori
        mass handed to its more accurate rule a hundred times sooner. The fast method has one
        table, its decay rates, whose spacing is halved."""
        return EngineOptions(
            source_block=self.source_block,
            target_block=self.target_block,
            piece_block=self.piece_block,
            mass_nodes=2 * self.mass_nodes,
            max_edge=0.5 * self.max_edge,
            omori_rule_scale=0.01 * self.omori_rule_scale,
            method=self.method,
            omori_step=0.5 * self.omori_step,
        )


@dataclass(frozen=True, slots=True)
class Checkpoint:
    """Where a long evaluation keeps its partial sums, and how long one call may run."""

    directory: Path
    budget_seconds: float = 240.0


@dataclass(frozen=True)
class RecordedCatalogue:
    """Recorded rows in time order, with the level each was judged by.

    ``days`` run from the start of the auxiliary period. ``level`` is the left limit of the level
    at each row (:func:`rupture.domain.recorded_events.event_levels`): it is never read from a
    step function at the row's own instant. ``raw_curve`` is the unsnapped curve at each row and
    is needed only by models with detection weights. ``recorded`` marks, on a SYNTHETIC catalogue
    that also holds the events the thinning removed, which rows a network would have kept; rows
    that are not recorded are never targets and are sources only for the all-source intensity.

    A real catalogue states its ``origin`` (the instant of day 0) and the instant it was
    ``read_before``, and is refused if any row reaches that instant or if that instant is later
    than :data:`WORKFLOW_READ_END`. A SYNTHETIC one has neither, and its ``dataset`` must start
    with that word.

    ``time_ns`` is ``days`` in whole nanoseconds. It decides which row is earlier, and it is
    derived here so that the rates and the calendar check cannot be given two different clocks.
    """

    days: FloatArray
    lon: FloatArray
    lat: FloatArray
    bin_index: IntArray
    level: IntArray
    dataset: str
    read_before: datetime | None = None
    origin: datetime | None = None
    raw_curve: FloatArray | None = None
    recorded: BoolArray | None = None
    time_ns: IntArray = field(init=False)

    def __post_init__(self) -> None:
        n = self.days.size
        columns: list[npt.NDArray[Any]] = [self.days, self.lon, self.lat]
        columns += [self.bin_index, self.level]
        if self.recorded is not None:
            columns.append(self.recorded)
            if not self.dataset.startswith(SYNTHETIC_PREFIX) and not bool(np.all(self.recorded)):
                msg = "only a SYNTHETIC catalogue can hold events that were not recorded"
                raise ValueError(msg)
        if self.raw_curve is not None:
            columns.append(self.raw_curve)
        if any(c.ndim != 1 or c.size != n for c in columns):
            msg = "catalogue columns must be one-dimensional and equal in length"
            raise ValueError(msg)
        if not np.all(np.isfinite(self.days)) or np.any(np.diff(self.days) < 0.0):
            msg = "days must be finite and in time order"
            raise ValueError(msg)
        if np.any(self.bin_index < 0) or np.any(self.level < 0):
            msg = "bin indices and levels cannot be negative"
            raise ValueError(msg)
        object.__setattr__(self, "time_ns", np.rint(self.days * NS_PER_DAY).astype(np.int64))
        self._check_calendar()

    def _check_calendar(self) -> None:
        synthetic = self.dataset.startswith(SYNTHETIC_PREFIX)
        if synthetic:
            if self.read_before is not None or self.origin is not None:
                msg = "a SYNTHETIC catalogue has no calendar: leave origin and read_before unset"
                raise ValueError(msg)
            return
        if self.read_before is None or self.origin is None:
            msg = (
                f"{self.dataset!r} is not labelled SYNTHETIC, so it must state its origin and "
                "the instant it was read before"
            )
            raise ValueError(msg)
        if self.read_before.tzinfo is None or self.origin.tzinfo is None:
            msg = "origin and read_before must be timezone-aware"
            raise ValueError(msg)
        if self.read_before > WORKFLOW_READ_END:
            msg = (
                f"{self.dataset!r} was read before {self.read_before.isoformat()}, past the "
                f"limit {WORKFLOW_READ_END.isoformat()}"
            )
            raise ReadLimitError(msg)
        if self.days.size and self.instant_of(float(self.days[-1])) >= self.read_before:
            msg = f"{self.dataset!r} holds a row at or after {self.read_before.isoformat()}"
            raise ReadLimitError(msg)

    def __len__(self) -> int:
        return int(self.days.size)

    @property
    def synthetic(self) -> bool:
        return self.dataset.startswith(SYNTHETIC_PREFIX)

    def instant_of(self, day: float) -> datetime:
        if self.origin is None:
            msg = "a SYNTHETIC catalogue has no calendar"
            raise ValueError(msg)
        return self.origin + timedelta(microseconds=math.ceil(day * 86_400e6))

    def recorded_rows(self) -> BoolArray:
        if self.recorded is None:
            return np.ones(self.days.size, dtype=bool)
        return np.asarray(self.recorded, dtype=bool)

    def in_domain(self) -> BoolArray:
        """Rows that are targets when their instant falls in a scored window."""
        return np.asarray(self.recorded_rows() & (self.bin_index >= self.level))


@dataclass(frozen=True)
class ScoreTable:
    """Everything one model's score is made of, per target and per window.

    ``exposure_by_level[w, l]`` is the integral of ``LambdaBar_M`` over the part of window ``w``
    spent at level ``l``, before thinning. The compensator is that times ``thinning[l]``. Keeping
    the two apart is what lets a gain be recomputed under another thinning without another pass.
    """

    model: str
    dataset: str
    mode: str
    windows: FloatArray
    target_row: IntArray
    target_window: IntArray
    target_level: IntArray
    target_bin: IntArray
    log_rate: FloatArray
    log_temporal_rate: FloatArray
    log_mark: FloatArray
    thinning: FloatArray
    exposure_by_level: FloatArray
    background_exposure_by_level: FloatArray
    max_source_weight: float
    heavy_weight_share: float
    n_sources: int

    @property
    def n_windows(self) -> int:
        return int(self.windows.shape[0])

    @property
    def n_targets(self) -> int:
        return int(self.target_row.size)

    def n_by_window(self) -> IntArray:
        return np.bincount(self.target_window, minlength=self.n_windows).astype(np.int64)

    def n_by_level(self) -> IntArray:
        return np.bincount(self.target_level, minlength=self.thinning.size).astype(np.int64)

    def compensator_by_level(self) -> FloatArray:
        """``C_M[w, l]``: expected in-domain events in window ``w`` while the level is ``l``."""
        return np.asarray(self.exposure_by_level * self.thinning[None, :], dtype=np.float64)

    def compensator(self) -> FloatArray:
        return np.asarray(self.compensator_by_level().sum(axis=1), dtype=np.float64)

    def background_part(self) -> FloatArray:
        """The share of each window's compensator that is ``mu0 * |A|``, thinned."""
        return np.asarray(
            (self.background_exposure_by_level * self.thinning[None, :]).sum(axis=1),
            dtype=np.float64,
        )

    def log_thinning(self) -> FloatArray:
        return np.asarray(np.log(self.thinning)[self.target_level], dtype=np.float64)

    def mark_term(self) -> float:
        """``sum ln[p_k / q_l]``: the same for every model under one law and one curve."""
        return float(np.sum(self.log_mark))

    def ground(self) -> float:
        """``sum ln[q * Lambda] - C``: the part of the score a model can change."""
        return float(np.sum(self.log_rate + self.log_thinning()) - np.sum(self.compensator()))

    def temporal(self) -> float:
        return float(
            np.sum(self.log_temporal_rate + self.log_thinning()) - np.sum(self.compensator())
        )

    def spatial(self) -> float:
        return float(np.sum(self.log_rate - self.log_temporal_rate))

    def total(self) -> float:
        """``S_M``: ground part plus mark part."""
        return self.ground() + self.mark_term()

    def with_thinning(self, thinning: npt.ArrayLike) -> ScoreTable:
        """The same pass re-read under another thinning. Sensitivity work only."""
        q = np.asarray(thinning, dtype=np.float64)
        if q.shape != self.thinning.shape or np.any(q <= 0.0):
            msg = "a thinning needs one positive value per level"
            raise ValueError(msg)
        shift = (np.log(self.thinning) - np.log(q))[self.target_level]
        values = {name: getattr(self, name) for name in self.__dataclass_fields__}
        values["thinning"] = q
        values["log_mark"] = self.log_mark + shift
        return ScoreTable(**values)

    def scaled(self, factor: float) -> ScoreTable:
        """The score of ``factor * Lambda_M``. Used to check the algebra and to profile a scale."""
        if not factor > 0.0:
            msg = "a rate can only be scaled by a positive factor"
            raise ValueError(msg)
        values = {name: getattr(self, name) for name in self.__dataclass_fields__}
        values["log_rate"] = self.log_rate + math.log(factor)
        values["log_temporal_rate"] = self.log_temporal_rate + math.log(factor)
        values["exposure_by_level"] = self.exposure_by_level * factor
        values["background_exposure_by_level"] = self.background_exposure_by_level * factor
        return ScoreTable(**values)


@dataclass(frozen=True)
class GainTable:
    """Model A against model B on identical targets (per-event values are ``x / n``).

    ``gain``
        ``G = sum ln(Lambda_A / Lambda_B) - (C_A - C_B)``.
    ``gain_scale_profiled``
        ``G1``: each model given one free scale. Unchanged if the thinning is multiplied by a
        constant.
    ``gain_level_profiled``
        ``GL``: each model given one free scale per level. Does not depend on the thinning values
        at all, so it measures only where in time and space a model puts events within a level.
    ``leverage``
        ``L = sum over raised levels of (C_A,l - C_B,l) / n``. Declaring the thinning in raised
        steps as ``(1 + e)`` times the truth shifts ``G / n`` by ``-e * L`` at fixed intensities.
    """

    model: str
    benchmark: str
    n: int
    gain: float
    gain_scale_profiled: float
    gain_level_profiled: float
    leverage: float
    temporal_gain: float
    spatial_gain: float
    window_gain: FloatArray
    window_n: IntArray
    calibration_by_level: dict[str, FloatArray]
    calibration_raised: dict[str, float | None]
    _block_windows: tuple[dict[str, Any], ...] = field(repr=False, default=())

    def per_event(self) -> float | None:
        return None if self.n == 0 else self.gain / self.n

    def to_block_windows(self) -> list[dict[str, Any]]:
        """Windows in the shape :func:`rupture.scoring.blocks.moving_block_bootstrap` reads."""
        return [dict(w) for w in self._block_windows]

    def summary(self) -> dict[str, Any]:
        n = max(self.n, 1)
        return {
            "model": self.model,
            "benchmark": self.benchmark,
            "n": self.n,
            "gain_per_event": self.gain / n,
            "gain_scale_profiled_per_event": self.gain_scale_profiled / n,
            "gain_level_profiled_per_event": self.gain_level_profiled / n,
            "leverage": self.leverage,
            "temporal_gain_per_event": self.temporal_gain / n,
            "spatial_gain_per_event": self.spatial_gain / n,
            "calibration_raised": dict(self.calibration_raised),
        }


# --------------------------------------------------------------------------- preparation
@dataclass(frozen=True)
class _Sources:
    """Model sources before the last window's end, in time order."""

    row: IntArray
    days: FloatArray
    ns: IntArray
    xyz: FloatArray
    delta: FloatArray
    spatial_amplitude: FloatArray
    temporal_amplitude: FloatArray
    cut_squared: FloatArray | None
    weight: FloatArray
    expected_offspring: FloatArray


def _positions(lon: FloatArray, lat: FloatArray, geometry: RegionGeometry) -> FloatArray:
    """Unit vectors on the sphere, or kilometres on the plane, shape ``(n, 3)``."""
    if geometry.earth_radius_km is None:
        return np.stack((lon, lat, np.zeros_like(lon)), axis=1)
    p, l_ = np.radians(lat), np.radians(lon)
    cos_p, sin_p = in_fixed_blocks(np.cos, p), in_fixed_blocks(np.sin, p)
    cos_l, sin_l = in_fixed_blocks(np.cos, l_), in_fixed_blocks(np.sin, l_)
    return np.stack((cos_p * cos_l, cos_p * sin_l, sin_p), axis=1)


def _by_bin(function: Callable[[IntArray], FloatArray], law: BinnedMagnitudeLaw) -> FloatArray:
    """``function`` of every bin of the law. Rows look their value up, so it cannot depend on
    how many rows there are."""
    return function(np.arange(law.top_level + 1))


def source_kernel_mass(
    parameters: EtasParameters,
    catalogue: RecordedCatalogue,
    law: BinnedMagnitudeLaw,
    geometry: RegionGeometry,
    options: EngineOptions | None = None,
) -> FloatArray:
    """``P_j`` for every row. It depends on ``d``, ``gamma`` and ``rho`` only."""
    opt = options or EngineOptions()
    delta = _by_bin(lambda k: spatial_scale(parameters, k, law.delta_m), law)[catalogue.bin_index]
    if opt.method == "fast":
        return fast_kernel_mass_in_region(
            catalogue.lon,
            catalogue.lat,
            delta,
            parameters.rho,
            geometry,
            nodes=opt.mass_nodes,
            max_edge=opt.max_edge,
        )
    return kernel_mass_in_region(
        catalogue.lon,
        catalogue.lat,
        delta,
        parameters.rho,
        geometry,
        nodes=opt.mass_nodes,
        max_edge=opt.max_edge,
    )


def _check_windows(windows: Sequence[tuple[float, float]], steps: LevelSteps) -> FloatArray:
    w = np.asarray(windows, dtype=np.float64)
    if w.ndim != 2 or w.shape[1] != 2 or w.shape[0] == 0:
        msg = "windows must be a non-empty sequence of (start, end) pairs, in days"
        raise ValueError(msg)
    if np.any(w[:, 1] <= w[:, 0]) or np.any(w[1:, 0] < w[:-1, 1]):
        msg = "windows must have positive length, be in order and not overlap"
        raise ValueError(msg)
    lo, hi = steps.window
    if w[0, 0] < lo or w[-1, 1] > hi:
        msg = f"windows reach outside the level function's window [{lo}, {hi})"
        raise ValueError(msg)
    return w


def _check_read_limit(catalogue: RecordedCatalogue, windows: FloatArray) -> None:
    if catalogue.synthetic:
        return
    end = catalogue.instant_of(float(windows[-1, 1]))
    if end > WORKFLOW_READ_END:
        msg = (
            f"{catalogue.dataset!r}: the scoring window ends {end.isoformat()}, past the limit "
            f"{WORKFLOW_READ_END.isoformat()}; no number is returned"
        )
        raise ReadLimitError(msg)


def _pieces(
    steps: LevelSteps, windows: FloatArray
) -> tuple[FloatArray, FloatArray, IntArray, IntArray]:
    """Cut the windows where the level changes: ``(start, end, level, window)`` per piece."""
    inside = (steps.edges > windows[0, 0]) & (steps.edges < windows[-1, 1])
    cuts = np.unique(np.concatenate((steps.edges[inside], windows.ravel())))
    start, end = cuts[:-1], cuts[1:]
    mid = 0.5 * (start + end)
    window = np.searchsorted(windows[:, 0], mid, side="right") - 1
    keep = mid < windows[window, 1]
    start, end, mid, window = start[keep], end[keep], mid[keep], window[keep]
    level = steps.level[np.searchsorted(steps.edges, mid, side="left") - 1]
    return start, end, np.asarray(level, dtype=np.int64), np.asarray(window, dtype=np.int64)


# --------------------------------------------------------------------------- the two passes
def _pair_pass(
    tgt_ns: IntArray,
    tgt_xyz: FloatArray,
    src: _Sources,
    *,
    parameters: EtasParameters,
    geometry: RegionGeometry,
    options: EngineOptions,
    blocks: range,
) -> tuple[FloatArray, FloatArray]:
    """Triggered rate and space-integrated triggered rate at the targets of ``blocks``.

    Both are returned without the factor ``1 / I`` folded into the source amplitudes, that is,
    as final values. Every array has shape ``(target_block, source_block)``.
    """
    tb, sb = options.target_block, options.source_block
    n_src = src.ns.size
    n_src_blocks = math.ceil(n_src / sb) if n_src else 0
    padded = n_src_blocks * sb

    def pad(values: npt.NDArray[Any], fill: float) -> npt.NDArray[Any]:
        out = np.full((padded, *values.shape[1:]), fill, dtype=values.dtype)
        out[:n_src] = values
        return out

    s_ns = pad(src.ns, _FAR_FUTURE)
    s_xyz = pad(src.xyz, 0.0)
    s_delta = pad(src.delta, 1.0)
    s_spatial = pad(src.spatial_amplitude, 0.0)
    s_temporal = pad(src.temporal_amplitude, 0.0)
    s_cut = None if src.cut_squared is None else pad(src.cut_squared, 0.0)

    radius = geometry.earth_radius_km
    tau, c, omega, rho = parameters.tau, parameters.c, parameters.omega, parameters.rho
    first = blocks.start * tb
    last = min(tgt_ns.size, blocks.stop * tb)
    rate = np.zeros(max(last - first, 0), dtype=np.float64)
    temporal = np.zeros_like(rate)
    for block in blocks:
        i0, i1 = block * tb, min(tgt_ns.size, (block + 1) * tb)
        if i1 <= i0:
            break
        t_ns = np.full(tb, _FAR_PAST, dtype=np.int64)
        t_ns[: i1 - i0] = tgt_ns[i0:i1]
        t_xyz = np.zeros((tb, 3), dtype=np.float64)
        t_xyz[: i1 - i0] = tgt_xyz[i0:i1]
        needed = math.ceil(int(np.searchsorted(src.ns, tgt_ns[i1 - 1], side="left")) / sb)
        acc_rate = np.zeros(tb, dtype=np.float64)
        acc_temporal = np.zeros(tb, dtype=np.float64)
        for b in range(needed):
            sl = slice(b * sb, (b + 1) * sb)
            valid = s_ns[None, sl] < t_ns[:, None]
            elapsed = np.where(valid, t_ns[:, None] - s_ns[None, sl], np.int64(NS_PER_DAY))
            u = elapsed / NS_PER_DAY
            in_time = np.exp(-u / tau - (1.0 + omega) * np.log(u + c))
            chord = np.zeros((tb, sb), dtype=np.float64)
            for axis in range(3):
                diff = t_xyz[:, axis, None] - s_xyz[None, sl, axis]
                chord += diff * diff
            if radius is None:
                r2 = chord
            else:
                r2 = (2.0 * radius * np.arcsin(np.minimum(0.5 * np.sqrt(chord), 1.0))) ** 2
            if s_cut is not None:
                valid &= r2 <= s_cut[None, sl]
            in_space = np.exp(-(1.0 + rho) * np.log(r2 + s_delta[None, sl]))
            acc_temporal += np.where(valid, in_time * s_temporal[None, sl], 0.0).sum(axis=1)
            acc_rate += np.where(valid, in_time * in_space * s_spatial[None, sl], 0.0).sum(axis=1)
        rate[i0 - first : i1 - first] = acc_rate[: i1 - i0]
        temporal[i0 - first : i1 - first] = acc_temporal[: i1 - i0]
    return rate, temporal


def _mass_pass(
    start: FloatArray,
    end: FloatArray,
    src: _Sources,
    *,
    parameters: EtasParameters,
    options: EngineOptions,
    blocks: range,
) -> FloatArray:
    """``sum_j omega_j kappa_j P_j * integral over [start, end) of h(t - t_j) dt`` per interval."""
    pb, sb = options.piece_block, options.source_block
    n_src = src.days.size
    padded = (math.ceil(n_src / sb) if n_src else 0) * sb
    s_days = np.full(padded, np.inf, dtype=np.float64)
    s_days[:n_src] = src.days
    s_amp = np.zeros(padded, dtype=np.float64)
    s_amp[:n_src] = src.expected_offspring
    tau, c, omega = parameters.tau, parameters.c, parameters.omega
    log_i = math.log(omori_normaliser(parameters))
    midpoint_below = MIDPOINT_BELOW * options.omori_rule_scale
    first = blocks.start * pb
    last = min(start.size, blocks.stop * pb)
    out = np.zeros(max(last - first, 0), dtype=np.float64)
    for block in blocks:
        i0, i1 = block * pb, min(start.size, (block + 1) * pb)
        if i1 <= i0:
            break
        a = np.full(pb, -np.inf, dtype=np.float64)
        b = np.full(pb, -np.inf, dtype=np.float64)
        a[: i1 - i0], b[: i1 - i0] = start[i0:i1], end[i0:i1]
        needed = math.ceil(int(np.searchsorted(src.days, end[i1 - 1], side="left")) / sb)
        acc = np.zeros(pb, dtype=np.float64)
        for blk in range(needed):
            sl = slice(blk * sb, (blk + 1) * sb)
            valid = s_days[None, sl] < b[:, None]
            age = np.where(valid, np.maximum(a[:, None] - s_days[None, sl], 0.0), 1.0)
            reach = np.where(valid, b[:, None] - s_days[None, sl], 2.0)
            length = reach - age
            centre = age + 0.5 * length
            mass = length * np.exp(-centre / tau - (1.0 + omega) * np.log(centre + c) - log_i)
            refine = valid & (length * (1.0 / (age + c) + 1.0 / tau) >= midpoint_below)
            if refine.any():
                mass[refine] = omori_mass(
                    parameters, age[refine], reach[refine], rule_scale=options.omori_rule_scale
                )
            acc += np.where(valid, mass * s_amp[None, sl], 0.0).sum(axis=1)
        out[i0 - first : i1 - first] = acc[: i1 - i0]
    return out


# --------------------------------------------------------------------------- checkpointing
@functools.cache
def _code_digest() -> str:
    """The source of this package and of the blocked arithmetic it uses. Partial sums on disk are
    not reused once either has changed."""
    digest = hashlib.sha256()
    for path in [*sorted(Path(__file__).parent.glob("*.py")), Path(fixed_blocks.__file__)]:
        digest.update(path.read_bytes())
    return digest.hexdigest()


def _fingerprint(*parts: Any) -> str:
    digest = hashlib.sha256()
    for part in parts:
        if isinstance(part, np.ndarray):
            digest.update(np.ascontiguousarray(part).tobytes())
        else:
            digest.update(json.dumps(part, sort_keys=True, default=str).encode())
    return digest.hexdigest()[:24]


@dataclass
class _Runner:
    """Runs block computations in groups, saving each group when there is a checkpoint.

    A result is the concatenation of its groups, so it is the same array however many calls it
    took to produce. A call that finds its time budget spent stops *before* a group, never inside
    one, and never before it has computed at least one group itself, so every call makes progress.
    """

    checkpoint: Checkpoint | None
    fingerprint: str
    started: float
    worked: bool = False

    def run(
        self,
        name: str,
        compute: Callable[[range], FloatArray],
        *,
        n_items: int,
        block: int,
        width: int,
        group: int = 16,
    ) -> FloatArray:
        n_blocks = math.ceil(n_items / block) if n_items else 0
        out = np.zeros((n_items, width), dtype=np.float64)
        for g0 in range(0, n_blocks, group):
            blocks = range(g0, min(n_blocks, g0 + group))
            lo, hi = g0 * block, min(n_items, blocks.stop * block)
            path = None
            if self.checkpoint is not None:
                path = self.checkpoint.directory / f"{self.fingerprint}-{name}-{g0:07d}.npy"
                if path.exists():
                    out[lo:hi] = np.load(path)
                    continue
                spent = time.monotonic() - self.started
                if self.worked and spent > self.checkpoint.budget_seconds:
                    raise EvaluationPaused(g0, n_blocks)
            out[lo:hi] = compute(blocks)
            self.worked = True
            if path is not None:
                path.parent.mkdir(parents=True, exist_ok=True)
                tmp = path.with_suffix(".tmp.npy")
                np.save(tmp, out[lo:hi])
                tmp.replace(path)
        return out


# --------------------------------------------------------------------------- the entry point
def _build_sources(
    model: IntensityModel,
    catalogue: RecordedCatalogue,
    law: BinnedMagnitudeLaw,
    geometry: RegionGeometry,
    *,
    omega: FloatArray,
    rows: IntArray,
    mass: FloatArray,
    cut_multiplier: float | None,
) -> _Sources:
    p = model.parameters
    normaliser = omori_normaliser(p)
    bins = catalogue.bin_index[rows]
    delta = _by_bin(lambda k: spatial_scale(p, k, law.delta_m), law)
    offspring = omega[rows] * _by_bin(lambda k: kappa(p, k, law.delta_m), law)[bins]
    cut = None
    if cut_multiplier is not None:
        cut = np.square(coppersmith_cut_km(law.bin_centres(), cut_multiplier))[bins]
    return _Sources(
        row=rows,
        days=catalogue.days[rows],
        ns=catalogue.time_ns[rows],
        xyz=_positions(catalogue.lon[rows], catalogue.lat[rows], geometry),
        delta=delta[bins],
        spatial_amplitude=offspring * (p.rho / math.pi) * np.power(delta, p.rho)[bins] / normaliser,
        temporal_amplitude=offspring * mass[rows] / normaliser,
        cut_squared=cut,
        weight=omega[rows],
        expected_offspring=offspring * mass[rows],
    )


def _source_weights(
    model: IntensityModel,
    catalogue: RecordedCatalogue,
    law: BinnedMagnitudeLaw,
    detection: Detection | None,
    override: FloatArray | None,
) -> tuple[BoolArray, FloatArray]:
    chosen, omega = source_selection(
        model,
        bin_index=catalogue.bin_index,
        level=catalogue.level,
        recorded=catalogue.recorded_rows(),
        raw_curve=catalogue.raw_curve,
        law=law,
        detection=detection,
    )
    if override is None:
        return chosen, omega
    if override.shape != omega.shape or np.any(override < 0.0) or not np.all(np.isfinite(override)):
        msg = "source_weight_override needs one finite, non-negative weight per row"
        raise ValueError(msg)
    return chosen, np.where(chosen, override, 0.0)


def _check_background(
    model: IntensityModel,
    catalogue: RecordedCatalogue,
    windows: FloatArray,
    *,
    mode: str,
    in_sample: bool,
) -> None:
    """A map has to be made of this catalogue's rows, and end before what is scored begins."""
    if model.background is None:
        return
    if mode == "package-equivalence":
        msg = "the package has no smoothed background to be compared with"
        raise ValueError(msg)
    held = model.background.map
    held.check_rows(catalogue.days, catalogue.lon, catalogue.lat)
    if windows[0, 0] < held.cutoff_days and not in_sample:
        msg = (
            f"{model.name}: the background map holds events up to day {held.cutoff_days}, inside "
            "the windows; that is a fit and no forecast, and has to be asked for: in_sample=True"
        )
        raise ValueError(msg)


def _background_at(
    model: IntensityModel,
    catalogue: RecordedCatalogue,
    targets: IntArray,
    geometry: RegionGeometry,
    options: EngineOptions,
) -> tuple[FloatArray, FloatArray] | None:
    """The background at each target over ``mu``, and its derivatives; None where it is uniform."""
    if model.background is None:
        return None
    held = model.background.map
    return background_factor(
        model.background,
        targets,
        _positions(catalogue.lon[targets], catalogue.lat[targets], geometry),
        _positions(held.lon, held.lat, geometry),
        geometry,
        nodes=options.mass_nodes,
        max_edge=options.max_edge,
        fast=options.method == "fast",
    )


def _check_mode(mode: str) -> None:
    if mode not in {"exact", "package-equivalence"}:
        msg = f"unknown mode {mode!r}"
        raise ValueError(msg)


def _check_rows(
    catalogue: RecordedCatalogue,
    law: BinnedMagnitudeLaw,
    steps: LevelSteps,
    geometry: RegionGeometry,
    end: float,
) -> None:
    """Refuse rows the law, the region or the level function does not describe.

    Not only the targets are checked: a row whose level is wrongly too high is no longer a target,
    and a wrong level on an earlier row changes its source weight.
    """
    if int(catalogue.level.max(initial=0)) > law.top_level:
        msg = "a row's level exceeds the magnitude law's top bin"
        raise ValueError(msg)
    if int(catalogue.bin_index.max(initial=0)) > law.top_level:
        msg = "a row's magnitude bin lies above the magnitude law's cap"
        raise ValueError(msg)
    outside = ~geometry.contains(catalogue.lon, catalogue.lat)
    outside &= ~geometry.near_boundary(catalogue.lon, catalogue.lat, BOUNDARY_TOLERANCE)
    if outside.any():
        msg = f"{int(outside.sum())} row(s) lie outside the scoring region; filter them first"
        raise ValueError(msg)
    if catalogue.raw_curve is not None:
        low, high = (
            snapped_levels(
                catalogue.raw_curve + shift,
                m_ref=law.m_ref,
                delta_m=law.delta_m,
                max_level=law.top_level,
            )
            for shift in (-CURVE_TOLERANCE, CURVE_TOLERANCE)
        )
        wrong = int(np.sum((catalogue.level < low) | (catalogue.level > high)))
        if wrong:
            msg = f"{wrong} row(s) have a level that is not their raw curve snapped to the grid"
            raise ValueError(msg)
    _check_levels_agree(catalogue, steps, end)


def evaluate(  # noqa: PLR0915, PLR0917 - one linear recipe; the published signature
    model: IntensityModel,
    catalogue: RecordedCatalogue,
    law: BinnedMagnitudeLaw,
    steps: LevelSteps,
    geometry: RegionGeometry,
    windows: Sequence[tuple[float, float]],
    *,
    mode: Mode = "exact",
    detection: Detection | None = None,
    source_weight_override: FloatArray | None = None,
    kernel_mass: FloatArray | None = None,
    package_area_km2: float | None = None,
    coppersmith_multiplier: float = 100.0,
    options: EngineOptions | None = None,
    checkpoint: Checkpoint | None = None,
    compensator_only: bool = False,
    in_sample: bool = False,
) -> ScoreTable:
    """Score one model on the recorded events of ``windows``.

    ``options.method`` chooses how the sums are done. ``"exact"``, the default, is the reference:
    direct sums, no approximation but quadrature. ``"fast"`` gives the same quantities to the
    tolerances of ADR-0088, with every pair still evaluated.

    ``mode="exact"`` is the only mode a reported number may come from: every target against every
    strictly earlier source with no distance cut, every level piece against every earlier source,
    kernel mass inside the region. ``mode="package-equivalence"`` reproduces the pinned package's
    conventions instead (its distance cut, a whole-plane compensator, its area) and exists to be
    compared with the package where the level is never raised.

    ``steps`` must be the level function of this catalogue's recorded rows, from no later than its
    first row to at least the end of ``windows``. The engine checks that it gives every row the
    level the catalogue states, so targets, weights and compensator share one curve. **It checks
    this only at the rows.** What ``steps`` says between rows, which the compensator integrates,
    is not verified, and a ``raw_curve`` is verified only to one magnitude bin. A caller with
    recorded rows must therefore take ``catalogue``, ``steps`` and ``detection`` from
    :func:`rupture.pipelines.recorded_event_inputs.scoring_inputs`, which derives all three from
    one curve and one set of rows.

    ``source_weight_override`` replaces ``omega`` for every source and is for negative controls
    (shuffled or inverted weights). ``kernel_mass`` passes in ``P_j`` computed earlier by
    :func:`source_kernel_mass` for the same ``d``, ``gamma`` and ``rho``. ``compensator_only``
    skips the pair pass and leaves the per-target rates as NaN, for checks that need expected
    counts and nothing else. ``in_sample`` says that this is a fit, and lets a window begin before
    the cutoff of the model's background map; a target that is in the map is then left out of it.
    With a ``checkpoint`` a long evaluation raises :class:`EvaluationPaused` when its budget is
    spent; calling again with the same arguments continues from the partial sums and returns the
    same table an uninterrupted call returns.
    """
    started = time.monotonic()
    opt = options or EngineOptions()
    _check_mode(mode)
    w = _check_windows(windows, steps)
    _check_read_limit(catalogue, w)
    _check_rows(catalogue, law, steps, geometry, float(w[-1, 1]))
    _check_background(model, catalogue, w, mode=mode, in_sample=in_sample)
    p = model.parameters
    thinning = law.tail()
    pmf = law.probabilities()

    chosen, omega_j = _source_weights(model, catalogue, law, detection, source_weight_override)
    rows = np.flatnonzero(chosen & (catalogue.days < float(w[-1, 1])))

    package = mode == "package-equivalence"
    fast = opt.method == "fast"
    if package and fast:
        msg = "package-equivalence mode has a distance cut, which only the exact method applies"
        raise ValueError(msg)
    if package:
        if package_area_km2 is None:
            msg = "package-equivalence mode needs the area the package used"
            raise ValueError(msg)
        area = float(package_area_km2)
        mass = np.ones(len(catalogue), dtype=np.float64)
    elif kernel_mass is None:
        area = geometry.area_km2()
        mass = source_kernel_mass(p, catalogue, law, geometry, opt)
    else:
        area = geometry.area_km2()
        mass = np.asarray(kernel_mass, dtype=np.float64)
        if mass.shape != catalogue.days.shape:
            msg = "kernel_mass needs one value per catalogue row"
            raise ValueError(msg)
    src = _build_sources(
        model,
        catalogue,
        law,
        geometry,
        omega=omega_j,
        rows=rows,
        mass=mass,
        cut_multiplier=coppersmith_multiplier if package else None,
    )

    # ---- targets
    window_of = np.searchsorted(w[:, 0], catalogue.days, side="right") - 1
    in_window = (window_of >= 0) & (catalogue.days < w[np.maximum(window_of, 0), 1])
    targets = np.flatnonzero(in_window & catalogue.in_domain())
    target_bin = catalogue.bin_index[targets]
    target_level = catalogue.level[targets]
    if np.any(pmf[target_bin] <= 0.0):
        msg = "a target sits in a bin the magnitude law gives no mass"
        raise ValueError(msg)

    with np.errstate(divide="ignore"):  # a bin without mass holds no target: checked just above
        log_pmf = np.log(pmf)

    runner = _Runner(
        checkpoint=checkpoint,
        started=started,
        fingerprint=_fingerprint(
            _code_digest(),
            model.name,
            [getattr(p, k) for k in p.__dataclass_fields__],
            [law.m_ref, law.delta_m],
            mode,
            [opt.source_block, opt.target_block, opt.piece_block, opt.mass_nodes, opt.max_edge],
            [opt.omori_rule_scale, compensator_only, coppersmith_multiplier, area],
            [opt.method, opt.omori_step],
            [geometry.earth_radius_km, geometry.vertices.tolist()],
            catalogue.days,
            catalogue.time_ns,
            catalogue.lon,
            catalogue.lat,
            catalogue.bin_index,
            catalogue.level,
            catalogue.recorded_rows(),
            omega_j,
            mass,
            w,
            steps.edges,
            steps.level,
            pmf,
        ),
    )
    tgt_xyz = _positions(catalogue.lon[targets], catalogue.lat[targets], geometry)
    tgt_ns = catalogue.time_ns[targets]

    def pairs(blocks: range) -> FloatArray:
        both = _pair_pass(
            tgt_ns, tgt_xyz, src, parameters=p, geometry=geometry, options=opt, blocks=blocks
        )
        return np.stack(both, axis=1)

    def fast_pairs(blocks: range) -> FloatArray:
        out = pair_rates(
            tgt_ns,
            tgt_xyz,
            src.ns,
            src.xyz,
            src.delta,
            src.spatial_amplitude,
            parameters=p,
            earth_radius_km=geometry.earth_radius_km,
            target_block=opt.target_block,
            source_block=opt.source_block,
            blocks=blocks,
        )
        return out[:, None]

    modes = omori_modes(p, step=opt.omori_step) if fast else None
    if compensator_only:
        pair_sums = np.full((targets.size, 2), np.nan, dtype=np.float64)
    elif modes is not None:
        rates = runner.run(
            "pairs", fast_pairs, n_items=targets.size, block=opt.target_block, width=1
        )[:, 0]
        in_time = swept_rates(tgt_ns, src.ns, src.temporal_amplitude * omori_normaliser(p), modes)
        pair_sums = np.stack((rates, in_time), axis=1)
    else:
        pair_sums = runner.run(
            "pairs", pairs, n_items=targets.size, block=opt.target_block, width=2
        )
    smoothed = (
        None if compensator_only else _background_at(model, catalogue, targets, geometry, opt)
    )
    rate = (p.mu if smoothed is None else p.mu * smoothed[0]) + pair_sums[:, 0]
    temporal_rate = p.mu * area + pair_sums[:, 1]

    # ---- compensator
    start, end, level, window = _pieces(steps, w)
    n_levels = thinning.size
    duration = np.zeros((w.shape[0], n_levels), dtype=np.float64)
    np.add.at(duration, (window, level), end - start)
    triggered = np.zeros((w.shape[0], n_levels), dtype=np.float64)
    if modes is not None:
        per_piece = swept_masses(start, end, src.days, src.expected_offspring, modes)
        np.add.at(triggered, (window, level), per_piece)
    else:
        raised = np.flatnonzero(level > 0)
        raised_start, raised_end = start[raised], end[raised]
        window_start, window_end = w[:, 0].copy(), w[:, 1].copy()

        def raised_mass(blocks: range) -> FloatArray:
            out = _mass_pass(
                raised_start, raised_end, src, parameters=p, options=opt, blocks=blocks
            )
            return out[:, None]

        def window_mass(blocks: range) -> FloatArray:
            out = _mass_pass(
                window_start, window_end, src, parameters=p, options=opt, blocks=blocks
            )
            return out[:, None]

        per_raised = runner.run(
            "raised", raised_mass, n_items=raised.size, block=opt.piece_block, width=1
        )[:, 0]
        per_window = runner.run(
            "windows", window_mass, n_items=w.shape[0], block=opt.piece_block, width=1
        )[:, 0]
        np.add.at(triggered, (window[raised], level[raised]), per_raised)
        triggered[:, 0] = per_window - triggered[:, 1:].sum(axis=1)
    background = p.mu * area * duration

    heavy = src.weight > HEAVY_WEIGHT
    total_offspring = float(np.sum(src.expected_offspring))
    return ScoreTable(
        model=model.name,
        dataset=catalogue.dataset,
        mode=mode,
        windows=w,
        target_row=targets.astype(np.int64),
        target_window=window_of[targets].astype(np.int64),
        target_level=target_level.astype(np.int64),
        target_bin=target_bin.astype(np.int64),
        log_rate=in_fixed_blocks(np.log, rate),
        log_temporal_rate=in_fixed_blocks(np.log, temporal_rate),
        log_mark=log_pmf[target_bin] - np.log(thinning)[target_level],
        thinning=thinning,
        exposure_by_level=background + triggered,
        background_exposure_by_level=background,
        max_source_weight=float(src.weight.max(initial=1.0)),
        heavy_weight_share=(
            float(np.sum(src.expected_offspring[heavy])) / total_offspring
            if total_offspring > 0.0
            else 0.0
        ),
        n_sources=int(rows.size),
    )


def _check_levels_agree(catalogue: RecordedCatalogue, steps: LevelSteps, end: float) -> None:
    """The catalogue's per-row levels and the step function must be the same curve.

    They are computed by two routes (a left limit per row, and closed-form jump times), and a
    score that took its targets and weights from one and its compensator from the other would mix
    two domains. Only the times at which the level *falls* are computed, so only there may the two
    round differently: a row within :data:`EDGE_TOLERANCE_DAYS` of a fall may carry the level of
    either side. The level rises at rows, at exactly their own times, and a row never carries the
    rise that it causes itself. Any other disagreement is an error.
    """
    used = catalogue.days < end
    days, level = catalogue.days[used], catalogue.level[used]
    if days.size == 0:
        return
    lo, hi = steps.window
    if lo > days[0]:
        msg = (
            f"the level function starts at day {lo}, after the first row at day {days[0]}: "
            "the levels of the rows between them cannot be checked"
        )
        raise ValueError(msg)

    def level_at(t: FloatArray) -> IntArray:
        # Nothing precedes the first row, and ``lo`` is no later than it.
        after = np.clip(t, np.nextafter(lo, math.inf), hi)
        return np.where(t > lo, steps.level_before(after), 0)

    here = level_at(days)
    highest = np.maximum(here, level_at(days - EDGE_TOLERANCE_DAYS))
    lowest = np.minimum(here, level_at(days + EDGE_TOLERANCE_DAYS))
    bad = int(np.sum((level < lowest) | (level > highest)))
    if bad:
        msg = (
            f"{bad} of {days.size} rows have a level that disagrees with the step function away "
            "from any fall: the catalogue and the steps were not built from the same rows and "
            "curve"
        )
        raise ValueError(msg)


def training_map(  # noqa: PLR0917 - mirrors :func:`evaluate`
    model: IntensityModel,
    catalogue: RecordedCatalogue,
    law: BinnedMagnitudeLaw,
    steps: LevelSteps,
    geometry: RegionGeometry,
    window: tuple[float, float],
    *,
    options: EngineOptions | None = None,
) -> BackgroundMap:
    """E2's map: the targets of the training ``window``, each weighted by the probability
    ``mu / Lambda(t, x)`` that ``model`` gives it of being background. ``model`` is E1 as fitted on
    that window. The window's end is the map's cutoff: no row at or after it is used."""
    if model.background is not None:
        msg = "the map is weighted under E1, whose background is uniform"
        raise ValueError(msg)
    table = evaluate(model, catalogue, law, steps, geometry, [window], options=options)
    log_mu = math.log(model.parameters.mu)
    rows = table.target_row
    return BackgroundMap(
        row=rows,
        days=catalogue.days[rows],
        lon=catalogue.lon[rows],
        lat=catalogue.lat[rows],
        weight=np.minimum(in_fixed_blocks(np.exp, log_mu - table.log_rate), 1.0),
        cutoff_days=float(window[1]),
    )


recorded_event_log_score = evaluate
"""The public name of the score. It returns a :class:`ScoreTable`; ``.total()`` is ``S_M``."""


def time_rescaling_residuals(  # noqa: PLR0917 - mirrors :func:`evaluate`
    model: IntensityModel,
    catalogue: RecordedCatalogue,
    law: BinnedMagnitudeLaw,
    steps: LevelSteps,
    geometry: RegionGeometry,
    window: tuple[float, float],
    **kwargs: Any,
) -> FloatArray:
    """Compensator increments between consecutive targets of ``window``.

    Under the true intensity of in-domain events these are independent unit exponentials (the
    time-rescaling theorem), which is what a Kolmogorov-Smirnov test on them checks. The first
    runs from the window's start; the stretch after the last target is left out.
    """
    lo, hi = float(window[0]), float(window[1])
    inside = (catalogue.days > lo) & (catalogue.days < hi) & catalogue.in_domain()
    instants = np.unique(catalogue.days[inside])
    if instants.size == 0:
        return np.zeros(0, dtype=np.float64)
    edges = np.concatenate(([lo], instants))
    table = evaluate(
        model,
        catalogue,
        law,
        steps,
        geometry,
        list(zip(edges[:-1].tolist(), edges[1:].tolist(), strict=True)),
        **kwargs,
    )
    # Each interval is [previous target, this target): the target itself opens the next one, so
    # every interval holds exactly the compensator accumulated up to its closing event.
    return table.compensator()


# --------------------------------------------------------------------------- gains
def _same_targets(a: ScoreTable, b: ScoreTable) -> None:
    same = (
        a.dataset == b.dataset
        and np.array_equal(a.windows, b.windows)
        and np.array_equal(a.target_row, b.target_row)
        and np.array_equal(a.target_level, b.target_level)
        and np.array_equal(a.thinning, b.thinning)
    )
    if not same:
        msg = (
            f"{a.model} and {b.model} were not scored on the same targets, windows and thinning; "
            "scores under different curves or laws are never differenced"
        )
        raise ValueError(msg)
    if not np.array_equal(a.log_mark, b.log_mark):
        msg = "the magnitude term differs between the two models; it must be bit-identical"
        raise ValueError(msg)


def paired_gain(a: ScoreTable, b: ScoreTable) -> GainTable:
    """The gain of ``a`` over ``b``, with the three readings the reporting rule requires.

    The magnitude term is asserted identical and appears in no number returned here.
    """
    _same_targets(a, b)
    n = a.n_targets
    diff = a.log_rate - b.log_rate
    c_a, c_b = a.compensator_by_level(), b.compensator_by_level()
    window_gain = np.bincount(a.target_window, weights=diff, minlength=a.n_windows) - (
        c_a.sum(axis=1) - c_b.sum(axis=1)
    )
    window_n = a.n_by_window()
    total_a, total_b = float(c_a.sum()), float(c_b.sum())
    gain = float(np.sum(diff)) - (total_a - total_b)
    scale_profiled = float(np.sum(diff)) - n * math.log(total_a / total_b) if n else 0.0

    level_a, level_b = c_a.sum(axis=0), c_b.sum(axis=0)
    n_level = a.n_by_level()
    diff_level = np.bincount(a.target_level, weights=diff, minlength=level_a.size)
    occupied = n_level > 0
    level_profiled = float(
        np.sum(
            diff_level[occupied] - n_level[occupied] * np.log(level_a[occupied] / level_b[occupied])
        )
    )
    leverage = float(np.sum(level_a[1:] - level_b[1:])) / n if n else 0.0

    calibration: dict[str, FloatArray] = {}
    raised: dict[str, float | None] = {}
    for table, by_level in ((a, level_a), (b, level_b)):
        with np.errstate(divide="ignore", invalid="ignore"):
            calibration[table.model] = np.where(occupied, by_level / np.maximum(n_level, 1), np.nan)
        n_raised = int(n_level[1:].sum())
        raised[table.model] = float(by_level[1:].sum()) / n_raised if n_raised else None

    temporal = float(np.sum(a.log_temporal_rate - b.log_temporal_rate)) - (total_a - total_b)
    spatial = a.spatial() - b.spatial()
    comp_a, comp_b = c_a.sum(axis=1), c_b.sum(axis=1)
    block_windows = []
    for index in range(a.n_windows):
        mine = a.target_window == index
        block_windows.append(
            {
                "issue_time": float(a.windows[index, 0]),
                "pooling": {
                    "log_rates": a.log_rate[mine].tolist(),
                    "benchmark_log_rates": b.log_rate[mine].tolist(),
                    "n_forecast": float(comp_a[index]),
                    "benchmark_n_forecast": float(comp_b[index]),
                },
            }
        )
    return GainTable(
        model=a.model,
        benchmark=b.model,
        n=n,
        gain=gain,
        gain_scale_profiled=scale_profiled,
        gain_level_profiled=level_profiled,
        leverage=leverage,
        temporal_gain=temporal,
        spatial_gain=spatial,
        window_gain=np.asarray(window_gain, dtype=np.float64),
        window_n=window_n,
        calibration_by_level=calibration,
        calibration_raised=raised,
        _block_windows=tuple(block_windows),
    )
