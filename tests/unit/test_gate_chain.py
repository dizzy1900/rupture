"""The gate-chain simulation (ADR-0101): its parts on known answers, and the committed evidence."""

from __future__ import annotations

import itertools
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from rupture.pipelines import gate_chain as chain

REPO = Path(__file__).resolve().parents[2]
EVIDENCE = REPO / "docs/evidence/forecaster_gate_chain.json"


@pytest.fixture(scope="module")
def evidence() -> dict[str, Any]:
    found: dict[str, Any] = json.loads(EVIDENCE.read_text())
    return found


def test_g50_reads_a_straight_line_and_can_find_nothing() -> None:
    assert chain.g50([0.0, 0.1, 0.2], [0.0, 0.4, 0.6]) == pytest.approx(0.15)
    assert chain.g50([0.0, 0.1], [0.0, 0.4]) is None


@pytest.mark.parametrize("row", chain.DESIGN_CEILING)
def test_the_ceiling_is_the_design_s(row: tuple[float, float, float, float]) -> None:
    ratio, branching, want, beta = row
    got = chain.ceiling(ratio, branching, beta=beta)[0]
    assert abs(got - want) <= (0.002 if want < 0.1 else 0.01)


def test_the_expected_gain_is_the_mean_of_the_log_ratio() -> None:
    rng = np.random.default_rng(1)
    expected, psi = 8.0, 1.1
    n = rng.poisson(expected * rng.gamma(1.0 / psi, psi, 200_000)).astype(float)
    values = chain.log_ratio(n, np.full(n.size, expected), psi)
    error = values.std() / math.sqrt(n.size)
    assert abs(values.mean() - chain.expected_gain(expected, psi)) < 4.0 * error


def test_each_gate_can_only_lower_the_chance(evidence: dict[str, Any]) -> None:
    for cell in evidence["part_1"]["chain"].values():
        steps = [cell["chance"][f"N{k}"] for k in range(5)]
        for before, after in itertools.pairwise(steps):
            assert all(b <= a for a, b in zip(before, after, strict=True))


def test_a_cell_of_the_evidence_comes_out_again(evidence: dict[str, Any]) -> None:
    i, j = 1, chain.GAINS.index(0.05)
    got = chain.normal_chain(np.random.default_rng([chain.SEED, 1, i, j]), 0.05, 0.013)
    held = evidence["part_1"]["chain"]["0.013"]["chance"]
    assert got["N0"] == pytest.approx(held["N0"][j], abs=1e-12)
    assert got["N4"] == pytest.approx(held["N4"][j], abs=1e-12)


def test_the_evidence_is_labelled_judged_and_from_this_plan(evidence: dict[str, Any]) -> None:
    assert evidence["label"].startswith("SYNTHETIC")
    assert (REPO / evidence["plan"]).is_file()
    assert evidence["seed"] == chain.SEED
    assert {k: m["passed"] for k, m in evidence["marks"].items()} == dict.fromkeys(
        ("M1", "M2", "M3", "M4", "M5"), True
    ), "ADR-0101 says that all five passed"
    assert all(r["worlds"] == chain.WORLDS for r in evidence["part_2"].values())
