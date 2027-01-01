"""How the check of the sequence measurement judges (ADR-0106), on numbers made up here."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pytest

from rupture.pipelines import sequence_check as check


def _unit(gain: float, targets: int = 1000) -> dict[str, Any]:
    one = {
        "factors": [1.0, 1.0, 1.0], "scale": 1.0, "psi": 0.0, "highest": None,
        "gain": [gain * targets], "quiet": [0.0], "in_time": [0.0], "held": [0.0],
    }  # fmt: skip
    return {
        "code": check.code(), "processor_seconds": 1.0, "targets": [targets],
        "quiet_targets": [0], "first_magnitude": [5.2], "is_planted": [False],
        "limits": {name: one for name in check.LIMITS},
    }  # fmt: skip


def _cell(work: Path, name: str, gains: list[float], kind: str = "cat") -> None:
    for i, g in enumerate(gains):
        check.write(work / f"{kind}-{name}-{i:02d}.json", _unit(g))


def _around(mean: float, spread: float = 0.0005, many: int = check.COUNTED) -> list[float]:
    return (mean + spread * np.where(np.arange(many) % 3 == 0, 1.0, -0.5)).tolist()


def _world(work: Path, **means: list[float]) -> dict[str, Any]:
    _cell(work, check.EFFECT, _around(0.014))
    for name in check.NOTHING_TO_FIND:
        _cell(work, name, means.get(name.replace("-", "_"), _around(0.0)))
    return check.judge(work)["limits"]["none"]


def test_nothing_found_where_nothing_is_may_go_to_the_owner(tmp_path: Path) -> None:
    made = _world(tmp_path)
    assert made["T"] == 0.0045
    assert {made["cells"][n]["verdict"] for n in check.NOTHING_TO_FIND} == {"clearly smaller"}
    assert made["outcome"] == "may be put to the owner"


def test_one_cell_with_a_false_gain_stops_it(tmp_path: Path) -> None:
    made = _world(tmp_path, E_R78=_around(0.006))
    assert made["cells"]["E-R78"]["verdict"] == "comparable"
    assert made["outcome"] == "must not be made in this form"
    assert set(check.comparable_cells(tmp_path)) == {"E-R78"}


def test_rare_large_false_gains_are_comparable_and_a_few_are_not_settled(tmp_path: Path) -> None:
    some = [0.0095 if i < 5 else -0.001 for i in range(21)]
    assert np.mean(some) < 0.0045
    made = _world(
        tmp_path, M_R44=some, B_R44=[0.0095 if i in {0, 7, 14} else 0.0 for i in range(21)]
    )
    assert made["cells"]["M-R44"]["verdict"] == "comparable"
    assert made["cells"]["B-R44"]["verdict"] == "not settled"


def test_half_of_a_small_effect_lowers_the_bar_and_no_effect_leaves_none(tmp_path: Path) -> None:
    _cell(tmp_path, check.EFFECT, _around(0.006))
    assert check.judge(tmp_path)["limits"]["none"]["T"] == pytest.approx(0.003)
    _cell(tmp_path, check.EFFECT, _around(0.0, 0.01))
    made = check.judge(tmp_path)["limits"]["none"]
    assert made["T"] is None
    assert made["outcome"].startswith("not settled")


def test_a_cell_that_was_not_run_far_enough_gives_no_verdict(tmp_path: Path) -> None:
    _cell(tmp_path, check.EFFECT, _around(0.014))
    _cell(tmp_path, "M-R44", _around(0.009, many=15))
    made = check.judge(tmp_path)["limits"]["none"]
    assert made["cells"]["M-R44"]["verdict"] == "not run far enough"
    assert made["outcome"] == "not settled"


def test_a_mean_base_that_mends_a_cell_makes_it_a_matter_of_precision(tmp_path: Path) -> None:
    _cell(tmp_path, "M-R78", _around(0.0), kind="mean")
    made = _world(tmp_path, M_R78=_around(0.006))
    assert made["cells"]["M-R78"]["verdict"] == "not settled (precision of the base)"
    assert made["outcome"] == "not settled"


def test_bases_are_drawn_before_catalogues() -> None:
    """All of the spread between bases: the interval is far wider than catalogues alone give."""
    group = np.arange(21) % 7
    gain = np.where(group < 4, 1.0, -1.0)
    low, high = check.two_stage(gain, np.ones(21), group)
    alone = check.two_stage(gain, np.ones(21), np.arange(21))
    assert high - low > 1.4 * (alone[1] - alone[0])


def test_the_queue_is_level_and_ends_with_what_is_only_described(tmp_path: Path) -> None:
    units = check.queue(tmp_path)
    assert len(units) == len(set(units))
    assert units.index("cat-C-R44-00") < units.index("cat-M-R44-01") < units.index("cat-B-R78-00")
    for unit in units:
        kind, world, row, number = unit.split("-")
        if kind == "cat" and world != "C":
            base = f"base-{world}-{row}-{int(number) % check.BASES:02d}"
            assert units.index(base) < units.index(unit)
    assert not any(u.startswith("cat-W") for u in units)


def test_a_unit_of_other_code_is_refused_and_the_ceiling_holds(tmp_path: Path) -> None:
    check.write(tmp_path / "cat-M-R44-00.json", _unit(0.0) | {"code": "0"})
    with pytest.raises(RuntimeError, match="other code"):
        check.cell(tmp_path, "M-R44", "none")
    check.write(tmp_path / "base-M-R44-00.json", {"processor_seconds": 3600.0 * 3.6})
    assert check.run(tmp_path, 10.0) == 4


def test_the_worlds_are_the_plans() -> None:
    base = check.true_base("R44")
    assert check.summary(base, "R44")["alpha"] == check.summary(base, "R44")["alpha_true"]
    drawn, again = check.make_catalogue("E", "R44", check.BASE, 900)
    assert again == 0
    size = drawn.magnitudes()
    assert size[drawn.planted_rows[0]] == pytest.approx(6.9)
    assert drawn.days[drawn.planted_rows[0]] >= 1000.0
    rows, _ = drawn.seen()
    assert not rows.level.any(), "world E has no missing events"
