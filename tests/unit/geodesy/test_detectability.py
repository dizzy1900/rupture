"""The harness against the ways an injection-recovery test goes quietly wrong.

Noise here is SYNTHETIC on purpose: a false-positive rate can only be checked against the truth
where the truth is known. The same harness runs on real positions in test_real_noise.py.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from rupture.geodesy.detectability import (
    Span,
    candidate_origins,
    measure_detectability,
    moment_estimates,
    null_distribution,
)
from rupture.geodesy.detector import CommonMode, DetectorConfig
from rupture.geodesy.errors import (
    ContaminatedNullError,
    NothingToDetectError,
    ThresholdDoesNotTransferError,
    UnresolvableFalsePositiveRateError,
)
from rupture.geodesy.okada import RectangularFault, local_east_north_km
from rupture.geodesy.ramp import Ramp, RampShape
from rupture.geodesy.series import NetworkSeries, inject
from rupture.geodesy.synthetic import synthetic_network, synthetic_power_law_noise

LAT = np.array([40.05, 40.20, 39.85, 40.10, 41.60, 38.50, 40.30, 40.00])
LON = np.array([-111.10, -110.80, -111.30, -111.60, -109.20, -112.90, -108.60, -113.70])
NEAR, FAR = ("SYN00", "SYN01", "SYN02", "SYN03"), ("SYN04", "SYN05", "SYN06", "SYN07")
FAULT = RectangularFault(0.0, 0.0, 10.0, 0.0, 45.0, -90.0, 25.0, 12.0)
RAMP = Ramp(10.0, RampShape.EXPONENTIAL)
CONFIG = DetectorConfig(template=RAMP, window_epochs=30)
CAL, EVAL = Span(0, 1200), Span(1200, 2400)


def _unit(series: NetworkSeries, fault: RectangularFault = FAULT) -> np.ndarray:
    e, n = local_east_north_km(series.latitude_deg, series.longitude_deg, origin=(40.0, -111.0))
    return fault.unit_displacement(e, n)


def _network(seed: int = 3, *, missing: float = 0.0, n: int = 2400) -> NetworkSeries:
    return synthetic_network(
        latitude_deg=LAT, longitude_deg=LON, n_epochs=n, seed=seed, missing_fraction=missing
    )


def _measure(series: NetworkSeries, config: DetectorConfig = CONFIG, **kwargs: object):
    options: dict = {
        "injected_ramp": RAMP,
        "injected_unit_displacement": _unit(series),
        "calibration": CAL,
        "evaluation": EVAL,
        "n_resamples": 200,
    }
    return measure_detectability(series, config, **(options | kwargs))


# ------------------------------------------------------------------ the null is uninjected


def _assert_threshold_is_the_uninjected_one(threshold: float, series: NetworkSeries) -> None:
    clean = null_distribution(series, CONFIG, _unit(series), CAL, declared_fpr=0.05)
    assert threshold == pytest.approx(clean.threshold_n_m, rel=1e-12)


def test_the_threshold_in_use_comes_from_the_uninjected_series() -> None:
    """Fails if the harness ever computes its null on the injected series.

    The second half is that bug, committed on purpose: the same assertion is put to a null from a
    series that carries the signal, with the guard stripped, and must reject it.
    """
    series = _network()
    _assert_threshold_is_the_uninjected_one(_measure(series).threshold_n_m, series)
    for moment in (3e18, 1e20):
        dirty = inject(series, _unit(series), RAMP, moment_n_m=moment, origin_index=600)
        unguarded = replace(dirty, injections=())
        wrong = null_distribution(unguarded, CONFIG, _unit(series), CAL, declared_fpr=0.05)
        assert (
            wrong.threshold_n_m
            > null_distribution(series, CONFIG, _unit(series), CAL, declared_fpr=0.05).threshold_n_m
        )
        with pytest.raises(AssertionError):
            _assert_threshold_is_the_uninjected_one(wrong.threshold_n_m, series)


def test_a_null_from_an_injected_series_is_refused() -> None:
    series = _network()
    dirty = inject(series, _unit(series), RAMP, moment_n_m=1e18, origin_index=600)
    with pytest.raises(ContaminatedNullError, match="uninjected"):
        null_distribution(dirty, CONFIG, _unit(series), CAL, declared_fpr=0.05)
    with pytest.raises(ContaminatedNullError):
        _measure(dirty)


# ------------------------------------------------------------------ the shortcut is the truth


@pytest.mark.parametrize("common_mode", [None, CommonMode(FAR), CommonMode(NEAR + FAR)])
@pytest.mark.parametrize("lead", [0, 3])
def test_closed_form_detection_matches_literal_injection(common_mode, lead: int) -> None:
    series = _network(missing=0.05)
    unit = _unit(series)
    config = replace(CONFIG, common_mode=common_mode, lead_epochs=lead)
    result = _measure(series, config)
    null = null_distribution(series, config, unit, CAL, declared_fpr=0.05)
    moment = result.minimum_detectable_moment_n_m
    assert moment is not None
    picks = np.linspace(0, result.origins.size - 1, 60).astype(int)
    for i in picks:
        origin = int(result.origins[i])
        dirty = inject(series, unit, RAMP, moment_n_m=moment, origin_index=origin)
        value = moment_estimates(dirty, config, unit, np.array([origin]), scale=null.scale)[0]
        predicted = result.detecting_moment_n_m[i]
        if abs(predicted - moment) > 1e-6 * moment:
            assert (value > null.threshold_n_m) == (predicted < moment)


def test_response_is_one_when_nothing_is_filtered_even_with_gaps() -> None:
    result = _measure(_network(missing=0.1))
    assert result.response_median == pytest.approx(1.0, abs=1e-9)
    assert result.response_p05 == pytest.approx(1.0, abs=1e-9)


def test_nothing_after_the_evaluation_time_is_read() -> None:
    series = _network()
    config = replace(CONFIG, lead_epochs=5)
    unit = _unit(series)
    null = null_distribution(series, config, unit, CAL, declared_fpr=0.05)
    origin = np.array([1500])
    future = series.positions_m.copy()
    future[1495:] += 5.0
    moved = replace(series, positions_m=future)
    before = moment_estimates(series, config, unit, origin, scale=null.scale)
    assert moment_estimates(moved, config, unit, origin, scale=null.scale) == before
    future = series.positions_m.copy()
    future[1494] += 5.0  # the last admissible epoch does count
    moved = replace(series, positions_m=future)
    assert moment_estimates(moved, config, unit, origin, scale=null.scale) != before


# ------------------------------------------------------------------ calibration


def _calibrated(rates: list[float], declared: float) -> bool:
    """Is the mean realised rate within three standard errors of the declared one?"""
    standard_error = float(np.std(rates, ddof=1)) / np.sqrt(len(rates))
    assert standard_error < 0.015, "too noisy to call either way"
    return abs(float(np.mean(rates)) - declared) < 3.0 * standard_error


def test_realised_false_positive_rate_matches_the_declared_one_on_held_out_noise() -> None:
    """Mean over 40 independent SYNTHETIC networks, each calibrated and evaluated apart.

    One realisation is only about 40 independent windows, so its own rate scatters widely; the
    mean is what calibration means. The same criterion must reject the white-noise threshold on
    the same data, or it could not tell a right null from a wrong one.
    """
    declared = 0.10
    realised, white = [], []
    for seed in range(40):
        r = _measure(_network(seed), declared_fpr=declared, n_resamples=1)
        realised.append(r.realised_fpr)
        white.append(r.white_noise_realised_fpr)
    assert _calibrated(realised, declared)
    assert not _calibrated(white, declared)
    assert np.mean(white) > declared


def test_synthetic_flicker_noise_has_the_requested_spectrum() -> None:
    rng = np.random.default_rng(0)
    x = synthetic_power_law_noise(4096, 60, spectral_index=-1.0, rng=rng)
    x = (x - x.mean(axis=0)) * np.hanning(4096)[:, None]
    power = np.mean(np.abs(np.fft.rfft(x, axis=0)) ** 2, axis=1)
    f = np.fft.rfftfreq(4096)
    band = (f > 0.003) & (f < 0.1)
    slope = np.polyfit(np.log(f[band]), np.log(power[band]), 1)[0]
    assert slope == pytest.approx(-1.0, abs=0.1)


# ------------------------------------------------------------------ what the numbers mean


def test_detection_probability_runs_from_the_false_positive_rate_to_one() -> None:
    r = _measure(_network())
    mdm = r.minimum_detectable_moment_n_m
    assert mdm is not None
    assert r.detection_probability(0.0) == pytest.approx(r.realised_fpr)
    assert r.detection_probability(mdm * (1 + 1e-9)) >= 0.8
    assert r.detection_probability(mdm * 0.98) < 0.8
    assert r.detection_probability(mdm * 100) == 1.0
    probabilities = [r.detection_probability(m) for m in np.geomspace(mdm / 100, mdm * 10, 30)]
    assert probabilities == sorted(probabilities)
    ci = r.minimum_detectable_moment_interval
    assert ci.lower <= mdm <= ci.upper
    assert r.synthetic_noise is True


def test_matched_rate_diagnostic_removes_threshold_drift_and_nothing_else() -> None:
    """Quieter calibration noise lowers the threshold and flatters the held-out moment.

    The evaluation noise is untouched, so the matched-rate moment must not move; the reported one
    must, because it is held out and is never replaced by the diagnostic.
    """
    series = _network()
    quiet = series.positions_m.copy()
    quiet[: CAL.stop] *= 0.5
    plain, drifted = _measure(series), _measure(replace(series, positions_m=quiet))
    assert drifted.realised_fpr > 2.0 * plain.realised_fpr
    assert plain.minimum_detectable_moment_n_m is not None
    assert drifted.minimum_detectable_moment_n_m < 0.9 * plain.minimum_detectable_moment_n_m
    assert drifted.matched_rate_moment_n_m == pytest.approx(plain.matched_rate_moment_n_m, rel=1e-9)
    assert plain.matched_rate_moment_n_m != plain.minimum_detectable_moment_n_m


def test_longer_lead_needs_more_moment_and_more_stations_need_less() -> None:
    series = _network()
    by_lead = [
        _measure(series, replace(CONFIG, lead_epochs=k)).minimum_detectable_moment_n_m
        for k in (0, 3, 6)
    ]
    assert by_lead == sorted(by_lead)
    assert by_lead[2] > 2.0 * by_lead[0]
    far_only = series.select(FAR)
    assert _measure(far_only).minimum_detectable_moment_n_m > 3.0 * by_lead[0]


def test_a_lead_before_the_onset_is_refused_not_scored() -> None:
    series = _network()
    with pytest.raises(NothingToDetectError, match="nothing has been released"):
        _measure(series, replace(CONFIG, lead_epochs=10))
    trend = DetectorConfig(template=Ramp(60.0, RampShape.LINEAR), window_epochs=30)
    with pytest.raises(NothingToDetectError, match="cannot be told"):
        _measure(series, trend)


def test_common_mode_filter_reports_the_signal_it_removes() -> None:
    series = _network()
    everywhere = np.tile([1e-21, 1e-21, 0.0], (8, 1))
    unit = _unit(series)
    far = _measure(series, replace(CONFIG, common_mode=CommonMode(FAR)))
    whole = _measure(series, replace(CONFIG, common_mode=CommonMode(NEAR + FAR)))
    assert 0.9 < far.response_median < 1.1
    assert whole.response_median < far.response_median
    # A signal identical at every station IS the common mode, and all of it must go.
    config = replace(CONFIG, common_mode=CommonMode(NEAR + FAR))
    null = null_distribution(series, config, unit, CAL, declared_fpr=0.05)
    dirty = inject(series, everywhere, RAMP, moment_n_m=1e19, origin_index=1500)
    at = np.array([1500])
    np.testing.assert_allclose(
        moment_estimates(dirty, config, unit, at, scale=null.scale),
        moment_estimates(series, config, unit, at, scale=null.scale),
        rtol=1e-6,
    )


def test_a_wrong_fault_costs_sensitivity() -> None:
    series = _network()
    wrong = _unit(series, RectangularFault(60.0, 40.0, 10.0, 90.0, 45.0, -90.0, 25.0, 12.0))
    matched = _measure(series)
    mismatched = _measure(series, template_unit_displacement=wrong)
    assert mismatched.response_median < matched.response_median
    assert mismatched.minimum_detectable_moment_n_m > matched.minimum_detectable_moment_n_m


# ------------------------------------------------------------------ refusals and bookkeeping


def test_a_rate_the_calibration_span_cannot_resolve_is_refused() -> None:
    series = _network()
    with pytest.raises(UnresolvableFalsePositiveRateError, match="independent windows"):
        _measure(series, declared_fpr=0.01)
    with pytest.raises(ValueError, match="must begin at or after"):
        _measure(series, evaluation=Span(1000, 2400))


def test_noise_that_drifts_past_the_threshold_is_refused_not_called_insensitive() -> None:
    """An accelerating drift in the evaluation span alarms with no signal at nearly every origin.

    Every moment is then "detected", and the quantile is minus infinity. That is the opposite of
    a power never reached and must not share its ``None``.
    """
    series = _network()
    later = np.clip(np.arange(series.n_epochs) - EVAL.start, 0, None)
    drift = 3e-7 * later[:, None, None] ** 3 * np.sign(_unit(series))[None]
    drifting = replace(series, positions_m=series.positions_m + drift)
    with pytest.raises(ThresholdDoesNotTransferError, match=r"against a declared 5\.0%"):
        _measure(drifting)
    with pytest.raises(ValueError, match="must exceed declared_fpr"):
        _measure(series, declared_fpr=0.8)


def test_a_power_no_moment_reaches_is_none() -> None:
    """A template pointing the wrong way responds negatively, so no slip can cross the threshold."""
    series = _network()
    result = _measure(series, template_unit_displacement=-_unit(series))
    assert result.response_median == pytest.approx(-1.0)
    assert result.minimum_detectable_moment_n_m is None
    assert result.minimum_detectable_magnitude is None
    assert result.detection_probability(1e30) == result.realised_fpr


def test_excluded_spans_and_breaks_are_not_read() -> None:
    origins = candidate_origins(Span(0, 200), CONFIG, exclude=[Span(100, 110)])
    windows = [(o - 30, o) for o in origins]
    assert all(stop <= 100 or start >= 110 for start, stop in windows)
    assert (origins.min(), origins.max()) == (30, 200)
    series = _network()
    breaks = series.breaks.copy()
    breaks[1500] = True
    broken = replace(series, breaks=breaks)
    result = _measure(broken)
    assert result.n_untestable_origins == 30
    assert not np.any((result.origins > 1500) & (result.origins - 30 <= 1500))
