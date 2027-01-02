"""Whole rehearsal ledgers on SYNTHETIC earthquakes, forecasts and token times.

No real earthquake is read here. A term is registered, issued, scored and given its proofs of time
exactly as an operator's would be; the forecasts are functions that the test supplies, as a
registered container could hold any code.
"""

from __future__ import annotations

import json
import math
import random
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime, timedelta
from itertools import pairwise
from pathlib import Path
from types import SimpleNamespace

from rupture.adapters.forecasting.grid import build_lattice
from rupture.domain import ForecastGrid, MagnitudePolicy, Region, TectonicSetting
from rupture.prospective import verifier as v
from rupture.prospective.ledger import Claim, Ledger, RegionPlan
from rupture.prospective.snapshot import Snapshot, whole_cells_url

from .conftest import T0, live_plan

BOX = "synthetic-box"
NOTHING = b'{"features":[],"type":"FeatureCollection"}'
Counts = Callable[[int, int, Sequence[float]], list[list[float]]]  # slot, cells, edges -> counts


def box(*, width: float = 0.1, dh: float = 0.1, floor: float = 4.6) -> Region:
    """Half a degree square."""
    return Region(
        id=BOX,
        name="SYNTHETIC box",
        polygon=((30.0, 38.0), (30.5, 38.0), (30.5, 38.5), (30.0, 38.5)),
        cell_size_deg=dh,
        depth_max_km=30.0,
        tectonic_setting=TectonicSetting.TRANSFORM,
        target_min_magnitude=floor,
        magnitude_bin_width=width,
        magnitude_policy=MagnitudePolicy.STRICT,
    )


def quake(k: int, t: datetime, place: tuple[float, float], mag: float, scale: str) -> dict:
    """One invented ComCat feature."""
    return {
        "type": "Feature",
        "id": f"synthetic{k}",
        "properties": {
            "mag": mag, "magType": scale, "time": int(t.timestamp() * 1000),
            "type": "earthquake", "status": "reviewed",
        },
        "geometry": {"type": "Point", "coordinates": [*place, 10.0]},
    }  # fmt: skip


def reported_as_mb(rng: random.Random, floor: float) -> float:
    """A true Mw from Gutenberg-Richter with b = 1, as a network that gives mb to 0.1 reports it."""
    while True:
        mw = floor - 0.2 + rng.expovariate(math.log(10))
        mb = round((mw - 1.03) / 0.85, 1)
        if mb <= 6.2 and v.moment_magnitude(mb, "mb", "strict") >= floor:
            return mb


def richter(edges: Sequence[float], b: float = 1.0) -> list[float]:
    """The exact share of each bin, the last one open, under Gutenberg-Richter."""
    above = [10 ** (-b * (m - edges[0])) for m in edges] + [0.0]
    return [lo - hi for lo, hi in pairwise(above)]


class Rehearsal(Ledger):
    """A ledger whose registered container holds the given forecasts."""

    def __init__(self, root: Path, region: Region, forecasts: Mapping[str, Counts]) -> None:
        super().__init__(root)
        self.region, self.forecasts = region, forecasts

    def forecasters(self, cohort=None):
        def one(name: str, counts: Counts):
            def issue(_history, times) -> ForecastGrid:
                edges, cells = self.region.magnitude_bin_edges(), build_lattice(self.region).origins
                k = round((times.start - T0) / (times.end - times.start))
                rows = counts(k, len(cells), edges)
                return ForecastGrid(
                    id=f"{name}-{k}", region_id=self.region.id, model_id=name, model_version="1",
                    parameter_snapshot_hash="0" * 64, fit_cutoff=times.start,
                    training_catalog_hash="0" * 64, issue_time=times.start,
                    horizon=times.end - times.start, cell_size_deg=self.region.cell_size_deg,
                    cell_origins=cells, magnitude_bin_edges=edges,
                    magnitude_bin_width=self.region.magnitude_bin_width,
                    expected_counts=tuple(map(tuple, rows)), created_at=times.start,
                )  # fmt: skip

            return issue

        return {(self.region.id, m): one(m, f) for m, f in self.forecasts.items()}


def term(
    root: Path,
    region: Region,
    forecasts: Mapping[str, Counts],
    quakes: Sequence[dict],
    *,
    n_units: int,
    n_slots: int = 36,
    controls: Sequence[str] = (),
    **changes,
) -> SimpleNamespace:
    """A prospective-mode term, on schedule. The first forecast is the challenger, the second the
    reference. Returns the ledger's place, its token times and an observer's full listing."""
    led = Rehearsal(root, region, forecasts)
    hour, start = timedelta(hours=1), T0 - timedelta(days=60)
    first, second = list(forecasts)[:2]
    registered = live_plan(
        NOTHING,
        regions=[RegionPlan(region, start, Snapshot(NOTHING, start, "SYNTHETIC"), start, 3.0)],
        models={m: {"type": "synthetic", "regions": {region.id: {}}} for m in forecasts}
        | changes.pop("models", {}),
        claims=[Claim("claim", first, second, (region.id,), n_units, tuple(controls))],
        n_slots=n_slots,
        **changes,
    )
    sealed = {led.register(registered, T0 - 20 * 24 * hour).digest: T0 - 20 * 24 * hour}
    slots = v.calendar(led.registration())
    todo = [(s.start - 5 * hour, 0, s) for s in slots]
    todo += [(s.end + 90 * 24 * hour + hour, 1, s) for s in slots]
    for at, scoring, s in sorted(todo, key=lambda x: x[:2]):
        if scoring:
            lo, hi = s.start.timestamp() * 1000, s.end.timestamp() * 1000
            rows = [q for q in quakes if lo <= q["properties"]["time"] < hi]
            raw = json.dumps({"type": "FeatureCollection", "features": rows}).encode()
            url = whole_cells_url(region, s.start, s.end, 3.0)
            e = led.score(s.index, {region.id: Snapshot(raw, at, url)}, at)
        else:
            e = led.issue({region.id: Snapshot(NOTHING, at, "SYNTHETIC")}, at)
        sealed[e.digest] = at + timedelta(minutes=10)
    log = [(d, t + timedelta(minutes=10)) for d, t in sealed.items()]
    return SimpleNamespace(root=root, sealed=sealed, log=log, ledger=led)
