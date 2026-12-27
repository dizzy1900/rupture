"""Bed T of the stage 2 calibration, on made-up constants and seeds that belong to no frozen cell.

The frozen constants appear only in closed forms and in a renewal equation, whose values the frozen
file itself states. Nothing here draws from a frozen law or reads a miss or rejection rate.
"""

from __future__ import annotations

import math
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from rupture.adapters.forecasting.leakage import LeakageError
from rupture.pipelines import inference_bed_t as bed_t
from rupture.pipelines.inference_bed_t import BedT, BedTError, ConditionalMean, History
from rupture.scoring.calibration.stage2_frozen import Clock, Stage2, TemporalLaw, load_stage2

ROOT = Path(__file__).resolve().parents[3]
LAW = TemporalLaw(
    amplitude=0.05,
    alpha=1.0,
    beta=2.3,
    c=0.01,
    omega=0.05,
    tau=400.0,
    mu_per_day=0.03,
    m0=3.0,
    m_max=6.0,
    target_edge=3.3,
    planted_magnitude=5.5,
)
CLOCK = Clock(
    burn_in_days=100.0, window_days=10.0, n_windows=4, planted_day=99.9, planted_gap_days=1e-9
)
BED = BedT(LAW, CLOCK)


def seed_of(purpose: str) -> int:
    """Made-up seeds: distinct for each purpose, and from no frozen stream."""
    return int.from_bytes(purpose.encode()[-7:], "big") + 7


@pytest.fixture(scope="module")
def frozen() -> Stage2:
    return load_stage2(ROOT)


@pytest.fixture(scope="module")
def schedules() -> tuple[History, ...]:
    return BED.histories("aftershock_1h", seed_of, 3000)


# ---------------------------------------------------------------- the law
def test_simulator_law_has_the_listed_amplitude_and_constants() -> None:
    law = bed_t.etas_law(LAW)
    assert law.amplitude == pytest.approx(LAW.amplitude, rel=1e-15)
    assert (law.alpha, law.beta, law.c, law.omega, law.tau) == (1.0, 2.3, 0.01, 0.05, 400.0)
    assert (law.mu, law.m0, law.m_upper) == (0.03, 3.0, 6.0)


def test_two_codes_agree_on_the_offspring_of_an_event() -> None:
    law = bed_t.etas_law(LAW)
    for days in (0.5, 10.0, 300.0):
        assert bed_t.branching_ratio(LAW, days) == pytest.approx(
            law.branching_in_window(days), rel=1e-9
        )


@pytest.mark.parametrize("exponents", ["turkiye", "nepal"])
def test_frozen_closed_forms(frozen: Stage2, exponents: str) -> None:
    law, days = frozen.temporal_law(exponents), frozen.clock.window_days
    stated = frozen.raw["beds"]["bed_T"]["must_reproduce"][exponents]
    found = {
        "branching_ratio": bed_t.branching_ratio(law),
        "offspring_within_30_days": bed_t.branching_ratio(law, days),
        "uncapped_branching_ratio": bed_t.branching_ratio(replace(law, m_max=math.inf)),
    }
    assert found.keys() == stated.keys()
    for name, value in stated.items():
        assert found[name] == pytest.approx(value, abs=1.0001e-4), name


@pytest.mark.parametrize("exponents", ["turkiye", "nepal"])
def test_renewal_equation_gives_the_stated_unconditional_means(
    frozen: Stage2, exponents: str
) -> None:
    """From an empty start the targets expected by day t are mu times the integral of M."""
    law, clock = frozen.temporal_law(exponents), frozen.clock
    known = frozen.raw["beds"]["bed_T"]["known_properties"]

    def by_day(day: float) -> float:
        return ConditionalMean(law, day, 1.0).background

    window = clock.window_days
    first = by_day(clock.burn_in_days + window) - by_day(clock.burn_in_days)
    last = by_day(clock.end) - by_day(clock.end - window)
    stationary = law.mu_per_day * window * bed_t.target_share(law)
    stationary /= 1.0 - bed_t.branching_ratio(law)
    stated = known["mean_targets_in_a_window_at_the_first_issue"][exponents]
    assert first == pytest.approx(stated, abs=1.0001e-3)
    shares = known["share_of_the_stationary_rate_reached_at_first_and_last_issue"][exponents]
    assert [first / stationary, last / stationary] == pytest.approx(shares, abs=1.0001e-2)


# ---------------------------------------------------------------- mu_w
def test_exponential_kernel_has_the_textbook_solution() -> None:
    """With omega = -1 the kernel is exp(-t / tau), and M and mu_w are elementary functions."""
    law = replace(LAW, omega=-1.0, tau=6.0, c=0.5)
    solver = ConditionalMean(law, 10.0, 50.0)
    q, n0 = bed_t.target_share(law), bed_t.offspring_scale(law)
    grow = n0 - 1.0 / law.tau

    def cascade(r: np.ndarray) -> np.ndarray:
        return np.asarray(q * (1.0 + n0 * np.expm1(grow * r) / grow))

    days = np.array([0.0, 1e-3, 0.7, 4.0, 10.0])
    np.testing.assert_allclose(solver.cascade(days), cascade(days), rtol=1e-10)

    age, magnitude = 3.0, 5.0
    x, weight = np.polynomial.legendre.leggauss(40)
    s = 5.0 * (x + 1.0)
    background = law.mu_per_day * 5.0 * weight @ cascade(10.0 - s)
    direct = law.amplitude * math.exp(law.alpha * (magnitude - law.m0) - age / law.tau)
    inherited = direct * 5.0 * (weight * np.exp(-s / law.tau)) @ cascade(10.0 - s)
    got = solver.of_sources(np.array([age]), np.array([magnitude]))
    assert got == pytest.approx(background + inherited, rel=1e-10)
    assert solver.background == pytest.approx(background, rel=1e-10)


def test_mean_matches_brute_force_simulation() -> None:
    """A made-up history with sources a millisecond, an hour and a year before the issue."""
    history = History(np.array([1.0, 60.0, 99.96, 100.0 - 1e-8]), np.array([5.8, 4.0, 5.0, 4.6]))
    mu = bed_t.conditional_mean(BED).of_windows(BED, history)
    for w in (1, 2):
        counts = BED.forecast_counts(history, w, seed=90 + w, size=60_000)
        error = counts.std(ddof=1) / math.sqrt(counts.size)
        assert abs(counts.mean() - mu[w - 1]) <= 4.0 * error
        assert error < 0.01 * mu[w - 1]


def test_windows_of_simulated_schedules_average_to_their_conditional_means(
    schedules: tuple[History, ...],
) -> None:
    """Count minus ``mu_w`` has mean zero window by window, and no memory from one to the next."""
    solver = bed_t.conditional_mean(BED)
    counts = np.stack([BED.window_counts(h) for h in schedules])
    means = np.stack([solver.of_windows(BED, h) for h in schedules])
    surprise = counts - means
    root_n = math.sqrt(len(schedules))
    assert np.all(np.abs(surprise.mean(axis=0)) <= 4.0 * surprise.std(axis=0, ddof=1) / root_n)
    products = surprise[:, 1:] * surprise[:, :-1]
    assert np.all(np.abs(products.mean(axis=0)) <= 4.0 * products.std(axis=0, ddof=1) / root_n)


def test_step_halving_is_checked() -> None:
    histories = [History(np.array([2.0, 99.9999, 111.0]), np.array([5.9, 4.0, 5.0]))]
    assert bed_t.step_halving_change(BED, histories, 1e-8) < 1e-8
    with pytest.raises(BedTError, match="halving"):
        bed_t.step_halving_change(BED, histories, 1e-8, nodes=5)


@pytest.mark.parametrize("exponents", ["turkiye", "nepal"])
def test_steps_are_fine_enough_at_the_frozen_constants(frozen: Stage2, exponents: str) -> None:
    """Made-up events; only the constants and the clock are the frozen ones."""
    bed = BedT(frozen.temporal_law(exponents), frozen.clock)
    times = np.array([0.5, 4000.0, 7304.95, 7305.0 - 1e-6, 7500.0, 8900.0])
    history = History(times, np.array([8.0, 5.0, 7.8, 4.5, 6.5, 5.5]))
    assert bed_t.step_halving_change(bed, [history], 1e-4) < 1e-7


# ---------------------------------------------------------------- slicing
def test_history_ends_strictly_before_the_issue() -> None:
    """Events just before, exactly at and just after the issue of window 2 (day 110)."""
    issue = CLOCK.start(2)
    before, after = np.nextafter(issue, 0.0), np.nextafter(issue, np.inf)
    history = History(np.array([50.0, before, issue, after]), np.array([4.0, 4.1, 4.2, 4.3]))
    ages, magnitudes = BED.sources(history, 2)
    np.testing.assert_array_equal(magnitudes, [4.0, 4.1])
    np.testing.assert_array_equal(ages, [60.0, issue - before])
    assert np.all(ages > 0.0)
    assert BED.sources(history, 1)[0].tolist() == [50.0]
    assert BED.sources(history, 3)[0].size == 4
    assert BED.window_counts(history).tolist() == [1, 2, 0, 0]


def test_later_events_change_no_forecast() -> None:
    solver = bed_t.conditional_mean(BED)
    early = History(np.array([50.0, 105.0]), np.array([4.0, 4.5]))
    late = History(np.array([50.0, 105.0, 110.0]), np.array([4.0, 4.5, 6.0]))
    draws = [BED.forecast_counts(h, 2, seed=5, size=500) for h in (early, late)]
    np.testing.assert_array_equal(draws[0], draws[1])
    np.testing.assert_array_equal(
        solver.of_windows(BED, early)[:2], solver.of_windows(BED, late)[:2]
    )
    assert solver.of_windows(BED, late)[2] > solver.of_windows(BED, early)[2]


def test_counts_use_half_open_windows_and_the_target_edge() -> None:
    edge = LAW.target_edge
    history = History(
        np.array([99.9, 100.0, 105.0, 110.0, 139.0, 140.0]),
        np.array([5.5, edge, np.nextafter(edge, 0.0), 5.0, 4.0, 5.9]),
    )
    assert BED.window_counts(history).tolist() == [1, 1, 0, 1]
    assert BED.largest_magnitudes(history).tolist() == [edge, 5.0, -np.inf, 4.0]


def test_a_history_out_of_order_or_a_window_that_does_not_exist_is_refused() -> None:
    with pytest.raises(ValueError, match="time order"):
        History(np.array([2.0, 1.0]), np.array([4.0, 4.0]))
    for w in (0, 5):
        with pytest.raises(ValueError, match="not in"):
            BED.sources(History(np.array([1.0]), np.array([4.0])), w)


def test_a_slice_that_reaches_the_issue_is_leakage(monkeypatch: pytest.MonkeyPatch) -> None:
    history = History(np.array([50.0, 110.0]), np.array([4.0, 4.0]))
    monkeypatch.setattr(np, "searchsorted", lambda *_, **__: 2)
    with pytest.raises(LeakageError):
        BED.sources(history, 2)
    monkeypatch.setattr(np, "searchsorted", lambda *_, **__: 0)
    with pytest.raises(LeakageError):
        BED.sources(history, 2)


# ---------------------------------------------------------------- histories
def test_the_planted_variant_adds_one_event_and_its_descendants() -> None:
    asked: list[str] = []

    def seeds(purpose: str) -> int:
        asked.append(purpose)
        return seed_of(purpose)

    quiet = BED.histories("quiet", seeds, 20)
    assert asked == ["history"]
    shaken = BED.histories("aftershock_1h", seeds, 20)
    assert asked == ["history", "history", "planted"]
    for a, b in zip(quiet, shaken, strict=True):
        added = ~np.isin(b.times, a.times)
        np.testing.assert_array_equal(b.magnitudes[~added], a.magnitudes)
        assert b.times[added][0] == CLOCK.planted_day
        assert b.magnitudes[added][0] == LAW.planted_magnitude
        assert np.all(b.times[added][1:] > CLOCK.planted_day)
        assert np.all((b.times > 0.0) & (b.times < CLOCK.end))
        assert np.count_nonzero(b.times == CLOCK.planted_day) == 1
    with pytest.raises(ValueError, match="variant"):
        BED.histories("loud", seeds, 1)


def test_a_schedule_does_not_depend_on_how_many_share_its_batch() -> None:
    few, many = BED.histories("quiet", seed_of, 3), BED.histories("quiet", seed_of, 9)
    for a, b in zip(few, many[:3], strict=True):
        np.testing.assert_array_equal(a.times, b.times)
        np.testing.assert_array_equal(a.magnitudes, b.magnitudes)


# ---------------------------------------------------------------- reference sets
def test_reference_sets_and_extensions_use_one_seed_per_window() -> None:
    history = History(np.array([50.0, 99.0, 118.0]), np.array([4.0, 5.0, 5.0]))
    sets = BED.reference_sets(history, 3, seed_of, 200)
    assert sets.shape == (4, 200)
    for w in range(1, 5):
        alone = BED.forecast_counts(history, w, seed=seed_of(f"reference:3:{w}"), size=200)
        np.testing.assert_array_equal(sets[w - 1], alone)

    near = np.array([False, True, False, True])
    further = BED.extension_sets(history, 3, near, seed_of, 300)
    assert further.shape == (2, 300)
    for row, w in zip(further, (2, 4), strict=True):
        alone = BED.forecast_counts(history, w, seed=seed_of(f"extension:3:{w}"), size=300)
        np.testing.assert_array_equal(row, alone)
    assert BED.extension_sets(history, 3, ~near & near, seed_of, 300).shape == (0, 300)
    with pytest.raises(ValueError, match="flag per window"):
        BED.extension_sets(history, 3, near[:3], seed_of, 300)


def test_a_run_with_a_stray_non_finite_or_censored_event_is_refused() -> None:
    none = np.zeros(0)
    whole = bed_t._continue(
        bed_t.etas_law(LAW),
        none,
        none,
        horizon_days=50.0,
        target_edge=LAW.target_edge,
        n_catalogs=5,
        seed=1,
    )
    assert bed_t.assert_whole(whole) is whole
    flags = np.array([False, False, True, False, False])
    for broken in (
        replace(whole, events_in_lattice=whole.events_in_lattice - flags),
        replace(whole, non_finite_coordinates=1),
        replace(whole, censored=flags),
    ):
        with pytest.raises(BedTError):
            bed_t.assert_whole(broken)


# ---------------------------------------------------------------- disk
def test_histories_survive_the_disk_and_stay_out_of_a_repository(tmp_path: Path) -> None:
    histories = (*BED.histories("quiet", seed_of, 3), History(np.zeros(0), np.zeros(0)))
    origin = {"blob": "made-up", "config": "none", "batch": 0}
    path = tmp_path / "bed" / "batch.npz"
    bed_t.save_histories(path, histories, origin)
    assert [p.name for p in path.parent.iterdir()] == ["batch.npz"]
    back = bed_t.load_histories(path, origin)
    assert len(back) == 4
    for a, b in zip(histories, back, strict=True):
        np.testing.assert_array_equal(a.times, b.times)
        np.testing.assert_array_equal(a.magnitudes, b.magnitudes)
    with pytest.raises(ValueError, match="another batch"):
        bed_t.load_histories(path, {**origin, "batch": 1})

    (tmp_path / ".git").touch()  # what a worktree has in place of a directory
    with pytest.raises(ValueError, match="git repository"):
        bed_t.save_histories(path, histories, origin)
