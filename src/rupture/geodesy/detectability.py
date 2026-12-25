"""False-positive rate, detection probability, and the minimum detectable moment.

**The null.** The detector is run at origins where nothing is claimed to have happened, on the
same stations, the same gaps and the same noise. Shifting the origin through the real series keeps
the noise's temporal correlation and its correlation between stations, both of which a white-noise
calculation throws away. :func:`white_noise_threshold` computes that calculation anyway, as a
labelled contrast, so a report can say how wrong it would have been.

**Held out.** Weights and threshold come from a calibration span; the false-positive rate and the
power are measured on a later, disjoint span. A declared rate is a design choice, a realised rate
is a measurement, and both are reported.

**Overlap.** Daily origins under a 90-day window are not independent. Every interval here resamples
blocks of consecutive origins at least one window long, and :class:`Detectability` carries the
number of non-overlapping windows beside the number of origins so the second is not mistaken for
a sample size.

**Power.** Because the statistic is linear (see :mod:`rupture.geodesy.detector`), the moment that
would just have been detected at one origin is ``(threshold - null value) / response``. The
detection probability at moment ``M`` is the fraction of origins whose moment lies below ``M``, and
the minimum detectable moment at 80 % power is the 80th percentile of those moments.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from scipy.stats import norm

from rupture.geodesy.detector import (
    ChannelAmplitudes,
    DetectorConfig,
    apply_weights,
    channel_scale,
    check_identifiable,
    fit_amplitudes,
    pattern,
    signal_amplitudes,
    stack_weights,
)
from rupture.geodesy.errors import (
    ContaminatedNullError,
    ThresholdDoesNotTransferError,
    UnresolvableFalsePositiveRateError,
)
from rupture.geodesy.okada import moment_magnitude
from rupture.geodesy.ramp import Ramp
from rupture.geodesy.series import NetworkSeries

FloatArray = NDArray[np.float64]
IntArray = NDArray[np.int64]

DEFAULT_RESAMPLES = 2000
INTERVAL_LEVEL = 0.95
_BOOTSTRAP_CHUNK = 100


@dataclass(frozen=True, slots=True)
class Span:
    """Epoch indices ``[start, stop)``. A window belongs to a span only if it lies inside it."""

    start: int
    stop: int

    def __post_init__(self) -> None:
        if not 0 <= self.start < self.stop:
            msg = f"span must satisfy 0 <= start < stop, got [{self.start}, {self.stop})"
            raise ValueError(msg)


@dataclass(frozen=True, slots=True)
class Interval:
    lower: float
    upper: float
    level: float


@dataclass(frozen=True, slots=True)
class NullDistribution:
    """The statistic at origins where no signal was added, and the threshold it implies."""

    origins: IntArray
    values_n_m: FloatArray
    scale: FloatArray
    declared_fpr: float
    threshold_n_m: float
    n_untestable: int
    n_independent_windows: float


@dataclass(frozen=True, slots=True)
class Detectability:
    """One point of a detectability curve, with what is needed to doubt it.

    ``minimum_detectable_moment_n_m`` is ``None`` when the target power is not reached at any
    moment, because at too many origins the stack does not respond positively to the signal. The
    opposite failure, noise that reaches the target power unaided, is refused and never a value.
    ``response_median`` is the recovered over the injected moment: exactly 1 with a matched
    template and no common-mode filter, and ``1 - signal removed by the filter`` with one.

    ``matched_rate_moment_n_m`` is a DIAGNOSTIC and never the result: the same quantity with the
    threshold moved until the evaluation span itself realises the declared rate. It is not held
    out. Two configurations whose realised rates differ sit at different points of their own
    trade-off, and comparing this field shows how much of their difference is only that.
    """

    synthetic_noise: bool
    declared_fpr: float
    realised_fpr: float
    realised_fpr_interval: Interval
    false_alarm_episodes_per_year: float
    threshold_n_m: float
    target_power: float
    minimum_detectable_moment_n_m: float | None
    minimum_detectable_moment_interval: Interval
    matched_rate_moment_n_m: float | None
    released_fraction_at_evaluation: float
    response_median: float
    response_p05: float
    n_calibration_origins: int
    n_evaluation_origins: int
    n_untestable_origins: int
    n_independent_calibration_windows: float
    n_independent_evaluation_windows: float
    block_epochs: int
    white_noise_threshold_n_m: float
    white_noise_realised_fpr: float
    origins: IntArray
    detecting_moment_n_m: FloatArray

    @property
    def minimum_detectable_magnitude(self) -> float | None:
        m = self.minimum_detectable_moment_n_m
        return None if m is None or m <= 0.0 else moment_magnitude(m)

    def detection_probability(self, moment_n_m: float) -> float:
        """Fraction of evaluation origins at which ``moment_n_m`` would have been detected."""
        return float(np.mean(self.detecting_moment_n_m < moment_n_m))


def candidate_origins(
    span: Span,
    config: DetectorConfig,
    *,
    stride: int = 1,
    exclude: Sequence[Span] = (),
) -> IntArray:
    """Origins whose whole window lies in ``span`` and touches no excluded span.

    ``exclude`` is where known events go: a real earthquake, its afterslip, a catalogued slow slip
    event, or the origin under test. Anything not excluded is treated as noise, so a real transient
    left in the series raises the threshold.
    """
    if stride < 1:
        msg = f"stride must be at least 1, got {stride}"
        raise ValueError(msg)
    origins = np.arange(span.start + config.span_epochs, span.stop + 1, stride, dtype=np.int64)
    keep = np.ones(origins.size, dtype=np.bool_)
    for hole in exclude:
        first = origins - config.span_epochs
        last = origins - config.lead_epochs
        keep &= (last <= hole.start) | (first >= hole.stop)
    return origins[keep]


def null_distribution(
    series: NetworkSeries,
    config: DetectorConfig,
    unit_displacement: FloatArray,
    span: Span,
    *,
    declared_fpr: float,
    stride: int = 1,
    exclude: Sequence[Span] = (),
) -> NullDistribution:
    """Shifted-origin null on the uninjected series, and the threshold at ``declared_fpr``.

    ``declared_fpr`` is per origin tested, one-sided: slip is declared in one direction. It is not
    a rate per year, and it does not account for searching over geometries or ramps.
    """
    _refuse_injected(series)
    if not 0.0 < declared_fpr < 1.0:
        msg = f"declared_fpr must lie in (0, 1), got {declared_fpr}"
        raise ValueError(msg)
    check_identifiable(config, series.step_days)
    origins = candidate_origins(span, config, stride=stride, exclude=exclude)
    independent = origins.size * stride / config.window_epochs
    if independent * declared_fpr < 1.0:
        msg = (
            f"{origins.size} origins span about {independent:.1f} independent windows of "
            f"{config.window_epochs} epochs; a false-positive rate of {declared_fpr} needs at "
            f"least {1.0 / declared_fpr:.0f}"
        )
        raise UnresolvableFalsePositiveRateError(msg)
    amplitudes = fit_amplitudes(series, config, origins)
    scale = channel_scale(amplitudes)
    values = _stacked(amplitudes, scale, pattern(unit_displacement, config), config)
    testable = np.isfinite(values)
    kept = values[testable]
    if kept.size * stride / config.window_epochs * declared_fpr < 1.0:
        msg = f"only {kept.size} of {origins.size} calibration origins are testable"
        raise UnresolvableFalsePositiveRateError(msg)
    return NullDistribution(
        origins=origins[testable],
        values_n_m=kept,
        scale=scale,
        declared_fpr=declared_fpr,
        threshold_n_m=float(np.quantile(kept, 1.0 - declared_fpr, method="higher")),
        n_untestable=int(origins.size - kept.size),
        n_independent_windows=kept.size * stride / config.window_epochs,
    )


def measure_detectability(
    series: NetworkSeries,
    config: DetectorConfig,
    *,
    injected_ramp: Ramp,
    injected_unit_displacement: FloatArray,
    template_unit_displacement: FloatArray | None = None,
    calibration: Span,
    evaluation: Span,
    declared_fpr: float = 0.05,
    target_power: float = 0.8,
    stride: int = 1,
    exclude: Sequence[Span] = (),
    n_resamples: int = DEFAULT_RESAMPLES,
    seed: int = 0,
) -> Detectability:
    """Calibrate on one span, inject into and measure on another.

    ``injected_*`` is the truth being simulated; ``config.template`` and
    ``template_unit_displacement`` are what the detector believes. They default to agreeing, which
    is the best case. Making them disagree measures what a wrong fault or a wrong ramp costs.
    """
    if not 0.0 < target_power < 1.0:
        msg = f"target_power must lie in (0, 1), got {target_power}"
        raise ValueError(msg)
    if declared_fpr >= target_power:
        msg = f"target_power {target_power} must exceed declared_fpr {declared_fpr}"
        raise ValueError(msg)
    if evaluation.start < calibration.stop:
        msg = "the evaluation span must begin at or after the end of the calibration span"
        raise ValueError(msg)
    believed = (
        injected_unit_displacement
        if template_unit_displacement is None
        else template_unit_displacement
    )
    null = null_distribution(
        series,
        config,
        believed,
        calibration,
        declared_fpr=declared_fpr,
        stride=stride,
        exclude=exclude,
    )
    origins = candidate_origins(evaluation, config, stride=stride, exclude=exclude)
    if origins.size == 0:
        msg = "the evaluation span holds no complete window"
        raise ValueError(msg)
    g = pattern(believed, config)
    noise = fit_amplitudes(series, config, origins)
    signal = signal_amplitudes(
        series, config, origins, ramp=injected_ramp, unit_displacement=injected_unit_displacement
    )
    weights = stack_weights(
        np.isfinite(noise.amplitude), null.scale, g, min_information=config.min_information
    )
    value = apply_weights(weights, noise.amplitude)
    response = apply_weights(weights, signal.amplitude)
    testable = np.isfinite(value)
    if not np.any(testable):
        msg = "no evaluation origin is testable"
        raise ValueError(msg)
    value, response = value[testable], response[testable]
    white = white_noise_threshold(noise, weights, declared_fpr=declared_fpr)

    needed = _detecting_moment(null.threshold_n_m, value, response)
    realised_fpr = float(np.mean(value > null.threshold_n_m))
    mdm = float(np.quantile(needed, target_power, method="higher"))
    if mdm == -math.inf:
        msg = (
            f"the calibrated threshold does not hold on the evaluation span: {realised_fpr:.1%} of "
            f"origins exceed it with no signal, against a declared {declared_fpr:.1%}, so the "
            f"target power of {target_power:.0%} is reached at zero moment. Look for a transient "
            "or drift in the evaluation span and exclude it, or choose spans with comparable noise"
        )
        raise ThresholdDoesNotTransferError(msg)
    block_origins = math.ceil(config.window_epochs / stride)
    in_sample = float(np.quantile(value, 1.0 - declared_fpr, method="higher"))
    matched = float(
        np.quantile(_detecting_moment(in_sample, value, response), target_power, method="higher")
    )
    mdm_draws, fpr_draws = _bootstrap(
        null, value, response, target_power, block_origins, n_resamples, seed
    )
    tail = 100.0 * (1.0 - INTERVAL_LEVEL) / 2.0
    edges = np.array([tail, 100.0 - tail]) / 100.0
    mdm_low, mdm_high = np.quantile(mdm_draws, edges, method="nearest")
    fpr_low, fpr_high = np.quantile(fpr_draws, edges)
    alarms = origins[testable][value > null.threshold_n_m]
    end_days = -config.lead_epochs * series.step_days
    return Detectability(
        synthetic_noise=series.synthetic,
        declared_fpr=declared_fpr,
        realised_fpr=realised_fpr,
        realised_fpr_interval=Interval(float(fpr_low), float(fpr_high), INTERVAL_LEVEL),
        false_alarm_episodes_per_year=_episodes(alarms, config.window_epochs)
        / (value.size * stride * series.step_days / 365.25),
        threshold_n_m=null.threshold_n_m,
        target_power=target_power,
        minimum_detectable_moment_n_m=mdm if math.isfinite(mdm) else None,
        minimum_detectable_moment_interval=Interval(
            float(mdm_low), float(mdm_high), INTERVAL_LEVEL
        ),
        matched_rate_moment_n_m=matched if math.isfinite(matched) else None,
        released_fraction_at_evaluation=float(injected_ramp.released(end_days)),
        response_median=float(np.median(response)),
        response_p05=float(np.quantile(response, 0.05)),
        n_calibration_origins=int(null.values_n_m.size),
        n_evaluation_origins=int(value.size),
        n_untestable_origins=int(null.n_untestable + origins.size - value.size),
        n_independent_calibration_windows=null.n_independent_windows,
        n_independent_evaluation_windows=value.size * stride / config.window_epochs,
        block_epochs=block_origins * stride,
        white_noise_threshold_n_m=white,
        white_noise_realised_fpr=float(np.mean(value > white)),
        origins=origins[testable],
        detecting_moment_n_m=needed,
    )


def white_noise_threshold(
    amplitudes: ChannelAmplitudes, weights: FloatArray, *, declared_fpr: float
) -> float:
    """CONTRAST ONLY: the threshold if epochs and channels were independent Gaussian noise.

    Uses each channel's scatter about its fit inside the window, which is what a reader would
    quote from a residual plot. Never used to declare a detection.
    """
    variance = amplitudes.residual_variance / amplitudes.template_norm2
    terms = np.where(np.isfinite(variance), weights**2 * variance, 0.0)
    sd = np.sqrt(np.sum(terms, axis=1))
    return float(norm.isf(declared_fpr) * np.nanmedian(sd))


def moment_estimates(
    series: NetworkSeries,
    config: DetectorConfig,
    unit_displacement: FloatArray,
    origins: IntArray,
    *,
    scale: FloatArray,
) -> FloatArray:
    """The statistic itself, in N m, at given origins of any series, injected or not.

    ``scale`` must come from a :class:`NullDistribution` so that the weights are not refitted to
    the data under test.
    """
    amplitudes = fit_amplitudes(series, config, origins)
    return _stacked(amplitudes, scale, pattern(unit_displacement, config), config)


def _stacked(
    amplitudes: ChannelAmplitudes, scale: FloatArray, g: FloatArray, config: DetectorConfig
) -> FloatArray:
    weights = stack_weights(
        np.isfinite(amplitudes.amplitude), scale, g, min_information=config.min_information
    )
    return apply_weights(weights, amplitudes.amplitude)


def _refuse_injected(series: NetworkSeries) -> None:
    if series.injections:
        moments = ", ".join(f"{i.moment_n_m:.3g} N m" for i in series.injections)
        msg = (
            f"this series carries {len(series.injections)} injected signal(s) ({moments}); "
            "build the null from the uninjected series"
        )
        raise ContaminatedNullError(msg)


def _detecting_moment(
    threshold: float | FloatArray, value: FloatArray, response: FloatArray
) -> FloatArray:
    """Smallest non-negative moment that crosses the threshold at each origin; inf if none does.

    An origin already above the threshold needs no signal. It counts as detected at every moment,
    which is why detection probability tends to the realised false-positive rate at zero moment
    and not to zero.
    """
    positive = response > 0.0
    needed = np.where(positive, (threshold - value) / np.where(positive, response, 1.0), np.inf)
    return np.asarray(np.where(value > threshold, -np.inf, needed), dtype=np.float64)


def _bootstrap(  # noqa: PLR0917 - private
    null: NullDistribution,
    value: FloatArray,
    response: FloatArray,
    target_power: float,
    block: int,
    n_resamples: int,
    seed: int,
) -> tuple[FloatArray, FloatArray]:
    """Moving-block resamples of BOTH spans, so the threshold's own uncertainty is carried.

    The channel weights are held at their calibration values.
    """
    if n_resamples < 1:
        msg = f"n_resamples must be positive, got {n_resamples}"
        raise ValueError(msg)
    rng = np.random.default_rng(seed)
    mdm, fpr = [], []
    for lo in range(0, n_resamples, _BOOTSTRAP_CHUNK):
        size = min(_BOOTSTRAP_CHUNK, n_resamples - lo)
        cal = null.values_n_m[_block_indices(rng, null.values_n_m.size, block, size)]
        threshold = np.quantile(cal, 1.0 - null.declared_fpr, axis=1, method="higher")
        index = _block_indices(rng, value.size, block, size)
        limit, resampled = threshold[:, None], value[index]
        needed = _detecting_moment(limit, resampled, response[index])
        mdm.append(np.quantile(needed, target_power, axis=1, method="higher"))
        fpr.append(np.mean(resampled > limit, axis=1))
    return np.concatenate(mdm), np.concatenate(fpr)


def _block_indices(rng: np.random.Generator, n: int, block: int, n_resamples: int) -> IntArray:
    """``(n_resamples, n)`` indices of a circular moving-block bootstrap."""
    block = min(block, n)
    starts = rng.integers(0, n, size=(n_resamples, math.ceil(n / block)))
    index = (starts[:, :, None] + np.arange(block)[None, None, :]) % n
    return np.asarray(index.reshape(n_resamples, -1)[:, :n], dtype=np.int64)


def _episodes(alarms: IntArray, window: int) -> int:
    """Alarms closer together than one window share data and are one false alarm, not many."""
    if alarms.size == 0:
        return 0
    return 1 + int(np.sum(np.diff(alarms) >= window))
