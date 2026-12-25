"""SYNTHETIC noise with a known spectrum, for calibrating the harness and for nothing else.

A detector's false-positive rate can only be checked against the truth where the truth is known.
Everything this module returns is flagged ``synthetic=True``, and the flag follows it into
:class:`rupture.geodesy.detectability.Detectability`.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import numpy as np
from numpy.typing import NDArray
from scipy.signal import fftconvolve

from rupture.geodesy.series import NetworkSeries

FloatArray = NDArray[np.float64]


def synthetic_power_law_noise(
    n_epochs: int, n_channels: int, *, spectral_index: float, rng: np.random.Generator
) -> FloatArray:
    """Noise with power falling as frequency to ``spectral_index``, driven by unit white noise.

    0 is white, -1 flicker, -2 a random walk. Built by fractional integration: white noise passed
    through the binomial expansion of ``(1 - B) ** (spectral_index / 2)``, ``B`` the one-epoch
    delay, whose coefficients obey ``h[i] = h[i-1] * (i - 1 - spectral_index / 2) / i``. The
    filter starts at rest, so an index of -1 or below is not stationary; the first ``n_epochs``
    are generated and discarded.
    """
    total = 2 * n_epochs
    i = np.arange(1, total, dtype=np.float64)
    h = np.concatenate([[1.0], np.cumprod((i - 1.0 - spectral_index / 2.0) / i)])
    white = rng.standard_normal((total, n_channels))
    return np.asarray(fftconvolve(white, h[:, None], axes=0)[n_epochs:total], dtype=np.float64)


def synthetic_network(
    *,
    latitude_deg: FloatArray,
    longitude_deg: FloatArray,
    n_epochs: int,
    seed: int,
    white_m: float = 0.001,
    flicker_m: float = 0.0007,
    common_flicker_m: float = 0.0007,
    missing_fraction: float = 0.0,
    step: timedelta = timedelta(days=1),
) -> NetworkSeries:
    """A SYNTHETIC network: white and flicker noise per channel plus flicker shared by all."""
    rng = np.random.default_rng(seed)
    n = len(latitude_deg)
    own = flicker_m * synthetic_power_law_noise(n_epochs, 3 * n, spectral_index=-1.0, rng=rng)
    shared = common_flicker_m * synthetic_power_law_noise(n_epochs, 3, spectral_index=-1.0, rng=rng)
    x = own.reshape(n_epochs, n, 3) + shared[:, None, :]
    x = x + white_m * rng.standard_normal(x.shape)
    if missing_fraction > 0.0:
        x[rng.random((n_epochs, n)) < missing_fraction] = np.nan
    return NetworkSeries(
        station_ids=tuple(f"SYN{i:02d}" for i in range(n)),
        latitude_deg=np.asarray(latitude_deg, dtype=np.float64),
        longitude_deg=np.asarray(longitude_deg, dtype=np.float64),
        start=datetime(2000, 1, 1, tzinfo=UTC),
        step=step,
        positions_m=x,
        breaks=np.zeros((n_epochs, n), dtype=np.bool_),
        synthetic=True,
    )
