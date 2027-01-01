"""The published evidence of ADR-0106 holds the figures its page quotes, recounted from its units."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
NOTHING = ("M-R44", "M-R78", "E-R44", "E-R78", "B-R44", "B-R78")


@pytest.fixture(scope="module")
def evidence() -> dict[str, Any]:
    text = (ROOT / "docs/evidence/sequence_check.json").read_text(encoding="utf-8")
    made: dict[str, Any] = json.loads(text)
    return made


def _gains(evidence: dict[str, Any], cell: str, limit: str) -> tuple[float, list[float]]:
    units = [u for k, u in evidence["units"].items() if k.startswith(f"cat-{cell}-")]
    gain = [sum(u["limits"][limit]["gain"]) for u in units]
    n = [sum(u["targets"]) for u in units]
    return sum(gain) / sum(n), [g / k for g, k in zip(gain, n, strict=True)]


@pytest.mark.parametrize("limit", ["none", "0.98"])
def test_the_cells_say_what_their_units_say(evidence: dict[str, Any], limit: str) -> None:
    judged = evidence["limits"][limit]
    assert judged["T"] == 0.0045
    assert judged["outcome"] == "may be put to the owner"
    for cell in NOTHING:
        gain, each = _gains(evidence, cell, limit)
        held = judged["cells"][cell]
        assert len(each) == 21
        assert gain == pytest.approx(held["gain"], abs=1e-8)
        assert held["interval_95"][1] < judged["T"]
        assert held["verdict"] == "clearly smaller"


def test_the_figures_of_the_page(evidence: dict[str, Any]) -> None:
    singles = [g for c in NOTHING for g in _gains(evidence, c, "none")[1]]
    assert len(singles) == 126
    assert sum(g >= 0.0045 for g in singles) == 4
    assert sum(g >= 0.009 for g in singles) == 1
    effect, each = _gains(evidence, "P-R44", "none")
    assert round(effect, 4) == 0.0177
    assert (sum(g >= 0.0045 for g in each), sum(g <= 0 for g in each)) == (17, 3)


def test_every_mark_passed_and_nothing_is_real(evidence: dict[str, Any]) -> None:
    assert evidence["label"].startswith("SYNTHETIC")
    marks = {k: v["passed"] for k, v in evidence["marks"].items() if k != "code"}
    assert all(marks.values())
    assert set(marks) >= {"K1", "K2", "K3", "K4", "K5", "K6"}
