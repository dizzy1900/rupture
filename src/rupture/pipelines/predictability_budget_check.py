"""Can the predictability budget of a known law be measured from catalogues? SYNTHETIC only.

``experiments/_predictability-budget/plan.md`` declared the laws, cells, seeds and marks before
this code; the constants repeat it::

    python -m rupture.pipelines.predictability_budget_check run --work DIR --seconds 60
    python -m rupture.pipelines.predictability_budget_check combine --work DIR --out FILE

``run`` makes one file a unit, stops after ``--seconds`` and exits 3 while units remain. It reads no
catalogue: every row it scores it has drawn. A unit made by other code is refused.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from rupture.domain.common import sha256_hex
from rupture.domain.completeness import StaiCoefficients
from rupture.domain.recorded_events import BinnedMagnitudeLaw, LevelSteps
from rupture.pipelines.recorded_event_fit import FREE, Scored, climb, ln_kappa0_for
from rupture.scoring import predictability_budget
from rupture.scoring.predictability_budget import (
    BranchingError,
    Budget,
    Meshes,
    realised_budget,
    share_with_a_recent_event,
    space_time_budget,
    temporal_budget,
    two_state_magnitude_part,
)
from rupture.scoring.recorded_event.geometry import RegionGeometry, kernel_mass_in_region
from rupture.scoring.recorded_event.gradient import (
    GAMMA,
    from_unconstrained,
    log_kappa0,
    to_unconstrained,
)
from rupture.scoring.recorded_event.gradient import D as DISTANCE
from rupture.scoring.recorded_event.kernels import (
    EtasParameters,
    branching_ratio,
    kappa,
    omori_cdf,
    omori_density,
    spatial_density,
    spatial_scale,
)
from rupture.scoring.recorded_event.model import IntensityModel, plain_etas, recorded_event_etas_i
from rupture.scoring.recorded_event.score import EngineOptions, RecordedCatalogue, evaluate
from rupture.scoring.recorded_event.synthetic import (
    SyntheticSetup,
    _children,
    _delays,
    _uniform_in_region,
    simulate,
    simulate_recorded_event_etas_i,
)

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]
Unit = tuple[str, str, int, int]
"""What is done, to which law or world, at which size, and the index."""

# Declared in the plan before the code. Do not edit after a run.
SEED = 20270501
BURN_IN, END = 5479.0, 16436.0
WINDOW = (BURN_IN, END)
M_REF, DELTA_M, M_RANGE = 2.7, 0.1, 5.0
SYNTHETICS = 19
KEEP_FROM, KEEP_TO = 0.5, 2.0
CEILING_SECONDS = 4 * 3600.0 - 316.0
RUNAWAY = 5.0
CURVE = StaiCoefficients(offset=4.5, decay=0.75, citation="synthetic: declared in the plan")
MARK_ERROR, MARK_LOSS = 0.1, 0.03
SIGNS = (1.6, 0.4)
RECENT_DAYS, QUIET_BETA, ACTIVE_BETA = 1.0, 2.6, 2.0


@dataclass(frozen=True)
class Law:
    """One row of the plan's table, and the background a day of its Part A run."""

    branching: float
    alpha: float
    beta: float
    log10_c: float
    omega: float
    log10_tau: float
    background: float
    log10_d: float = 0.0
    gamma: float = 0.0
    rho: float = 1.0
    log10_mu: float = -6.0
    side_km: float = 0.0

    def marks(self) -> BinnedMagnitudeLaw:
        return gutenberg_richter(self.beta)

    def parameters(self) -> EtasParameters:
        p = EtasParameters(
            log10_mu=self.log10_mu, log10_k0=0.0, a=self.alpha + self.rho * self.gamma,
            log10_c=self.log10_c, omega=self.omega, log10_tau=self.log10_tau,
            log10_d=self.log10_d, gamma=self.gamma, rho=self.rho,
        )  # fmt: skip
        return with_branching(p, self.branching, self.marks())


def gutenberg_richter(beta: float) -> BinnedMagnitudeLaw:
    top = M_REF + M_RANGE - DELTA_M / 2
    return BinnedMagnitudeLaw.gutenberg_richter(beta=beta, m_ref=M_REF, delta_m=DELTA_M, m_top=top)


def with_branching(p: EtasParameters, n: float, law: BinnedMagnitudeLaw) -> EtasParameters:
    shift = (ln_kappa0_for(n, p.alpha, law) - log_kappa0(p)) / math.log(10.0)
    return p.replaced(log10_k0=p.log10_k0 + shift)


LAWS = {
    "N": Law(0.689, 1.310, 2.355, -2.490, -0.003, 3.573, 0.0114,
             2.178, 0.724, 1.585, -7.143, 1500.0),
    "C": Law(0.953, 0.8575, 2.137, -2.808, -0.048, 3.732, 0.0043,
             -0.453, 1.504, 0.642, -6.460, 300.0),
    "T": Law(1.044, 1.642, 2.090, -2.352, -0.069, 3.744, 0.005),
    "M": Law(0.70, 0.0, 2.3, -2.490, -0.003, 3.573, 0.03),
}  # fmt: skip
"""The last column, the side of the torus of Part A, is not in the plan: any large one would do.
``M`` never uses its ``beta``: all its events are equally productive."""
REPLICATES = {("A1", "N"): 600, ("A1", "C"): 400, ("A1", "T"): 600, ("A1", "M"): 400,
              ("A2", "N"): 80, ("A2", "C"): 60}  # fmt: skip
PER_BATCH = {"A1": 50, "A2": 5}


def units() -> list[Unit]:
    """Every unit, in the plan's order."""
    out: list[Unit] = [("route2", law, 0, 0) for law in LAWS]
    for (part, law), many in REPLICATES.items():
        out += [(part, law, 0, i) for i in range(many // PER_BATCH[part])]
    out += [("truth", law, 1000, i) for law in "NC" for i in range(100)]
    for size in (300, 1000):
        out += [("fit", law, size, i) for i in range(40) for law in "NC"]
    out += [("half", "C", 1000, i) for i in range(20)]
    out += [("fit", "H", 1000, i) for i in range(40)]
    out += [("fit", world, 1000, i) for i in range(20) for world in "IJ"]
    out += [("versions", "C", 1000, i) for i in range(20)]
    out += [("fit", law, 3000, i) for i in range(15) for law in "NC"]
    out += [("fit", "H", 3000, i) for i in range(12)]
    out += [("fit", "I", 3000, i) for i in range(8)]
    out += [("true", law, 10_000, i) for i in range(12) for law in "NC"]
    out += [("true", "C", 30_000, i) for i in range(6)]
    out += [("fit", "C", 10_000, i) for i in range(2)]
    return out


PARTS = ("A1", "A2", "truth", "fit", "half", "versions", "true")
WORLDS = "NCTMHIJ"


def rng_of(unit: Unit) -> np.random.Generator:
    part, world, size, index = unit
    return np.random.default_rng([SEED, PARTS.index(part), WORLDS.index(world), size, index])


# ------------------------------------------------------------------------- Part A, by simulation
def _delay_table(p: EtasParameters) -> tuple[FloatArray, FloatArray]:
    grid = np.concatenate(([0.0], np.logspace(-9.0, math.log10(END), 40_001)))
    return grid, omori_cdf(p, grid)


def draw_clusters(
    rng: np.random.Generator, law: Law, *, side_km: float = 0.0
) -> tuple[FloatArray, FloatArray, IntArray]:
    """Days, places on a torus (or none) and bins of one catalogue, begun empty on day 0.

    Shares no code with the engine's generator: the plane is flat and closes on itself."""
    p, marks = law.parameters(), law.marks()
    pmf, (grid, cdf) = marks.probabilities(), _delay_table(p)
    a_day = p.mu * side_km**2 if side_km else law.background
    n = int(rng.poisson(a_day * END))
    t, at = rng.random(n) * END, rng.random((n, 2)) * side_km
    rows: list[tuple[FloatArray, FloatArray, IntArray]] = []
    while t.size:
        k = rng.choice(pmf.size, size=t.size, p=pmf).astype(np.int64)
        rows.append((t, at, k))
        parent = np.repeat(np.arange(t.size), rng.poisson(kappa(p, k, DELTA_M)))
        share = rng.random(parent.size)
        inside = share < cdf[-1]
        parent = parent[inside]
        t_new = t[parent] + np.interp(share[inside], cdf, grid)
        if side_km:
            delta = spatial_scale(p, k[parent], DELTA_M)
            r = np.sqrt(delta * np.expm1(-np.log1p(-rng.random(parent.size)) / p.rho))
            angle = 2.0 * math.pi * rng.random(parent.size)
            step = r[:, None] * np.stack((np.cos(angle), np.sin(angle)), axis=1)
            at_new = np.mod(at[parent] + step, side_km)
        else:
            at_new = np.zeros((parent.size, 2))
        early = t_new < END
        t, at = t_new[early], at_new[early]
    days = np.concatenate([r[0] for r in rows]) if rows else np.zeros(0)
    order = np.argsort(days, kind="stable")
    return (
        days[order],
        np.concatenate([r[1] for r in rows])[order] if rows else np.zeros((0, 2)),
        np.concatenate([r[2] for r in rows])[order] if rows else np.zeros(0, dtype=np.int64),
    )


def direct_rates(
    law: Law, days: FloatArray, at: FloatArray, bins: IntArray, side_km: float
) -> tuple[FloatArray, float]:
    """``lambda`` at every event of the window by a sum over pairs, and its integral over it."""
    p = law.parameters()
    size, delta = kappa(p, bins, DELTA_M), spatial_scale(p, bins, DELTA_M)
    first = int(np.searchsorted(days, BURN_IN))
    base = p.mu if side_km else law.background
    rate = np.full(days.size - first, base)
    for start in range(first, days.size, 256):
        stop = min(start + 256, days.size)
        u = days[start:stop, None] - days[None, :stop]
        past = u > 0.0
        value = np.where(past, omori_density(p, np.where(past, u, 1.0)), 0.0) * size[:stop]
        if side_km:
            gap = np.abs(at[start:stop, None, :] - at[None, :stop, :])
            gap = np.minimum(gap, side_km - gap)
            value *= spatial_density((gap**2).sum(axis=2), delta[:stop], p.rho)
        rate[start - first : stop - first] += value.sum(axis=1)
    upto = omori_cdf(p, END - days) - omori_cdf(p, np.maximum(BURN_IN - days, 0.0))
    whole = base * (side_km**2 if side_km else 1.0) * (END - BURN_IN) + float(size @ upto)
    return rate, whole


def simulated_route(unit: Unit) -> dict[str, Any]:
    part, name, _, _ = unit
    law, rng = LAWS[name], rng_of(unit)
    side = law.side_km if part == "A2" else 0.0
    rows = []
    for _ in range(PER_BATCH[part]):
        days, at, bins = draw_clusters(rng, law, side_km=side)
        rate, whole = direct_rates(law, days, at, bins, side)
        row: list[Any] = [float(rate.size), float(np.sum(np.log(rate))), whole]
        if name == "M":
            target = days[days >= BURN_IN]
            before = np.searchsorted(days, target) - np.searchsorted(days, target - RECENT_DAYS)
            active = before > 0
            drawn = [
                rng.choice(50, size=int(np.sum(which)), p=gutenberg_richter(beta).probabilities())
                for which, beta in ((active, ACTIVE_BETA), (~active, QUIET_BETA))
            ]
            row += [np.bincount(d, minlength=50).tolist() for d in drawn]
        rows.append(row)
    return {"rows": rows}


def _pmfs() -> tuple[FloatArray, FloatArray]:
    active, quiet = (gutenberg_richter(b).probabilities() for b in (ACTIVE_BETA, QUIET_BETA))
    return active, quiet


def calculated_route(name: str) -> dict[str, Any]:
    law = LAWS[name]
    out: dict[str, Any] = {}
    p, marks = law.parameters(), law.marks()
    for label, mesh in (("", Meshes()), ("_halved", Meshes().halved())):
        time_only = temporal_budget(
            p, marks, background_per_day=law.background, window=WINDOW, meshes=mesh
        )
        out["time" + label] = vars(time_only)
        if name in "NC":
            out["total" + label] = vars(space_time_budget(p, marks, window=WINDOW, meshes=mesh))
        if name == "M":
            share = share_with_a_recent_event(
                p, law.branching, background_per_day=law.background, recent_days=RECENT_DAYS,
                window=WINDOW, meshes=mesh,
            )  # fmt: skip
            out["active" + label] = share
            out["magnitude" + label] = two_state_magnitude_part(*_pmfs(), share)
    still = with_branching(p, 1e-12, marks)
    out["no_clustering"] = temporal_budget(
        still, marks, background_per_day=law.background, window=WINDOW
    ).per_event
    return out


# --------------------------------------------------------------------------------- the squares
def square(side_deg: float) -> RegionGeometry:
    h = side_deg / 2.0
    return RegionGeometry(((0.0, -h), (side_deg, -h), (side_deg, h), (0.0, h)))


def kept_share(p: EtasParameters, marks: BinnedMagnitudeLaw, geometry: RegionGeometry) -> float:
    """The mean share of an event's aftershocks that fall inside, over even places and all sizes."""
    v = geometry.vertices
    lo, hi = v.min(axis=0), v.max(axis=0)
    x, w = np.polynomial.legendre.leggauss(16)
    lon, lat = (0.5 * (a + b) + 0.5 * (b - a) * x for a, b in zip(lo, hi, strict=True))
    here = np.stack(np.meshgrid(lon, lat, indexing="ij"), axis=-1).reshape(-1, 2)
    even = np.outer(w, w).ravel() / 4.0
    pmf = marks.probabilities()
    carried = pmf * kappa(p, np.arange(pmf.size), DELTA_M)
    bins = np.arange(2, pmf.size, 5)  # every fifth bin stands for five
    grouped = carried.reshape(-1, 5).sum(axis=1) / carried.sum()
    total = 0.0
    for k, share in zip(bins, grouped, strict=True):
        delta = np.full(even.size, float(spatial_scale(p, np.array([k]), DELTA_M)[0]))
        inside = kernel_mass_in_region(here[:, 0], here[:, 1], delta, p.rho, geometry, max_edge=0.5)
        total += float(share) * float(even @ inside)
    return total


def times_the_background(
    p: EtasParameters,
    marks: BinnedMagnitudeLaw,
    kept: float,
    window: tuple[float, float] = WINDOW,
) -> float:
    """The mean rate in a window over the background rate."""
    return temporal_budget(
        p, marks, background_per_day=1.0, window=window, kept=kept,
        meshes=Meshes(transform=5.0),
    ).mean_rate  # fmt: skip


@cache
def side_for(name: str, size: int) -> float:
    """Degrees of the square whose expected number of targets is ``size``."""
    law = LAWS[name if name in LAWS else "C"]
    p, marks = law.parameters(), law.marks()
    side = 3.0
    for _ in range(12):
        geometry = square(side)
        kept = kept_share(p, marks, geometry)
        many = times_the_background(p, marks, kept) * p.mu * geometry.area_km2() * (END - BURN_IN)
        side *= math.sqrt(size / many)
        if abs(many / size - 1.0) < 1e-3:
            break
    return side


def calculated(
    p: EtasParameters, marks: BinnedMagnitudeLaw, geometry: RegionGeometry
) -> tuple[Budget, Budget, float]:
    """Route 2 for a square: times alone, times and places, and the kept share it used."""
    kept = kept_share(p, marks, geometry)
    background = p.mu * geometry.area_km2()
    return (
        temporal_budget(p, marks, background_per_day=background, window=WINDOW, kept=kept),
        space_time_budget(p, marks, window=WINDOW, kept=kept),
        kept,
    )


def setup_for(name: str, size: int, p: EtasParameters | None = None) -> SyntheticSetup:
    law = LAWS[name if name in LAWS else "C"]
    return SyntheticSetup(
        parameters=p or law.parameters(), law=law.marks(), curve=CURVE,
        geometry=square(side_for(name, size)), auxiliary_days=BURN_IN, end_days=END,
        thinning="hard" if name == "I" else "none",
    )  # fmt: skip


def scored_of(
    setup: SyntheticSetup, days: FloatArray, lon: FloatArray, lat: FloatArray, bins: IntArray
) -> Scored:
    """Rows of a complete catalogue, every one a target if it falls in the window."""
    rows = RecordedCatalogue(
        days=days, lon=lon, lat=lat, bin_index=bins, level=np.zeros(days.size, dtype=np.int64),
        dataset="SYNTHETIC-complete",
    )  # fmt: skip
    steps = LevelSteps(edges=np.array([0.0, END]), level=np.zeros(1, dtype=np.int64))
    return Scored(rows, setup.law, steps, setup.geometry, WINDOW)


def draw(rng: np.random.Generator, name: str, setup: SyntheticSetup) -> tuple[Scored, FloatArray]:
    """One catalogue of a law or world, ready to score, and each row's true productivity factor."""
    if name in "IJ":
        make = simulate_recorded_event_etas_i if name == "I" else simulate
        cat = make(rng, setup)
        rows = cat.as_recorded()
        return Scored(rows, setup.law, cat.steps(), setup.geometry, WINDOW), np.ones(len(rows))
    p, law, geometry = setup.parameters, setup.law, setup.geometry
    grid, cdf = _delays(setup)
    pmf = law.probabilities()
    n = int(rng.poisson(p.mu * geometry.area_km2() * END))
    days = rng.random(n) * END
    lon, lat = _uniform_in_region(rng, geometry, n)
    rows_ = []
    while days.size:
        bins = rng.choice(pmf.size, size=days.size, p=pmf).astype(np.int64)
        factor = rng.choice(SIGNS, size=days.size) if name == "H" else np.ones(days.size)
        rows_.append((days, lon, lat, bins, factor))
        parent = np.repeat(np.arange(days.size), rng.poisson(factor * kappa(p, bins, DELTA_M)))
        days, lon, lat = _children(
            rng, setup, days[parent], lon[parent], lat[parent], bins[parent], grid, cdf
        )
    columns = [np.concatenate(c) for c in zip(*rows_, strict=True)]
    order = np.argsort(columns[0], kind="stable")
    d, x, y, k, f = (c[order] for c in columns)
    return scored_of(setup, d, x, y, k), f


def draw_of_size(unit: Unit, setup: SyntheticSetup) -> tuple[Scored, FloatArray, int]:
    """The first catalogue of the unit's stream with half to twice the size, and how many failed."""
    rng, thrown = rng_of(unit), 0
    while True:
        scored, factor = draw(rng, unit[1], setup)
        if KEEP_FROM * unit[2] <= scored.targets <= KEEP_TO * unit[2]:
            return scored, factor, thrown
        thrown += 1


def score(
    model: IntensityModel, scored: Scored, override: FloatArray | None = None
) -> dict[str, float]:
    table = evaluate(
        model, scored.catalogue, scored.law, scored.steps, scored.geometry, [scored.window],
        options=EngineOptions(method="fast"), source_weight_override=override,
    )  # fmt: skip
    found = realised_budget(table, area_km2=scored.geometry.area_km2())
    return {"targets": found.targets, "score": table.total(), "total": found.total,
            "time": found.time, "space": found.space}  # fmt: skip


def own_synthetics(
    rng: np.random.Generator, p: EtasParameters, name: str, setup: SyntheticSetup, rows: int
) -> dict[str, Any]:
    """The gains the model shows on catalogues of its own, scored without fitting again."""
    own = SyntheticSetup(
        parameters=p, law=setup.law, curve=setup.curve, geometry=setup.geometry,
        auxiliary_days=BURN_IN, end_days=END, thinning="none",
    )  # fmt: skip
    kept = kept_share(p, setup.law, setup.geometry)
    try:
        lift = times_the_background(p, setup.law, kept, (0.0, END))
    except BranchingError as error:
        return {"refused": str(error)}
    expected = lift * p.mu * setup.geometry.area_km2() * END
    if not 0.0 < expected <= RUNAWAY * rows:
        return {"refused": f"{expected:.0f} rows expected, the catalogue has {rows}"}
    like = "J" if name in "IJ" else "C"
    gains: list[dict[str, float]] = []
    while len(gains) < SYNTHETICS:
        scored, _ = draw(rng, like, own)
        if scored.targets:
            gains.append(score(plain_etas(p), scored))
    return {key: [g[key] for g in gains] for key in ("targets", "total", "time", "space")}


def fitted(model: IntensityModel, scored: Scored, start: FloatArray, free: Sequence[int]) -> Any:
    found = climb(model, start, scored, free)
    if found["failure"] is None:
        p, _ = from_unconstrained(found["x"])
        new = plain_etas(p) if model.name == "E0" else recorded_event_etas_i(p)
        found["gain"] = score(new, scored)
        found["branching"] = branching_ratio(p, scored.law.probabilities(), DELTA_M)
    return found


def with_calculated(found: dict[str, Any], scored: Scored) -> None:
    if found["failure"] is None:
        p, _ = from_unconstrained(found["x"])
        try:
            time_only, both, kept = calculated(p, scored.law, scored.geometry)
        except BranchingError as error:
            found["calculated_refused"] = str(error)
            return
        found["calculated"] = {"total": both.per_event, "time": time_only.per_event, "kept": kept,
                               "expected": time_only.mean_rate * (END - BURN_IN)}  # fmt: skip


def fit_unit(unit: Unit) -> dict[str, Any]:
    _, name, size, index = unit
    setup = setup_for(name, size)
    p = setup.parameters
    scored, factor, thrown = draw_of_size(unit, setup)
    out: dict[str, Any] = {"thrown": thrown, "rows": len(scored.catalogue)}
    truth, start = plain_etas(p), to_unconstrained(p)
    out["at_truth"] = score(truth, scored)
    e0 = out["E0"] = fitted(truth, scored, start, FREE["E0"])
    with_calculated(e0, scored)
    if name in "IJ":
        out["at_truth_E1"] = score(recorded_event_etas_i(p), scored)
        out["E1"] = fitted(recorded_event_etas_i(p), scored, start, FREE["E1"])
    if name == "H":
        out["richer"] = score(truth, scored, factor)
    if name in "NC" and size <= 1000 and index < 8:
        out["from_g"] = fitted(truth, scored, scored.start("g", "E0"), FREE["E0"])
    wanted = name in "NCH" or (name == "I" and size == 1000)
    if wanted and e0["failure"] is None:
        rng = np.random.default_rng([SEED, 100, WORLDS.index(name), size, index])
        q, _ = from_unconstrained(e0["x"])
        out["own"] = own_synthetics(rng, q, name, setup, len(scored.catalogue))
    return out


def half_unit(unit: Unit) -> dict[str, Any]:
    """Law C scored with half its branching ratio and the same mean rate."""
    setup = setup_for("C", unit[2])
    p, marks = setup.parameters, setup.law
    kept = kept_share(p, marks, setup.geometry)
    wrong = with_branching(p, 0.5 * LAWS["C"].branching, marks)
    lift = times_the_background(p, marks, kept) / times_the_background(wrong, marks, kept)
    wrong = wrong.replaced(log10_mu=p.log10_mu + math.log10(lift))
    scored, _, thrown = draw_of_size(unit, setup)
    rng = np.random.default_rng([SEED, 101, *unit[2:]])
    own = own_synthetics(rng, wrong, "C", setup, len(scored.catalogue))
    return {"thrown": thrown, "E0": {"gain": score(plain_etas(wrong), scored)}, "own": own}


def versions_unit(unit: Unit) -> dict[str, Any]:
    setup = setup_for("C", unit[2])
    scored, _, thrown = draw_of_size(unit, setup)
    model, start = plain_etas(setup.parameters), to_unconstrained(setup.parameters)
    out: dict[str, Any] = {"thrown": thrown, "E0": fitted(model, scored, start, FREE["E0"])}
    flat = start.copy()
    flat[DISTANCE] = 0.0  # 1 km2, since the kernel no longer widens with size
    flat[GAMMA] = 0.0
    out["no_gamma"] = fitted(model, scored, flat, [k for k in FREE["E0"] if k != GAMMA])
    rng = np.random.default_rng([SEED, 102, *unit[2:]])
    c = scored.catalogue
    moved = c.bin_index + np.rint(rng.normal(0.0, MARK_ERROR, len(c)) / DELTA_M).astype(np.int64)
    # A row pushed below the smallest bin stays in it, so that no more than MARK_LOSS are lost.
    keep = rng.random(len(c)) >= MARK_LOSS
    moved = np.clip(moved, 0, scored.law.top_level)
    other = scored_of(setup, c.days[keep], c.lon[keep], c.lat[keep], moved[keep])
    out["version"] = fitted(model, other, start, FREE["E0"])
    for key in ("E0", "no_gamma", "version"):
        with_calculated(out[key], other if key == "version" else scored)
    return out


def true_unit(unit: Unit) -> dict[str, Any]:
    """The realised gain at the true parameters; for ``truth`` no catalogue is thrown away."""
    part, name, size, _ = unit
    setup = setup_for(name, size)
    if part == "truth":
        scored, _ = draw(rng_of(unit), name, setup)
        thrown = 0
        if not scored.targets:
            return {"thrown": 0, "at_truth": {"targets": 0}}
    else:
        scored, _, thrown = draw_of_size(unit, setup)
    return {"thrown": thrown, "at_truth": score(plain_etas(setup.parameters), scored)}


DO: dict[str, Callable[[Unit], dict[str, Any]]] = {
    "route2": lambda u: calculated_route(u[1]),
    "A1": simulated_route,
    "A2": simulated_route,
    "truth": true_unit,
    "true": true_unit,
    "fit": fit_unit,
    "half": half_unit,
    "versions": versions_unit,
}


# ------------------------------------------------------------------------------------ the runs
def code_hash() -> str:
    files = (Path(__file__), Path(predictability_budget.__file__))
    return sha256_hex(b"".join(f.read_bytes() for f in files))


def path_of(work: Path, unit: Unit) -> Path:
    return work / "{}-{}-{}-{:03d}.json".format(*unit)


def load(work: Path, wanted: Sequence[Unit]) -> dict[Unit, dict[str, Any]]:
    out = {}
    for unit in wanted:
        path = path_of(work, unit)
        if path.exists():
            held = json.loads(path.read_text())
            if held["code"] != code_hash():
                msg = f"{path.name} was made by other code"
                raise RuntimeError(msg)
            out[unit] = held
    return out


def run(work: Path, seconds: float, only: str | None = None) -> bool:
    """Makes units in order until the time is up. True when none is left (or the ceiling is met)."""
    work.mkdir(parents=True, exist_ok=True)
    began = time.monotonic()
    wanted = units()
    spent = sum(u["processor_seconds"] for u in load(work, wanted).values())
    for unit in wanted:
        if path_of(work, unit).exists() or (only and unit[0] != only):
            continue
        if spent >= CEILING_SECONDS:
            print("the ceiling of processor time is reached", flush=True)  # noqa: T201
            return True
        if time.monotonic() - began > seconds:
            return False
        start = time.process_time()
        found = DO[unit[0]](unit)
        used = time.process_time() - start
        spent += used
        body = {"unit": list(unit), "code": code_hash(), "processor_seconds": round(used, 2)}
        path = path_of(work, unit)
        partial = path.with_suffix(".partial")
        partial.write_text(json.dumps(body | found))
        partial.replace(path)
        print(f"{path.stem}: {used:.1f} s, {spent:.0f} s so far", flush=True)  # noqa: T201
    return True


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("verb", choices=("run", "combine"))
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=60.0)
    parser.add_argument("--only", choices=tuple(DO))
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    if args.verb == "run":
        return 0 if run(args.work, args.seconds, args.only) else 3
    from rupture.pipelines.predictability_budget_judge import combine  # noqa: PLC0415 - no cycle

    args.out.write_text(json.dumps(combine(args.work), indent=1, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
