"""The registered comparison of baseline recipes, from registration to result (ADR-0094).

One region is one experiment, ``experiments/era-aligned-v2-<region>``. ``rupture evaluate recipes``
calls :func:`run_comparison`, which works in stages under ``<work-dir>/<experiment>/``:

1. **Check** (:func:`check_ready`): the registration is committed and frozen, every field of its
   ``recipe_run`` block is what this code runs, and the code and committed fits are the ones in git.
   Reads no catalogue.
2. **Fits**: the catalogue has the registered hashes, every recipe is decided again and has its
   registered hash, and version 2 is fitted and must repeat version 1's fit (marks G1 to G3).
3. **Forecasts**, one file per window, for every arm and tail (G4 to G6). No target is read.
4. **Scores**, only once every window of every part is stored. Then ``result.json``, once.

Every stage file states the code, the plan and the inputs it was made from, and is refused under any
other. A stage holds rates per cell or fitted values. No file holds a catalogue row: the fit is kept
as its EM state, because a ``FitResult`` states the time of its first event.
"""

from __future__ import annotations

import inspect
import json
import platform
import time
from collections.abc import Iterator, Mapping
from contextlib import contextmanager, nullcontext
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from importlib.metadata import version
from pathlib import Path
from typing import Any

import numpy as np

import rupture
from rupture.adapters.forecasting.etas_expected import Resolution, expected_triggered_counts
from rupture.adapters.forecasting.etas_mizrahi import EM_TOLERANCE, MizrahiETAS
from rupture.adapters.forecasting.etas_repaired import (
    MODEL_ID_CELL,
    MODEL_ID_REPAIRED,
    FitPausedError,
)
from rupture.domain import Catalog, FitResult, Region, format_horizon
from rupture.domain.baseline_recipe import BaselineRecipeV2
from rupture.domain.common import sha256_hex
from rupture.domain.preregistration import RecipePart, RecipeRun
from rupture.pipelines import io
from rupture.pipelines.baseline_recipe import RecipeRefusedError
from rupture.pipelines.calculated_comparison import (
    NO_SIMULATION_NOISE,
    catalogue_content_hash,
    git,
    window_problems,
)
from rupture.pipelines.recipe_comparison import (
    V2,
    ReadyArm,
    WindowForecast,
    alarm_record,
    committed_fit,
    count_rule,
    decided_recipe,
    describe_pair,
    fit_record,
    forecast_window,
    issue_times,
    read_committed,
    ready_arm,
    refuse,
    refuse_other_decisions,
    refuse_other_fit,
    score_pair,
    tail_name,
    twin,
    window_targets,
)
from rupture.pipelines.repaired_baseline import CUTOFFS
from rupture.pipelines.repaired_compare import THRESHOLDS, sequence_blocks
from rupture.pipelines.repaired_v2 import (
    MODEL_ID_V2,
    MODEL_ID_V2_ARM,
    EraAlignedV2ETAS,
    decide_v2,
)
from rupture.pipelines.simulation_noise import REGIONS as CATALOGUES
from rupture.preregistration.ancestry import GitError, blob_at
from rupture.preregistration.check import PassedRegistration, require_passing
from rupture.preregistration.load import EXPERIMENTS_DIRNAME, RESULT_FILENAME

SCHEMA = "recipe-comparison/1.0.0"
HORIZON = timedelta(days=30)
EXPERIMENTS = {f"era-aligned-v2-{region}": region for region in ("nepal-himalaya", "turkiye-eaf")}
BASELINES = "baselines"
COMMITTED_INPUTS = ("src", "data/regions", BASELINES, "uv.lock")
PACKAGES = ("etas", "numpy", "pandas", "scipy", "shapely")
EM_MAX_ITERATIONS = 200
RAISED = 0.1

# name, recipe, model id, Mc shift. A part lists its arms in this order.
ARMS = (
    ("published", "published-recipe", MODEL_ID_CELL, 0.0),
    ("v1", "era-aligned-v1", MODEL_ID_REPAIRED, 0.0),
    ("v2", V2, MODEL_ID_V2, 0.0),
    ("v1+0.1", "era-aligned-v1", MODEL_ID_CELL, RAISED),
    ("v2+0.1", V2, MODEL_ID_V2_ARM, RAISED),
)
PAIRS = (("v2", "v1"), ("v2", "published"), ("v2+0.1", "v1+0.1"))
# name, fit cutoff, first issue, windows, and how many of ARMS. Türkiye at 2015 is left out: the
# calculated count refuses that fit.
SCHEDULES: dict[str, list[tuple[str, datetime, datetime, int, int]]] = {
    "nepal-himalaya": [
        ("P1", CUTOFFS[1], CUTOFFS[1], 55, 5),
        ("P2", CUTOFFS[0], CUTOFFS[0], 85, 3),
    ],
    "turkiye-eaf": [("P1", CUTOFFS[1], CUTOFFS[1], 55, 5)],
}
TARGET_EDGES = dict(THRESHOLDS[0].lowest)
NOT_YET_KNOWN = "computed on the private catalogue"


class StagesRemainError(RuntimeError):
    """The time budget is spent and everything finished is on disk: run it again to go on."""


# ------------------------------------------------------------------ what the code runs
def fixed_parts(root: Path, region_id: str) -> list[dict[str, Any]]:
    """The draft's parts for one region, with what the committed fits already say.

    A version 2 recipe's hash also covers its alarms, so only the private catalogue gives it.
    """
    out = []
    for name, cutoff, first_issue, n_windows, n_arms in SCHEDULES[region_id]:
        arms = []
        for arm_name, recipe, model_id, shift in ARMS[:n_arms]:
            path = committed_fit(root / BASELINES, region_id, cutoff, recipe, shift)
            if not path.exists():
                msg = f"the committed fit {path} is missing"
                raise refuse(msg)
            fit = FitResult.model_validate_json(path.read_text(encoding="utf-8"))
            stored = fit.diagnostics["recipe"]
            arms.append(
                {
                    "name": arm_name,
                    "recipe": recipe,
                    "model_id": model_id,
                    "mc_shift": shift,
                    "mc": stored["mc"],
                    "era_start": stored["era_start"],
                    "recipe_hash": NOT_YET_KNOWN
                    if recipe == V2
                    else fit.diagnostics["recipe_hash"],
                    "parameter_snapshot_hash": fit.parameter_snapshot_hash,
                }
            )
        names = {a["name"] for a in arms}
        out.append(
            {
                "name": name,
                "fit_cutoff": f"{cutoff:%Y-%m-%dT%H:%M:%SZ}",
                "first_issue": f"{first_issue:%Y-%m-%dT%H:%M:%SZ}",
                "n_windows": n_windows,
                "refit": "none",
                "arms": arms,
                "pairs": [list(p) for p in PAIRS if set(p) <= names],
            }
        )
    return out


def running_numerics() -> dict[str, Any]:
    """The numerical settings in force, read from the code that uses them."""
    rtol = inspect.signature(expected_triggered_counts).parameters["rtol"].default
    return {
        "count_rtol": rtol,
        **asdict(Resolution()),
        "map_jitter_deg": MizrahiETAS().gaussian_scale,
        "em_tolerance": EM_TOLERANCE,
        "em_max_iterations": EM_MAX_ITERATIONS,
    }


def fixed_run(root: Path, region_id: str) -> dict[str, Any]:
    """Every field that is not the owner's, as ``recipe_run`` must state it."""
    return {
        "catalog_event_hash": CATALOGUES[region_id].catalog_event_hash,
        "parts": fixed_parts(root, region_id),
        "count_method": "calculated",
        "numerics": running_numerics(),
    }


def differences(declared: Any, runs: Any, where: str) -> list[str]:
    """Every place where a registered value is not the one that runs."""
    if runs == NOT_YET_KNOWN:
        return []
    if isinstance(runs, dict):
        return [
            line
            for key, value in runs.items()
            for line in differences(declared.get(key), value, f"{where}.{key}")
        ]
    if isinstance(runs, list) and isinstance(declared, list) and len(runs) == len(declared):
        return [
            line
            for i, pair in enumerate(zip(declared, runs, strict=True))
            for line in differences(*pair, f"{where}[{i}]")
        ]
    return [] if declared == runs else [f"{where} is {declared}, runs {runs}"]


# ------------------------------------------------------------------ before any catalogue is read
@dataclass(frozen=True, slots=True)
class Ready:
    """A registered comparison that may be run, and what every stage of it is bound to."""

    root: Path
    experiment: str
    registration: PassedRegistration
    run: RecipeRun
    region: Region
    horizon: timedelta
    binding: Mapping[str, Any]


def check_ready(root: Path, experiment: str) -> Ready:
    """The plan of a committed registration, or a refusal. Reads no catalogue."""
    if experiment not in EXPERIMENTS:
        msg = f"unknown experiment; one of: {', '.join(EXPERIMENTS)}"
        raise refuse(msg)
    region_id = EXPERIMENTS[experiment]
    registration = require_passing(root, experiment)
    record = registration.record
    run = record.recipe_run
    if run is None:
        msg = f"{experiment}: the registration has no recipe_run block and does not say how to run"
        raise refuse(msg)
    region = io.load_region(root / "data" / "regions" / region_id).model_copy(
        update={"target_min_magnitude": TARGET_EDGES[region_id]}
    )
    problems = window_problems(record, region, HORIZON)
    problems += differences(run.model_dump(mode="json"), fixed_run(root, region_id), "recipe_run")
    for part in run.parts:
        end = issue_times(part, HORIZON)[-1] + HORIZON
        if record.as_of < end:
            problems.append(f"part {part.name} ends {end}, after the registered as_of")
        for arm in part.arms:
            if arm.recipe == V2:
                twin(part, arm)
    for tail in run.tails:
        count_rule(run, tail).settings()
        largest = tail.maximum_magnitude
        if largest != "unbounded" and (
            largest <= TARGET_EDGES[region_id] or abs(largest * 10 - round(largest * 10)) > 1e-9
        ):
            problems.append(
                f"maximum magnitude {largest} is not the centre of a 0.1 bin above the target edge "
                f"{TARGET_EDGES[region_id]}"
            )
    if (root / EXPERIMENTS_DIRNAME / experiment / RESULT_FILENAME).exists():
        problems.append("it already has a result, which is never overwritten")
    fits, unsafe = _committed_inputs(root, region_id, run)
    problems += unsafe
    if problems:
        msg = f"{experiment}: this is not the registered comparison: " + "; ".join(problems)
        raise refuse(msg)
    binding = {
        "code": {
            "rupture": package_hash(),
            "python": platform.python_version(),
            "machine": platform.machine(),
            **{name: version(name) for name in PACKAGES},
        },
        "plan": {
            "experiment": experiment,
            "registration_sha256": registration.sha256,
            "registration_commit": registration.registration_commit,
        },
        "inputs": {
            "catalog_event_hash": run.catalog_event_hash,
            "catalog_content_hash": run.catalog_content_hash,
            "region": region.content_hash(),
            "fits": fits,
        },
    }
    return Ready(root, experiment, registration, run, region, HORIZON, binding)


def _committed_inputs(
    root: Path, region_id: str, run: RecipeRun
) -> tuple[dict[str, str], list[str]]:
    """The committed fits' hashes, and why the code or an input is not the one in git."""
    problems = []
    if modified := git(root, "status", "--porcelain", "--", *COMMITTED_INPUTS):
        problems.append(f"uncommitted inputs:\n{modified}")
    if not _runs_from(root):
        problems.append(f"the code that would run is not the one in {root}")
    fits = {}
    for part, arm in ((p, a) for p in run.parts for a in p.arms):
        path = committed_fit(root / BASELINES, region_id, part.fit_cutoff, arm.recipe, arm.mc_shift)
        relative = path.relative_to(root).as_posix()
        if not _is_committed(root, path):  # git status does not list an ignored file
            problems.append(f"{relative} is not the file in git")
            continue
        fits[relative] = sha256_hex(path.read_bytes())
    return fits, problems


def _runs_from(root: Path) -> bool:
    return Path(rupture.__file__).resolve().is_relative_to((root / "src").resolve())


def _is_committed(root: Path, path: Path) -> bool:
    try:
        return blob_at(root, "HEAD", path.relative_to(root).as_posix()) == path.read_bytes()
    except (GitError, OSError):
        return False


def package_hash() -> str:
    """sha256 over every Python file of the package that is running."""
    package = Path(rupture.__file__).resolve().parent
    return sha256_hex(
        "\n".join(
            f"{path.relative_to(package).as_posix()} {sha256_hex(path.read_bytes())}"
            for path in sorted(package.rglob("*.py"))
        )
    )


# ------------------------------------------------------------------ stages on disk
def _stage_hash(name: str, record: Any, arrays: Mapping[str, Any]) -> str:
    """Over the stage's own name, its record, and each array's bytes, shape and type."""
    held = {
        k: [sha256_hex(np.ascontiguousarray(v).tobytes()), list(v.shape), str(v.dtype)]
        for k, v in arrays.items()
    }
    return sha256_hex(json.dumps([name, record, held], sort_keys=True))


class Stages:
    """Files under one experiment's work directory, each bound to code, plan and inputs."""

    def __init__(self, folder: Path, binding: Mapping[str, Any], ceiling_hours: float) -> None:
        self.folder = folder
        self.binding = json.loads(json.dumps(binding))
        self.ceiling = ceiling_hours * 3600.0
        self._clock = folder / "processor_seconds.json"

    def _refuse_other(self, path: Path, held: Any) -> None:
        if held == self.binding:
            return
        held = held if isinstance(held, dict) else {}
        differ = [k for k in self.binding if held.get(k) != self.binding[k]]
        msg = f"{path} was made under another {' and '.join(differ)}. Use another --work-dir"
        raise refuse(msg)

    def write(self, name: str, record: Mapping[str, Any], **arrays: Any) -> None:
        path = self.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        stated = {"binding": self.binding, "record": record}
        stated["sha256"] = _stage_hash(name, record, arrays)
        temporary = path.with_name(f".{path.name}")
        with temporary.open("wb") as file:
            np.savez_compressed(file, stated=np.array(json.dumps(stated, sort_keys=True)), **arrays)
        temporary.replace(path)

    def read(self, name: str) -> tuple[dict[str, Any], dict[str, Any]] | None:
        """The record and arrays of a finished stage, None if it is not there, or a refusal."""
        path = self.folder / name
        if not path.exists():
            return None
        try:
            with np.load(path) as held:
                stated = json.loads(str(held["stated"]))
                arrays = {k: held[k] for k in held.files if k != "stated"}
        except Exception as exc:
            msg = f"{path} cannot be read ({exc!r}). Move it away"
            raise refuse(msg) from exc
        self._refuse_other(path, stated.get("binding"))
        if stated.get("sha256") != _stage_hash(name, stated.get("record"), arrays):
            msg = f"{path} is not stage {name} as it was written: moved or altered. Move it away"
            raise refuse(msg)
        return stated["record"], arrays

    def spent(self) -> float:
        if not self._clock.exists():
            return 0.0
        return float(json.loads(self._clock.read_text(encoding="utf-8"))["seconds"])

    @contextmanager
    def timed(self) -> Iterator[None]:
        """Count processor time against the registered ceiling, over every run of the experiment."""
        if self.spent() >= self.ceiling:
            msg = f"the registered ceiling of {self.ceiling / 3600:g} processor hours is reached"
            raise refuse(msg)
        began = time.process_time()
        try:
            yield
        finally:
            self.folder.mkdir(parents=True, exist_ok=True)
            seconds = self.spent() + time.process_time() - began
            temporary = self._clock.with_name(f".{self._clock.name}")
            temporary.write_text(json.dumps({"seconds": seconds}) + "\n", encoding="utf-8")
            temporary.replace(self._clock)


@dataclass(frozen=True, slots=True)
class Budget:
    """Wall-clock seconds this call may start work in. None is no limit."""

    seconds: float | None
    began: float

    def left(self) -> float:
        if self.seconds is None:
            return float("inf")
        return self.seconds - (time.monotonic() - self.began)

    def check(self, what: str) -> None:
        if self.left() <= 0.0:
            raise StagesRemainError(what)


# ------------------------------------------------------------------ the run
def load_registered(ready: Ready, catalogs_dir: Path) -> Catalog:
    """The catalogue, if it is the registered one and covers every window (G1)."""
    catalog = io.load_catalog(catalogs_dir / ready.region.id)
    found = (catalog.event_hash(), catalogue_content_hash(catalog))
    if found != (ready.run.catalog_event_hash, ready.run.catalog_content_hash):
        msg = (
            f"G1: the catalogue in {catalogs_dir} is not the registered one: event hash "
            f"{found[0]}, content hash {found[1]}"
        )
        raise refuse(msg)
    end = max(issue_times(p, ready.horizon)[-1] for p in ready.run.parts) + ready.horizon
    covered = catalog.bounds.end_time if catalog.bounds else catalog.max_origin_time()
    if covered is None or covered < end:
        msg = f"the catalogue ends before the last window does, at {end.isoformat()}"
        raise refuse(msg)
    return catalog


def _fit_v2(  # noqa: PLR0917 - internal
    ready: Ready,
    part: RecipePart,
    name: str,
    recipe: BaselineRecipeV2,
    committed: FitResult,
    catalog: Catalog,
    stages: Stages,
    budget: Budget,
) -> tuple[FitResult, float]:
    """Version 2's own fit. Kept as its EM state, from which it is rebuilt exactly."""
    arm = next(a for a in part.arms if a.name == name)
    stage = f"fits/{part.name}-{name}.npz"
    done = stages.read(stage)
    state = stages.folder / "fits" / f"{part.name}-{name}.em.json"
    if done is None and state.exists():
        # a paused fit: its state names its events and start; the code and plan are in the marker
        if stages.read(f"fits/{part.name}-{name}.started.npz") is None:
            msg = f"{state} does not say what it was made from. Move it away"
            raise refuse(msg)
    elif done is None:
        stages.write(f"fits/{part.name}-{name}.started.npz", {"arm": name})
    left = budget.left()
    model = EraAlignedV2ETAS(
        recipe,
        checkpoint=state,
        max_iterations=ready.run.numerics.em_max_iterations,
        max_seconds=max(left, 1e-9) if left != float("inf") else 1e12,
    )
    try:
        # a finished fit is rebuilt from its state in one step, whatever the ceiling
        with stages.timed() if done is None else nullcontext():
            fit = model.fit_recipe(catalog, ready.region)
    except FitPausedError as exc:
        what = f"the fit of {name} at {part.fit_cutoff:%Y-%m-%d} is paused"
        raise StagesRemainError(what) from exc
    except ValueError as exc:
        msg = f"{name} at {part.fit_cutoff.isoformat()} cannot be fitted: {exc}"
        raise refuse(msg) from exc
    gap = refuse_other_fit(arm, fit, committed)
    record = {"arm": name, "parameters": fit.parameters, "largest_gap_to_version_1": gap}
    if done is None:
        stages.write(stage, record)
    elif done[0] != record:
        msg = f"{state} no longer gives the fit it gave before. Move the work directory away"
        raise refuse(msg)
    return fit, gap


def ready_part(
    ready: Ready, part: RecipePart, catalog: Catalog, stages: Stages, budget: Budget
) -> tuple[dict[str, ReadyArm], float]:
    """Every arm of a part decided, loaded or fitted, and checked (G2, G3 and every law)."""
    region = ready.region
    recipes = {a.name: decided_recipe(a, catalog, region, part.fit_cutoff) for a in part.arms}
    held = {
        a.name: read_committed(
            committed_fit(ready.root / BASELINES, region.id, part.fit_cutoff, a.recipe, a.mc_shift),
            a,
            catalog,
            region,
        )
        for a in part.arms
    }
    arms: dict[str, ReadyArm] = {}
    gap = 0.0
    for arm in part.arms:
        fit, recipe = held[arm.name], recipes[arm.name]
        if isinstance(recipe, BaselineRecipeV2):
            refuse_other_decisions(arm, recipe, recipes[twin(part, arm).name])
            fit, found = _fit_v2(ready, part, arm.name, recipe, fit, catalog, stages, budget)
            gap = max(gap, found)
        arms[arm.name] = ready_arm(arm, recipe, fit, catalog, region, ready.run, ready.horizon)
    return arms, gap


def _window_stage(part: RecipePart, k: int) -> str:
    return f"windows/{part.name}/{k:03d}.npz"


def stored_window(
    stages: Stages, part: RecipePart, k: int, at: datetime, keys: tuple[str, ...]
) -> WindowForecast | None:
    """A finished window, if it is the one issued at ``at`` for the plan's tails and arms."""
    held = stages.read(_window_stage(part, k))
    if held is None:
        return None
    record, arrays = held
    if record["issue_time"] != at.isoformat() or tuple(record["keys"]) != keys:
        msg = f"{_window_stage(part, k)} holds another window, tail or arm than the plan's"
        raise refuse(msg)
    return WindowForecast(
        keys=tuple(record["keys"]),
        rates=arrays["rates"],
        laws=arrays["laws"],
        background_gap=record["background_gap"],
        triggered_gap=record["triggered_gap"],
    )


def run_comparison(
    root: Path,
    experiment: str,
    *,
    catalogs_dir: Path,
    work_dir: Path,
    budget_seconds: float | None = None,
) -> Path:
    """Run, or go on with, one registered comparison and write its ``result.json`` once."""
    budget = Budget(budget_seconds, time.monotonic())
    ready = check_ready(root, experiment)
    run = ready.run
    stages = Stages(work_dir / experiment, ready.binding, run.max_processor_hours)
    # refuse an old folder before anything is computed in it
    if stages.read("binding.npz") is None:
        stages.write("binding.npz", {})
    catalog = load_registered(ready, catalogs_dir)
    arms: dict[str, dict[str, ReadyArm]] = {}
    fit_gap = 0.0
    for part in run.parts:
        budget.check(f"the fits of {part.name} remain")
        arms[part.name], gap = ready_part(ready, part, catalog, stages, budget)
        fit_gap = max(fit_gap, gap)
    forecasts: dict[str, list[WindowForecast]] = {}
    for part in run.parts:
        forecasts[part.name] = []
        keys = tuple(f"{tail_name(t)}/{a.name}" for t in run.tails for a in part.arms)
        for k, at in enumerate(issue_times(part, ready.horizon)):
            made = stored_window(stages, part, k, at, keys)
            if made is None:
                budget.check(f"window {k + 1} of {part.n_windows} of {part.name} is next")
                with stages.timed():
                    made = forecast_window(
                        catalog, ready.region, part, arms[part.name], run, at, ready.horizon
                    )
                stages.write(
                    _window_stage(part, k),
                    {
                        "issue_time": at.isoformat(),
                        "keys": list(made.keys),
                        "background_gap": made.background_gap,
                        "triggered_gap": made.triggered_gap,
                    },
                    rates=made.rates,
                    laws=made.laws,
                )
            forecasts[part.name].append(made)
    # nothing above this line has read a target
    everything = [f for made in forecasts.values() for f in made]
    payload = {
        "schema": SCHEMA,
        "experiment_id": experiment,
        "registration": {
            "registration_commit": ready.registration.registration_commit,
            "sha256": ready.registration.sha256,
            "ancestry": str(ready.registration.ancestry),
        },
        "code_commit": git(root, "rev-parse", "HEAD"),
        "binding": ready.binding,
        "recipe_run": run.model_dump(mode="json"),
        "counts": {
            "method": "calculated",
            "definition": "the mean of the ETAS continuation, calculated (ADR-0077)",
            "background_parents": run.background_parents,
            "simulation_noise": NO_SIMULATION_NOISE,
        },
        "horizon": format_horizon(ready.horizon),
        "lowest_target_edge": ready.region.target_min_magnitude,
        "marks": {
            "G1 catalogue": "the registered hashes",
            "G2 largest parameter difference from version 1": fit_gap,
            "G3 committed fits": "in git, registered, and trained on this catalogue",
            "G4 largest relative background gap": max(f.background_gap for f in everything),
            "G4 largest relative triggered gap": max(f.triggered_gap for f in everything)
            if run.background_parents == "uniform"
            else "not applicable: smoothed parents move with the map; sources and parameters equal",
            "G5 histories": "every history ends before its issue time",
            "G6 refused counts": 0,
        },
        "parts": {
            p.name: scored_part(catalog, ready, p, arms[p.name], forecasts[p.name])
            for p in run.parts
        },
        "judging_rule": run.judging_rule,
        "note": "Rupture research output, not an operational alert. A description, not a verdict.",
    }
    path = root / EXPERIMENTS_DIRNAME / experiment / RESULT_FILENAME
    text = json.dumps(payload, indent=1, sort_keys=True, allow_nan=False) + "\n"
    with path.open("x", encoding="utf-8") as file:  # never over an existing result
        file.write(text)
    return path


def scored_part(
    catalog: Catalog,
    ready: Ready,
    part: RecipePart,
    arms: Mapping[str, ReadyArm],
    forecasts: list[WindowForecast],
) -> dict[str, Any]:
    """Every pair under every tail, with the alarms of both arms beside each number."""
    times = issue_times(part, ready.horizon)
    targets = [window_targets(catalog, ready.region, at, ready.horizon) for at in times]
    spans = [(at, at + ready.horizon) for at in times]
    blocks = [b["windows"] for b in sequence_blocks(catalog, ready.region, spans)]
    tails: dict[str, Any] = {}
    for i, tail in enumerate(ready.run.tails):
        name = tail_name(tail)
        totals = {}
        for arm in part.arms:
            k = forecasts[0].keys.index(f"{name}/{arm.name}")
            totals[arm.name] = float(sum(f.rates[k].sum() * f.laws[k].sum() for f in forecasts))
        pairs = {}
        for first, second in part.pairs:
            rows = [
                score_pair(at, made, seen, f"{name}/{first}", f"{name}/{second}")
                for at, made, seen in zip(times, forecasts, targets, strict=True)
            ]
            pairs[f"{first} minus {second}"] = {
                **describe_pair(rows, blocks),
                "alarms": {a: alarm_record(arms[a]) for a in (first, second)},
            }
        tails[name] = {
            "role": "primary" if i == 0 else "beside the primary",
            "expected_events": totals,
            "pairs": pairs,
        }
    return {
        "fit_cutoff": part.fit_cutoff.isoformat(),
        "windows": part.n_windows,
        "target_events": int(sum(t.cells.size for t in targets)),
        "events_outside_every_cell": int(sum(t.outside for t in targets)),
        "events_without_mw": int(sum(t.unsized for t in targets)),
        "sequence_blocks": [[times[w].isoformat() for w in b] for b in blocks],
        "fits": {a.name: fit_record(arms[a.name]) for a in part.arms},
        "tails": tails,
    }


# ------------------------------------------------------------------ before registering
def registration_inputs(root: Path, region_id: str, catalogs_dir: Path) -> dict[str, Any]:
    """What a registration has to state and only the catalogue can give. Fits and scores nothing.

    Decides version 2's recipes from the events before each cutoff, which is what sets their alarms.
    """
    catalog = io.load_catalog(catalogs_dir / region_id)
    if (found := catalog.event_hash()) != CATALOGUES[region_id].catalog_event_hash:
        msg = f"the catalogue in {catalogs_dir} is not the published one: event hash {found}"
        raise refuse(msg)
    region = io.load_region(root / "data" / "regions" / region_id)
    recipes: dict[str, Any] = {}
    for part in fixed_parts(root, region_id):
        cutoff = datetime.fromisoformat(part["fit_cutoff"])
        for arm in part["arms"]:
            if arm["recipe"] != V2:
                continue
            try:
                recipe = decide_v2(catalog, region, cutoff, mc_shift=arm["mc_shift"])
            except RecipeRefusedError as exc:
                raise refuse(str(exc)) from exc
            alarms = recipe.lowest_bin_alarm, recipe.recent_step_alarm
            recipes[f"{part['name']} {arm['name']}"] = {
                "recipe_hash": recipe.content_hash(),
                "mc": recipe.mc,
                "same_mc_and_start_as_version_1": recipe.mc == arm["mc"]
                and recipe.model_dump(mode="json")["era_start"] == arm["era_start"],
                "lowest_bin_alarm": None if alarms[0] is None else alarms[0].isoformat(),
                "recent_step_alarm": None if alarms[1] is None else alarms[1].isoformat(),
            }
    return {
        "region_id": region_id,
        "catalog_event_hash": found,
        "catalog_content_hash": catalogue_content_hash(catalog),
        "version_2_recipes": recipes,
    }
