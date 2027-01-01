"""Time and peak memory of the batched ETAS simulator (ADR-0083, proposed). Counts are SYNTHETIC.

``prepare`` builds the inputs and saves them; ``time`` loads one and measures it in a process that
has loaded neither the ``etas`` package nor a catalogue, so its peak memory is the simulator's::

    python -m rupture.pipelines.etas_batch_bench prepare turkiye-quiet --root TREE --inputs DIR
    python -m rupture.pipelines.etas_batch_bench time turkiye-quiet --inputs DIR --out DIR \\
        --catalogs 10000 --days 1 [--events]
    python -m rupture.pipelines.etas_batch_bench issue turkiye-quiet --root TREE --out DIR
    python -m rupture.pipelines.etas_batch_bench export turkiye-quiet --inputs DIR --out DIR \\
        --catalogs 100000 --days 1

``time`` covers ``simulate_continuations`` and nothing else. ``issue`` measures the steps before it,
from a fit and a catalogue on disk to a problem, and ``export`` the two routes to pyCSEP after it.
No limit was ever declared for those, so they are reported without a verdict.

The real cases use the rebuilt plain-ETAS fits, frozen at 2022-01-01, with a **declared** maximum
magnitude of 8.5. That is a setting of this measurement: when it was made the simulator could not
draw the taper ADR-0080 proposes. Since ADR-0100 it can; the benchmark still uses 8.5.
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


def _real(
    name: str, root: Path, seconds: dict[str, list[float]] | None = None
) -> sim.ContinuationProblem:
    """The problem of a real case; ``seconds`` collects the wall time of each step."""
    from rupture.adapters.forecasting.etas_mizrahi import MizrahiETAS, load_fit  # noqa: PLC0415
    from rupture.adapters.forecasting.grid import build_lattice  # noqa: PLC0415
    from rupture.pipelines.io import load_catalog, load_region  # noqa: PLC0415

    began = time.perf_counter()

    def lap(step: str) -> None:
        nonlocal began
        now = time.perf_counter()
        if seconds is not None:
            seconds.setdefault(step, []).append(now - began)
        began = now

    region_id, issue = CASES[name]
    region = load_region(root / "data/regions" / region_id / "region.json")
    fit = load_fit(root / "baselines", region_id)
    model = MizrahiETAS()
    model.load_fit(fit, region)
    if issue < fit.fit_cutoff:
        msg = "the issue time precedes the fit cutoff"
        raise ValueError(msg)
    catalog = load_catalog(root / "data/catalogs" / region_id)
    lap("load region, fit and catalogue")
    history = MizrahiETAS.training_slice(catalog, region, issue, fit.mc)
    lap("training_slice")
    state = model.issuance_state(history, issue)
    lap("issuance_state")
    lattice = build_lattice(region)
    lap("build_lattice")
    problem = sim.ContinuationProblem.from_issuance(
        state, region, lattice, issue, timedelta(days=1), m_max=M_MAX
    )
    lap("from_issuance")
    return problem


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


def measure_issue(name: str, root: Path) -> dict[str, Any]:
    """Wall time of every step from files on disk to a problem. No limit was declared."""
    load = os.getloadavg()[0]
    seconds: dict[str, list[float]] = {}
    for _ in range(REPEATS):
        problem = _real(name, root, seconds)
    return {
        "label": "SYNTHETIC",
        "kind": "surroundings",
        "name": f"{name}, before the simulation",
        "sources": len(problem.sources),
        "load_average_at_start": load,
        "wall_seconds": seconds,
        "wall_seconds_median": {k: statistics.median(v) for k, v in seconds.items()},
        "limits": None,
    }


def measure_export(
    name: str, inputs: Path, catalogs: int, days: float, scratch: Path
) -> dict[str, Any]:
    """Wall time of both routes to pyCSEP after a run with events. No limit was declared."""
    from rupture.adapters.forecasting.etas_batch_export import (  # noqa: PLC0415
        csep_catalogs,
        write_csep_ascii,
    )

    problem = pickle.loads((inputs / f"{name}.pkl").read_bytes())  # written by `prepare` above
    problem = replace(problem, horizon_days=days)
    result = sim.simulate_continuations(
        problem, n_catalogs=catalogs, seed=SEED, max_events_per_catalog=None, keep_events=True
    )
    next(csep_catalogs([result]))  # the import of pyCSEP is not the export's
    load = os.getloadavg()[0]
    scratch.mkdir(parents=True, exist_ok=True)
    path = scratch / f"export-{name}-{os.getpid()}.csv"
    ascii_seconds, memory_seconds, size = [], [], 0
    try:
        for _ in range(3):
            began = time.perf_counter()
            write_csep_ascii([result], path)
            ascii_seconds.append(time.perf_counter() - began)
            size = path.stat().st_size
            began = time.perf_counter()
            made = sum(1 for _ in csep_catalogs([result]))
            memory_seconds.append(time.perf_counter() - began)
            if made != catalogs:
                raise RuntimeError("a catalogue is missing from the export")
    finally:
        path.unlink(missing_ok=True)
    return {
        "label": "SYNTHETIC",
        "kind": "surroundings",
        "name": f"{name}, {catalogs} catalogues, {days:g} d, export",
        "events": int(result.events.sum()),
        "load_average_at_start": load,
        "write_csep_ascii_seconds": ascii_seconds,
        "write_csep_ascii_seconds_median": statistics.median(ascii_seconds),
        "file_bytes": size,
        "csep_catalogs_seconds": memory_seconds,
        "csep_catalogs_seconds_median": statistics.median(memory_seconds),
        "limits": None,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0] if __doc__ else None)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("prepare", "time", "issue", "export"):
        sub = commands.add_parser(command)
        sub.add_argument("name", choices=[*CASES] if command == "issue" else [*CASES, *SYNTHETIC])
        sub.add_argument("--inputs", type=Path, required=command != "issue")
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
    shape = f"{args.name}-{args.catalogs}-{args.days:g}d"
    if args.command == "issue":
        found, stem = measure_issue(args.name, args.root), f"bench-issue-{args.name}"
    elif args.command == "export":
        scratch = args.out or args.inputs
        found = measure_export(args.name, args.inputs, args.catalogs, args.days, scratch)
        stem = f"bench-export-{shape}"
    else:
        found = measure(args.name, args.inputs, args.catalogs, args.days, args.events)
        stem = f"bench-{shape}-{'events' if args.events else 'counts'}"
    text = json.dumps(found, indent=2, sort_keys=True)
    if args.out is not None:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / f"{stem}.json").write_text(text + "\n", encoding="utf-8")
    sys.stdout.write(text + "\n")
    return 0 if found.get("passed", True) else 1


if __name__ == "__main__":
    sys.exit(main())
