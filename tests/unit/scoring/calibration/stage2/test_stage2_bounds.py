"""SYNTHETIC. INT's bounds and PC-1, on invented counts: exact identities and values by hand."""

from __future__ import annotations

import math
from itertools import pairwise

import numpy as np
import pytest
from scipy import optimize, stats

from rupture.scoring.calibration import stage2_bounds as bounds
from rupture.scoring.calibration.bed_i import YieldLaw, count_pmf, law_of_mean
from rupture.scoring.calibration.stage2_frozen import Stage2

YIELDS = YieldLaw(alpha=1.1, beta=2.0, cap=1.5, mean_yield=0.4)
MU = np.array([[0.7, 3.1, 0.4, 9.0], [2.0, 2.0, 0.3, 5.5]])
CENTRE = 2.5


def _counts(seed: int, mu: np.ndarray, rows: int) -> np.ndarray:
    return np.random.default_rng(seed).negative_binomial(0.8, 0.8 / (0.8 + mu), (rows, mu.size))


# ---------------------------------------------------------------- INT-BET
@pytest.mark.parametrize("truth_over_bound", [1.0, 0.6])
def test_the_betting_product_has_expectation_one_at_the_true_mean(
    stage2: Stage2, truth_over_bound: float
) -> None:
    """Over the exact table of a schedule of three windows with mean ``k Lambda_w``."""
    expected = np.array([0.5, 1.3, 0.8])
    tables = [count_pmf(law_of_mean(YIELDS, truth_over_bound * m)) for m in expected]
    grid = np.stack(np.meshgrid(*(np.arange(t.size) for t in tables), indexing="ij"), axis=-1)
    weight = np.einsum("i,j,k->ijk", *tables)
    product = np.exp(bounds.log_betting_product(grid, expected, stage2.betting_fractions))
    mean = float((weight * product).sum())
    if truth_over_bound == 1.0:
        assert mean == pytest.approx(1.0, abs=1e-9)
    else:
        assert mean < 1.0


def test_the_betting_product_by_hand(stage2: Stage2) -> None:
    counts, expected = np.array([[0, 3]]), np.array([[2.0, 1.5]])
    by_hand = (0.8 * 1.2 + 0.5 * 1.5 + 0.2 * 1.8) / 3
    found = bounds.log_betting_product(counts, expected, stage2.betting_fractions)
    assert math.exp(found[0]) == pytest.approx(by_hand, rel=1e-14)


def test_the_betting_bound_is_the_largest_k_that_reaches_the_threshold(stage2: Stage2) -> None:
    baseline = np.array([0.5, 0.5, 4.0, 1.0, 2.0])
    counts = np.array([[0, 0, 0, 0, 0], [1, 0, 0, 0, 0], [9, 4, 30, 2, 0], [0, 0, 70, 0, 0]])
    found = bounds.betting_bound(stage2, counts, np.broadcast_to(baseline, counts.shape))
    assert found[0] == 0.0

    def excess(log_k: float, row: np.ndarray) -> float:
        k = math.exp(log_k)
        fractions = stage2.betting_fractions
        value = np.mean([np.prod(1 - g + g * row / (k * baseline)) for g in fractions])
        return math.log(value / stage2.betting_threshold)

    for k, row in zip(found[1:], counts[1:], strict=True):
        root = math.exp(optimize.brentq(excess, -30.0, 10.0, args=(row,), xtol=1e-13))
        assert k == pytest.approx(root, rel=1e-9)


def test_the_overreach_is_a_betting_test_at_the_scale_with_the_true_theta(stage2: Stage2) -> None:
    """``theta(k)`` rises with ``k``: ``theta(k_L) > theta`` says that ``k_L`` is above a scale."""
    row = np.array([0.6, 4.0, 1.0, 8.0, 0.6, 3.0])
    counts = 2 * _counts(3, row, 400)
    mu = np.broadcast_to(row, counts.shape)
    flags = bounds.miss_flags(stage2, counts, mu, CENTRE)
    for pair in bounds.OVERREACH_PAIRS:
        a, b = bounds.forecasts(stage2, pair, mu, CENTRE)
        weight = np.log(a / b)
        k = (mu * weight).sum(axis=1) / (b * weight).sum(axis=1)
        expected = bounds.betting_rejects(stage2, counts, k[:, None] * b)
        found = flags[f"INT-BET|{pair}|theta_at_k_L_above_theta"]
        np.testing.assert_array_equal(found, expected)
        assert 0 < found.sum() < found.size


# ---------------------------------------------------------------- INT-TS
def test_the_t_bound_by_hand(stage2: Stage2) -> None:
    d = np.array([[1.0, 2.0, 6.0], [-0.25, -0.25, -0.25]])
    lower = bounds.t_lower(d, stage2.confidence)
    s = math.sqrt((4 + 1 + 9) / 2)
    quantile = 0.95 * math.sqrt(2 / (1 - 0.95**2))  # Student's t with two degrees of freedom
    assert lower[0] == pytest.approx(3.0 - quantile * s / math.sqrt(3), rel=1e-12)
    assert lower[1] == -0.25


def test_every_pair_has_the_challenger_on_top_and_the_tie_pair_ties(stage2: Stage2) -> None:
    for pair in stage2.row("INT")["level"]["pairs"]:
        a, b = bounds.forecasts(stage2, pair, MU, CENTRE)
        assert a.shape == b.shape == MU.shape
        assert (a > b).all(), pair
    a, b = bounds.forecasts(stage2, "tie", MU, CENTRE)
    np.testing.assert_allclose(bounds.score_difference(MU, a, b), 0.0, atol=1e-13)


def test_the_pairs_are_the_files(stage2: Stage2) -> None:
    f = 10 ** (6 / 20)
    busy = MU >= CENTRE
    expected = {
        "tie": (1.75643120862617 * MU, 0.5 * MU),
        "challenger_right": (MU, MU / f),
        "baseline_right": (f * MU, MU),
        "flat": (np.full_like(MU, 1.75643120862617 * CENTRE), np.full_like(MU, 0.5 * CENTRE)),
        "baseline_too_high_when_busy": (f * MU * (1 + busy), MU * (1 + busy)),
        "ratio_varies": (np.where(busy, f, 10 ** (1 / 20)) * MU, MU),
    }
    texts = stage2.row("INT")["level"]["pairs"]
    assert set(texts) == set(expected)
    assert "B_w = 0.5 C, A_w = 1.75643120862617 C" in texts["flat"]
    for pair, (a, b) in expected.items():
        found_a, found_b = bounds.forecasts(stage2, pair, MU, CENTRE)
        np.testing.assert_allclose(found_a, a, rtol=1e-14, err_msg=pair)
        np.testing.assert_allclose(found_b, b, rtol=1e-14, err_msg=pair)


def test_misses_and_detections_by_hand(stage2: Stage2) -> None:
    """Twice the true count in every window is a miss and a detection; an empty schedule neither."""
    mu = np.full((2, 40), 6.0)
    counts = np.stack([np.full(40, 12), np.zeros(40, dtype=int)])
    flags = bounds.miss_flags(stage2, counts, mu) | bounds.detection_flags(stage2, counts, mu)
    assert set(flags) == {
        "INT-TS|tie|miss",
        "INT-BET|tie|miss",
        *(f"INT-{c}|detected@{j}" for c in ("TS", "BET") for j in (-6, -10, -3)),
    }
    for name, flag in flags.items():
        assert flag.tolist() == [True, False], name
    assert bounds.tally(flags) == dict.fromkeys(flags, 1)
    assert bounds.tally(flags, np.array([False, True])) == dict.fromkeys(flags, 0)


def test_betting_detection_is_at_the_tie_point(stage2: Stage2) -> None:
    """``k Lambda`` is 0.7221 of the truth, where the expected difference is zero."""
    f = 10 ** (-6 / 20)
    share = (1 - f) / math.log(1 / f)
    assert share == pytest.approx(0.7221, abs=5e-5)
    row = np.array([0.6, 4.0, 1.0, 8.0, 0.6, 3.0])
    counts = 2 * _counts(5, row, 300)
    mu = np.broadcast_to(row, counts.shape)
    found = bounds.detection_flags(stage2, counts, mu)["INT-BET|detected@-6"]
    expected = bounds.betting_rejects(stage2, counts, share * mu)
    np.testing.assert_array_equal(found, expected)
    assert 0 < found.sum() < found.size


def test_schedules_do_not_influence_each_other(stage2: Stage2) -> None:
    """With a mean of its own in every window of every schedule, as on Bed T."""
    rng = np.random.default_rng(11)
    mu = rng.gamma(0.7, 3.0, (60, 9)) + 0.05
    counts = rng.poisson(1.6 * mu)

    def flags(rows: slice) -> dict[str, np.ndarray]:
        out = bounds.miss_flags(stage2, counts[rows], mu[rows], CENTRE)
        return out | bounds.detection_flags(stage2, counts[rows], mu[rows])

    together = flags(slice(None))
    apart = [flags(slice(lo, hi)) for lo, hi in pairwise(range(0, 61, 1))]
    assert len(together) == 6 + 1 + 2 + 6
    for name, flag in together.items():
        np.testing.assert_array_equal(flag, np.concatenate([one[name] for one in apart]))


# ---------------------------------------------------------------- controls
def test_the_poisson_test_by_hand() -> None:
    counts = np.array([0, 1, 5, 10, 11])
    # P(N <= 0) = 0.0067, P(N <= 1) = 0.0404, P(N >= 10) = 0.0318, P(N >= 11) = 0.0137 at mean 5
    found = bounds.poisson_rejects(counts, np.full(5, 5.0), 0.025)
    assert found.tolist() == [True, False, False, False, True]


def test_pc_1_counts_busy_windows_only(stage2: Stage2) -> None:
    mu = np.array([[5.0, 4.9, 12.0], [0.2, 30.0, 6.0]])
    counts = np.array([[0, 40, 12], [9, 70, 6]])
    assert bounds.pc_1(stage2, counts, mu) == {"windows": 4, "rejected": 2}


def test_the_unsafe_side_misses_when_no_large_cluster_was_seen(stage2: Stage2) -> None:
    mu = np.full((2, 30), 2.0)
    counts = np.array([[0, 1] * 15, [0, 12] * 15])
    assert bounds.unsafe_side_misses(stage2, counts, mu).tolist() == [True, False]
    a, b = stage2.tie_multipliers[1], stage2.tie_multipliers[0]
    d = counts[0] * math.log(a / b) - 2.0 * (a - b)
    half = stats.t.ppf(0.975, 29) * d.std(ddof=1) / math.sqrt(30)
    assert d.mean() + half < 0
