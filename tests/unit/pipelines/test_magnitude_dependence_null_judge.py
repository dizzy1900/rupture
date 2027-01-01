"""The judge of the magnitude-dependence null: its arithmetic, its words and its rules.

SYNTHETIC only. The end-to-end run draws catalogues from index 900 on. The run of 96 in
``judged_run`` draws nothing: its result files hold invented numbers that exercise the rules.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from scipy import optimize, stats

from rupture.pipelines import magnitude_dependence_null as null
from rupture.pipelines import magnitude_dependence_null_judge as judge
from rupture.pipelines import magnitude_dependence_worlds as worlds
from rupture.pipelines.magnitude_dependence_null_judge import Design, word

K1 = {
    "passed": True,
    "counts": {"PASS": 1, "FAIL": 0, "NOTE": 0},
    "cases_not_asked_for": [],
    "lines": [
        {"quantity": "arms/F/cuts/C0 G_SM, pruned against not, study", "difference": 2e-5},
        {"quantity": "arms/F/cuts/C0 G_SM, pruned against not, reference", "difference": 9.0},
    ],
}
DEV = {
    "K2": {"tests": [{}], "failed": [], "passed": True},
    "K6": {"within": 18, "of": 18, "passed": True},
}


# ------------------------------------------------------------------------- arithmetic
@pytest.mark.parametrize(
    ("count", "n", "expected"),
    [
        (10, 96, "reached"), (9, 96, "in between"), (2, 96, "in between"), (1, 96, "rare"),
        (0, 96, "not found in 96 tried"), (96, 96, "reached"),
        (1, 80, "in between"), (0, 80, "not found in 80 tried"), (1, 64, "in between"),
        (1, 60, "in between"), (0, 60, "not found in 60 tried"),
        (30, 59, "no word: fewer than 60 catalogues"),
    ],
)  # fmt: skip
def test_words(count: int, n: int, expected: str) -> None:
    assert word(count, n) == expected


@pytest.mark.parametrize("n", [96, 80, 64, 60])
def test_reached_begins_where_the_lower_limit_passes_five_percent(n: int) -> None:
    first = next(k for k in range(n + 1) if word(k, n) == "reached")
    exact = stats.binomtest(first, n).proportion_ci(0.9, "exact")
    before = stats.binomtest(first - 1, n).proportion_ci(0.9, "exact")
    assert before.low < 0.05 <= exact.low


@pytest.mark.parametrize(("count", "n"), [(0, 96), (1, 96), (10, 96), (96, 96), (17, 60)])
def test_limits_are_the_exact_ones(count: int, n: int) -> None:
    exact = stats.binomtest(count, n).proportion_ci(0.9, "exact")
    assert judge.limits(count, n) == pytest.approx((exact.low, exact.high), abs=1e-9)


def test_a_spread_is_over_catalogues() -> None:
    row = judge.spread(np.array([1.0, 2.0, 3.0, 6.0, math.nan]))
    assert (row["n"], row["mean"], row["max"], row["p50"]) == (4, 3.0, 6.0, 2.5)
    assert row["sd"] == pytest.approx(math.sqrt(14.0 / 3.0))
    assert row["se"] == pytest.approx(row["sd"] / 2.0)
    assert judge.spread(np.array([1.0]))["sd"] is None
    assert judge.spread(np.array([]))["mean"] is None


def test_differences_paired_and_not() -> None:
    a, b = np.array([1.0, 3.0, 5.0]), np.array([0.0, 2.0, 4.5])
    paired = judge.differ(a, b, paired=True)
    assert paired["difference"] == pytest.approx(2.5 / 3.0)
    assert paired["se"] == pytest.approx(stats.sem(a - b))
    apart = judge.differ(a, b, paired=False)
    assert apart["se"] == pytest.approx(math.hypot(stats.sem(a), stats.sem(b)))
    assert paired["above zero by three errors"]
    assert not apart["above zero by three errors"]


@pytest.mark.parametrize(("a", "b"), [(0.011, 3e-7), (0.02, 0.0), (0.0, 2e-6)])
def test_the_variance_fit_recovers_exact_inputs(a: float, b: float) -> None:
    n = np.arange(1, 17) * 598.0
    found = judge.fit_variance(n, a * n + b * n**2)
    assert found == pytest.approx((a, b), rel=1e-6, abs=1e-12)


def test_the_search_for_events_against_closed_forms() -> None:
    # b = 0 and null mean 0: sqrt(N) = (1.645 sqrt(a0) + 0.842 sqrt(a1)) / gain per event
    truth, nothing = Design(16.0, 9570.0, 0.012, 0.0), Design(0.0, 9570.0, 0.010, 0.0)
    root = (1.645 * math.sqrt(0.010) + 0.842 * math.sqrt(0.012)) * 9570.0 / 16.0
    assert judge.fewest_events(truth, nothing) == math.ceil(root**2)
    # a = 0: a line against a constant
    flat = [Design(m, 1000.0, 0.0, 1e-4, grows=g) for m, g in ((20.0, True), (2.0, False))]
    assert judge.fewest_events(*flat) == math.ceil((2.0 + 2.487 * 10.0) / 0.02)
    both = Design(16.0, 9570.0, 0.012, 1e-7), Design(3.0, 9000.0, 0.010, 2e-7, grows=False)

    def margin(n: float) -> float:
        needed = 1.645 * math.sqrt(0.010 * n + 2e-7 * 9000.0**2)
        needed += 0.842 * math.sqrt(0.012 * n + 1e-7 * 9570.0**2)
        return 16.0 * n / 9570.0 - 3.0 - needed

    found = judge.fewest_events(*both)
    assert found == math.ceil(optimize.brentq(margin, 1.0, 1e9))
    assert judge.fewest_events(Design(-1.0, 100.0, 1.0, 0.0), nothing) is None


def test_the_printed_scatter_gives_the_plans_table() -> None:
    rows = judge.printed_scatter({})
    table = {
        "the fitted law's own expectation": 25_800, "primary as realised": 10_500,
        "forward": 9_900, "dynamic threshold": 7_600, "without the swarm cell": 4_300,
    }  # fmt: skip
    for name, events in table.items():
        assert round(rows[name]["events"], -2) == events
    cap = rows["rate cap 100 a day"]
    assert cap["times the events the cap leaves"] == pytest.approx(2.18, abs=0.005)
    assert cap["events"] < 21_000
    assert [k for k, v in rows.items() if v["set by two swarms"]] == list(rows)[:2]


# ------------------------------------------------------------------------- invented result files
def _block(gain: float, n: int, error: float) -> dict[str, Any]:
    gains = {"SM": gain, "SEP": gain + 2.0, "S0": 2.0}
    out: dict[str, Any] = {"N": n, "L": n // 2}
    for k, g in gains.items():
        out |= {f"G_{k}": g, f"SE_{k}": error, f"z_{k}": g / error}
    return out


def _stored(gain: float, n: int, contrast: float, *, whole: bool) -> dict[str, Any]:
    each = [gain / 16.0] * 16
    out = {
        "n_train": 4050, "fit": {"2B": [0.0, 0.0, contrast], "SM": [0.0, 0.0, 0.01],
                                 "SEP": [0.0, 0.0]},
        "converged": True, **_block(gain, n, 5.0), "forward": _block(gain * 0.625, 5980, 4.0),
        "quarters": {"N": [n // 16] * 16, "G_SM": each, "G_SEP": each},
    }  # fmt: skip
    if whole:
        out |= {
            "shift_loss": [15.0, 16.0],
            "shift_loss_forward": [5.0, 9.0],
            "classes": {"near": [gain / 2, 100], "hour": [gain / 4, 400], "later": [gain / 4, n]},
        }
    return out


def invented(
    world: str,
    index: int,
    gain: float,
    *,
    contrast: float = 0.0,
    by_cut: dict[str, float] | None = None,
    left: float = 0.95,
    capped: tuple[int, int] = (8000, 8500),
    edge: bool = False,
) -> dict[str, Any]:
    """A result file's record with made-up numbers; a small wobble keeps every spread positive."""
    wobble = math.sin(1.0 + index)
    size = {"C0": 9568, "C1": 9421, "C2": round(9568 * left), "C3a": capped[0], "C3b": capped[1]}
    cuts = {
        c: {
            "free": _stored((by_cut or {}).get(c, gain) + wobble, n, contrast, whole=True),
            "pos": _stored(gain + wobble, n, max(contrast, 0.0), whole=False),
        }
        for c, n in size.items()
    }
    tree = {"C0": {"free": _stored(gain + 2.0 * wobble, 9568, contrast + wobble / 9, whole=False)}}
    law = worlds.Settings().occurrence("A0")
    return {
        "synthetic": True, "index": index, "world": world, "seconds": 1.0,
        "counts": dict.fromkeys(judge.COUNTS, 9568),
        "occurrence": {
            "K": law.k, "alpha": law.alpha, "c": law.c, "p": law.p, "d": law.d,
            "rates": [3.4 / 40.0] * 40, "loglik_reduced": -2.5e4, "loglik_all": -2.5e4 + 0.01,
            "on_edge": edge, "converged": True,
        },
        "arms": {"F": cuts, "T": tree, **({"O": tree} if world in null.ARM_O_WORLDS else {})},
    }  # fmt: skip


def write_settings(path: Path, names: list[str], catalogues: int) -> Path:
    path.write_text(
        json.dumps(
            {
                "alpha_r": 1.6,
                "background": dict.fromkeys(worlds.PROCESSES, 3.4),
                "catalogues": catalogues,
                "worlds": names,
                "worlds_with_arm_o": [w for w in names if w in null.ARM_O_WORLDS],
                "fine": False,
            }
        )
    )
    return path


Recipe = dict[str, dict[str, Any]]


def judged_run(folder: Path, recipe: Recipe, n: int = 96) -> dict[str, Any]:
    """Judge ``n`` invented catalogues a world. ``high`` of them are given the larger gain."""
    settings, work = write_settings(folder / "settings.json", list(recipe), n), folder / "work"
    work.mkdir()
    stamp = null.stamp(settings)
    for world, how in recipe.items():
        rest = {k: v for k, v in how.items() if k not in ("gain", "high", "cut", "lost")}
        for i in range(n):
            lifted = i < how.get("high", 0)
            base, top = how.get("gain", -5.0), 40.0
            if "cut" in how:
                rest["by_cut"] = {how["cut"]: top if lifted else base}
                value = base
            else:
                value = top if lifted else base
            record = {"stamp": stamp, **invented(world, i, value, **rest)}
            if i >= n - how.get("lost", 0):
                record["failed"] = "ValueError('invented')"
            (work / null.result_name(i, world)).write_text(json.dumps(record))
    result = judge.judge(work, settings, DEV, K1)
    json.dumps(result, allow_nan=False)
    return result


def said(result: dict[str, Any]) -> dict[str, Any]:
    """What the rules choose, with the marks set aside (the invented marks need not pass)."""
    words: dict[str, Any] = result["words"]
    return words.get("by rule, before the marks are applied", words)


PLAIN: Recipe = {
    "A1": {}, "A2": {}, "A3": {}, "A6": {"contrast": 0.05}, "R1": {}, "R2a": {}, "R2b": {},
    "PA39": {"gain": 20.0, "contrast": 0.39}, "PR39a": {"gain": 20.0, "contrast": 0.39},
    "PR39b": {"gain": 20.0, "contrast": 0.39},
}  # fmt: skip


def rules(result: dict[str, Any]) -> list[tuple[str, str]]:
    return [(s["rule"], s["numbers"].get("world", "")) for s in said(result)["sentences"]]


def test_no_world_reached_and_a_rare_one_is_said_inside(tmp_path: Path) -> None:
    result = judged_run(tmp_path, PLAIN | {"A3": {"high": 1}})
    words = said(result)
    first = words["sentences"][0]
    assert words["outcome"] == "no world reached"
    assert words["opening"] is None
    assert first["headline"]
    assert "The most was 1 of 96 in A3" in first["text"]
    assert "magnitude error and rounding (A3) gave the figure primary in 1 of 96" in first["text"]
    assert "Ninety-six catalogues cannot tell" in first["text"]
    row = result["figures"]["A3"]["C0"]["total"]
    assert row["a gain of that size"]["word"] == "rare"
    assert row["the published result"]["word"] == "not found in 96 tried"  # no contrast
    assert result["figures"]["PA39"]["C0"]["total"]["at most that gain"]["count"] == 96
    assert ("planted worlds", "PA39") in rules(result)
    assert set(words["not run"]) == {"A4", "A7", "R5", "PA74", "PR39", "PR74b"}
    # the evidence says which marks are missing, and no verdict follows
    assert result["marks"]["K5"]["passed"] is None
    assert "PA74" in result["marks"]["K4"]["not run"]
    assert result["marks"]["K7"]["largest_move"] == 2e-5
    assert result["verdict"]["verdict"].startswith("no")
    assert all(s["rule"] == "a mark fails" for s in result["words"]["sentences"])


def test_a_primary_reached_by_error_carries_the_headline(tmp_path: Path) -> None:
    result = judged_run(tmp_path, PLAIN | {"A3": {"high": 12, "contrast": 0.4}})
    words = said(result)
    first = words["sentences"][0]
    assert words["outcome"] == "a null world reaches the primary"
    assert first["headline"]
    assert "12 of 96" in first["text"]
    assert judge.JOINT in first["text"]
    assert judge.OWN_CLAUSE not in first["text"]
    assert first["numbers"]["result"]["count"] == 12  # contrast and both losses are there too
    assert not any(rule == "no world reached" for rule, _ in rules(result))


def test_a_world_of_our_own_making_carries_no_headline_alone(tmp_path: Path) -> None:
    recipe = {"A1": {}, "A4": {"high": 20}, "A3": {}, "PA39": {"gain": 20.0, "contrast": 0.39}}
    (tmp_path / "one").mkdir()
    first = said(judged_run(tmp_path / "one", recipe))["sentences"][0]
    assert not first["headline"]
    assert judge.OWN_CLAUSE in first["text"]
    (tmp_path / "two").mkdir()
    both = said(judged_run(tmp_path / "two", recipe | {"A3": {"high": 20}}))["sentences"][:2]
    assert all(s["headline"] and judge.OWN_CLAUSE not in s["text"] for s in both)


@pytest.mark.parametrize(
    ("b", "left", "allowed"),
    [(20, 0.95, True), (20, 0.99, False), (0, 0.95, False)],
)
def test_missing_aftershocks_need_both_curves_and_a_real_exposure(
    tmp_path: Path, b: int, left: float, allowed: bool
) -> None:
    """A share of 5 % removed is inside the factor 2, 1 % is not; one curve alone is not enough."""
    recipe = PLAIN | {"R2a": {"high": 20, "left": left}, "R2b": {"high": b, "left": left}}
    result = judged_run(tmp_path, recipe)
    texts = [s["text"] for s in said(result)["sentences"] if s["numbers"].get("world") == "R2a"
             and s["rule"] == "a null world reaches the primary"]  # fmt: skip
    assert len(texts) == 1
    assert (judge.UNREALISTIC in texts[0]) is not allowed
    assert said(result)["missing aftershocks, the rule"]["R2a"]["C0"]["allowed"] is allowed


def test_a_figure_after_a_cut(tmp_path: Path) -> None:
    (tmp_path / "one").mkdir()
    result = judged_run(tmp_path / "one", PLAIN | {"A3": {"high": 15, "cut": "C1"}})
    words = said(result)
    first = words["sentences"][0]
    assert words["outcome"] == "a figure after a cut is reached"
    assert first["text"].startswith("The primary gain is larger than what independent")
    assert "(PA39) gave at least that figure in 96 of 96 and at most in 0 of 96" in first["text"]
    assert "pairs looked at: 42" in first["text"]
    # one cap alone: no word, and the plan has no sentence for it
    (tmp_path / "two").mkdir()
    alone = said(judged_run(tmp_path / "two", PLAIN | {"A3": {"high": 15, "cut": "C3a"}}))
    assert alone["outcome"] == "reached in a way the plan has no sentence for"
    first = alone["sentences"][0]
    assert (first["rule"], first["headline"]) == ("reached, and the plan has no sentence", False)
    assert "rate cap 100 a day (7.55 nats) in 15 of 96" in first["text"]
    assert "rate cap 200 a day: not found in 96 tried" in first["text"]


def test_the_forward_figure_alone_is_said_with_its_numbers(tmp_path: Path) -> None:
    """About 10.3 nats in the forward window, above 8.82; no other figure is reached."""
    low = dict.fromkeys(("C1", "C2", "C3a", "C3b"), -5.0)
    words = said(judged_run(tmp_path, PLAIN | {"A3": {"gain": 16.5, "by_cut": low}}))
    assert [k for k, v in words["reached"].items() if v] == ["forward"]
    assert words["outcome"] == "reached in a way the plan has no sentence for"
    assert "figure forward (8.82 nats) in 96 of 96" in words["sentences"][0]["text"]


def test_an_idle_cap_is_not_compared(tmp_path: Path) -> None:
    """A median share removed under 0.5 % (47 of 9,568) gives the capped figure no word."""
    recipe = PLAIN | {"A3": {"high": 15, "cut": "C3a", "capped": (9521, 9521)},
                      "A6": {"contrast": 0.05, "capped": (9520, 9530)},
                      "PA39": {"gain": 20.0, "contrast": 0.39, "capped": (9500, 9568)}}  # fmt: skip
    result = judged_run(tmp_path, recipe)
    table = result["failed_and_without_words"]
    assert table["A3"]["cap idle here"] == ["C3a", "C3b"]
    assert table["A6"]["cap idle here"] == ["C3b"]
    assert result["exposure"]["A3"]["C3a"]["cap idle here"]
    assert result["exposure"]["A3"]["C3a"]["removed"]["p50"] == pytest.approx(47 / 9568)
    row = result["figures"]["A3"]["C3a"]["total"]["a gain of that size"]
    assert (row["count"], row["word"]) == (15, "no word: cap idle here")
    words = said(result)
    assert words["reached"]["C3a"] == []
    first = words["sentences"][0]
    assert words["outcome"] == "no world reached"
    assert first["numbers"]["pairs looked at"] == 7 * 6 - 3
    assert first["numbers"]["count"] == 0  # the 15 of the idle cap are not "the most"
    assert "Cap idle, so not compared: A3 C3a, A3 C3b, A6 C3b." in first["text"]
    planted = next(s["text"] for s in words["sentences"] if s["rule"] == "planted worlds")
    assert "rate cap 200 a day has a cap idle here" in planted


@pytest.mark.parametrize(("lost", "silent"), [(1, False), (2, True)])
def test_a_world_that_lost_more_than_two_percent_has_no_words(
    tmp_path: Path, lost: int, silent: bool
) -> None:
    """One of 96 is 1.04 %, two are 2.08 %."""
    recipe = PLAIN | {"A3": {"gain": 12.0, "high": 40, "lost": lost}}
    result = judged_run(tmp_path, recipe)
    table = result["failed_and_without_words"]
    assert set(table) == set(recipe)
    assert [table["A3"][k] for k in ("judged", "failed")] == [96, lost]
    assert table["A1"]["failed"] == 0
    assert (table["A3"]["no words"] is not None) is silent
    words = said(result)
    assert (words["reached"]["C0"] == []) is silent
    row = result["figures"]["A3"]["C0"]["total"]["a gain of that size"]
    assert row["count"] == 40
    if silent:
        assert row["word"] == judge.NO_WORD_FAILED
        text = words["sentences"][0]["text"]
        assert f"A3: {judge.NO_WORD_FAILED}; its most was 94 of 94" in text
        adds = [s for s in words["sentences"] if s["rule"] == "what a fault adds"]
        assert [s["text"] for s in adds] == [f"A3: {judge.NO_WORD_FAILED}."]


def test_a_world_that_failed_everywhere_is_named(tmp_path: Path) -> None:
    result = judged_run(tmp_path, PLAIN | {"R2b": {"lost": 96}})
    assert result["failed_and_without_words"]["R2b"]["failed"] == 96
    assert "R2b" not in said(result)["not run"]
    assert f"R2b: {judge.NO_WORD_FAILED}." in said(result)["sentences"][0]["text"]


def test_the_check_against_the_authors_nulls_opens_every_headline(tmp_path: Path) -> None:
    result = judged_run(tmp_path, PLAIN | {"A6": {"gain": 9.0}, "A3": {"high": 12}})
    assert result["authors_nulls"]["fails"]
    assert result["authors_nulls"]["differs"] == ["96 of 96 catalogues of A6 lie above 6.89 nats"]
    headlines = [s for s in said(result)["sentences"] if s["headline"]]
    assert headlines
    assert all(s["text"].startswith("Our version of the procedure") for s in headlines)


def test_faults_edges_and_few_catalogues(tmp_path: Path) -> None:
    (tmp_path / "one").mkdir()
    one = judged_run(tmp_path / "one", PLAIN | {"A3": {"gain": 12.0}, "A6": {"edge": True}})
    adds = one["fault_adds"]["A3"]["C0"]["SM"]["total"]
    assert adds["paired"]
    assert adds["difference"] == pytest.approx(17.0)
    assert {("what a fault adds", "A3"), ("the normal test", "A3")} <= set(rules(one))
    caps = [s for s in said(one)["sentences"] if judge.CAP_CLAUSE in s["text"]]
    assert [s["numbers"]["figure"] for s in caps] == ["C3a", "C3b"]
    assert one["marks"]["K6"]["worlds_without_words"] == ["A6"]
    said_of = one["figures"]["A6"]["C0"]["total"]["a gain of that size"]["word"]
    assert said_of.startswith("no word")
    (tmp_path / "two").mkdir()
    two = judged_run(tmp_path / "two", {"A1": {}, "A3": {"high": 30}}, n=40)
    assert not two["marks"]["K8"]["passed"]
    assert said(two)["reached"]["C0"] == []


# ------------------------------------------------------------------------- reading
def test_foreign_files_are_refused_and_incomplete_catalogues_left_out(tmp_path: Path) -> None:
    settings = write_settings(tmp_path / "settings.json", ["A1", "A3"], 3)
    stamp, work = null.stamp(settings), tmp_path / "work"
    work.mkdir()
    with pytest.raises(ValueError, match="no catalogue"):
        judge.load(work, settings)

    def put(world: str, index: int, **more: Any) -> Path:
        path = work / null.result_name(index, world)
        path.write_text(json.dumps({"stamp": stamp, **invented(world, index, 0.0), **more}))
        return path

    for index in range(2):
        put("A1", index)
    put("A1", 2, failed="ValueError('too many')")
    put("A3", 0)
    put("A3", 2)
    found, _, account = judge.load(work, settings)
    assert account["indices judged"] == [0, 2]
    assert account["catalogues listed"] == 3
    assert account["files of incomplete catalogues, not judged"] == 1
    assert found["A1"].index.tolist() == [0]
    assert found["A3"].index.tolist() == [0, 2]
    assert account["failed, by world"] == {"A1": 1, "A3": 0}
    stray = put("A6", 0)
    with pytest.raises(ValueError, match="no part of the run"):
        judge.load(work, settings)
    stray.unlink()
    put("A3", 1, stamp=stamp | {"plan": "other"})
    with pytest.raises(ValueError, match="other code, plan or settings"):
        judge.load(work, settings)


def test_a_small_run_of_the_study_end_to_end(tmp_path: Path) -> None:
    """Two development catalogues of four worlds on the shortened clock, through the files."""
    names, indices = ["A1", "R1", "R2b", "PR39b"], range(900, 902)
    settings, work = write_settings(tmp_path / "s.json", names, 2), tmp_path / "work"
    work.mkdir()
    source, stamp = null.Catalogues(null.check_settings(), judged=False), null.stamp(settings)
    for i in indices:
        for world in names:
            record = null.make_result(i, world, source, arm_o=world == "A1", fine=False)
            (work / null.result_name(i, world)).write_text(json.dumps({"stamp": stamp, **record}))
    with pytest.raises(ValueError, match="no part of the run"):
        judge.judge(work, settings, DEV, K1)  # the settings list catalogues 0 and 1
    result = judge.judge(work, settings, DEV, K1, indices)
    assert result["verdict"]["verdict"] == "no: development catalogues"
    out, beside = tmp_path / "evidence.json", tmp_path / "rows.json.gz"
    judge.write(result, out, beside)
    again, content = json.loads(out.read_text()), beside.read_bytes()
    assert again["synthetic"] is True
    assert again["per_catalogue"]["file"] == beside.name
    assert again["per_catalogue"]["sha256"] == hashlib.sha256(content).hexdigest()
    judge.write(result, out, tmp_path / "other.json.gz")  # no time and no name inside
    assert (tmp_path / "other.json.gz").read_bytes() == content
    # the second file alone gives the means back, to its rounding
    table = json.loads(gzip.decompress(content))
    assert table["synthetic"] is True
    for world in names:
        columns = table["worlds"][world]
        assert columns["index"] == [900, 901]
        assert ("occurrence.K" in columns) is (world == "A1")  # mark K9 alone reads it
        assert "counts.events" not in columns
        assert np.mean(columns["F.C0.free.G_SM"]) == pytest.approx(
            again["gains"][world]["C0"]["SM"]["total"]["mean"], abs=2e-6
        )


def spread_out(value: Any, rng: np.random.Generator) -> Any:
    """Every number moved by its own random amount, so that none repeats and all have digits."""
    if isinstance(value, dict):
        return {k: spread_out(v, rng) for k, v in value.items()}
    if isinstance(value, list):
        return [spread_out(v, rng) for v in value]
    if isinstance(value, bool | str):
        return value
    if isinstance(value, int):
        return max(0, value + int(rng.integers(-150, 150)))
    return value + float(rng.normal(0.0, 0.1 + 0.2 * min(abs(value), 20.0)))


def test_the_command_line_writes_two_small_files(tmp_path: Path) -> None:
    """All sixteen worlds, 256 invented catalogues each: the second file stays under 4 MB."""
    settings = write_settings(tmp_path / "settings.json", list(worlds.WORLDS), 256)
    work, stamp, rng = tmp_path / "work", null.stamp(settings), np.random.default_rng(900)
    work.mkdir()
    for world in worlds.WORLDS:
        for i in range(256):
            record = invented(world, i, 3.0, contrast=0.1)
            if world in null.FINE_WORLDS:
                record["arms"]["F"]["C0"]["fine"] = record["arms"]["T"]["C0"]["free"]
            record |= {k: spread_out(record[k], rng) for k in ("counts", "occurrence", "arms")}
            (work / null.result_name(i, world)).write_text(json.dumps({"stamp": stamp, **record}))
    for name, content in (("dev", DEV), ("k1", K1)):
        (tmp_path / name).write_text(json.dumps(content))
    out = tmp_path / "evidence.json"
    arguments = ["--work", work, "--settings", settings, "--dev-marks", tmp_path / "dev",
                 "--k1", tmp_path / "k1", "--out", out]  # fmt: skip
    assert judge.main([str(a) for a in arguments]) == 0
    evidence = json.loads(out.read_text())
    beside = tmp_path / "evidence_catalogues.json.gz"
    assert beside.stat().st_size == evidence["per_catalogue"]["bytes"] < 4_000_000
    assert out.stat().st_size < 4_000_000
    assert len(json.loads(gzip.decompress(beside.read_bytes()))["worlds"]) == 16
    assert set(evidence["run"]["sha256"]) == {"judge", "dev_marks", "k1"}
