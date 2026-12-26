"""``MizrahiETAS.forecast(superpose=k)``: k continuations in one call must mean what k calls mean.

Everything here is SYNTHETIC: invented parameters and an invented history of six earthquakes, issued
on the test region's polygon. No number in this file is a fit, a catalogue or a forecast.

One scale is stated in three places (the sources are repeated, the background rate is multiplied,
the sum is divided by the number of continuations), and a slip in any one of them gives a plausible
forecast of the wrong size. The first two tests are exact: they look at what the package is handed,
then replace it by a stub whose output is proportional to its input. The third runs the package.
"""

from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta
from typing import Any

import numpy as np
import pandas as pd
import pytest

from rupture.adapters.forecasting import etas_mizrahi
from rupture.adapters.forecasting.etas_mizrahi import MizrahiETAS
from rupture.domain import (
    Catalog,
    Event,
    FitResult,
    MagnitudeRecord,
    MagnitudeType,
    Provenance,
    Region,
)
from rupture.domain.forecast import snapshot_hash
from tests.unit.forecasting.test_etas_expected import synthetic_parameters

ISSUE = datetime(2020, 1, 1, tzinfo=UTC)
HORIZON = timedelta(days=30)
BACKGROUND_EVENTS = 20.0  # expected in the region within the horizon, above the law's edge
MC = 3.0
# (days before issue, latitude, longitude, magnitude), well inside the polygon
HISTORY = (
    (400.0, 35.9, -118.2, 6.1),
    (90.0, 36.4, -118.9, 3.3),
    (40.0, 35.6, -117.6, 4.4),
    (6.0, 36.1, -118.4, 6.7),
    (1.0, 35.8, -117.9, 7.8),
    (0.2, 35.8, -117.9, 3.1),
)


def _synthetic_history(region: Region) -> Catalog:
    provenance = Provenance(
        source="synthetic",
        retrieved_at=ISSUE,
        licence="none: invented",
        adapter_version="tests",
        notes="SYNTHETIC: six invented events, not observations",
    )
    events = tuple(
        Event(
            id=f"synthetic-{i}",
            origin_time=ISSUE - timedelta(days=days),
            latitude=latitude,
            longitude=longitude,
            depth_km=10.0,
            magnitude=MagnitudeRecord(value=mw, type=MagnitudeType.MW),
            mw=mw,
            mw_conversion="synthetic",
            source_catalog="synthetic",
            source_event_id=f"synthetic-{i}",
            provenance=provenance,
        )
        for i, (days, latitude, longitude, mw) in enumerate(HISTORY)
    )
    return Catalog(
        id="synthetic/superpose",
        region_id=region.id,
        events=events,
        built_at=ISSUE,
        builder_version="synthetic",
    )


@pytest.fixture(scope="module")
def problem(committed_fit: FitResult, region: Region) -> tuple[MizrahiETAS, Catalog]:
    """A SYNTHETIC fit in the committed fit's envelope: every parameter is replaced."""
    parameters = synthetic_parameters(n=0.8)
    area = float(committed_fit.diagnostics["area_km2"])
    parameters["log10_mu"] = math.log10(BACKGROUND_EVENTS / (area * HORIZON.days))
    fit = FitResult.model_validate(
        {
            **committed_fit.model_dump(),
            "parameters": parameters,
            "parameter_snapshot_hash": snapshot_hash(parameters),
            "log_likelihood": None,
        }
    )
    model = MizrahiETAS(auxiliary_years=0.5)
    model.load_fit(fit, region)
    return model, _synthetic_history(region)


def _issue(problem: tuple[MizrahiETAS, Catalog], **kwargs: Any) -> np.ndarray:
    model, history = problem
    return model.forecast(history, ISSUE, HORIZON, **kwargs).counts()


def _replace_package(monkeypatch: pytest.MonkeyPatch, stand_in: Any) -> None:
    monkeypatch.setattr(etas_mizrahi.etas_sim, "simulate_catalog_continuation", stand_in)


NO_EVENTS = pd.DataFrame(
    {"time": [], "latitude": [], "longitude": [], "magnitude": [], "is_background": []}
)


# ------------------------------------------------------------------ exact
def test_synthetic_every_source_is_repeated_and_the_background_rate_multiplied(
    problem, monkeypatch
) -> None:
    calls: list[tuple[pd.DataFrame, dict[str, Any]]] = []

    def recorder(sources: pd.DataFrame, **kwargs: Any) -> pd.DataFrame:
        calls.append((sources.copy(), kwargs))
        return NO_EVENTS

    _replace_package(monkeypatch, recorder)
    _issue(problem, n_simulations=60)
    _issue(problem, n_simulations=60, superpose=20)
    plain, superposed = calls[:60], calls[60:]
    assert len(superposed) == 3  # 60 continuations, 20 to a call

    one, one_kwargs = plain[0]
    assert len(one) == len(HISTORY)
    for many, many_kwargs in superposed:
        assert many.index.is_unique  # the package keys offspring by parent label
        assert len(many) == 20 * len(one)
        copies = many.groupby("time")
        assert (copies.size() == 20).all()
        pd.testing.assert_frame_equal(
            copies.first().reset_index()[list(one.columns)],
            one.sort_values("time").reset_index(drop=True),
            check_dtype=False,
        )
        assert (copies.nunique().to_numpy() <= 1).all()  # copies, not blends of two sources

        before, after = dict(one_kwargs["parameters"]), dict(many_kwargs["parameters"])
        rate = 10.0 ** (after.pop("log10_mu") - before.pop("log10_mu"))
        assert rate == pytest.approx(20.0, rel=1e-12)
        assert after == before
        same = set(one_kwargs) - {"parameters"}
        assert set(many_kwargs) == set(one_kwargs)
        assert all(many_kwargs[k] == one_kwargs[k] for k in same)


@pytest.mark.parametrize("superpose", [2, 20, 60])
def test_synthetic_a_simulator_proportional_to_its_input_gives_the_same_forecast(
    problem, monkeypatch, superpose
) -> None:
    """The stub returns one aftershock per source, and one per expected background event."""
    area = float(problem[0].fit_result.diagnostics["area_km2"])

    def proportional(sources: pd.DataFrame, **kwargs: Any) -> pd.DataFrame:
        mu = 10.0 ** kwargs["parameters"]["log10_mu"]
        n_background = round(mu * area * HORIZON.days)
        where = [
            *zip(sources["latitude"], sources["longitude"], strict=True),
            *[(36.0, -118.0)] * n_background,
        ]
        latitudes, longitudes = zip(*where, strict=True)
        return pd.DataFrame(
            {
                "time": ISSUE.replace(tzinfo=None) + timedelta(days=1),
                "latitude": latitudes,
                "longitude": longitudes,
                "magnitude": MC,
                "is_background": False,
            }
        )

    _replace_package(monkeypatch, lambda *_args, **_kwargs: NO_EVENTS)
    analytic = _issue(problem, n_simulations=60).sum()
    _replace_package(monkeypatch, proportional)
    plain = _issue(problem, n_simulations=60)
    np.testing.assert_allclose(
        _issue(problem, n_simulations=60, superpose=superpose), plain, rtol=1e-12
    )
    # and the size is the one the stub was asked for: six sources and six background events,
    # against the six background events placed analytically
    assert (plain.sum() - analytic) / analytic == pytest.approx(
        (len(HISTORY) + BACKGROUND_EVENTS) / BACKGROUND_EVENTS, rel=1e-3
    )


# ------------------------------------------------------------------ the package itself
def test_synthetic_plain_and_superposed_runs_of_the_package_agree_in_size(
    problem, monkeypatch
) -> None:
    """Triggered events per continuation. Seeded, so the outcome is fixed, not a coin toss.

    One continuation scatters by under ten events around thirty, so the mean of 30 plain ones is
    good to about 1.5 and the superposed mean is better. The history triggers about 16 and the
    background about 14, so forgetting to scale either one costs over twice the tolerance, and a
    wrong divisor costs a factor.
    """
    package = etas_mizrahi.etas_sim.simulate_catalog_continuation
    _replace_package(monkeypatch, lambda *_args, **_kwargs: NO_EVENTS)
    analytic = _issue(problem, n_simulations=1).sum()
    _replace_package(monkeypatch, package)

    def triggered(**kwargs: Any) -> float:
        share = _issue(problem, **kwargs).sum() / analytic - 1.0
        return float(share * BACKGROUND_EVENTS)

    plain = triggered(n_simulations=30, seed=1)
    superposed = triggered(n_simulations=1000, superpose=200, seed=2)
    assert superposed == pytest.approx(plain, abs=6.0)
