"""CI runs every part of the offline suite, and the parts leave no test out."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from tests.conftest import parse_shard, shard_of

CI = Path(__file__).resolve().parents[3] / ".github" / "workflows" / "ci.yml"


def test_ci_runs_every_shard_once() -> None:
    jobs = yaml.safe_load(CI.read_text(encoding="utf-8"))["jobs"]
    shards = [parse_shard(text) for text in jobs["tests"]["strategy"]["matrix"]["shard"]]
    parts = len(shards)
    assert sorted(shards) == [(k, parts) for k in range(1, parts + 1)]
    commands = [step.get("run", "") for step in jobs["tests"]["steps"]]
    assert any("make test" in c and "--shard ${{ matrix.shard }}" in c for c in commands)
    assert set(jobs["hazard-integration"]["needs"]) == {"offline", "tests"}


@pytest.mark.parametrize("parts", [1, 2, 3, 7])
def test_a_test_is_in_one_of_the_parts_that_run(parts: int) -> None:
    held = {shard_of(f"tests/unit/test_x.py::test_{i}", parts) for i in range(500)}
    assert held == set(range(1, parts + 1))


@pytest.mark.parametrize("text", ["0/3", "4/3", "1", "a/3", "1/0", "-1/3", "/3", ""])
def test_a_shard_that_does_not_exist_is_refused(text: str) -> None:
    with pytest.raises(pytest.UsageError, match="K/N"):
        parse_shard(text)
