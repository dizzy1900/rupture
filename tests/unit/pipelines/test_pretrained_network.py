"""The network that reads a catalogue answers as it was trained, and only from what has come."""

from __future__ import annotations

import numpy as np
import pytest
import torch

from rupture.commands.practice import _maker
from rupture.pipelines import pretrained_network as own
from rupture.pipelines import pretrained_worlds as worlds
from rupture.pipelines.practice_worlds import EDGES, fit_and_score, omori, productivity


def _made(n: int = 125, index: int = 0):  # type: ignore[no-untyped-def]
    rng = worlds.generator(worlds.CHECKS, None, n, 90_000 + index)
    return worlds.simulate(rng, worlds.random_law(rng), n)


@pytest.fixture(scope="module")
def net() -> own.Net:
    made = own.Net()
    with torch.no_grad():  # so that no part is switched off, as it is before training
        for value in made.parameters():
            bumps = torch.sin(torch.arange(value.numel(), dtype=torch.float32))
            value.add_(0.02 * bumps.view(value.shape))
    return made


def test_the_table_of_a_law_is_that_law() -> None:
    numbers = np.array([[np.log(0.2), np.log(0.7), 1.3, np.log(0.01), np.log(0.2), 0.0]])
    table = own.law_table(torch.tensor(numbers, dtype=torch.float32))[0]
    amount = np.exp(table[0, :-1].double().numpy()).reshape(own.SCALES, own.COLUMNS)
    t = np.array([1e-4, 0.01, 1.0, 100.0])
    density = (amount[:, 0] @ np.exp(-np.outer(own.DECAYS, t))) / productivity(0.7, 1.3)[0]
    assert density == pytest.approx(0.2 / 0.01 * (1 + t / 0.01) ** -1.2, rel=0.01)
    assert omori(0.01, 1.2).sum() == pytest.approx(0.2 / 0.01, rel=1e-6)


@pytest.mark.parametrize("still", [False, True])
def test_event_by_event_is_what_was_trained(net: own.Net, still: bool) -> None:
    made, n = _made(), 125
    reader = own.Reader(net, still=still)
    reader.fit(made.times[:n], made.magnitudes[:n])
    later = [] if still else list(range(n + own.READ_EVERY, n + 101, own.READ_EVERY))
    with torch.no_grad():
        h = own.Histories.of(made.times[None, : n + 100], made.bins[None, : n + 100])
        answer = net(h, [*own.halvings(n), *later])
    for k in range(n, n + 100, 9):
        rates = reader.rates(made.times[:k], made.magnitudes[:k], EDGES)
        batch = float(answer.background[0, k - 1]) + answer.amounts[0, k - 1].numpy() @ own.IN_SLOT
        assert rates == pytest.approx(batch, rel=1e-3)


def test_later_events_and_other_catalogues_change_nothing(net: own.Net) -> None:
    made, n = _made(), 125
    other = _made(index=1)
    settings = {125: own.Settings(1e-3, 0.0)}

    def answers(times: np.ndarray) -> list[np.ndarray]:
        model = own.Fitted(net, settings)
        model.fit(times[:n].copy(), made.magnitudes[:n].copy())
        return [model.rates(times[:k], made.magnitudes[:k], EDGES) for k in range(n, n + 40)]

    before, first = own.weights_hash(net), answers(made.times)
    fit_and_score(lambda: own.Fitted(net, settings), other)
    moved = made.times.copy()
    moved[n + 40 :] += 5.0
    assert all(np.array_equal(a, b) for a, b in zip(first, answers(moved), strict=True))
    assert own.weights_hash(net) == before


def test_the_blind_world_is_refused_while_sealed() -> None:
    with pytest.raises(RuntimeError, match="sealed"):
        worlds.judged(worlds.CHECKS, "blind", 125, 0)


@pytest.mark.parametrize("name", ["pretrained", "reacting-prior"])
def test_it_can_be_scored_by_name(name: str) -> None:
    assert np.isfinite(fit_and_score(_maker(name), _made())).all()
