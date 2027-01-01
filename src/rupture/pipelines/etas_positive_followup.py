"""Post hoc, for ADR-0107: a positive fit against plain ETAS told a **wrong** curve. **SYNTHETIC.**

In no plan. ADR-0103 found, while the declared run was waiting, that plain ETAS fitted with the
curve (E0) does better than ETAS-I. So the rival of a fit that needs no curve is E0 told a curve
0.3 wrong, which the declared run did not fit. ADR-0103's runner did, on the same catalogues of
worlds A and P (0 to 24). Those stored fits are read and scored here; nothing is fitted::

    python -m rupture.pipelines.etas_positive_followup \\
        --work DIR --fitted-recovery DIR --out FILE
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np

from rupture.pipelines.etas_positive import (
    END,
    FAST,
    RIGHT,
    SPLIT,
    Seen,
    draw,
    gross,
    read,
    readable,
)
from rupture.pipelines.etas_positive_judge import JUDGED, against, bias, errors, gain, in_errors
from rupture.scoring.recorded_event.gradient import from_unconstrained, to_unconstrained
from rupture.scoring.recorded_event.model import plain_etas
from rupture.scoring.recorded_event.score import evaluate

WRONG = {"E0 low": "low", "E0 high": "high"}


def with_wrong_curves(unit: dict[str, Any], world: str, index: int, theirs: Path) -> dict[str, Any]:
    """The unit with E0 under the two wrong curves, in the form of its own fits."""
    made = json.loads((theirs / f"wrong-{world}-{index:03d}.json").read_text(encoding="utf-8"))
    cat = draw(world, index)
    truth = readable(to_unconstrained(cat.setup.parameters), cat.setup.law)
    rows = Seen(cat, (SPLIT, END)).under(RIGHT)
    for name, curve in WRONG.items():
        x = made[curve]["fits"]["E0"]["x"]
        got = readable(x, cat.setup.law)
        error = {k: got[k] - truth[k] for k in truth}
        unit["fits"][name] = {"x": x, "failure": None, "error": error}
        table = evaluate(
            plain_etas(from_unconstrained(x)[0]), rows.catalogue, rows.law, rows.steps,
            rows.geometry, [(SPLIT, END)], options=FAST,
        )  # fmt: skip
        unit["later"]["curve"][name] = gross(table)
    return unit


def same_fits(unit: dict[str, Any], world: str, index: int, theirs: Path) -> dict[str, float]:
    """How far E0 and E1 here end from ADR-0103's, which began from two starts."""
    made = json.loads((theirs / f"fitted-{world}-{index:03d}.json").read_text(encoding="utf-8"))
    return {
        part: max(
            abs(unit[part][n]["score"] - made[part][n]["score"])
            if part == "fits"
            else abs(unit[part]["curve"][n]["score"] - made[part][n]["score"])
            for n in ("E0", "E1")
        )
        for part in ("fits", "later")
    }


def follow_up(work: Path, theirs: Path) -> dict[str, Any]:
    out: dict[str, Any] = {
        "label": "SYNTHETIC",
        "what": "ADR-0107, post hoc: a positive fit against plain ETAS told a wrong curve",
        "worlds": {},
    }
    for world in ("A", "P"):
        indices = sorted(int(p.stem[-3:]) for p in theirs.glob(f"wrong-{world}-*.json"))
        units, apart = [], []
        for i in indices:
            unit = read(work / f"{world}-{i:03d}.json")
            apart.append(same_fits(unit, world, i, theirs))
            units.append(with_wrong_curves(unit, world, i, theirs))
        out["worlds"][world] = {
            "catalogues": indices,
            "largest_difference_from_ADR_0103": {
                k: max(a[k] for a in apart) for k in ("fits", "later")
            },
            "errors": {n: {k: bias(errors(units, n, k)) for k in JUDGED} for n in WRONG},
            "less_biased": {
                f"{m} against {r}": against(units, m, r) for m in ("P1", "P2") for r in WRONG
            },
            "gain": {f"{m} over {r}": gain(units, m, r) for m in ("P1", "P2") for r in WRONG},
            "each": {
                n: [
                    {"x": u["fits"][n]["x"], "error": u["fits"][n]["error"]}
                    | u["later"]["curve"][n]
                    for u in units
                ]
                for n in WRONG
            },
        }
    parents: dict[str, Any] = {}
    for world in ("A", "P", "B"):
        units = [read(p) for p in sorted(work.glob(f"{world}-*.json"))]
        units = [u for u in units if "P1 true" in u["fits"]]
        parents[world] = {
            k: in_errors(np.asarray(errors(units, "P1", k) - errors(units, "P1 true", k)))
            for k in JUDGED
        }
    return out | {"cost_of_undetected_parents": parents}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--fitted-recovery", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    given = parser.parse_args(argv)
    found = follow_up(given.work, given.fitted_recovery)
    given.out.write_text(json.dumps(found, indent=1, allow_nan=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
