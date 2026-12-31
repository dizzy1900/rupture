"""Synthetic global catalogues for the EEPAS null (ADR-0108, proposed). SYNTHETIC only.

``experiments/_eepas-null/plan.md``, sections 1 and 2, declared the sphere, the zones, the laws and
the clock before this code. Nothing here reads a catalogue.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from itertools import pairwise

import numpy as np
from scipy.special import ndtr, ndtri

from rupture.domain.magnitude_law import MagnitudeLaw, TaperComponent
from rupture.models.eepas.rates import (
    AREA,
    B_M,
    B_T,
    LAG,
    LN10,
    M_INPUT,
    M_TARGET,
    RADIUS,
    SIGMA_M,
    SIGMA_T,
    Catalog,
    FloatArray,
    IntArray,
    Ppe,
    Transient,
)

YEAR = 365.25
BURN_IN, FIT_FROM, FIT_TO, PAPER_TO, END = 100.0, 30.0, 50.0, 56.0, 66.0  # years
BETA = 0.671 * 1.5 * LN10
TARGETS_A_YEAR = 4.0

SHARES = np.array([0.650, 0.166, 0.076, 0.108])
CORNERS = (8.75, 7.59, 7.38, 6.79)
ARCS = ((40, 1280.0), (40, 1500.0), (40, 1500.0), (30, 1500.0))
DIFFUSE = (0.0, 0.2, 0.0, 0.0)
PIECE, BLOCK = 20.0, 5

TAILS = tuple(
    MagnitudeLaw(
        label=f"zone-{k}", kind="tapered", components=(TaperComponent(weight=1.0, corner=c),)
    )
    for k, c in enumerate(CORNERS)
)


@dataclass(frozen=True)
class Geography:
    width: float  # km
    spread: float  # sd of the log rate along strike


@dataclass(frozen=True)
class Law:
    """An ETAS law with independent magnitudes. ``productivity`` counts the uncut kernel."""

    name: str
    m0: float
    alpha: float = 0.0
    c: float = 1.0
    p: float = 2.0
    z0: float = 1.0
    gamma: float = 0.0
    q: float = 2.0
    productivity: float = 0.0
    longest: float = math.inf  # days
    furthest: float = math.inf  # km


def _with_branching(n: float, law: Law) -> Law:
    factor = TAILS[0].productivity_factor(law.alpha, beta=BETA, m_lower=law.m0)
    return Law(**{**law.__dict__, "productivity": n / factor})


LAWS: dict[str, Law] = {
    "P": Law("P", 5.95),
    "A": _with_branching(0.559, Law("A", 5.0, 0.942, 0.0408, 1.25, 11.87, 0.471, 1.95)),
    "B": _with_branching(0.73, Law("B", 5.1, 1.70, 0.0083, 1.06, 9.2, 0.50, 2.03)),
    "C": Law(
        "C",
        5.5,
        1.2652,
        0.141,
        1.2062,
        19.187,
        0.0,
        1.6021,
        0.14902,
        longest=3650.0,
        furthest=400.0,
    ),
    "D": _with_branching(0.80, Law("D", 5.5, 2.3, 0.03, 1.21, 4.85, 0.805, 1.68)),
}


INPUTS_PER_TARGET = 10.0 ** (0.93 * (M_TARGET - M_INPUT))
"""Published, and imposed on every world by thinning the smaller events (plan, section 6b)."""

# Published shapes; ``a`` set so that each past event adds 1/t to the map (plan, section 6a).
TRUE_PPE = Ppe(a=0.2302, d=45.5, s=5.61e-13)
TRUE_BETA, TRUE_BETA_EEP = 1.13 * LN10, 0.93 * LN10


def true_transient(mu: float) -> Transient:
    return Transient(a_m=1.45, a_t=1.20, sigma_a=4.45, b_a=0.43, mu=mu, beta=TRUE_BETA_EEP)


# --------------------------------------------------------------------------- geometry
def uniform_points(rng: np.random.Generator, n: int) -> FloatArray:
    x = rng.standard_normal((n, 3))
    return np.asarray(x / np.linalg.norm(x, axis=1, keepdims=True))


def displace(rng: np.random.Generator, origin: FloatArray, r2: FloatArray) -> FloatArray:
    """Points at squared chord ``r2`` from ``origin``, in uniform directions."""
    n = len(origin)
    side = rng.standard_normal((n, 3))
    side -= np.einsum("ij,ij->i", side, origin)[:, None] * origin
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    half = r2 / (4.0 * RADIUS**2)  # sin^2 of half the angle
    cosine, sine = 1.0 - 2.0 * half, 2.0 * np.sqrt(half * (1.0 - half))
    out = cosine[:, None] * origin + sine[:, None] * side
    return np.asarray(out / np.linalg.norm(out, axis=1, keepdims=True))


@dataclass(frozen=True)
class Places:
    """The pieces of one world's arcs, by zone, with cumulative rates."""

    centres: tuple[FloatArray, ...]
    cumulative: tuple[FloatArray, ...]
    width: float

    @classmethod
    def draw(cls, rng: np.random.Generator, geography: Geography) -> Places:
        centres, cumulative = [], []
        for number, length in ARCS:
            pieces = round(length / PIECE)
            middle, pole = uniform_points(rng, number), uniform_points(rng, number)
            along = np.cross(pole, middle)
            along /= np.linalg.norm(along, axis=1, keepdims=True)
            angle = (np.arange(pieces) + 0.5 - pieces / 2.0) * PIECE / RADIUS
            points = (
                np.cos(angle)[None, :, None] * middle[:, None, :]
                + np.sin(angle)[None, :, None] * along[:, None, :]
            )
            blocks = math.ceil(pieces / BLOCK)
            logs = geography.spread * rng.standard_normal((number, blocks))
            rate = np.exp(np.repeat(logs, BLOCK, axis=1)[:, :pieces])
            centres.append(points.reshape(-1, 3))
            total = np.cumsum(rate.ravel())
            cumulative.append(total / total[-1])
        return cls(tuple(centres), tuple(cumulative), geography.width)

    def sample(self, rng: np.random.Generator, zone: IntArray) -> FloatArray:
        out = np.empty((zone.size, 3))
        for k in range(len(ARCS)):
            here = np.flatnonzero(zone == k)
            piece = np.searchsorted(self.cumulative[k], rng.random(here.size), side="right")
            origin = self.centres[k][np.minimum(piece, len(self.centres[k]) - 1)]
            r2 = np.minimum(-2.0 * self.width**2 * np.log(1.0 - rng.random(here.size)), 4e7)
            out[here] = displace(rng, origin, r2)
            diffuse = here[rng.random(here.size) < DIFFUSE[k]]
            out[diffuse] = uniform_points(rng, diffuse.size)
        return out


# --------------------------------------------------------------------------- the ETAS worlds
@dataclass(frozen=True)
class World:
    catalog: Catalog  # M >= 5.95 from year 0 to END
    expected_targets: float  # sum over all simulated events of P(M >= 7.45): for the rate
    expected_small: float  # the same for 5.95 <= M < 7.45, before thinning


def _magnitudes(rng: np.random.Generator, law: Law, zone: IntArray) -> FloatArray:
    out = np.empty(zone.size)
    for k, tail in enumerate(TAILS):
        here = zone == k
        out[here] = tail.sample(int(here.sum()), beta=BETA, m_lower=law.m0, rng=rng)
    return out


def offspring(
    rng: np.random.Generator,
    law: Law,
    parents: tuple[FloatArray, FloatArray, FloatArray],
    end: float,
) -> tuple[IntArray, FloatArray, FloatArray]:
    """One generation: parent index, time (days) and place of every child before ``end``."""
    t, m, xyz = parents
    count = rng.poisson(law.productivity * np.exp(law.alpha * (m - law.m0)))
    parent = np.repeat(np.arange(t.size, dtype=np.int64), count)
    delay = law.c * np.expm1(-np.log(1.0 - rng.random(parent.size)) / (law.p - 1.0))
    soon = (delay < law.longest) & (t[parent] + delay < end)
    parent, delay = parent[soon], delay[soon]
    z = law.z0 * np.exp(law.gamma * (m[parent] - law.m0))
    r2 = z**2 * np.expm1(-np.log(1.0 - rng.random(parent.size)) / (law.q - 1.0))
    near = r2 < min(law.furthest**2, 4.0 * RADIUS**2)
    parent = parent[near]
    return parent, t[parent] + delay[near], displace(rng, xyz[parent], r2[near])


def simulate(
    rng: np.random.Generator,
    law: Law,
    geography: Geography,
    background_a_year: float,
    keep_small: float = 1.0,
) -> World:
    """One world: the background and all its descendants, then only what a catalogue would hold.

    Events below ``M_TARGET`` are recorded with probability ``keep_small``.
    """
    places = Places.draw(rng, geography)
    start, end = -BURN_IN * YEAR, END * YEAR
    n = int(rng.poisson(background_a_year * (BURN_IN + END)))
    t = np.sort(rng.uniform(start, end, n))
    zone = rng.choice(len(SHARES), size=n, p=SHARES).astype(np.int64)
    m, xyz = _magnitudes(rng, law, zone), places.sample(rng, zone)
    kept, large, small = [], 0.0, 0.0
    above = [float(tail.survival(M_TARGET, beta=BETA, m_lower=law.m0)) for tail in TAILS]
    between = [
        float(tail.survival(M_INPUT, beta=BETA, m_lower=law.m0)) - share
        for tail, share in zip(TAILS, above, strict=True)
    ]
    while t.size:
        inside = t >= 0.0
        large += float(np.asarray(above)[zone[inside]].sum())
        small += float(np.asarray(between)[zone[inside]].sum())
        keep = inside & (m >= M_INPUT)
        keep &= (m >= M_TARGET) | (rng.random(m.size) < keep_small)
        kept.append((t[keep], m[keep], xyz[keep]))
        parent, t, places_of = offspring(rng, law, (t, m, xyz), end)
        zone, xyz = zone[parent], places_of
        m = _magnitudes(rng, law, zone)
    times = np.concatenate([k[0] for k in kept])
    order = np.argsort(times, kind="stable")
    catalog = Catalog(
        times[order],
        np.concatenate([k[1] for k in kept])[order],
        np.concatenate([k[2] for k in kept])[order],
    )
    return World(catalog, large, small)


# --------------------------------------------------------------------------- EEPAS-true worlds
@dataclass(frozen=True)
class EepasDraw:
    catalog: Catalog
    drawn: int
    expected: float


def draw_eepas(
    rng: np.random.Generator, history: Catalog, mu: float, *, hybrid: bool = False
) -> EepasDraw:
    """Replace the large events after ``FIT_FROM`` by a draw from the published EEPAS rate.

    ``hybrid`` keeps each of them with probability ``mu`` in place of drawing the map's share.
    Steps are as long as the lag, so what an event adds to the rate starts after its own step ends.
    """
    model = true_transient(mu)
    begin, stop = FIT_FROM * YEAR, END * YEAR
    fixed = (history.t < begin) | (history.m < M_TARGET)
    if hybrid:
        fixed |= rng.random(history.t.size) < mu
    current = history.select(fixed)
    drawn, expected = 0, 0.0
    edges = np.append(np.arange(begin, stop, LAG), stop)
    for start, end in pairwise(edges):
        past = current.select(current.t < start)
        new = [_draw_transient(rng, past, model, start, end)]
        expected += model.count(past, start, end)
        if not hybrid:
            new.append(_draw_map(rng, past, mu, start, end))
            expected += mu * TRUE_PPE.count(past, start, end)
        t = np.concatenate([part[0] for part in new])
        if t.size == 0:
            continue
        drawn += t.size
        t = np.concatenate([current.t, t])
        order = np.argsort(t, kind="stable")
        m = np.concatenate([current.m, *(part[1] for part in new)])
        xyz = np.concatenate([current.xyz, *(part[2] for part in new)])
        current = Catalog(t[order], m[order], xyz[order])
    return EepasDraw(current, drawn, expected)


_Drawn = tuple[FloatArray, FloatArray, FloatArray]


def _pick(rng: np.random.Generator, mass: FloatArray) -> IntArray:
    number = int(rng.poisson(float(mass.sum())))
    if number == 0:
        return np.empty(0, dtype=np.int64)
    return rng.choice(mass.size, size=number, p=mass / mass.sum()).astype(np.int64)


def _draw_map(
    rng: np.random.Generator, past: Catalog, mu: float, start: float, end: float
) -> _Drawn:
    big = past.select((past.m >= M_TARGET) & (past.t < end - LAG))
    first = np.maximum(start, big.t + LAG)
    wide = math.log1p(4.0 * RADIUS**2 / TRUE_PPE.d**2)
    kernel, floor = TRUE_PPE.a * (big.m - M_TARGET) * wide, AREA * TRUE_PPE.s
    i = _pick(rng, mu * (kernel + floor) * np.log(end / first))
    t = first[i] * np.power(end / first[i], rng.random(i.size))
    m = M_TARGET + rng.exponential(size=i.size) / TRUE_BETA
    r2 = TRUE_PPE.d**2 * np.expm1(wide * rng.random(i.size))
    xyz = displace(rng, big.xyz[i], np.minimum(r2, 4.0 * RADIUS**2))
    uniform = rng.random(i.size) * (kernel[i] + floor) < floor
    xyz[uniform] = uniform_points(rng, int(uniform.sum()))
    return t, m, xyz


def _draw_transient(
    rng: np.random.Generator, past: Catalog, model: Transient, start: float, end: float
) -> _Drawn:
    mass = model.time_mass(past, start, end) * model.magnitude_mass(past.m) * model.scale
    i = _pick(rng, np.maximum(mass, 0.0))
    centre = model.a_t + B_T * past.m[i]
    first = np.maximum(start - past.t[i], LAG)
    low = ndtr((np.log10(first) - centre) / SIGMA_T)
    high = ndtr((np.log10(end - past.t[i]) - centre) / SIGMA_T)
    age = np.power(10.0, centre + SIGMA_T * ndtri(low + (high - low) * rng.random(i.size)))
    t = np.clip(past.t[i] + age, np.maximum(start, past.t[i] + LAG), np.nextafter(end, 0.0))
    m = np.empty(i.size)
    for k, source in enumerate(i):
        mean = model.a_m + B_M * past.m[source]
        x = np.linspace(M_TARGET, max(mean, M_TARGET) + 9.0 * SIGMA_M, 4001)
        density = np.exp(-0.5 * ((x - mean) / SIGMA_M) ** 2) / model.recorded_share(x)
        total = np.concatenate([[0.0], np.cumsum(0.5 * (density[1:] + density[:-1]))])
        m[k] = np.interp(rng.random() * total[-1], total, x)
    variance = model.sigma_a**2 * np.power(10.0, model.b_a * past.m[i])
    r2 = np.minimum(-2.0 * variance * np.log(1.0 - rng.random(i.size)), 4.0 * RADIUS**2)
    return t, m, displace(rng, past.xyz[i], r2)
