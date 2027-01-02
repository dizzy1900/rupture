"""The page of ADR-0117 says what its evidence says, recounted from the scores. SYNTHETIC."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from scipy import stats

ROOT = Path(__file__).resolve().parents[3]
PAGE = (ROOT / "docs/TOLD_BEFOREHAND.md").read_text(encoding="utf-8").replace("\u2212", "-")
FIRST = PAGE.split("## 1. One page for the owner")[1].split("\n## 2. ")[0]
FOLDER = ROOT / "experiments/_told-beforehand"
SIZES = (125, 250, 500, 1000, 2000)
RIGHT = ("home", "nothing", "clock", "hidden", "missing")
WRONG = ("near", "far", "blind", "sealed-a", "sealed-b", "sealed-c")
WORDS = {
    "better": "better",
    "harm": "harm",
    "a clear small loss": "small loss",
    "better in the mean only": "mean only",
    "ahead in the typical catalogue only": "typical only",
    "not settled": "not settled",
}


@pytest.fixture(scope="module")
def evidence() -> dict[str, Any]:
    text = (ROOT / "docs/evidence/told_beforehand.json").read_text(encoding="utf-8")
    assert "/Users/" not in text
    assert "/home/" not in text
    made: dict[str, Any] = json.loads(text)
    return made


def _less(evidence: dict[str, Any], cell: str, first: str, second: str) -> np.ndarray:
    """Each catalogue's difference of two entrants, limited to 0.1 either way."""
    held = evidence["scores"][cell]
    pairs = [
        (a, b) for a, b in zip(held[first], held[second], strict=True)
        if a is not None and b is not None
    ]  # fmt: skip
    return np.asarray(np.clip(np.array([a - b for a, b in pairs]), -0.1, 0.1))


def _rows(heading: str) -> list[list[str]]:
    part = PAGE.split(heading)[1].split("\n### ")[0].split("\n## ")[0]
    return [[c.strip(" *`") for c in line.split("|")[1:-1]]
            for line in part.splitlines() if line.startswith("| *")]  # fmt: skip


def _ahead(x: np.ndarray, said: int) -> bool:
    """The program counted with unrounded scores; the stored ones have five decimals."""
    return abs(int((x > 0).sum()) - said) <= int((np.abs(x) <= 2.1e-5).sum())


def _word(found: dict[str, Any]) -> str:
    return WORDS[found["verdict"]] + (", level" if found.get("level") else "")


def _cell(world: str, size: str) -> str:
    return f"{world}-{size.replace(',', '')}"


def test_the_evidence_is_the_frozen_programs(evidence: dict[str, Any]) -> None:
    freeze = json.loads((FOLDER / "freeze.json").read_text(encoding="utf-8"))
    assert evidence["data"] == "SYNTHETIC"
    assert "SYNTHETIC" in PAGE.split("\n## 1.")[0]
    assert freeze["A"]["hash"].startswith(evidence["code"]["A"])
    assert freeze["B"]["hash"].startswith(evidence["code"]["B"])
    amendment = (FOLDER / "amendment.md").read_text(encoding="utf-8")
    assert all(f"`{evidence['code'][k]}" in amendment for k in "ABC")
    assert evidence["cut_short"] is False
    assert evidence["dropped"] == []
    assert len(evidence["cells"]) == 43
    assert sum(c["catalogues"] for c in evidence["cells"].values()) == 1860
    assert all(not c["failed"] and not c["refused"] for c in evidence["cells"].values())
    assert "1,860 catalogues in 43 cells, judged once" in PAGE
    assert evidence["statement"] in PAGE
    assert f"*{evidence['statement']}*" in FIRST


def test_the_three_answers(evidence: dict[str, Any]) -> None:
    first = evidence["answers"]["1 stronger when told right"]
    assert first["answer"] == "yes, up to 500 events, but models we already had do it"
    assert first["harm_in"] == []
    assert first["held_back_in"] == []
    second = evidence["answers"]["2 nothing lost when told wrong"]
    assert second["answer"] == "no"
    assert second["cells_judged"] == 18
    third = evidence["answers"]["3 says so"]
    shown = [w for w in WRONG if third["by_world"][w]["shown_to_warn"]]
    assert shown == ["blind", "sealed-a"]
    assert (
        "yes to the first, but the models we already had do as much. "
        "No to the second. No to the third." in FIRST
    )
    assert second["counts"]["etas"]["nothing that matters"] == 17
    assert "no loss that matters was found in 17 of the 18 cells" in FIRST
    assert second["counts"]["etas-wide"]["a loss that matters"] == 8
    assert "a loss in 8 of the 18 cells" in FIRST
    assert second["deep_losses_over_the_sizes"] == {}


def test_the_first_pages_table(evidence: dict[str, Any]) -> None:
    lines = [line for line in FIRST.splitlines() if line.startswith("| ")]
    body = [[c.strip() for c in line.split("|")[1:-1]] for line in lines[1:9]]
    assert [c.replace(",", "") for c in lines[0].split("|")[2:-1]] == [f" {n} " for n in SIZES]
    plan = (
        ("home", "etas", "mean"), ("home", "etas", "median"), ("home", "etas", "ahead"),
        ("home", "etas-penalised", "mean"), ("home", "etas-wide", "mean"),
        ("nothing", "etas", "mean"), ("nothing", "etas-penalised", "mean"),
        ("nothing", "etas-wide", "mean"),
    )  # fmt: skip
    assert len(body) == len(plan)
    for (world, rival, what), row in zip(plan, body, strict=True):
        for n, text in zip(SIZES, row[1:], strict=True):
            cell = f"{world}-{n}"
            x = _less(evidence, cell, "told", rival)
            found = evidence["cells"][cell]["compare"][f"told less {rival}"]
            if what == "ahead":
                assert text == f"{found['ahead_in']} of {x.size}", cell
                assert _ahead(x, found["ahead_in"]), cell
            elif what == "median":
                assert float(text) == pytest.approx(found["median"], abs=5.1e-4), cell
            else:
                assert float(text.strip("*")) == pytest.approx(x.mean(), abs=5.1e-4), cell
                assert text.startswith("**") == (found["verdict"] == "better"), (cell, rival)
    home = evidence["cells"]["home-125"]["compare"]["told less etas"]
    assert round(home["mean"], 3) == 0.073
    assert "plain mean gain over fitted ETAS is 0.073" in FIRST


def test_the_table_against_the_three_kinds_of_etas(evidence: dict[str, Any]) -> None:
    rows = _rows("### 3.1 Against fitted ETAS")
    assert len(rows) == 43
    for world, size, count, *rest in rows:
        cell = _cell(world, size)
        assert int(count) == evidence["cells"][cell]["catalogues"]
        shown: tuple[list[str | None], ...] = (
            [*rest[0:4]],
            [rest[4], None, rest[5], rest[6]],
            [rest[7], None, rest[8], rest[9]],
        )
        for (text, median, ahead, verdict), rival in zip(
            shown, ("etas", "etas-penalised", "etas-wide"), strict=True
        ):
            x = _less(evidence, cell, "told", rival)
            found = evidence["cells"][cell]["compare"][f"told less {rival}"]
            assert text is not None
            assert ahead is not None
            mean, error = (float(v) for v in text.split(" ± "))
            assert x.size == int(count)
            assert mean == pytest.approx(x.mean(), abs=6e-5), cell
            assert error == pytest.approx(stats.sem(x), abs=6e-5), cell
            assert int(ahead) == found["ahead_in"], cell
            assert _ahead(x, found["ahead_in"]), cell
            if median is not None:
                assert float(median) == pytest.approx(found["median"], abs=6e-5), cell
            assert verdict == _word(found), (cell, rival)
            if found["verdict"] == "better":
                # the plan's two legs, recounted here: a clear mean and a clear majority
                assert stats.ttest_1samp(x, 0.0, alternative="greater").pvalue < 1e-3
                sign = stats.binomtest(
                    found["ahead_in"],
                    found["ahead_in"] + found["behind_in"],
                    0.5,
                    alternative="greater",
                )
                assert sign.pvalue < 1e-3
                assert found["mean"] > 0.0
            if found["verdict"] == "harm":
                assert stats.ttest_1samp(x, 0.0, alternative="less").pvalue < 1e-3
                assert x.mean() < -0.003


def test_the_table_against_the_earlier_told_models(evidence: dict[str, Any]) -> None:
    rows = _rows("### 3.2 Against the told models we already had")
    rivals = ("etas-prior", "form-prior", "reacting-prior", "fifth", "pretrained")
    assert len(rows) == 43
    for world, size, *shown in rows:
        cell = _cell(world, size)
        for text, rival in zip(shown, rivals, strict=True):
            found = evidence["cells"][cell]["compare"].get(f"told less {rival}")
            if text == "not run":
                assert found is None
                assert rival == "fifth"
                assert int(size.replace(",", "")) > 500
                continue
            assert found is not None
            mean, ahead, verdict = text.split(", ", 2)
            x = _less(evidence, cell, "told", rival)
            assert float(mean) == pytest.approx(x.mean(), abs=6e-5), cell
            assert int(ahead) == found["ahead_in"], cell
            assert _ahead(x, found["ahead_in"]), cell
            assert verdict == _word(found), (cell, rival)


def test_the_parts_the_second_copy_and_the_switch(evidence: dict[str, Any]) -> None:
    rows = _rows("### 3.3 What each part was worth")
    assert len(rows) == 22
    for world, size, *shown in rows:
        cell = _cell(world, size)
        for text, off in zip(shown, ("only-BC", "only-AC", "only-AB", "only-A"), strict=True):
            if text == "not run":
                assert off == "only-A"
                assert off not in evidence["scores"][cell]
                continue
            x = _less(evidence, cell, "without-D", off)
            assert x.size == 20
            mean, ahead = text.split(", ")
            assert float(mean) == pytest.approx(x.mean(), abs=6e-5), cell
            assert int(ahead) == int((x > 0).sum()), cell
    rows = _rows("### 3.4 Reading on, the second copy, and the switch")
    assert len(rows) == 43
    for world, size, still, copy, copy_says, switch, warned, switch_says in rows:
        cell = _cell(world, size)
        held = evidence["cells"][cell]
        if still == "not run":
            assert "told-still" not in evidence["scores"][cell]
        else:
            x = _less(evidence, cell, "told-soft", "told-still")
            assert x.size == 20
            assert float(still.split(", ")[0]) == pytest.approx(x.mean(), abs=6e-5), cell
        for text, says, pair in (
            (copy, copy_says, ("told-soft", "without-D")),
            (switch, switch_says, ("told", "told-soft")),
        ):
            assert float(text) == pytest.approx(_less(evidence, cell, *pair).mean(), abs=6e-5)
            assert says == _word(held["compare"][f"{pair[0]} less {pair[1]}"]), cell
        assert warned == f"{held['warned']} of {held['catalogues']}"
        assert held["warned"] == sum(evidence["scores"][cell]["warned"])
        assert switch_says != "better"
    assert "In no cell was `told` better than `told-soft`" in PAGE


def test_told_wrong(evidence: dict[str, Any]) -> None:
    rows = _rows("### 3.5 Told wrong: the eighteen cells")
    held = evidence["answers"]["2 nothing lost when told wrong"]["cells"]
    assert len(rows) == 18
    assert {r[0] for r in rows} == set(WRONG)
    lost = []
    for world, size, *shown in rows:
        cell = _cell(world, size)
        for (text, limit, outcome), rival in zip(
            (shown[0:3], shown[3:6]), ("etas", "etas-wide"), strict=True
        ):
            x = _less(evidence, cell, "told", rival)
            mean, error = (float(v) for v in text.split(" ± "))
            assert mean == pytest.approx(x.mean(), abs=6e-5), cell
            assert error == pytest.approx(stats.sem(x), abs=6e-5), cell
            assert float(limit) == pytest.approx(held[cell][rival]["loss_not_excluded"], abs=6e-5)
            assert outcome == held[cell][rival]["outcome"], cell
            if rival == "etas-wide" and outcome == "a loss that matters":
                lost.append(cell)
                assert 0.003 <= -x.mean() <= 0.005
        for text, pair in zip(
            shown[6:8], (("told-wide", "etas-wide"), ("told", "told-wide")), strict=True
        ):
            part, says = text.split(", ", 1)
            assert float(part) == pytest.approx(_less(evidence, cell, *pair).mean(), abs=6e-5)
            assert says == _word(evidence["cells"][cell]["compare"][f"{pair[0]} less {pair[1]}"])
    assert len(lost) == 8
    assert {c.rsplit("-", 1)[1] for c in lost} == {"125", "250"}
    assert {c.rsplit("-", 1)[0] for c in lost} == {"near", "far", "sealed-b", "sealed-c"}
    warned = sum(evidence["cells"][c]["warned"] for c in lost)
    count = sum(evidence["cells"][c]["catalogues"] for c in lost)
    assert (warned, count) == (11, 320)
    assert "In the eight cells where it lost, it warned in 11 of 320." in FIRST
    assert "warned in 11 of 320" in FIRST
    assert "went off in 11 of 320 catalogues" in PAGE


def test_the_warning(evidence: dict[str, Any]) -> None:
    third = evidence["answers"]["3 says so"]
    rows = _rows("### 3.6 The warning")
    assert [r[0] for r in rows] == [*RIGHT, *WRONG]
    for world, by_size, warned, silent, interval, shown, damaged, damaged_silent in rows:
        held = third["by_world"][world]
        flags = [
            flag
            for n in SIZES if f"{world}-{n}" in evidence["scores"]
            for flag in evidence["scores"][f"{world}-{n}"]["warned"]
        ]  # fmt: skip
        assert (
            warned == f"{sum(flags)} of {len(flags)}" == f"{held['warned']} of {held['catalogues']}"
        )
        assert int(silent) == len(flags) - sum(flags)
        low, high = (round(100 * v) for v in held["silent_interval"])
        assert interval == f"{low} to {high} %"
        assert shown == ("" if world == "home" else "yes" if held["shown_to_warn"] else "no")
        assert (int(damaged), int(damaged_silent)) == (held["damaged"], held["damaged_and_silent"])
        for piece in by_size.split("; "):
            n, text = piece.split(": ")
            cell = evidence["cells"][_cell(world, n)]
            assert text == f"{cell['warned']} of {cell['catalogues']}"
    home = third["false_alarms"]["home"]
    assert (home["warned"], home["catalogues"], home["within_band"]) == (15, 300, True)
    assert "15 of 300" in FIRST
    wrong = third["damaged, told wrong"]
    assert (wrong["damaged"], wrong["silent"], wrong["others"], wrong["others_warned"]) == (
        44, 41, 676, 102,
    )  # fmt: skip
    assert "The warning was silent in 41 of those 44." in FIRST
    assert "Of the 720 catalogues" in FIRST
    assert "Of the 676 that were not damaged it went off in 102" in PAGE
    right = third["damaged, told right"]
    assert (right["damaged"], right["silent"], right["damaged"] + right["others"]) == (5, 5, 1140)
    lost = ("near", "far", "sealed-b", "sealed-c")
    assert sum(third["by_world"][w]["warned"] for w in lost) == 22
    assert sum(third["by_world"][w]["catalogues"] for w in lost) == 480
    assert "the warning went off in **22 of 480** catalogues" in FIRST
    assert third["by_world"]["blind"]["warned"] == 55
    assert "(55 of 120)" in FIRST
    assert third["by_world"]["sealed-a"]["warned"] == 28
    assert "(28 of 120)" in FIRST


def test_whether_any_model_beat_it(evidence: dict[str, Any]) -> None:
    rivals = evidence["rivals"]

    def tally(name: str) -> tuple[int, int]:
        return rivals[name]["told better"], rivals[name]["told harmed or clearly below"]

    assert tally("etas") == (29, 0)
    assert tally("etas-penalised") == (28, 0)
    assert "it was better in 29 and 28 of them" in FIRST
    assert tally("adaptive")[1] == 0
    assert tally("etas-prior")[1] == 12
    assert "clearly ahead of it in 12 of 43 cells" in FIRST
    assert (tally("form-prior")[1], tally("reacting-prior")[1]) == (12, 9)
    assert "were ahead in 12 and 9 cells, `etas-wide` in 10, the network in 4" in FIRST
    assert tally("etas-wide")[1] == 10
    assert tally("pretrained")[1] == 4
    assert tally("told-soft") == (0, 4)
    assert all(rivals[name]["held back"] == 0 for name in rivals)
    generic = [c["compare"]["etas-wide less etas"]["verdict"] for c in evidence["cells"].values()]
    assert generic.count("better") == 22
    assert not {"harm", "a clear small loss"} & set(generic)
    assert "better than fitted ETAS in 22 of the 43 cells" in PAGE
    penalised = [
        c["compare"]["etas-penalised less etas"]["verdict"] for c in evidence["cells"].values()
    ]
    assert (penalised.count("better"), penalised.count("harm")) == (9, 3)
    worth = [w for held in evidence["scores"].values() for w in held["worth_at_fit"]]
    assert round(100 * float(np.mean(np.array(worth) < 3.0)), 1) == 6.6
    assert "6.6 % of the 1,860" in PAGE


def test_the_page_does_not_say_what_was_not_shown() -> None:
    lowered = PAGE.lower()
    for phrase in ("a better baseline", "safe when told wrong", "it knows when it is wrong"):
        assert phrase not in lowered
    for found in re.finditer("needs fewer earthquakes", lowered):
        assert "if the range is right" in lowered[found.start() : found.start() + 120]
    assert "failed by the letter" in FIRST
    assert "No range is set for any region here, and the model has not been run on one." in PAGE
    assert "adr/0117-told-beforehand.md" in PAGE
    for link in re.findall(r"\]\((\.\./[^)#]+|[a-z][^):#]*\.(?:md|json|py))(?:#[^)]*)?\)", PAGE):
        assert (ROOT / "docs" / link).resolve().exists(), link


def test_the_simplest_rival(evidence: dict[str, Any]) -> None:
    text = (ROOT / "docs/evidence/told_simplest_rival.json").read_text(encoding="utf-8")
    assert "/Users/" not in text
    rival = json.loads(text)
    assert rival["data"] == "SYNTHETIC"
    assert rival["statement"] == evidence["statement"]
    assert (
        (ROOT / "docs/evidence/told_simplest_rival.py")
        .read_text(encoding="utf-8")
        .startswith('"""SYNTHETIC.')
    )

    def less(cell: str, first: str, second: str) -> np.ndarray:
        held = evidence["scores"][cell]
        a = rival["scores"][first][cell] if first in rival["scores"] else held[first]
        b = rival["scores"][second][cell] if second in rival["scores"] else held[second]
        n = min(len(a), len(b))
        return np.asarray(np.clip(np.array(a[:n]) - np.array(b[:n]), -0.1, 0.1))

    rows = _rows("## 8. Who attacked it, and what changed")
    assert len(rows) == 5
    for name, count, gain, told, lead, ahead in rows:
        world, size = re.fullmatch(r"(\w+)\*, (\d+)(?: events)?", name).groups()  # type: ignore[union-attr]
        cell = f"{world}-{size}"
        x = less(cell, "told", "pull-slope")
        assert x.size == int(count) == len(rival["scores"]["pull-slope"][cell])
        assert float(gain) == pytest.approx(less(cell, "pull-slope", "etas").mean(), abs=6e-5)
        assert float(told) == pytest.approx(less(cell, "told", "etas")[: x.size].mean(), abs=6e-5)
        mean, error = (float(v) for v in lead.split(" ± "))
        assert mean == pytest.approx(x.mean(), abs=6e-5), cell
        assert error == pytest.approx(stats.sem(x), abs=6e-5), cell
        assert int(ahead) == int((x > 0).sum())
    for cell, said in (("home-125", "+0.0182"), ("nothing-125", "+0.0128")):
        assert len(rival["scores"]["etas-refit"][cell]) == 40
        assert float(said) == pytest.approx(less(cell, "etas-refit", "etas").mean(), abs=6e-5)
        assert said in PAGE.split("## 8. Who attacked it")[1]
    assert round(float(less("home-125", "told", "etas")[:40].mean()), 4) == 0.0290
    assert round(float(less("nothing-125", "told", "etas")[:40].mean()), 4) == 0.0151
    assert "got 0.018 of the model's 0.029 at 125 events in *home*" in FIRST
    assert "0.013 of its 0.015 where ETAS is right" in FIRST
    assert "got 0.027, 0.011 and 0.008 of the model's 0.030, 0.021 and 0.014" in FIRST
    assert "stayed 0.006 to 0.009 ahead of that rival in *home*" in FIRST


def test_what_the_last_review_added(evidence: dict[str, Any]) -> None:
    cells = evidence["cells"]
    wide = [_less(evidence, f"home-{n}", "etas-wide", "etas").mean() for n in (125, 250, 500)]
    told = [_less(evidence, f"home-{n}", "told", "etas").mean() for n in (125, 250, 500)]
    assert [round(float(v), 3) for v in wide] == [0.024, 0.013, 0.006]
    assert [round(float(v), 3) for v in told] == [0.030, 0.021, 0.014]
    assert wide[0] > told[0] / 2
    assert wide[1] > told[1] / 2
    assert wide[2] < told[2] / 2
    assert (
        "`etas-wide` alone gains 0.024 of the model's 0.030 at 125 events, 0.013 of 0.021 at 250 "
        "and 0.006 of 0.014 at 500: most of it with 125 and 250 events, less than half from 500 on"
    ) in FIRST
    leads = {
        world: [
            cells[f"{world}-{n}"]["compare"]["told less etas-wide"]["clipped_mean"]
            for n in (125, 250, 500)
        ]
        for world in ("blind", "sealed-a")
    }
    assert (round(min(leads["blind"]), 3), round(max(leads["blind"]), 3)) == (0.002, 0.005)
    assert (round(min(leads["sealed-a"]), 3), round(max(leads["sealed-a"]), 3)) == (0.041, 0.049)
    assert "by 0.002 to 0.005 in the blind world of ADR-0113, and by 0.041 to 0.049" in FIRST
    far = evidence["answers"]["2 nothing lost when told wrong"]["cells"]["far-250"]["etas"]
    assert far["outcome"] == "not settled"
    assert round(far["loss_not_excluded"], 4) == 0.0034
    assert "a loss of up to 0.0034 is not excluded" in FIRST
    generic = {
        n: sum(
            cells[f"{w}-{n}"]["compare"]["etas-wide less etas"]["verdict"] == "better"
            for w in (*RIGHT, *WRONG)
        )
        for n in (125, 250)
    }
    assert generic == {125: 10, 250: 8}
    assert "better in 10 of 11 worlds with 125 events and 8 of 11 with 250" in FIRST
    assert cells["sealed-a-500"]["warned"] == 11
    assert "had handed over in 11 of 40 catalogues" in FIRST
    rival = json.loads((ROOT / "docs/evidence/told_simplest_rival.json").read_text("utf-8"))
    refit = np.array(rival["scores"]["etas-refit"]["home-125"])
    lead = np.clip(np.array(evidence["scores"]["home-125"]["told"][:40]) - refit, -0.1, 0.1)
    assert (round(float(lead.mean()), 3), round(float(stats.sem(lead)), 3)) == (0.017, 0.004)
    assert int((lead > 0).sum()) == 33
    assert "0.017 ± 0.004 ahead of it in *home* (in 33 of 40 catalogues)" in FIRST
    handed = [
        (a < b)
        for world in ("blind", "sealed-a")
        for n in (125, 250, 500)
        for a, b, flag in zip(
            evidence["scores"][f"{world}-{n}"]["told"],
            evidence["scores"][f"{world}-{n}"]["told-soft"],
            evidence["scores"][f"{world}-{n}"]["warned"],
            strict=True,
        )
        if flag
    ]
    assert (sum(handed), len(handed)) == (74, 83)
    assert "in 74 of the 83 catalogues where it handed over" in FIRST
