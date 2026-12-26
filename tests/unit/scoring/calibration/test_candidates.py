"""SYNTHETIC. The candidate procedures against independent versions of the same algorithm."""

from __future__ import annotations

import math

import numpy as np
import pytest
from scipy import stats

from rupture.scoring.blocks import moving_block_bootstrap
from rupture.scoring.calibration import candidates as cand
from rupture.scoring.calibration.frozen import Frozen, factor
from rupture.scoring.calibration.plan import cal_c_pairs, cal_d_pairs, challenger_is_worse
from rupture.scoring.calibration.rows import tie_pair


def _differences(rows: int = 40, n: int = 55, seed: int = 1) -> np.ndarray:
    counts = np.random.default_rng(seed).negative_binomial(0.4, 0.3, (rows, n))
    return np.asarray(counts * math.log(3.5) - 1.25)


def test_the_t_interval_is_scipys() -> None:
    d = _differences()
    lower, upper = cand.t_interval(d, 0.95)
    for i, row in enumerate(d):
        theirs = stats.ttest_1samp(row, 0.0).confidence_interval(0.95)
        assert (lower[i], upper[i]) == pytest.approx((theirs.low, theirs.high))


def test_diebold_mariano_uses_the_lag_zero_variance() -> None:
    d = _differences(rows=1)
    lower, upper = cand.diebold_mariano_interval(d, 0.95)
    half = 1.959964 * math.sqrt(((d - d.mean()) ** 2).mean() / 55)
    assert (upper[0] - lower[0]) / 2 == pytest.approx(half, rel=1e-6)


class _Starts:
    """Hands the same block starts to the published bootstrap, one resample at a time."""

    def __init__(self, starts: np.ndarray) -> None:
        self._rows = iter(starts)

    def integers(self, low: int, high: int, size: int) -> np.ndarray:
        row = next(self._rows)
        assert (low, high, size) == (0, 55, row.size)
        return row


@pytest.mark.parametrize("block", [1, 2, 3, 5, 8])
def test_the_moving_block_interval_is_the_published_algorithm(block: int) -> None:
    """One event a window makes the published per-event statistic the mean over windows."""
    d = _differences(rows=1)[0]
    windows = [
        {
            "pooling": {
                "log_rates": [x],
                "benchmark_log_rates": [0.0],
                "n_forecast": 0.0,
                "benchmark_n_forecast": 0.0,
            }
        }
        for x in d
    ]
    starts = np.random.default_rng(3).integers(0, 55, size=(400, math.ceil(55 / block)))
    theirs = moving_block_bootstrap(
        windows,
        block_length=block,
        n_resamples=400,
        rng=_Starts(starts),  # type: ignore[arg-type]
    )
    ours = np.percentile(cand.moving_block_means(d, starts.T, block), [2.5, 97.5])
    assert tuple(ours) == pytest.approx((theirs.lower, theirs.upper), abs=1e-12)


def test_the_moving_block_interval_draws_every_start() -> None:
    d = _differences(rows=2)
    lower, upper = cand.moving_block_interval(d, 0.95, 1, 20_000, np.random.default_rng(4))
    expected = np.sqrt(d.var(axis=1) / 55)
    np.testing.assert_allclose((upper - lower) / (2 * 1.96), expected, rtol=0.05)


def _subsampling_by_hand(d: np.ndarray, b: int) -> tuple[float, float]:
    n, mean = d.size, d.mean()
    values = []
    for i in range(n - b + 1):
        run = d[i : i + b]
        gap = run.mean() - mean
        if run.max() == run.min():
            values.append(0.0 if abs(gap) < 1e-12 else math.copysign(math.inf, gap))
        else:
            values.append(math.sqrt(b) * gap / run.std(ddof=1))
    q_low, q_high = np.quantile(values, [0.025, 0.975], method="inverted_cdf")
    scale = d.std(ddof=1) / math.sqrt(n)
    return mean - q_high * scale, mean - q_low * scale


@pytest.mark.parametrize(("n", "b"), [(55, 11), (110, 15)])
def test_subsampling_agrees_with_a_direct_loop(n: int, b: int) -> None:
    assert cand.subsampling_block(n) == b
    d = _differences(rows=200, n=n)
    lower, upper = cand.subsampling_interval(d, 0.95)
    for i, row in enumerate(d):
        assert (lower[i], upper[i]) == pytest.approx(_subsampling_by_hand(row, b))


def test_subsampling_handles_constant_runs_and_constant_schedules() -> None:
    row = np.zeros(55)
    row[27] = 100.0  # every run without window 28 is constant and below the mean
    lower, upper = cand.subsampling_interval(np.stack([row, np.ones(55)]), 0.95)
    assert upper[0] == math.inf
    assert (lower[1], upper[1]) == (1.0, 1.0)


def test_the_tie_pair_has_an_expected_difference_of_zero(frozen: Frozen) -> None:
    b, a = tie_pair(frozen.row("CAL-B")["pair"])
    assert (math.log(a) - a) - (math.log(b) - b) == pytest.approx(0.0, abs=1e-14)


def test_the_exact_tie_of_cal_c_is_a_tie(frozen: Frozen) -> None:
    pair = next(p for p in cal_c_pairs(frozen) if p.key.endswith("tie"))
    assert cand.true_theta_sign(pair.a, factor(pair.b)) == 0


def test_the_judged_pairs_are_the_ones_the_frozen_file_lists(frozen: Frozen) -> None:
    grid = [p for p in cal_c_pairs(frozen) if p.key.startswith("C-b")]
    keys = [tuple(int(x) for x in p.key.split("|")[1:]) for p in grid]
    better = {key for key, pair in zip(keys, grid, strict=True) if not challenger_is_worse(pair)}
    assert len(grid) == 32
    assert better == {
        (2, -2),
        (3, -3),
        (3, -2),
        (4, -4),
        (4, -3),
        (4, -2),
        (-3, 2),
        (-4, 3),
        (-4, 2),
    }
    assert all(challenger_is_worse(p) for p in cal_d_pairs(frozen))
    assert len(cal_d_pairs(frozen)) == 9 * 6


def test_preference_outcomes_follow_the_frozen_order() -> None:
    scales = np.array([factor(j) for j in range(-14, 15)])
    kept = np.zeros((6, 29), dtype=bool)
    kept[1, [0, 14]] = True  # reaches the lower end
    kept[2, 10:13] = True  # only scales well below one
    kept[3, 14:18] = True  # one and above
    kept[4, 8:20] = True  # both sides of the break-even
    kept[5, 28] = True
    outcome = cand.family_preference(kept, scales, factor(-2))
    names = [cand.Preference(o).name for o in outcome]
    assert names == [
        "FAMILY_REJECTED",
        "NOT_DECIDABLE",
        "A_PREFERRED_IN_FAMILY",
        "B_PREFERRED_IN_FAMILY",
        "NOT_DISTINGUISHED",
        "NOT_DECIDABLE",
    ]
    assert cand.outcome_counts(outcome) == [1, 2, 1, 1, 1]


def test_a_retained_tie_prefers_neither() -> None:
    """At a scale where the two forecasts tie, neither can be preferred."""
    b, a = factor(-6), 1.75367813550239
    scales = np.array([factor(j) for j in range(-14, 15)])
    kept = np.zeros((1, 29), dtype=bool)
    kept[0, 20] = True  # the true scale, relative to B
    assert cand.family_preference(kept, scales, a / b)[0] == cand.Preference.NOT_DISTINGUISHED


def test_support_needs_every_power() -> None:
    rejected = np.array([False, True])
    assert cand.supported(rejected, {"a": 0.8, "b": 0.9}, 0.8).tolist() == [True, False]
    assert cand.supported(rejected, {"a": 0.8, "b": 0.79}, 0.8).tolist() == [False, False]
