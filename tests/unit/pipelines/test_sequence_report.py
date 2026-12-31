"""No outcome without the marks (ADR-0106), on numbers made up here."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from rupture.pipelines import sequence_check as check
from rupture.pipelines import sequence_report as report
from tests.unit.pipelines.test_sequence_check import _around, _cell, _world

GOOD = {m: {"passed": True} for m in ("K1", "K3", "K3_a_target_and_itself", "K4", "K5")}


@pytest.fixture
def work(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(check, "controls", lambda _: {"passed": True})
    _world(tmp_path)
    check.write(tmp_path / "marks.json", GOOD | {"code": check.code()})
    return tmp_path


def _outcome(work: Path, k2: str = "passed") -> str:
    made: dict[str, Any] = report.report(work, k2)
    return str(made["limits"]["none"]["outcome"])


def test_with_every_mark_passed_the_outcome_stands(work: Path) -> None:
    assert _outcome(work) == "may be put to the owner"


@pytest.mark.parametrize("mark", ["K1", "K3", "K5"])
def test_a_failed_or_absent_mark_takes_the_verdict_away(work: Path, mark: str) -> None:
    assert _outcome(work, "failed").startswith("no verdict: K2")
    check.write(work / "marks.json", GOOD | {"code": check.code(), mark: {"passed": False}})
    assert _outcome(work).startswith(f"no verdict: {mark}")
    check.write(work / "marks.json", GOOD | {"code": "0"})
    assert "other code" in _outcome(work)
    (work / "marks.json").unlink()
    assert _outcome(work).startswith("no verdict")


def test_too_few_catalogues_with_the_effect_leave_no_bar(work: Path) -> None:
    for i in range(10, check.COUNTED):
        (work / f"cat-{check.EFFECT}-{i:02d}.json").unlink()
    made = report.report(work, "passed")["limits"]["none"]
    assert made["T"] is None
    assert made["outcome"].startswith("not settled")


def test_a_rerun_that_was_not_done_is_said(work: Path) -> None:
    _cell(work, "E-R78", _around(0.006))
    made = report.report(work, "passed")["limits"]["none"]
    assert made["cells"]["E-R78"]["mean_base"] == "the rerun was not finished"
    assert made["outcome"] == "must not be made in this form"
