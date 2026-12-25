"""Great-circle distance on a spherical Earth, shared by the layers that need a radius in km."""

from __future__ import annotations

import math

import numpy as np
import numpy.typing as npt

EARTH_RADIUS_KM = 6371.0088  # IUGG mean radius


def great_circle_km(
    lon0: float, lat0: float, lons: npt.ArrayLike, lats: npt.ArrayLike
) -> npt.NDArray[np.float64]:
    """Haversine distance in km from ``(lon0, lat0)`` to each ``(lon, lat)``, in degrees."""
    phi0 = math.radians(lat0)
    phi = np.radians(np.asarray(lats, dtype=np.float64))
    dphi = phi - phi0
    dlam = np.radians(np.asarray(lons, dtype=np.float64) - lon0)
    a = np.sin(dphi / 2.0) ** 2 + math.cos(phi0) * np.cos(phi) * np.sin(dlam / 2.0) ** 2
    out: npt.NDArray[np.float64] = 2.0 * EARTH_RADIUS_KM * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))
    return out
