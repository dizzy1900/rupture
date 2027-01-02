"""The larger-aftershock check: its reference, worlds, tests, units and marks. SYNTHETIC only."""

from __future__ import annotations

import itertools
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from scipy.stats import binom

from rupture.pipelines import larger_aftershock_chance as lac
from rupture.pipelines import larger_aftershock_chance_judge as judge


def rng(seed: int = 1) -> np.random.Generator:
    return np.random.default_rng(seed)


# ---------------------------------------------------------------- the reference
def test_the_reference_is_the_plans() -> None:
    assert lac.p("SZ-GENERIC", 6.0) == pytest.approx(0.0604, abs=5e-5)
    assert lac.p("SZ-GENERIC", 7.0) == pytest.approx(0.0377, abs=5e-5)
    assert lac.p("ANSR-SHALCON", 6.0) == pytest.approx(0.0693, abs=5e-5)
    assert lac.p("ANSR-OCEANBD", 6.0) == pytest.approx(0.0153, abs=5e-5)


def test_the_figures_of_section_2() -> None:
    made = judge.reference_figures()
    first = made["three_readings"][0]
    assert round(first["at_mean_a"], 4) == 0.0196
    assert round(first["at_most_likely_a"], 4) == 0.0464
    assert [round(r["over_mean_a"], 1) for r in made["three_readings"]] == [3.1, 1.9, 3.0, 3.5]
    assert [round(x, 4) for x in made["mix_mean_chance"].values()] == [0.0515, 0.0480, 0.0439]
    gaps = made["known_answers"]["largest_difference"]
    assert gaps["most_likely_a"] < 0.04
    assert gaps["distribution_of_a"] < 0.05
    felzer = made["felzer_2004_window"]
    assert round(felzer["two_days_strictly_larger_from_M6.0"], 3) == 0.029
    assert round(felzer["two_days_strictly_larger_from_M5.6"], 3) == 0.033
    larger, equal = made["selection"]["larger"], made["selection"]["equal_or_larger"]
    assert [round(x["over_the_mix"], 2) for x in larger] == [1.22, 1.14, 1.10]
    assert round(larger[0]["subduction_M6"], 2) == 1.32
    assert round(equal[0]["over_the_mix"], 2) == 1.31
    assert round(equal[0]["subduction_M6"], 2) == 1.44
    bound = made["stack_bound"]
    assert [round(x, 3) for x in bound.values()] == [0.047, 0.060, 0.529, 0.049, 0.052]
    assert made["region_of_a_place"] == "not run here"
    assert len(judge.REGION_POINTS) == 37


def test_weights_sum_to_one_and_only_the_smallest_are_dropped() -> None:
    whole = lac.weights("SZ-GENERIC", 7.0, drop=False)
    kept = lac.weights("SZ-GENERIC", 7.0)
    assert kept.sum() == pytest.approx(1.0, abs=1e-14)
    gone = kept == 0.0
    assert gone.any()
    assert whole[gone].sum() <= lac.TAIL
    assert whole[gone].max() < whole[~gone].min()


@pytest.mark.parametrize("region", ["SZ-GENERIC", "ANSR-ABSLOCB"])
def test_selection_turns_the_corrected_weights_into_the_tables(region: str) -> None:
    before = lac.corrected_weights(region, 6.0)
    assert before.sum() == pytest.approx(1.0, abs=1e-14)
    kept = before * np.exp(-lac.STRICTLY_LARGER * lac.lam(region, lac.A_GRID))
    np.testing.assert_allclose(kept / kept.sum(), lac.weights(region, 6.0), atol=1e-15)


@pytest.mark.parametrize("factor", lac.FACTORS)
def test_the_shift_gives_exactly_the_factor(factor: float) -> None:
    t, shift = lac.table("printed"), lac.shift_of(factor)
    chance = np.sum(t.w * -np.expm1(-t.rate * 10.0 ** shift[:, None]), axis=1)
    np.testing.assert_allclose(chance / t.chance, factor, rtol=1e-11)


def test_the_table_holds_the_reference() -> None:
    kind = lac.kind_of(np.array([9]), np.array([60]))
    assert lac.table("printed").chance[kind][0] == pytest.approx(lac.p("SZ-GENERIC", 6.0))
    assert lac.table("corrected").chance[kind][0] == pytest.approx(
        lac.corrected_p("SZ-GENERIC", 6.0)
    )


# ---------------------------------------------------------------- the tests
def test_t1_against_every_outcome_of_twelve_cases() -> None:
    chances = rng().uniform(0.01, 0.6, 12)
    law = np.zeros(13)
    for tosses in itertools.product((0, 1), repeat=12):
        law[sum(tosses)] += np.prod(np.where(tosses, chances, 1.0 - chances))
    np.testing.assert_allclose(lac.coin_sum(chances), law, rtol=1e-12)
    for s in range(13):
        upper, lower = lac.coin_tails(chances, s)
        assert upper == pytest.approx(law[s:].sum(), abs=1e-13)
        assert lower == pytest.approx(law[: s + 1].sum(), abs=1e-13)


@pytest.mark.parametrize("n", [1, 2, 33, 250, 1000])
def test_t1_against_the_binomial(n: int) -> None:
    chances = np.full(n, 0.05)
    np.testing.assert_allclose(
        lac.coin_sum(chances), binom.pmf(np.arange(n + 1), n, 0.05), rtol=1e-9, atol=1e-300
    )


def test_t1_against_one_coin_at_a_time() -> None:
    chances = rng(2).uniform(0.005, 0.2, 777)
    law = np.ones(1)
    for chance in chances:
        law = np.convolve(law, [1.0 - chance, chance])
    np.testing.assert_allclose(lac.coin_sum(chances), law, atol=1e-15)


def test_t2_keeps_the_first_case_of_each_zone() -> None:
    assert sorted(lac.first_of_each_zone(np.array([4, 2, 4, 7, 2, 7])).tolist()) == [0, 1, 3]


def test_the_zone_statistic() -> None:
    counts = np.array([[1, 0], [0, 2], [0, 0]])
    expected = np.array([0.5, 1.0, 0.25])
    d = counts - expected[:, None]
    np.testing.assert_allclose(
        lac.zone_statistic(counts, expected), d.sum(axis=0) / np.sqrt((d**2).sum(axis=0))
    )
    assert lac.zone_statistic(np.array([[1], [2]]), np.array([1.0, 2.0]))[0] == 0.0


def test_a_p_value_counts_ties_and_itself() -> None:
    assert lac.among(np.array([0, 1, 1, 2]), 1.0) == (4 / 5, 4 / 5)


def test_t3_takes_the_largest_over_the_ties() -> None:
    c = lac.draw(lac.WORLDS["G2"], 250, rng(3))
    by_tie, total = lac.drawn_tests(c, "printed", rng(4))
    told = lac.four_tests(c, "printed", rng(4))
    assert tuple(by_tie) == lac.TIES
    assert told["T3"] == tuple(max(v[k] for v in by_tie.values()) for k in (0, 1))
    assert told["T4"] == total
    for value in (*told["T3"], *told["T4"]):
        assert 1 <= round(value * 1000) <= 1000
        assert value * 1000 == pytest.approx(round(value * 1000))


def test_no_cases_say_nothing() -> None:
    nothing = np.zeros(0, dtype=np.int64)
    c = lac.Cases(nothing, nothing, nothing, np.zeros(0, dtype=np.bool_))
    assert set(lac.four_tests(c, "printed", rng()).values()) == {(1.0, 1.0)}


@pytest.mark.parametrize("reference", ["printed", "corrected"])
@pytest.mark.parametrize("tie", lac.TIES)
def test_the_grid_agrees_with_the_plain_version(tie: float, reference: str) -> None:
    """On the same random numbers fewer than one zone total in 1,000 differs, and by one."""
    c = lac.draw(lac.WORLDS["A"], 500, rng(5))
    t = lac.table(reference)
    x = lac.layout(c, t)
    r = rng(6)
    normals = r.standard_normal((len(x.starts), 400), dtype=np.float32)
    uniforms = r.random((x.cases, 400), dtype=np.float32)
    quick = lac.null_counts(x, t, tie, normals, uniforms)
    plain = lac.null_counts_plainly(x, t, tie, normals, uniforms)
    assert np.mean(quick != plain) < 1e-3
    assert np.max(np.abs(quick - plain)) <= 1


@pytest.mark.parametrize("tie", lac.TIES)
def test_the_tabulated_chances_average_to_the_reference(tie: float) -> None:
    """Over the zone's normal each case alone has exactly the table's chance, whatever the tie."""
    kinds = lac.kind_of(np.array([1, 9, 9]), np.array([60, 60, 72]))
    nodes = np.linspace(-lac.NODE_END, lac.NODE_END, lac.NODES)
    density = np.exp(-(nodes**2) / 2.0)
    t = lac.table("printed")
    mean = t.latent(tie, kinds)[kinds] @ density / density.sum()
    np.testing.assert_allclose(mean, t.chance[kinds], rtol=2e-4)


def test_the_averaged_chance_is_that_of_drawing_a_case_normal() -> None:
    """The plan's own words: z from both normals, then ``a``, then the chance."""
    t, n = lac.table("printed"), 200_000
    kind = int(lac.kind_of(np.array([9]), np.array([60]))[0])
    for shared in (-1.0, 2.0):
        z = math.sqrt(0.5) * shared + math.sqrt(0.5) * rng(7).standard_normal(n)
        at = t.index_of_a(np.full(n, kind), z)
        assert np.all(t.cumulative[kind][at] >= lac.ndtr(z))
        drawn = -np.expm1(-t.rate[kind, at])
        exact = t.chance_given(kind, 0.5, np.array([shared]))[0]
        assert abs(drawn.mean() - exact) < 4.0 * drawn.std() / math.sqrt(n)


# ---------------------------------------------------------------- the worlds
def expected_successes(name: str, c: lac.Cases) -> float:
    w = lac.WORLDS[name]
    if name == "E":
        rate = lac.table("printed").rate[lac.kind_of(c.region, c.tenths)]
        rate = rate * 10.0 ** (0.1 * (c.magnitude - 5.0))[:, None]
        by_a = lac.table("printed").w[lac.kind_of(c.region, c.tenths)]
        return float(np.sum(by_a * -np.expm1(-rate)))
    return w.factor * float(c.chance("corrected" if w.corrected else "printed").sum())


@pytest.mark.parametrize("name", [n for n, w in lac.WORLDS.items() if not w.catalogue])
def test_a_world_gives_what_it_says(name: str) -> None:
    w, r = lac.WORLDS[name], rng(8)
    gaps, got, wanted = [], 0.0, 0.0
    for _ in range(60):
        c = lac.draw(w, 500, r)
        assert len(c.zone) == len(c.region) == len(c.tenths) == len(c.success) == 500
        assert c.success.dtype == np.bool_
        assert c.zone.min() >= 0
        assert c.zone.max() < lac.ZONES * (2 if w.split else 1)
        assert c.tenths.min() >= 60
        for zone in np.unique(c.zone):
            assert len(set(c.region[c.zone == zone].tolist())) == 1
        one = expected_successes(name, c)
        gaps.append(float(c.success.sum()) - one)
        got, wanted = got + float(c.success.sum()), wanted + one
    if name == "D":  # a revision moves the chance a little, and the plan says it is a nuisance
        assert got / wanted == pytest.approx(1.0, abs=0.12)
    else:
        assert abs(np.mean(gaps)) < 4.0 * np.std(gaps) / math.sqrt(len(gaps))


def test_splitting_a_zone_halves_it() -> None:
    c = lac.draw(lac.WORLDS["Z100"], 1000, rng(9))
    whole = np.bincount(c.zone // 2)
    halves = np.bincount(c.zone, minlength=2 * len(whole)).reshape(-1, 2)
    assert abs(halves[:, 0].sum() - 500) < 80
    assert np.all(halves.sum(axis=1) == whole)


def test_world_d_against_drawing_every_follower() -> None:
    """The share of followers that read as large as the mainshock reads, one by one."""
    r, n = rng(10), 400_000
    j = np.floor(-10.0 * np.log10(1.0 - r.random(n))).astype(np.int64) - 2
    own = r.choice([-1, 0, 1], size=n, p=[0.15, 0.70, 0.15])
    for moved in (-1, 0, 1):
        share = float(np.mean(j + own >= moved)) * 10.0**0.2
        assert lac.read_as_large(np.array([moved]))[0] == pytest.approx(share, rel=0.01)


# ---------------------------------------------------------------- the rule
def by_hand(*events: tuple[int, float, int, bool]) -> lac.Catalogue:
    cell, when, tenths, deep = zip(*events, strict=True)
    return lac.Catalogue(np.array(cell), np.array(when), np.array(tenths), np.array(deep))


def test_the_rule_on_a_catalogue_by_hand() -> None:
    c = by_hand(
        (1, -30.0, 60, False),  # 0 before the span: no case, but it blocks
        (1, 50.0, 65, False),  # 1 blocked by 0
        (1, 200.0, 62, False),  # 2 a case
        (1, 205.0, 61, False),  # 3 its follower, smaller
        (1, 209.9, 62, False),  # 4 equal, within ten days: 2 succeeds
        (1, 295.0, 70, False),  # 5 blocked by 4, which is smaller
        (2, 300.0, 60, False),  # 6 a case in another cell
        (2, 310.1, 90, False),  # 7 larger, but after ten days; blocked by 6
        (2, 401.0, 60, False),  # 8 a case: 90.9 days after 7
        (3, 400.0, 61, True),  # 9 deep: removed, so it is no case
        (3, 405.0, 61, False),  # 10 a case, not blocked by 9
        (3, 406.0, 75, True),  # 11 deep: no success for 10
        (4, 4007.0, 60, False),  # 12 a case, just in time
        (4, 4010.0, 60, False),  # 13 its success
        (5, 4009.0, 60, False),  # 14 in the last ten days: no case
    )
    at, success = lac.apply_rule(c)
    assert at.tolist() == [2, 6, 8, 10, 12]
    assert success.tolist() == [True, False, False, False, True]


def test_the_rule_does_not_hang_on_the_order_of_the_list() -> None:
    c, _ = lac.draw_catalogue(lac.WORLDS["K"], 0.1, rng(11))
    mixed = rng(12).permutation(len(c.cell))
    other = lac.Catalogue(c.cell[mixed], c.time[mixed], c.tenths[mixed], c.deep[mixed])
    (at, success), (again, same) = lac.apply_rule(c), lac.apply_rule(other)
    assert len(at) > 200
    np.testing.assert_array_equal(at, mixed[again])
    np.testing.assert_array_equal(success, same)
    # a plain reading of the rule, event by event
    for i in rng(13).choice(len(c.cell), 150, replace=False).tolist():
        near = (c.cell == c.cell[i]) & ~c.deep
        before = near & (c.time < c.time[i]) & (c.time >= c.time[i] - 90.0)
        case = not c.deep[i] and 0.0 <= c.time[i] < 4008.0 and not before.any()
        assert case == (i in at)
        if case:
            after = near & (c.time > c.time[i]) & (c.time <= c.time[i] + 10.0)
            assert success[at.tolist().index(i)] == bool(np.any(c.tenths[after] >= c.tenths[i]))


@pytest.mark.parametrize("name", ["K", "K50", "K2"])
def test_a_catalogue_gives_near_what_it_says(name: str) -> None:
    w, r, got, wanted = lac.WORLDS[name], rng(14), 0, 0.0
    for _ in range(40):
        c = lac.draw(w, 500, r, 0.16)
        assert len(c.zone) == len(c.success)
        got += int(c.success.sum())
        wanted += w.factor * float(c.chance("printed").sum())
    assert got / wanted == pytest.approx(1.04, abs=0.15)  # neighbours by chance add a few per cent


def test_decay_times_follow_the_law() -> None:
    for region in (1, 4, 9):
        when = lac.decay_times(np.full(50_000, region), rng(15))
        row = lac.GENERIC_RJ[lac.REGIONS[region]]
        shares = [
            lac.omori_integral(row.p_value, row.c_value_days, 0.0, d) for d in (1.0, 10.0, 90.0)
        ]
        assert when.max() <= 90.0
        assert np.mean(when <= 1.0) == pytest.approx(shares[0] / shares[2], abs=0.01)
        assert np.mean(when <= 10.0) == pytest.approx(shares[1] / shares[2], abs=0.01)


def test_a_catalogue_needs_a_rate() -> None:
    with pytest.raises(lac.RefusedError, match="rate"):
        lac.draw(lac.WORLDS["K"], 250, rng())


# ---------------------------------------------------------------- units and marks
def test_a_finished_unit_is_passed_over(tmp_path: Path) -> None:
    asked: tuple[Any, ...] = ("rehearsal", tmp_path, ["A"], [250])
    list(lac.run(*asked, repetitions=2))
    path = tmp_path / "A-250.json"
    first = path.read_bytes()
    made = json.loads(first)
    assert made["repetitions"] == 2
    assert made["mean_cases"] == 250.0
    assert list(lac.run(*asked, repetitions=2)) == ["A 250: there already"]
    assert path.read_bytes() == first
    assert [f.name for f in tmp_path.iterdir()] == ["A-250.json"]
    with pytest.raises(lac.RefusedError, match="other code"):
        list(lac.run(*asked, repetitions=3))


def test_a_unit_comes_back_the_same() -> None:
    one, two = (lac.make_unit("C", 250, "rehearsal", 3) for _ in range(2))
    assert set(one["says"]["T3"]) == {"printed", "corrected"}
    assert one["says"] == two["says"]
    assert one["mean_successes"] == two["mean_successes"]


def test_the_judged_run_refuses_without_rates(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(lac, "RATES", tmp_path / "rates.json")
    asked = ["run", "--seeds", "judged", "--out", str(tmp_path / "units"), "--world", "A"]
    assert lac.main(asked) == 2
    assert "rates.json" in capsys.readouterr().err
    assert lac.main([*asked, "--repetitions", "5"]) == 2
    assert not (tmp_path / "units").exists()


def unit(world: str, size: int, share: float, seeds: str = "rehearsal") -> dict[str, Any]:
    n = lac.WORLDS[world].repetitions
    ways = {"too_low": round(share * n), "too_high": 0}
    return {
        "label": "SYNTHETIC",
        "world": world,
        "size": size,
        "seeds": seeds,
        "repetitions": n,
        "says": {t: {r: ways for r in lac.WORLDS[world].references} for t in lac.TESTS},
        "processor_seconds": 1.0,
        "code_sha256": "one",
    }


SOUND = {"F2": 0.95, "G2": 0.85, "F3": 1.0, "G3": 0.99}


def folder(at: Path, seeds: str = "rehearsal") -> Path:
    for world in lac.WORLDS:
        for size in lac.SIZES:
            made = unit(world, size, SOUND.get(world, 0.02), seeds)
            lac.write(at / lac.unit_name(world, size), made)
    return at


def test_combine_refuses_what_it_should(tmp_path: Path) -> None:
    folder(tmp_path)
    with pytest.raises(lac.RefusedError, match="rehearsal seeds"):
        judge.combine(tmp_path)
    made = judge.combine(tmp_path, rehearsal=True)
    assert made["outcome"] == "REHEARSAL, NOT JUDGED"
    assert str(tmp_path) not in json.dumps(made)
    other = unit("A", 250, 0.02) | {"code_sha256": "two"}
    lac.write(tmp_path / "A-250.json", other)
    with pytest.raises(lac.RefusedError, match="more than one version"):
        judge.combine(tmp_path, rehearsal=True)
    (tmp_path / "A-250.json").unlink()
    with pytest.raises(lac.RefusedError, match="missing"):
        judge.combine(tmp_path, rehearsal=True)


def test_combine_judges_judged_units(tmp_path: Path) -> None:
    made = judge.combine(folder(tmp_path, "judged"))
    assert made["outcome"] == "PASS"
    assert made["tests"]["T1"]["passes_from_size"] == 250
    assert made["tests"]["T1"]["by_size"]["250"]["smallest_factor_found"] == 2.0
    short = unit("A", 250, 0.02, "judged") | {"repetitions": 100}
    lac.write(tmp_path / "A-250.json", short)
    with pytest.raises(lac.RefusedError, match="repetitions"):
        judge.combine(tmp_path)


def marked(**shares: float) -> dict[str, Any]:
    units = {(w, 250): unit(w, 250, shares.get(w, SOUND.get(w, 0.02))) for w in lac.WORLDS}
    return judge.at_size(units, "T1", 250)


def test_the_marks_and_their_edges() -> None:
    assert marked()["holds"]
    assert marked(B50=0.034)["holds"]
    assert marked(B50=0.0344)["broken_in_right_worlds"] == ["B50"]
    assert marked(Z100=0.10)["holds"]
    assert marked(Z100=0.101)["broken_in_nuisance_worlds"] == ["Z100"]
    assert marked(G2=0.80)["finds_2"]
    assert not marked(G2=0.799)["finds_2"]
    assert marked(G2=0.799)["smallest_factor_found"] == 3.0
    assert marked(K2=1.0, E=1.0, G2full=1.0)["holds"]


def test_c_is_judged_against_the_corrected_chance_alone() -> None:
    c = unit("C", 250, 0.02)
    c["says"]["T1"]["printed"] = {"too_low": 3000, "too_high": 0}
    assert judge.said({("C", 250): c}, "T1", "C", 250) == (60, 3000)


def verdict(holds: bool, f2: bool, g2: bool) -> dict[str, bool]:
    return {"holds": holds, "finds_2_in_F2": f2, "finds_2_in_G2": g2, "finds_2": f2 and g2}


def test_the_outcome_words() -> None:
    good, blind = verdict(True, True, True), verdict(True, False, False)
    loose, half = verdict(False, True, True), verdict(True, True, False)
    assert judge.passes_from({250: blind, 500: good, 1000: blind}) == 500
    assert judge.passes_from({250: good, 500: good, 1000: loose}) is None
    assert judge.outcome_of({"T1": {250: loose, 500: loose}, "T3": {250: blind, 500: good}}) == (
        "PASS"
    )
    assert judge.outcome_of({"T1": {250: loose, 500: loose}, "T4": {250: blind, 500: half}}) == (
        "NOT SETTLED"
    )
    assert judge.outcome_of({"T1": {250: loose, 500: loose}, "T2": {250: blind, 500: blind}}) == (
        "STOP"
    )


def test_the_regime_table_reader() -> None:
    """A table whose every row is region 11 west of column 3600 and region 3 from there."""
    west, east = 3600 * 3601, 3601 * 3601
    counts = [0] * 15
    counts[11], counts[3] = west, east
    text = " ".join(map(str, counts)) + " 2 0 3600 11 3" * 3601
    region = judge.regions_of(text)
    assert region(10.0, -5.0) == "SZ (generic)"
    assert region(-90.0, 355.0) == "SZ (generic)"
    assert region(90.0, 5.0) == "ACR (shallow)"
    with pytest.raises(lac.RefusedError, match="format"):
        judge.regions_of(text + " 1")


def test_fixed_values_have_the_agreed_shape() -> None:
    made = lac.fixed()
    assert len(made["reference"]) == 30
    assert [set(r) for r in made["t1"]] == [{"i", "n", "s", "upper", "lower"}] * 5
    assert made["reference"][9]["region"] == "SZ-GENERIC"
    assert [r["s"] for r in made["t1"]] == [4, 8, 11, 15, 19]


def test_seeds_are_one_stream_for_each_world_and_size() -> None:
    first = {lac.generator("rehearsal", w, n).random() for w in lac.WORLDS for n in lac.SIZES}
    assert len(first) == 60
    assert " ".join(lac.WORLDS) == (
        "A B25 B50 B100 C C50 D F141 F2 F3 G141 G2 G3 G2full E Z50 Z100 K K50 K2"
    )
    assert lac.generator("rehearsal", "K", 250, 1).random() not in first
