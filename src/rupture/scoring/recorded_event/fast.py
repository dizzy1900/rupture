"""The fast path of the recorded-event score: the exact pass's sums, done for less (ADR-0088).

Nothing here is a different model or a different score. Three sums are computed another way, and
every (target, earlier source) pair is still evaluated: there is no distance cut and no lumping.

**Time integrals and space-integrated rates.** The tapered Omori density is a positive mixture of
exponentials::

    exp(-u / tau) * (u + c)**(-p)
        = exp(-u / tau) / Gamma(p) * integral of s**(p - 1) * exp(-s * (u + c)) ds

with ``p = 1 + omega > 0``. Under ``s = exp(y)`` the integrand is analytic and falls off at both
ends, so the trapezoid rule converges geometrically in ``1 / step``: ``h(u)`` is the sum over modes
``m`` of ``w_m * exp(-r_m * u)`` to a relative error that :func:`omori_modes` measures and bounds
over every delay it will be used at. A sum over sources is then one number per mode::

    S_m(t) = sum over t_j < t of A_j * exp(-r_m * (t - t_j))

which decays between rows and jumps at each. One sweep in time order gives every
``sum_j A_j h(t - t_j)`` and every integral of it, at a cost of rows times modes, not of rows times
sources. All terms are positive, so no digits are lost to cancellation.

**Pairs.** The rate at a point still needs every source's distance. The sum is the exact pass's,
with one exponential of a sum of logarithms in place of two, in arrays that are reused.

**Kernel mass.** The boundary integral of :mod:`.geometry` is done on long pieces of the boundary
where the source is far from them, and by the exact routine's own rule on the short ones near it.

**No look-ahead, in any bit.** The sweep is sequential and each step works on arrays of one fixed
shape, so a value at ``t`` is made of the same operations whatever happens at or after ``t``. Pairs
and boundary pieces go through arrays of fixed shape, in time order, as in the exact pass. No matrix
product is used.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt
from scipy.special import gamma as gamma_function

from rupture.domain.fixed_blocks import in_fixed_blocks
from rupture.scoring.recorded_event.geometry import (
    MASS_ONLY,
    RadialRule,
    RegionGeometry,
    edge_panels,
)
from rupture.scoring.recorded_event.kernels import (
    EtasParameters,
    omori_density,
    omori_normaliser,
    radial_mass_slopes,
)

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]

NS_PER_DAY = 86_400e9
DEFAULT_OMORI_STEP = 0.35
"""Trapezoid step in the logarithm of the decay rate."""
MODE_TAIL = 1e-14
"""Relative weight of the modes left out at either end."""
MODE_TOLERANCE = 1e-7
"""Largest relative error of the mixture anywhere it is used. Declared before any timing."""
MAX_MODES = 4096
LONGEST_DELAY_DAYS = float(2**17)
"""The mixture holds for delays up to this, about 359 years; longer ones are refused.

A constant, not the span of the rows: a span read from the rows would let a later row change the
modes, and with them the bits of an earlier rate."""
SMALLEST_DENSITY = 1e-290
_CHECK_DELAYS = 512

BOUNDARY_LEVELS = 5
"""A boundary piece is halved up to this many times on its way down to ``max_edge``."""
FAR_RATIO = 2.0
"""A piece is far when the source is this many of its half-lengths from its middle. The rule's error
then falls as ``(2 + sqrt(3))**(-2 * nodes)``: 2e-14 at 12 nodes."""
_MASS_CHUNK = 256
MASS_AND_SLOPES = RadialRule(radial_mass_slopes, 3)
_NEAR_BATCH = 512


class ModeError(ValueError):
    """The mixture of exponentials does not reproduce the Omori density to its tolerance."""


# --------------------------------------------------------------------------- the Omori mixture
@dataclass(frozen=True, slots=True)
class OmoriModes:
    """``h(u) = sum_m weight_m * exp(-rate_m * u)`` for ``0 <= u <= longest``."""

    rate: FloatArray
    weight: FloatArray
    largest_error: float
    log_s: FloatArray
    """``ln(rate - 1 / tau)``, the variable of the trapezoid rule."""

    def __len__(self) -> int:
        return int(self.rate.size)


def omori_modes(
    p: EtasParameters, *, step: float = DEFAULT_OMORI_STEP, longest: float = LONGEST_DELAY_DAYS
) -> OmoriModes:
    """The mixture for delays up to ``longest`` days, checked against the density itself."""
    if not step > 0.0 or not longest > 0.0:
        msg = "the step and the longest delay must be positive"
        raise ValueError(msg)
    power = 1.0 + p.omega
    # Below ``low`` the integrand is s**power: relative to (u + c)**(-power) its integral is at most
    # (s * (longest + c))**power / Gamma(1 + power). Above ``high`` exp(-s * c) has fallen away.
    low = math.log(MODE_TAIL) / power - math.log(longest + p.c)
    high = math.log(1.3 * -math.log(MODE_TAIL) / p.c)
    count = math.ceil((high - low) / step) + 1
    if count > MAX_MODES:
        msg = f"omega={p.omega} needs {count} modes, more than {MAX_MODES}; use the exact method"
        raise ModeError(msg)
    y = low + step * np.arange(count, dtype=np.float64)
    s = np.exp(y)
    norm = float(gamma_function(power)) * omori_normaliser(p)
    weight = step * np.exp(power * y - s * p.c) / norm
    rate = s + 1.0 / p.tau

    delays = np.concatenate(([0.0], np.geomspace(1e-3 * min(p.c, longest), longest, _CHECK_DELAYS)))
    truth = omori_density(p, delays)
    mixed = np.exp(-rate[None, :] * delays[:, None]) * weight[None, :]
    # Where the taper makes the density subnormal, the density itself has few digits.
    usable = truth > SMALLEST_DENSITY
    error = float(np.max(np.abs(mixed.sum(axis=1)[usable] / truth[usable] - 1.0)))
    if not error <= MODE_TOLERANCE:
        msg = f"the Omori mixture is off by {error:.1e} (limit {MODE_TOLERANCE:.0e})"
        raise ModeError(msg)
    return OmoriModes(rate=rate, weight=weight, largest_error=error, log_s=y)


def _check_span(days: float) -> None:
    if days > LONGEST_DELAY_DAYS:
        msg = f"delays reach {days:.0f} days, past the mixture's {LONGEST_DELAY_DAYS:.0f}"
        raise ModeError(msg)


def _instants(
    start: FloatArray, end: FloatArray, source_days: FloatArray
) -> tuple[list[float], list[int], list[int], list[int]]:
    """The merged list of rows and interval ends: for each instant the time to the next one, the
    interval it opens a part of (-1 for none), and the range of rows at it."""
    _check_span(float(end[-1]) - float(source_days[0]))
    if np.any(end < start) or np.any(start[1:] < end[:-1]):
        msg = "intervals must be in time order and must not overlap"
        raise ValueError(msg)
    grid = np.unique(np.concatenate((source_days, start, end)))
    grid = grid[grid <= end[-1]]
    owner = np.searchsorted(start, grid, side="right") - 1
    owner[(owner >= 0) & (grid >= end[np.maximum(owner, 0)])] = -1
    return (
        np.diff(grid, append=grid[-1]).tolist(),
        owner.tolist(),
        np.searchsorted(source_days, grid, side="left").tolist(),
        np.searchsorted(source_days, grid, side="right").tolist(),
    )


def swept_masses(
    start: FloatArray,
    end: FloatArray,
    source_days: FloatArray,
    amplitude: FloatArray,
    modes: OmoriModes,
) -> FloatArray:
    """``sum_j A_j * integral over [start, end) of h(t - t_j) dt`` for intervals in time order.

    The intervals must not overlap. Between two neighbouring instants of the merged list of rows
    and interval ends no source begins, so the integral there is
    ``sum_m w_m / r_m * (1 - exp(-r_m * dt)) * S_m`` exactly.
    """
    out = np.zeros(start.size, dtype=np.float64)
    if start.size == 0 or source_days.size == 0:
        return out
    gaps, owners, first_row, stop_row = _instants(start, end, source_days)
    amplitudes = amplitude.tolist()
    integrated = modes.weight / modes.rate
    state = np.zeros(len(modes), dtype=np.float64)
    step = np.empty_like(state)
    for i, gap in enumerate(gaps):
        for j in range(first_row[i], stop_row[i]):
            state += amplitudes[j]
        # ``lost`` is exp(-r dt) - 1, exact however short the gap; state * (1 + lost) is the decay.
        lost = np.expm1(np.multiply(modes.rate, -gap, out=step), out=step)
        change = lost * state
        if owners[i] >= 0:
            out[owners[i]] -= float(np.add.reduce(change * integrated))
        state += change
    return out


def swept_rates(
    target_ns: IntArray, source_ns: IntArray, amplitude: FloatArray, modes: OmoriModes
) -> FloatArray:
    """``sum over s_j < t_i of A_j * h(t_i - s_j)`` for targets in time order, ties excluded."""
    out = np.zeros(target_ns.size, dtype=np.float64)
    if target_ns.size == 0 or source_ns.size == 0:
        return out
    _check_span((int(target_ns[-1]) - int(source_ns[0])) / NS_PER_DAY)
    grid = np.unique(np.concatenate((source_ns, target_ns)))
    grid = grid[grid <= target_ns[-1]]
    first_row = np.searchsorted(source_ns, grid, side="left").tolist()
    stop_row = np.searchsorted(source_ns, grid, side="right").tolist()
    first_target = np.searchsorted(target_ns, grid, side="left").tolist()
    stop_target = np.searchsorted(target_ns, grid, side="right").tolist()
    elapsed = (np.diff(grid, prepend=grid[0]) / NS_PER_DAY).tolist()
    amplitudes = amplitude.tolist()
    state = np.zeros(len(modes), dtype=np.float64)
    step = np.empty_like(state)
    for i, gap in enumerate(elapsed):
        state = state * np.exp(np.multiply(modes.rate, -gap, out=step), out=step)
        if stop_target[i] > first_target[i]:
            value = float(np.add.reduce(state * modes.weight))
            for k in range(first_target[i], stop_target[i]):
                out[k] = value
        for j in range(first_row[i], stop_row[i]):
            state += amplitudes[j]
    return out


# --------------------------------------------------------------------------- the pair sum
def pair_rates(  # noqa: PLR0917 - one recipe; columns of targets, then of sources
    tgt_ns: IntArray,
    tgt_xyz: FloatArray,
    src_ns: IntArray,
    src_xyz: FloatArray,
    src_delta: FloatArray,
    src_amplitude: FloatArray,
    *,
    parameters: EtasParameters,
    earth_radius_km: float | None,
    target_block: int,
    source_block: int,
    blocks: range,
) -> FloatArray:
    """The triggered rate at the targets of ``blocks``: every earlier source, none left out."""
    rates: FloatArray = pair_sums(
        tgt_ns,
        tgt_xyz,
        src_ns,
        src_xyz,
        src_delta,
        src_amplitude,
        parameters=parameters,
        earth_radius_km=earth_radius_km,
        target_block=target_block,
        source_block=source_block,
        blocks=blocks,
    )[0]
    return rates


PAIR_SUMS = 10


def pair_sums(  # noqa: PLR0915, PLR0917 - one recipe; columns of targets, then of sources
    tgt_ns: IntArray,
    tgt_xyz: FloatArray,
    src_ns: IntArray,
    src_xyz: FloatArray,
    src_delta: FloatArray,
    src_amplitude: FloatArray,
    *,
    parameters: EtasParameters,
    earth_radius_km: float | None,
    target_block: int,
    source_block: int,
    blocks: range,
    src_slopes: FloatArray | None = None,
) -> FloatArray:
    """The triggered rate ``sum_j v_j``, and with ``src_slopes`` what its derivatives are made of.

    ``src_slopes`` has three rows, a value per source each: its magnitude above the reference
    ``m_j``, and ``e_j`` and ``f_j``, the derivatives of its log weight in ``alpha`` and ``eta``.
    The result then has :data:`PAIR_SUMS` rows, the sums over ``j`` of ``v_j`` times: 1; ``m_j``;
    ``1 / (u + c)``; ``ln(u + c)``; ``u + c``; ``g``; ``g * m_j``; ``ln(r**2 + delta_j)``; ``e_j``;
    ``f_j``, with ``g = delta_j / (r**2 + delta_j)``. Without it only the first row is computed.

    ``src_amplitude`` carries the factor ``1 / I``. Every array has shape
    ``(target_block, source_block)``, the last source block filled up with rows of amplitude zero.
    A block that ends before its targets begin needs no mask, and whether it does is settled by
    rows before the first target of the block.
    """
    tb, sb = target_block, source_block
    n_src = src_ns.size
    n_blocks = math.ceil(n_src / sb)
    padded = n_blocks * sb
    s_ns = np.full(padded, np.iinfo(np.int64).max // 2, dtype=np.int64)
    s_ns[:n_src] = src_ns
    s_xyz = np.zeros((3, padded), dtype=np.float64)
    s_xyz[:, :n_src] = src_xyz.T
    s_delta = np.ones(padded, dtype=np.float64)
    s_delta[:n_src] = src_delta
    s_amp = np.zeros(padded, dtype=np.float64)
    s_amp[:n_src] = src_amplitude

    inverse_tau, c = 1.0 / parameters.tau, parameters.c
    time_power, space_power = 1.0 + parameters.omega, 1.0 + parameters.rho
    first, last = blocks.start * tb, min(tgt_ns.size, blocks.stop * tb)
    width = 1 if src_slopes is None else PAIR_SUMS
    out = np.zeros((width, max(last - first, 0)), dtype=np.float64)
    shape = (tb, sb)
    gap = np.empty(shape, dtype=np.int64)
    u, work, r2, term = (np.empty(shape, dtype=np.float64) for _ in range(4))
    log_u, log_r2 = u, r2
    if src_slopes is not None:
        log_u, log_r2 = (np.empty(shape, dtype=np.float64) for _ in range(2))
        s_slopes = np.zeros((3, padded), dtype=np.float64)
        s_slopes[:, :n_src] = src_slopes
    for block in blocks:
        i0, i1 = block * tb, min(tgt_ns.size, (block + 1) * tb)
        if i1 <= i0:
            break
        # A short block is filled up with copies of its first target, whose values are discarded.
        rows = np.arange(i0, i0 + tb)
        rows[rows >= i1] = i0
        t_ns, t_xyz = tgt_ns[rows][:, None], tgt_xyz[rows]
        opening = int(tgt_ns[i0])
        needed = math.ceil(int(np.searchsorted(src_ns, tgt_ns[i1 - 1], side="left")) / sb)
        total = np.zeros((width, tb), dtype=np.float64)
        for b in range(needed):
            sl = slice(b * sb, (b + 1) * sb)
            np.subtract(t_ns, s_ns[None, sl], out=gap)
            masked = int(s_ns[sl.stop - 1]) >= opening
            if masked:
                valid = gap > 0
                np.copyto(gap, np.int64(NS_PER_DAY), where=~valid)
            np.divide(gap, NS_PER_DAY, out=u)
            np.subtract(t_xyz[:, 0, None], s_xyz[0, None, sl], out=work)
            np.multiply(work, work, out=r2)
            for axis in (1, 2):
                np.subtract(t_xyz[:, axis, None], s_xyz[axis, None, sl], out=work)
                np.multiply(work, work, out=work)
                np.add(r2, work, out=r2)
            if earth_radius_km is not None:
                np.sqrt(r2, out=r2)
                np.multiply(r2, 0.5, out=r2)
                np.minimum(r2, 1.0, out=r2)
                angle = np.arcsin(r2, out=r2)
                np.multiply(angle, 2.0 * earth_radius_km, out=r2)
                np.multiply(r2, r2, out=r2)
            np.add(r2, s_delta[None, sl], out=r2)
            # Results are taken from what each function returns, never from the buffer it was given.
            in_space = np.log(r2, out=log_r2)
            np.multiply(in_space, -space_power, out=term)
            np.multiply(u, inverse_tau, out=work)
            np.subtract(term, work, out=term)
            np.add(u, c, out=u)
            in_time = np.log(u, out=log_u)
            np.multiply(in_time, time_power, out=work)
            np.subtract(term, work, out=term)
            value = np.exp(term, out=term)
            np.multiply(value, s_amp[None, sl], out=work)
            if masked:
                np.multiply(work, valid, out=work)
            total[0] += work.sum(axis=1)
            if src_slopes is None:
                continue
            m, e, f = (row[None, sl] for row in s_slopes)
            total[1] += np.multiply(work, m, out=term).sum(axis=1)
            total[2] += np.divide(work, u, out=term).sum(axis=1)
            total[3] += np.multiply(work, in_time, out=term).sum(axis=1)
            total[4] += np.multiply(work, u, out=term).sum(axis=1)
            near = np.divide(work, r2, out=term)
            np.multiply(near, s_delta[None, sl], out=term)
            total[5] += term.sum(axis=1)
            total[6] += np.multiply(term, m, out=term).sum(axis=1)
            total[7] += np.multiply(work, in_space, out=term).sum(axis=1)
            # Zero for a source at the reference level; a block of those adds an exact zero.
            if e.any() or f.any():
                total[8] += np.multiply(work, e, out=term).sum(axis=1)
                total[9] += np.multiply(work, f, out=term).sum(axis=1)
        out[:, i0 - first : i1 - first] = total[:, : i1 - i0]
    return out


# --------------------------------------------------------------------------- the kernel mass
@dataclass(frozen=True, slots=True)
class _Pieces:
    """One generation of boundary pieces, straight in the vertices' units, ``a`` to ``b``."""

    a: FloatArray
    b: FloatArray

    def halved(self) -> _Pieces:
        middle = 0.5 * (self.a + self.b)
        a = np.stack((self.a, middle), axis=1).reshape(-1, 2)
        return _Pieces(a, np.stack((middle, self.b), axis=1).reshape(-1, 2))


def _unit(points: FloatArray) -> FloatArray:
    lon, lat = np.radians(points[..., 0]), np.radians(points[..., 1])
    return np.stack((np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)), axis=-1)


def _slope(points: FloatArray, half: FloatArray) -> FloatArray:
    """The derivative of :func:`_unit` along a piece whose half-extent is ``half`` degrees."""
    lon, lat = np.radians(points[..., 0]), np.radians(points[..., 1])
    dlon, dlat = np.radians(half[..., 0]), np.radians(half[..., 1])
    x = -np.sin(lat) * np.cos(lon) * dlat - np.cos(lat) * np.sin(lon) * dlon
    y = -np.sin(lat) * np.sin(lon) * dlat + np.cos(lat) * np.cos(lon) * dlon
    return np.stack((x, y, np.cos(lat) * dlat), axis=-1)


def _generations(geometry: RegionGeometry, max_edge: float) -> list[_Pieces]:
    """The boundary cut into long pieces, then each halved until none exceeds ``max_edge``."""
    coarse = max_edge * 2 ** (BOUNDARY_LEVELS - 1)
    starts, _ = geometry.boundary(coarse)
    out = [_Pieces(starts, np.roll(starts, -1, axis=0))]
    while len(out) < BOUNDARY_LEVELS:
        out.append(out[-1].halved())
    return out


def fast_kernel_mass_in_region(
    lon: FloatArray,
    lat: FloatArray,
    delta: FloatArray,
    rho: float,
    geometry: RegionGeometry,
    *,
    nodes: int,
    max_edge: float,
) -> FloatArray:
    """:func:`~.geometry.kernel_mass_in_region`, with long boundary pieces where they are far.

    A source starts with the longest pieces. A piece far from it (:data:`FAR_RATIO`) is integrated
    by one Gauss-Legendre rule along the true curve; a near one is handed to its two halves. What
    is still near at ``max_edge`` goes to the exact routine's rule for close approaches.
    """
    masses = kernel_masses(
        lon, lat, delta, rho, geometry, nodes=nodes, max_edge=max_edge, radial=MASS_ONLY
    )
    return np.asarray(masses[0], dtype=np.float64)


def kernel_masses(
    lon: FloatArray,
    lat: FloatArray,
    delta: FloatArray,
    rho: float,
    geometry: RegionGeometry,
    *,
    nodes: int,
    max_edge: float,
    radial: RadialRule = MASS_AND_SLOPES,
) -> FloatArray:
    """:func:`fast_kernel_mass_in_region` for every output of ``radial``, one row each: by default
    the mass and its derivatives in ``ln delta`` and ``rho``."""
    if np.any(delta <= 0.0):
        msg = "delta must be positive"
        raise ValueError(msg)
    glx, glw = np.polynomial.legendre.leggauss(nodes)
    tables = [
        _far_table(g, glx, geometry.earth_radius_km) for g in _generations(geometry, max_edge)
    ]
    out = np.empty((radial.outputs, lon.size), dtype=np.float64)
    for first in range(0, lon.size, _MASS_CHUNK):
        rows = np.arange(first, first + _MASS_CHUNK)
        rows[rows >= lon.size] = first
        mass = _chunk_mass(
            lon[rows],
            lat[rows],
            delta[rows],
            rho,
            geometry,
            tables=tables,
            glx=glx,
            glw=glw,
            radial=radial,
        )
        out[:, first : first + _MASS_CHUNK] = mass[:, : lon.size - first]
    return out


@dataclass(frozen=True, slots=True)
class _FarTable:
    """A generation with its quadrature nodes: positions and slopes, ``(piece, node, axis)``."""

    at: FloatArray
    slope: FloatArray
    begin: FloatArray
    middle: FloatArray
    finish: FloatArray
    reach: FloatArray


def _far_table(pieces: _Pieces, glx: FloatArray, radius: float | None) -> _FarTable:
    centre, half = 0.5 * (pieces.a + pieces.b), 0.5 * (pieces.b - pieces.a)
    points = centre[:, None, :] + glx[None, :, None] * half[:, None, :]
    spread = np.broadcast_to(half[:, None, :], points.shape)
    if radius is None:
        zero = np.zeros((*points.shape[:2], 1), dtype=np.float64)
        at, slope = np.concatenate((points, zero), 2), np.concatenate((spread, zero), 2)
        flat = np.zeros((len(centre), 1), dtype=np.float64)
        begin, middle, finish = (np.concatenate((e, flat), 1) for e in (pieces.a, centre, pieces.b))
    else:
        at, slope = _unit(points), _slope(points, spread)
        begin, middle, finish = _unit(pieces.a), _unit(centre), _unit(pieces.b)
    reach = np.maximum(
        np.sqrt(np.sum((begin - middle) ** 2, axis=1)),
        np.sqrt(np.sum((finish - middle) ** 2, axis=1)),
    )
    return _FarTable(at, slope, begin, middle, finish, reach)


def _chunk_mass(
    lon: FloatArray,
    lat: FloatArray,
    delta: FloatArray,
    rho: float,
    geometry: RegionGeometry,
    *,
    tables: list[_FarTable],
    glx: FloatArray,
    glw: FloatArray,
    radial: RadialRule,
) -> FloatArray:
    radius = geometry.earth_radius_km
    n = lon.size
    if radius is None:
        here = np.stack((lon, lat, np.zeros_like(lon)), axis=1)
        east, north = np.tile([1.0, 0.0, 0.0], (n, 1)), np.tile([0.0, 1.0, 0.0], (n, 1))
    else:
        here = _unit(np.stack((lon, lat), axis=1))
        lo, la = np.radians(lon), np.radians(lat)
        east = np.stack((-np.sin(lo), np.cos(lo), np.zeros_like(lo)), axis=1)
        north = np.stack((-np.sin(la) * np.cos(lo), -np.sin(la) * np.sin(lo), np.cos(la)), axis=1)

    total = np.zeros((radial.outputs, n), dtype=np.float64)
    first = tables[0]
    source = np.repeat(np.arange(n), len(first.reach))
    piece = np.tile(np.arange(len(first.reach)), n)
    # Pairs stay sorted by source all the way down, so what follows a source moves none of its own.
    for generation, table in enumerate(tables):
        gap = here[source] - table.middle[piece]
        near = np.sqrt(np.sum(gap * gap, axis=1)) < FAR_RATIO * table.reach[piece]

        def far(s: FloatArray, q: FloatArray, table: _FarTable = table) -> FloatArray:
            i, k = s.astype(np.int64), q.astype(np.int64)
            sums = np.zeros((radial.outputs, i.size), dtype=np.float64)
            for node in range(glw.size):
                at, slope = table.at[k, node], table.slope[k, node]
                step = at - here[i]
                x = np.sum(step * east[i], axis=1)
                y = np.sum(step * north[i], axis=1)
                dx = np.sum(slope * east[i], axis=1)
                dy = np.sum(slope * north[i], axis=1)
                chord2 = np.sum(step * step, axis=1)
                if radius is None:
                    r2 = chord2
                else:
                    r2 = (2.0 * radius * np.arcsin(np.minimum(0.5 * np.sqrt(chord2), 1.0))) ** 2
                masses = radial.function(r2, delta[i], rho, earth_radius_km=radius)
                flat = x * x + y * y
                turning, flat = x * dy - y * dx, np.where(flat > 0.0, flat, 1.0)
                for o, mass in enumerate(masses):
                    sums[o] += glw[node] * mass * turning / flat
            return sums

        s_far, q_far = source[~near], piece[~near]
        pairs = (s_far.astype(np.float64), q_far.astype(np.float64))
        values = in_fixed_blocks(far, *pairs, pad=0.0, width=radial.outputs)
        for o in range(radial.outputs):
            total[o] += np.bincount(s_far, weights=values[o], minlength=n)
        source, piece = source[near], piece[near]
        if generation < len(tables) - 1:
            source = np.repeat(source, 2)
            piece = np.stack((2 * piece, 2 * piece + 1), axis=1).ravel()

    total += _near_mass(
        source,
        piece,
        tables[-1],
        delta,
        rho,
        radius,
        frame=(here, east, north),
        glx=glx,
        glw=glw,
        radial=radial,
    )
    return np.asarray(total / (2.0 * math.pi), dtype=np.float64)


def _near_mass(  # noqa: PLR0917 - the pairs, then what they are pairs of
    source: IntArray,
    piece: IntArray,
    leaf: _FarTable,
    delta: FloatArray,
    rho: float,
    radius: float | None,
    *,
    frame: tuple[FloatArray, FloatArray, FloatArray],
    glx: FloatArray,
    glw: FloatArray,
    radial: RadialRule,
) -> FloatArray:
    """The close pieces, by the exact routine's rule. ``frame`` is each source's place and axes."""
    here, east, north = frame
    total = np.zeros((radial.outputs, delta.size), dtype=np.float64)

    def plane(points: FloatArray, i: IntArray) -> tuple[FloatArray, FloatArray]:
        """``points`` in the plane about sources ``i``: east and north, kilometres."""
        step = points - here[i]
        x, y = np.sum(step * east[i], axis=1), np.sum(step * north[i], axis=1)
        if radius is None:
            return x, y
        chord = np.sqrt(np.sum(step * step, axis=1))
        r = 2.0 * radius * np.arcsin(np.minimum(0.5 * chord, 1.0))
        flat = np.sqrt(x * x + y * y)
        stretch = r / np.where(flat > 0.0, flat, 1.0)
        return x * stretch, y * stretch

    for begin in range(0, source.size, _NEAR_BATCH):
        # Always _NEAR_BATCH pairs, a short batch filled up with copies of its first one.
        pairs = np.arange(begin, begin + _NEAR_BATCH)
        pairs[pairs >= source.size] = begin
        i, k = source[pairs], piece[pairs]
        a, b, c = (plane(point[k], i) for point in (leaf.begin, leaf.finish, leaf.middle))
        values, pair_of = edge_panels(
            a, b, c, delta[i], rho, radius, glx=glx, glw=glw, radial=radial
        )
        real = pair_of < source.size - begin
        into = i[pair_of[real]]
        for o in range(radial.outputs):
            total[o] += np.bincount(into, weights=values[o][real], minlength=delta.size)
    return total
