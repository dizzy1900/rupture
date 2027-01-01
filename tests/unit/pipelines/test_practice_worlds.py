"""The practice worlds: the score, the entrants and the marks M3 to M5 of their plan. SYNTHETIC."""

from __future__ import annotations

import copy
import dataclasses
import math
from collections.abc import Callable
from functools import partial

import numpy as np
import pytest
import torch
from scipy.optimize import check_grad

from rupture.models.challengers.ntpp.model import NeuralKernelHawkes, NTPPConfig
from rupture.pipelines import practice_entrants as entrants
from rupture.pipelines import practice_worlds as worlds


def made(name: str, training: int = 60, test: int = 40, index: int = 0) -> worlds.Catalogue:
    return worlds.draw(
        worlds.generator(worlds.DEBUGGING, name, training, index), name, training, test
    )


@pytest.mark.parametrize(("delay", "power"), [(0.001, 1.2), (0.01, 1.15), (1.0, 1.2), (30.0, 3.9)])
def test_a_sum_of_exponentials_is_the_omori_law(delay: float, power: float) -> None:
    age = np.concatenate(([0.0], np.geomspace(1e-5, 3e4, 200)))
    exact = (power - 1.0) / delay * (1.0 + age / delay) ** -power
    mixed = np.exp(-np.outer(age, worlds.MODES)) @ worlds.omori(delay, power)
    assert np.max(np.abs(mixed / exact - 1.0)) < 2e-5


def test_the_score_is_the_density_of_a_wait() -> None:
    spent, slot = worlds.waits_in_slots([0.0, 3e-5, 0.7, 400.0])
    assert spent.sum(axis=1) == pytest.approx([0.0, 3e-5, 0.7, 400.0])
    assert slot[0] == 0
    assert np.all(worlds.EDGES[slot] <= [0.0, 3e-5, 0.7, 400.0])
    # Over every wait there is, the density that any positive rates give adds up to one.
    rates = np.random.default_rng(1).uniform(0.1, 2.0, worlds.WIDTHS.size)
    wait = np.linspace(0.0, 99.0, 400_001)
    spent_k, slot_k = [], []
    for part in np.array_split(wait, 40):
        a, b = worlds.waits_in_slots(part)
        spent_k.append(a @ rates)
        slot_k.append(rates[b])
    density = np.concatenate(slot_k) * np.exp(-np.concatenate(spent_k))
    assert np.trapezoid(density, wait) == pytest.approx(1.0, abs=2e-3)
    with pytest.raises(ValueError, match="between 0 and 1000"):
        worlds.waits_in_slots([-1.0])


def test_slots_cost_little_and_the_told_laws_have_the_right_integral() -> None:
    made_now = made("clock", 200, 300)
    law = worlds.true_jumps(made_now.world)
    exact = worlds.exact_score(worlds.BACKGROUND, made_now, law[made_now.bins])
    assert np.mean(worlds.ceiling(made_now) - exact) == pytest.approx(0.0, abs=2e-3)
    _, whole = worlds.told_what_was_missed(made("missing", 200, 400))
    assert whole.mean() == pytest.approx(1.0, abs=0.2)


def test_where_nothing_is_missed_the_two_told_laws_agree() -> None:
    """With a curve so low that it hides nothing, *missing* is *nothing*."""
    drawn = made("nothing", 50, 100)
    low = worlds.World("low", "a curve that hides nothing", curve=40.0)
    same = worlds.Catalogue(
        low, 50, drawn.times, drawn.bins, drawn.factor, drawn.everything, (7, 10)
    )
    exact = worlds.exact_score(worlds.BACKGROUND, drawn, worlds.true_jumps(low)[drawn.bins])
    assert worlds.told_what_was_missed(same)[0] == pytest.approx(exact, rel=1e-9)


def test_the_filter_is_exact_for_one_event_with_a_factor_and_near_it_for_ten() -> None:
    drawn = made("hidden", 1, 9)
    t, mean = drawn.times, worlds.productivity(worlds.BRANCHING, worlds.ALPHA)[drawn.bins]
    jumps = mean[:, None] * worlds.omori(worlds.DELAY, worlds.POWER)
    total = np.zeros(10)
    for pattern in range(2**10):
        high = np.array([(pattern >> i) & 1 for i in range(10)], dtype=bool)
        rate, whole = worlds.sweep(t, jumps * np.where(high, 2.8, 0.4)[:, None])
        log = np.log(worlds.BACKGROUND + rate) - worlds.BACKGROUND * np.diff(t, prepend=0.0) - whole
        total += np.prod(np.where(high, 0.25, 0.75)) * np.exp(np.cumsum(log))
    exact = np.diff(np.log(total), prepend=0.0)[1:]
    found = worlds.filtered(drawn)
    assert found[0] == pytest.approx(exact[0], rel=1e-6)
    assert found.mean() == pytest.approx(exact.mean(), abs=0.01)


@pytest.mark.parametrize("at", [0, 1])
def test_the_slopes_of_the_etas_likelihood(at: int) -> None:
    drawn, other = made("nothing"), made("nothing", index=1)
    t, k = np.stack((drawn.times, other.times)), np.stack((drawn.bins, other.bins))
    share, n, alpha, c, p = entrants.ETAS_STARTS[at]
    x = np.array([math.log(share), math.log(n), alpha, math.log(c), math.log(p - 1.0)])
    loss = entrants.EtasLoss(t, k, 60)
    assert check_grad(lambda y: loss(y)[0], lambda y: loss(y)[1], x) < 1e-3
    # Its value is the exact score of the test events, and a fit from day 0 the score of them all.
    jumps = worlds.etas_jumps(n, alpha, c, p)
    score = [worlds.exact_score(share, m, jumps[m.bins]).sum() for m in (drawn, other)]
    assert -loss(x)[0] == pytest.approx(sum(score), rel=1e-9)
    fitted = entrants.fit_etas(t[:1], k[:1])
    law = worlds.Catalogue(drawn.world, 0, t[0], k[0], drawn.factor, drawn.everything, (7, 10))
    best = worlds.etas_jumps(*fitted.values[1:])[k[0]]
    assert worlds.exact_score(fitted.values[0], law, best).sum() == pytest.approx(max(fitted.ends))


@pytest.mark.parametrize("seed", [None, 1, 2])
def test_the_network_is_the_repositorys_own(seed: int | None) -> None:
    """Mark M3: the same loss and the same slopes as the class's own terms in time and magnitude."""
    t, m = made("clock").times, made("clock").magnitudes
    net = NeuralKernelHawkes(NTPPConfig())
    if seed is not None:
        torch.manual_seed(seed)
        with torch.no_grad():
            for p in net.parameters():
                p.add_(0.3 * torch.randn(p.shape, dtype=p.dtype))
    sums = entrants.NetworkSums(net, t, m)
    fast = sums.log_likelihood(net)
    mine = torch.autograd.grad(fast, list(net.parameters()), allow_unused=True)
    zeros = np.zeros(t.size)
    net.set_background(zeros, zeros)
    terms = net.log_likelihood_terms(
        t=torch.tensor(t), x=torch.tensor(zeros), y=torch.tensor(zeros), mw=torch.tensor(m),
        features=sums.features[worlds.bins_of(m)], window_start=0.0,
        window_end=float(t[-1]) * (1.0 + 1e-12),
    )  # fmt: skip
    slow = terms["sum_log_temporal"] - terms["compensator"] + terms["mark"]
    theirs = torch.autograd.grad(slow, list(net.parameters()), allow_unused=True)
    assert fast.item() == pytest.approx(slow.item(), rel=1e-6)
    size = math.sqrt(sum(float((g**2).sum()) for g in theirs if g is not None))
    for a, b in zip(mine, theirs, strict=True):
        if a is not None and b is not None:
            assert float((a - b).abs().max()) < 1e-6 * size


MAKERS: dict[str, Callable[[], worlds.Model]] = {
    "etas": entrants.Etas,
    "adaptive": entrants.Adaptive,
    "learned": entrants.Network,
    "constant": entrants.Constant,
    "etas-best": lambda: entrants.best_etas("clock", 125),
}


@pytest.mark.parametrize("name", [*MAKERS, "ceiling", "filter"])
def test_nobody_is_shown_what_comes_later(name: str) -> None:
    """Mark M5, through the program: later events changed, earlier scores the same to the bit."""
    drawn, keep = made("hidden" if name == "filter" else "clock"), 20
    later = 60 + keep
    times, bins = drawn.times.copy(), drawn.bins.copy()
    times[later:] += 1.0
    bins[later:] = 30
    changed = dataclasses.replace(drawn, times=times, bins=bins)

    def score(catalogue: worlds.Catalogue) -> np.ndarray:
        if name in MAKERS:
            return worlds.fit_and_score(MAKERS[name], catalogue)
        return worlds.ceiling(catalogue) if name == "ceiling" else worlds.filtered(catalogue)

    before, after = score(drawn), score(changed)
    assert np.array_equal(before[:keep], after[:keep])
    assert not np.array_equal(before[keep:], after[keep:])


def test_the_program_hands_over_the_past_and_nothing_else() -> None:
    drawn, seen = made("nothing"), []

    class Records(entrants.Constant):
        def fit(self, times: np.ndarray, magnitudes: np.ndarray) -> None:
            seen.append((times, magnitudes))
            super().fit(times, magnitudes)

        def rates(self, times: np.ndarray, magnitudes: np.ndarray, edges: np.ndarray) -> np.ndarray:
            seen.append((times, magnitudes))
            return super().rates(times, magnitudes, edges)

    worlds.fit_and_score(Records, drawn)
    for (times, sizes), n in zip(seen, [60, *range(60, 100)], strict=True):
        assert np.array_equal(times, drawn.times[:n])
        assert np.array_equal(sizes, drawn.magnitudes[:n])


def test_an_answer_does_not_depend_on_the_questions_before_it() -> None:
    drawn = made("hidden")
    for model in (entrants.Adaptive(), entrants.Network()):
        model.fit(drawn.times[:60], drawn.magnitudes[:60])
        for n in range(60, 90):
            step = model.rates(drawn.times[:n], drawn.magnitudes[:n], worlds.EDGES)
        other = entrants.Adaptive() if isinstance(model, entrants.Adaptive) else entrants.Network()
        other.fit(drawn.times[:60], drawn.magnitudes[:60])
        once = other.rates(drawn.times[:89], drawn.magnitudes[:89], worlds.EDGES)
        assert step == pytest.approx(once, rel=1e-12)


def test_a_model_is_given_copies_and_a_bad_answer_is_explained() -> None:
    drawn = made("nothing", 30, 5)

    class Meddles(entrants.Constant):
        def rates(self, times, magnitudes, edges):  # type: ignore[no-untyped-def]
            times[:] = 0.0
            edges[:] = 0.0
            return super().rates(times, magnitudes, edges)

    honest = worlds.fit_and_score(entrants.Constant, drawn)
    assert np.array_equal(worlds.fit_and_score(Meddles, drawn), honest)
    for answer, said in ((np.zeros(160), "minus infinity"), (np.ones(3), "160 numbers"),
                         (np.full(160, np.nan), "nan"), ("no", "ValueError"),
                         (np.full(160, 1e308), "endless"),
                         (np.ones(160) * 1j, "complex")):  # fmt: skip
        bad = entrants.Constant()
        bad.rates = lambda *_, a=answer: a  # type: ignore[method-assign]
        with pytest.raises(worlds.ModelError, match=said):
            worlds.fit_and_score(partial(copy.copy, bad), drawn)


def test_a_world_is_named_and_training_catalogues_are_never_the_scored_ones() -> None:
    with pytest.raises(KeyError):
        worlds.draw(np.random.default_rng(1), "california", 10)
    with pytest.raises(ValueError, match="from 0"):
        worlds.more_catalogues("nothing", 125, -1)
    assert worlds.more_catalogues("nothing", 125, 0)[0].size == 625
