"""Which starts of the first fit are run, and in what order (ADR-0097).

The two that were chosen come first. More follow, one at a time, only while no two of the best
agree. Declared in ``experiments/_first-fit/synthetic-plan.md`` before the confirmation catalogues
were fitted, and judged on them by :func:`judge_order`, mark A4::

    python -m rupture.pipelines.first_fit_order EVIDENCE    # adds the verdict to first_fit_check's
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np

from rupture.pipelines.recorded_event_fit import SAME_MAXIMUM, score_of

ORDER: Mapping[str, str] = {"E0": "gpm", "E1": "gmp", "E2": "agbmp"}
FIRST = 2
RUN_AT_LEAST: Mapping[str, int] = {"E0": 2, "E1": 2, "E2": 5}
"""What the runner uses in place of ``FIRST``. All of E2's starts are run: on the catalogues of the
floors two of them agreed up to 39 nats below a third. Mark A4 was judged with ``FIRST``."""
MISSES, WORST_MISS, UNSETTLED = 1, 0.5, 1


def two_best_agree(fits: Mapping[str, Mapping[str, Any]]) -> bool:
    ends = sorted((score_of(f) for f in fits.values()), reverse=True)
    # Two failures are both minus infinity, and their difference is not a number.
    return len(ends) > 1 and bool(ends[0] - ends[1] <= SAME_MAXIMUM)


def next_start(
    order: str, done: Mapping[str, Mapping[str, Any]], at_least: int = FIRST
) -> str | None:
    """The start to run now, or None if two agree or none is left."""
    if len(done) >= at_least and two_best_agree(done):
        return None
    return next((name for name in order if name not in done), None)


def run_in_order(order: str, fits: Mapping[str, Mapping[str, Any]]) -> dict[str, Mapping[str, Any]]:
    """Those of ``fits``, all already made, that the order would have run."""
    done: dict[str, Mapping[str, Any]] = {}
    while (name := next_start(order, done)) is not None:
        done[name] = fits[name]
    return done


def judge_order(units: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Mark A4 for every model. ``o``, from the truth, counts in the best known score only."""
    out: dict[str, Any] = {}
    for model, order in ORDER.items():
        misses, passes, unsettled = [], [], 0
        for unit in units:
            fits = unit["fits"][model]
            done = run_in_order(order, fits)
            misses.append(max(map(score_of, fits.values())) - max(map(score_of, done.values())))
            passes.append(sum(f["evaluations"] for f in done.values()))
            unsettled += not two_best_agree(done)
        missed = [m for m in misses if m > SAME_MAXIMUM]
        out[model] = {
            "order": order,
            "misses": len(missed),
            "largest_miss_nats": max(missed, default=0.0),
            "no_two_agree": unsettled,
            "mean_passes": float(np.mean(passes)),
            "most_passes": max(passes),
            "passed": len(missed) <= MISSES
            and max(missed, default=0.0) < WORST_MISS
            and unsettled <= UNSETTLED,
        }
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="first_fit_order", description=__doc__)
    parser.add_argument("evidence", type=Path)
    path = parser.parse_args(argv).evidence
    evidence = json.loads(path.read_text(encoding="utf-8"))
    confirmation = [u for u in evidence["units"]["starts"] if u["index"] >= 24]
    evidence["order"] = judge_order(confirmation)
    path.write_text(json.dumps(evidence, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
