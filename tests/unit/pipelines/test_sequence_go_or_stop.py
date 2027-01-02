"""The go-or-stop check (proposed ADR-0114): the guard, the words and the refusals. Small SYNTHETIC
catalogues and numbers made up here. No catalogue that will be judged is drawn."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from rupture.pipelines import sequence_go_or_stop as gs
from rupture.pipelines import sequence_go_or_stop_judge as judge
from rupture.pipelines import sequence_wrong_curve as wc
from rupture.pipelines.sequence_check import CATALOGUE, DEBUG, rounded
from rupture.pipelines.sequence_go_or_stop_judge import (
    ABSENT,
    FAILS,
    FOUND,
    MET,
    NOT_FOUND,
    WORKS,
    Findings,
    Reading,
)
from rupture.pipelines.sequence_wrong_curve import WHOLE, Spans, write
from rupture.pipelines.sequence_wrong_curve_judge import COMPARABLE, SMALLER, UNSETTLED

UNDECIDED = "not decided"
T = 0.1


# --------------------------------------------------------------------------- the grid and its top
def test_the_top_is_the_parabolas() -> None:
    d, end = gs.top_of([-((g - 0.13) ** 2) for g in gs.GRID])
    assert d == pytest.approx(0.13)
    assert not end


def test_ends_ties_and_flat_profiles() -> None:
    assert gs.top_of(gs.GRID) == (0.4, True)
    assert gs.top_of([-g for g in gs.GRID]) == (-0.4, True)
    assert gs.top_of([0.0] * 9) == (0.0, False)
    # Equal within 1e-9: the one nearest 0, then the lower, and the parabola goes on from there.
    assert gs.top_of([0, 0, 0, 5, 0, 5 + 9e-10, 0, 0, 0])[0] == pytest.approx(-0.1)
    assert gs.top_of([0, 0, 0, 0, 0, 5, 5 + 9e-10, 0, 0])[0] == pytest.approx(0.15)
    # An end that equals a value nearer 0 is not taken.
    assert gs.top_of([5, 0, 0, 5, 0, 0, 0, 0, 5])[1] is False
    # Three equal values: the grid value itself.
    assert gs.top_of([0, 0, 0, 0, 0, 5, 5, 5, 0])[0] == pytest.approx(0.15)
    assert gs.top_of([0, 0, 0, 5, 5, 5, 0, 0, 0]) == (0.0, False)
    with pytest.raises(ValueError, match="finite"):
        gs.top_of([float("nan")] * 9)


def test_repair_goes_to_the_nearest_step_and_halfway_to_the_one_nearer_nought() -> None:
    assert [gs.nearest(d) for d in (0.0, 0.04, 0.06, -0.26, 0.4, -0.4)] == [
        0.0, 0.0, 0.1, -0.3, 0.4, -0.4
    ]  # fmt: skip
    assert [gs.nearest(d) for d in (0.05, -0.05, 0.15, -0.15, 0.35)] == [
        0.0, 0.0, 0.1, -0.1, 0.3
    ]  # fmt: skip
    halfway = gs.top_of([0, 0, 0, 0, 0, 5, 5, 0, 0])[0]
    assert gs.nearest(halfway) == 0.1


# --------------------------------------------------------------------------- marks Q2 and Q3
def test_alpha_is_moved_along_one_branching_ratio() -> None:
    made = gs.alpha_is_moved_rightly()
    assert made["passed"], made
    assert made["bases"] == 30


def test_the_guard_reads_no_row_from_the_split_on() -> None:
    made = gs.guard_reads_no_later_row(1)
    assert made["passed"], made
    assert made["compared"] == 2


def test_a_guard_that_reads_later_rows_is_caught(monkeypatch: pytest.MonkeyPatch) -> None:
    """The profile taken of every sequence, and not of those before the split."""

    def uncut(drawn: Any, x: Any, spans: Spans = WHOLE) -> Any:
        made = wc.followed(drawn, gs.bases_at(drawn, x, gs.GRID), spans)
        return [[*one.fitted, *one.scored] for one in made]

    monkeypatch.setattr(gs, "along_grid", uncut)
    made = gs.guard_reads_no_later_row(1)
    assert not made["passed"]
    assert made["changed"] == 2


# --------------------------------------------------------------------------- refusals
def test_nothing_runs_and_nothing_is_drawn_before_the_amendment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gs, "RANKS_RUN", ())
    with pytest.raises(gs.RefusedError, match="before the amendment"):
        gs.catalogue(gs.SEED, "R44", "M", "fitted", CATALOGUE, 0)
    assert gs.main(["run", "--work", str(tmp_path)]) == 2
    assert gs.main(["run", "--work", str(tmp_path), "--only", "cat-*"]) == 2
    assert judge.main(["combine", "--work", str(tmp_path), "--out", str(tmp_path / "out")]) == 2
    assert list(tmp_path.iterdir()) == []


def amended(monkeypatch: pytest.MonkeyPatch, *ranks: int) -> None:
    monkeypatch.setattr(gs, "RANKS_RUN", ranks)
    monkeypatch.setattr(gs, "THRESHOLD", T)
    monkeypatch.setattr(gs, "G2_ALIVE", True)


def no_unit(name: str, _: Path) -> dict[str, Any]:
    return {"made": name, "empty": False}


def test_a_run_goes_on_in_rank_order_and_shows_names_and_seconds_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    amended(monkeypatch, 1, 2)
    monkeypatch.setattr(gs, "make", no_unit)
    assert gs.run(tmp_path, -1.0) == 3
    assert gs.run(tmp_path, 60.0) == 0
    said = capsys.readouterr().out.splitlines()
    assert [line.split()[0] for line in said] == gs.names_of(1) + gs.names_of(2)
    assert all(len(line.split()) == 3 and line.endswith(" s") for line in said)
    assert gs.run(tmp_path, 60.0) == 0
    assert capsys.readouterr().out == ""
    # Made by other code: refused, and not made again.
    path = tmp_path / "cat-FR44-03.json"
    path.write_text(json.dumps({"code": "other", "processor_seconds": 1.0}), encoding="utf-8")
    with pytest.raises(gs.RefusedError, match="other code"):
        gs.run(tmp_path, 60.0)


def test_the_ceiling_ends_a_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    amended(monkeypatch, 1)
    monkeypatch.setattr(gs, "make", no_unit)
    write(tmp_path / "lost-cat-FR44-00-0.json", {"processor_seconds": 5.0 * 3600.0})
    assert gs.run(tmp_path, 60.0) == 4


def test_a_unit_that_breaks_off_is_charged(tmp_path: Path) -> None:
    def breaks(_: str) -> dict[str, Any]:
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        gs.work_through(tmp_path, ["cat-FR44-00"], breaks, 60.0)
    assert [p.name for p in sorted(tmp_path.glob("*.json"))] == ["lost-cat-FR44-00-0.json"]


def test_a_catalogue_without_a_base_is_left_out(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    amended(monkeypatch, 5)
    monkeypatch.setattr(gs, "make", lambda n, _: {"empty": n == "base-HR44-02"})
    assert gs.run(tmp_path, 60.0) == 0
    made = {p.stem for p in tmp_path.glob("*.json")}
    assert set(gs.names_of(5)) - made == {f"cat-HR44-{i:02d}" for i in (2, 9, 16)}
    units = {n: gs.read(tmp_path, n) for n in made}
    assert judge.state(units, 5) == "whole"
    del units["cat-HR44-03"]
    assert judge.state(units, 5) == "unfinished"


def test_timing_keeps_counts_and_nothing_else() -> None:
    unit = {
        "guard": {"d": 0.1, "sequences": 40}, "base": {"alpha": 1.0}, "events": 9, "rows": 8,
        "fitted_sequences": 40, "targets": [3, 4], "at": {"0.0": {"gain": [1.0, 2.0], "psi": 0.1}},
    }  # fmt: skip
    assert gs.counted_only(unit) == {
        "events": 9, "rows": 8, "fitted_sequences": 40, "sequences": 2, "targets": 7
    }  # fmt: skip
    fit = {"fit": {"targets": 5, "passes": 30, "x": [1.0], "alpha": 1.0}, "replaced": []}
    assert gs.counted_only(fit) == {"targets": 5, "passes": 30, "failed_fits": 0}
    assert all(int(n.split("-")[2]) >= DEBUG for n in gs.TIMED)


def test_the_plans_sizes() -> None:
    cats = {r: sum(n.startswith("cat") for n in gs.names_of(r)) for r in gs.RANKS}
    bases = {r: sum(n.startswith("base") for n in gs.names_of(r)) for r in gs.RANKS}
    assert cats == dict.fromkeys(range(1, 8), 21) | {8: 7}
    assert bases == {1: 0} | dict.fromkeys(range(2, 9), 7)
    names = [n for r in gs.RANKS for n in gs.names_of(r)]
    assert all(len(n.split("-")) == 3 for n in names)
    assert len(set(names)) == len(names)


# --------------------------------------------------------------------------- E*
@pytest.mark.parametrize(
    ("up", "wanted"),
    [
        ((SMALLER, UNSETTLED, COMPARABLE), 0.3),
        ((COMPARABLE, COMPARABLE, COMPARABLE), 0.1),
        ((SMALLER, COMPARABLE, COMPARABLE), 0.2),
        ((COMPARABLE, UNSETTLED, COMPARABLE), 0.3),
        ((COMPARABLE, COMPARABLE, UNSETTLED), None),
        ((SMALLER, SMALLER, UNSETTLED), None),
    ],
)
def test_the_error_that_misleads(up: tuple[str, str, str], wanted: float | None) -> None:
    verdicts = dict(zip((0.1, 0.2, 0.3), up, strict=True)) | {-0.1: COMPARABLE, -0.2: COMPARABLE}
    assert judge.misleading_from(verdicts) == wanted


# --------------------------------------------------------------------------- the guard's answers
def test_what_the_guard_says() -> None:
    def says(d: float, n: int = 40) -> str:
        return Reading(d, 0.0, n, 0).says(0.1)

    assert [says(d) for d in (-0.101, -0.1, 0.0, 0.4)] == ["stop", "go on", "go on", "go on"]
    assert says(0.0, 9) == "cannot tell"
    assert says(0.0, 10) == "go on"


def test_a_miss_is_counted_from_the_truth() -> None:
    """A base 0.05 over the truth and moved 0.15 further is 0.2 over it."""
    reading = Reading(-0.06, 0.05, 40, 0)
    shifted = reading.d - (0.2 - reading.epsilon)
    assert (-shifted <= 0.1) is reading.misses(0.1, 0.2) is False
    assert Reading(0.06, 0.05, 40, 0).misses(0.1, 0.2)
    assert Reading(0.05, 0.05, 40, 0).misses(0.1, 0.2)  # equal is let through
    assert not Reading(0.3, 0.05, 9, 0).misses(0.1, 0.2)  # under ten sequences it stops


def guarded(
    stops: int = 0, misses: int = 0, *, off: int = 0, many: int = 21
) -> dict[str, dict[str, Any] | None]:
    """F with these counts at t = 0.1 and an error of 0.2, a quiet FP, and the off-path cell."""
    f = [Reading(-0.2, 0.0, 40, i % 7) for i in range(stops)]
    f += [Reading(0.15, 0.0, 40, i % 7) for i in range(misses)]
    f += [Reading(0.0, 0.0, 40, i % 7) for i in range(many - stops - misses)]
    away = [Reading(0.0 if i < off else -0.3, 0.3, 40, i % 7) for i in range(21)]
    quiet = [Reading(0.0, 0.0, 40, i % 7) for i in range(21)]
    cells = {"FR44": f, "FPR44": quiet, "OFF44": away}
    return {c: judge.told_by_guard(of, T) for c, of in cells.items()}


@pytest.mark.parametrize(
    ("cells", "wanted"),
    [
        (guarded(), WORKS),
        (guarded(4, 2, off=2), WORKS),
        (guarded(5), UNSETTLED),
        (guarded(0, 3), UNSETTLED),
        (guarded(off=3), UNSETTLED),
        (guarded(8, 5), UNSETTLED),
        (guarded(9), FAILS),
        (guarded(0, 6), FAILS),
        (guarded(3, many=20), WORKS),
        (guarded(4, many=20), UNSETTLED),
        (guarded(many=15), ABSENT),
        (guarded() | {"OFF44": None}, UNSETTLED),
        (guarded() | {"FR44": None}, ABSENT),
    ],
)
def test_g2(cells: Mapping[str, Any], wanted: str) -> None:
    assert judge.g2_word(cells, T, 0.2) == wanted
    # The same counts in the other cell.
    swapped = {"FR44": cells["FPR44"], "FPR44": cells["FR44"], "OFF44": cells["OFF44"]}
    assert judge.g2_word(swapped, T, 0.2) == wanted


def test_g2_fails_where_the_threshold_reaches_the_error() -> None:
    assert judge.g2_word(guarded(), 0.2, 0.2) == FAILS
    assert judge.g2_word(guarded(), 0.25, 0.2) == FAILS
    assert judge.g2_word(guarded(), 0.25, None) == WORKS  # counted at 0.3
    assert judge.g2_word(guarded(), T, 0.2, alive=False) == FAILS
    assert judge.g2_word(guarded(), T, 0.2, downward=True) == UNSETTLED


def test_g3() -> None:
    good = dict.fromkeys(("FR44", "FR78", "OFF44"), SMALLER)
    assert judge.g3_word(good, FOUND, 0.5) == WORKS
    assert judge.g3_word(good, FOUND, 0.49) == UNSETTLED
    assert judge.g3_word(good, FOUND, None) == UNSETTLED
    assert judge.g3_word(good, NOT_FOUND, 0.9) == FAILS
    assert judge.g3_word(good, UNSETTLED, 0.9) == UNSETTLED
    for cell in good:
        assert judge.g3_word(good | {cell: COMPARABLE}, FOUND, 0.9) == FAILS
        assert judge.g3_word(good | {cell: UNSETTLED}, FOUND, 0.9) == UNSETTLED
        assert judge.g3_word({k: v for k, v in good.items() if k != cell}, FOUND, 0.9) == UNSETTLED


def test_condition_three() -> None:
    def third(fp: Any, f: Any = (2, 21), off: Any = (2, 21)) -> str:
        return judge.one_catalogue_can_tell({"FPR44": fp, "FR44": f, "OFF44": off})

    assert third((17, 21)) == MET
    assert third((16, 21)) == FAILS
    assert third((17, 21), f=(3, 21)) == third((17, 21), off=(3, 21)) == FAILS
    assert third((16, 20)) == third((17, 21), off=None) == UNSETTLED
    assert third(None, f=(3, 21)) == FAILS


# --------------------------------------------------------------------------- the table
SOUND = Findings(
    v=(MET, MET, MET),
    nothing=dict.fromkeys(("FR44", "FR78", "HR44"), SMALLER),
    effect=dict.fromkeys(("FPR44", "FPR78", "HPR44"), FOUND),
    g2=WORKS, g3=FAILS, e_star=0.3, marks=True,
)  # fmt: skip


def test_row_1() -> None:
    for k in range(3):
        v = tuple(FAILS if i == k else MET for i in range(3))
        assert judge.rows_of(replace(SOUND, v=v)) == [1]  # type: ignore[arg-type]
    assert judge.rows_of(replace(SOUND, v=(FAILS, MET, MET), g2=UNSETTLED)) == [1, 5]
    assert judge.outcome_of(replace(SOUND, v=(FAILS, MET, MET)))["outcome"] == "STOP"


def test_row_2() -> None:
    for c in SOUND.nothing:
        found = replace(SOUND, nothing={**SOUND.nothing, c: COMPARABLE})
        assert judge.rows_of(found) == [2]
    for c in SOUND.effect:
        assert judge.rows_of(replace(SOUND, effect={**SOUND.effect, c: NOT_FOUND})) == [2]


def test_row_3() -> None:
    both = replace(SOUND, g2=FAILS, g3=FAILS)
    assert judge.rows_of(both) == [3]
    assert judge.rows_of(replace(both, v=(MET, FAILS, MET))) == [1, 3]
    assert judge.rows_of(replace(both, g3=UNSETTLED)) == [5]
    # No error was found to mislead: row 3 cannot apply.
    assert judge.rows_of(replace(both, e_star=None)) == [5]


def test_row_4() -> None:
    assert judge.rows_of(SOUND) == judge.rows_of(replace(SOUND, g2=FAILS, g3=WORKS)) == [4]
    made = judge.outcome_of(SOUND)
    assert (made["outcome"], made["stands_between_this_and_GO"]) == ("GO", {})


def test_row_5() -> None:
    for found in (
        replace(SOUND, marks=False),
        replace(SOUND, g2=UNSETTLED),
        replace(SOUND, v=(UNDECIDED, MET, MET)),
        replace(SOUND, v=(MET, MET, UNSETTLED)),
        replace(SOUND, nothing={**SOUND.nothing, "HR44": UNSETTLED}),
        replace(SOUND, effect={**SOUND.effect, "FPR78": UNSETTLED}),
        replace(SOUND, effect={"FPR44": FOUND, "FPR78": FOUND}),
    ):
        made = judge.outcome_of(found)
        assert list(made["rows"]) == ["5"]
        assert (made["outcome"], made["recommendation"]) == ("not settled", "STOP")
        assert made["stands_between_this_and_GO"]


# --------------------------------------------------------------------------- units to words
def unit_for(cell: str, index: int, gain: Mapping[str, float], *, d: float = 0.0) -> dict[str, Any]:
    """A catalogue of two sequences and 1,000 targets, with these gains a target."""
    of = gs.CELLS[cell]
    epsilon = 0.3 if of.base == "held" else 0.01
    wobble = 1e-4 * (index % 5 - 2)
    at = {
        k: {"gain": [600.0 * (v + wobble), 400.0 * (v + wobble)], "psi": 0.0, "scale": 1.0}
        for k, v in gain.items()
    }
    guard = {"d": d, "sequences": 40, "repaired": gs.nearest(d)} if of.guarded else None
    return {"base": {"epsilon": epsilon}, "guard": guard, "at": at, "targets": [600, 400]}


def all_units() -> dict[str, Any]:
    """F shows nothing until alpha is 0.2 too high, and the effect is 0.02 a target."""
    f = {"-0.2": 0.0, "-0.1": 0.0, "0.0": 0.0, "0.1": 0.001, "0.2": 0.006, "0.3": 0.012}
    gains = {
        "FR44": (f, 0.0), "FPR44": ({"0.0": 0.02}, 0.0), "OFF44": ({"0.0": 0.012, "-0.3": 0.0},
        -0.31), "FR78": ({"0.0": 0.0, "0.2": 0.003}, 0.0), "HR44": ({"0.0": 0.0}, 0.0),
        "FPR78": ({"0.0": 0.02}, 0.0), "HPR44": ({"0.0": 0.02}, 0.0),
    }  # fmt: skip
    return {
        f"cat-{c}-{i:02d}": unit_for(c, i, by, d=d) for c, (by, d) in gains.items()
        for i in range(21)
    }  # fmt: skip


def judged(units: Mapping[str, Any], *v: str, cells: Any = None) -> dict[str, Any]:
    cells = [c for c in gs.CELLS if c != "OWN44"] if cells is None else cells
    return judge.judge(units, cells, T, alive=True, v=(v[0], v[1]), marks=True)


def test_units_to_the_outcome() -> None:
    made = judged(all_units(), MET, MET)
    assert made["T"] == made["T_after_repair"] == 0.0045
    assert made["errors_of_alpha"]["E_star"] == 0.2
    assert made["V"]["3"] == MET
    assert (made["G2"]["word"], made["G3"]["word"]) == (WORKS, WORKS)
    assert made["G2"]["misses_counted_at"] == 0.2
    assert list(made["decision"]["rows"]) == ["4"]
    assert list(judged(all_units(), FAILS, UNDECIDED)["decision"]["rows"]) == ["1"]
    json.dumps(made, allow_nan=False)


def test_a_small_effect_lowers_the_bar_and_one_below_nought_leaves_none() -> None:
    units = all_units()
    for i in range(21):
        units[f"cat-FPR44-{i:02d}"] = unit_for("FPR44", i, {"0.0": 0.006})
    made = judged(units, MET, MET)
    assert made["T"] == pytest.approx(0.003, rel=0.01)
    assert made["effects"]["FPR44"] == FOUND
    assert made["V"]["3"] == MET
    for i in range(21):
        units[f"cat-FPR44-{i:02d}"] = unit_for("FPR44", i, {"0.0": -0.001})
    made = judged(units, MET, MET)
    assert made["T"] is None
    assert made["effects"]["FPR44"] == NOT_FOUND
    assert list(made["decision"]["rows"]) == ["1", "2"]


def test_a_cell_that_was_not_run_whole_judges_nothing() -> None:
    made = judged(all_units(), MET, MET, cells=["FR44", "FPR44"])
    assert made["nothing_to_find"] == {"FR44": SMALLER, "FR78": ABSENT, "HR44": ABSENT}
    assert list(made["decision"]["rows"]) == ["5"]
    made = judged(all_units(), MET, MET, cells=[])
    assert made["errors_of_alpha"]["in_words"] is None
    assert list(made["decision"]["rows"]) == ["5"]


def test_an_alpha_too_low_that_misleads_leaves_g2_open() -> None:
    units = all_units()
    for i in range(21):
        units[f"cat-FR44-{i:02d}"]["at"]["-0.2"]["gain"] = [10.0, 5.0]
    made = judged(units, MET, MET)
    assert made["errors_of_alpha"]["an_alpha_too_low_is_comparable"]
    assert made["G2"]["word"] == UNSETTLED


# --------------------------------------------------------------------------- tuning
def tuning_units(d_of_fp: float, stopped: int) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for c in ("F", "FP"):
        for i in range(21):
            d = d_of_fp if c == "FP" and i < stopped else 0.0
            out[f"tune-{c}-{i:02d}"] = {
                "base": {"epsilon": 0.0}, "processor_seconds": 1.0,
                "guard": {"d": d, "sequences": 40, "error": 0.02, "profile": [0.0] * 9},
            }  # fmt: skip
        for i in range(7):
            out[f"info-{c}-{i:02d}"] = {
                "base": {"epsilon": 0.02}, "processor_seconds": 1.0,
                "stated": {"error": 0.01, "nats_lost_0.3_off": 450.0},
            }  # fmt: skip
    return out


def test_the_threshold_is_the_smallest_that_is_quiet_in_both() -> None:
    made = judge.tuned(tuning_units(-0.12, 2))
    assert (made["t"], made["no_threshold_was_quiet_enough"]) == (0.05, False)
    made = judge.tuned(tuning_units(-0.12, 3))
    assert made["t"] == 0.15
    # At t = 0.15 an error of 0.1 cannot be seen at all, and one of 0.2 is seen every time.
    assert made["chance_that_G2_works"] == {"0.1": 0.0, "0.2": 1.0, "0.3": 1.0}
    assert made["G2_alive"]
    assert made["G1"]["F"]["ratio"] == pytest.approx(0.5)
    low, high = made["G1"]["F"]["range_95"]
    assert low < 0.5 < high
    made = judge.tuned(tuning_units(-0.4, 21))
    assert (made["t"], made["no_threshold_was_quiet_enough"]) == (0.25, True)
    assert not made["G2_alive"]
    assert "t = 0.25" in judge.tuned_text(made)


# --------------------------------------------------------------------------- the file
def test_combine_refuses_what_is_not_ready(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    amended(monkeypatch, 1)
    open_ = {"1": (UNDECIDED, ""), "2": (UNDECIDED, "")}
    with pytest.raises(gs.RefusedError, match="without a reason"):
        judge.combine(tmp_path, {**open_, "1": (FAILS, " ")}, "passed")
    with pytest.raises(gs.RefusedError, match="unfinished"):
        judge.combine(tmp_path, open_, "passed")
    with pytest.raises(gs.RefusedError, match="ceiling has not stopped"):
        judge.combine(tmp_path, open_, "passed", stopped=True)
    for name, unit in all_units().items():
        if "-FR44-" in name:
            write(tmp_path / f"{name}.json", unit | {"code": gs.code(), "processor_seconds": 1})
    with pytest.raises(gs.RefusedError, match=r"tuning\.json"):
        judge.combine(tmp_path, open_, "passed")
    (tmp_path / "tune").mkdir()
    tuning: dict[str, Any] = {"t": 0.2, "G2_alive": True}
    write(tmp_path / "tune/tuning.json", tuning)
    with pytest.raises(gs.RefusedError, match="not what tuning gave"):
        judge.combine(tmp_path, open_, "passed")
    write(tmp_path / "tune/tuning.json", tuning | {"t": T})
    write(tmp_path / "marks.json", {"code": "other"})
    with pytest.raises(gs.RefusedError, match="marks were made by other code"):
        judge.combine(tmp_path, open_, "passed")
    passed = {q: {"passed": True} for q in ("Q1", "Q2", "Q3")}
    write(tmp_path / "marks.json", {"code": gs.code(), **passed})
    out = tmp_path / "evidence.out"
    given = ["combine", "--work", str(tmp_path), "--out", str(out), "--q4", "passed"]
    assert judge.main([*given, "--v1", "fails", "--v1-reason", "nobody would act"]) == 0
    made = json.loads(out.read_text(encoding="utf-8"))
    assert list(made["decision"]["rows"]) == ["1", "5"]
    assert made["V"]["reasons"]["1"] == "nobody would act"
    assert len(made["units"]) == 21
    # The words come back from the units in the file alone.
    again = judge.judge(
        made["units"], ["FR44"], made["threshold"], alive=True, v=(FAILS, UNDECIDED), marks=True
    )
    assert json.loads(json.dumps(rounded(again)))["gains"] == made["gains"]
