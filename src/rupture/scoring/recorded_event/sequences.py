"""One productivity state for each sequence, in the recorded-event score (ADR-0106).

``experiments/_sequence-measurement/plan.md`` section 1 defines everything here. In the zone of an
open sequence, at age ``u`` days, with ``R`` the base's triggered rate::

    B, does not adapt    mu + f(u) R
    A, adapts            mu + m(t) R,    m = c f(u) (1 + psi N) / (1 + psi L), held to a limit

``N`` counts the sequence's targets so far credited to triggering, ``L`` the recordable triggered
events expected in its zone. Everywhere else A and B are the base itself.

**Forward only.** A row opens a sequence or not by what came before it. A zone changes when a
neighbour opens or closes, for later times only. A target and its share of the expected count are
given to a sequence by one polygon. As in the engine, no array whose shape depends on a later row
enters a number at an earlier instant.

**The mass of a kernel inside a zone** is the engine's boundary integral for sources up to
:data:`FAR_KM` from the zone's centre. Farther ones are summed over nodes in the zone that integrate
every polynomial of degree :data:`NODE_DEGREE` exactly.

The base needs an even background: the expected number of background events in a zone cancels in
every gain, but a map's is not worked out here, so a base with a map is refused.
"""

from __future__ import annotations

import functools
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
import numpy.typing as npt
from scipy.optimize import nnls

from rupture.domain.fixed_blocks import in_fixed_blocks
from rupture.domain.recorded_events import BinnedMagnitudeLaw, LevelSteps
from rupture.scoring.recorded_event.fast import (
    FAR_RATIO,
    OmoriModes,
    _far_table,
    _Pieces,
    fast_kernel_mass_in_region,
    omori_modes,
    pair_rates,
)
from rupture.scoring.recorded_event.geometry import (
    EARTH_RADIUS_KM,
    RegionGeometry,
    haversine_km,
)
from rupture.scoring.recorded_event.kernels import branching_ratio, omori_cdf, radial_mass
from rupture.scoring.recorded_event.model import IntensityModel
from rupture.scoring.recorded_event.score import (
    NS_PER_DAY,
    EngineOptions,
    RecordedCatalogue,
    _build_sources,
    _check_read_limit,
    _check_rows,
    _pieces,
    _positions,
    _source_weights,
    _Sources,
)

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]
BoolArray = npt.NDArray[np.bool_]
Point = tuple[float, float]

ZONE_CORNERS = 24
DIVIDE_REACH_KM = 150.0
MAGNITUDE_TOLERANCE = 1e-9
MASS_NODES = 8
"""Gauss-Legendre order of the boundary integral: its error falls as ``(2 + sqrt(3))**-16``."""
PIECE_DEG = 0.3
FAN_DEG = 0.08
CLEAR_BLOCK = 128
FAR_KM = 300.0
NODE_DEGREE = 10
FACTOR_RANGE = (0.2, 5.0)
SCALES = (0.8, 0.9, 1.0, 1.1, 1.25)
PSIS = (0.0, 0.01, 0.03, 0.1, 0.3, 1.0)
FAST = EngineOptions(method="fast")


# --------------------------------------------------------------------------- the forward rule
@dataclass(frozen=True, slots=True)
class SequenceRule:
    """What opens a sequence, how far and how long it reaches, and which ages count."""

    magnitude: float = 5.0
    radius_km: float = 100.0
    days: float = 30.0
    state_from: float = 0.01
    score_from: float = 0.04
    ages: tuple[float, float] = (1.0, 7.0)


@dataclass(frozen=True, slots=True)
class OpenedSequence:
    """A sequence: the row that opened it, and until when it is open."""

    number: int
    row: int
    opens: float
    opens_ns: int
    lon: float
    lat: float
    bin_index: int
    rule: SequenceRule

    @property
    def closes(self) -> float:
        return self.opens + self.rule.days

    @property
    def closes_ns(self) -> int:
        return self.opens_ns + round(self.rule.days * NS_PER_DAY)


def open_sequences(
    catalogue: RecordedCatalogue, law: BinnedMagnitudeLaw, rule: SequenceRule
) -> tuple[OpenedSequence, ...]:
    """Every sequence, by the forward rule: each row is judged by the ones before it alone."""
    large = catalogue.recorded_rows() & (
        law.m_ref + law.delta_m * catalogue.bin_index >= rule.magnitude - MAGNITUDE_TOLERANCE
    )
    out: list[OpenedSequence] = []
    for row in np.flatnonzero(large).tolist():
        ns, lon, lat = int(catalogue.time_ns[row]), catalogue.lon[row], catalogue.lat[row]
        covered = any(
            ns <= s.closes_ns and _apart(s.lon, s.lat, float(lon), float(lat)) <= rule.radius_km
            for s in out[::-1]
        )
        if not covered:
            out.append(
                OpenedSequence(
                    number=len(out), row=row, opens=float(catalogue.days[row]), opens_ns=ns,
                    lon=float(lon), lat=float(lat), bin_index=int(catalogue.bin_index[row]),
                    rule=rule,
                )
            )  # fmt: skip
    return tuple(out)


def _apart(lon0: float, lat0: float, lon1: float, lat1: float) -> float:
    return float(haversine_km(lon0, lat0, lon1, lat1))


# --------------------------------------------------------------------------- the zones
@dataclass(frozen=True)
class Zone:
    """The part of the region that is one sequence's, for times ``start < t <= end``."""

    sequence: int
    start: float
    end: float
    start_ns: int
    end_ns: int
    corners: tuple[Point, ...]
    """Empty where nothing of the region is left."""

    def geometry(self) -> RegionGeometry | None:
        return RegionGeometry(self.corners) if len(self.corners) >= 3 else None


def _kept_side(polygon: list[Point], a: Point, b: Point) -> list[Point]:
    """``polygon`` cut by the line from ``a`` to ``b``: what lies on its left.

    Parts that fall apart stay joined by edges walked both ways, which neither the even-odd rule nor
    an integral round the boundary sees.
    """

    def left(p: Point) -> float:
        return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])

    out: list[Point] = []
    for p, q in zip(polygon, polygon[1:] + polygon[:1], strict=True):
        u, v = left(p), left(q)
        if u >= 0.0:
            out.append(p)
        if (u >= 0.0) != (v >= 0.0):
            s = u / (u - v)
            out.append((p[0] + s * (q[0] - p[0]), p[1] + s * (q[1] - p[1])))
    return [
        p for p, q in zip(out, out[-1:] + out[:-1], strict=True)
        if abs(p[0] - q[0]) + abs(p[1] - q[1]) > 1e-10
    ]  # fmt: skip


def _point_at(lon: float, lat: float, distance_km: float, bearing: float) -> Point:
    y0, angle = math.radians(lat), distance_km / EARTH_RADIUS_KM
    z = math.sin(y0) * math.cos(angle) + math.cos(y0) * math.sin(angle) * math.cos(bearing)
    turn = math.atan2(
        math.sin(bearing) * math.sin(angle) * math.cos(y0), math.cos(angle) - math.sin(y0) * z
    )
    return lon + math.degrees(turn), math.degrees(math.asin(z))


def _disc(lon: float, lat: float, radius_km: float) -> list[Point]:
    """The corners at ``radius_km``, one due north, counter-clockwise."""
    turn = -2.0 * math.pi / ZONE_CORNERS
    return [_point_at(lon, lat, radius_km, turn * k) for k in range(ZONE_CORNERS)]


def _length(v: FloatArray) -> float:
    return math.sqrt(math.fsum(float(c) * float(c) for c in v))


def _divide(mine: OpenedSequence, other: OpenedSequence) -> tuple[Point, Point]:
    """The line between two first events, with the first one on its left."""
    x0, y0, x1, y1 = map(math.radians, (mine.lon, mine.lat, other.lon, other.lat))
    a = np.array([math.cos(y0) * math.cos(x0), math.cos(y0) * math.sin(x0), math.sin(y0)])
    b = np.array([math.cos(y1) * math.cos(x1), math.cos(y1) * math.sin(x1), math.sin(y1)])
    middle = (a + b) / _length(a + b)
    along = (b - a) / _length(b - a)
    across = np.array(
        [
            middle[1] * along[2] - middle[2] * along[1],
            middle[2] * along[0] - middle[0] * along[2],
            middle[0] * along[1] - middle[1] * along[0],
        ]
    )  # to the left of someone going from mine to other
    angle = DIVIDE_REACH_KM / EARTH_RADIUS_KM
    ends = []
    for sign in (-1.0, 1.0):
        p = math.cos(angle) * middle + sign * math.sin(angle) * across
        ends.append((math.degrees(math.atan2(p[1], p[0])), math.degrees(math.asin(p[2]))))
    return ends[0], ends[1]


def zones_of(
    sequences: Sequence[OpenedSequence], geometry: RegionGeometry
) -> dict[int, tuple[Zone, ...]]:
    """Each sequence's zone, cut anew whenever a neighbour opens or closes."""
    if geometry.earth_radius_km != EARTH_RADIUS_KM:
        msg = "zones are drawn on the sphere"
        raise ValueError(msg)
    out: dict[int, tuple[Zone, ...]] = {}
    for s in sequences:
        near = [
            o for o in sequences
            if o.number != s.number and o.opens_ns <= s.closes_ns and o.closes_ns >= s.opens_ns
            and _apart(s.lon, s.lat, o.lon, o.lat) < 2.0 * s.rule.radius_km
        ]  # fmt: skip
        whole = [(float(x), float(y)) for x, y in geometry.vertices]
        disc = _disc(s.lon, s.lat, s.rule.radius_km)
        for p, q in zip(disc, disc[1:] + disc[:1], strict=True):
            whole = _kept_side(whole, p, q)
        cuts = {s.opens_ns: s.opens, s.closes_ns: s.closes}
        for o in near:
            for ns, day in ((o.opens_ns, o.opens), (o.closes_ns, o.closes)):
                if s.opens_ns < ns < s.closes_ns:
                    cuts[ns] = day
        instants = sorted(cuts.items())
        made = []
        for k, (a_ns, a) in enumerate(instants[:-1]):
            b_ns, b = instants[k + 1]
            mine = whole
            for o in near:
                if o.opens_ns <= a_ns and o.closes_ns >= b_ns:
                    mine = _kept_side(mine, *_divide(s, o))
            made.append(Zone(s.number, a, b, a_ns, b_ns, tuple(mine)))
        out[s.number] = tuple(made)
    return out


# --------------------------------------------------------------------------- mass in a zone
_TRIANGLE = np.polynomial.legendre.leggauss(7)


@functools.lru_cache(maxsize=512)
def _zone_nodes(corners: tuple[Point, ...]) -> tuple[FloatArray, FloatArray] | None:
    """Places and areas that integrate a smooth function over the zone, or None if none are found.

    Coordinates are longitude and the sine of latitude, in which area is even. A fan of triangles
    gives many nodes; non-negative least squares keeps few with the same moments.
    """
    # Short edges, because one straight in latitude is not straight in its sine.
    v = np.radians(RegionGeometry(corners).boundary(FAN_DEG)[0])
    flat = np.stack((v[:, 0], np.sin(v[:, 1])), axis=1)
    centre, reach = flat.mean(axis=0), float(np.max(np.ptp(flat, axis=0)))
    u = 2.0 * (flat - centre) / reach
    x, w = 0.5 * (_TRIANGLE[0] + 1.0), 0.5 * _TRIANGLE[1]
    s, t = (g.ravel() for g in np.meshgrid(x, x, indexing="ij"))
    weight = np.outer(w * x, w).ravel()
    places, areas = [], []
    for b, c in zip(u, np.roll(u, -1, axis=0), strict=True):
        twice = float(b[0] * c[1] - b[1] * c[0])
        places.append(s[:, None] * ((1.0 - t)[:, None] * b + t[:, None] * c))
        areas.append(weight * twice)
    at, area = np.concatenate(places), np.concatenate(areas)
    if np.any(area < 0.0):  # the fan's centre does not see the whole boundary
        return None
    powers = [(i, j) for i in range(NODE_DEGREE + 1) for j in range(NODE_DEGREE + 1 - i)]
    cheb = [np.polynomial.chebyshev.chebvander(at[:, k], NODE_DEGREE) for k in (0, 1)]
    moments = np.stack([cheb[0][:, i] * cheb[1][:, j] for i, j in powers])
    kept, left = nnls(moments, (moments * area).sum(axis=1), maxiter=20 * moments.shape[1])
    if not left <= 1e-11 * float(area.sum()):
        return None
    chosen = np.flatnonzero(kept > 0.0)
    place = centre + 0.5 * reach * at[chosen]
    scale = (0.5 * reach * EARTH_RADIUS_KM) ** 2
    lon, z = place[:, 0], place[:, 1]
    r = np.sqrt(1.0 - z * z)
    return np.stack((r * np.cos(lon), r * np.sin(lon), z), axis=1), kept[chosen] * scale


def _clear_mass(  # noqa: PLR0917 - a zone, then its sources by column
    geometry: RegionGeometry,
    xyz: FloatArray,
    lon: FloatArray,
    lat: FloatArray,
    delta: FloatArray,
    rho: float,
) -> tuple[FloatArray, BoolArray]:
    """The engine's boundary integral for sources clear of every piece of the boundary, and which.

    One array of :data:`CLEAR_BLOCK` sources by all nodes at a time, a short block filled up with
    its first source. Clear is the engine's own condition for its plain rule, ``FAR_RATIO``.
    """
    glx, glw = np.polynomial.legendre.leggauss(MASS_NODES)
    starts, _ = geometry.boundary(PIECE_DEG)
    pieces = _far_table(_Pieces(starts, np.roll(starts, -1, axis=0)), glx, EARTH_RADIUS_KM)
    at, slope = pieces.at.reshape(-1, 3), pieces.slope.reshape(-1, 3)
    weight = np.tile(glw, len(pieces.reach))
    x, y = np.radians(lon), np.radians(lat)
    sin_x, cos_x = in_fixed_blocks(np.sin, x), in_fixed_blocks(np.cos, x)
    sin_y, cos_y = in_fixed_blocks(np.sin, y), in_fixed_blocks(np.cos, y)
    out, clear = np.zeros(lon.size), np.zeros(lon.size, dtype=bool)

    def onto(points: FloatArray, *axis: FloatArray) -> FloatArray:
        total: FloatArray = points[None, :, 0] * axis[0][:, None]
        for k in (1, 2):
            total = total + points[None, :, k] * axis[k][:, None]
        return total

    for first in range(0, lon.size, CLEAR_BLOCK):
        rows = np.arange(first, first + CLEAR_BLOCK)
        rows[rows >= lon.size] = first
        here = xyz[rows].T
        gap2 = 2.0 - 2.0 * onto(pieces.middle, *here)
        good = (gap2 > (FAR_RATIO * pieces.reach) ** 2 + 1e-12).all(axis=1)
        east = (-sin_x[rows], cos_x[rows], np.zeros(CLEAR_BLOCK))
        north = (-sin_y[rows] * cos_x[rows], -sin_y[rows] * sin_x[rows], cos_y[rows])
        px, py, dx, dy = onto(at, *east), onto(at, *north), onto(slope, *east), onto(slope, *north)
        flat = np.maximum(px * px + py * py, 1e-30)
        r2 = np.square(EARTH_RADIUS_KM * np.arcsin(np.minimum(np.sqrt(flat), 1.0)))
        mass = radial_mass(r2, delta[rows][:, None], rho, earth_radius_km=EARTH_RADIUS_KM)
        whole = (mass * (px * dy - py * dx) / flat * weight[None, :]).sum(axis=1) / (2.0 * math.pi)
        real = min(CLEAR_BLOCK, lon.size - first)
        out[first : first + real], clear[first : first + real] = whole[:real], good[:real]
    return out, clear


def zone_mass(  # noqa: PLR0917 - a zone, then its sources
    zone: Zone,
    src: _Sources,
    many: int,
    rho: float,
    centre: Point,
    places: tuple[FloatArray, FloatArray],
) -> FloatArray:
    """The share of each of the first ``many`` sources' kernels that lies in the zone."""
    out = np.zeros(many, dtype=np.float64)
    geometry = zone.geometry()
    if geometry is None:
        return out
    lon, lat = places[0][:many], places[1][:many]
    delta, xyz = src.delta[:many], src.xyz[:many]
    nodes = _zone_nodes(zone.corners)
    far = np.zeros(many, dtype=bool)
    if nodes is not None:
        far = np.asarray(haversine_km(centre[0], centre[1], lon, lat) > FAR_KM)
        at, area = nodes

        def summed(x: FloatArray, y: FloatArray, z: FloatArray, d: FloatArray) -> FloatArray:
            total = np.zeros_like(x)
            for p, a in zip(at, area, strict=True):
                chord2 = (x - p[0]) ** 2 + (y - p[1]) ** 2 + (z - p[2]) ** 2
                r = 2.0 * EARTH_RADIUS_KM * np.arcsin(np.minimum(0.5 * np.sqrt(chord2), 1.0))
                total += a * np.exp(-(1.0 + rho) * np.log(r * r + d) + rho * np.log(d))
            return np.asarray(total * rho / math.pi)

        out[far] = in_fixed_blocks(summed, *xyz[far].T, delta[far])
    clear = np.flatnonzero(~far)
    held, done = _clear_mass(geometry, xyz[clear], lon[clear], lat[clear], delta[clear], rho)
    out[clear[done]] = held[done]
    near = clear[~done]
    out[near] = fast_kernel_mass_in_region(
        lon[near], lat[near], delta[near], rho, geometry,
        nodes=MASS_NODES, max_edge=FAST.max_edge,
    )  # fmt: skip
    return out


# --------------------------------------------------------------------------- the base along a zone
@dataclass(frozen=True)
class Track:
    """The base along one sequence, from age ``state_from`` on: pieces of time, and targets.

    A piece ends at a target, at a mark of the rule, where the level changes or where the zone does.
    """

    sequence: OpenedSequence
    background: float
    """``mu``, per day and square kilometre."""
    start: FloatArray
    end: FloatArray
    level: IntArray
    age: IntArray
    """Which of the three factors holds."""
    scored: BoolArray
    area: FloatArray
    exposure: FloatArray
    """Recordable triggered events of the base in the piece, inside the zone."""
    ground: FloatArray
    """The same of the background."""
    target_row: IntArray
    target_ns: IntArray
    target_piece: IntArray
    """The piece a target ends."""
    target_level: IntArray
    rate: FloatArray
    """``R`` at the target."""
    zone_rate: FloatArray
    """``R`` integrated over the zone, just before the target."""

    @property
    def target_scored(self) -> BoolArray:
        return self.scored[self.target_piece]

    @property
    def targets(self) -> int:
        """Scored targets."""
        return int(np.sum(self.target_scored))


@dataclass(frozen=True)
class Tracks:
    """Every sequence that opens at or after ``since`` and closes by ``end``, under one base."""

    base: IntensityModel
    sequences: tuple[OpenedSequence, ...]
    zones: Mapping[int, tuple[Zone, ...]]
    tracks: tuple[Track, ...]


def follow(  # noqa: PLR0917 - the engine's own inputs, in its order
    base: IntensityModel,
    catalogue: RecordedCatalogue,
    law: BinnedMagnitudeLaw,
    steps: LevelSteps,
    geometry: RegionGeometry,
    span: tuple[float, float],
    *,
    rule: SequenceRule | None = None,
    options: EngineOptions = FAST,
    sequences: tuple[OpenedSequence, ...] | None = None,
    cuts: Sequence[float] = (),
) -> Tracks:
    """The base's rate and expected count along every sequence inside ``span``.

    ``sequences`` replaces the forward rule. It exists for the check that a rule which looks ahead
    is caught; a measurement leaves it out. ``cuts`` are further days at which a piece has to end.
    """
    rule = rule or SequenceRule()
    if base.background is not None:
        msg = f"{base.name}: a background map has no expected count inside a zone yet"
        raise ValueError(msg)
    since, end = span
    _check_read_limit(catalogue, np.array([[since, end]]))
    _check_rows(catalogue, law, steps, geometry, end)
    p = base.parameters
    chosen, omega = _source_weights(base, catalogue, law, None, None)
    rows = np.flatnonzero(chosen & (catalogue.days < end)).astype(np.int64)
    src = _build_sources(
        base, catalogue, law, geometry, omega=omega, rows=rows,
        mass=np.ones(len(catalogue)), cut_multiplier=None,
    )  # fmt: skip
    modes = omori_modes(p, step=options.omori_step)
    opened = open_sequences(catalogue, law, rule) if sequences is None else sequences
    zones = zones_of(opened, geometry)
    targets = np.flatnonzero(catalogue.in_domain()).astype(np.int64)
    wanted = [s for s in opened if s.opens >= since and s.closes <= end]
    held = {s.number: _targets_in(catalogue, targets, zones[s.number], s) for s in wanted}
    every = np.unique(np.concatenate([np.empty(0, np.int64), *held.values()])).astype(np.int64)
    blocks = range(math.ceil(every.size / options.target_block))
    rate = pair_rates(
        catalogue.time_ns[every], _positions(catalogue.lon[every], catalogue.lat[every], geometry),
        src.ns, src.xyz, src.delta, src.spatial_amplitude, parameters=p,
        earth_radius_km=geometry.earth_radius_km, target_block=options.target_block,
        source_block=options.source_block, blocks=blocks,
    )  # fmt: skip
    made = tuple(
        _track(
            s, zones[s.number], held[s.number], rate[np.searchsorted(every, held[s.number])],
            catalogue=catalogue, law=law, steps=steps, src=src, modes=modes, base=base, cuts=cuts,
        )
        for s in wanted
    )  # fmt: skip
    return Tracks(base, tuple(opened), zones, made)


def _targets_in(
    catalogue: RecordedCatalogue, targets: IntArray, zones: Sequence[Zone], s: OpenedSequence
) -> IntArray:
    """The rows that are the sequence's: in its zone as it stood when they happened."""
    ns, begin, found = catalogue.time_ns[targets], s.opens + s.rule.state_from, []
    for zone in zones:
        geometry = zone.geometry()
        a, b = np.searchsorted(ns, [zone.start_ns, zone.end_ns], side="right")
        some = targets[a:b]
        some = some[catalogue.days[some] > begin]
        if geometry is not None:
            found.append(some[geometry.contains(catalogue.lon[some], catalogue.lat[some])])
    return np.concatenate(found) if found else np.empty(0, np.int64)


def _track(
    s: OpenedSequence,
    zones: Sequence[Zone],
    targets: IntArray,
    rate: FloatArray,
    *,
    catalogue: RecordedCatalogue,
    law: BinnedMagnitudeLaw,
    steps: LevelSteps,
    src: _Sources,
    modes: OmoriModes,
    base: IntensityModel,
    cuts: Sequence[float],
) -> Track:
    rule, p, begin = s.rule, base.parameters, s.opens + s.rule.state_from
    marks = [begin, *(s.opens + a for a in (rule.score_from, *rule.ages, rule.days))]
    marks += [z.end for z in zones if z.end > begin]
    marks += [day for day in cuts if begin < day < s.closes]
    days = catalogue.days[targets]
    edges = np.unique(np.concatenate((marks, days)))
    start, end, level, _ = _pieces(steps, np.stack((edges[:-1], edges[1:]), axis=1))
    middle = 0.5 * (start + end)
    grown, area = np.zeros(start.size), np.zeros(start.size)
    # ``R`` over the zone just before the end of each piece.
    ending = np.zeros(start.size)
    for zone in zones:
        if zone.end <= begin:
            continue
        mine = np.flatnonzero((middle > zone.start) & (middle < zone.end))
        geometry = zone.geometry()
        if not mine.size or geometry is None:
            continue
        area[mine] = geometry.area_km2()
        many = int(np.searchsorted(src.days, end[mine[-1]], side="left"))
        rows = src.row[:many]
        mass = zone_mass(
            zone, src, many, p.rho, (s.lon, s.lat), (catalogue.lon[rows], catalogue.lat[rows])
        )
        grown[mine], ending[mine] = _along(
            start[mine], end[mine], src.days[:many], src.expected_offspring[:many] * mass, modes
        )
    q = law.tail()[level]
    return Track(
        sequence=s, background=p.mu, start=start, end=end, level=level,
        age=np.searchsorted([s.opens + a for a in rule.ages], middle, side="left").astype(np.int64),
        scored=middle > s.opens + rule.score_from, area=area, exposure=q * grown,
        ground=q * p.mu * area * (end - start), target_row=targets,
        target_ns=catalogue.time_ns[targets],
        target_piece=np.searchsorted(end, days, side="left").astype(np.int64),
        target_level=catalogue.level[targets], rate=rate,
        zone_rate=ending[np.searchsorted(end, days, side="left")],
    )  # fmt: skip


def _along(
    start: FloatArray,
    end: FloatArray,
    source_days: FloatArray,
    amplitude: FloatArray,
    modes: OmoriModes,
) -> tuple[FloatArray, FloatArray]:
    """For pieces that follow one another: the integral of ``sum A_j h(t - t_j)`` over each, and its
    value just before each ends. As :func:`~.fast.swept_masses`, begun at the first piece."""
    old = int(np.searchsorted(source_days, start[0], side="right"))
    state = np.zeros(len(modes), dtype=np.float64)
    for first in range(0, old, 4096):
        part = slice(first, min(first + 4096, old))
        fade = np.exp(-modes.rate[:, None] * (start[0] - source_days[None, part]))
        state += (fade * amplitude[None, part]).sum(axis=1)
    integral, value = np.zeros(start.size), np.zeros(start.size)
    over = modes.weight / modes.rate
    now, j, days, sizes = float(start[0]), old, source_days.tolist(), amplitude.tolist()
    for i, stop in enumerate(end.tolist()):
        while True:
            upto = min(stop, days[j]) if j < len(days) else stop
            change = np.expm1(-modes.rate * (upto - now)) * state
            integral[i] -= float(np.add.reduce(change * over))
            state = state + change
            now = upto
            if upto >= stop:
                break
            while j < len(days) and days[j] == now:
                state = state + sizes[j]
                j += 1
        value[i] = float(np.add.reduce(state * modes.weight))
        while j < len(days) and days[j] == now:
            state = state + sizes[j]
            j += 1
    return integral, value


# --------------------------------------------------------------------------- the two arms
@dataclass(frozen=True, slots=True)
class Adaptation:
    """What A does with a sequence: the factors it shares with B, ``c``, ``psi``, and the limit.

    ``highest`` is the largest multiplier the limit allows, ``None`` for no limit; see
    :func:`highest_multiplier`.
    """

    factors: tuple[float, float, float] = (1.0, 1.0, 1.0)
    scale: float = 1.0
    psi: float = 0.0
    highest: float | None = None


def highest_multiplier(
    base: IntensityModel, law: BinnedMagnitudeLaw, limit: float, fitted_days: float
) -> float:
    """``limit / n``, with ``n`` the direct aftershocks a mean event has within ``fitted_days``.

    Zero where ``n`` is past the limit already: then nothing is left but B's own factor.
    """
    p = base.parameters
    whole = branching_ratio(p, law.probabilities(), law.delta_m)
    n = whole * float(omori_cdf(p, fitted_days))
    return limit / n if n < limit else 0.0


@dataclass(frozen=True)
class SequenceGain:
    """``D_s`` and its parts, for each ``(c, psi)`` tried; or, with ``keep``, what is behind one."""

    gain: FloatArray
    quiet: FloatArray
    """The part gathered while the level is at the reference magnitude."""
    in_time: FloatArray
    """The gain of the rates integrated over the zone. The rest comes from places."""
    held: FloatArray
    """Share of the scored targets at which the limit held."""
    multiplier: FloatArray | None = None
    """``m`` at each target."""
    spent: FloatArray | None = None
    """A's expected triggered count in each piece."""
    seen: FloatArray | None = None
    """``N`` before each piece."""
    hoped: FloatArray | None = None
    """``L`` before each piece."""


def _integral(
    above: FloatArray, hoped: FloatArray, step: FloatArray, psi: FloatArray, most: FloatArray
) -> FloatArray:
    """The integral of ``min(above / (1 + psi (hoped + x)), most)`` over ``0 < x < step``."""
    below = 1.0 + psi * hoped
    some = np.where(psi > 0.0, psi, 1.0)
    held = np.where(psi > 0.0, (above / most - below) / some, np.where(above > most, step, 0.0))
    held = np.clip(held, 0.0, step)
    free = step - held
    moving = above * np.log1p(psi * free / (below + psi * held)) / some
    # ``most`` may be infinite where nothing is held.
    flat = np.where(held > 0.0, np.where(np.isfinite(most), most, 0.0) * held, 0.0)
    return np.asarray(flat + np.where(psi > 0.0, moving, free), dtype=np.float64)


def gains(
    track: Track,
    factors: tuple[float, float, float],
    combos: FloatArray,
    highest: float | None,
    *,
    keep: bool = False,
) -> SequenceGain:
    """One sequence under A less B for every row ``(c, psi)`` of ``combos``, in time order."""
    c, psi = combos[:, 0], combos[:, 1]
    zeros = np.zeros(c.size)
    gain, quiet, in_time, held = zeros.copy(), zeros.copy(), zeros.copy(), zeros.copy()
    seen, hoped = zeros.copy(), zeros.copy()
    n = track.target_row.size
    kept: dict[str, FloatArray] = {
        "multiplier": np.zeros(n),
        "spent": np.zeros(track.start.size),
        "seen": np.zeros(track.start.size),
        "hoped": np.zeros(track.start.size),
    }
    mu = track.background
    first = np.searchsorted(track.target_piece, np.arange(track.start.size + 1)).tolist()
    for i, (exposure, age, scored, level) in enumerate(
        zip(
            track.exposure.tolist(), track.age.tolist(), track.scored.tolist(),
            track.level.tolist(), strict=True,
        )
    ):  # fmt: skip
        f = factors[age]
        most = (np.inf if highest is None else max(f, highest) / f) / c
        above, base, step = 1.0 + psi * seen, f * exposure, c * f * exposure
        spent = _integral(above, hoped, step, psi, most)
        if keep:
            kept["seen"][i], kept["hoped"][i], kept["spent"][i] = seen[0], hoped[0], spent[0]
        hoped = hoped + step
        if scored:
            less = spent - base
            gain, in_time = gain - less, in_time - less
            quiet = quiet - less if level == 0 else quiet
        if first[i] == first[i + 1]:
            continue
        # Rows at one instant end the same piece and do not see each other.
        free = above / (1.0 + psi * hoped)
        m = f * (c * np.minimum(free, most))
        credited = zeros
        for k in range(first[i], first[i + 1]):
            triggered = float(track.rate[k])
            part = m * triggered
            credited = credited + part / (mu + part)
            kept["multiplier"][k] = m[0]
            if scored:
                more = np.log((mu + part) / (mu + f * triggered))
                gain = gain + more
                quiet = quiet + more if track.target_level[k] == 0 else quiet
                ground, whole = mu * float(track.area[i]), float(track.zone_rate[k])
                in_time = in_time + np.log((ground + m * whole) / (ground + f * whole))
                held = held + (free > most)
        seen = seen + credited
    share = held / max(track.targets, 1)
    return SequenceGain(gain, quiet, in_time, share, **(kept if keep else {}))


def combinations() -> FloatArray:
    """The declared grid, ordered so that the first of equals is the one the plan's ties name."""
    scales = sorted(SCALES, key=lambda c: (round(abs(c - 1.0), 9), c))
    return np.array([(c, psi) for psi in PSIS for c in scales], dtype=np.float64)


def fit_factors(tracks: Sequence[Track]) -> tuple[float, float, float]:
    """B's three factors: each maximises ``sum ln(mu + f R) - f E`` over its scored ages."""
    out = []
    for k in range(3):
        rate, spent = [np.empty(0)], 0.0
        for t in tracks:
            piece = t.scored & (t.age == k)
            rate.append(t.rate[piece[t.target_piece]] / t.background)
            spent += float(np.sum(t.exposure[piece]))
        r = np.concatenate(rate)
        low, high = FACTOR_RANGE
        for _ in range(60):
            f = 0.5 * (low + high)
            low, high = (f, high) if float(np.sum(r / (1.0 + f * r))) > spent else (low, f)
        out.append(0.5 * (low + high))
    return out[0], out[1], out[2]


def fit_adaptation(tracks: Sequence[Track], highest: float | None) -> Adaptation:
    """The factors, then ``(c, psi)`` on the grid, from the sequences given and no others."""
    factors, combos = fit_factors(tracks), combinations()
    total = np.zeros(len(combos))
    for t in tracks:
        total += gains(t, factors, combos, highest).gain
    c, psi = combos[int(np.argmax(total))].tolist()
    return Adaptation(factors, c, psi, highest)


def apply(track: Track, a: Adaptation, *, keep: bool = False) -> SequenceGain:
    return gains(track, a.factors, np.array([[a.scale, a.psi]]), a.highest, keep=keep)


def describe(tracks: Sequence[Track], a: Adaptation, law: BinnedMagnitudeLaw) -> dict[str, Any]:
    """What the measurement reports: A less B, and where it comes from. It judges nothing.

    No interval is given: the sequences of one catalogue are too few and too unequal for one, and
    the table of sequences lets anyone see on how many of them the sum hangs.
    """
    made = [apply(t, a) for t in tracks]
    gain = np.array([float(g.gain[0]) for g in made])
    n = np.array([t.targets for t in tracks], dtype=np.int64)
    quiet_n = [int(np.sum(t.target_scored & (t.target_level == 0))) for t in tracks]
    size = np.array([law.m_ref + law.delta_m * t.sequence.bin_index for t in tracks])
    small = size < 6.0 - MAGNITUDE_TOLERANCE
    total, targets = float(gain.sum()), int(n.sum())

    def each(value: float, over: int) -> float | None:
        return value / over if over else None

    left_out = [
        each(total - g, targets - k) for g, k in zip(gain.tolist(), n.tolist(), strict=True)
    ]
    known = [v for v in left_out if v is not None]
    return {
        "sequences": len(tracks),
        "targets": targets,
        "gain": total,
        "gain_a_target": each(total, targets),
        "sequences_that_gain": int(np.sum(gain > 0.0)),
        "largest_sequence": float(gain[np.argmax(np.abs(gain))]) if gain.size else None,
        "leaving_one_out": [min(known), max(known)] if known else None,
        "first_event_under_6": {
            "sequences": int(small.sum()),
            "targets": int(n[small].sum()),
            "gain_a_target": each(float(gain[small].sum()), int(n[small].sum())),
        },
        "level_at_reference": {
            "targets": sum(quiet_n),
            "gain_a_target": each(sum(float(g.quiet[0]) for g in made), sum(quiet_n)),
        },
        "from_times": each(sum(float(g.in_time[0]) for g in made), targets),
        "from_places": each(total - sum(float(g.in_time[0]) for g in made), targets),
        "limit_held_share": each(
            float(sum(float(g.held[0]) * k for g, k in zip(made, n.tolist(), strict=True))), targets
        ),
        "by_sequence": [
            {"opened_day": t.sequence.opens, "magnitude": round(float(m), 2), "targets": t.targets,
             "gain": float(g)}
            for t, m, g in zip(tracks, size, gain, strict=True)
        ],
    }  # fmt: skip


__all__ = [
    "PSIS",
    "SCALES",
    "Adaptation",
    "OpenedSequence",
    "SequenceGain",
    "SequenceRule",
    "Track",
    "Tracks",
    "Zone",
    "apply",
    "combinations",
    "describe",
    "fit_adaptation",
    "fit_factors",
    "follow",
    "gains",
    "highest_multiplier",
    "open_sequences",
    "zones_of",
]
