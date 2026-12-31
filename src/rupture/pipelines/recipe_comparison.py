"""Baseline recipes compared on calculated counts: arms, marks, forecasts and scores (ADR-0094).

The arms are the published recipe, ``era-aligned-v1`` and ``era-aligned-v2``, each at a declared Mc.
Every forecast is the calculated mean (ADR-0077); nothing here can simulate. The registration, the
stages on disk and the result file are :mod:`rupture.pipelines.recipe_comparison_run`'s.

**What stops a run.** A recipe, law or window that is refused stops all of it, by
:class:`~rupture.pipelines.calculated_comparison.ComparisonRefusedError`. One thing is reported
instead: a target where a forecast's rate is zero makes that window's score, and every total that
holds it, ``null`` and named. It is never dropped and no floor is added (ADR-0089 decision 5).

**The marks** G1 to G6 are those of ``experiments/_drafts/era-aligned-v2-exploratory.md``, with the
thresholds of ``era-aligned-v2-runner-plan.md`` beside it.

**The terms.** A window's difference is a count term plus a conditional term, as in
:mod:`rupture.pipelines.calculated_comparison`. A grid here is a rate per cell times one magnitude
law, so the conditional term splits exactly into a place term and a magnitude term.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from rupture.adapters.forecasting.etas_mizrahi import (
    PARAMETER_KEYS,
    gr_bin_probabilities,
    smoothed_background_mass,
)
from rupture.adapters.forecasting.etas_repaired import RecipeETAS, model_for
from rupture.adapters.forecasting.grid import Lattice, build_lattice, magnitude_bin_indices
from rupture.domain import Catalog, EventType, FitResult, Region
from rupture.domain.baseline_recipe import BaselineRecipe, BaselineRecipeV2
from rupture.domain.preregistration import MagnitudeTail, RecipeArm, RecipePart, RecipeRun
from rupture.pipelines.baseline_recipe import AS_PUBLISHED, FULL_REPAIR, RecipeRefusedError, decide
from rupture.pipelines.calculated_comparison import (
    NOT_JUDGED,
    ComparisonRefusedError,
    CountRule,
    check_law,
    issue,
    pooling,
    window_difference,
)
from rupture.pipelines.repaired_baseline import FIT_FILE, Cell
from rupture.pipelines.repaired_v2 import EraAlignedV2ETAS, alarms_at, decide_v2

FloatArray = npt.NDArray[np.float64]
Recipe = BaselineRecipe | BaselineRecipeV2

PARAMETER_TOLERANCE = 1e-6  # G2, absolute
COUNT_TOLERANCE = 1e-9  # G4, relative
OUTER_PRODUCT_TOLERANCE = 1e-12  # a stored forecast must rebuild its grid
TERMS = ("nats", "count_term", "conditional_term", "place_term", "magnitude_term")
V2 = "era-aligned-v2"
# the decisions version 2 must share with version 1 (G2)
SHARED_DECISIONS = ("mc", "era_start", "cut_edge", "law_edge", "b_value", "target_floor")


def refuse(message: str) -> ComparisonRefusedError:
    return ComparisonRefusedError(message)


def count_rule(run: RecipeRun, tail: MagnitudeTail) -> CountRule:
    largest = tail.maximum_magnitude
    return CountRule(
        background_parents=run.background_parents,
        maximum_magnitude=None if largest == "unbounded" else float(largest),
        max_branching_ratio=tail.max_branching_ratio,
        max_horizon_branching_ratio=tail.max_horizon_branching_ratio,
    )


def tail_name(tail: MagnitudeTail) -> str:
    largest = tail.maximum_magnitude
    return "unbounded" if largest == "unbounded" else f"max-{float(largest):g}"


def issue_times(part: RecipePart, horizon: timedelta) -> list[datetime]:
    return [part.first_issue + k * horizon for k in range(part.n_windows)]


def twin(part: RecipePart, arm: RecipeArm) -> RecipeArm:
    """The version 1 arm whose decisions, fit and triggered counts a version 2 arm must have."""
    for other in part.arms:
        if other.recipe == "era-aligned-v1" and other.mc_shift == arm.mc_shift:
            return other
    msg = f"part {part.name}: {arm.name} has no version 1 arm at the same Mc to be held against"
    raise refuse(msg)


# ------------------------------------------------------------------ recipes and fits
def committed_fit(
    baselines: Path, region_id: str, cutoff: datetime, recipe: str, mc_shift: float
) -> Path:
    """Where the fit an arm names is kept. A version 2 arm names its version 1 twin's."""
    label = "---" if recipe == "published-recipe" else "EVA"
    return Cell(region_id, cutoff, label, mc_shift).directory(baselines) / FIT_FILE


def decided_recipe(arm: RecipeArm, catalog: Catalog, region: Region, cutoff: datetime) -> Recipe:
    """The arm's recipe decided again from events before the cutoff, and held to its declaration."""
    try:
        if arm.recipe == "published-recipe":
            recipe: Recipe = decide(
                catalog,
                region,
                cutoff,
                switches=AS_PUBLISHED,
                published_mc=arm.mc,
                mc_shift=arm.mc_shift,
            )
        elif arm.recipe == "era-aligned-v1":
            recipe = decide(catalog, region, cutoff, switches=FULL_REPAIR, mc_shift=arm.mc_shift)
        else:
            recipe = decide_v2(catalog, region, cutoff, mc_shift=arm.mc_shift)
    except RecipeRefusedError as exc:
        msg = f"{arm.name} at {cutoff.isoformat()}: the rule refuses this catalogue: {exc}"
        raise refuse(msg) from exc
    found = {
        "mc": recipe.mc,
        "era_start": recipe.era_start,
        "recipe_hash": recipe.content_hash(),
    }
    wrong = [
        f"{name} is {value}, registered {getattr(arm, name)}"
        for name, value in found.items()
        if value != getattr(arm, name)
    ]
    if wrong:
        msg = f"{arm.name} at {cutoff.isoformat()} is not the registered recipe: {'; '.join(wrong)}"
        raise refuse(msg)
    return recipe


@dataclass(frozen=True, slots=True)
class ReadyArm:
    """One arm with its fit loaded once per magnitude tail."""

    arm: RecipeArm
    recipe: Recipe
    fit: FitResult
    models: Mapping[str, RecipeETAS]
    alarms: tuple[datetime | None, datetime | None]
    laws: Mapping[str, dict[str, Any]]


def read_committed(path: Path, arm: RecipeArm, catalog: Catalog, region: Region) -> FitResult:
    """A committed fit, if it is the registered one and was trained on this catalogue (G3)."""
    fit = FitResult.model_validate_json(path.read_text(encoding="utf-8"))
    if fit.parameter_snapshot_hash != arm.parameter_snapshot_hash:
        msg = f"{arm.name}: {path} holds {fit.parameter_snapshot_hash}, not the registered fit"
        raise refuse(msg)
    stored = fit.diagnostics.get("recipe_hash")
    if arm.recipe != V2 and stored != arm.recipe_hash:
        msg = f"{arm.name}: {path} was made under recipe {stored}, registered {arm.recipe_hash}"
        raise refuse(msg)
    kind = model_for(BaselineRecipe.model_validate(fit.diagnostics["recipe"]))
    trained = kind.training_slice(catalog, region, fit.fit_cutoff, fit.mc).event_hash()
    if trained != fit.training_catalog_hash:
        msg = f"{arm.name}: {path} was trained on other events than this catalogue holds"
        raise refuse(msg)
    return fit


def refuse_other_fit(arm: RecipeArm, made: FitResult, committed: FitResult) -> float:
    """G2: version 2's fit is version 1's. Returns the largest parameter difference."""
    if made.converged is not True:
        msg = f"{arm.name}: the fit did not converge ({made.diagnostics.get('converged_reason')})"
        raise refuse(msg)
    if made.training_catalog_hash != committed.training_catalog_hash or made.mc != committed.mc:
        msg = f"{arm.name}: its fit used other events or another Mc than the version 1 fit"
        raise refuse(msg)
    gaps = {k: abs(made.parameters[k] - committed.parameters[k]) for k in PARAMETER_KEYS}
    wrong = {k: v for k, v in gaps.items() if not v <= PARAMETER_TOLERANCE}
    if wrong:
        msg = f"G2: {arm.name} does not repeat the version 1 fit to {PARAMETER_TOLERANCE}: {wrong}"
        raise refuse(msg)
    return max(gaps.values())


def refuse_other_decisions(arm: RecipeArm, new: Recipe, old: Recipe) -> None:
    differ = [n for n in SHARED_DECISIONS if getattr(new, n) != getattr(old, n)]
    if differ:
        msg = f"G2: {arm.name} decides another {', '.join(differ)} than version 1"
        raise refuse(msg)


def ready_arm(  # noqa: PLR0917 - everything one arm needs
    arm: RecipeArm,
    recipe: Recipe,
    fit: FitResult,
    catalog: Catalog,
    region: Region,
    run: RecipeRun,
    horizon: timedelta,
) -> ReadyArm:
    """The fit loaded under every tail, and its law checked under each, before any forecast."""
    if fit.model_id != arm.model_id:
        msg = f"{arm.name}: the fit is {fit.model_id}, registered {arm.model_id}"
        raise refuse(msg)
    lowest = region.target_min_magnitude
    if recipe.law_edge > lowest + 1e-9:
        msg = f"{arm.name}: its law starts at {recipe.law_edge}, above the lowest target {lowest}"
        raise refuse(msg)
    models: dict[str, RecipeETAS] = {}
    laws: dict[str, dict[str, Any]] = {}
    for tail in run.tails:
        rule = count_rule(run, tail)
        bounded = recipe.model_copy(update={"m_max": rule.maximum_magnitude})
        model: RecipeETAS = (
            EraAlignedV2ETAS(bounded)
            if isinstance(bounded, BaselineRecipeV2)
            else model_for(bounded, array_steps=True)
        )
        model.load_fit(fit, region)
        if model.gaussian_scale != run.numerics.map_jitter_deg:
            msg = f"the map is smoothed by {model.gaussian_scale} deg, not as registered"
            raise refuse(msg)
        name = tail_name(tail)
        try:
            laws[name] = check_law(fit, region, rule, horizon)
        except ComparisonRefusedError as exc:
            msg = f"G6: {arm.name}, tail {name}: {exc}"
            raise refuse(msg) from exc
        models[name] = model
    alarms = alarms_at(catalog, region, recipe.design_cutoff, recipe.mc, recipe.era_start)
    if isinstance(recipe, BaselineRecipeV2) and alarms != (
        recipe.lowest_bin_alarm,
        recipe.recent_step_alarm,
    ):
        msg = f"{arm.name}: its alarms are not the ones in its recipe"
        raise refuse(msg)
    return ReadyArm(arm, recipe, fit, models, alarms, laws)


# ------------------------------------------------------------------ forecasts
@dataclass(frozen=True, slots=True)
class WindowForecast:
    """Rates per cell above each arm's own edge, and its magnitude law, for one window.

    ``keys`` are ``tail/arm``. The grid is ``outer(rates, law)``. Holds nothing about targets.
    """

    keys: tuple[str, ...]
    rates: FloatArray
    laws: FloatArray
    background_gap: float
    triggered_gap: float


@dataclass(frozen=True, slots=True)
class _Issued:
    rates: FloatArray
    law: FloatArray
    background: FloatArray
    sources: Any


def _issue_one(  # noqa: PLR0917 - internal
    model: RecipeETAS,
    catalog: Catalog,
    region: Region,
    lattice: Lattice,
    at: datetime,
    horizon: timedelta,
    rule: CountRule,
) -> _Issued:
    history = model.history_for(catalog, at)
    latest = history.max_origin_time()
    if latest is None or latest >= at:  # G5
        msg = f"G5: the history of {at.isoformat()} is empty or reaches the issue time"
        raise refuse(msg)
    grid = issue(model, history, at, horizon, rule)  # refuses a simulated grid
    if grid.cell_origins != lattice.origins:
        msg = f"{grid.id} is not on the region's cells"
        raise refuse(msg)
    fit = model.fit_result
    if fit is None:  # pragma: no cover - issue() has refused this
        raise refuse("no fit")
    top = None if model.m_max is None else model.m_max + region.magnitude_bin_width / 2
    lower = fit.mc - region.magnitude_bin_width / 2
    law = gr_bin_probabilities(fit.parameters["beta"], lower, grid.magnitude_bin_edges, top)
    counts = np.asarray(grid.counts(), dtype=np.float64)
    rates = np.asarray(counts.sum(axis=1) / law.sum(), dtype=np.float64)
    off = np.abs(counts - np.outer(rates, law)).max()
    if not off <= OUTER_PRODUCT_TOLERANCE * counts.max():
        msg = f"{grid.id} is not a rate per cell times the fitted magnitude law"
        raise refuse(msg)
    # the same state the grid was made from: the model keeps its last one
    state = model.issuance_state(model._inside_region(history, region), at)
    total = 10.0 ** fit.parameters["log10_mu"] * state.area_km2 * (horizon / timedelta(days=1))
    background = total * smoothed_background_mass(
        lattice,
        state.background_lats,
        state.background_lons,
        state.background_weights,
        model.gaussian_scale,
    )
    return _Issued(rates, law, background, state.sources)


def _hold_to_twin(name: str, new: _Issued, old: _Issued, *, uniform: bool) -> tuple[float, float]:
    """G4: only the map differs. Returns the two relative gaps."""
    total = float(old.background.sum())
    background_gap = abs(float(new.background.sum()) - total) / total
    if not background_gap <= COUNT_TOLERANCE:
        msg = (
            f"G4: {name} expects another number of background events ({background_gap:.3g}). "
            "A parameter difference that G2 allows can cause this"
        )
        raise refuse(msg)
    if not new.sources.equals(old.sources):
        msg = f"G4: {name} has other sources than version 1"
        raise refuse(msg)
    if not uniform:  # the background's descendants move with the map, as ADR-0087 defines them
        return background_gap, 0.0
    moved = (new.rates - new.background) - (old.rates - old.background)
    triggered_gap = float(np.abs(moved).max() / old.rates.max())
    if not triggered_gap <= COUNT_TOLERANCE:
        msg = f"G4: {name} has other triggered counts than version 1 ({triggered_gap:.3g})"
        raise refuse(msg)
    return background_gap, triggered_gap


def forecast_window(  # noqa: PLR0917 - one window of one part
    catalog: Catalog,
    region: Region,
    part: RecipePart,
    arms: Mapping[str, ReadyArm],
    run: RecipeRun,
    at: datetime,
    horizon: timedelta,
) -> WindowForecast:
    """Every arm under every tail for ``[at, at + horizon)``. Reads no event from ``at`` on."""
    lattice = build_lattice(region)
    uniform = run.background_parents == "uniform"
    keys: list[str] = []
    issued: dict[tuple[str, str], _Issued] = {}
    gaps = [(0.0, 0.0)]
    for tail in run.tails:
        name = tail_name(tail)
        rule = count_rule(run, tail)
        for arm in part.arms:
            model = arms[arm.name].models[name]
            made = _issue_one(model, catalog, region, lattice, at, horizon, rule)
            issued[name, arm.name] = made
            keys.append(f"{name}/{arm.name}")
        for arm in part.arms:
            if arm.recipe != V2:
                continue
            other = twin(part, arm)
            theirs = arms[other.name].fit.parameters
            if not uniform and arms[arm.name].fit.parameters != theirs:
                msg = f"G4: {arm.name} must have version 1's parameters exactly"
                raise refuse(msg)
            pair = issued[name, arm.name], issued[name, other.name]
            gaps.append(_hold_to_twin(arm.name, *pair, uniform=uniform))
    return WindowForecast(
        keys=tuple(keys),
        rates=np.stack([i.rates for i in issued.values()]),
        laws=np.stack([i.law for i in issued.values()]),
        background_gap=max(g[0] for g in gaps),
        triggered_gap=max(g[1] for g in gaps),
    )


# ------------------------------------------------------------------ targets and scores
@dataclass(frozen=True, slots=True)
class WindowTargets:
    cells: npt.NDArray[np.int64]
    bins: npt.NDArray[np.int64]
    outside: int
    unsized: int = 0


def window_targets(
    catalog: Catalog, region: Region, at: datetime, horizon: timedelta
) -> WindowTargets:
    """Cell and magnitude bin of each target.

    Events in no cell, and earthquakes without an Mw, are counted and not scored.
    """
    lowest = region.target_min_magnitude
    seen = [
        e
        for e in catalog.between(at, at + horizon).events
        if e.event_type == EventType.EARTHQUAKE
        and (e.depth_km is None or region.depth_min_km <= e.depth_km <= region.depth_max_km)
    ]
    kept = [
        (e.longitude, e.latitude, round(e.mw, 6))
        for e in seen
        if e.mw is not None and round(e.mw, 6) >= lowest - 1e-9
    ]
    table = np.asarray(kept, dtype=np.float64).reshape(-1, 3)
    cells = build_lattice(region).cell_indices(table[:, 0], table[:, 1])
    inside = cells >= 0
    edges = region.magnitude_bin_edges()
    bins = magnitude_bin_indices(table[inside, 2], edges, region.magnitude_bin_width)
    unsized = sum(e.mw is None for e in seen)
    return WindowTargets(cells[inside], bins, int((~inside).sum()), unsized)


def _logs(values: FloatArray) -> FloatArray:
    with np.errstate(divide="ignore"):
        return np.asarray(np.log(values), dtype=np.float64)


def score_pair(
    at: datetime, forecast: WindowForecast, targets: WindowTargets, first: str, second: str
) -> dict[str, Any]:
    """One window's difference, first key minus second, with its terms."""
    made = []
    for key in (first, second):
        k = forecast.keys.index(key)
        rates, law = forecast.rates[k], forecast.laws[k]
        cells = rates[targets.cells]
        made.append(
            (
                _logs(cells * law[targets.bins]),
                float(rates.sum() * law.sum()),
                _logs(cells / rates.sum()),
                rates[:, None] * law,
            )
        )
    (a, total_a, place_a, grid_a), (b, total_b, place_b, grid_b) = made
    out = window_difference(
        {
            "issue_time": at.isoformat(),
            "identical_grids": bool(np.array_equal(grid_a, grid_b)),
            "pooling": pooling(a, total_a, b, total_b),
        }
    )
    if out["nats"] is None:
        return {**out, "place_term": None, "magnitude_term": None}
    place = math.fsum(place_a - place_b)
    return {**out, "place_term": place, "magnitude_term": out["conditional_term"] - place}


def pooled(windows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """The sum over windows. One undefined window makes it undefined, and is named."""
    n = sum(w["n_targets"] for w in windows)
    undefined = [w["issue_time"] for w in windows if w["nats"] is None]
    out: dict[str, Any] = {
        "windows": len(windows),
        "target_events": n,
        "undefined_windows": undefined,
    }
    for term in TERMS:
        total = None if undefined else math.fsum(w[term] for w in windows)
        out[term] = total
        out[f"{term}_per_event"] = None if total is None or n == 0 else total / n
    return out


def _without(windows: Sequence[Mapping[str, Any]], left_out: Sequence[int]) -> dict[str, Any]:
    gone = set(left_out)
    return {
        "left_out": pooled([w for i, w in enumerate(windows) if i in gone]),
        "left_out_windows": [windows[i]["issue_time"] for i in sorted(gone)],
        "rest": pooled([w for i, w in enumerate(windows) if i not in gone]),
    }


def describe_pair(
    windows: Sequence[Mapping[str, Any]], blocks: Sequence[Sequence[int]]
) -> dict[str, Any]:
    """A pair's difference in total, and without its largest window and largest sequence block.

    Largest means the largest **absolute** difference. A part with an undefined window has no
    largest one, because the undefined window might be it. No interval, p-value or verdict.
    """
    defined = all(w["nats"] is not None for w in windows)
    window = block = None
    if defined:
        largest = max(range(len(windows)), key=lambda i: abs(windows[i]["nats"]))
        window = _without(windows, [largest])
        if blocks:
            block = _without(
                windows, max(blocks, key=lambda b: abs(math.fsum(windows[i]["nats"] for i in b)))
            )
    return {
        "unit": "nats, first arm minus second; positive favours the first",
        "total": pooled(windows),
        "without_largest_window": window,
        "without_largest_block": block,
        "windows": list(windows),
        "interval": None,
        "p_value": None,
        "verdict": None,
        "why_not_judged": NOT_JUDGED,
    }


def alarm_record(ready: ReadyArm) -> dict[str, Any]:
    """The two alarms of ADR-0090, as the draft asks for them beside every number."""
    lowest, recent = ready.alarms
    raised = lowest is not None or recent is not None
    return {
        "lowest_bin_alarm": None if lowest is None else lowest.isoformat(),
        "recent_step_alarm": None if recent is None else recent.isoformat(),
        "reading": "possibly still on incomplete years"
        if raised
        else "no alarm, which is weak evidence: the lowest-bin alarm misses most small steps",
    }


def fit_record(ready: ReadyArm) -> dict[str, Any]:
    fit, arm = ready.fit, ready.arm
    return {
        **arm.model_dump(mode="json"),
        "made_parameter_snapshot_hash": fit.parameter_snapshot_hash,
        "training_catalog_hash": fit.training_catalog_hash,
        "parameters": fit.parameters,
        "n_target_events": fit.diagnostics["n_target_events"],
        "n_source_events": fit.diagnostics["n_source_events"],
        "at_bound": fit.diagnostics["at_bound"],
        "laws": dict(ready.laws),
        "alarms": alarm_record(ready),
    }
