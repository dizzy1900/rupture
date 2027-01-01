# ruff: noqa: B023, E501, E741, PLC3002, PLR0912, PLR0915, PLR0917, SIM102
"""A slow, plain second calculation of the sequence measurement (plan.md, section 1; mark K2).

Written from the plan alone, without sight of the device it checks. Nothing is imported from rupture.
Every instant is a whole number of nanoseconds; every span is half-open on the left, (a, b].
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


# ---------------------------------------------------------------- the measurement


def slow_sequences(
    days,
    lon,
    lat,
    bin_index,
    level,
    *,
    m_ref,
    delta_m,
    pmf,
    params,
    region,
    level_edges,
    level_values,
    end,
    f,
    c,
    psi,
    limit,
    fitted_days,
):
    ns = [to_ns(d) for d in days]
    lon, lat = np.asarray(lon, float), np.asarray(lat, float)
    bins, level = np.asarray(bin_index, int), np.asarray(level, int)
    pmf = np.asarray(pmf, float)
    n_rows = len(ns)
    region = [(float(x), float(y)) for x, y in region]
    if region[0] == region[-1]:
        region = region[:-1]
    mu, k0 = 10 ** params["log10_mu"], 10 ** params["log10_k0"]
    c_om, tau, d = 10 ** params["log10_c"], 10 ** params["log10_tau"], 10 ** params["log10_d"]
    a, omega, gamma, rho = params["a"], params["omega"], params["gamma"], params["rho"]
    alpha = a - rho * gamma
    ks = np.arange(len(pmf))
    tail_q = [float(np.sum(pmf[l:])) for l in range(len(pmf))]
    tail_a = [float(np.sum(pmf[l:] * np.exp(alpha * ks[l:] * delta_m))) for l in range(len(pmf))]

    is_target = bins >= level
    src = [j for j in range(n_rows) if is_target[j]]
    src_ns = np.array([ns[j] for j in src], dtype=np.int64)
    excess = (bins[src] + 0.5) * delta_m
    delta = d * np.exp(gamma * excess)
    weight = np.array([tail_a[0] / tail_a[level[j]] for j in src])
    strength = weight * k0 * np.exp(a * excess)  # times omori shape times (r^2 + delta)^(-1-rho)
    plane = strength * math.pi / rho * delta ** (-rho)  # the same, summed over the plane

    # n: direct aftershocks of a mean event within fitted_days, over all magnitudes
    within = float(
        omori_integral(np.array([0.0]), np.array([float(fitted_days)]), c_om, omega, tau)[0]
    )
    n_direct = 0.0
    for k in ks:
        size = (k + 0.5) * delta_m
        n_direct += pmf[k] * k0 * math.pi / rho * d ** (-rho) * math.exp(alpha * size) * within

    def cap(fu):
        if limit is None:
            return math.inf
        return fu if n_direct >= limit else max(fu, limit / n_direct)

    def factor(age):
        return f[0] if age <= day_ns(1) else f[1] if age <= day_ns(7) else f[2]

    def day_ns(x):
        return to_ns(x)

    def triggered(i):
        """R at row i, from sources strictly before it."""
        before = src_ns < ns[i]
        age = (ns[i] - src_ns[before]) / NS
        r = distance_km(lon[i], lat[i], lon[np.array(src)[before]], lat[np.array(src)[before]])
        shape = np.exp(-age / tau) * (age + c_om) ** (-1 - omega)
        return float(np.sum(strength[before] * shape * (r**2 + delta[before]) ** (-1 - rho)))

    edges_ns = [to_ns(x) for x in level_edges]

    def level_at(t):
        for i in range(len(level_values)):
            if edges_ns[i] < t <= edges_ns[i + 1]:
                return int(level_values[i])
        raise ValueError(f"no level is stated at day {t / NS}")

    # 1. Opening.
    opened = []
    for i in range(n_rows):
        if m_ref + bins[i] * delta_m < 5.0 - 1e-9:
            continue
        near = False
        for s in opened:
            if 0 < ns[i] - ns[s] <= day_ns(OPEN_DAYS):
                if distance_km(lon[s], lat[s], lon[i], lat[i]) <= OPEN_KM:
                    near = True
        if not near:
            opened.append(i)

    rate_cache = {}
    results = []
    for s in opened:
        t_s = ns[s]
        close = t_s + day_ns(OPEN_DAYS)
        if close > to_ns(end):
            continue
        centre = (float(lon[s]), float(lat[s]))
        near = [o for o in opened if o != s and distance_km(*centre, lon[o], lat[o]) < NEIGHBOUR_KM]

        def neighbours_at(t):
            return tuple(o for o in near if 0 < t - ns[o] <= day_ns(OPEN_DAYS))

        def places(key):
            return [(float(lon[o]), float(lat[o])) for o in key]

        # 2. Which targets lie in the zone as it stands at their own time.
        members = []
        for i in range(n_rows):
            if is_target[i] and t_s + day_ns(0.01) <= ns[i] <= close:
                if in_zone(
                    (float(lon[i]), float(lat[i])), region, centre, places(neighbours_at(ns[i]))
                ):
                    members.append(i)
        for i in members:
            if i not in rate_cache:
                rate_cache[i] = triggered(i)

        # Instants at which anything changes; between two of them zone, level, f and N are fixed.
        marks = {t_s + day_ns(x) for x in (0.01, 0.04, 1, 7, 30)}
        marks |= {ns[i] for i in members} | set(edges_ns)
        for o in near:
            marks |= {ns[o], ns[o] + day_ns(OPEN_DAYS)}
        marks = sorted(t for t in marks if t_s + day_ns(0.01) <= t <= close)

        zones = {}  # neighbours open -> [polygon, area, mass of each source (nan: not yet)]
        m_at, log_a, log_b, listed = {}, [], [], []
        big_n, big_l = 0.0, 0.0
        expected_a = expected_b = gain = 0.0

        def handle(t):
            """Targets at instant t: all see N from strictly earlier ones, then join it."""
            nonlocal big_n, gain
            joining = 0.0
            for i in members:
                if ns[i] != t:
                    continue
                age = t - t_s
                fu, r = factor(age), rate_cache[i]
                m = min(c * fu * (1 + psi * big_n) / (1 + psi * big_l), cap(fu))
                m_at[i] = m
                joining += m * r / (mu + m * r)
                if age > day_ns(0.01):
                    listed.append(i)
                    log_b.append(math.log(mu + fu * r))
                    log_a.append(math.log(mu + m * r))
                    if age > day_ns(0.04):
                        gain += log_a[-1] - log_b[-1]
            big_n += joining

        handle(marks[0])
        for t1, t2 in itertools.pairwise(marks):
            q = tail_q[level_at(t2)]
            fu = factor(t2 - t_s)
            key = neighbours_at(t2)
            if key not in zones:
                poly = zone_polygon(region, centre, places(key))
                zones[key] = [poly, area_km2(poly), np.full(len(src), np.nan)]
            poly, area, mass = zones[key]
            before = np.nonzero(src_ns < t2)[0]
            for j in before:
                if math.isnan(mass[j]):
                    row = src[j]
                    mass[j] = zone_mass(
                        float(lon[row]), float(lat[row]), float(delta[j]), rho, poly
                    )
            # integral of Rzone over (t1, t2]
            u1 = np.maximum(t1 - src_ns[before], 0) / NS
            u2 = (t2 - src_ns[before]) / NS
            whole = 0.0
            if len(before):
                whole = float(
                    np.sum(plane[before] * mass[before] * omori_integral(u1, u2, c_om, omega, tau))
                )
            x_all = q * whole
            # integral of q m Rzone, with x = integral of q Rzone so far as the variable:
            # c f G = c f (1 + psi N) / (1 + psi (L + c f x)), which only falls as x grows.
            top, ceiling = c * fu * (1 + psi * big_n), cap(fu)
            if psi == 0:
                part_a = min(c * fu, ceiling) * x_all
            else:
                x_held = 0.0  # how far the limit holds
                if top / (1 + psi * big_l) > ceiling:
                    x_held = min(x_all, ((top / ceiling - 1) / psi - big_l) / (c * fu))
                start = 1 + psi * (big_l + c * fu * x_held)
                part_a = (ceiling * x_held if x_held > 0 else 0.0) + (
                    1 + psi * big_n
                ) / psi * math.log1p(psi * c * fu * (x_all - x_held) / start)
            if t1 >= t_s + day_ns(0.04):
                background = q * mu * area * (t2 - t1) / NS
                expected_b += background + fu * x_all
                expected_a += background + part_a
                gain -= part_a - fu * x_all
            big_l += c * fu * x_all
            handle(t2)
        results.append(
            {
                "opened": s,
                "targets": listed,
                "log_rate_b": log_b,
                "log_rate_a": log_a,
                "expected_b": expected_b,
                "expected_a": expected_a,
                "gain": gain,
            }
        )
    return results
