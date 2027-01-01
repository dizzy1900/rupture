"""SYNTHETIC catalogues for the check of the sequence measurement (ADR-0106). Nothing is data.

``experiments/_sequence-measurement/plan.md`` section 2 declares every law and number here. An ETAS
process is drawn in California's benchmark polygon, by the kernels of
:mod:`rupture.scoring.recorded_event.synthetic`, with three additions: planted large earthquakes,
aftershocks along a rupture, and a productivity of each event's own.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace

import numpy as np
import numpy.typing as npt

from rupture.domain.completeness import StaiCoefficients, snap_mc_up
from rupture.domain.recorded_events import (
    SYNTHETIC_PREFIX,
    BinnedMagnitudeLaw,
    LevelSteps,
    event_levels,
    level_steps,
)
from rupture.pipelines.gate_chain import ROWS
from rupture.pipelines.recorded_event_data import benchmark_region
from rupture.pipelines.recorded_event_fit import ln_kappa0_for
from rupture.scoring.recorded_event.geometry import RegionGeometry
from rupture.scoring.recorded_event.gradient import (
    KAPPA0,
    MU,
    from_unconstrained,
    to_unconstrained,
)
from rupture.scoring.recorded_event.kernels import EtasParameters, kappa
from rupture.scoring.recorded_event.score import RecordedCatalogue
from rupture.scoring.recorded_event.synthetic import (
    SyntheticSetup,
    _children,
    _delays,
    _displace,
    _uniform_in_region,
    simulate_recorded_event_etas_i,
)

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]
BoolArray = npt.NDArray[np.bool_]

M_REF, DELTA_M, M_TOP = 2.5, 0.1, 7.95
DECAY = 0.75
RIGHT, NEVER = 4.5, 40.0
"""Offsets of the curve ``M - offset - 0.75 log10(days)``: the declared one, and one that is never
above the reference."""
ELONGATED_FROM = 5.0
RUPTURE = (-2.57, 0.62)
"""Log10 of the subsurface length in km: Wells & Coppersmith (1994), strike-slip."""
SPREAD = 1.05
MOST_EVENTS = 150_000


@dataclass(frozen=True, slots=True)
class World:
    """How the truth differs from an ETAS whose sequences are all alike."""

    name: str
    declared: float = RIGHT
    true_curve: float = RIGHT
    elongated: bool = False
    spread: float = 0.0
    own_law: bool = False
    """Drawn from E1's own law, for which E1 is exactly right."""


WORLDS = {
    w.name: w
    for w in (
        World("M"),
        World("E", declared=NEVER, true_curve=NEVER, elongated=True),
        World("B", elongated=True),
        World("C", own_law=True),
        World("P", spread=SPREAD),
        World("W", true_curve=RIGHT - 0.3),
    )
}


@dataclass(frozen=True, slots=True)
class Planted:
    """An earthquake put into the background, at a random time of a span and, unless ``place`` is
    given, at a random place."""

    magnitude: float
    first: float
    last: float
    place: tuple[float, float] | None = None


class TooManyEventsError(RuntimeError):
    """The draw passed :data:`MOST_EVENTS`: the plan says to draw another."""


def law_of(row: str) -> BinnedMagnitudeLaw:
    return BinnedMagnitudeLaw.gutenberg_richter(
        beta=ROWS[row].beta, m_ref=M_REF, delta_m=DELTA_M, m_top=M_TOP
    )


def parameters_of(row: str, background_a_day: float, area_km2: float) -> EtasParameters:
    """The row's laws, ADR-0097's generic places, and ``background_a_day`` in the whole region."""
    r, d, gamma, rho = ROWS[row], 0.5, 1.2, 0.6
    law, alpha = law_of(row), r.alpha
    x = to_unconstrained(
        EtasParameters(
            log10_mu=-6.0, log10_k0=-3.0, a=alpha + rho * gamma, log10_c=r.log10_c, omega=r.omega,
            log10_tau=r.log10_tau, log10_d=math.log10(d), gamma=gamma, rho=rho,
        )
    )  # fmt: skip
    x[KAPPA0] = ln_kappa0_for(r.branching, alpha, law)
    x[MU] = math.log(background_a_day / area_km2)
    return from_unconstrained(x)[0]


def california() -> RegionGeometry:
    return RegionGeometry(benchmark_region("ComCat_25").polygon)


def box(degrees: float) -> RegionGeometry:
    """A square of that side, for small checks."""
    return RegionGeometry(
        ((-121.0, 34.0), (-121.0 + degrees, 34.0), (-121.0 + degrees, 34.0 + degrees),
         (-121.0, 34.0 + degrees))
    )  # fmt: skip


@dataclass(frozen=True)
class Drawn:
    """What a network recorded of a draw, how many events there were, and the laws behind it."""

    world: World
    parameters: EtasParameters
    law: BinnedMagnitudeLaw
    geometry: RegionGeometry
    end: float
    days: FloatArray
    lon: FloatArray
    lat: FloatArray
    bins: IntArray
    events: int
    planted_rows: tuple[int, ...]

    def magnitudes(self) -> FloatArray:
        return np.asarray(M_REF + DELTA_M * self.bins, dtype=np.float64)

    def before(self, end: float) -> Drawn:
        """The same without the rows at or after ``end``."""
        return self.altered(self.days < end, end)

    def altered(self, keep: BoolArray, end: float | None = None) -> Drawn:
        return replace(
            self, days=self.days[keep], lon=self.lon[keep], lat=self.lat[keep],
            bins=self.bins[keep], end=self.end if end is None else end, planted_rows=(),
        )  # fmt: skip

    def seen(self) -> tuple[RecordedCatalogue, LevelSteps]:
        """What a model is given: rows, levels under the *declared* curve, and the level in time."""
        curve = _curve(self.world.declared)
        size, law = self.magnitudes(), self.law
        steps = level_steps(
            self.days, size, curve=curve, m_ref=M_REF, delta_m=DELTA_M, window=(0.0, self.end),
            max_level=law.top_level,
        )  # fmt: skip
        level = event_levels(
            self.days, size, curve=curve, m_ref=M_REF, delta_m=DELTA_M, max_level=law.top_level
        )
        rows = RecordedCatalogue(
            days=self.days, lon=self.lon, lat=self.lat, bin_index=self.bins, level=level,
            dataset=f"{SYNTHETIC_PREFIX}-sequences-{self.world.name}",
        )  # fmt: skip
        return rows, steps


def _curve(offset: float) -> StaiCoefficients:
    return StaiCoefficients(
        offset=offset, decay=DECAY, citation="synthetic: declared in the plan of ADR-0106"
    )


def _next_generation(  # noqa: PLR0917 - the generator and the laws, then parents by column
    rng: np.random.Generator,
    setup: SyntheticSetup,
    world: World,
    delays: tuple[FloatArray, FloatArray],
    days: FloatArray,
    lon: FloatArray,
    lat: FloatArray,
    bins: IntArray,
) -> tuple[FloatArray, FloatArray, FloatArray]:
    mean = kappa(setup.parameters, bins, DELTA_M)
    if world.spread > 0.0:
        sigma = math.sqrt(math.log1p(world.spread**2))
        mean = mean * np.exp(rng.normal(-0.5 * sigma**2, sigma, bins.size))
    parent = np.repeat(np.arange(bins.size), rng.poisson(mean))
    if parent.size > MOST_EVENTS:
        raise TooManyEventsError
    x, y, k = lon[parent], lat[parent], bins[parent]
    if world.elongated:
        size = M_REF + DELTA_M * bins
        length = np.power(10.0, RUPTURE[0] + RUPTURE[1] * size) * (size >= ELONGATED_FROM - 1e-9)
        # The rupture's strike, and which part of its length lies behind the epicentre.
        strike, behind = rng.random(bins.size) * 2.0 * math.pi, rng.random(bins.size)
        along = (rng.random(parent.size) - behind[parent]) * length[parent]
        x, y = _displace(x, y, along, strike[parent], setup.geometry.earth_radius_km)
        k = np.minimum(k, round((ELONGATED_FROM - M_REF) / DELTA_M))
    return _children(rng, setup, days[parent], x, y, k, *delays)


def draw(
    rng: np.random.Generator,
    row: str,
    world: World,
    *,
    geometry: RegionGeometry,
    background_a_day: float,
    end: float,
    planted: Sequence[Planted] = (),
) -> Drawn:
    """One catalogue as its network recorded it."""
    law = law_of(row)
    parameters = parameters_of(row, background_a_day, geometry.area_km2())
    setup = SyntheticSetup(
        parameters=parameters, law=law, curve=_curve(world.true_curve), geometry=geometry,
        auxiliary_days=0.5 * end, end_days=end,
    )  # fmt: skip
    if world.own_law:
        if planted:
            msg = "nothing is planted in E1's own law"
            raise ValueError(msg)
        made = simulate_recorded_event_etas_i(rng, setup)
        return Drawn(
            world, parameters, law, geometry, end, made.days, made.lon, made.lat, made.bin_index,
            len(made), (),
        )  # fmt: skip
    pmf, delays = law.probabilities(), _delays(setup)
    n = int(rng.poisson(background_a_day * end))
    days = np.concatenate((rng.random(n) * end, [rng.uniform(p.first, p.last) for p in planted]))
    lon, lat = _uniform_in_region(rng, geometry, days.size)
    bins = rng.choice(pmf.size, size=days.size, p=pmf).astype(np.int64)
    for k, p in enumerate(planted):
        bins[n + k] = round((p.magnitude - M_REF) / DELTA_M)
        if p.place is not None:
            lon[n + k], lat[n + k] = p.place
    marks = np.concatenate((np.zeros(n, np.int64), np.arange(1, len(planted) + 1)))
    parts, total = [(days, lon, lat, bins, marks)], days.size
    while days.size:
        days, lon, lat = _next_generation(rng, setup, world, delays, days, lon, lat, bins)
        bins = rng.choice(pmf.size, size=days.size, p=pmf).astype(np.int64)
        total += days.size
        if total > MOST_EVENTS:
            raise TooManyEventsError
        parts.append((days, lon, lat, bins, np.zeros(days.size, np.int64)))
    days, lon, lat = (np.concatenate([g[k] for g in parts]) for k in range(3))
    bins, marks = (np.concatenate([g[k] for g in parts]).astype(np.int64) for k in (3, 4))
    order = np.argsort(days, kind="stable")
    order = order[recorded(days[order], bins[order], world.true_curve)]
    marked = marks[order].tolist()
    return Drawn(
        world, parameters, law, geometry, end, days[order], lon[order], lat[order], bins[order],
        total, tuple(marked.index(k + 1) for k in range(len(planted)) if k + 1 in marked),
    )  # fmt: skip


def recorded(days: FloatArray, bins: IntArray, offset: float) -> BoolArray:
    """Which events reach the level set by the rows recorded before them.

    The rule of ``synthetic._observe``, done faster: a row whose own curve has come back to the
    reference is let go, which changes no level.
    """
    size = M_REF + DELTA_M * bins
    keep = np.zeros(days.size, dtype=bool)
    active: list[tuple[float, float, float]] = []
    """Until when a row counts, its time and its magnitude."""
    for i, (t, m) in enumerate(zip(days.tolist(), size.tolist(), strict=True)):
        active = [a for a in active if a[0] >= t]
        raw = max(
            (min(a[2] - offset - DECAY * math.log10(t - a[1]), a[2]) for a in active if a[1] < t),
            default=M_REF,
        )
        level = round(float(snap_mc_up(max(raw, M_REF), DELTA_M) - M_REF) / DELTA_M)
        if bins[i] >= level:
            keep[i] = True
            lasts = 10.0 ** ((m - offset - M_REF) / DECAY)
            if t + lasts > t:
                active.append((t + 1.001 * lasts, t, m))
    return keep


__all__ = [
    "M_REF",
    "WORLDS",
    "Drawn",
    "Planted",
    "TooManyEventsError",
    "World",
    "box",
    "california",
    "draw",
    "law_of",
    "parameters_of",
    "recorded",
]
