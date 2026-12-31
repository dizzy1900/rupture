"""ETAS and ETAS-I with a declared maximum magnitude (ADR-0093). Every catalogue here is SYNTHETIC
except the committed ComCat fixture slice, which only the unchanged models are run on.

What takes many fits or simulations is in ``docs/evidence/etas_i_bounded_synthetic.json`` and is
checked by ``test_etas_bounded_evidence.py``.
"""

from __future__ import annotations

import math
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
import pandas as pd
import pytest
from etas import inversion as etas_inversion
from scipy.integrate import quad

from rupture.adapters.forecasting import etas_mizrahi
from rupture.adapters.forecasting.etas_bounded import (
    BoundedCalculation,
    BoundedETAS,
    bounded_beta,
    completeness_factor,
)
from rupture.adapters.forecasting.etas_mizrahi import CalculatedCounts, MizrahiETAS, save_fit
from rupture.adapters.forecasting.leakage import LeakageError
from rupture.domain import HELMSTETTER_2006, Catalog, FitResult, Region
from rupture.domain.recorded_events import BinnedMagnitudeLaw
from rupture.pipelines import synthetic_etas as s
from tests.unit.pipelines.synthetic_catalogue import (
    ORIGIN,
    synthetic_catalog,
    synthetic_event,
    synthetic_region,
)

REPO = Path(__file__).resolve().parents[3]
BEFORE = "66da50e"  # main when this model was added
BETA = math.log(10.0)
REGION = synthetic_region()
CUTOFF = ORIGIN + timedelta(days=200)
SETTINGS: dict[str, Any] = {"auxiliary_years": 0.16, "incompleteness": s.SYNTHETIC_STAI}
CALCULATED = CalculatedCounts(max_horizon_branching_ratio=None)
MAXIMUM = 7.5


@pytest.fixture(scope="module")
def catalog() -> Catalog:
    return synthetic_catalog(5, 240.0)


@pytest.fixture(scope="module")
def fitted(catalog: Catalog) -> BoundedETAS:
    model = BoundedETAS(m_max=MAXIMUM, **SETTINGS)
    model.fit(catalog, REGION, CUTOFF, mc=s.MC)
    return model


def _fit(model: MizrahiETAS) -> FitResult:
    assert model.fit_result is not None
    return model.fit_result


def _history(catalog: Catalog, at: datetime = CUTOFF) -> Catalog:
    return MizrahiETAS.training_slice(catalog, REGION, at, s.MC)


# --------------------------------------------------------------------------- the two weights
@pytest.mark.parametrize("rate", [-2.0, -1e-9, 0.0, 1e-9, 0.45, 1.3, BETA])
@pytest.mark.parametrize("above", [0.0, 0.3, 1.0, 2.4])
def test_the_weight_is_the_ratio_of_two_integrals(rate: float, above: float) -> None:
    span = 2.55
    whole, _ = quad(lambda x: math.exp(-rate * x), 0.0, span, epsabs=0, epsrel=1e-12)
    reached, _ = quad(lambda x: math.exp(-rate * x), above, span, epsabs=0, epsrel=1e-12)
    assert completeness_factor(rate, above, span) == pytest.approx(whole / reached, rel=1e-11)


def test_the_weight_is_adr_0089s_formula_and_adr_0079s_binned_one() -> None:
    law = BinnedMagnitudeLaw.gutenberg_richter(beta=BETA, m_ref=3.0, delta_m=0.1, m_top=6.55)
    levels = np.arange(30)
    for alpha in (0.0, 1.0, 1.8, 2.6):
        u, span, above = BETA - alpha, 6.5 + 0.05 - 2.95, 0.1 * levels
        written = (1 - math.exp(-u * span)) / (np.exp(-u * above) - math.exp(-u * span))
        got = completeness_factor(u, above, span)
        assert got == pytest.approx(written, rel=1e-10)
        assert got == pytest.approx(law.source_weight(alpha)[levels], rel=1e-10)


def test_the_weight_exists_at_and_above_beta_and_tends_to_the_package_below_it() -> None:
    assert completeness_factor(0.0, 1.0, 3.0) == pytest.approx(1.5)
    for rate in (-0.5, -5.0, -20.0):
        weight = float(completeness_factor(rate, 1.0, 3.0))
        assert 1.0 - 1e-14 <= weight < 1.5, "below what alpha = beta gives, and never below 1"
    gaps = [
        float(completeness_factor(0.45, 1.0, x)) / math.exp(0.45) - 1 for x in (3, 5, 9, 20, 99)
    ]
    assert gaps[:4] == sorted(gaps[:4], reverse=True)
    assert abs(gaps[-1]) < 1e-14


def test_the_weight_is_exactly_one_where_nothing_is_missed(monkeypatch: pytest.MonkeyPatch) -> None:
    """Also where the scalar and the vector ``expm1`` differ in the last bit (seen in CI)."""
    exact = np.expm1
    monkeypatch.setattr(np, "expm1", lambda x: np.nextafter(exact(x), 0.0))
    assert (completeness_factor(0.45, [0.0, 0.0], 3.0) == 1.0).all()


@pytest.mark.parametrize("above", [-0.1, 3.0, 3.1])
def test_a_threshold_outside_the_law_is_refused(above: float) -> None:
    with pytest.raises(ValueError, match="between the reference magnitude and the maximum"):
        completeness_factor(0.5, above, 3.0)


# --------------------------------------------------------------------------- beta
def test_beta_maximises_the_binned_likelihood_with_its_own_range_per_event() -> None:
    rng = np.random.default_rng(1)
    bins = rng.integers(5, 26, 4000)
    x = 0.1 * BETA
    steps = np.floor(-np.log1p(rng.random(4000) * np.expm1(-x * bins)) / x)

    def log_likelihood(beta: float) -> float:
        y = 0.1 * beta
        return float(np.sum(np.log(-np.expm1(-y)) - y * steps - np.log(-np.expm1(-y * bins))))

    best = bounded_beta(steps, bins, 0.1)
    assert log_likelihood(best) > max(log_likelihood(best * f) for f in (0.999, 1.001))
    assert best == pytest.approx(BETA, rel=0.05)
    unbounded = etas_inversion.estimate_beta_tinti(0.1 * steps, mc=0, delta_m=0.1)
    assert unbounded > best
    far = [bounded_beta(steps, bins + extra, 0.1) for extra in (0, 10, 40, 400)]
    assert far == sorted(far)
    assert far[-1] == pytest.approx(unbounded, rel=1e-12)


def test_magnitudes_that_fit_no_falling_law_are_refused() -> None:
    with pytest.raises(ValueError, match="no positive beta"):
        bounded_beta([4, 4, 4], [6, 6, 6], 0.1)
    with pytest.raises(ValueError, match="no positive beta"):
        bounded_beta([0, 0], [6, 6], 0.1)
    with pytest.raises(ValueError, match="declared maximum"):
        bounded_beta([6], [6], 0.1)


# --------------------------------------------------------------------------- the package's step
def _calculation(catalog: Catalog, kind: str) -> Any:
    model = MizrahiETAS(**SETTINGS) if kind == "package" else BoundedETAS(m_max=MAXIMUM, **SETTINGS)
    metadata = model._metadata(
        _history(catalog),
        REGION,
        s.MC,
        auxiliary_start=ORIGIN,
        timewindow_start=ORIGIN + timedelta(days=60),
        timewindow_end=CUTOFF,
        name="synthetic",
    )
    metadata["theta_0"] = dict(etas_mizrahi.DEFAULT_THETA_0)
    calc = model._calculation(metadata)
    calc.prepare()
    return calc


def test_the_expectation_step_is_the_packages_but_for_the_weights(
    catalog: Catalog, monkeypatch: pytest.MonkeyPatch
) -> None:
    package, ours = _calculation(catalog, "package"), _calculation(catalog, "bounded")
    theta = etas_inversion.parameter_dict2array(etas_mizrahi.DEFAULT_THETA_0)
    expected = package.expectation_step(theta, s.MC - 0.05)
    assert (expected[0]["source_completeness_above_ref"] > 0.05).any()

    ours.beta = package.beta
    with monkeypatch.context() as patch:  # the package's own weights, put in this test only
        patch.setattr(
            BoundedCalculation,
            "source_factor",
            lambda c, t, d: etas_inversion.responsibility_factor(t, c.beta, d),
        )
        patch.setattr(
            BoundedCalculation,
            "target_factor",
            lambda c, d: etas_inversion.observation_factor(c.beta, d),
        )
        same = ours.expectation_step(theta, s.MC - 0.05)
    for a, b in zip(expected[:3], same[:3], strict=True):
        pd.testing.assert_frame_equal(a, b, check_exact=True)
    assert expected[3:] == same[3:]

    bounded = ours.expectation_step(theta, s.MC - 0.05)
    raised = bounded[0]["source_completeness_above_ref"] > 0.05
    assert (bounded[0]["xi_plus_1"] >= expected[0]["xi_plus_1"])[raised].all()
    late = bounded[1]["mc_current_above_ref"] > 0.05
    assert (bounded[1]["zeta_plus_1"] > expected[1]["zeta_plus_1"])[late].all()


# --------------------------------------------------------------------------- a fit and its labels
def test_a_fit_says_what_it_is(fitted: BoundedETAS) -> None:
    fit = _fit(fitted)
    assert fit.converged
    assert fit.model_id == "etas-i-mizrahi-bounded"
    assert fit.model_version == f"{MizrahiETAS.model_version}+mmax7.5"
    d = fit.diagnostics
    assert d["maximum_magnitude"] == MAXIMUM
    assert d["largest_source_weight"] > 1.0
    assert d["largest_target_weight"] > 1.0
    p = fit.parameters
    alpha, u = p["a"] - p["rho"] * p["gamma"], p["beta"] - (p["a"] - p["rho"] * p["gamma"])
    assert d["alpha_at_or_above_beta"] is (alpha >= p["beta"])
    # the package's ratio with a maximum leaves out the normaliser of the magnitude law
    theta = etas_inversion.parameter_dict2array({**p, "log10_iota": None})
    span = MAXIMUM + 0.1 - s.MC
    package = float(etas_inversion.branching_ratio(theta, p["beta"], span))
    assert d["branching_ratio"] == pytest.approx(package / -math.expm1(-p["beta"] * span))
    assert u != 0.0


def test_the_maximum_moves_only_beta_in_plain_etas(catalog: Catalog) -> None:
    options = {"auxiliary_years": 0.16}
    plain = MizrahiETAS(**options).fit(catalog, REGION, CUTOFF, mc=s.MC)
    bounded = BoundedETAS(m_max=6.5, **options).fit(catalog, REGION, CUTOFF, mc=s.MC)
    assert bounded.model_id == "etas-mizrahi-bounded"
    assert {k for k in plain.parameters if plain.parameters[k] != bounded.parameters[k]} == {"beta"}
    assert bounded.parameters["beta"] < plain.parameters["beta"]
    assert bounded.log_likelihood == plain.log_likelihood
    # and it can be had from the stored beta alone, which is how ADR-0093 reads the Türkiye fit
    mean = 1.0 / math.expm1(0.1 * plain.parameters["beta"])
    n = plain.diagnostics["n_target_events"]
    steps = np.full(n, mean)
    assert bounded_beta(steps, np.full(n, 36), 0.1) == pytest.approx(
        bounded.parameters["beta"], rel=1e-9
    )


def test_a_fit_and_a_forecast_must_share_the_maximum(
    fitted: BoundedETAS, catalog: Catalog, tmp_path: Path
) -> None:
    fit = _fit(fitted)
    other = BoundedETAS(m_max=8.0, **SETTINGS)
    with pytest.raises(ValueError, match="both must use the same one"):
        other.load_fit(fit, REGION)
    same = BoundedETAS(m_max=MAXIMUM, **SETTINGS)
    same.load_fit(fit, REGION)
    same.m_max = 8.0
    with pytest.raises(ValueError, match="both must use the same one"):
        same.forecast(_history(catalog), CUTOFF, timedelta(days=30), calculated=CALCULATED)
    with pytest.raises(ValueError, match="both must use the same one"):
        same.issuance_state(_history(catalog), CUTOFF)
    # a relabelled file does not pass either
    relabelled = fit.model_copy(
        update={"diagnostics": {**fit.diagnostics, "maximum_magnitude": 8.0}}
    )
    with pytest.raises(ValueError, match="both must use the same one"):
        other.load_fit(relabelled, REGION)
    for foreign in (
        MizrahiETAS(**SETTINGS),
        MizrahiETAS(m_max=MAXIMUM, **SETTINGS),
        BoundedETAS(m_max=MAXIMUM, auxiliary_years=0.16),
    ):
        with pytest.raises(ValueError, match="fit belongs to model"):
            foreign.load_fit(fit, REGION)

    save_fit(fit, tmp_path)
    assert (tmp_path / "etas-i-bounded" / REGION.id / "fit_result.json").exists()
    with pytest.raises(ValueError, match=r"maximum magnitude 7\.5; refusing to overwrite"):
        save_fit(relabelled, tmp_path)


@pytest.mark.parametrize("bad", [math.inf, math.nan])
def test_a_maximum_must_be_a_number(bad: float) -> None:
    with pytest.raises(ValueError, match="finite"):
        BoundedETAS(m_max=bad)


@pytest.mark.parametrize("bad", [7.55, 3.0, 2.0])
def test_a_maximum_must_lie_on_the_grid_above_the_cut(catalog: Catalog, bad: float) -> None:
    with pytest.raises(ValueError, match="whole number"):
        BoundedETAS(m_max=bad, **SETTINGS).fit(catalog, REGION, CUTOFF, mc=s.MC)


def test_an_event_above_the_maximum_contradicts_it(fitted: BoundedETAS, catalog: Catalog) -> None:
    largest = max(e.mw or 0.0 for e in _history(catalog).events)
    low = BoundedETAS(m_max=round(largest - 0.1, 1), **SETTINGS)
    with pytest.raises(ValueError, match="contradicts"):
        low.fit(catalog, REGION, CUTOFF, mc=s.MC)
    giant = synthetic_event(99999, 199.0, 7.6, 2.0, 3.0)
    history = _history(catalog.model_copy(update={"events": (*catalog.events, giant)}))
    with pytest.raises(ValueError, match="contradicts"):
        fitted.forecast(history, CUTOFF, timedelta(days=30), calculated=CALCULATED)


# --------------------------------------------------------------------------- issuance
def test_issuance_weights_each_source_by_the_bounded_factor(
    fitted: BoundedETAS, catalog: Catalog
) -> None:
    state = fitted.issuance_state(_history(catalog), CUTOFF)
    p = _fit(fitted).parameters
    u, span = p["beta"] - p["a"] + p["rho"] * p["gamma"], MAXIMUM + 0.1 - s.MC
    above = state.sources["source_completeness_above_ref"].to_numpy(dtype=float)
    written = (1 - math.exp(-u * span)) / (np.exp(-u * above) - math.exp(-u * span))
    assert (above > 0.05).sum() > 5
    assert state.sources["xi_plus_1"].to_numpy(dtype=float) == pytest.approx(written, rel=1e-9)
    grid = fitted.forecast(_history(catalog), CUTOFF, timedelta(days=30), calculated=CALCULATED)
    assert grid.id.endswith("-mmax7.5")
    assert grid.model_version.endswith("+mmax7.5")
    assert "maximum magnitude 7.5" in (grid.notes or "")
    assert grid.n_simulations is None


def test_alpha_at_or_above_beta_is_issued_with_a_maximum(
    fitted: BoundedETAS, catalog: Catalog
) -> None:
    fit = _fit(fitted)
    totals = []
    for excess in (-1e-7, 0.0, 1e-7, 0.4):
        p = dict(fit.parameters)
        p["a"] = p["beta"] + p["rho"] * p["gamma"] + excess
        p["log10_k0"] -= 1.0
        model = BoundedETAS(m_max=MAXIMUM, **SETTINGS)
        model.load_fit(fit.model_copy(update={"parameters": p}), REGION)
        grid = model.forecast(_history(catalog), CUTOFF, timedelta(days=30), calculated=CALCULATED)
        totals.append(grid.total_expected())
    assert all(math.isfinite(t) and t > 0.0 for t in totals)
    assert totals[0] == pytest.approx(totals[1], rel=1e-5)
    assert totals[2] == pytest.approx(totals[1], rel=1e-5)


# --------------------------------------------------------------------------- leakage
def test_nothing_at_or_after_the_cutoff_changes_a_bit(
    fitted: BoundedETAS, catalog: Catalog
) -> None:
    before = tuple(e for e in catalog.events if e.origin_time < CUTOFF)
    after = tuple(e for e in catalog.events if e.origin_time >= CUTOFF)
    assert after
    late = (
        synthetic_event(70000, 200.0, 7.4, 2.0, 3.0),  # exactly at the cutoff
        synthetic_event(70001, 200.5, 9.0, 2.0, 3.0),  # above the maximum, and in the future
    )
    grid = fitted.forecast(_history(catalog), CUTOFF, timedelta(days=30), calculated=CALCULATED)
    for events in (before, (*before, *after, *late)):
        changed = catalog.model_copy(update={"events": events})
        again = BoundedETAS(m_max=MAXIMUM, **SETTINGS)
        fit = again.fit(changed, REGION, CUTOFF, mc=s.MC)
        assert fit.parameters == _fit(fitted).parameters
        assert fit.training_catalog_hash == _fit(fitted).training_catalog_hash
        reissued = again.forecast(
            _history(changed), CUTOFF, timedelta(days=30), calculated=CALCULATED
        )
        assert reissued.expected_counts == grid.expected_counts
    with pytest.raises(LeakageError, match="synthetic-70000"):
        fitted.forecast(
            _history(
                catalog.model_copy(update={"events": (*before, late[0])}), CUTOFF + timedelta(1)
            ),
            CUTOFF,
            timedelta(days=30),
            calculated=CALCULATED,
        )


# --------------------------------------------------------------------------- nothing else moved
def _adapter_before() -> ModuleType:
    path = "src/rupture/adapters/forecasting/etas_mizrahi.py"
    found = subprocess.run(
        ["git", "show", f"{BEFORE}:{path}"], cwd=REPO, capture_output=True, text=True, check=False
    )
    assert found.returncode == 0, f"needs the full git history: {found.stderr}"
    module = sys.modules["etas_mizrahi_before"] = ModuleType("etas_mizrahi_before")
    exec(compile(found.stdout, path, "exec"), module.__dict__)
    return module


def _grid(model: Any, history: Catalog, at: datetime, **options: Any) -> str:
    grid = model.forecast(history, at, timedelta(days=30), **options)
    text: str = grid.model_dump_json(exclude={"created_at"})
    return text


@pytest.mark.parametrize("incomplete", [False, True])
@pytest.mark.parametrize("source", ["synthetic", "comcat fixture"])
def test_the_unbounded_models_are_bit_for_bit_what_they_were(
    catalog: Catalog, fixture_catalog: Catalog, region: Region, incomplete: bool, source: str
) -> None:
    if source == "synthetic":
        where, at, mc, law, years = REGION, CUTOFF, s.MC, s.SYNTHETIC_STAI, 0.16
        events = catalog
    else:
        where, at, mc, law, years = (
            region,
            datetime(2019, 7, 8, tzinfo=UTC),
            4.0,
            HELMSTETTER_2006,
            0.5,
        )
        events = fixture_catalog
    options: dict[str, Any] = {
        # full fits on the synthetic catalogue; on the fixture three iterations, to save CI time
        "max_iterations": 200 if source == "synthetic" else 3,
        "auxiliary_years": years,
        "incompleteness": law if incomplete else None,
    }
    volatile = {"runtime_s"}
    outputs = []
    for module in (_adapter_before(), etas_mizrahi):
        model = module.MizrahiETAS(**options)
        fit = model.fit(events, where, at, mc=mc)
        if source == "comcat fixture":  # both adapters refuse a fit that was stopped early
            assert not fit.converged
            model.load_fit(fit.model_copy(update={"converged": True}), where)
        history = model.training_slice(events, where, at, mc)
        grids = [
            _grid(model, history, at, n_simulations=3, seed=7),
            _grid(
                model,
                history,
                at,
                calculated=module.CalculatedCounts(max_horizon_branching_ratio=None),
            ),
        ]
        diagnostics = {k: v for k, v in fit.diagnostics.items() if k not in volatile}
        outputs.append(
            (
                fit.model_copy(update={"diagnostics": diagnostics}).model_dump_json(
                    exclude={"fitted_at"}
                ),
                grids,
            )
        )
    assert outputs[0] == outputs[1]
