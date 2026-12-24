"""Baseline-discrimination counts, checked on real slices of the benchmark's files.

The retention estimator is the exception: it needs a catalogue whose censoring is known, which no
real one is, so it is checked on SYNTHETIC Gutenberg-Richter magnitudes drawn here and named so.
They test arithmetic and are evidence about no earthquake.
"""

from __future__ import annotations

import math
from datetime import timedelta

import numpy as np
import pandas as pd
import pytest

from rupture.adapters.catalogs import earthquakenpp as enpp
from rupture.adapters.forecasting.etas_mizrahi import MizrahiETAS
from rupture.domain import HELMSTETTER_2006, Catalog, stai_mc_current
from rupture.pipelines import baseline_discrimination as bd
from rupture.scoring.blocks import effective_blocks
from tests.unit.catalogs.conftest import FIXTURES

COMCAT = enpp.DATASETS["ComCat_25"]


def _synthetic_censored(
    true_retention: float,
    *,
    mc: float,
    floor: float,
    b: float = 0.95,
    n: int = 200_000,
    seed: int = 20261224,
) -> tuple[np.ndarray, np.ndarray]:
    """SYNTHETIC magnitudes, rounded to 0.01, and their Mc(t): half quiet (complete), half under
    a raised Mc(t), where an event below the curve is kept with probability ``true_retention``."""
    rng = np.random.default_rng(seed)
    scale = 1.0 / (b * math.log(10.0))
    synthetic_quiet = np.round(floor - 0.005 + rng.exponential(scale, n), 2)
    synthetic_raised = np.round(floor - 0.005 + rng.exponential(scale, n), 2)
    curve = rng.uniform(mc + 0.1, mc + 1.5, n)
    kept = (synthetic_raised >= curve) | (rng.random(n) < true_retention)
    mags = np.concatenate([synthetic_quiet, synthetic_raised[kept]])
    raw_mc = np.concatenate([np.full(n, mc), curve[kept]])
    return mags, raw_mc


@pytest.mark.parametrize("true_retention", [0.0, 0.1, 0.25, 0.5, 0.75, 1.0])
def test_retention_recovers_a_known_value_from_synthetic_magnitudes(true_retention: float) -> None:
    mags, raw_mc = _synthetic_censored(true_retention, mc=0.6, floor=0.6)
    out = bd.retention(mags, raw_mc, mc=0.6, resolution=0.01, delta_m=0.1)
    for suffix in ("", "_at_b_above_curve"):
        assert out[f"retention{suffix}"] == pytest.approx(true_retention, abs=0.03)
        low, high = out[f"interval_95{suffix}"]
        assert low - 0.01 <= true_retention <= high + 0.01
        assert high - low < 0.06


def test_retention_starts_at_the_etas_cut_when_the_file_extends_below_mc() -> None:
    # SCEDC_25 and SCEDC_30: the cut keeps events from Mc - 0.05.
    mags, raw_mc = _synthetic_censored(0.3, mc=2.5, floor=2.45)
    out = bd.retention(mags, raw_mc, mc=2.5, resolution=0.01, delta_m=0.1)
    assert out["lower_magnitude"] == pytest.approx(2.45)
    assert out["b_quiet"] == pytest.approx(0.95, abs=0.01)
    assert out["retention"] == pytest.approx(0.3, abs=0.01)


def test_retention_at_the_limits() -> None:
    p_below = np.full(20, 0.5)
    none_below, (low, high) = bd.retention_mle(np.zeros(20, dtype=bool), p_below)
    assert (none_below, low) == (0.0, 0.0)
    assert high is not None
    assert 0.0 < high < 0.2
    all_below, (low, high) = bd.retention_mle(np.ones(20, dtype=bool), p_below)
    assert all_below is None
    assert high is None
    assert low is not None
    assert low > 1.0


@pytest.fixture(scope="module")
def landers() -> Catalog:
    return enpp.EarthquakeNppSource("ComCat_25", offline_fixtures=FIXTURES).load_development()


def _days(catalog: Catalog) -> np.ndarray:
    origin = catalog.events[0].origin_time
    return np.array([(e.origin_time - origin) / timedelta(days=1) for e in catalog.events])


def _mags(catalog: Catalog) -> np.ndarray:
    return np.array([e.magnitude.value for e in catalog.events])


def test_snapped_mc_is_the_etas_i_adapters_mc_current(landers: Catalog) -> None:
    frame = pd.DataFrame(
        {
            "time": [e.origin_time.replace(tzinfo=None) for e in landers.events],
            "magnitude": _mags(landers),
        }
    )
    theirs = MizrahiETAS(incompleteness=HELMSTETTER_2006)._mc_current(frame, 2.5, 0.1)
    ours = bd.snapped_mc(stai_mc_current(_days(landers), _mags(landers), background_mc=2.5), 0.1)
    np.testing.assert_allclose(ours, theirs)


def test_raised_intervals_hold_exactly_the_events_with_raised_mc(landers: Catalog) -> None:
    days, mags = _days(landers), _mags(landers)
    for mc in (2.5, 3.5):
        intervals = bd.raised_intervals(days, mags, mc)
        inside = np.array(
            [bool(((intervals[:, 0] < t) & (t < intervals[:, 1])).any()) for t in days]
        )
        raised = stai_mc_current(days, mags, background_mc=mc) > mc + 1e-9
        np.testing.assert_array_equal(inside, raised)
        assert np.all(intervals[1:, 0] > intervals[:-1, 1])


def test_landers_alone_holds_mc_up_for_the_analytic_duration(landers: Catalog) -> None:
    intervals = bd.raised_intervals(_days(landers)[:1], _mags(landers)[:1], 2.5)
    ((start, end),) = intervals
    assert end - start == pytest.approx(10 ** ((7.3 - 4.5 - 2.5) / 0.75))
    np.testing.assert_allclose(bd.clip_intervals(intervals, 0.0, 1.0), [[0.0, 1.0]])


def test_kish_agrees_with_the_scoring_module() -> None:
    counts = [160, 21, 9, 0, 1]
    windows = [
        {"pooling": {"log_rates": [0.0] * n, "benchmark_log_rates": [0.0] * n}} for n in counts
    ]
    assert bd.kish_effective_n(counts) == pytest.approx(effective_blocks(windows))
    assert bd.kish_effective_n([7, 7, 7]) == pytest.approx(3.0)
    assert bd.kish_effective_n([0, 0]) == 0.0


def test_window_evidence_counts_every_event_once(landers: Catalog) -> None:
    days = _days(landers)
    out = bd.window_evidence(days, 0.0, 1.0, 0.25)
    assert out["n_windows"] == 4
    assert 1.0 <= out["kish_effective_windows"] <= 4.0


def test_sequence_counting_limits(landers: Catalog) -> None:
    days, mags = _days(landers), _mags(landers)
    lons = np.array([e.longitude for e in landers.events])
    lats = np.array([e.latitude for e in landers.events])
    big = int((mags >= 5.0).sum())
    assert big > 1
    kwargs = {"m0": 5.0}
    everything_near = bd.independent_sequences(
        days, mags, lons, lats, radius_km=20000.0, window_days=30.0, **kwargs
    )
    nothing_near = bd.independent_sequences(
        days, mags, lons, lats, radius_km=0.0, window_days=0.0, **kwargs
    )
    assert everything_near == 1
    assert nothing_near == big


def test_period_figures_on_the_landers_slice(landers: Catalog) -> None:
    end = landers.events[-1].origin_time + timedelta(seconds=1)
    out = bd.analyse_period(landers, COMCAT, COMCAT.training_start, end)
    assert out["n_events"] == 300
    # Everything after the mainshock sits under its curve for 2.5 days; the mainshock does not.
    assert out["n_events_raised"] == 299
    assert out["n_events_removed"] <= out["n_events_raised"]
    # The slice ends 11 hours after the mainshock, so the clipped episode is under a day.
    assert (out["episodes_over_1h"], out["episodes_over_1d"]) == (1, 0)
    assert 0.0 < out["share_time_raised"] < 1.0
    assert out["kish_removed"][0]["kish_effective_windows"] > 0.0
    # One quiet event (the mainshock) cannot give a b, so no retention is reported for it.
    assert out["retention"]["n_raised"] == 299
    assert out["retention"]["b_quiet"] is None
    assert out["retention"]["retention"] is None


def test_no_test_period_event_is_accepted(landers: Catalog) -> None:
    leaked = landers.events[-1].model_copy(update={"origin_time": COMCAT.testing_start})
    catalog = landers.model_copy(update={"events": (*landers.events[:-1], leaked)})
    with pytest.raises(bd.PeriodLeakError):
        bd.analyse(catalog, COMCAT)
    with pytest.raises(bd.PeriodLeakError):
        bd.analyse_period(
            landers, COMCAT, COMCAT.training_start, COMCAT.testing_start + timedelta(days=1)
        )


def test_match_share_of_a_catalogue_with_itself(landers: Catalog) -> None:
    assert bd.match_share(landers, landers) == 1.0
    head = landers.model_copy(update={"events": landers.events[:30]})
    assert bd.match_share(landers, head) == pytest.approx(0.1, abs=0.02)
    assert bd.match_share(landers, landers.model_copy(update={"events": ()})) is None


def test_removals_are_counted_against_the_complete_catalogue(landers: Catalog) -> None:
    # Real rows with every third one withheld: a test of the bookkeeping, not a result.
    kept = tuple(e for i, e in enumerate(landers.events) if i % 3)
    thinned = landers.model_copy(update={"events": kept})
    out = bd.synthetic_removals(landers, thinned, COMCAT)
    assert out["n_removed_upstream"] == 100
    assert out["n_both"] <= out["n_below_helmstetter"]
    # Every raised event is below the curve or above it, and both losses are counted.
    above, above_gone = out["n_above_curve_raised"], out["n_above_curve_raised_removed"]
    assert above + out["n_below_helmstetter"] == 299
    assert out["relative_retention_true"] == pytest.approx(
        (1 - out["n_both"] / out["n_below_helmstetter"]) / (1 - above_gone / above)
    )
