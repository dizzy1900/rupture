"""The magnitude law, the source weight, and the level each row is judged by (ADR-0078)."""

from __future__ import annotations

import math
from datetime import UTC, datetime

import numpy as np
import pytest

from rupture.domain.completeness import HELMSTETTER_2006, StaiCoefficients
from rupture.domain.recorded_events import (
    CompletenessCurve,
    LevelSteps,
    MagnitudeLaw,
    event_levels,
    event_raw_curve,
    level_steps,
)

CURVE = StaiCoefficients(offset=2.0, decay=0.75, citation="synthetic: declared for this test")
M_REF, DM = 3.0, 0.1


def _law(beta: float = math.log(10.0), m_top: float = 7.45) -> MagnitudeLaw:
    return MagnitudeLaw.gutenberg_richter(beta=beta, m_ref=M_REF, delta_m=DM, m_top=m_top)


# ----------------------------------------------------------------- acceptance test 8
@pytest.mark.parametrize("beta", [0.9, math.log(10.0), 3.1])
def test_pmf_sums_to_one_and_the_tail_starts_at_one_and_never_rises(beta: float) -> None:
    law = _law(beta)
    assert abs(math.fsum(law.pmf) - 1.0) <= 1e-12
    q = law.tail()
    assert q[0] == 1.0
    assert np.all(np.diff(q) <= 0.0)
    assert q[-1] == pytest.approx(law.pmf[-1], rel=1e-12)


@pytest.mark.parametrize("u", [-1.4, -0.3, 0.0, 0.7, 2.0])
def test_source_weight_is_the_capped_gutenberg_richter_closed_form(u: float) -> None:
    """``w = (1 - e^(-u Dm)) / (e^(-u Delta) - e^(-u Dm))`` with ``u = beta - alpha``, any sign."""
    beta = math.log(10.0)
    alpha = beta - u
    law = _law(beta)
    w = law.source_weight(alpha)
    assert w[0] == 1.0
    assert np.all(np.diff(w) >= 0.0)
    span = (law.top_level + 1) * DM
    step = np.arange(law.top_level + 1) * DM
    if u == 0.0:
        expected = span / (span - step)
    else:
        expected = -np.expm1(-u * span) / (np.exp(-u * step) - math.exp(-u * span))
    assert np.max(np.abs(w / expected - 1.0)) <= 1e-12


def test_source_weight_tends_to_the_uncapped_factor_of_adr_0073() -> None:
    beta, alpha = math.log(10.0), 1.0
    law = _law(beta, m_top=12.95)
    w = law.source_weight(alpha)
    levels = np.arange(21)
    assert np.max(np.abs(w[levels] / np.exp((beta - alpha) * levels * DM) - 1.0)) < 1e-4


def test_weight_times_in_domain_productivity_is_the_whole_productivity() -> None:
    """The defining property: ``w_l * sum_{k>=l} p_k e^(alpha k dm) = sum_k p_k e^(alpha k dm)``."""
    law, alpha = _law(), 1.3
    a = law.productivity_tail(alpha)
    assert np.max(np.abs(law.source_weight(alpha) * a / a[0] - 1.0)) <= 1e-12


def test_first_bin_fraction_moves_every_tail_above_the_first_bin() -> None:
    whole, half = (
        _law(),
        MagnitudeLaw.gutenberg_richter(
            beta=math.log(10.0), m_ref=M_REF, delta_m=DM, m_top=7.45, first_bin_fraction=0.5
        ),
    )
    assert half.tail()[1] > whole.tail()[1]
    # Above the first bin the two laws have the same shape, so the conditional tails agree.
    assert half.tail()[5] / half.tail()[1] == pytest.approx(whole.tail()[5] / whole.tail()[1])


def test_gutenberg_richter_refuses_a_top_that_is_not_a_bin_edge() -> None:
    with pytest.raises(ValueError, match="not a bin edge"):
        MagnitudeLaw.gutenberg_richter(beta=2.3, m_ref=M_REF, delta_m=DM, m_top=7.4)


def test_empirical_law_keeps_observed_shares_below_the_tail_and_fits_a_slope_above() -> None:
    rng = np.random.default_rng(5)
    truth = _law(2.0)
    bins = rng.choice(len(truth.pmf), size=60_000, p=truth.probabilities())
    law = MagnitudeLaw.from_quiet_training(
        bins,
        m_ref=M_REF,
        delta_m=DM,
        m_top=7.45,
        min_tail_count=1000,
        fitted_before=datetime(1990, 1, 1, tzinfo=UTC),
    )
    counts = np.bincount(bins, minlength=len(truth.pmf))
    k_e = law.n_empirical_bins
    assert counts[k_e:].sum() >= 1000 > counts[k_e + 1 :].sum()
    assert np.allclose(law.probabilities()[:k_e], counts[:k_e] / bins.size, rtol=1e-12, atol=0.0)
    assert law.tail()[k_e] == pytest.approx(counts[k_e:].sum() / bins.size, rel=1e-12)
    assert law.beta_tail == pytest.approx(2.0, abs=0.25)
    assert abs(math.fsum(law.pmf) - 1.0) <= 1e-12
    assert law.kind == "training-empirical"


def test_empirical_law_refuses_too_few_rows_and_a_missing_cut() -> None:
    with pytest.raises(ValueError, match="fewer than min_tail_count"):
        MagnitudeLaw.from_quiet_training(
            np.zeros(10, dtype=np.int64),
            m_ref=M_REF,
            delta_m=DM,
            m_top=7.45,
            fitted_before=datetime(1990, 1, 1, tzinfo=UTC),
        )
    with pytest.raises(ValueError, match="fitted before"):
        MagnitudeLaw(m_ref=M_REF, delta_m=DM, pmf=(0.5, 0.5), kind="training-empirical")


def test_a_pmf_that_does_not_sum_to_one_is_refused() -> None:
    with pytest.raises(ValueError, match="not 1"):
        MagnitudeLaw(m_ref=M_REF, delta_m=DM, pmf=(0.5, 0.4), kind="gutenberg-richter")


# ----------------------------------------------------------------- levels
def _brute_levels(days: np.ndarray, mags: np.ndarray, curve: StaiCoefficients) -> np.ndarray:
    """Every row against every strictly earlier row, straight from the definition."""
    out = np.zeros(days.size, dtype=np.int64)
    for i in range(days.size):
        best = M_REF
        for j in range(days.size):
            if days[j] < days[i]:
                dt = days[i] - days[j]
                best = max(
                    best, min(mags[j], mags[j] - curve.offset - curve.decay * math.log10(dt))
                )
        out[i] = math.ceil((best - M_REF) / DM - 1e-9)
    return out


def _sequence(seed: int, n: int = 250) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    days = np.sort(
        np.concatenate((rng.uniform(0.0, 50.0, n // 2), 10.0 + rng.exponential(0.05, n - n // 2)))
    )
    mags = M_REF + DM * np.minimum(rng.geometric(0.2, n) - 1, 40)
    mags[n // 2] = 6.5  # one large trigger in the middle of the burst
    return days, mags


@pytest.mark.parametrize("curve", [CURVE, HELMSTETTER_2006])
def test_event_levels_match_the_definition_row_by_row(curve: StaiCoefficients) -> None:
    days, mags = _sequence(11)
    levels = event_levels(days, mags, curve=curve, m_ref=M_REF, delta_m=DM)
    assert np.array_equal(levels, _brute_levels(days, mags, curve))
    assert levels.max() > 0


def test_rows_sharing_an_instant_never_raise_each_others_level() -> None:
    """Acceptance test 5, for the curve: a tie is neither earlier nor later."""
    days = np.array([0.0, 1.0, 1.0, 1.0 + 1e-6])
    mags = np.array([3.0, 6.0, 3.2, 3.2])
    levels = event_levels(days, mags, curve=CURVE, m_ref=M_REF, delta_m=DM)
    assert levels[1] == levels[2] == 0
    assert levels[3] == 30  # capped at the trigger's own magnitude a moment later


def test_a_trigger_below_the_curve_still_raises_the_level() -> None:
    """Every recorded row is a trigger, whether or not it is itself in the domain."""
    days = np.array([0.0, 1e-4, 2e-4])
    mags = np.array([6.0, 5.0, 3.0])
    levels = event_levels(days, mags, curve=CURVE, m_ref=M_REF, delta_m=DM)
    assert levels[1] == 30  # the M5 is below the M6's curve
    alone = event_levels(days[[0, 2]], mags[[0, 2]], curve=CURVE, m_ref=M_REF, delta_m=DM)
    with_m5 = levels[2]
    assert with_m5 >= alone[1]


def test_steps_agree_with_event_levels_just_before_every_row() -> None:
    days, mags = _sequence(12)
    window = (0.0, 60.0)
    steps = level_steps(days, mags, curve=CURVE, m_ref=M_REF, delta_m=DM, window=window)
    levels = event_levels(days, mags, curve=CURVE, m_ref=M_REF, delta_m=DM)
    inside = days > window[0]
    assert np.array_equal(steps.level_before(days[inside]), levels[inside])
    # ... and at instants where nothing was recorded, against the definition.
    rng = np.random.default_rng(3)
    probes = np.sort(rng.uniform(9.9, 12.0, 60))
    for t in probes:
        with_probe = _brute_levels(np.append(days, t), np.append(mags, M_REF), CURVE)[-1]
        assert steps.level_before([t])[0] == with_probe


def test_steps_over_a_window_ignore_every_row_at_or_after_its_end() -> None:
    days, mags = _sequence(13)
    cut = float(days[150])
    before = days < cut
    a = level_steps(days, mags, curve=CURVE, m_ref=M_REF, delta_m=DM, window=(0.0, cut))
    b = level_steps(
        days[before], mags[before], curve=CURVE, m_ref=M_REF, delta_m=DM, window=(0.0, cut)
    )
    assert a.edges.tobytes() == b.edges.tobytes()
    assert a.level.tobytes() == b.level.tobytes()


def test_levels_of_earlier_rows_are_bit_identical_whatever_follows() -> None:
    days, mags = _sequence(14)
    full = event_levels(days, mags, curve=CURVE, m_ref=M_REF, delta_m=DM)
    raw = event_raw_curve(days, mags, curve=CURVE, m_ref=M_REF)
    for cut in (40, 125, 126, 200):
        tied = days <= days[cut]
        assert np.array_equal(
            event_levels(days[tied], mags[tied], curve=CURVE, m_ref=M_REF, delta_m=DM), full[tied]
        )
        assert (
            event_raw_curve(days[tied], mags[tied], curve=CURVE, m_ref=M_REF).tobytes()
            == raw[tied].tobytes()
        )


def test_the_level_cap_applies_to_rows_and_steps_alike() -> None:
    days, mags = np.array([0.0, 1e-5]), np.array([7.0, 3.0])
    assert event_levels(days, mags, curve=CURVE, m_ref=M_REF, delta_m=DM, max_level=25)[1] == 25
    steps = level_steps(
        days, mags, curve=CURVE, m_ref=M_REF, delta_m=DM, window=(0.0, 1.0), max_level=25
    )
    assert steps.level.max() == 25


def test_step_function_bookkeeping() -> None:
    steps = LevelSteps(edges=np.array([0.0, 1.0, 3.0, 6.0]), level=np.array([0, 2, 0]))
    assert steps.duration_by_level() == {0: 4.0, 2: 2.0}
    part = steps.restricted(0.5, 2.0)
    assert part.edges.tolist() == [0.5, 1.0, 2.0]
    assert part.level.tolist() == [0, 2]
    assert steps.level_before([1.0, 1.5, 3.0, 6.0]).tolist() == [0, 2, 2, 0]
    with pytest.raises(ValueError, match="inside the window"):
        steps.level_before([0.0])
    with pytest.raises(ValueError, match="one longer"):
        LevelSteps(edges=np.array([0.0, 1.0]), level=np.array([0, 1]))


def test_an_off_grid_reference_is_refused() -> None:
    with pytest.raises(ValueError, match="not on the"):
        event_levels([0.0], [3.0], curve=CURVE, m_ref=3.04, delta_m=DM)


def test_a_curve_carries_its_detection_law_and_its_cut() -> None:
    curve = CompletenessCurve(
        coefficients=CURVE, sigma=0.3, fitted_before=datetime(1990, 1, 1, tzinfo=UTC)
    )
    assert curve.z == 2.0
    days, mags = _sequence(15)
    assert np.array_equal(
        event_levels(days, mags, curve=curve, m_ref=M_REF, delta_m=DM),
        event_levels(days, mags, curve=CURVE, m_ref=M_REF, delta_m=DM),
    )
