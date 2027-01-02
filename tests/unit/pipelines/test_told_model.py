"""One plain model told beforehand: its parts, each against a known answer. SYNTHETIC."""

from __future__ import annotations

import math

import numpy as np
import pytest

from rupture.pipelines import etas_prior as plain
from rupture.pipelines import practice_worlds as practice
from rupture.pipelines import told_model as told
from rupture.pipelines import told_worlds as worlds
from rupture.pipelines.practice_worlds import EDGES
from rupture.pipelines.pretrained_worlds import FAR, Law, simulate
from rupture.pipelines.sequence_worlds import recorded

LAW = Law(0.2, 0.7, 1.3, 0.01, 1.2)
NUMBERS = np.array([math.log(0.2), math.log(0.7), 1.3, math.log(0.01), math.log(0.2), 0.4])


def made(index: int = 0, training: int = 100, test: int = 40, law: Law = LAW) -> practice.Catalogue:
    rng = np.random.default_rng([20270801, 99, index, training])
    return simulate(rng, law, training, test)


def answers(
    model: practice.Model, drawn: practice.Catalogue, upto: int | None = None
) -> np.ndarray:
    n, t, m = drawn.training, drawn.times, drawn.magnitudes
    model.fit(t[:n].copy(), m[:n].copy())
    return np.array(
        [model.rates(t[:j].copy(), m[:j].copy(), EDGES) for j in range(n, upto or t.size)]
    )


@pytest.mark.parametrize(("parts", "other"), [("", plain.EtasPrior), ("B", plain.FormPrior)])
def test_with_its_parts_off_it_is_the_repositorys_model(parts: str, other: type) -> None:
    drawn = made()
    mine, theirs = answers(told.ToldSoft(parts), drawn), answers(other(), drawn)
    assert np.abs(mine / theirs - 1.0).max() < 1e-7
    spent, slot = practice.waits_in_slots(np.diff(drawn.times[drawn.training - 1 :]))
    score = [
        np.log(r[np.arange(slot.size), slot]) - (r * spent).sum(axis=1) for r in (mine, theirs)
    ]
    assert np.abs(score[0] - score[1]).max() < 1e-9


@pytest.mark.parametrize(("which", "allowed"), [(0, 0.0), (7, 0.002)])
def test_the_levels_are_the_worlds_own_rule(which: int, allowed: float) -> None:
    """For the smallest ``G`` exactly; for the others but for the seven seconds after an event."""
    law = Law(0.5, 0.8, 1.6, 0.01, 1.15, curve=float(told.GAPS[which]))
    drawn = simulate(np.random.default_rng([5, which]), law, 1500, 0)
    times, bins = drawn.everything
    theirs = recorded(times, bins, float(told.GAPS[which]))
    levels, last, mine = told.Levels(), 0.0, np.zeros(times.size, dtype=bool)
    for i, (t, k) in enumerate(zip(times.tolist(), bins.tolist(), strict=True)):
        cut = levels.cut(last, t - last)
        level = 0 if cut is None else max(int(cut[1][-1]) - which, 0)
        mine[i], last = k >= level, t
        if theirs[i]:  # the world's own record is what the model is given
            levels.add(t, k)
    assert theirs.sum() < times.size  # something was missed
    assert np.mean(mine != theirs) <= allowed
    assert not (theirs & ~mine).any()  # nothing that was recorded is called impossible


def test_the_missing_part_integrates_the_rate_the_simulator_thins() -> None:
    rng = np.random.default_rng(11)
    times, bins, drawn = worlds.own(rng, NUMBERS, None, 4, 400, 0)
    branch = told.Branch(NUMBERS[None], np.array([4]), scatter=False, settings=told.CHOSEN)
    waits, mine = told.Waits(), np.empty(times.size)
    for j, (t, k) in enumerate(zip(times.tolist(), bins.tolist(), strict=True)):
        branch.step(t, k, waits.follow(t, k))
        mine[j] = branch.spent[0]
    assert branch.log[0, 0] > told.GONE / 2  # no recorded event was called impossible
    assert np.abs(mine - drawn).mean() < 2e-3
    assert 0.8 < drawn.mean() < 1.2  # and the simulator's integrals are those of its own draws
    plain_branch = told.Branch(NUMBERS[None], np.array([-1]), scatter=False, settings=told.CHOSEN)
    for t, k in zip(times.tolist(), bins.tolist(), strict=True):
        plain_branch.step(t, k, None)
        assert plain_branch.spent[0] >= 0.0
    assert plain_branch.log[0, 0] != branch.log[0, 0]


def direct(times: np.ndarray, bins: np.ndarray, x: np.ndarray) -> np.ndarray:
    """Part A by a sum over every pair of events: the log-likelihood with each scatter."""
    above = 0.1 * np.arange(50)
    shares = 10.0**-above / np.sum(10.0**-above)
    mu, less = math.exp(x[0]), math.exp(x[4])
    mean = np.exp(x[1] + x[2] * above) / (np.exp(x[2] * above) @ shares)
    delay = np.exp(np.minimum(x[3] + math.log(10.0) * x[5] * above, math.log(10.0)))
    amount, c = mean[bins], delay[bins]
    a = np.repeat(told.SHAPES[:, None], times.size, axis=1)
    b, left, total, before = a.copy(), np.ones(times.size), np.zeros(told.SHAPES.size), 0.0
    for i in range(times.size):
        gap, before = times[i] - before, times[i]
        now = (1.0 + (times[i] - times[:i]) / c[:i]) ** -less
        due = amount[:i] * (left[:i] - now)
        density = amount[:i] * less / c[:i] * now / (1.0 + (times[i] - times[:i]) / c[:i])
        left[:i] = now
        quiet = (a[:, :i] * np.log1p(due / b[:, :i])).sum(axis=1)
        b[:, :i] += due
        from_each = density * a[:, :i] / b[:, :i]
        whole = mu + from_each.sum(axis=1)
        total += np.log(whole) - mu * gap - quiet
        a[:, :i] += from_each / whole[:, None]
    return total


def test_each_events_own_productivity_is_followed_as_a_direct_sum_does() -> None:
    drawn = made(3, 150, 0, Law(0.2, 0.7, 1.3, 0.01, 1.2, scatter=1.0))
    everyone = told.Settings(window=0)
    branch = told.Branch(NUMBERS[None], np.array([-1]), scatter=True, settings=everyone)
    few = told.Branch(
        NUMBERS[None], np.array([-1]), scatter=True, settings=told.Settings(window=32)
    )
    for t, k in zip(drawn.times.tolist(), drawn.bins.tolist(), strict=True):
        branch.step(t, k, None)
        few.step(t, k, None)
    exact = direct(drawn.times, drawn.bins, NUMBERS)
    assert np.abs(branch.log[1:, 0] - exact).max() < 0.1  # 150 events: the 29 modes' own error
    assert np.abs(few.log[1:, 0] - exact).max() < 0.5
    assert np.ptp(branch.log[:, 0]) > 0.5  # and the scatter does change the likelihood


def test_the_forecast_adds_up_to_the_chance_of_no_event() -> None:
    """Whatever parts are on, a slot's rate is minus the change of the log of that chance."""
    drawn = made(1, 120, 3, Law(0.3, 0.7, 1.3, 0.01, 1.2, curve=3.3))
    core = told.ToldSoft("ABCD")
    rates = answers(core, drawn)
    assert rates.shape == (3, EDGES.size - 1)
    assert np.isfinite(rates).all()
    assert rates.min() > 0.0
    whole = np.cumsum(rates * practice.WIDTHS, axis=1)
    assert np.all(np.diff(whole, axis=1) > 0.0)
    assert [c.fits for c in core.copies] == [1, 1]


def test_the_views_are_the_two_copies_and_cost_no_second_run() -> None:
    drawn = made(2, 100, 6)
    core = told.ToldSoft("ABCD")
    soft = answers(core, drawn)
    alone, wide = (answers(told.View(core, which), drawn) for which in ("told", "wide"))
    without = answers(told.ToldSoft("ABC"), drawn)
    assert np.abs(alone / without - 1.0).max() < 1e-9
    assert np.abs(wide / soft - 1.0).max() > 1e-6
    # Both copies together lie between the two, slot by slot, up to the shift of weight in a wait.
    low, high = np.minimum(alone, wide), np.maximum(alone, wide)
    assert np.mean((soft >= low * 0.999) & (soft <= high * 1.001)) > 0.95
    other = told.View(core, "wide")
    with pytest.raises(ValueError, match="other events"):
        other.fit(drawn.times[:50], drawn.magnitudes[:50])


def test_the_warning_number_is_small_at_home_and_large_far_away() -> None:
    at_home, far = made(4, 400, 1), made(4, 400, 1, FAR)
    numbers = []
    for drawn in (at_home, far):
        core = told.ToldSoft("ABCD")
        core.fit(drawn.times[:400].copy(), drawn.magnitudes[:400].copy())
        assert core.warning is not None
        numbers.append(core.warning.number)
    # The number is no probability to be read off: its threshold is set by trial. Far from the
    # range it is several times what it is inside.
    assert 0.0 < numbers[0] < 0.05
    assert numbers[1] > 3.0 * numbers[0]
    assert told.ToldSoft("ABC").warning is None


def test_told_hands_over_to_etas_wide_when_the_warning_goes_off(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    drawn = made(5, 100, 5)
    for limit, same_as in ((-1.0, "etas-wide"), (2.0, "told-soft")):
        monkeypatch.setattr(told, "thresholds", lambda limit=limit: {125: limit})
        core, wide = told.ToldSoft("ABCD"), told.EtasWide()
        found = {"etas-wide": answers(wide, drawn), "told-soft": answers(core, drawn)}
        switch = told.ToldModel(core, wide)
        mine = answers(switch, drawn)
        assert switch.warning is not None
        assert switch.warning.went_off == (same_as == "etas-wide")
        assert np.array_equal(mine, found[same_as])
    alone = told.ToldModel()
    assert np.array_equal(answers(alone, drawn), found["told-soft"])


def test_no_answer_depends_on_later_events_or_on_the_order_of_asking() -> None:
    drawn = made(6, 100, 12)
    n, t, m = drawn.training, drawn.times, drawn.magnitudes
    core = told.ToldSoft("ABCD")
    first = answers(core, drawn)
    again = core.rates(t[: n + 4].copy(), m[: n + 4].copy(), EDGES)
    assert np.array_equal(again, first[4])
    fresh = told.ToldSoft("ABCD")
    fresh.fit(t[:n].copy(), m[:n].copy())
    assert np.array_equal(fresh.rates(t[: n + 4].copy(), m[: n + 4].copy(), EDGES), first[4])
    held = told.ToldSoft("ABCD", still=True, like=core)
    still = answers(held, drawn)
    assert np.array_equal(still[0], first[0])  # the same fit
    assert not np.array_equal(still[-1], first[-1])  # and then it learns nothing more of the law
    assert [c.fits for c in held.copies] == [1, 1]


def test_the_generic_rivals_have_five_numbers_and_the_wide_law_is_one_gaussian() -> None:
    law = told.wide_law(6)
    assert law.weights.tolist() == [1.0]
    assert law.means[0, 5] == 0.0  # no growth of delays with size
    assert np.allclose(np.sqrt(np.diag(law.covariances[0])), 0.25 * (plain.HIGHEST - plain.LOWEST))
    narrow = told.wide_law(5, 0.5)
    assert np.allclose(narrow.covariances[0], 0.25 * told.wide_law(5).covariances[0])
    drawn = made(7, 100, 4)
    penalised = told.EtasPenalised()
    rates = answers(penalised, drawn)
    assert penalised.found is not None
    assert penalised.found.size == 5
    assert rates.min() > 0.0
    wide = told.EtasWide()
    answers(wide, drawn)
    assert wide.found.x.shape[1] == 5


def test_a_failed_fit_lends_nothing_to_a_view(monkeypatch: pytest.MonkeyPatch) -> None:
    drawn = made(8, 100, 2)
    core = told.ToldSoft("ABCD")

    def fails(self: told.Copy, times: np.ndarray, magnitudes: np.ndarray) -> None:
        raise np.linalg.LinAlgError("singular")

    monkeypatch.setattr(told.Copy, "fit", fails)
    with pytest.raises(np.linalg.LinAlgError):
        core.fit(drawn.times[:100].copy(), drawn.magnitudes[:100].copy())
    assert core.warning is None
    with pytest.raises(ValueError, match="other events"):
        told.View(core, "wide").fit(drawn.times[:100].copy(), drawn.magnitudes[:100].copy())
    with pytest.raises(ValueError, match="other events"):
        told.ToldModel(core, told.EtasWide()).fit(drawn.times[:100], drawn.magnitudes[:100])


def test_the_curve_between_the_fourth_edges_never_falls_and_is_close() -> None:
    """An Omori integral through its values at every fourth edge, against itself at every edge."""
    for c, p in ((0.001, 1.05), (0.01, 1.2), (0.3, 1.45)):
        whole = 40.0 * (1.0 - (1.0 + EDGES / c) ** (1.0 - p))
        exact = 3.0 * np.log1p(whole / 2.0)  # a factor's integral: it bends
        mine = told.between(exact[None, :: told.COARSER])[0]
        assert np.all(np.diff(mine) >= 0.0)
        assert np.allclose(mine[:: told.COARSER], exact[:: told.COARSER])
        steps, true = np.diff(mine)[told.COARSER :], np.diff(exact)[told.COARSER :]
        off = np.abs(steps / true - 1.0)
        assert off[: -told.COARSER].max() < 0.01
        assert off.max() < 0.02
    flat = told.between(np.zeros((2, 41)))
    assert flat.shape == (2, EDGES.size)
    assert np.all(flat < 1e-200)


def test_the_size_of_a_recorded_event_is_part_of_what_was_seen() -> None:
    """Between "nothing is missed" and a ``G``, only the integrals and the impossible differ."""
    rng = np.random.default_rng(12)
    times, bins, _ = worlds.own(rng, NUMBERS, None, 4, 300, 0)
    thin = told.Branch(NUMBERS[None], np.array([4]), scatter=False, settings=told.CHOSEN)
    none = told.Branch(NUMBERS[None], np.array([-1]), scatter=False, settings=told.CHOSEN)
    waits, less = told.Waits(), 0.0
    for t, k in zip(times.tolist(), bins.tolist(), strict=True):
        thin.step(t, k, waits.follow(t, k))
        none.step(t, k, None)
        less += none.spent[0] - thin.spent[0]
    assert less > 0.0
    assert thin.log[0, 0] - none.log[0, 0] == pytest.approx(less, rel=1e-9)


def test_the_grids_are_the_middles_of_the_told_range() -> None:
    assert told.GAPS.size == 15
    assert told.GAPS[0] == pytest.approx(3.05)
    assert told.GAPS[-1] == pytest.approx(4.45)
    assert not np.isclose(told.GAPS, 3.5).any()  # the G of *missing* is not on the grid
    assert np.exp(told.CLASSES).sum() == pytest.approx(1.0)
    assert told.BELOW[0] == pytest.approx(1.0)
    assert told.BELOW[-1] == 0.0
    assert told.DOUBT == 0.05
