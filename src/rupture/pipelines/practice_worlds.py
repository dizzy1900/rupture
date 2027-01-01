"""Practice worlds: made-up catalogues where a model is scored beside a known best. SYNTHETIC.

``experiments/_practice-worlds/plan.md`` declares every world, number and rule here (ADR-0111,
proposed). Nothing in this module reads a catalogue: the command scores only what it has drawn, and
it has no option for data. A number got by putting other rows through these functions means nothing.

A model is any object with two methods::

    fit(times, magnitudes)                 # days from 0, and sizes, of the training events
    rates(times, magnitudes, edges)        # events a day expected in each slot from now

Now is ``times[-1]``. Slot ``i`` runs from ``edges[i]`` to ``edges[i + 1]`` days from now, and the
answer, the mean rate over each slot, holds for as long as no new event comes. The program
integrates the rates, so a model cannot gain by a wrong integral, and it never hands over an event
that has not happened yet.

:func:`waits_in_slots` is the same score for a training loop, and :func:`more_catalogues` draws
catalogues to train on, from seeds that are never scored.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Protocol

import numpy as np
import numpy.typing as npt
from scipy.special import gammaln
from scipy.stats import t as student_t

from rupture.pipelines.sequence_worlds import recorded

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]

LABEL = "SYNTHETIC"
STATEMENT = (
    "Made-up catalogues. This says how a method behaves. It says nothing about real earthquakes "
    "or whether they can be predicted."
)

# Declared in the plan. Do not edit after the judged run.
SEED = 20270601
PRACTICE, TUNING, DEBUGGING, JUDGING, REFERENCE, MARKS = range(6)
BINS, SMALLEST, STEP = 50, 2.5, 0.1
BACKGROUND, BRANCHING, ALPHA, DELAY, POWER = 0.2, 0.7, 1.3, 0.01, 1.2
SIZES = (125, 250, 500, 1000, 2000, 4000, 8000)
"""Numbers of training events."""
TEST_EVENTS = 500
SLOTS_A_DECADE = 20
EDGES: FloatArray = np.asarray(np.logspace(-5.0, 3.0, 8 * SLOTS_A_DECADE + 1), np.float64)
EDGES[0] = 0.0
EDGES.setflags(write=False)
WIDTHS: FloatArray = np.diff(EDGES)

ABOVE: FloatArray = STEP * np.arange(BINS, dtype=np.float64)
SHARES: FloatArray = np.exp(-math.log(10.0) * ABOVE)
SHARES /= SHARES.sum()
# ``(u + c)**-p`` is a sum of exponentials in ``u`` on one grid of rates, whatever ``c`` and ``p``:
# the trapezoid rule on Gamma's integral. One sweep over the events then serves every kernel.
MODE_STEP = 0.5
MODES: FloatArray = np.exp(np.arange(math.log(1e-9), math.log(3e5), MODE_STEP))
IN_SLOT: FloatArray = (
    np.exp(-np.outer(MODES, EDGES[:-1])) * -np.expm1(-np.outer(MODES, WIDTHS))
) / np.outer(MODES, WIDTHS)


class Model(Protocol):
    """What the program asks of an entrant."""

    def fit(self, times: FloatArray, magnitudes: FloatArray) -> None: ...

    def rates(self, times: FloatArray, magnitudes: FloatArray, edges: FloatArray) -> FloatArray: ...


# ----------------------------------------------------------------------------------- the worlds
@dataclass(frozen=True)
class World:
    """One made-up law. ``delays`` is ``c`` in days for each magnitude bin."""

    name: str
    says: str
    delays: FloatArray = field(default_factory=lambda: np.full(BINS, DELAY))
    factors: tuple[float, ...] = (1.0,)
    chances: tuple[float, ...] = (1.0,)
    curve: float | None = None
    """Events below ``M - curve - 0.75 log10(days)`` after a recorded ``M`` are missed."""


WORLDS: dict[str, World] = {
    w.name: w
    for w in (
        World("nothing", "ETAS is exactly right: there is nothing more to find"),
        World(
            "clock",
            "aftershocks of large events come more slowly than those of small ones",
            delays=np.minimum(1e-3 * 10.0 ** (1.5 * ABOVE), 1.0),
        ),
        World(
            "hidden",
            "some events have seven times as many aftershocks as others, and nobody is told which",
            factors=(2.8, 0.4),
            chances=(0.25, 0.75),
        ),
        World("missing", "ETAS is right, but small events just after large ones go unrecorded",
              curve=3.5),
    )
}  # fmt: skip


@dataclass(frozen=True)
class Catalogue:
    """One drawn catalogue. What lies past ``bins`` is never given to a model."""

    world: World
    training: int
    times: FloatArray
    bins: IntArray
    factor: FloatArray
    everything: tuple[FloatArray, IntArray]
    """Times and bins of every event up to the last one recorded, the missed ones included."""
    children: tuple[int, int]
    """Direct aftershocks made over the whole draw, and the events that could make them."""

    @property
    def magnitudes(self) -> FloatArray:
        return np.asarray(SMALLEST + STEP * self.bins, dtype=np.float64)


def productivity(branching: float, alpha: float) -> FloatArray:
    """Mean number of direct aftershocks for each magnitude bin, ``branching`` over all events."""
    size = np.exp(alpha * ABOVE)
    return np.asarray(branching * size / (SHARES @ size), dtype=np.float64)


def omori(delay: float, power: float) -> FloatArray:
    """The density ``((p-1)/c)(1 + u/c)**-p`` as amounts of ``exp(-MODES * u)``."""
    log = power * np.log(MODES) - MODES * delay - gammaln(power) + (power - 1.0) * math.log(delay)
    return np.asarray(MODE_STEP * (power - 1.0) * np.exp(log), dtype=np.float64)


def generator(purpose: int, world: str, training: int, index: int) -> np.random.Generator:
    return np.random.default_rng([SEED, purpose, list(WORLDS).index(world), training, index])


def draw(rng: np.random.Generator, name: str, training: int, test: int = TEST_EVENTS) -> Catalogue:
    """The first ``training + test`` recorded events of a world that begins empty on day 0."""
    world, wanted = WORLDS[name], training + test
    # Five times the days that many events take on average: the count never fell short in a trial.
    days = 5.0 * wanted * (1.0 - BRANCHING) / BACKGROUND + 2000.0
    mean = productivity(BRANCHING, ALPHA)
    t = rng.random(rng.poisson(BACKGROUND * days)) * days
    rows, born, parents = [], 0, 0
    while t.size:
        k = rng.choice(BINS, size=t.size, p=SHARES).astype(np.int64)
        f = rng.choice(world.factors, size=t.size, p=world.chances)
        rows.append((t, k, f))
        source = np.repeat(np.arange(t.size), rng.poisson(f * mean[k]))
        parents, born = parents + t.size, born + source.size
        share = 1.0 - rng.random(source.size)
        t = t[source] + world.delays[k[source]] * np.expm1(-np.log(share) / (POWER - 1.0))
        t = t[t < days]
    t, k, f = (np.concatenate(column) for column in zip(*rows, strict=True))
    order = np.argsort(t, kind="stable")[: 2 * wanted if world.curve else wanted]
    t, k, f = t[order], k[order].astype(np.int64), f[order]
    kept = np.flatnonzero(recorded(t, k, world.curve) if world.curve else np.ones(t.size, bool))
    if kept.size < wanted:
        msg = f"{name}: only {kept.size} of {wanted} events came"
        raise RuntimeError(msg)
    kept = kept[:wanted]
    upto = int(kept[-1]) + 1
    return Catalogue(
        world=world, training=training, times=t[kept], bins=k[kept], factor=f[kept],
        everything=(t[:upto], k[:upto]), children=(born, parents),
    )  # fmt: skip


def more_catalogues(
    world: str, training: int, index: int, test: int = TEST_EVENTS
) -> tuple[FloatArray, FloatArray]:
    """Times and magnitudes of another catalogue of a world, to train on. None is ever scored."""
    if index < 0:
        msg = "index counts from 0"
        raise ValueError(msg)
    made = draw(generator(TUNING, world, training, 1000 + index), world, training, test)
    return made.times, made.magnitudes


# ------------------------------------------------------------------------------------ the score
def waits_in_slots(waits: npt.ArrayLike) -> tuple[FloatArray, IntArray]:
    """Days each wait spent in each slot, one row a wait, and the number of the slot it ended in.

    With ``r`` a model's rates, one row a wait, the score of each is
    ``log(r[i, slot[i]]) - (r[i] * spent[i]).sum()``.
    """
    w = np.atleast_1d(np.asarray(waits, dtype=np.float64))
    if w.size and not (w.min() >= 0.0 and w.max() < EDGES[-1]):
        msg = "a wait must lie between 0 and 1000 days"
        raise ValueError(msg)
    spent = np.clip(w[:, None] - EDGES[:-1], 0.0, WIDTHS)
    return spent, np.searchsorted(EDGES, w, side="right").astype(np.int64) - 1


class ModelError(RuntimeError):
    """A model gave no usable answer. The message says what was wrong, for its author."""


def _checked(answer: object, event: int) -> FloatArray:
    if np.iscomplexobj(np.asarray(answer)):
        msg = "rates() gave complex numbers"
        raise ModelError(msg)
    rates = np.asarray(answer, dtype=np.float64)
    if rates.shape != WIDTHS.shape:
        msg = f"rates() must return {WIDTHS.size} numbers, one a slot; it returned {rates.shape}"
        raise ModelError(msg)
    if not (rates.min() >= 0.0 and rates.max() < 1e15):
        msg = f"rates() gave a negative, endless or nan rate before test event {event + 1}"
        raise ModelError(msg)
    return rates


def _score(model: Model, catalogue: Catalogue) -> FloatArray:
    """The log density a fitted model gave to each test event's wait, in nats."""
    n = catalogue.training
    times, sizes = catalogue.times, catalogue.magnitudes
    spent, slot = waits_in_slots(np.diff(times[n - 1 :]))
    out = np.empty(slot.size)
    for i in range(slot.size):
        past = n + i
        rates = _checked(model.rates(times[:past].copy(), sizes[:past].copy(), EDGES.copy()), i)
        there = float(rates[slot[i]])
        if there <= 0.0:
            msg = (
                f"rates() was 0 where test event {i + 1} came: a score of minus infinity. "
                "Keep every rate above 0, for instance by adding a small constant"
            )
            raise ModelError(msg)
        out[i] = math.log(there) - float(rates @ spent[i])
    return out


def fit_and_score(make: Callable[[], Model], catalogue: Catalogue) -> FloatArray:
    """Makes a model, fits it on the training events of a catalogue and scores it on the rest."""
    n = catalogue.training
    try:
        model = make()
        model.fit(catalogue.times[:n].copy(), catalogue.magnitudes[:n].copy())
        return _score(model, catalogue)
    except ModelError:
        raise
    except (Exception, SystemExit) as error:
        msg = f"{type(error).__name__}: {error}"
        raise ModelError(msg) from error


REFUSED_ABOVE, REFUSED_P = 0.003, 1e-3


def refused(over_the_ceiling: FloatArray) -> bool:
    """Whether a model's means above the ceiling, one a catalogue, can only be a leak or a fault."""
    x = np.asarray(over_the_ceiling, dtype=np.float64)
    if x.size < 2 or x.mean() <= REFUSED_ABOVE:
        return False
    error = float(x.std(ddof=1)) / math.sqrt(x.size)
    return error == 0.0 or float(student_t.sf(x.mean() / error, x.size - 1)) < REFUSED_P


def smallest_refused(over_the_ceiling: FloatArray) -> float:
    """How far above the ceiling a mean would have had to be, at this scatter, to be refused."""
    x = np.asarray(over_the_ceiling, dtype=np.float64)
    error = float(x.std(ddof=1)) / math.sqrt(x.size)
    return max(REFUSED_ABOVE, float(student_t.isf(REFUSED_P, x.size - 1)) * error)


# --------------------------------------------------------------------- laws that decay from events
class Decaying:
    """``rate = background + sum over events of jump[bin] * exp(-MODES * age)``.

    Every law here is one of these: ETAS, *clock*, and the network's. ``factor`` multiplies each
    event's jump, for the forecaster who is told the hidden factors.
    """

    def __init__(
        self, background: float, jumps: FloatArray, factor: FloatArray | None = None
    ) -> None:
        self.background, self.jumps, self.factor = background, jumps, factor
        self._seen, self._last = 0, 0.0
        self._state = np.zeros(MODES.size)

    def fit(self, times: FloatArray, magnitudes: FloatArray) -> None:
        """Nothing to fit: the law is given."""

    def advance(self, times: FloatArray, magnitudes: FloatArray) -> FloatArray:
        """The state just after the last event. Only events since the last call cost anything."""
        if self._seen > times.size or (self._seen and times[self._seen - 1] != self._last):
            self._seen, self._last, self._state = 0, 0.0, np.zeros(MODES.size)
        for i in range(self._seen, times.size):
            self._state = self._state * np.exp(-MODES * (times[i] - self._last))
            self._state += self.jumps[bins_of(magnitudes[i])] * (
                1.0 if self.factor is None else self.factor[i]
            )
            self._last = float(times[i])
        self._seen = times.size
        return self._state

    def rates(self, times: FloatArray, magnitudes: FloatArray, edges: FloatArray) -> FloatArray:
        del edges  # always EDGES
        return np.asarray(self.background + self.advance(times, magnitudes) @ IN_SLOT)


def bins_of(magnitudes: npt.ArrayLike) -> IntArray:
    return np.rint((np.asarray(magnitudes) - SMALLEST) / STEP).astype(np.int64)


def etas_jumps(branching: float, alpha: float, delay: float, power: float) -> FloatArray:
    return np.outer(productivity(branching, alpha), omori(delay, power))


def true_jumps(world: World) -> FloatArray:
    kernels = np.stack([omori(c, POWER) for c in world.delays.tolist()])
    return np.asarray(productivity(BRANCHING, ALPHA)[:, None] * kernels)


def sweep(
    times: FloatArray, jumps: FloatArray, before: float = 0.0
) -> tuple[FloatArray, FloatArray]:
    """Triggered rate just before each event, and its integral since the one before.

    ``jumps`` has one row an event. ``before`` is when the process began.
    """
    gap = np.diff(times, prepend=before)
    fade, state = np.exp(-np.outer(gap, MODES)), np.zeros(MODES.size)
    rate, whole = np.empty(times.size), np.empty(times.size)
    for i in range(times.size):
        whole[i] = state @ ((1.0 - fade[i]) / MODES)
        state = state * fade[i]
        rate[i] = state.sum()
        state = state + jumps[i]
    return rate, whole


def exact_score(background: float, catalogue: Catalogue, jumps: FloatArray) -> FloatArray:
    """The log density of each test wait with no slots, for a law known event by event."""
    rate, whole = sweep(catalogue.times, jumps)
    gap = np.diff(catalogue.times, prepend=0.0)
    return np.asarray((np.log(background + rate) - background * gap - whole)[catalogue.training :])


# --------------------------------------------------------------------------------- the ceilings
def ceiling(catalogue: Catalogue) -> FloatArray:
    """What the true law scores when it is told all there is: nobody does better on average."""
    world = catalogue.world
    if world.curve is not None:
        return told_what_was_missed(catalogue)[0]
    law = Decaying(
        BACKGROUND, true_jumps(world), catalogue.factor if len(world.factors) > 1 else None
    )
    return _score(law, catalogue)


def told_what_was_missed(catalogue: Catalogue) -> tuple[FloatArray, FloatArray]:
    """In *missing*: the score of the rate of recorded events given every event, and its integrals.

    That rate is the true one times the chance of a magnitude at or above the level of the moment,
    which falls in steps as each recorded event's curve comes down.
    """
    curve = catalogue.world.curve
    if curve is None:
        msg = "nothing is missed in this world"
        raise ValueError(msg)
    times, bins = catalogue.everything
    known = set(catalogue.times.tolist())
    jumps, state = true_jumps(catalogue.world), np.zeros(MODES.size)
    above = np.append(np.cumsum(SHARES[::-1])[::-1], 0.0)
    # After ``falls[k, j]`` days an event of bin k asks for no more than bin j.
    falls = 10.0 ** ((ABOVE[:, None] - curve - ABOVE[None, :]) / 0.75)
    falls[np.tril_indices(BINS)[1], np.tril_indices(BINS)[0]] = 0.0
    active: list[tuple[float, int]] = []
    log, whole, integral, last = [], [], 0.0, 0.0

    def level(at: float) -> int:
        return max((int(np.argmax(falls[k] <= at - t)) for t, k in active), default=0)

    for t, k in zip(times.tolist(), bins.tolist(), strict=True):
        active = [a for a in active if a[0] + falls[a[1], 0] > last]
        gap = t - last
        cuts = [a + d - last for a, b in active for d in falls[b, : b + 1].tolist()]
        edges = np.array([0.0, *sorted(c for c in cuts if 0.0 < c < gap), gap])
        parts = np.array(
            [above[level(last + m)] for m in (0.5 * (edges[1:] + edges[:-1])).tolist()]
        )
        fade = np.exp(-np.outer(MODES, edges))
        rate_between = (state / MODES) @ (fade[:, :-1] - fade[:, 1:])
        integral += float(parts @ (BACKGROUND * np.diff(edges) + rate_between))
        state = state * fade[:, -1]
        if t in known:
            log.append(math.log((BACKGROUND + state.sum()) * above[level(t)]))
            whole.append(integral)
            integral = 0.0
            active.append((t, k))
        state = state + jumps[k]
        last = t
    n = catalogue.training
    return np.array(log)[n:] - np.array(whole)[n:], np.array(whole)[n:]


def filtered(catalogue: Catalogue) -> FloatArray:
    """In *hidden*: what a forecaster who knows the law, and not the factors, can at least score.

    Each event's odds of the larger factor are updated by every later wait, as if they did not
    depend on the other events' odds. They do, a little, so a better filter may exist.
    """
    high, low = catalogue.world.factors
    times, n = catalogue.times, catalogue.times.size
    mean = productivity(BRANCHING, ALPHA)[catalogue.bins]
    odds = np.full(n, catalogue.world.chances[0])
    out = np.empty(n)
    out[0] = math.log(BACKGROUND) - BACKGROUND * times[0]
    for i in range(1, n):
        since = 1.0 + (times[i] - times[:i]) / DELAY
        left = since ** (1.0 - POWER)
        before = (1.0 + (times[i - 1] - times[:i]) / DELAY) ** (1.0 - POWER)
        part, expected = mean[:i] * (POWER - 1.0) / DELAY * left / since, mean[:i] * (before - left)
        quiet = np.exp(-(high - low) * expected)
        kept = 1.0 + odds[:i] * (quiet - 1.0)
        odds[:i] *= quiet / kept
        rate = BACKGROUND + float(part @ (low + (high - low) * odds[:i]))
        out[i] = (
            math.log(rate) - BACKGROUND * (times[i] - times[i - 1]) - low * float(expected.sum())
            + float(np.log(kept).sum())
        )  # fmt: skip
        odds[:i] *= 1.0 + (high - low) * (1.0 - odds[:i]) * part / rate
    return out[catalogue.training :]


# What a model's author needs. The rest serves the command and the experiment.
__all__ = [
    "EDGES",
    "LABEL",
    "STATEMENT",
    "WORLDS",
    "Model",
    "more_catalogues",
    "waits_in_slots",
]
