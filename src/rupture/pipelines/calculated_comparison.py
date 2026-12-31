"""What two calculated ETAS forecasts need in order to be compared (ADR-0089, proposed).

Shared by the vintage replays (:mod:`rupture.pipelines.replay`) and by ETAS-I against ETAS
(:mod:`rupture.pipelines.etas_i_comparison`). Three things live here:

- :class:`CountRule`, the declared choices behind a calculated count. None has a default, and one
  of them, the background law, is an open decision (ADR-0087, proposed), so it is recorded and not
  chosen.
- The refusals. A law that cannot be calculated or is not below its declared ceilings, two grids
  that are not on the same cells and window, and a grid that turns out to be simulated all raise
  :class:`ComparisonRefusedError`. Nothing here ever falls back to simulation.
- :func:`describe`, the paired score difference per window, in total, and without the busiest
  window. It returns no interval, no p-value and no verdict: every method for them is suspended
  (ADR-0082).

**The score.** For one window, forecast A minus forecast B in nats is ``sum(log a - log b) - (A -
B)``, with ``a`` and ``b`` the expected counts in each target's cell and magnitude bin and ``A``
and ``B`` the totals. It splits exactly into a **count term**, ``n log(A/B) - (A - B)``, which a
uniform change of rate can produce, and a **conditional term**, what is left after A is rescaled to
B's total.
"""

from __future__ import annotations

import math
import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, fields
from datetime import timedelta
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from rupture.adapters.evaluation.pycsep import PyCSEPEvaluator
from rupture.adapters.forecasting.etas_expected import ExpectedRateError, TriggeringLaw
from rupture.adapters.forecasting.etas_mizrahi import CalculatedCounts, MizrahiETAS
from rupture.domain import Catalog, FitResult, ForecastGrid, HypothesisArm, Region
from rupture.domain.common import sha256_hex
from rupture.domain.preregistration import Preregistration, RateRun

NOT_JUDGED = (
    "none is computed: every interval method and the preference rule are suspended (ADR-0082), and "
    "the judging rule belongs to the owner"
)
NO_SIMULATION_NOISE = (
    "nothing was simulated, so there are no seeds and no simulation noise to report. The numerical "
    "error of the calculation is held to a relative 1e-4 of the total and of the largest cell, and "
    "one approximation is outside that limit (ADR-0077, frozen east-west scale)"
)


class ComparisonRefusedError(RuntimeError):
    """A calculated comparison may not be made; the message says why."""


@dataclass(frozen=True, slots=True)
class CountRule:
    """The declared choices behind a calculated expected count. ``None`` magnitude = unbounded."""

    background_parents: str
    maximum_magnitude: float | None
    max_branching_ratio: float
    max_horizon_branching_ratio: float

    def __post_init__(self) -> None:
        for name in ("max_branching_ratio", "max_horizon_branching_ratio"):
            value = getattr(self, name)
            if not (0.0 < value < math.inf):
                msg = f"{name} must be a declared positive number, got {value}"
                raise ComparisonRefusedError(msg)

    @classmethod
    def declared(cls, run: RateRun) -> CountRule:
        largest = run.maximum_magnitude
        return cls(
            background_parents=run.background_parents,
            maximum_magnitude=None if largest == "unbounded" else float(largest),
            max_branching_ratio=run.max_branching_ratio,
            max_horizon_branching_ratio=run.max_horizon_branching_ratio,
        )

    def settings(self) -> CalculatedCounts:
        """What ``MizrahiETAS.forecast`` is asked for, or a refusal if it cannot place parents so.

        The adapter gains a ``background_parents`` setting with ADR-0087. Until it has one, uniform
        parents are all it can calculate, and asking for anything else is refused, not ignored.
        """
        options: dict[str, Any] = {"max_horizon_branching_ratio": self.max_horizon_branching_ratio}
        if "background_parents" in {f.name for f in fields(CalculatedCounts)}:
            options["background_parents"] = self.background_parents
        elif self.background_parents != "uniform":
            msg = (
                f"background_parents={self.background_parents!r} is not available: this adapter "
                "places the parents of background descendants uniformly (ADR-0087 is not merged)"
            )
            raise ComparisonRefusedError(msg)
        try:
            return CalculatedCounts(**options)
        except ValueError as exc:
            raise ComparisonRefusedError(str(exc)) from exc

    def record(self) -> dict[str, Any]:
        """How the counts were made, for the result."""
        largest = self.maximum_magnitude
        return {
            "method": "calculated",
            "definition": "the mean of the ETAS continuation, calculated (ADR-0077)",
            "background": "smoothed map of past background events (ADR-0018)",
            "background_parents": self.background_parents,
            "maximum_magnitude": "unbounded" if largest is None else largest,
            "max_branching_ratio": self.max_branching_ratio,
            "max_horizon_branching_ratio": self.max_horizon_branching_ratio,
            "simulation_noise": NO_SIMULATION_NOISE,
        }


# ---------------------------------------------------------------------------- refusals
def check_law(
    fit: FitResult, region: Region, rule: CountRule, horizon: timedelta
) -> dict[str, Any]:
    """The fitted law under ``rule``, or a refusal. Called on every fit before any scoring."""
    name = f"{fit.model_id} fitted at {fit.fit_cutoff.isoformat()}"
    if fit.converged is not True:
        msg = f"{name} did not converge ({fit.diagnostics.get('converged_reason')})"
        raise ComparisonRefusedError(msg)
    largest = rule.maximum_magnitude
    if largest is not None and largest < region.target_min_magnitude:
        smallest = region.target_min_magnitude
        msg = f"maximum magnitude {largest} is below the smallest target {smallest}"
        raise ComparisonRefusedError(msg)
    try:
        law = TriggeringLaw.from_fit(
            fit.parameters, m_ref=fit.mc, delta_m=region.magnitude_bin_width, m_max=largest
        )
        in_horizon = law.branching_ratio * float(1.0 - law.survival(horizon / timedelta(days=1)))
    except ExpectedRateError as exc:
        needed = (
            "; a maximum magnitude is required for this fit and none was declared"
            if largest is None and _alpha(fit) >= fit.parameters["beta"]
            else ""
        )
        msg = f"{name} has no calculable law{needed}: {exc}"
        raise ComparisonRefusedError(msg) from exc
    if not law.branching_ratio < rule.max_branching_ratio:
        msg = (
            f"{name} has branching ratio {law.branching_ratio:.4f}, not below the declared ceiling "
            f"{rule.max_branching_ratio:g} (1 or more is supercritical), with maximum magnitude "
            f"{'unbounded' if largest is None else largest}"
        )
        raise ComparisonRefusedError(msg)
    if not in_horizon < rule.max_horizon_branching_ratio:
        msg = (
            f"{name} expects {in_horizon:.4f} direct offspring per event inside the horizon, not "
            f"below the declared ceiling {rule.max_horizon_branching_ratio:g}"
        )
        raise ComparisonRefusedError(msg)
    return {
        "alpha": law.alpha,
        "beta": law.beta,
        "branching_ratio": law.branching_ratio,
        "horizon_branching_ratio": in_horizon,
        "supercritical": law.branching_ratio >= 1.0,
        "productivity_tail_index": law.productivity_tail_index,
    }


def _alpha(fit: FitResult) -> float:
    p = fit.parameters
    return p["a"] - p["rho"] * p["gamma"]


def issue(
    model: MizrahiETAS, history: Catalog, issue_time: Any, horizon: timedelta, rule: CountRule
) -> ForecastGrid:
    """One calculated grid. A grid that says it was simulated, or bounded otherwise, is refused."""
    if model.m_max != rule.maximum_magnitude:
        msg = f"the model has maximum magnitude {model.m_max}, declared {rule.maximum_magnitude}"
        raise ComparisonRefusedError(msg)
    if model.magnitude_tail is not None:
        msg = (
            "the model has a tapered magnitude law, which no comparison rule can declare yet: its "
            "ceilings would be judged on the untapered law (ADR-0100)"
        )
        raise ComparisonRefusedError(msg)
    try:
        grid = model.forecast(history, issue_time, horizon, calculated=rule.settings())
    except ExpectedRateError as exc:
        msg = f"{model.model_id} at {issue_time.isoformat()} cannot be calculated: {exc}"
        raise ComparisonRefusedError(msg) from exc
    if grid.n_simulations is not None:
        msg = (
            f"{grid.id} was simulated ({grid.n_simulations} runs) where a calculation was asked for"
        )
        raise ComparisonRefusedError(msg)
    if ("smoothed-parents" in grid.model_version) != (rule.background_parents == "smoothed"):
        msg = f"{grid.id} was not made with the declared {rule.background_parents} parents"
        raise ComparisonRefusedError(msg)
    return grid


def catalogue_content_hash(catalog: Catalog) -> str:
    """sha256 over everything a comparison reads of each event: id, time, place, Mw and type.

    ``Catalog.event_hash`` covers ids and times only, so a rebuild that changed magnitudes keeps it.
    """
    rows = sorted(
        "|".join(
            (
                e.id,
                e.origin_time.isoformat(),
                *(repr(v) for v in (e.latitude, e.longitude, e.depth_km, e.mw)),
                str(e.event_type),
            )
        )
        for e in catalog.events
    )
    return sha256_hex("\n".join(rows))


def refuse_other_mc(region: Region, mc: float) -> None:
    """The adapter prefers the region's own Mc to the one it is given. Refuse before fitting."""
    if region.mc is not None and region.mc.mc != mc:
        msg = f"region {region.id} states Mc {region.mc.mc}, the plan {mc}"
        raise ComparisonRefusedError(msg)


def window_problems(record: Preregistration, region: Region, horizon: timedelta) -> list[str]:
    """Where a registration's window or magnitude range is not the one the grid scores."""
    problems = [
        f"{what} is {found}, registered as {declared}"
        for what, found, declared in (
            ("arm", HypothesisArm.RATE_FORECAST, record.arm),
            ("region", region.id, record.region_id),
            ("horizon", horizon, record.horizon),
            ("lead time, which repeats the horizon,", horizon, record.lead_time),
            ("minimum magnitude", region.target_min_magnitude, record.magnitude_min),
        )
        if found != declared
    ]
    last = region.magnitude_bin_edges()[-1]
    if not last < record.magnitude_max <= last + region.magnitude_bin_width + 1e-9:
        problems.append(
            f"the last magnitude bin starts at {last} and is open above, which is not a "
            f"registered maximum magnitude of {record.magnitude_max}"
        )
    return problems


_MUST_MATCH = (
    "region_id",
    "issue_time",
    "horizon",
    "fit_cutoff",
    "cell_size_deg",
    "cell_origins",
    "magnitude_bin_edges",
    "magnitude_bin_width",
)


def refuse_mismatched(a: ForecastGrid, b: ForecastGrid) -> None:
    """Two grids are compared only on the same cells, bins, window and fit cutoff."""
    differ = [name for name in _MUST_MATCH if getattr(a, name) != getattr(b, name)]
    if differ:
        msg = f"{a.id} and {b.id} cannot be compared: different {', '.join(differ)}"
        raise ComparisonRefusedError(msg)


def run_problems(declared: RateRun, runs: Mapping[str, Any]) -> list[str]:
    """Every field of the registered block that is not what the code runs."""
    return [
        f"rate_run.{name} is {getattr(declared, name)}, runs {value}"
        for name, value in runs.items()
        if getattr(declared, name) != value
    ]


def git(root: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, text=True, check=True, timeout=60
    )
    return done.stdout.strip()


# ---------------------------------------------------------------------------- the score
def exact_log_rates(grid: ForecastGrid, target: Catalog) -> npt.NDArray[np.float64]:
    """Log expected count in each target's cell and bin. No floor: a zero rate is minus infinity.

    A simulated grid needs a floor because no simulation may have reached a cell. A calculated one
    is zero only where the law gives nothing, above its maximum magnitude, and hiding that would be
    wrong.
    """
    evaluator = PyCSEPEvaluator()
    gridded = evaluator.to_gridded_forecast(grid)
    catalog, counts = evaluator.to_csep_catalog(target, gridded, grid)
    if counts["used"] == 0:
        return np.zeros(0, dtype=np.float64)
    rates, _ = gridded.target_event_rates(catalog, scale=False)
    with np.errstate(divide="ignore"):
        out: npt.NDArray[np.float64] = np.log(np.asarray(rates, dtype=np.float64))
    return out


def pooling(
    model: npt.ArrayLike, n_model: float, other: npt.ArrayLike, n_other: float
) -> dict[str, Any]:
    """The quantities a window's score is made of. JSON has no infinity: a zero rate is null."""

    def listed(values: npt.ArrayLike) -> list[float | None]:
        at = np.asarray(values, dtype=np.float64)
        return [float(v) if math.isfinite(v) else None for v in at]

    return {
        "log_rates": listed(model),
        "benchmark_log_rates": listed(other),
        "n_forecast": n_model,
        "benchmark_n_forecast": n_other,
    }


def window_difference(row: Mapping[str, Any]) -> dict[str, Any]:
    """One window's score difference and its two terms; null, with the reason, if undefined."""
    terms = row["pooling"]
    a, b = terms["log_rates"], terms["benchmark_log_rates"]
    if len(a) != len(b):
        msg = f"{row['issue_time']}: the two forecasts were not scored on the same targets"
        raise ComparisonRefusedError(msg)
    total_a, total_b = float(terms["n_forecast"]), float(terms["benchmark_n_forecast"])
    out: dict[str, Any] = {
        "issue_time": row["issue_time"],
        "n_targets": len(a),
        "expected": total_a,
        "reference_expected": total_b,
        "identical": a == b and total_a == total_b and bool(row.get("identical_grids", True)),
    }
    if None in a or None in b or not (total_a > 0.0 and total_b > 0.0):
        why = "a target lies in a bin one of the forecasts gives no rate, or a forecast is empty"
        return {**out, "nats": None, "count_term": None, "conditional_term": None, "undefined": why}
    log_ratio = math.fsum(x - y for x, y in zip(a, b, strict=True))
    shift = len(a) * math.log(total_a / total_b)
    excess = total_a - total_b
    return {
        **out,
        "nats": log_ratio - excess,
        "count_term": shift - excess,
        "conditional_term": log_ratio - shift,
    }


def _pooled(windows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    n = sum(w["n_targets"] for w in windows)
    out: dict[str, Any] = {"windows": len(windows), "target_events": n}
    undefined = [w["issue_time"] for w in windows if w["nats"] is None]
    if undefined:
        out["undefined_windows"] = undefined
    for name in ("nats", "count_term", "conditional_term"):
        total = None if undefined else math.fsum(w[name] for w in windows)
        out[name] = total
        out[f"{name}_per_event"] = None if total is None or n == 0 else total / n
    return out


def _without_busiest(windows: Sequence[Mapping[str, Any]]) -> dict[str, Any] | None:
    """The same pool without its busiest window, or null where that leaves nothing."""
    if len(windows) < 2:
        return None
    busiest = max(range(len(windows)), key=lambda i: int(windows[i]["n_targets"]))
    return {
        "left_out": windows[busiest]["issue_time"],
        "its_target_events": windows[busiest]["n_targets"],
        **_pooled([w for i, w in enumerate(windows) if i != busiest]),
    }


def describe(rows: Sequence[Mapping[str, Any]], *, judging_rule: str | None) -> dict[str, Any]:
    """The paired difference per window, in total, and with the busiest window left out.

    ``windows_that_differ`` pools only the windows whose two grids are not equal, and has its own
    busiest window: the busiest of all may be one where the grids are equal, and leaving that out
    says nothing about what the difference rests on. A window whose
    score is undefined makes every total that holds it undefined; it is never dropped.
    """
    if not rows:
        msg = "there is no window to describe"
        raise ComparisonRefusedError(msg)
    windows = [window_difference(r) for r in rows]
    differ = [w for w in windows if not w["identical"]]
    return {
        "unit": "nats, first forecast minus reference; positive favours the first",
        "total": _pooled(windows),
        "without_busiest_window": _without_busiest(windows),
        "windows_that_differ": _pooled(differ),
        "windows_that_differ_without_busiest": _without_busiest(differ),
        "windows": windows,
        "interval": None,
        "p_value": None,
        "verdict": None,
        "why_not_judged": NOT_JUDGED,
        "judging_rule": judging_rule,
    }
