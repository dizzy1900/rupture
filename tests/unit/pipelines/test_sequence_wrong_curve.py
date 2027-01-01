"""The check of the sequence measurement under a wrong curve (proposed ADR-0109): catalogues, new
numbers, words and runner. Small SYNTHETIC catalogues and numbers made up here."""

from __future__ import annotations

import functools
import inspect
import json
import math
import os
import signal
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from rupture.pipelines import sequence_check as check
from rupture.pipelines import sequence_wrong_curve as wc
from rupture.pipelines import sequence_wrong_curve_judge as judge
from rupture.pipelines import sequence_wrong_curve_marks as marks
from rupture.pipelines.sequence_marks import changed
from rupture.pipelines.sequence_run import over_e0
from rupture.pipelines.sequence_worlds import (
    NEVER,
    Drawn,
    Planted,
    World,
    _curve,
    box,
    draw,
    recorded,
)
from rupture.scoring.recorded_event.gradient import ALPHA
from rupture.scoring.recorded_event.sequences import (
    PSIS,
    Adaptation,
    combinations,
    fit_adaptation,
)
from rupture.scoring.recorded_event.synthetic import SyntheticSetup, _observe

ONE = (1.0, 1.0, 1.0)


# --------------------------------------------------------------------------- what is recorded
def test_with_the_declared_truth_the_earlier_catalogues_come_back() -> None:
    made = marks.earlier_catalogues(indices=(), bases=(900,))
    assert made["passed"], made
    assert made["catalogues"] == 2
    assert made["rows"] > 10_000


def test_the_gradual_world_is_the_same_process_with_rows_under_the_declared_level() -> None:
    whole, again = wc.whole_process("M", check.BASE, 901)
    drawn, same = wc.make_catalogue("F", check.BASE, 901)
    assert (again, same) == (0, 0)
    assert drawn.events == whole.events == whole.days.size
    assert np.isin(drawn.days, whole.days).all()
    assert drawn.magnitudes()[drawn.planted_rows[0]] == pytest.approx(6.9)
    rows, _ = drawn.seen()
    assert (drawn.bins < rows.level).any()
    assert len(wc.make_catalogue("H", check.BASE, 901)[0].days) < drawn.days.size


@pytest.mark.parametrize("index", range(6))
def test_both_laws_are_the_simulators(index: int) -> None:
    whole, uniform = marks.n2_case(index)
    days, bins = whole.days, whole.bins
    hard = wc.flags(whole, "declared", None)
    assert np.array_equal(hard, recorded(days, bins, 4.5))
    for truth, curve in (("declared", _curve(4.5)), ("hard", wc.PASSED), ("fitted", wc.PASSED)):
        soft = truth == "fitted"
        setup = SyntheticSetup(
            parameters=whole.parameters, law=whole.law, curve=curve, geometry=whole.geometry,
            auxiliary_days=1.0, end_days=whole.end, thinning="soft" if soft else "hard",
            sigma=0.65 if soft else 0.0, z=2.0,
        )  # fmt: skip
        rng = np.random.default_rng([*marks.SEED, 1000 + index])
        kept, _, _ = _observe(rng, setup, days, bins)
        assert not kept.all()
        assert np.array_equal(wc.flags(whole, truth, uniform), kept)  # type: ignore[arg-type]


def test_the_recorded_shares_are_the_plans() -> None:
    """At the height of the declared curve: 33 % after an hour, 73 % after a day, 90 % a week."""
    shares = []
    for days in (1 / 24, 1.0, 7.0):
        t = np.concatenate(([0.0], np.full(4000, days)))
        height = 7.3 - 4.5 - 0.75 * math.log10(days)
        # The M 7.3 first; the rest share an instant and do not see each other.
        bins = np.concatenate(([48], np.full(4000, (height - 2.5) / 0.1)))
        u = np.concatenate(([0.0], (np.arange(4000) + 0.5) / 4000))
        shares.append(wc.gradual_flags(t, bins, u)[1:].mean())
    assert np.round(shares, 2).tolist() == [0.33, 0.73, 0.9]


def test_nothing_later_changes_what_is_recorded() -> None:
    made = marks.flags_do_not_look_ahead(4)
    assert made["passed"], made


def test_events_at_one_instant_do_not_see_each_other() -> None:
    days, bins = np.array([1.0, 1.0, 1.0 + 1e-4]), np.array([40, 0, 0])
    assert wc.hard_flags(days, bins, 3.6, 1.25).tolist() == [True, True, False]
    assert wc.gradual_flags(days, bins, np.full(3, 0.5)).tolist() == [True, True, False]


# --------------------------------------------------------------------------- bases
def test_a_raised_alpha_keeps_the_branching_ratio() -> None:
    assert marks.branching_kept()["passed"]
    x = wc.to_unconstrained(check.true_base("R44").parameters)
    assert wc.with_alpha_raised(x)[ALPHA] == pytest.approx(1.3252)


def test_a_base_that_fails_is_replaced_whole_and_then_the_slot_is_empty(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked: list[tuple[int, str]] = []
    drawn = marks.own_rows_case(0)

    def catalogue(cell: str, purpose: int, index: int) -> tuple[Any, int]:
        assert purpose == check.BASE
        asked.append((index, "drawn"))
        return drawn, 0

    def fit(good: Callable[[int, str], bool]) -> Callable[..., dict[str, Any]]:
        def made(_: Any, model: str, span: Any, *, hold_alpha: bool) -> dict[str, Any]:
            index = asked[-1][0] if asked[-1][1] == "drawn" else asked[-2][0]
            asked.append((index, model))
            x = check.true_base("R44").parameters
            return {
                "x": wc.to_unconstrained(x).tolist(), "evaluations": 3, "on_the_box": [],
                "processor_seconds": 1.0, "targets": 9,
                "failure": None if good(index, model) else "not converged",
            }  # fmt: skip

        return made

    monkeypatch.setattr(wc, "make_catalogue", catalogue)
    monkeypatch.setattr(wc, "fitted_on", fit(lambda i, m: not (i == 2 and m == "E0")))
    unit = wc.make_base("F", 2)
    assert unit["index"] == 9
    assert set(unit["fits"]) == {"E0", "E1"}
    assert [(f["index"], f["model"]) for f in unit["replaced"]] == [(2, "E0")]
    monkeypatch.setattr(wc, "fitted_on", fit(lambda _, __: False))
    unit = wc.make_base("F", 2)
    assert unit["empty"]
    assert [f["index"] for f in unit["replaced"]] == [2, 9, 16, 23, 30, 37]


# --------------------------------------------------------------------------- the new numbers
@pytest.fixture(scope="module")
def small() -> tuple[Any, wc.Followed, wc.Followed]:
    drawn, e1, e0 = marks.n3_case(0)
    one, plain = wc.followed(drawn, (e1, e0), marks.SMALL)
    return drawn, one, plain


def test_plain_etas_less_b_is_the_runners_without_factors(
    small: tuple[Any, wc.Followed, wc.Followed],
) -> None:
    _, one, plain = small
    assert len(one.scored) >= 2
    for t, p in zip(one.scored, plain.scored, strict=True):
        ours = wc.plain_over_b(t, p, ONE, ONE)
        assert ours != 0.0
        assert ours == pytest.approx(-over_e0(t, p, Adaptation(ONE)), abs=1e-9)
        with_b = wc.plain_over_b(t, p, (1.3, 0.8, 1.2), ONE)
        assert with_b == pytest.approx(-over_e0(t, p, Adaptation((1.3, 0.8, 1.2))), abs=1e-9)


def test_ages_add_up_and_nothing_gives_exactly_nothing() -> None:
    made = marks.small_arithmetic(1)
    assert made["largest_gap_of_the_ages"] <= 1e-9
    assert made["largest_gain_of_nothing"] == 0.0
    assert made["passed"]


def test_the_fixed_psis_are_the_grids(small: tuple[Any, wc.Followed, wc.Followed]) -> None:
    _, one, _ = small
    made = wc.device(one.fitted, one.scored, None)
    a = fit_adaptation(one.fitted, None)
    assert (made["scale"], made["psi"]) == (a.scale, a.psi)
    chosen = PSIS.index(a.psi)
    assert made["fixed_scale"][chosen] == a.scale
    assert made["fixed_gain"][chosen] == pytest.approx(sum(made["gain"]), abs=1e-9)
    assert made["fixed_gain"][3] == pytest.approx(sum(made["gain_at_fixed"]), abs=1e-9)
    flat = np.zeros(len(combinations()))
    assert [combinations()[wc.best_at(flat, psi)].tolist() for psi in PSIS] == [
        [1.0, psi] for psi in PSIS
    ]
    flat[:5] = [0.0, 1.0, 1.0, 0.0, 0.0]
    assert combinations()[wc.best_at(flat, 0.0)].tolist() == [0.9, 0.0]
    flat[:5] = [0.0, -1.0, 3e-15, -1.0, 1e-14]  # held at every instant: one model, and rounding
    assert combinations()[wc.best_at(flat, 0.0)].tolist() == [1.0, 0.0]


def test_a_unit_is_the_same_alone_and_after_others(
    small: tuple[Any, wc.Followed, wc.Followed],
) -> None:
    def unit(index: int) -> dict[str, Any]:
        drawn, e1, e0 = marks.n3_case(index)
        return wc.measured(drawn, {"E1": e1}, e0, marks.SMALL.split, marks.SMALL)

    first = unit(1)
    unit(2)
    assert unit(1) == first
    assert set(first["arms"]) == {"E1"}
    assert len(first["plain"]["e_f"]) == len(first["targets"])
    assert sum(first["exposed_targets"]) <= sum(first["targets"])


def test_bases_that_saw_different_targets_are_refused(
    small: tuple[Any, wc.Followed, wc.Followed],
) -> None:
    _, one, plain = small
    wc.refuse_if_not_alike(one.scored, plain.scored)
    for field in ("target_row", "level", "age", "area"):
        other = [*plain.scored[:-1], replace(
            plain.scored[-1], **{field: getattr(plain.scored[-1], field) + 1})]  # fmt: skip
        with pytest.raises(RuntimeError, match="same targets"):
            wc.refuse_if_not_alike(one.scored, other)
    with pytest.raises(RuntimeError, match="same targets"):
        wc.refuse_if_not_alike(one.scored, plain.scored[:-1])


def test_the_small_catalogues_have_what_the_slow_score_needs() -> None:
    """At least 12 sequences, a raised level, rows under it, and zones that share a border."""
    sequences = raised = under = borders = 0
    for index in range(marks.N3_CATALOGUES):
        drawn, e1, e0 = marks.n3_case(index)
        rows, steps = drawn.seen()
        made = wc.follow(e1, rows, drawn.law, steps, drawn.geometry, (0.0, drawn.end))
        sequences += len(made.tracks)
        raised += int(np.sum(rows.level > 0))
        under += int(np.sum(rows.bin_index < rows.level))
        borders += sum(len(z) > 1 for z in made.zones.values())
        got = marks.n3_numbers(drawn, e1, e0)
        assert got["fitted"]
        assert len(got["e_f"]) == len(got["scored"]) == len(got["targets"])
    assert sequences >= 12
    assert min(raised, under, borders) > 0


# ------------------------------------------------------------------- a wrong version is caught
def load_wrong(monkeypatch: pytest.MonkeyPatch, name: str, right: str, wrong: str) -> None:
    """Put a function with one piece of its text changed in the place of the right one, in memory.
    It fails if the piece is no longer there, so that a fault stays a fault of the real code."""
    text = inspect.getsource(getattr(wc, name))
    assert text.count(right) == 1, (name, right)
    made: dict[str, Any] = {}
    text = "from __future__ import annotations\n" + text.replace(right, wrong)
    exec(compile(text, str(wc.FILE), "exec"), wc.__dict__, made)
    for module in (wc, marks):
        if hasattr(module, name):
            monkeypatch.setattr(module, name, made[name])


NOT_CUT = (
    "own_rows_fit",
    "fitted_on(drawn.before(spans.split), model, (spans.start, spans.split))",
    "fitted_on(drawn, model, (spans.start, spans.end))",
)
WRONG_DAYS = ("days_fitted_on", 'spans.split if cell == "S" else BASE_END', "BASE_END")


def test_rows_from_the_split_on_reach_nothing_and_a_fit_that_is_not_cut_is_caught(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Mark N4, on the function that fits S's counted bases."""
    made = marks.split_is_closed(1)
    assert made["passed"], made
    load_wrong(monkeypatch, *NOT_CUT)
    made = marks.split_is_closed(1)
    assert not made["passed"]
    assert made["changed"] == made["compared"] > 0


@functools.cache
def _sparse(end: float) -> Drawn:
    """A box with few events over as many days as a counted catalogue has."""
    planted = tuple(Planted(5.9, a, b) for a, b in ((1100.0, 2400.0), (4400.0, 7000.0)) if b < end)
    return draw(
        np.random.default_rng([*marks.SEED, 8000]), "R44", World("M", true_curve=NEVER),
        geometry=box(3.0), background_a_day=0.02, end=end, planted=planted,
    )  # fmt: skip


def _sparse_catalogue(cell: str, purpose: int, index: int) -> tuple[Drawn, int]:
    assert index >= check.DEBUG
    whole = _sparse(check.END if purpose == check.CATALOGUE else check.BASE_END)
    uniform = marks.uniform_for(8000, whole.days.size)
    return wc.thinned(whole, wc.flags(whole, wc.CELLS[cell].truth, uniform)), 0


def test_the_base_unit_of_s_is_cut_at_the_split(monkeypatch: pytest.MonkeyPatch) -> None:
    """The unit itself, not the function alone: what comes after the split changes no bit of it."""
    drawn, _ = _sparse_catalogue("S", check.CATALOGUE, 900)
    other = changed(drawn, check.SPLIT, np.random.default_rng(1))

    def unit(rows: Drawn) -> Any:
        monkeypatch.setattr(wc, "make_catalogue", lambda *_: (rows, 0))
        made = wc.make_base("S", 900)
        assert not made["empty"], made
        return {k: v for k, v in made["fits"]["E1"].items() if k != "seconds"}

    first = unit(drawn)
    assert unit(other) == first
    load_wrong(monkeypatch, *NOT_CUT)
    assert unit(drawn) != first


def _days_of_the_limit(cell: str, work: Path, monkeypatch: pytest.MonkeyPatch) -> set[float]:
    """Make a whole unit of a cell in the box, and see how many days its limit is told."""
    days: list[float] = []
    highest = wc.highest_multiplier

    def told(base: Any, law: Any, limit: float, fitted_days: float) -> float:
        days.append(fitted_days)
        return highest(base, law, limit, fitted_days)

    x = wc.to_unconstrained(check.true_base("R44").parameters).tolist()
    waits = wc.base_unit(cell, 900)
    if waits is not None:
        fits = {"E0": {"x": x}, "E1": {"x": x}}
        _put(work, waits, {"empty": False, "replaced": [], "fits": fits})
    with monkeypatch.context() as patch:
        patch.setattr(wc, "make_catalogue", _sparse_catalogue)
        patch.setattr(wc, "highest_multiplier", told)
        made = wc.make(f"cat-{cell}-900", work)
    assert made["targets"]
    assert len(days) == len(made["arms"]) + ("plain" in made)
    return set(days)


def test_the_limit_knows_how_long_each_base_was_fitted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for cell in wc.CELLS:
        expected = 4287.0 if cell == "S" else 2600.0
        assert _days_of_the_limit(cell, tmp_path, monkeypatch) == {expected}, cell
    load_wrong(monkeypatch, *WRONG_DAYS)
    assert _days_of_the_limit("S", tmp_path, monkeypatch) != {4287.0}


def test_an_empty_slot_has_no_silent_replacement(tmp_path: Path) -> None:
    empty = {"empty": True, "replaced": [], "fits": {}}
    for cell in ("F", "H", "S"):
        _put(tmp_path, f"base-{cell}-00", empty)
        with pytest.raises(RuntimeError, match="empty slot"):
            wc.make(f"cat-{cell}-00", tmp_path)
    _put(tmp_path, "base-H-01", {**empty, "empty": False})
    with pytest.raises(KeyError, match="E1"):
        wc.make("cat-H-01", tmp_path)


# --------------------------------------------------------------------------- the rules
@pytest.mark.parametrize(
    ("value", "low", "high", "said"),
    [
        (-0.002, -0.003, -0.001, judge.BELOW),
        (0.0045, 0.001, 0.008, judge.ABOVE_BAR),
        (0.002, 0.001, 0.004, judge.ABOVE_SMALL),
        (0.004, 0.001, 0.0045, judge.ABOVE_OPEN),
        (0.001, 0.0, 0.004, judge.NONE_SHOWN),
        (0.006, -0.001, 0.009, judge.UNSETTLED),
    ],
)
def test_each_of_the_six_words(value: float, low: float, high: float, said: str) -> None:
    assert judge.word(value, low, high, 0.0045) == said


def test_without_a_bar_only_below_nought_can_be_said() -> None:
    assert judge.word(-0.002, -0.003, -0.001, None) == judge.BELOW
    assert judge.word(0.002, 0.001, 0.003, None) == judge.NO_BAR
    assert judge.bar_of(0.02, found=True) == 0.0045
    assert judge.bar_of(0.006, found=True) == 0.003
    assert judge.bar_of(0.02, found=False) is None


def test_the_words_on_plain_etas() -> None:
    ahead = [judge.ahead_of_plain(a, b, 0.0045) for a, b in
             ((0.0045, 0.01), (0.001, 0.01), (-0.01, -0.001), (-0.001, 0.01))]  # fmt: skip
    assert ahead == ["ahead of plain ETAS by T or more", "ahead", "not ahead", "not settled"]
    half = [judge.half_from_plain(a, b) for a, b in ((0.001, 0.002), (-0.2, -0.1), (-0.1, 0.1))]
    assert half == ["plain ETAS gives at least half of it", "less than half", "not settled"]


def test_ties_and_the_worse_of_two() -> None:
    assert judge.most_frequent([0.1, 0.3, 0.1, 0.3, 0.0]) == 0.1
    assert judge.most_frequent([0.3, 0.0]) == 0.0
    assert judge.worse_verdict([judge.SMALLER, judge.UNSETTLED]) == judge.UNSETTLED
    assert judge.worse_verdict([judge.COMPARABLE, judge.UNSETTLED]) == judge.COMPARABLE
    assert judge.worse_verdict([judge.COMPARABLE, judge.NO_BAR]) == judge.NO_BAR


def test_the_three_parts_of_the_warning_on_own_rows() -> None:
    bar = 0.0045
    quiet = judge.own_rows_warning([0.001, -0.001, 0.002, 0.0, 0.001, -0.002, 0.003], bar)
    assert not quiet["warning"]
    assert judge.own_rows_warning([0.03, *[0.004, -0.001] * 3], bar)["mean_at_or_above_T"]
    for sign in (1.0, -1.0):
        assert judge.own_rows_warning([sign * 0.0001] * 7, bar)["all_seven_have_one_sign"]
    assert not judge.own_rows_warning([0.0001] * 6, bar)["warning"]
    two = judge.own_rows_warning([0.009, 0.009, -0.01, -0.01, 0.0, 0.0, 0.0], bar)
    assert two["two_or_more_at_2T"]
    assert not two["mean_at_or_above_T"]


CLEAN = judge.Read(
    f=judge.SMALLER, delta_f=judge.NONE_SHOWN, found=True, low_fp=0.01, high_f=0.002,
    inflation=judge.UNSETTLED, h=judge.SMALLER, delta_h=judge.NONE_SHOWN, high_h=0.003,
)  # fmt: skip


@pytest.mark.parametrize(
    ("changes", "row"),
    [
        ({}, 3),
        ({"f": judge.COMPARABLE}, 1),
        ({"delta_f": judge.ABOVE_BAR}, 1),
        ({"f": judge.UNSETTLED, "delta_f": judge.ABOVE_BAR, "h": judge.COMPARABLE}, 1),
        ({"h": judge.COMPARABLE}, 2),
        ({"delta_h": judge.ABOVE_BAR}, 2),
        ({"h": judge.COMPARABLE, "delta_f": judge.ABOVE_OPEN}, 4),
        ({"h": judge.COMPARABLE, "f": judge.UNSETTLED}, 4),
        ({"h": judge.UNSETTLED}, 4),
        ({"delta_f": judge.UNSETTLED}, 4),
        ({"delta_h": judge.ABOVE_OPEN}, 4),
        ({"found": False}, 4),
        ({"low_fp": 0.003}, 4),
        ({"h": None, "delta_h": None, "high_h": None}, 4),
        ({"delta_f": judge.BELOW, "delta_h": judge.ABOVE_SMALL}, 3),
    ],
)
def test_each_row_of_the_outcome(changes: dict[str, Any], row: int) -> None:
    assert judge.row_of(replace(CLEAN, **changes)) == row


def test_both_riders_and_neither() -> None:
    assert judge.riders_of(CLEAN) == []
    assert judge.riders_of(replace(CLEAN, found=False, inflation=judge.BELOW)) == [judge.LOST]
    assert judge.riders_of(replace(CLEAN, found=False, delta_f=judge.BELOW)) == []
    assert judge.riders_of(replace(CLEAN, inflation=judge.BELOW)) == [judge.SHRUNK]
    assert judge.riders_of(replace(CLEAN, delta_f=judge.BELOW)) == [judge.SHRUNK]


def test_the_headline_is_the_worse_limit() -> None:
    def row(a: int | None, b: int | None) -> tuple[int | None, bool]:
        made = judge.headline({"none": a, "0.98": b})
        return made["row"], made["hangs_on_the_limit"]

    assert row(3, 3) == (3, False)
    assert row(3, 4) == (4, True)
    assert row(4, 2) == (2, True)
    assert row(1, 2) == (1, True)
    assert row(3, None) == (None, False)


# --------------------------------------------------------------------------- the intervals
def _column(nats: np.ndarray, targets: np.ndarray | None = None) -> judge.Column:
    n = nats.size
    return judge.Column(
        tuple(range(n)), nats, np.full(n, 1000.0) if targets is None else targets, np.arange(n) % 7
    )


def test_the_picks_are_the_earlier_programs() -> None:
    rng = np.random.default_rng(1)
    c = _column(rng.normal(size=21), rng.uniform(500, 900, 21))
    picks = judge.picks_of(c.slot, (check.SEED, 9))
    ours = np.percentile(judge.resampled(c, *picks), [2.5, 97.5]).tolist()
    assert ours == check.two_stage(c.nats, c.targets, c.slot)


def test_a_paired_difference_uses_the_same_picks_in_both() -> None:
    """A constant shift has no width when it is paired, however wide either cell is."""
    wide = np.random.default_rng(2).normal(size=21) * 50.0
    made = judge.judged(_column(wide + 3.0), _column(wide))
    assert made["interval_95"] == pytest.approx([0.003, 0.003], abs=1e-12)
    assert judge.judged(_column(wide))["standard_error"] > 0.005
    assert (made["above_0"], made["under_0"], made["exactly_0"]) == (21, 0, 0)
    fewer = _column(wide).only(range(18))
    assert judge.judged(_column(wide), fewer)["catalogues"] == 18


def test_power_falls_as_the_true_gain_rises() -> None:
    nats = np.random.default_rng(3).normal(size=21) * 2.0
    c = _column(nats)
    made = judge.power_after(c, judge.judged(c)["interval_95"][1], 0.0045)
    smaller = [made[str(g)][judge.SMALLER] for g in judge.POWER_AT]
    assert smaller == sorted(smaller, reverse=True)
    assert smaller[0] > 0.9
    assert made["0.006"][judge.COMPARABLE] > 0.9


# --------------------------------------------------------------------------- whole cells, made up
def _around(mean: float, spread: float = 0.0005) -> list[float]:
    return (mean + spread * np.where(np.arange(21) % 3 == 0, 1.0, -0.5)).tolist()


def _arm(gain: float, fixed: float, psi: float) -> dict[str, Any]:
    n = 1000
    return {
        name: {
            "factors": [1.0, 1.0, 1.0], "scale": 1.0, "psi": psi, "highest": None,
            "gain": [gain * n], "quiet": [0.0], "in_time": [0.0], "held": [0.0],
            "fixed_gain": [fixed * n] * 6, "by_age": [[gain * n, 0.0, 0.0]],
            "by_age_at_fixed": [[fixed * n, 0.0, 0.0]],
        }
        for name in check.LIMITS
    }  # fmt: skip


def _base(models: tuple[str, ...]) -> dict[str, Any]:
    fit = dict.fromkeys(
        ("alpha", "alpha_true", "tau_days", "branching", "branching_within_rows"), 1.0
    )
    return {
        "empty": False, "index": 0, "replaced": [], "processor_seconds": 1.0,
        "fits": {m: {**fit, "on_the_box": [], "x": [0.0]} for m in models},
    }  # fmt: skip


GAINS = {"F": 0.0, "H": 0.0, "A": 0.0, "M": 0.0, "FP": 0.014, "P": 0.014, "S": 0.0,
         "P0": 0.014, "M0": 0.0}  # fmt: skip


def _units(
    gains: dict[str, list[float]] | None = None, fixed: dict[str, list[float]] | None = None
) -> dict[str, dict[str, Any]]:
    units = {}
    for name in (n for rank in wc.RANKS_RUN for n in wc.names_of(rank)):
        kind, cell, number = name.split("-")
        if kind == "base":
            units[name] = _base(wc.CELLS[cell].fitted)
            continue
        i = int(number)
        g = (gains or {}).get(cell, _around(GAINS[cell]))[i]
        at = (fixed or {}).get(cell, _around(-0.009 + GAINS[cell], 0.003))[i]
        effect = wc.CELLS[cell].process == "P"
        one = _arm(g, at, 0.1 if effect else 0.0)
        units[name] = {
            "processor_seconds": 1.0, "events": 10, "rows": 9, "rows_under_level": 1,
            "targets": [1000], "quiet_targets": [900], "exposed_targets": [50],
            "first_magnitude": [5.2], "is_planted": [False], "bases": {},
            "arms": {a: one for a in judge.arms_of({}, cell)},
        }  # fmt: skip
        if "E0" in wc.CELLS[cell].fitted:
            units[name]["plain"] = {
                "factors": [1.0, 1.0, 1.0], "e_f": [2.0], "b_less_e0": [-2.0],
                "limits": {
                    n: {"a_less_e0": [g * 1000 - 2.0], "adapting": one[n]} for n in check.LIMITS
                },
            }  # fmt: skip
    return units


def _judged(units: dict[str, dict[str, Any]], ranks: tuple[int, ...] = wc.RANKS_RUN) -> Any:
    return judge.judge(units, ranks)


def test_a_clean_world_ends_in_row_three() -> None:
    made = _judged(_units())
    assert made["headline"]["row"] == 3
    one = made["limits"]["none"]
    assert one["T"] == 0.0045
    assert {v["verdict"] for v in one["nothing_to_find"].values()} == {judge.SMALLER}
    assert set(one["nothing_to_find"]) == {"F", "H", "A-shifted", "A-refitted"}
    assert one["ride_along"]["psi"] == 0.1
    assert one["ride_along"]["F"]["word"] == judge.NONE_SHOWN
    assert one["alpha_too_high"]["verdict"] == judge.SMALLER
    assert one["alpha_too_high"]["shifted_less_M"]["gain"] == pytest.approx(0.0)
    assert one["plain_etas"]["FP"]["a_less_e0f"]["word"] == "ahead of plain ETAS by T or more"
    assert one["plain_etas"]["F"]["a_less_e0f"]["word"] == judge.BELOW
    assert one["own_rows"]["pairs"] == 7
    assert one["nothing_to_find"]["F"]["exposure"]["share"] == pytest.approx(0.05)
    assert one["outcome"]["riders"] == []


def test_a_false_gain_in_the_primary_cell_or_a_ride_along_misleads() -> None:
    assert _judged(_units({"F": _around(0.006)}))["headline"]["row"] == 1
    some = [0.0095 if i < 5 else -0.001 for i in range(21)]
    assert _judged(_units({"F": some}))["headline"]["row"] == 1
    rides = _judged(_units(fixed={"F": _around(-0.003, 0.003)}))
    assert rides["limits"]["none"]["ride_along"]["F"]["word"] == judge.ABOVE_BAR
    assert rides["headline"]["row"] == 1


def test_a_false_gain_in_the_hard_world_alone_is_row_two() -> None:
    assert _judged(_units({"H": _around(0.006)}))["headline"]["row"] == 2


def test_a_lost_effect_and_a_shrunk_one() -> None:
    lost = _judged(_units({"FP": _around(0.0, 0.006)}))["limits"]["none"]
    assert lost["T"] is None
    assert lost["nothing_to_find"]["F"]["verdict"] == judge.NO_BAR
    assert (lost["outcome"]["row"], lost["outcome"]["riders"]) == (4, [judge.LOST])
    shrunk = _judged(_units({"FP": _around(0.010)}))["limits"]["none"]
    assert (shrunk["outcome"]["row"], shrunk["outcome"]["riders"]) == (3, [judge.SHRUNK])


def test_limits_that_disagree_are_said() -> None:
    units = _units()
    for i in range(21):
        unit = units[f"cat-F-{i:02d}"]
        unit["arms"] = {"E1": {**unit["arms"]["E1"], "0.98": _arm(0.006, 0.0, 0.1)["0.98"]}}
    made = _judged(units)
    assert made["limits"]["none"]["outcome"]["row"] == 3
    said = made["headline"]
    assert (said["row"], said["hangs_on_the_limit"]) == (1, True)
    assert said["text"] == judge.ROWS[1]
    assert said["row_by_limit"] == {"none": 3, "0.98": 1}
    assert said["the_limits_differ_in"] == ["row"]


def test_the_worse_base_is_the_verdict_on_alpha() -> None:
    units = _units()
    for i in range(21):
        units[f"cat-A-{i:02d}"]["arms"] = {
            "shifted": _arm(0.006, -0.009, 0.1), "refitted": _arm(0.0, -0.009, 0.0),
        }  # fmt: skip
    made = _judged(units)["limits"]["none"]
    assert made["alpha_too_high"]["verdict"] == judge.COMPARABLE
    assert made["outcome"]["a_real_run_has_to_show_its_alpha_is_not_too_high"]
    assert made["outcome"]["row"] == 3


def test_the_headline_carries_the_riders_and_what_is_said_of_alpha() -> None:
    units = _units({"FP": _around(0.010)})
    for i in range(21):
        arms = {"shifted": _arm(0.006, -0.009, 0.1), "refitted": _arm(0.0, -0.009, 0.0)}
        arms["shifted"]["none"] = _arm(0.0, -0.009, 0.0)["none"]
        units[f"cat-A-{i:02d}"]["arms"] = arms
        one = units[f"cat-FP-{i:02d}"]["arms"]["E1"]
        units[f"cat-FP-{i:02d}"]["arms"] = {"E1": {**one, "0.98": _arm(0.014, 0.005, 0.1)["0.98"]}}
    said = _judged(units)["headline"]
    assert said["row"] == 3
    assert not said["hangs_on_the_limit"]
    assert said["riders_by_limit"] == {"none": [judge.SHRUNK], "0.98": []}
    assert said["the_limits_differ_in"] == ["riders", "alpha_too_high"]
    alpha = said["alpha_too_high"]
    assert alpha["verdict"] == judge.COMPARABLE
    assert [alpha["by_limit"][n]["verdict"] for n in check.LIMITS] == [
        judge.SMALLER, judge.COMPARABLE,
    ]  # fmt: skip
    size = alpha["by_limit"]["0.98"]["shifted_less_M"]
    assert size["gain"] == pytest.approx(0.006, abs=1e-4)
    assert len(size["interval_95"]) == 2
    assert set(alpha["by_limit"]["none"]) == {"verdict", "shifted_less_M", "refitted_less_M"}


def test_a_gain_of_rounding_alone_counts_as_nothing() -> None:
    nats = np.zeros(21)
    nats[:4] = [1e-15, -1e-15, 1.0, -1.0]
    made = judge.judged(_column(nats))
    assert (made["exactly_0"], made["above_0"], made["under_0"]) == (19, 1, 1)
    assert made["by_catalogue"][0] == 1e-18


def test_plain_etas_on_the_twins_is_described_and_changes_no_headline() -> None:
    units = _units()
    for i in range(21):
        plain = units[f"cat-FP-{i:02d}"]["plain"]
        units[f"cat-FP-{i:02d}"]["plain"] = {**plain, "e_f": [8.0]}
    made = _judged(units)
    one = made["limits"]["none"]
    for cell in ("P0", "M0"):
        for what in ("e_f", "a_less_e0f", "b_less_e0", "adapting_plain_etas"):
            assert len(one["plain_etas"][cell][what]["interval_95"]) == 2
    pairs = one["plain_etas_against_right_curve"]
    assert set(pairs) == {"FP_less_P0", "F_less_M0"}
    assert pairs["FP_less_P0"]["e_f"]["gain"] == pytest.approx(0.006)
    assert pairs["FP_less_P0"]["e_f"]["word"] == judge.ABOVE_BAR
    assert pairs["FP_less_P0"]["a_less_e0f"]["gain"] == pytest.approx(-0.006)
    assert pairs["FP_less_P0"]["a_less_e0f"]["word"] == judge.BELOW
    assert pairs["F_less_M0"]["e_f"]["word"] == judge.NONE_SHOWN
    del units["cat-M0-20"]
    less = _judged(units)
    assert less["headline"] == made["headline"]
    absent = less["limits"]["none"]["plain_etas_against_right_curve"]
    assert absent == {
        "absent": dict.fromkeys(("P0", "M0"), "rank 5 is unfinished and judges nothing")
    }
    assert set(less["limits"]["none"]["plain_etas"]) == {"F", "FP"}


def test_every_base_and_its_factors_are_told() -> None:
    units = _units()
    for i in range(21):
        arms = {"E1": {n: {**a, "factors": [1.0 + i, 1.0, 2.0]} for n, a in
                       units[f"cat-F-{i:02d}"]["arms"]["E1"].items()}}  # fmt: skip
        units[f"cat-F-{i:02d}"]["arms"] = arms
    bases = judge.bases_told(units)
    for cell in ("F", "FP", "H", "A", "S", "P0", "M0"):
        assert f"base-{cell}-06" in bases
    for kind in ("committed-M", "committed-P", "shifted-M"):
        for slot in range(7):
            one = bases[f"{kind}-{slot:02d}"]
            assert one["replaced"] == []
            assert set(one["E1"]) == {
                "alpha", "alpha_true", "tau_days", "branching", "on_the_box",
            }  # fmt: skip
    was, now = bases["committed-M-01"]["E1"], bases["shifted-M-01"]["E1"]
    assert now["alpha"] == pytest.approx(was["alpha"] + 0.3)
    assert now["branching"] == pytest.approx(was["branching"])
    assert was["on_the_box"] == ["ln_tau"]
    told = judge.factors_told(units)
    assert told["F"]["B_E1"][0] == {"median": 11.0, "range": [1.0, 21.0]}
    assert len(told["F"]["E0_own"]) == 3
    assert set(told["A"]) == {"B_shifted", "B_refitted"}
    assert set(told["H"]) == {"B_E1"}


def test_a_missing_or_short_cell_is_said_and_not_judged() -> None:
    units = _units()
    left = {n: u for n, u in units.items() if n.split("-")[1] != "H"}
    made = _judged(left, (1, 3, 4))["limits"]["none"]
    assert made["outcome"]["row"] == 4
    assert "left out" in made["outcome"]["missing"]["H"]
    assert "H" not in made["nothing_to_find"]
    unfinished = {n: u for n, u in units.items() if n != "cat-FP-20"}
    made = _judged(unfinished)
    assert made["headline"]["row"] is None
    assert "unfinished" in made["limits"]["none"]["outcome"]["because"]["F"]
    for slot in (0, 1):  # two empty slots leave 15 of 21
        units[f"base-F-{slot:02d}"] |= {"empty": True}
        for i in range(slot, 21, 7):
            del units[f"cat-F-{i:02d}"]
    made = _judged(units)["limits"]["none"]
    assert made["outcome"]["row"] is None
    assert made["outcome"]["because"] == {"F": "15 catalogues are fewer than 16"}


def test_a_replaced_slot_is_named_and_left_out_beside() -> None:
    units = _units()
    units["base-F-03"]["replaced"] = [{"index": 3}]
    made = _judged(units)["limits"]["none"]["ride_along"]["F"]
    assert made["without_replaced_slots"]["slots"] == [3]
    assert made["without_replaced_slots"]["catalogues"] == 18
    assert made["catalogues"] == 21
    own = _judged(units)["limits"]["none"]["own_rows"]
    assert (own["pairs"], own["without_replaced_slots"]["pairs"]) == (7, 6)
    assert own["without_replaced_slots"]["slots"] == [3]


def test_a_twin_has_to_be_as_committed() -> None:
    old = wc.committed()["cat-M-R44-04"]
    new = {**old, "arms": {"E1": old["limits"]}}
    assert judge.like_committed(new, old)["passed"]
    for key, value in (("psi", 1.0), ("factors", [9.0, 1.0, 1.0]), ("gain", old["targets"])):
        arm = {**old["limits"]["0.98"], key: value}
        wrong = {**old, "arms": {"E1": {**old["limits"], "0.98": arm}}}
        assert not judge.like_committed(wrong, old)["passed"]
    assert not judge.twins_come_back({"cat-M-04": new})["passed"]


# --------------------------------------------------------------------------- units on disk
def _put(work: Path, name: str, unit: dict[str, Any]) -> None:
    check.write(work / f"{name}.json", {"code": wc.code(), **unit})


def test_every_judged_number_can_be_worked_out_from_the_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name, unit in _units().items():
        _put(tmp_path, name, unit)
    good = {m: {"passed": True} for m in ("N1", "N4", "N6")}
    code = {"code": wc.code(), "marks_sha256": judge.marks_digest()}
    monkeypatch.setattr(judge, "twins_come_back", lambda _: {"passed": True})
    out = tmp_path / "out.json"
    given = ["combine", "--work", str(tmp_path), "--out", str(out)]
    for other in ({}, {**code, "code": "0"}, {**code, "marks_sha256": "0"}):
        check.write(tmp_path / "marks.json", good | other)
        assert judge.main(given) == 3
        assert not out.exists()
    check.write(tmp_path / "marks.json", good | code)
    assert judge.main(given) == 0
    assert "N2" in json.loads(out.read_text())["headline"]["text"]
    assert judge.main([*given, "--n2", "passed", "--n3", "passed"]) == 0
    made = json.loads(out.read_text())
    assert made["label"].startswith("SYNTHETIC")
    assert list(made["ranks_run"]) == ["1", "2", "3", "4", "5"]
    assert list(made["ranks_left_out"]) == ["6", "7", "8"]
    assert set(made["marks"]["N3"]["sha256"]) == set(judge.SLOW_FILES)
    assert made["factors"]["F"]
    assert made["bases"]["shifted-M-00"]
    again = check.rounded(judge.judge(made["units"]))
    assert again["limits"] == made["limits"]
    assert again["headline"] == made["headline"]
    (tmp_path / "cat-F-07.json").unlink()
    out.unlink()
    assert judge.main(given) == 3
    assert judge.main([*given, "--stopped"]) == 3
    assert not out.exists()
    check.write(tmp_path / "lost-cat-F-07-0.json", {"processor_seconds": 4.0 * 3600.0})
    assert judge.main(given) == 3
    (tmp_path / "cat-F-07.claim").write_text(str(os.getpid()))
    assert judge.main([*given, "--stopped"]) == 3
    (tmp_path / "cat-F-07.claim").unlink()
    assert judge.main([*given, "--stopped"]) == 0
    assert json.loads(out.read_text())["ranks_run"]["1"] == "unfinished"


def test_no_rank_can_be_shown_alone_or_added(tmp_path: Path) -> None:
    """Nothing is shown of rank 1 while rank 2 is not there, and no option asks for it."""
    for name in wc.names_of(1):
        _put(tmp_path, name, {"processor_seconds": 1.0, "empty": False})
    given = ["combine", "--work", str(tmp_path), "--out", str(tmp_path / "out.json")]
    assert judge.main(given) == 3
    with pytest.raises(SystemExit):
        judge.main([*given, "--ranks", "1"])
    with pytest.raises(SystemExit):
        wc.main(["run", "--work", str(tmp_path), "--ranks", "6"])
    with pytest.raises(ValueError, match="left out"):
        wc.run(tmp_path, 60.0, [1, 6])
    assert wc.RANKS_RUN == (1, 2, 3, 4, 5)


def test_the_ranks_are_the_plans() -> None:
    first = wc.names_of(1)
    assert len(first) == 84 + 14
    assert first[:6] == [
        "base-F-00", "base-FP-00", "cat-F-00", "cat-FP-00", "cat-M-00", "cat-P-00",
    ]  # fmt: skip
    assert [len(wc.names_of(r)) for r in (2, 3, 4)] == [28, 28, 14]
    for rank in wc.RANKS:
        names = wc.names_of(rank)
        for name in names:
            kind, cell, number = name.split("-")
            base = wc.base_unit(cell, int(number)) if kind == "cat" else None
            assert base is None or names.index(base) < names.index(name)


def test_the_runner_waits_skips_resumes_and_stops(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    made: list[str] = []

    def make(name: str, _: Path) -> dict[str, Any]:
        made.append(name)
        return {"empty": name == "base-H-01", "gain": "secret"}

    monkeypatch.setattr(wc, "make", make)
    assert wc.run(tmp_path, 60.0, [2], ["cat-*"]) == 3
    assert made == []
    assert wc.run(tmp_path, 60.0, [2]) == 0
    assert len(made) == 7 + 18
    assert not any(f"cat-H-{i:02d}" in made for i in (1, 8, 15))
    assert wc.run(tmp_path, 60.0, [2]) == 0
    assert len(made) == 25
    shown = capsys.readouterr().out.splitlines()
    assert shown[0] == "base-H-00 0 s"
    assert "secret" not in "".join(shown)
    assert wc.run(tmp_path, -1.0, [1]) == 3
    check.write(tmp_path / "lost-cat-F-00-0.json", {"processor_seconds": 3600.0 * 4.0})
    assert wc.run(tmp_path, 60.0, [1]) == 4


def _names(work: Path) -> set[str]:
    return {p.name for p in work.iterdir()} - {"claims.lock"}


@pytest.mark.parametrize("broke", [RuntimeError, KeyboardInterrupt, SystemExit])
def test_what_breaks_off_still_counts(
    broke: type[BaseException], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def make(name: str, _: Path) -> dict[str, Any]:
        assert {f"begun-{name}.json", f"{name}.claim"} <= _names(tmp_path)
        raise broke(name)

    monkeypatch.setattr(wc, "make", make)
    for _ in range(2):
        with pytest.raises(broke, match="base-F-00"):
            wc.run(tmp_path, 60.0, [1])
    assert _names(tmp_path) == {"lost-base-F-00-0.json", "lost-base-F-00-1.json"}


def test_sigterm_ends_a_unit_as_an_error_does(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def make(name: str, _: Path) -> dict[str, Any]:
        os.kill(os.getpid(), signal.SIGTERM)
        return {"empty": False, "name": name}

    before = signal.getsignal(signal.SIGTERM)
    monkeypatch.setattr(wc, "make", make)
    with pytest.raises(SystemExit) as ended:
        wc.main(["run", "--work", str(tmp_path)])
    assert ended.value.code == 128 + signal.SIGTERM
    assert _names(tmp_path) == {"lost-base-F-00-0.json"}
    assert signal.getsignal(signal.SIGTERM) == before


def _dead_pid() -> int:
    made = subprocess.Popen([sys.executable, "-c", ""])
    made.wait()
    return made.pid


def test_a_killed_unit_is_charged_and_made_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Killed outright: no handler runs, and only what it had begun is left."""
    monkeypatch.setattr(wc, "make", lambda name, _: {"empty": False, "name": name})
    begun = tmp_path / "begun-base-H-00.json"
    wc.write(begun, {"started": 1_000_000.0})
    os.utime(begun, (1_000_250.0, 1_000_250.0))
    (tmp_path / "base-H-00.claim").write_text(str(_dead_pid()))
    assert wc.run(tmp_path, 60.0, [2], ["base-H-00"]) == 0
    assert _names(tmp_path) == {"lost-base-H-00-0.json", "base-H-00.json"}
    lost = json.loads((tmp_path / "lost-base-H-00-0.json").read_text())
    assert lost["processor_seconds"] == 250.0 + wc.HEARTBEAT
    assert wc.spent_hours(tmp_path) * 3600.0 >= 280.0


def test_a_unit_shows_signs_of_life(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(wc, "HEARTBEAT", 0.01)
    path = tmp_path / "begun"
    path.touch()
    os.utime(path, (1.0, 1.0))
    with wc.signs_of_life(path):
        for _ in range(500):
            if path.stat().st_mtime > 1.0:
                break
            time.sleep(0.01)
    assert path.stat().st_mtime > 1.0


def test_a_unit_in_other_hands_is_passed_over(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    made: list[str] = []

    def make(name: str, _: Path) -> dict[str, Any]:
        made.append(name)
        assert not wc.claim(name, tmp_path)
        return {"empty": False}

    monkeypatch.setattr(wc, "make", make)
    (tmp_path / "base-H-02.claim").write_text(str(os.getppid()))
    wc.write(tmp_path / "begun-base-H-02.json", {"started": time.time()})
    assert wc.run(tmp_path, 60.0, [2]) == 3
    assert len(made) == 28 - 1 - 3
    assert not any(name.endswith(("-02", "-09", "-16")) for name in made)
    assert (tmp_path / "begun-base-H-02.json").exists()
    assert not list(tmp_path.glob("lost-*"))
    (tmp_path / "base-H-02.claim").write_text(str(_dead_pid()))
    assert wc.run(tmp_path, 60.0, [2]) == 0
    assert len(made) == 28
    assert not list(tmp_path.glob("*.claim"))
    assert not wc.claim("base-H-02", tmp_path)


def test_a_unit_of_other_code_is_refused(tmp_path: Path) -> None:
    check.write(tmp_path / "base-H-00.json", {"code": "0", "processor_seconds": 1.0})
    with pytest.raises(RuntimeError, match="other code"):
        wc.read(tmp_path, "base-H-00")
    with pytest.raises(RuntimeError, match="other code"):
        wc.make("cat-H-00", tmp_path)
    with pytest.raises(RuntimeError, match="other code"):
        judge.gather(tmp_path, stopped=False)


def test_timing_shows_seconds_and_counts_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Neither on the screen nor, for a catalogue, on the disk."""
    drawn, e1, e0 = marks.n3_case(0)
    cat = wc.measured(drawn, {"E1": e1}, e0, marks.SMALL.split, marks.SMALL)
    fit = {"x": [1.0], "alpha": 1.0, "targets": 5, "passes": 3, "seconds": 2.0}
    base = {"empty": False, "replaced": [], "fits": {"E1": fit}}
    monkeypatch.setattr(wc, "make", lambda name, _: base if name.startswith("base") else cat)
    assert wc.main(["time", "--work", str(tmp_path)]) == 0
    assert wc.main(["time", "--work", str(tmp_path)]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 2 * len(wc.TIMED)
    allowed = {"processor_seconds", "fits", "failed_fits", "passes", "seconds", "E1", *wc.SHOWN}

    def keys(value: Any) -> set[str]:
        if not isinstance(value, dict):
            return set()
        return set(value) | {k for v in value.values() for k in keys(v)}

    for line in lines:
        assert keys(json.loads(line.split(" ", 1)[1])) <= allowed
    kept = json.loads((tmp_path / "cat-F-900.json").read_text())
    assert keys(kept) <= allowed | {"label", "code"}
    with pytest.raises(ValueError, match="debugging"):
        wc.timing(tmp_path, 1.0, ["cat-F-00"])
