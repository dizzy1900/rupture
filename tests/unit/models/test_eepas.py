"""EEPAS, its map and the lagged ETAS against the slow reference and against closed forms.

SYNTHETIC catalogues only (ADR-0108, proposed).
"""

from __future__ import annotations

import math
from dataclasses import replace
from typing import Any

import numpy as np
import pytest

from rupture.models.eepas.fit import (
    STARTS,
    TransientProblem,
    etas_objective,
    fit_etas,
    fit_magnitudes,
    fit_mixture,
    fit_ppe,
    fit_transient,
)
from rupture.models.eepas.rates import (
    LN10,
    M_INPUT,
    M_TARGET,
    RADIUS,
    Catalog,
    LaggedEtas,
    Ppe,
    Precursors,
    Transient,
    aftershock_weights,
    near_kernel,
    pairs_all,
    pairs_near,
)
from rupture.pipelines.eepas_worlds import LAWS, YEAR, Geography, simulate
from tests.unit.models import eepas_reference as slow

START, END = 30.0 * YEAR, 50.0 * YEAR
BETA, BETA_EEP = 1.1 * LN10, 1.05 * LN10
PPE = Ppe(a=0.3, d=40.0, s=5e-13)
PPE_ALL = Ppe(a=0.02, d=15.0, s=2e-13, m_from=M_INPUT)
SHAPE: dict[str, Any] = {"a_m": 1.4, "a_t": 1.3, "sigma_a": 4.0, "b_a": 0.42, "mu": 0.3}
ETAS = LaggedEtas(a=0.8, d=35.0, s=1e-11, kappa=0.2, alpha=1.3, p=1.15, z0=18.0)


@pytest.fixture(scope="module")
def world() -> Catalog:
    rng = np.random.default_rng(np.random.SeedSequence([20270401, 900]))
    return simulate(rng, LAWS["C"], Geography(50.0, 1.0), 30.0).catalog


@pytest.fixture(scope="module")
def targets(world: Catalog) -> Catalog:
    found = world.window(START, 60.0 * YEAR, M_TARGET)
    assert found.t.size >= 8
    return found.select(np.arange(found.t.size) < 12)


@pytest.mark.parametrize("model", [PPE, PPE_ALL])
def test_maps_match_the_reference(world: Catalog, targets: Catalog, model: Ppe) -> None:
    pairs = pairs_all(world, targets, m_min=model.m_from)
    fast = np.log(model.place_rate(world, pairs) * BETA * np.exp(-BETA * (targets.m - M_TARGET)))
    settings = {"a": model.a, "d": model.d, "s": model.s, "m_from": model.m_from}
    for k in range(targets.t.size):
        expected = slow.log_rate_ppe(
            world.t, world.m, world.xyz, targets.t[k], targets.m[k], targets.xyz[k],
            beta=BETA, **settings,
        )  # fmt: skip
        assert fast[k] == pytest.approx(expected, rel=1e-10)
    for start, end in ((START, END), (END, 56.0 * YEAR)):
        assert model.count(world, start, end) == pytest.approx(
            slow.integral_ppe(world.t, world.m, start, end, **settings), rel=1e-10
        )


@pytest.mark.parametrize("weighted", [False, True])
def test_the_precursory_part_matches_the_reference(
    world: Catalog, targets: Catalog, weighted: bool
) -> None:
    weights = None
    if weighted:
        weights = np.random.default_rng(3).uniform(0.1, 1.0, world.t.size)
    model = Transient(**SHAPE, beta=BETA_EEP, weights=weights, mean_weight=0.6 if weighted else 1.0)
    columns = Precursors.of(world, targets, pairs_all(world, targets, m_min=M_INPUT))
    fast = model.density(world, targets, columns)
    names: dict[str, Any] = {
        "aM": model.a_m, "aT": model.a_t, "mu": model.mu, "beta_eep": BETA_EEP,
        "weights": weights, "mean_weight": model.mean_weight,
    }  # fmt: skip
    for k in range(targets.t.size):
        expected = slow.rate_transient(
            world.t, world.m, world.xyz, targets.t[k], targets.m[k], targets.xyz[k],
            sigA=model.sigma_a, bA=model.b_a, **names,
        )  # fmt: skip
        assert fast[k] == pytest.approx(expected, rel=1e-9)
    for start, end in ((START, END), (END, 56.0 * YEAR)):
        assert model.count(world, start, end) == pytest.approx(
            slow.integral_transient(world.t, world.m, start, end, **names), rel=1e-8
        )


@pytest.mark.parametrize("model", [ETAS, replace(ETAS, kappa=0.0)])
def test_the_lagged_etas_matches_the_reference(
    world: Catalog, targets: Catalog, model: LaggedEtas
) -> None:
    place = model.place_rate(world, pairs_near(world, targets))
    fast = place * BETA_EEP * np.exp(-BETA_EEP * (targets.m - M_INPUT))
    numbers = {"S": model.s, "kappa": model.kappa, "alpha": model.alpha, "p": model.p}
    for k in range(targets.t.size):
        expected = slow.rate_etas(
            world.t, world.m, world.xyz, targets.t[k], targets.m[k], targets.xyz[k],
            A=model.a, D=model.d, z0=model.z0, beta_eep=BETA_EEP, **numbers,
        )  # fmt: skip
        assert fast[k] == pytest.approx(expected, rel=1e-10)
    share = math.exp(-BETA_EEP * (M_TARGET - M_INPUT))
    assert share * model.count(world, START, END) == pytest.approx(
        slow.integral_etas(world.t, world.m, START, END, A=model.a, beta_eep=BETA_EEP, **numbers),
        rel=1e-10,
    )


def test_the_etas_likelihood_and_its_slopes(world: Catalog) -> None:
    value = etas_objective(world, START, END, trigger=True)
    x = np.array(
        [
            *(math.log(v) for v in (ETAS.a, ETAS.d, ETAS.s, ETAS.kappa)),
            ETAS.alpha,
            *(math.log(v) for v in (ETAS.p - 1.0, ETAS.z0)),
        ]
    )
    expected = slow.etas_loglik_595(
        world.t, world.m, world.xyz, START, END,
        A=ETAS.a, D=ETAS.d, S=ETAS.s, kappa=ETAS.kappa, alpha=ETAS.alpha, p=ETAS.p, z0=ETAS.z0,
    )  # fmt: skip
    loss, slopes = value(x)
    assert -loss == pytest.approx(expected, rel=1e-10)
    for k, step in enumerate(1e-5 * np.eye(x.size)):
        assert slopes[k] == pytest.approx(
            (value(x + step)[0] - value(x - step)[0]) / 2e-5, rel=1e-4, abs=1e-4
        )


def test_aftershock_weights_match_the_reference(world: Catalog) -> None:
    few = world.select(np.arange(world.t.size) < 500)
    fast = aftershock_weights(few, PPE, beta=BETA, beta_eep=BETA_EEP)
    expected = slow.weights_w(
        few.t, few.m, few.xyz, a=PPE.a, d=PPE.d, s=PPE.s, beta=BETA, beta_eep=BETA_EEP
    )
    np.testing.assert_allclose(fast, expected, rtol=1e-9)
    assert fast.min() < 0.5 < fast.max() <= 1.0


def test_the_near_kernel_integrates_to_one() -> None:
    r2 = np.linspace(0.0, 500.0**2, 2_000_001)
    for z in (5.0, 40.0, 300.0):
        values = near_kernel(r2, z)
        assert math.pi * np.trapezoid(values, r2) == pytest.approx(1.0, abs=1e-4)


def test_precursors_return_the_magnitude_law_they_came_from() -> None:
    model = Transient(**SHAPE, beta=BETA_EEP)
    m = M_INPUT + np.random.default_rng(5).exponential(size=400_000) / BETA_EEP
    per_event = model.scale * model.magnitude_mass(m).mean()
    assert per_event == pytest.approx(
        (1.0 - model.mu) * math.exp(-BETA_EEP * (M_TARGET - M_INPUT)), rel=0.02
    )


def test_a_model_sees_nothing_younger_than_the_lag(world: Catalog, targets: Catalog) -> None:
    last = targets.select(np.arange(targets.t.size) == targets.t.size - 1)
    t = float(last.t[0])
    old = world.select(world.t < t - 50.0)
    changed = Catalog(
        np.append(old.t, t - 50.0 + 1e-6),
        np.append(old.m, 9.0),
        np.vstack([old.xyz, last.xyz]),
    )
    model = Transient(**SHAPE, beta=BETA_EEP)
    for a in (world, changed):
        b = old
        rates = []
        for c in (a, b):
            columns = Precursors.of(c, last, pairs_all(c, last, m_min=M_INPUT))
            rates.append(
                (
                    PPE.place_rate(c, pairs_all(c, last, m_min=M_TARGET))[0],
                    ETAS.place_rate(c, pairs_near(c, last))[0],
                    model.density(c, last, columns)[0],
                )
            )
        assert rates[0] == rates[1]


def test_fits_use_nothing_from_the_end_of_their_window_on(world: Catalog) -> None:
    cut = world.select(world.t < END)
    sizes = fit_magnitudes(world, END)
    assert sizes == fit_magnitudes(cut, END)
    assert fit_ppe(world, START, END, beta=sizes.beta) == fit_ppe(cut, START, END, beta=sizes.beta)
    static = fit_etas(world, START, END)
    assert static == fit_etas(cut, START, END)
    assert fit_etas(world, START, END, static=static.model) == fit_etas(
        cut, START, END, static=static.model
    )


def test_the_eepas_fit_is_no_worse_than_its_starts_and_stays_in_range(world: Catalog) -> None:
    known = world.window(0.0, END, M_INPUT)
    targets = known.window(START, END, M_TARGET)
    pairs = pairs_all(known, targets, m_min=M_TARGET)
    problem = TransientProblem(
        known,
        targets,
        Precursors.of(known, targets, pairs_all(known, targets, m_min=M_INPUT)),
        PPE.place_rate(known, pairs) * BETA * np.exp(-BETA * (targets.m - M_TARGET)),
        PPE.count(known, START, END),
        START,
        END,
        BETA_EEP,
    )
    fitted = fit_transient(problem)
    assert fitted.log_likelihood == pytest.approx(problem.log_likelihood(fitted.model))
    assert all(fitted.log_likelihood >= problem.log_likelihood(problem.model(x)) for x in STARTS)
    assert 1.0 <= fitted.model.a_m <= 1.5
    assert 0.0 <= fitted.model.mu <= 1.0


def test_a_catalogue_out_of_order_is_refused() -> None:
    with pytest.raises(ValueError, match="order of time"):
        Catalog(np.array([2.0, 1.0]), np.array([6.0, 6.0]), np.eye(3)[:2] * RADIUS)


def test_the_mixture_is_at_its_maximum() -> None:
    rng = np.random.default_rng(8)
    a, b = rng.lognormal(size=60), rng.lognormal(size=60)

    def likelihood(u: float, v: float) -> float:
        return float(np.log(u * a + v * b).sum()) - 50.0 * u - 70.0 * v

    u, v = fit_mixture((a, b), (50.0, 70.0))
    best = likelihood(u, v)
    assert 50.0 * u + 70.0 * v == pytest.approx(60.0, rel=1e-6)
    for step in (-0.01, 0.01):
        assert likelihood(u + step, v) < best + 1e-6
        assert likelihood(u, v + step) < best + 1e-6
