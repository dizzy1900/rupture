"""The conditioned M, S and CL power, checked against pycsep itself rather than against a formula.

``csep.core.poisson_evaluations._poisson_likelihood_test`` is the function every published M, S
and CL verdict under ``reports/protocol/`` came out of. These tests call it on the same arrays and
require the same statistic, the same null law and, for a named alternative, the same rejection
rate within Monte Carlo error.
"""

from __future__ import annotations

import numpy as np
import pytest
from csep.core.poisson_evaluations import _number_test_ndarray, _poisson_likelihood_test
from scipy import stats

from rupture.scoring import consistency_power as cp

CONDITIONED = [cp.ConsistencyTest.M, cp.ConsistencyTest.S, cp.ConsistencyTest.CL]
MAGNITUDES = np.array([5.0, 5.5, 6.0])
N_OBSERVED = 30


def _forecast(total: float = 12.0, n_space: int = 24) -> np.ndarray:
    """Total far from ``N_OBSERVED``, so an unconditioned calculation cannot pass by accident."""
    base = np.linspace(1.0, 9.0, n_space)[:, None] * np.array([0.7, 0.25, 0.05])[None, :]
    return np.asarray(base / base.sum() * total, dtype=np.float64)


def _pycsep(
    forecast: np.ndarray, counts: np.ndarray, test: cp.ConsistencyTest, *, n_simulations: int = 1
) -> tuple[float, np.ndarray]:
    """``(observed statistic, simulated statistics)`` by the call pycsep's own test makes."""
    if test is cp.ConsistencyTest.M:
        forecast, counts = forecast.sum(axis=0), counts.sum(axis=0)
    elif test is cp.ConsistencyTest.S:
        forecast, counts = forecast.sum(axis=1), counts.sum(axis=1)
    _, observed, simulated = _poisson_likelihood_test(
        forecast,
        counts,
        num_simulations=n_simulations,
        seed=20261224,
        use_observed_counts=True,
        normalize_likelihood=test is not cp.ConsistencyTest.CL,
    )
    return float(observed), np.asarray(simulated, dtype=np.float64)


def _draw(rates: np.ndarray, n: int, rng: np.random.Generator) -> np.ndarray:
    return rng.multinomial(n, (rates / rates.sum()).ravel()).reshape(rates.shape)


def _alternative(forecast: np.ndarray, test: cp.ConsistencyTest) -> np.ndarray:
    if test is cp.ConsistencyTest.M:
        return cp.magnitude_tilt_alternative(forecast, delta_b=-0.4, magnitudes=MAGNITUDES)
    return 0.7 * forecast + 0.3 * forecast[::-1]  # part of the rate moved to the quiet cells


@pytest.mark.parametrize("test", CONDITIONED)
def test_the_conditioned_statistic_is_the_one_pycsep_records(test: cp.ConsistencyTest) -> None:
    rng = np.random.default_rng(1)
    forecast = _forecast()
    for n in (1, 2, 7, N_OBSERVED, 200):
        counts = _draw(forecast, n, rng)
        observed, _ = _pycsep(forecast, counts, test)
        assert cp.statistic(forecast, counts, test, conditioned=True) == pytest.approx(
            observed, rel=1e-12
        )


@pytest.mark.parametrize("test", CONDITIONED)
def test_the_conditioned_null_is_pycseps_null(test: cp.ConsistencyTest) -> None:
    rng = np.random.default_rng(2)
    forecast = _forecast()
    _, theirs = _pycsep(forecast, _draw(forecast, N_OBSERVED, rng), test, n_simulations=4000)
    ours = cp.simulate_statistics(
        forecast, test, n_observed=N_OBSERVED, n_simulations=4000, rng=rng
    )
    # Rounded, because equal likelihoods differ in their last bits and would split a tie.
    assert stats.ks_2samp(np.round(ours, 9), np.round(theirs, 9)).pvalue > 0.001


@pytest.mark.parametrize("test", CONDITIONED)
def test_the_unconditioned_null_is_not_pycseps(test: cp.ConsistencyTest) -> None:
    """The defect this variant fixes, kept visible: without the count the laws differ outright."""
    rng = np.random.default_rng(3)
    forecast = _forecast()
    _, theirs = _pycsep(forecast, _draw(forecast, N_OBSERVED, rng), test, n_simulations=2000)
    ours = cp.simulate_statistics(forecast, test, n_simulations=2000, rng=rng)
    assert stats.ks_2samp(ours, theirs).pvalue < 1e-6


@pytest.mark.parametrize("test", CONDITIONED)
def test_the_power_is_the_rate_at_which_pycsep_rejects(test: cp.ConsistencyTest) -> None:
    """Run pycsep's verdict on catalogues drawn from the alternative and count rejections."""
    rng = np.random.default_rng(4)
    forecast = _forecast()
    truth = _alternative(forecast, test)
    result = cp.simulated_power(
        forecast, truth, test, n_observed=N_OBSERVED, n_simulations=8000, rng=rng
    )
    assert result.power is not None
    assert 0.1 < result.power < 0.99  # an alternative the comparison can discriminate on

    # pycsep's null depends on the observation only through its count, so one draw of it serves.
    _, null = _pycsep(forecast, _draw(truth, N_OBSERVED, rng), test, n_simulations=8000)
    trials = 1500
    rejected = 0
    for _ in range(trials):
        observed = cp.statistic(forecast, _draw(truth, N_OBSERVED, rng), test, conditioned=True)
        rejected += float(np.mean(null <= observed + 1e-9)) < 0.05
    rate = rejected / trials
    # Sampling error of the rate, plus the threshold's own (a tail read off 8000 draws, twice).
    assert abs(rate - result.power) < 4.0 * np.sqrt(0.25 / trials) + 0.01


@pytest.mark.parametrize("test", CONDITIONED)
def test_a_conditioned_test_cannot_see_a_rate_error(test: cp.ConsistencyTest) -> None:
    rng = np.random.default_rng(5)
    forecast = _forecast()
    result = cp.simulated_power(
        forecast,
        cp.rate_multiplier_alternative(forecast, 10.0),
        test,
        n_observed=N_OBSERVED,
        n_simulations=4000,
        rng=rng,
    )
    assert result.power is not None
    assert result.power < 0.07


def test_only_the_conditioned_tests_take_an_observed_count() -> None:
    rng = np.random.default_rng(6)
    for test in (cp.ConsistencyTest.N, cp.ConsistencyTest.L):
        with pytest.raises(ValueError, match="does not condition"):
            cp.rejection_region(_forecast(), test, n_observed=5, n_simulations=100, rng=rng)
    with pytest.raises(ValueError, match="at least one observed event"):
        cp.rejection_region(
            _forecast(), cp.ConsistencyTest.M, n_observed=0, n_simulations=100, rng=rng
        )


def test_the_published_verdict_is_strict_and_judges_values_between_simulated_ones() -> None:
    null = np.repeat([-9.0, -5.0, -1.0], [4, 1, 95])  # tails 0.04, 0.05, 1.0
    region = cp.published_region(null, cp.ConsistencyTest.M, alpha=0.05)
    observed = np.array([-9.0, -7.0, -5.0, -3.0, -1.0])
    expected = np.array([float(np.mean(null <= x)) < 0.05 for x in observed])
    assert region.rejects(observed).tolist() == expected.tolist()
    assert expected.tolist() == [True, True, False, False, False]


# ------------------------------------------------------------------------------ the exact N-test
@pytest.mark.parametrize("total", [0.3, 1.0, 3.6, 3.8, 8.8, 40.0])
def test_the_n_acceptance_range_is_pycseps(total: float) -> None:
    low, high = cp.number_test_acceptance(total)
    for n in range(int(total * 3) + 12):
        rejected = min(_number_test_ndarray(total, n)) < 0.025
        assert rejected == (not low <= n <= high), n


def test_an_empty_window_passes_the_n_test_below_three_point_seven_expected_events() -> None:
    edge = -np.log(0.025)
    assert cp.number_test_acceptance(edge - 0.01)[0] == 0
    assert cp.number_test_acceptance(edge + 0.01)[0] == 1


def test_the_exact_n_power_agrees_with_simulation() -> None:
    rng = np.random.default_rng(7)
    exact = cp.exact_number_test_power(8.8, 17.6)
    low, high = cp.number_test_acceptance(8.8)
    drawn = rng.poisson(17.6, size=200_000)
    assert exact == pytest.approx(float(np.mean((drawn < low) | (drawn > high))), abs=0.005)
    assert cp.exact_number_test_power(8.8, 8.8) < 0.05
