"""The rank statistics, checked against their definitions. Every count here is SYNTHETIC."""

from __future__ import annotations

import math

import numpy as np
import pytest
from csep.core.catalog_evaluations import get_quantiles
from scipy import integrate, stats

from rupture.scoring import rank


def _reference(rng: np.random.Generator, n_windows: int = 7, size: int = 200) -> np.ndarray:
    means = np.linspace(0.2, 6.0, n_windows)[:, None]
    return np.asarray(rng.poisson(means * rng.gamma(1.0, 1.0, (n_windows, size))))


@pytest.mark.parametrize(
    ("n_windows", "base", "extended"), [(55, 10_000, 100_000), (110, 13_200, 132_000)]
)
def test_reference_sizes_follow_the_design_formula(
    n_windows: int, base: int, extended: int
) -> None:
    assert rank.base_size(n_windows) == base
    assert rank.extended_size(n_windows) == extended
    assert rank.single_window_available(base, n_windows)
    assert not rank.single_window_available(999, n_windows)


def test_ranks_reproduce_pycsep_quantiles_exactly() -> None:
    rng = np.random.default_rng(1)
    reference = _reference(rng)
    for observed in (0, 1, 3, 9, 60):
        row = np.full(reference.shape[0], observed)
        below, equal = rank.count_below_and_equal(row, reference)
        size = reference.shape[1]
        for w, counts in enumerate(reference):
            delta_1, delta_2 = get_quantiles(counts, observed)
            assert (size - below[w]) / size == delta_1
            assert (below[w] + equal[w]) / size == delta_2


def test_histogram_and_array_ranks_agree_and_a_count_beyond_the_table_ranks_top() -> None:
    rng = np.random.default_rng(2)
    reference = _reference(rng)
    tables = rank.CountReference.from_counts(reference)
    for observed in (np.arange(7), np.full(7, 10_000)):
        below, equal = tables.ranks(observed)
        direct = rank.count_below_and_equal(observed, reference)
        np.testing.assert_array_equal(below, direct[0])
        np.testing.assert_array_equal(equal, direct[1])
    assert (below == reference.shape[1]).all()
    assert (equal == 0).all()


def test_p_values_are_the_conservative_monte_carlo_ones() -> None:
    p_lo, p_hi, p_two = rank.p_values(np.array([0, 5, 9]), np.array([0, 3, 0]), 9)
    np.testing.assert_allclose(p_lo, [0.1, 0.9, 1.0])
    np.testing.assert_allclose(p_hi, [1.0, 0.5, 0.1])
    np.testing.assert_allclose(p_two, [0.2, 1.0, 0.2])


@pytest.mark.parametrize(("below", "equal"), [(0, 0), (0, 40), (37, 11), (98, 1), (99, 0)])
def test_seed_free_scores_are_averages_over_the_rank_interval(below: int, equal: int) -> None:
    size = 99
    a, b = below / (size + 1), (below + equal + 1) / (size + 1)
    unit = 2.0**-rank.SCORE_BITS
    location, dispersion = rank.observation_scores(np.array([below]), np.array([equal]), size)
    first = integrate.quad(stats.norm.ppf, a, b, epsabs=1e-10)[0] / (b - a)
    second = integrate.quad(lambda u: stats.norm.ppf(u) ** 2, a, b, epsabs=1e-10)[0] / (b - a)
    assert location[0] * unit == pytest.approx(first, abs=1e-6)
    assert dispersion[0] * unit == pytest.approx(second - 1.0, abs=1e-6)


@pytest.mark.parametrize(
    ("size", "largest", "largest_square"), [(10_000, 3.96, 15.7), (999, 3.37, 11.4)]
)
def test_one_window_contributes_at_most_the_published_bound(
    size: int, largest: float, largest_square: float
) -> None:
    location, dispersion = rank.observation_scores(np.array([size]), np.array([0]), size)
    unit = 2.0**-rank.SCORE_BITS
    assert location[0] * unit == pytest.approx(largest, abs=0.005)
    assert dispersion[0] * unit + 1.0 == pytest.approx(largest_square, abs=0.05)


def test_reference_values_have_mean_zero_scores_in_every_window() -> None:
    tables = rank.CountReference.from_counts(_reference(np.random.default_rng(3)))
    location, dispersion = rank.unpack(tables.packed_values())
    assert (np.abs(location.mean(axis=1)) <= 1.0).all()
    assert (np.abs(dispersion.mean(axis=1)) <= 1.0).all()


def test_packing_is_lossless() -> None:
    rng = np.random.default_rng(4)
    location = rng.integers(-(2**28), 2**28, 1000)
    dispersion = rng.integers(-(2**31), 2**31, 1000)
    again = rank.unpack(rank.pack(location, dispersion))
    np.testing.assert_array_equal(again[0], location)
    np.testing.assert_array_equal(again[1], dispersion)


def test_too_many_windows_are_refused_rather_than_overflowed() -> None:
    packed = np.zeros((400, 13_200), dtype=np.int64)
    with pytest.raises(ValueError, match="overflow"):
        rank.draw_law_product(packed, 10, np.random.default_rng(0))


def test_the_law_product_redraws_each_window_from_its_own_set() -> None:
    """Two windows of three values: the nine sums are equally likely, and signs are applied."""
    tables = rank.CountReference.from_counts(np.array([[0, 1, 2], [0, 0, 5]]))
    packed = tables.packed_values()
    location, dispersion = rank.unpack(packed)
    law = rank.draw_law_product(
        packed, 90_000, np.random.default_rng(5), {"difference": np.array([1, -1])}
    )
    expected = np.array([[a + b for b in location[1]] for a in location[0]]).ravel()
    for value in np.unique(expected):
        share = (law.location == value).mean()
        assert share == pytest.approx((expected == value).mean(), abs=0.01)
    differences = {int(a - b) for a in location[0] for b in location[1]}
    assert set(np.unique(law.signed["difference"]).tolist()) == differences
    assert set(np.unique(law.dispersion).tolist()) == {
        int(a + b) for a in dispersion[0] for b in dispersion[1]
    }


@pytest.mark.parametrize("level", [0.05 / 6, 0.05, 0.2])
def test_critical_values_make_the_same_decisions_as_p_values(level: float) -> None:
    rng = np.random.default_rng(6)
    for n in (100, 20_000):
        reference = rng.integers(-300, 300, n)  # many ties
        observed = np.arange(-310, 310)
        low, high = rank.critical_values(reference, level)
        ordered = np.sort(reference)
        np.testing.assert_array_equal(observed < low, rank.lower_p(ordered, observed) <= level)
        np.testing.assert_array_equal(observed > high, rank.upper_p(ordered, observed) <= level)


def test_a_window_is_named_only_on_its_extended_set() -> None:
    base = np.zeros((55, 10), dtype=np.int64)
    base[:, 0] = 10_000
    reference = rank.CountReference(base)
    observed = np.zeros((1, 55), dtype=np.int64)
    calls = []

    def extend(at_the_observation: int) -> np.ndarray:
        calls.append(at_the_observation)
        further = np.zeros((55, 10), dtype=np.int64)
        further[:, 0] = 90_000 - at_the_observation
        further[:, 9] = at_the_observation
        return further

    assert not reference.named_windows(observed, lambda: extend(0)).any()
    assert calls == []  # nothing near the threshold, nothing extended
    observed[0, 3] = 9
    # tau = 0.05 / 165; p_two = 2 (1 + E) / 100 001, so fourteen ties name it and fifteen do not
    named = reference.named_windows(observed, lambda: extend(14))
    assert np.flatnonzero(named[0]).tolist() == [3]
    assert not reference.named_windows(observed, lambda: extend(15)).any()


def test_the_consistency_record_names_the_component_and_side() -> None:
    rng = np.random.default_rng(7)
    tables = rank.CountReference(rng.multinomial(10_000, [0.25] * 4, size=55))
    low = rank.consistency_test(np.zeros(55, dtype=np.int64), tables, rng, n_schedules=20_000)
    assert low.rejected
    assert low.rejecting_components[0] == "location: ranks low"
    assert "location: ranks high" not in low.rejecting_components
    assert not low.single_window_tested
    fair = rank.consistency_test(np.arange(55) % 4, tables, rng, n_schedules=20_000)
    assert not {"location: ranks low", "location: ranks high"} & set(fair.rejecting_components)


def test_the_score_difference_test_equals_the_count_test_when_the_difference_is_linear() -> None:
    """With only totals in play ``D_w`` is linear in the count, whose ranks it keeps or reverses."""
    rng = np.random.default_rng(8)
    reference = _reference(rng, n_windows=20, size=999)
    observed = _reference(rng, n_windows=20, size=1)[:, 0]
    tables = rank.CountReference.from_counts(reference)
    location = float(tables.pooled(observed)[0]) * 2.0**-rank.SCORE_BITS
    for slope in (0.3, -0.7):
        result = rank.score_difference_test(
            slope * observed - 0.1, slope * reference - 0.1, np.random.default_rng(9)
        )
        assert result.statistic == pytest.approx(math.copysign(1.0, slope) * location, abs=1e-4)
    assert "law" in result.render("B", 0.05)
    assert "preferred" not in result.render("B", 0.05)


def test_randomised_scores_are_uniform_ranks_under_the_law() -> None:
    rng = np.random.default_rng(10)
    values = rng.poisson(0.9, (20_000, 100))
    below, equal = rank.count_below_and_equal(values[:, 0], values[:, 1:])
    z = rank.randomised_scores(below, equal, 99, rng.random(20_000))
    clipped = stats.norm.cdf(z)
    assert clipped.min() >= 0.01 - 1e-12
    inside = clipped[(clipped > 0.0101) & (clipped < 0.9899)]
    assert stats.kstest(inside, "uniform", args=(0.01, 0.98)).pvalue > 0.001
