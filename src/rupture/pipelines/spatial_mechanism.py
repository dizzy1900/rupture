"""SYNTHETIC, written after the result: why new clusters do not follow the window's own forecast.

    python -m rupture.pipelines.spatial_mechanism > docs/evidence/spatial_first_events.json

It judges nothing. On fresh schedules, with the pair ``tie_width`` of the spatial calibration, it
gives the mean clipped score of all target events, of the first one of each window, and of those
whose parent came before the window or inside it. The tie makes the first of these means 0 but for
the error of the fast forecast.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

from rupture.pipelines.spatial_bed_s import PAIRS
from rupture.pipelines.spatial_sizes import BURN_IN_DAYS, WINDOW_DAYS, schedules, window_of
from rupture.pipelines.spatial_units import Engine

SCHEDULES, SEED = 60, 31
CONFIGS = ("nepal/aftershock_1h", "turkiye/aftershock_1h")


def scores(engine: Engine, config: str) -> dict[str, list[list[float]]]:
    """Per schedule, the clipped scores of each group of events."""
    bed = engine.bed_s(config)
    rng = np.random.default_rng(SEED)
    out: dict[str, list[list[float]]] = {k: [] for k in ("all", "first", "old", "new")}
    for events in schedules(bed.truth, config.partition("/")[2], SCHEDULES, SEED):
        blocks = (bed.block(rng), bed.block(rng))
        window = window_of(events)
        cell = bed.truth.lattice.cell_indices(events.longitude, events.latitude)
        target = (window >= 0) & (events.magnitude >= bed.truth.target_edge) & (cell >= 0)
        held: dict[str, list[float]] = {k: [] for k in out}
        for w in np.unique(window[target]):
            pairs, _ = bed.forecasts(events, int(w), blocks)
            a, b = pairs[PAIRS.index("tie_width")]
            here = np.flatnonzero(target & (window == w))
            here = here[np.argsort(events.time[here], kind="stable")]
            s = np.clip(np.log(a / b), -bed.frozen.clip, bed.frozen.clip)[cell[here]]
            parent = events.parent[here]
            issue = BURN_IN_DAYS + WINDOW_DAYS * w
            old = (parent < 0) | (events.time[np.maximum(parent, 0)] < issue)
            groups = {"all": s, "first": s[:1], "old": s[old], "new": s[~old]}
            for name, values in groups.items():
                held[name] += [float(v) for v in values]
        for name, values in held.items():
            out[name].append(values)
    return out


def mean_and_error(groups: list[list[float]]) -> dict[str, float]:
    """Mean over events, with a standard error that takes a schedule as the unit."""
    total = np.array([sum(g) for g in groups])
    count = np.array([len(g) for g in groups])
    mean = float(total.sum() / count.sum())
    spread = float(np.std(total - mean * count, ddof=1) / np.sqrt(count.size) / count.mean())
    return {"mean": round(mean, 4), "standard_error": round(spread, 4), "events": int(count.sum())}


def main() -> int:
    engine = Engine(Path())
    names = {
        "all": "all target events",
        "first": "first target event of a window",
        "old": "no parent, or a parent before the window",
        "new": "parent inside the window",
    }
    body = {
        "label": "SYNTHETIC",
        "judges": "nothing; written after the result",
        "pair": "tie_width: positive favours the narrow forecast",
        "schedules": SCHEDULES,
        "seed": SEED,
        "mean_clipped_score": {
            config: {names[k]: mean_and_error(v) for k, v in scores(engine, config).items()}
            for config in CONFIGS
        },
    }
    sys.stdout.write(json.dumps(body, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
