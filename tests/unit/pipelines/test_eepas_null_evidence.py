"""The figures ``docs/EEPAS_NULL.md`` quotes are the committed ones."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

DOCS = Path(__file__).resolve().parents[3] / "docs"
PAGE = (DOCS / "EEPAS_NULL.md").read_text(encoding="utf-8").replace("\u2212", "-")
HELD: dict[str, Any] = json.loads(
    (DOCS / "evidence" / "eepas_null.json").read_text(encoding="utf-8")
)
GAINS = HELD["gains"]


def spread(cell: dict[str, float]) -> str:
    return f"{cell['mean']:.2f} [{cell['p2.5']:.2f}, {cell['p97.5']:.2f}]"


def pair(key: str, name: str) -> str:
    cells = GAINS[key][name]
    return ", ".join(f"{cells[w]['mean']:.2f}".replace("-0.00", "0.00") for w in ("fit", "test"))


def test_the_failed_mark_withholds_every_verdict() -> None:
    assert [k for k, v in HELD["marks"].items() if not v["passed"]] == ["K6"]
    assert set(HELD["verdicts"].values()) == {"withheld: K6 failed"}
    assert not HELD["failed"]
    rules = HELD["by rule, before the marks are applied"]
    assert rules.pop("F") == "undecided"
    assert set(rules.values()) == {"could not settle it"}


@pytest.mark.parametrize("law", ["P", "C"])
@pytest.mark.parametrize("place", range(4))
def test_the_table_of_false_gains_repeats(law: str, place: int) -> None:
    cell = GAINS[f"{law}-{place}"]
    both = cell["reaching"]["both"]
    row = " | ".join(
        [
            "{fit[mean]:.2f} ({test[mean]:.2f})".format(**cell["PPE over SUP"]),
            spread(cell["EEPAS over PPE"]["fit"]),
            spread(cell["EEPAS over PPE"]["test"]),
            f"{both['hits']} of {both['worlds']} |",
        ]
    )
    assert row in PAGE


@pytest.mark.parametrize("place", range(4))
def test_the_table_of_sources_repeats(place: int) -> None:
    names = ("SMAP over PPE", "EEPAS over SMAP", "LETAS over SMAP")
    assert " | ".join(pair(f"C-{place}", n) for n in names) + " |" in PAGE


@pytest.mark.parametrize("place", range(4))
def test_the_table_of_power_repeats(place: int) -> None:
    cells = [HELD["power"][f"EEPAS over LETAS-M, {n} targets"][str(place)] for n in (10, 19, 40)]
    for cell in cells:
        shown = f"{100 * cell['power'] + 1e-9:.0f} % [{100 * cell['low'] + 1e-9:.0f}, "
        assert shown + f"{100 * cell['high'] + 1e-9:.0f}]" in PAGE
