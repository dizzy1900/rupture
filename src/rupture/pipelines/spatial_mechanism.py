"""SYNTHETIC, written after the result: why new clusters do not follow the window's own forecast.

    python -m rupture.pipelines.spatial_mechanism > docs/evidence/spatial_first_events.json

It judges nothing. On fresh schedules, with the pair ``tie_width`` of the spatial calibration, it
gives the mean clipped score of all target events, of the first one of each window, and of those
whose parent came before the window or inside it. The tie makes the first of these means 0 but for
the error of the fast forecast.

Two parts answer the review. ``etas_i_gain`` puts ETAS-I in the right and gives its mean log ratio
over ETAS by the same groups. ``every_event_independent`` is the ceiling of CEIL-S if each target
event, and not each cluster, were its own draw from the map: more evidence than the data can hold.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

from rupture.pipelines.spatial_bed_s import PAIRS, BedS
from rupture.pipelines.spatial_sizes import (
    BURN_IN_DAYS,
    WINDOW_DAYS,
    schedules,
    setting,
    window_of,
)
from rupture.pipelines.spatial_units import BEDS, VARIANTS, Engine
from rupture.scoring.calibration import spatial_votes as votes

SCHEDULES, SEED = 60, 31
SCHEDULES_GAIN = 250
SCHEDULE_OF_THE_DRAFT = 66
"""Target events of the real Nepal schedule, as the drafted registration states them."""
CONFIGS = ("nepal/aftershock_1h", "turkiye/aftershock_1h")


def scores(bed: BedS, variant: str, pair: str, n: int, clip: float) -> dict[str, list[list[float]]]:
    """Per schedule, the scores of each group of events."""
    rng = np.random.default_rng(SEED)
    out: dict[str, list[list[float]]] = {k: [] for k in ("all", "first", "old", "new")}
    for events in schedules(bed.truth, variant, n, SEED):
        blocks = (bed.block(rng), bed.block(rng))
        window = window_of(events)
        cell = bed.truth.lattice.cell_indices(events.longitude, events.latitude)
        target = (window >= 0) & (events.magnitude >= bed.truth.target_edge) & (cell >= 0)
        held: dict[str, list[float]] = {k: [] for k in out}
        for w in np.unique(window[target]):
            pairs, _ = bed.forecasts(events, int(w), blocks)
            a, b = pairs[PAIRS.index(pair)]
            here = np.flatnonzero(target & (window == w))
            here = here[np.argsort(events.time[here], kind="stable")]
            s = np.clip(np.log(a / b), -clip, clip)[cell[here]]
            parent = events.parent[here]
            issue = BURN_IN_DAYS + WINDOW_DAYS * w
            old = (parent < 0) | (events.time[np.maximum(parent, 0)] < issue)
            groups = {"all": s, "first": s[:1], "old": s[old], "new": s[~old]}
            for name, values in groups.items():
                held[name] += [float(v) for v in values]
        for name, values in held.items():
            out[name].append(values)
    return out


def every_event_independent(engine: Engine) -> dict[str, dict[str, float]]:
    """Per cent of schedules in which the best test finds the right law, by size and schedule."""
    limits = engine.frozen.raw["limits"]["ceiling"]
    means = {
        f"{bed}/W{n}": float(engine.frozen.means(bed, n).sum()) for bed in BEDS for n in (55, 110)
    }
    means["66 events, as in the drafted Nepal registration"] = SCHEDULE_OF_THE_DRAFT
    out: dict[str, dict[str, float]] = {}
    for law in (*(f"nepal_etas_i/{v}" for v in VARIANTS), "normal/0.05"):
        for name, mean in means.items():
            rngs = [np.random.default_rng([SEED, k]) for k in (0, 1)]
            upper, _ = votes.ceiling(engine.laws[law], mean, limits, rngs)
            out.setdefault(law, {})[name] = round(100.0 * upper / limits["world1"], 1)
    return out


def mean_and_error(groups: list[list[float]]) -> dict[str, float]:
    """Mean over events, with a standard error that takes a schedule as the unit."""
    total = np.array([sum(g) for g in groups])
    count = np.array([len(g) for g in groups])
    mean = float(total.sum() / count.sum())
    spread = float(np.std(total - mean * count, ddof=1) / np.sqrt(count.size) / count.mean())
    return {"mean": round(mean, 5), "standard_error": round(spread, 5), "events": int(count.sum())}


def main() -> int:
    engine = Engine(Path())
    names = {
        "all": "all target events",
        "first": "first target event of a window",
        "old": "no parent, or a parent before the window",
        "new": "parent inside the window",
    }

    def table(got: dict[str, list[list[float]]]) -> dict[str, dict[str, float]]:
        return {names[k]: mean_and_error(v) for k, v in got.items()}

    clip = engine.frozen.clip
    gain = BedS(engine.frozen, setting(Path(), "nepal_etas_i"), setting(Path(), "nepal_etas"))
    body = {
        "label": "SYNTHETIC",
        "judges": "nothing; written after the result",
        "pair": "tie_width: positive favours the narrow forecast",
        "schedules": SCHEDULES,
        "seed": SEED,
        "mean_clipped_score": {
            c: table(scores(engine.bed_s(c), c.partition("/")[2], "tie_width", SCHEDULES, clip))
            for c in CONFIGS
        },
        "etas_i_gain": {
            "schedules": SCHEDULES_GAIN,
            "mean_log_ratio": {
                v: table(scores(gain, v, "refit", SCHEDULES_GAIN, np.inf)) for v in VARIANTS
            },
        },
        "every_event_independent": every_event_independent(engine),
    }
    sys.stdout.write(json.dumps(body, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
