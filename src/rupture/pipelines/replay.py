"""Vintage replay: ETAS on today's catalogue against ETAS on the catalogue of the day (ADR-0072).

Two arms issue the same windows from the same model. The **final** arm fits and conditions on
the catalogue as it reads today; the **as-of** arm fits on what the source held strictly before
the fit cutoff and conditions each window on what it held strictly before the issue time. Both
are scored on the same target events. Every delta is final minus as-of, in nats per target event:
positive means today's catalogue flatters the model.

**What the delta is.** Two things at once: events not published yet, and values revised since. The
**published-only** arm separates them. It is the final arm given only the events the source had
published by then, at any magnitude or place, so final minus published-only is the cost of the
missing events, and the rest is the cost of revised values and the refit. An event published below
Mc and later revised above it was published, and counts as revised. Plain ETAS reads a missing
event as one that did not happen, and both arms share one Mc, so this is what vintage costs *plain
ETAS with a constant Mc*, not what it costs an operator who corrects for incompleteness.

**What the noise is.** ETAS expected counts come from simulation. Each arm is issued at every seed
in the plan, the log rates and totals are averaged over seeds, and the spread of the per-seed
deltas is reported as a Monte Carlo standard error. It decides nothing by itself. Where a fit's
offspring variance is infinite (:func:`fit_summary`), that error is not a reliable bound and more
seeds do not make it one.

Version 1.0.0 (commit 23dde09) compared the delta with one re-issue at another seed and scored two
registrations, ``reports/replay/``. A single draw is not a noise estimate, so 1.1.0 dropped it.
1.2.0 changed the published-only arm and split off ``EFFECT_WITHIN_MARGIN``; it has scored nothing.
"""

from __future__ import annotations

import math
import multiprocessing
from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from enum import StrEnum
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
    format_horizon,
)
from rupture.ports.observation_source import ObservationSource
from rupture.scoring.blocks import block_length_sensitivity

REPLAY_VERSION = "1.2.0"
EQUIVALENCE_MARGIN = 0.10
"""Nats per target event below which a vintage effect is called practically nothing."""

RATE_FLOOR_FRACTION = 1e-6
"""Relative rate floor, the value ADR-0032 fixed for the ensemble. A target in a cell that no
simulation reached would otherwise score minus infinity in one arm and decide the whole table."""

_MDE_PER_INTERVAL_WIDTH = (1.959964 + 0.841621) / (2 * 1.959964)
"""Smallest delta found with 80 % power at alpha 0.05, per unit of 95 % interval width."""

TESTS = (TestName.N, TestName.M, TestName.S, TestName.L, TestName.CL)
Homogenise = Callable[[Event], Event]


@dataclass(frozen=True, slots=True)
class ReplayPlan:
    """Everything a replay fixes before it runs, and all of it goes into the report."""

    fit_cutoff: datetime
    first_issue: datetime
    horizon: timedelta
    n_windows: int
    mc: float
    auxiliary_years: float
    n_simulations: int
    seeds: tuple[int, ...]
    evaluation_simulations: int = 500

    def issues(self) -> list[datetime]:
        return [self.first_issue + k * self.horizon for k in range(self.n_windows)]

    def record(self) -> dict[str, Any]:
        """The plan as JSON values."""
        return {
            **asdict(self),
            "fit_cutoff": self.fit_cutoff.isoformat(),
            "first_issue": self.first_issue.isoformat(),
            "horizon": format_horizon(self.horizon),
            "seeds": list(self.seeds),
        }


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
        grid, target, TESTS, n_simulations=plan.evaluation_simulations, seed=plan.seeds[0]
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
    """The fit, and whether simulating it can converge.

    Offspring numbers grow as ``exp(alpha * m)`` with ``alpha = a - rho * gamma`` while magnitudes
    thin as ``exp(-beta * m)``. From ``alpha >= beta / 2`` the variance of the offspring number is
    infinite unless a maximum magnitude is set, and a simulated mean is then ruled by rare huge
    cascades however many simulations are run.
    """
    p = fit.parameters
    alpha = p["a"] - p["rho"] * p["gamma"]
    return {
        "productivity_exponent": alpha,
        "beta": p["beta"],
        "offspring_variance_finite": alpha < p["beta"] / 2.0,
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
    published: frozenset[str]
    targets: Catalog
    closing_targets: Catalog
    reference_rate: float
    b_value: float


def _mean_terms(grids: Sequence[ForecastGrid], target: Catalog) -> tuple[Any, float]:
    """Seed-averaged log rates and total. Averaging both keeps the gain linear in the seeds."""
    rates = np.mean([log_rates(g, target) for g in grids], axis=0)
    return rates, float(np.mean([g.counts().sum() for g in grids]))


def _only(catalog: Catalog, ids: frozenset[str]) -> Catalog:
    return catalog.model_copy(
        update={"events": tuple(e for e in catalog.events if e.source_event_id in ids)}
    )


def _score_window(w: _Window) -> dict[str, Any]:
    def issue_grids(model: MizrahiETAS, history: Catalog) -> list[ForecastGrid]:
        return [
            model.forecast(
                history, w.issue, w.plan.horizon, n_simulations=w.plan.n_simulations, seed=seed
            )
            for seed in w.plan.seeds
        ]

    published_history = _only(w.final_history, w.published)
    final_grids = issue_grids(w.final_model, w.final_history)
    as_of_grids = issue_grids(w.as_of_model, w.as_of_history)
    published_grids = issue_grids(w.final_model, published_history)
    lr_final, n_final = _mean_terms(final_grids, w.targets)
    lr_as_of, n_as_of = _mean_terms(as_of_grids, w.targets)
    lr_published, n_published = _mean_terms(published_grids, w.targets)
    lr_closing, _ = _mean_terms(as_of_grids, w.closing_targets)
    n_ref, per_bin = _uniform_log_rate(final_grids[0], w.reference_rate, w.b_value)
    ref = _reference_log_rates(final_grids[0], w.targets, per_bin)
    ref_closing = _reference_log_rates(as_of_grids[0], w.closing_targets, per_bin)
    return {
        "issue_time": w.issue.isoformat(),
        "window_end": (w.issue + w.plan.horizon).isoformat(),
        "inputs": input_difference(w.final_history, w.as_of_history),
        "n_targets": len(lr_final),
        "n_targets_as_catalogued_at_window_end": len(lr_closing),
        "expected": {"final": n_final, "as_of": n_as_of, "published_only": n_published},
        # Each seed's share of the pooled delta: summed log-rate ratio less the count difference.
        "delta_nats_by_seed": [
            float(np.sum(log_rates(f, w.targets) - log_rates(a, w.targets)))
            - float(f.counts().sum() - a.counts().sum())
            for f, a in zip(final_grids, as_of_grids, strict=True)
        ],
        "delta": {"pooling": _pooling(lr_final, n_final, list(lr_as_of), n_as_of)},
        "missing_events_delta": {
            "pooling": _pooling(lr_final, n_final, list(lr_published), n_published)
        },
        "revised_values_delta": {
            "pooling": _pooling(lr_published, n_published, list(lr_as_of), n_as_of)
        },
        "final_skill": {"pooling": _pooling(lr_final, n_final, ref, n_ref)},
        "as_of_skill": {"pooling": _pooling(lr_as_of, n_as_of, ref, n_ref)},
        "as_of_skill_on_window_end_targets": {
            "pooling": _pooling(lr_closing, n_as_of, ref_closing, n_ref)
        },
        "tests": {
            "final": _tests(final_grids[0], w.targets, w.plan),
            "as_of": _tests(as_of_grids[0], w.targets, w.plan),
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
    """Fit both arms, issue every window from each, and return per-window scoring terms.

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

    held = {issue: as_of_catalog(source, issue, homogenise) for issue in plan.issues()}
    windows = [
        _Window(
            issue=issue,
            region=region,
            plan=plan,
            final_model=final_model,
            as_of_model=as_of_model,
            final_history=_history(final, region, issue, mc),
            as_of_history=_history(held[issue], region, issue, as_of_fit.mc),
            published=frozenset(e.source_event_id for e in held[issue].events),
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
    "missing_events_delta",
    "revised_values_delta",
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


class Outcome(StrEnum):
    """What a registered replay may conclude, read off the family-wise intervals.

    ``PRACTICALLY_NULL`` and ``EFFECT_WITHIN_MARGIN`` both put the whole interval inside the margin,
    and both count towards abandoning T1 (``docs/ROADMAP.md``).
    """

    EFFECT_SHOWN = "effect shown"
    EFFECT_WITHIN_MARGIN = "effect shown, smaller than the margin"
    PRACTICALLY_NULL = "practically null"
    INCONCLUSIVE = "inconclusive"


def outcome(intervals: Sequence[tuple[float, float]], margin: float) -> Outcome:
    """The verdict over every registered block length.

    An interval that contains zero says the effect was not found. It says the effect is not there
    only if the whole interval is inside ``margin``, and that is a separate, narrower claim.
    """
    inside = all(-margin < lower and upper < margin for lower, upper in intervals)
    if all(lower > 0.0 for lower, _ in intervals) or all(upper < 0.0 for _, upper in intervals):
        return Outcome.EFFECT_WITHIN_MARGIN if inside else Outcome.EFFECT_SHOWN
    if inside:
        return Outcome.PRACTICALLY_NULL
    return Outcome.INCONCLUSIVE


def simulation_noise(windows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Seed-to-seed spread of the pooled delta. Descriptive; it is not part of the verdict."""
    by_seed = np.asarray([w["delta_nats_by_seed"] for w in windows], dtype=np.float64)
    n_targets = sum(int(w["n_targets"]) for w in windows)
    pooled = by_seed.sum(axis=0) / n_targets
    several = len(pooled) > 1
    return {
        "delta_by_seed": [float(v) for v in pooled],
        "standard_deviation": float(np.std(pooled, ddof=1)) if several else None,
        "standard_error_of_mean": (
            float(np.std(pooled, ddof=1) / math.sqrt(len(pooled))) if several else None
        ),
        "window_standard_deviation_nats": (
            [float(v) for v in np.std(by_seed, axis=1, ddof=1)] if several else None
        ),
    }


def summarise(
    replay: dict[str, Any],
    *,
    block_lengths: Sequence[int] = (1, 2, 3, 5, 8),
    n_resamples: int = 20_000,
    seed: int = 23,
    family_size: int = 1,
    margin: float = EQUIVALENCE_MARGIN,
) -> dict[str, Any]:
    """Pooled statistics with block-bootstrap intervals, and the outcome.

    ``family_size`` is how many primary replays were registered together. The outcome is read off
    the intervals at the Bonferroni level for that many; the plain 95 % ones are also reported.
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
    rows = [{"issue_time": w["issue_time"], **w["delta"]} for w in windows]
    level = 1.0 - 0.05 / family_size
    decisive = block_length_sensitivity(
        rows, lengths=lengths, n_resamples=n_resamples, seed=seed, level=level
    )
    out["family_wise"] = {
        "level": level,
        "intervals": [
            {"block_length": r.block_length, "lower": r.lower, "upper": r.upper} for r in decisive
        ],
    }
    out["margin"] = margin
    out["outcome"] = outcome([(r.lower, r.upper) for r in decisive], margin).value
    widest = max(i["upper"] - i["lower"] for i in out["delta"]["intervals"])
    out["minimum_detectable_delta"] = _MDE_PER_INTERVAL_WIDTH * widest
    out["simulation_noise"] = simulation_noise(windows)
    out["consistency_verdicts_flipped"] = [
        f"{w['issue_time'][:10]}:{test}"
        for w in windows
        for test, verdict in w["tests"]["final"].items()
        if verdict != w["tests"]["as_of"][test]
    ]
    return out
