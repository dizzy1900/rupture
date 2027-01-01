"""The SYNTHETIC worlds, stand-in indices, statistics and bookkeeping of the waveform null."""

from __future__ import annotations

import itertools
import json
import math
from collections.abc import Iterator
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest
from scipy import stats

from rupture.pipelines import waveform_null as wn
from rupture.pipelines import waveform_null_judge as judge

CELL = {c.name: c for c in wn.CELLS}
TINY = wn.Sizes(batch=200, foreshocks=12, least=400, most=1000, others=150)


# --------------------------------------------------------------------------- the indices
def agree(m1: float, t: np.ndarray, a: np.ndarray, lower: tuple = ()) -> None:
    fast, _ = wn.indices(m1, t, a, lower)
    every_t = np.concatenate([t, *(b[0] for b in lower)])
    every_a = np.concatenate([a, *(b[1] - m1 for b in lower)])
    slow = wn.indices_directly(m1, every_t, every_a)
    assert set(fast) == set(slow) == set(wn.STORED_INDICES)
    for name, value in slow.items():
        assert fast[name] == pytest.approx(value, rel=1e-12, abs=1e-12), name


@pytest.mark.parametrize("trial", range(6))
def test_the_fast_envelope_is_the_direct_one(trial: int) -> None:
    rng = np.random.default_rng([7, trial])
    n = int(rng.integers(3, 25))
    t = np.sort(2700.0 * rng.random(n) ** 3) + 1e-3
    a = -3.5 + rng.exponential(1.0, n)
    a[1] = a[0]  # a tie in size
    t[2] = math.ceil(t[1]) - 0.25  # two arrivals in one second
    t = np.minimum(t, 2700.0)
    m = int(rng.integers(0, 60))
    below = (2700.0 * (1.0 - rng.random(m)), 6.3 - 3.5 - 2.5 * rng.random(m))
    agree(6.3, t, a, (below,))


@pytest.mark.parametrize(
    ("t", "a"),
    [
        ([], []),
        ([0.4], [0.5]),
        ([1.0, 1.0, 3.9, 4.0, 5.0], [-0.1, -0.1, 0.31, -1.0, 0.0]),
        ([300.0, 300.0, 300.2], [-1.0, -1.0, -0.5]),
        ([2699.5, 2700.0], [0.2, 0.3]),
        (np.arange(1.0, 30.0), np.full(29, -1.5)),
    ],
)
def test_the_fast_envelope_at_the_edges(t: list[float], a: list[float]) -> None:
    agree(7.4, np.asarray(t, dtype=np.float64), np.asarray(a, dtype=np.float64))


def test_a_dense_sequence_uses_both_ways_through_the_envelope() -> None:
    rng = np.random.default_rng(11)
    t, a = 2700.0 * (1.0 - rng.random(20_000)), -6.0 + rng.exponential(0.43, 20_000)
    best = wn._largest_by_second(t, a)
    fast = np.maximum(wn.later_envelope(best, 25.0), -5.08)
    lag = np.arange(1, 2701)
    slow = np.full(2701, -np.inf)
    for second in range(1, 2700):
        part = best[second] + wn.shape(lag[: 2700 - second] / 25.0)
        slow[second + 1 :] = np.maximum(slow[second + 1 :], part)
    assert np.allclose(fast, np.maximum(slow, -5.08), rtol=0.0, atol=1e-12)


def test_the_envelope_of_one_event_peaks_where_the_plan_says() -> None:
    x = np.linspace(0.01, 2.0, 200_001)
    assert x[np.argmax(wn.shape(x))] == pytest.approx(0.172, abs=2e-5)
    assert pytest.approx(0.007, abs=5e-4) == wn.F_MAX


# --------------------------------------------------------------------------- labels
def test_labels_on_cases_made_by_hand() -> None:
    day = 86_400.0
    rows = [  # case, seconds, magnitude above M1, km
        (0, 3000.0, 0.06, 49.0),  # foreshock case
        (1, 3000.0, 0.06, 51.0),  # too far
        (2, 2700.0, 0.06, 400.0),  # early at any distance
        (2, 3000.0, 1.0, 1.0),  # and an early follower stays one
        (3, 3000.0, 0.0, 10.0),  # only as large
        (4, 10.0 * day, 0.3, np.nan),  # no place: within reach
        (6, 100.0, -0.02, 10.0),  # an early one only as large
        (6, 4000.0, 0.5, 10.0),
    ]
    owner, t, above, dist = (np.array(c) for c in zip(*rows, strict=True))
    m1 = np.array([6.0, 6.1, 6.2, 6.3, 7.4, 6.5, 7.0])
    events = (owner.astype(np.int64), t, m1[owner.astype(np.int64)] + above, dist)
    assert wn.labels(m1, *events, step=0.05).tolist() == [1, 0, 2, 0, 1, 0, 1]
    assert wn.labels(m1, *events, step=-0.05).tolist() == [1, 0, 2, 1, 1, 0, 2]


# --------------------------------------------------------------------------- the worlds
@pytest.mark.parametrize("name", ["GA", "GB", "GC", "CR78"])
def test_direct_offspring_of_weighted_sources(name: str) -> None:
    """Also that the simulator takes weights other than 1 and a source 1e-8 days old."""
    world, n = wn.WORLDS[name], 600 if name == "CR78" else 20_000
    for m, w in ((6.0, 1.0), (6.5, 3.0), (7.0, 0.2)):
        drawn = wn.simulate(world, np.full(n, m), np.full(n, w), seed=int(10 * m), catalog=905)
        direct = drawn.generation == 1
        mean = w * world.g0 * math.exp(world.alpha * (m - world.m0))
        mean *= n * float(wn.expected_share(world, 10.0))
        assert abs(np.count_nonzero(direct) - mean) < 4.0 * math.sqrt(mean)
        reach = 1.0 - (1.0 + 2500.0 / (world.d * math.exp(world.gamma * (m - world.m0)))) ** (
            -world.rho
        )
        near = np.count_nonzero(drawn.dist[direct] <= 50.0)
        error = math.sqrt(direct.sum() * reach * (1.0 - reach))
        assert abs(near - direct.sum() * reach) < 4.0 * error
        assert np.all((drawn.t > 0.0) & (drawn.t <= 864_000.0))
        assert np.all(np.diff(drawn.owner) >= 0)


def test_the_branching_ratios_are_the_published_ones() -> None:
    def ratio(name: str) -> float:
        law = wn.law_of(wn.WORLDS[name])
        return wn.WORLDS[name].g0 * law.mean_productivity_factor()

    assert ratio("CR78") == pytest.approx(0.80, rel=1e-12)
    assert ratio("GA") == pytest.approx(0.559, rel=5e-3)  # published without an upper magnitude


@pytest.mark.parametrize("name", ["GA-35", "GB-0", "CR78-71", "PG-35"])
def test_the_number_of_small_events(name: str) -> None:
    """Against the plan's formula, written out here."""
    cell, m1, w = CELL[name], 6.4, 0.02
    world = cell.world
    t, mag = np.array([100.0, 1500.0, 2700.0, 9000.0]), np.array([5.6, 6.1, 7.0, 7.5])
    span = 2700.0 / 86_400.0
    if world.cascade:
        want = 0.0
        for weight, at, m in ((w, 0.0, m1), (1.0, 100.0, 5.6), (1.0, 1500.0, 6.1)):
            left = float(wn.expected_share(world, span - at / 86_400.0))
            want += weight * world.g0 * math.exp(world.alpha * (m - world.m0)) * left
        want *= math.expm1(world.beta * (world.m0 - 0.4))
        want /= 1.0 - math.exp(-world.beta * (world.m_top - world.m0))
    else:
        rate = w * 10.0 ** (-2.09 + 6.0) * ((span + 0.018) ** 0.12 - 0.018**0.12) / 0.12
        bottom, top = 10.0**-0.4, 10.0**-8.5
        want = rate * (bottom - 10.0**-2.9) / (bottom - top)  # below what stage 1 has drawn
    repeats, seen = 30, 0
    for k in range(repeats):
        small = wn.Small.of(world, m1, w, t, mag)
        ts, ms, lower = small.both(wn.small_generator(cell, 905, k))
        for when, size in ((ts, ms), *lower):
            seen += when.size
            assert np.all((when > 0.0) & (when <= 2700.0))
            assert np.all((size >= 0.4) & (size <= small.high))
    assert abs(seen - repeats * want) < 4.0 * math.sqrt(repeats * want)


# --------------------------------------------------------------------------- the statistics
def by_hand(f: np.ndarray, o: np.ndarray, event: judge.Event) -> Fraction:
    """Every selection, every threshold."""
    reached = total = 0
    for a in itertools.combinations(f, event.cases):
        for b in itertools.combinations(o, event.others):
            total += 1
            reached += any(
                sum(x >= v for x in a) >= event.hits and sum(y >= v for y in b) <= event.false
                for v in {*a, *b}
            )
    return Fraction(reached, total)


@pytest.mark.parametrize(
    "event", [judge.Event(4, 3, 5, 1), judge.Event(4, 4, 5, 2), judge.Event(3, 1, 4, 0)]
)
def test_p_split_is_an_exhaustive_count(event: judge.Event) -> None:
    f = np.array([0.0, 0.0, 1.0, 2.0, 2.0, 5.0])
    o = np.array([0.0, 0.0, 0.0, 1.0, 1.0, 2.0, 7.0])
    want = float(by_hand(f, o, event))
    assert 0.0 < want < 1.0
    assert judge.p_split(f, o, event) == pytest.approx(want, rel=1e-12)
    assert judge.enumerated(f, o, event) == pytest.approx(want, rel=1e-12)


def test_p_split_without_a_label_to_depend_on() -> None:
    """Averaged over every labelling of a pool it is the hypergeometric tail."""
    event, values = judge.Event(3, 2, 5, 1), np.arange(10.0)
    found = []
    for pick in itertools.combinations(range(10), 4):
        f = np.zeros(10, dtype=bool)
        f[list(pick)] = True
        found.append(judge.p_split(values[f], values[~f], event))
    assert np.mean(found) == pytest.approx(stats.hypergeom.sf(1, 8, 3, 3), rel=1e-12)
    n = 200_000
    blind = judge.p_split((np.arange(n) + 0.25) / n, (np.arange(n) + 0.75) / n)
    assert blind == pytest.approx(3.55e-8, rel=2e-3)


def test_the_wider_event_is_the_one_the_plan_lists() -> None:
    assert [(e.hits, e.false) for e in judge.WIDER[57]] == [(8, 0), (9, 1), (10, 4), (11, 7)]
    assert (10, 7) in [(e.hits, e.false) for e in judge.WIDER[64]]


def test_hits_at_a_false_alarm_share() -> None:
    o = np.arange(57.0)
    # five of 57 are at or above 52, four above it
    assert judge.hits_at(np.array([52.0, 52.5, 60.0, 1.0]), o) == (0.5, 4 / 57)
    tied = np.array([0.0] * 50 + [1.0] * 7)
    assert judge.hits_at(np.array([1.0, 2.0]), tied) == (0.5, 0.0)
    assert judge.area(np.array([1.0, 2.0]), np.array([1.0, 0.0])) == 0.875


def test_resampled_pools_are_the_pools_that_were_drawn() -> None:
    rng = np.random.default_rng(3)
    f, o = rng.integers(0, 9, 40).astype(float), rng.integers(0, 6, 90).astype(float)
    take_f, take_o = judge.times_taken(40, 1)[:5], judge.times_taken(90, 2)[:5]
    assert np.all(take_f.sum(axis=1) == 40)
    pools = judge.Pools(f, o, take_f, take_o)
    for k in range(5):
        one = judge.figures(np.repeat(f, take_f[k]), np.repeat(o, take_o[k]))
        for name, statistic in judge.LIMITED.items():
            assert statistic(pools)[k] == pytest.approx(one[name], rel=1e-12), name


@pytest.mark.parametrize(("n", "h0"), [(8, 0.3), (11, 0.05)])
def test_two_sample_power(n: int, h0: float) -> None:
    """Against scipy's noncentral law, called as ``formats.md`` writes it."""
    odds, h1, want = h0 / (1 - h0) / (7 / 57), 10 / 11, 0.0
    for x, y in itertools.product(range(n + 1), range(10 * n + 1)):
        weight = stats.binom.pmf(x, n, h1) * stats.binom.pmf(y, 10 * n, 7 / 64)
        if weight > 1e-9 and x:
            law = stats.nchypergeom_fisher(11 * n, n, x + y, odds)
            want += weight * (law.sf(x - 1) <= 0.025)
    assert 0.1 < want <= 1.0
    assert judge.power_two_samples(n, h0, h1) == pytest.approx(want, abs=1e-6)


def test_binomial_power_when_no_number_of_hits_is_enough() -> None:
    assert judge.power_binomial(8, 0.7, 10 / 11) == 0.0
    assert judge.power_binomial(8, 0.5, 0.5) == pytest.approx(2.0**-8)
    assert judge.power_two_samples(8, 1.0, 0.5) == 0.0


def test_the_crossing_is_on_a_straight_line_in_the_logarithm() -> None:
    assert judge.crossing([0.0, 0.5, 1.0], [1e-5, 1e-3, 1e-1], 1e-2) == pytest.approx(0.75)
    assert judge.crossing([0.0, 0.5], [1e-5, 1e-3], 1e-2) is None
    assert judge.crossing([0.0, 0.5], [0.0, 0.5], 1e-2) is None


# --------------------------------------------------------------------------- the runner
@pytest.fixture(scope="module")
def programme(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    """A tiny programme of two cells, run in two goes."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(wn, "SIZES", TINY)
        few = (CELL["PG-71"], CELL["GC-71"])
        patch.setattr(wn, "CELLS", few)
        patch.setattr(judge, "CELLS", few)
        patch.setattr(judge, "RESAMPLES", 200)
        work = tmp_path_factory.mktemp("waveform")
        assert wn.run(work, -1.0) == 3
        assert not wn.finished(work)
        assert wn.run(work, 600.0) == 0
        yield work


def test_the_runner_stops_by_its_rule_and_makes_nothing_twice(programme: Path) -> None:
    before = {p: p.stat().st_mtime_ns for p in programme.iterdir()}
    assert wn.run(programme, 600.0) == 0
    assert before == {p: p.stat().st_mtime_ns for p in programme.iterdir()}
    assert not list(programme.glob("*.part"))
    for cell in wn.CELLS:
        label = wn.column(programme, 1, cell, "label")
        has = wn.column(programme, 2, cell, "has_index")
        assert wn.enough(label)
        assert not wn.enough(label[: -TINY.batch])
        assert np.all(has[label != wn.OTHER])
        assert np.count_nonzero(has & (label == wn.OTHER)) == TINY.others
        for name in ("n2", "n3", "nrec"):
            assert np.isfinite(wn.column(programme, 2, cell, name)).all()
        assert np.array_equal(np.isfinite(wn.column(programme, 2, cell, "Qs")), has)


def test_a_batch_of_other_sizes_is_refused(
    programme: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(wn, "SIZES", wn.Sizes(batch=200))
    with pytest.raises(RuntimeError, match="other code"):
        wn.run(programme, 600.0)


def test_the_ceiling_stops_the_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(wn, "CEILING_HOURS", 0.0)
    assert wn.run(tmp_path, 600.0) == 4


def test_counts_do_not_depend_on_whether_the_envelope_was_computed(programme: Path) -> None:
    cell = wn.CELLS[1]
    made = wn.load(wn.path_of(programme, 1, cell, 0))
    full, _ = wn.second_stage(cell, 0, made, np.ones(TINY.batch, dtype=bool))
    stored = wn.load(wn.path_of(programme, 2, cell, 0))
    has = stored["has_index"]
    for name in wn.STORED_INDICES:
        rows = np.ones(TINY.batch, dtype=bool) if name in wn.COUNTS else has
        assert np.array_equal(full[name][rows], stored[name][rows])


@pytest.mark.parametrize("number", [0, 1])
def test_the_stored_cases_hold_what_labels_and_indices_need(programme: Path, number: int) -> None:
    wn.store_cases(programme)
    cell = wn.CELLS[number]
    with np.load(programme / f"k1_cases-{cell.name}.npz", allow_pickle=False) as file:
        k1 = {k: file[k] for k in file.files}
    assert np.all(k1["cell"] == cell.number)
    wanted = {"cell", "case", "m1", "w", "label", "start", "t", "mag", "dist_km"}
    assert set(k1) == wanted | set(wn.STORED_INDICES)
    sizes = np.diff(k1["start"])
    assert k1["start"][-1] == k1["t"].size == k1["mag"].size == k1["dist_km"].size
    owner = np.repeat(np.arange(sizes.size), sizes)
    found = wn.labels(k1["m1"], owner, k1["t"], k1["mag"], k1["dist_km"], step=0.05)
    assert np.array_equal(found, k1["label"])
    for j in range(0, sizes.size, 7):
        part = slice(k1["start"][j], k1["start"][j + 1])
        t, a = k1["t"][part], k1["mag"][part] - k1["m1"][j]
        again, _ = wn.indices(float(k1["m1"][j]), t[t <= 2700.0], a[t <= 2700.0])
        for name in wn.STORED_INDICES:
            assert again[name] == pytest.approx(k1[name][j], rel=1e-12, abs=1e-12), name


def test_the_constants_and_the_formula_hold(programme: Path) -> None:
    """Marks K2 (but for the offspring, which have a test above) and K5, on the tiny programme."""
    for cell in wn.CELLS:
        number = wn.check_small_number(programme, cell)
        assert all(abs(v["z"]) < 4.0 for v in number.values())
        laws = wn.check_first(programme, cell) | wn.check_small_laws(programme, cell, 20_000)
        assert all(p >= 1e-4 for p in laws.values())
    k5 = judge.mark_formula(programme, selections=5000)
    assert k5["passed"]
    assert len(k5["drawn_selections"]) == 2


def test_the_judge_withholds_every_word_until_the_second_program_has_run(
    programme: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    few = {"PG": (71,), "GC": (71,)}
    monkeypatch.setattr(wn, "SCATTER", few)
    monkeypatch.setattr(judge, "crossings", lambda _: {})
    passed = {"passed": True}
    check, reference, recount = (tmp_path / f"{n}.json" for n in ("check", "k1", "recount"))
    check.write_text(json.dumps({"stamp": wn.stamp(), "K2": passed, "K5": passed}))
    reference.write_text(json.dumps(passed))
    out, cases = tmp_path / "evidence.json", tmp_path / "cases.npz"
    command = ["--work", str(programme), "--check", str(check), "--reference", str(reference)]
    command += ["--out", str(out), "--cases", str(cases)]
    assert judge.main(command) == 0
    first = json.loads(out.read_text())
    assert first["synthetic"] is True
    assert first["marks"]["K6"]["state"] == "pending"
    assert "K6 pending" in first["words"]["withheld"]
    low, high = first["limits"]["PG-71|n3|plain|h57"]
    assert low <= first["flat"]["PG-71|n3|plain|h57"] <= high

    flat = first["flat"]
    again = dict(flat)
    for index, name in itertools.product(("n2", "n3"), ("share", "h57", "p57")):
        key = "PG-71|share" if name == "share" else f"PG-71|{index}|plain|{name}"
        again[f"closed|PG-71|{index}|{name}"] = flat[key]
    recount.write_text(json.dumps(again))
    assert judge.main([*command, "--recount", str(recount)]) == 0
    second = json.loads(out.read_text())
    assert second["marks"]["K6"]["state"] == second["marks"]["K7"]["state"] == "passed"
    assert set(second["words"]) == {"Q-form", "counts"}
    assert second["flat"] == flat

    again["PG-71|n3|plain|auc"] *= 1.0 + 1e-6
    recount.write_text(json.dumps(again))
    judge.main([*command, "--recount", str(recount)])
    third = json.loads(out.read_text())
    assert [m["key"] for m in third["marks"]["K6"]["mismatches"]] == ["PG-71|n3|plain|auc"]
    assert "K6 failed" in third["words"]["withheld"]

    with np.load(cases, allow_pickle=False) as file:
        assert file["Qs_H"].shape == file["cell"].shape
        keep = file["has_index"] & (file["label"] == wn.FORESHOCK)
        assert np.all(file["Qs_H"][keep] >= file["Qs"][keep])
