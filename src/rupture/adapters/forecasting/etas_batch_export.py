"""Simulated catalogues in the two forms pyCSEP's ``CatalogForecast`` reads (ADR-0083, proposed).

**In memory**: :func:`csep_catalogs` yields one ``CSEPCatalog`` per simulated catalogue, empty ones
included. **On disk**: :func:`write_csep_ascii` writes the ``csep-ascii`` layout.

An empty catalogue has no row in that layout, and pyCSEP infers one only from a gap *before* a
later row. Trailing empty catalogues would therefore vanish, and every probability estimated from
the file would be divided by too small a number. The writer closes the file with an event-less
marker row for the last catalogue, which the reader understands.

Depth is not simulated and is written as unknown. Times are floored to pyCSEP's millisecond, which
cannot move an event out of the window. Coordinates and magnitudes are written with the digits that
restore the same float64, because rounding a magnitude can lift it over a bin edge and never lowers
it below one.

Everything written here is SYNTHETIC. Nothing here contacts CSEP or any other service.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from datetime import UTC
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from rupture.adapters.forecasting.etas_batch import (
    CensoredCatalogError,
    EventTable,
    SimulationResult,
)

HEADER = "lon,lat,M,time_string,depth,catalog_id,event_id\n"


def _table(result: SimulationResult, allow_censored: bool) -> EventTable:
    if result.table is None:
        msg = "the simulation kept no events; run it with keep_events=True"
        raise ValueError(msg)
    if result.n_censored and not allow_censored:
        msg = (
            f"{result.n_censored} catalogue(s) were cut short by the event cap; exporting them "
            "would present incomplete catalogues as complete ones"
        )
        raise CensoredCatalogError(msg)
    return result.table


def _epoch_ms(result: SimulationResult, table: EventTable) -> npt.NDArray[np.int64]:
    start = result.problem.issue_time.astimezone(UTC).replace(tzinfo=None)
    issue = int(np.datetime64(start, "us").astype(np.int64))
    micro = issue + np.floor(table.time_days * 86_400e6).astype(np.int64)
    # An issue time that is not on a whole millisecond must not be floored past.
    return np.asarray(np.maximum(micro // 1000, -(-issue // 1000)), dtype=np.int64)


def csep_catalogs(
    results: Iterable[SimulationResult], *, region: Any = None, allow_censored: bool = False
) -> Iterator[Any]:
    """Yield a ``csep.core.catalogs.CSEPCatalog`` for every simulated catalogue, in order.

    Pass the generator to ``CatalogForecast(catalogs=..., n_cat=...)``. ``results`` may be
    ``iter_batches(...)``, so a large run need not be held in memory.
    """
    from csep.core.catalogs import CSEPCatalog  # noqa: PLC0415 - heavy, and only needed here

    for result in results:
        table = _table(result, allow_censored)
        rows = np.zeros(len(table), dtype=CSEPCatalog.dtype)
        rows["id"] = np.char.mod("%016x", table.event_id).astype("S16")
        rows["origin_time"] = _epoch_ms(result, table)
        rows["latitude"], rows["longitude"] = table.latitude, table.longitude
        rows["depth"] = np.nan
        rows["magnitude"] = table.magnitude
        ids = result.catalog_ids
        ends = np.searchsorted(table.catalog, ids, side="right")
        starts = np.searchsorted(table.catalog, ids, side="left")
        for number, lo, hi in zip(ids.tolist(), starts.tolist(), ends.tolist(), strict=True):
            yield CSEPCatalog(
                data=rows[lo:hi], catalog_id=number, region=region, compute_stats=False
            )


def write_csep_ascii(
    results: Iterable[SimulationResult], path: Path, *, allow_censored: bool = False
) -> int:
    """Write every catalogue to one ``csep-ascii`` file and return how many it holds.

    The run must start at catalogue 0, because pyCSEP reads any gap at the start as empty
    catalogues.
    """
    path = Path(path)
    expected = 0
    last_written = -1
    with path.open("w", newline="", encoding="ascii") as out:
        out.write(HEADER)
        for result in results:
            if result.first_catalog != expected:
                msg = f"catalogues must be consecutive from 0; got {result.first_catalog}"
                raise ValueError(msg)
            expected += result.n_catalogs
            table = _table(result, allow_censored)
            times = _epoch_ms(result, table).astype("datetime64[ms]").astype(str)
            out.writelines(
                f"{lon!r},{lat!r},{mag!r},{when}000,,{number},{event:016x}\n"
                for lon, lat, mag, when, number, event in zip(
                    table.longitude.tolist(),
                    table.latitude.tolist(),
                    table.magnitude.tolist(),
                    times.tolist(),
                    table.catalog.tolist(),
                    table.event_id.tolist(),
                    strict=True,
                )
            )
            if len(table):
                last_written = int(table.catalog[-1])
        if expected and last_written != expected - 1:
            out.write(f",,,,,{expected - 1},\n")
    return expected
