"""SYNTHETIC. How far apart two published forecasts are in WHERE they put events.

The plan for judging spatial comparisons (``experiments/_inference-calibration``) needs a size of
difference that nobody invented. This module takes pairs of parameter sets already published in
the repository, draws a synthetic history from one of them, calculates both forecasts of every
30-day window on that history (ADR-0077), rescales both to one total and measures the
Kullback-Leibler divergence of the cell probabilities: the mean gain, in nats per event, of the
right forecast over the other. It also counts the window's *visible clusters*: window roots
(background events, or direct offspring of events before the issue) that lead to at least one
target in the region.

It reads published fitted parameters and region polygons. It reads no earthquake row. The published
background maps are built from real rows and are not used: both forecasts place background events
uniformly over the polygon, as the fits assume, so nothing here speaks about a difference of maps.
Both forecasts see every simulated event with weight 1, so the short-lived ETAS-I source weights
(ADR-0073) are not in it either: what differs is the fitted parameters.

    uv run python -m rupture.pipelines.spatial_sizes run --pair nepal_etas_i --variant quiet
    uv run python -m rupture.pipelines.spatial_sizes collect
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from numpy.typing import NDArray
from shapely.geometry import Polygon

from rupture.adapters.forecasting.etas_batch import (
    ContinuationProblem,
    EtasLaw,
    EventTable,
    ObservedSources,
    simulate_continuations,
)
from rupture.adapters.forecasting.etas_expected import (
    BackgroundParents,
    Resolution,
    SourceTable,
    expected_triggered_counts,
)
from rupture.adapters.forecasting.grid import (
    Lattice,
    build_lattice,
    region_polygon,
    shape_coords_lat_lon,
)
from rupture.domain import Region

FloatArray = NDArray[np.float64]
IntArray = NDArray[np.int64]

EPOCH = datetime(2000, 1, 1, tzinfo=UTC)
BURN_IN_DAYS, WINDOW_DAYS, N_WINDOWS = 7305.0, 30.0, 55
PLANTED_GAP_DAYS = 0.05
DELTA_M = 0.1
M_MAX_CENTRE = 8.41
"""The upper edge is 8.46, the stand-in of the stage 2 file."""
COARSE = Resolution(nodes_per_efold=12, log_variance_step=0.5, talbot_nodes=12, strips_per_cell=8)
"""Moves an expected count by about 1 part in 10,000 here (checked against the default)."""

_WORK = "reports/simulation-noise/work"
_FITS = {
    "nepal_etas": f"{_WORK}/68bf746faaee/etas/nepal-himalaya/fits/20220101T000000Z/fit_result.json",
    "nepal_etas_i": (
        "experiments/_drafts/needs-expected-counts/etas-i-fits/nepal-himalaya.fit_result.json"
    ),
    "turkiye_2022": f"{_WORK}/913dfdf1a508/etas/turkiye-eaf/fits/20220101T000000Z/fit_result.json",
    "turkiye_2024": f"{_WORK}/913dfdf1a508/etas/turkiye-eaf/fits/20240101T000000Z/fit_result.json",
}
PAIRS: dict[str, tuple[str, str | None]] = {
    "nepal_etas_i": ("nepal_etas_i", "nepal_etas"),
    "turkiye_refit": ("turkiye_2024", "turkiye_2022"),
    "nepal_no_memory": ("nepal_etas", None),
    "turkiye_no_memory": ("turkiye_2022", None),
}
"""(right forecast, the other). ``None`` is the uniform background alone, which ignores history."""
VARIANTS = ("quiet", "aftershock_1h")
LOG_RATIO_EDGES: FloatArray = np.concatenate([[-np.inf], np.linspace(-6.0, 6.0, 121), [np.inf]])


@dataclass(frozen=True)
class Setting:
    """One region with one parameter set."""

    region: Region
    lattice: Lattice
    parameters: Mapping[str, float]
    m_ref: float
    area_km2: float

    @property
    def law(self) -> EtasLaw:
        return EtasLaw.from_parameters(
            self.parameters, m_ref=self.m_ref, delta_m=DELTA_M, m_max=M_MAX_CENTRE
        )

    @property
    def target_edge(self) -> float:
        return self.region.target_min_magnitude - DELTA_M / 2.0


def setting(repo_root: Path, fit: str) -> Setting:
    held = json.loads((repo_root / _FITS[fit]).read_text())
    path = repo_root / "data" / "regions" / held["region_id"] / "region.json"
    region = Region.model_validate_json(path.read_text())
    return Setting(
        region=region,
        lattice=build_lattice(region),
        parameters=held["parameters"],
        m_ref=float(held["mc"]),
        area_km2=float(held["diagnostics"]["area_km2"]),
    )


# ---------------------------------------------------------------- histories, with their lineage
@dataclass(frozen=True)
class Schedule:
    """Every event of one synthetic schedule in time order. ``parent`` is a row, or -1."""

    time: FloatArray
    latitude: FloatArray
    longitude: FloatArray
    magnitude: FloatArray
    parent: IntArray


def _simulate(
    where: Setting, sources: ObservedSources, begins: float, n: int, seed: int
) -> EventTable:
    law = where.law if len(sources) == 0 else replace(where.law, mu=0.0)
    result = simulate_continuations(
        ContinuationProblem(
            law=law,
            sources=sources,
            issue_time=EPOCH,
            horizon_days=BURN_IN_DAYS + N_WINDOWS * WINDOW_DAYS - begins,
            polygon_lat_lon=Polygon(shape_coords_lat_lon(where.region)),
            area_km2=where.area_km2,
            lattice=where.lattice,
            magnitude_edges=(where.target_edge,),
            magnitude_width=DELTA_M,
        ),
        n_catalogs=n,
        seed=seed,
        max_events_per_catalog=None,
        keep_events=True,
    )
    if result.table is None or result.n_censored or result.non_finite_coordinates:
        raise RuntimeError("the simulator dropped or lost an event")
    return result.table


def _columns(table: EventTable, catalog: int, begins: float, offset: int) -> list[NDArray[Any]]:
    """Columns of one catalogue. A first-generation child of an observed source gets parent -2."""
    rows = np.flatnonzero(table.catalog == catalog)
    ids = table.event_id[rows]
    order = np.argsort(ids)
    parent = np.full(rows.size, -1, dtype=np.int64)
    child = table.parent_event_id[rows] != 0
    place = np.searchsorted(ids[order], table.parent_event_id[rows][child])
    parent[child] = order[place] + offset
    parent[table.parent_source[rows] >= 0] = -2
    return [
        table.time_days[rows] + begins,
        table.latitude[rows],
        table.longitude[rows],
        table.magnitude[rows],
        parent,
    ]


def schedules(where: Setting, variant: str, n: int, seed: int) -> list[Schedule]:
    """``n`` schedules. ``aftershock_1h`` plants an event 3.2 above the target threshold."""
    none = np.zeros(0)
    base = _simulate(where, ObservedSources(none, none, none, none, none), 0.0, n, seed)
    extra: EventTable | None = None
    day = BURN_IN_DAYS - PLANTED_GAP_DAYS
    centre = region_polygon(where.region).centroid
    big = where.region.target_min_magnitude + 3.2
    if variant == "aftershock_1h":
        source = ObservedSources(
            np.array([1e-9]),
            np.array([centre.y]),
            np.array([centre.x]),
            np.array([big]),
            np.ones(1),
        )
        extra = _simulate(where, source, day + 1e-9, n, seed + 1)
    out = []
    for s in range(n):
        parts = [_columns(base, s, 0.0, 0)]
        if extra is not None:
            size = parts[0][0].size
            planted = [np.array([v]) for v in (day, centre.y, centre.x, big)]
            parts.append([*planted, np.array([-1])])
            more = _columns(extra, s, day + 1e-9, size + 1)
            more[4][more[4] == -2] = size
            parts.append(more)
        joined = [np.concatenate(c) for c in zip(*parts, strict=True)]
        order = np.argsort(joined[0], kind="stable")
        rank = np.empty(order.size, dtype=np.int64)
        rank[order] = np.arange(order.size)
        old = joined[4][order]
        parent = np.where(old >= 0, rank[np.maximum(old, 0)], -1)
        t, lat, lon, m = (c[order] for c in joined[:4])
        out.append(Schedule(t, lat, lon, m, parent))
    return out


def window_of(events: Schedule) -> IntArray:
    """Window of each event, from 0; negative before the first issue."""
    return np.floor((events.time - BURN_IN_DAYS) / WINDOW_DAYS).astype(np.int64)


def window_roots(events: Schedule) -> IntArray:
    """For each event, the row of its first ancestor in the same window (itself, if none)."""
    window = window_of(events)
    root = np.arange(events.time.size)
    for i, p in enumerate(events.parent.tolist()):
        if p >= 0 and window[p] == window[i]:
            root[i] = root[p]
    return root


def cluster_table(where: Setting, events: Schedule) -> tuple[IntArray, IntArray]:
    """Targets, and visible clusters, in the region for each window."""
    window = window_of(events)
    target = (
        (window >= 0)
        & (events.magnitude >= where.target_edge)
        & (where.lattice.cell_indices(events.longitude, events.latitude) >= 0)
    )
    counts = np.bincount(window[target], minlength=N_WINDOWS)
    roots = np.unique(window_roots(events)[target])
    return counts, np.bincount(window[roots], minlength=N_WINDOWS)


# ---------------------------------------------------------------- the two forecasts
def cell_rates(where: Setting, events: Schedule | None, w: int) -> FloatArray:
    """Expected events per cell in window ``w``: background, and every generation triggered.

    ``None`` is the forecast that ignores history. The magnitude law is common to a model's cells,
    so it drops out of a comparison of places.
    """
    law, n_cells = where.law, where.lattice.n_cells
    # Uniform in degrees, so every cell of equal size has the same share.
    flat = np.full(n_cells, law.mu * where.area_km2 * WINDOW_DAYS / n_cells)
    if events is None:
        return flat
    issue = BURN_IN_DAYS + WINDOW_DAYS * w
    past = events.time < issue
    table = SourceTable.from_columns(
        pd.Timestamp(EPOCH) + pd.to_timedelta(events.time[past], unit="D"),
        events.longitude[past],
        events.latitude[past],
        events.magnitude[past],
    )
    triggered = expected_triggered_counts(
        where.parameters,
        table,
        where.lattice,
        EPOCH + timedelta(days=issue),
        timedelta(days=WINDOW_DAYS),
        m_ref=where.m_ref,
        delta_m=DELTA_M,
        m_max=M_MAX_CENTRE,
        background=BackgroundParents(region_polygon(where.region), where.area_km2),
        resolution=COARSE,
        refine=False,
        rtol=None,
    ).triggered
    return np.asarray(flat + triggered)


def tie_divergence(p: FloatArray, r: FloatArray) -> float:
    """``KL(p, q)`` for the law ``q`` nearest to ``p`` under which the log ratio ``r`` has mean 0.

    ``q`` is ``p exp(-t r)`` normalised; ``-log`` of its normaliser is the divergence at the ``t``
    that maximises it.
    """
    lo, hi = 0.0, 1.0
    for _ in range(80):
        t = 0.5 * (lo + hi)
        tilt = p * np.exp(-t * r)
        lo, hi = (t, hi) if float(tilt @ r) > 0.0 else (lo, t)
    return float(-np.log((p * np.exp(-lo * r)).sum()))


def run(repo_root: Path, pair: str, variant: str, n: int, seed: int) -> dict[str, Any]:
    """Sizes over ``n`` schedules of one pair; cluster counts over 200."""
    right, other = PAIRS[pair]
    truth = setting(repo_root, right)
    rival = truth if other is None else setting(repo_root, other)
    began = time.process_time()
    drawn = schedules(truth, variant, 200, seed)
    tables = [cluster_table(truth, events) for events in drawn]
    windows = []
    hist = np.zeros(LOG_RATIO_EDGES.size - 1)
    moment = np.zeros_like(hist)
    law = truth.law
    share = float(1.0 + np.expm1(-law.beta * (truth.target_edge - law.m0)) / law.magnitude_norm)
    for s, events in enumerate(drawn[:n]):
        for w in range(N_WINDOWS):
            a = cell_rates(truth, events, w)
            b = cell_rates(rival, None if other is None else events, w)
            p, q = a / a.sum(), b / b.sum()
            r = np.log(p / q)
            mean = float(a.sum() * share)
            windows.append(
                {
                    "schedule": s,
                    "window": w + 1,
                    "expected_targets": mean,
                    "gain_per_event": float(p @ r),
                    "tie_divergence": tie_divergence(p, r),
                    "least_log_ratio": float(r.min()),
                    "log_total_ratio": float(np.log(a.sum() / b.sum())),
                }
            )
            slot = np.searchsorted(LOG_RATIO_EDGES, r, side="right") - 1
            np.add.at(hist, slot, mean * p)
            np.add.at(moment, slot, mean * p * r)
    kept = hist > 0
    return {
        "label": "SYNTHETIC",
        "pair": pair,
        "variant": variant,
        "right": right,
        "other": other or "uniform background only",
        "seed": seed,
        "schedules": n,
        "schedules_counted": len(drawn),
        "targets_per_window": np.mean([t[0] for t in tables], axis=0).tolist(),
        "visible_clusters_per_window": np.mean([t[1] for t in tables], axis=0).tolist(),
        "windows": windows,
        "log_ratio_under_right": {
            "value": (moment[kept] / hist[kept]).tolist(),
            "probability": (hist[kept] / hist.sum()).tolist(),
        },
        "cpu_seconds": time.process_time() - began,
    }


def summary(result: Mapping[str, Any]) -> dict[str, Any]:
    """The few numbers the plan quotes."""
    windows: Sequence[Mapping[str, float]] = result["windows"]
    weight = np.array([w["expected_targets"] for w in windows])
    gain = np.array([w["gain_per_event"] for w in windows])
    tie = np.array([w["tie_divergence"] for w in windows])
    which = np.array([w["window"] for w in windows], dtype=np.int64) - 1
    targets = np.array(result["targets_per_window"])
    clusters = np.array(result["visible_clusters_per_window"])
    per_target = clusters / np.maximum(targets, 1e-12)
    n = result["schedules"]
    return {
        "pair": result["pair"],
        "variant": result["variant"],
        "targets_in_55_windows": float(targets.sum()),
        "visible_clusters_in_55_windows": float(clusters.sum()),
        "gain_per_event_nats": float(weight @ gain / weight.sum()),
        "gain_per_event_median_window": float(np.median(gain)),
        "gain_summed_over_clusters_in_55_windows": float((weight * per_target[which]) @ gain / n),
        "divergence_from_nearest_tie_in_55_windows": float((weight * per_target[which]) @ tie / n),
        "median_abs_log_total_ratio": float(
            np.median([abs(w["log_total_ratio"]) for w in windows])
        ),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "collect"))
    parser.add_argument("--pair", choices=tuple(PAIRS))
    parser.add_argument("--variant", choices=VARIANTS)
    parser.add_argument("--schedules", type=int, default=6)
    parser.add_argument("--seed", type=int, default=20261231)
    parser.add_argument("--repo", type=Path, default=Path())
    parser.add_argument(
        "--out", type=Path, default=Path("reports/inference/spatial-comparison-sizes")
    )
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    if args.action == "run":
        result = run(args.repo, args.pair, args.variant, args.schedules, args.seed)
        path = args.out / f"{args.pair}-{args.variant}.json"
        path.write_text(json.dumps(result, indent=1) + "\n")
        sys.stdout.write(
            json.dumps(summary(result), indent=1) + f"\n{result['cpu_seconds']:.0f} s\n"
        )
        return 0
    rows = [summary(json.loads(p.read_text())) for p in sorted(args.out.glob("*-*.json"))]
    (args.out / "summary.json").write_text(
        json.dumps({"label": "SYNTHETIC", "rows": rows}, indent=1) + "\n"
    )
    sys.stdout.write(json.dumps(rows, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
