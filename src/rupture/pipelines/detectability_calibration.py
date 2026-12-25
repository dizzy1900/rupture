"""Calibrate the geodetic detectability harness on SYNTHETIC noise, where the truth is known.

    python -m rupture.pipelines.detectability_calibration --out FILE

Many independent synthetic networks are each calibrated on their first half and measured on their
second. The report gives the mean realised false-positive rate against the declared one, the same
for the white-noise threshold, and how often the bootstrap intervals cover: the declared rate, and
the median minimum detectable moment over all the networks.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

from rupture.geodesy.detectability import Span, measure_detectability
from rupture.geodesy.detector import DetectorConfig
from rupture.geodesy.okada import RectangularFault, local_east_north_km
from rupture.geodesy.ramp import Ramp
from rupture.geodesy.synthetic import synthetic_network

LABEL = "SYNTHETIC noise: calibration of the harness, not a statement about any GNSS network."
LATITUDE = np.array([40.05, 40.20, 39.85, 40.10])
LONGITUDE = np.array([-111.10, -110.80, -111.30, -111.60])
WINDOW = 30
CASES = ((40, 0.05), (40, 0.10), (24, 0.05))
"""``(independent windows per half, declared false-positive rate)``."""


def calibrate(windows: int, declared: float, *, networks: int, resamples: int) -> dict[str, Any]:
    fault = RectangularFault(0.0, 0.0, 10.0, 0.0, 45.0, -90.0, 25.0, 12.0)
    east, north = local_east_north_km(LATITUDE, LONGITUDE, origin=(40.0, -111.0))
    unit = fault.unit_displacement(east, north)
    ramp = Ramp(10.0)
    half = windows * WINDOW
    results = [
        measure_detectability(
            synthetic_network(
                latitude_deg=LATITUDE, longitude_deg=LONGITUDE, n_epochs=2 * half, seed=1000 + i
            ),
            DetectorConfig(template=ramp, window_epochs=WINDOW),
            injected_ramp=ramp,
            injected_unit_displacement=unit,
            calibration=Span(0, half),
            evaluation=Span(half, 2 * half),
            declared_fpr=declared,
            n_resamples=resamples,
            seed=i,
        )
        for i in range(networks)
    ]
    rate = np.array([r.realised_fpr for r in results])
    white = np.array([r.white_noise_realised_fpr for r in results])
    moment = np.array(
        [
            np.inf if r.minimum_detectable_moment_n_m is None else r.minimum_detectable_moment_n_m
            for r in results
        ]
    )
    middle = float(np.median(moment))
    root_n = float(np.sqrt(networks))
    return {
        "independent_windows_per_half": windows,
        "declared_fpr": declared,
        "networks": networks,
        "realised_fpr_mean": float(rate.mean()),
        "realised_fpr_standard_error": float(rate.std(ddof=1)) / root_n,
        "realised_fpr_sd_of_one_network": float(rate.std(ddof=1)),
        "white_noise_realised_fpr_mean": float(white.mean()),
        "white_noise_realised_fpr_standard_error": float(white.std(ddof=1)) / root_n,
        "interval_level": 0.95,
        "moment_interval_covers_median": float(
            np.mean(
                [
                    r.minimum_detectable_moment_interval.lower
                    <= middle
                    <= r.minimum_detectable_moment_interval.upper
                    for r in results
                ]
            )
        ),
        "rate_interval_covers_declared": float(
            np.mean(
                [
                    r.realised_fpr_interval.lower <= declared <= r.realised_fpr_interval.upper
                    for r in results
                ]
            )
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=LABEL)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--networks", type=int, default=200)
    parser.add_argument("--resamples", type=int, default=300)
    args = parser.parse_args(argv)
    cases = [
        calibrate(w, rate, networks=args.networks, resamples=args.resamples) for w, rate in CASES
    ]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    report = {"label": LABEL, "synthetic_noise": True, "cases": cases}
    args.out.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    sys.stdout.write(f"{LABEL}\nwrote {args.out}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
