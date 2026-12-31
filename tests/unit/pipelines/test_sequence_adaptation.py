"""The whole-sequence simulation (ADR-0102): its parts on known answers, and the evidence."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from rupture.domain.common import sha256_hex
from rupture.pipelines import sequence_adaptation as sa
from rupture.pipelines.gate_chain import ROWS

Sample = tuple[sa.Law, sa.Draw, list[sa.Steps]]
EVIDENCE = Path("docs/evidence/sequence_adaptation.json")


@pytest.fixture(scope="module")
def sample() -> Sample:
    law = sa.Law(ROWS["R44"])
    rng = np.random.default_rng(1)
    draw = sa.draw_sequences(rng, law, sa.WORLDS["P"], law.sizes(rng, 30, 2.5))
    return law, draw, sa.all_steps(law, draw, sa.WORLDS["P"])


def test_an_arm_that_does_not_adapt_gains_nothing(sample: Sample) -> None:
    _, _, steps = sample
    d = sa.gains(steps, np.full((30, 3), 1.1), np.array([[1.0, 0.0]]))
    assert np.all(d == 0.0)


def test_fast_gain_agrees_with_the_slow_one(sample: Sample) -> None:
    law, draw, steps = sample
    factors = np.array([1.2, 0.8, 1.0])
    fast = sa.gains(steps[:4], np.tile(factors, (4, 1)), np.array([[0.9, 0.1]]))[:, 0]
    edge = np.searchsorted(draw.owner, np.arange(5))
    for k in range(4):
        part = slice(edge[k], edge[k + 1])
        slow = sa.slow_gain(
            law, float(draw.main[k]), draw.when[part], draw.size[part], factors, 0.9, 0.1
        )
        assert fast[k] == pytest.approx(slow, abs=1e-4)


def test_nothing_after_an_instant_changes_the_steps_before_it(sample: Sample) -> None:
    law, draw, _ = sample
    k = int(np.bincount(draw.owner).argmax())
    mine = draw.owner == k
    when, size = draw.when[mine], draw.size[mine]
    whole = sa.steps_of(law, float(draw.main[k]), when, size)
    early = when < 1.0
    cut = sa.steps_of(law, float(draw.main[k]), when[early], size[early])
    n = int(np.flatnonzero(whole.age > 0)[0])
    np.testing.assert_allclose(whole.exposure[:n], cut.exposure[:n], rtol=1e-3, atol=1e-6)
    np.testing.assert_allclose(whole.rate[:n], cut.rate[:n], rtol=1e-12)


def test_the_rules() -> None:
    assert sa.judge(np.array([5.0, 0.1])) == {"L1": True, "L2": False, "SEQ-BET": False}
    assert sa.judge(np.full(40, 1.0)) == {"L1": True, "L2": True, "SEQ-BET": True}
    assert sa.judge(np.zeros(40)) == {"L1": False, "L2": False, "SEQ-BET": False}
    assert sa.wealth(np.full(3, -9.0)) < 1.0
    assert sa.crossing((0.0, 1.0, 2.0), (0.0, 0.6, 1.0)) == pytest.approx(1.5)
    assert sa.crossing((0.0, 1.0), (0.0, 0.6)) is None


def test_the_evidence_is_judged_again_from_the_stored_programmes() -> None:
    made = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    assert made["synthetic"] is True
    assert made["code"] == sa.code_hash()
    assert all(mark["passed"] for mark in made["marks"].values())
    folder = Path("experiments/_forecaster-redesign")
    assert made["plan"] == sha256_hex((folder / "plan.md").read_bytes())
    with np.load(folder / "programmes.npz") as held:
        for row, world in sa.RUNS:
            for k, read in enumerate(sa.READS):
                total, largest, wealth, _ = held[f"{row}-{world}"][:, k].T.astype(np.float64)
                first = total >= sa.CLAIM
                assert made["worlds"][row][world]["reads"][read]["claims"] == {
                    "L1": int(first.sum()),
                    "L2": int((first & (total - largest >= sa.CLAIM)).sum()),
                    "SEQ-BET": int((wealth >= sa.CLAIM).sum()),
                }
    # The frozen verdict: no rule passes both the level marks and the power it was asked for.
    assert not made["level"]["L1"]["passed"]
    assert not made["level"]["L2"]["passed"]
    assert made["level"]["SEQ-BET"]["passed"]
    assert made["can_succeed"] == {"L1": [], "L2": [], "SEQ-BET": []}


def test_the_checks_made_after_the_result_come_from_the_same_code() -> None:
    path = Path("docs/evidence/sequence_adaptation_review.json")
    made = json.loads(path.read_text(encoding="utf-8"))
    assert made["synthetic"]
    assert made["after_the_result"]
    assert made["code"] == sa.code_hash()
    alone = made["one_sequence_when_etas_i_is_true"]
    assert alone["R78 M7.3 thinned"]["share_at_ln40"] > 0.025
