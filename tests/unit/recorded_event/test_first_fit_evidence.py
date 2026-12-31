"""The committed evidence of ADR-0097 is SYNTHETIC and says what its own fits say."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from rupture.pipelines import first_fit_check as check
from rupture.pipelines import first_fit_order as order
from rupture.pipelines import first_fit_run as run

ROOT = Path(__file__).parents[3]


@pytest.fixture(scope="module")
def evidence() -> dict[str, Any]:
    path = ROOT / "docs/evidence/first_fit_synthetic.json"
    return dict(json.loads(path.read_text(encoding="utf-8")))


def test_every_unit_is_synthetic_and_present(evidence: dict[str, Any]) -> None:
    units = evidence["units"]
    assert [u["index"] for u in units["starts"]] == list(range(48))
    assert [u["index"] for u in units["floors"]] == list(check.FLOOR_CATALOGUES)
    everything = [u for part in units.values() for u in part]
    assert {u["label"] for u in everything} == {"SYNTHETIC"}
    assert {u["code"] for u in everything} == {evidence["code"]}


def test_every_verdict_follows_from_the_fits(evidence: dict[str, Any]) -> None:
    starts = evidence["units"]["starts"]
    first, second = starts[:24], starts[24:]
    choice = json.loads((ROOT / check.CHOICE).read_text(encoding="utf-8"))
    assert check.select(first) == evidence["selection"] == choice["selection"]
    assert {m: evidence["selection"][m]["chosen"] for m in check.MODELS} == choice["chosen"]
    assert check.confirm(second, choice["chosen"]) == evidence["confirmation"]
    assert order.judge_order(second) == evidence["order"]
    assert check.judge_floors(evidence["units"]["floors"]) == evidence["floors"]


def test_the_engine_check_is_about_this_evidence(evidence: dict[str, Any]) -> None:
    path = ROOT / "docs/evidence/first_fit_engine_change.json"
    found = json.loads(path.read_text(encoding="utf-8"))
    assert found["evidence_code"] == evidence["code"] != found["this_code"]
    assert found["R1"]["passed"]
    assert found["R2"]["passed"]


def test_no_ratio_the_runner_would_print_is_an_artefact(evidence: dict[str, Any]) -> None:
    """On the stored fits, by the runner's own rules. Before the limit of 5 spans, catalogue 1
    gave 1.6 to 1.9 in all three models, where the truth is 0.59."""
    scored = check.inputs_of(check.draw(1)[0])  # the law and the span are those of all 48
    printed = 0
    for unit in evidence["units"]["starts"]:
        true = run.in_units(np.append(unit["truth"][:9], 1.0), scored.law)[run.RATIO]
        for model, fits in unit["fits"].items():
            done: dict[str, Any] = {}
            todo = order.ORDER[model], done, order.RUN_AT_LEAST[model]
            while (name := order.next_start(*todo)) is not None:
                done[name] = fits[name]
            ratio = run.describe(model, done, scored).get("parameters", {}).get(run.RATIO)
            if ratio is not None:
                printed += 1
                assert ratio < run.DESIGN_BRANCHING
                assert 0.8 * true < ratio < 1.5 * true
    assert printed > 0
