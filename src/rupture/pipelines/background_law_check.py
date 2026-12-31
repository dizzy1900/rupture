"""One background law or two: the evidence behind ADR-0087 (proposed).

Two parts, neither of which scores a forecast or reads an observation as a target.

1. **SYNTHETIC.** The calculated descendants of smoothed background parents against the batched
   simulator run with ``background="smoothed"``, on invented laws and invented past events: in
   total, in blocks of cells and cell by cell. The two share no code. Each comparison is repeated
   with two deliberately wrong calculations, which it has to reject: uniform parents, and smoothed
   parents whose mass outside the region's cells is left there. A third, on the sloping edge only,
   takes the lattice's bounding rectangle for its cells. The limits below were set after a
   pilot at a tenth of the size with seed 1, and committed before the run with :data:`SEED`.
2. **How far the laws differ** in the forecast itself: expected counts per cell with today's mix,
   with the smoothed law throughout and with the uniform law throughout. Once for the committed
   California fixture fit on its real fixture history, once for Türkiye's published parameters on a
   SYNTHETIC history. This says how much moves and where. It cannot say which is better.

    python -m rupture.pipelines.background_law_check --json FILE [--scale 0.1]
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from datetime import timedelta
from functools import partial
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
import shapely
from scipy import stats

from rupture.adapters.forecasting import etas_batch as sim
from rupture.adapters.forecasting.etas_expected import (
    BackgroundParents,
    ExpectedCounts,
    SmoothedParents,
    SourceTable,
    expected_triggered_counts,
)
from rupture.adapters.forecasting.etas_mizrahi import MizrahiETAS, smoothed_background_mass
from rupture.adapters.forecasting.grid import Lattice
from rupture.domain import FitResult
from rupture.pipelines.california_fixture import fixture_dir, load_fixture
from rupture.pipelines.etas_batch_check import (
    FIVE_SIDED,
    ISSUE,
    STRIKE_SLIP,
    _history,
    _law,
    _package_theta,
    _problem,
)

FloatArray = npt.NDArray[np.float64]
Parents = BackgroundParents | SmoothedParents

SEED = 2026123001
BATCHES = 40  # independent groups of catalogues: the standard error of a cell comes from these
BLOCKS = 5
P_LIMIT = 1e-4  # two-sided, for the total, each block, the pooled sparse cells and the largest cell
DENSE = 100.0  # events a cell must expect over the whole sample to be judged alone
MEAN_SQUARE_LIMIT = 1.3  # over dense cells; about 1.05 if the calculation is right
# (a kernel, its largest magnitude, catalogues at full size, the edge one cluster lies along)
CASES: dict[str, tuple[dict[str, float], float, int, str]] = {
    "wide kernel": (STRIKE_SLIP, 7.0, 400_000, "western"),
    # California's published kernel (docs/ETAS_BASELINE.md): most offspring fall within a cell
    "narrow kernel": (
        dict(log10_mu=-6.46, log10_k0=-2.411, a=1.823, log10_c=-2.808, omega=-0.048,
             log10_tau=3.732, log10_d=-0.453, gamma=1.504, rho=0.642, beta=2.137),
        7.0,
        400_000,
        "western",
    ),
    # Added after a reviewer found that the two above never test the stepped edge that a sloping
    # polygon side makes: their edge cluster lies on the side of the lattice's own rectangle.
    "sloping edge": (STRIKE_SLIP, 7.0, 400_000, "sloping"),
}  # fmt: skip


def background_only(
    kernel: dict[str, float], m_max: float, edge: str = "western"
) -> sim.ContinuationProblem:
    """SYNTHETIC. No history, many background events, and past ones in two clusters.

    One cluster lies along an edge of the region, so that much of its Gaussian mass falls outside
    every cell and the treatment of that mass shows: the western edge, or the sloping south-eastern
    one, where the cells end in steps inside the lattice's rectangle.
    """
    empty = sim.ObservedSources(*(np.zeros(0) for _ in range(5)))
    problem = _problem(_law(4.3, m_max, **kernel), empty, 30.0, FIVE_SIDED)
    rng = np.random.default_rng(87)
    latitude = np.concatenate([rng.uniform(36.5, 38.5, 25), rng.normal(37.6, 0.15, 25)])
    longitude = np.concatenate([rng.uniform(36.0, 36.05, 25), rng.normal(38.4, 0.3, 25)])
    if edge == "sloping":  # that side runs from (40 E, 36 N) to (41 E, 38 N)
        latitude[:25] = 36.3 + (latitude[:25] - 36.5) * 0.7
        longitude[:25] += 3.95 + (latitude[:25] - 36.0) / 2.0
    past = sim.SmoothedBackground(latitude, longitude, rng.random(50), 0.1)
    mu = problem.law.mu * 20.0 / problem.background_mean
    return replace(problem, law=replace(problem.law, mu=mu), smoothed_background=past)


def parents_of(problem: sim.ContinuationProblem, placement: str) -> Parents:
    """The same problem's background parents, as the calculation takes them."""
    past = problem.smoothed_background
    if placement == "uniform":
        polygon = shapely.transform(problem.polygon_lat_lon, lambda xy: xy[:, ::-1])
        return BackgroundParents(polygon, problem.area_km2)
    if past is None:
        msg = "the problem has no past background events"
        raise ValueError(msg)
    return SmoothedParents(
        past.latitude, past.longitude, past.weight, past.sigma_deg, problem.area_km2
    )


def calculate(
    problem: sim.ContinuationProblem, parents: Parents, lattice: Lattice | None = None
) -> ExpectedCounts:
    law, src = problem.law, problem.sources
    names = ("log10_k0", "a", "log10_c", "omega", "log10_tau", "log10_d", "gamma", "rho")
    ages = np.round(src.age_days * 86_400e9).astype("timedelta64[ns]")
    issue = np.datetime64(problem.issue_time.replace(tzinfo=None), "ns")
    return expected_triggered_counts(
        {
            **dict(zip(names, _package_theta(law), strict=True)),
            "log10_mu": math.log10(law.mu),
            "beta": law.beta,
        },
        SourceTable.from_columns(
            issue - ages, src.longitude, src.latitude, src.magnitude, src.weight
        ),
        problem.lattice if lattice is None else lattice,
        problem.issue_time,
        timedelta(days=problem.horizon_days),
        m_ref=law.m0 + 0.05,
        delta_m=0.1,
        m_max=None if law.m_upper is None else law.m_upper - 0.05,
        magnitude_tail=law.magnitude_tail,
        background=parents,
    )


def on_a_rectangle(problem: sim.ContinuationProblem, margin: int) -> FloatArray:
    """A wrong calculation: parents may lie anywhere in a rectangle ``margin`` cells wider than the
    lattice on every side.

    Ten cells is the smoothing variance simply added, nothing done at any edge. None is the mistake
    of taking the lattice's bounding rectangle for its cells.
    """
    lattice = problem.lattice
    nx = max(ix for ix, _ in lattice.index_of) + 1 + 2 * margin
    ny = max(iy for _, iy in lattice.index_of) + 1 + 2 * margin
    step = lattice.cell_size_deg
    lon0, lat0 = lattice.lon0 - margin * step, lattice.lat0 - margin * step
    keys = [(ix, iy) for iy in range(ny) for ix in range(nx)]
    wide = Lattice(
        cell_size_deg=step,
        lon0=lon0,
        lat0=lat0,
        origins=tuple((lon0 + ix * step, lat0 + iy * step) for ix, iy in keys),
        index_of={key: k for k, key in enumerate(keys)},
    )
    found = calculate(problem, parents_of(problem, "smoothed"), wide).background_descendants
    out = np.zeros(lattice.n_cells)
    for (ix, iy), cell in lattice.index_of.items():
        out[cell] = found[wide.index_of[(ix + margin, iy + margin)]]
    return out


def compare(
    means: FloatArray, expected: FloatArray, blocks: npt.NDArray[np.int64], catalogues: int
) -> dict[str, Any]:
    """Batch means against a calculated field: the total, blocks of cells, and single cells.

    ``blocks`` comes from the right calculation (-1 marks a sparse cell), so the wrong ones are
    judged on the same cells.
    """

    def student(values: FloatArray, want: FloatArray | float) -> FloatArray:
        error = values.std(axis=0, ddof=1) / math.sqrt(len(values))
        return np.asarray((values.mean(axis=0) - want) / error, dtype=np.float64)

    dof = len(means) - 1
    limit = float(stats.t.isf(P_LIMIT / 2.0, dof))
    total, want = means.sum(axis=1), float(expected.sum())
    groups = [g for g in range(-1, BLOCKS) if np.any(blocks == g)]
    grouped = np.stack([means[:, blocks == g].sum(axis=1) for g in groups], axis=1)
    t_groups = student(grouped, np.array([expected[blocks == g].sum() for g in groups]))
    dense = blocks >= 0
    cells = student(means[:, dense], expected[dense])
    t_total = float(student(total, want))
    largest_limit = float(stats.t.isf(P_LIMIT / 2.0 / cells.size, dof))
    checks = {
        "total": abs(t_total) <= limit,
        "groups": float(np.abs(t_groups).max()) <= limit,
        "largest_cell": float(np.abs(cells).max()) <= largest_limit,
        "mean_square": float(np.mean(cells**2)) <= MEAN_SQUARE_LIMIT,
    }
    return {
        "passed": all(checks.values()),
        "checks": checks,
        "calculated_total": want,
        "simulated_total": float(total.mean()),
        "simulated_total_standard_error": float(total.std(ddof=1) / math.sqrt(len(total))),
        "total_t": t_total,
        "group_t": {
            "sparse cells" if g < 0 else f"block {g}": float(t)
            for g, t in zip(groups, t_groups, strict=True)
        },
        "t_limit": limit,
        "dense_cells": int(cells.size),
        "dense_cell_mean_square_t": float(np.mean(cells**2)),
        "dense_cell_largest_abs_t": float(np.abs(cells).max()),
        "largest_abs_t_limit": largest_limit,
        "median_relative_standard_error_of_a_dense_cell": float(
            np.median(means[:, dense].std(axis=0, ddof=1) / math.sqrt(len(means)) / expected[dense])
        ),
        "catalogues": catalogues,
    }


def against_simulator(name: str, scale: float = 1.0) -> dict[str, Any]:
    """SYNTHETIC. One case: the right calculation, and the wrong ones it has to be told from."""
    kernel, m_max, full_size, edge = CASES[name]
    problem = background_only(kernel, m_max, edge)
    right = calculate(problem, parents_of(problem, "smoothed"))
    per_batch = max(1, int(full_size * scale) // BATCHES)
    means = np.zeros((BATCHES, problem.lattice.n_cells))
    plane = np.zeros(BATCHES)
    for k, result in enumerate(
        sim.iter_batches(
            problem,
            n_catalogs=per_batch * BATCHES,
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
        triggered = table.generation > 0
        cells = table.cell[triggered]
        means[k] = np.bincount(cells[cells >= 0], minlength=means.shape[1]) / per_batch
        plane[k] = np.count_nonzero(triggered) / per_batch
    field = right.background_descendants
    order = np.argsort(-field, kind="stable")
    before = np.cumsum(field[order]) - field[order]
    blocks = np.empty(field.size, dtype=np.int64)
    blocks[order] = np.minimum(BLOCKS * before / field.sum(), BLOCKS - 1).astype(np.int64)
    size = per_batch * BATCHES
    blocks[field * size < DENSE] = -1
    plane_error = float(plane.std(ddof=1) / math.sqrt(BATCHES))
    uniform = calculate(problem, parents_of(problem, "uniform")).background_descendants
    out: dict[str, Any] = {
        "synthetic": True,
        "catalogues": size,
        "seed": SEED,
        "branching_ratio": right.diagnostics.branching_ratio,
        "background_events_per_catalogue": problem.background_mean,
        "whole_plane_calculated": right.diagnostics.plane_total_background,
        "whole_plane_simulated": float(plane.mean()),
        "whole_plane_t": (float(plane.mean()) - right.diagnostics.plane_total_background)
        / plane_error,
        "smoothed": compare(means, field, blocks, size),
        "wrong_uniform_parents": compare(means, uniform, blocks, size),
        "wrong_no_truncation": compare(means, on_a_rectangle(problem, 10), blocks, size),
    }
    if edge == "sloping":
        rectangle = on_a_rectangle(problem, 0)
        out["wrong_rectangle_for_cells"] = compare(means, rectangle, blocks, size)
    return out


# --------------------------------------------------------------------------- how far they differ
def laws_apart(
    history: ExpectedCounts,
    uniform: ExpectedCounts,
    smoothed_background: FloatArray,
    background_total: float,
) -> dict[str, Any]:
    """Expected counts per cell (all magnitudes in the model) under the three combinations."""
    from_history = history.first_generation + history.later_generations
    flat = np.full(from_history.size, background_total / from_history.size)
    smooth = background_total * smoothed_background
    fields = {
        "todays_mix": from_history + smooth + uniform.background_descendants,
        "smoothed_throughout": from_history + smooth + history.background_descendants,
        "uniform_throughout": from_history + flat + uniform.background_descendants,
    }
    mix = fields["todays_mix"]
    out: dict[str, Any] = {
        "cells": int(mix.size),
        "background_events": background_total,
        "descendants_of_history": float(from_history.sum()),
        "background_descendants_uniform_parents": float(uniform.background_descendants.sum()),
        "background_descendants_smoothed_parents": float(history.background_descendants.sum()),
        "background_descendants_whole_plane": history.diagnostics.plane_total_background,
    }
    for name, field in fields.items():
        ratio = field / mix
        low, middle, high = (float(np.quantile(ratio, q)) for q in (0.05, 0.5, 0.95))
        out[name] = {
            "total": float(field.sum()),
            "smallest_cell": float(field.min()),
            "share_of_events_moved_from_todays_mix": float(
                0.5 * np.abs(field / field.sum() - mix / mix.sum()).sum()
            ),
            "cell_ratio_to_todays_mix": {
                "min": float(ratio.min()), "q05": low, "median": middle, "q95": high,
                "max": float(ratio.max()),
            },
        }  # fmt: skip
    return out


def synthetic_month() -> dict[str, Any]:
    """SYNTHETIC history, Türkiye's published parameters: 30 days after 300 invented events."""
    law = _law(4.3, 8.5, **STRIKE_SLIP)
    src = _history(law, 300, (0.5, 15_000.0), (36, 39, 36, 40))
    problem = _problem(law, src, 30.0, FIVE_SIDED)
    clustered = background_only(STRIKE_SLIP, 7.0).smoothed_background
    problem = replace(problem, smoothed_background=clustered)
    if clustered is None:  # pragma: no cover - background_only always sets it
        raise RuntimeError("no past background events")
    mass = smoothed_background_mass(
        problem.lattice, clustered.latitude, clustered.longitude, clustered.weight, 0.1
    )
    smoothed, uniform = (
        calculate(problem, parents_of(problem, p)) for p in ("smoothed", "uniform")
    )
    return {"synthetic": True, **laws_apart(smoothed, uniform, mass, problem.background_mean)}


def fixture_month(repo: Path) -> dict[str, Any]:
    """The committed California fixture fit issued at its own cutoff. Nothing is scored."""
    catalog, region = load_fixture(repo)
    stored = fixture_dir(repo) / "fit-2019-07-01" / "fit_result.json"
    fit = FitResult.model_validate_json(stored.read_text(encoding="utf-8"))
    model = MizrahiETAS(auxiliary_years=0.5)
    model.load_fit(fit, region)
    history = catalog.earthquakes().before(fit.fit_cutoff).at_least(fit.mc)
    state = model.issuance_state(model._inside_region(history, region), fit.fit_cutoff)
    problem = sim.ContinuationProblem.from_issuance(
        state,
        region,
        model._require_fit()[2],
        fit.fit_cutoff,
        timedelta(days=30),
        m_max=None,
        gaussian_scale=model.gaussian_scale,
    )
    mass = smoothed_background_mass(
        problem.lattice,
        state.background_lats,
        state.background_lons,
        state.background_weights,
        model.gaussian_scale,
    )
    smoothed, uniform = (
        calculate(problem, parents_of(problem, p)) for p in ("smoothed", "uniform")
    )
    return {"synthetic": False, **laws_apart(smoothed, uniform, mass, problem.background_mean)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", type=Path, required=True)
    parser.add_argument("--scale", type=float, default=1.0)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--repo", type=Path, default=Path())
    args = parser.parse_args()
    parts: dict[str, Callable[[], dict[str, Any]]] = {
        **{f"simulator: {n}": partial(against_simulator, n, args.scale) for n in CASES},
        "laws: synthetic month": synthetic_month,
        "laws: california fixture": partial(fixture_month, args.repo),
    }
    out: dict[str, Any] = {
        "adr": "0087",
        "issue_time_of_synthetic_problems": ISSUE.isoformat(),
        "note": "No forecast is scored here and no observation is used as a target.",
    }
    started = time.perf_counter()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for name, job in {n: pool.submit(run) for n, run in parts.items()}.items():
            out[name] = job.result()
            sys.stdout.write(f"{name}: after {time.perf_counter() - started:.1f} s\n")
    args.json.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
