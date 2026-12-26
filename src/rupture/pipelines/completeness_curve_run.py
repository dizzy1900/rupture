"""Run the completeness-curve fit of :mod:`rupture.pipelines.completeness_curve_fit` on ComCat_25.

Two folds of the training period, and nothing after it::

    fit    targets 1981-01-01 to 1990-01-01     the curve, its alternatives, its uncertainty
    score  targets 1990-01-01 to 1998-01-01     acceptance, and every comparison reported
    train  targets 1981-01-01 to 1998-01-01     one refit by the same recipe, after acceptance

Rows from 1971 on are triggers. Each stage writes to ``--work`` and is resumable; ``assemble``
gathers the stages into one evidence file. Stages::

    surface --fold fit|train --part I --parts N    likelihood on the declared grid
    estimate --fold fit|train                      maximum, intervals, sensitivity curves
    alternatives                                   changed b-value, alone and with the curve;
                                                   distance; quiet set
    check                                          the score fold: reads 1990-1998
    above                                          the same fold, one question added afterwards
    assemble --out FILE

``python -m rupture.pipelines.completeness_curve_run STAGE --work DIR --benchmark DIR``, where
``--benchmark`` is a directory laid out as the EarthquakeNPP repository.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from rupture.adapters.catalogs.earthquakenpp import DATASETS, PINNED_COMMIT
from rupture.domain.recorded_events import (
    WORKFLOW_READ_END,
    BinnedMagnitudeLaw,
    CompletenessCurve,
    level_steps,
)
from rupture.pipelines import completeness_curve_fit as ccf
from rupture.pipelines.recorded_event_data import (
    CALENDAR_CUT,
    FIT_END,
    FIT_START,
    RecordedRows,
    benchmark_region,
    load_before_cut,
    requires_cut,
    to_rows,
)

FloatArray = npt.NDArray[np.float64]

DATASET = "ComCat_25"
M_TOP = 8.95
SEED = 20261226
FOLD_END = {"fit": FIT_END, "train": WORKFLOW_READ_END}
SEQUENCE_KM = 100.0
SEQUENCE_DAYS = 30.0
SEQUENCE_MAGNITUDE = 6.0


def load(benchmark: Path, before: datetime) -> RecordedRows:
    region = benchmark_region(DATASET)
    catalog = load_before_cut(DATASET, before=before, local_root=benchmark)
    return to_rows(catalog, region, DATASET, DATASETS[DATASET].auxiliary_start)


@requires_cut
def quiet_law(
    rows: RecordedRows, start: datetime, end: datetime, quiet: npt.NDArray[np.bool_] | None = None
) -> BinnedMagnitudeLaw:
    """The magnitude law of quiet rows in ``[start, end)``."""
    if quiet is None:
        quiet = ccf.quiet_rows(rows.days, rows.magnitudes)
    inside = (rows.days >= rows.day_of(start)) & (rows.days < rows.day_of(end))
    region = benchmark_region(DATASET)
    return BinnedMagnitudeLaw.from_quiet_training(
        rows.bin_index[quiet & inside],
        m_ref=region.target_min_magnitude,
        delta_m=region.magnitude_bin_width,
        m_top=M_TOP,
        fitted_before=end,
    )


def _blocks(rows: RecordedRows, start: datetime, end: datetime) -> tuple[Any, Any, int]:
    lo, hi = rows.day_of(start), rows.day_of(end)
    targets = (rows.days >= lo) & (rows.days < hi)
    return targets, ccf.blocks_of(rows.days, lo), math.ceil((hi - lo) / ccf.BLOCK_DAYS - 1e-9)


def _surface(
    rows: RecordedRows,
    law: BinnedMagnitudeLaw,
    tables: FloatArray,
    grid: tuple[FloatArray, FloatArray],
    end: datetime,
    *,
    radius_km: float | None = None,
) -> npt.NDArray[np.float32]:
    targets, block, n = _blocks(rows, FIT_START, end)
    return ccf.likelihood_surface(
        rows,
        targets,
        tables,
        law=law,
        a_values=grid[0],
        b_values=grid[1],
        block=block,
        n_blocks=n,
        radius_km=radius_km,
    )


def _write(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def _read(path: Path) -> dict[str, Any]:
    out: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return out


def _point(payload: dict[str, Any]) -> ccf.CurvePoint:
    return ccf.CurvePoint(**payload["point"])


def _as_dict(point: ccf.CurvePoint) -> dict[str, float]:
    return {"offset": point.offset, "decay": point.decay, "sigma": point.sigma}


# ------------------------------------------------------------------------------ stages
def stage_surface(benchmark: Path, work: Path, fold: str, part: int, parts: int) -> None:
    out = work / f"surface-{fold}-{part}-of-{parts}.npy"
    if out.exists():
        return
    end = FOLD_END[fold]
    rows = load(benchmark, end)
    law = quiet_law(rows, FIT_START, end)
    tables = ccf.detection_tables(law, ccf.SIGMA_GRID)
    a = np.array_split(ccf.A_GRID, parts)[part]
    surface = _surface(rows, law, tables, (a, ccf.B_GRID), end)
    work.mkdir(parents=True, exist_ok=True)
    np.save(out, surface)


def stage_estimate(benchmark: Path, work: Path, fold: str) -> None:
    files = sorted(work.glob(f"surface-{fold}-*.npy"), key=lambda p: int(p.stem.split("-")[2]))
    parts = int(files[0].stem.split("-")[-1]) if files else 0
    if not files or len(files) != parts:
        msg = f"{len(files)} of {parts} surface parts for fold {fold!r} in {work}"
        raise FileNotFoundError(msg)
    surface = np.concatenate([np.load(f) for f in files])
    end = FOLD_END[fold]
    rows = load(benchmark, end)
    law = quiet_law(rows, FIT_START, end)
    point, value, interior = ccf.maximise(surface, ccf.A_GRID, ccf.B_GRID, ccf.SIGMA_GRID)
    draws = ccf.bootstrap_curve(surface, ccf.A_GRID, ccf.B_GRID, ccf.SIGMA_GRID, seed=SEED)
    uncertainty = ccf.curve_uncertainty(draws)
    hour = uncertainty["height at 1 hour"]
    shift = max(0.3, 0.5 * (hour["upper"] - hour["lower"]))
    declared = surface[
        int(np.argmin(np.abs(ccf.A_GRID - ccf.HELMSTETTER_POINT[0]))),
        int(np.argmin(np.abs(ccf.B_GRID - ccf.HELMSTETTER_POINT[1]))),
    ]
    best = int(declared.sum(axis=-1, dtype=np.float64).argmax())
    _write(
        work / f"estimate-{fold}.json",
        {
            "targets": [FIT_START.isoformat(), end.isoformat()],
            "n_targets": int(_blocks(rows, FIT_START, end)[0].sum()),
            "point": _as_dict(point),
            "grid_maximum_interior": interior,
            "log_likelihood_over_quiet_law": value,
            "heights_above_trigger": {k: point.height(t) for k, t in ccf.HEIGHT_TIMES.items()},
            "uncertainty_95_widest_block": uncertainty,
            "sensitivity_set": {
                "shift": shift,
                "lower curve": _as_dict(
                    ccf.CurvePoint(point.offset + shift, point.decay, point.sigma)
                ),
                "higher curve": _as_dict(
                    ccf.CurvePoint(point.offset - shift, point.decay, point.sigma)
                ),
                "z=1": _as_dict(point.at_z(1.0)),
                "z=3": _as_dict(point.at_z(3.0)),
            },
            "declared_curve": {
                "sigma": float(ccf.SIGMA_GRID[best]),
                "log_likelihood_over_quiet_law": float(declared[best].sum(dtype=np.float64)),
            },
            "magnitude_law": law.model_dump(mode="json"),
        },
    )


def _refine(centre: float, step: float, grid: FloatArray) -> FloatArray:
    return grid[(grid >= centre - 2 * step - 1e-9) & (grid <= centre + 2 * step + 1e-9)]


def stage_alternatives(benchmark: Path, work: Path, which: str) -> None:
    """Fitted on the fit fold only: the readings of the same rows that compete with the curve."""
    out = work / f"alternatives-{which}.json"
    if out.exists():
        return
    rows = load(benchmark, FIT_END)
    law = quiet_law(rows, FIT_START, FIT_END)
    a, b = ccf.A_GRID, ccf.B_GRID
    if which in ("step", "proportional"):
        tilts = np.round(np.arange(-3.0, 2.001, 0.05), 3)
        tables = ccf.tilt_tables(law, tilts, which)
        coarse = _surface(rows, law, tables, (a[::3], b[::3]), FIT_END).sum(axis=-1)
        i, j, _ = np.unravel_index(int(coarse.argmax()), coarse.shape)
        fine_a, fine_b = _refine(a[::3][i], 0.2, a), _refine(b[::3][j], 0.1, b)
        fine = _surface(rows, law, tables, (fine_a, fine_b), FIT_END).sum(axis=-1)
        i, j, k = np.unravel_index(int(fine.argmax()), fine.shape)
        _write(
            out,
            {
                "offset": float(fine_a[i]),
                "decay": float(fine_b[j]),
                "tilt": float(tilts[k]),
                "log_likelihood_over_quiet_law": float(fine.max()),
            },
        )
        return
    estimate = _point(_read(work / "estimate-fit.json"))
    near_a, near_b = _refine(estimate.offset, 0.4, a)[::2], _refine(estimate.decay, 0.2, b)[::2]
    if which == "joint":
        profile = {}
        for tilt in np.round(np.arange(-1.0, 1.001, 0.2), 2) + 0.0:
            tables = ccf.detection_tables(law, ccf.SIGMA_GRID[::2], float(tilt))
            s = _surface(rows, law, tables, (near_a, near_b), FIT_END).sum(axis=-1)
            i, j, k = np.unravel_index(int(s.argmax()), s.shape)
            profile[f"{tilt:+.1f}"] = {
                "offset": float(near_a[i]),
                "decay": float(near_b[j]),
                "sigma": float(ccf.SIGMA_GRID[::2][k]),
                "log_likelihood_over_quiet_law": float(s.max()),
            }
        _write(out, {"profile_by_tilt": profile})
    elif which == "distance":
        tables = ccf.detection_tables(law, ccf.SIGMA_GRID)
        found = {}
        for radius in (50.0, 100.0, 200.0, 400.0, None):
            s = _surface(rows, law, tables, (near_a, near_b), FIT_END, radius_km=radius).sum(
                axis=-1
            )
            i, j, k = np.unravel_index(int(s.argmax()), s.shape)
            found["any" if radius is None else f"{radius:.0f} km"] = {
                "offset": float(near_a[i]),
                "decay": float(near_b[j]),
                "sigma": float(ccf.SIGMA_GRID[k]),
                "log_likelihood_over_quiet_law": float(s.max()),
            }
        _write(out, {"triggers_within": found})
    elif which == "quiet":
        _write(out, _quiet_iteration(rows, near_a, near_b))
    else:
        msg = f"unknown alternative {which!r}"
        raise ValueError(msg)


def _quiet_iteration(rows: RecordedRows, a: FloatArray, b: FloatArray) -> dict[str, Any]:
    """Re-estimate the quiet-time law from rows the fitted curve calls quiet, to convergence.

    From two starting sets: the declared exclusion, and rows at which the declared southern
    Californian curve is at background.
    """
    m_ref = benchmark_region(DATASET).target_min_magnitude
    starts = {
        "declared exclusion": ccf.quiet_rows(rows.days, rows.magnitudes),
        "declared curve at background": ccf.raw_curve(rows, *ccf.HELMSTETTER_POINT, m_ref=m_ref)
        <= m_ref,
    }
    out: dict[str, Any] = {}
    for name, start in starts.items():
        quiet, path = start, []
        for _ in range(6):
            law = quiet_law(rows, FIT_START, FIT_END, quiet)
            tables = ccf.detection_tables(law, ccf.SIGMA_GRID)
            s = _surface(rows, law, tables, (a, b), FIT_END).sum(axis=-1)
            i, j, k = np.unravel_index(int(s.argmax()), s.shape)
            point = ccf.CurvePoint(float(a[i]), float(b[j]), float(ccf.SIGMA_GRID[k]))
            path.append(
                {
                    **_as_dict(point),
                    "q at 1 unit above": float(law.tail()[10]),
                    "height at 1 hour": point.height(1 / 24),
                }
            )
            if len(path) > 1 and path[-1] == path[-2]:
                break
            quiet = ccf.raw_curve(rows, point.offset, point.decay, m_ref=m_ref) <= m_ref
        out[name] = path
    return out


# ------------------------------------------------------------------------------ the score fold
@requires_cut
def sequences(rows: RecordedRows, start: float, end: float) -> list[dict[str, Any]]:
    """Independent M >= 6 sequences (100 km, 30 days), as the dense audit counts them."""
    out: list[dict[str, Any]] = []
    candidates = np.flatnonzero(
        (rows.days >= start) & (rows.days < end) & (rows.magnitudes >= SEQUENCE_MAGNITUDE - 1e-9)
    )
    taken: list[tuple[int, npt.NDArray[np.bool_]]] = []
    for j in sorted(candidates.tolist(), key=lambda i: (-rows.magnitudes[i], rows.days[i])):
        if any(member[j] for _, member in taken):
            continue
        lat, lon = np.radians(rows.latitudes), np.radians(rows.longitudes)
        half = (
            np.sin((lat - lat[j]) / 2.0) ** 2
            + np.cos(lat) * np.cos(lat[j]) * np.sin((lon - lon[j]) / 2.0) ** 2
        )
        km = 2.0 * ccf.EARTH_RADIUS_KM * np.arcsin(np.sqrt(half))
        since = np.abs(rows.days - rows.days[j])
        taken.append((j, (km <= SEQUENCE_KM) & (since <= SEQUENCE_DAYS)))
    for j, member in sorted(taken, key=lambda x: x[0]):
        out.append(
            {
                "row": j,
                "magnitude": float(rows.magnitudes[j]),
                "longitude": float(rows.longitudes[j]),
                "latitude": float(rows.latitudes[j]),
                "day": float(rows.days[j]),
                "member": member & (rows.days > rows.days[j]) & (rows.days < end),
            }
        )
    return out


def _row_values(
    rows: RecordedRows, law: BinnedMagnitudeLaw, table: FloatArray, offset: float, decay: float
) -> FloatArray:
    raw = ccf.raw_curve(rows, offset, decay, m_ref=law.m_ref)
    each = np.arange(rows.days.size)
    values = ccf.block_sums(
        table,
        raw,
        bin_index=rows.bin_index,
        block=each,
        n_blocks=rows.days.size,
        m_ref=law.m_ref,
    )
    return np.asarray(values[0], dtype=np.float64)


def _checks(
    rows: RecordedRows,
    law: BinnedMagnitudeLaw,
    point: ccf.CurvePoint,
    period: tuple[datetime, datetime],
    interior: bool,
) -> dict[str, Any]:
    judged = ccf.judge(rows, law, point, *(rows.day_of(t) for t in period))
    first = ccf.first_bin_check(judged, law, seed=SEED)
    below = ccf.count_below_check(judged, law, point.sigma, seed=SEED + 1)
    above = ccf.tilt_above(judged, law, seed=SEED + 2)
    return {
        "raised_rows": int((judged.level > 0).sum()),
        "targets_in_raised_steps": int(
            ((judged.level > 0) & (judged.bin_index >= judged.level)).sum()
        ),
        "first_bin_at_curve": first,
        "count_below_curve_anchored_above": below,
        "delta_b_above_curve": above,
        "retention_below_curve": ccf.retention(judged, law, seed=SEED + 3),
        "rules": ccf.acceptance(interior, first, below, above),
    }


def _raised_days(
    rows: RecordedRows,
    law: BinnedMagnitudeLaw,
    curves: tuple[ccf.CurvePoint, ccf.CurvePoint],
    start: float,
    end: float,
) -> dict[str, float]:
    """Days the (fitted, declared) curves spend above ``m_ref``, together and apart."""
    one, two = (
        level_steps(
            rows.days,
            rows.magnitudes,
            curve=c.coefficients(),
            m_ref=law.m_ref,
            delta_m=law.delta_m,
            window=(start, end),
        )
        for c in curves
    )
    edges = np.unique(np.concatenate((one.edges, two.edges)))
    # A piece carries the level at its right-hand end (the left limit there).
    up_one, up_two = (s.level_before(edges[1:]) > 0 for s in (one, two))
    length = np.diff(edges)
    return {
        "fitted": float(length[up_one].sum()),
        "declared": float(length[up_two].sum()),
        "fitted_and_not_declared": float(length[up_one & ~up_two].sum()),
        "declared_and_not_fitted": float(length[up_two & ~up_one].sum()),
        "window": end - start,
    }


def stage_check(benchmark: Path, work: Path) -> None:
    """Read 1990-1998 and judge what was fitted on 1981-1990."""
    estimate = _read(work / "estimate-fit.json")
    point = _point(estimate)
    law = BinnedMagnitudeLaw.model_validate(estimate["magnitude_law"])
    rows = load(benchmark, WORKFLOW_READ_END)
    start, end = rows.day_of(FIT_END), rows.day_of(WORKFLOW_READ_END)
    interior = bool(estimate["grid_maximum_interior"])
    declared = ccf.CurvePoint(*ccf.HELMSTETTER_POINT, estimate["declared_curve"]["sigma"])

    # Held-out log-likelihood of each reading, all relative to the quiet-time law.
    per_row = {
        "fitted curve": _row_values(
            rows,
            law,
            ccf.detection_tables(law, np.asarray([point.sigma])),
            point.offset,
            point.decay,
        ),
        "declared curve": _row_values(
            rows,
            law,
            ccf.detection_tables(law, np.asarray([declared.sigma])),
            declared.offset,
            declared.decay,
        ),
    }
    for shape in ("step", "proportional"):
        alt = _read(work / f"alternatives-{shape}.json")
        per_row[f"changed b, {shape}"] = _row_values(
            rows,
            law,
            ccf.tilt_tables(law, np.asarray([alt["tilt"]]), shape),
            alt["offset"],
            alt["decay"],
        )
    profile = _read(work / "alternatives-joint.json")["profile_by_tilt"]
    tilt = max(profile, key=lambda t: profile[t]["log_likelihood_over_quiet_law"])
    both = profile[tilt]
    per_row["curve and changed b"] = _row_values(
        rows,
        law,
        ccf.detection_tables(law, np.asarray([both["sigma"]]), float(tilt)),
        both["offset"],
        both["decay"],
    )
    held = (rows.days >= start) & (rows.days < end)
    block = ccf.blocks_of(rows.days[held], start)
    n_blocks = math.ceil((end - start) / ccf.BLOCK_DAYS - 1e-9)
    sums = {
        name: np.bincount(block, weights=v[held], minlength=n_blocks) for name, v in per_row.items()
    }
    fitted = sums["fitted curve"]
    held_out = {
        "over_quiet_law": {k: ccf.bootstrap_sum(v, seed=SEED + 10) for k, v in sums.items()},
        "fitted_curve_minus": {
            k: ccf.bootstrap_sum(fitted - v, seed=SEED + 11)
            for k, v in sums.items()
            if k != "fitted curve"
        },
    }
    by_sequence = []
    for s in sequences(rows, start, end):
        member = s.pop("member")
        by_sequence.append(
            {
                # No time or place: with the magnitude they are a ComCat record (ADR-0075 item 10).
                "magnitude": s["magnitude"],
                "rows": int(member.sum()),
                **{
                    f"fitted curve minus {k}": float(
                        (per_row["fitted curve"][member] - v[member]).sum()
                    )
                    for k, v in per_row.items()
                    if k != "fitted curve"
                },
            }
        )
    judged = ccf.judge(rows, law, point, start, end)
    quiet = ccf.quiet_rows(rows.days, rows.magnitudes)[held]
    gaps = ccf.thinning_gaps(judged, quiet, law, seed=SEED + 20)
    _write(
        work / "check.json",
        {
            "score_fold": [FIT_END.isoformat(), WORKFLOW_READ_END.isoformat()],
            "fitted_curve": {
                "score fold": _checks(rows, law, point, (FIT_END, WORKFLOW_READ_END), interior),
                "fit fold (in sample)": _checks(rows, law, point, (FIT_START, FIT_END), interior),
                "pooled (partly in sample)": _checks(
                    rows, law, point, (FIT_START, WORKFLOW_READ_END), interior
                ),
            },
            "declared_curve": {
                "score fold": _checks(rows, law, declared, (FIT_END, WORKFLOW_READ_END), True),
                "pooled (partly in sample)": _checks(
                    rows, law, declared, (FIT_START, WORKFLOW_READ_END), True
                ),
            },
            "held_out_log_likelihood": held_out,
            "held_out_by_sequence": by_sequence,
            "raised_days_score_fold": _raised_days(rows, law, (point, declared), start, end),
            "thinning_out_of_fold": gaps,
            "e_q": {k: ccf.largest_gap(v) for k, v in gaps.items()},
        },
    )


def stage_above(benchmark: Path, work: Path) -> None:
    """The changed-b readings against the quiet-time law, on score-fold rows above the curve.

    **Added after the score fold was read.** The held-out likelihood could not separate the curve
    from a b-value that falls in proportion to the curve's height, and this is the question that
    can. No rule is attached to it.
    """
    estimate = _read(work / "estimate-fit.json")
    point = _point(estimate)
    law = BinnedMagnitudeLaw.model_validate(estimate["magnitude_law"])
    rows = load(benchmark, WORKFLOW_READ_END)
    start, end = rows.day_of(FIT_END), rows.day_of(WORKFLOW_READ_END)
    held = (rows.days >= start) & (rows.days < end)
    judged = ccf.judge(rows, law, point, start, end)
    out: dict[str, Any] = {}
    for shape in ("step", "proportional"):
        alt = _read(work / f"alternatives-{shape}.json")
        raw = ccf.raw_curve(rows, alt["offset"], alt["decay"], m_ref=law.m_ref)[held]
        height = np.maximum(raw - law.m_ref, 0.0)
        lean = alt["tilt"] * (height if shape == "proportional" else (height > 0.0))
        out[f"changed b, {shape}"] = ccf.changed_b_above(judged, lean, law, seed=SEED + 40)
    _write(work / "above.json", out)


def read_curve(evidence: Path, *, refused: bool = False) -> CompletenessCurve:
    """The curve fitted on 1981-1990 and judged on 1990-1998, with its sensitivity band.

    A curve that failed its acceptance rules raises unless ``refused=True`` says that the caller
    knows it did. The refit on 1981-1998 cannot be read here, because no rule was ever applied to
    it: there is no later period this work may look at.
    """
    payload = _read(evidence)
    if not payload["check"]["fitted_curve"]["score fold"]["rules"]["accepted"] and not refused:
        msg = f"the curve in {evidence.name} failed its acceptance rules on the score fold"
        raise ValueError(msg)
    estimate = payload["estimate-fit"]
    point = _point(estimate)
    band = {
        k: ccf.CurvePoint(**estimate["sensitivity_set"][k]).coefficients()
        for k in ("lower curve", "higher curve")
    }
    return CompletenessCurve(
        coefficients=point.coefficients(),
        sigma=point.sigma,
        z=ccf.Z,
        fitted_before=FIT_END,
        band_low=band["lower curve"],
        band_high=band["higher curve"],
        evidence_path=f"docs/evidence/{evidence.name}",
    )


def stage_assemble(work: Path, out: Path) -> None:
    names = ("estimate-fit", "check", "estimate-train")
    payload: dict[str, Any] = {n: _read(work / f"{n}.json") for n in names}
    payload["alternatives (fit fold)"] = {
        n: _read(work / f"alternatives-{n}.json")
        for n in ("step", "proportional", "joint", "distance", "quiet")
    }
    payload["changed b above the curve (score fold, added after it was read)"] = _read(
        work / "above.json"
    )
    gaps = payload["check"]["thinning_out_of_fold"]
    payload["thinning_rule"] = {
        "rule": "gap at most max(0.02, 3 standard errors), levels with a tail share of 0.05",
        "levels_outside_in_bins": {k: ccf.outside_thinning_rule(v) for k, v in gaps.items()},
    }
    payload["what"] = (
        "Short-term completeness curve fitted to ComCat_25 magnitudes. Every row read is before "
        f"{WORKFLOW_READ_END.date()}. The refit on the whole training period repeats the recipe; "
        "nothing was judged on it."
    )
    payload["dataset"] = {
        "name": DATASET,
        "commit": PINNED_COMMIT,
        "sha256": DATASETS[DATASET].sha256,
        "read_before": WORKFLOW_READ_END.isoformat(),
        "calendar_cut": CALENDAR_CUT.isoformat(),
    }
    payload["declared"] = {
        "grid": {
            "offset": [float(ccf.A_GRID[0]), float(ccf.A_GRID[-1]), 0.1],
            "decay": [float(ccf.B_GRID[0]), float(ccf.B_GRID[-1]), 0.05],
            "sigma": [float(ccf.SIGMA_GRID[0]), float(ccf.SIGMA_GRID[-1]), 0.05],
        },
        "z": ccf.Z,
        "quiet_rules_min_magnitude_and_days": [list(r) for r in ccf.QUIET_RULES],
        "first_bin_limits": list(ccf.FIRST_BIN_LIMITS),
        "count_below_limits": list(ccf.COUNT_BELOW_LIMITS),
        "design_retention_limit_reported_not_a_rule": ccf.DESIGN_RETENTION_LIMIT,
        "delta_b_limit": ccf.DELTA_B_LIMIT,
        "block_days": ccf.BLOCK_DAYS,
        "block_lengths": list(ccf.BLOCK_LENGTHS),
        "seed": SEED,
    }
    _write(out, payload)


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n", 1)[0])
    parser.add_argument(
        "stage", choices=("surface", "estimate", "alternatives", "check", "above", "assemble")
    )
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--benchmark", type=Path)
    parser.add_argument("--fold", choices=tuple(FOLD_END), default="fit")
    parser.add_argument("--part", type=int, default=0)
    parser.add_argument("--parts", type=int, default=1)
    parser.add_argument("--which", default="step")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.stage == "assemble":
        if args.out is None:
            parser.error("assemble needs --out")
        stage_assemble(args.work, args.out)
        return
    if args.benchmark is None:
        parser.error("this stage needs --benchmark")
    if args.stage == "surface":
        stage_surface(args.benchmark, args.work, args.fold, args.part, args.parts)
    elif args.stage == "estimate":
        stage_estimate(args.benchmark, args.work, args.fold)
    elif args.stage == "alternatives":
        stage_alternatives(args.benchmark, args.work, args.which)
    elif args.stage == "above":
        stage_above(args.benchmark, args.work)
    else:
        stage_check(args.benchmark, args.work)
    sys.stdout.write(f"{args.stage} done\n")


if __name__ == "__main__":
    main()
