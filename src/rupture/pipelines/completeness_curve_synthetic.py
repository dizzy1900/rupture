"""**SYNTHETIC** checks of the completeness-curve estimator. Nothing here is an observation.

Two worlds, twenty catalogues each, both drawn from one declared ETAS process:

``missed``
    small events in a sequence are lost by a known soft detection law. The estimator should return
    that law, and its interval should cover it.
``changed-b``
    nothing is lost. Inside a sequence the magnitudes are drawn from a flatter law instead. A curve
    fitted here is a false one, and the acceptance rules should refuse it.

Each catalogue goes through the recipe used on the real one: the magnitude law from quiet rows,
the grid maximum over the curve and its width, the block bootstrap, and the fit of a changed
b-value. The grid is coarser than the real one, for time.

**Rules**, fixed before the published run. ``missed``: mean absolute error of the curve's height
at 1 minute, 1 hour and 1 day at most 0.2 units each, and the 95 % interval of each covers the
truth in at least 15 of 20 catalogues. How often each reading wins, and how often the acceptance
rules of the real fit pass in each world, is reported with no rule. The rules are applied to the
catalogue the curve was fitted to, not to a later one, which favours acceptance.

``python -m rupture.pipelines.completeness_curve_synthetic run --world missed --first 0 --count 4
--work DIR``, then ``summarise --work DIR --out FILE``.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
from scipy.special import ndtr

from rupture.domain.completeness import StaiCoefficients
from rupture.domain.recorded_events import (
    RAW_CURVE_FLOOR_BELOW_REFERENCE,
    SYNTHETIC_PREFIX,
    BinnedMagnitudeLaw,
)
from rupture.pipelines import completeness_curve_fit as ccf
from rupture.pipelines.recorded_event_data import RecordedRows
from rupture.scoring.recorded_event.geometry import RegionGeometry
from rupture.scoring.recorded_event.kernels import EtasParameters, branching_ratio
from rupture.scoring.recorded_event.synthetic import SyntheticSetup, simulate

FloatArray = npt.NDArray[np.float64]

SEED = 20261228
WORLDS = ("missed", "changed-b")
TRUTH = ccf.CurvePoint(offset=3.5, decay=1.25, sigma=0.6)
"""The fit-fold estimate (3.6, 1.25, 0.65) rounded to the grid used here, so that the check is
about the case at hand."""
STATE = ccf.CurvePoint(offset=4.5, decay=0.75, sigma=0.0)
TILT = -0.5
"""The changed-b world: b falls from 1.0 to 0.78 while the declared southern Californian curve is
raised. The change that fits the real rows best cannot be simulated. Its b-value turns negative in
the first minutes after a large event, and a catalogue drawn from it fills with M >= 6 events."""

M_REF, M_TOP, DELTA_M, BETA = 2.5, 7.45, 0.1, math.log(10.0)
YEARS_DAYS, AUXILIARY_DAYS = 3287.0, 365.0
BRANCHING = 0.6
A_VALUES: FloatArray = np.round(np.arange(1.5, 6.01, 0.25), 3)
B_VALUES: FloatArray = np.round(np.arange(0.25, 2.01, 0.125), 3)
S_VALUES: FloatArray = np.round(np.arange(0.1, 1.61, 0.1), 3)
TILTS: FloatArray = np.round(np.arange(-3.0, 2.001, 0.1), 3)
HEIGHT_LIMIT = 0.2
COVERAGE_LIMIT = 15
REPLICATES = 20
NO_CALENDAR = datetime(1900, 1, 1, tzinfo=UTC)
"""A SYNTHETIC catalogue has no dates; the law's ``fitted_before`` only has to be set."""


def process() -> SyntheticSetup:
    """The declared ETAS process, before anything is lost or changed.

    The background rate is set so that a catalogue holds about as many rows as the real fit fold.
    """
    law = BinnedMagnitudeLaw.gutenberg_richter(beta=BETA, m_ref=M_REF, delta_m=DELTA_M, m_top=M_TOP)
    raw = EtasParameters(
        log10_mu=-4.82,
        log10_k0=-3.0,
        a=2.9,
        log10_c=-2.5,
        omega=0.1,
        log10_tau=3.0,
        log10_d=-1.0,
        gamma=1.0,
        rho=1.0,
    )
    scale = BRANCHING / branching_ratio(raw, law.pmf, law.delta_m)
    return SyntheticSetup(
        parameters=raw.replaced(log10_k0=raw.log10_k0 + math.log10(scale)),
        law=law,
        curve=TRUTH.coefficients(),
        geometry=RegionGeometry(((0.0, 1.0), (4.0, 1.0), (4.0, 5.0), (0.0, 5.0))),
        auxiliary_days=AUXILIARY_DAYS,
        end_days=AUXILIARY_DAYS + YEARS_DAYS,
        thinning="none",
    )


def observe(
    rng: np.random.Generator, days: FloatArray, bins: npt.NDArray[np.int64], world: str
) -> tuple[npt.NDArray[np.bool_], npt.NDArray[np.int64]]:
    """What is recorded, and with which magnitude, one event at a time in order."""
    p = BinnedMagnitudeLaw.gutenberg_richter(
        beta=BETA, m_ref=M_REF, delta_m=DELTA_M, m_top=M_TOP
    ).probabilities()
    k = np.arange(p.size, dtype=np.float64)
    curve: StaiCoefficients = (TRUTH if world == "missed" else STATE).coefficients()
    floor = M_REF - RAW_CURVE_FLOOR_BELOW_REFERENCE
    until = np.empty(days.size)
    seen_days, seen_mags = np.empty(days.size), np.empty(days.size)
    kept = np.zeros(days.size, dtype=bool)
    out = bins.copy()
    n = 0
    for i, t in enumerate(days):
        live = np.flatnonzero(until[:n] > t)
        c = floor
        if live.size:
            before = live[seen_days[live] < t]
            if before.size:
                c = max(
                    floor, float(curve.mc_after(seen_mags[before], t - seen_days[before]).max())
                )
        if world == "missed":
            m = M_REF + DELTA_M * bins[i]
            kept[i] = rng.random() < ndtr((m - c + ccf.Z * TRUTH.sigma) / TRUTH.sigma)
        else:
            kept[i] = True
            if c > M_REF:
                tilted = p * np.exp(-TILT * DELTA_M * k)
                out[i] = rng.choice(p.size, p=tilted / tilted.sum())
        if kept[i]:
            seen_days[n], seen_mags[n] = t, M_REF + DELTA_M * out[i]
            until[n] = t + float(curve.influence_days(seen_mags[n], floor))
            n += 1
    return kept, out


def catalogue(world: str, index: int) -> tuple[RecordedRows, float]:
    """One catalogue as recorded, and the share of events lost."""
    rng = np.random.default_rng([SEED, WORLDS.index(world), index])
    whole = simulate(rng, process())
    kept, bins = observe(rng, whole.days, whole.bin_index, world)
    rows = RecordedRows(
        dataset=f"{SYNTHETIC_PREFIX}-{world}-{index}",
        origin=None,
        days=whole.days[kept],
        longitudes=whole.lon[kept],
        latitudes=whole.lat[kept],
        magnitudes=np.round(M_REF + DELTA_M * bins[kept], 6),
        bin_index=bins[kept],
    )
    return rows, float(1.0 - kept.mean())


def replicate(world: str, index: int) -> dict[str, Any]:
    """Fit both readings to one catalogue, as on the real one."""
    rows, lost = catalogue(world, index)
    targets = rows.days >= AUXILIARY_DAYS
    quiet = ccf.quiet_rows(rows.days, rows.magnitudes) & targets
    counts = np.bincount(rows.bin_index[quiet])
    law = BinnedMagnitudeLaw.from_quiet_training(
        rows.bin_index[quiet],
        m_ref=M_REF,
        delta_m=DELTA_M,
        m_top=M_TOP,
        fitted_before=NO_CALENDAR,
        min_tail_count=min(1000, int(counts.sum()) // 4),
    )
    tables = np.concatenate(
        [
            ccf.detection_tables(law, S_VALUES),
            ccf.tilt_tables(law, TILTS, "step"),
            ccf.tilt_tables(law, TILTS, "proportional"),
        ]
    )
    block = ccf.blocks_of(rows.days, AUXILIARY_DAYS)
    surface = ccf.likelihood_surface(
        rows,
        targets,
        tables,
        law=law,
        a_values=A_VALUES,
        b_values=B_VALUES,
        block=block,
        n_blocks=math.ceil(YEARS_DAYS / ccf.BLOCK_DAYS),
    )
    detection = surface[:, :, : S_VALUES.size]
    tilts = surface[:, :, S_VALUES.size :].sum(axis=-1, dtype=np.float64)
    point, value, interior = ccf.maximise(detection, A_VALUES, B_VALUES, S_VALUES)
    draws = ccf.bootstrap_curve(
        detection, A_VALUES, B_VALUES, S_VALUES, seed=SEED + index, resamples=200
    )
    judged = ccf.judge(rows, law, point, AUXILIARY_DAYS, AUXILIARY_DAYS + YEARS_DAYS)
    first = ccf.first_bin_check(judged, law, seed=SEED)
    below = ccf.count_below_check(judged, law, point.sigma, seed=SEED + 1)
    above = ccf.tilt_above(judged, law, seed=SEED + 2)
    return {
        "first_bin": first,
        "count_below": below,
        "delta_b_above": above,
        "rules": ccf.acceptance(interior, first, below, above),
        "rows": int(targets.sum()),
        "quiet_rows": int(quiet.sum()),
        "share_lost": lost,
        "point": {"offset": point.offset, "decay": point.decay, "sigma": point.sigma},
        "interior": interior,
        "heights": {k: point.height(t) for k, t in ccf.HEIGHT_TIMES.items()},
        "intervals": ccf.curve_uncertainty(draws),
        "log_likelihood": {
            "curve": value,
            "changed b, step": float(tilts[:, :, : TILTS.size].max()),
            "changed b, proportional": float(tilts[:, :, TILTS.size :].max()),
        },
    }


def run(world: str, first: int, count: int, work: Path) -> None:
    work.mkdir(parents=True, exist_ok=True)
    for index in range(first, first + count):
        out = work / f"{world}-{index:03d}.json"
        if not out.exists():
            out.write_text(json.dumps(replicate(world, index)), encoding="utf-8")


def summarise(work: Path) -> dict[str, Any]:
    out: dict[str, Any] = {
        "label": "SYNTHETIC: simulated catalogues with declared parameters; no observation enters",
        "seed": SEED,
        "missed_truth": {"offset": TRUTH.offset, "decay": TRUTH.decay, "sigma": TRUTH.sigma},
        "changed_b_truth": {
            "offset": STATE.offset,
            "decay": STATE.decay,
            "tilt": TILT,
        },
        "rules": {
            "mean_absolute_height_error_at_most": HEIGHT_LIMIT,
            "covered_at_least": COVERAGE_LIMIT,
            "of": REPLICATES,
        },
    }
    for world in WORLDS:
        found = [json.loads(p.read_text("utf-8")) for p in sorted(work.glob(f"{world}-*.json"))]
        if not found:
            continue
        gap = [
            f["log_likelihood"]["curve"]
            - max(f["log_likelihood"][k] for k in ("changed b, step", "changed b, proportional"))
            for f in found
        ]
        entry: dict[str, Any] = {
            "catalogues": len(found),
            "rows": [f["rows"] for f in found],
            "share_lost": [round(f["share_lost"], 4) for f in found],
            "estimates": [f["point"] for f in found],
            "interior": sum(f["interior"] for f in found),
            "curve_beats_changed_b": sum(g > 0 for g in gap),
            "log_likelihood_curve_minus_best_changed_b": [round(g, 2) for g in gap],
            "first_bin": [round(f["first_bin"]["value"], 3) for f in found],
            "count_below": [round(f["count_below"]["value"], 3) for f in found],
            "delta_b_above_curve": [round(f["delta_b_above"]["value"], 3) for f in found],
            "rules_passed": {k: sum(f["rules"][k] for f in found) for k in found[0]["rules"]},
        }
        if world == "missed":
            checks = {}
            for name, t in ccf.HEIGHT_TIMES.items():
                truth = TRUTH.height(t)
                errors = np.asarray([f["heights"][name] - truth for f in found])
                covered = sum(
                    f["intervals"][f"height at {name}"]["lower"] - 1e-9
                    <= truth
                    <= f["intervals"][f"height at {name}"]["upper"] + 1e-9
                    for f in found
                )
                checks[name] = {
                    "truth": truth,
                    "mean_error": float(errors.mean()),
                    "mean_absolute_error": float(np.abs(errors).mean()),
                    "covered": covered,
                }
            entry["heights"] = checks
            entry["passes"] = len(found) == REPLICATES and all(
                c["mean_absolute_error"] <= HEIGHT_LIMIT and c["covered"] >= COVERAGE_LIMIT
                for c in checks.values()
            )
        out[world] = entry
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="SYNTHETIC checks of the curve estimator")
    parser.add_argument("stage", choices=("run", "summarise"))
    parser.add_argument("--world", choices=WORLDS, default="missed")
    parser.add_argument("--first", type=int, default=0)
    parser.add_argument("--count", type=int, default=1)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.stage == "run":
        run(args.world, args.first, args.count, args.work)
        return
    text = json.dumps(summarise(args.work), indent=1, sort_keys=True) + "\n"
    if args.out is not None:
        args.out.write_text(text, encoding="utf-8")
    sys.stdout.write(text)


if __name__ == "__main__":
    main()
