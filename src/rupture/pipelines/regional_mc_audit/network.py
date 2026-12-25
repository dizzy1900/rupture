"""The two steps that fetch: the California catalogue, and ComCat counts below its query floor."""

from __future__ import annotations

import itertools
import math
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from rupture.adapters.catalogs.comcat import count_events
from rupture.adapters.storage.geoparquet import write_catalog
from rupture.domain import Region
from rupture.pipelines.build_catalog import build_catalog
from rupture.pipelines.regional_mc_audit.inputs import EPOCHS, PUBLISHED_END, REGIONS

# Built in pieces to bound memory; association between sources is local in time.
CALIFORNIA_WINDOWS = (
    "1976-01-01",
    "1981-01-01",
    "1985-01-01",
    "1990-01-01",
    "1995-01-01",
    "2002-01-01",
    "2011-01-01",
    "2022-01-01",
    PUBLISHED_END,
)


def _day(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=UTC)


def build_california(region: Region, raw: Path, out: Path) -> list[str]:
    """The published California build, one directory per window; finished windows are kept."""
    notes = []
    for lo, hi in itertools.pairwise(CALIFORNIA_WINDOWS):
        target = out / f"{lo}_{hi}"
        if (target / "events.parquet").exists():
            continue
        catalog = build_catalog(
            region,
            _day(lo),
            _day(hi),
            ["comcat", "isc", "gcmt"],
            raw_dir=raw,
            min_magnitude=REGIONS[region.id].query_floor,
            estimate_mc=False,
        )
        write_catalog(catalog, target)
        notes.append(f"{lo}..{hi}: {len(catalog.events)} events; {catalog.notes}")
    return notes


def comcat_counts(region: Region, raw: Path) -> list[dict[str, Any]]:
    """ComCat earthquakes per 0.1 bin in the region's box, from M 0.5: *below* the query floor."""
    out = []
    for lo, hi in itertools.pairwise(EPOCHS):
        counts = {
            f"{k / 10:.1f}": count_events(
                region,
                _day(lo),
                _day(hi),
                min_magnitude=round(k / 10 - 0.05, 2),
                max_magnitude=round(k / 10 + 0.0499, 4),
                event_type="earthquake",
                cache_dir=raw / "comcat-counts",
            )
            for k in range(5, 36)
        }
        mode = max(counts, key=lambda m: counts[m])
        slopes = {}
        for a in (1.5, 2.0, 2.5, 3.0):
            first = sum(counts[f"{a + i / 10:.1f}"] for i in range(3))
            second = sum(counts[f"{a + 0.3 + i / 10:.1f}"] for i in range(3))
            slope = math.log10(first / second) / 0.3
            se = math.sqrt(1 / first + 1 / second) / math.log(10) / 0.3
            slopes[f"{a:.1f}-{a + 0.5:.1f}"] = [round(slope, 3), round(se, 3)]
        out.append(
            {"from": lo, "to": hi, "mode": float(mode), "local_slope": slopes, "counts": counts}
        )
    return out
