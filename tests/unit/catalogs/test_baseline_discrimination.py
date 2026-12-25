"""Baseline-discrimination counts, checked on two real slices.

``kahramanmaras`` is the committed ComCat bundle of the 2023 doublet (every solution is USGS's own,
M>=4.0): a large mainshock with many M>=5 events. ``white`` is the committed slice of the
benchmark's WHITE file: small events, short and separate episodes. The periods given to the first
are declared here to exercise arithmetic; it is not a benchmark dataset.

The retention estimator is the exception: it needs a catalogue whose censoring is known, which no
real one is, so it is checked on SYNTHETIC Gutenberg-Richter magnitudes drawn here and named so.
They test arithmetic and are evidence about no earthquake.
"""

from __future__ import annotations

import math
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import numpy as np
import pandas as pd
import pytest

from rupture.adapters.catalogs import earthquakenpp as enpp
from rupture.adapters.catalogs.comcat import parse_comcat_geojson
from rupture.adapters.forecasting.etas_mizrahi import MizrahiETAS
from rupture.domain import HELMSTETTER_2006, Catalog, stai_mc_current, utc_now
from rupture.pipelines import baseline_discrimination as bd
from rupture.scoring.blocks import effective_blocks
from tests.unit.catalogs.conftest import FIXTURES, fixture_file

DOUBLET = replace(
    enpp.DATASETS["ComCat_25"],
    name="kahramanmaras-2023 (test periods, not a benchmark)",
    mc=4.0,
    auxiliary_start=datetime(2022, 1, 1, tzinfo=UTC),
    training_start=datetime(2023, 1, 1, tzinfo=UTC),
    validation_start=datetime(2023, 6, 1, tzinfo=UTC),
    testing_start=datetime(2024, 1, 1, tzinfo=UTC),
    testing_end=datetime(2025, 1, 1, tzinfo=UTC),
)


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
def kahramanmaras() -> Catalog:
    """The 2023 sequence from the M7.8 mainshock on."""
    file = fixture_file("comcat", "kahramanmaras-2023-30d-m4.geojson")
    events = sorted(
        parse_comcat_geojson(file.content, provenance=file.provenance), key=lambda e: e.origin_time
    )
    main = max(events, key=lambda e: e.magnitude.value)
    assert main.magnitude.value == 7.8
    return Catalog(
        id="test/kahramanmaras-2023",
        region_id=None,
        events=tuple(e for e in events if e.origin_time >= main.origin_time),
        sources=("usgs-comcat",),
        built_at=utc_now(),
        builder_version="test",
    )


@pytest.fixture(scope="module")
def white() -> Catalog:
    return enpp.EarthquakeNppSource("WHITE_06", offline_fixtures=FIXTURES).load_development()


def _days(catalog: Catalog) -> np.ndarray:
    origin = catalog.events[0].origin_time
    return np.array([(e.origin_time - origin) / timedelta(days=1) for e in catalog.events])


def _mags(catalog: Catalog) -> np.ndarray:
    return np.array([e.magnitude.value for e in catalog.events])


def _raised_by_hand(catalog: Catalog, mc: float) -> np.ndarray:
    """Which events have an earlier one whose curve ``m - 4.5 - 0.75 log10(t)`` is still over mc."""
    days, mags = _days(catalog), _mags(catalog)
    return np.array(
        [
            any(
                mags[j] - 4.5 - 0.75 * math.log10(days[i] - days[j]) > mc + 1e-9
                for j in range(i)
                if days[j] < days[i]
            )
            for i in range(len(days))
        ]
    )


def test_snapped_mc_is_the_etas_i_adapters_mc_current(
    kahramanmaras: Catalog, white: Catalog
) -> None:
    for catalog, mc in ((kahramanmaras, 4.0), (white, 0.6)):
        frame = pd.DataFrame(
            {
                "time": [e.origin_time.replace(tzinfo=None) for e in catalog.events],
                "magnitude": _mags(catalog),
            }
        )
        theirs = MizrahiETAS(incompleteness=HELMSTETTER_2006)._mc_current(frame, mc, 0.1)
        ours = bd.snapped_mc(stai_mc_current(_days(catalog), _mags(catalog), background_mc=mc), 0.1)
        np.testing.assert_allclose(ours, theirs)
        assert ours.max() > mc + 0.05


def test_raised_intervals_hold_exactly_the_events_with_raised_mc(
    kahramanmaras: Catalog, white: Catalog
) -> None:
    # Mc 2.5 on the doublet is below its floor: one long merged episode, as after a mainshock in a
    # catalogue complete to 2.5.
    for catalog, mc in ((kahramanmaras, 2.5), (kahramanmaras, 4.0), (white, 0.6)):
        days, mags = _days(catalog), _mags(catalog)
        intervals = bd.raised_intervals(days, mags, mc)
        inside = np.array(
            [bool(((intervals[:, 0] < t) & (t < intervals[:, 1])).any()) for t in days]
        )
        np.testing.assert_array_equal(inside, _raised_by_hand(catalog, mc))
        np.testing.assert_array_equal(
            inside, stai_mc_current(days, mags, background_mc=mc) > mc + 1e-9
        )
        assert np.all(intervals[1:, 0] > intervals[:-1, 1])


def test_a_mainshock_alone_holds_mc_up_for_the_analytic_duration(kahramanmaras: Catalog) -> None:
    days, mags = _days(kahramanmaras)[:1], _mags(kahramanmaras)[:1]
    ((start, end),) = bd.raised_intervals(days, mags, 4.0)
    assert end - start == pytest.approx(10 ** ((7.8 - 4.5 - 4.0) / 0.75))
    longer = bd.raised_intervals(days, mags, 2.5)
    np.testing.assert_allclose(bd.clip_intervals(longer, 0.0, 1.0), [[0.0, 1.0]])


def test_kish_agrees_with_the_scoring_module() -> None:
    counts = [160, 21, 9, 0, 1]
    windows = [
        {"pooling": {"log_rates": [0.0] * n, "benchmark_log_rates": [0.0] * n}} for n in counts
    ]
    assert bd.kish_effective_n(counts) == pytest.approx(effective_blocks(windows))
    assert bd.kish_effective_n([7, 7, 7]) == pytest.approx(3.0)
    assert bd.kish_effective_n([0, 0]) == 0.0


def test_window_evidence_counts_every_event_once(kahramanmaras: Catalog) -> None:
    days = _days(kahramanmaras)
    out = bd.window_evidence(days, 0.0, 32.0, 8.0)
    counts = [int(((days >= a) & (days < a + 8.0)).sum()) for a in (0.0, 8.0, 16.0, 24.0)]
    assert sum(counts) == len(kahramanmaras)
    assert out["n_windows"] == 4
    assert out["kish_effective_windows"] == pytest.approx(bd.kish_effective_n(counts))
    assert out["largest_window_share"] == pytest.approx(max(counts) / sum(counts))


def test_sequence_counting_limits(kahramanmaras: Catalog) -> None:
    days, mags = _days(kahramanmaras), _mags(kahramanmaras)
    lons = np.array([e.longitude for e in kahramanmaras.events])
    lats = np.array([e.latitude for e in kahramanmaras.events])
    big = int((mags >= 5.0).sum())
    assert big > 1
    kwargs = {"m0": 5.0}
    everything_near = bd.independent_sequences(
        days, mags, lons, lats, radius_km=20000.0, window_days=60.0, **kwargs
    )
    nothing_near = bd.independent_sequences(
        days, mags, lons, lats, radius_km=0.0, window_days=0.0, **kwargs
    )
    assert everything_near == 1
    assert nothing_near == big


def test_period_figures_right_after_a_mainshock(kahramanmaras: Catalog) -> None:
    # The M7.8 alone keeps Mc(t) above 4.0 for 2.8 hours; this is its first two.
    end = kahramanmaras.events[0].origin_time + timedelta(hours=2)
    first = kahramanmaras.between(DOUBLET.training_start, end)
    n = len(first)
    assert n > 20
    out = bd.analyse_period(first, DOUBLET, DOUBLET.training_start, end)
    assert out["n_events"] == n
    assert out["n_events_raised"] == n - 1  # everything but the mainshock
    assert 0 < out["n_events_removed"] <= out["n_events_raised"]
    assert out["hours_raised"] == pytest.approx(2.0)
    assert (out["episodes_over_1h"], out["episodes_over_1d"]) == (1, 0)
    assert 0.0 < out["share_time_raised"] < 1.0
    assert out["kish_removed"][0]["kish_effective_windows"] > 0.0
    # One quiet event (the mainshock) cannot give a b, so no retention is reported for it.
    assert out["retention"]["n_raised"] == n - 1
    assert out["retention"]["b_quiet"] is None
    assert out["retention"]["retention"] is None


def test_period_figures_on_the_benchmarks_own_white_slice(white: Catalog) -> None:
    spec = enpp.DATASETS["WHITE_06"]
    end = white.events[-1].origin_time + timedelta(seconds=1)
    out = bd.analyse_period(white, spec, spec.training_start, end)
    raised = int(_raised_by_hand(white, spec.mc).sum())
    assert out["n_events"] == 400
    assert 0 < out["n_events_raised"] == raised < 400
    assert 0 < out["n_events_removed"] <= raised
    # The largest event is M3.54: no episode reaches an hour.
    assert (out["episodes_over_1h"], out["episodes_over_1d"]) == (0, 0)
    assert out["retention"]["n_quiet"] == 400 - raised
    low, high = out["retention"]["interval_95"]
    assert low < out["retention"]["retention"] < high


def test_removed_events_are_judged_on_the_magnitude_rounded_half_up(white: Catalog) -> None:
    # The curve is moved up a unit so that some events fall where rounding decides.
    spec = enpp.DATASETS["WHITE_06"]
    curve = HELMSTETTER_2006.model_copy(update={"offset": HELMSTETTER_2006.offset - 1.0})
    end = white.events[-1].origin_time + timedelta(seconds=1)
    out = bd.analyse_period(white, spec, spec.training_start, end, coefficients=curve)
    mags = _mags(white)
    raw = stai_mc_current(_days(white), mags, background_mc=spec.mc, coefficients=curve)
    snapped = np.array([math.ceil(round(m * 10, 6)) / 10 for m in raw])
    rounded = np.array([math.floor(round(m * 100) / 10 + 0.5) / 10 for m in mags])
    assert out["n_events_removed"] == int((rounded < snapped - 1e-9).sum())
    assert 0 < out["n_events_removed"] < int((mags < snapped - 1e-9).sum())


def test_no_test_period_event_is_accepted(kahramanmaras: Catalog) -> None:
    events = kahramanmaras.events
    leaked = events[-1].model_copy(update={"origin_time": DOUBLET.testing_start})
    catalog = kahramanmaras.model_copy(update={"events": (*events[:-1], leaked)})
    with pytest.raises(bd.PeriodLeakError):
        bd.analyse(catalog, DOUBLET)
    with pytest.raises(bd.PeriodLeakError):
        bd.analyse_period(
            kahramanmaras,
            DOUBLET,
            DOUBLET.training_start,
            DOUBLET.testing_start + timedelta(days=1),
        )


def test_match_share_of_a_catalogue_with_itself(kahramanmaras: Catalog) -> None:
    assert bd.match_share(kahramanmaras, kahramanmaras) == 1.0
    n = len(kahramanmaras) // 10
    head = kahramanmaras.model_copy(update={"events": kahramanmaras.events[:n]})
    assert bd.match_share(kahramanmaras, head) == pytest.approx(0.1, abs=0.02)
    assert bd.match_share(kahramanmaras, kahramanmaras.model_copy(update={"events": ()})) is None


def test_removals_are_counted_against_the_complete_catalogue(kahramanmaras: Catalog) -> None:
    # Real rows with every third one withheld: a test of the bookkeeping, not a result.
    kept = tuple(e for i, e in enumerate(kahramanmaras.events) if i % 3)
    thinned = kahramanmaras.model_copy(update={"events": kept})
    out = bd.synthetic_removals(kahramanmaras, thinned, DOUBLET)
    assert out["n_removed_upstream"] == len(kahramanmaras) - len(kept)
    assert 0 < out["n_both"] <= out["n_below_helmstetter"]
    # Every raised event is below the curve or above it, and both losses are counted.
    above, above_gone = out["n_above_curve_raised"], out["n_above_curve_raised_removed"]
    assert above + out["n_below_helmstetter"] == int(_raised_by_hand(kahramanmaras, 4.0).sum())
    assert out["relative_retention_true"] == pytest.approx(
        (1 - out["n_both"] / out["n_below_helmstetter"]) / (1 - above_gone / above)
    )


def test_run_reads_development_data_and_compares_only_the_shared_period(
    kahramanmaras: Catalog, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Real rows under two benchmark names with different periods: a test of the wiring."""
    day = timedelta(days=1)
    main = kahramanmaras.events[0].origin_time
    specs = {
        "SCEDC_25": replace(DOUBLET, training_start=main, testing_start=main + 20 * day),
        "ComCat_25": replace(DOUBLET, training_start=main + 2 * day, testing_start=main + 30 * day),
        "synthetic_California_25": DOUBLET,
        "synthetic_incomplete_California_25": DOUBLET,
    }
    for name, spec in specs.items():
        validation = main + 7 * day
        monkeypatch.setitem(bd.DATASETS, name, replace(spec, validation_start=validation))

    class Source:
        def __init__(self, name: str, **_: object) -> None:
            self.spec = specs[name]

        def load_development(self) -> Catalog:
            return kahramanmaras.between(self.spec.auxiliary_start, self.spec.testing_start)

    monkeypatch.setattr(bd, "EarthquakeNppSource", Source)
    out = bd.run(list(specs), local_root=None, cache_dir=None)

    assert set(out["datasets"]) == set(specs)
    assert out["datasets"]["SCEDC_25"]["n_development_events"] == len(
        kahramanmaras.between(main, main + 20 * day)
    )
    (overlap,) = out["overlap"]
    assert (overlap["of"], overlap["found_in"]) == ("SCEDC_25", "ComCat_25")
    assert overlap["start"] == (main + 2 * day).isoformat()
    assert overlap["end"] == (main + 20 * day).isoformat()
    assert overlap["n_events"] == len(kahramanmaras.between(main + 2 * day, main + 20 * day))
    assert overlap["share"] == 1.0
    # The same catalogue under both simulated names: nothing was removed.
    assert out["synthetic_ground_truth"]["n_removed_upstream"] == 0
    assert out["synthetic_ground_truth"]["n_events"] == len(kahramanmaras)
