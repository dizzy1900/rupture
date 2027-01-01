"""The figures ``docs/PREDICTABILITY_BUDGET.md`` quotes are the committed ones."""

from __future__ import annotations

import json
import re
from pathlib import Path
from statistics import fmean, stdev
from typing import Any

import pytest

DOCS = Path(__file__).resolve().parents[3] / "docs"
PAGE = (DOCS / "PREDICTABILITY_BUDGET.md").read_text(encoding="utf-8")


def held(name: str) -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads((DOCS / "evidence" / name).read_text(encoding="utf-8"))
    return loaded


FIRST, SECOND = held("predictability_budget.json"), held("predictability_budget_repaired.json")


def test_both_verdicts_are_the_ones_reported() -> None:
    assert FIRST["verdict"].startswith("no verdict")
    assert SECOND["verdict"] == "ETAS's own budget can be measured; what is left beyond ETAS cannot"
    assert not FIRST["not_run"]
    assert not SECOND["not_run"]


@pytest.mark.parametrize("law", ["N", "C"])
@pytest.mark.parametrize("size", [300, 1000, 3000])
def test_the_table_of_estimates_repeats(law: str, size: int) -> None:
    cell = SECOND["cells"][f"{law}-{size}"]
    shown = [
        "{:.2f} ({:.2f} to {:.2f})".format(
            *(cell[f"{name}-total"][k] for k in ("median_over_truth", "p05_over_truth",
                                                "p95_over_truth"))
        )
        for name in ("realised", "own_synthetics", "calculated")
    ]  # fmt: skip
    assert " | ".join(shown) in PAGE


def test_the_two_routes_as_shown() -> None:
    for mark in ("A1-N", "A2-N", "A1-C", "A2-C", "A1-T", "A1-M"):
        found = SECOND["part_a"][mark]
        row = (f"{found['calculated']:.3f} | {found['simulated']:.3f} "
               f"± {found['standard_error']:.3f} |")  # fmt: skip
        assert row in PAGE, mark


def test_the_failed_marks_are_reported_as_failed() -> None:
    part = SECOND["part_c"]
    assert part == FIRST["part_c"]
    assert [part[k]["passed"] for k in ("C1", "C2", "C3", "C4", "C5")] == [True, True] + 3 * [False]
    flags = [part["world_H"][s]["flags"] for s in ("1000", "3000")]
    assert [(f["flagged"], f["catalogues"]) for f in flags] == [(1, 40), (0, 12)]
    assert len(re.findall(r"\*\*failed\*\*", PAGE)) == 3


@pytest.mark.parametrize(
    ("cell", "shown"),
    [("fit-C-300", "0.125 ± 0.030 (0.187)"), ("fit-C-1000", "0.043 ± 0.017 (0.111)"),
     ("fit-C-3000", "0.012 ± 0.018 (0.070)"), ("fit-H-1000", "0.100 ± 0.019 (0.122)"),
     ("fit-H-3000", "0.088 ± 0.017 (0.058)"), ("half-C-1000", "2.38 ± 0.03 (0.153)")],
)  # fmt: skip
def test_realised_less_own_synthetics_is_shown_beside_the_true_gap(cell: str, shown: str) -> None:
    rows = [u for k, u in FIRST["per_catalogue"].items() if k.rsplit("-", 1)[0] == cell]
    over = [u["E0"]["gain"]["total"] - fmean(u["own"]["total"]) for u in rows]
    places = 2 if cell.startswith("half") else 3
    found = f"{fmean(over):.{places}f} ± {stdev(over) / len(over) ** 0.5:.{places}f}"
    assert f"{found} ({stdev(over):.3f})" == shown
    assert shown in PAGE
