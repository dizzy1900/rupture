"""ETAS-I issuance and likelihood (ADR-0073), on the real Ridgecrest sequence.

The parameters are the committed plain-ETAS fit's, relabelled: every assertion here is an identity
that must hold at *any* parameters, so no ETAS-I fit is needed and none is implied. The check
against known parameters is synthetic and lives at the bottom.
"""

from __future__ import annotations

import json
import math
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from etas import inversion as etas_inversion

from rupture.adapters.forecasting.etas_mizrahi import (
    DEFAULT_THETA_0,
    MizrahiETAS,
    refuse_unless_correction_exists,
)
from rupture.domain import (
    HELMSTETTER_2006,
    Catalog,
    Event,
    EventType,
    FitResult,
    MagnitudeRecord,
    MagnitudeType,
    Provenance,
    Region,
    snap_mc_up,
    snapshot_hash,
    stai_mc_current,
    stai_mc_steps,
)
from rupture.domain.region import TectonicSetting
from rupture.pipelines import synthetic_etas
from tests.unit.forecasting.conftest import FIT_CUTOFF, HORIZON

REPO_ROOT = Path(__file__).resolve().parents[3]
AFTER_RIDGECREST = datetime(2019, 7, 8, tzinfo=UTC)
MC = 3.0


def _relabelled(fit: FitResult, catalog: Catalog, region: Region, end: datetime) -> FitResult:
    """The committed parameters as an ETAS-I fit whose window closes at ``end``."""
    training = MizrahiETAS.training_slice(catalog, region, end, fit.mc)
    return fit.model_copy(
        update={
            "model_id": "etas-i-mizrahi",
            "fit_cutoff": end,
            "training_catalog_hash": training.event_hash(),
            "n_events": len(training),
        }
    )


@pytest.fixture(scope="module")
def etas_i(committed_fit: FitResult, fixture_catalog: Catalog, region: Region) -> MizrahiETAS:
    model = MizrahiETAS(auxiliary_years=0.5, incompleteness=HELMSTETTER_2006)
    model.load_fit(_relabelled(committed_fit, fixture_catalog, region, AFTER_RIDGECREST), region)
    return model


def _history(catalog: Catalog, region: Region, issue: datetime) -> Catalog:
    return MizrahiETAS.training_slice(catalog, region, issue, MC)


# --------------------------------------------------------------------------- Mc(t) in between
def test_the_step_function_is_the_snapped_curve_at_every_instant() -> None:
    """Against the quadratic definition, at random instants rather than at events."""
    rng = np.random.default_rng(20261224)
    for _ in range(40):
        n = int(rng.integers(1, 80))
        days = np.round(rng.random(n) * 2.0, 4)
        mags = np.round(rng.random(n) * 4.0 + 3.0, 1)
        steps = stai_mc_steps(days, mags, background_mc=3.0, delta_m=0.1, window=(0.0, 3.0))
        assert (steps.end > steps.start).all()
        assert (steps.start[1:] >= steps.end[:-1]).all()

        at = rng.random(500) * 3.0
        k = np.searchsorted(steps.start, at, side="right") - 1
        got = np.array(
            [
                steps.above_background[j] if j >= 0 and t < steps.end[j] else 0.0
                for t, j in zip(at, k, strict=True)
            ]
        )
        raw = np.full(at.size, 3.0)
        for t, m in zip(days, mags, strict=True):
            later = at > t
            raw[later] = np.maximum(raw[later], HELMSTETTER_2006.mc_after(m, at[later] - t))
        assert got == pytest.approx(snap_mc_up(raw, 0.1) - 3.0, abs=1e-6)


def test_the_step_function_agrees_with_the_per_event_thresholds() -> None:
    days = np.array([0.0, 0.001, 0.01, 0.02, 1.0])
    mags = np.array([7.0, 4.0, 6.0, 3.0, 3.0])
    steps = stai_mc_steps(days, mags, background_mc=3.0, delta_m=0.1, window=(0.0, 2.0))
    per_event = snap_mc_up(stai_mc_current(days, mags, background_mc=3.0), 0.1) - 3.0
    for t, want in zip(days[1:], per_event[1:], strict=True):
        # Just before the event: at its own instant it has already begun to raise the curve.
        inside = (steps.start < t) & (steps.end >= t)
        got = steps.above_background[inside]
        assert (got[0] if got.size else 0.0) == pytest.approx(want, abs=1e-6)


def test_a_background_off_the_magnitude_grid_is_refused() -> None:
    with pytest.raises(ValueError, match="grid"):
        stai_mc_steps([0.0], [6.0], background_mc=3.05, delta_m=0.1, window=(0.0, 1.0))


# --------------------------------------------------------------------------- issuance
def test_each_source_answers_for_the_events_missed_around_it(
    etas_i: MizrahiETAS, fixture_catalog: Catalog, region: Region
) -> None:
    history = _history(fixture_catalog, region, AFTER_RIDGECREST)
    state = etas_i.issuance_state(history, AFTER_RIDGECREST)
    sources = state.sources
    fit = etas_i.fit_result
    assert fit is not None
    p = fit.parameters
    alpha = p["a"] - p["rho"] * p["gamma"]

    above = sources["source_completeness_above_ref"].to_numpy(dtype=float)
    factor = sources["xi_plus_1"].to_numpy(dtype=float)
    assert (above > 0.05).sum() > 50, "Ridgecrest must exercise the correction"
    assert factor == pytest.approx(np.exp((p["beta"] - alpha) * above))
    assert (factor[above > 0.05] > 1.0).all()
    # The likelihood and the inversion read the same column from the expectation step.
    in_pij = state.calc.pij["xi_plus_1"].groupby(level="source_id").first()
    shared = sources.index.intersection(in_pij.index)
    assert sources.loc[shared, "xi_plus_1"].to_numpy() == pytest.approx(in_pij[shared].to_numpy())
    # Events recorded below their own Mc(t) are the ones the factor stands in for: not both.
    assert len(sources) < len(history)


def test_plain_etas_keeps_a_factor_of_one(
    committed_fit: FitResult, fixture_catalog: Catalog, region: Region
) -> None:
    plain = MizrahiETAS(auxiliary_years=0.5)
    plain.load_fit(committed_fit, region)
    history = _history(fixture_catalog, region, FIT_CUTOFF)
    assert (plain.issuance_state(history, FIT_CUTOFF).sources["xi_plus_1"] == 1).all()


def test_with_no_incompleteness_the_two_models_issue_the_same_grid(
    committed_fit: FitResult, fixture_catalog: Catalog, region: Region
) -> None:
    """The degenerate case: no event before the cutoff was recorded while Mc stood above 3.0."""
    history = _history(fixture_catalog, region, FIT_CUTOFF)
    plain = MizrahiETAS(auxiliary_years=0.5)
    plain.load_fit(committed_fit, region)
    incomplete = MizrahiETAS(auxiliary_years=0.5, incompleteness=HELMSTETTER_2006)
    incomplete.load_fit(_relabelled(committed_fit, fixture_catalog, region, FIT_CUTOFF), region)

    kwargs = {"n_simulations": 5, "seed": 11}
    a = plain.forecast(history, FIT_CUTOFF, HORIZON, **kwargs)
    b = incomplete.forecast(history, FIT_CUTOFF, HORIZON, **kwargs)
    assert a.expected_counts == b.expected_counts
    assert (a.model_id, b.model_id) == ("etas-mizrahi", "etas-i-mizrahi")


def test_the_correction_is_refused_where_it_does_not_exist(
    etas_i: MizrahiETAS, fixture_catalog: Catalog, region: Region
) -> None:
    fit = etas_i.fit_result
    assert fit is not None
    explosive = {**fit.parameters, "a": fit.parameters["beta"] + 3.0}
    assert explosive["a"] - explosive["rho"] * explosive["gamma"] > explosive["beta"]
    with pytest.raises(ValueError, match="undefined"):
        refuse_unless_correction_exists(explosive, explosive["beta"])

    model = MizrahiETAS(auxiliary_years=0.5, incompleteness=HELMSTETTER_2006)
    model.load_fit(
        fit.model_copy(
            update={
                "parameters": explosive,
                "parameter_snapshot_hash": snapshot_hash(explosive),
            }
        ),
        region,
    )
    history = _history(fixture_catalog, region, AFTER_RIDGECREST)
    with pytest.raises(ValueError, match="undefined"):
        model.issuance_state(history, AFTER_RIDGECREST)

    bounded = MizrahiETAS(auxiliary_years=0.5, incompleteness=HELMSTETTER_2006, m_max=8.0)
    bounded.load_fit(fit, region)
    with pytest.raises(ValueError, match="m_max"):
        bounded.issuance_state(history, AFTER_RIDGECREST)


def test_a_fit_that_ends_where_the_factor_is_undefined_is_not_converged(
    fixture_catalog: Catalog, region: Region
) -> None:
    """The final parameters are forced: the question is what ``fit`` does with them, not whether
    this inversion would reach them."""

    class Forced(MizrahiETAS):
        excess = 0.2

        def _invert_capped(self, calc: Any) -> tuple[bool, str]:
            theta = dict(DEFAULT_THETA_0)
            theta["a"] = float(calc.beta) + theta["rho"] * theta["gamma"] + self.excess
            calc.theta, calc.i = {**theta, "log10_iota": None}, 1
            calc.pij, calc.target_events, calc.source_events, calc.n_hat, calc.i_hat = (
                calc.expectation_step(
                    etas_inversion.parameter_dict2array(calc.theta), calc.m_ref - calc.delta_m / 2
                )
            )
            calc.inversion_done = True
            return True, "forced"

    def fitted(end: datetime, excess: float) -> FitResult:
        model = Forced(auxiliary_years=0.5, incompleteness=HELMSTETTER_2006)
        model.excess = excess
        return model.fit(fixture_catalog, region, end, mc=MC)

    undefined = fitted(AFTER_RIDGECREST, 0.2)
    assert undefined.converged is False
    assert "responsibility factor is undefined" in (undefined.notes or "")
    assert "undefined" in undefined.diagnostics["converged_reason"]
    assert fitted(AFTER_RIDGECREST, -0.2).converged is True


def test_a_grid_records_what_changes_its_draws(
    etas_i: MizrahiETAS, model: MizrahiETAS, fixture_catalog: Catalog, region: Region
) -> None:
    plain_history = _history(fixture_catalog, region, FIT_CUTOFF)
    options: dict[str, Any] = {"n_simulations": 2, "seed": 1}
    plain = model.forecast(plain_history, FIT_CUTOFF, HORIZON, **options).notes or ""
    assert plain.endswith("seed=1")
    superposed = model.forecast(plain_history, FIT_CUTOFF, HORIZON, superpose=2, **options)
    assert "superpose=2" in (superposed.notes or "")

    history = _history(fixture_catalog, region, AFTER_RIDGECREST)
    used = len(etas_i.issuance_state(history, AFTER_RIDGECREST).sources)
    notes = etas_i.forecast(history, AFTER_RIDGECREST, timedelta(days=1), **options).notes or ""
    assert "offset=4.5 decay=0.75" in notes
    assert f"{used} events at or above their own Mc(t)" in notes
    assert used < len(history)


def test_superposed_continuations_have_the_law_of_separate_ones(
    committed_fit: FitResult, fixture_catalog: Catalog, region: Region
) -> None:
    """Same expectation, compared through independent batches of each."""
    model = MizrahiETAS(auxiliary_years=0.5)
    model.load_fit(committed_fit, region)
    history = _history(fixture_catalog, region, FIT_CUTOFF)
    totals = {
        superpose: np.array(
            [
                model.forecast(
                    history,
                    FIT_CUTOFF,
                    HORIZON,
                    n_simulations=40,
                    seed=100 * superpose + i,
                    superpose=superpose,
                ).total_expected()
                for i in range(6)
            ]
        )
        for superpose in (1, 40)
    }
    spread = math.sqrt(sum(t.var(ddof=1) / t.size for t in totals.values()))
    assert abs(totals[1].mean() - totals[40].mean()) < 4.0 * spread
    with pytest.raises(ValueError, match="divide"):
        model.forecast(history, FIT_CUTOFF, HORIZON, n_simulations=10, superpose=3)


# --------------------------------------------------------------------------- likelihood
def test_there_is_no_etas_i_likelihood(etas_i: MizrahiETAS, fixture_catalog: Catalog) -> None:
    with pytest.raises(NotImplementedError, match="ADR-0073"):
        etas_i.log_likelihood(fixture_catalog)


# --------------------------------------------------------------------------- synthetic
def _synthetic_catalog(events: synthetic_etas.Events) -> Catalog:
    origin = datetime(2000, 1, 1, tzinfo=UTC)
    provenance = Provenance(
        source="synthetic",
        retrieved_at=origin,
        licence="Apache-2.0",
        adapter_version="synthetic-etas-1",
        notes="SYNTHETIC: drawn from a declared ETAS process; not an observation",
    )
    return Catalog(
        id="synthetic",
        built_at=origin,
        builder_version="synthetic-etas-1",
        events=tuple(
            Event(
                id=f"synthetic-{i}",
                origin_time=origin + timedelta(days=float(events.days[i])),
                latitude=float(events.latitudes[i]),
                longitude=float(events.longitudes[i]),
                depth_km=10.0,
                magnitude=MagnitudeRecord(
                    value=round(float(events.magnitudes[i]), 1),
                    type=MagnitudeType.MWW,
                    agency="synthetic",
                ),
                mw=round(float(events.magnitudes[i]), 1),
                mw_conversion="synthetic",
                event_type=EventType.EARTHQUAKE,
                source_catalog="synthetic",
                source_event_id=str(i),
                provenance=provenance,
            )
            for i in range(events.days.size)
        ),
    )


def test_the_adapter_applies_the_factor_the_synthetic_study_checks(
    committed_fit: FitResult,
) -> None:
    """The study is pure numpy; this is what ties its result to the code that issues forecasts."""
    s = synthetic_etas
    events = s.simulate(np.random.default_rng(3), 500.0)
    kept, above = s.record(events)
    assert (above[kept] > 0.05).sum() > 10
    catalog = _synthetic_catalog(events.where(kept))
    end = datetime(2000, 1, 1, tzinfo=UTC) + timedelta(days=500)
    region = Region(
        id="synthetic-square",
        name="SYNTHETIC square (not a place under study)",
        polygon=((s.WEST, s.SOUTH), (s.EAST, s.SOUTH), (s.EAST, s.NORTH), (s.WEST, s.NORTH)),
        depth_max_km=50.0,
        tectonic_setting=TectonicSetting.TRANSFORM,
        target_min_magnitude=s.MC,
    )
    model = MizrahiETAS(incompleteness=s.SYNTHETIC_STAI)
    fit = committed_fit.model_copy(
        update={
            "model_id": model.model_id,
            "region_id": region.id,
            "fit_cutoff": end,
            "mc": s.MC,
            "parameters": dict(s.TRUE_PARAMETERS),
            "parameter_snapshot_hash": snapshot_hash(s.TRUE_PARAMETERS),
            "diagnostics": {
                "auxiliary_start": "2000-01-01T00:00:00+00:00",
                "timewindow_start": "2000-02-01T00:00:00+00:00",
                "delta_m": s.DELTA_M,
                "coppersmith_multiplier": 100.0,
            },
        }
    )
    model.load_fit(fit, region)
    issued = model.issuance_state(catalog, end).sources["xi_plus_1"].to_numpy(dtype=float)
    assert np.sort(issued) == pytest.approx(np.sort(s.responsibility(above[kept])))


def test_the_committed_synthetic_study_is_what_the_adr_rests_on() -> None:
    """Too long for a unit test, so its committed output is checked instead."""
    path = REPO_ROOT / "reports/protocol/synthetic/eval/etas-i-synthetic-check.json"
    study = json.loads(path.read_text(encoding="utf-8"))
    assert study["label"].startswith("SYNTHETIC")
    assert study["true_parameters"] == synthetic_etas.TRUE_PARAMETERS
    assert study["replicates"] >= 1000
    assert study["seed"] == synthetic_etas.SEED
    assert study["rules"] == {
        "tested_above": synthetic_etas.TESTED_ABOVE,
        "ratio_tolerance": synthetic_etas.RATIO_TOLERANCE,
        "z_limit": synthetic_etas.Z_LIMIT,
    }

    # Issuance is unbiased with the factor, and the study could have seen it fail without.
    issued = study["issuance_over_truth"]
    assert issued["with_factor"]["passes"]
    assert issued["with_factor"]["largest_replicate_share_of_variance"] < 0.1
    assert not issued["factor_1_control"]["passes"]

    # The thinned likelihood is right given every event, and biased given only recorded ones.
    assert study["likelihood_integral_over_recorded_events"]["exact"]["passes"]
    assert study["likelihood_plug_in_over_exact"]["z"] < -5.0, "the reason it is refused"
