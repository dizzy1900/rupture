"""How much of the published ETAS scores is simulation noise (ADR-0077, ADR-0085).

Every published ETAS forecast took its triggered rate from 1,000 simulated continuations (100 in
the NTPP comparison). ADR-0077 calculates the mean those simulations estimate. This audit rebuilds
each published window, scores the simulated and the calculated grid on the same targets, and
reports the difference. One registration per region, ``experiments/simulation-noise-<region>``.

For each window:

1. **Rebuild.** Refit at the published cutoff, reissue with the published seed and count, rescore.
   The window is *reproduced* only if parameters, forecast total, target count and joint
   log-likelihood all equal the published ones. The catalogue has been revised since, so later
   windows can fail; they are reported apart and never enter the primary figure.
2. **Replace.** Reissue with the calculated mean. Nothing else changes: same parameters, history,
   background, magnitudes, cells and targets.
3. **Repeat.** Reissue the simulated grid at further seeds, to see how far a published score would
   have moved had another seed been used.

The primary figure is ``D``: the calculated minus the published joint log-likelihood, summed over
reproduced windows and divided by their target events. A window without targets counts ``-total``
(the published files record 0 there). Nothing here is a test or an interval, and nothing is a
claim of skill: both arms are the same model.

The result holds totals, scores and counts. It holds no catalogue row.
"""

from __future__ import annotations

import json
import math
import subprocess
from collections.abc import Iterable, Iterator, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
from etas import simulation as etas_sim
from etas.inversion import upper_gamma_ext

from rupture.adapters.evaluation.pycsep import PyCSEPEvaluator
from rupture.adapters.forecasting.etas_mizrahi import (
    CalculatedCounts,
    MizrahiETAS,
    archive_dir,
)
from rupture.domain import Catalog, FitResult, ForecastGrid, HypothesisArm, Region, TestName
from rupture.pipelines import io
from rupture.pipelines.evaluate import DEFAULT_TESTS, target_slice
from rupture.pipelines.fit_etas import fit_etas
from rupture.pipelines.run_forecast import history_for
from rupture.preregistration.check import PassedRegistration, require_passing
from rupture.preregistration.load import EXPERIMENTS_DIRNAME, RESULT_FILENAME

SCHEMA = "simulation-noise/1.0.0"
MATERIAL_SHIFT = 0.05
"""Nats per target event. Half the 0.10 the vintage replays took as the smallest effect of note."""
MAX_HORIZON_BRANCHING_RATIO = 1.0
"""The ceiling ADR-0077 recommends registering."""
RESEEDS = tuple(range(1, 21))
SUPERPOSE = 100
"""Reseeded runs draw 100 continuations per call: the same law, several times faster."""
REPRODUCED_RTOL = 1e-9
HORIZON = timedelta(days=30)
COMMITTED_INPUTS = ("src", "data/regions", "reports/protocol", "reports/challenger")


@dataclass(frozen=True, slots=True)
class RegionInputs:
    catalog_event_hash: str
    first_issue: datetime = datetime(2022, 1, 1, tzinfo=UTC)


REGIONS: dict[str, RegionInputs] = {
    "turkiye-eaf": RegionInputs("04b720fbf4fc267b259b1ec75040b47e4f20c5e9d52554b9cffab16cf112bce2"),
    "nepal-himalaya": RegionInputs(
        "42fc371834eaadee45d06c15a26ef91aee3402b9cdbe208282f3625713aad5dc"
    ),
}


class AuditRefusedError(RuntimeError):
    """The audit may not run; the message says why."""


@dataclass(frozen=True, slots=True)
class PublishedWindow:
    """One window of a published schedule, as the committed file states it."""

    issue_time: datetime
    fit_cutoff: datetime
    parameter_hash: str
    total: float
    n_targets: int
    log_likelihood: float
    passed: Mapping[str, bool | None]


@dataclass(frozen=True, slots=True)
class Schedule:
    """A published schedule of simulated ETAS forecasts."""

    name: str
    n_simulations: int
    seed: int
    windows: tuple[PublishedWindow, ...]


def published_log_likelihood(tests: Mapping[str, Any], total: float, n_targets: int) -> float:
    """The joint log-likelihood; ``-total`` without targets, where the files record 0."""
    return float(tests["L"]["statistic"]) if n_targets > 0 else -float(total)


def _read(path: Path) -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return loaded


def _protocol_dir(root: Path, region_id: str) -> Path:
    return root / "reports" / "protocol" / region_id / "eval"


def baseline_schedule(root: Path, region_id: str) -> Schedule:
    """The baseline of record: yearly refits, 1,000 continuations."""
    raw = _read(_protocol_dir(root, region_id) / f"schedule-{region_id}-etas-mizrahi.json")
    windows = tuple(
        PublishedWindow(
            issue_time=datetime.fromisoformat(w["issue_time"]),
            fit_cutoff=datetime.fromisoformat(w["fit_cutoff"]),
            parameter_hash=w["parameter_snapshot_hash"],
            total=float(w["total_expected"]),
            n_targets=int(w["n_target_events"]),
            log_likelihood=published_log_likelihood(
                w["tests"], w["total_expected"], w["n_target_events"]
            ),
            passed={k: t["passed"] for k, t in w["tests"].items()},
        )
        for w in raw["windows"]
    )
    s = raw["schedule"]
    return Schedule("baseline", int(s["n_simulations"]), int(s["seed"]), windows)


def matched_schedule(root: Path, region_id: str, baseline: Schedule) -> Schedule:
    """The ETAS arm of the NTPP comparison: the first fit throughout, 100 continuations."""
    raw = _read(_protocol_dir(root, region_id) / f"schedule-{region_id}-ntpp.json")
    first = baseline.windows[0]
    windows = tuple(
        PublishedWindow(
            issue_time=datetime.fromisoformat(w["issue_time"]),
            fit_cutoff=first.fit_cutoff,
            parameter_hash=first.parameter_hash,
            total=float(w["benchmark_total_expected"]),
            n_targets=int(w["n_target_events"]),
            log_likelihood=published_log_likelihood(
                w["benchmark_tests"], w["benchmark_total_expected"], w["n_target_events"]
            ),
            passed={k: t["passed"] for k, t in w["benchmark_tests"].items()},
        )
        for w in raw["windows"]
    )
    s = raw["schedule"]
    return Schedule("matched", int(s["benchmark_simulations"]), int(s["seed"]), windows)


def challenger_log_likelihoods(root: Path, region_id: str) -> dict[str, dict[datetime, float]]:
    """Published joint log-likelihood per window, for each challenger."""
    ntpp = _read(_protocol_dir(root, region_id) / f"schedule-{region_id}-ntpp.json")
    out = {
        "ntpp": {
            datetime.fromisoformat(w["issue_time"]): published_log_likelihood(
                w["tests"], w["total_expected"], w["n_target_events"]
            )
            for w in ntpp["windows"]
        }
    }
    others = _read(
        root / "reports" / "challenger" / region_id / f"schedule-{region_id}-challengers.json"
    )
    for model, record in others["models"].items():
        out[model] = {
            datetime.fromisoformat(w["issue_time"]): published_log_likelihood(
                w["tests"], w["pooling"]["n_forecast"], w["n_target_events"]
            )
            for w in record["windows"]
        }
    return out


BENCHMARK_OF = {
    "ntpp": "matched",
    "gridded-convlstm": "baseline",
    "ensemble-loglinear": "baseline",
}


# ---------------------------------------------------------------------------- faster repeats
def invert_upper_gamma(a: float, y: npt.ArrayLike) -> npt.NDArray[np.float64]:
    """``x`` with ``Gamma(a, x) = y`` for ``-1 < a <= 0``: a table in log ``x``, then Newton.

    The package solves this with a general numerical inverse that is over a hundred times slower.
    Covers ``x`` from 1e-12 to 45; a uniform draw cannot ask for a longer delay than that.
    """
    target = np.log(np.asarray(y, dtype=np.float64))
    grid = np.linspace(math.log(1e-12), math.log(45.0), 4001)
    values = np.log(upper_gamma_ext(a, np.exp(grid)))
    if target.size and not (values[-1] <= target.min() and target.max() <= values[0]):
        msg = "a delay outside the tabulated range was asked for"
        raise ValueError(msg)
    log_x = np.interp(target, values[::-1], grid[::-1])
    for _ in range(4):
        x = np.exp(log_x)
        upper = upper_gamma_ext(a, x)
        slope = -np.power(x, a) * np.exp(-x) / upper
        log_x = log_x - (np.log(upper) - target) / slope
    return np.asarray(np.exp(log_x), dtype=np.float64)


@contextmanager
def fast_delays() -> Iterator[None]:
    """Draw the package's delays through :func:`invert_upper_gamma` where omega >= 0.

    For the repeats only. The same uniform draws give the same delays to about 1e-6, which is not
    bit for bit, so a published window is always rebuilt through the package's own inverse. For
    omega < 0 the package has a closed form and nothing changes.
    """
    package = etas_sim.inverse_upper_gamma_ext

    def inverse(a: float, y: npt.ArrayLike) -> Any:
        return package(a, y) if a > 0.0 else invert_upper_gamma(a, y)

    etas_sim.inverse_upper_gamma_ext = inverse
    try:
        yield
    finally:
        etas_sim.inverse_upper_gamma_ext = package


# ---------------------------------------------------------------------------- one window
def joint_log_likelihood(grid: ForecastGrid, target: Catalog) -> tuple[float, int]:
    """The L-test's Poisson log-likelihood over cells and magnitude bins, and the target count."""
    gridded = PyCSEPEvaluator.to_gridded_forecast(grid)
    catalog, counts = PyCSEPEvaluator.to_csep_catalog(target, gridded, grid)
    if counts["used"] == 0:
        return -grid.total_expected(), 0
    observed = np.asarray(catalog.spatial_magnitude_counts(), dtype=np.float64)
    hit = observed > 0
    rates = grid.counts()[hit]
    if float(rates.min()) <= 0.0:
        return -math.inf, counts["used"]
    n = observed[hit]
    log_factorials = float(sum(math.lgamma(v + 1.0) for v in n))
    value = float(np.sum(n * np.log(rates))) - grid.total_expected() - log_factorials
    return value, counts["used"]


def reproduces(window: PublishedWindow, parameter_hash: str, arm: Mapping[str, Any]) -> bool:
    """Whether the rebuilt forecast and its score are the published ones."""
    return (
        parameter_hash == window.parameter_hash
        and int(arm["n_targets"]) == window.n_targets
        and math.isclose(arm["total"], window.total, rel_tol=REPRODUCED_RTOL)
        and math.isclose(
            arm["log_likelihood"], window.log_likelihood, rel_tol=REPRODUCED_RTOL, abs_tol=1e-9
        )
    )


def _arm(grid: ForecastGrid, target: Catalog) -> dict[str, Any]:
    value, n = joint_log_likelihood(grid, target)
    return {"total": grid.total_expected(), "log_likelihood": value, "n_targets": n}


def audit_window(
    model: MizrahiETAS,
    catalog: Catalog,
    region: Region,
    window: PublishedWindow,
    *,
    n_simulations: int,
    seed: int,
    reseeds: Sequence[int] = RESEEDS,
    superpose: int = SUPERPOSE,
) -> dict[str, Any]:
    """Rebuild, replace and repeat one published window. ``model`` holds its fit."""
    fit = model.fit_result
    if fit is None or fit.fit_cutoff != window.fit_cutoff:
        msg = "the model must hold the fit of this window's cutoff"
        raise ValueError(msg)
    history = history_for(catalog, window.issue_time, fit.mc)
    issue = window.issue_time
    rebuilt = model.forecast(history, issue, HORIZON, n_simulations=n_simulations, seed=seed)
    target = target_slice(catalog, rebuilt, region)
    settings = CalculatedCounts(max_horizon_branching_ratio=MAX_HORIZON_BRANCHING_RATIO)
    calculated = model.forecast(history, issue, HORIZON, calculated=settings)
    verdicts = PyCSEPEvaluator().evaluate(
        calculated, target, DEFAULT_TESTS, n_simulations=1000, seed=seed
    )
    simulated = _arm(rebuilt, target)
    exact = _arm(calculated, target)
    likelihood = next(r for r in verdicts if r.test_name == TestName.L)
    if (
        math.isfinite(exact["log_likelihood"])
        and exact["n_targets"]
        and not math.isclose(likelihood.statistic, exact["log_likelihood"], rel_tol=1e-9)
    ):
        msg = f"{issue}: this log-likelihood is not the L-test's"
        raise RuntimeError(msg)
    with fast_delays():
        repeats = [
            _arm(
                model.forecast(
                    history,
                    issue,
                    HORIZON,
                    n_simulations=n_simulations,
                    seed=s,
                    superpose=min(superpose, n_simulations),
                ),
                target,
            )
            for s in reseeds
        ]
    return {
        "issue_time": issue.isoformat(),
        "reproduced": reproduces(window, fit.parameter_snapshot_hash, simulated),
        "parameters_reproduced": fit.parameter_snapshot_hash == window.parameter_hash,
        "published": {
            "total": window.total,
            "log_likelihood": window.log_likelihood,
            "n_targets": window.n_targets,
        },
        "rebuilt": simulated,
        "calculated": exact,
        "calculation": calculated.notes,
        "published_passed": dict(window.passed),
        "calculated_passed": {r.test_name.value: r.passed for r in verdicts},
        "reseeded_totals": [r["total"] for r in repeats],
        "reseeded_log_likelihoods": [r["log_likelihood"] for r in repeats],
    }


# ---------------------------------------------------------------------------- summaries
def _score(window: Mapping[str, Any], arm: str) -> float:
    return float(window[arm]["log_likelihood"])


def shift(windows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Calculated minus simulated score, pooled over ``windows``, and what carries it."""
    n = sum(int(w["calculated"]["n_targets"]) for w in windows)
    if n == 0:
        return {"windows": len(windows), "target_events": 0, "per_event": None}
    each = [_score(w, "calculated") - _score(w, "rebuilt") for w in windows]
    largest = max(range(len(each)), key=lambda i: abs(each[i]))
    busiest = max(range(len(each)), key=lambda i: int(windows[i]["calculated"]["n_targets"]))
    seeds = np.array([w["reseeded_log_likelihoods"] for w in windows], dtype=np.float64)
    pooled = (seeds.sum(axis=0) - sum(_score(w, "calculated") for w in windows)) / n
    finite = pooled[np.isfinite(pooled)]
    without_n = n - int(windows[busiest]["calculated"]["n_targets"])
    return {
        "windows": len(windows),
        "target_events": n,
        "nats": sum(each),
        "per_event": sum(each) / n,
        "per_event_without_busiest_window": (
            (sum(each) - each[busiest]) / without_n if without_n else None
        ),
        "busiest_window": windows[busiest]["issue_time"],
        "largest_window": {"issue_time": windows[largest]["issue_time"], "nats": each[largest]},
        "windows_where_calculated_scores_higher": sum(d > 0 for d in each),
        "simulated_total": sum(float(w["rebuilt"]["total"]) for w in windows),
        "calculated_total": sum(float(w["calculated"]["total"]) for w in windows),
        "windows_where_simulated_total_is_below": sum(
            w["rebuilt"]["total"] < w["calculated"]["total"] for w in windows
        ),
        "reseeded_minus_calculated_per_event": {
            "n_seeds": int(pooled.size),
            # a target in a cell no simulated event reached: that seed scores minus infinity
            "n_minus_infinity": int(pooled.size - finite.size),
            "mean": float(finite.mean()) if finite.size else None,
            "sd": float(finite.std(ddof=1)) if finite.size > 1 else None,
            "min": float(finite.min()) if finite.size else None,
            "max": float(finite.max()) if finite.size else None,
            "values": [float(v) for v in pooled],
        },
    }


def comparison(
    windows: Sequence[Mapping[str, Any]], challenger: Mapping[datetime, float]
) -> dict[str, Any]:
    """A challenger's pooled information gain against each version of its ETAS benchmark."""
    n = sum(int(w["published"]["n_targets"]) for w in windows)
    if n == 0:
        return {"target_events": 0}
    own = sum(challenger[datetime.fromisoformat(w["issue_time"])] for w in windows)
    seeds = np.array([w["reseeded_log_likelihoods"] for w in windows], dtype=np.float64)
    gains = (own - seeds.sum(axis=0)) / n
    published = (own - sum(_score(w, "published") for w in windows)) / n
    calculated = (own - sum(_score(w, "calculated") for w in windows)) / n
    return {
        "target_events": n,
        "against_published": published,
        "against_calculated": calculated,
        "sign_changes": (published > 0) != (calculated > 0),
        "against_reseeded_min": float(gains.min()) if gains.size else None,
        "against_reseeded_max": float(gains.max()) if gains.size else None,
    }


def verdict_changes(windows: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Consistency tests whose pass or fail differs between the two grids."""
    return [
        {
            "issue_time": w["issue_time"],
            "test": test,
            "published": before,
            "calculated": w["calculated_passed"][test],
        }
        for w in windows
        for test, before in w["published_passed"].items()
        if before != w["calculated_passed"][test]
    ]


def verdict(primary: Mapping[str, Any]) -> str:
    """The registered reading of the primary figure."""
    value = primary.get("per_event")
    if value is None or not math.isfinite(value):
        return "undefined"
    return "material" if abs(value) >= MATERIAL_SHIFT else "not material"


# ---------------------------------------------------------------------------- the run
def experiment_id(region_id: str) -> str:
    return f"simulation-noise-{region_id}"


def _uncommitted(root: Path) -> list[str]:
    out = subprocess.run(
        ["git", "status", "--porcelain", "--", *COMMITTED_INPUTS],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return [line[3:] for line in out.splitlines()]


def check_ready(root: Path, region_id: str, region: Region) -> PassedRegistration:
    """Refuse unless the committed registration is the audit this code runs."""
    if region_id not in REGIONS:
        msg = f"no audit is defined for {region_id!r}; known: {', '.join(REGIONS)}"
        raise AuditRefusedError(msg)
    registration = require_passing(root, experiment_id(region_id))
    record = registration.record
    wanted = {
        "arm": (record.arm, HypothesisArm.RATE_FORECAST),
        "region_id": (record.region_id, region_id),
        "horizon": (record.horizon, HORIZON),
        "magnitude_min": (record.magnitude_min, region.target_min_magnitude),
    }
    problems = [f"{k}: registered {a}, runs {b}" for k, (a, b) in wanted.items() if a != b]
    problems += [f"uncommitted input: {path}" for path in _uncommitted(root)]
    if (root / EXPERIMENTS_DIRNAME / experiment_id(region_id) / RESULT_FILENAME).exists():
        problems.append("it already has a result, which is never overwritten")
    if problems:
        raise AuditRefusedError("; ".join(problems))
    return registration


def _load(root: Path, catalogs_dir: Path, region_id: str) -> tuple[Catalog, Region]:
    region = io.load_region(root / "data" / "regions" / region_id / io.REGION_FILE)
    return io.load_catalog(catalogs_dir / region_id), region


def _fit_job(root: Path, catalogs_dir: Path, region_id: str, cutoff: datetime, work: Path) -> str:
    try:
        fit = _fit_at(work, region_id, cutoff)
    except FileNotFoundError:
        catalog, region = _load(root, catalogs_dir, region_id)
        fit = fit_etas(
            catalog, region, cutoff, baselines_dir=work, model=MizrahiETAS(), kind="refit"
        )
    return fit.parameter_snapshot_hash


def _fit_at(work: Path, region_id: str, cutoff: datetime) -> FitResult:
    path = archive_dir(work, region_id, cutoff) / "fit_result.json"
    return FitResult.model_validate_json(path.read_text(encoding="utf-8"))


def _window_job(
    root: Path,
    catalogs_dir: Path,
    region_id: str,
    schedule: Schedule,
    *,
    index: int,
    work: Path,
    commit: str,
) -> dict[str, Any]:
    out = work / f"{region_id}-{schedule.name}-{index:02d}.json"
    if out.exists():
        return _read(out)
    catalog, region = _load(root, catalogs_dir, region_id)
    window = schedule.windows[index]
    model = MizrahiETAS()
    model.load_fit(_fit_at(work, region_id, window.fit_cutoff), region)
    record = audit_window(
        model,
        catalog,
        region,
        window,
        n_simulations=schedule.n_simulations,
        seed=schedule.seed,
    )
    record["code_commit"] = commit
    out.write_text(json.dumps(record), encoding="utf-8")
    return record


def _finite(value: Any) -> Any:
    """JSON has no infinity: a score of minus infinity (a target in a zero-rate bin) is null."""
    if isinstance(value, dict):
        return {k: _finite(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_finite(v) for v in value]
    return None if isinstance(value, float) and not math.isfinite(value) else value


def summarise(
    windows: Mapping[str, Sequence[Mapping[str, Any]]],
    challengers: Mapping[str, Mapping[datetime, float]],
) -> dict[str, Any]:
    """Every reported figure, from the per-window records alone."""
    out: dict[str, Any] = {}
    for name, records in windows.items():
        reproduced = [w for w in records if w["reproduced"]]
        out[name] = {
            "windows_reproduced": len(reproduced),
            "windows_not_reproduced": [w["issue_time"] for w in records if not w["reproduced"]],
            "reproduced": shift(reproduced),
            "not_reproduced": shift([w for w in records if not w["reproduced"]]),
            "verdict_changes": verdict_changes(reproduced),
            "comparisons": {
                model: comparison(reproduced, scores)
                for model, scores in challengers.items()
                if BENCHMARK_OF.get(model) == name
            },
        }
    out["verdict"] = verdict(out["baseline"]["reproduced"])
    return out


def run_audit(
    root: Path, region_id: str, *, catalogs_dir: Path, work_dir: Path, workers: int
) -> Path:
    """Run one region's registered audit and write ``experiments/<id>/result.json``."""
    catalog, region = _load(root, catalogs_dir, region_id)
    registration = check_ready(root, region_id, region)
    if catalog.event_hash() != REGIONS[region_id].catalog_event_hash:
        msg = f"the catalogue in {catalogs_dir} is not the registered one"
        raise AuditRefusedError(msg)
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=root, check=True, capture_output=True, text=True
    ).stdout.strip()
    baseline = baseline_schedule(root, region_id)
    schedules = (baseline, matched_schedule(root, region_id, baseline))
    # keyed by registration, so another registration never resumes this one's windows
    work = work_dir / registration.sha256[:12]
    work.mkdir(parents=True, exist_ok=True)
    cutoffs = sorted({w.fit_cutoff for w in baseline.windows})
    results: dict[str, list[Any]] = {s.name: [None] * len(s.windows) for s in schedules}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        fits = [pool.submit(_fit_job, root, catalogs_dir, region_id, c, work) for c in cutoffs]
        hashes = [f.result() for f in fits]
        jobs = {
            pool.submit(
                _window_job, root, catalogs_dir, region_id, s, index=i, work=work, commit=commit
            ): (
                s.name,
                i,
            )
            for s in schedules
            for i in range(len(s.windows))
        }
        for job in as_completed(jobs):
            name, i = jobs[job]
            results[name][i] = job.result()
    payload = {
        "schema": SCHEMA,
        "experiment_id": experiment_id(region_id),
        "registration": {
            "registration_commit": registration.registration_commit,
            "sha256": registration.sha256,
            "ancestry": str(registration.ancestry),
        },
        "code_commits": sorted({w["code_commit"] for s in results.values() for w in s}),
        "catalog_event_hash": catalog.event_hash(),
        "refits": dict(zip([c.isoformat() for c in cutoffs], hashes, strict=True)),
        "plan": {
            "material_shift": MATERIAL_SHIFT,
            "max_horizon_branching_ratio": MAX_HORIZON_BRANCHING_RATIO,
            "reseeds": list(RESEEDS),
            "superpose": SUPERPOSE,
            "schedules": {
                s.name: {"n_simulations": s.n_simulations, "seed": s.seed} for s in schedules
            },
        },
        "summary": summarise(results, challenger_log_likelihoods(root, region_id)),
        "windows": results,
        "note": "The same model scored twice. Not a skill claim, and not an alert system.",
    }
    path = root / EXPERIMENTS_DIRNAME / experiment_id(region_id) / RESULT_FILENAME
    text = json.dumps(_finite(payload), indent=1, sort_keys=True, allow_nan=False) + "\n"
    path.write_text(text, encoding="utf-8")
    return path
