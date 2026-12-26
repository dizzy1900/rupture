"""SYNTHETIC count laws against the frozen file's constants and against simulation."""

from __future__ import annotations

import math

import numpy as np
import pytest
from scipy import stats

from rupture.scoring.calibration.bed_i import (
    CountLaw,
    ScheduleLaw,
    YieldLaw,
    count_pmf,
    law_of_mean,
    simulate_counts,
    yield_pmf,
)
from rupture.scoring.calibration.frozen import Frozen

EXPONENTS = ("turkiye", "nepal")


def _moments(law: CountLaw) -> tuple[float, float]:
    pmf = count_pmf(law)
    n = np.arange(pmf.size)
    mean = float((n * pmf).sum())
    return mean, float(((n - mean) ** 2 * pmf).sum())


@pytest.mark.parametrize("exponents", EXPONENTS)
def test_every_tabulated_constant_is_reproduced(frozen: Frozen, exponents: str) -> None:
    table = frozen.raw["count_law"]["must_reproduce"][exponents]
    assert len(table) == 10
    for name, row in table.items():
        law = frozen.yield_named(exponents, name)
        assert law.multiplier == pytest.approx(row["K"], abs=6e-11), name
        if row["var_over_mean"] is None:
            assert law.variance_over_mean == math.inf
            continue
        assert law.variance_over_mean == pytest.approx(row["var_over_mean"], abs=6e-5), name
        mean, variance = _moments(law_of_mean(law, 6.0))
        assert mean == pytest.approx(6.0, abs=1e-7), name
        assert variance / mean == pytest.approx(row["var_over_mean"], abs=6e-5), name


@pytest.mark.parametrize("exponents", EXPONENTS)
def test_the_quadrature_agrees_with_twice_the_nodes(frozen: Frozen, exponents: str) -> None:
    for name in ("base", *frozen.wrong_tail_truths):
        law = frozen.yield_named(exponents, name)
        gap = np.abs(yield_pmf(law, 2048) - yield_pmf(law, 2048, 800)).max()
        assert gap < 1e-12, name


def test_alpha_is_the_one_the_published_fit_implies(frozen: Frozen) -> None:
    for exponents in EXPONENTS:
        fit = frozen.raw["exponents"][exponents]
        assert fit["a"] - fit["rho"] * fit["gamma"] == pytest.approx(fit["alpha"], abs=1e-9)


def test_same_mean_changes_keep_the_mean_and_move_the_clustering(frozen: Frozen) -> None:
    law = frozen.truth("turkiye", "base", 6.0)
    excess = frozen.yield_named("turkiye", "base").variance_over_mean - 1.0
    expected = {
        "half": (law.half_clustered(), 1.0 + excess / 2),
        "poisson": (law.poisson_same_mean(), 1.0),
        "grouped_2": (law.grouped(2), 1.0 + excess + 0.3),
        "grouped_3": (law.grouped(3), 1.0 + excess + 0.6),
        "doubled": (law.doubled_yield(), 1.0 + 2 * excess),
    }
    for name, (changed, ratio) in expected.items():
        mean, variance = _moments(changed)
        assert changed.mean == pytest.approx(6.0), name
        assert mean == pytest.approx(6.0, abs=1e-7), name
        assert variance / mean == pytest.approx(ratio, abs=1e-6), name
    assert _moments(law.scaled_k(2.0))[0] == pytest.approx(12.0, abs=1e-7)


def test_half_clustered_is_the_convolution_the_file_describes(frozen: Frozen) -> None:
    law = frozen.truth("nepal", "base", 6.0)
    clustered = count_pmf(CountLaw(law.yields, law.roots / 2))
    single = stats.poisson.pmf(np.arange(clustered.size), 3.0)
    direct = np.convolve(clustered, single)[: count_pmf(law.half_clustered()).size]
    np.testing.assert_allclose(count_pmf(law.half_clustered()), direct, atol=2e-12)


def test_the_poisson_member_is_poisson(frozen: Frozen) -> None:
    pmf = count_pmf(frozen.truth("nepal", "base", 6.0).poisson_same_mean())
    np.testing.assert_allclose(pmf, stats.poisson.pmf(np.arange(pmf.size), 6.0), atol=2e-12)


@pytest.mark.parametrize("name", ["base", "yield_x5", "cap_plus_1.5"])
def test_the_recursion_agrees_with_simulation_root_by_root(frozen: Frozen, name: str) -> None:
    law = frozen.truth("turkiye", name, 0.9)
    drawn = simulate_counts(law.yields, 0.9, 200_000, np.random.default_rng(11))
    empirical = np.cumsum(np.bincount(drawn)) / drawn.size
    exact = np.cumsum(count_pmf(law))
    n = min(empirical.size, exact.size)
    assert np.abs(empirical[:n] - exact[:n]).max() < 1.95 / math.sqrt(drawn.size)


def test_an_uncapped_law_is_simulated_and_not_tabulated(frozen: Frozen) -> None:
    law = frozen.yield_named("turkiye", "uncapped")
    with pytest.raises(ValueError, match="uncapped"):
        yield_pmf(law, 10)
    # The mean is finite (tail index 1.27); check a probability instead of it.
    drawn = simulate_counts(law, 0.9, 200_000, np.random.default_rng(12))
    x, w = np.polynomial.laguerre.laggauss(150)
    zero = float((w * np.exp(-law.multiplier * np.exp(law.alpha * x / law.beta))).sum())
    assert (drawn == 0).mean() == pytest.approx(math.exp(-3.0 * (1 - zero)), abs=0.005)


def test_schedules_and_reference_sets_are_draws_from_the_window_laws(frozen: Frozen) -> None:
    means = frozen.window_means("concentrated", 55)
    schedule = frozen.schedule("turkiye", "base", means)
    drawn = schedule.draw(4000, np.random.default_rng(13))
    np.testing.assert_allclose(drawn.mean(axis=0), means, rtol=0.12)
    sets = schedule.reference_histogram(10_000, np.random.default_rng(14))
    assert (sets.sum(axis=1) == 10_000).all()
    np.testing.assert_allclose(sets @ np.arange(sets.shape[1]) / 10_000, means, rtol=0.08)


def test_the_concentrated_bed_is_the_frozen_one(frozen: Frozen) -> None:
    means = frozen.window_means("concentrated", 55)
    assert means[25:31] == (60.0, 20.0, 10.0, 6.0, 4.0, 3.0)
    assert means.count(0.9) == 49
    assert sum(means) == pytest.approx(
        frozen.raw["beds"]["bed_I"]["concentrated"]["expected_total"]
    )
    with pytest.raises(ValueError, match="110 windows"):
        frozen.window_means("concentrated", 110)


def test_runs_cover_every_window_once() -> None:
    a, b = (law_of_mean(YieldLaw(1.0, 2.0, 3.0, 0.3), m) for m in (1.0, 2.0))
    assert ScheduleLaw((a, a, b, a)).runs() == [(a, 0, 2), (b, 2, 3), (a, 3, 4)]
