"""b-positive: a published worked example, and the property it exists for."""

from __future__ import annotations

import math

import numpy as np
import pytest

from rupture.pipelines.b_positive import b_positive, b_positive_pooled
from rupture.pipelines.completeness import InsufficientDataError, b_value_aki

# The example in the docstring of SeismoStats' BPositiveBValueEstimator (read 2026-12-24).
SEISMOSTATS_EXAMPLE = [
    2.0, 2.5, 2.1, 2.2, 2.5, 2.2, 2.6, 2.3, 2.7, 2.2, 2.4, 2.0,
    2.7, 2.2, 2.3, 2.1, 2.4, 2.6, 2.2, 2.2, 2.7, 2.4, 2.2, 2.5,
]  # fmt: skip


def test_reproduces_the_seismostats_example() -> None:
    got = b_positive(SEISMOSTATS_EXAMPLE, delta_m=0.1, dm_min=0.2, min_differences=2)
    assert got.b == pytest.approx(1.9188552623891313, rel=1e-9)


@pytest.mark.parametrize(("delta_m", "dm_min"), [(0.1, None), (0.1, 0.3), (0.001, 0.2)])
def test_recovers_b_on_a_complete_synthetic_sequence(delta_m: float, dm_min: float | None) -> None:
    rng = np.random.default_rng(3)
    m = np.round(rng.exponential(1 / math.log(10), size=40_000) / delta_m) * delta_m
    got = b_positive(m, delta_m=delta_m, dm_min=dm_min)
    assert abs(got.b - 1.0) < 4 * got.sigma
    assert got.sigma < 0.02


def test_survives_a_transient_threshold_that_biases_the_ordinary_estimator() -> None:
    """SYNTHETIC: b = 1 throughout, detection threshold decaying 3 -> 1 after a large event."""
    rng = np.random.default_rng(4)
    m = 1.0 + rng.exponential(1 / math.log(10), size=300_000)
    threshold = np.linspace(3.0, 1.0, m.size)
    seen = np.round(m[m >= threshold], 1)
    plain, _, _ = b_value_aki(seen, 1.1)
    robust = b_positive(seen)
    assert plain < 0.85
    assert abs(robust.b - 1.0) < 0.05


def test_order_matters_and_refusals_are_loud() -> None:
    with pytest.raises(InsufficientDataError):
        b_positive(sorted(SEISMOSTATS_EXAMPLE, reverse=True), min_differences=2)
    with pytest.raises(InsufficientDataError):
        b_positive(SEISMOSTATS_EXAMPLE)  # 11 or so differences, below the default minimum
    with pytest.raises(InsufficientDataError, match="unbounded"):
        b_positive([1.0, 1.1, 1.0, 1.1, 1.0, 1.1], min_differences=2)
    with pytest.raises(ValueError, match="one magnitude bin"):
        b_positive(SEISMOSTATS_EXAMPLE, dm_min=0.0)


def test_pooling_does_not_difference_across_sequences() -> None:
    a, b = SEISMOSTATS_EXAMPLE, [9.0, *SEISMOSTATS_EXAMPLE]  # 2.5 -> 9.0 must not be a difference
    pooled = b_positive_pooled([a, b], min_differences=2)
    alone = b_positive(a, min_differences=2)
    assert pooled.n_differences == 2 * alone.n_differences
    assert pooled.b == pytest.approx(alone.b)
