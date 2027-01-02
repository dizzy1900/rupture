"""The synthetic worlds and the method of the magnitude-dependence null. SYNTHETIC only.

Nothing here draws a catalogue below index 900: those are judged.
"""

from __future__ import annotations

import argparse
import inspect
import json
import math
from collections.abc import Iterator
from dataclasses import replace
from functools import cache
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from scipy import integrate, stats

from rupture.pipelines import magnitude_dependence_null as null
from rupture.pipelines import magnitude_dependence_worlds as worlds
from rupture.pipelines.magnitude_dependence_null import Masses, Mixture, Sample, Table
from rupture.pipelines.magnitude_dependence_worlds import M_STAR, M_TOP, Events, Settings

INDEX = 900
SETTINGS = null.check_settings()


@cache
def drawn(process: str, index: int = INDEX) -> Events:
    return worlds.draw(process, index, SETTINGS)


@cache
def sample(world: str, index: int = INDEX) -> Sample:
    process = worlds.WORLDS[world].process
    return null.sample_of(worlds.observe(drawn(process, index), world, SETTINGS), SETTINGS)


def start(world: str) -> tuple[worlds.Occurrence, np.ndarray]:
    process = worlds.WORLDS[world].process
    return SETTINGS.occurrence(process), SETTINGS.background[process] * worlds.cell_shares()


def hand_sample(*rows: tuple[float, float, int]) -> Sample:
    """Events at (day, km east of 100, magnitude in hundredths), all at y = 100."""
    t, x, k = (np.asarray(c, dtype=np.float64) for c in zip(*rows, strict=True))
    return Sample(t, 100.0 + x, np.full(t.size, 100.0), k.astype(np.int64), 0.01, 550.0, 800.0)


def hand_events(t: list[float], x: list[float], u: list[float], mark: list[float]) -> Events:
    n = len(t)
    zero = np.zeros(n)
    return Events(
        "R0", INDEX, np.array(t), 100.0 + np.array(x), np.full(n, 100.0), np.array(u),
        np.full(n, -1), np.zeros(n, np.int64), np.zeros(n, np.int8), np.array(mark), zero, None,
    )  # fmt: skip


# ------------------------------------------------------------------------- the generator
def test_inverse_draws_follow_their_laws() -> None:
    rng, law, n = np.random.default_rng(INDEX), SETTINGS.occurrence("R0"), 20_000
    start_, end = law.c**0.064, (300.0 + law.c) ** 0.064
    delay = law.delay(rng.random(n))
    assert 0.0 <= delay.min() <= delay.max() <= 300.0
    assert stats.kstest(((delay + law.c) ** 0.064 - start_) / (end - start_), "uniform")[1] > 1e-3
    distance = law.distance(rng.random(n), np.full(n, 4.0))
    spread = 0.005 * math.exp(0.8 * 2.5)
    share = (1.0 - spread / (distance**2 + spread)) * (2500.0 + spread) / 2500.0
    assert distance.max() <= 50.0
    assert stats.kstest(share, "uniform")[1] > 1e-3
    size = worlds.exponential_magnitude(rng.random(n), 2.2, M_STAR, M_TOP)
    share = np.expm1(-2.2 * (size - M_STAR)) / np.expm1(-2.2 * (M_TOP - M_STAR))
    assert stats.kstest(share, "uniform")[1] > 1e-3
    mother = np.full(n, 2.3)
    size = worlds.two_branch_magnitude(rng.random(n), rng.random(n), mother, 0.74, M_TOP)
    below = integrate.quad(lambda v: math.exp(-1.35 * v), 0.0, 0.805)[0]
    above = math.exp(-1.35 * 0.805) / 2.83
    expected = below / (below + above)
    assert np.mean(size < 2.3) == pytest.approx(expected, abs=0.02)


def test_the_tree_is_a_tree_and_repeats() -> None:
    e, again = drawn("A0"), worlds.draw("A0", INDEX, SETTINGS)
    np.testing.assert_array_equal(e.u, again.u)
    np.testing.assert_array_equal(e.detection_mark, again.detection_mark)
    child = np.flatnonzero(e.parent >= 0)
    mother = e.parent[child]
    assert np.all(np.diff(e.t) >= 0.0)
    assert np.all(e.t[mother] <= e.t[child])
    assert np.all(e.u[mother] >= M_STAR)  # fillers trigger nothing
    assert np.hypot(e.x[child] - e.x[mother], e.y[child] - e.y[mother]).max() <= 50.0 + 1e-9
    np.testing.assert_array_equal(e.generation[child], e.generation[mother] + 1)
    filler = e.kind == worlds.FILLER
    assert np.all(e.u[filler] < M_STAR)
    assert np.all(e.u[filler] >= 1.0)


def test_worlds_of_one_process_share_their_events() -> None:
    source = null.Catalogues(SETTINGS, judged=False)
    plain, missing = (
        worlds.observe(source.events("R0", INDEX), w, SETTINGS) for w in ("R1", "R2b")
    )
    assert plain.events is missing.events
    assert plain.kept.sum() > missing.kept.sum() > 0
    assert np.all(plain.kept[missing.kept])
    np.testing.assert_array_equal(plain.k, missing.k)


def test_detection_rule_cap_and_floor() -> None:
    declared = worlds.DECLARED  # A 4.5, B 0.75, sigma 0.2
    # 5.0 then a 2.0 after 0.01 d: threshold 2.0, probability Phi(2) = 0.977
    for mark, found in ((0.97, True), (0.98, False)):
        e = hand_events([0.0, 0.01], [0.0, 10.0], [5.0, 2.0], [0.0, mark])
        assert worlds.detect(e, declared).tolist() == [True, found]
    # the cap: after 1e-9 d the raw curve of a 2.0 is 4.25, capped at 2.0; a 2.0 has Phi(2)
    for mark, found in ((0.97, True), (0.98, False)):
        e = hand_events([0.0, 1e-9], [0.0, 0.0], [2.0, 2.0], [0.0, mark])
        assert worlds.detect(e, declared).tolist() == [True, found]
    # the floor: 5.0 - 4.5 - 0.75 log10(t) reaches 0 at t = 4.64 d, where a 1.5 is not yet sure
    for day, counts in ((4.6, True), (4.7, False)):
        e = hand_events([0.0, day], [0.0, 0.0], [5.0, 1.5], [0.0, 1.0])
        assert worlds.detect(e, declared)[1] != counts
    # beyond 50 km nothing is missed; an undetected event blinds nothing
    e = hand_events([0.0, 0.01], [0.0, 51.0], [5.0, 1.5], [0.0, 0.999])
    assert worlds.detect(e, declared).all()
    e = hand_events([0.0, 0.001, 0.002], [0.0, 40.0, 80.0], [6.0, 3.0, 1.6], [0.0, 0.9, 0.9])
    assert worlds.detect(e, declared).tolist() == [True, False, True]


def test_detection_agrees_with_the_probabilities_it_implies() -> None:
    e, detection = drawn("R0"), worlds.FITTED
    found = worlds.detect(e, detection)
    chance = worlds.detection_probability(e, found, detection)
    np.testing.assert_array_equal(found, e.detection_mark < chance)
    assert 0 < (~found).sum() < found.size


def test_fillers_count_only_where_error_can_lift_them() -> None:
    e = drawn("A0")
    for world, lifted in (("A1", False), ("A6", False), ("A3", True)):
        seen = worlds.observe(e, world, SETTINGS)
        assert bool((e.kind[seen.kept] == worlds.FILLER).any()) is lifted
        assert np.all(e.t[seen.kept] >= 0.0)
        assert seen.k[seen.kept].min() == worlds.least_k(worlds.WORLDS[world].step)


def test_reporting_states_stretch_the_excess() -> None:
    """Of events above 1.495 only: a filler is reported as it is (amendment 1, section 3)."""
    seen = worlds.observe(drawn("A0"), "A6", SETTINGS)
    above = seen.events.u > M_STAR
    assert set(seen.events.kind[~above].tolist()) == {worlds.FILLER}
    factor = np.where(above, np.array([0.8, 1.2])[seen.state], 1.0)
    reported = M_STAR + factor * (seen.events.u - M_STAR)
    assert np.abs(seen.k * 0.01 - reported).max() <= 0.005 + 1e-9
    assert set(seen.state.tolist()) == {0, 1}


def test_family_r_stops_at_six_and_a_half() -> None:
    for process, what in worlds.PROCESSES.items():
        assert what.top == (7.5 if what.family == "A" else 6.5)
        assert drawn(process).u.max() < what.top
    # marks close to one reach the top of each law and never pass it
    mark, mother = np.full(2, 1.0 - 1e-12), np.array([2.0, 6.49])
    for top in (7.5, 6.5):
        size = worlds.two_branch_magnitude(np.ones(2), mark, mother, 0.74, top)
        assert np.all((size > top - 0.01) & (size < top))


def test_the_growth_of_a_generation() -> None:
    """The matrix gives back K_R; its magnitudes count from 1.5 where K_R counts from 1.495."""
    for alpha in null.ALPHAS_R:
        k = worlds.BRANCHING / worlds.growth(alpha, None, 6.5)
        assert k == pytest.approx(worlds.rich_k(alpha) * math.exp(0.005 * alpha), rel=1e-4)
        assert k == pytest.approx(worlds.rich_k(alpha), rel=0.0101)
    # with no contrast the two-branch law is the plain one of exponent 2.09, but for the share of
    # its branches, which formats.md section 2 takes from the law without an upper end
    assert worlds.growth(1.6, 1e-9, 6.5) == pytest.approx(
        worlds.growth(1.6, None, 6.5) * _children(2.09) / _children(2.2), rel=3e-3
    )
    settings = Settings(alpha_r=1.8)
    for process, contrast in (("R39", 0.39), ("R74", 0.74)):
        lam = worlds.growth(1.8, contrast, 6.5)
        assert settings.occurrence(process).k == pytest.approx(0.49 / lam)
        assert lam > worlds.growth(1.8, None, 6.5)


def _children(beta: float, alpha: float = 1.6) -> float:
    """Mean of ``exp(alpha (u - 1.495))`` under an exponential law cut off at 6.5."""
    span, gap = 6.5 - M_STAR, beta - alpha
    return beta / gap * math.expm1(-gap * span) / math.expm1(-beta * span)


def test_patches_of_family_r_are_limited() -> None:
    settings = replace(SETTINGS, background=dict.fromkeys(worlds.PROCESSES, 6.0))
    rich, plain = (worlds.draw(p, INDEX, settings).exponent for p in ("R5", "A4"))
    assert rich is not None
    assert plain is not None
    limit = 2.2 * np.exp(np.array([-0.15, 0.15]))
    assert [rich.min(), rich.max()] == pytest.approx(limit)
    assert plain.min() < limit[0]
    assert plain.max() > limit[1]


def test_bursts_fall_in_the_clock_they_are_drawn_on() -> None:
    assert SETTINGS.burst_windows == ((320.0, 520.0), (560.0, 660.0), (680.0, 780.0))
    assert Settings().burst_windows == worlds.BURST_WINDOWS
    s = sample("A7")
    cut = null.make_cuts(s)["C3b"].eligible
    assert not cut[: s.train].all()
    assert not cut[s.train :].all()


def test_a_runaway_draw_is_given_up(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(worlds, "MOST_EVENTS", 100)
    with pytest.raises(worlds.TooManyEventsError):
        worlds.draw("R0", INDEX, SETTINGS)
    source = null.Catalogues(SETTINGS, judged=False)
    record = null.make_result(INDEX, "R1", source, arm_o=False, fine=False)
    assert "TooManyEventsError" in record["failed"]


# ------------------------------------------------------------------------- the weights
def test_weights_sum_to_one_and_ignore_the_size_of_the_target() -> None:
    s, (law, rates) = sample("R1"), start("R1")
    mixture = null.weigh(s, null.Pairs(s), law, rates, 0.0)
    total = mixture.w0 + np.bincount(mixture.row, mixture.w, minlength=s.targets)
    np.testing.assert_allclose(total, 1.0, atol=1e-12)
    last = s.targets - 1
    k = s.k.copy()
    k[-1] = k.max()
    other = null.weigh(replace(s, k=k), null.Pairs(s), law, rates, 0.0)
    np.testing.assert_array_equal(other.w0, mixture.w0)
    np.testing.assert_array_equal(other.w[other.row == last], mixture.w[mixture.row == last])
    light = null.weigh(s, null.Pairs(s), law, rates, null.PRUNE)
    total = light.w0 + np.bincount(light.row, light.w, minlength=s.targets)
    np.testing.assert_allclose(total, 1.0, atol=1e-12)
    assert light.w.size < mixture.w.size


def test_weights_match_a_direct_sum() -> None:
    s, (law, rates) = sample("R1"), start("R1")
    mixture = null.weigh(s, null.Pairs(s), law, rates, 0.0)
    e = 1.0 - law.p
    for target in (0, 137, s.targets - 1):
        j = s.first + target
        total, background = 0.0, rates[worlds.cell_of(s.x[[j]], s.y[[j]])[0]] / (46.0 * 55.6)
        for i in range(j):
            late, r2 = s.t[j] - s.t[i], (s.x[j] - s.x[i]) ** 2 + (s.y[j] - s.y[i]) ** 2
            if 0.0 < late <= 300.0 and r2 <= 2500.0:
                spread = law.d * math.exp(0.8 * (s.m[i] - 1.5))
                h = e * (late + law.c) ** -law.p / ((300.0 + law.c) ** e - law.c**e)
                near = spread / math.pi / (r2 + spread) ** 2 * (2500.0 + spread) / 2500.0
                total += law.k * math.exp(law.alpha * (s.m[i] - 1.5)) * h * near
        assert mixture.w0[target] == pytest.approx(background / (background + total), rel=1e-10)


def test_pairs_found_again_are_the_pairs_kept(monkeypatch: pytest.MonkeyPatch) -> None:
    s = sample("R1")
    kept = null.Pairs(s)
    monkeypatch.setattr(null, "KEEP_PAIRS", 10)
    again = null.Pairs(s)
    assert again._held is None
    assert kept.count == again.count
    for a, b in zip(kept.blocks(), again.blocks(), strict=True):
        np.testing.assert_array_equal(a.source, b.source)
        np.testing.assert_array_equal(a.dt, b.dt)


@pytest.mark.parametrize("p", [0.936, 1.0, 1.2])
def test_occurrence_gradient_against_differences(p: float) -> None:
    s, (law, rates) = sample("R1"), start("R1")
    problem = null.OccurrenceProblem(s, *null.reduced_pairs(s, null.Pairs(s), law, rates))
    theta = problem.pack(replace(law, p=p, c=1e-3), 1.3 * rates)
    gradient = problem.log_likelihood(theta)[1]
    for n in (0, 1, 2, 3, 4, 5, 20, 44):
        step = np.zeros(theta.size)
        step[n] = 1e-4  # wide enough to leave the logarithmic form at p = 1
        up, down = (problem.log_likelihood(theta + v)[0] for v in (step, -step))
        assert gradient[n] == pytest.approx((up - down) / 2e-4, rel=1e-4, abs=1e-3)


def test_reduced_and_all_pairs_give_nearly_one_likelihood() -> None:
    s, (law, rates) = sample("R1"), start("R1")
    pairs = null.Pairs(s)
    fit = null.fit_occurrence(s, pairs, law, rates)
    everything = null.weigh(s, pairs, fit.law, fit.rates, null.PRUNE).log_rate - fit.expected
    assert fit.converged
    assert fit.pairs < pairs.count
    assert 0.0 <= everything - fit.log_likelihood < 0.1
    problem = null.OccurrenceProblem(s, *null.reduced_pairs(s, pairs, law, rates))
    assert fit.log_likelihood >= problem.log_likelihood(problem.pack(law, rates))[0]


# ------------------------------------------------------------------------- the magnitude laws
def one_mother(magnitude: float, targets: int, w0: float = 0.0) -> Table:
    """Every target has the same mother and a local exponent of 2.2."""
    flat = np.zeros(targets, np.int64)
    ones = np.ones(targets)
    mixture = Mixture(w0 * ones, np.arange(targets), flat, (1.0 - w0) * ones,
                      np.array([magnitude]), ones, ones, 0.0)  # fmt: skip
    return Table(mixture, M_STAR, flat, np.array([2.2]))


def test_two_branch_distribution_function() -> None:
    mother, delta = 2.4, 0.5
    low, high, a = 2.2 - delta, 2.2 + delta, mother - M_STAR
    x = np.array([0.0, 0.3, a - 1e-9, a, a + 1e-9, 1.7, 40.0])
    table, rows = one_mother(mother, x.size), np.arange(x.size)
    theta = np.array([0.0, 0.0, delta])
    beyond = Masses(table, rows, x, math.inf).under("2B", theta)[0]
    assert beyond[0] == pytest.approx(1.0, abs=1e-12)
    assert beyond[-1] == pytest.approx(0.0, abs=1e-12)
    assert np.ptp(beyond[2:5]) < 1e-8

    def density(v: float) -> float:
        return math.exp(-low * v) if v <= a else math.exp(-low * a - high * (v - a))

    norm = integrate.quad(density, 0.0, 40.0, points=[a])[0]
    for n in (1, 3, 5):
        part = integrate.quad(density, 0.0, x[n], points=[min(a, x[n])])[0]
        assert 1.0 - beyond[n] == pytest.approx(part / norm, abs=1e-9)


@pytest.mark.parametrize("law", ["2B", "SM", "SEP"])
def test_bins_above_a_cut_sum_to_one(law: str) -> None:
    theta = {"2B": [0.1, -0.1, 0.4], "SM": [0.1, -0.1, 0.3], "SEP": [0.1, -0.1]}[law]
    k = np.arange(180, 2400)  # a threshold of 1.80 over a mother of 2.40
    s = Sample(300.0 + np.arange(k.size) / 1e4, np.full(k.size, 9.0), np.full(k.size, 9.0), k,
               0.01, 550.0, 800.0)  # fmt: skip
    table = one_mother(2.4, k.size, w0=0.3)
    scorer = null.Scorer(s, table, np.arange(k.size), np.full(k.size, 180))
    log, gradient = scorer.log_p(law, np.array(theta))
    assert np.exp(log).sum() == pytest.approx(1.0, abs=1e-10)
    np.testing.assert_allclose(np.exp(log) @ gradient, 0.0, atol=1e-9)


@pytest.mark.parametrize("law", ["2B", "SM", "SEP"])
def test_magnitude_gradient_and_optimum(law: str) -> None:
    s, (constants, rates) = sample("R2b", 905), start("R2b")
    mixture = null.weigh(s, null.Pairs(s), constants, rates, null.PRUNE)
    cell = worlds.cell_of(s.x, s.y)
    table = Table(mixture, s.m_star, cell[s.first :], null.local_exponents(s, cell, 40))
    cut = null.make_cuts(s)["C1"]
    scorer = null.Scorer(s, table, np.arange(s.targets), cut.threshold)
    assert scorer.above is not None
    theta = np.array([0.1, -0.1, 0.2][: 2 if law == "SEP" else 3])
    gradient = scorer.log_p(law, theta)[1][cut.eligible].sum(axis=0)
    for n in range(theta.size):
        step = np.zeros(theta.size)
        step[n] = 1e-5
        up, down = (scorer.log_p(law, theta + v)[0][cut.eligible].sum() for v in (step, -step))
        assert gradient[n] == pytest.approx((up - down) / 2e-5, rel=1e-5, abs=1e-3)
    best, done = null.fit_law(law, scorer, cut.eligible)
    assert done
    assert np.abs(scorer.log_p(law, best)[1][cut.eligible].sum(axis=0)).max() < 1e-3


def test_a_fit_stops_at_its_box_and_at_the_least_exponent() -> None:
    def bowl(theta: np.ndarray) -> tuple[float, np.ndarray]:
        gap = theta - np.array([0.9, 0.1])
        return -float(gap @ gap), -2.0 * gap

    high = np.array([0.5, 0.5])
    found, done = null.climb(bowl, -high, high, lambda _: 1.0)
    assert done
    np.testing.assert_allclose(found, [0.5, 0.1], atol=1e-7)
    table = one_mother(2.4, 1)
    assert table.inside("2B", np.array([0.0, 0.0, 1.0])) == pytest.approx(1.2)
    assert table.inside("SM", np.array([0.0, 0.0, 1.0])) == pytest.approx(2.2 * math.exp(-0.1))


def test_a_mother_shifted_below_the_cut_acts_from_the_cut() -> None:
    table, x = one_mother(1.6, 1), np.array([0.2])
    theta = np.array([0.0, 0.0, 0.5])
    beyond = Masses(table, np.arange(1), x, math.inf, -0.25).under("2B", theta)[0]
    assert beyond[0] == pytest.approx(math.exp(-2.7 * 0.2), rel=1e-12)


# ------------------------------------------------------------------------- cuts and errors
def test_dynamic_threshold_and_first_hour() -> None:
    day = 400.0
    s = hand_sample(
        (day, 0.0, 500),
        (day + 0.01, 5.0, 190),  # raw 5 - 4.5 + 1.5 = 2.0, plus 0.2
        (day + 0.01001, 5.0, 230),
        (day + 0.02, 25.0, 160),  # more than 20 km from the 5.0
        (day + 0.05, 0.0, 200),  # past the hour, 0.5 + 0.976 + 0.2 = 1.676
    )
    cuts = null.make_cuts(s)
    threshold = cuts["C1"].threshold.tolist()
    assert threshold[0] == 150
    assert threshold[1] == 220
    assert threshold[2] == math.ceil(100.0 * (0.5 - 0.75 * math.log10(0.01001) + 0.2))
    assert threshold[3:] == [150, 168]
    assert cuts["C1"].eligible.tolist() == [True, False, True, True, True]
    assert cuts["C2"].eligible.tolist() == [True, False, False, True, True]
    assert not cuts["C2"].refitted


def test_rate_cap_counts_ten_near_events() -> None:
    rows = [(400.0 + 0.007 * n, 0.0, 150) for n in range(12)]  # the tenth before came 0.07 d ago
    cuts = null.make_cuts(hand_sample(*rows))
    assert cuts["C3a"].eligible.tolist() == [True] * 10 + [False] * 2  # 143 a day
    assert cuts["C3b"].eligible.all()
    rows[3] = (rows[3][0], 30.0, 150)  # one of them too far away to count
    assert null.make_cuts(hand_sample(*rows))["C3a"].eligible.tolist() == [True] * 11 + [False]


def test_standard_error_on_hand_made_components() -> None:
    t = np.array([0.0, 0.5, 1.4, 5.0, 5.1])
    x = np.array([0.0, 0.5, 1.0, 0.0, 3.0])
    links = null.link(t, x, np.zeros(5))
    component = links.components(np.ones(5, bool))
    assert [int(component.max()) + 1, component[0] == component[2]] == [3, True]
    d = np.array([1.0, 2.0, 3.0, 4.0, 0.0])
    # mean 2; component sums of d - 2: 0, 2, -2; L / (L - 1) = 1.5
    assert null.standard_error(d, component) == pytest.approx(math.sqrt(1.5 * 8.0))
    # without the middle event the first and third are 1.4 days apart
    apart = links.components(np.array([True, False, True, True, True]))
    assert int(apart.max()) + 1 == 4
    assert math.isnan(null.standard_error(d[:2], np.zeros(2, np.int64)))


def test_one_world_end_to_end() -> None:
    source = null.Catalogues(SETTINGS, judged=False)
    record = null.make_result(INDEX, "A1", source, arm_o=True, fine=False)
    assert "failed" not in record
    json.dumps(record, allow_nan=False)
    assert set(record["arms"]) == {"F", "O", "T"}
    assert set(record["arms"]["F"]) == set(null.CUTS)
    free = record["arms"]["F"]["C0"]["free"]
    assert free["N"] == record["counts"]["test"] == sum(free["quarters"]["N"])
    assert sum(free["quarters"]["G_SM"]) == pytest.approx(free["G_SM"], abs=1e-9)
    assert free["G_SEP"] - free["G_SM"] == pytest.approx(free["G_S0"], abs=1e-9)
    assert sum(g for g, _ in free["classes"].values()) == pytest.approx(free["G_SM"], abs=1e-9)
    assert free["forward"]["N"] == sum(free["quarters"]["N"][:10])
    assert record["arms"]["F"]["C0"]["pos"]["fit"]["2B"][2] >= 0.0
    assert record["arms"]["F"]["C2"]["free"]["fit"] == free["fit"]


# ------------------------------------------------------------------------- the run
def _parsers(parser: argparse.ArgumentParser) -> Iterator[argparse.ArgumentParser]:
    yield parser
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            for child in action.choices.values():
                yield from _parsers(child)


def test_no_default_draws_a_judged_catalogue() -> None:
    for module in (worlds, null):
        for name, thing in inspect.getmembers(module):
            if not inspect.isfunction(thing) or thing.__module__ != module.__name__:
                continue
            for parameter in inspect.signature(thing).parameters.values():
                default = parameter.default
                if parameter.name == "index":
                    assert default is parameter.empty, name
                if parameter.name == "indices" and default is not parameter.empty:
                    assert min(default) >= worlds.JUDGED_END, name
                if parameter.name == "judged":
                    assert default in (False, parameter.empty), name
    for parser in _parsers(null._parser()):
        for action in parser._actions:
            if action.dest == "indices":
                assert min(action.default) >= worlds.JUDGED_END


def test_a_judged_index_is_refused_without_the_run(tmp_path: Path) -> None:
    for index in (0, 899, -1):
        with pytest.raises(PermissionError):
            worlds.draw("A0", index, SETTINGS)
        with pytest.raises(PermissionError):
            worlds.draw_states("A0", index, 800.0)
    with pytest.raises(PermissionError):
        null.main(["time", "--worlds", "A1", "--indices", "899", "--out", str(tmp_path / "t")])
    with pytest.raises(SystemExit):
        null.main(["run", "--work", str(tmp_path), "--seconds", "1"])
    half = tmp_path / "half.json"
    half.write_text(json.dumps({"alpha_r": 1.6, "background": {}}))
    with pytest.raises(ValueError, match="catalogues"):
        null.run(half, tmp_path / "work", 1.0)


@pytest.fixture
def settings_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A run whose units of work are stubs: nothing judged is drawn."""

    def stub(index: int, world: str, *_: Any, **__: Any) -> dict[str, Any]:
        made.append((index, world))
        return {"index": index, "world": world}

    made: list[tuple[int, str]] = []
    monkeypatch.setattr(null, "make_result", stub)
    monkeypatch.setattr(null, "made", made, raising=False)
    path = tmp_path / "settings.json"
    path.write_text(
        json.dumps(
            {
                "alpha_r": 1.6,
                "background": dict.fromkeys(worlds.PROCESSES, 3.4),
                "catalogues": 2,
                "worlds": ["A1", "R5"],
                "worlds_with_arm_o": ["A1"],
                "fine": True,
            }
        )
    )
    return path


def test_a_run_resumes_and_makes_no_file_twice(settings_file: Path, tmp_path: Path) -> None:
    work = tmp_path / "work"
    arguments = ["run", "--settings", str(settings_file), "--work", str(work), "--seconds"]
    assert null.main([*arguments, "0"]) == 3
    assert null.main([*arguments, "60"]) == 0
    order = [(0, "A1"), (0, "R5"), (1, "A1"), (1, "R5")]
    assert null.made == order  # type: ignore[attr-defined]
    names = ["w00-0000.json", "w00-0001.json", "w09-0000.json", "w09-0001.json"]
    assert sorted(p.name for p in work.iterdir()) == names
    (work / names[1]).unlink()
    assert null.main([*arguments, "60"]) == 0
    assert null.made == [*order, (1, "A1")]  # type: ignore[attr-defined]


def test_a_foreign_stamp_is_refused(settings_file: Path, tmp_path: Path) -> None:
    work = tmp_path / "work"
    assert null.run(settings_file, work, 60.0)
    record = json.loads((work / "w00-0001.json").read_text())
    assert set(record["stamp"]) == {"program", "plan", "settings"}
    record["stamp"]["plan"] = "other"
    (work / "w00-0001.json").write_text(json.dumps(record))
    with pytest.raises(RuntimeError, match="other code, plan or settings"):
        null.run(settings_file, work, 60.0)


def test_the_stamp_covers_every_amendment(settings_file: Path, tmp_path: Path) -> None:
    for name in ("plan.md", "formats.md"):
        (tmp_path / name).write_text(name)
    before = null.stamp(settings_file, tmp_path)
    (tmp_path / "amendment-1.md").write_text("one")
    after = null.stamp(settings_file, tmp_path)
    assert before["plan"] != after["plan"]
    assert before["program"] == after["program"]


def test_the_stamp_covers_the_completeness_curve(
    settings_file: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = null.stamp(settings_file)
    (tmp_path / "curve.py").write_text("other")
    monkeypatch.setattr(null.completeness, "__file__", str(tmp_path / "curve.py"))
    after = null.stamp(settings_file)
    assert before["program"] != after["program"]
    assert before["plan"] == after["plan"]


def test_settings_follow_the_plan() -> None:
    for alpha_r in null.ALPHAS_R:
        law = Settings(alpha_r=alpha_r).occurrence("R0")
        assert law.k * _children(2.2, alpha_r) == pytest.approx(0.49)
    assert worlds.cell_shares().sum() == pytest.approx(1.0)
    assert [w.number for w in worlds.WORLDS.values()] == list(range(16))
