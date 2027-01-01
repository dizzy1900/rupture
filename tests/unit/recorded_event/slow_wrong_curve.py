# ruff: noqa: RUF100
# ruff: noqa: ANN001, ANN201, ANN202, ANN204, B023, E501, E741, PLC3002, PLR0915, PLR0917, SIM102, T201
"""Slow, plain second calculations for the wrong-curve check (its plan.md, marks N2 and N3).

Written from the two plans alone, without sight of the program it checks. Nothing is imported from
rupture. The first half (the sphere, polygons, the mass of a kernel in a polygon, the time integral)
is copied from ``slow_sequences.py``, which was itself written from the earlier plan alone.

Every instant is a whole number of nanoseconds; every span is half-open on the left, (a, b].

* ``recorded_hard`` and ``recorded_gradual``: which events of a whole process are recorded (N2).
* ``slow_plain``: plain ETAS beside ETAS-I on the same sequences, and the gain at each fixed psi (N3).

Where the plans leave something open the plainest reading was taken. In short (NOTES.md has all):

* A sequence that opens exactly at ``start`` or closes exactly at ``split`` is fitted. One that opens
  exactly at ``split`` is neither fitted nor scored: "after" is strict.
* A tie is exact equality of two sums. Distances of c from 1 are compared in hundredths, so 0.9 and
  1.1 are equally near and the smaller wins.
* The factors are found by bisection on the slope of the objective, which falls in f. An age range
  with no target and no expected count gets the factor 1.
* Rows at the same instant never see each other, as sources, in N, or in the recording laws.
"""

import itertools
import math

import numpy as np

RE = 6378.1  # km
NS = 86400e9  # nanoseconds in a day
OPEN_KM, NEIGHBOUR_KM, CUT_KM, OPEN_DAYS = 100.0, 200.0, 150.0, 30.0
GL_X, GL_W = np.polynomial.legendre.leggauss(16)


def to_ns(day):
    return round(float(day) * NS)


# ---------------------------------------------------------------- the sphere


def distance_km(lon1, lat1, lon2, lat2):
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dl = np.radians(np.asarray(lon2) - lon1)
    h = np.sin((p2 - p1) / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * RE * np.arcsin(np.sqrt(h))


def bearing(lon1, lat1, lon2, lat2):
    """Azimuth at point 1 towards point 2, radians clockwise from north."""
    p1, p2, dl = math.radians(lat1), math.radians(lat2), math.radians(lon2 - lon1)
    return math.atan2(
        math.sin(dl) * math.cos(p2),
        math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl),
    )


def destination(lon, lat, azimuth, km):
    p, a = math.radians(lat), km / RE
    sin_q = math.sin(p) * math.cos(a) + math.cos(p) * math.sin(a) * math.cos(azimuth)
    q = math.asin(sin_q)
    dl = math.atan2(
        math.sin(azimuth) * math.sin(a) * math.cos(p), math.cos(a) - math.sin(p) * sin_q
    )
    return lon + math.degrees(dl), math.degrees(q)


# ---------------------------------------------------------------- polygons in lon/lat


def side(p, a, b):
    """Positive when p is to the left of the straight line from a to b (lon/lat plane)."""
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


def clip(poly, a, b, sign):
    """The part of poly where sign * side(p, a, b) >= 0."""
    out = []
    for i in range(len(poly)):
        p, q = poly[i], poly[(i + 1) % len(poly)]
        sp, sq = sign * side(p, a, b), sign * side(q, a, b)
        if sp >= 0:
            out.append(p)
        if (sp > 0 and sq < 0) or (sp < 0 and sq > 0):
            f = sp / (sp - sq)
            out.append((p[0] + f * (q[0] - p[0]), p[1] + f * (q[1] - p[1])))
    clean = []
    for p in out:
        if not clean or max(abs(p[0] - clean[-1][0]), abs(p[1] - clean[-1][1])) > 1e-12:
            clean.append(p)
    while (
        len(clean) > 1
        and max(abs(clean[0][0] - clean[-1][0]), abs(clean[0][1] - clean[-1][1])) <= 1e-12
    ):
        clean.pop()
    return clean


def in_polygon(p, poly):
    inside = False
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        if (a[1] > p[1]) != (b[1] > p[1]):
            if p[0] < a[0] + (p[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1]):
                inside = not inside
    return inside


def circle_polygon(lon, lat):
    """24 corners at 100 km, the first due north."""
    return [destination(lon, lat, math.radians(15.0 * i), OPEN_KM) for i in range(24)]


def dividing_line(one, two):
    """Two points 150 km either side of the great-circle midpoint, at right angles to the join."""
    one, two = sorted([one, two])  # the same line, bit for bit, whichever sequence asks
    mid = destination(*one, bearing(*one, *two), float(distance_km(*one, *two)) / 2)
    along = bearing(*mid, *two)
    return (
        destination(*mid, along - math.pi / 2, CUT_KM),
        destination(*mid, along + math.pi / 2, CUT_KM),
    )


def zone_polygon(region, centre, neighbours):
    """Region, cut by the 24 sides, cut by one line for each open neighbour."""
    poly = [(float(x), float(y)) for x, y in region]
    if poly[0] == poly[-1]:
        poly.pop()
    ring = circle_polygon(*centre)
    for i in range(24):
        a, b = ring[i], ring[(i + 1) % 24]
        poly = clip(poly, a, b, math.copysign(1.0, side(centre, a, b)))
    for other in neighbours:
        a, b = dividing_line(centre, other)
        poly = clip(poly, a, b, math.copysign(1.0, side(centre, a, b)))
    return poly


def in_zone(p, region, centre, neighbours):
    """Membership by the definition itself, not through the clipped polygon."""
    if not in_polygon(p, region):
        return False
    ring = circle_polygon(*centre)
    lines = [(ring[i], ring[(i + 1) % 24]) for i in range(24)]
    lines += [dividing_line(centre, other) for other in neighbours]
    return all(side(p, a, b) * side(centre, a, b) >= 0 for a, b in lines)


def area_km2(poly):
    """Area on the sphere, by strips of latitude."""
    lats = sorted({p[1] for p in poly})
    total = 0.0
    for low, high in itertools.pairwise(lats):
        for x, w in zip(GL_X, GL_W, strict=False):
            y = (low + high) / 2 + x * (high - low) / 2
            cross = []
            for i in range(len(poly)):
                a, b = poly[i], poly[(i + 1) % len(poly)]
                if (a[1] > y) != (b[1] > y):
                    cross.append(a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1]))
            cross.sort()
            width = sum(cross[j + 1] - cross[j] for j in range(0, len(cross), 2))
            total += (
                w * math.radians(high - low) / 2 * math.radians(width) * math.cos(math.radians(y))
            )
    return RE**2 * total


# ---------------------------------------------------------------- mass of s_k inside a polygon


def radial_mass(r1, r2, delta, rho):
    """Integral of s(r) Re sin(r/Re) from r1 to r2, per radian of azimuth.

    sin is its power series; with v = r^2 + delta every term is a sum of powers of v.
    """
    v1, v2 = r1**2 + delta, r2**2 + delta
    log_ratio = np.log(v2 / v1)
    terms = 9 if np.max(r2) < 3000 else 24

    def power(p):  # integral of v^(p-1) dv
        if p == 0:
            return log_ratio
        return v1**p * np.expm1(p * log_ratio) / p

    powers = [power(i - rho) for i in range(terms)]
    total = np.zeros_like(v1)
    for j in range(terms):
        inner = np.zeros_like(v1)
        for i in range(j + 1):
            inner += math.comb(j, i) * (-delta) ** (j - i) * powers[i]
        total += (-1) ** j / (math.factorial(2 * j + 1) * RE ** (2 * j)) * inner / 2
    return rho / math.pi * delta**rho * total


class Edges:
    """Polygon edges, straight in lon/lat, seen from a source: e east, n north, z up."""

    def __init__(self, lon0, lat0, a, b):
        self.x0 = np.radians(a[:, 0] - lon0)
        self.dx = np.radians(b[:, 0] - a[:, 0])
        self.y0 = np.radians(a[:, 1])
        self.dy = np.radians(b[:, 1] - a[:, 1])
        self.lat0 = math.radians(lat0)

    def at(self, which, s):
        x = self.x0[which] + s * self.dx[which]
        y = self.y0[which] + s * self.dy[which]
        sx, cy, half = np.sin(x), np.cos(y), np.sin(x / 2) ** 2
        cx, sy = 1 - 2 * half, np.sin(y)
        s0, c0 = math.sin(self.lat0), math.cos(self.lat0)
        e = cy * sx
        n = np.sin(y - self.lat0) + 2 * s0 * cy * half
        z = s0 * sy + c0 * cy * cx
        de = -sy * sx * self.dy[which] + cy * cx * self.dx[which]
        dn = (c0 * cy + s0 * sy * cx) * self.dy[which] + s0 * cy * sx * self.dx[which]
        return e, n, z, de, dn


def ray_step(k_max, step, odd_only):
    """Nodes of the tanh-sinh rule on (-1, 1)."""
    k = np.arange(-k_max, k_max + 1)
    if odd_only:
        k = k[k % 2 != 0]
    t = k * step
    q = np.pi / 2 * np.sinh(t)
    return np.tanh(q), step * np.pi / 2 * np.cosh(t) / np.cosh(q) ** 2


def bisect_zero(fun, lo, hi):
    flo = fun(lo)
    for _ in range(60):
        mid = (lo + hi) / 2
        fm = fun(mid)
        if (fm > 0) == (flo > 0):
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def zone_mass(lon0, lat0, delta, rho, poly, tolerance=1e-9):
    """Share of a source's spatial kernel inside poly, by rays from the source.

    Rays are great circles. Between two neighbouring azimuths at which a ray meets a corner or
    touches an edge, every ray crosses the same edges; the crossings are found by root finding,
    sorted, and the closed radial mass is added over the stretches that are inside.
    """
    a = np.array(poly, float)
    b = np.roll(a, -1, axis=0)
    edges = Edges(lon0, lat0, a, b)
    inside = in_polygon((lon0, lat0), poly)
    # 1. Pieces of edge along which the azimuth runs one way.
    grid = np.linspace(0, 1, 9)
    which = np.repeat(np.arange(len(a)), len(grid))
    e, n, _, de, dn = edges.at(which, np.tile(grid, len(a)))
    turning = (de * n - e * dn).reshape(len(a), -1)
    pieces = []
    for i in range(len(a)):
        cuts = [0.0]
        for g in range(len(grid) - 1):
            if turning[i, g] * turning[i, g + 1] < 0:

                def turn(s, i=i):
                    e, n, _, de, dn = edges.at(i, s)
                    return de * n - e * dn

                cuts.append(bisect_zero(turn, grid[g], grid[g + 1]))
        cuts.append(1.0)
        for s1, s2 in itertools.pairwise(cuts):
            if s2 - s1 < 1e-15:
                continue
            e1, n1, *_ = edges.at(i, s1)
            e2, n2, *_ = edges.at(i, s2)
            wide = abs(math.remainder(math.atan2(e2, n2) - math.atan2(e1, n1), 2 * math.pi)) > 2.5
            if wide:  # seen from very near: also cut at the nearest point
                line = np.linspace(s1, s2, 2001)
                e, n, *_ = edges.at(i, line)
                g = int(np.argmin(e**2 + n**2))
                near = bisect_zero(
                    lambda s: (lambda v: v[0] * v[3] + v[1] * v[4])(edges.at(i, s)),
                    line[max(g - 1, 0)],
                    line[min(g + 1, 2000)],
                )
                pieces += [(i, s1, near), (i, near, s2)]
            else:
                pieces.append((i, s1, s2))
    edge_of = np.array([p[0] for p in pieces])
    s_from = np.array([p[1] for p in pieces])
    s_to = np.array([p[2] for p in pieces])
    e1, n1, *_ = edges.at(edge_of, s_from)
    e2, n2, *_ = edges.at(edge_of, s_to)
    az1, az2 = np.arctan2(e1, n1), np.arctan2(e2, n2)
    sweep = np.remainder(az2 - az1 + np.pi, 2 * np.pi) - np.pi
    low = np.where(sweep >= 0, az1, az2)
    # 2. Azimuth intervals, and the pieces each one crosses.
    marks = np.unique(np.remainder(np.concatenate([az1, az2]), 2 * np.pi))
    ends = np.append(marks[1:], marks[0] + 2 * np.pi)
    keep = ends - marks > 1e-11
    marks, ends = marks[keep], ends[keep]
    middle = (marks + ends) / 2
    groups = {}
    for i in range(len(marks)):
        hit = np.nonzero(np.remainder(middle[i] - low, 2 * np.pi) < np.abs(sweep))[0]
        if len(hit) % 2 != (1 if inside else 0):
            raise ArithmeticError("a ray crosses the zone's edge a wrong number of times")
        if len(hit):
            groups.setdefault(len(hit), []).append((i, hit))

    # 3. Rays.
    def total(x, w):
        answer = 0.0
        for count, members in groups.items():
            idx = np.array([m[0] for m in members])
            hits = np.array([m[1] for m in members])  # intervals x count
            half = (ends[idx] - marks[idx]) / 2
            theta = middle[idx][:, None] + half[:, None] * x[None, :]
            shape = (len(idx), len(x), count)
            piece = np.broadcast_to(hits[:, None, :], shape).ravel()
            angle = np.broadcast_to(theta[:, :, None], shape).ravel()
            r = crossing(piece, angle).reshape(shape)
            r = np.sort(r, axis=2)
            if inside:
                r = np.concatenate([np.zeros((*shape[:2], 1)), r], axis=2)
            mass = np.zeros(shape[:2])
            for j in range(0, r.shape[2], 2):
                mass += radial_mass(r[:, :, j], r[:, :, j + 1], delta, rho)
            answer += float(np.sum(mass * w[None, :] * half[:, None]))
        return answer

    def crossing(piece, angle):
        """Distance along each ray to its piece of edge: Newton kept inside a bracket."""
        edge, lo, hi = edge_of[piece], s_from[piece].copy(), s_to[piece].copy()
        ct, st = np.cos(angle), np.sin(angle)

        def off(s, i):
            e, n, _, de, dn = edges.at(edge[i], s)
            return e * ct[i] - n * st[i], de * ct[i] - dn * st[i]

        live = np.arange(len(piece))
        g_lo, g_hi = off(lo, live)[0], off(hi, live)[0]
        with np.errstate(all="ignore"):
            s = lo + (hi - lo) * g_lo / (g_lo - g_hi)
        s = np.where((s >= lo) & (s <= hi), s, (lo + hi) / 2)
        for _ in range(100):
            g, slope = off(s[live], live)
            same = (g > 0) == (g_lo[live] > 0)
            lo[live] = np.where(same, s[live], lo[live])
            hi[live] = np.where(same, hi[live], s[live])
            with np.errstate(all="ignore"):
                new = s[live] - g / slope
            # an exact root, or a Newton step beyond the bracket by rounding only, stays put
            bad = ~((new >= lo[live]) & (new <= hi[live]))
            tiny = np.abs(new - s[live]) < 1e-14
            new = np.where(bad & ~tiny, (lo[live] + hi[live]) / 2, np.where(bad, s[live], new))
            moved = np.abs(new - s[live])
            s[live] = new
            live = live[moved > 1e-13]
            if len(live) == 0:
                break
        e, n, z, *_ = edges.at(edge, s)
        return RE * np.arctan2(np.hypot(e, n), z)

    step, k_max = 0.25, 13
    value = total(*ray_step(k_max, step, False))
    for _ in range(6):
        step, k_max = step / 2, k_max * 2
        finer = value / 2 + total(*ray_step(k_max, step, True))
        if abs(finer - value) <= tolerance * abs(finer):
            return finer
        value = finer
    raise ArithmeticError(f"ray integral not converged: {value} {finer}")


# ---------------------------------------------------------------- time


def omori_integral(u1, u2, c, omega, tau):
    """Integral of exp(-u/tau) (u+c)^(-1-omega) from u1 to u2, arrays; quadrature in ln(u+c)."""
    y1, y2 = np.log(np.asarray(u1) + c), np.log(np.asarray(u2) + c)
    panels = max(1, math.ceil(float(np.max(y2 - y1)) / 0.7))
    width = np.log1p((np.asarray(u2) - u1) / (np.asarray(u1) + c)) / panels
    total = np.zeros_like(y1)
    for p in range(panels):
        for x, w in zip(GL_X, GL_W, strict=False):
            y = y1 + width * (p + (x + 1) / 2)
            total += w * width / 2 * np.exp(-(np.exp(y) - c) / tau - omega * y)
    return total


# ---------------------------------------------------------------- N2: which events are recorded


def raw_curve(ns, magnitudes, kept, i, offset, decay, lowest):
    """The largest of min(M - offset - decay log10 t, M) over rows recorded strictly before row i."""
    highest = lowest
    for j in range(i):
        if kept[j] and ns[j] < ns[i]:
            t = (ns[i] - ns[j]) / NS
            highest = max(
                highest, min(magnitudes[j] - offset - decay * math.log10(t), magnitudes[j])
            )
    return highest


def _ascending(days):
    ns = [to_ns(d) for d in days]
    if any(b < a for a, b in itertools.pairwise(ns)):
        raise ValueError("the days must be in ascending order")
    return ns


def recorded_hard(days, magnitudes, offset, decay, *, m_ref=2.5, delta_m=0.1):
    """Recorded if the event's bin is at or above the curve moved up to the next bin edge."""
    ns = _ascending(days)
    magnitudes = [float(m) for m in magnitudes]
    kept = []
    for i in range(len(ns)):
        value = raw_curve(ns, magnitudes, kept, i, offset, decay, m_ref)
        edge = math.ceil(value / delta_m - 1e-9) * delta_m
        level = round((edge - m_ref) / delta_m)
        kept.append(round((magnitudes[i] - m_ref) / delta_m) >= level)
    return kept


def recorded_gradual(days, magnitudes, uniforms, offset, decay, *, sigma=0.65, z=2.0, floor=1.0):
    """Recorded if u < Phi((m - c + z sigma) / sigma), with c the raw curve, not below ``floor``."""
    ns = _ascending(days)
    magnitudes = [float(m) for m in magnitudes]
    if len(uniforms) != len(ns):
        raise ValueError("one uniform number is needed for each event")
    kept = []
    for i in range(len(ns)):
        value = raw_curve(ns, magnitudes, kept, i, offset, decay, floor)
        x = (magnitudes[i] - value + z * sigma) / sigma
        kept.append(float(uniforms[i]) < 0.5 * math.erfc(-x / math.sqrt(2)))
    return kept


# ---------------------------------------------------------------- N3: one base

PSIS = (0, 0.01, 0.03, 0.1, 0.3, 1)
CS = (0.8, 0.9, 1, 1.1, 1.25)
F_LOW, F_HIGH = 0.2, 5.0


class Base:
    """One set of ETAS parameters with its sources: mu, and R at a point or through a zone."""

    def __init__(self, params, rows, weights, ns, lon, lat, bins, delta_m):
        self.mu = 10 ** params["log10_mu"]
        self.k0, self.d = 10 ** params["log10_k0"], 10 ** params["log10_d"]
        self.c, self.tau = 10 ** params["log10_c"], 10 ** params["log10_tau"]
        self.a, self.omega = params["a"], params["omega"]
        self.gamma, self.rho = params["gamma"], params["rho"]
        self.alpha = self.a - self.rho * self.gamma
        self.rows = np.array(rows, dtype=int)
        self.ns = np.array([ns[j] for j in rows], dtype=np.int64)
        self.lon, self.lat = lon[self.rows], lat[self.rows]
        excess = (bins[self.rows] + 0.5) * delta_m
        self.delta = self.d * np.exp(self.gamma * excess)
        self.strength = np.asarray(weights, float) * self.k0 * np.exp(self.a * excess)
        self.plane = self.strength * math.pi / self.rho * self.delta ** (-self.rho)
        self.masses = {}  # zone -> share of each source's kernel in it (nan: not worked out yet)

    def rate(self, t, lon, lat):
        """R at a point and instant, from sources strictly earlier."""
        before = self.ns < t
        age = (t - self.ns[before]) / NS
        r = distance_km(lon, lat, self.lon[before], self.lat[before])
        shape = np.exp(-age / self.tau) * (age + self.c) ** (-1 - self.omega)
        space = (r**2 + self.delta[before]) ** (-1 - self.rho)
        return float(np.sum(self.strength[before] * shape * space))

    def through(self, t1, t2, name, poly):
        """The integral of R over the zone and over (t1, t2]; no instant in between is a zone change."""
        before = np.nonzero(self.ns < t2)[0]
        if len(before) == 0:
            return 0.0
        mass = self.masses.setdefault(name, np.full(len(self.rows), np.nan))
        for j in before:
            if math.isnan(mass[j]):
                mass[j] = zone_mass(
                    float(self.lon[j]), float(self.lat[j]), float(self.delta[j]), self.rho, poly
                )
        u1 = np.maximum(t1 - self.ns[before], 0) / NS
        u2 = (t2 - self.ns[before]) / NS
        time = omori_integral(u1, u2, self.c, self.omega, self.tau)
        return float(np.sum(self.plane[before] * mass[before] * time))

    def direct_aftershocks(self, pmf, delta_m, days):
        """Mean number of direct aftershocks of an event within ``days``, over all magnitudes."""
        time = float(
            omori_integral(np.zeros(1), np.array([float(days)]), self.c, self.omega, self.tau)[0]
        )
        size = sum(pmf[k] * math.exp(self.alpha * (k + 0.5) * delta_m) for k in range(len(pmf)))
        return self.k0 * math.pi / self.rho * self.d ** (-self.rho) * size * time


def age_range(age):
    """0 up to one day, 1 up to seven, 2 after."""
    return 0 if age <= to_ns(1) else 1 if age <= to_ns(7) else 2


# ---------------------------------------------------------------- N3: fits and gains on a sequence
#
# A followed sequence is a dict: "opened", its first row; "first", the instant of age 0.01; "pieces",
# in time order, each with its end, its age range, whether it is scored (ages over 0.04), its "ground"
# (q times area times days: times mu it is the background count) and its "exposure" (q times the
# integral of R through the zone) for both bases; "targets", each with row, instant, age range, scored
# flag and R for both bases. Both bases are followed over the same targets and pieces by construction.


def fit_factors(tracks, which, mu):
    """Three age factors, each by bisection on the slope of a concave objective."""
    factors = []
    for k in range(3):
        rates = np.array(
            [
                x["rate"][which]
                for t in tracks
                for x in t["targets"]
                if x["scored"] and x["range"] == k
            ]
        )
        spent = math.fsum(
            p["exposure"][which]
            for t in tracks
            for p in t["pieces"]
            if p["scored"] and p["range"] == k
        )
        if len(rates) == 0 and spent == 0:
            factors.append(1.0)
            continue

        def slope(f):
            return math.fsum(rates / (mu + f * rates)) - spent

        if slope(F_LOW) <= 0:
            factors.append(F_LOW)
        elif slope(F_HIGH) >= 0:
            factors.append(F_HIGH)
        else:
            low, high = F_LOW, F_HIGH
            for _ in range(100):
                middle = (low + high) / 2
                if slope(middle) > 0:
                    low = middle
                else:
                    high = middle
            factors.append((low + high) / 2)
    return factors


def sequence_gain(track, mu, f, c, psi, highest):
    """D_s: A less B over the scored ages. ``highest`` is the limit over n, or None for no limit."""

    def cap(fu):
        return math.inf if highest is None else max(fu, highest)

    big_n = big_l = 0.0
    terms = []

    def pass_targets(t):
        """Targets at instant t all see N from strictly earlier ones, then join it."""
        nonlocal big_n
        joining = 0.0
        for x in track["targets"]:
            if x["ns"] != t:
                continue
            fu, r = f[x["range"]], x["rate"]["e1"]
            m = min(c * fu * (1 + psi * big_n) / (1 + psi * big_l), cap(fu))
            joining += m * r / (mu + m * r)
            if x["scored"]:
                terms.append(math.log(mu + m * r) - math.log(mu + fu * r))
        big_n += joining

    pass_targets(track["first"])
    for p in track["pieces"]:
        fu, x_all = f[p["range"]], p["exposure"]["e1"]
        ceiling = cap(fu)
        # With x the integral of q Rzone so far in this piece, c f G = top / (1 + psi (L + c f x)),
        # which only falls as x grows, so a limit holds first and then lets go.
        if psi == 0:
            spent = min(c * fu, ceiling) * x_all
        else:
            top = c * fu * (1 + psi * big_n)
            held = 0.0
            if top / (1 + psi * big_l) > ceiling:
                held = min(x_all, ((top / ceiling - 1) / psi - big_l) / (c * fu))
            at_release = 1 + psi * (big_l + c * fu * held)
            free = psi * c * fu * (x_all - held) / at_release
            spent = (1 + psi * big_n) / psi * math.log1p(free)
            if held > 0:
                spent += ceiling * held
        if p["scored"]:
            terms.append(-(spent - fu * x_all))
        big_l += c * fu * x_all
        pass_targets(p["end"])
    return math.fsum(terms)


def plain_less_b(track, mu1, f1, mu0, f0):
    """e_f: plain ETAS with its factors less ETAS-I with its own, over the scored ages."""
    terms = []
    for x in track["targets"]:
        if x["scored"]:
            k = x["range"]
            terms.append(math.log(mu0 + f0[k] * x["rate"]["e0"]))
            terms.append(-math.log(mu1 + f1[k] * x["rate"]["e1"]))
    for p in track["pieces"]:
        if p["scored"]:
            k = p["range"]
            terms.append(-(mu0 * p["ground"] + f0[k] * p["exposure"]["e0"]))
            terms.append(mu1 * p["ground"] + f1[k] * p["exposure"]["e1"])
    return math.fsum(terms)


# ---------------------------------------------------------------- N3: the whole


def slow_plain(
    days,
    lon,
    lat,
    bin_index,
    level,
    *,
    m_ref,
    delta_m,
    pmf,
    params_e1,
    params_e0,
    region,
    level_edges,
    level_values,
    start,
    split,
    end,
    limit,
    fitted_days,
):
    """Plain ETAS (E0) beside ETAS-I (E1) on the same sequences; units and keys are in NOTES.md."""
    ns = _ascending(days)
    lon, lat = np.asarray(lon, float), np.asarray(lat, float)
    bins, level = np.asarray(bin_index, int), np.asarray(level, int)
    pmf = [float(p) for p in pmf]
    n_rows = len(ns)
    region = [(float(x), float(y)) for x, y in region]
    if region[0] == region[-1]:
        region = region[:-1]

    is_target = bins >= level
    target_rows = [j for j in range(n_rows) if is_target[j]]

    # The two bases: E1's sources are the targets at their level weight, E0's every row at weight 1.
    alpha1 = params_e1["a"] - params_e1["rho"] * params_e1["gamma"]

    def tail(l):
        return sum(pmf[k] * math.exp(alpha1 * k * delta_m) for k in range(l, len(pmf)))

    weights = [tail(0) / tail(level[j]) for j in target_rows]
    bases = {
        "e1": Base(params_e1, target_rows, weights, ns, lon, lat, bins, delta_m),
        "e0": Base(params_e0, list(range(n_rows)), [1.0] * n_rows, ns, lon, lat, bins, delta_m),
    }
    highest = None
    if limit is not None:
        highest = limit / bases["e1"].direct_aftershocks(pmf, delta_m, fitted_days)
        if highest <= 1:  # n is at or above the limit: then the plan's limit is f itself
            highest = 0.0

    edges_ns = [to_ns(x) for x in level_edges]

    def recorded_share(t):
        """q at the level that holds at t."""
        for i in range(len(level_values)):
            if edges_ns[i] < t <= edges_ns[i + 1]:
                return sum(pmf[int(level_values[i]) :])
        raise ValueError(f"no level is stated at day {t / NS}")

    month = to_ns(OPEN_DAYS)

    # 1. Opening: every sequence of the rows, whether it counts or only holds its zone.
    opened = []
    for i in range(n_rows):
        if m_ref + bins[i] * delta_m < 5.0 - 1e-9:
            continue
        taken = any(
            0 < ns[i] - ns[s] <= month and distance_km(lon[s], lat[s], lon[i], lat[i]) <= OPEN_KM
            for s in opened
        )
        if not taken:
            opened.append(i)
    fitted = [s for s in opened if ns[s] >= to_ns(start) and ns[s] + month <= to_ns(split)]
    scored = [s for s in opened if ns[s] > to_ns(split) and ns[s] + month <= to_ns(end)]

    polygons = {}  # (first row, neighbours open) -> polygon and area

    def follow(s):
        t_s = ns[s]
        close, first = t_s + month, t_s + to_ns(0.01)
        centre = (float(lon[s]), float(lat[s]))
        near = [o for o in opened if o != s and distance_km(*centre, lon[o], lat[o]) < NEIGHBOUR_KM]

        def neighbours_at(t):
            return tuple(o for o in near if 0 < t - ns[o] <= month)

        def places(rows):
            return [(float(lon[o]), float(lat[o])) for o in rows]

        targets = []
        for i in target_rows:
            if first <= ns[i] <= close:
                point = (float(lon[i]), float(lat[i]))
                if in_zone(point, region, centre, places(neighbours_at(ns[i]))):
                    targets.append(
                        {
                            "row": i,
                            "ns": ns[i],
                            "range": age_range(ns[i] - t_s),
                            "scored": ns[i] - t_s > to_ns(0.04),
                            "rate": {w: b.rate(ns[i], *point) for w, b in bases.items()},
                        }
                    )

        # Between two neighbouring marks the zone, the level, the factor and N are all fixed.
        marks = {t_s + to_ns(x) for x in (0.01, 0.04, 1, 7, 30)}
        marks |= {x["ns"] for x in targets} | set(edges_ns)
        for o in near:
            marks |= {ns[o], ns[o] + month}
        marks = sorted(t for t in marks if first <= t <= close)
        pieces = []
        for t1, t2 in itertools.pairwise(marks):
            name = (s, neighbours_at(t2))
            if name not in polygons:
                poly = zone_polygon(region, centre, places(name[1]))
                polygons[name] = (poly, area_km2(poly))
            poly, area = polygons[name]
            q = recorded_share(t2)
            pieces.append(
                {
                    "end": t2,
                    "range": age_range(t2 - t_s),
                    "scored": t1 >= t_s + to_ns(0.04),
                    "ground": q * area * (t2 - t1) / NS,
                    "exposure": {w: q * b.through(t1, t2, name, poly) for w, b in bases.items()},
                }
            )
        return {"opened": s, "first": first, "targets": targets, "pieces": pieces}

    fitted_tracks, scored_tracks = [follow(s) for s in fitted], [follow(s) for s in scored]

    mu1, mu0 = bases["e1"].mu, bases["e0"].mu
    f1 = fit_factors(fitted_tracks, "e1", mu1)
    f0 = fit_factors(fitted_tracks, "e0", mu0)

    fixed = {}
    for psi in PSIS:
        sums = {
            c: math.fsum(sequence_gain(t, mu1, f1, c, psi, highest) for t in fitted_tracks)
            for c in CS
        }
        best = min(CS, key=lambda c: (-sums[c], round(abs(c - 1) * 100), c))
        fixed[psi] = {
            "c": best,
            "gains": [sequence_gain(t, mu1, f1, best, psi, highest) for t in scored_tracks],
            "fitted_sums": sums,
        }

    def rows_of(tracks):
        return [[x["row"] for x in t["targets"] if x["scored"]] for t in tracks]

    return {
        "factors_b": f1,
        "factors_e0": f0,
        "e_f": [plain_less_b(t, mu1, f1, mu0, f0) for t in scored_tracks],
        "fixed_psi": fixed,
        "fitted_opened": fitted,
        "scored_opened": scored,
        "fitted_targets": rows_of(fitted_tracks),
        "scored_targets": rows_of(scored_tracks),
        "highest_multiplier": highest,
        "tracks": {"fitted": fitted_tracks, "scored": scored_tracks},
    }


# ---------------------------------------------------------------- self-test, on made-up rows


def made_up(raised, seed=7):
    """SYNTHETIC rows in a 3 degree box: an even background and a burst after each of six M 5s."""
    rng = np.random.default_rng(seed)
    rows = [(rng.uniform(0, 260), rng.uniform(0, 3), rng.uniform(0, 3), 0) for _ in range(70)]
    # Days 70 and 80, and days 150 and 160, are pairs 100 to 200 km apart: their zones share a border.
    for day, x, y in [
        (25, 1, 1),
        (70, 2, 2),
        (80, 0.6, 2),
        (150, 1, 2),
        (160, 2.3, 1.5),
        (210, 2, 1),
    ]:
        rows.append((day, x, y, 27))
        for _ in range(14):
            rows.append(
                (
                    day + 30 ** rng.uniform(-1.2, 1),
                    x + rng.normal(0, 0.25),
                    y + rng.normal(0, 0.25),
                    0,
                )
            )
    rows = sorted(r for r in rows if 0 < r[1] < 3 and 0 < r[2] < 3)
    days, x, y, big = (np.array(v) for v in zip(*rows, strict=True))
    bins = np.where(big > 0, big, np.minimum(rng.geometric(0.2, len(rows)) - 1, 20))
    edges, values = [0.0, 300.0], [0]
    if raised:
        edges, values = [0.0, 25.0, 26.0, 150.0, 152.5, 300.0], [0, 3, 0, 4, 0]
    level = np.array(
        [next(v for v, b in zip(values, edges[1:], strict=True) if d <= b) for d in days]
    )
    pmf = 0.8 ** np.arange(55)
    return {
        "days": days,
        "lon": x - 120.0,
        "lat": y + 34.0,
        "bin_index": bins,
        "level": level,
        "m_ref": 2.5,
        "delta_m": 0.1,
        "pmf": pmf / pmf.sum(),
        "region": [(-120, 34), (-117, 34), (-117, 37), (-120, 37)],
        "level_edges": edges,
        "level_values": values,
        "start": 20.0,
        "split": 130.0,
        "end": 300.0,
        "fitted_days": 100.0,
    }


MADE_E1 = {
    "log10_mu": -5.3, "log10_k0": -1.1, "a": 1.3, "log10_c": -2.0, "omega": 0.1,
    "log10_tau": 3.0, "log10_d": 1.3, "gamma": 0.6, "rho": 0.7,
}  # fmt: skip
MADE_E0 = {**MADE_E1, "log10_mu": -5.2, "log10_k0": -1.2, "a": 1.5, "omega": 0.15, "rho": 0.8}


def test_recording_laws():
    rng = np.random.default_rng(3)
    days = np.sort(rng.uniform(0, 5, 300))
    sizes = 2.5 + 0.1 * np.minimum(rng.geometric(0.2, 300) - 1, 40)
    assert all(recorded_hard(days, sizes, 50.0, 0.75))
    assert all(recorded_gradual(days, sizes, [0.0] * 300, 3.6, 1.25))
    assert not any(recorded_gradual(days, sizes, [1.0] * 300, 3.6, 1.25))
    hour = 1 / 24  # after an M 6.0: 6 - 4.5 + 0.75 x 1.380 = 2.535, so level 2.6
    assert recorded_hard([0, hour], [6.0, 2.5], 4.5, 0.75) == [True, False]
    assert recorded_hard([0, hour], [6.0, 2.6], 4.5, 0.75) == [True, True]
    assert recorded_hard([0, 0, 1e-6], [6.0, 2.5, 5.9], 4.5, 0.75) == [True, True, False]
    # the lost M 5.9 raises nothing: after a day the M 6.0 alone gives 1.5, so 2.5 is recorded
    assert recorded_hard([0, 1e-6, 1], [6.0, 5.9, 2.5], 4.5, 0.75) == [True, False, True]
    # a day after an M 7.3 the curve U is 3.7: u against Phi(2), and half 1.3 units lower
    for m, p in ((3.7, 0.9772498680518208), (2.4, 0.5)):
        for shift in (-1e-9, 1e-9):
            kept = recorded_gradual([0, 1], [7.3, m], [0.0, p + shift], 3.6, 1.25)
            assert kept == [True, shift < 0]


def test_equal_models():
    made = made_up(raised=False)
    out = slow_plain(**made, params_e1=MADE_E1, params_e0=MADE_E1, limit=None)
    assert len(out["fitted_opened"]) == 3
    assert len(out["scored_opened"]) == 3
    assert out["factors_b"] == out["factors_e0"]
    assert max(map(abs, out["e_f"])) < 1e-9
    for side in ("fitted", "scored"):
        for t in out["tracks"][side]:
            for highest in (None, 0.0, 1.1):
                assert sequence_gain(t, 1e-5, out["factors_b"], 1, 0, highest) == 0


def test_plain_by_hand():
    """E0's R, its count through a zone and its factors, each worked out in another way."""
    made = made_up(raised=True)
    out = slow_plain(**made, params_e1=MADE_E1, params_e0=MADE_E0, limit=0.45)
    ns = [to_ns(d) for d in made["days"]]
    p = MADE_E0
    mu, k0, c, tau, d = (10 ** p["log10_" + k] for k in ("mu", "k0", "c", "tau", "d"))

    def source(j, age, km):
        size = (made["bin_index"][j] + 0.5) * 0.1
        time = np.exp(-age / tau) * (age + c) ** (-1 - p["omega"])
        space = (km**2 + d * math.exp(p["gamma"] * size)) ** (-1 - p["rho"])
        return k0 * math.exp(p["a"] * size) * time * space

    assert any(made["bin_index"] < made["level"])
    for t in out["tracks"]["fitted"] + out["tracks"]["scored"]:
        for x in t["targets"]:
            total = 0.0
            for j in range(len(ns)):  # rows under their level too, each at weight 1
                if ns[j] < x["ns"]:
                    km = distance_km(
                        made["lon"][x["row"]], made["lat"][x["row"]], made["lon"][j], made["lat"][j]
                    )
                    total += source(j, (x["ns"] - ns[j]) / NS, km)
            assert math.isclose(total, x["rate"]["e0"], rel_tol=1e-10)
    # One whole zone by a grid of cells: the sequence of day 25 has no neighbour. Ages over 7 days.
    t = out["tracks"]["fitted"][0]
    centre = (made["lon"][t["opened"]], made["lat"][t["opened"]])
    step = 0.01
    xs, ys = np.meshgrid(np.arange(-120, -117, step) + step / 2, np.arange(34, 37, step) + step / 2)
    poly = zone_polygon(made["region"], centre, [])
    cells = [
        (a, b) for a, b in zip(xs.ravel(), ys.ravel(), strict=True) if in_polygon((a, b), poly)
    ]
    x, y = np.array(cells).T
    area = (RE * math.radians(step)) ** 2 * np.cos(np.radians(y))
    grid, t0, end = 0.0, ns[t["opened"]] + to_ns(7), ns[t["opened"]] + to_ns(30)
    for j in range(len(ns)):
        if ns[j] < end:
            km = distance_km(made["lon"][j], made["lat"][j], x, y)
            u1, u2 = max(t0 - ns[j], 0) / NS, (end - ns[j]) / NS
            v = np.linspace(math.log(u1 + c), math.log(u2 + c), 401)  # trapezium in ln(age + c)
            time = np.trapezoid(
                np.exp(v) * np.exp(-(np.exp(v) - c) / tau) * np.exp(v * (-1 - p["omega"])), v
            )
            at_zero = source(j, 0.0, km) / c ** (-1 - p["omega"])
            grid += time * float(np.sum(at_zero * area))
    exact = sum(x["exposure"]["e0"] for x in t["pieces"] if x["range"] == 2)
    assert math.isclose(grid, exact, rel_tol=2e-3), (grid, exact)
    # The factors: no nearby value does better on the objective itself.
    for which, mu_w, f in (
        ("e1", 10 ** MADE_E1["log10_mu"], out["factors_b"]),
        ("e0", mu, out["factors_e0"]),
    ):
        for k in range(3):

            def objective(value):
                total = 0.0
                for t in out["tracks"]["fitted"]:
                    for x in t["targets"]:
                        if x["scored"] and x["range"] == k:
                            total += math.log(mu_w + value * x["rate"][which])
                    for q in t["pieces"]:
                        if q["scored"] and q["range"] == k:
                            total -= value * q["exposure"][which]
                return total

            best = objective(f[k])
            assert all(objective(v) <= best + 1e-12 for v in np.linspace(0.2, 5, 500))
            assert all(
                objective(f[k] + s) <= best + 1e-12 for s in (-1e-4, 1e-4) if 0.2 <= f[k] + s <= 5
            )


if __name__ == "__main__":
    for test in (test_recording_laws, test_equal_models, test_plain_by_hand):
        test()
        print(test.__name__, "passed")
