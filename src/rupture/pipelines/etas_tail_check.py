"""SYNTHETIC checks of the tapered magnitude law in both ETAS programs (ADR-0100, proposed).

``experiments/_drafts/magnitude-taper-synthetic-plan.md`` fixed the beds, seeds and marks before any
code for the law existed, and names each check here. No real catalogue is read. ``effect`` reads ten
published fits, for their parameters only, and gives them synthetic histories.

Every step writes one JSON file into ``--out`` and is skipped when the file is there::

    python -m rupture.pipelines.etas_tail_check list
    python -m rupture.pipelines.etas_tail_check run L1 --out DIR
    python -m rupture.pipelines.etas_tail_check run S1-turkiye-0 --out DIR
    python -m rupture.pipelines.etas_tail_check collect --out DIR --json FILE

The simulated totals of S1 are cut into parts that run apart. A catalogue depends on the seed and on
its own number only, so the parts together are the declared run.
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import platform
import sys
import time
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from functools import cache, partial
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
from scipy import interpolate, optimize, special, stats

from rupture.adapters.forecasting import etas_batch as sim
from rupture.adapters.forecasting import etas_expected as ee
from rupture.adapters.forecasting.grid import Lattice
from rupture.domain import Region
from rupture.domain.magnitude_law import MagnitudeLaw, TaperComponent
from rupture.domain.magnitude_tail import declare_tail
from rupture.pipelines import background_law_check as bg
from rupture.pipelines import etas_batch_check as base

FloatArray = npt.NDArray[np.float64]
Law = tuple[tuple[float, float], ...]  # (weight, corner) pairs

SEED = 2027010101
DRAW_SEED = 2027010102
POWER_SEEDS = tuple(range(2027010201, 2027010221))
P_LIMIT = 1.0e-4
DRAWS = 20_000_000
CUTOFF = datetime(2022, 1, 1, tzinfo=UTC)
FIT_FILES = "reports/simulation-noise/work/*/etas/{region}/fits/*/fit_result.json"
FIRST_FITS = {"turkiye-eaf": 0.8884, "nepal-himalaya": 0.6823}  # ADR-0080's table
BLOCKS = 5
S1_PARTS = {"turkiye": (300_000, 6), "low": (300_000, 6), "above": (300_000, 6),
            "nepal": (2_000_000, 8)}  # fmt: skip


# --------------------------------------------------------------------------- the beds
def taper(*pairs: tuple[float, float], label: str = "synthetic") -> MagnitudeLaw:
    return MagnitudeLaw(
        label=label,
        kind="tapered",
        components=tuple(TaperComponent(weight=w, corner=c) for w, c in pairs),
    )


def region_record(name: str) -> Region:
    path = Path("data/regions") / name / "region.json"
    return Region.model_validate_json(path.read_text(encoding="utf-8"))


@cache
def primary(region: str) -> MagnitudeLaw:
    return declare_tail(region_record(region), CUTOFF).primary


@cache
def tail_of(bed: str) -> MagnitudeLaw:
    return {
        "turkiye": lambda: primary("turkiye-eaf"),
        "nepal": lambda: primary("nepal-himalaya"),
        "low": lambda: taper((0.5, 6.5), (0.5, 7.5)),
        "above": lambda: taper((1.0, 6.5)),
    }[bed]()


BEDS = ("turkiye", "nepal", "low", "above")


@cache
def problem_of(bed: str) -> sim.ContinuationProblem:
    """The bed's synthetic problem with its taper."""
    if bed == "nepal":
        problem = base._quiet()
        return replace(problem, law=tapered(problem.law, tail_of(bed)))
    problem = base._sequence()
    law = problem.law
    if bed == "above":
        law = replace(law, a=1.10 * law.beta + law.rho * law.gamma)
    law = tapered(law, tail_of(bed))
    if bed == "above":
        # the ratio over an infinite horizon, from the integral of the time kernel
        kernel = triggering_law(law).branching_ratio
        law = replace(law, k0=law.k0 * 0.6 / kernel)
    return replace(problem, law=law)


def tapered(law: sim.EtasLaw, tail: MagnitudeLaw | None) -> sim.EtasLaw:
    return replace(law, m_upper=None, magnitude_tail=tail)


def parameters_of(law: sim.EtasLaw) -> dict[str, float]:
    names = ("log10_k0", "a", "log10_c", "omega", "log10_tau", "log10_d", "gamma", "rho")
    theta = dict(zip(names, base._package_theta(law), strict=True))
    return {**theta, "log10_mu": math.log10(law.mu), "beta": law.beta}


def triggering_law(law: sim.EtasLaw) -> ee.TriggeringLaw:
    return ee.TriggeringLaw.from_fit(
        parameters_of(law), m_ref=law.m0 + 0.05, delta_m=0.1, magnitude_tail=law.magnitude_tail
    )


def expected(problem: sim.ContinuationProblem) -> ee.ExpectedCounts:
    return bg.calculate(problem, bg.parents_of(problem, "uniform"))


# --------------------------------------------------------------------------- a second route
def pairs_of(tail: MagnitudeLaw) -> Law:
    return tuple((c.weight, c.corner) for c in tail.components)


def survival_directly(x: FloatArray, pairs: Law, beta: float, m0: float) -> FloatArray:
    """The plan's formula, term by term, without the domain module."""
    total = np.zeros_like(x)
    for w, corner in pairs:
        eps = 10.0 ** (1.5 * (m0 - corner))
        total += w * np.exp(-beta * x + eps * (1.0 - 10.0 ** (1.5 * x)))
    return total


def density_directly(x: FloatArray, pairs: Law, beta: float, m0: float) -> FloatArray:
    total = np.zeros_like(x)
    for w, corner in pairs:
        eps = 10.0 ** (1.5 * (m0 - corner))
        growth = eps * 10.0 ** (1.5 * x)
        total += w * (beta + 1.5 * math.log(10.0) * growth) * np.exp(-beta * x + eps - growth)
    return total


def gauss(edges: FloatArray, order: int = 16) -> tuple[FloatArray, FloatArray]:
    nodes, weights = np.polynomial.legendre.leggauss(order)
    width = np.diff(edges)[:, None]
    points = edges[:-1, None] + (nodes + 1.0) / 2.0 * width
    return points.ravel(), (weights / 2.0 * width).ravel()


def step_characteristic(xi: FloatArray, width: FloatArray | float, rho: float) -> FloatArray:
    """Characteristic function of one displacement at spatial frequency ``xi`` (1 / km)."""
    w = np.clip(xi * np.sqrt(width), 1e-12, 650.0)
    return np.asarray(2.0 / special.gamma(rho) * (w / 2.0) ** rho * special.kv(rho, w))


def later_generations_at_real_frequencies(
    problem: sim.ContinuationProblem, magnitude: float, *, horizon: float = 30.0
) -> tuple[FloatArray, FloatArray]:
    """One source a day old: later generations by the module, and by a Hankel transform.

    The method of ``test_later_generations_against_a_real_frequency_inversion`` (ADR-0077) with the
    tapered density written out above. As there, the time solver (on a finer mesh) and the law's
    constants are the module's own.
    """
    tail = problem.law.magnitude_tail
    if tail is None:
        msg = "the second route is written for a taper"
        raise ValueError(msg)
    law = triggering_law(problem.law)
    n, age, lat, lon = 8, 1.0, 37.73, 30.0
    lon0, lat0 = lon - 0.437, lat - 0.363
    # Built here and not by ``build_lattice``, which moves cell edges to multiples of 0.1 degrees:
    # the first run of this check compared cells that lay 0.04 degrees apart, and failed.
    keys = [(ix, iy) for iy in range(n) for ix in range(n)]
    lattice = Lattice(
        cell_size_deg=0.1,
        lon0=lon0,
        lat0=lat0,
        origins=tuple((lon0 + 0.1 * ix, lat0 + 0.1 * iy) for ix, iy in keys),
        index_of={key: k for k, key in enumerate(keys)},
    )
    found = ee.expected_triggered_counts(
        parameters_of(problem.law),
        ee.SourceTable.from_columns([base.ISSUE - timedelta(days=age)], [lon], [lat], [magnitude]),
        lattice,
        base.ISSUE,
        timedelta(days=horizon),
        m_ref=law.m0 + 0.05,
        delta_m=0.1,
        magnitude_tail=tail,
    ).later_generations

    scale_x, scale_y = float(ee.km_per_degree_lon(lat)), ee.KM_PER_DEGREE_LAT
    reach, unit = 1.05 * 0.1 * n * math.hypot(scale_x, scale_y), math.sqrt(law.d)
    excess = magnitude - law.m0
    width = float(law.width(excess))
    steps = np.arange(2.0 / reach, 38.0 / math.sqrt(width) + 6.0 / reach, 6.0 / reach)[1:]
    xi, weight = gauss(np.concatenate([[0.0], np.geomspace(1e-9, 2.0 / reach, 50), steps]))
    pairs = pairs_of(tail)
    top = max(c for _, c in pairs) + 1.3 - law.m0
    x, x_weight = gauss(np.linspace(0.0, top, int(top / 0.1) + 1))
    x_weight = x_weight * law.kappa0 * np.exp(law.alpha * x)
    x_weight = x_weight * density_directly(x, pairs, law.beta, law.m0)
    widths = law.d * np.exp(law.gamma * x)
    z = np.concatenate(
        [
            step_characteristic(q, widths, law.rho) @ x_weight
            for q in np.array_split(xi[:, None], 40)
        ]
    )
    solver = ee._TimeSolver.build(law, horizon, 96)
    in_time = solver.source_weights(np.array([age]))[0] @ solver.descendants(z)
    transform = float(law.productivity(excess)) * in_time
    transform = transform * step_characteristic(xi, width, law.rho)
    grid = np.linspace(0.0, math.log1p(reach / (0.15 * unit)), 300)
    density = [
        np.sum(xi * special.j0(xi * r) * transform * weight) / (2.0 * math.pi)
        for r in 0.15 * unit * np.expm1(grid)
    ]
    log_density = interpolate.CubicSpline(grid, np.log(density))

    def cells(origin: float, centre: float, scale: float) -> list[tuple[FloatArray, FloatArray]]:
        grade = np.array([0.0, 0.02, 0.1, 0.35, 1.0])
        out = []
        edges = (origin + 0.1 * np.arange(n + 1) - centre) * scale
        for lo, hi in itertools.pairwise(edges):
            cuts = [lo, 0.0, hi] if lo < 0.0 < hi else [lo, hi]
            parts = [
                u + (v - u) * grade if abs(u) < abs(v) else v - (v - u) * grade[::-1]
                for u, v in itertools.pairwise(cuts)
            ]
            out.append(gauss(np.unique(np.concatenate(parts))))
        return out

    reference = [
        wy @ np.exp(log_density(np.log1p(np.hypot(px, py[:, None]) / (0.15 * unit)))) @ wx
        for py, wy in cells(lat0, lat, scale_y)
        for px, wx in cells(lon0, lon, scale_x)
    ]
    return found, np.array(reference)


# --------------------------------------------------------------------------- the calculation
def far_corner(
    parameters: dict[str, float], m_ref: float, corner: float | None
) -> ee.ExpectedCounts:
    """Thirty days after the synthetic history of ``sequence``, uniform background."""
    law = sim.EtasLaw.from_parameters(
        parameters,
        m_ref=m_ref,
        delta_m=0.1,
        m_max=None,
        magnitude_tail=None if corner is None else taper((1.0, corner)),
    )
    return expected(replace(base._sequence(30.0), law=law))


def check_l1() -> dict[str, Any]:
    out: dict[str, Any] = {}
    worst: dict[str, float] = {"totals": 0.0, "cells": 0.0}
    for name, kernel, m_ref in (
        ("strike slip", base.STRIKE_SLIP, 4.3),
        ("thrust", base.THRUST, 4.4),
    ):
        a, b = far_corner(kernel, m_ref, 60.0), far_corner(kernel, m_ref, None)
        totals = {
            key: abs(getattr(a.diagnostics, key) / getattr(b.diagnostics, key) - 1.0)
            for key in (
                "branching_ratio",
                "horizon_branching_ratio",
                "mean_progeny",
                "plane_total_history",
                "plane_total_background",
            )
        }
        cells = float(np.abs(a.triggered / b.triggered - 1.0).max())
        out[name] = {"relative_gaps": totals, "largest_cell_gap": cells}
        worst["totals"] = max(worst["totals"], *totals.values())
        worst["cells"] = max(worst["cells"], cells)
    return {"passed": worst["totals"] <= 1e-9 and worst["cells"] <= 1e-6, "worst": worst, **out}


def check_l2() -> dict[str, Any]:
    out: dict[str, Any] = {}
    fine = True
    for name, kernel, m_ref in (
        ("strike slip", base.STRIKE_SLIP, 4.3),
        ("thrust", base.THRUST, 4.4),
    ):
        whole = float(far_corner(kernel, m_ref, None).triggered.sum())
        gaps = {
            f"{c:g}": 1.0 - float(far_corner(kernel, m_ref, c).triggered.sum()) / whole
            for c in (8.0, 9.0, 10.0, 12.0, 16.0)
        }
        sizes = [abs(g) for g in gaps.values()]
        fine &= all(b < a for a, b in itertools.pairwise(sizes))
        out[name] = gaps
    return {"passed": fine, "gap_by_corner": out}


def fits(region: str) -> list[tuple[str, dict[str, Any]]]:
    paths = sorted(Path().glob(FIT_FILES.format(region=region)), key=lambda p: p.parent.name)
    if len(paths) != 5:
        msg = f"expected five published fits for {region}, found {len(paths)}"
        raise FileNotFoundError(msg)
    return [(p.parent.name[:4], json.loads(p.read_text(encoding="utf-8"))) for p in paths]


def closed_form_factor(alpha: float, beta: float, m0: float, pairs: Law) -> float:
    """ADR-0080: what a taper does to the branching ratio, with the incomplete gamma function."""
    s = (beta - alpha) / (1.5 * math.log(10.0))
    out = 0.0
    for w, corner in pairs:
        eps = 10.0 ** (1.5 * (m0 - corner))
        upper = float(special.gamma(1.0 - s) * special.gammaincc(1.0 - s, eps))
        out += w * (1.0 - alpha / beta * math.exp(eps) * eps**s * upper)
    return out


def check_i1() -> dict[str, Any]:
    rows = []
    worst, table = 0.0, True
    for region, published in FIRST_FITS.items():
        tail = primary(region)
        for year, fit in fits(region):
            law = ee.TriggeringLaw.from_fit(
                fit["parameters"], m_ref=fit["mc"], delta_m=fit["diagnostics"]["delta_m"]
            )
            n = replace(law, magnitude_tail=tail).branching_ratio
            want = law.branching_ratio * closed_form_factor(
                law.alpha, law.beta, law.m0, pairs_of(tail)
            )
            worst = max(worst, abs(n / want - 1.0))
            if year == "2022":
                table &= round(n, 4) == published
            rows.append(
                {"region": region, "fit": year, "unbounded": law.branching_ratio, "tapered": n}
            )
    return {
        "passed": worst <= 1e-8 and table,
        "largest_relative_gap": worst,
        "adr_0080_table_reproduced": table,
        "branching_ratios": rows,
    }


def check_i2(bed: str) -> dict[str, Any]:
    found, reference = later_generations_at_real_frequencies(problem_of(bed), 6.0)
    gap = float(np.abs(found / reference - 1.0).max())
    return {"passed": gap < 1e-4, "largest_cell_gap": gap, "total": float(found.sum())}


def check_n1(bed: str) -> dict[str, Any]:
    started = time.perf_counter()
    found = expected(problem_of(bed))
    d = found.diagnostics
    cell = (d.refinement_max_cell_change or 0.0) / float(found.triggered.max())
    values = {
        "time_mesh": d.time_relative_error,
        "total_under_refinement": d.refinement_relative_total_change,
        "largest_cell_under_refinement": cell,
    }
    fine = all(v is not None and v <= 1e-4 for v in values.values())
    return {
        "passed": fine and d.transform_relative_defect <= 1e-8,
        **values,
        "inversion": d.transform_relative_defect,
        "branching_ratio": d.branching_ratio,
        "seconds": time.perf_counter() - started,
    }


# --------------------------------------------------------------------------- the simulator
def digest(table: sim.EventTable) -> str:
    out = hashlib.sha256()
    for name in table.__dataclass_fields__:
        out.update(np.ascontiguousarray(getattr(table, name)).tobytes())
    return out.hexdigest()


def table_of(problem: sim.ContinuationProblem, n: int, seed: int, **options: Any) -> sim.EventTable:
    parts = [
        r.table
        for r in sim.iter_batches(
            problem,
            n_catalogs=n,
            seed=seed,
            max_events_per_catalog=None,
            keep_events=True,
            acknowledge_infinite_variance=True,
            **options,
        )
        if r.table is not None
    ]
    return sim.EventTable.concatenate(parts)


def check_l3() -> dict[str, Any]:
    plain = replace(base._sequence(), law=tapered(base._sequence().law, None))
    far = replace(plain, law=tapered(plain.law, taper((1.0, 30.0))))
    a, b = (table_of(p, 20_000, SEED) for p in (far, plain))
    same = len(a) == len(b) and all(
        np.array_equal(getattr(a, k), getattr(b, k)) for k in ("catalog", "event_id", "cell")
    )
    gap = float(np.abs(a.magnitude - b.magnitude).max()) if len(a) == len(b) else math.inf
    return {
        "passed": bool(same and gap <= 1e-9),
        "events": len(b),
        "same_events_and_cells": same,
        "largest_magnitude_gap": gap,
    }


def blocks_of(cells: FloatArray) -> npt.NDArray[np.int64]:
    order = np.argsort(-cells, kind="stable")
    before = np.cumsum(cells[order]) - cells[order]
    out = np.empty(cells.size, dtype=np.int64)
    out[order] = np.minimum(BLOCKS * before / cells.sum(), BLOCKS - 1).astype(np.int64)
    return out


def eight(found: ee.ExpectedCounts, block: npt.NDArray[np.int64]) -> FloatArray:
    """Direct offspring, the rest, five blocks of cells, and all."""
    direct = found.first_generation
    later = found.later_generations + found.background_descendants
    groups = np.bincount(block, weights=direct + later, minlength=BLOCKS)
    return np.concatenate([[direct.sum(), later.sum()], groups, [(direct + later).sum()]])


def simulate_part(bed: str, part: int, scale: float = 1.0, seed: int = SEED) -> dict[str, Any]:
    """Sums and sums of squares over one part of the bed's catalogues."""
    problem = problem_of(bed)
    size, parts = S1_PARTS[bed]
    n = int(size * scale) // parts
    block = blocks_of(expected(problem).triggered)
    total, square = np.zeros(BLOCKS + 3), np.zeros(BLOCKS + 3)
    started, events = time.perf_counter(), 0
    for result in sim.iter_batches(
        problem,
        n_catalogs=n,
        first_catalog=part * n,
        seed=seed,
        max_events_per_catalog=None,
        keep_events=True,
        batch_size=2_000 if bed == "above" else sim.DEFAULT_BATCH,
    ):
        table = result.table
        if table is None:
            continue
        events += len(table)
        use = np.flatnonzero((table.cell >= 0) & (table.generation > 0))
        row = table.catalog[use] - result.first_catalog
        kind = np.where(table.parent_source[use] >= 0, 0, 1)
        counts = np.zeros((result.n_catalogs, total.size))
        for column in (kind, 2 + block[table.cell[use]], np.full(use.size, total.size - 1)):
            np.add.at(counts, (row, column), 1.0)
        total += counts.sum(axis=0)
        square += (counts**2).sum(axis=0)
    return {
        "catalogues": n,
        "first": part * n,
        "seed": seed,
        "events": events,
        "sum": total.tolist(),
        "sum_of_squares": square.tolist(),
        "seconds": time.perf_counter() - started,
    }


LABELS = (
    "direct offspring",
    "all other triggered events",
    *(f"block {i + 1} of {BLOCKS}" for i in range(BLOCKS)),
    "all triggered events",
)


def compare_means(bed: str, parts: list[dict[str, Any]]) -> dict[str, Any]:
    """S1 for one bed, and its controls (S2) on the same simulated catalogues."""
    problem = problem_of(bed)
    right = expected(problem)
    block = blocks_of(right.triggered)
    n = sum(p["catalogues"] for p in parts)
    mean = np.sum([p["sum"] for p in parts], axis=0) / n
    square = np.sum([p["sum_of_squares"] for p in parts], axis=0) / n
    error = np.sqrt((square - mean**2) / (n - 1))

    def judge(found: ee.ExpectedCounts) -> dict[str, Any]:
        want = eight(found, block)
        z = (mean - want) / error
        p = 2.0 * stats.norm.sf(np.abs(z))
        return {
            "smallest_p": float(p.min()),
            "below_limit": int(np.sum(p < P_LIMIT)),
            "rows": [
                {"what": k, "simulated": float(m), "calculated": float(w), "z": float(q)}
                for k, m, w, q in zip(LABELS, mean, want, z, strict=True)
            ],
        }

    out: dict[str, Any] = {"catalogues": n, "right": judge(right)}
    out["passed"] = out["right"]["below_limit"] == 0
    controls = {}
    if bed != "above":
        controls["unbounded law"] = replace(problem, law=tapered(problem.law, None))
    if bed == "low":
        # x_max runs to m_max + half a bin
        bounded = replace(problem.law, magnitude_tail=None, m_upper=7.55)
        controls["hard maximum at the largest corner"] = replace(problem, law=bounded)
    out["controls"] = {k: judge(expected(v)) for k, v in controls.items()}
    out["controls_rejected"] = all(c["below_limit"] > 0 for c in out["controls"].values())
    return out


def check_s3() -> dict[str, Any]:
    """ADR-0087's comparison for smoothed background parents, under the taper of ``low``."""
    problem = bg.background_only(base.STRIKE_SLIP, 7.0, "sloping")
    problem = replace(problem, law=tapered(problem.law, tail_of("low")))
    right = bg.calculate(problem, bg.parents_of(problem, "smoothed"))
    size = 400_000
    per_batch = size // bg.BATCHES
    means = np.zeros((bg.BATCHES, problem.lattice.n_cells))
    for k, result in enumerate(
        sim.iter_batches(
            problem,
            n_catalogs=size,
            seed=SEED,
            max_events_per_catalog=None,
            batch_size=per_batch,
            background="smoothed",
            keep_events=True,
        )
    ):
        table = result.table
        if table is None:
            continue
        cells = table.cell[table.generation > 0]
        means[k] = np.bincount(cells[cells >= 0], minlength=means.shape[1]) / per_batch
    field = right.background_descendants
    blocks = blocks_of(field)
    blocks[field * size < bg.DENSE] = -1
    wrong = replace(problem, law=tapered(problem.law, None))
    unbounded = bg.calculate(wrong, bg.parents_of(wrong, "smoothed")).background_descendants
    return {
        **bg.compare(means, field, blocks, size),
        "for_information_unbounded_law": bg.compare(means, unbounded, blocks, size)["checks"],
    }


# --------------------------------------------------------------------------- the draws
def check_d1(bed: str) -> dict[str, Any]:
    law = problem_of(bed).law
    pairs = pairs_of(tail_of(bed))
    rng = np.random.default_rng(DRAW_SEED)
    small = 2.0**-53
    ends = 10.0 ** rng.uniform(-15, 0, (2, 500))
    u = np.concatenate([[0.0, small, 1.0 - small], rng.random(997), ends[0], 1.0 - ends[1]])
    drawn = sim._magnitude(law, u) - law.m0
    wanted = np.zeros(u.size)
    eps = [(w, 10.0 ** (1.5 * (law.m0 - c))) for w, c in pairs]
    for i, target in enumerate(-np.log1p(-u)):

        def gap(x: float, target: float = float(target)) -> float:
            logs = [math.log(w) - e * math.expm1(1.5 * math.log(10.0) * x) for w, e in eps]
            top = max(logs)
            rest = math.log(sum(math.exp(v - top) for v in logs))
            return float(law.beta * x - top - rest - target)

        wanted[i] = (
            0.0
            if target == 0.0
            else optimize.brentq(gap, 0.0, target / law.beta + 1e-9, xtol=1e-15)
        )
    worst = float(np.abs(drawn - wanted).max())
    return {
        "passed": worst <= 1e-9,
        "largest_gap": worst,
        "uniforms": int(u.size),
        "largest_possible_magnitude": float(law.m0 + drawn[2]),
    }


def bins_for(law: sim.EtasLaw, pairs: Law, n: int) -> tuple[FloatArray, FloatArray]:
    """Bins of 0.1 while each expects 25 or more, then an open one; and what each expects."""
    edges: FloatArray = 0.1 * np.arange(0, 80, dtype=np.float64)
    above = survival_directly(edges, pairs, law.beta, law.m0) * n
    inside = -np.diff(above)
    last = 0
    while inside[last] >= 25.0 and above[last + 1] >= 25.0:
        last += 1
    return edges[: last + 1], np.append(inside[:last], above[last])


def chi_square(
    law: sim.EtasLaw, edges: FloatArray, want: FloatArray, seed: int, n: int
) -> dict[str, float]:
    """Magnitudes from the keyed stream, exactly as ``_BatchRun`` draws them, against ``want``."""
    stream = sim._Stream.from_seed(seed)
    seen = np.zeros(want.size)
    per = 1_000_000
    for start in range(0, n, per):
        catalogue = np.arange(start, start + per, dtype=np.uint64)
        u, _ = stream.uniforms(catalogue, 1, sim._TAG_ATTRIBUTE, sim._MARK)
        x = sim._magnitude(law, u) - law.m0
        seen += np.histogram(x, np.append(edges, np.inf))[0]
    value = float(np.sum((seen - want) ** 2 / want))
    dof = want.size - 1
    return {"chi2": value, "dof": dof, "p": float(stats.chi2.sf(value, dof))}


def check_d2(bed: str) -> dict[str, Any]:
    law = problem_of(bed).law
    edges, want = bins_for(law, pairs_of(tail_of(bed)), DRAWS)
    found = chi_square(law, edges, want, DRAW_SEED, DRAWS)
    return {"passed": found["p"] >= P_LIMIT, "draws": DRAWS, **found}


def wrong_tails(bed: str) -> dict[str, MagnitudeLaw | None]:
    pairs = pairs_of(tail_of(bed))
    out: dict[str, MagnitudeLaw | None] = {
        "corners 0.1 higher": taper(*((w, c + 0.1) for w, c in pairs)),
        "unbounded": None,
    }
    if bed in ("turkiye", "low"):
        out["largest corner alone"] = taper((1.0, max(c for _, c in pairs)))
    return out


def check_d3(bed: str) -> dict[str, Any]:
    law = problem_of(bed).law
    edges, want = bins_for(law, pairs_of(tail_of(bed)), DRAWS)
    out: dict[str, Any] = {}
    for name, tail in wrong_tails(bed).items():
        p = [
            chi_square(replace(law, magnitude_tail=tail), edges, want, s, DRAWS)["p"]
            for s in POWER_SEEDS
        ]
        out[name] = {
            "rejected": int(np.sum(np.array(p) < P_LIMIT)),
            "of": len(p),
            "largest_p": max(p),
        }
    return {"passed": all(r["rejected"] >= 19 for r in out.values()), "controls": out}


def check_d4() -> dict[str, Any]:
    problem = problem_of("low")
    # small batches of a two-thousandth of the work: 5,000 to 5,700 is the stretch all runs share
    whole = table_of(problem, 10_000, SEED, batch_size=10_000)
    order = np.lexsort((whole.event_id, whole.catalog))
    whole = whole.take(order)
    out = {}
    for name, first, n, options in (
        ("batches of 1,000", 0, 10_000, {"batch_size": 1_000}),
        ("batches of 7", 0, 700, {"batch_size": 7}),
        ("at most 1,000 live events", 0, 10_000, {"max_live_events": 1_000}),
        ("from catalogue 5,000", 5_000, 5_000, {"batch_size": 10_000}),
    ):
        part = table_of(problem, n, SEED, first_catalog=first, **options)
        part = part.take(np.lexsort((part.event_id, part.catalog)))
        want = whole.take(np.flatnonzero((whole.catalog >= first) & (whole.catalog < first + n)))
        out[name] = {"events": len(part), "same_bytes": digest(part) == digest(want)}
    again = table_of(problem, 10_000, SEED, batch_size=10_000)
    out["the same call twice"] = {
        "events": len(again),
        "same_bytes": digest(again.take(np.lexsort((again.event_id, again.catalog))))
        == digest(whole),
    }
    return {"passed": all(r["same_bytes"] for r in out.values()), "runs": out}


# --------------------------------------------------------------------------- reported, no mark
def three_laws(bed: str) -> dict[str, sim.EtasLaw]:
    law = problem_of(bed).law
    return {
        "taper": law,
        "hard maximum 8.5": replace(law, magnitude_tail=None, m_upper=8.55),
        "unbounded": tapered(law, None),
    }


def timing() -> dict[str, Any]:
    u = np.random.default_rng(1).random(4_000_000)
    out: dict[str, Any] = {"machine": platform.platform(), "cores_shared": True}
    for bed in ("turkiye", "nepal"):
        n = 10_000
        rows: dict[str, Any] = {k: {"draw": [], "catalogue": [], "calculation": []}
                                for k in three_laws(bed)}  # fmt: skip
        for _ in range(3):  # interleaved, so that load on a shared machine falls on all three
            for name, law in three_laws(bed).items():
                problem = replace(problem_of(bed), law=law)
                sim._magnitude(law, u[:10])
                marks = [time.perf_counter()]
                sim._magnitude(law, u)
                marks.append(time.perf_counter())
                sim.simulate_continuations(
                    problem, n_catalogs=n, seed=1, max_events_per_catalog=None,
                    acknowledge_infinite_variance=True,
                )  # fmt: skip
                marks.append(time.perf_counter())
                expected(problem)
                marks.append(time.perf_counter())
                spent = np.diff(marks)
                rows[name]["draw"].append(spent[0] / u.size * 1e9)
                rows[name]["catalogue"].append(spent[1] / n * 1e6)
                rows[name]["calculation"].append(spent[2])
        out[bed] = {
            name: {
                "nanoseconds_a_draw": min(r["draw"]),
                "microseconds_a_catalogue": min(r["catalogue"]),
                "seconds_a_calculation": min(r["calculation"]),
            }
            for name, r in rows.items()
        }
    law = problem_of("turkiye").law
    start = time.perf_counter()
    sim._tail_table.__wrapped__(tail_of("turkiye"), law.beta, law.m0)
    out["seconds_to_build_the_table"] = time.perf_counter() - start
    return out


def effect(region: str, year: str) -> dict[str, Any]:
    """How far the primary taper moves the expected counts of one published fit. No real history."""
    fit = dict(fits(region))[year]
    tail = primary(region)
    out: dict[str, Any] = {"region": region, "fit": year, "synthetic_history": True}
    for state, problem in (("quiet", base._quiet()), ("sequence", base._sequence())):
        for days in (1.0, 30.0, 365.0):
            found = {}
            for name, use in (("unbounded", None), ("taper", tail)):
                law = sim.EtasLaw.from_parameters(
                    fit["parameters"], m_ref=fit["mc"], delta_m=0.1, m_max=None, magnitude_tail=use
                )
                keep = problem.sources.magnitude >= law.m0
                sources = sim.ObservedSources(
                    *(
                        getattr(problem.sources, k)[keep]
                        for k in ("age_days", "latitude", "longitude", "magnitude", "weight")
                    )
                )
                moved = replace(problem, law=law, sources=sources, horizon_days=days)
                counts = expected(moved)
                background = moved.background_mean
                found[name] = {
                    "background": background,
                    "background_descendants": float(counts.background_descendants.sum()),
                    "direct_offspring_of_the_history": float(counts.first_generation.sum()),
                    "later_generations_of_the_history": float(counts.later_generations.sum()),
                }
                if name == "unbounded":
                    plain = counts
            a, b = found["taper"], found["unbounded"]

            def change(*keys: str, a: Any = a, b: Any = b) -> float:
                return float(100.0 * (sum(a[k] for k in keys) / sum(b[k] for k in keys) - 1.0))

            cells = counts.triggered / plain.triggered
            out[f"{state}, {days:g} days"] = {
                **found,
                "percent": {
                    "later_generations_of_the_history": change("later_generations_of_the_history"),
                    "background_with_descendants": change("background", "background_descendants"),
                    "everything": change(*a),
                },
                "cell_ratio_of_triggered": [float(cells.min()), float(cells.max())],
            }
    return out


# --------------------------------------------------------------------------- running
def steps() -> dict[str, Callable[[], dict[str, Any]]]:
    out: dict[str, Callable[[], dict[str, Any]]] = {
        "L1": check_l1,
        "L2": check_l2,
        "L3": check_l3,
        "I1": check_i1,
    }
    for name, check in (("I2", check_i2), ("N1", check_n1), ("D1", check_d1), ("D2", check_d2),
                        ("D3", check_d3)):  # fmt: skip
        out |= {f"{name}-{bed}": partial(check, bed) for bed in BEDS}
    out["D4"] = check_d4
    out["S3"] = check_s3
    for bed, (_, parts) in S1_PARTS.items():
        out |= {f"S1-{bed}-{i}": partial(simulate_part, bed, i) for i in range(parts)}
    out["timing"] = timing
    for region in FIRST_FITS:
        out |= {f"effect-{region}-{y}": partial(effect, region, str(y)) for y in range(2022, 2027)}
    return out


def collect(folder: Path) -> dict[str, Any]:
    found = {
        name: json.loads((folder / f"{name}.json").read_text(encoding="utf-8")) for name in steps()
    }
    results = {k: v for k, v in found.items() if not k.startswith("S1-")}
    sizes = {bed: [found[f"S1-{bed}-{i}"] for i in range(S1_PARTS[bed][1])] for bed in S1_PARTS}
    judged = {bed: compare_means(bed, parts) for bed, parts in sizes.items()}
    marks: dict[str, bool] = {}
    for name, result in results.items():
        if "passed" in result:
            mark = name.partition("-")[0]
            marks[mark] = marks.get(mark, True) and bool(result["passed"])
    marks["S1"] = all(r["passed"] for r in judged.values())
    marks["S2"] = all(r["controls_rejected"] for r in judged.values())
    return {
        "adr": "0100",
        "synthetic": True,
        "plan": "experiments/_drafts/magnitude-taper-synthetic-plan.md",
        "seeds": {"simulations": SEED, "draws": DRAW_SEED, "controls": list(POWER_SEEDS)},
        "marks": dict(sorted(marks.items())),
        "not_in_this_file": "U1 and U2: magnitude_taper_unchanged.json",
        "first_run_of_I2": {
            "passed": False,
            "why": "the second route integrated over cells 0.04 degrees from those it was given",
            "largest_cell_gap": {
                p.stem.partition("-")[2]: json.loads(p.read_text(encoding="utf-8"))[
                    "largest_cell_gap"
                ]
                for p in sorted((folder / "first-i2").glob("I2-*.json"))
            },
        },
        "S1": {
            bed: {**r, "simulation_seconds": sum(p["seconds"] for p in sizes[bed]),
                  "events": sum(p["events"] for p in sizes[bed])}
            for bed, r in judged.items()
        },
        **results,
    }  # fmt: skip


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("list", "run", "collect"))
    parser.add_argument("steps", nargs="*")
    parser.add_argument("--out", type=Path, default=Path("etas-tail-check"))
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    known = steps()
    if args.command == "list":
        sys.stdout.write("\n".join(known) + "\n")
        return
    if args.command == "collect":
        text = json.dumps(collect(args.out), indent=1, allow_nan=False) + "\n"
        (args.json or args.out / "all.json").write_text(text, encoding="utf-8")
        return
    args.out.mkdir(parents=True, exist_ok=True)
    for name in args.steps:
        path = args.out / f"{name}.json"
        if path.exists():
            sys.stdout.write(f"{name}: already there\n")
            continue
        started = time.perf_counter()
        result = known[name]()
        path.write_text(json.dumps(result, allow_nan=False) + "\n", encoding="utf-8")
        verdict = result.get("passed", "reported")
        sys.stdout.write(f"{name}: {verdict} in {time.perf_counter() - started:.1f} s\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
