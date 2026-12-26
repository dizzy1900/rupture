"""The repaired recipe's ETAS model: one cut, one window, a resumable fit, the old path intact.

Real events throughout: the committed ComCat California slice, with its reported magnitudes. The
fits here are small (Mc 3.6, one year) and check plumbing, not seismology.
"""

from __future__ import annotations

import inspect
import math
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest
from etas import inversion as etas_inversion

from rupture.adapters.forecasting.etas_mizrahi import EM_TOLERANCE, MizrahiETAS
from rupture.adapters.forecasting.etas_objective import PairObjective
from rupture.adapters.forecasting.etas_repaired import (
    MODEL_ID_CELL,
    MODEL_ID_REPAIRED,
    AlignedRecipeETAS,
    FitPausedError,
    RecipeETAS,
    model_for,
)
from rupture.domain.baseline_recipe import BaselineRecipe, RecipeSwitches
from rupture.domain.magnitude_grid import bin_index
from rupture.pipelines.baseline_recipe import rule_inputs
from rupture.pipelines.repaired_baseline import fit_marks

CUTOFF = datetime(2019, 7, 1, tzinfo=UTC)
ERA_START = datetime(2018, 5, 1, tzinfo=UTC)
MC = 3.6


def _recipe(region, *, aligned: bool = True, era: bool = True, **changes) -> BaselineRecipe:
    return BaselineRecipe(
        **{
            "region_id": region.id,
            "design_cutoff": CUTOFF,
            "switches": RecipeSwitches(era=era, vintage=True, aligned=aligned),
            "mc": MC,
            "mc_source": "set by the test: the slice is too short for the rule",
            "cut_edge": MC - 0.05 if aligned else MC,
            "law_edge": MC - 0.05,
            "era_start": ERA_START if era else None,
            "b_value": None,
            "b_uncertainty": None,
            "target_floor": MC,
            "target_source": "test",
            "input_event_digest": "test",
            "input_n_events": 1,
            "input_min_origin_time": datetime(2018, 1, 1, tzinfo=UTC),
            "input_max_origin_time": datetime(2019, 6, 30, tzinfo=UTC),
            "n_in_era_at_mc": 1,
            "n_before_era_at_mc": 1,
            "fullest_bin": 3.4,
            "fullest_bin_margin": None,
            "low_band_ratio": None,
            **changes,
        }
    )


@pytest.fixture(scope="module")
def fitted(fixture_catalog, region, tmp_path_factory):
    checkpoint = tmp_path_factory.mktemp("em") / "state.json"
    model = model_for(_recipe(region), checkpoint=checkpoint)
    fit = model.fit_recipe(fixture_catalog, region)
    return model, fit, checkpoint


# ------------------------------------------------------------------ cut and law
def test_the_package_fits_exactly_the_events_the_recipe_counts(
    fitted, fixture_catalog, region
) -> None:
    _, fit, _ = fitted
    marks = fit_marks(fit, fixture_catalog, region)
    assert marks["B1 counts"]["passed"], marks["B1 counts"]
    assert marks["B2 beta"]["passed"], marks["B2 beta"]
    assert marks["B3 edges"]["passed"], marks["B3 edges"]
    assert fit.diagnostics["timewindow_start"] == ERA_START.isoformat()
    assert fit.model_id == MODEL_ID_REPAIRED


def test_the_half_bin_below_mc_is_what_the_published_cut_leaves_out(
    fixture_catalog, region
) -> None:
    aligned = AlignedRecipeETAS.training_slice(fixture_catalog, region, CUTOFF, MC)
    published = RecipeETAS.training_slice(fixture_catalog, region, CUTOFF, MC)
    extra = {e.id for e in aligned.events} - {e.id for e in published.events}
    assert extra
    assert {int(bin_index(e.mw)) for e in aligned.events if e.id in extra} == {36}
    assert {e.id for e in published.events} <= {e.id for e in aligned.events}
    in_rule = [e for e in rule_inputs(fixture_catalog, region, CUTOFF) if bin_index(e.mw) >= 36]
    assert {e.id for e in in_rule} == {e.id for e in aligned.events}


def test_the_history_is_cut_where_the_fit_was(fitted, fixture_catalog) -> None:
    model, _, _ = fitted
    history = model.history_for(fixture_catalog, CUTOFF)
    assert any(e.mw < MC for e in history.events)
    assert max(e.origin_time for e in history.events) < CUTOFF
    grid = model.forecast(history, CUTOFF, timedelta(days=30), n_simulations=4, seed=1)
    assert np.isfinite(grid.counts()).all()
    assert grid.counts().sum() > 0
    with pytest.raises(ValueError, match="history_for"):
        model.forecast(
            fixture_catalog.earthquakes().before(CUTOFF),
            CUTOFF,
            timedelta(days=30),
            n_simulations=1,
        )


def test_seeds_and_tails_share_a_state_without_changing_the_answer(fitted, fixture_catalog) -> None:
    model, _, _ = fitted
    history = model.history_for(fixture_catalog, CUTOFF)

    def issue(seed: int):
        return model.forecast(
            history, CUTOFF, timedelta(days=30), n_simulations=20, superpose=10, seed=seed
        ).expected_counts

    first = issue(1)
    other = issue(2)
    assert first != other
    assert issue(1) == first


# ------------------------------------------------------------------ resuming
def test_a_resumed_fit_is_the_uninterrupted_one(fitted, fixture_catalog, region, tmp_path) -> None:
    _, whole, _ = fitted
    checkpoint = tmp_path / "state.json"

    def out_of_time() -> None:
        model = model_for(_recipe(region), checkpoint=checkpoint, max_seconds=1e-9)
        with pytest.raises(FitPausedError):
            model.fit_recipe(fixture_catalog, region)

    out_of_time()
    _one_iteration(region, fixture_catalog, checkpoint)
    out_of_time()
    resumed = model_for(_recipe(region), checkpoint=checkpoint).fit_recipe(fixture_catalog, region)
    assert resumed.parameters == whole.parameters
    assert resumed.diagnostics["iterations"] == whole.diagnostics["iterations"] > 1
    assert resumed.log_likelihood == whole.log_likelihood


def _one_iteration(region, catalog, checkpoint) -> None:
    fit = model_for(_recipe(region), checkpoint=checkpoint, max_iterations=1).fit_recipe(
        catalog, region
    )
    assert fit.converged is False
    assert "iteration cap" in fit.diagnostics["converged_reason"]


def test_a_checkpoint_of_another_fit_is_refused(fitted, fixture_catalog, region) -> None:
    _, _, checkpoint = fitted
    other = _recipe(region, era_start=datetime(2018, 6, 1, tzinfo=UTC))
    with pytest.raises(ValueError, match="different fit"):
        model_for(other, checkpoint=checkpoint).fit_recipe(fixture_catalog, region)


def test_the_array_objective_is_the_packages_function(fitted, fixture_catalog, region) -> None:
    """Equal at arbitrary parameters; run to convergence, equal to the EM's own tolerance."""
    model, whole, _ = fitted
    state = model.issuance_state(model.history_for(fixture_catalog, CUTOFF), CUTOFF)
    pij, sources = state.calc.pij, state.calc.source_events
    ours = PairObjective(pij, sources, MC - 0.05)
    rng = np.random.default_rng(1)
    for _ in range(5):
        theta = np.array([rng.uniform(lo + 0.1, hi - 0.1) for lo, hi in etas_inversion.RANGES[2:]])
        theirs = etas_inversion.neg_log_likelihood(theta, pij, sources, MC - 0.05)
        assert ours(theta) == pytest.approx(theirs, rel=1e-10)
    fast = model_for(_recipe(region), array_steps=True).fit_recipe(fixture_catalog, region)
    assert fast.diagnostics["iterations"] == whole.diagnostics["iterations"]
    for name, value in whole.parameters.items():
        assert fast.parameters[name] == pytest.approx(value, abs=EM_TOLERANCE), name


def test_the_array_issuance_state_is_the_packages(fitted, fixture_catalog, region) -> None:
    model, fit, _ = fitted
    fast = model_for(_recipe(region), array_steps=True)
    fast.load_fit(fit, region)
    issue = datetime(2019, 8, 1, tzinfo=UTC)  # with Ridgecrest in the history
    history = model.history_for(fixture_catalog, issue)
    a, b = (m.issuance_state(m._inside_region(history, region), issue) for m in (model, fast))
    assert list(a.sources.index) == list(b.sources.index)
    np.testing.assert_allclose(a.background_weights, b.background_weights, rtol=0, atol=1e-12)
    np.testing.assert_array_equal(a.background_lats, b.background_lats)
    assert b.area_km2 == pytest.approx(a.area_km2, rel=1e-12)
    grids = [
        m.forecast(history, issue, timedelta(days=30), n_simulations=20, superpose=20, seed=5)
        for m in (model, fast)
    ]
    np.testing.assert_allclose(grids[0].counts(), grids[1].counts(), rtol=1e-9, atol=1e-15)


# ------------------------------------------------------------------ refusals
def test_a_fit_before_the_design_cutoff_is_leakage(fixture_catalog, region) -> None:
    model = model_for(_recipe(region))
    with pytest.raises(ValueError, match="leakage"):
        model.fit_recipe(fixture_catalog, region, CUTOFF - timedelta(days=1))


def test_a_stored_fit_is_refused_under_another_recipe(fitted, region) -> None:
    _, fit, _ = fitted
    model_for(_recipe(region, m_max=8.0)).load_fit(fit, region)  # the tail is not part of the fit
    with pytest.raises(ValueError, match="different recipe"):
        model_for(_recipe(region, target_floor=4.0)).load_fit(fit, region)
    with pytest.raises(ValueError, match="belongs to model"):
        MizrahiETAS().load_fit(fit, region)


def test_the_switch_picks_the_class(region) -> None:
    assert type(model_for(_recipe(region))) is AlignedRecipeETAS
    off = model_for(_recipe(region, aligned=False))
    assert type(off) is RecipeETAS
    assert off.model_id == MODEL_ID_CELL
    with pytest.raises(TypeError, match="model_for"):
        RecipeETAS(_recipe(region))


# ------------------------------------------------------------------ the old path
def test_everything_off_is_the_published_estimator(fixture_catalog, region) -> None:
    """Same events, same window, same arithmetic: string-equal parameter hashes."""
    old = MizrahiETAS(auxiliary_years=0.5)
    bare = region.model_copy(update={"mc": None})
    expected = old.fit(fixture_catalog, bare, CUTOFF, mc=3.8)
    recipe = _recipe(
        region,
        aligned=False,
        era=False,
        mc=3.8,
        cut_edge=3.8,
        law_edge=3.75,
    )
    model = model_for(recipe)
    model.auxiliary_years = 0.5
    fit = model.fit_recipe(fixture_catalog, region)
    assert fit.parameter_snapshot_hash == expected.parameter_snapshot_hash
    assert fit.training_catalog_hash == expected.training_catalog_hash


def test_the_parents_hooks_still_exist() -> None:
    """The subclass overrides these. If the parent renames one, the cut silently reverts."""
    expected = {
        "training_slice": ["catalog", "region", "cutoff", "mc"],
        "_check_history_contents": ["history", "mc"],
        "_resolve_mc": ["catalog", "region", "mc"],
        "_frame": ["self", "catalog", "mc", "delta_m"],
        "_invert_capped": ["self", "calc"],
        "_inside_region": ["catalog", "region"],
        "issuance_state": ["self", "history", "issue_time"],
    }
    for name, arguments in expected.items():
        assert list(inspect.signature(getattr(MizrahiETAS, name)).parameters) == arguments, name
    source = inspect.getsource(MizrahiETAS)
    for call in (
        "self.training_slice(",
        "self._check_history_contents(",
        "self._resolve_mc(",
        "self._frame(",
        "self._invert_capped(",
        "self.issuance_state(",
    ):
        assert call in source, call
    assert math.isclose(MizrahiETAS().auxiliary_years, 2.0)
