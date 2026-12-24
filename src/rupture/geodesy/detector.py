"""A matched-filter stack weighted by predicted displacement, with optional common-mode removal.

For an origin at the start of epoch ``k`` the detector sees the ``window`` epochs that end
``lead`` epochs before it, half-open, and nothing later. In that window, for each channel (one
component of one station):

1. an offset (and optionally a trend) is removed by least squares;
2. optionally, the per-epoch mean over the reference stations is subtracted (common mode);
3. the amplitude of the declared ramp is estimated by least squares, jointly with the offset and
   trend. The amplitude is the displacement the ramp would reach *at the origin*, even when the
   window stops short of it;
4. channels are stacked by the weights a known displacement pattern ``g`` implies,
   ``M = sum(g a / s^2) / sum(g^2 / s^2)``, with ``s`` the spread of that channel's amplitude over
   calibration origins.

The result is a moment estimate in N m. Every step is linear in the data once the pattern of
missing epochs is fixed, so the response to an injected moment is exact and additive. That is
what lets :mod:`rupture.geodesy.detectability` compute, per origin, the moment at which it would
have been detected, and the tests check the shortcut against literal injection.

Two approximations sit in step 3 and 4 and neither can bias the false-positive rate, because the
threshold comes from real windows and not from a formula: the temporal fit is ordinary rather than
generalised least squares, and the stack ignores correlation *between* channels. Both cost
sensitivity. A detector that used them would have a lower minimum detectable moment.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from rupture.geodesy.errors import NothingToDetectError
from rupture.geodesy.ramp import Ramp
from rupture.geodesy.series import NetworkSeries

FloatArray = NDArray[np.float64]
IntArray = NDArray[np.int64]
BoolArray = NDArray[np.bool_]

_COMPONENTS = {"e": 0, "n": 1, "u": 2}
_CHUNK = 256


@dataclass(frozen=True, slots=True)
class CommonMode:
    """Per-epoch, per-component mean over reference stations, subtracted from every station.

    ``reference_ids`` is the whole decision. Including near-field stations subtracts some of the
    signal along with the noise; a far-field reference subtracts less signal and, if the noise is
    not common over that distance, less noise. An epoch with fewer than ``min_stations`` reference
    positions has no estimate and is dropped for every station rather than left unfiltered.
    """

    reference_ids: tuple[str, ...]
    min_stations: int = 3

    def __post_init__(self) -> None:
        if self.min_stations < 2 or len(self.reference_ids) < self.min_stations:
            msg = (
                f"a common mode needs at least two stations and {self.min_stations} were asked "
                f"for from {len(self.reference_ids)}"
            )
            raise ValueError(msg)


@dataclass(frozen=True, slots=True)
class DetectorConfig:
    """Everything the detector is allowed to assume. All of it is declared, none of it fitted."""

    template: Ramp
    window_epochs: int
    lead_epochs: int = 0
    components: tuple[str, ...] = ("e", "n")
    remove_trend: bool = True
    min_coverage: float = 0.8
    min_information: float = 0.5
    common_mode: CommonMode | None = None

    def __post_init__(self) -> None:
        if self.window_epochs < 4 or self.lead_epochs < 0:
            msg = "the window needs at least four epochs and the lead cannot be negative"
            raise ValueError(msg)
        if not self.components or any(c not in _COMPONENTS for c in self.components):
            msg = f"components must be drawn from e, n, u; got {self.components}"
            raise ValueError(msg)
        if not (0.0 < self.min_coverage <= 1.0 and 0.0 <= self.min_information <= 1.0):
            msg = "min_coverage must lie in (0, 1] and min_information in [0, 1]"
            raise ValueError(msg)

    @property
    def span_epochs(self) -> int:
        """Epochs from the start of the window to the origin."""
        return self.window_epochs + self.lead_epochs


@dataclass(frozen=True, slots=True)
class ChannelAmplitudes:
    """Per-origin, per-channel fitted amplitude, NaN where the channel is not usable."""

    origins: IntArray
    amplitude: FloatArray
    template_norm2: FloatArray
    residual_variance: FloatArray


def channel_index(series: NetworkSeries, config: DetectorConfig) -> list[tuple[str, str]]:
    """Channel order used throughout: station first, then component."""
    return [(s, c) for s in series.station_ids for c in config.components]


def pattern(unit_displacement: FloatArray, config: DetectorConfig) -> FloatArray:
    """Flatten ``(n_stations, 3)`` metres per N m into channel order."""
    columns = [_COMPONENTS[c] for c in config.components]
    return np.asarray(unit_displacement[:, columns].reshape(-1), dtype=np.float64)


def ramp_in_window(ramp: Ramp, config: DetectorConfig, step_days: float) -> FloatArray:
    """The ramp as the window's epochs see it, averaged over each epoch."""
    edges = np.asarray(
        (np.arange(config.window_epochs + 1) - config.span_epochs) * step_days, dtype=np.float64
    )
    return ramp.mean_released(edges[:-1], edges[1:])


def fit_amplitudes(
    series: NetworkSeries, config: DetectorConfig, origins: IntArray
) -> ChannelAmplitudes:
    """Steps 1-3 for real data."""
    return _run(series, config, origins, signal=None)


def signal_amplitudes(
    series: NetworkSeries,
    config: DetectorConfig,
    origins: IntArray,
    *,
    ramp: Ramp,
    unit_displacement: FloatArray,
) -> ChannelAmplitudes:
    """Steps 1-3 for a unit-moment signal alone, under the real pattern of missing epochs."""
    history = ramp_in_window(ramp, config, series.step_days)
    return _run(
        series, config, origins, signal=np.outer(history, pattern(unit_displacement, config))
    )


def channel_scale(amplitudes: ChannelAmplitudes) -> FloatArray:
    """Robust spread of each channel's amplitude over the calibration origins.

    Measured on fitted ramp amplitudes and not on positions, so it already carries whatever
    temporal correlation the noise has at the timescale of the ramp.
    """
    out = np.full(amplitudes.amplitude.shape[1], np.inf)
    for c in range(out.size):
        values = amplitudes.amplitude[:, c]
        values = values[np.isfinite(values)]
        if values.size >= 2:
            spread = 1.4826 * float(np.median(np.abs(values - np.median(values))))
            if spread > 0.0:
                out[c] = spread
    if not np.any(np.isfinite(out)):
        msg = "no channel has a usable amplitude at any calibration origin"
        raise NothingToDetectError(msg)
    return out


def stack_weights(
    valid: BoolArray, scale: FloatArray, g: FloatArray, *, min_information: float
) -> FloatArray:
    """Per-origin linear weights turning channel amplitudes into a moment; NaN row if untestable.

    An origin at which too many informative stations are missing is not a non-detection. It is an
    origin at which the detector could not have been run, and it is excluded and counted.
    """
    information = np.where(np.isfinite(scale), g**2 / scale**2, 0.0)
    total = float(information.sum())
    if total <= 0.0:
        msg = "the predicted displacement is zero at every usable channel"
        raise NothingToDetectError(msg)
    available = valid @ information
    linear = np.where(np.isfinite(scale), g / scale**2, 0.0)
    testable = available >= min_information * total
    out = np.full(valid.shape, np.nan)
    out[testable] = valid[testable] * linear / available[testable, None]
    # A floor of zero would otherwise let an origin with no data divide by nothing.
    out[available <= 0.0] = np.nan
    return out


def apply_weights(weights: FloatArray, amplitude: FloatArray) -> FloatArray:
    """The stacked moment, NaN at untestable origins."""
    stacked = np.sum(weights * np.where(np.isfinite(amplitude), amplitude, 0.0), axis=1)
    return np.asarray(stacked, dtype=np.float64)


def _run(
    series: NetworkSeries,
    config: DetectorConfig,
    origins: IntArray,
    *,
    signal: FloatArray | None,
) -> ChannelAmplitudes:
    origins = np.asarray(origins, dtype=np.int64)
    first = origins - config.span_epochs
    if origins.size and (first.min() < 0 or (origins - config.lead_epochs).max() > series.n_epochs):
        msg = "an origin's window falls outside the series"
        raise ValueError(msg)
    columns = [_COMPONENTS[c] for c in config.components]
    data = series.positions_m[:, :, columns].reshape(series.n_epochs, -1)
    # Northings are millions of metres. The offset is fitted and removed in every window anyway;
    # taking out a constant first keeps the digits that carry the millimetres.
    data = data - np.array([_first_finite(data[:, c]) for c in range(data.shape[1])])
    n_components = len(columns)
    broken = np.concatenate(
        [np.zeros((1, len(series.station_ids)), dtype=np.int64), np.cumsum(series.breaks, axis=0)]
    )
    reference = _reference_mask(series, config)
    template = ramp_in_window(config.template, config, series.step_days)
    amplitude, norm2, variance = [], [], []
    for lo in range(0, origins.size, _CHUNK):
        start = first[lo : lo + _CHUNK]
        rows = start[:, None] + np.arange(config.window_epochs)[None, :]
        block = data[rows]
        unbroken = (broken[start + config.window_epochs] - broken[start]) == 0
        mask = np.isfinite(block) & np.repeat(unbroken, n_components, axis=1)[:, None, :]
        mask &= mask.mean(axis=1, keepdims=True) >= config.min_coverage
        values = np.where(mask, block if signal is None else signal[None, :, :], 0.0)
        a, b, v = _amplitude_block(values, mask, template, config, reference, n_components)
        amplitude.append(a)
        norm2.append(b)
        variance.append(v)
    if not amplitude:
        empty = np.empty((0, data.shape[1]))
        return ChannelAmplitudes(origins, empty, empty, empty)
    return ChannelAmplitudes(
        origins, np.concatenate(amplitude), np.concatenate(norm2), np.concatenate(variance)
    )


def _first_finite(column: FloatArray) -> float:
    finite = column[np.isfinite(column)]
    return float(finite[0]) if finite.size else 0.0


def _reference_mask(series: NetworkSeries, config: DetectorConfig) -> BoolArray | None:
    if config.common_mode is None:
        return None
    unknown = set(config.common_mode.reference_ids) - set(series.station_ids)
    if unknown:
        msg = f"common-mode reference stations not in the series: {sorted(unknown)}"
        raise ValueError(msg)
    return np.array([s in config.common_mode.reference_ids for s in series.station_ids])


def _amplitude_block(  # noqa: PLR0917 - one vectorised step, not an interface
    values: FloatArray,
    mask: BoolArray,
    template: FloatArray,
    config: DetectorConfig,
    reference: BoolArray | None,
    n_components: int,
) -> tuple[FloatArray, FloatArray, FloatArray]:
    """``(origins, window, channels)`` -> amplitude, squared template norm, residual variance."""
    if reference is not None and config.common_mode is not None:
        values = _project(values, mask, remove_trend=config.remove_trend)
        shape = (*values.shape[:2], -1, n_components)
        used = mask.reshape(shape) & reference[None, None, :, None]
        count = used.sum(axis=2, keepdims=True)
        enough = count >= config.common_mode.min_stations
        mean = np.where(used, values.reshape(shape), 0.0).sum(axis=2, keepdims=True)
        mean = mean / np.maximum(count, 1)
        mask = (mask.reshape(shape) & enough).reshape(mask.shape)
        values = np.where(mask, (values.reshape(shape) - mean).reshape(mask.shape), 0.0)
        mask = mask & (mask.mean(axis=1, keepdims=True) >= config.min_coverage)
    residual = _project(values, mask, remove_trend=config.remove_trend)
    shape_t = np.broadcast_to(template[None, :, None], values.shape)
    fitted = _project(np.where(mask, shape_t, 0.0), mask, remove_trend=config.remove_trend)
    norm2 = np.sum(fitted**2, axis=1)
    raw = np.sum(np.where(mask, shape_t, 0.0) ** 2, axis=1)
    # Below this the ramp is the offset and the trend, and its amplitude is not identifiable.
    usable = norm2 > 1e-6 * np.maximum(raw, 1e-300)
    safe = np.where(usable, norm2, 1.0)
    amplitude = np.where(usable, np.sum(fitted * residual, axis=1) / safe, np.nan)
    n = mask.sum(axis=1)
    freedom = np.maximum(n - (3 if config.remove_trend else 2), 1)
    left = residual - fitted * np.where(usable, amplitude, 0.0)[:, None, :]
    variance = np.where(usable, np.sum(left**2, axis=1) / freedom, np.nan)
    return amplitude, np.where(usable, norm2, np.nan), variance


def _project(values: FloatArray, mask: BoolArray, *, remove_trend: bool) -> FloatArray:
    """Remove the least-squares offset (and trend) using the unmasked epochs only."""
    n = np.maximum(mask.sum(axis=1, keepdims=True), 1)
    out = np.where(mask, values, 0.0)
    out = np.where(mask, out - out.sum(axis=1, keepdims=True) / n, 0.0)
    if not remove_trend:
        return out
    t = np.arange(values.shape[1], dtype=np.float64)[None, :, None]
    t_c = np.where(mask, t - np.sum(mask * t, axis=1, keepdims=True) / n, 0.0)
    t_norm = np.sum(t_c**2, axis=1, keepdims=True)
    slope = np.sum(out * t_c, axis=1, keepdims=True) / np.where(t_norm > 0.0, t_norm, 1.0)
    return np.asarray(out - slope * t_c, dtype=np.float64)


def check_identifiable(config: DetectorConfig, step_days: float) -> None:
    """Refuse a lead at which nothing has been released, or a ramp that is just a trend."""
    template = ramp_in_window(config.template, config, step_days)
    if not np.any(template > 0.0):
        msg = (
            f"the ramp starts {config.template.duration_days} days before the origin and the "
            f"window ends {config.lead_epochs * step_days} days before it: nothing has been "
            "released yet, so no moment is detectable at this lead"
        )
        raise NothingToDetectError(msg)
    mask = np.ones((1, template.size, 1), dtype=np.bool_)
    left = _project(template[None, :, None], mask, remove_trend=config.remove_trend)
    if float(np.sum(left**2)) < 1e-6 * float(np.sum(template**2)) or math.isclose(
        float(np.sum(left**2)), 0.0, abs_tol=1e-300
    ):
        msg = "the ramp fills the window and cannot be told from the offset and trend removed"
        raise NothingToDetectError(msg)
