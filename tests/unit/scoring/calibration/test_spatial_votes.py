"""The bounded votes, their inequality, and the beds without a simulator. All SYNTHETIC."""

from __future__ import annotations

import itertools
import math
from pathlib import Path

import numpy as np
import pytest

from rupture.scoring.calibration import spatial_votes as votes

ROOT = Path(__file__).resolve().parents[4]
FROZEN = votes.load_spatial(ROOT)
RNG = np.random.default_rng


@pytest.mark.parametrize("law", [votes.hole(0.03), votes.ladder(0.3).tie(2.0)])
def test_in_a_tie_the_product_has_mean_one_whatever_the_number_of_votes(law: votes.Places) -> None:
    factor = 1.0 + FROZEN.bet * np.clip(law.r, -FROZEN.clip, FROZEN.clip)
    assert float(law.p @ factor) == pytest.approx(1.0, abs=1e-12)
    assert factor.min() > 0.0


def test_the_product_is_a_supermartingale_when_windows_differ_but_the_mean_is_zero() -> None:
    """Exact enumeration: vote means of +0.5 and -0.5, the sum zero, the product's mean below 1."""
    outcomes = [((1.0, 0.75), (-1.0, 0.25)), ((1.0, 0.25), (-1.0, 0.75))]
    mean = 0.0
    for (a, p), (b, q) in itertools.product(*outcomes):
        got = votes.tally(np.array([a, b]), np.zeros(2, dtype=np.int64), 1, FROZEN.bet)
        mean += p * q * math.exp(got.log_a[0])
    assert mean == pytest.approx((1 + 0.2) * (1 - 0.2))
    assert mean <= 1.0


@pytest.mark.parametrize("seed", range(20))
def test_the_clipped_score_never_punishes_the_right_forecast(seed: int) -> None:
    rng = RNG(seed)
    a, b = rng.dirichlet(np.full(30, 0.2)) + 1e-9, rng.dirichlet(np.full(30, 0.2)) + 1e-9
    a, b = a / a.sum(), b / b.sum()
    assert float(a @ np.clip(np.log(a / b), -FROZEN.clip, FROZEN.clip)) >= 0.0


def test_a_vote_that_could_make_a_factor_negative_is_refused() -> None:
    with pytest.raises(ValueError, match="too large"):
        votes.tally(np.array([2.6]), np.zeros(1, dtype=np.int64), 1, 0.4)


def test_window_votes_are_event_means_and_empty_windows_abstain() -> None:
    got = votes.window_votes(
        np.array([1.0, -1.0, 0.5]), np.array([3.0, 1.0, 2.0]), np.array([0, 0, 2]), 3
    )
    assert got.tolist() == [0.5, 0.0, 0.5]


def test_an_event_inside_an_earlier_ones_radius_has_no_vote_and_the_rest_is_rescaled() -> None:
    distance = np.array([[0.0, 10.0, 500.0], [10.0, 0.0, 500.0], [500.0, 500.0, 0.0]])
    forecasts = np.array([[0.5, 0.3, 0.2], [0.2, 0.2, 0.6]])
    assert votes.closing_radius_km(5.0) == pytest.approx(40.0, abs=0.1)
    got = votes.cluster_votes(forecasts, np.array([0, 1, 2, 2]), np.full(4, 5.0), distance)
    # the second is within 40 km of the first; the third is sure to be in the only open cell
    assert got == pytest.approx(np.log([[0.5, 0.2], [1.0, 1.0]]), abs=1e-12)


@pytest.mark.parametrize("delta", [0.003, 0.05, 1.0])
def test_a_rung_of_the_ladder_is_a_pair_of_laws(delta: float) -> None:
    law = votes.ladder(delta)
    assert law.p.sum() == pytest.approx(1.0)
    assert float(law.p @ np.exp(-law.r)) == pytest.approx(1.0)
    assert law.mean() == pytest.approx(delta, rel=1e-3)
    assert law.tie().mean() == pytest.approx(0.0, abs=1e-12)
    assert law.under_b().mean() == pytest.approx(-delta, rel=1e-2)


def test_the_best_test_needs_fifteen_nats_of_summed_gain_for_a_small_difference() -> None:
    needed = votes.clusters_needed_by_best_test(votes.ladder(0.003))
    exact = 2.0 * (votes.Z_LEVEL + votes.Z_POWER) ** 2
    assert needed * 0.003 == pytest.approx(exact, rel=0.01)


def test_the_ceiling_agrees_with_the_normal_approximation() -> None:
    law = votes.ladder(0.01)
    limits = FROZEN.raw["limits"]["ceiling"]
    needed = votes.clusters_needed_by_best_test(law)
    upper, lower = votes.ceiling(law, needed, limits, (RNG(1), RNG(2)))
    assert lower <= upper
    assert 0.78 < lower / 20_000 < 0.82


def test_clusters_have_the_beds_mean_count() -> None:
    held = votes.clusters(FROZEN, "turkiye", "base", FROZEN.means("concentrated", 110))
    total = sum(float(size.sum()) for _, _, size in held.draw(4_000, RNG(3))) / 4_000
    assert held.rate.size == 110
    assert FROZEN.means("concentrated", 110).sum() == pytest.approx(147.1 + 55 * 0.9)
    assert total == pytest.approx(196.6, rel=0.02)


def test_the_length_formula_is_where_the_normal_sum_passes_four_times_in_five() -> None:
    n = votes.units_needed(0.05, 0.08, math.log(40.0))
    assert n * 0.05 - votes.Z_POWER * math.sqrt(n * 0.08) == pytest.approx(math.log(40.0))
    assert votes.units_needed(-0.01, 0.08, 3.0) == math.inf
