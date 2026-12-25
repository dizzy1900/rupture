"""Pure parser for NGL five-minute positions: one ``<SITE>.<YEAR>.kenv.zip`` per station-year.

The archive holds one gzipped ``.kenv`` text file per day; the columns are documented at
https://geodesy.unr.edu/gps_timeseries/readmes/README_kenv.txt (read 2026-12-24). Positions are
returned as arrays rather than :class:`~rupture.domain.observation.GnssPosition` records because a
station-year is about 105,000 epochs.

Two things a reader of these numbers needs to know. Epochs are **GPS seconds**, not UTC: the
offset was 18 s in 2018, it is far below the five-minute step, and it is left in rather than
silently removed. And NGL estimates each day separately, so there can be a small jump at every
day boundary; that jump is in the noise this parser hands on, not removed by it.

Licence: :data:`rupture.adapters.observations.ngl.LICENCE`.
"""

from __future__ import annotations

import gzip
import io
import zipfile
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import numpy as np
from numpy.typing import NDArray

KENV_YEAR_TEMPLATE = (
    "https://geodesy.unr.edu/gps_timeseries/IGS20/kenv/{site}/{site}.{year}.kenv.zip"
)

GPS_J2000 = datetime(2000, 1, 1, 12, tzinfo=UTC)
"""Zero of ``sec-J2000``, labelled UTC although the count is in GPS time (see the module note)."""

MAX_DAY_BYTES = 5_000_000
"""A real day is about 40 kB. Anything claiming to be 100 times larger is not a kenv file."""

_NEEDED = (
    "site",
    "sec-J2000",
    "___e-ref(m)",
    "___n-ref(m)",
    "___v-ref(m)",
    "sig_e(m)",
    "sig_n(m)",
    "sig_v(m)",
)


@dataclass(frozen=True, slots=True)
class KenvSeries:
    """Five-minute positions in metres relative to NGL's reference position, east/north/up."""

    station_id: str
    gps_seconds: NDArray[np.int64]
    enu_m: NDArray[np.float64]
    sigma_m: NDArray[np.float64]

    def times(self) -> list[datetime]:
        return [GPS_J2000 + timedelta(seconds=int(s)) for s in self.gps_seconds]


def parse_kenv_day(text: str) -> KenvSeries:
    """One day. Raises on a missing column or a malformed row; never fills one in."""
    lines = text.splitlines()
    if not lines:
        msg = "kenv payload is empty"
        raise ValueError(msg)
    header = lines[0].split()
    missing = [c for c in _NEEDED if c not in header]
    if missing:
        msg = f"kenv header missing columns {missing}: {lines[0][:160]}"
        raise ValueError(msg)
    at = [header.index(c) for c in _NEEDED]
    rows = [line.split() for line in lines[1:] if line.strip()]
    if any(len(r) != len(header) for r in rows):
        msg = f"kenv row width differs from its {len(header)}-column header"
        raise ValueError(msg)
    sites = {r[at[0]] for r in rows}
    if len(sites) != 1:
        msg = f"expected one station in a kenv file, found {sorted(sites)}"
        raise ValueError(msg)
    values = np.array([[float(r[i]) for i in at[2:]] for r in rows], dtype=np.float64)
    if not np.all(np.isfinite(values)):
        msg = "kenv positions and sigmas must be finite"
        raise ValueError(msg)
    return KenvSeries(
        station_id=sites.pop(),
        gps_seconds=np.array([int(float(r[at[1]])) for r in rows], dtype=np.int64),
        enu_m=values[:, :3],
        sigma_m=values[:, 3:],
    )


def parse_kenv_year(payload: bytes) -> KenvSeries:
    """All the days of one station-year archive, in time order."""
    days: list[KenvSeries] = []
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        for name in sorted(archive.namelist()):
            if not name.endswith(".kenv.gz"):
                msg = f"unexpected member {name!r} in a kenv archive"
                raise ValueError(msg)
            with gzip.open(io.BytesIO(archive.read(name))) as handle:
                raw = handle.read(MAX_DAY_BYTES + 1)
            if len(raw) > MAX_DAY_BYTES:
                msg = f"{name} expands beyond {MAX_DAY_BYTES} bytes"
                raise ValueError(msg)
            days.append(parse_kenv_day(raw.decode("ascii")))
    if not days:
        msg = "kenv archive is empty"
        raise ValueError(msg)
    if len({d.station_id for d in days}) != 1:
        msg = "kenv archive mixes stations"
        raise ValueError(msg)
    seconds = np.concatenate([d.gps_seconds for d in days])
    order = np.argsort(seconds, kind="stable")
    seconds = seconds[order]
    if np.any(np.diff(seconds) <= 0):
        msg = f"{days[0].station_id} has repeated kenv epochs"
        raise ValueError(msg)
    return KenvSeries(
        station_id=days[0].station_id,
        gps_seconds=seconds,
        enu_m=np.concatenate([d.enu_m for d in days])[order],
        sigma_m=np.concatenate([d.sigma_m for d in days])[order],
    )
