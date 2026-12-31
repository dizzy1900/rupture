"""The whole-sequence simulation (ADR-0102): its parts on known answers, and the evidence."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from rupture.pipelines import sequence_adaptation as sa
from rupture.pipelines.gate_chain import ROWS

EVIDENCE = Path("docs/evidence/sequence_adaptation.json")


@pytest.fixture(scope="module")
def sample() -> tuple[sa.Law, sa.Draw, list[sa.Steps]]:
    law = sa.Law(ROWS["R44"])
    rng = np.random.default_rng(1)
    draw = sa.draw_sequences(rng, law, sa.WORLDS["P"], law.sizes(rng, 30, 2.5))
    return law, draw, sa.all_steps(law, draw, sa.WORLDS["P"])


def test_an_arm_that_does_not_adapt_gains_nothing(sample) -> None:
    _, _, steps = sample
    d = sa.gains(steps, np.full((30, 3), 1.1), np.array([[1.0, 0.0]]))
    assert np.all(d == 0.0)


def test_fast_gain_agrees_with_the_slow_one(sample) -> None:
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


def test_nothing_after_an_instant_changes_the_steps_before_it(sample) -> None:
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
