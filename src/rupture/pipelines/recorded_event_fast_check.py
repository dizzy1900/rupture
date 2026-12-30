"""Check the fast recorded-event pass against the exact one. Prints errors, never a score.

The limits below are gate S1's (docs/FORECASTER_DESIGN.md § 10) and, for the compensator, the one
docs/HANDOVER.md set. They were committed before the fast pass read a real row (ADR-0088)::

    python -m rupture.pipelines.recorded_event_fast_check --part reference --out a.json
    python -m rupture.pipelines.recorded_event_fast_check --combine a.json b.json --out all.json

``reference``
    E0 or E1 on SCEDC_20 before 1998 by both methods: the compensator at each level and in total,
    ``ln Lambda`` at every target, and ``ln Lambda`` at 1,000 random targets against a sum written
    here that shares no pass with the engine.
``refinement``
    The fast pass against itself with every quadrature order doubled and every spacing halved.
``leakage``
    SYNTHETIC: rows at or after 200 random instants deleted, altered or appended; bits compared.
``units``
    What an incomplete gamma function costs per pair, for a model that needs one per pair.

The parameters, law and curve are :mod:`.recorded_event_timing`'s: declared, not fitted.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from rupture.adapters.catalogs.earthquakenpp import DATASETS, LOCAL_DIR
from rupture.domain import Region
from rupture.domain.recorded_events import WORKFLOW_READ_END, BinnedMagnitudeLaw
from rupture.pipelines import recorded_event_timing as timing
from rupture.pipelines.recorded_event_checks import SMALL_BLOCKS, leakage_check
from rupture.pipelines.recorded_event_data import (
    RecordedRows,
    benchmark_region,
    load_before_cut,
    requires_cut,
    to_rows,
)
from rupture.pipelines.recorded_event_inputs import ScoringInputs, scoring_inputs
from rupture.scoring.recorded_event.geometry import haversine_km
from rupture.scoring.recorded_event.kernels import (
    kappa,
    omori_cdf,
    omori_density,
    spatial_density,
    spatial_scale,
)
from rupture.scoring.recorded_event.model import IntensityModel, source_selection
from rupture.scoring.recorded_event.score import (
    NS_PER_DAY,
    EngineOptions,
    ScoreTable,
    evaluate,
)

FloatArray = npt.NDArray[np.float64]

LOG_RATE_LIMIT = 1e-3
"""S1(c): largest error of ``ln Lambda`` on the random targets."""
COMPENSATOR_LIMIT = 1e-4
"""Nats per target: the compensator at each level, and in total, against the exact pass."""
REFINEMENT_LIMIT = 1e-4
"""S1(b): nats per event by which refining every rule may move the score."""
SPACE_INTEGRATED_LIMIT = 1e-3
"""S1(c)'s limit, put on the log rates of every target against the exact pass, the space-integrated
ones included. **Set after those errors had been seen** (1e-11), at a reviewer's request: it guards
later changes and is no evidence that the limit came first."""
RANDOM_TARGETS = 1000
SEED = 20261230
DATASET = "SCEDC_20"
FAST = EngineOptions(method="fast")
PARTS = ("reference", "refinement", "leakage", "units")


def _law(region: Region) -> BinnedMagnitudeLaw:
    return BinnedMagnitudeLaw.gutenberg_richter(
        beta=timing.BETA,
        m_ref=region.target_min_magnitude,
        delta_m=region.magnitude_bin_width,
        m_top=timing.M_TOP,
        first_bin_fraction=timing.FIRST_BIN_FRACTION,
    )


def brute_force_log_rate(
    model: IntensityModel, given: ScoringInputs, law: BinnedMagnitudeLaw, rows: npt.NDArray[Any]
) -> FloatArray:
    """``ln Lambda`` at catalogue ``rows``, one target at a time, from the kernels' definitions."""
    cat, p = given.catalogue, model.parameters
    chosen, omega = source_selection(
        model,
        bin_index=cat.bin_index,
        level=cat.level,
        recorded=cat.recorded_rows(),
        raw_curve=cat.raw_curve,
        law=law,
        detection=given.detection,
    )
    out = np.empty(rows.size, dtype=np.float64)
    for at, i in enumerate(rows):
        j = np.flatnonzero(chosen & (cat.time_ns < cat.time_ns[i]))
        distance = haversine_km(cat.lon[j], cat.lat[j], cat.lon[i], cat.lat[i])
        bins = cat.bin_index[j]
        terms = (
            omega[j]
            * kappa(p, bins, law.delta_m)
            * omori_density(p, (cat.time_ns[i] - cat.time_ns[j]) / NS_PER_DAY)
            * spatial_density(distance**2, spatial_scale(p, bins, law.delta_m), p.rho)
        )
        out[at] = np.log(p.mu + float(np.sum(terms)))
    return out


def _run(
    model: IntensityModel, given: ScoringInputs, law: BinnedMagnitudeLaw, window: Any, options: Any
) -> ScoreTable:
    return evaluate(
        model,
        given.catalogue,
        law,
        given.steps,
        given.geometry,
        [window],
        detection=given.detection,
        options=options,
    )


@requires_cut
def reference_errors(
    rows: RecordedRows,
    region: Region,
    *,
    model: str,
    window: tuple[float, float],
    random_targets: int = RANDOM_TARGETS,
) -> dict[str, Any]:
    """The fast pass against the exact pass, and its rates against brute force."""
    law = _law(region)
    given = scoring_inputs(rows, region, law=law, curve=timing.CURVE, window=window)
    chosen = timing.MODELS[model](timing.PARAMETERS)
    fast, exact = (_run(chosen, given, law, window, o) for o in (FAST, EngineOptions()))
    n = exact.n_targets
    by_level = np.abs(fast.compensator_by_level() - exact.compensator_by_level()).sum(axis=0) / n
    in_total = abs(float(np.sum(fast.compensator()) - np.sum(exact.compensator()))) / n
    pick = np.sort(
        np.random.default_rng(SEED).choice(n, size=min(random_targets, n), replace=False)
    )
    brute = brute_force_log_rate(chosen, given, law, exact.target_row[pick])
    worst_rate = float(np.max(np.abs(fast.log_rate[pick] - brute)))
    all_rates = float(np.max(np.abs(fast.log_rate - exact.log_rate)))
    all_temporal = float(np.max(np.abs(fast.log_temporal_rate - exact.log_temporal_rate)))
    return {
        "dataset": rows.dataset,
        "model": model,
        "targets": n,
        "random_targets": int(pick.size),
        "log_rate_error_random_targets_vs_brute_force": worst_rate,
        "log_rate_error_all_targets_vs_exact": all_rates,
        "log_temporal_rate_error_all_targets_vs_exact": all_temporal,
        "levels_in_window": int(np.sum(exact.exposure_by_level.sum(axis=0) > 0.0)),
        "compensator_error_largest_level_per_target": float(np.max(by_level)),
        "compensator_error_total_per_target": in_total,
        "score_error_per_target": abs(fast.total() - exact.total()) / n,
        "limits": {
            "log_rate": LOG_RATE_LIMIT,
            "compensator": COMPENSATOR_LIMIT,
            "all_targets_set_afterwards": SPACE_INTEGRATED_LIMIT,
        },
        "passed": bool(
            worst_rate < LOG_RATE_LIMIT
            # One comparison each: `max` would drop a NaN.
            and float(np.max(by_level)) < COMPENSATOR_LIMIT
            and in_total < COMPENSATOR_LIMIT
            and all_rates < SPACE_INTEGRATED_LIMIT
            and all_temporal < SPACE_INTEGRATED_LIMIT
        ),
    }


@requires_cut
def refinement_move(
    rows: RecordedRows, region: Region, *, model: str, window: tuple[float, float]
) -> dict[str, Any]:
    """S1(b) on the fast pass."""
    law = _law(region)
    given = scoring_inputs(rows, region, law=law, curve=timing.CURVE, window=window)
    chosen = timing.MODELS[model](timing.PARAMETERS)
    plain, fine = (_run(chosen, given, law, window, o) for o in (FAST, FAST.refined()))
    move = abs(fine.total() - plain.total()) / plain.n_targets
    in_time = abs(fine.temporal() - plain.temporal()) / plain.n_targets
    return {
        "dataset": rows.dataset,
        "model": model,
        "targets": plain.n_targets,
        "options": dataclasses.asdict(FAST),
        "refined": dataclasses.asdict(FAST.refined()),
        "move_nats_per_event": move,
        "move_of_the_temporal_part_nats_per_event": in_time,
        "limit": REFINEMENT_LIMIT,
        "passed": bool(move < REFINEMENT_LIMIT and in_time < REFINEMENT_LIMIT),
    }


def unit_costs(table_size: int = 8192, repeats: int = 8) -> dict[str, Any]:
    """Nanoseconds per incomplete gamma function, in closed form and from a table in log time.

    E0 and E1 need none: the mixture of :mod:`rupture.scoring.recorded_event.fast` integrates in
    time for all sources at once. A model whose source weight moves with what the source has done so
    far needs one per pair.
    """
    p = timing.PARAMETERS
    delays = np.geomspace(1e-6, 6e3, 128 * 4096)
    u = np.random.default_rng(SEED).permutation(delays).reshape(128, 4096)
    log_age = np.log(u + p.c)
    low, high = float(np.log(p.c)), float(np.log(1e4))
    spacing = (high - low) / (table_size - 1)
    table = omori_cdf(p, np.maximum(np.exp(low + spacing * np.arange(table_size)) - p.c, 0.0))

    def look_up() -> FloatArray:
        place = (log_age - low) / spacing
        cell = place.astype(np.int64)
        below = table.take(cell)
        return np.asarray(below + (place - cell) * (table.take(cell + 1) - below))

    def cost(function: Callable[[], FloatArray]) -> float:
        started = time.process_time()
        for _ in range(repeats):
            function()
        return round(1e9 * (time.process_time() - started) / (repeats * u.size), 2)

    exact = omori_cdf(p, u)
    return {
        "closed_form_nanoseconds": cost(lambda: omori_cdf(p, u)),
        "table_nanoseconds": cost(look_up),
        "table_size": table_size,
        "table_largest_error": float(np.max(np.abs(look_up() - exact))),
    }


def _real(part: str, model: str, root: Path) -> dict[str, Any]:
    region = benchmark_region(DATASET)
    spec = DATASETS[DATASET]
    rows = to_rows(load_before_cut(DATASET, local_root=root), region, DATASET, spec.auxiliary_start)
    window = (rows.day_of(spec.training_start), rows.day_of(WORKFLOW_READ_END))
    check = reference_errors if part == "reference" else refinement_move
    return check(rows, region, model=model, window=window) | {
        "read_before": WORKFLOW_READ_END.isoformat()
    }


def combine(paths: list[Path]) -> dict[str, Any]:
    """One evidence file out of several, combined files included.

    A check or a timing given twice is an error: nothing is overwritten and nothing counted twice.
    """
    result: dict[str, Any] = {}
    timings: list[dict[str, Any]] = []
    for path in paths:
        given = json.loads(path.read_text())
        more = [given] if "processor_seconds" in given else given.pop("timings", [])
        if any(t in timings for t in more):
            msg = f"{path}: a timing already given"
            raise ValueError(msg)
        timings += more
        if "processor_seconds" in given:
            continue
        twice = sorted(set(given) & set(result))
        if twice:
            msg = f"{path}: {twice} already given"
            raise ValueError(msg)
        result |= given
    return result | ({"timings": timings} if timings else {})


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="recorded_event_fast_check", description=__doc__)
    what = parser.add_mutually_exclusive_group(required=True)
    what.add_argument("--part", choices=PARTS)
    what.add_argument(
        "--combine", type=Path, nargs="+", help="files this command or the timing command wrote"
    )
    parser.add_argument("--model", default="E1", choices=tuple(timing.MODELS))
    parser.add_argument("--benchmark", type=Path, default=LOCAL_DIR)
    parser.add_argument("--out", type=Path)
    options = parser.parse_args(argv)
    result: dict[str, Any] = {}
    if options.combine:
        result = combine(options.combine)
    elif options.part == "leakage":
        small = dataclasses.replace(SMALL_BLOCKS, method="fast")
        result = {"leakage": leakage_check(options=small)}
    elif options.part == "units":
        result = {"units": unit_costs()}
    else:
        result = {
            f"{options.part}-{options.model}": _real(options.part, options.model, options.benchmark)
        }
    text = json.dumps(result, indent=1, sort_keys=True) + "\n"
    if options.out is not None:
        options.out.write_text(text)
    sys.stdout.write(text)
    checks = [v for v in result.values() if isinstance(v, dict)]
    return 0 if all(v.get("passed", True) for v in checks) else 1


if __name__ == "__main__":
    sys.exit(main())
