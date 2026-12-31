"""The first fit of E0, E1 and E2 to real rows, in stages (ADR-0097). It needs the owner's yes.

::

    python -m rupture.pipelines.first_fit_run plan
    python -m rupture.pipelines.first_fit_run fit --benchmark DIR

``plan`` prints what would run and its sha256. ``fit`` refuses to start, before it reads a row,
unless ``experiments/_first-fit/owner-approval.json`` is committed and names that sha256. Each start
of each model is one stage under ``data/interim``. Run ``fit`` again to go on. It exits 2 if it
refused, 3 if ``--budget-seconds`` ended it, 4 if the disk, the ceiling or a stage stopped it.

A fit inside training says nothing about forecasting, and the three models are not compared: the
result holds no score, only how far each start of a model ended below that model's best one. The
scores themselves stay in the work directory. No file holds a catalogue row.
"""

from __future__ import annotations

import argparse
import json
import math
import platform
import shutil
import sys
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from rupture.adapters.catalogs.earthquakenpp import DATASETS, LOCAL_DIR
from rupture.domain import HELMSTETTER_2006
from rupture.domain.common import sha256_hex
from rupture.domain.recorded_events import BinnedMagnitudeLaw, CompletenessCurve
from rupture.pipelines.calculated_comparison import ComparisonRefusedError, git
from rupture.pipelines.completeness_curve_fit import quiet_rows
from rupture.pipelines.first_fit_order import ORDER, RUN_AT_LEAST, next_start, two_best_agree
from rupture.pipelines.recipe_comparison_run import (
    Budget,
    Stages,
    StagesRemainError,
    _is_committed,
    _runs_from,
    package_hash,
)
from rupture.pipelines.recorded_event_data import (
    FIT_END,
    RecordedRows,
    benchmark_region,
    load_before_cut,
    requires_cut,
    to_rows,
)
from rupture.pipelines.recorded_event_fit import (
    AFTER_E1,
    ETA,
    FIT_BOX,
    FREE,
    FUNCTION_TOLERANCE,
    GENERIC_TAU_DAYS,
    GRADIENT_TOLERANCE,
    MAX_EVALUATIONS,
    SAME_MAXIMUM,
    SHARE,
    Model,
    Scored,
    best_of,
    climb,
    declared_start,
    mean_productivity,
    names_of,
    score_of,
    start_after_e1,
)
from rupture.pipelines.recorded_event_inputs import scoring_inputs
from rupture.scoring.recorded_event.background import SmoothedBackground
from rupture.scoring.recorded_event.gradient import SIGMA, TAU, model_at
from rupture.scoring.recorded_event.kernels import EtasParameters
from rupture.scoring.recorded_event.model import (
    IntensityModel,
    plain_etas,
    recorded_event_etas_i,
    strengthened_etas_i,
)
from rupture.scoring.recorded_event.score import EngineOptions, training_map

FloatArray = npt.NDArray[np.float64]

FOLDER = Path("experiments/_first-fit")
CHOICE = FOLDER / "chosen-starts.json"
WORK = Path("data/interim")
APPROVAL = FOLDER / "owner-approval.json"
SCHEMA = "first-fit/1.0.0"
DATASET = "SCEDC_20"
M_TOP = 8.95
CEILING_HOURS = 10.0
LEAST_FREE_DISK_GB = 4.0
COMMITTED = ("src", "uv.lock", CHOICE.as_posix(), APPROVAL.as_posix())
PACKAGES = ("numpy", "scipy")
MODELS: tuple[Model, ...] = ("E0", "E1", "E2")
TAPER = "ln_tau"
"""The one parameter that may end on a bound, and only on its upper one: an endless taper is a model
of its own. A taper as short as the box allows is not."""
TAPER_READ_SPANS = 5.0
"""Over this many times the span of the rows, ``tau`` is not read, nor is what depends on it.

Chosen AFTER the SYNTHETIC results. On the stored fits no branching ratio over 0.98 came with a
shorter ``tau``, and the first came at 7.4 spans. It was 100 before."""
DESIGN_BRANCHING = 0.98
"""The design's limit on the branching ratio (its section 6). Reported here, not imposed."""
SPREAD_READ = 0.1
"""A parameter is read only if the starts that agree in score also agree in it, to this much in
``x``: a tenth of its value where ``x`` is a logarithm."""
ANY = EtasParameters(
    log10_mu=-6.0, log10_k0=-2.0, a=1.0, log10_c=-2.0, omega=0.0, log10_tau=3.0, log10_d=0.0,
    gamma=1.0, rho=1.0,
)  # fmt: skip
"""A place holder: a fit replaces every parameter before the first pass."""


class StoppedError(RuntimeError):
    """Something other than the owner or the time budget stopped the run between two starts."""


class NotApprovedError(RuntimeError):
    """The owner has not agreed, in git, to the plan this code would run."""


# ------------------------------------------------------------------ the plan and the yes
def plan_of(root: Path) -> dict[str, Any]:
    """Everything that decides what the run does. Its hash is what the owner approves.

    It holds the running code and its libraries, so any later change to the package needs a new
    yes. The numbers behind the starts are there to be read; the code's hash covers the rest."""
    chosen = json.loads((root / CHOICE).read_text(encoding="utf-8"))["chosen"]
    if any(set(ORDER[m][: len(chosen[m])]) != set(chosen[m]) for m in MODELS):
        msg = f"the order of the starts, {dict(ORDER)}, does not begin with the chosen, {chosen}"
        raise RuntimeError(msg)
    return {
        "protocol": "ADR-0097",
        "dataset": DATASET,
        "dataset_sha256": DATASETS[DATASET].sha256,
        "sources_from": DATASETS[DATASET].auxiliary_start.isoformat(),
        "targets_from": DATASETS[DATASET].training_start.isoformat(),
        "read_before": FIT_END.isoformat(),
        "curve": [HELMSTETTER_2006.offset, HELMSTETTER_2006.decay],
        "magnitude_law": f"from_quiet_training on the targets' window, top {M_TOP}",
        "starts_in_order_until_two_agree": {m: list(ORDER[m]) for m in MODELS},
        "box_in_x": [list(b) for b in FIT_BOX],
        "at_least_this_many_starts": dict(RUN_AT_LEAST),
        "starts_in_x": _start_vectors(),
        "start_a_adds_eta_wb_sigma_and_b_resets_tau_to": [*AFTER_E1, GENERIC_TAU_DAYS],
        "free_parameters": {m: names_of(max(FREE[m]) + 1) for m in MODELS},
        "tolerances_of_score_and_slope": [FUNCTION_TOLERANCE, GRADIENT_TOLERANCE],
        "tau_kappa0_and_ratio_are_read_up_to_this_many_spans": TAPER_READ_SPANS,
        "a_parameter_is_read_if_agreeing_starts_differ_by_at_most": SPREAD_READ,
        "code": running_code(),
        "largest_number_of_passes": MAX_EVALUATIONS,
        "agreement_nats": SAME_MAXIMUM,
        "e2_is_fitted_if_e1_is_off_every_bound_but": [f"{TAPER}, upper", "ln_d"],
        "parameters_are_read_if_off_every_bound_but": [f"{TAPER}, upper"],
        "ceiling_processor_hours": CEILING_HOURS,
    }


def _start_vectors() -> dict[str, list[float]]:
    """``g``, ``p`` and ``m`` of E2 for one target a day and km2 under a law with b = 1."""
    law = BinnedMagnitudeLaw.gutenberg_richter(
        beta=math.log(10.0), delta_m=0.1, m_ref=2.0, m_top=M_TOP
    )
    return {
        n: declared_start(n, "E2", targets=1, days=1.0, area_km2=1.0, law=law).round(9).tolist()
        for n in "gpm"
    }


def running_code() -> dict[str, str]:
    return {
        "rupture": package_hash(),
        "python": platform.python_version(),
        "machine": platform.machine(),
        **{name: version(name) for name in PACKAGES},
    }


def plan_hash(plan: Mapping[str, Any]) -> str:
    return sha256_hex(json.dumps(plan, sort_keys=True))


def approved_binding(root: Path) -> dict[str, Any]:
    """What every stage is bound to, or a refusal. Reads no catalogue."""
    root = root.resolve()
    path = root / APPROVAL
    if not _is_committed(root, path):
        msg = f"{APPROVAL} is not in git as it stands: the owner has not agreed to this run"
        raise NotApprovedError(msg)
    if not _is_committed(root, root / CHOICE) or not _runs_from(root):
        msg = f"the running package or {CHOICE} is not the one of {root.resolve()}"
        raise NotApprovedError(msg)
    if changed := git(root, "status", "--porcelain", "--", *COMMITTED):
        msg = f"the code, the plan or the approval is not the one in git:\n{changed}"
        raise NotApprovedError(msg)
    approval = json.loads(path.read_text(encoding="utf-8"))
    if not str(approval.get("approved_by") or "").strip():
        msg = f"{APPROVAL} names nobody"
        raise NotApprovedError(msg)
    plan = plan_of(root)
    if approval.get("plan_sha256") != plan_hash(plan):
        msg = f"{APPROVAL} approves another plan than the one that would run, {plan_hash(plan)}"
        raise NotApprovedError(msg)
    return {
        "code": plan["code"],
        "plan": plan,
        "inputs": {
            "dataset_sha256": plan["dataset_sha256"],
            "approval_sha256": sha256_hex(path.read_bytes()),
        },
    }


# ------------------------------------------------------------------ the rows
@requires_cut
def scored_rows(rows: RecordedRows, start: datetime, end: datetime) -> Scored:
    """The engine's inputs for one fitted window. The magnitude law is that window's own."""
    region = benchmark_region(rows.dataset)
    window = (rows.day_of(start), rows.day_of(end))
    inside = (rows.days >= window[0]) & (rows.days < window[1])
    law = BinnedMagnitudeLaw.from_quiet_training(
        rows.bin_index[inside & quiet_rows(rows.days, rows.magnitudes)],
        m_ref=region.target_min_magnitude,
        delta_m=region.magnitude_bin_width,
        m_top=M_TOP,
        fitted_before=end,
    )
    curve = CompletenessCurve(coefficients=HELMSTETTER_2006, sigma=0.0)
    given = scoring_inputs(rows, region, law=law, curve=curve, window=window, in_sample=True)
    return Scored(given.catalogue, law, given.steps, given.geometry, window)


def load_rows(benchmark: Path) -> Scored:
    spec = DATASETS[DATASET]
    catalog = load_before_cut(DATASET, before=FIT_END, local_root=benchmark)
    rows = to_rows(catalog, benchmark_region(DATASET), DATASET, spec.auxiliary_start)
    return scored_rows(rows, spec.training_start, FIT_END)


# ------------------------------------------------------------------ the fits
@dataclass(frozen=True, slots=True)
class Limits:
    budget: Budget
    least_free_gb: float = LEAST_FREE_DISK_GB

    def check(self, folder: Path, what: str) -> None:
        free = shutil.disk_usage(folder).free / 1e9
        if free < self.least_free_gb:
            msg = f"{free:.1f} GB of disk is free, less than {self.least_free_gb}: {what} waits"
            raise StoppedError(msg)
        self.budget.check(what)


def _finite(made: dict[str, Any]) -> dict[str, Any]:
    """The same fit, marked as failed if a number in it is not one."""
    if made["failure"] is None:
        numbers = [made["score"], made["largest_slope_per_target"], *made["x"]]
        if not all(map(math.isfinite, numbers)):
            made = made | {"failure": "the score, its slope or a parameter is not finite"}
    return made


def _held_by(fit: Mapping[str, Any]) -> set[str]:
    """The parameters on a bound, but for a taper on its upper one."""
    held = set(fit["on_the_box"])
    if TAPER in held and fit["x"][TAU] >= FIT_BOX[TAU][1]:
        held.remove(TAPER)
    return held


def usable(fit: Mapping[str, Any]) -> bool:
    """A maximum that is off every bound, or on the taper's upper one alone."""
    return fit["failure"] is None and not _held_by(fit)


def gives_a_map(fit: Mapping[str, Any]) -> bool:
    """E1's probabilities can weight E2's map: its taper may be endless and its ``d`` on a bound.

    ``d`` on its floor says that the kernel would be narrower than the locations allow. E1's values
    are not read then, but it is still the best E1 inside the declared box."""
    return fit["failure"] is None and _held_by(fit) <= {"ln_d"}


def run_fits(
    scored: Scored, order: Mapping[str, str], stages: Stages, limits: Limits
) -> dict[str, dict[str, Any]]:
    """The starts of every model in order, each one stage: at least ``RUN_AT_LEAST`` of them, then
    until two of the best agree. Whatever is on disk is not done again.

    E2 is not begun where E1's best gives no map, because its map comes from there."""
    out: dict[str, dict[str, Any]] = {}
    base: dict[str, IntensityModel] = {"E0": plain_etas(ANY), "E1": recorded_event_etas_i(ANY)}
    for model in MODELS:
        e1 = None
        if model == "E2":
            best = out["E1"][best_of(out["E1"])]
            if not gives_a_map(best):
                return out
            e1 = np.asarray(best["x"])
        out[model] = {}
        while (name := next_start(order[model], out[model], RUN_AT_LEAST[model])) is not None:
            stage = f"{model}-{name}.npz"
            held = stages.read(stage)
            if held is None:
                limits.check(stages.folder, f"start {name} of {model}")
                with stages.timed():
                    if model not in base:
                        assert e1 is not None
                        try:
                            held_map = _background(e1, base["E1"], scored)
                        except (ValueError, OverflowError) as error:
                            msg = f"the engine refused to make E2's map: {error}"
                            raise StoppedError(msg) from error
                        base[model] = strengthened_etas_i(ANY, held_map)
                    if name in "ab":
                        assert e1 is not None
                        x0 = start_after_e1(e1, reset_tau=name == "b")
                    else:
                        x0 = scored.start(name, model)
                    made = _finite(climb(base[model], x0, scored, FREE[model]))
                stages.write(stage, made)
                held = made, {}
            out[model][name] = held[0]
    return out


def _background(e1: FloatArray, model: IntensityModel, scored: Scored) -> SmoothedBackground:
    held = training_map(
        model_at(model, e1), scored.catalogue, scored.law, scored.steps, scored.geometry,
        scored.window, options=EngineOptions(method="fast"),
    )  # fmt: skip
    return SmoothedBackground(held, 0.5, 15.0)


# ------------------------------------------------------------------ what is said about them
RATIO = "branching_ratio_under_this_magnitude_law"
PRINTED = (
    "mu_per_day_km2",
    "kappa0",
    "alpha",
    "c_days",
    "omega",
    "tau_days",
    "d_km2",
    "gamma",
    "rho",
    "eta",
    "w_b",
    "sigma_km",
)
"""The names :func:`in_units` gives, in the order of ``x``."""


def in_units(x: FloatArray, law: BinnedMagnitudeLaw) -> dict[str, float]:
    p, eta = model_at(recorded_event_etas_i(ANY), x[:SHARE]), float(x[ETA])
    q = p.parameters
    out = {
        "mu_per_day_km2": q.mu,
        "kappa0": math.exp(x[1]),
        "alpha": q.alpha,
        "c_days": q.c,
        "omega": q.omega,
        "tau_days": q.tau,
        "d_km2": q.d,
        "gamma": q.gamma,
        "rho": q.rho,
        "eta": eta,
        RATIO: math.exp(x[1]) * mean_productivity(q.alpha, law),
    }
    if x.size > SHARE:
        out |= {"w_b": 1.0 / (1.0 + math.exp(-x[SHARE])), "sigma_km": math.exp(x[SIGMA])}
    return out


def _taper_too_long(x: Sequence[float], scored: Scored) -> bool:
    span = scored.window[1] - float(scored.catalogue.days.min())
    return math.exp(x[TAU]) > TAPER_READ_SPANS * span


def describe(model: str, fits: Mapping[str, Mapping[str, Any]], scored: Scored) -> dict[str, Any]:
    """One model's fit, without its score."""
    best = best_of(fits)
    top = fits[best]
    height = score_of(top)
    together = [f for f in fits.values() if height - score_of(f) <= SAME_MAXIMUM]
    state = "maximum supported by two starts"
    if top["failure"] is not None:
        state = "no fit: every start failed"
    elif not usable(top):
        state = "ended on a bound: no parameter value is read"
    elif not two_best_agree(fits):
        state = "not settled: the two best starts disagree"
    elif not all(map(usable, together)):
        state = "not settled: a start as high as the best ended on a bound"
    out: dict[str, Any] = {
        "state": state,
        "best_start": best,
        "on_a_bound": top["on_the_box"],
        "starts": {
            n: {
                "nats_below_the_best_start": height - score_of(f) if f["failure"] is None else None,
                "passes": f["evaluations"],
                "processor_seconds": f["processor_seconds"],
                "failure": f["failure"],
                "on_a_bound": f["on_the_box"],
            }
            for n, f in fits.items()
        },
    }
    if state != "maximum supported by two starts":
        return out
    ends = np.array([f["x"] for f in together], dtype=np.float64)
    spread = np.ptp(ends, axis=0)
    too_long = [_taper_too_long(x, scored) for x in ends.tolist()]
    unread = [n for n, wide in zip(PRINTED, spread > SPREAD_READ, strict=False) if wide]
    if any(too_long):  # kappa0 then counts aftershocks long after the last row
        unread += [n for n in ("tau_days", "kappa0") if n not in unread]
    if {"kappa0", "alpha"} & set(unread):
        unread.append(RATIO)
    values = in_units(np.asarray(top["x"], dtype=np.float64), scored.law)
    return out | {
        "breaks_the_design_limit_on_branching": None
        if RATIO in unread
        else values[RATIO] > DESIGN_BRANCHING,
        "parameters": {n: None if n in unread else v for n, v in values.items()},
        "starts_whose_taper_is_too_long_to_read": sum(too_long),
        "starts_that_agree": len(together),
        "spread_in_x_between_them": dict(zip(PRINTED, spread.tolist(), strict=False)),
        "not_to_be_read": unread,
        "largest_slope_per_target": top["largest_slope_per_target"],
    }


def result_of(
    out: Mapping[str, Mapping[str, Any]], scored: Scored, binding: Mapping[str, Any], hours: float
) -> dict[str, Any]:
    models = {m: describe(m, fits, scored) for m, fits in out.items()}
    if "E2" in models:
        models["E2"]["its_map_comes_from_an_e1_that_is"] = models["E1"]["state"]
    return {
        "schema": SCHEMA,
        "binding": binding,
        "targets": scored.targets,
        "rows": len(scored.catalogue),
        "models": models,
        "not_fitted": [m for m in MODELS if m not in out],
        "processor_hours": round(hours, 2),
        "what_this_is": (
            "Fits inside the training period. No forecast was made and no model was compared with "
            "another. Parameters are biased by known and unknown amounts and are not physical "
            "values (ADR-0092). Not an operational product."
        ),
    }


def fit(root: Path, benchmark: Path, budget_seconds: float | None = None) -> Path:
    """Run, or go on with, the approved plan and write ``result.json`` in its work directory.

    That directory follows from the plan, so the ceiling is one for all runs of a plan."""
    root = root.resolve()
    binding = approved_binding(root)
    folder = root / WORK / f"first-fit-{plan_hash(binding['plan'])[:12]}"
    path = folder / "result.json"
    if path.exists():
        return path
    folder.mkdir(parents=True, exist_ok=True)
    stages = Stages(folder, binding, CEILING_HOURS)
    if stages.read("binding.npz") is None:
        stages.write("binding.npz", {})
    scored = load_rows(benchmark)
    limits = Limits(Budget(budget_seconds, time.monotonic()))
    fits = run_fits(scored, ORDER, stages, limits)
    result = result_of(fits, scored, binding, stages.spent() / 3600)
    result["finished_at"] = datetime.now(UTC).isoformat()
    text = json.dumps(result, indent=1, sort_keys=True, allow_nan=False) + "\n"
    temporary = path.with_name(".result.json")
    temporary.write_text(text, encoding="utf-8")
    temporary.replace(path)
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="first_fit_run", description=__doc__)
    parser.add_argument("what", choices=("plan", "fit"))
    parser.add_argument("--root", type=Path, default=Path())
    parser.add_argument("--benchmark", type=Path, default=LOCAL_DIR)
    parser.add_argument("--budget-seconds", type=float)
    options = parser.parse_args(argv)
    if options.what == "plan":
        plan = plan_of(options.root)
        shown = {"plan": plan, "plan_sha256": plan_hash(plan)}
        sys.stdout.write(json.dumps(shown, indent=1, sort_keys=True) + "\n")
        return 0
    try:
        path = fit(options.root, options.benchmark, options.budget_seconds)
    except StagesRemainError as left:
        sys.stderr.write(f"not finished: {left}. Run it again\n")
        return 3
    except NotApprovedError as refused:
        sys.stderr.write(f"refused: {refused}\n")
        return 2
    except (StoppedError, ComparisonRefusedError) as stopped:
        sys.stderr.write(f"stopped, and what is finished is kept: {stopped}\n")
        return 4
    sys.stdout.write(f"{path}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
