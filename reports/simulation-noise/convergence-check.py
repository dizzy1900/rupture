"""POST HOC, UNREGISTERED check of the simulation-noise audit (ADR-0085), both regions.

Question: is the calculated ETAS grid the quantity the simulated grid estimates, so that the gap in
their scores is simulation noise? Written by a reviewer after the results were known. It decides
nothing that was registered and is no claim of skill: every ETAS arm is the same fitted model.

Per window, with the audit's own refit and history:

``batch``    many continuations from the batched simulator (ADR-0083), no magnitude cap, kept as
             sums over blocks of 1,000, so the score at N = 1,000, 2,000, ... has real replicates.
``package``  the same from the pinned ``etas`` package, further seeds, as the audit drew its repeats.
``chain``    the reviewer's own estimator, sharing no code with either module: single lines of
             descent with a size-biased parent magnitude and weight n*G per step. Same mean as the
             package's law, finite variance, so ordinary standard errors hold.
``hand``     the reviewer's own quadrature of the first generation in up to three target cells.
``parts``    what the calculated score is made of, and what a maximum magnitude would do to it.
``capped``   batched against calculated with magnitudes cut at 7.0, where a z-value is a z-value.

Per region: ``windows`` (the chain estimator in every reproduced window of a schedule),
``replicates`` (the distribution of D itself over 1,000 fresh published-size runs) and ``ensemble``
(the log-linear ensemble with its own ETAS component replaced as well as the benchmark).

Needs: a clean checkout of this repository with ``uv sync``; the two registered catalogues, which are
not in git (a wrong one is refused by its hash); the audit's refits under ``work/``; and a scratch
folder for intermediate arrays, about 200 MB. No network. Several hours on one core.

    python reports/simulation-noise/convergence-check.py --catalogs DIR --scratch DIR all
    python reports/simulation-noise/convergence-check.py --catalogs DIR --scratch DIR combine

``all`` runs every step of ``PLAN`` that has no scratch file yet, so it can be stopped and resumed;
``combine`` writes ``convergence-check.json`` beside this file. One step alone:
``... window REGION DAY STAGE SIZE SEED``, ``... windows REGION SCHEDULE``, ``... replicates REGION``,
``... ensemble REGION`` or ``... ensemble-check REGION`` (after ``ensemble``).

The JSON holds counts, rates and scores only: no catalogue row and no cell position. The scratch
files hold gridded rates and counts per cell; do not publish them.
"""

from __future__ import annotations

import argparse
import json
import math
import time
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime
from functools import cache
from pathlib import Path
from typing import Any

import numpy as np
from etas.inversion import expected_aftershocks, haversine, parameter_dict2array, upper_gamma_ext
from scipy.stats import ks_2samp
from shapely import contains_xy
from shapely.geometry import Polygon

from rupture.adapters.evaluation.pycsep import PyCSEPEvaluator
from rupture.adapters.forecasting import etas_batch as eb
from rupture.adapters.forecasting.etas_mizrahi import CalculatedCounts, MizrahiETAS
from rupture.pipelines import simulation_noise as audit
from rupture.pipelines.evaluate import target_slice
from rupture.pipelines.run_forecast import history_for

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUTPUT = HERE / "convergence-check.json"
BLOCK = 1000
LINES = 250_000  # lines of descent per batch of the chain estimator
CHAIN_BATCHES = 80
REPLICATES = 1000
CAP = 7.0
STUDIED = {
    "turkiye-eaf": ("2023-01-26", "2023-02-25", "2023-07-25", "2022-01-31"),
    "nepal-himalaya": ("2023-09-23", "2022-07-30"),
}
# region, day, stage, blocks of 1,000 continuations (chain: batches of LINES), seed
PLAN: tuple[tuple[str, str, str, int, int], ...] = (
    ("turkiye-eaf", "2023-01-26", "batch", 64000, 2),
    ("turkiye-eaf", "2023-01-26", "package", 256, 1),
    ("turkiye-eaf", "2023-01-26", "package", 256, 2),
    ("turkiye-eaf", "2023-01-26", "capped", 32000, 1),
    ("turkiye-eaf", "2023-02-25", "batch", 1024, 2),
    ("turkiye-eaf", "2023-02-25", "batch", 3072, 3),
    ("turkiye-eaf", "2023-02-25", "capped", 1024, 1),
    ("turkiye-eaf", "2023-07-25", "batch", 4096, 2),
    ("turkiye-eaf", "2023-07-25", "batch", 8192, 3),
    ("turkiye-eaf", "2023-07-25", "capped", 4096, 1),
    ("turkiye-eaf", "2022-01-31", "batch", 32000, 2),
    ("turkiye-eaf", "2022-01-31", "capped", 32000, 1),
    ("nepal-himalaya", "2023-09-23", "batch", 32000, 2),
    ("nepal-himalaya", "2023-09-23", "package", 128, 1),
    ("nepal-himalaya", "2023-09-23", "capped", 16000, 1),
    ("nepal-himalaya", "2022-07-30", "batch", 32000, 2),
    ("nepal-himalaya", "2022-07-30", "package", 128, 1),
    ("nepal-himalaya", "2022-07-30", "capped", 16000, 1),
    *(
        (region, day, stage, size, 1)
        for region, days in STUDIED.items()
        for day in days
        for stage, size in (("chain", 1000), ("hand", 0), ("parts", 0))
    ),
)


class Paths:
    """Where the inputs outside git are; set once from the command line."""

    catalogs = Path()
    scratch = Path()


@cache
def region_inputs(region_id: str) -> tuple[Any, Any]:
    catalog, region = audit._load(ROOT, Paths.catalogs, region_id)
    if catalog.event_hash() != audit.REGIONS[region_id].catalog_event_hash:
        msg = f"the catalogue in {Paths.catalogs} is not the registered one"
        raise SystemExit(msg)
    return catalog, region


@cache
def result_of(region_id: str) -> dict[str, Any]:
    path = ROOT / "experiments" / f"simulation-noise-{region_id}" / "result.json"
    return json.loads(path.read_text(encoding="utf-8"))


def work_of(region_id: str) -> Path:
    return HERE / "work" / result_of(region_id)["registration"]["sha256"][:12]


def reproduced(region_id: str, schedule: str) -> list[dict[str, Any]]:
    return [w for w in result_of(region_id)["windows"][schedule] if w["reproduced"]]


class Window:
    """One published window: the audit's inputs, the calculated grid and the targets by cell."""

    def __init__(self, region_id: str, day: str, schedule: str = "baseline") -> None:
        catalog, region = region_inputs(region_id)
        published = audit.baseline_schedule(ROOT, region_id)
        if schedule == "matched":
            published = audit.matched_schedule(ROOT, region_id, published)
        w = next(x for x in published.windows if x.issue_time.date().isoformat() == day)
        fit = audit._fit_at(work_of(region_id), region_id, w.fit_cutoff)
        assert fit.parameter_snapshot_hash == w.parameter_hash
        self.region_id, self.day, self.window, self.fit, self.region = (
            region_id,
            day,
            w,
            fit,
            region,
        )
        self.model = MizrahiETAS()
        self.model.load_fit(fit, region)
        self.history = history_for(catalog, w.issue_time, fit.mc)
        assert max(e.origin_time for e in self.history.events) < w.issue_time
        self.grid = self.model.forecast(
            self.history, w.issue_time, audit.HORIZON, calculated=CalculatedCounts(1.0)
        )
        _, _, self.lattice = self.model._require_fit()
        self.state = self.model.issuance_state(
            self.model._inside_region(self.history, region), w.issue_time
        )
        assert self.state.sources["time"].max() < w.issue_time.replace(tzinfo=None)
        self.triggered, _ = self.model._calculated_triggered(
            self.state, w.issue_time, audit.HORIZON, CalculatedCounts(1.0)
        )
        beta = fit.parameters["beta"]
        edges = np.asarray(region.magnitude_bin_edges())
        m0 = float(self.state.calc.m_ref) - region.magnitude_bin_width / 2
        self.share = math.exp(-beta * (edges[0] - m0))  # P(m >= first scored edge)
        cell_rate = self.grid.counts().sum(axis=1)
        self.background = cell_rate / self.share - self.triggered  # same in both arms
        self.target = target = target_slice(catalog, self.grid, region)
        gridded = PyCSEPEvaluator.to_gridded_forecast(self.grid)
        csep, _ = PyCSEPEvaluator.to_csep_catalog(target, gridded, self.grid)
        self.n_cell = np.asarray(csep.spatial_magnitude_counts()).sum(axis=1)
        self.hit = np.flatnonzero(self.n_cell > 0)
        self.exact, _ = audit.joint_log_likelihood(self.grid, target)

    def gap(self, triggered_hit: np.ndarray, total: np.ndarray) -> np.ndarray:
        """Score minus the calculated score; triggered means at the target cells, and in total."""
        bg = self.background[self.hit]
        ratio = np.log((bg + triggered_hit) / (bg + self.triggered[self.hit]))
        return ratio @ self.n_cell[self.hit] - self.share * (total - self.triggered.sum())


def batch(w: Window, blocks: int, seed: int, m_max: float | None = None) -> dict[str, np.ndarray]:
    problem = eb.ContinuationProblem.from_issuance(
        w.state, w.region, w.lattice, w.window.issue_time, audit.HORIZON, m_max=m_max
    )
    # every triggered event counts whatever its magnitude, as in the adapter: one bin from m0
    problem = replace(problem, magnitude_edges=(problem.law.m0,), magnitude_width=99.0)
    per = 20 * BLOCK
    cells = np.zeros((blocks, w.hit.size), np.int64)
    totals = np.zeros(blocks, np.int64)
    everywhere = np.zeros(w.lattice.n_cells)
    column = np.full(w.lattice.n_cells, -1)
    column[w.hit] = np.arange(w.hit.size)
    sizes = np.zeros(blocks * BLOCK, np.int64)
    for run in eb.iter_batches(
        problem,
        n_catalogs=blocks * BLOCK,
        seed=seed,
        max_events_per_catalog=None,
        batch_size=per,
        acknowledge_infinite_variance=True,
        keep_events=True,
    ):
        t = run.table
        assert run.n_censored == 0
        keep = (~t.is_background) & (t.cell >= 0)
        cat, cell = t.catalog[keep], t.cell[keep]
        np.add.at(totals, cat // BLOCK, 1)
        np.add.at(everywhere, cell, 1.0)
        np.add.at(sizes, cat, 1)
        at = column[cell] >= 0
        np.add.at(cells, (cat[at] // BLOCK, column[cell[at]]), 1)
    return {
        "cells": cells,
        "totals": totals,
        "everywhere": everywhere,
        "sizes": np.bincount(np.minimum(sizes, 5000)),
    }


def package(w: Window, blocks: int, first_seed: int) -> dict[str, np.ndarray]:
    cells = np.zeros((blocks, w.hit.size))
    totals = np.zeros(blocks)
    everywhere = np.zeros(w.lattice.n_cells)
    with audit.fast_delays():
        for i in range(blocks):
            got, _ = w.model._simulated_triggered(
                w.state,
                w.window.issue_time,
                audit.HORIZON,
                n_simulations=BLOCK,
                seed=first_seed + i,
                superpose=100,
            )
            cells[i], totals[i] = got[w.hit] * BLOCK, got.sum() * BLOCK
            everywhere += got * BLOCK
    return {"cells": cells, "totals": totals, "everywhere": everywhere}


def chain(w: Window, batches: int, seed: int, paths: int = LINES) -> dict[str, np.ndarray]:
    """Lines of descent. A simulated parent's magnitude is averaged by drawing it size-biased."""
    p, rng = w.fit.parameters, np.random.default_rng(seed)
    c, tau, om = 10 ** p["log10_c"], 10 ** p["log10_tau"], p["omega"]
    d, gam, rho = 10 ** p["log10_d"], p["gamma"], p["rho"]
    alpha, beta = p["a"] - rho * gam, p["beta"]
    m0 = float(w.state.calc.m_ref) - w.region.magnitude_bin_width / 2
    span = audit.HORIZON.total_seconds() / 86400
    theta = parameter_dict2array({**p, "log10_iota": None})[2:]
    kappa = lambda m: expected_aftershocks(m, params=[theta, m0], no_start=True, no_end=True)
    n = float(kappa(np.array([m0]))[0]) * beta / (beta - alpha)
    # survival of the delay law, tabulated finely in log(t + c)
    knots = np.linspace(math.log(c), math.log(1e6), 40_001)
    surv = upper_gamma_ext(-om, np.exp(knots) / tau) / upper_gamma_ext(-om, c / tau)
    S = lambda t: np.interp(np.log(t + c), knots, surv)
    Sinv = lambda s: np.exp(np.interp(-s, -surv, knots)) - c
    s = w.state.sources
    issue = np.datetime64(w.window.issue_time.replace(tzinfo=None), "ns")
    age = (issue - s["time"].to_numpy("datetime64[ns]")).astype(np.int64) / 86400e9
    slat, slon, smag = (s[k].to_numpy(float) for k in ("latitude", "longitude", "magnitude"))
    hi, lo = S(age), S(age + span)
    first = kappa(smag) * (hi - lo)
    poly = Polygon([(a, b) for a, b in w.region.closed_ring()])
    x0, y0, x1, y1 = poly.bounds
    bg = 10 ** p["log10_mu"] * w.state.area_km2 * span
    mass = np.append(first, bg)
    kmlat = haversine(np.radians(-0.5), np.radians(0.5), 0.0, 0.0, 6.3781e3)

    def move(lat, lon, x):
        r = np.sqrt(d * np.exp(gam * x) * ((1 - rng.random(lat.size)) ** (-1 / rho) - 1))
        a = rng.uniform(0, 2 * np.pi, lat.size)
        kmlon = haversine(np.radians(lat), np.radians(lat), 0.0, np.radians(1), 6.3781e3)
        with np.errstate(all="ignore"):
            return lat + r * np.cos(a) / kmlat, lon + r * np.sin(a) / kmlon

    dh, L = w.lattice.cell_size_deg, w.lattice
    nx = 1 + max(i for i, _ in L.index_of)
    ny = 1 + max(j for _, j in L.index_of)
    lookup = np.full((nx, ny), -1)
    for (i, j), k in L.index_of.items():
        lookup[i, j] = k

    out = np.zeros((batches, L.n_cells))
    first_only = np.zeros((batches, L.n_cells))

    def tally(row, lat, lon, weight):
        with np.errstate(all="ignore"):
            i, j = np.floor((lon - L.lon0) / dh + 1e-9), np.floor((lat - L.lat0) / dh + 1e-9)
        ok = (i >= 0) & (i < nx) & (j >= 0) & (j < ny)
        k = lookup[i[ok].astype(int), j[ok].astype(int)]
        row += np.bincount(k[k >= 0], weights=weight[ok][k >= 0], minlength=L.n_cells)

    for b in range(batches):
        pick = np.searchsorted(np.cumsum(mass) / mass.sum(), rng.random(paths))
        src = pick[pick < age.size]
        m_bg = paths - src.size
        delay = Sinv(hi[src] - rng.random(src.size) * (hi[src] - lo[src]))
        lat, lon = move(slat[src], slon[src], smag[src] - m0)
        weight = np.full(src.size, mass.sum() / paths)
        tally(out[b], lat, lon, weight)
        tally(first_only[b], lat, lon, weight)
        blon, blat = [], []
        while sum(map(len, blon)) < m_bg:
            q, r = rng.uniform(x0, x1, m_bg + 10), rng.uniform(y0, y1, m_bg + 10)
            ok = contains_xy(poly, q, r)
            blon.append(q[ok])
            blat.append(r[ok])
        lat = np.append(lat, np.concatenate(blat)[:m_bg])
        lon = np.append(lon, np.concatenate(blon)[:m_bg])
        t = np.append(delay - age[src], rng.uniform(0, span, m_bg))
        weight = np.full(lat.size, mass.sum() / paths)
        for _ in range(500):
            cut = S(np.maximum(span - t, 0.0))
            step = n * (1 - cut)
            go = (
                rng.random(t.size) < step
            )  # end a line at random; the rest keep weight step/min(step,1)
            weight = (weight * np.maximum(step, 1.0))[go]
            t, lat, lon, cut = t[go], lat[go], lon[go], cut[go]
            t = t + Sinv(1 - rng.random(t.size) * (1 - cut))
            lat, lon = move(lat, lon, rng.exponential(1 / (beta - alpha), lat.size))
            tally(out[b], lat, lon, weight)
            if t.size == 0:
                break
    return {"chain": out, "first": first_only}


def hand(w: Window) -> dict[str, list[float]]:
    """First generation by a 60 x 60 Gauss-Legendre rule over the cell, in three target cells."""
    p = w.fit.parameters
    d, gam, rho = 10 ** p["log10_d"], p["gamma"], p["rho"]
    m0 = float(w.state.calc.m_ref) - w.region.magnitude_bin_width / 2
    s = w.state.sources
    issue = np.datetime64(w.window.issue_time.replace(tzinfo=None), "ns")
    age = (issue - s["time"].to_numpy("datetime64[ns]")).astype(np.int64) / 86400e9
    lat, lon, mag = (s[k].to_numpy(float) for k in ("latitude", "longitude", "magnitude"))
    theta = parameter_dict2array({**p, "log10_iota": None})[2:]
    k = expected_aftershocks([mag, age, age + 30.0], params=[theta, m0])
    order = w.hit[np.argsort(-w.n_cell[w.hit])][:3]
    z, q = np.polynomial.legendre.leggauss(60)
    out = {
        "first_generation": [],
        "targets": [int(v) for v in w.n_cell[order]],
        "cells": [int(np.flatnonzero(w.hit == c)[0]) for c in order],
    }
    dh = w.lattice.cell_size_deg
    for c in order:
        ox, oy = w.lattice.origins[c]
        gx, gy = ox + dh * (z + 1) / 2, oy + dh * (z + 1) / 2
        kx = 2 * 6378.1 * np.arcsin(np.cos(np.radians(lat)) * math.sin(math.radians(0.5)))
        ky = 2 * 6378.1 * math.radians(0.5)
        r2 = ((gx[None, :] - lon[:, None]) * kx[:, None])[:, :, None] ** 2
        r2 = r2 + ((gy[None, :] - lat[:, None]) * ky)[:, None, :] ** 2
        dx = (d * np.exp(gam * (mag - m0)))[:, None, None]
        dens = rho / np.pi * dx**rho * (r2 + dx) ** (-1 - rho)
        inside = np.einsum("sij,i,j->s", dens, q / 2, q / 2) * dh * dh * kx * ky
        out["first_generation"].append(float(k @ inside))
    return out


def parts(w: Window) -> dict[str, np.ndarray]:
    """What the calculated score is made of, and what an upper magnitude would do to it."""
    from rupture.adapters.forecasting.etas_expected import (
        BackgroundParents,
        SourceTable,
        expected_triggered_counts,
    )
    from rupture.adapters.forecasting.grid import region_polygon

    def calc(m_max):
        return expected_triggered_counts(
            w.fit.parameters,
            SourceTable.from_frame(w.state.sources),
            w.lattice,
            w.window.issue_time,
            audit.HORIZON,
            m_ref=float(w.state.calc.m_ref),
            delta_m=w.region.magnitude_bin_width,
            m_max=m_max,
            background=BackgroundParents(region_polygon(w.region), w.state.area_km2),
        )

    r = calc(None)
    pieces = {
        "background_only": 0 * r.triggered,
        "plus_first_generation": r.first_generation,
        "plus_later_generations": r.first_generation + r.later_generations,
        "plus_background_descendants_is_all": r.triggered,
    }
    for cap in (9.5, 9.0, 8.5, 8.0):
        pieces[f"all_with_m_max_{cap}"] = calc(cap).triggered
    return {k: np.array([w.gap(v[w.hit], v.sum()), v.sum()]) for k, v in pieces.items()}


def capped(w: Window, blocks: int, seed: int, cap: float = CAP) -> dict[str, np.ndarray]:
    """Both with simulated magnitudes cut at ``cap``: variances are finite, so z is a real z."""
    from rupture.adapters.forecasting.etas_expected import (
        BackgroundParents,
        SourceTable,
        expected_triggered_counts,
    )
    from rupture.adapters.forecasting.grid import region_polygon

    r = expected_triggered_counts(
        w.fit.parameters,
        SourceTable.from_frame(w.state.sources),
        w.lattice,
        w.window.issue_time,
        audit.HORIZON,
        m_ref=float(w.state.calc.m_ref),
        delta_m=w.region.magnitude_bin_width,
        m_max=cap,
        background=BackgroundParents(region_polygon(w.region), w.state.area_km2),
    ).triggered
    got = batch(w, blocks, seed, cap)
    cells, totals = got["cells"] / BLOCK, got["totals"] / BLOCK
    root = math.sqrt(blocks)
    z = (cells.mean(0) - r[w.hit]) / (cells.std(0, ddof=1) / root)
    whole = r.sum()
    rel = got["everywhere"] / (blocks * BLOCK) / r - 1
    return {
        "cap": np.array(cap),
        "continuations": np.array(blocks * BLOCK),
        "calculated_total": whole,
        "simulated_total": totals.mean(),
        "total_z": (totals.mean() - whole) / (totals.std(ddof=1) / root),
        "target_cells_mean_square_z": np.mean(z**2),
        "target_cells_max_abs_z": np.abs(z).max(),
        "all_cells_median_abs_relative_difference": np.median(np.abs(rel)),
    }


def all_windows(region_id: str, schedule: str) -> None:
    """The chain estimator in place of the calculation, in every reproduced window."""
    rows: list[dict[str, Any]] = []
    out = Paths.scratch / f"{region_id}-{schedule}-all.json"
    for rec in reproduced(region_id, schedule):
        w = Window(region_id, rec["issue_time"][:10], schedule)
        assert math.isclose(w.exact, rec["calculated"]["log_likelihood"], rel_tol=1e-9)
        got = chain(w, CHAIN_BATCHES, 4242 + len(rows))["chain"]
        m = got.mean(0)
        g = [float(w.gap(r[w.hit], r.sum())) for r in got.reshape(8, -1, len(m)).mean(1)]
        se = got.std(0, ddof=1) / math.sqrt(CHAIN_BATCHES)
        z = ((m - w.triggered)[se > 0]) / se[se > 0]
        rows.append(
            {
                "issue": w.day,
                "targets": int(w.n_cell.sum()),
                "published_minus_calculated": rec["published"]["log_likelihood"]
                - rec["calculated"]["log_likelihood"],
                "chain_minus_calculated": float(w.gap(m[w.hit], m.sum())),
                "chain_se": float(np.std(g, ddof=1) / math.sqrt(8)),
                "chain_total_over_calculated": float(m.sum() / w.triggered.sum()),
                "mean_square_z": float(np.mean(z**2)),
                "max_abs_z": float(np.abs(z).max()),
            }
        )
        print(rows[-1], flush=True)
    out.write_text(json.dumps(rows), encoding="utf-8")


def replicates(region_id: str) -> None:
    """D over fresh runs of the published size, a different stream in every window."""
    recs = reproduced(region_id, "baseline")
    gaps = np.zeros((len(recs), REPLICATES))
    for i, rec in enumerate(recs):
        w = Window(region_id, rec["issue_time"][:10])
        got = batch(w, REPLICATES, 9_000_000 + i)
        gaps[i] = w.gap(got["cells"] / BLOCK, got["totals"] / BLOCK)
        print(w.day, gaps[i].mean(), np.median(gaps[i]), flush=True)
    np.savez(Paths.scratch / f"{region_id}-replicates.npz", gaps=gaps)


def challenger_file(region_id: str) -> dict[str, Any]:
    path = ROOT / "reports/challenger" / region_id / f"schedule-{region_id}-challengers.json"
    return json.loads(path.read_text(encoding="utf-8"))


def ensemble(region_id: str) -> None:
    """Put the calculated grid inside the ensemble as well as opposite it.

    The pool is ``log e = w log a + (1 - w) log g + log c`` with its total fixed at the weighted
    geometric mean of the parts' totals. At every target ``e``, ``a`` and ``g`` are published, and
    the new ``a`` is calculated, so only the normaliser ``c`` needs the gridded model's whole grid,
    which was not kept. By Hölder's inequality ``log c >= 0``: that is a floor needing nothing else.
    The estimate refits the gridded model as published and uses it for ``c`` alone. The published
    weights are kept, though they were fitted on a simulated ETAS component.
    """
    from rupture.models.challengers.gridded import GriddedChallenger, GriddedConfig
    from rupture.models.ensemble.loglinear import combine as pool
    from rupture.pipelines.ensemble_protocol import pooling_terms

    catalog, region = region_inputs(region_id)
    record = challenger_file(region_id)
    weight = record["ensemble_fit"]["parameters"]["w_etas"]
    fraction = record["ensemble_fit"]["parameters"]["floor_fraction"]
    by_day = {
        m: {w["issue_time"][:10]: w for w in record["models"][m]["windows"]}
        for m in ("ensemble-loglinear", "gridded-convlstm")
    }
    gridded = GriddedChallenger(GriddedConfig(**record["hyperparameters"]["frozen_config"]))
    fit = gridded.fit(catalog, region, datetime.fromisoformat(record["protocol"]["test_cutoff"]))
    same = fit.parameter_snapshot_hash == record["gridded_fit"]["parameter_snapshot_hash"]
    print(region_id, "gridded refit has the published hash:", same, flush=True)
    evaluator, rows = PyCSEPEvaluator(), []
    for rec in reproduced(region_id, "baseline"):
        day = rec["issue_time"][:10]
        w = Window(region_id, day)
        e, g = (by_day[m][day]["pooling"] for m in ("ensemble-loglinear", "gridded-convlstm"))
        old, new = rec["published"]["total"], rec["calculated"]["total"]
        assert math.isclose(e["benchmark_n_forecast"], old, rel_tol=1e-9)
        total = e["n_forecast"] * (new / old) ** weight
        row = {
            "issue": day,
            "targets": int(w.n_cell.sum()),
            "total_published": e["n_forecast"],
            "total_both_sides": total,
        }
        grid = gridded.forecast(
            catalog.before(w.window.issue_time), w.window.issue_time, audit.HORIZON
        )
        row["gridded_total_refit_over_published"] = grid.total_expected() / g["n_forecast"]
        if not row["targets"]:
            row |= {"floor": e["n_forecast"] - total, "estimate": e["n_forecast"] - total}
            rows.append(row)
            continue
        size = w.grid.counts().size
        published, a, b = (
            np.array(v) for v in (e["log_rates"], e["benchmark_log_rates"], g["log_rates"])
        )
        calculated = np.array(
            pooling_terms(evaluator, w.grid, w.grid, w.target)["benchmark_log_rates"]
        )
        # same order of targets in both: no simulated rate is below the background it contains
        background = w.grid.model_copy(
            update={
                "expected_counts": tuple(
                    tuple(float(v) for v in r)
                    for r in w.grid.counts()
                    * (w.background / (w.background + w.triggered))[:, None]
                )
            }
        )
        base = np.array(
            pooling_terms(evaluator, background, background, w.target)["benchmark_log_rates"]
        )
        assert np.all(a >= base - 1e-9)
        floor = lambda x, n: np.maximum(x, math.log(fraction * n / size))
        log_c = published - weight * floor(a, old) - (1 - weight) * floor(b, g["n_forecast"])
        assert np.ptp(log_c) < 1e-6, "the published pool is not the formula"
        refit = np.array(pooling_terms(evaluator, grid, grid, w.target)["benchmark_log_rates"])
        pooled = pool([w.grid, grid], [weight, 1 - weight], floor_fraction=fraction)
        cell = np.unravel_index(int(np.argmax(w.grid.counts())), pooled.shape)
        c_new = (
            math.log(pooled[cell])
            - weight * math.log(w.grid.counts()[cell])
            - (1 - weight) * math.log(grid.counts()[cell])
        )
        change = weight * (floor(calculated, new) - floor(a, old))
        row |= {
            "log_c_published": float(log_c.mean()),
            "log_c_both_sides_estimate": float(c_new),
            "gridded_log_rate_refit_minus_published_max_abs": float(np.abs(refit - b).max()),
            "floor": float((change - log_c).sum() - (total - e["n_forecast"])),
            "estimate": float((change - log_c + c_new).sum() - (total - e["n_forecast"])),
        }
        rows.append(row)
        print(row, flush=True)
    (Paths.scratch / f"{region_id}-ensemble.json").write_text(
        json.dumps({"gridded_refit_has_published_hash": same, "w_etas": weight, "windows": rows}),
        encoding="utf-8",
    )


def ensemble_check(region_id: str) -> None:
    """Rebuild the published ensemble in the two busiest windows, published ETAS draws included.

    It shows how far the normaliser from the gridded refit is from the published one, whose exact
    value the published rates give.
    """
    from rupture.models.challengers.gridded import GriddedChallenger, GriddedConfig
    from rupture.models.ensemble.loglinear import combine as pool

    catalog, region = region_inputs(region_id)
    record = challenger_file(region_id)
    weight = record["ensemble_fit"]["parameters"]["w_etas"]
    gridded = GriddedChallenger(GriddedConfig(**record["hyperparameters"]["frozen_config"]))
    gridded.fit(catalog, region, datetime.fromisoformat(record["protocol"]["test_cutoff"]))
    known = json.loads((Paths.scratch / f"{region_id}-ensemble.json").read_text())["windows"]
    rows = []
    for row in sorted(known, key=lambda r: -r["targets"])[:2]:
        w = Window(region_id, row["issue"])
        issue, plan = w.window.issue_time, audit.baseline_schedule(ROOT, region_id)
        simulated = w.model.forecast(
            w.history, issue, audit.HORIZON, n_simulations=plan.n_simulations, seed=plan.seed
        )
        assert math.isclose(simulated.total_expected(), w.window.total, rel_tol=1e-9)
        grid = gridded.forecast(catalog.before(issue), issue, audit.HORIZON)
        pooled = pool([simulated, grid], [weight, 1 - weight])
        k = np.unravel_index(int(np.argmax(simulated.counts())), pooled.shape)
        log_c = math.log(pooled[k]) - weight * math.log(simulated.counts()[k])
        log_c -= (1 - weight) * math.log(grid.counts()[k])
        rows.append(
            {
                "issue": w.day,
                "targets": row["targets"],
                "log_c_from_published_rates": row["log_c_published"],
                "log_c_from_gridded_refit": log_c,
            }
        )
        print(rows[-1], flush=True)
    (Paths.scratch / f"{region_id}-ensemble-check.json").write_text(json.dumps(rows))


def _groups(cells: np.ndarray, totals: np.ndarray, size: int) -> tuple[np.ndarray, np.ndarray]:
    """Means over disjoint groups of ``size`` blocks."""
    k = len(totals) // size
    return (
        cells[: k * size].reshape(k, size, -1).mean(1) / BLOCK,
        totals[: k * size].reshape(k, size).mean(1) / BLOCK,
    )


def _table(w, cells: np.ndarray, totals: np.ndarray, gap) -> list[dict]:
    rows, size = [], 1
    while size <= len(totals):
        rate, total = _groups(cells, totals, size)
        g = gap(rate, total)
        ratio = rate / w["triggered"][w["hit"]]
        rows.append(
            {
                "continuations": size * BLOCK,
                "replicates": len(g),
                "score_minus_calculated_mean": float(g.mean()),
                "se": float(g.std(ddof=1) / math.sqrt(len(g))) if len(g) > 1 else None,
                "q05": float(np.quantile(g, 0.05)),
                "median": float(np.median(g)),
                "q95": float(np.quantile(g, 0.95)),
                "max": float(g.max()),
                "share_of_replicates_above_calculated": float((g > 0).mean()),
                "triggered_total_mean_over_calculated": float(total.mean() / w["triggered"].sum()),
                "triggered_total_median_over_calculated": float(
                    np.median(total) / w["triggered"].sum()
                ),
                "target_cell_ratio_median": float(np.median(ratio)),
                "target_cell_abs_log_ratio_event_weighted": (
                    float(
                        (np.abs(np.log(ratio)) @ w["n_cell"][w["hit"]]).mean() / w["n_cell"].sum()
                    )
                    if ratio.min() > 0
                    else None
                ),
                "targets_in_cells_with_no_simulated_event_mean": float(
                    ((rate == 0) @ w["n_cell"][w["hit"]]).mean()
                ),
            }
        )
        size *= 2 if size >= 4 or len(totals) < 4096 else 4
    return rows


def studied_windows(region_id: str) -> dict[str, Any]:
    result = result_of(region_id)
    challengers = challenger_file(region_id)
    region = region_inputs(region_id)[1]
    edges = np.asarray(region.magnitude_bin_edges())
    out: dict[str, Any] = {}
    rng = np.random.default_rng(5)
    for day in STUDIED[region_id]:
        w = dict(np.load(Paths.scratch / f"{region_id}-{day}-window.npz"))
        hit, n = w["hit"], w["n_cell"][w["hit"]]
        bg, tr = w["background"][hit], w["triggered"][hit]

        def gap(rate, total, bg=bg, tr=tr, n=n, w=w):
            return np.log((bg + rate) / (bg + tr)) @ n - w["share"] * (total - w["triggered"].sum())

        rec = next(x for x in result["windows"]["baseline"] if x["issue_time"][:10] == day)
        c = rec["calculated"]["log_likelihood"]
        seeds = np.array(rec["reseeded_log_likelihoods"]) - c
        item: dict = {
            "targets": int(n.sum()),
            "target_cells": len(hit),
            "calculated_score_rebuilt_here": float(w["exact"]),
            "calculated_score_recorded": c,
            "published_minus_calculated": rec["published"]["log_likelihood"] - c,
            "audit_20_seeds_minus_calculated": {
                "mean": float(seeds.mean()),
                "min": float(seeds.min()),
                "max": float(seeds.max()),
            },
        }
        b = [np.load(f) for f in sorted(Paths.scratch.glob(f"{region_id}-{day}-batch-*.npz"))]
        cells, totals = (np.concatenate([x[k] for x in b]) for k in ("cells", "totals"))
        item["batched_simulator"] = _table(w, cells, totals, gap)
        g1 = gap(*_groups(cells, totals, 1))
        lam = tr * BLOCK
        flat = gap(rng.poisson(lam, (4000, len(hit))) / BLOCK, w["triggered"].sum())
        item["gap_at_1000_if_cell_counts_were_independent_poisson"] = float(flat.mean())
        pk = [np.load(f) for f in sorted(Paths.scratch.glob(f"{region_id}-{day}-package-*.npz"))]
        if pk:
            pc, pt = (np.concatenate([x[k] for x in pk]) for k in ("cells", "totals"))
            item["pinned_package"] = _table(w, pc, pt, gap)
            pg = gap(*_groups(pc, pt, 1))
            item["package_against_batched_at_1000"] = {
                "ks_p_score": float(ks_2samp(pg, g1, method="asymp").pvalue),
                "ks_p_total": float(ks_2samp(pt, totals, method="asymp").pvalue),
                "score_quantiles_10_25_50_75_90": {
                    "package": np.quantile(pg, [0.1, 0.25, 0.5, 0.75, 0.9]).round(1).tolist(),
                    "batched": np.quantile(g1, [0.1, 0.25, 0.5, 0.75, 0.9]).round(1).tolist(),
                },
                "total_quantiles_10_25_50_75_90": {
                    "package": np.quantile(pt, [0.1, 0.25, 0.5, 0.75, 0.9]).tolist(),
                    "batched": np.quantile(totals, [0.1, 0.25, 0.5, 0.75, 0.9]).tolist(),
                },
            }
        item["audit_seeds_against_batched_at_1000_ks_p"] = float(
            ks_2samp(seeds, g1, method="asymp").pvalue
        )
        ch = np.load(Paths.scratch / f"{region_id}-{day}-chain-1.npz")
        m = ch["chain"].mean(0)
        se = ch["chain"].std(0, ddof=1) / math.sqrt(len(ch["chain"]))
        z = (m - w["triggered"]) / se
        half = np.array([gap(r[hit], r.sum()) for r in ch["chain"].reshape(20, -1, len(m)).mean(1)])
        item["chain_estimator"] = {
            "lines_of_descent": len(ch["chain"]) * 250_000,
            "score_minus_calculated": float(gap(m[hit], m.sum())),
            "se_from_20_groups": float(half.std(ddof=1) / math.sqrt(20)),
            "total_over_calculated": float(m.sum() / w["triggered"].sum()),
            "cells": len(m),
            "mean_square_z_all_cells": float((z**2).mean()),
            "max_abs_z_all_cells": float(np.abs(z).max()),
            "target_cells_largest_abs_relative_difference": float(np.abs(m[hit] / tr - 1).max()),
            "target_cells_mean_relative_se": float((se[hit] / tr).mean()),
        }
        hd = np.load(Paths.scratch / f"{region_id}-{day}-hand-1.npz")
        rate_all = cells.mean(0) / BLOCK
        item["cells_by_hand"] = [
            {
                "targets": int(n[k]),
                "background_rate": float(bg[k]),
                "first_generation_hand_quadrature": float(hd["first_generation"][i]),
                "first_generation_chain": float(ch["first"].mean(0)[hit[k]]),
                "triggered_calculated": float(tr[k]),
                "triggered_chain": float(m[hit[k]]),
                "chain_se": float(se[hit[k]]),
                "triggered_batched_all": float(rate_all[k]),
                "expected_triggered_events_in_1000_continuations": float(1000 * tr[k]),
            }
            for i, k in enumerate(hd["cells"].astype(int))
        ]
        empty = np.array([(rate == 0) for rate in _groups(cells, totals, 1)[0][:4000]])
        part = -(np.log((bg + _groups(cells, totals, 1)[0][:4000]) / (bg + tr)) * n)
        item["at_1000_nats_from_cells_with_no_simulated_event_mean"] = float(
            (part * empty).sum(1).mean()
        )
        item["at_1000_nats_all_cells_mean"] = float(part.sum(1).mean())
        item["calculated_triggered_share_of_target_cell_rate_event_weighted"] = float(
            (tr / (tr + bg)) @ n / n.sum()
        )
        item["expected_triggered_events_per_target_cell_in_1000_quantiles_0_25_50_75_100"] = (
            np.quantile(lam, [0, 0.25, 0.5, 0.75, 1]).tolist()
        )
        # the published forecast itself: its stored rates at the targets, not a rebuilt grid
        pw = next(
            x
            for x in challengers["models"]["gridded-convlstm"]["windows"]
            if x["issue_time"][:10] == day
        )
        stored = np.sort(np.array(pw["pooling"]["benchmark_log_rates"]))
        cut = datetime.fromisoformat(rec["issue_time"]).replace(month=1, day=1)
        fit = audit._fit_at(work_of(region_id), region_id, cut)
        beta = fit.parameters["beta"]
        widths = np.exp(-beta * (edges - edges[0])) * (
            1 - np.exp(-beta * region.magnitude_bin_width)
        )
        widths[-1] = math.exp(-beta * (edges[-1] - edges[0]))
        grid = np.log(np.outer(bg, w["share"] * widths))
        near = np.abs(stored[:, None, None] - grid[None]).min(axis=(1, 2))
        item["published_forecast_stored_rates"] = {
            "targets": len(stored),
            "targets_whose_stored_rate_is_the_background_alone": int((near < 1e-9).sum()),
            "score_from_stored_rates_plus_total_check": float(
                stored.sum() - rec["published"]["total"] - rec["published"]["log_likelihood"]
            ),
        }
        pa = np.load(Paths.scratch / f"{region_id}-{day}-parts-1.npz")
        item["calculated_score_built_up"] = {
            k: {"score_minus_calculated": float(pa[k][0]), "triggered_total": float(pa[k][1])}
            for k in pa.files
        }
        cp = Paths.scratch / f"{region_id}-{day}-capped-1.npz"
        if cp.exists():
            item["magnitudes_capped_batched_against_calculated"] = {
                k: float(v) for k, v in np.load(cp).items()
            }
        lam = np.array(
            [math.lgamma(v + 1) for v in np.unique(stored.round(9), return_counts=True)[1]]
        )
        item["published_forecast_stored_rates"]["log_factorials_of_repeated_rates"] = float(
            lam.sum()
        )
        out[day] = item
    return out


def every_window(region_id: str, schedule: str) -> dict[str, Any]:
    rows = json.loads((Paths.scratch / f"{region_id}-{schedule}-all.json").read_text())
    events = sum(r["targets"] for r in rows)

    def pooled(keep: Callable[[dict[str, Any]], bool]) -> dict[str, float]:
        some = [r for r in rows if keep(r)]
        n = sum(r["targets"] for r in some)
        old = sum(r["published_minus_calculated"] for r in some)
        return {
            "D_calculated_minus_published": -old / n,
            "D_chain_minus_published": (sum(r["chain_minus_calculated"] for r in some) - old) / n,
            "se_of_the_difference": math.sqrt(sum(r["chain_se"] ** 2 for r in some)) / n,
        }

    busiest = max(rows, key=lambda r: r["targets"])["issue"]
    return {
        "lines_of_descent_per_window": CHAIN_BATCHES * LINES,
        "target_events": events,
        **pooled(lambda r: True),
        "busiest_window": busiest,
        "without_busiest_window": pooled(lambda r: r["issue"] != busiest),
        "windows": rows,
    }


def replicate_summary(region_id: str) -> dict[str, Any]:
    """Where the published D sits among runs of the same size."""
    gaps = np.load(Paths.scratch / f"{region_id}-replicates.npz")["gaps"]
    recs = reproduced(region_id, "baseline")
    n = np.array([r["calculated"]["n_targets"] for r in recs])
    published = sum(
        r["calculated"]["log_likelihood"] - r["published"]["log_likelihood"] for r in recs
    )
    out: dict[str, Any] = {
        "replicates": gaps.shape[1],
        "continuations": BLOCK,
        "note": "independent streams per window; the published run used one seed for all windows",
    }
    for name, keep in (
        ("all", n >= 0),
        ("without_busiest_window", np.arange(len(n)) != n.argmax()),
    ):
        d = -gaps[keep].sum(0) / n[keep].sum()
        mine = (
            published
            if name == "all"
            else published
            - (
                recs[n.argmax()]["calculated"]["log_likelihood"]
                - recs[n.argmax()]["published"]["log_likelihood"]
            )
        ) / n[keep].sum()
        out[name] = {
            "D_published": mine,
            "D_mean": float(d.mean()),
            "D_median": float(np.median(d)),
            "D_q05": float(np.quantile(d, 0.05)),
            "D_q95": float(np.quantile(d, 0.95)),
            "share_of_runs_with_D_at_most_the_published": float((d <= mine).mean()),
            "share_of_runs_with_abs_D_below_0.05": float((np.abs(d) < 0.05).mean()),
            "share_of_runs_with_D_at_least_0.05": float((d >= 0.05).mean()),
            "share_of_runs_with_D_at_most_minus_0.05": float((d <= -0.05).mean()),
        }
    return out


def challenger_gains(region_id: str) -> dict[str, Any]:
    """Gain per target event over each version of the ETAS benchmark, from committed files."""
    own = audit.challenger_log_likelihoods(ROOT, region_id)
    both = json.loads((Paths.scratch / f"{region_id}-ensemble.json").read_text())
    extra = {r["issue"]: r for r in both["windows"]}
    out: dict[str, Any] = {}
    for model, scores in own.items():
        schedule = audit.BENCHMARK_OF[model]
        recs = reproduced(region_id, schedule)
        busiest = max(recs, key=lambda r: r["calculated"]["n_targets"])
        out[model] = {"schedule": schedule, "busiest_window": busiest["issue_time"][:10]}
        for name, some in (
            ("all", recs),
            ("without_busiest_window", [r for r in recs if r is not busiest]),
        ):
            n = sum(r["calculated"]["n_targets"] for r in some)
            mine = sum(scores[datetime.fromisoformat(r["issue_time"])] for r in some)
            against = {
                k: (mine - sum(r[k]["log_likelihood"] for r in some)) / n
                for k in ("published", "calculated")
            }
            seeds = (mine - np.array([r["reseeded_log_likelihoods"] for r in some]).sum(0)) / n
            row = {
                "target_events": n,
                "against_published": against["published"],
                "against_calculated": against["calculated"],
                "against_20_seeds_min": float(seeds.min()),
                "against_20_seeds_mean": float(seeds.mean()),
                "against_20_seeds_max": float(seeds.max()),
                "of_20_seeds_positive": int((seeds > 0).sum()),
            }
            if model == "ensemble-loglinear":
                for kind in ("floor", "estimate"):
                    more = sum(extra[r["issue_time"][:10]][kind] for r in some)
                    row[f"both_sides_calculated_{kind}"] = against["calculated"] + more / n
            out[model][name] = row
    both["normaliser_check"] = json.loads(
        (Paths.scratch / f"{region_id}-ensemble-check.json").read_text()
    )
    both["assumes"] = (
        "The published weights are kept, although they were fitted on a simulated ETAS component. "
        "Published ETAS and gridded rates at the targets are used as they are. 'floor' takes the "
        "new normaliser at its least possible value, 1. 'estimate' takes it from a refit of the "
        "gridded model, exact only where gridded_refit_has_published_hash is true; Turkiye's "
        "refit lacks the fault layer, whose source file is not in git."
    )
    return {"gains": out, "ensemble_both_sides": both}


def combine() -> None:
    out: dict[str, Any] = {
        "status": "POST HOC and UNREGISTERED. Outside the registered audit; decides nothing in it.",
        "note": "Simulated counts are SYNTHETIC. The same fitted ETAS model in every arm; no skill claim.",
        "script": "reports/simulation-noise/convergence-check.py",
        "no_magnitude_cap": True,
        "regions": {},
    }
    for region_id in STUDIED:
        out["regions"][region_id] = {
            "windows": studied_windows(region_id),
            "chain_estimator_in_all_reproduced_windows": {
                s: every_window(region_id, s) for s in ("baseline", "matched")
            },
            "D_over_fresh_runs_of_the_published_size": replicate_summary(region_id),
            "challengers": challenger_gains(region_id),
        }
    OUTPUT.write_text(json.dumps(out, indent=1, allow_nan=False) + "\n", encoding="utf-8")


def one_window(region_id: str, day: str, stage: str, size: int, seed: int) -> None:
    started = time.time()
    w = Window(region_id, day)
    out = {
        "batch": lambda: batch(w, size, 20261226 + seed),
        "package": lambda: package(w, size, 1000 * seed),
        "chain": lambda: chain(w, size, 77 + seed),
        "hand": lambda: hand(w),
        "parts": lambda: parts(w),
        "capped": lambda: capped(w, size, 555 + seed),
    }[stage]()
    name = f"{region_id}-{day}"
    np.savez(
        Paths.scratch / f"{name}-window.npz",
        triggered=w.triggered,
        background=w.background,
        n_cell=w.n_cell,
        hit=w.hit,
        share=w.share,
        exact=w.exact,
    )
    np.savez(
        Paths.scratch / f"{name}-{stage}-{seed}.npz", **{k: np.asarray(v) for k, v in out.items()}
    )
    print(name, stage, size, seed, f"{time.time() - started:.0f} s", flush=True)


def everything() -> None:
    for region_id, day, stage, size, seed in PLAN:
        if not (Paths.scratch / f"{region_id}-{day}-{stage}-{seed}.npz").exists():
            one_window(region_id, day, stage, size, seed)
    for region_id in STUDIED:
        for schedule in ("baseline", "matched"):
            if not (Paths.scratch / f"{region_id}-{schedule}-all.json").exists():
                all_windows(region_id, schedule)
        if not (Paths.scratch / f"{region_id}-replicates.npz").exists():
            replicates(region_id)
        if not (Paths.scratch / f"{region_id}-ensemble.json").exists():
            ensemble(region_id)
        if not (Paths.scratch / f"{region_id}-ensemble-check.json").exists():
            ensemble_check(region_id)


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    cli.add_argument("--catalogs", type=Path, required=True, help="folder of the two catalogues")
    cli.add_argument("--scratch", type=Path, required=True, help="folder for intermediate arrays")
    todo = cli.add_subparsers(dest="todo", required=True)
    todo.add_parser("all")
    todo.add_parser("combine")
    one = todo.add_parser("window")
    one.add_argument("region", choices=STUDIED)
    one.add_argument("day")
    one.add_argument("stage", choices=("batch", "package", "chain", "hand", "parts", "capped"))
    one.add_argument("size", type=int)
    one.add_argument("seed", type=int)
    several = todo.add_parser("windows")
    several.add_argument("region", choices=STUDIED)
    several.add_argument("schedule", choices=("baseline", "matched"))
    for name in ("replicates", "ensemble", "ensemble-check"):
        todo.add_parser(name).add_argument("region", choices=STUDIED)
    args = cli.parse_args()
    Paths.catalogs, Paths.scratch = args.catalogs, args.scratch
    Paths.scratch.mkdir(parents=True, exist_ok=True)
    if args.todo == "all":
        everything()
    elif args.todo == "combine":
        combine()
    elif args.todo == "window":
        one_window(args.region, args.day, args.stage, args.size, args.seed)
    elif args.todo == "windows":
        all_windows(args.region, args.schedule)
    elif args.todo == "replicates":
        replicates(args.region)
    elif args.todo == "ensemble":
        ensemble(args.region)
    else:
        ensemble_check(args.region)


if __name__ == "__main__":
    main()
