"""The scoring region, and how much of a source's spatial kernel lies inside it.

A compensator integrates the intensity over the region ``A``. For the triggering part that is, per
source, the mass of its spatial kernel inside ``A``::

    P_j = integral over A of s_k(|x - x_j|) dA

The pinned package integrates over the whole plane instead (``P_j = 1``). That over-counts the
expected number of events inside ``A`` by whatever each kernel puts outside it, which for a
heavy-tailed kernel near a boundary is not small. Here every model gets the same ``P_j`` from one
routine, plain ETAS included.

**The region** is a polygon whose edges are straight in (longitude, latitude), which is the
membership rule the package applies to a catalogue. Its area and every distance are taken on the
sphere of the package's radius, 6378.1 km.

**The integral.** In geodesic polar coordinates about the source, the mass inside ``A`` is a line
integral round the boundary::

    P_j = (1 / 2 pi) * closed integral of M(r) d(theta)

where ``M(r)`` is the kernel mass within distance ``r`` (:func:`~.kernels.radial_mass`, with its
sphere term) and ``theta`` the bearing from the source. A source inside the region winds once and
one outside it winds zero times, so the same formula serves both. The boundary is mapped to the
azimuthal-equidistant plane about the source, which keeps ``r`` and ``theta`` exact. Each
sub-edge is represented by the parabola through its two ends and its midpoint, because a line
straight in (longitude, latitude) is not straight in that plane. Along it the integrand peaks where
the edge passes the source, on the scale of the closest approach ``p``; the substitution
``tau = tau_0 + (p / half-length) * sinh(y)`` flattens that peak, and Gauss-Legendre panels of
bounded width in ``y`` finish the job.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cached_property

import numpy as np
import numpy.typing as npt

from rupture.domain.fixed_blocks import in_fixed_blocks
from rupture.scoring.recorded_event.kernels import radial_mass

FloatArray = npt.NDArray[np.float64]
BoolArray = npt.NDArray[np.bool_]

EARTH_RADIUS_KM = 6378.1
DEFAULT_MAX_EDGE_DEG = 0.05
DEFAULT_NODES = 12
PANEL_WIDTH = 2.0
CLOSEST_APPROACH_FLOOR_KM = 1e-9
_SOURCE_CHUNK = 48


@dataclass(frozen=True, slots=True)
class RadialRule:
    """What is integrated round the boundary: ``function(r2, delta, rho, earth_radius_km=...)``
    returns ``outputs`` arrays, the kernel mass within ``r`` first."""

    function: Callable[..., tuple[FloatArray, ...]]
    outputs: int


MASS_ONLY = RadialRule(lambda *a, **kw: (radial_mass(*a, **kw),), 1)


@dataclass(frozen=True)
class RegionGeometry:
    """A polygon with edges straight in (longitude, latitude), on a sphere.

    ``lon_lat_vertices`` are in degrees, without a repeated closing vertex, in either order of
    travel. ``earth_radius_km=None`` makes the same vertices a polygon on a plane measured in
    kilometres, which the tests use to compare against planar brute force.
    """

    lon_lat_vertices: tuple[tuple[float, float], ...]
    earth_radius_km: float | None = EARTH_RADIUS_KM
    _vertices: FloatArray = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        v = np.asarray(self.lon_lat_vertices, dtype=np.float64)
        if v.ndim != 2 or v.shape[1] != 2 or v.shape[0] < 3 or not np.all(np.isfinite(v)):
            msg = "a region needs at least three finite (longitude, latitude) vertices"
            raise ValueError(msg)
        if np.allclose(v[0], v[-1]):
            v = v[:-1]
        x, y = v[:, 0], v[:, 1]
        signed = 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))
        if signed == 0.0:
            msg = "the region's vertices enclose no area"
            raise ValueError(msg)
        if signed < 0.0:
            v = v[::-1].copy()
        object.__setattr__(self, "_vertices", v)

    @property
    def vertices(self) -> FloatArray:
        """Vertices in counter-clockwise order, shape ``(n, 2)``."""
        return self._vertices

    @cached_property
    def _area(self) -> float:
        v = self._vertices
        nxt = np.roll(v, -1, axis=0)
        if self.earth_radius_km is None:
            return 0.5 * float(np.sum(v[:, 0] * nxt[:, 1] - nxt[:, 0] * v[:, 1]))
        # Green's theorem with the sphere's area element cos(lat) dlon dlat: the area is minus the
        # closed integral of sin(lat) dlon, and sin(lat) integrates in closed form along an edge
        # that is straight in (lon, lat).
        lon0, lat0 = np.radians(v[:, 0]), np.radians(v[:, 1])
        lon1, lat1 = np.radians(nxt[:, 0]), np.radians(nxt[:, 1])
        dlat = lat1 - lat0
        flat = np.abs(dlat) < 1e-12
        mean_sin = np.where(
            flat,
            np.sin(0.5 * (lat0 + lat1)),
            (np.cos(lat0) - np.cos(lat1)) / np.where(flat, 1.0, dlat),
        )
        return -float(self.earth_radius_km**2 * np.sum((lon1 - lon0) * mean_sin))

    def area_km2(self) -> float:
        """Area on the sphere (or on the plane, when there is no radius)."""
        return self._area

    def contains(self, lon: npt.ArrayLike, lat: npt.ArrayLike) -> BoolArray:
        """Even-odd membership in the (longitude, latitude) plane."""
        x = np.atleast_1d(np.asarray(lon, dtype=np.float64))
        y = np.atleast_1d(np.asarray(lat, dtype=np.float64))
        v = self._vertices
        inside = np.zeros(x.shape, dtype=bool)
        for (x0, y0), (x1, y1) in zip(v, np.roll(v, -1, axis=0), strict=True):
            if y0 == y1:
                continue
            crosses = (y0 > y) != (y1 > y)
            at = x0 + (y - y0) * (x1 - x0) / (y1 - y0)
            inside ^= crosses & (x < at)
        return inside

    def near_boundary(self, lon: npt.ArrayLike, lat: npt.ArrayLike, within: float) -> BoolArray:
        """Points no further than ``within`` from an edge, in the vertices' units."""
        points = np.stack(np.broadcast_arrays(np.atleast_1d(lon), np.atleast_1d(lat)), axis=-1)
        near = np.zeros(points.shape[:-1], dtype=bool)
        v = self._vertices
        for a, b in zip(v, np.roll(v, -1, axis=0), strict=True):
            along = b - a
            share = np.clip((points - a) @ along / float(along @ along), 0.0, 1.0)
            gap = points - a - share[..., None] * along
            near |= np.hypot(gap[..., 0], gap[..., 1]) <= within
        return near

    def boundary(self, max_edge: float = DEFAULT_MAX_EDGE_DEG) -> tuple[FloatArray, FloatArray]:
        """Sub-edge start points and midpoints after cutting every edge to at most ``max_edge``."""
        if not max_edge > 0.0:
            msg = "max_edge must be positive"
            raise ValueError(msg)
        v = self._vertices
        starts: list[FloatArray] = []
        mids: list[FloatArray] = []
        for a, b in zip(v, np.roll(v, -1, axis=0), strict=True):
            pieces = max(1, math.ceil(float(np.max(np.abs(b - a))) / max_edge - 1e-9))
            f = np.arange(pieces, dtype=np.float64)[:, None] / pieces
            starts.append(a[None, :] + f * (b - a)[None, :])
            mids.append(a[None, :] + (f + 0.5 / pieces) * (b - a)[None, :])
        return np.concatenate(starts), np.concatenate(mids)


def haversine_km(
    lon0: npt.ArrayLike,
    lat0: npt.ArrayLike,
    lon1: npt.ArrayLike,
    lat1: npt.ArrayLike,
    earth_radius_km: float = EARTH_RADIUS_KM,
) -> FloatArray:
    """Great-circle distance, the package's formula and radius. Degrees in, kilometres out."""
    p0, p1 = np.radians(np.asarray(lat0, dtype=np.float64)), np.radians(np.asarray(lat1))
    l0, l1 = np.radians(np.asarray(lon0, dtype=np.float64)), np.radians(np.asarray(lon1))
    hav = np.sin(0.5 * (p0 - p1)) ** 2 + np.cos(p0) * np.cos(p1) * np.sin(0.5 * (l0 - l1)) ** 2
    return np.asarray(
        2.0 * earth_radius_km * np.arcsin(np.sqrt(np.minimum(hav, 1.0))), dtype=np.float64
    )


def _local_plane(
    lon: FloatArray, lat: FloatArray, points: FloatArray, earth_radius_km: float | None
) -> tuple[FloatArray, FloatArray]:
    """``points`` in the plane about each source: east and north, kilometres. Shape (n, m)."""
    if earth_radius_km is None:
        return points[None, :, 0] - lon[:, None], points[None, :, 1] - lat[:, None]
    p0 = np.radians(lat)[:, None]
    l0 = np.radians(lon)[:, None]
    p1 = np.radians(points[:, 1])[None, :]
    l1 = np.radians(points[:, 0])[None, :]
    dl = l1 - l0
    hav = np.sin(0.5 * (p1 - p0)) ** 2 + np.cos(p0) * np.cos(p1) * np.sin(0.5 * dl) ** 2
    r = 2.0 * earth_radius_km * np.arcsin(np.sqrt(np.minimum(hav, 1.0)))
    east = np.sin(dl) * np.cos(p1)
    north = np.cos(p0) * np.sin(p1) - np.sin(p0) * np.cos(p1) * np.cos(dl)
    norm = np.hypot(east, north)
    safe = np.where(norm > 0.0, norm, 1.0)
    return r * east / safe, r * north / safe


def kernel_mass_in_region(
    lon: npt.ArrayLike,
    lat: npt.ArrayLike,
    delta: npt.ArrayLike,
    rho: float,
    geometry: RegionGeometry,
    *,
    nodes: int = DEFAULT_NODES,
    max_edge: float = DEFAULT_MAX_EDGE_DEG,
) -> FloatArray:
    """``P_j``: the share of each source's spatial kernel that lies inside the region.

    ``delta`` is the source's ``delta_k`` in square kilometres. ``nodes`` is the Gauss-Legendre
    order per panel and ``max_edge`` the sub-edge length in the vertices' units; doubling the
    first and halving the second is the refinement the tests apply.
    """
    xs = np.atleast_1d(np.asarray(lon, dtype=np.float64))
    ys = np.atleast_1d(np.asarray(lat, dtype=np.float64))
    dl = np.broadcast_to(np.asarray(delta, dtype=np.float64), xs.shape)
    if xs.shape != ys.shape or xs.ndim != 1:
        msg = "lon and lat must be one-dimensional and equal in length"
        raise ValueError(msg)
    if np.any(dl <= 0.0):
        msg = "delta must be positive"
        raise ValueError(msg)
    masses = exact_kernel_masses(
        xs, ys, dl, rho, geometry, nodes=nodes, max_edge=max_edge, radial=MASS_ONLY
    )
    return np.asarray(masses[0], dtype=np.float64)


def exact_kernel_masses(
    xs: FloatArray,
    ys: FloatArray,
    dl: FloatArray,
    rho: float,
    geometry: RegionGeometry,
    *,
    nodes: int = DEFAULT_NODES,
    max_edge: float = DEFAULT_MAX_EDGE_DEG,
    radial: RadialRule = MASS_ONLY,
) -> FloatArray:
    """:func:`kernel_mass_in_region` for every output of ``radial``, one row each."""
    starts, mids = geometry.boundary(max_edge)
    glx, glw = np.polynomial.legendre.leggauss(nodes)
    out = np.empty((radial.outputs, xs.size), dtype=np.float64)
    for first in range(0, xs.size, _SOURCE_CHUNK):
        # Always _SOURCE_CHUNK sources, a short chunk filled up with copies of its first one, so
        # that a source's mass has the same bits whatever rows follow it.
        rows = np.arange(first, first + _SOURCE_CHUNK)
        rows[rows >= xs.size] = first
        mass = _mass_chunk(
            xs[rows],
            ys[rows],
            dl[rows],
            rho,
            starts=starts,
            mids=mids,
            geometry=geometry,
            glx=glx,
            glw=glw,
            radial=radial,
        )
        out[:, first : first + _SOURCE_CHUNK] = mass[:, : xs.size - first]
    return out


def _mass_chunk(
    lon: FloatArray,
    lat: FloatArray,
    delta: FloatArray,
    rho: float,
    *,
    starts: FloatArray,
    mids: FloatArray,
    geometry: RegionGeometry,
    glx: FloatArray,
    glw: FloatArray,
    radial: RadialRule,
) -> FloatArray:
    radius = geometry.earth_radius_km
    ax, ay = _local_plane(lon, lat, starts, radius)
    cx, cy = _local_plane(lon, lat, mids, radius)
    bx, by = np.roll(ax, -1, axis=1), np.roll(ay, -1, axis=1)
    n_sources, n_edges = ax.shape
    per_panel_sum, edge_of = edge_panels(
        (ax.ravel(), ay.ravel()),
        (bx.ravel(), by.ravel()),
        (cx.ravel(), cy.ravel()),
        np.repeat(delta, n_edges),
        rho,
        radius,
        glx=glx,
        glw=glw,
        radial=radial,
    )
    totals = [
        np.bincount(edge_of // n_edges, weights=row, minlength=n_sources) for row in per_panel_sum
    ]
    return np.asarray(np.stack(totals) / (2.0 * math.pi), dtype=np.float64)


def edge_panels(  # noqa: PLR0917 - three points per sub-edge, then the kernel
    a: tuple[FloatArray, FloatArray],
    b: tuple[FloatArray, FloatArray],
    c: tuple[FloatArray, FloatArray],
    delta: FloatArray,
    rho: float,
    radius: float | None,
    *,
    glx: FloatArray,
    glw: FloatArray,
    radial: RadialRule = MASS_ONLY,
) -> tuple[FloatArray, npt.NDArray[np.int64]]:
    """The integral over every panel of every (source, sub-edge) pair, and the pair it is part of.

    Each pair is a sub-edge from ``a`` to ``b`` with midpoint ``c``, in the plane about its source.
    The integrals have one row per output of ``radial``.
    """
    (ax, ay), (bx, by), (cx, cy) = a, b, c
    # X(tau) = C + tau * D + tau**2 * E on tau in [-1, 1]: the parabola through A, C and B.
    dx, dy = 0.5 * (bx - ax), 0.5 * (by - ay)
    ex, ey = 0.5 * (ax + bx) - cx, 0.5 * (ay + by) - cy
    half_length = np.hypot(dx, dy)
    tau0 = -(cx * dx + cy * dy) / half_length**2
    closest = np.maximum(np.hypot(cx + tau0 * dx, cy + tau0 * dy), CLOSEST_APPROACH_FLOOR_KM)
    scale = closest / half_length
    y_lo = np.arcsinh((-1.0 - tau0) / scale)
    y_hi = np.arcsinh((1.0 - tau0) / scale)
    panels = np.maximum(1, np.ceil((y_hi - y_lo) / PANEL_WIDTH)).astype(np.int64)

    flat = panels
    edge_of = np.repeat(np.arange(flat.size), flat)
    first_panel = np.cumsum(flat) - flat
    within = np.arange(edge_of.size) - first_panel[edge_of]
    width = ((y_hi - y_lo) / flat)[edge_of]
    centre = y_lo[edge_of] + (within + 0.5) * width

    def panel_sum(*columns: FloatArray) -> FloatArray:
        """The integral over each panel. Row ``i`` of every column describes panel ``i``."""
        mid, wide, t0, sc, x0, x1, x2, y0, y1, y2, dl = (c[:, None] for c in columns)
        y = mid + 0.5 * wide * glx[None, :]
        tau = t0 + sc * np.sinh(y)
        px = x0 + tau * (x1 + tau * x2)
        py = y0 + tau * (y1 + tau * y2)
        vx = x1 + 2.0 * tau * x2
        vy = y1 + 2.0 * tau * y2
        r2 = px * px + py * py
        masses = radial.function(r2, dl, rho, earth_radius_km=radius)
        turning = (px * vy - py * vx) / np.where(r2 > 0.0, r2, 1.0)
        spread = np.cosh(y)
        # Node by node, not a matrix product: a BLAS routine may add a row's terms in an order
        # that depends on where the row sits, and a source's mass must not depend on others.
        weighted = np.zeros((len(masses), r2.shape[0]), dtype=np.float64)
        for o, mass in enumerate(masses):
            integrand = mass * turning * sc * spread
            for node in range(glw.size):
                weighted[o] += integrand[:, node] * glw[node]
        return np.asarray(0.5 * columns[1] * weighted, dtype=np.float64)

    # How many panels an edge needs depends on the source, so panels go through in fixed blocks.
    of_edge = [v[edge_of] for v in (tau0, scale, cx, dx, ex, cy, dy, ey)]
    columns = (centre, width, *of_edge, delta[edge_of])
    return in_fixed_blocks(panel_sum, *columns, width=radial.outputs), edge_of
