"""The positive selection and its score, against slow references written from the definitions.

The references share with the code under test the parameters' meaning and nothing else: kernels are
written out here, time and space are integrated by scipy.
"""

from __future__ import annotations

import dataclasses
import itertools
import math

import numpy as np
import pytest
from scipy.integrate import dblquad, quad

from rupture.domain.positive_events import (
    beta_from_excess,
    last_recorded_bin,
    next_event,
    next_larger_event,
)
from rupture.domain.recorded_events import BinnedMagnitudeLaw, LevelSteps
from rupture.scoring.positive_events import positive_score
from rupture.scoring.recorded_event.geometry import RegionGeometry
from rupture.scoring.recorded_event.gradient import ETA, from_unconstrained, to_unconstrained
from rupture.scoring.recorded_event.kernels import EtasParameters
from rupture.scoring.recorded_event.model import (
    all_source_intensity,
    plain_etas,
    recorded_event_etas_i,
)
from rupture.scoring.recorded_event.score import RecordedCatalogue

LAW = BinnedMagnitudeLaw.gutenberg_richter(beta=2.3, m_ref=3.0, delta_m=0.1, m_top=4.05)
WINDOW = (2.0, 9.0)
PARAMETERS = EtasParameters(
    log10_mu=-3.0,
    log10_k0=-1.2,
    a=1.9,
    log10_c=-1.0,
    omega=0.15,
    log10_tau=1.5,
    log10_d=0.6,
    gamma=0.8,
    rho=0.7,
)
SIDE = 40.0
SQUARE = RegionGeometry(((0.0, 0.0), (SIDE, 0.0), (SIDE, SIDE), (0.0, SIDE)), earth_radius_km=None)


def _rows(n: int, seed: int = 5) -> tuple[np.ndarray, ...]:
    rng = np.random.default_rng(seed)
    days = np.sort(rng.random(n) * 9.5)
    return days, SIDE * rng.random(n), SIDE * rng.random(n), rng.integers(0, 11, n)


def _open_intervals(days: np.ndarray, bins: np.ndarray, larger: bool) -> list[tuple[int, float]]:
    """``(opener, end)`` of every interval, by looking at every pair. -1 opens at the beginning."""
    out: list[tuple[int, float]] = [] if larger else [(-1, float(days.min()))]
    for i, t in enumerate(days):
        ends = [s for s, k in zip(days, bins, strict=True) if s > t and (not larger or k > bins[i])]
        out.append((i, min(ends, default=math.inf)))
    return out


def _reference(
    days: np.ndarray, bins: np.ndarray, larger: bool, t: float
) -> tuple[list[int], float]:
    """From the definition: what a row of each bin at ``t`` would count, and the charge there."""
    intervals = [
        (i, end)
        for i, end in _open_intervals(days, bins, larger)
        if (i < 0 or days[i] < t) and t <= end
    ]
    if not larger:  # one interval at a time; of rows at one instant the largest speaks
        intervals = [max(intervals, key=lambda one: -1 if one[0] < 0 else bins[one[0]])]
    p = LAW.probabilities()
    opened = [-1 if i < 0 else int(bins[i]) for i, _ in intervals]
    return opened, sum(float(p[b + 1 :].sum()) for b in opened)


@pytest.mark.parametrize("larger", [False, True])
@pytest.mark.parametrize("ties", [False, True])
def test_selection_and_charge_follow_the_definition(larger: bool, ties: bool) -> None:
    days, _, _, bins = _rows(60)
    if ties:
        days = np.round(days, 0) + 0.5
    design = (next_larger_event if larger else next_event)(days, bins, LAW, WINDOW)
    for i, t in enumerate(days):
        opened, _ = _reference(days, bins, larger, float(t))
        want = sum(b < bins[i] for b in opened) if WINDOW[0] <= t < WINDOW[1] else 0
        assert design.count[i] == want
    middles = 0.5 * (design.edges[:-1] + design.edges[1:])
    charges = [_reference(days, bins, larger, float(t))[1] for t in middles]
    np.testing.assert_allclose(design.charged, charges, rtol=1e-12, atol=1e-15)
    assert (design.edges[0], design.edges[-1]) == WINDOW


def test_the_top_bin_leaves_nothing_to_count() -> None:
    days, bins = np.array([1.0, 3.0, 4.0]), np.array([LAW.top_level, LAW.top_level, 2])
    design = next_event(days, bins, LAW, (0.5, 5.0))
    assert design.count.tolist() == [1, 0, 0]
    assert design.charged[:3].tolist() == [1.0, 0.0, 0.0]


@pytest.mark.parametrize("make", [next_event, next_larger_event])
def test_later_rows_move_nothing_before_them(make: object) -> None:
    days, _, _, bins = _rows(40)
    whole = make(days, bins, LAW, WINDOW)  # type: ignore[operator]
    held = days < 6.0
    part = make(days[held], bins[held], LAW, (WINDOW[0], 6.0))  # type: ignore[operator]
    assert np.array_equal(whole.count[held], part.count)
    assert np.array_equal(whole.charged[: part.charged.size], part.charged)


def test_order_and_shape_are_checked() -> None:
    with pytest.raises(ValueError, match="time order"):
        last_recorded_bin([2.0, 1.0], [0, 0])
    with pytest.raises(ValueError, match="equal in length"):
        last_recorded_bin([2.0], [0, 0])
    with pytest.raises(ValueError, match="positive length"):
        next_event([1.0], [0], LAW, (3.0, 3.0))
    with pytest.raises(ValueError, match="no estimate"):
        beta_from_excess([1.0, 2.0], [3, 2], 0.1)


def test_beta_comes_back_under_any_threshold_that_only_falls() -> None:
    rng = np.random.default_rng(1)
    bins = rng.geometric(1.0 - math.exp(-0.23), size=60_000) - 1
    kept, last = [], 0
    for k in bins:  # half of what is below the last one is missed
        if k >= last or rng.random() < 0.5:
            kept.append(k)
            last = k
    days = np.arange(len(kept), dtype=float)
    assert beta_from_excess(days, kept, 0.1) == pytest.approx(2.3, abs=0.06)
    naive = math.log1p(1.0 / float(np.mean(kept))) / 0.1
    assert naive < 2.0


# --------------------------------------------------------------------------- the score
def _slow_score(
    p: EtasParameters, rows: tuple[np.ndarray, ...], larger: bool, seen: np.ndarray | None = None
) -> float:
    """Every sum a loop, every integral a quadrature, on the plane. Rows not ``seen`` are sources
    and nothing else."""
    days, x, y, bins = rows
    seen = np.ones(days.size, dtype=bool) if seen is None else seen
    r_days, r_bins = days[seen], bins[seen]

    def h(u: float) -> float:
        return math.exp(-u / p.tau) * (u + p.c) ** (-1 - p.omega)

    def strength(k: int) -> float:  # the package's kernel: k0 exp(a (m - m_ref + delta/2))
        return p.k0 * math.exp(p.a * (k + 0.5) * LAW.delta_m)

    def width(k: int) -> float:
        return p.d * math.exp(p.gamma * (k + 0.5) * LAW.delta_m)

    def in_square(j: int) -> float:
        f = lambda v, u: ((u - x[j]) ** 2 + (v - y[j]) ** 2 + width(bins[j])) ** (-1 - p.rho)  # noqa: E731
        cuts = [(0.0, x[j]), (x[j], SIDE)]
        ups = [(0.0, y[j]), (y[j], SIDE)]
        return sum(dblquad(f, a, b, c, d, epsabs=1e-10)[0] for a, b in cuts for c, d in ups)

    masses = [in_square(j) for j in range(days.size)]
    total = 0.0
    for i, t in enumerate(days):
        if not WINDOW[0] <= t < WINDOW[1] or not seen[i]:
            continue
        opened, _ = _reference(r_days, r_bins, larger, float(t))
        many = sum(b < bins[i] for b in opened)
        rate = p.mu + sum(
            strength(bins[j])
            * h(t - days[j])
            * ((x[i] - x[j]) ** 2 + (y[i] - y[j]) ** 2 + width(bins[j])) ** (-1 - p.rho)
            for j in range(i)
        )
        total += many * math.log(rate)
    edges = sorted({*WINDOW, *(float(t) for t in days if WINDOW[0] < t < WINDOW[1])})
    for a, b in itertools.pairwise(edges):
        charge = _reference(r_days, r_bins, larger, 0.5 * (a + b))[1]
        spent = p.mu * SIDE * SIDE * (b - a)
        for j in range(days.size):
            if days[j] <= a:
                spent += strength(bins[j]) * masses[j] * quad(h, a - days[j], b - days[j])[0]
        total -= charge * spent
    return total


def _catalogue(rows: tuple[np.ndarray, ...]) -> RecordedCatalogue:
    days, x, y, bins = rows
    level = np.zeros(days.size, dtype=np.int64)
    return RecordedCatalogue(days, x, y, bins, level, dataset="SYNTHETIC-test")


def test_score_and_slopes_agree_with_the_slow_reference() -> None:
    """Mark V4: the slopes are differences of the reference, not of the code's own score."""
    rows, x = _rows(8), to_unconstrained(PARAMETERS)
    design = next_larger_event(rows[0], rows[3], LAW, WINDOW)
    assert design.count.max() > 1
    got = positive_score(x, plain_etas(PARAMETERS), _catalogue(rows), LAW, SQUARE, design)

    def slow(at: np.ndarray) -> float:
        return _slow_score(from_unconstrained(at)[0], rows, True)

    assert got.score == pytest.approx(slow(x), rel=1e-6)
    largest = np.abs(got.slopes[:ETA]).max()
    for k in range(ETA):
        step = np.zeros(x.size)
        step[k] = 1e-3
        near, far = ((slow(x + s * step) - slow(x - s * step)) / (2e-3 * s) for s in (1, 2))
        assert got.slopes[k] == pytest.approx((4 * near - far) / 3, rel=1e-6, abs=1e-6 * largest)


@pytest.mark.parametrize("larger", [False, True])
def test_missed_events_are_sources_and_never_targets(larger: bool) -> None:
    rows, x = _rows(14), to_unconstrained(PARAMETERS)
    seen = np.arange(14) % 4 != 1
    make = next_larger_event if larger else next_event
    design = make(rows[0][seen], rows[3][seen], LAW, WINDOW)
    whole = dataclasses.replace(_catalogue(rows), recorded=seen)
    got = positive_score(x, all_source_intensity(PARAMETERS), whole, LAW, SQUARE, design)
    assert got.score == pytest.approx(_slow_score(PARAMETERS, rows, larger, seen), rel=1e-6)
    seen_only = _slow_score(PARAMETERS, tuple(c[seen] for c in rows), larger)
    assert abs(got.score - seen_only) > 1e-3


def test_a_level_is_never_used() -> None:
    rows = _rows(14)
    design = next_event(rows[0], rows[3], LAW, WINDOW)
    given = (LAW, SQUARE, design)
    x, plain = to_unconstrained(PARAMETERS), plain_etas(PARAMETERS)
    catalogue = _catalogue(rows)
    levelled = RecordedCatalogue(
        *rows, np.minimum(rows[3], 4), dataset="SYNTHETIC-test"
    )  # another curve
    assert (
        positive_score(x, plain, levelled, *given).score
        == positive_score(x, plain, catalogue, *given).score
    )
    weighted, two = recorded_event_etas_i(PARAMETERS), np.full(14, 9)
    with pytest.raises(ValueError, match="by a level"):
        positive_score(x, weighted, catalogue, *given)
    raised = dataclasses.replace(catalogue, level=two)
    steps = LevelSteps(np.array([-1.0, 9.6]), np.array([9]))
    with pytest.raises(ValueError, match="below the level"):
        positive_score(x, weighted, raised, *given, sources_by=steps)
    with pytest.raises(ValueError, match="one count per recorded row"):
        positive_score(x, all_source_intensity(PARAMETERS), _catalogue(_rows(9)), *given)
