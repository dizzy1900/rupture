"""Where the level is never raised, the engine reproduces the pinned ``etas`` package.

Acceptance test 7. The catalogue is SYNTHETIC: the committed ADR-0066 fixture is Californian
2018-2019 and may not be read by anything that tests this score (objection F2). The timestamps
handed to the package are a clock for simulated events, not a claim about any date.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest
from etas import inversion as etas_inversion

from rupture.adapters.forecasting.etas_mizrahi import point_process_log_likelihood
from rupture.domain.recorded_events import LevelSteps
from rupture.scoring.recorded_event.model import plain_etas, recorded_event_etas_i
from rupture.scoring.recorded_event.score import RecordedCatalogue, ScoreTable, evaluate
from rupture.scoring.recorded_event.synthetic import SyntheticCatalogue

from .conftest import SMALL

NS_PER_DAY = 86_400e9
CLOCK = pd.Timestamp("1970-01-01")


@pytest.fixture(scope="module")
def package_and_engine(complete_catalogue: SyntheticCatalogue):
    cat = complete_catalogue
    setup = cat.setup
    law, p = setup.law, setup.parameters
    rec = cat.as_recorded()
    ns = np.rint(rec.days * NS_PER_DAY).astype(np.int64)
    frame = pd.DataFrame(
        {
            "latitude": rec.lat,
            "longitude": rec.lon,
            "time": CLOCK + pd.to_timedelta(ns, unit="ns"),
            "magnitude": law.m_ref + law.delta_m * rec.bin_index,
        },
        index=pd.Index([f"synthetic-{i}" for i in range(len(rec))], name="id"),
    )
    theta = p.as_package()
    lo, hi = setup.window
    metadata = {
        "name": "SYNTHETIC",
        "catalog": frame,
        "auxiliary_start": CLOCK,
        "timewindow_start": CLOCK + pd.Timedelta(days=lo),
        "timewindow_end": CLOCK + pd.Timedelta(days=hi),
        "mc": law.m_ref,
        "delta_m": law.delta_m,
        "coppersmith_multiplier": 100,
        "shape_coords": [[lat, lon] for lon, lat in setup.geometry.lon_lat_vertices],
        "beta": math.log(10.0),
        "theta_0": theta,
    }
    calc = etas_inversion.ETASParameterCalculation(metadata)
    calc.prepare()
    calc.theta = theta
    array = etas_inversion.parameter_dict2array(theta)
    calc.pij, calc.target_events, calc.source_events, calc.n_hat, calc.i_hat = (
        calc.expectation_step(array, calc.m_ref - calc.delta_m / 2.0)
    )
    quiet = RecordedCatalogue(
        days=rec.days,
        lon=rec.lon,
        lat=rec.lat,
        bin_index=rec.bin_index,
        level=np.zeros(len(rec), dtype=np.int64),
        dataset=rec.dataset,
        time_ns=ns,
    )
    flat = LevelSteps(edges=np.asarray(setup.window, dtype=np.float64), level=np.array([0]))
    tables = {
        make.__name__: evaluate(
            make(p),
            quiet,
            law,
            flat,
            setup.geometry,
            [setup.window],
            mode="package-equivalence",
            package_area_km2=float(calc.area),
            options=SMALL,
        )
        for make in (plain_etas, recorded_event_etas_i)
    }
    return calc, tables, frame


def test_per_event_rates_are_the_packages_total_rates(package_and_engine) -> None:
    calc, tables, frame = package_and_engine
    table: ScoreTable = tables["plain_etas"]
    mu = 10.0 ** float(calc.theta["log10_mu"])
    package = (mu / calc.target_events["P_background"]).reindex(frame.index[table.target_row])
    assert len(calc.target_events) == table.n_targets > 100
    assert not package.isna().any()
    relative = np.abs(np.exp(table.log_rate) / package.to_numpy(dtype=np.float64) - 1.0)
    assert relative.max() < 1e-8
    assert np.exp(table.log_rate).max() / mu > 100.0, "the comparison must reach triggered rates"


def test_the_three_terms_are_the_adapters(package_and_engine) -> None:
    calc, tables, _ = package_and_engine
    table: ScoreTable = tables["plain_etas"]
    package = point_process_log_likelihood(calc)
    observed = float(np.sum(table.log_rate))
    background = float(table.background_part().sum())
    triggering = float(table.compensator().sum()) - background
    assert package.n_targets == table.n_targets
    assert observed == pytest.approx(package.observed_term, rel=1e-8)
    assert background == pytest.approx(package.background_integral, rel=1e-8)
    assert triggering == pytest.approx(package.triggering_integral, rel=1e-8)
    assert table.ground() == pytest.approx(package.total, rel=1e-8)


def test_e1_in_package_mode_is_the_same_numbers_where_the_curve_is_flat(package_and_engine) -> None:
    _, tables, _ = package_and_engine
    a, b = tables["plain_etas"], tables["recorded_event_etas_i"]
    assert a.log_rate.tobytes() == b.log_rate.tobytes()
    assert a.exposure_by_level.tobytes() == b.exposure_by_level.tobytes()


def test_the_exact_mode_differs_from_the_package_in_the_ways_it_says(
    package_and_engine,
    complete_catalogue: SyntheticCatalogue,
) -> None:
    """No distance cut (rates can only rise) and kernel mass inside the region (fewer expected)."""
    _, tables, _ = package_and_engine
    package_mode: ScoreTable = tables["plain_etas"]
    setup = complete_catalogue.setup
    rec = complete_catalogue.as_recorded()
    quiet = RecordedCatalogue(
        days=rec.days,
        lon=rec.lon,
        lat=rec.lat,
        bin_index=rec.bin_index,
        level=np.zeros(len(rec), dtype=np.int64),
        dataset=rec.dataset,
    )
    flat = LevelSteps(edges=np.asarray(setup.window, dtype=np.float64), level=np.array([0]))
    exact = evaluate(
        plain_etas(setup.parameters),
        quiet,
        setup.law,
        flat,
        setup.geometry,
        [setup.window],
        options=SMALL,
    )
    assert np.all(exact.log_rate >= package_mode.log_rate - 1e-12)
    triggered_exact = float(exact.compensator().sum() - exact.background_part().sum())
    triggered_package = float(
        package_mode.compensator().sum() - package_mode.background_part().sum()
    )
    assert 0.5 * triggered_package < triggered_exact < triggered_package
