"""Test-only loader: the committed Nepal and Türkiye slices (1976-2021) as domain catalogues."""

from __future__ import annotations

import csv
import json
from functools import cache
from pathlib import Path

from rupture.domain import Catalog, Event, MagnitudeRecord, MagnitudeType, Provenance, Region
from rupture.pipelines.io import load_region

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
PUBLISHED_MC = {"nepal-himalaya": 4.4, "turkiye-eaf": 4.3}


@cache
def load(region_id: str) -> tuple[Catalog, Region]:
    record = json.loads((HERE / "provenance.json").read_text(encoding="utf-8"))
    path = HERE / f"{region_id}-1976-2021.csv"
    provenance = Provenance(
        source=record["source"],
        source_url=None,
        retrieved_at=record["retrieved_at"],
        sha256=record["files"][path.name]["sha256"],
        licence=record["licence"],
        adapter_version=record["adapter_version"],
    )
    with path.open(encoding="utf-8", newline="") as handle:
        events = tuple(
            Event(
                id=row["id"],
                origin_time=row["origin_time"],
                latitude=float(row["latitude"]),
                longitude=float(row["longitude"]),
                depth_km=float(row["depth_km"]) if row["depth_km"] else None,
                # the slice keeps the homogenised Mw only, so that is all it can report
                magnitude=MagnitudeRecord(value=float(row["mw"]), type=MagnitudeType.MW),
                mw=float(row["mw"]),
                mw_conversion=row["mw_conversion"],
                event_type=row["event_type"],
                source_catalog=row["source_catalog"],
                source_event_id=row["id"],
                provenance=provenance,
            )
            for row in csv.DictReader(handle)
        )
    catalog = Catalog(
        id=f"fixture/{region_id}",
        region_id=region_id,
        events=events,
        built_at=record["files"][path.name]["catalogue_built_at"],
        builder_version=record["adapter_version"],
    )
    return catalog, load_region(REPO / "data" / "regions" / region_id)
