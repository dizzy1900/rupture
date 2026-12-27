"""SYNTHETIC. The rank rows of Bed T on arbitrary arrays: no simulator and no frozen cell."""

from __future__ import annotations

import math

import numpy as np
import pytest
from scipy.special import ndtri

from rupture.scoring import rank
from rupture.scoring.calibration.rows import Config, Streams
from rupture.scoring.calibration.stage2_frozen import BED_T, Stage2
from rupture.scoring.calibration.stage2_rank import (
    DOM_COUNTS,
    DOM_LOWER,
    DOM_PLANTED,
    ScheduleTests,
    b_law_levels,
    b_law_steps,
    dominated,
    extension_histogram,
    imp_mean,
    kish_effective_windows,
)
from tests.unit.scoring.calibration.stage2.made_up import N_WINDOWS, Recording

CONFIG = Config("turkiye", "bedT-quiet", N_WINDOWS, "J0")
BASE, FULL = 2_000, 20_000


def _tests(
    frozen: Stage2, counts: np.ndarray, sets: np.ndarray, further: np.ndarray, mu: np.ndarray
) -> ScheduleTests:
    streams = Streams(frozen, BED_T, CONFIG, 1)
    return ScheduleTests(
        streams, 4, counts=counts, mu=mu, centre=2.0, sets=sets, extend=lambda near: further[near]
    )


# ---------------------------------------------------------------- the extension
def test_dummy_catalogues_change_no_named_window() -> None:
    """Against rank.p_values on each window's own enlarged row, at the threshold of 55 windows."""
    n_windows, base, extra = 55, 10_000, 90_000
    rng = np.random.default_rng(20261226)
    means = rng.uniform(0.3, 4.0, n_windows)
    sets = rng.poisson(means[:, None], (n_windows, base))
    everything = rng.poisson(means[:, None], (n_windows, extra))
    observed = rng.poisson(means)
    # some windows clearly beyond, and some on either side of the threshold
    observed[:12] = [np.sort(row)[-k] for k, row in enumerate(everything[:12], start=1)]
    observed[12:16] = sets[12:16].max(axis=1) + 5
    reference = rank.CountReference.from_counts(sets)
    near = reference.needs_extension(observed)
    asked: list[int] = []

    def extend() -> np.ndarray:
        asked.append(int(near.sum()))
        return extension_histogram(near, everything[near], extra)

    named = reference.named_windows(observed, extend)
    threshold = rank.single_window_threshold(n_windows)
    expected = np.zeros(n_windows, dtype=bool)
    for w in np.flatnonzero(near):
        row = np.concatenate([sets[w], everything[w]])
        below, equal = np.array([(row < observed[w]).sum()]), np.array([(row == observed[w]).sum()])
        expected[w] = rank.p_values(below, equal, row.size)[2][0] <= threshold
    assert named.tolist() == expected.tolist()
    assert asked == [near.sum()]
    assert 0 < expected.sum() < near.sum() < n_windows


def test_the_extension_must_have_its_full_size() -> None:
    near = np.array([True, False, True])
    with pytest.raises(ValueError, match="further sets"):
        extension_histogram(near, np.zeros((2, 9), dtype=np.int64), 10)
    with pytest.raises(ValueError, match="further sets"):
        extension_histogram(near, np.zeros((3, 10), dtype=np.int64), 10)
    made = extension_histogram(near, np.array([[0, 2, 2], [1, 1, 0]]), 3)
    assert made.tolist() == [[1, 0, 2], [3, 0, 0], [1, 2, 0]]
    none = extension_histogram(np.array([False, False]), np.zeros((0, 3), dtype=np.int64), 3)
    assert none.tolist() == [[3], [3]]


# ---------------------------------------------------------------- one schedule
@pytest.fixture(scope="module")
def arrays() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    rng = np.random.default_rng(7)
    mu = np.linspace(0.8, 3.7, N_WINDOWS)
    sets = rng.poisson(mu[:, None], (N_WINDOWS, BASE))
    further = rng.poisson(mu[:, None], (N_WINDOWS, FULL - BASE))
    counts = rng.poisson(mu)
    counts[3] = 40
    return counts, sets, further, mu


def test_the_seed_free_tests_are_the_rank_modules(
    invented2: Stage2, arrays: tuple[np.ndarray, ...]
) -> None:
    counts, sets, further, mu = arrays
    tests = _tests(invented2, counts, sets, further, mu)
    steps, levels = b_law_steps(invented2), b_law_levels(invented2)
    assert (steps, levels) == ((-6, 6), (0.05, 0.025))
    flags = tests.seed_free(steps, levels)
    slug = CONFIG.slug
    reference = rank.CountReference.from_counts(sets)
    record = rank.consistency_test(
        counts,
        reference,
        invented2.generator(BED_T, slug, 1, "pool:4"),
        extend=lambda: extension_histogram(tests.near, further[tests.near], FULL - BASE),
    )
    assert record.named_windows == (3,)
    assert flags["single"].tolist() == [True]
    assert flags["total"].tolist() == [record.rejected]
    rejecting = record.rejecting_components
    assert flags["location_high"][0] == ("location: ranks high" in rejecting)
    assert flags["dispersion_high"][0] == ("dispersion: law too narrow" in rejecting)
    # B's law, for the challenger whose sign changes: the general test on D_w itself
    a, b = np.sqrt(2.0 * mu), mu
    d = counts * np.log(a / b) - (a - b)
    d_sets = sets * np.log(a / b)[:, None] - (a - b)[:, None]
    general = rank.score_difference_test(d, d_sets, np.random.default_rng(3))
    assert flags["b_law:pooled@0.05"][0] == (general.p_value <= 0.05)
    signs = np.sign(a - b).astype(np.int64)
    signed = reference.signed_location(counts, signs)
    assert float(signed) * 2.0**-rank.SCORE_BITS == pytest.approx(general.statistic, abs=1e-4)


def _quantiles(sets: np.ndarray, at: np.ndarray) -> np.ndarray:
    return np.array([np.sort(row)[int(q * BASE)] for row, q in zip(sets, at, strict=True)])


def test_each_challenger_rejects_on_its_own_side(
    invented2: Stage2, arrays: tuple[np.ndarray, ...]
) -> None:
    """More events than the law gives are evidence for a higher forecast, fewer for a lower one."""
    _, sets, further, mu = arrays
    for at, more in ((0.85, True), (0.1, False)):
        counts = _quantiles(sets, np.full(N_WINDOWS, at))
        tests = _tests(invented2, counts, sets, further, mu)
        record = rank.consistency_test(
            counts,
            rank.CountReference.from_counts(sets),
            invented2.generator(BED_T, CONFIG.slug, 1, "pool:4"),
        )
        assert (record.location_p_high < 0.001) == more
        assert (record.location_p_low < 0.001) != more
        flags = tests.seed_free((-6, 6), (0.05, 0.025)) | tests.randomised_form((-6, 6), 0.05)[0]
        for level in ("@0.05", "@0.025"):
            assert flags[f"b_law:6{level}"].tolist() == [more]
            assert flags[f"b_law:-6{level}"].tolist() == [not more]
        assert flags["randomised|b_law:6"].tolist() == [more]
        assert flags["randomised|b_law:-6"].tolist() == [not more]
        assert (flags["location_high"].tolist(), flags["location_low"].tolist()) == (
            [more],
            [not more],
        )


def test_the_pooled_challenger_wants_quiet_windows_busier_and_busy_ones_quieter(
    invented2: Stage2, arrays: tuple[np.ndarray, ...]
) -> None:
    _, sets, further, mu = arrays
    mu = mu.copy()
    mu[5] = 2.0  # exactly C, where the two forecasts agree and the window says nothing
    signs = [1, 1, 1, 1, 1, 0, -1, -1, -1, -1, -1, -1]
    for as_it_says in (True, False):
        toward = np.array(signs) if as_it_says else -np.array(signs)
        counts = _quantiles(sets, np.array([0.1, 0.5, 0.85])[toward + 1])
        tests = _tests(invented2, counts, sets, further, mu)
        assert tests.signs["pooled"].tolist() == signs
        flags = tests.seed_free((-6, 6), (0.05, 0.025)) | tests.randomised_form((-6, 6), 0.05)[0]
        for name in ("b_law:pooled@0.05", "b_law:pooled@0.025", "randomised|b_law:pooled"):
            assert flags[name].tolist() == [as_it_says], name


def test_the_randomised_form_by_hand(invented2: Stage2, arrays: tuple[np.ndarray, ...]) -> None:
    counts, sets, further, mu = arrays
    tests = _tests(invented2, counts, sets, further, mu)
    flags, lag_one = tests.randomised_form((-6, 6), 0.05)
    v = invented2.generator(BED_T, CONFIG.slug, 1, "pit:4").random((1, N_WINDOWS))[0]
    below, equal = (sets < counts[:, None]).sum(axis=1), (sets == counts[:, None]).sum(axis=1)
    u = np.clip((below + v * (equal + 1)) / (BASE + 1), 1 / (BASE + 1), BASE / (BASE + 1))
    z = ndtri(u)
    assert lag_one == pytest.approx(sum(z[w] * z[w + 1] for w in range(N_WINDOWS - 1)))
    location = z.sum() / math.sqrt(N_WINDOWS)
    assert flags["randomised|b_law:6"][0] == (location >= ndtri(0.95))
    assert flags["randomised|b_law:-6"][0] == (location <= -ndtri(0.95))
    pooled = (np.sign(np.sqrt(2.0 * mu) - mu) * z).sum() / math.sqrt(N_WINDOWS)
    assert flags["randomised|b_law:pooled"][0] == (pooled >= ndtri(0.95))
    assert flags["randomised|single"].tolist() == [True]


def test_a_schedule_opens_the_streams_the_file_names(
    invented2: Stage2, stage2: Stage2, arrays: tuple[np.ndarray, ...]
) -> None:
    counts, sets, further, mu = arrays
    frozen = Recording(raw=invented2.raw, blob=invented2.blob)
    tests = _tests(frozen, counts, sets, further, mu)
    tests.seed_free((-6, 6), (0.05, 0.025))
    tests.randomised_form((-6, 6), 0.05)
    _ = tests.pool_extended
    opened = {(row, purpose) for row, _, _, purpose in frozen.__dict__["opened"]}
    assert opened == {(BED_T, f"{name}:4") for name in ("pool", "pool-extended", "pit")}
    named = stage2.raw["seeds"]["purposes"][BED_T]
    assert {f"{name}:<s>" for name in ("pool", "pool-extended", "pit")} <= set(named)


def test_sets_of_another_size_are_refused(
    invented2: Stage2, arrays: tuple[np.ndarray, ...]
) -> None:
    counts, sets, further, mu = arrays
    with pytest.raises(ValueError, match="windows of"):
        _tests(invented2, counts, sets[:, 1:], further, mu)
    tests = _tests(invented2, counts, sets, further, mu)
    with pytest.raises(ValueError, match="its own observation"):
        tests.single_window(counts[None, :].copy())


# ---------------------------------------------------------------- IMP-MEAN, DOM-T, Kish
def test_imp_mean_by_hand(stage2: Stage2) -> None:
    sets = np.array([[0, 2, 0, 2], [1, 1, 5, 1]])
    out = imp_mean(stage2, sets, np.array([1.5, 30.0]))
    # variances 4/3 and 4, over four catalogues each
    assert out["imp_mean|sum_of_squared_errors"] == pytest.approx(1 / 3 + 1)
    assert out["imp_mean|sum_of_set_means"] - out["imp_mean|sum_of_mu"] == pytest.approx(-28.5)
    assert (out["imp_mean|windows"], out["imp_mean|windows_within"]) == (2, 1)


def test_dominated_schedules_by_hand(stage2: Stage2) -> None:
    counts = np.array([[20, 20, 0], [19, 0, 0], [21, 10, 12], [0, 0, 0]])
    largest = np.array([[7.8, 5.0, 5.0], [7.31, 5, 5], [7.29, 5, 5], [-np.inf] * 3])
    chosen = dominated(stage2, "turkiye", counts, largest)
    assert chosen[DOM_PLANTED].tolist() == [True, False, False, False]
    assert chosen[DOM_LOWER].tolist() == [True, True, False, False]
    assert chosen[DOM_COUNTS].tolist() == [True, False, False, False]
    nepal = dominated(stage2, "nepal", counts, largest + 0.2)
    assert nepal[DOM_PLANTED].tolist() == [True, False, False, False]


def test_kish_by_hand() -> None:
    assert kish_effective_windows(np.array([2, 2, 2, 0])) == 3.0
    assert kish_effective_windows(np.array([0, 0])) == 0.0
