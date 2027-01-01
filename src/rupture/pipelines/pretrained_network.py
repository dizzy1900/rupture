"""A network that reads a catalogue, and three ways of giving it weights. SYNTHETIC.

``experiments/_pretrained-network/plan.md`` section 2 declares it (ADR-0113, proposed)::

    python -m rupture.pipelines.pretrained_network train --steps N --work DIR --out FILE

*Reader*: looks at each past event once and averages what it saw. From that it guesses the six
numbers of a law (ETAS, and a delay that may grow with size), then holds the guess against the same
events a few times: how many events does each cell of the table account for, and how many were due?
It corrects the six numbers and, cell by cell, the table itself, which so may leave the law's form.
*Reacting part*: a recurrent network that sees what came against what the table expected, and turns
the rates up or down. Between two events the rate is a sum of exponentials and can only fall.

Every weight is learned on made-up catalogues. Nothing here reads an earthquake.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import numpy as np
import torch
from torch import Tensor, nn

from rupture.pipelines import pretrained_worlds as worlds
from rupture.pipelines.practice_entrants import ETAS_STARTS
from rupture.pipelines.practice_worlds import (
    ABOVE,
    EDGES,
    LABEL,
    SHARES,
    STATEMENT,
    WIDTHS,
    FloatArray,
    IntArray,
    bins_of,
)

DECAYS: FloatArray = np.exp(np.arange(-14.0, 12.0))
"""Rates of the exponentials, a day."""
NODES: FloatArray = np.array([0.0, 1.0, 2.0, 3.0, 5.0])
"""Sizes above 2.5 at which the table has a column; linear between, times ``exp(alpha * size)``."""
SCALES, COLUMNS = DECAYS.size, NODES.size
CELLS = SCALES * COLUMNS
_, _START_BRANCHING, START_ALPHA, _START_DELAY, _START_POWER = ETAS_STARTS[0]
START = (math.log(0.5), math.log(_START_BRANCHING), START_ALPHA, math.log(_START_DELAY),
         math.log(_START_POWER - 1.0), 0.0)  # fmt: skip
"""The published start of fitted ETAS, at one event a day: ln background, ln branching, alpha,
ln c, ln(p - 1), slope."""
LOWEST = (-7.0, -3.0, -1.0, -10.0, -5.0, -3.0)
HIGHEST = (4.0, 2.0, 4.0, 4.0, 2.5, 3.0)
LONGEST = math.log(10.0)
REFERENCES, LOOK, DECIDE, REACT, MOOD, AGAIN, ROUNDS = 16, 64, 128, 40, 8, 160, 3
FIRST_READ, READ_EVERY = 20, 25
"""The table is made first after so many events, and through a test after every so many."""
WEIGHTS = Path(__file__).with_name("pretrained_network.npz")


def _table_of_sizes() -> FloatArray:
    left = np.clip(np.searchsorted(NODES, ABOVE, side="right") - 1, 0, COLUMNS - 2)
    share = (ABOVE - NODES[left]) / (NODES[left + 1] - NODES[left])
    out = np.zeros((ABOVE.size, COLUMNS))
    out[np.arange(ABOVE.size), left] = 1.0 - share
    out[np.arange(ABOVE.size), left + 1] = share
    return np.asarray(out * np.exp(START_ALPHA * ABOVE)[:, None])


SIZES_IN_COLUMNS = _table_of_sizes()
IN_SLOT: FloatArray = (
    np.exp(-np.outer(DECAYS, EDGES[:-1])) * -np.expm1(-np.outer(DECAYS, WIDTHS))
) / np.outer(DECAYS, WIDTHS)


def _f(values: object) -> Tensor:
    return torch.tensor(np.asarray(values), dtype=torch.float32)


_DECAYS, _LOG_DECAYS, _NODES = _f(DECAYS), _f(np.log(DECAYS)), _f(NODES)
_ABOVE, _SHARES, _LOWEST, _HIGHEST = _f(ABOVE), _f(SHARES), _f(LOWEST), _f(HIGHEST)
_UPPER = torch.triu_indices(6, 6)


def law_table(numbers: Tensor) -> tuple[Tensor, Tensor]:
    """Logarithm of the table of a law, one row each, the background last; and its six slopes."""
    x = torch.maximum(torch.minimum(numbers, _HIGHEST), _LOWEST)
    background, branching, alpha, delay, power, slope = x.unbind(-1)
    less = torch.exp(power)[:, None, None]  # p - 1
    each = _SHARES * torch.exp(alpha[:, None] * _ABOVE)
    whole = each.sum(-1)
    size = (branching - torch.log(whole))[:, None] + (alpha[:, None] - START_ALPHA) * _NODES
    delays = delay[:, None] + math.log(10.0) * slope[:, None] * _NODES
    free = (delays < LONGEST).float()[:, None, :]
    delays = torch.clamp(delays, max=LONGEST)[:, None, :]
    rates = _LOG_DECAYS[None, :, None]
    fast = torch.exp(rates + delays)
    cells = (
        (1.0 + less) * rates - fast - torch.lgamma(1.0 + less) + less * delays
        + power[:, None, None] + size[:, None, :]
    )  # fmt: skip
    one = torch.ones_like(cells)
    in_delay = (less - fast) * free
    slopes = (
        0.0 * one, one, (_NODES - ((each @ _ABOVE) / whole)[:, None])[:, None, :] * one, in_delay,
        less * (rates - torch.digamma(1.0 + less) + delays) + 1.0,
        in_delay * math.log(10.0) * _NODES,
    )  # fmt: skip
    last = torch.zeros(x.shape[0], 1, 6)
    last[..., 0] = 1.0
    table = torch.cat((cells.flatten(1), background[:, None]), 1)
    return table, torch.cat((torch.stack(slopes, -1).flatten(1, 2), last), 1)


@dataclass(frozen=True)
class Histories:
    """Catalogues of one length, one a row, as the network takes them."""

    after: Tensor
    """Decayed sums just after each event, one a cell."""
    gaps: Tensor
    sizes: Tensor
    times: Tensor

    @classmethod
    def of(cls, times: FloatArray, bins: IntArray) -> Histories:
        gaps = np.diff(times, axis=1, prepend=0.0)
        fade = np.exp(-gaps[:, :, None] * DECAYS).astype(np.float32)
        jump = SIZES_IN_COLUMNS[bins].astype(np.float32)
        rows, events = times.shape
        state = np.zeros((rows, SCALES, COLUMNS), dtype=np.float32)
        after = np.empty((events, rows, SCALES, COLUMNS), dtype=np.float32)
        for i in range(events):
            state = state * fade[:, i, :, None]
            state += jump[:, i, None, :]
            after[i] = state
        return cls(torch.from_numpy(after.transpose(1, 0, 2, 3).reshape(rows, events, CELLS)),
                   _f(gaps), _f(ABOVE[bins]), _f(times))  # fmt: skip


@dataclass
class Answer:
    """Amounts of each exponential and the background, after each event. ``table_*``: unturned."""

    amounts: Tensor
    background: Tensor
    table_amounts: Tensor
    table_background: Tensor
    hidden: Tensor
    mood: Tensor


class Net(nn.Module):
    def __init__(self, seed: Sequence[int] = (worlds.SEED, worlds.TRAINING, 0, 0, 10**6)) -> None:
        super().__init__()
        rng = np.random.default_rng(list(seed))
        torch.manual_seed(int(rng.integers(2**31)))
        self.start = nn.Parameter(_f(START))
        around = np.array(START) + rng.normal(size=(REFERENCES, 6)) * (1.0, 0.4, 0.5, 1.5, 0.7, 0)
        self.references = nn.Parameter(law_table(_f(around))[0])
        looked = SCALES + 2 + 2 * REFERENCES
        self.look = nn.Sequential(nn.Linear(looked, LOOK), nn.GELU(), nn.Linear(LOOK, LOOK))
        self.decide = nn.Sequential(
            nn.Linear(LOOK + 3 * REFERENCES + 2, DECIDE), nn.GELU(),
            nn.Linear(DECIDE, DECIDE), nn.GELU(),
        )  # fmt: skip
        self.sharpness = nn.Parameter(torch.tensor(-3.0))
        self.guess, self.mood = nn.Linear(DECIDE, 6), nn.Linear(DECIDE, MOOD)
        held = 2 * (CELLS + 1) + 6 + 6 + 21 + DECIDE + 2
        self.again = nn.Sequential(
            nn.Linear(held, AGAIN), nn.GELU(), nn.Linear(AGAIN, AGAIN), nn.GELU(),
            nn.Linear(AGAIN, 42 + CELLS + 1),
        )  # fmt: skip
        self.react = nn.GRU(6 + MOOD, REACT, batch_first=True)
        self.turn = nn.Linear(REACT, SCALES + 1)
        for layer in (self.guess, self.turn, self.again[-1]):
            assert isinstance(layer, nn.Linear)
            nn.init.zeros_(layer.weight)
            nn.init.zeros_(layer.bias)

    def looks(self, h: Histories) -> tuple[Tensor, Tensor, Tensor]:
        """Just before each event, over the wait before it, and what one look at it gives."""
        x = h.gaps[:, 1:, None] * _DECAYS
        before, over = torch.zeros_like(h.after), torch.zeros_like(h.after)
        before[:, 1:] = h.after[:, :-1] * torch.exp(-x).repeat_interleave(COLUMNS, -1)
        over[:, 1:] = h.after[:, :-1] * (-torch.expm1(-x) / _DECAYS).repeat_interleave(COLUMNS, -1)
        laws = torch.exp(self.references)
        rate = torch.log(before @ laws[:, :-1].T + laws[:, -1])
        whole = over @ laws[:, :-1].T + laws[:, -1] * h.gaps[..., None]
        some = before.view(*before.shape[:2], SCALES, COLUMNS)[:, :, 1::2]
        seen = (
            torch.log(0.03 + some[..., :2].sum(-1)) / 2.0,
            torch.log(0.03 + some[..., 2:].sum(-1)) / 2.0,
            torch.log(h.gaps + 1e-5)[..., None] / 4.0, h.sizes[..., None],
            rate / 4.0, torch.log(whole + 1e-3) / 3.0,
        )  # fmt: skip
        return before, over, torch.cat((self.look(torch.cat(seen, -1)), rate - whole, rate), -1)

    def read(
        self, mean: Tensor, before: Tensor, over: Tensor, events: int, days: Tensor
    ) -> tuple[Tensor, Tensor]:
        """The table and the mood after so many events, from the average of the looks at them.

        ``before`` has one row an event; ``over`` is summed over them.
        """
        n = torch.full_like(days, float(events))
        scale = torch.stack(
            (torch.log(n + 1.0) / 4.0, torch.log((n + 1.0) / (days + 5.0)) / 2.0), 1
        )
        like = mean[:, -2 * REFERENCES : -REFERENCES]
        like = like - like.mean(-1, keepdim=True)
        odds = torch.softmax(like * (n + 1.0)[:, None] * torch.exp(self.sharpness), -1)
        rate = mean[:, -REFERENCES:] / 4.0
        d = self.decide(torch.cat((mean[:, : -2 * REFERENCES], like * 3.0, rate, odds, scale), -1))
        x = self.start + self.guess(d)
        own = torch.zeros(x.shape[0], CELLS + 1)
        for _ in range(ROUNDS):
            table, slopes = law_table(x)
            k = torch.exp(table + own)
            cells, steady = k[:, :-1], k[:, -1:]
            inverse = 1.0 / (torch.bmm(before, cells[..., None]).squeeze(-1) + steady)
            came = torch.cat((cells * torch.bmm(inverse[:, None], before).squeeze(1),
                              steady * inverse.sum(1, keepdim=True)), 1)  # fmt: skip
            due = torch.cat((cells * over, steady * days[:, None]), 1)
            each = inverse[..., None] * (
                torch.bmm(before, cells[..., None] * slopes[:, :-1])
                + steady[..., None] * slopes[:, -1:]
            )
            pull = torch.bmm(slopes.transpose(1, 2), (came - due)[..., None]).squeeze(-1)
            known = torch.bmm(each.transpose(1, 2), each)
            size = torch.sqrt(torch.diagonal(known, dim1=1, dim2=2) + 4.0)
            tied = (known / size[:, :, None] / size[:, None])[:, _UPPER[0], _UPPER[1]]
            pull = 6.0 * torch.tanh(pull / size / 6.0)
            held = (own, torch.log((came + 1.0) / (due + 1.0)), x - self.start,
                    torch.log(size) / 2.0, tied, d, scale)  # fmt: skip
            y = self.again(torch.cat(held, 1))
            turned = y[:, :36].view(-1, 6, 6) + 0.5 * torch.eye(6)
            step = (torch.bmm(turned, pull[..., None]).squeeze(-1) + y[:, 36:42]) / size
            x = x + 1.5 * torch.tanh(step / 1.5)
            own = own + y[:, 42:]
        return law_table(x)[0] + own, torch.tanh(self.mood(d))

    def forward(self, h: Histories, stops: Sequence[int], *, pieces: int = 0) -> Answer:
        """What it answers after each event. The table is made again after each of ``stops`` events.

        ``pieces``: the reacting part begins afresh after every so many events, which is faster for
        one long catalogue.
        """
        rows, events = h.gaps.shape
        before, over, looked = self.looks(h)
        looked, over = torch.cumsum(looked, 1), torch.cumsum(over, 1)
        amounts, steady, moods = [], [], []
        for c, following in zip([0, *stops], [*stops, None], strict=True):
            if c:
                table, mood = self.read(
                    looked[:, c - 1] / (c + 5.0),
                    before[:, :c],
                    over[:, c - 1],
                    c,
                    h.times[:, c - 1],
                )
            else:
                table = law_table(self.start[None])[0].expand(rows, -1)
                mood = torch.zeros(rows, MOOD)
            part = slice(max(c - 1, 0), events if following is None else following - 1)
            k, now = torch.exp(table), h.after[:, part]
            amounts.append((k[:, None, :-1] * now).view(rows, -1, SCALES, COLUMNS).sum(-1))
            steady.append(k[:, -1:].expand(-1, now.shape[1]))
            moods.append(mood[:, None].expand(-1, now.shape[1], -1))
        a, mu, mood = torch.cat(amounts, 1), torch.cat(steady, 1), torch.cat(moods, 1)
        seen = surprise(a[:, :-1], mu[:, :-1], h.gaps[:, 1:], h.sizes[:, 1:], mood[:, :-1])
        hidden = self._follow(seen, pieces)
        factor = torch.exp(2.0 * torch.tanh(self.turn(hidden) / 2.0))
        return Answer(a * factor[..., :-1], mu * factor[..., -1], a, mu, hidden, mood)

    def _follow(self, seen: Tensor, pieces: int) -> Tensor:
        rows, events, width = seen.shape
        if not pieces or events <= pieces:
            out: Tensor = self.react(seen)[0]
        else:
            lack = -events % pieces
            cut = nn.functional.pad(seen, (0, 0, 0, lack)).view(-1, pieces, width)
            out = self.react(cut)[0].reshape(rows, events + lack, REACT)[:, :events]
        return torch.cat((torch.zeros(rows, 1, REACT), out), 1)


def surprise(a: Tensor, mu: Tensor, gap: Tensor, size: Tensor, mood: Tensor) -> Tensor:
    """What the reacting part is told of an event: the wait, the size, and what was expected."""
    x = _DECAYS * gap[..., None]
    rate = (a * torch.exp(-x)).sum(-1)
    whole = (a * -torch.expm1(-x) / _DECAYS).sum(-1) + mu * gap
    parts = (torch.log(gap + 1e-5) / 4.0, size, torch.log(rate + 1e-4) / 4.0, torch.log(mu) / 2.0,
             torch.log(whole + 1e-3) / 2.0, rate / (rate + mu))  # fmt: skip
    return torch.cat((torch.stack(parts, -1), mood), -1)


def log_density(a: Tensor, mu: Tensor, gaps: Tensor) -> Tensor:
    """Of the wait after each event but the last."""
    w = gaps[:, 1:]
    x = _DECAYS * w[..., None]
    a, mu = a[:, :-1], mu[:, :-1]
    return (torch.log((a * torch.exp(-x)).sum(-1) + mu)
            + (a * torch.expm1(-x) / _DECAYS).sum(-1) - mu * w)  # fmt: skip


def halvings(events: int) -> list[int]:
    """When the table is made while a catalogue is read: after n events, and n/2, n/4 ... before."""
    found = [events]
    while found[0] // 2 >= FIRST_READ:
        found.insert(0, found[0] // 2)
    return found


# ------------------------------------------------------------------- one catalogue, event by event
class Reader:
    """Any weights of the network as a model of the practice ground. They are never changed here."""

    def __init__(self, net: Net, *, still: bool = False) -> None:
        self.net, self.still = net, still
        """``still``: the table is not made again after the training events."""
        w = {k: v.detach().numpy().astype(np.float64) for k, v in net.state_dict().items()}
        self._in, self._on = w["react.weight_ih_l0"], w["react.weight_hh_l0"]
        self._in_bias, self._on_bias = w["react.bias_ih_l0"], w["react.bias_hh_l0"]
        self._turn, self._turn_bias = w["turn.weight"], w["turn.bias"]

    def fit(self, times: FloatArray, magnitudes: FloatArray) -> None:
        n = times.size
        h = Histories.of(times[None], bins_of(magnitudes)[None])
        with torch.no_grad():
            before, over, looked = self.net.looks(h)
            answer = self.net(h, halvings(n))
        self._before = np.empty((1, n + 2048, CELLS), dtype=np.float32)
        self._before[:, :n] = before.numpy()
        self._over, self._looked = over.sum(1), looked.sum(1)
        self._state = h.after[0, -1].double().numpy().reshape(SCALES, COLUMNS)
        self._hidden = answer.hidden[0, -1].double().numpy()
        self._seen = self._read = n
        self._last = float(times[-1])
        self._waiting: list[tuple[FloatArray, float, float]] = []
        self._make_table()

    def _make_table(self) -> None:
        n = self._seen
        with torch.no_grad():
            if self._waiting:
                self._look_at_the_new()
            table, mood = self.net.read(
                self._looked / (n + 5.0), torch.from_numpy(self._before[:, :n]), self._over, n,
                _f([self._last]),
            )  # fmt: skip
        k = torch.exp(table)[0].double().numpy()
        self._table, self._steady = k[:-1].reshape(SCALES, COLUMNS), float(k[-1])
        self._mood, self._read = mood[0].double().numpy(), n

    def _look_at_the_new(self) -> None:
        """One look at each event since the last table, as :meth:`Net.looks` gives it."""
        states, gaps, sizes = (np.array(x) for x in zip(*self._waiting, strict=True))
        pairs = np.stack((np.zeros_like(gaps), gaps), 1)
        after = _f(states.reshape(-1, 1, CELLS)).expand(-1, 2, -1)
        before, over, looked = self.net.looks(
            Histories(after, _f(pairs), _f(np.stack((sizes, sizes), 1)), _f(pairs))
        )
        if self._seen > self._before.shape[1]:
            self._before = np.concatenate((self._before, np.empty_like(self._before)), 1)
        self._before[0, self._read : self._seen] = before[:, 1].numpy()
        self._over = self._over + over[:, 1].sum(0)
        self._looked = self._looked + looked[:, 1].sum(0)
        self._waiting = []

    def _take(self, time: float, size: float) -> None:
        gap = time - self._last
        a, mu = (self._table * self._state).sum(1), self._steady
        fade = np.exp(-DECAYS * gap)
        lost = -np.expm1(-DECAYS * gap) / DECAYS
        rate, whole = float(a @ fade), float(a @ lost) + mu * gap
        x = np.concatenate(((math.log(gap + 1e-5) / 4.0, size, math.log(rate + 1e-4) / 4.0,
                             math.log(mu) / 2.0, math.log(whole + 1e-3) / 2.0, rate / (rate + mu)),
                            self._mood))  # fmt: skip
        m, old = REACT, self._hidden
        given, kept = self._in @ x + self._in_bias, self._on @ old + self._on_bias
        reset, update = 1.0 / (1.0 + np.exp(-(given + kept)[: 2 * m].reshape(2, m)))
        fresh = np.tanh(given[2 * m :] + reset * kept[2 * m :])
        self._hidden = (1.0 - update) * fresh + update * old
        if not self.still:
            self._waiting.append((self._state.copy(), gap, size))
        self._state = self._state * fade[:, None]
        self._state += SIZES_IN_COLUMNS[round(size * 10.0)]
        self._last, self._seen = time, self._seen + 1

    def rates(self, times: FloatArray, magnitudes: FloatArray, edges: FloatArray) -> FloatArray:
        del edges  # always EDGES
        for i in range(self._seen, times.size):
            self._take(float(times[i]), float(magnitudes[i]) - 2.5)
            if not self.still and self._seen - self._read >= READ_EVERY:
                self._make_table()
        factor = np.exp(2.0 * np.tanh((self._turn @ self._hidden + self._turn_bias) / 2.0))
        a = (self._table * self._state).sum(1) * factor[:-1]
        return np.asarray(self._steady * factor[-1] + a @ IN_SLOT)


# ------------------------------------------------------------------------------- fitting weights
@dataclass(frozen=True)
class Settings:
    """How the weights are fitted to one catalogue. Chosen on catalogues of the training range."""

    step: float
    decay: float


TRIED = tuple(Settings(step, decay) for step in (3e-4, 1e-3, 3e-3) for decay in (0.0, 0.1))
COUNTS = (0, 2, 4, 7, 11, 16, 24)
"""Numbers of steps from which the last fifth of the training events chooses."""
PATIENCE = 2
"""Of these numbers, so many without a better score end the search."""
PIECES = 250
SINGLE = {125: Settings(3e-4, 0.0), 500: Settings(3e-4, 0.0), 2000: Settings(3e-3, 0.0)}
PRETRAINED_FIT = {500: Settings(3e-4, 0.0)}
"""By number of training events, the nearest counts (``experiments/_pretrained-network/settings``)."""


def _step(net: Net, h: Histories, stops: Sequence[int], by: torch.optim.Optimizer) -> None:
    answer = net(h, stops, pieces=PIECES)
    loss = -log_density(answer.amounts, answer.background, h.gaps).mean()
    loss = loss - 0.5 * log_density(answer.table_amounts, answer.table_background, h.gaps).mean()
    by.zero_grad()
    loss.backward()  # type: ignore[no-untyped-call]
    nn.utils.clip_grad_norm_(net.parameters(), 1.0)
    by.step()


def fit_weights(
    start: Net, times: FloatArray, bins: IntArray, settings: Settings
) -> tuple[Net, int]:
    """A copy of ``start`` fitted to one catalogue, and how many steps were taken.

    The number is the one of :data:`COUNTS` that gives the last fifth of the events the best score
    when the reader has seen only the others. Then it starts again with all of them.
    """
    n = times.size
    held = n - n // 5
    early, whole = (Histories.of(times[None, :k], bins[None, :k]) for k in (held, n))
    net = copy.deepcopy(start)
    by = torch.optim.AdamW(net.parameters(), lr=settings.step, weight_decay=settings.decay)
    scores = []
    for taken in range(COUNTS[-1] + 1):
        if taken in COUNTS:
            with torch.no_grad():
                answer = net(whole, halvings(held), pieces=PIECES)
                all_waits = log_density(answer.amounts, answer.background, whole.gaps)
                scores.append(float(all_waits[0, held - 1 :].mean()))
            if len(scores) - int(np.nanargmax(scores)) > PATIENCE:
                break
        if taken < COUNTS[-1]:
            _step(net, early, halvings(held)[:-1] or [held // 2], by)
    best = COUNTS[int(np.nanargmax(scores))]
    net = copy.deepcopy(start)
    by = torch.optim.AdamW(net.parameters(), lr=settings.step, weight_decay=settings.decay)
    for _ in range(best):
        _step(net, whole, halvings(n)[:-1] or [n // 2], by)
    return net, best


class Fitted:
    """Entrants (a) and (c): the weights are fitted to the one catalogue, then it reads."""

    def __init__(self, start: Net, settings: dict[int, Settings]) -> None:
        self.start, self.settings, self.steps = start, settings, 0
        self._reader: Reader | None = None

    def fit(self, times: FloatArray, magnitudes: FloatArray) -> None:
        near = min(self.settings, key=lambda n: abs(math.log(n / times.size)))
        bins = bins_of(magnitudes)
        net, self.steps = fit_weights(self.start, times, bins, self.settings[near])
        self._reader = Reader(net)
        self._reader.fit(times, magnitudes)

    def rates(self, times: FloatArray, magnitudes: FloatArray, edges: FloatArray) -> FloatArray:
        assert self._reader is not None
        return self._reader.rates(times, magnitudes, edges)


# --------------------------------------------------------------------------------- beforehand
BATCHES = ((32, 1024), (128, 256), (32, 1024), (128, 256), (32, 1024), (128, 256), (32, 1024),
           (8, 4096))  # fmt: skip
"""Catalogues and events of the steps, in turn."""
LARGEST_STEP = 3e-3


def drawn_batch(step: int) -> Histories:
    rows, events = BATCHES[step % len(BATCHES)]
    made = []
    for j in range(rows):
        rng = worlds.generator(worlds.TRAINING, None, events, step * 128 + j)
        made.append(worlds.simulate(rng, worlds.random_law(rng), 0, events))
    return Histories.of(np.stack([m.times for m in made]), np.stack([m.bins for m in made]))


def weights_hash(net: Net) -> str:
    whole = hashlib.sha256()
    for name, value in sorted(net.state_dict().items()):
        whole.update(name.encode() + value.numpy().tobytes())
    return whole.hexdigest()


def train(steps: int, work: Path, *, first: int = 0, last: int | None = None) -> Net:
    """So many steps, one batch of new laws each, with no clock. The state is kept every tenth.

    ``first`` and ``last`` run a part of it again, from the state kept at ``first``.
    """
    work.mkdir(parents=True, exist_ok=True)
    net = Net()
    by = torch.optim.AdamW(net.parameters(), lr=LARGEST_STEP, weight_decay=1e-4)
    if first:
        held = torch.load(work / f"state-{first}.pt", weights_only=True)
        net.load_state_dict(held["net"])
        by.load_state_dict(held["by"])
    for i in range(first, steps if last is None else last):
        size = min(1.0, (i + 1) / 100) * (0.5 * (1.0 + math.cos(math.pi * i / steps)) + 0.005)
        for group in by.param_groups:
            group["lr"] = LARGEST_STEP * size
        h = drawn_batch(i)
        events = h.gaps.shape[1]
        begin = 20.0 * 2.0 ** worlds.generator(worlds.TRAINING, None, 0, i).random()
        stops = [int(begin * 2**q) for q in range(9) if begin * 2**q < events - 30]
        answer = net(h, stops)
        loss = -log_density(answer.amounts, answer.background, h.gaps)[:, 20:].mean()
        alone = log_density(answer.table_amounts, answer.table_background, h.gaps)[:, 20:].mean()
        by.zero_grad()
        (loss - 0.5 * alone).backward()  # type: ignore[no-untyped-call]
        nn.utils.clip_grad_norm_(net.parameters(), 1.0)
        by.step()
        if (i + 1) % (steps // 10) == 0:
            if not (work / f"state-{i + 1}.pt").exists():
                torch.save({"net": net.state_dict(), "by": by.state_dict()},
                           work / f"state-{i + 1}.pt")  # fmt: skip
            print(f"{LABEL} {i + 1} {float(loss.detach()):.4f} {weights_hash(net)}", flush=True)  # noqa: T201
    return net


def save(net: Net, steps: int, file: Path) -> None:
    about = {"data": LABEL, "statement": STATEMENT, "steps": steps, "weights": weights_hash(net)}
    arrays = {name: value.numpy() for name, value in net.state_dict().items()}
    np.savez_compressed(file, about=np.array(json.dumps(about)), **arrays)


@cache
def pretrained(file: Path = WEIGHTS) -> Net:
    """The network with the weights learned beforehand. Do not change what this returns."""
    net = Net()
    with np.load(file) as held:
        net.load_state_dict({k: torch.from_numpy(held[k]) for k in held.files if k != "about"})
    return net


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("verb", choices=("train",))
    parser.add_argument("--steps", type=int, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--first", type=int, default=0)
    parser.add_argument("--last", type=int)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    torch.set_num_threads(2)
    net = train(args.steps, args.work, first=args.first, last=args.last)
    if args.out:
        save(net, args.steps, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
