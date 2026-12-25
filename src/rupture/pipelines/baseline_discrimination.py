"""Where can ETAS-I and plain ETAS differ on a benchmark catalogue, and how much evidence is there?

Development periods only (auxiliary, training, validation). Every entry point refuses a
catalogue holding an event at or after the dataset's ``testing_start``. No model is fitted or
scored: these are counts and time intervals computed from the catalogue and a *declared* Mc(t)
law (:data:`rupture.domain.completeness.HELMSTETTER_2006`, ADR-0066).

Run::

    rupture catalog fetch-earthquakenpp all
    python -m rupture.pipelines.baseline_discrimination --local-root data/raw/earthquakenpp \
        --out docs/evidence/dense_benchmark_discrimination.json

``--local-root`` also accepts a clone of EarthquakeNPP. Without it the pinned files are fetched
(and sha256-checked) from GitHub. No benchmark file is in this repository apart from one slice.

Definitions used in the output, for a period ``[a, b)``:

``hours_raised``
    Total length of the union of ``[t_j, t_j + influence_days(m_j))`` over every earlier or
    in-period event ``j``, clipped to the period: the time during which the law puts Mc(t) above
    the dataset's background Mc.
``share_events_raised``
    Fraction of the period's events whose own Mc(t), imposed by strictly earlier events, exceeds
    background.
``share_events_removed``
    Fraction that the ETAS-I adapter's cut would drop and plain ETAS would keep:
    binned magnitude below Mc(t) snapped up onto the ``delta_m`` grid. This is the direct measure
    of how different the two likelihoods are.
``retention``
    Among events with raised Mc(t): how often one *below* Mc(t) is recorded, relative to one at or
    above it. Each recorded event is below the curve with probability
    ``q = r p / (1 - p + r p)``, where ``p`` is the Gutenberg-Richter share of magnitudes under its
    own Mc(t); ``retention`` is the maximum-likelihood ``r`` with its 95 percent profile-likelihood
    interval. 0: nothing below the curve is recorded. 1: no censoring is visible. It is *relative*:
    events also lost above the curve raise it. It assumes one ``r`` at every depth below the curve,
    events independent of each other (they are clustered, so the interval is too narrow) and a
    known b. The interval does not include the uncertainty or the choice of b, so ``r`` is given
    twice: with b fitted to events with Mc(t) at background (``b_quiet``), and with b fitted to how
    far events during raised times exceed their own Mc(t) (``b_above_curve``). ``r`` is not the
    count below the curve over ``sum p``: that reads ``r / (1 - p + r p)``, close to 1 whenever
    ``p`` is.
``sequences``
    A counting rule of this repository, not a declustering method from the literature: take
    events with ``m >= m0`` from largest to smallest and count one unless it lies within
    ``radius_km`` and ``days`` of one already counted.
``kish``
    ``(sum n_i)^2 / sum n_i^2`` over consecutive windows of fixed length, as in
    :mod:`rupture.scoring.blocks`.
``kish_removed``
    The same, counting only removed events: how many independent windows carry the events on
    which the two baselines disagree.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections.abc import Callable, Sequence
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from rupture.adapters.catalogs.earthquakenpp import (
    DATASETS,
    PINNED_COMMIT,
    EarthquakeNppDataset,
    EarthquakeNppSource,
)
from rupture.domain import HELMSTETTER_2006, Catalog, StaiCoefficients, stai_mc_current
from rupture.pipelines.completeness import InsufficientDataError, b_value_aki

FloatArray = npt.NDArray[np.float64]

KISH_WINDOW_DAYS: tuple[float, ...] = (1.0, 30.0)
SEQUENCE_RULES: tuple[tuple[float, float], ...] = ((50.0, 10.0), (100.0, 30.0), (200.0, 90.0))
FIXED_SEQUENCE_M0: tuple[float, ...] = (5.0, 6.0)
BLINDING_OFFSET = 3.5
"""``m0 = Mc + 3.5``: under Helmstetter et al. (2006) such an event raises Mc(t) for ~1.1 h."""
EARTH_RADIUS_KM = 6371.0
CHI2_95_1DF = 3.841458820694124
"""95th percentile of chi-square with one degree of freedom."""


class PeriodLeakError(ValueError):
    """A catalogue handed to this analysis reaches the test period."""


def _require_development(catalog: Catalog, spec: EarthquakeNppDataset) -> None:
    last = catalog.max_origin_time()
    if last is not None and last >= spec.testing_start:
        msg = f"{spec.name}: event at {last.isoformat()} is in the test period"
        raise PeriodLeakError(msg)


def _arrays(catalog: Catalog, origin: datetime) -> tuple[FloatArray, ...]:
    events = sorted(catalog.events, key=lambda e: (e.origin_time, e.id))
    days = np.array([(e.origin_time - origin) / timedelta(days=1) for e in events], dtype=float)
    mags = np.array([e.magnitude.value for e in events], dtype=float)
    lons = np.array([e.longitude for e in events], dtype=float)
    lats = np.array([e.latitude for e in events], dtype=float)
    return days, mags, lons, lats


def snapped_mc(raw: FloatArray, delta_m: float) -> FloatArray:
    """Mc(t) snapped up onto the magnitude grid, as ``MizrahiETAS._mc_current`` does."""
    return np.asarray(np.ceil(raw / delta_m - 1e-9) * delta_m, dtype=np.float64)


def binned(mags: FloatArray, delta_m: float) -> FloatArray:
    """Half-up binning, as ``etas.inversion`` applies before it cuts."""
    return np.asarray(np.floor(mags / delta_m + 0.5 + 1e-9) * delta_m, dtype=np.float64)


def raised_intervals(
    days: FloatArray,
    mags: FloatArray,
    background_mc: float,
    coefficients: StaiCoefficients = HELMSTETTER_2006,
) -> FloatArray:
    """Disjoint ``[start, end)`` intervals (days) on which Mc(t) exceeds ``background_mc``."""
    if days.size == 0:
        return np.zeros((0, 2))
    order = np.argsort(days, kind="stable")
    start = days[order]
    end = start + coefficients.influence_days(mags[order], background_mc)
    reach = np.maximum.accumulate(end)
    new = np.empty(start.size, dtype=bool)
    new[0] = True
    new[1:] = start[1:] > reach[:-1]
    first = np.flatnonzero(new)
    last = np.append(first[1:], start.size) - 1
    return np.column_stack([start[first], reach[last]])


def clip_intervals(intervals: FloatArray, a: float, b: float) -> FloatArray:
    lo = np.maximum(intervals[:, 0], a)
    hi = np.minimum(intervals[:, 1], b)
    keep = hi > lo
    return np.column_stack([lo[keep], hi[keep]])


def kish_effective_n(counts: Sequence[int] | npt.NDArray[np.int64]) -> float:
    """``(sum n)^2 / sum n^2``; 0 when there are no events."""
    arr = np.asarray(counts, dtype=float)
    total = float(arr.sum())
    if total == 0:
        return 0.0
    return total**2 / float((arr**2).sum())


def window_evidence(days: FloatArray, a: float, b: float, window_days: float) -> dict[str, Any]:
    """Event counts in consecutive windows of ``[a, b)`` and what they are worth by Kish."""
    n_windows = math.ceil((b - a) / window_days)
    inside = days[(days >= a) & (days < b)]
    index = np.minimum(((inside - a) // window_days).astype(np.int64), n_windows - 1)
    counts = np.bincount(index, minlength=n_windows)
    total = int(counts.sum())
    return {
        "window_days": window_days,
        "n_windows": n_windows,
        "n_windows_with_events": int((counts > 0).sum()),
        "kish_effective_windows": kish_effective_n(counts),
        "largest_window_share": float(counts.max() / total) if total else None,
    }


def _distance_km(lon: float, lat: float, lons: FloatArray, lats: FloatArray) -> FloatArray:
    p1, p2 = math.radians(lat), np.radians(lats)
    h = (
        np.sin((p2 - p1) / 2) ** 2
        + math.cos(p1) * np.cos(p2) * np.sin(np.radians(lons - lon) / 2) ** 2
    )
    return np.asarray(2 * EARTH_RADIUS_KM * np.arcsin(np.sqrt(h)), dtype=np.float64)


def independent_sequences(
    days: FloatArray,
    mags: FloatArray,
    lons: FloatArray,
    lats: FloatArray,
    *,
    m0: float,
    radius_km: float,
    window_days: float,
) -> int:
    """Greedy largest-first count of events ``>= m0`` not near a larger counted one."""
    index = np.flatnonzero(mags >= m0 - 1e-9)
    index = index[np.lexsort((days[index], -mags[index]))]
    kept: list[int] = []
    for i in index:
        if kept:
            k = np.array(kept)
            near = (np.abs(days[k] - days[i]) <= window_days) & (
                _distance_km(float(lons[i]), float(lats[i]), lons[k], lats[k]) <= radius_km
            )
            if near.any():
                continue
        kept.append(int(i))
    return len(kept)


def _bisect(is_left: Callable[[float], bool], lo: float = -30.0, hi: float = 30.0) -> float:
    """``exp(x)`` at the point of ``[lo, hi]`` where ``is_left(exp(x))`` turns false."""
    for _ in range(100):
        mid = (lo + hi) / 2
        if is_left(math.exp(mid)):
            lo = mid
        else:
            hi = mid
    return math.exp(lo)


def retention_mle(
    below: npt.NDArray[np.bool_], p_below: FloatArray
) -> tuple[float | None, list[float | None]]:
    """Maximum-likelihood ``r`` and its 95 percent profile-likelihood interval.

    ``below[i]`` says whether recorded event ``i`` lies under its own threshold and ``p_below[i]``
    (in ``(0, 1)``) the share of a complete catalogue's magnitudes that would. ``None`` stands for
    an unbounded value: every recorded event is under its threshold.
    """
    n, n_below = below.size, int(below.sum())

    def expected(r: float) -> float:
        return float((r * p_below / (1.0 - p_below + r * p_below)).sum())

    def loglik(r: float) -> float:
        own = n_below * math.log(r) if n_below else 0.0
        return own - float(np.log(1.0 - p_below + r * p_below).sum())

    r_hat: float | None = None
    if n_below == 0:
        r_hat = 0.0
    elif n_below < n:
        r_hat = _bisect(lambda r: expected(r) < n_below)
    # With no finite maximum, the top is the limit of loglik as r grows without bound.
    top = -float(np.log(p_below).sum()) if r_hat is None else loglik(r_hat)
    floor = top - CHI2_95_1DF / 2
    peak = math.log(r_hat) if r_hat else None

    if n_below == 0:
        lower: float | None = 0.0
    else:
        lower = _bisect(lambda r: loglik(r) < floor, hi=30.0 if peak is None else peak)
    upper: float | None = None
    if n_below < n:
        upper = _bisect(lambda r: loglik(r) >= floor, lo=-30.0 if peak is None else peak)
    return r_hat, [lower, upper]


def retention(
    mags: FloatArray, raw_mc: FloatArray, *, mc: float, resolution: float, delta_m: float
) -> dict[str, Any]:
    """Relative retention of events below Mc(t); see the module docstring.

    Where the file extends below ``mc``, the ETAS cut keeps events from ``mc - delta_m / 2``, so
    that is the lower edge of the magnitude distribution, for b and for ``p`` alike.
    """
    floor = mc - delta_m / 2 if bool((mags < mc - resolution / 2).any()) else mc
    lower = floor - resolution / 2
    raised = raw_mc > mc + 1e-9
    out: dict[str, Any] = {
        "lower_magnitude": floor,
        "n_raised": int(raised.sum()),
        "observed_below": int((mags[raised] < raw_mc[raised] - 1e-9).sum()),
        "b_quiet": None,
        "n_quiet": None,
        "retention": None,
        "interval_95": None,
        "b_above_curve": None,
        "n_above_curve": None,
        "retention_at_b_above_curve": None,
        "interval_95_at_b_above_curve": None,
    }
    try:
        b_quiet, _, n_quiet = b_value_aki(mags[~raised], floor, delta_m=resolution)
    except InsufficientDataError:
        return out
    out.update(b_quiet=b_quiet, n_quiet=n_quiet)
    if not raised.any():
        return out

    observed = mags[raised]
    below = observed < raw_mc[raised] - 1e-9
    # A recorded (rounded) magnitude is under the curve iff the true one is under this edge.
    edge = snapped_mc(raw_mc[raised], resolution) - resolution / 2
    excess = observed[~below] - edge[~below]
    out["n_above_curve"] = int(excess.size)

    def fit(b: float, suffix: str) -> None:
        p_below = 1.0 - 10.0 ** (-b * (edge - lower))
        r_hat, interval = retention_mle(below, p_below)
        out[f"retention{suffix}"] = r_hat
        out[f"interval_95{suffix}"] = interval

    fit(b_quiet, "")
    if excess.size >= 2 and float(excess.mean()) > 0:
        out["b_above_curve"] = math.log10(math.e) / float(excess.mean())
        fit(out["b_above_curve"], "_at_b_above_curve")
    return out


def analyse_period(
    catalog: Catalog,
    spec: EarthquakeNppDataset,
    start: datetime,
    end: datetime,
    *,
    coefficients: StaiCoefficients = HELMSTETTER_2006,
) -> dict[str, Any]:
    """Every figure for targets in ``[start, end)``, with all earlier events as triggers."""
    _require_development(catalog, spec)
    if end > spec.testing_start:
        msg = f"{spec.name}: period ends {end.isoformat()}, inside the test period"
        raise PeriodLeakError(msg)
    origin = spec.auxiliary_start
    days, mags, lons, lats = _arrays(catalog.between(origin, end), origin)
    a = (start - origin) / timedelta(days=1)
    b = (end - origin) / timedelta(days=1)
    target = (days >= a) & (days < b)
    n = int(target.sum())
    if n == 0:
        msg = f"{spec.name}: no events in [{start.isoformat()}, {end.isoformat()})"
        raise ValueError(msg)

    raw = stai_mc_current(days, mags, background_mc=spec.mc, coefficients=coefficients)
    removed = binned(mags, spec.delta_m) < snapped_mc(raw, spec.delta_m) - 1e-9
    intervals = clip_intervals(raised_intervals(days, mags, spec.mc, coefficients), a, b)
    lengths = intervals[:, 1] - intervals[:, 0]
    hours = float(lengths.sum() * 24.0)

    sequences = []
    for label, m0 in (
        *((f"M>={m:g}", m) for m in FIXED_SEQUENCE_M0),
        (f"M>=Mc+{BLINDING_OFFSET}", spec.mc + BLINDING_OFFSET),
    ):
        sequences.append(
            {
                "threshold": label,
                "m0": m0,
                "by_rule": {
                    f"{r:g}km/{d:g}d": independent_sequences(
                        days[target],
                        mags[target],
                        lons[target],
                        lats[target],
                        m0=m0,
                        radius_km=r,
                        window_days=d,
                    )
                    for r, d in SEQUENCE_RULES
                },
            }
        )

    return {
        "start": start.isoformat(),
        "end": end.isoformat(),
        "n_events": n,
        "period_hours": (b - a) * 24.0,
        "hours_raised": hours,
        "share_time_raised": hours / ((b - a) * 24.0),
        "episodes_over_1h": int((lengths >= 1.0 / 24.0).sum()),
        "episodes_over_1d": int((lengths >= 1.0).sum()),
        "n_events_raised": int((raw[target] > spec.mc + 1e-9).sum()),
        "share_events_raised": float((raw[target] > spec.mc + 1e-9).mean()),
        "n_events_removed": int(removed[target].sum()),
        "share_events_removed": float(removed[target].mean()),
        "retention": retention(
            mags[target],
            raw[target],
            mc=spec.mc,
            resolution=spec.magnitude_resolution,
            delta_m=spec.delta_m,
        ),
        "sequences": sequences,
        "kish": [window_evidence(days[target], a, b, w) for w in KISH_WINDOW_DAYS],
        "kish_removed": [
            window_evidence(days[target & removed], a, b, w) for w in KISH_WINDOW_DAYS
        ],
    }


def analyse(catalog: Catalog, spec: EarthquakeNppDataset) -> dict[str, Any]:
    """Training+validation, and validation alone (the nearest thing to an unseen period)."""
    _require_development(catalog, spec)
    return {
        "mc": spec.mc,
        "delta_m": spec.delta_m,
        "synthetic": spec.synthetic,
        "n_development_events": len(catalog),
        "training_and_validation": analyse_period(
            catalog, spec, spec.training_start, spec.testing_start
        ),
        "validation": analyse_period(catalog, spec, spec.validation_start, spec.testing_start),
    }


def match_share(
    a: Catalog, b: Catalog, *, tolerance_s: float = 2.0, tolerance_km: float = 20.0
) -> float | None:
    """Share of ``a``'s events with an event in ``b`` within both tolerances. Same quake, twice."""
    if len(a) == 0 or len(b) == 0:
        return None
    origin = datetime.fromisoformat("1970-01-01T00:00:00+00:00")
    da, _, lona, lata = _arrays(a, origin)
    db, _, lonb, latb = _arrays(b, origin)
    ta, tb = da * 86400.0, db * 86400.0
    lo = np.searchsorted(tb, ta - tolerance_s, side="left")
    hi = np.searchsorted(tb, ta + tolerance_s, side="right")
    hits = 0
    for i in np.flatnonzero(hi > lo):
        near = _distance_km(
            float(lona[i]), float(lata[i]), lonb[lo[i] : hi[i]], latb[lo[i] : hi[i]]
        )
        hits += bool((near <= tolerance_km).any())
    return hits / len(a)


def synthetic_removals(
    complete: Catalog, incomplete: Catalog, spec: EarthquakeNppDataset
) -> dict[str, Any]:
    """SYNTHETIC ground truth: which events upstream's own incompleteness filter removed,
    and how many of them the Helmstetter curve would also have called undetectable.

    ``relative_retention_true`` is what :func:`retention` estimates: the share kept of events
    below the curve over the share kept of events at or above it while Mc(t) is raised.
    """
    _require_development(complete, spec)
    _require_development(incomplete, spec)
    origin = spec.auxiliary_start
    kept_ids = {e.source_event_id for e in incomplete.events}
    window = complete.between(spec.training_start, spec.testing_start)
    gone = [e for e in window.events if e.source_event_id not in kept_ids]
    days, mags, _, _ = _arrays(complete, origin)
    raw = stai_mc_current(days, mags, background_mc=spec.mc)
    ordered = sorted(complete.events, key=lambda e: (e.origin_time, e.id))
    below = {
        e.source_event_id
        for e, m, mc_t in zip(ordered, mags, raw, strict=True)
        if m < snapped_mc(np.array([mc_t]), spec.delta_m)[0] - 1e-9
    }
    flagged = {e.source_event_id for e in window.events} & below
    gone_ids = {e.source_event_id for e in gone}
    both = gone_ids & flagged
    raised = {
        e.source_event_id for e, mc_t in zip(ordered, raw, strict=True) if mc_t > spec.mc + 1e-9
    }
    above = ({e.source_event_id for e in window.events} & raised) - flagged
    kept_below = 1 - len(both) / len(flagged) if flagged else None
    kept_above = 1 - len(above & gone_ids) / len(above) if above else None
    relative = kept_below / kept_above if kept_below is not None and kept_above else None
    return {
        "label": "synthetic",
        "n_events": len(window),
        "n_removed_upstream": len(gone),
        "share_removed_upstream": len(gone) / len(window) if len(window) else None,
        "n_below_helmstetter": len(flagged),
        "n_both": len(both),
        "n_above_curve_raised": len(above),
        "n_above_curve_raised_removed": len(above & gone_ids),
        "share_kept_below_curve": kept_below,
        "share_kept_above_curve": kept_above,
        "relative_retention_true": relative,
    }


OVERLAP_PAIRS: tuple[tuple[str, str], ...] = (
    ("WHITE_06", "SanJac_10"),
    ("SanJac_10", "WHITE_06"),
    ("SCEDC_25", "ComCat_25"),
)


def run(names: Sequence[str], *, local_root: Path | None, cache_dir: Path | None) -> dict[str, Any]:
    catalogs: dict[str, Catalog] = {}
    for name in names:
        catalogs[name] = EarthquakeNppSource(
            name, local_root=local_root, cache_dir=cache_dir
        ).load_development()

    out: dict[str, Any] = {
        "protocol": "development periods only; no model fitted or scored",
        "earthquakenpp_commit": PINNED_COMMIT,
        "mc_law": HELMSTETTER_2006.model_dump(mode="json"),
        "datasets": {n: analyse(c, DATASETS[n]) for n, c in catalogs.items()},
        "overlap": [],
    }
    for first, second in OVERLAP_PAIRS:
        if first not in catalogs or second not in catalogs:
            continue
        sa, sb = DATASETS[first], DATASETS[second]
        start = max(sa.training_start, sb.training_start)
        end = min(sa.testing_start, sb.testing_start)
        a = catalogs[first].between(start, end)
        out["overlap"].append(
            {
                "of": first,
                "found_in": second,
                "start": start.isoformat(),
                "end": end.isoformat(),
                "n_events": len(a),
                "share": match_share(a, catalogs[second].between(start, end)),
            }
        )
    pair = ("synthetic_California_25", "synthetic_incomplete_California_25")
    if all(p in catalogs for p in pair):
        out["synthetic_ground_truth"] = synthetic_removals(
            catalogs[pair[0]], catalogs[pair[1]], DATASETS[pair[0]]
        )
    return out


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--local-root", type=Path, default=None)
    parser.add_argument("--cache-dir", type=Path, default=None)
    parser.add_argument("--datasets", nargs="*", default=list(DATASETS))
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)
    result = run(args.datasets, local_root=args.local_root, cache_dir=args.cache_dir)
    text = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.out is None:
        sys.stdout.write(text)
    else:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
