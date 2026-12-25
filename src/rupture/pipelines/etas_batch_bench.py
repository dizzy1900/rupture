"""Time and peak memory of the batched ETAS simulator (ADR-0083, proposed). Counts are SYNTHETIC.

``prepare`` builds the inputs and saves them; ``time`` loads one and measures it in a process that
has loaded neither the ``etas`` package nor a catalogue, so its peak memory is the simulator's::

    python -m rupture.pipelines.etas_batch_bench prepare turkiye-quiet --root TREE --inputs DIR
    python -m rupture.pipelines.etas_batch_bench time turkiye-quiet --inputs DIR --out DIR \\
        --catalogs 10000 --days 1 [--events]

The real cases use the rebuilt plain-ETAS fits, frozen at 2022-01-01, with a **declared** maximum
magnitude of 8.5. That is a setting of this measurement: regional values are ADR-0080's to decide.
The quiet date is the fit cutoff. The other is one hour after the region's largest later event.

Two loads are synthetic. ``ordinary-day`` has the size of a low-threshold California catalogue:
90,000 sources and between five and six events per one-day catalogue. ``large-sequence`` is made
to produce more than ten million events in one batch.

Thresholds, declared before the first run that counts (``LIMITS``): seconds are the median wall
time of five repeats in one process; memory is the process's peak resident size.
"""

from __future__ import annotations

import argparse
import json
import os
import pickle
import platform
import resource
import statistics
import sys
import time
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np

from rupture.adapters.forecasting import etas_batch as sim

M_MAX = 8.5
SEED = 2026122401
REPEATS = 5
CASES: dict[str, tuple[str, datetime]] = {
    "turkiye-quiet": ("turkiye-eaf", datetime(2022, 1, 1, tzinfo=UTC)),
    # M 7.78 at 2023-02-06T01:17:35Z
    "turkiye-active": ("turkiye-eaf", datetime(2023, 2, 6, 2, 17, 36, tzinfo=UTC)),
    "nepal-quiet": ("nepal-himalaya", datetime(2022, 1, 1, tzinfo=UTC)),
    # M 7.08 at 2025-01-07T01:05:19Z, across the border in Tibet and inside the region
    "nepal-active": ("nepal-himalaya", datetime(2025, 1, 7, 2, 5, 20, tzinfo=UTC)),
}
SYNTHETIC = ("ordinary-day", "large-sequence")
# (case or "*", catalogues, days, events kept) -> (seconds, bytes, seconds per event)
LIMITS: dict[tuple[str, int, float, bool], tuple[float | None, float, float | None]] = {
    # The forecaster design's stage S5 allows 0.5 s per issue day; half of it is asked for here.
    ("ordinary-day", 10_000, 1.0, False): (0.25, 1e9, None),
    ("ordinary-day", 100_000, 1.0, True): (5.0, 2e9, None),
    ("large-sequence", 10_000, 30.0, False): (None, 1.5e9, 2e-6),
    # The real cases: S5's own limit for one-day forecasts of 10,000, the same per catalogue for
    # 100,000, and no time limit that anyone has asked for at thirty days.
    ("*", 10_000, 1.0, False): (0.5, 1e9, None),
    ("*", 10_000, 30.0, False): (None, 1e9, None),
    ("*", 100_000, 1.0, False): (5.0, 1e9, None),
    ("*", 100_000, 1.0, True): (5.0, 2e9, None),
}


def _real(name: str, root: Path) -> sim.ContinuationProblem:
    from rupture.adapters.forecasting.etas_mizrahi import MizrahiETAS, load_fit  # noqa: PLC0415
    from rupture.adapters.forecasting.grid import build_lattice  # noqa: PLC0415
    from rupture.pipelines.io import load_catalog, load_region  # noqa: PLC0415

    region_id, issue = CASES[name]
    region = load_region(root / "data/regions" / region_id / "region.json")
    fit = load_fit(root / "baselines", region_id)
    model = MizrahiETAS()
    model.load_fit(fit, region)
    if issue < fit.fit_cutoff:
        msg = "the issue time precedes the fit cutoff"
        raise ValueError(msg)
    catalog = load_catalog(root / "data/catalogs" / region_id)
    history = MizrahiETAS.training_slice(catalog, region, issue, fit.mc)
    state = model.issuance_state(history, issue)
    return sim.ContinuationProblem.from_issuance(
        state, region, build_lattice(region), issue, timedelta(days=1), m_max=M_MAX
    )


def _synthetic(name: str) -> sim.ContinuationProblem:
    from rupture.pipelines import etas_batch_check as checks  # noqa: PLC0415

    if name == "large-sequence":
        problem = checks._active()
        weight = problem.sources.weight * 6.0
        return replace(problem, sources=replace(problem.sources, weight=weight))
    law = sim.EtasLaw.from_parameters(
        # The shape of this repository's published California fit (docs/ETAS_BASELINE.md).
        {
            "log10_mu": -6.46,
            "log10_k0": -2.411,
            "a": 1.8227,
            "log10_c": -2.808,
            "omega": -0.048,
            "log10_tau": 3.73,
            "log10_d": -0.453,
            "gamma": 1.504,
            "rho": 0.642,
            "beta": 2.137,
        },
        m_ref=2.7,
        delta_m=0.1,
        m_max=M_MAX,
    )
    box = ((-124.0, 32.0), (-114.0, 32.0), (-114.0, 42.0), (-124.0, 42.0))
    src = checks._history(law, 90_000, (0.05, 14_000.0), (32, 42, -124, -114))
    rng = np.random.default_rng(checks.SOURCE_SEED)
    # Roughly stationary: ages uniform over forty years, not log-uniform as in the checks.
    src = replace(src, age_days=rng.uniform(0.0, 14_600.0, len(src)) + 1e-6)
    problem = checks._problem(law, src, 1.0, box)
    problem = replace(problem, magnitude_edges=tuple(round(2.65 + 0.1 * i, 6) for i in range(64)))
    # Weight the sources and scale the background so that a catalogue holds about 5.6 events.
    direct = 5.6 * (1.0 - law.branching_in_window(1.0))
    weight = src.weight * 0.6 * direct / float(problem.first_generation_means().sum())
    return replace(
        problem,
        sources=replace(src, weight=weight),
        law=replace(law, mu=law.mu * 0.4 * direct / problem.background_mean),
    )


def _peak_bytes() -> float:
    peak = float(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    return peak if platform.system() == "Darwin" else peak * 1024.0


def measure(name: str, inputs: Path, catalogs: int, days: float, events: bool) -> dict[str, Any]:
    shape = (catalogs, days, events)
    limits = LIMITS.get((name, *shape)) or (LIMITS.get(("*", *shape)) if name in CASES else None)
    if limits is None:
        msg = f"no limit is declared for {name} at {catalogs} catalogues, {days:g} d"
        raise ValueError(msg)
    problem = pickle.loads((inputs / f"{name}.pkl").read_bytes())  # written by `prepare` above
    problem = replace(problem, horizon_days=days)
    base = _peak_bytes()
    load = os.getloadavg()[0]
    wall, cpu = [], []
    result = None
    for _ in range(REPEATS):
        result = None  # free the last sample first, so that peak memory is one run's
        w, c = time.perf_counter(), time.process_time()
        result = sim.simulate_continuations(
            problem, n_catalogs=catalogs, seed=SEED, max_events_per_catalog=None, keep_events=events
        )
        wall.append(time.perf_counter() - w)
        cpu.append(time.process_time() - c)
    peak = _peak_bytes()
    if result is None:  # pragma: no cover
        raise RuntimeError("nothing was measured")
    diagnostics = result.diagnostics()
    total = int(result.events.sum())
    seconds = statistics.median(wall)
    verdicts = {"peak_bytes": peak <= limits[1]}
    if limits[0] is not None:
        verdicts["seconds"] = seconds <= limits[0]
    if limits[2] is not None:
        verdicts["seconds_per_event"] = seconds / total <= limits[2]
    return {
        "label": "SYNTHETIC",
        "kind": "benchmark",
        "name": f"{name}, {catalogs} catalogues, {days:g} d, {'events' if events else 'counts'}",
        "issue_time": problem.issue_time.isoformat(),
        "sources": len(problem.sources),
        "m_max": M_MAX,
        "wall_seconds_median": seconds,
        "wall_seconds": wall,
        "cpu_seconds_median": statistics.median(cpu),
        "load_average_at_start": load,
        "peak_bytes": peak,
        "peak_bytes_before": base,
        "events": total,
        "microseconds_per_event": 1e6 * seconds / total if total else None,
        "mean_events": result.mean().value,
        "mean_standard_error": result.mean().standard_error,
        "share_empty": float(np.mean(result.events == 0)),
        "quantiles": {str(q): result.quantile(q).value for q in (0.5, 0.9, 0.99, 0.999)},
        "variance": float(result.events.var()),
        "diagnostics": {
            k: diagnostics[k]
            for k in (
                "branching_in_window",
                "mean_lower_bound",
                "mean_upper_bound",
                "largest_catalog",
                "share_in_largest_1_percent",
                "max_generation",
                "n_censored",
                "events_outside_lattice",
                "proposals",
                "proposals_kept",
            )
        },
        "limits": limits,
        "verdicts": verdicts,
        "passed": all(verdicts.values()),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0] if __doc__ else None)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("prepare", "time"):
        sub = commands.add_parser(command)
        sub.add_argument("name", choices=[*CASES, *SYNTHETIC])
        sub.add_argument("--inputs", type=Path, required=True)
        sub.add_argument("--root", type=Path, default=Path.cwd(), help="tree holding DVC data")
        sub.add_argument("--out", type=Path)
        sub.add_argument("--catalogs", type=int, default=10_000)
        sub.add_argument("--days", type=float, default=1.0)
        sub.add_argument("--events", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "prepare":
        problem = _synthetic(args.name) if args.name in SYNTHETIC else _real(args.name, args.root)
        args.inputs.mkdir(parents=True, exist_ok=True)
        (args.inputs / f"{args.name}.pkl").write_bytes(pickle.dumps(problem))
        return 0
    found = measure(args.name, args.inputs, args.catalogs, args.days, args.events)
    text = json.dumps(found, indent=2, sort_keys=True)
    if args.out is not None:
        args.out.mkdir(parents=True, exist_ok=True)
        kind = "events" if args.events else "counts"
        stem = f"bench-{args.name}-{args.catalogs}-{args.days:g}d-{kind}"
        (args.out / f"{stem}.json").write_text(text + "\n", encoding="utf-8")
    sys.stdout.write(text + "\n")
    return 0 if found["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
