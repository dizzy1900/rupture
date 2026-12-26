"""Offspring within a horizon, and the likelihood the stored parameters do not maximise.

The small fit is on real events (the committed California slice). The committed profile is checked
against the committed fits it describes.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest
from etas import inversion as etas_inversion
from scipy.integrate import quad

from rupture.adapters.forecasting.etas_mizrahi import THETA_KEYS
from rupture.adapters.forecasting.etas_repaired import model_for
from rupture.adapters.forecasting.etas_taper import YEAR_DAYS, WindowLikelihood, offspring_within
from rupture.domain import FitResult
from rupture.pipelines.repaired_baseline import CUTOFFS, PUBLISHED_MC, Cell, read_fit
from tests.unit.forecasting.test_etas_repaired import CUTOFF, _recipe

REPO = Path(__file__).resolve().parents[3]


@pytest.fixture(scope="module")
def small(fixture_catalog, region):
    model = model_for(_recipe(region), array_steps=True)
    fit = model.fit_recipe(fixture_catalog, region)
    return model, fit, WindowLikelihood(model, fixture_catalog, region)


def _turkiye() -> FitResult:
    return read_fit(Cell("turkiye-eaf", CUTOFFS[1], "EVA"), REPO / "baselines")


# ------------------------------------------------------------------ a horizon
def test_offspring_for_ever_is_the_branching_ratio_of_the_fit_file() -> None:
    fit = _turkiye()
    assert offspring_within(fit.parameters, math.inf) == pytest.approx(
        fit.diagnostics["branching_ratio"], rel=1e-9
    )


@pytest.mark.parametrize("days", [1.0, YEAR_DAYS, 10 * YEAR_DAYS])
def test_offspring_within_a_horizon_is_the_kernel_integrated_that_far(days) -> None:
    p = _turkiye().parameters
    c, tau = 10 ** p["log10_c"], 10 ** p["log10_tau"]
    # in log time, where the kernel is smooth from seconds to decades
    in_time, _ = quad(
        lambda u: (
            math.exp(u) * math.exp(-(math.exp(u) - c) / tau) * math.exp(-u * (1 + p["omega"]))
        ),
        math.log(c),
        math.log(days + c),
        epsabs=0,
        epsrel=1e-10,
        limit=500,
    )
    alpha = p["a"] - p["rho"] * p["gamma"]
    in_space = math.pi / p["rho"] * 10 ** (-p["rho"] * p["log10_d"])
    expected = 10 ** p["log10_k0"] * p["beta"] / (p["beta"] - alpha) * in_space * in_time
    assert offspring_within(p, days) == pytest.approx(expected, rel=1e-7)


def test_no_average_over_magnitudes_is_none_not_a_number() -> None:
    p = {**_turkiye().parameters, "a": 9.0}
    assert offspring_within(p, YEAR_DAYS) is None


# ------------------------------------------------------------------ the likelihood
def test_it_is_the_likelihood_stored_with_the_fit(small) -> None:
    _, fit, likelihood = small
    assert likelihood(likelihood.stored) == pytest.approx(fit.log_likelihood, abs=1e-6)


def test_the_stored_parameters_do_not_maximise_it_and_the_profile_is_below_its_maximum(
    small,
) -> None:
    _, _, likelihood = small
    found = likelihood.profile((3.0, 5.0))
    best = found["maximum"]["log_likelihood"]
    assert best > found["stored"]["log_likelihood"] + 0.1
    for row, held in zip(found["profile"], (3.0, 5.0), strict=True):
        assert row["log10_tau"] == held
        assert row["log_likelihood"] <= best + 1e-3


def test_the_packages_step_favours_a_short_taper(small, fixture_catalog, region) -> None:
    """Its objective is the EM one plus, per source, offspring x log(share inside the window)."""
    model, _, _ = small
    plain = model_for(_recipe(region))
    plain.load_fit(model.fit_result, region)
    state = plain.issuance_state(model.history_for(fixture_catalog, CUTOFF), CUTOFF)
    pairs, sources = state.calc.pij, state.calc.source_events.copy()
    theta = np.array([model.fit_result.parameters[k] for k in THETA_KEYS])
    low = model.recipe.law_edge
    clocks = ["pos_source_to_start_time_distance", "source_to_end_time_distance"]

    def objectives(log10_tau: float) -> tuple[float, float]:
        at = theta.copy()
        at[THETA_KEYS.index("log10_tau")] = log10_tau
        kernel = etas_inversion.triggering_kernel(
            [
                pairs["time_distance"],
                pairs["spatial_distance_squared"],
                pairs["source_magnitude"],
                None,
            ],
            [np.array([at[0], None, *at[1:]]), low],
        )
        inside = etas_inversion.expected_aftershocks(
            [sources["source_magnitude"], *(sources[k] for k in clocks)], [at[1:], low]
        )
        ever = etas_inversion.expected_aftershocks(
            sources["source_magnitude"], [at[1:], low], no_start=True, no_end=True
        )
        exact = float((pairs["Pij"] * np.log(kernel)).sum() - inside.sum())
        extra = float((sources["l_hat"] * np.log(inside / ever)).sum())
        package = -etas_inversion.neg_log_likelihood(at[1:], pairs, sources, low)
        return package - exact, extra

    (short_gap, short_extra), (long_gap, long_extra) = objectives(3.0), objectives(6.0)
    # equal up to a constant that no parameter enters
    assert long_gap - short_gap == pytest.approx(long_extra - short_extra, rel=1e-6)
    assert long_extra < short_extra < 0.0


def test_a_catalogue_that_did_not_make_the_fit_is_refused(small, fixture_catalog, region) -> None:
    model, _, _ = small
    fewer = fixture_catalog.model_copy(update={"events": fixture_catalog.events[5:]})
    with pytest.raises(ValueError, match="training slice"):
        WindowLikelihood(model, fewer, region)


# ------------------------------------------------------------------ the committed profile
def test_the_committed_profile_describes_the_committed_fits() -> None:
    path = REPO / "reports" / "repaired-baseline" / "taper-profile.json"
    fits = json.loads(path.read_text(encoding="utf-8"))["fits"]
    assert len(fits) == 8
    for region_id in PUBLISHED_MC:
        for cutoff in CUTOFFS:
            for label in ("---", "EVA"):
                fit = read_fit(Cell(region_id, cutoff, label), REPO / "baselines")
                found = fits[f"{region_id}/{cutoff:%Y-%m-%d}/{label}"]
                assert found["stored"]["log_likelihood"] == pytest.approx(
                    fit.log_likelihood, abs=1e-5
                )
                assert found["stored"]["branching_ratio"] == pytest.approx(
                    fit.diagnostics["branching_ratio"], rel=1e-9
                )
