"""The first fit of E0, E1 and E2 to real rows, in stages (ADR-0097). It needs the owner's yes.

::

    python -m rupture.pipelines.first_fit_run plan
    python -m rupture.pipelines.first_fit_run fit --work-dir DIR --benchmark DIR

``plan`` prints what would run and its sha256. ``fit`` refuses to start, before it reads a row,
unless ``experiments/_first-fit/owner-approval.json`` is committed and names that sha256. Each start
of each model is one stage. Run ``fit`` again to go on; it exits 3 while stages remain.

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
from collections.abc import Mapping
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
from rupture.pipelines.calculated_comparison import git
from rupture.pipelines.completeness_curve_fit import quiet_rows
from rupture.pipelines.first_fit_order import ORDER, next_start, two_best_agree
from rupture.pipelines.recipe_comparison_run import Budget, Stages, StagesRemainError, package_hash
from rupture.pipelines.recorded_event_data import (
    FIT_END,
    RecordedRows,
    benchmark_region,
    load_before_cut,
    requires_cut,
    to_rows,
)
from rupture.pipelines.recorded_event_fit import (
    ETA,
    FIT_BOX,
    FREE,
    MAX_EVALUATIONS,
    SAME_MAXIMUM,
    SHARE,
    Model,
    Scored,
    best_of,
    climb,
    mean_productivity,
    names_of,
    score_of,
    start_after_e1,
)
from rupture.pipelines.recorded_event_inputs import scoring_inputs
from rupture.scoring.recorded_event.background import SmoothedBackground
from rupture.scoring.recorded_event.gradient import SIGMA, model_at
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
APPROVAL = FOLDER / "owner-approval.json"
SCHEMA = "first-fit/1.0.0"
DATASET = "SCEDC_20"
M_TOP = 8.95
CEILING_HOURS = 12.0
LEAST_FREE_DISK_GB = 4.0
COMMITTED = ("src", "uv.lock", CHOICE.as_posix(), APPROVAL.as_posix())
PACKAGES = ("numpy", "scipy")
MODELS: tuple[Model, ...] = ("E0", "E1", "E2")
NO_TAPER = "ln_tau"
"""The one bound at which a fit is still used: an endless taper is a model of its own."""
ANY = EtasParameters(
    log10_mu=-6.0, log10_k0=-2.0, a=1.0, log10_c=-2.0, omega=0.0, log10_tau=3.0, log10_d=0.0,
    gamma=1.0, rho=1.0,
)  # fmt: skip
"""A place holder: a fit replaces every parameter before the first pass."""


class NotApprovedError(RuntimeError):
    """The owner has not agreed, in git, to the plan this code would run."""


# ------------------------------------------------------------------ the plan and the yes
def plan_of(root: Path) -> dict[str, Any]:
    """Everything that decides what the run does. Its hash is what the owner approves."""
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
        "largest_number_of_passes": MAX_EVALUATIONS,
        "agreement_nats": SAME_MAXIMUM,
        "e2_is_fitted_if_e1_is_off_every_bound_but": [NO_TAPER, "ln_d"],
        "parameters_are_read_if_off_every_bound_but": [NO_TAPER],
        "ceiling_processor_hours": CEILING_HOURS,
    }


def plan_hash(plan: Mapping[str, Any]) -> str:
    return sha256_hex(json.dumps(plan, sort_keys=True))


def approved_binding(root: Path) -> dict[str, Any]:
    """What every stage is bound to, or a refusal. Reads no catalogue."""
    path = root / APPROVAL
    if not path.exists() or not git(root, "ls-files", "--", APPROVAL.as_posix()):
        msg = f"{APPROVAL} is not in git: the owner has not agreed to this run"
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
        "code": {
            "rupture": package_hash(),
            "python": platform.python_version(),
            "machine": platform.machine(),
            **{name: version(name) for name in PACKAGES},
        },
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
            raise RuntimeError(msg)
        self.budget.check(what)


def usable(fit: Mapping[str, Any]) -> bool:
    """A maximum that is off every bound, or on the taper's alone."""
    return fit["failure"] is None and set(fit["on_the_box"]) <= {NO_TAPER}


def gives_a_map(fit: Mapping[str, Any]) -> bool:
    """E1's background probabilities can weight E2's map: its taper or its ``d`` may be on a bound.

    ``d`` on its floor says that the kernel would be narrower than the locations allow. E1's values
    are not read then, but it is still the best E1 inside the declared box."""
    return fit["failure"] is None and set(fit["on_the_box"]) <= {NO_TAPER, "ln_d"}


def run_fits(
    scored: Scored, order: Mapping[str, str], stages: Stages, limits: Limits
) -> dict[str, dict[str, Any]]:
    """The starts of every model in order, each one stage, until two of the best agree. Whatever is
    on disk is not done again.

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
        while (name := next_start(order[model], out[model])) is not None:
            stage = f"{model}-{name}.npz"
            held = stages.read(stage)
            if held is None:
                limits.check(stages.folder, f"start {name} of {model}")
                with stages.timed():
                    if model not in base:
                        assert e1 is not None
                        base[model] = strengthened_etas_i(ANY, _background(e1, base["E1"], scored))
                    if name in "ab":
                        assert e1 is not None
                        x0 = start_after_e1(e1, reset_tau=name == "b")
                    else:
                        x0 = scored.start(name, model)
                    made = climb(base[model], x0, scored, FREE[model])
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
        "branching_ratio_under_this_magnitude_law": math.exp(x[1])
        * mean_productivity(q.alpha, law),
    }
    if x.size > SHARE:
        out |= {"w_b": 1.0 / (1.0 + math.exp(-x[SHARE])), "sigma_km": math.exp(x[SIGMA])}
    return out


def describe(model: str, fits: Mapping[str, Mapping[str, Any]], scored: Scored) -> dict[str, Any]:
    """One model's fit, without its score."""
    best = best_of(fits)
    top = fits[best]
    ends = sorted((score_of(f) for f in fits.values()), reverse=True)
    agree = two_best_agree(fits)
    state = "maximum supported by two starts"
    if top["failure"] is not None:
        state = "no fit: every start failed"
    elif not usable(top):
        state = "ended on a bound: no parameter value is read"
    elif not agree:
        state = "not settled: the two best starts disagree"
    settled = agree and usable(top)
    out: dict[str, Any] = {
        "state": state,
        "best_start": best,
        "on_a_bound": top["on_the_box"],
        "starts": {
            n: {
                "nats_below_the_best_start": ends[0] - score_of(f)
                if f["failure"] is None
                else None,
                "passes": f["evaluations"],
                "processor_seconds": f["processor_seconds"],
                "failure": f["failure"],
                "on_a_bound": f["on_the_box"],
            }
            for n, f in fits.items()
        },
    }
    if settled:
        x = np.asarray(top["x"], dtype=np.float64)
        out["parameters"] = in_units(x, scored.law)
        out["largest_slope_per_target"] = top["largest_slope_per_target"]
        out["free"] = list(names_of(max(FREE[model]) + 1))
    return out


def result_of(
    out: Mapping[str, Mapping[str, Any]], scored: Scored, binding: Mapping[str, Any], hours: float
) -> dict[str, Any]:
    return {
        "schema": SCHEMA,
        "binding": binding,
        "targets": scored.targets,
        "rows": len(scored.catalogue),
        "models": {m: describe(m, fits, scored) for m, fits in out.items()},
        "not_fitted": [m for m in MODELS if m not in out],
        "processor_hours": round(hours, 2),
        "what_this_is": (
            "Fits inside the training period. No forecast was made and no model was compared with "
            "another. Parameters are biased by known and unknown amounts and are not physical "
            "values (ADR-0092). Not an operational product."
        ),
    }


def fit(root: Path, benchmark: Path, work_dir: Path, budget_seconds: float | None) -> Path:
    """Run, or go on with, the approved plan and write ``result.json`` in the work directory."""
    binding = approved_binding(root)
    plan = binding["plan"]
    folder = work_dir / f"first-fit-{plan_hash(plan)[:12]}"
    folder.mkdir(parents=True, exist_ok=True)
    stages = Stages(folder, binding, CEILING_HOURS)
    if stages.read("binding.npz") is None:
        stages.write("binding.npz", {})
    scored = load_rows(benchmark)
    limits = Limits(Budget(budget_seconds, time.monotonic()))
    result = result_of(
        run_fits(scored, ORDER, stages, limits), scored, binding, stages.spent() / 3600
    )
    result["finished_at"] = datetime.now(UTC).isoformat()
    path = folder / "result.json"
    with path.open("x", encoding="utf-8") as file:
        file.write(json.dumps(result, indent=1, sort_keys=True, allow_nan=False) + "\n")
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="first_fit_run", description=__doc__)
    parser.add_argument("what", choices=("plan", "fit"))
    parser.add_argument("--root", type=Path, default=Path())
    parser.add_argument("--benchmark", type=Path, default=LOCAL_DIR)
    parser.add_argument("--work-dir", type=Path, default=Path("data/interim"))
    parser.add_argument("--budget-seconds", type=float)
    options = parser.parse_args(argv)
    if options.what == "plan":
        plan = plan_of(options.root)
        shown = {"plan": plan, "plan_sha256": plan_hash(plan)}
        sys.stdout.write(json.dumps(shown, indent=1, sort_keys=True) + "\n")
        return 0
    try:
        path = fit(options.root, options.benchmark, options.work_dir, options.budget_seconds)
    except StagesRemainError as left:
        sys.stderr.write(f"not finished: {left}. Run it again\n")
        return 3
    except NotApprovedError as refused:
        sys.stderr.write(f"refused: {refused}\n")
        return 2
    sys.stdout.write(f"{path}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
