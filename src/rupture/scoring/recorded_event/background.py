"""E2's background: part uniform, part a smoothed map of training events (ADR-0092).

::

    mu(x) = mu * [ 1 - w_b + w_b * |A| * K(x) ]
    K(x)  = sum_j pi_j g(r_j(x)) / sum_j pi_j P_j
    g(r)  = exp(-r**2 / (2 sigma**2)) / (2 pi sigma**2)

``mu`` is per day and square kilometre as everywhere in the engine, ``pi_j`` the probability that
training event ``j`` is background under E1, ``r`` the great-circle distance and ``P_j`` the
integral of ``g`` about event ``j`` over the region ``A``. ``K`` therefore integrates to one over
``A`` whatever ``sigma`` is, ``mu(x)`` to ``mu * |A|``, and neither ``w_b`` nor ``sigma`` moves a
compensator.

**Leave-one-out.** At a target that is itself in the map, its own term is taken out of both sums,
so what is left still integrates to one.

**No look-ahead.** A map holds its cutoff and refuses an event at or after it. Nothing here is read
from the catalogue but the targets' positions, and targets outside the map go through arrays of one
fixed shape. *Inside* the training period a map does see events later than a target: that is what
the design asks of a fit, and why :func:`~.score.evaluate` wants ``in_sample=True`` there.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt
from scipy.special import gammainc

from rupture.scoring.recorded_event.fast import kernel_masses
from rupture.scoring.recorded_event.geometry import (
    RadialRule,
    RegionGeometry,
    exact_kernel_masses,
)

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]

SPHERE_TERMS = 8
"""Terms of ``sin(z) / z`` in the Gaussian's radial mass, ``z = r / Re``. The first one left out
is below 3e-15 for ``z <= 1``, that is for regions up to 6,400 km from any event."""
REACH_IN_SIGMA = 10.0
"""The fast sum skips pairs of blocks further apart than this. A term left out is below 2e-22 of a
kernel's peak."""
MAP_BLOCK = 512
TARGET_BLOCK = 128


@dataclass(frozen=True, eq=False)
class BackgroundMap:
    """Training events and their fixed weights. ``row`` is each one's row in the catalogue."""

    row: IntArray
    days: FloatArray
    lon: FloatArray
    lat: FloatArray
    weight: FloatArray
    cutoff_days: float

    def __post_init__(self) -> None:
        columns = (self.row, self.days, self.lon, self.lat, self.weight)
        if any(c.ndim != 1 or c.size != self.row.size for c in columns) or self.row.size < 2:
            msg = "a background map needs two events or more, in columns of equal length"
            raise ValueError(msg)
        if np.any(np.diff(self.row) <= 0) or self.row[0] < 0:
            msg = "a background map's rows must be distinct and in the catalogue's order"
            raise ValueError(msg)
        if not all(np.all(np.isfinite(c)) for c in columns[1:]):
            msg = "a background map's columns must be finite"
            raise ValueError(msg)
        if not np.all(self.days < self.cutoff_days):
            msg = f"a background map holds an event at or after its cutoff, day {self.cutoff_days}"
            raise ValueError(msg)
        if np.any(self.weight < 0.0) or np.any(self.weight > 1.0):
            msg = "a background map's weights are probabilities"
            raise ValueError(msg)
        if np.count_nonzero(self.weight) < 2:
            msg = "a background map needs two events of positive weight, to leave one out"
            raise ValueError(msg)

    def __len__(self) -> int:
        return int(self.row.size)

    def places_of(self, rows: IntArray) -> IntArray:
        """Where each catalogue row sits in the map, -1 for one that is not in it."""
        at = np.minimum(np.searchsorted(self.row, rows), len(self) - 1)
        return np.where(self.row[at] == rows, at, -1).astype(np.int64)

    def check_rows(self, days: FloatArray, lon: FloatArray, lat: FloatArray) -> None:
        """Refuse a catalogue whose rows are not the ones the map was made of."""
        ours, theirs = (self.days, self.lon, self.lat), (days, lon, lat)
        if self.row[-1] >= days.size or not all(
            np.array_equal(a, b[self.row]) for a, b in zip(ours, theirs, strict=True)
        ):
            msg = "the background map was made of other rows than this catalogue's"
            raise ValueError(msg)


@dataclass(frozen=True, slots=True)
class SmoothedBackground:
    """The map with E2's two parameters: ``share`` is ``w_b``, ``sigma`` is in kilometres."""

    map: BackgroundMap
    share: float
    sigma: float

    def __post_init__(self) -> None:
        if not 0.0 <= self.share <= 1.0:
            msg = f"w_b must lie in [0, 1], got {self.share}"
            raise ValueError(msg)
        if not (self.sigma > 0.0 and math.isfinite(self.sigma)):
            msg = f"sigma must be positive and finite, got {self.sigma}"
            raise ValueError(msg)


# --------------------------------------------------------------------------- the normalisation
def gaussian_mass(
    r2: FloatArray, variance: FloatArray, _: float = 0.0, *, earth_radius_km: float | None = None
) -> tuple[FloatArray, FloatArray]:
    """Mass of ``g`` within distance ``r``, and its derivative in ``ln sigma``.

    On a sphere the area element is ``Re * sin(r / Re)``. With ``t = r**2 / (2 sigma**2)`` and the
    sine's series, term ``n`` is ``(-1)**n * n! / (2 n + 1)! * (2 sigma**2 / Re**2)**n *
    P(n + 1, t)``, ``P`` the regularised incomplete gamma function. The top one is computed and
    the others follow by ``P(n, t) = P(n + 1, t) + t**n * exp(-t) / n!``, a sum of positive terms.
    """
    t = r2 / (2.0 * variance)
    if earth_radius_km is None:
        tail = np.exp(-t)
        return -np.expm1(-t), -2.0 * t * tail
    ratio = 2.0 * variance / earth_radius_km**2
    top = SPHERE_TERMS - 1
    below = np.asarray(gammainc(top + 1.0, t), dtype=np.float64)
    steps = [np.exp(-t)]  # t**n exp(-t) / n!
    for n in range(1, SPHERE_TERMS):
        steps.append(steps[-1] * t / n)
    mass, slope = np.zeros_like(t), np.zeros_like(t)
    for n in range(top, -1, -1):
        size = (-1.0) ** n * math.factorial(n) / math.factorial(2 * n + 1) * ratio**n
        mass += size * below
        slope += size * (2.0 * n * below - 2.0 * t * steps[n])
        below = below + steps[n]
    return mass, slope


GAUSSIAN = RadialRule(gaussian_mass, 2)


def map_masses(
    lon: FloatArray,
    lat: FloatArray,
    sigma: float,
    geometry: RegionGeometry,
    *,
    nodes: int,
    max_edge: float,
    fast: bool,
) -> FloatArray:
    """``P_j`` and its derivative in ``ln sigma``, one row each."""
    route = kernel_masses if fast else exact_kernel_masses
    variance = np.full(lon.size, sigma * sigma)
    return route(lon, lat, variance, 0.0, geometry, nodes=nodes, max_edge=max_edge, radial=GAUSSIAN)


# --------------------------------------------------------------------------- the sums
def _exponents(
    a: FloatArray, b: FloatArray, sigma: float, earth_radius_km: float | None
) -> FloatArray:
    """``r**2 / (2 sigma**2)`` for every pair of a row of ``a`` and a row of ``b``."""
    work = np.subtract(a[:, 0, None], b[None, :, 0])
    r2 = np.multiply(work, work)
    for axis in (1, 2):
        np.subtract(a[:, axis, None], b[None, :, axis], out=work)
        np.multiply(work, work, out=work)
        np.add(r2, work, out=r2)
    if earth_radius_km is not None:
        # Results are taken from what each function returns, never from the buffer it was given.
        half = np.multiply(np.sqrt(r2, out=work), 0.5, out=work)
        angle = np.arcsin(np.minimum(half, 1.0, out=half), out=work)
        r2 = np.multiply(angle, angle, out=r2)
        return np.multiply(r2, 2.0 * (earth_radius_km / sigma) ** 2, out=r2)
    return np.multiply(r2, 0.5 / sigma**2, out=r2)


def _sums_at(  # noqa: PLR0917 - targets, then the map
    at: FloatArray,
    left_out: IntArray,
    places: FloatArray,
    weight: FloatArray,
    sigma: float,
    earth_radius_km: float | None,
) -> FloatArray:
    """``sum_j pi_j e_j`` and ``sum_j pi_j e_j t_j`` with ``e = exp(-t)``: every pair, evaluated.

    Always ``TARGET_BLOCK`` targets at once, a short block filled up with its first one."""
    out = np.empty((2, len(at)), dtype=np.float64)
    for first in range(0, len(at), TARGET_BLOCK):
        rows = np.arange(first, first + TARGET_BLOCK)
        rows[rows >= len(at)] = first
        total = np.zeros((2, TARGET_BLOCK), dtype=np.float64)
        for begin in range(0, len(places), MAP_BLOCK):
            block = slice(begin, begin + MAP_BLOCK)
            t = _exponents(at[rows], places[block], sigma, earth_radius_km)
            term = np.exp(-t) * weight[None, block]
            own = left_out[rows] - begin
            mine = np.flatnonzero((own >= 0) & (own < term.shape[1]))
            term[mine, own[mine]] = 0.0
            total[0] += term.sum(axis=1)
            total[1] += (term * t).sum(axis=1)
        out[:, first : first + TARGET_BLOCK] = total[:, : len(at) - first]
    return out


def _spatial_order(places: FloatArray) -> IntArray:
    """Rows along a Z-shaped curve through a grid of 1024 cells a side."""
    low, span = places.min(axis=0), np.ptp(places, axis=0)
    cell = ((places - low) / max(float(span.max()), 1e-300) * 1023.0).astype(np.int64)
    code = np.zeros(len(places), dtype=np.int64)
    for bit in range(10):
        for axis in range(3):
            code |= ((cell[:, axis] >> bit) & 1) << (3 * bit + axis)
    return np.argsort(code, kind="stable")


def _sums_within(
    places: FloatArray, weight: FloatArray, sigma: float, earth_radius_km: float | None
) -> FloatArray:
    """:func:`_sums_at` of every map event over all the others, each pair evaluated once.

    Blocks of neighbours that are too far apart to matter are skipped. The arrays depend on the map
    alone, which no later row can change."""
    order = _spatial_order(places)
    x, w = places[order], weight[order]
    blocks = [slice(i, i + MAP_BLOCK) for i in range(0, len(x), MAP_BLOCK)]
    centre = [x[b].mean(axis=0) for b in blocks]
    spread = [
        float(np.sqrt(((x[b] - c) ** 2).sum(axis=1).max()))
        for b, c in zip(blocks, centre, strict=True)
    ]
    reach = REACH_IN_SIGMA * sigma
    if earth_radius_km is not None:
        reach = 2.0 * math.sin(min(reach / earth_radius_km, math.pi) / 2.0)
    out = np.zeros((2, len(x)), dtype=np.float64)
    for i, a in enumerate(blocks):
        for j in range(i, len(blocks)):
            b = blocks[j]
            gap = float(np.sqrt(((centre[i] - centre[j]) ** 2).sum()))
            if gap - spread[i] - spread[j] > reach:
                continue
            t = _exponents(x[a], x[b], sigma, earth_radius_km)
            e = np.exp(-t)
            if i == j:
                np.fill_diagonal(e, 0.0)
            bent = np.multiply(e, t, out=t)
            for o, kernel in enumerate((e, bent)):
                if j > i:
                    out[o, b] += (kernel * w[a, None]).sum(axis=0)
                out[o, a] += np.multiply(kernel, w[None, b], out=kernel).sum(axis=1)
    back = np.empty_like(out)
    back[:, order] = out
    return back


def background_factor(
    background: SmoothedBackground,
    target_row: IntArray,
    target_places: FloatArray,
    map_places: FloatArray,
    geometry: RegionGeometry,
    *,
    nodes: int,
    max_edge: float,
    fast: bool,
) -> tuple[FloatArray, FloatArray]:
    """``B = 1 - w_b + w_b |A| K`` at each target, and ``dB`` in ``w_b`` and ``ln sigma``.

    Positions are as :func:`~.score._positions` gives them. ``fast`` changes how the sums are done,
    not what they are.
    """
    held, sigma, w = background.map, background.sigma, background.share
    mass, mass_slope = map_masses(
        held.lon, held.lat, sigma, geometry, nodes=nodes, max_edge=max_edge, fast=fast
    )
    place = held.places_of(target_row)
    inside = place >= 0
    radius = geometry.earth_radius_km
    sums = np.empty((2, target_row.size), dtype=np.float64)
    if fast and inside.any():
        sums[:, inside] = _sums_within(map_places, held.weight, sigma, radius)[:, place[inside]]
        rest = np.flatnonzero(~inside)
    else:
        rest = np.arange(target_row.size)
    sums[:, rest] = _sums_at(
        target_places[rest], place[rest], map_places, held.weight, sigma, radius
    )
    own = np.where(inside, held.weight[place], 0.0)
    whole = float(np.sum(held.weight * mass)) - own * mass[place]
    whole_slope = float(np.sum(held.weight * mass_slope)) - own * mass_slope[place]
    # An event with most of the weight takes the digits with it when it is subtracted: sum anew.
    parts = held.weight * mass
    for k in np.flatnonzero(parts > 0.5 * parts.sum()):
        whole[place == k] = np.sum(np.delete(parts, k))
        whole_slope[place == k] = np.sum(np.delete(held.weight * mass_slope, k))
    if not np.all(whole > 0.0):
        msg = "a background map has no mass left in the region without one of its events"
        raise ValueError(msg)
    scale = geometry.area_km2() / (2.0 * math.pi * sigma**2)
    relative = scale * sums[0] / whole  # |A| K
    bent = scale * (2.0 * sums[1] - 2.0 * sums[0]) / whole - relative * whole_slope / whole
    return 1.0 - w + w * relative, np.stack((relative - 1.0, w * bent))


__all__ = [
    "GAUSSIAN",
    "BackgroundMap",
    "SmoothedBackground",
    "background_factor",
    "gaussian_mass",
    "map_masses",
]
