"""Mark K5's recount agrees with the judge on development catalogues, and sees a spoiled number.

SYNTHETIC only: two catalogues of four worlds, indices 900 and 901, on the shortened clock.
"""

from __future__ import annotations

import importlib.util
import json
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from rupture.pipelines import magnitude_dependence_null as null
from rupture.pipelines import magnitude_dependence_null_judge as judge

PROGRAM = null.EXPERIMENT / "recount.py"
NAMES = ["A1", "R1", "R2b", "PR39b"]


@pytest.fixture(scope="module")
def recount() -> ModuleType:
    spec = importlib.util.spec_from_file_location("magnitude_dependence_recount", PROGRAM)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def run(tmp_path_factory: pytest.TempPathFactory) -> Path:
    folder = tmp_path_factory.mktemp("recount")
    raw = {
        "alpha_r": 1.6, "background": {"A0": 3.4, "R0": 3.4, "R39": 3.4}, "catalogues": 2,
        "worlds": NAMES, "worlds_with_arm_o": ["A1"], "fine": False,
    }  # fmt: skip
    settings, work = folder / "settings.json", folder / "work"
    settings.write_text(json.dumps(raw))
    work.mkdir()
    source, stamp = null.Catalogues(null.check_settings(), judged=False), null.stamp(settings)
    for i in (900, 901):
        for world in NAMES:
            record = null.make_result(i, world, source, arm_o=world == "A1", fine=False)
            (work / null.result_name(i, world)).write_text(json.dumps({"stamp": stamp, **record}))
    dev = {"K2": {"tests": [], "failed": [], "passed": True}}
    result = judge.judge(work, settings, dev, {"passed": True}, (900, 901))
    judge.write(result, folder / "evidence.json", folder / "rows.json.gz")
    return folder


def go(recount: ModuleType, run: Path, evidence: Path, *more: str) -> tuple[int, dict[str, Any]]:
    report = evidence.with_name(evidence.stem + "_report.json")
    arguments = ["--work", run / "work", "--settings", run / "settings.json",
                 "--evidence", evidence, "--out", report, *more]  # fmt: skip
    code = recount.main([str(a) for a in arguments])
    return code, json.loads(report.read_text())


def test_it_agrees_and_fills_only_its_slot(recount: ModuleType, run: Path) -> None:
    before = json.loads((run / "evidence.json").read_text())
    evidence = run / "filled.json"
    evidence.write_text(json.dumps(before, indent=1) + "\n")
    code, report = go(recount, run, evidence, "--write-k5")
    assert code == 0
    assert report["passed"]
    after = json.loads(evidence.read_text())
    assert after["marks"].pop("K5")["passed"] is True
    assert after["verdict"].pop("waiting for") == []
    before["marks"].pop("K5")
    before["verdict"].pop("waiting for")
    assert after == before  # development catalogues never get a verdict


def add(row: dict[str, Any], key: str, amount: float) -> None:
    row[key] += amount


@pytest.mark.parametrize(
    ("table", "spoil"),
    [
        ("gains", lambda e: add(e["gains"]["A1"]["C0"]["SM"]["total"], "mean", 1e-7)),
        ("claimed", lambda e: add(e["claimed"]["R2b"]["C1"]["sign count"], "count", 1)),
        ("marks.K3", lambda e: e["marks"]["K3"]["numbers"].pop("A1 T: slope")),
    ],
)
def test_one_spoiled_number_fails_its_table(
    recount: ModuleType, run: Path, table: str, spoil: Callable[[dict[str, Any]], Any]
) -> None:
    content = json.loads((run / "evidence.json").read_text())
    spoil(content)
    evidence = run / "spoiled.json"
    evidence.write_text(json.dumps(content))
    code, report = go(recount, run, evidence, "--write-k5")
    assert code == 1
    assert [k for k, v in report["tables"].items() if v["result"] == "FAIL"] == [table]
    assert json.loads(evidence.read_text()) == content


def test_the_slot_turns_a_waiting_verdict_into_a_verdict(
    recount: ModuleType, tmp_path: Path
) -> None:
    report = tmp_path / "report.json"
    report.write_text("{}")
    waiting = {"verdict": "only if K5 passes", "failed": [], "waiting for": ["K5"]}
    evidence: dict[str, Any] = {"marks": {"K5": {"passed": None}}, "verdict": waiting, "words": {}}
    recount.fill(evidence, report, ["gains"], {"words": "text"})
    assert evidence["verdict"] == {"verdict": "yes", "failed": [], "waiting for": []}
    assert evidence["marks"]["K5"]["recounted"] == ["gains"]
    assert evidence["words"] == {}


def test_words_at_256_are_those_of_amendment_2(recount: ModuleType) -> None:
    words = [recount.the_word(k, 256) for k in range(257)]
    assert words[0] == "not found in 256 tried"
    assert set(words[1:7]) == {"rare"}
    assert set(words[7:20]) == {"in between"}
    assert set(words[20:]) == {"reached"}
    assert recount.exact_limits(12, 256)[0] <= 0.03 < recount.exact_limits(13, 256)[0]
    assert recount.exact_limits(236, 256)[1] < 0.95 <= recount.exact_limits(237, 256)[1]
