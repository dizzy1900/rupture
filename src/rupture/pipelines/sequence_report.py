"""What the check of the sequence measurement found, or why there is no verdict (ADR-0106).

::

    python -m rupture.pipelines.sequence_report --work DIR --k2 passed --out FILE

SYNTHETIC only. The judging is :mod:`~rupture.pipelines.sequence_check`'s. This module, written
while the counted run was going on and before any result was seen, adds what two readers of the code
missed there: no outcome without the marks, no T from too few catalogues, a word when the rerun with
a mean base was not done, and the description of the plan's item 8. ``--k2`` says how the comparison
with the slow program, which is a test, ended at this code.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np

from rupture.pipelines.sequence_check import (
    COUNTED,
    EFFECT,
    LEAST,
    code,
    combine,
    read,
    rounded,
    there,
)

NEEDED = ("K1", "K2", "K3", "K3_a_target_and_itself", "K5", "K6")
REVIEW_BAR = 0.003
"""PROGRAMME_REVIEW section 4 proposed this bar for the upper end. It judges nothing here: the plan
was committed before the review was read."""


def failed_marks(marks: dict[str, Any]) -> list[str]:
    """Marks without which the plan gives no verdict."""
    bad = [m for m in NEEDED if not marks.get(m, {}).get("passed", False)]
    if marks.get("code") != code():
        bad.append("the marks were run on other code")
    return bad


def shares(units: Sequence[dict[str, Any]], limit: str) -> dict[str, Any]:
    """Item 8, over the catalogues of a cell: the largest sequence, and each one left out."""
    largest, low, high, medians = [], [], [], []
    for u in units:
        gain, n = np.array(u["limits"][limit]["gain"]), np.array(u["targets"], dtype=np.float64)
        total = float(gain.sum())
        others = n.sum() - n
        left = (total - gain)[others > 0] / others[others > 0]
        largest.append(float(gain[np.argmax(np.abs(gain))] / n.sum()))
        low.append(float(np.min(left, initial=np.inf)))
        high.append(float(np.max(left, initial=-np.inf)))
        medians.append(total / float(n.sum()))
    return {
        "median_catalogue": float(np.median(medians)),
        "largest_sequence_over_all_targets_median": float(np.median(largest)),
        "leaving_one_sequence_out_median_range": [float(np.median(low)), float(np.median(high))]
        if np.all(np.isfinite([*low, *high]))
        else None,
    }


def report(work: Path, k2: str) -> dict[str, Any]:
    made = combine(work)
    made["marks"]["K2"] = {"passed": k2 == "passed", "where": "tests/unit/recorded_event"}
    for name, unit in made["units"].items():  # so that K6 can be recomputed by a reader
        if name.startswith("cat-C-"):
            unit["control"] = read(work, name)["control"]
    bad = failed_marks(made["marks"])
    for limit, judged in made["limits"].items():
        for name, held in judged["cells"].items():
            units = [
                read(work, f"cat-{name}-{i:02d}")
                for i in range(COUNTED)
                if there(work, f"cat-{name}-{i:02d}")
            ]
            held.update(shares(units, limit))
            held["upper_end_under_the_reviews_0.003"] = held["interval_95"][1] < REVIEW_BAR
            if held.get("verdict") == "comparable" and "with_mean_base" not in held:
                held["mean_base"] = "the rerun was not finished"
        if judged["cells"].get(EFFECT, {}).get("catalogues", 0) < LEAST:
            judged |= {"T": None, "outcome": f"not settled: {EFFECT} was not run far enough"}
        if bad:
            judged["outcome"] = f"no verdict: {', '.join(bad)} failed or not run"
    assert math.isfinite(made["processor_hours"])
    return made


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sequence_report", description="SYNTHETIC")
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--k2", choices=("passed", "failed", "not run"), required=True)
    parser.add_argument("--out", type=Path, required=True)
    given = parser.parse_args(argv)
    text = json.dumps(rounded(report(given.work, given.k2)), allow_nan=False) + "\n"
    given.out.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
