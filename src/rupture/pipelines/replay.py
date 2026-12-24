"""Vintage replay: ETAS on today's catalogue against ETAS on the catalogue of the day (ADR-0072).

Two arms issue the same windows from the same model. The **final** arm fits and conditions on
the catalogue as it reads today; the **as-of** arm fits on what the source held strictly before
the fit cutoff and conditions each window on what it held strictly before the issue time. Both
are scored on the same target events, so the difference is the skill that came from values
nobody had yet. That is the number T1 exists for (``docs/ROADMAP.md``).

A third arm guards the reading. ETAS expected counts come from simulation, so two issuances from
*identical* data differ. The **null** arm re-issues the final arm under a different seed, and its
difference from the final arm is what this measurement reports when there is nothing to find.

The sign convention is fixed here: every delta is final minus as-of, in nats per target event.
Positive means today's catalogue flatters the model.
"""

from __future__ import annotations

import math
import multiprocessing
from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

import numpy as np
import numpy.typing as npt

from rupture.adapters.evaluation.pycsep import PyCSEPEvaluator
from rupture.adapters.forecasting.etas_mizrahi import MizrahiETAS
from rupture.adapters.forecasting.leakage import assert_available_before
from rupture.domain import (
    Catalog,
    Event,
    FitResult,
    ForecastGrid,
    Region,
    TestName,
    VintagePolicy,
)
from rupture.ports.observation_source import ObservationSource
from rupture.scoring.blocks import block_length_sensitivity

REPLAY_VERSION = "1.0.0"
RATE_FLOOR_FRACTION = 1e-6
"""Relative rate floor, the value ADR-0032 fixed for the ensemble. A target in a cell that no
simulation reached would otherwise score minus infinity in one arm and decide the whole table."""

_MDE_PER_INTERVAL_WIDTH = (1.959964 + 0.841621) / (2 * 1.959964)
"""Smallest delta found with 80 % power at alpha 0.05, per unit of 95 % interval width."""

TESTS = (TestName.N, TestName.M, TestName.S, TestName.L, TestName.CL)
Homogenise = Callable[[Event], Event]


@dataclass(frozen=True, slots=True)
class ReplayPlan:
    """Everything a replay fixes before it runs. The pre-registration states these values."""

    fit_cutoff: datetime
    first_issue: datetime
    horizon: timedelta
    n_windows: int
    mc: float
    auxiliary_years: float
    n_simulations: int
    seed: int
    null_seed: int
    evaluation_simulations: int = 500

    def issues(self) -> list[datetime]:
        return [self.first_issue + k * self.horizon for k in range(self.n_windows)]


def homogenised(catalog: Catalog, homogenise: Homogenise) -> Catalog:
    return catalog.model_copy(update={"events": tuple(homogenise(e) for e in catalog.events)})


def as_of_catalog(source: ObservationSource, instant: datetime, homogenise: Homogenise) -> Catalog:
    """The source's provable state before ``instant``, checked by the assertion, not trusted."""
    restored = source.available_as_of(instant, policy=VintagePolicy.EXCLUDE_UNKNOWN)
    assert_available_before(
        restored, instant, what="restored catalogue", policy=VintagePolicy.EXCLUDE_UNKNOWN
    )
    return homogenised(restored, homogenise)


def log_rates(grid: ForecastGrid, target: Catalog) -> npt.NDArray[np.float64]:
    """Log expected count in each target's cell and magnitude bin, floored relatively."""
    evaluator = PyCSEPEvaluator()
    gridded = evaluator.to_gridded_forecast(grid)
    catalog, counts = evaluator.to_csep_catalog(target, gridded, grid)
    if counts["used"] == 0:
        return np.zeros(0, dtype=np.float64)
    rates, _ = gridded.target_event_rates(catalog, scale=False)
    counts_array = grid.counts()
    floor = RATE_FLOOR_FRACTION * float(counts_array.sum()) / counts_array.size
    out: npt.NDArray[np.float64] = np.log(np.maximum(np.asarray(rates, dtype=np.float64), floor))
    return out


def _uniform_log_rate(grid: ForecastGrid, rate_per_day: float, b_value: float) -> tuple[float, Any]:
    """Expected total and per-bin log rate of a stationary, spatially uniform Poisson process."""
    days = grid.horizon.total_seconds() / 86400.0
    total = rate_per_day * days
    edges = np.asarray(grid.magnitude_bin_edges, dtype=np.float64)
    survival = np.append(10.0 ** (-b_value * (edges - edges[0])), 0.0)
    pmf = survival[:-1] - survival[1:]
    return total, np.log(total * pmf / len(grid.cell_origins))


def _reference_log_rates(
    grid: ForecastGrid, target: Catalog, per_bin: npt.NDArray[np.float64]
) -> list[float]:
    evaluator = PyCSEPEvaluator()
    catalog, counts = evaluator.to_csep_catalog(target, evaluator.to_gridded_forecast(grid), grid)
    if counts["used"] == 0:
        return []
    edges = np.asarray(grid.magnitude_bin_edges, dtype=np.float64)
    bins = np.searchsorted(edges + -1e-9, catalog.get_magnitudes(), side="right") - 1
    return [float(per_bin[b]) for b in bins]


def _pooling(
    model: npt.NDArray[np.float64], n_model: float, other: Sequence[float], n_other: float
) -> dict[str, Any]:
    return {
        "log_rates": [float(v) for v in model],
        "benchmark_log_rates": [float(v) for v in other],
        "n_forecast": n_model,
        "benchmark_n_forecast": n_other,
    }


def _tests(grid: ForecastGrid, target: Catalog, plan: ReplayPlan) -> dict[str, bool | None]:
    scored = PyCSEPEvaluator().evaluate(
        grid, target, TESTS, n_simulations=plan.evaluation_simulations, seed=plan.seed
    )
    return {r.test_name.value: r.passed for r in scored}


def _history(catalog: Catalog, region: Region, issue: datetime, mc: float) -> Catalog:
    return MizrahiETAS.training_slice(catalog, region, issue, mc)


def input_difference(final: Catalog, as_of: Catalog) -> dict[str, int | float | None]:
    """How the two arms' inputs differ, event by event. Descriptive; no forecast involved."""
    f = {e.source_event_id: e for e in final.events}
    a = {e.source_event_id: e for e in as_of.events}
    both = sorted(f.keys() & a.keys())
    shifts = [abs((f[k].mw or 0.0) - (a[k].mw or 0.0)) for k in both]
    return {
        "n_final": len(f),
        "n_as_of": len(a),
        "only_in_final": len(f.keys() - a.keys()),
        "only_in_as_of": len(a.keys() - f.keys()),
        "in_both": len(both),
        "magnitude_differs": sum(s > 1e-6 for s in shifts),
        "largest_magnitude_shift": max(shifts, default=None),
    }


def _fit(catalog: Catalog, region: Region, plan: ReplayPlan) -> tuple[MizrahiETAS, FitResult]:
    model = MizrahiETAS(auxiliary_years=plan.auxiliary_years)
    return model, model.fit(catalog, region, plan.fit_cutoff, mc=plan.mc)


def fit_summary(fit: FitResult) -> dict[str, Any]:
    return {
        "n_events": fit.n_events,
        "mc": fit.mc,
        "converged": fit.converged,
        "at_bound": fit.diagnostics.get("at_bound"),
        "branching_ratio": fit.diagnostics.get("branching_ratio"),
        "parameters": fit.parameters,
    }


@dataclass(frozen=True, slots=True)
class _Window:
    """One window's inputs, resolved before any forecast so that windows can run in parallel."""

    issue: datetime
    region: Region
    plan: ReplayPlan
    final_model: MizrahiETAS
    as_of_model: MizrahiETAS
    final_history: Catalog
    as_of_history: Catalog
    targets: Catalog
    closing_targets: Catalog
    reference_rate: float
    b_value: float


def _score_window(w: _Window) -> dict[str, Any]:
    def issue_grid(model: MizrahiETAS, history: Catalog, seed: int) -> ForecastGrid:
        return model.forecast(
            history, w.issue, w.plan.horizon, n_simulations=w.plan.n_simulations, seed=seed
        )

    final_grid = issue_grid(w.final_model, w.final_history, w.plan.seed)
    null_grid = issue_grid(w.final_model, w.final_history, w.plan.null_seed)
    as_of_grid = issue_grid(w.as_of_model, w.as_of_history, w.plan.seed)
    n_final, n_null, n_as_of = (
        float(g.counts().sum()) for g in (final_grid, null_grid, as_of_grid)
    )
    lr_final, lr_null, lr_as_of = (
        log_rates(g, w.targets) for g in (final_grid, null_grid, as_of_grid)
    )
    lr_closing = log_rates(as_of_grid, w.closing_targets)
    n_ref, per_bin = _uniform_log_rate(final_grid, w.reference_rate, w.b_value)
    ref = _reference_log_rates(final_grid, w.targets, per_bin)
    ref_closing = _reference_log_rates(as_of_grid, w.closing_targets, per_bin)
    return {
        "issue_time": w.issue.isoformat(),
        "window_end": (w.issue + w.plan.horizon).isoformat(),
        "inputs": input_difference(w.final_history, w.as_of_history),
        "n_targets": len(lr_final),
        "n_targets_as_catalogued_at_window_end": len(lr_closing),
        "expected": {"final": n_final, "as_of": n_as_of, "null": n_null},
        "delta": {"pooling": _pooling(lr_final, n_final, list(lr_as_of), n_as_of)},
        "null_delta": {"pooling": _pooling(lr_final, n_final, list(lr_null), n_null)},
        "final_skill": {"pooling": _pooling(lr_final, n_final, ref, n_ref)},
        "as_of_skill": {"pooling": _pooling(lr_as_of, n_as_of, ref, n_ref)},
        "as_of_skill_on_window_end_targets": {
            "pooling": _pooling(lr_closing, n_as_of, ref_closing, n_ref)
        },
        "tests": {
            "final": _tests(final_grid, w.targets, w.plan),
            "as_of": _tests(as_of_grid, w.targets, w.plan),
        },
    }


def run_replay(
    final: Catalog,
    source: ObservationSource,
    region: Region,
    plan: ReplayPlan,
    homogenise: Homogenise,
    *,
    workers: int = 1,
) -> dict[str, Any]:
    """Fit both arms, issue every window three times, and return per-window scoring terms.

    ``final`` must already carry the homogenised ``mw`` the region's policy gives it; the as-of
    arm's events go through ``homogenise``, which must be the same rule. ``workers`` changes
    only the wall clock: each forecast seeds its own generator.
    """
    final_model, final_fit = _fit(final, region, plan)
    as_of_model, as_of_fit = _fit(as_of_catalog(source, plan.fit_cutoff, homogenise), region, plan)
    mc = final_fit.mc
    trained = _history(final, region, plan.fit_cutoff, mc)
    start = trained.min_origin_time()
    if start is None:  # pragma: no cover - the fit has already refused an empty slice
        raise ValueError("empty training slice")
    days = (plan.fit_cutoff - start).total_seconds() / 86400.0
    b_value = final_fit.parameters["beta"] / math.log(10.0)
    above_target = len(trained) * 10.0 ** (-b_value * (region.target_min_magnitude - mc))

    def targets_in(catalog: Catalog, issue: datetime) -> Catalog:
        window = catalog.earthquakes().between(issue, issue + plan.horizon)
        return window.at_least(region.target_min_magnitude)

    windows = [
        _Window(
            issue=issue,
            region=region,
            plan=plan,
            final_model=final_model,
            as_of_model=as_of_model,
            final_history=_history(final, region, issue, mc),
            as_of_history=_history(
                as_of_catalog(source, issue, homogenise), region, issue, as_of_fit.mc
            ),
            targets=targets_in(final, issue),
            closing_targets=targets_in(
                as_of_catalog(source, issue + plan.horizon, homogenise), issue
            ),
            reference_rate=above_target / days,
            b_value=b_value,
        )
        for issue in plan.issues()
    ]
    if workers > 1:
        # One server imports the scientific stack once and forks clean workers from it.
        context = multiprocessing.get_context("forkserver")
        context.set_forkserver_preload(["rupture.pipelines.replay"])
        with ProcessPoolExecutor(workers, mp_context=context) as pool:
            scored = list(pool.map(_score_window, windows))
    else:
        scored = [_score_window(w) for w in windows]
    return {
        "replay_version": REPLAY_VERSION,
        "region_id": region.id,
        "source_id": source.source_id,
        "model_id": final_model.model_id,
        "fits": {"final": fit_summary(final_fit), "as_of": fit_summary(as_of_fit)},
        "windows": scored,
    }


SERIES = (
    "delta",
    "null_delta",
    "final_skill",
    "as_of_skill",
    "as_of_skill_on_window_end_targets",
)


def usable_block_lengths(n_windows: int, wanted: Sequence[int]) -> list[int]:
    """Lengths at most half the schedule.

    A circular block as long as the schedule redraws the whole schedule every time, so its
    interval has zero width and "excludes zero" whatever the data say.
    """
    return [length for length in wanted if length <= max(1, n_windows // 2)]


def summarise(
    replay: dict[str, Any],
    *,
    block_lengths: Sequence[int] = (1, 2, 3, 5, 8),
    n_resamples: int = 20_000,
    seed: int = 23,
    family_size: int = 1,
) -> dict[str, Any]:
    """Pooled statistics with block-bootstrap intervals, and the pre-registered verdict.

    ``family_size`` is how many replays were registered together; the delta is also given with
    intervals at the Bonferroni level for that many, since one excursion in several is cheap.
    """
    windows = replay["windows"]
    lengths = usable_block_lengths(len(windows), block_lengths)
    out: dict[str, Any] = {"block_lengths": lengths, "n_windows": len(windows)}
    for name in SERIES:
        rows = [{"issue_time": w["issue_time"], **w[name]} for w in windows]
        results = block_length_sensitivity(
            rows, lengths=lengths, n_resamples=n_resamples, seed=seed
        )
        out[name] = {
            "nats_per_event": results[0].observed,
            "n_events": results[0].n_events,
            "effective_windows": results[0].effective_blocks,
            "intervals": [
                {"block_length": r.block_length, "lower": r.lower, "upper": r.upper}
                for r in results
            ],
        }
    delta = out["delta"]
    excludes_zero = all(i["lower"] > 0.0 or i["upper"] < 0.0 for i in delta["intervals"])
    noise = abs(out["null_delta"]["nats_per_event"])
    widest = max(i["upper"] - i["lower"] for i in delta["intervals"])
    out["minimum_detectable_delta"] = _MDE_PER_INTERVAL_WIDTH * widest
    rows = [{"issue_time": w["issue_time"], **w["delta"]} for w in windows]
    level = 1.0 - 0.05 / family_size
    out["family_wise"] = {
        "level": level,
        "intervals": [
            {"block_length": r.block_length, "lower": r.lower, "upper": r.upper}
            for r in block_length_sensitivity(
                rows, lengths=lengths, n_resamples=n_resamples, seed=seed, level=level
            )
        ],
    }
    out["delta_excludes_zero_at_every_block_length"] = excludes_zero
    out["delta_exceeds_simulation_noise"] = abs(delta["nats_per_event"]) > noise
    out["vintage_effect_shown"] = excludes_zero and out["delta_exceeds_simulation_noise"]
    flips = [
        f"{w['issue_time'][:10]}:{test}"
        for w in windows
        for test, verdict in w["tests"]["final"].items()
        if verdict != w["tests"]["as_of"][test]
    ]
    out["consistency_verdicts_flipped"] = flips
    return out
