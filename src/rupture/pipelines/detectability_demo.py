"""DEMONSTRATION of the geodetic detectability harness on real noise, for one invented fault.

    python -m rupture.pipelines.detectability_demo --cache DIR --out FILE [--arm daily|five-minute]

The noise is real: Nevada Geodetic Laboratory positions from the Wasatch Front, Utah, over years
without a nearby earthquake large enough to appear in NGL's step table. The fault is not: it is a
hypothetical normal-faulting patch placed among the stations so that some are near and some are
far. It is not a model of the Wasatch fault, no slip event is claimed to have happened, and no
earthquake is examined. The output says what this detector, with these stations and this patch,
would have needed. It is not a statement about any other network or any published precursor.

Raw files are fetched into ``--cache`` with provenance and are not committed.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np

from rupture.adapters._http import FetchError, RawPayload, fetch_bytes
from rupture.adapters.observations.ngl import CITATION, parse_tenv3
from rupture.adapters.observations.ngl_kenv import GPS_J2000, parse_kenv_year
from rupture.domain import Provenance
from rupture.geodesy.detectability import Detectability, Span, measure_detectability
from rupture.geodesy.detector import CommonMode, DetectorConfig
from rupture.geodesy.okada import RectangularFault, local_east_north_km, moment_magnitude
from rupture.geodesy.ramp import Ramp, RampShape
from rupture.geodesy.series import NetworkSeries, network_from_positions

DEMO_VERSION = "1.1.0"
LABEL = (
    "DEMONSTRATION of the harness: real NGL noise, one hypothetical fault patch, injected slip. "
    "Not a claim about any earthquake, any real fault, or any published precursor."
)
LICENCE = (
    "CC-BY-4.0: https://geodesy.unr.edu/Disclaimer.php applies the data products policy at "
    "https://nbmg.unr.edu/Copyright.html, which grants it (both read 2026-12-24)"
)
BASE = "https://geodesy.unr.edu"
DAILY_URL = BASE + "/gps_timeseries/IGS20/tenv3/IGS20/{site}.tenv3"
KENV_URL = BASE + "/gps_timeseries/IGS20/kenv/{site}/{site}.{year}.kenv.zip"
STEPS_URL = BASE + "/NGLStationPages/steps.txt"

# Station -> DOIs of the original observations, from the NGL station pages (read 2026-12-24).
# ZLC1's page lists none.
STATIONS: dict[str, tuple[str, ...]] = {
    "P117": ("10.7283/T57P8WCM",),
    "P116": ("10.7283/T5028PHJ",),
    "P088": ("10.7283/T5NG4NKJ",),
    "RBUT": ("10.7283/T5222S1V",),
    "COON": ("10.7283/T56D5RB9", "10.7283/T5B56H21", "10.7283/T5FX77S1"),
    "ZLC1": (),
    "P118": ("10.7283/T59W0CFZ",),
    "P114": ("10.7283/T5TB14VZ",),
    "P115": ("10.7283/T5QR4V34",),
    "ALUT": ("10.7283/T5319T5P",),
    "LMUT": ("10.7283/T50G3HFT", "10.7283/T5474843", "10.7283/T58050WV"),
    "NAIU": ("10.7283/T5SJ1HWQ",),
    "P016": ("10.7283/T5NV9G67",),
    "P057": ("10.7283/T5JH3J4H",),
    "P101": ("10.7283/T5JD4TQS",),
    "P108": ("10.7283/T5JM27K8",),
    "P110": ("10.7283/T5930R33",),
    "P122": ("10.7283/T5125QNX",),
}
FIVE_MINUTE_STATIONS = (
    "P117", "P116", "P088", "RBUT", "COON", "ZLC1", "P118", "P114", "P115", "P016", "P108", "P122",
)  # fmt: skip

FAULT_ORIGIN = (40.60, -111.95)
FAULT = RectangularFault(
    east_km=0.0,
    north_km=0.0,
    centre_depth_km=10.0,
    strike_deg=180.0,
    dip_deg=50.0,
    rake_deg=-90.0,
    length_km=30.0,
    width_km=15.0,
)
"""Hypothetical. 30 x 15 km, dipping 50 degrees west, centre at 10 km, upper edge at 4.3 km."""

FAR_FIELD_KM = 60.0
NEAREST = 5
DECLARED_FPR = 0.05
MOMENT_GRID_MW = tuple(float(m) for m in np.arange(4.5, 7.51, 0.25))


@dataclass(frozen=True, slots=True)
class Arm:
    """One sampling rate with its spans.

    These settings are not a pre-registration: this file and its evidence were first committed
    together, so the history cannot show which came first. One of them did change. The five-minute
    stride was 6 epochs and became 36 to cut compute, after a run had been stopped.
    """

    name: str
    window_epochs: int
    stride: int
    max_horizontal_sigma_m: float
    ramps: tuple[tuple[float, tuple[float, ...]], ...]
    """``(ramp duration in days, lead times in days)``."""
    station_counts: tuple[int, ...]
    """Sizes of the nearest-first networks run at zero lead and the first ramp."""


DAILY = Arm(
    name="daily",
    window_epochs=90,
    stride=1,
    max_horizontal_sigma_m=0.005,
    ramps=((10.0, (0.0, 1.0, 3.0, 5.0, 7.0)), (30.0, (0.0, 3.0, 7.0, 14.0, 21.0))),
    station_counts=(1, 2, 3, 5, 8, 12, 18),
)
FIVE_MINUTE = Arm(
    name="five-minute",
    window_epochs=576,
    stride=36,
    max_horizontal_sigma_m=0.05,
    ramps=(
        (6.0 / 24.0, (0.0, 1.0 / 24.0, 2.0 / 24.0, 4.0 / 24.0)),
        (24.0 / 24.0, (0.0, 3.0 / 24.0, 6.0 / 24.0, 12.0 / 24.0)),
    ),
    station_counts=(1, 2, 3, 5, 8, 12),
)
DAILY_START, DAILY_SPLIT, DAILY_END = (datetime(y, 1, 1, tzinfo=UTC) for y in (2008, 2014, 2020))
FIVE_MINUTE_YEAR = 2018


def _fetch(url: str, cache: Path) -> RawPayload:
    payload = fetch_bytes(url, cache_dir=cache, ok_statuses=frozenset({200}))
    if not payload.content:
        msg = f"GET {url} returned no bytes"
        raise FetchError(msg)
    return payload


def _source(payload: RawPayload, site: str | None = None) -> dict[str, Any]:
    out: dict[str, Any] = {
        "source_url": payload.url,
        "retrieved_at": payload.retrieved_at.isoformat(),
        "sha256": payload.sha256,
        "size": len(payload.content),
    }
    if site is not None:
        out |= {"station": site, "original_data_doi": list(STATIONS[site])}
    return out


def parse_steps(text: str, sites: set[str]) -> dict[str, list[datetime]]:
    """Every potential step NGL lists for these stations, equipment and earthquake alike."""
    out: dict[str, list[datetime]] = {s: [] for s in sites}
    for line in text.splitlines():
        cols = line.split()
        if len(cols) >= 3 and cols[0] in sites:
            out[cols[0]].append(datetime.strptime(cols[1].title(), "%y%b%d").replace(tzinfo=UTC))
    return out


def tenv3_coordinates(payload: bytes) -> tuple[float, float]:
    """Nominal latitude and longitude, from the first data row of a tenv3 file."""
    lines = payload.decode("ascii").splitlines()
    header, row = lines[0].split(), lines[1].split()
    lon = float(row[header.index("_longitude(deg)")])
    return float(row[header.index("_latitude(deg)")]), (lon + 180.0) % 360.0 - 180.0


def load_daily(cache: Path) -> tuple[NetworkSeries, list[dict[str, Any]]]:
    steps = _fetch(STEPS_URL, cache)
    sources = [_source(steps)]
    positions, coordinates = {}, {}
    for site in STATIONS:
        payload = _fetch(DAILY_URL.format(site=site), cache)
        provenance = Provenance(
            source="ngl-gnss",
            source_url=payload.url,
            retrieved_at=payload.retrieved_at,
            sha256=payload.sha256,
            licence=LICENCE,
            adapter_version=DEMO_VERSION,
            notes=CITATION,
        )
        positions[site] = parse_tenv3(payload.content, provenance=provenance)
        coordinates[site] = tenv3_coordinates(payload.content)
        sources.append(_source(payload, site))
    series = network_from_positions(
        positions,
        coordinates,
        breaks=parse_steps(steps.content.decode("ascii"), set(STATIONS)),
        max_horizontal_sigma_m=DAILY.max_horizontal_sigma_m,
        start=DAILY_START,
        end=DAILY_END,
    )
    return series, sources


def load_five_minute(cache: Path) -> tuple[NetworkSeries, list[dict[str, Any]]]:
    step = timedelta(minutes=5)
    start = datetime(FIVE_MINUTE_YEAR, 1, 1, tzinfo=UTC)
    n = round((datetime(FIVE_MINUTE_YEAR + 1, 1, 1, tzinfo=UTC) - start) / step)
    first = round((start - GPS_J2000).total_seconds())
    steps = _fetch(STEPS_URL, cache)
    listed = parse_steps(steps.content.decode("ascii"), set(FIVE_MINUTE_STATIONS))
    sources = [_source(steps)]
    grid = np.full((n, len(FIVE_MINUTE_STATIONS), 3), np.nan)
    breaks = np.zeros((n, len(FIVE_MINUTE_STATIONS)), dtype=np.bool_)
    lat, lon = [], []
    for column, site in enumerate(FIVE_MINUTE_STATIONS):
        payload = _fetch(KENV_URL.format(site=site, year=FIVE_MINUTE_YEAR), cache)
        sources.append(_source(payload, site))
        year = parse_kenv_year(payload.content)
        index, remainder = np.divmod(year.gps_seconds - first, round(step.total_seconds()))
        if np.any(remainder != 0) or index.min() < 0 or index.max() >= n:
            msg = f"{site} has epochs off the five-minute grid of {FIVE_MINUTE_YEAR}"
            raise ValueError(msg)
        good = year.sigma_m[:, :2].max(axis=1) <= FIVE_MINUTE.max_horizontal_sigma_m
        grid[index[good], column] = year.enu_m[good]
        # NGL dates a step to a day, so the whole day is suspect at this sampling.
        for day in listed[site]:
            i = math.floor((day - start) / step)
            if 0 <= i < n:
                breaks[i : i + 288, column] = True
        where = tenv3_coordinates(_fetch(DAILY_URL.format(site=site), cache).content)
        lat.append(where[0])
        lon.append(where[1])
    return NetworkSeries(
        station_ids=FIVE_MINUTE_STATIONS,
        latitude_deg=np.array(lat),
        longitude_deg=np.array(lon),
        start=start,
        step=step,
        positions_m=grid,
        breaks=breaks,
        synthetic=False,
    ), sources


def _row(result: Detectability, *, filtered: bool, **labels: Any) -> dict[str, Any]:
    mdm = result.minimum_detectable_moment_n_m
    low, high = (
        result.minimum_detectable_moment_interval.lower,
        result.minimum_detectable_moment_interval.upper,
    )
    return labels | {
        "mdm_n_m": mdm,
        "mdm_interval_n_m": [_finite(low), _finite(high)],
        "mdm_mw": result.minimum_detectable_magnitude,
        "mdm_interval_mw": [_mw(low), _mw(high)],
        "mdm_slip_m": None if mdm is None else FAULT.slip_for_moment(mdm),
        # Threshold set on the evaluation span: a diagnostic for comparing rows, not a result.
        "matched_rate_mdm_mw": None
        if result.matched_rate_moment_n_m is None
        else _mw(result.matched_rate_moment_n_m),
        "released_fraction_at_evaluation": result.released_fraction_at_evaluation,
        "realised_fpr": result.realised_fpr,
        "realised_fpr_interval": [
            result.realised_fpr_interval.lower,
            result.realised_fpr_interval.upper,
        ],
        "false_alarm_episodes_per_year": result.false_alarm_episodes_per_year,
        "white_noise_realised_fpr": result.white_noise_realised_fpr,
        "white_noise_threshold_over_empirical": result.white_noise_threshold_n_m
        / result.threshold_n_m,
        "response_median": result.response_median,
        "signal_removed_by_filter": 1.0 - result.response_median if filtered else None,
        "n_evaluation_origins": result.n_evaluation_origins,
        "n_untestable_origins": result.n_untestable_origins,
        "independent_calibration_windows": result.n_independent_calibration_windows,
        "independent_evaluation_windows": result.n_independent_evaluation_windows,
        "curve_mw_probability": [
            [mw, result.detection_probability(10.0 ** (1.5 * mw + 9.1))] for mw in MOMENT_GRID_MW
        ],
    }


def _finite(value: float) -> float | None:
    return value if math.isfinite(value) else None


def _mw(value: float) -> float | None:
    return moment_magnitude(value) if math.isfinite(value) and value > 0.0 else None


def run(arm: Arm, cache: Path, *, n_resamples: int) -> dict[str, Any]:
    """Every configuration of one arm. All of them are reported; none is selected."""
    series, sources = load_daily(cache) if arm is DAILY else load_five_minute(cache)
    east, north = local_east_north_km(
        series.latitude_deg, series.longitude_deg, origin=FAULT_ORIGIN
    )
    unit = FAULT.unit_displacement(east, north)
    distance = dict(zip(series.station_ids, np.hypot(east, north).tolist(), strict=True))
    ranked = sorted(series.station_ids, key=lambda s: distance[s])
    everyone = tuple(ranked)
    far = tuple(s for s in ranked if distance[s] >= FAR_FIELD_KM)
    split = series.index_of(DAILY_SPLIT) if arm is DAILY else series.n_epochs // 2
    calibration, evaluation = Span(0, split), Span(split, series.n_epochs)
    networks: dict[str, tuple[tuple[str, ...], CommonMode | None]] = {
        "all stations": (everyone, None),
        "all stations, network common mode removed": (everyone, CommonMode(everyone)),
        f"all stations, common mode of stations beyond {FAR_FIELD_KM:g} km removed": (
            everyone,
            CommonMode(far),
        ),
        f"nearest {NEAREST} stations": (everyone[:NEAREST], None),
        f"stations beyond {FAR_FIELD_KM:g} km only": (far, None),
    }
    rows = []
    for duration, leads in arm.ramps:
        ramp = Ramp(duration, RampShape.EXPONENTIAL)
        for name, (stations, common) in networks.items():
            chosen = series.select(stations)
            columns = [series.station_ids.index(s) for s in stations]
            for lead in leads:
                config = DetectorConfig(
                    template=ramp,
                    window_epochs=arm.window_epochs,
                    lead_epochs=round(lead / series.step_days),
                    common_mode=common,
                )
                rows.append(
                    _row(
                        measure_detectability(
                            chosen,
                            config,
                            injected_ramp=ramp,
                            injected_unit_displacement=unit[columns],
                            calibration=calibration,
                            evaluation=evaluation,
                            declared_fpr=DECLARED_FPR,
                            stride=arm.stride,
                            n_resamples=n_resamples,
                        ),
                        filtered=common is not None,
                        network=name,
                        ramp_days=duration,
                        lead_days=lead,
                    )
                )
    for count in arm.station_counts:
        ramp = Ramp(arm.ramps[0][0], RampShape.EXPONENTIAL)
        chosen_ids = everyone[:count]
        rows.append(
            _row(
                measure_detectability(
                    series.select(chosen_ids),
                    DetectorConfig(template=ramp, window_epochs=arm.window_epochs),
                    injected_ramp=ramp,
                    injected_unit_displacement=unit[
                        [series.station_ids.index(s) for s in chosen_ids]
                    ],
                    calibration=calibration,
                    evaluation=evaluation,
                    declared_fpr=DECLARED_FPR,
                    stride=arm.stride,
                    n_resamples=n_resamples,
                ),
                filtered=False,
                network=f"station count: nearest {count}",
                ramp_days=arm.ramps[0][0],
                lead_days=0.0,
            )
        )
    rows.extend(_mismatch(series, arm, unit, east, north, calibration, evaluation, n_resamples))
    return {
        "label": LABEL,
        "demo_version": DEMO_VERSION,
        "arm": arm.name,
        "licence": LICENCE,
        "citation": CITATION,
        "synthetic_noise": series.synthetic,
        "declared_fpr_per_origin": DECLARED_FPR,
        "target_power": 0.8,
        "components": ["e", "n"],
        "window_epochs": arm.window_epochs,
        "step_days": series.step_days,
        "stride_epochs": arm.stride,
        "bootstrap_resamples": n_resamples,
        "calibration": [series.start.isoformat(), (series.start + split * series.step).isoformat()],
        "evaluation": [
            (series.start + split * series.step).isoformat(),
            (series.start + series.n_epochs * series.step).isoformat(),
        ],
        "hypothetical_fault": {
            "centre_lat_lon": list(FAULT_ORIGIN),
            "centre_depth_km": FAULT.centre_depth_km,
            "top_depth_km": FAULT.top_depth_km,
            "strike_dip_rake": [FAULT.strike_deg, FAULT.dip_deg, FAULT.rake_deg],
            "length_width_km": [FAULT.length_km, FAULT.width_km],
            "rigidity_pa": FAULT.rigidity_pa,
        },
        "stations": [
            {
                "id": s,
                "distance_km": distance[s],
                "horizontal_mm_at_mw6": 1e3
                * 10.0**18.1
                * float(np.hypot(*unit[series.station_ids.index(s), :2])),
                "epochs_present": float(
                    np.mean(np.isfinite(series.positions_m[:, series.station_ids.index(s), 0]))
                ),
            }
            for s in ranked
        ],
        "rows": rows,
        "sources": sources,
    }


def _mismatch(  # noqa: PLR0917 - private
    series: NetworkSeries,
    arm: Arm,
    unit: np.ndarray[Any, np.dtype[np.float64]],
    east: np.ndarray[Any, np.dtype[np.float64]],
    north: np.ndarray[Any, np.dtype[np.float64]],
    calibration: Span,
    evaluation: Span,
    n_resamples: int,
) -> list[dict[str, Any]]:
    """What a wrong template costs, at zero lead: the curves above assume it is exactly right."""
    duration = arm.ramps[0][0]
    truth = Ramp(duration, RampShape.EXPONENTIAL)
    shifted = replace(FAULT, north_km=20.0, centre_depth_km=15.0)
    cases = {
        "template ramp linear, injected exponential": (Ramp(duration, RampShape.LINEAR), unit),
        "template ramp twice too long": (Ramp(2.0 * duration, RampShape.EXPONENTIAL), unit),
        "template patch 20 km north and 5 km deeper": (
            truth,
            shifted.unit_displacement(east, north),
        ),
    }
    return [
        _row(
            measure_detectability(
                series,
                DetectorConfig(template=template, window_epochs=arm.window_epochs),
                injected_ramp=truth,
                injected_unit_displacement=unit,
                template_unit_displacement=believed,
                calibration=calibration,
                evaluation=evaluation,
                declared_fpr=DECLARED_FPR,
                stride=arm.stride,
                n_resamples=n_resamples,
            ),
            filtered=False,
            network=f"all stations; {name}",
            ramp_days=duration,
            lead_days=0.0,
        )
        for name, (template, believed) in cases.items()
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=LABEL)
    parser.add_argument("--cache", type=Path, required=True, help="raw downloads (not committed)")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--arm", choices=[DAILY.name, FIVE_MINUTE.name], default=DAILY.name)
    parser.add_argument("--resamples", type=int, default=2000)
    args = parser.parse_args(argv)
    arm = DAILY if args.arm == DAILY.name else FIVE_MINUTE
    report = run(arm, args.cache, n_resamples=args.resamples)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=1, allow_nan=False) + "\n", encoding="utf-8")
    sys.stdout.write(f"{LABEL}\nwrote {args.out} ({len(report['rows'])} configurations)\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
