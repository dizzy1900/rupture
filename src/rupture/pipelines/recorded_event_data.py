"""The only door through which recorded-event scoring reads a real Californian catalogue.

Three things live here because each of them fails silently when it is left to the caller.

**The calendar cuts.** The EarthquakeNPP datasets hold largely the same Californian earthquakes, so
a split that protects one dataset's test period and not another's protects nothing. Two instants
therefore apply to *every* Californian dataset, whatever its own published splits say:

* :data:`CALENDAR_CUT`, 2007-01-01, the start of ComCat_25's test period. Nothing at or after it
  may be read before the registered test read.
* :data:`WORKFLOW_READ_END`, 1998-01-01, the start of ComCat_25's validation period. Nothing at or
  after it may be read by the present work, for fitting, checking, timing or plotting. Moving it is
  the decision to score validation. It needs its own ADR, not an argument passed by a caller.

:func:`load_before_cut` hands the cut to the parser, which drops a later row on its timestamp
before its magnitude or position is read. :func:`requires_cut` re-checks what an entry point was
actually given, so a catalogue obtained some other way is refused too.

**The magnitude policy.** The files publish no magnitude type, so the adapter leaves ``mw`` null
and the ETAS adapter, which filters on ``mw``, would fit an empty catalogue.
:func:`apply_magnitude_policy` is the explicit, recorded step ADR-0075 decision 4 asks for.

**The region records** of the benchmark polygons (:func:`benchmark_region`).
"""

from __future__ import annotations

import functools
import inspect
import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import numpy.typing as npt

from rupture.adapters.catalogs.earthquakenpp import (
    DATASETS,
    LOCAL_DIR,
    PINNED_COMMIT,
    EarthquakeNppSource,
)
from rupture.adapters.sources.regions import contains, region_polygon
from rupture.domain import Catalog, MagnitudePolicy, Region, TectonicSetting
from rupture.domain.recorded_events import SYNTHETIC_PREFIX, WORKFLOW_READ_END

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]

CALENDAR_CUT = datetime(2007, 1, 1, tzinfo=UTC)
"""Applies to every Californian dataset, as does ``WORKFLOW_READ_END``, which the scoring engine
shares. See the module docstring before touching either."""

FIT_START = datetime(1981, 1, 1, tzinfo=UTC)
FIT_END = datetime(1990, 1, 1, tzinfo=UTC)
"""The fold inside training (docs/FORECASTER_DESIGN.md section 8.1): choices are fitted on targets
in ``[FIT_START, FIT_END)`` and accepted or refused on ``[FIT_END, WORKFLOW_READ_END)``."""

CALIFORNIAN_DATASETS: frozenset[str] = frozenset(
    {
        "ComCat_25",
        "SCEDC_20",
        "SCEDC_25",
        "SCEDC_30",
        "WHITE_06",
        "SanJac_10",
        "SaltonSea_10",
    }
)

ASSUMED_MW_CONVERSION = "assumed-equivalent:type-unpublished;binned-half-up:0.1"


class CalendarCutError(RuntimeError):
    """A Californian event at or after a calendar cut was about to be used."""


class NoDataBeforeCutError(CalendarCutError):
    """The dataset begins after the cut, so it has nothing this work may read."""


# ------------------------------------------------------------------------------ regions
# Vertices are (longitude, latitude). They are the ``shape_coords`` the benchmark's own ETAS runs
# print in ``Experiments/ETAS/output_data_<dataset>/job_output.out`` at the pinned commit, with
# the closing vertex dropped and the package's (lat, lon) order swapped.
_CALIFORNIA: tuple[tuple[float, float], ...] = (
    (-125.7, 43.5),
    (-118.5, 43.5),
    (-118.5, 39.7),
    (-113.6, 36.1),
    (-112.6, 34.6),
    (-112.6, 34.3),
    (-113.1, 32.7),
    (-113.2, 31.8),
    (-114.5, 31.2),
    (-117.1, 31.0),
    (-117.4, 31.1),
    (-118.3, 31.5),
    (-118.8, 32.4),
    (-121.3, 33.3),
    (-122.0, 34.0),
    (-124.3, 37.5),
    (-125.9, 40.0),
    (-125.9, 40.5),
    (-125.7, 43.0),
)
_SOUTHERN_CALIFORNIA: tuple[tuple[float, float], ...] = (
    (-122.0, 32.0),
    (-114.0, 32.0),
    (-114.0, 37.0),
    (-122.0, 37.0),
)
UPSTREAM_AREA_KM2: dict[str, float] = {
    "ComCat": 959822.9591782562,
    "SCEDC": 406963.70523318584,
}
"""Region area each benchmark ETAS run logs for the polygon above; the tests reproduce both."""


def benchmark_region(dataset: str) -> Region:
    """The benchmark's polygon and magnitude cut as a :class:`Region`.

    ``mc`` is left null: 2.5 (or 2.0, 3.0) is a cut the benchmark *declares*, not a completeness
    anybody here estimated. Pass it to the ETAS adapter as ``mc=region.target_min_magnitude``.
    """
    spec = DATASETS.get(dataset)
    polygons = {"ComCat": _CALIFORNIA, "SCEDC": _SOUTHERN_CALIFORNIA}
    if spec is None or spec.file_key not in polygons:
        known = ", ".join(sorted(n for n, d in DATASETS.items() if d.file_key in polygons))
        msg = f"no region record for {dataset!r}; there is one for {known}"
        raise ValueError(msg)
    return Region(
        id=f"earthquakenpp-{dataset.lower().replace('_', '-')}",
        name=f"EarthquakeNPP {dataset}",
        polygon=polygons[spec.file_key],
        depth_min_km=0.0,
        # The files publish no depth, and an event without one is never filtered by depth. The
        # field is required; this value is wide enough to exclude no Californian earthquake.
        depth_max_km=700.0,
        tectonic_setting=TectonicSetting.TRANSFORM,
        target_min_magnitude=spec.mc,
        magnitude_bin_width=spec.delta_m,
        magnitude_policy=MagnitudePolicy.NETWORK_PREFERRED_AS_MW,
        description=(
            f"Polygon the EarthquakeNPP ETAS experiment uses for {dataset} at commit "
            f"{PINNED_COMMIT[:8]}, read from that run's log. Depths are not published. "
            "Not the RELM region 'california'."
        ),
        references=("Stockman, Lawson & Werner, arXiv:2410.08226v3", spec.url),
    )


# ------------------------------------------------------------------------------ magnitudes
def bin_magnitude(value: float, delta_m: float) -> float:
    """Half-up onto the grid, as ``etas.inversion`` and the benchmark's own cut do."""
    return round(math.floor(value / delta_m + 0.5 + 1e-9) * delta_m, 6)


def apply_magnitude_policy(catalog: Catalog, region: Region) -> Catalog:
    """Give every event an ``mw`` by assumption, and say on each event that it is one.

    The published magnitude is taken as moment magnitude (the California policy of ADR-0019) and
    put on the region's 0.1 grid, half up. Binning belongs to the policy because the benchmark
    cuts on the binned value: SCEDC_25 holds events recorded as 2.45 to 2.49 which
    ``Catalog.at_least(2.5)`` would drop from a raw value. ``event.magnitude`` keeps what was
    published. The strict policy is refused here, since it would leave every ``mw`` null and the
    ETAS adapter would then fit nothing without complaint.
    """
    if region.magnitude_policy is not MagnitudePolicy.NETWORK_PREFERRED_AS_MW:
        msg = (
            f"region {region.id!r} has magnitude policy {region.magnitude_policy.value!r}: the "
            "benchmark publishes no magnitude type, so no event would keep a magnitude"
        )
        raise ValueError(msg)
    converted = [e.id for e in catalog.events if e.mw is not None]
    if converted:
        msg = f"{len(converted)} event(s) already carry mw, first {converted[0]!r}; apply once"
        raise ValueError(msg)
    events = tuple(
        e.model_copy(
            update={
                "mw": bin_magnitude(e.magnitude.value, region.magnitude_bin_width),
                "mw_conversion": ASSUMED_MW_CONVERSION,
            }
        )
        for e in catalog.events
    )
    return catalog.model_copy(
        update={
            "events": events,
            "id": f"{catalog.id}/mw-assumed",
            "notes": (
                f"{catalog.notes or ''}; mw ASSUMED equal to the published magnitude, whose type "
                "is unpublished, binned half up to 0.1"
            ),
        }
    )


# ------------------------------------------------------------------------------ the guard
@dataclass(frozen=True, slots=True)
class RecordedRows:
    """A catalogue as arrays, in time order, that still knows when its rows happened.

    ``days`` run from ``origin`` and come from integer nanoseconds, because the curve takes the
    logarithm of elapsed times down to seconds. A SYNTHETIC catalogue has no calendar; its
    ``dataset`` must start with that word and its ``origin`` is null. That label is trusted: real
    rows given a SYNTHETIC name would pass the guard, so nothing but a simulator may set it.
    """

    dataset: str
    origin: datetime | None
    days: FloatArray
    longitudes: FloatArray
    latitudes: FloatArray
    magnitudes: FloatArray
    bin_index: IntArray

    def __post_init__(self) -> None:
        if (self.origin is None) != self.dataset.startswith(SYNTHETIC_PREFIX):
            msg = f"{self.dataset!r}: a real catalogue needs an origin and a SYNTHETIC one has none"
            raise ValueError(msg)
        sizes = {
            a.size
            for a in (
                self.days,
                self.longitudes,
                self.latitudes,
                self.magnitudes,
                self.bin_index,
            )
        }
        if len(sizes) != 1:
            msg = f"columns differ in length: {sorted(sizes)}"
            raise ValueError(msg)
        if self.days.size and (
            not np.all(np.isfinite(self.days)) or np.any(np.diff(self.days) < 0)
        ):
            msg = "days must be finite and in time order"
            raise ValueError(msg)

    def __len__(self) -> int:
        return int(self.days.size)

    def day_of(self, instant: datetime) -> float:
        """``instant`` on this catalogue's day axis."""
        if self.origin is None:
            msg = "a SYNTHETIC catalogue has no calendar"
            raise ValueError(msg)
        return _days_between(self.origin, instant)


def _days_between(origin: datetime, instant: datetime) -> float:
    ns = _ns(instant) - _ns(origin)
    return ns / 86_400e9


def _ns(instant: datetime) -> int:
    if instant.tzinfo is None:
        msg = f"naive timestamp {instant!r}"
        raise ValueError(msg)
    delta = instant - datetime(1970, 1, 1, tzinfo=UTC)
    return (delta.days * 86_400 + delta.seconds) * 1_000_000_000 + delta.microseconds * 1000


def _check_limit(before: datetime) -> None:
    if before > CALENDAR_CUT:
        msg = f"asked for data before {before.isoformat()}, past the calendar cut {CALENDAR_CUT}"
        raise CalendarCutError(msg)
    if before > WORKFLOW_READ_END:
        msg = (
            f"asked for data before {before.isoformat()}: reading past {WORKFLOW_READ_END} is the "
            "decision to use the validation period, which needs its own ADR"
        )
        raise CalendarCutError(msg)


def _latest(data: object) -> datetime | None:
    """The latest instant in ``data``; ``None`` for nothing to check (empty, or SYNTHETIC)."""
    if isinstance(data, Catalog):
        return data.max_origin_time()
    if isinstance(data, RecordedRows):
        if data.origin is None or len(data) == 0:
            return None
        return data.origin + timedelta(microseconds=round(float(data.days[-1]) * 86_400e6))
    if isinstance(data, datetime):
        return data
    if isinstance(data, Iterable) and not isinstance(data, str | bytes | np.ndarray):
        items = list(data)
        if all(isinstance(t, datetime) for t in items):
            return max(items, default=None)
    msg = f"cannot tell when {type(data).__name__} happened; pass a Catalog, RecordedRows or times"
    raise TypeError(msg)


def assert_before_cut(data: object, *, what: str, before: datetime = WORKFLOW_READ_END) -> None:
    """Raise :class:`CalendarCutError` if anything in ``data`` is at or after ``before``."""
    _check_limit(before)
    latest = _latest(data)
    if latest is not None and latest >= before:
        msg = f"{what}: holds an event at {latest.isoformat()}, at or after {before.isoformat()}"
        raise CalendarCutError(msg)


def requires_cut[**P, R](function: Callable[P, R]) -> Callable[P, R]:
    """Refuse a call whose catalogue arguments reach :data:`WORKFLOW_READ_END`.

    Every fit, curve check, gate, timing run and plot carries this. A call holding no
    :class:`Catalog` or :class:`RecordedRows` at all is an error too, because then the decorator
    has checked nothing.
    """
    signature = inspect.signature(function)

    @functools.wraps(function)
    def guarded(*args: P.args, **kwargs: P.kwargs) -> R:
        bound = signature.bind(*args, **kwargs)
        data = [v for v in bound.arguments.values() if isinstance(v, Catalog | RecordedRows)]
        if not data:
            msg = f"{function.__qualname__}: no catalogue among the arguments, nothing was checked"
            raise TypeError(msg)
        for item in data:
            assert_before_cut(item, what=function.__qualname__)
        return function(*args, **kwargs)

    guarded.__requires_cut__ = True  # type: ignore[attr-defined]
    return guarded


# ------------------------------------------------------------------------------ loading
def load_before_cut(
    dataset: str,
    *,
    before: datetime = WORKFLOW_READ_END,
    local_root: Path = LOCAL_DIR,
    offline_fixtures: Path | None = None,
) -> Catalog:
    """One Californian dataset, strictly before ``before``, inside its polygon, with ``mw`` set.

    Reads the file ``rupture catalog fetch-earthquakenpp`` put under ``local_root`` (relative to the
    repository root) and never the network: a missing file is an error that names that command.
    Raises for an unknown dataset, a simulated or non-Californian one, one whose file starts
    after the cut, and any ``before`` past :data:`WORKFLOW_READ_END`.
    """
    _check_limit(before)
    if dataset not in CALIFORNIAN_DATASETS:
        msg = f"{dataset!r} is not one of {', '.join(sorted(CALIFORNIAN_DATASETS))}"
        raise ValueError(msg)
    spec = DATASETS[dataset]
    if spec.auxiliary_start >= CALENDAR_CUT:
        msg = f"{dataset} begins {spec.auxiliary_start.date()}, after the calendar cut"
        raise NoDataBeforeCutError(msg)
    region = benchmark_region(dataset)
    source = EarthquakeNppSource(dataset, local_root=local_root, offline_fixtures=offline_fixtures)
    boxed = source.fetch(region, spec.auxiliary_start, before)
    polygon = region_polygon(region)
    events = tuple(e for e in boxed.events if contains(polygon, e.longitude, e.latitude))
    catalog = apply_magnitude_policy(boxed.model_copy(update={"events": events}), region)
    assert_before_cut(catalog, what=f"load {dataset}", before=before)
    return catalog


def to_rows(catalog: Catalog, region: Region, dataset: str, origin: datetime) -> RecordedRows:
    """Arrays for the numerical code. Every event needs ``mw`` on or above the region's cut."""
    events = sorted(catalog.events, key=lambda e: (e.origin_time, e.id))
    mw = np.asarray([math.nan if e.mw is None else e.mw for e in events], dtype=np.float64)
    if np.any(np.isnan(mw)) or np.any(mw < region.target_min_magnitude - 1e-9):
        msg = "events without mw, or below the region's cut; apply the magnitude policy and filter"
        raise ValueError(msg)
    start = _ns(origin)
    ns = np.asarray([_ns(e.origin_time) - start for e in events], dtype=np.int64)
    return RecordedRows(
        dataset=dataset,
        origin=origin,
        days=ns / 86_400e9,
        longitudes=np.asarray([e.longitude for e in events], dtype=np.float64),
        latitudes=np.asarray([e.latitude for e in events], dtype=np.float64),
        magnitudes=mw,
        bin_index=np.rint((mw - region.target_min_magnitude) / region.magnitude_bin_width).astype(
            np.int64
        ),
    )
