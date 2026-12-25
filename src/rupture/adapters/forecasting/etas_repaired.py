"""ETAS fitted from a declared :class:`BaselineRecipe`, beside the published baseline (ADR-0084).

The estimator is the published one: the same package, the same starting point, the same tolerance.
What changes is what it is handed.

* **Which events are targets.** The primary window starts at the recipe's ``era_start``. Earlier
  events stay in the catalogue as auxiliary sources.
* **Where the cut is.** With ``aligned`` on, the training slice, the issuance history and the
  lower edge of the magnitude law are one number, decided on the bin index, and the package is
  handed bin centres so that its own rounding cannot disagree. With it off the published cut
  (``mw >= Mc``) runs unchanged, which is what lets the unrepaired corner reproduce the published
  parameter hashes.

Two classes rather than a flag, because the parent resolves the cut through class-level methods.
Use :func:`model_for`. Three private methods of the parent are overridden for the cut
(``training_slice`` is public); ``tests/unit/forecasting/test_etas_repaired.py`` pins their names
and signatures.

EM can be stopped and resumed. The state of an EM iteration is the parameter vector alone, and it
is checkpointed exactly, so a resumed fit is the uninterrupted one. ``array_steps`` computes
two of the package's steps by :mod:`~rupture.adapters.forecasting.etas_objective` instead; it is
off by default.
"""

from __future__ import annotations

import json
import math
import time
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pandas as pd
from etas import inversion as etas_inversion

from rupture.adapters.forecasting.etas_mizrahi import (
    EM_TOLERANCE,
    THETA_KEYS,
    IssuanceState,
    MizrahiETAS,
)
from rupture.adapters.forecasting.etas_objective import background_probabilities, optimise
from rupture.adapters.forecasting.leakage import assert_all_before
from rupture.domain import Catalog, FitResult, Region, sha256_hex
from rupture.domain.baseline_recipe import BaselineRecipe
from rupture.domain.magnitude_grid import bin_centre, bin_index, bin_lower_edge

MODEL_ID_REPAIRED = "etas-mizrahi-era-aligned-v1"
MODEL_ID_CELL = "etas-mizrahi-attribution"
_YEAR_DAYS = 365.25


class FitPausedError(RuntimeError):
    """The wall-clock cap was reached and the EM state is on disk: call ``fit`` again to go on."""


class RecipeETAS(MizrahiETAS):
    """The published cut, with the recipe's Mc and target window."""

    def __init__(
        self,
        recipe: BaselineRecipe,
        *,
        checkpoint: Path | None = None,
        array_steps: bool = False,
        max_iterations: int = 200,
        max_seconds: float = 21600.0,
    ) -> None:
        super().__init__(
            auxiliary_years=recipe.constants.auxiliary_years_without_split,
            m_max=recipe.m_max,
            max_iterations=max_iterations,
            max_seconds=max_seconds,
        )
        if recipe.switches.aligned != isinstance(self, AlignedRecipeETAS):
            msg = "the recipe's `aligned` switch picks the class; use model_for(recipe)"
            raise TypeError(msg)
        full = recipe.switches.label == "EVA" and recipe.mc_shift == 0.0
        self.model_id = MODEL_ID_REPAIRED if full else MODEL_ID_CELL
        self.recipe = recipe
        self.checkpoint = checkpoint
        self.array_steps = array_steps
        self._last_state: tuple[tuple[datetime, str], IssuanceState] | None = None

    # ------------------------------------------------------------------ fit
    def fit_recipe(
        self, catalog: Catalog, region: Region, cutoff: datetime | None = None
    ) -> FitResult:
        """Fit on ``[era_start, cutoff)``. A refit passes a later cutoff; T0 and Mc stay put."""
        recipe = self.recipe
        cutoff = recipe.design_cutoff if cutoff is None else cutoff
        if region.id != recipe.region_id:
            msg = f"the recipe is for {recipe.region_id!r}, not {region.id!r}"
            raise ValueError(msg)
        if cutoff < recipe.design_cutoff:
            msg = (
                f"leakage: the recipe was decided on events up to "
                f"{recipe.design_cutoff.isoformat()}, after the fit cutoff {cutoff.isoformat()}"
            )
            raise ValueError(msg)
        if recipe.era_start is not None:
            training = self.training_slice(catalog, region, cutoff, recipe.mc)
            first = training.min_origin_time()
            if first is None or first >= recipe.era_start:
                msg = "no auxiliary event before the era start; the package needs one"
                raise ValueError(msg)
            self.auxiliary_years = _years_between(first, recipe.era_start)
        fit = self.fit(catalog, region, cutoff, mc=recipe.mc)
        started = datetime.fromisoformat(fit.diagnostics["timewindow_start"])
        if recipe.era_start is not None and started != recipe.era_start:
            msg = f"primary window starts at {started}, not at the era start {recipe.era_start}"
            raise RuntimeError(msg)
        diagnostics = {
            **fit.diagnostics,
            "recipe": recipe.model_dump(mode="json"),
            "recipe_hash": _fit_identity(recipe),
            "optimisation_step": "etas_objective.optimise"
            if self.array_steps
            else "etas.inversion",
        }
        fit = fit.model_copy(update={"diagnostics": diagnostics})
        self.load_fit(fit, region)
        return fit

    def load_fit(self, fit: FitResult, region: Region) -> None:
        super().load_fit(fit, region)
        self._last_state = None
        stored = fit.diagnostics.get("recipe_hash")
        # absent only while fit() is still running, before fit_recipe has attached it
        if stored is not None and stored != _fit_identity(self.recipe):
            msg = "the stored fit was made under a different recipe"
            raise ValueError(msg)

    @staticmethod
    def _resolve_mc(catalog: Catalog, region: Region, mc: float | None) -> tuple[float, str]:
        """The recipe's Mc and nothing else: both stored estimates were made on later data."""
        if mc is None:
            msg = "a recipe fit takes its Mc from the recipe; call fit_recipe()"
            raise ValueError(msg)
        return float(mc), "baseline recipe"

    def _invert_capped(self, calc: Any) -> tuple[bool, str]:
        """The parent's EM loop, saving the parameter vector after every iteration."""
        if self.checkpoint is None and not self.array_steps:
            return super()._invert_capped(calc)
        key = _checkpoint_key(calc, self.array_steps)
        theta = etas_inversion.parameter_dict2array(calc.theta_0)
        i, converged = 0, False
        if self.checkpoint is not None and self.checkpoint.exists():
            saved = json.loads(self.checkpoint.read_text(encoding="utf-8"))
            if saved["key"] != key:
                msg = f"{self.checkpoint} belongs to a different fit; delete it to start over"
                raise ValueError(msg)
            theta = etas_inversion.parameter_dict2array(saved["theta"])
            i, converged = int(saved["iterations"]), bool(saved["converged"])
        m_low = calc.m_ref - calc.delta_m / 2.0
        started = time.perf_counter()
        while not converged and i < self.max_iterations:
            if self.checkpoint is not None and time.perf_counter() - started > self.max_seconds:
                msg = f"paused after {i} iterations"
                raise FitPausedError(msg)
            calc.pij, calc.target_events, calc.source_events, calc.n_hat, calc.i_hat = (
                calc.expectation_step(theta, m_low)
            )
            updated = optimise(calc, theta) if self.array_steps else calc.optimize_parameters(theta)
            converged = bool(etas_inversion.calc_diff_to_before(theta, updated) < EM_TOLERANCE)
            theta, i = updated, i + 1
            if self.checkpoint is not None:
                _write_checkpoint(self.checkpoint, key, theta, i, converged)
        calc.theta = etas_inversion.parameter_array2dict(theta)
        calc.i = i
        calc.pij, calc.target_events, calc.source_events, calc.n_hat, calc.i_hat = (
            calc.expectation_step(theta, m_low)
        )
        calc.inversion_done = True
        if converged:
            return True, f"tolerance {EM_TOLERANCE} reached"
        return False, f"iteration cap {self.max_iterations} hit"

    # ------------------------------------------------------------------ issue
    def history_for(self, catalog: Catalog, issue_time: datetime) -> Catalog:
        """Everything this model may see at ``issue_time``, cut where the fit was cut.

        ``pipelines.run_forecast.history_for`` cuts at ``mw >= fit.mc`` and would drop the
        half-bin below Mc that an aligned fit was trained on.
        """
        history = self._cut(catalog.earthquakes().before(issue_time), self.recipe.mc)
        assert_all_before(history, issue_time, what="forecast history")
        return history

    @classmethod
    def _cut(cls, catalog: Catalog, mc: float) -> Catalog:
        return catalog.at_least(mc)

    def issuance_state(self, history: Catalog, issue_time: datetime) -> IssuanceState:
        """As the parent, remembering the last one: several seeds share it."""
        key = (issue_time, history.event_hash())
        if self._last_state is None or self._last_state[0] != key:
            build = self._state_from_arrays if self.array_steps else super().issuance_state
            self._last_state = (key, build(history, issue_time))
        state = self._last_state[1]
        return replace(state, sources=state.sources.copy())

    def _state_from_arrays(self, history: Catalog, issue_time: datetime) -> IssuanceState:
        """The parent's issuance state without its table of every source-target pair.

        A test holds it to the parent: same sources, same background weights to 1e-12, and the
        same forecast from the same seed.
        """
        fit, region, _ = self._require_fit()
        assert_all_before(history, issue_time, what="issuance history")
        theta: dict[str, Any] = {k: fit.parameters[k] for k in THETA_KEYS}
        theta["log10_iota"] = None
        diagnostics = fit.diagnostics
        window_start = _naive(datetime.fromisoformat(diagnostics["timewindow_start"]))
        auxiliary_start = _naive(datetime.fromisoformat(diagnostics["auxiliary_start"]))
        events = self._frame(history, fit.mc, region.magnitude_bin_width).sort_values("time")
        # the package rounds and cuts what it is given; do the same to what it would be given
        width = region.magnitude_bin_width
        events["magnitude"] = etas_inversion.round_half_up(events["magnitude"] / width) * width
        events = events[(events["magnitude"] >= fit.mc) & (events["time"] >= auxiliary_start)]
        is_target = (events["time"] > window_start).to_numpy(dtype=bool)
        if not is_target.any():
            msg = "no target events in the primary window; background-location law undefined"
            raise ValueError(msg)
        targets = events[is_target]
        weights = background_probabilities(
            events,
            is_target,
            etas_inversion.parameter_dict2array(theta),
            fit.mc - width / 2.0,
            float(diagnostics["coppersmith_multiplier"]),
        )
        return IssuanceState(
            calc=SimpleNamespace(
                m_ref=fit.mc,
                theta=theta,
                beta=float(fit.parameters["beta"]),
                auxiliary_start=auxiliary_start,
            ),
            sources=events.assign(xi_plus_1=1),
            background_lats=targets["latitude"].to_numpy(dtype=np.float64),
            background_lons=targets["longitude"].to_numpy(dtype=np.float64),
            background_weights=weights,
            area_km2=float(diagnostics["area_km2"]),
        )


class AlignedRecipeETAS(RecipeETAS):
    """Cut, history and magnitude law on the one edge ``Mc - 0.05``, decided on the bin index."""

    @classmethod
    def _cut(cls, catalog: Catalog, mc: float) -> Catalog:
        lowest = int(bin_index(mc))
        kept = tuple(
            e for e in catalog.events if e.mw is not None and int(bin_index(e.mw)) >= lowest
        )
        return catalog.model_copy(
            update={"events": kept, "id": f"{catalog.id}/mw{bin_lower_edge(lowest)}"}
        )

    @classmethod
    def training_slice(
        cls, catalog: Catalog, region: Region, cutoff: datetime, mc: float
    ) -> Catalog:
        return cls._inside_region(cls._cut(catalog.earthquakes().before(cutoff), mc), region)

    @staticmethod
    def _check_history_contents(history: Catalog, mc: float) -> None:
        lowest = int(bin_index(mc))
        for e in history.events:
            if e.event_type != "earthquake" or e.mw is None or int(bin_index(e.mw)) < lowest:
                msg = (
                    f"history event {e.id} is not an earthquake at or above "
                    f"{bin_lower_edge(lowest)}; build the history with history_for()"
                )
                raise ValueError(msg)

    def _frame(self, catalog: Catalog, mc: float, delta_m: float) -> pd.DataFrame:
        frame = super()._frame(catalog, mc, delta_m)
        frame["magnitude"] = [bin_centre(int(k)) for k in bin_index(frame["magnitude"])]
        return frame


def model_for(
    recipe: BaselineRecipe,
    *,
    checkpoint: Path | None = None,
    array_steps: bool = False,
    max_iterations: int = 200,
    max_seconds: float = 21600.0,
) -> RecipeETAS:
    cls = AlignedRecipeETAS if recipe.switches.aligned else RecipeETAS
    return cls(
        recipe,
        checkpoint=checkpoint,
        array_steps=array_steps,
        max_iterations=max_iterations,
        max_seconds=max_seconds,
    )


def _fit_identity(recipe: BaselineRecipe) -> str:
    """The recipe without its magnitude tail, which is used at issuance and never by the fit."""
    return recipe.model_copy(update={"m_max": None}).content_hash()


def _years_between(start: datetime, end: datetime) -> float:
    """``y`` such that the parent's ``start + timedelta(days=365.25 * y)`` is exactly ``end``."""
    years = (end - start) / timedelta(days=_YEAR_DAYS)
    for candidate in (years, math.nextafter(years, 0.0), math.nextafter(years, math.inf)):
        if start + timedelta(days=_YEAR_DAYS * candidate) == end:
            return candidate
    msg = f"no auxiliary length reaches {end.isoformat()} from {start.isoformat()} exactly"
    raise RuntimeError(msg)


def _naive(instant: datetime) -> datetime:
    return instant.astimezone(UTC).replace(tzinfo=None)


def _checkpoint_key(calc: Any, array_steps: bool) -> str:
    """Identifies the fit an EM state belongs to: the events, the windows, Mc and the start."""
    events = calc.catalog[["time", "latitude", "longitude", "magnitude"]].to_csv()
    configuration = [
        str(array_steps),
        str(calc.auxiliary_start),
        str(calc.timewindow_start),
        str(calc.timewindow_end),
        repr(calc.m_ref),
        repr(calc.delta_m),
        repr(calc.beta),
        json.dumps({k: _plain(v) for k, v in calc.theta_0.items()}, sort_keys=True),
    ]
    return sha256_hex("\n".join([*configuration, events]))


def _plain(value: Any) -> float | None:
    return None if value is None else float(value)


def _write_checkpoint(path: Path, key: str, theta: Any, iterations: int, converged: bool) -> None:
    state = {
        "key": key,
        "theta": {k: _plain(v) for k, v in etas_inversion.parameter_array2dict(theta).items()},
        "iterations": iterations,
        "converged": converged,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(state, indent=1) + "\n", encoding="utf-8")
    temporary.replace(path)
