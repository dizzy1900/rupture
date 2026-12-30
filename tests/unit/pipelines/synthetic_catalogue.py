"""SYNTHETIC catalogues for the comparison runners: drawn from declared parameters, never observed.

The process and the network that misses events are those of :mod:`rupture.pipelines.synthetic_etas`.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import numpy as np

from rupture.domain import (
    Bounds,
    Catalog,
    Event,
    EventType,
    FitResult,
    MagnitudeRecord,
    MagnitudeType,
    Provenance,
    Region,
    snapshot_hash,
)
from rupture.domain.region import TectonicSetting
from rupture.pipelines import synthetic_etas as s

ORIGIN = datetime(2000, 1, 1, tzinfo=UTC)
PROVENANCE = Provenance(
    source="synthetic",
    retrieved_at=ORIGIN,
    licence="Apache-2.0",
    adapter_version="synthetic-etas-1",
    notes="SYNTHETIC: drawn from a declared ETAS process; not an observation",
)


def synthetic_region(region_id: str = "synthetic-square", target: float = 3.5) -> Region:
    return Region(
        id=region_id,
        name="SYNTHETIC square (not a place under study)",
        polygon=((s.WEST, s.SOUTH), (s.EAST, s.SOUTH), (s.EAST, s.NORTH), (s.WEST, s.NORTH)),
        depth_max_km=50.0,
        tectonic_setting=TectonicSetting.TRANSFORM,
        cell_size_deg=0.5,
        target_min_magnitude=target,
    )


def synthetic_event(
    i: int, day: float, magnitude: float, longitude: float, latitude: float
) -> Event:
    mw = round(magnitude, 1)
    return Event(
        id=f"synthetic-{i}",
        origin_time=ORIGIN + timedelta(days=day),
        latitude=latitude,
        longitude=longitude,
        depth_km=10.0,
        magnitude=MagnitudeRecord(value=mw, type=MagnitudeType.MWW, agency="synthetic"),
        mw=mw,
        mw_conversion="synthetic",
        event_type=EventType.EARTHQUAKE,
        source_catalog="synthetic",
        source_event_id=str(i),
        provenance=PROVENANCE,
    )


def synthetic_catalog(seed: int, days: float) -> Catalog:
    """The recorded part of one realisation: what a network that misses aftershocks would list."""
    drawn = s.simulate(np.random.default_rng(seed), days)
    events = drawn.where(s.record(drawn)[0])
    return Catalog(
        id=f"synthetic-{seed}",
        built_at=ORIGIN,
        builder_version="synthetic-etas-1",
        bounds=Bounds(
            min_longitude=s.WEST,
            max_longitude=s.EAST,
            min_latitude=s.SOUTH,
            max_latitude=s.NORTH,
            start_time=ORIGIN,
            end_time=ORIGIN + timedelta(days=days),
        ),
        events=tuple(
            synthetic_event(i, *(float(v[i]) for v in columns))
            for i in range(events.days.size)
            for columns in [(events.days, events.magnitudes, events.longitudes, events.latitudes)]
        ),
    )


def true_fit(model_id: str, model_version: str, region: Region, cutoff: datetime) -> FitResult:
    """The declared parameters as a fit, so that a test needs no inversion."""
    return FitResult(
        model_id=model_id,
        model_version=model_version,
        region_id=region.id,
        fit_cutoff=cutoff,
        training_start=ORIGIN,
        training_catalog_hash="synthetic",
        n_events=0,
        mc=s.MC,
        parameters=dict(s.TRUE_PARAMETERS),
        parameter_snapshot_hash=snapshot_hash(s.TRUE_PARAMETERS),
        diagnostics={
            "auxiliary_start": ORIGIN.isoformat(),
            "timewindow_start": (ORIGIN + timedelta(days=60)).isoformat(),
            "timewindow_end": cutoff.isoformat(),
            "training_max_origin_time": (cutoff - timedelta(days=1)).isoformat(),
            "delta_m": s.DELTA_M,
            "coppersmith_multiplier": 100.0,
        },
        converged=True,
        fitted_at=ORIGIN,
    )
