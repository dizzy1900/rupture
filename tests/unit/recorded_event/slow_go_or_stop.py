# ruff: noqa: RUF100
# ruff: noqa: ANN001, ANN201, ANN202, ANN204, E741, PLR0917
"""A slow, plain second calculation of guard G2's profile and ``d`` (go-or-stop plan, mark Q4).

Written from section 3 of ``experiments/_sequence-go-or-stop/plan.md`` and section 1 of
``experiments/_sequence-measurement/plan.md`` by someone who had not read the program it checks, nor
``scoring/recorded_event/sequences.py`` or ``fast.py``. Nothing is imported from rupture. The
sphere, the polygons and zone membership come from the earlier slow program ``slow_wrong_curve.py``;
the base, the time integral and the mass of a kernel in a zone are worked out here in another way.

Plain ETAS: every recorded row is a source at weight 1. At ``delta`` the rate is ``mu + f R`` with

    R(t, x) = sum over rows j strictly before t of  kappa_j h(t - t_j) s_j(distance)
    kappa_j = exp(ln_kappa0(delta) + (alpha + delta) (k_j + 1/2) delta_m)

and ``ln_kappa0(delta)`` such that ``sum_k p_k kappa_k``, over the whole law, does not move. Nothing
else moves, so ``h``, ``s`` and the zones are worked out once, per source, and weighted by
``kappa_j`` afterwards. ``mu`` does not move either: its expected count is the same at every
``delta``, cancels in the profile and is left out.

Every instant is a whole number of nanoseconds; spans are half-open on the left, (a, b].
"""

import itertools
import math

import numpy as np

from tests.unit.recorded_event.slow_wrong_curve import (
    NEIGHBOUR_KM,
    OPEN_DAYS,
    OPEN_KM,
    RE,
    age_range,
    distance_km,
    in_zone,
    to_ns,
    zone_polygon,
)

NS = 86400e9
GL_X, GL_W = np.polynomial.legendre.leggauss(16)
F_LOW, F_HIGH = 0.2, 5.0
EQUAL = 1e-9  # nats
OPENS_AT = 5.0


# ---------------------------------------------------------------- the base


class Plain:
    """The numbers behind ``x``, whose ten entries ``gradient.to_unconstrained`` names."""

    def __init__(self, x, law, fine):
        x = [float(v) for v in x]
        self.mu = math.exp(x[0])
        self.ln_kappa0, self.alpha = x[1], x[2]
        self.c, self.tau = math.exp(x[3]), math.exp(x[5])
        self.omega = -0.9 + (0.99 + 0.9) / (1 + math.exp(-x[4]))
        self.d, self.gamma, self.rho = math.exp(x[6]), x[7], math.exp(x[8])
        self.pmf = [float(p) for p in law.pmf]
        self.delta_m, self.fine = float(law.delta_m), fine
        # exp(-60) of the tail of h is left out
        self.whole = float(self.omori(np.zeros(1), np.array([60 * self.tau]))[0])

    def omori(self, u1, u2):
        """Integral of exp(-u/tau) (u+c)^(-1-omega) from u1 to u2, by Gauss's rule in ln(u+c).

        Panels are at most 0.5 wide in ln(u+c), halved by ``fine``."""
        span = np.log1p((u2 - u1) / (u1 + self.c))
        panels = max(1, math.ceil(float(np.max(span)) / 0.5)) * self.fine
        width, total = span / panels, np.zeros(len(u1))
        for p in range(panels):
            for node, weight in zip(GL_X, GL_W, strict=True):
                v = (u1 + self.c) * np.exp(width * (p + (1 + node) / 2))  # u + c
                total += weight * width / 2 * np.exp(-(v - self.c) / self.tau) * v**-self.omega
        return total

    def h(self, u):
        return np.exp(-u / self.tau) * (u + self.c) ** (-1 - self.omega) / self.whole

    def scale(self, bins):
        """The spatial kernel's own squared distance, for each source."""
        return self.d * np.exp(self.gamma * (bins + 0.5) * self.delta_m)

    def s(self, km, scale):
        return self.rho / math.pi * scale**self.rho * (km**2 + scale) ** (-1 - self.rho)

    def branching(self, ln_kappa0, alpha):
        return math.fsum(
            p * math.exp(ln_kappa0 + alpha * (k + 0.5) * self.delta_m)
            for k, p in enumerate(self.pmf)
        )

    def kappa(self, bins, delta):
        """What each source gives at ``delta``, with the branching ratio kept."""
        alpha = self.alpha + delta
        gone = self.branching(self.ln_kappa0, alpha) / self.branching(self.ln_kappa0, self.alpha)
        return np.exp(self.ln_kappa0 - math.log(gone) + alpha * (bins + 0.5) * self.delta_m)


# ---------------------------------------------------------------- the mass of a kernel in a zone


def within(r, scale, rho):
    """Kernel mass nearer than ``r``: 2 pi times the integral of s(r) Re sin(r / Re) dr.

    With v = r^2 + scale and sin's first three terms, each part is a difference of powers of v."""
    ln = np.log1p(r**2 / scale)  # of v at r over v at 0

    def power(p):  # integral of v^(p - 1) dv, over scale^p
        return ln if p == 0 else np.expm1(p * ln) / p

    one, two, three = power(-rho), power(1 - rho), power(2 - rho)
    first = two - one
    second = three - 2 * two + one
    return rho * (one - scale / (6 * RE**2) * first + scale**2 / (120 * RE**4) * second)


def seen_from(lon0, lat0, x, y):
    """East, north and up of a point (radians) on the unit sphere, for someone at the source."""
    dx, half = x - lon0, np.sin((x - lon0) / 2) ** 2
    e = np.cos(y) * np.sin(dx)
    n = np.sin(y - lat0) + 2 * math.sin(lat0) * np.cos(y) * half
    z = np.cos(y - lat0) - 2 * math.cos(lat0) * np.cos(y) * half
    return e, n, z


def mass_in(lon, lat, scale, rho, poly, fine=1):
    """Share of a source's kernel inside ``poly``: the integral of ``within(r)`` over the bearing,
    once round the border, over 2 pi. True for a source inside or outside.

    Edges are straight in longitude and latitude and are followed exactly. On each, Gauss panels
    start at the point nearest the source and double in width away from it.
    """
    lon0, lat0 = math.radians(lon), math.radians(lat)
    corners = [(math.radians(a), math.radians(b)) for a, b in poly]
    total = turned = 0.0
    for i in range(len(corners)):
        (xa, ya), (xb, yb) = corners[i], corners[(i + 1) % len(corners)]
        dx, dy = xb - xa, yb - ya
        turned += xa * yb - xb * ya

        def at(s, xa=xa, ya=ya, dx=dx, dy=dy):
            x, y = xa + s * dx, ya + s * dy
            e, n, z = seen_from(lon0, lat0, x, y)
            de = np.cos(y) * np.cos(x - lon0) * dx - np.sin(y) * np.sin(x - lon0) * dy
            dn = (
                np.cos(y - lat0) * dy
                + 2 * math.sin(lat0) * (-np.sin(y) * dy) * np.sin((x - lon0) / 2) ** 2
                + math.sin(lat0) * np.cos(y) * np.sin(x - lon0) * dx
            )
            return e, n, z, de, dn

        near = 0.5
        for _ in range(8):  # only has to be near: it places the panels
            e, n, _, de, dn = at(near)
            near = min(1.0, max(0.0, near - float((e * de + n * dn) / (de**2 + dn**2))))
        e, n, _, de, dn = at(near)
        away, long = RE * math.hypot(e, n), RE * math.hypot(de, dn)
        step = max(away, math.sqrt(scale)) / 2 / long
        cuts = {0.0, 1.0, near}
        for way in (-1, 1):
            reach = step
            while 0 < near + way * reach < 1:
                cuts.add(near + way * reach)
                reach = 2 * reach + step
        cuts = sorted(cuts)
        panels = [
            (a + (b - a) * j / fine, (b - a) / fine)
            for a, b in itertools.pairwise(cuts)
            for j in range(fine)
        ]
        low, width = (np.array(v)[:, None] for v in zip(*panels, strict=True))
        e, n, z, de, dn = at(low + width * (1 + GL_X[None, :]) / 2)
        r = RE * np.arctan2(np.hypot(e, n), z)
        bearing_moves = (n * de - e * dn) / (e**2 + n**2)
        total += float(np.sum(GL_W * width / 2 * within(r, scale, rho) * bearing_moves))
    # bearings run clockwise
    return -math.copysign(1.0, turned) * total / (2 * math.pi)


# ---------------------------------------------------------------- sequences


def openings(ns, lon, lat, sizes):
    month, opened = to_ns(OPEN_DAYS), []
    for i in range(len(ns)):
        if sizes[i] < OPENS_AT - 1e-9:
            continue
        if not any(
            0 < ns[i] - ns[s] <= month and distance_km(lon[s], lat[s], lon[i], lat[i]) <= OPEN_KM
            for s in opened
        ):
            opened.append(i)
    return opened


def follow(s, opened, rows, ns, steps, law, geometry, base):
    """What a sequence needs at any ``delta``: for each scored target and for each piece of its
    scored ages, the age range and what each source adds per unit of its ``kappa``."""
    lon, lat = np.asarray(rows.lon, float), np.asarray(rows.lat, float)
    bins, level = np.asarray(rows.bin_index, int), np.asarray(rows.level, int)
    region = [(float(a), float(b)) for a, b in geometry.lon_lat_vertices]
    if region[0] == region[-1]:
        region.pop()
    times, scale = np.array(ns, dtype=np.int64), base.scale(bins)
    month = to_ns(OPEN_DAYS)
    first, close = ns[s] + to_ns(0.04), ns[s] + month
    centre = (float(lon[s]), float(lat[s]))
    near = [o for o in opened if o != s and distance_km(*centre, lon[o], lat[o]) < NEIGHBOUR_KM]

    def neighbours(t):
        return tuple((float(lon[o]), float(lat[o])) for o in near if 0 < t - ns[o] <= month)

    targets = []
    for i in range(len(ns)):
        if not (first < ns[i] <= close and bins[i] >= level[i]):
            continue
        if not in_zone((float(lon[i]), float(lat[i])), region, centre, neighbours(ns[i])):
            continue
        adds = np.zeros(len(ns))
        for j in range(len(ns)):
            if ns[j] < ns[i]:
                km = float(distance_km(lon[j], lat[j], lon[i], lat[i]))
                adds[j] = base.h((ns[i] - ns[j]) / NS) * base.s(km, scale[j])
        targets.append((age_range(ns[i] - ns[s]), adds))

    # Between two marks the zone, the level and the age range are all fixed.
    edges = [to_ns(t) for t in steps.edges]
    marks = {first, close, ns[s] + to_ns(1), ns[s] + to_ns(7)} | set(edges)
    for o in near:
        marks |= {ns[o], ns[o] + month}
    pieces, masses = [], {}
    for t1, t2 in itertools.pairwise(sorted(t for t in marks if first <= t <= close)):
        others = neighbours(t2)
        if others not in masses:
            poly = zone_polygon(region, centre, others)
            masses[others] = np.array(
                [
                    mass_in(
                        float(lon[j]), float(lat[j]), float(scale[j]), base.rho, poly, base.fine
                    )
                    if ns[j] < close
                    else 0.0
                    for j in range(len(ns))
                ]
            )
        (share,) = (
            math.fsum(base.pmf[int(l) :])
            for a, b, l in zip(edges, edges[1:], steps.level, strict=False)
            if a < t2 <= b
        )
        before = np.nonzero(times < t2)[0]
        adds = np.zeros(len(ns))
        u1 = np.maximum(t1 - times[before], 0) / NS
        adds[before] = base.omori(u1, (t2 - times[before]) / NS) / base.whole
        pieces.append((age_range(t2 - ns[s]), share * masses[others] * adds))
    return targets, pieces


# ---------------------------------------------------------------- scores


def at_delta(track, kappa):
    """R at each scored target and the expected count (f = 1, without mu), by age range."""
    rates, counts = [[], [], []], [[], [], []]
    for k, adds in track[0]:
        rates[k].append(math.fsum(kappa * adds))
    for k, adds in track[1]:
        counts[k].append(math.fsum(kappa * adds))
    return rates, [math.fsum(c) for c in counts]


def factor(rates, count, mu):
    """Where the slope of the sum of ln(mu + f R) less f times the count is 0, in 0.2 to 5."""

    def slope(f):
        return math.fsum(r / (mu + f * r) for r in rates) - count

    if not rates and count == 0:
        return 1.0
    low, high = F_LOW, F_HIGH
    if slope(low) <= 0:
        return low
    if slope(high) >= 0:
        return high
    for _ in range(80):
        middle = (low + high) / 2
        if slope(middle) > 0:
            low = middle
        else:
            high = middle
    return (low + high) / 2


def scores(tracks, base, bins, delta):
    """Each sequence's log score at ``delta`` with the factors fitted at ``delta``, and those."""
    seen = [at_delta(t, base.kappa(bins, delta)) for t in tracks]
    f = [
        factor(
            [r for rates, _ in seen for r in rates[k]],
            math.fsum(counts[k] for _, counts in seen),
            base.mu,
        )
        for k in range(3)
    ]
    each = [
        math.fsum(math.log(base.mu + f[k] * r) for k in range(3) for r in rates[k])
        - math.fsum(f[k] * counts[k] for k in range(3))
        for rates, counts in seen
    ]
    return each, f


def top(grid, total):
    """``d``: the top of the parabola through the highest grid value and its two neighbours."""
    grid, total = [float(g) for g in grid], [float(v) for v in total]
    order = sorted(range(len(grid)), key=lambda i: grid[i])
    grid, total = [grid[i] for i in order], [total[i] for i in order]
    best = max(total)
    ties = [i for i in range(len(grid)) if total[i] >= best - EQUAL]
    i = min(ties, key=lambda i: (round(abs(grid[i]), 9), grid[i]))
    if i in {0, len(grid) - 1}:
        return grid[i]
    left, mid, right = total[i - 1 : i + 2]
    if max(left, mid, right) - min(left, mid, right) <= EQUAL:
        return grid[i]
    a, b = grid[i] - grid[i - 1], grid[i + 1] - grid[i]
    rise, fall = (mid - left) / a, (mid - right) / b  # slopes half-way to either neighbour
    return grid[i] + (rise * b - fall * a) / (2 * (rise + fall))


# ---------------------------------------------------------------- the whole


def slow_profile(rows, steps, law, geometry, x, split, start, grid, *, fine=1, details=None):
    """One array over ``grid`` for each fitted sequence, in the order they open, and ``d``.

    ``fine`` divides every quadrature panel. A dict given as ``details`` receives the first rows of
    the fitted sequences, the factors at each ``delta`` and the tracks.
    """
    ns = [to_ns(t) for t in rows.days]
    bins = np.asarray(rows.bin_index, int)
    sizes = law.m_ref + bins * law.delta_m
    base = Plain(x, law, fine)
    opened = openings(ns, rows.lon, rows.lat, sizes)
    month = to_ns(OPEN_DAYS)
    fitted = [s for s in opened if ns[s] >= to_ns(start) and ns[s] + month <= to_ns(split)]
    tracks = [follow(s, opened, rows, ns, steps, law, geometry, base) for s in fitted]
    zero, f_zero = scores(tracks, base, bins, 0.0)
    made = [scores(tracks, base, bins, float(delta)) for delta in grid]
    profiles = [np.array([each[i] - zero[i] for each, _ in made]) for i in range(len(fitted))]
    if details is not None:
        details.update(fitted=fitted, factors=[f for _, f in made], factors_zero=f_zero)
        details.update(tracks=tracks, base=base)
    total = [math.fsum(p[g] for p in profiles) for g in range(len(grid))]
    return profiles, top(grid, total)
