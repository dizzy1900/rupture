"""SYNTHETIC. IMP-MEAN, IMP-RANK, RANK-T and DOM-T of stage 2, one schedule at a time, on counts.

On Bed T every window has a history of its own, so every schedule has its own reference sets. They
arrive here as arrays of counts, and the tests are stage 1's :class:`LawBatch` unedited: this module
only gives it the sets instead of letting it draw them. Nothing is judged here.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from functools import cached_property

import numpy as np
from numpy.typing import NDArray
from scipy.special import ndtri

from rupture.scoring import rank
from rupture.scoring.calibration.rows import ONE_LAW_POOL, LawBatch, Streams
from rupture.scoring.calibration.stage2_bounds import Flags
from rupture.scoring.calibration.stage2_frozen import Stage2, find, number

IntArray = NDArray[np.int64]
FloatArray = NDArray[np.float64]
BoolArray = NDArray[np.bool_]

Extend = Callable[[BoolArray], IntArray]
"""The further catalogues of the marked windows, one row of counts for each, in order."""

POOLED = "pooled"
"""The challenger ``sqrt(mu_w C)``: its difference from the baseline changes sign."""

_COMPONENTS = (
    "total",
    "location",
    "location_low",
    "location_high",
    "dispersion",
    "dispersion_low",
    "dispersion_high",
    "single",
)


def extension_histogram(near: BoolArray, further: IntArray, size: int) -> IntArray:
    """Further catalogues of the marked windows as ``(W, n)``, with dummies of count 0 elsewhere.

    :meth:`CountReference.named_windows` needs every row to grow by ``size``. A window that is not
    near the threshold is masked there, so its dummies cannot name it.
    """
    if further.shape != (int(near.sum()), size):
        msg = f"expected {int(near.sum())} further sets of {size}, got {further.shape}"
        raise ValueError(msg)
    width = int(further.max(initial=0)) + 1
    out = np.zeros((near.size, width), dtype=np.int64)
    out[~near, 0] = size
    for w, row in zip(np.flatnonzero(near), further, strict=True):
        out[w] = np.bincount(row, minlength=width)
    return out


class ScheduleTests(LawBatch):
    """Stage 1's tests for schedule ``s`` of a Bed T batch, on reference sets made elsewhere."""

    def __init__(
        self,
        streams: Streams,
        s: int,
        *,
        counts: IntArray,
        mu: FloatArray,
        centre: float,
        sets: IntArray,
        extend: Extend,
    ) -> None:
        # LawBatch.__init__ would draw the sets from a law of independent windows.
        n_windows = streams.config.n_windows
        self.streams, self.name, self.region = streams, str(s), ""
        self.pool_size = ONE_LAW_POOL
        self.size = streams.frozen.reference_size(streams.config.level, n_windows)
        if sets.shape != (n_windows, self.size) or counts.shape != (n_windows,):
            msg = f"expected {n_windows} windows of {self.size}, got {sets.shape}, {counts.shape}"
            raise ValueError(msg)
        self.single_on = rank.single_window_available(self.size, n_windows)
        self.reference = rank.CountReference.from_counts(sets)
        self.observed = counts[None, :]
        self._pooled_signs = np.sign(centre - mu).astype(np.int64)
        self.signs = {POOLED: self._pooled_signs}
        self._extend = extend
        self.near = self.reference.needs_extension(counts)

    @cached_property
    def _extension(self) -> IntArray:
        full = self.streams.frozen.extended_size(self.streams.config.n_windows)
        return extension_histogram(self.near, self._extend(self.near), full - self.size)

    @cached_property
    def named(self) -> BoolArray:
        """The single-window component, shared by both forms: it has no random part."""
        return super().single_window(self.observed)

    def single_window(self, observed: IntArray) -> BoolArray:
        if observed is not self.observed:
            msg = "a schedule's extended sets belong to its own observation"
            raise ValueError(msg)
        return self.named

    def seed_free(self, challengers: tuple[int, ...], levels: tuple[float, ...]) -> Flags:
        """RANK-T: the components, and the test of B's law for each challenger at each level."""
        components = self.consistency(self.observed)
        out = {name: np.asarray(getattr(components, name)) for name in _COMPONENTS}
        z = self.reference.pooled(self.observed)[0]
        signed = self.reference.signed_location(self.observed, self._pooled_signs)
        for at in levels:
            for j in challengers:
                out[f"b_law:{j}@{at:g}"] = self.rejects_location(z, high=j > 0, at=at)
            out[f"b_law:{POOLED}@{at:g}"] = self.rejects(
                signed, lambda law: law.signed[POOLED], high=True, at=at
            )
        return out

    def randomised_form(self, challengers: tuple[int, ...], at: float) -> tuple[Flags, float]:
        """IMP-RANK: the same with recorded uniforms, and ``sum_w z_w z_{w+1}``."""
        uniforms = self._open("pit").random(self.observed.shape)
        location, components = self.randomised(self.observed, uniforms)
        below, equal = self.reference.ranks(self.observed)
        z = rank.randomised_scores(below, equal, self.size, uniforms)[0]
        limit = float(ndtri(1.0 - at))
        out = {
            f"randomised|{name}": np.asarray(getattr(components, name))
            for name in ("total", "location", "dispersion", "single")
        }
        for j in challengers:
            out[f"randomised|b_law:{j}"] = location * np.sign(j) >= limit
        signed = (self._pooled_signs * z).sum() / np.sqrt(z.size)
        out[f"randomised|b_law:{POOLED}"] = np.array([signed >= limit])
        return out, float((z[:-1] * z[1:]).sum())


def b_law_steps(frozen: Stage2) -> tuple[int, ...]:
    """Lattice steps of the challengers whose ratio to the baseline is constant."""
    text = frozen.row("RANK-T")["challengers_for_test_of_B_law"]
    return tuple(int(j) for j in re.findall(r"10\^\((-?\d+)/20\)", text))


def b_law_levels(frozen: Stage2) -> tuple[float, ...]:
    """0.05 and the level that "two of three" uses."""
    names = [name for name in frozen.row("RANK-T")["pass_if"] if name.startswith("test_of_B_law_")]
    return (rank.DEFAULT_ALPHA, *(float(name.rpartition("_")[2]) for name in names))


def kish_effective_windows(counts: IntArray) -> float:
    """``(sum n)^2 / sum n^2``; 0 for a schedule without events."""
    squares = int((counts**2).sum())
    return int(counts.sum()) ** 2 / squares if squares else 0.0


# ---------------------------------------------------------------- IMP-MEAN
def imp_mean(frozen: Stage2, sets: IntArray, mu: FloatArray) -> dict[str, float]:
    """One schedule's set means against its exact conditional means, as sums over windows."""
    allowed = number(frozen.row("IMP-MEAN")["pass_if"], r"\| <= (\d+) standard errors")
    means = sets.mean(axis=1)
    squared_errors = sets.var(axis=1, ddof=1) / sets.shape[1]
    within = np.abs(means - mu) <= allowed * np.sqrt(squared_errors)
    return {
        "imp_mean|windows": int(mu.size),
        "imp_mean|windows_within": int(within.sum()),
        "imp_mean|sum_of_set_means": float(means.sum()),
        "imp_mean|sum_of_mu": float(mu.sum()),
        "imp_mean|sum_of_squared_errors": float(squared_errors.sum()),
    }


def imp_mean_schedules(frozen: Stage2) -> int:
    return int(number(frozen.row("IMP-MEAN")["cells"], r"first (\d+) schedules"))


# ---------------------------------------------------------------- DOM-T
DOM_PLANTED, DOM_LOWER, DOM_COUNTS = "planted_magnitude", "lower_magnitude", "half_in_one_window"
DOM_RULES = (DOM_PLANTED, DOM_LOWER, DOM_COUNTS)
"""The rule with a consequence, then the two that are published without one."""


def dominated(
    frozen: Stage2, exponents: str, counts: IntArray, largest: FloatArray
) -> dict[str, BoolArray]:
    """Which schedules each rule selects. Both arrays are ``(S, W)``, ``largest`` in magnitude."""
    spec = frozen.row("DOM-T")
    planted = frozen.temporal_law(exponents).planted_magnitude
    above = number(spec["which"], r"target threshold \+ ([\d.]+)\)")
    lower = number(spec["also_published_without_consequence"], r"target threshold \+ ([\d.]+) or")
    find(spec["also_published_without_consequence"], r"(at least half) of all target events")
    least = number(spec["also_published_without_consequence"], r"and at least (\d+)\.")
    magnitude, most = largest.max(axis=1), counts.max(axis=1)
    return {
        DOM_PLANTED: magnitude >= planted,
        DOM_LOWER: magnitude >= round(planted - above + lower, 6),
        DOM_COUNTS: (2 * most >= counts.sum(axis=1)) & (most >= least),
    }
