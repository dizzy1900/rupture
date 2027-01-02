"""The plain models with a prior: their sums, their posterior and their forecast. SYNTHETIC."""

from __future__ import annotations

import json
import math

import numpy as np
import pytest
from scipy.special import logsumexp
from scipy.stats import kstest

from rupture.pipelines import etas_prior as plain
from rupture.pipelines import practice_worlds as practice
from rupture.pipelines.practice_entrants import HALF_LIVES, STRENGTHS, Adaptive
from rupture.pipelines.pretrained_worlds import VALIDATION, Law, generator, simulate

LAW = Law(0.2, 0.7, 1.3, 0.01, 1.2, slope=0.6)
NUMBERS = np.array([math.log(0.2), math.log(0.7), 1.3, math.log(0.01), math.log(0.2), 0.6])
SMALL = {"laws": 24, "further": 6, "lengths": {100: 1}, "most_parts": 2}


def made(index: int = 0, training: int = 100, test: int = 60) -> practice.Catalogue:
    return simulate(generator(VALIDATION, None, training, 4000 + index), LAW, training, test)


@pytest.fixture(scope="module")
def tell() -> plain.Told:
    first = plain.build(**SMALL)  # type: ignore[arg-type]
    text = json.dumps(first)
    assert text == json.dumps(plain.build(**SMALL))  # type: ignore[arg-type]
    assert first["label"] == "SYNTHETIC"
    return plain.told(json.loads(text))


@pytest.mark.parametrize(("delay", "power"), [(0.001, 1.05), (0.01, 1.2), (0.5, 1.8), (10.0, 1.2)])
def test_twenty_nine_modes_are_the_omori_law(delay: float, power: float) -> None:
    age = np.concatenate(([0.0], np.geomspace(1e-5, 1e4, 200)))
    _, jumps = plain.kernels(np.array([[0.0, 0.0, 0.0, math.log(delay), math.log(power - 1.0)]]))
    exact = (power - 1.0) / delay * (1.0 + age / delay) ** -power
    mixed = np.exp(-np.outer(age, plain.COARSE)) @ jumps[0, 0]
    assert np.max(np.abs(mixed / exact - 1.0)) < 4e-3


def test_the_likelihood_is_the_exact_one_and_its_slopes_are_its_own() -> None:
    a, b = made(0, 0, 150), made(1, 0, 90)
    sums = plain.Sums([(c.times, c.bins) for c in (a, b)])
    exact = sum(float(practice.exact_score(0.2, c, LAW.jumps()[c.bins]).sum()) for c in (a, b))
    value, slopes, _ = sums.slopes(NUMBERS)
    assert value == pytest.approx(exact, abs=0.05)
    assert sums.log_likelihood(NUMBERS[None])[0] == pytest.approx(value, abs=1e-2)
    for k, slope in enumerate(slopes):
        step = np.eye(6)[k] * 1e-3
        up, down = sums.slopes(NUMBERS + step)[0], sums.slopes(NUMBERS - step)[0]
        assert slope == pytest.approx((up - down) / 2e-3, abs=0.05)


def test_the_posterior_agrees_with_plain_importance_sampling(tell: plain.Told) -> None:
    drawn, prior = made(0, 60, 0), tell.priors["form"][100]
    x = prior.mixture.draw(plain.even_numbers(8)[:2].reshape(-1, 8))
    log = plain.Sums([(drawn.times, drawn.bins)]).log_likelihood(x)
    assert plain.worth(log) > 50.0
    slow = np.exp(log - logsumexp(log))
    found = plain.posterior(drawn.times, drawn.bins, prior)
    fast = np.exp(found.log_weight)
    assert fast.sum() == pytest.approx(1.0)
    spread = np.sqrt(slow @ (x - slow @ x) ** 2)
    assert np.all(np.abs(fast @ found.x - slow @ x) < 0.3 * spread)


@pytest.mark.parametrize("still", [True, False])
def test_the_score_is_the_log_of_the_averaged_density(
    tell: plain.Told, still: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(plain, "REFIT_BELOW", 0.0)
    drawn = made()
    model = plain.FormPrior(tell=tell, still=still)
    score = practice.fit_and_score(lambda: model, drawn)
    each = []
    for x in model.found.x:
        law = plain.law_of(x)
        each.append(practice.exact_score(law.background, drawn, law.jumps()[drawn.bins]))
    log, exact = model.found.log_weight, []
    for event in np.array(each).T:
        exact.append(logsumexp(log + event) - logsumexp(log))
        log = log if still else log + event
    assert score.mean() == pytest.approx(np.mean(exact), abs=3e-3)  # what slots cost any law
    assert np.max(np.abs(score - exact)) < 0.06


def test_the_rates_add_up_to_the_averaged_chance_of_no_event(tell: plain.Told) -> None:
    drawn = made()
    model = plain.EtasPrior(tell=tell)
    t, m = drawn.times[: drawn.training], drawn.magnitudes[: drawn.training]
    model.fit(t, m)
    whole = np.cumsum(model.rates(t, m, practice.EDGES) * practice.WIDTHS)
    none_yet = []
    for x in model.found.x:
        law = plain.law_of(x)
        state = plain.Sums([(t, drawn.bins[: t.size])])
        _, jumps = plain.kernels(x[None], state.bins)
        amount = (state.state * jumps[0]).sum(axis=0)
        none_yet.append(-law.background * practice.EDGES[1:] - amount @ plain.UNTIL_EDGE[:, 1:])
    exact = -logsumexp(np.array(none_yet) + model.found.log_weight[:, None], axis=0)
    assert whole == pytest.approx(exact, rel=1e-6, abs=1e-9)


def test_no_answer_depends_on_later_events_or_on_other_catalogues(
    tell: plain.Told, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(plain, "REFIT_BELOW", 150.0)  # so that the posterior is found anew
    drawn, other = made(0), made(1)
    t, m, n = drawn.times, drawn.magnitudes, drawn.training

    def answers(model: practice.Model, times: practice.FloatArray) -> practice.FloatArray:
        return np.array([model.rates(times[:k], m[:k], practice.EDGES) for k in range(n, n + 40)])

    form = plain.FormPrior(tell=tell)
    form.fit(t[:n], m[:n])
    first = answers(form, t)
    assert form._now is not form.found
    later = t.copy()
    later[n + 20 :] += 3.0
    changed = answers(form, later)  # and the model goes back to its training by itself
    assert np.array_equal(changed[:21], first[:21])
    assert not np.array_equal(changed[21:], first[21:])

    still = plain.FormPrior(tell=tell, still=True, fitted=form)
    still.fit(t[:n], m[:n])
    assert still.found is form.found
    assert np.array_equal(answers(still, t)[0], first[0])
    with pytest.raises(ValueError, match="other events"):
        still.fit(other.times[:n], other.magnitudes[:n])

    with pytest.raises(ValueError, match="do not begin"):
        form.rates(other.times, other.magnitudes, practice.EDGES)
    form.fit(other.times[:n], other.magnitudes[:n])
    form.fit(t[:n], m[:n])
    assert np.array_equal(answers(form, t), first)


def test_c2_with_a_level_table_is_c2_and_a_steep_table_decides(tell: plain.Told) -> None:
    drawn = made()
    t, m, n = drawn.times, drawn.magnitudes, drawn.training
    form = plain.FormPrior(tell=tell)
    form.fit(t[:n], m[:n])
    level = plain.Told(tell.priors, {100: np.ones(24)})
    model = plain.AdaptivePrior(form, level)
    model.fit(t[:n], m[:n])
    plainly = Adaptive(model.base)
    plainly.fit(t[:n], m[:n])
    assert (model.psi, model.half_life) == (plainly.psi, plainly.half_life)
    for k in range(n, n + 20):
        assert np.array_equal(
            model.rates(t[:k], m[:k], practice.EDGES), plainly.rates(t[:k], m[:k], practice.EDGES)
        )
    steep = np.ones(24)
    steep[9] = 1e300
    model = plain.AdaptivePrior(form, plain.Told(tell.priors, {100: steep}))
    model.fit(t[:n], m[:n])
    assert (model.psi, model.half_life) == (STRENGTHS[2], HALF_LIVES[1])


def test_thinning_keeps_the_weight_and_the_heavy_draws() -> None:
    w = np.random.default_rng(1).pareto(1.5, 1000)
    chosen, log = plain.thinned(np.log(w), 200)
    assert np.unique(chosen).size == 200
    assert np.exp(log).sum() == pytest.approx(1.0)
    assert set(np.argsort(-w)[:20]) <= set(chosen.tolist())


@pytest.mark.parametrize("branching", [0.7, 3.0])
def test_grown_catalogues_follow_their_law(branching: float) -> None:
    law = Law(0.2, branching, 1.0, 0.01, 1.01 if branching > 1.0 else 1.2, slope=0.3)
    drawn = plain.grow(generator(VALIDATION, None, 1, 4000), law, 0, 1500)
    _, whole = practice.sweep(drawn.times, law.jumps()[drawn.bins])
    whole += law.background * np.diff(drawn.times, prepend=0.0)
    assert kstest(whole, "expon").pvalue > 1e-3


def test_the_file_is_labelled_and_whole() -> None:
    made_file = json.loads(plain.FILE.read_text(encoding="utf-8"))
    assert made_file["label"] == "SYNTHETIC"
    assert plain.TOLD is not None
    assert set(plain.TOLD.settings) == set(plain.LENGTHS)
    for family, numbers in plain.FAMILIES.items():
        for prior in plain.TOLD.priors[family].values():
            assert prior.points.shape == (plain.LAWS, numbers)
            assert prior.mixture.weights.sum() == pytest.approx(1.0)


def test_the_reacting_model_is_form_prior_where_nothing_reacts(
    tell: plain.Told, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(plain, "TOGETHER", plain.DRAWS)  # the same draws in both
    monkeypatch.setattr(plain, "REFIT_BELOW", 0.0)
    only_off = {n: np.eye(1, 24)[0] + 1e-12 for n in tell.settings}
    quiet = plain.Told(**{**vars(tell), "settings": only_off})
    drawn = made()
    form = plain.FormPrior(tell=quiet)
    score = practice.fit_and_score(lambda: form, drawn)
    both = practice.fit_and_score(lambda: plain.ReactingPrior(tell=quiet, fitted=form), drawn)
    assert both == pytest.approx(score, abs=5e-3)


def test_the_reacting_model_answers_only_from_the_past(tell: plain.Told) -> None:
    drawn, other = made(0), made(1)
    t, m, n = drawn.times, drawn.magnitudes, drawn.training

    def answers(times: practice.FloatArray) -> list[practice.FloatArray]:
        model = plain.ReactingPrior(tell=tell)
        model.fit(times[:n], m[:n])
        return [model.rates(times[:k], m[:k], practice.EDGES) for k in range(n, n + 30)]

    first = answers(t)
    practice.fit_and_score(lambda: plain.ReactingPrior(tell=tell), other)
    later = t.copy()
    later[n + 30 :] += 3.0
    assert all(np.array_equal(a, b) for a, b in zip(first, answers(later), strict=True))
