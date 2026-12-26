"""The comparison rule of the ``etas`` pin regression, and the evidence it wrote."""

from __future__ import annotations

import copy
import json
from importlib.metadata import version
from typing import Any

import pytest

from rupture.adapters.forecasting.etas_mizrahi import ETAS_COMMIT
from rupture.pipelines import etas_pin_regression as pin
from tests.unit.catalogs.conftest import REPO_ROOT

EVIDENCE = REPO_ROOT / "docs" / "evidence" / "etas_pin_regression.json"


@pytest.fixture(scope="module")
def evidence() -> dict[str, Any]:
    out: dict[str, Any] = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    return out


def test_evidence_is_about_the_commit_in_use_and_two_versions(evidence: dict[str, Any]) -> None:
    assert evidence["pinned_commit"] == ETAS_COMMIT
    assert set(evidence["cases"]) == set(pin.CASES)
    for case in evidence["cases"].values():
        assert case["pinned"]["etas_version"] == version("etas")
        assert case["released"]["etas_version"] != case["pinned"]["etas_version"]
        assert case["pinned"]["counts"]["rows_under_raised_mc"] > 40
        # The verdict follows from the numbers beside it.
        assert pin.compare(case["pinned"], case["released"]) == case["comparison"]
    assert evidence["passes"] == all(c["comparison"]["passes"] for c in evidence["cases"].values())


@pytest.mark.parametrize(
    ("name", "shift", "passes"),
    [
        ("log10_k0", 0.004, True),
        ("log10_k0", 0.005, False),
        ("beta", 0.02, True),
        ("beta", 0.024, False),
    ],
)
def test_a_logarithm_is_compared_as_the_value_it_stands_for(
    evidence: dict[str, Any], name: str, shift: float, passes: bool
) -> None:
    pinned = evidence["cases"]["synthetic"]["pinned"]
    moved = copy.deepcopy(pinned)
    moved["fit"]["parameters"][name] += shift
    assert pin.compare(pinned, moved)["passes"] is passes
