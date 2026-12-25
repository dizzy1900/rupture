"""Documents that list the validation gates list all of them; ``GATES`` is the authority."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from rupture.validation.registry import GATES

ROOT = Path(__file__).resolve().parents[3]
WORDS = {9: "nine", 10: "ten", 11: "eleven", 12: "twelve", 13: "thirteen", 14: "fourteen"}


@pytest.mark.parametrize("name", ["CLAUDE.md", "CONTRIBUTING.md", "docs/ARCHITECTURE.md"])
def test_the_gate_list_is_the_registry(name: str) -> None:
    text = " ".join((ROOT / name).read_text(encoding="utf-8").split())
    listed = ", ".join(f"`{gate}`" for gate in GATES)
    assert listed in text, f"{name} does not list the {len(GATES)} gates as {listed}"
    assert re.search(rf"holds \**{WORDS[len(GATES)]}\b", text), f"{name} states another count"


def test_the_readme_count_is_the_registry_count() -> None:
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert f"**{WORDS[len(GATES)].capitalize()} validation gates**" in text
