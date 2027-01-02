"""One plain model told beforehand, with four parts that can each be switched off. SYNTHETIC.

``experiments/_told-beforehand/plan.md`` section 2 declares it (ADR-0117, proposed). The rate of
recorded events, given the recorded events before::

    rate(t) = q(t) * [ mu + sum_j f_j k(m_j) g(t - t_j; c 10**(s (m_j - 2.5)), p) ]

That is ETAS with four additions. **A**: each event has a factor ``f_j`` of its own on its
aftershocks, a gamma number of mean 1 that every later wait updates. **B**: delays grow with size
(``s``, the sixth number of ``form-prior``). **C**: ``q(t)`` is the share of events large enough to
be recorded, those at or above ``M - G - 0.75 log10(days)`` after a recorded ``M``. **D**: a second
copy of the model whose six numbers come from one very wide law, with 5 % of the belief beforehand;
its share after the training events is the warning.

With all four off it is :class:`rupture.pipelines.etas_prior.EtasPrior`, by the same arithmetic.
Every entrant here has the two methods of :class:`rupture.pipelines.practice_worlds.Model`. No
earthquake catalogue is read.
"""

from __future__ import annotations

import copy
import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from rupture.pipelines import etas_prior
from rupture.pipelines.etas_prior import (
    COARSE,
    DRAWS,
    ENOUGH,
    HIGHEST,
    LOWEST,
    REFIT_BELOW,
    UNTIL_EDGE,
    WIDE,
    Mixture,
    Posterior,
    Prior,
    Sums,
    Told,
    climb,
    even_numbers,
    first_guess,
    improved,
    kernels,
    law_of,
    log_sum,
    nearest,
    softened,
    thinned,
    worth,
)
from rupture.pipelines.practice_worlds import (
    ABOVE,
    BINS,
    EDGES,
    SHARES,
    WIDTHS,
    Decaying,
    FloatArray,
    IntArray,
    bins_of,
)

# Declared in the plan. Do not edit after the freeze.
SCATTER: FloatArray = np.array([0.42, 0.66, 0.90, 1.14, 1.38])
"""Part A: the standard deviations of the logarithm of a factor, as in the fifth model."""
SHAPES: FloatArray = 1.0 / np.expm1(SCATTER**2)
"""The gamma numbers of mean 1 with the same variances."""
NO_SCATTER = 0.5
GAPS: FloatArray = 3.05 + 0.1 * np.arange(15, dtype=np.float64)
"""Part C: the values of ``G``, the middles of fifteen equal parts of 3 to 4.5."""
NOTHING_MISSED = 0.5
DOUBT = 0.05
"""Part D: the share of belief beforehand kept for the wide law."""
DECAY, STEP = 0.75, 0.1
BELOW: FloatArray = np.append(np.cumsum(SHARES[::-1])[::-1], 0.0)
"""The share of events at or above each magnitude bin; none at or above bin 50."""
THRESHOLDS = Path(__file__).with_name("told_thresholds.json")
LOG10 = math.log(10.0)
GONE = -1e300


@dataclass(frozen=True)
class Settings:
    """What section 2 of the plan leaves to be settled before the freeze, and nothing else."""

    draws: int = 12
    """Draws of the law kept where A is on: 12, 16, 24 or 32."""
    window: int = 32
    """Events whose factor is still followed: 32, 64, 128, or 0 for all. When there are more, the
    one whose factor matters least for what is still to come keeps its last mean."""
    gaps: int = 1
    """Values of ``G`` followed at once: 1, 2, or 0 for all that are still possible."""
    renew: float = 1.0 / 3.0
    """The draws are made anew when their worth falls under this share of what it was at the last
    fit: 1/4, 1/3 or 1/2. (The plan says "of their number". With a part on, draws made without
    it are worth less than their number from the start, and that rule would never stop.)"""
    exact: int = 4
    """Parents treated exactly within one forecast: 4, 8, 16, or 0 for all."""


DEAREST = Settings(draws=32, window=0, gaps=0, renew=0.5, exact=0)
CHOSEN = Settings()


# ------------------------------------------------------------------------------- the wide law
def wide_law(numbers: int, strength: float = 1.0) -> Mixture:
    """One Gaussian: the middle and a quarter of the width of the box that is searched.

    For ``s`` the centre is 0, no growth. ``strength`` multiplies the standard deviations.
    """
    centre = 0.5 * (LOWEST + HIGHEST)
    centre[5] = 0.0
    spread = (strength * 0.25 * (HIGHEST - LOWEST)) ** 2
    return Mixture(np.ones(1), centre[None, :numbers], np.diag(spread[:numbers])[None])


def wide_prior(numbers: int, strength: float = 1.0) -> Prior:
    """The wide law, and 64 points of it spread evenly, where the search for a posterior begins."""
    law = wide_law(numbers, strength)
    return Prior(law, law.draw(even_numbers(numbers + 2)[0, :64]))


def evidence(sums: Sums, prior: Prior, keep: int = DRAWS) -> tuple[Posterior, float]:
    """:func:`etas_prior.posterior` for sums already made, and the log of the mean likelihood.

    The same steps in the same order, so that with the plain sums it gives the same draws.
    """
    mixture = prior.mixture
    starts = np.concatenate((prior.points, mixture.means))
    log = sums.log_likelihood(starts) + mixture.log_density(starts)
    tops: list[tuple[FloatArray, float, FloatArray, FloatArray]] = []
    for start in starts[np.argsort(-log)[:3]]:
        new = climb(sums, start, mixture)
        bent = new[3] + mixture.slopes(new[0])[2]
        if all(float((new[0] - t[0]) @ bent @ (new[0] - t[0])) > 0.25 for t in tops):
            tops.append(new)
    tried = first_guess(tops, mixture)
    best, best_x, best_log = -1.0, starts, log
    for uniform in even_numbers(starts.shape[1] + 2):
        x = tried.draw(uniform)
        log = sums.log_likelihood(x) + mixture.log_density(x) - tried.log_density(x)
        log = np.where(np.isfinite(log), log, GONE)
        if worth(log) > best:
            best, best_x, best_log = worth(log), x, log
        if best > ENOUGH:
            break
        log = softened(log, 12.0 * x.shape[1])
        tried = improved(tried, x, np.exp(log - log_sum(log)))
    chosen, log_weight = thinned(best_log, keep)
    x = best_x[chosen]
    background, jumps = kernels(x)
    full = jumps.astype(np.float64)
    state = (full[:, sums.bins] * sums.state).sum(axis=1)
    top = max(tops, key=lambda t: t[1])[0]
    mean = float(log_sum(best_log)) - math.log(best_log.size)
    return Posterior(top, x, log_weight, background, full, state, best), mean


# ------------------------------------------------------------------------- part C, the levels
Cut = tuple[FloatArray, IntArray]
"""Within one stretch of time: where the level changes, in days from its start (the ends
included), and between those the raw level, in bins: a ``G`` of ``GAPS[i]`` asks for ``raw - i``."""


class Levels:
    """Which sizes are recorded, as the told range has it, for every ``G`` of the grid at once.

    After a recorded event of bin ``k`` at ``t0`` an event at ``t`` is recorded if its bin reaches
    ``ceil(k - 10 G - 7.5 log10(t - t0))``, at most ``k``. With ``G = 3.05 + 0.1 i`` that is
    ``ceil(u) - i`` with ``u = k - 30.5 - 7.5 log10(t - t0)``: the steps fall at the same moments
    for every ``i``. The cap ``k`` is put on ``ceil(u)``, which is the rule for ``i = 0`` and for
    the others differs from it only in the first seven seconds after an event.
    """

    def __init__(self) -> None:
        self.active: list[tuple[float, float, int]] = []
        """Until when an event can still raise a level, its time and its bin."""

    def add(self, time: float, size: int) -> None:
        lasts = 10.0 ** ((size - 30.5) / 7.5)
        if time + lasts > time:
            self.active.append((time + lasts, time, size))

    def cut(self, start: float, length: float) -> Cut | None:
        """The steps from ``start`` on, over ``length`` days. None if no level is raised there."""
        self.active = [a for a in self.active if a[0] > start]
        if not self.active:
            return None
        marks = [0.0, length]
        for until, t0, size in self.active:
            first = size - 30.5 - 7.5 * math.log10(max(start - t0, 1e-300))
            for z in range(min(max(math.ceil(first) - 1, 0), size), -1, -1):
                at = t0 + 10.0 ** ((size - 30.5 - z) / 7.5) - start
                if at >= length:
                    break
                if at > 0.0:
                    marks.append(at)
            del until
        tau = np.unique(np.array(marks))
        middle = start + 0.5 * (tau[1:] + tau[:-1])
        raw = np.zeros(middle.size, dtype=np.int64)
        for _, t0, size in self.active:
            u = size - 30.5 - 7.5 * np.log10(np.maximum(middle - t0, 1e-300))
            raw = np.maximum(raw, np.minimum(np.ceil(u - 1e-9), size).astype(np.int64))
        return tau, raw


def shares(raw: IntArray, which: IntArray) -> tuple[FloatArray, IntArray]:
    """For each row, whose ``G`` is ``GAPS[which]`` or none where that is -1: the share of events
    recorded in each stretch of a cut, and the level in the last one."""
    level = np.where(which[:, None] >= 0, np.clip(raw[None, :] - which[:, None], 0, BINS), 0)
    return np.asarray(BELOW[level]), level[:, -1]


@dataclass
class Waits:
    """The cut of every wait of a catalogue so far."""

    cuts: list[Cut | None] = field(default_factory=list)
    levels: Levels = field(default_factory=Levels)
    last: float = 0.0

    def follow(self, time: float, size: int) -> Cut | None:
        """The cut of the wait that ends with this event; the event then raises levels itself."""
        cut = self.levels.cut(self.last, time - self.last)
        self.cuts.append(cut)
        self.levels.add(time, size)
        self.last = time
        return cut


@dataclass(frozen=True)
class Thinning:
    """For every ``G`` of the grid, what missing events take from the likelihood of a catalogue."""

    events: FloatArray
    """0, or GONE if an event came that this ``G`` says could not have been recorded. The recorded
    share itself does not enter: an event's size is part of what was seen, and the share in its
    rate cancels against the chance of that size among the sizes that are recorded."""
    whole: FloatArray
    """What is taken from :attr:`Sums.whole`."""
    days: FloatArray

    def of(self, sums: Sums, which: int) -> Sums:
        """The sums of a likelihood whose rate is multiplied by the recorded share."""
        out = copy.copy(sums)
        out.whole, out.days = sums.whole - self.whole[which], sums.days - float(self.days[which])
        return out


def thinning(sums: Sums, bins: IntArray, waits: Waits) -> Thinning:
    """Only the integrals change: each stretch with a level above the smallest bin counts for its
    share. What the events themselves add is the same for every law."""
    place = np.zeros(BINS, dtype=np.int64)
    place[sums.bins] = np.arange(sums.bins.size)
    rows = sums.rows.reshape(bins.size, sums.bins.size, COARSE.size)
    which = np.arange(GAPS.size)[:, None]
    events, days = np.zeros(GAPS.size), np.zeros(GAPS.size)
    whole = np.zeros((GAPS.size, sums.bins.size, COARSE.size))
    for i, cut in enumerate(waits.cuts):
        if cut is None or i == 0:
            continue
        level = np.clip(cut[1][None, :] - which, 0, BINS)
        events = np.where(bins[i] >= level[:, -1], events, GONE)
        lost = 1.0 - BELOW[level]
        if not lost.any():
            continue
        state = rows[i - 1].astype(np.float64)
        state[place[bins[i - 1]]] += 1.0
        fade = np.exp(-np.outer(cut[0], COARSE))
        whole += state * ((lost @ (fade[:-1] - fade[1:])) / COARSE)[:, None, :]
        days += lost @ np.diff(cut[0])
    return Thinning(events, whole, days)


# --------------------------------------------------------------------------- the laws followed
COARSER = 4
"""The exact part of a forecast is worked out at every fourth edge and drawn between them."""
BETWEEN: FloatArray = np.arange(COARSER) / COARSER


def _cubic() -> FloatArray:
    """Catmull and Rom's weights of four neighbours, for each place between the middle two."""
    f = BETWEEN
    return 0.5 * np.array(
        [-(f**3) + 2 * f**2 - f, 3 * f**3 - 5 * f**2 + 2, -3 * f**3 + 4 * f**2 + f, f**3 - f**2]
    )


CUBIC: FloatArray = _cubic()


def between(few: FloatArray) -> FloatArray:
    """An integral that only rises, given at every fourth edge, at every edge.

    Up to the first of them in proportion to the time. After it a smooth curve is laid through
    the logarithms, four of them at a time, and whatever would fall is held level, so that no
    rate that comes of it is negative.
    """
    logs = np.log(np.maximum(few[..., 1:], 1e-300))
    # Beyond each end, the point a parabola through the last three would give.
    first = 3 * logs[..., :1] - 3 * logs[..., 1:2] + logs[..., 2:3]
    last = 3 * logs[..., -1:] - 3 * logs[..., -2:-1] + logs[..., -3:-2]
    padded = np.concatenate((first, logs, last), axis=-1)
    fours = np.lib.stride_tricks.sliding_window_view(padded, 4, axis=-1)
    rise = fours.reshape(-1, 4) @ CUBIC
    out = np.empty((*few.shape[:-1], EDGES.size))
    out[..., :COARSER] = few[..., 1:2] * (EDGES[:COARSER] / EDGES[COARSER])
    out[..., COARSER:-1] = np.exp(rise.reshape(*few.shape[:-1], -1))
    out[..., -1] = few[..., -1]
    return np.asarray(np.maximum.accumulate(out, axis=-1))


class Branch:
    """Draws of the law, each under one ``G`` or none, followed event by event.

    One row a draw and ``G``. ``log[0]`` is the log-likelihood of each row with every factor 1,
    ``log[1:]`` that with the factors scattering by each of :data:`SHAPES`. ``window`` events have a
    factor that is still followed; the others keep their last mean.
    """

    def __init__(
        self, x: FloatArray, which: IntArray, *, scatter: bool, settings: Settings
    ) -> None:
        self.which, self.settings = which, settings
        self.thin = bool((which >= 0).any())
        mu, jumps = kernels(x)
        self.mu, self.jumps = np.asarray(mu, dtype=np.float64), jumps.astype(np.float64)
        full = np.clip(np.pad(x, ((0, 0), (0, 6 - x.shape[1]))), -WIDE, WIDE)
        self.less = np.exp(full[:, 4])
        size = full[:, 1:2] + full[:, 2:3] * ABOVE
        self.amounts = np.exp(size - np.log(np.exp(full[:, 2:3] * ABOVE) @ SHARES)[:, None])
        self.delays = np.exp(np.minimum(full[:, 3:4] + LOG10 * full[:, 5:6] * ABOVE, LOG10))
        rows = x.shape[0]
        self.shapes = SHAPES if scatter else SHAPES[:0]
        self.left = np.zeros((rows, COARSE.size))
        self.more = np.zeros((self.shapes.size, rows, COARSE.size))
        """What the factors of events no longer followed add to ``left``, for each scatter."""
        self.log = np.zeros((1 + self.shapes.size, rows))
        self.last = 0.0
        self.spent = np.zeros(rows)
        """The integral of the rate with every factor 1 over the last wait."""
        self.when = np.zeros(0)
        self.sizes = np.zeros(0, dtype=np.int64)
        self.amount, self.delay = np.zeros((rows, 0)), np.zeros((rows, 0))
        self.kept = np.zeros((rows, 0))
        """The share of each followed event's aftershocks still to come at the last event."""
        self.a = np.zeros((self.shapes.size, rows, 0))
        self.b = np.zeros((self.shapes.size, rows, 0))

    def step(self, time: float, size: int, cut: Cut | None) -> None:
        """One more recorded event."""
        gap = time - self.last
        fade = np.exp(-COARSE * gap)
        left = self.left * fade
        seen: FloatArray | None = None
        by_mode: FloatArray | None = None
        days: float | FloatArray = gap
        here: float | FloatArray = 0.0
        if self.thin and cut is not None:
            seen, level = shares(cut[1], self.which)
            # The size is part of what was seen, so the recorded share cancels at the event.
            here = np.where(size >= level, 0.0, GONE)
            if seen.min() < 1.0:
                between = np.exp(-np.outer(cut[0], COARSE))
                by_mode = seen @ ((between[:-1] - between[1:]) / COARSE)
                days = seen @ np.diff(cut[0])
            else:
                seen = None
        if by_mode is None:
            whole = (self.left - left) @ (1.0 / COARSE)
        else:
            whole = (self.left * by_mode).sum(axis=1)
        rate = self.mu + left.sum(axis=1)
        base = self.mu * days + whole
        self.log[0] += np.log(rate) - base + here
        self.spent = np.asarray(base)
        if self.shapes.size:
            split = None if seen is None or cut is None else (cut[0], seen)
            self.log[1:] += self._factors(time, rate, fade, by_mode, split) - base + here
            self._new(time, size)
        self.left = left + self.jumps[:, size]
        self.last = time

    def _factors(
        self, time: float, rate: FloatArray, fade: FloatArray, by_mode: FloatArray | None,
        split: tuple[FloatArray, FloatArray] | None,
    ) -> FloatArray:  # fmt: skip
        """Part A over one wait: nothing came, which lowers each factor; then one event came.

        Gives what is to be added to the log-likelihoods beside the part that has no factors.
        """
        if by_mode is None:
            quiet = (self.more * (1.0 - fade)) @ (1.0 / COARSE)
        else:
            quiet = (self.more * by_mode).sum(axis=2)
        self.more = self.more * fade
        other = rate + self.more.sum(axis=2)
        if self.when.size:
            y = np.log1p((time - self.when) / self.delay)
            kept = np.exp(-self.less[:, None] * y)
            density = self.amount * (self.less[:, None] / self.delay) * kept * np.exp(-y)
            if split is None:
                due = self.amount * (self.kept - kept)
            else:
                tau, seen = split
                at = (self.last + tau[1:-1, None, None]) - self.when
                inner = np.exp(-self.less[:, None] * np.log1p(at / self.delay))
                ends = np.concatenate((self.kept[None], inner, kept[None]))
                due = self.amount * np.einsum("rp,prj->rj", seen, ends[:-1] - ends[1:])
            quiet = quiet + (self.a * np.log(1.0 + due / self.b)).sum(axis=2) - due.sum(axis=1)
            self.b = self.b + due
            from_each = (self.a / self.b) * density
            other = other + from_each.sum(axis=2) - density.sum(axis=1)
            other = np.maximum(other, 1e-3 * self.mu)
            self.a = self.a + from_each / other[:, :, None]
            self.kept = kept
        return np.asarray(np.log(np.maximum(other, 1e-3 * self.mu)) - quiet)

    def _new(self, time: float, size: int) -> None:
        """The event becomes a parent with a factor of its own, in the place of another if the
        window is full: the one whose factor matters least for what is still to come."""
        rows, window = self.mu.size, self.settings.window
        if window and self.when.size >= window:
            matters = (self.amount * self.kept / self.b.min(axis=0)).max(axis=0)
            gone = int(np.argmin(matters))
            mean = self.a[:, :, gone] / self.b[:, :, gone] - 1.0
            faded = self.jumps[:, self.sizes[gone]] * np.exp(-COARSE * (time - self.when[gone]))
            self.more = self.more + mean[:, :, None] * faded
            self.when[gone], self.sizes[gone] = time, size
            self.amount[:, gone], self.delay[:, gone] = self.amounts[:, size], self.delays[:, size]
            self.kept[:, gone] = 1.0
            self.a[:, :, gone] = self.b[:, :, gone] = self.shapes[:, None]
            return
        self.when, self.sizes = np.append(self.when, time), np.append(self.sizes, size)
        self.amount = np.concatenate((self.amount, self.amounts[:, size, None]), axis=1)
        self.delay = np.concatenate((self.delay, self.delays[:, size, None]), axis=1)
        self.kept = np.concatenate((self.kept, np.ones((rows, 1))), axis=1)
        start = np.broadcast_to(self.shapes[:, None, None], (self.shapes.size, rows, 1))
        self.a = np.concatenate((self.a, start), axis=2)
        self.b = np.concatenate((self.b, start), axis=2)

    def ahead(self, cut: Cut | None) -> FloatArray:
        """The integral of the rate from now to each edge, for every scatter and row."""
        whole = np.empty((1 + self.shapes.size, self.mu.size, EDGES.size))
        whole[0] = self.left @ UNTIL_EDGE + np.outer(self.mu, EDGES)
        if self.shapes.size:
            whole[1:] = whole[0] + self._ahead()
        if not self.thin or cut is None:
            return whole
        seen = shares(cut[1], self.which)[0]
        if seen.min() >= 1.0:
            return whole
        # Within a slot the rate is taken as even, so a level that changes inside one counts for
        # the share of the slot it lasts.
        marks = np.unique(np.concatenate((EDGES, cut[0])))
        middle = 0.5 * (marks[1:] + marks[:-1])
        part = seen[:, np.clip(np.searchsorted(cut[0], middle) - 1, 0, seen.shape[1] - 1)]
        slot = np.searchsorted(EDGES, middle) - 1
        mean = np.zeros((self.mu.size, WIDTHS.size))
        np.add.at(mean.T, slot, (part * np.diff(marks)).T)
        steps = np.diff(whole, axis=2) * (mean / WIDTHS)
        return np.concatenate((np.zeros_like(whole[:, :, :1]), np.cumsum(steps, axis=2)), axis=2)

    def _ahead(self) -> FloatArray:
        """What the factors add to the integrals: by their means, and exactly for the few events
        whose factor would still move much while nothing comes."""
        if not self.when.size:
            return np.asarray(self.more @ UNTIL_EDGE)
        ages = self.last - self.when
        hot = np.arange(self.when.size)
        if self.settings.exact and hot.size > self.settings.exact:
            moves = (self.amount * self.kept / self.b.min(axis=0)).max(axis=0)
            hot = np.argpartition(-moves, self.settings.exact)[: self.settings.exact]
        mean = (self.a / self.b - 1.0).transpose(1, 0, 2)
        # For the few, a log(1 + due / b) in place of the mean times what is due: their whole
        # share is taken out here and put back exactly below.
        mean[:, :, hot] = -1.0
        trace = self.jumps[:, self.sizes] * np.exp(-np.outer(ages, COARSE))
        out = (self.more + (mean @ trace).transpose(1, 0, 2)) @ UNTIL_EDGE
        later = np.exp(
            -self.less[:, None, None]
            * np.log1p((ages[hot, None] + EDGES[::COARSER]) / self.delay[:, hot, None])
        )
        part = (self.amount[:, hot, None] * (self.kept[:, hot, None] - later)) / self.b[
            :, :, hot, None
        ]
        few = (self.a[:, :, hot, None] * np.log(1.0 + np.maximum(part, 0.0))).sum(axis=2)
        return np.asarray(out + between(few))


# ------------------------------------------------------------------------ one copy of the model
CLASSES: FloatArray = np.log(np.append(NO_SCATTER, np.full(SHAPES.size, (1 - NO_SCATTER) / 5)))


class Copy:
    """The model under one prior for its numbers: the told one, or the wide one of part D."""

    def __init__(
        self, prior: Prior, *, scatter: bool, missing: bool, settings: Settings,
        still: bool = False, given: etas_prior.Bayes | None = None,
    ) -> None:  # fmt: skip
        self.prior, self.scatter, self.missing = prior, scatter, missing
        self.settings, self.still, self.given = settings, still, given
        self.plain = not (scatter or missing)
        self.draws = settings.draws if scatter else DRAWS
        self.followed: list[int] = [-1]
        """The values of ``G`` that are followed, -1 for "nothing is missed"."""
        self.height, self.enough, self.seen, self.fits = 0.0, 0.0, 0, 0
        self.worth = 0.0
        """What the draws were worth at the last fit, as a number of equal draws."""
        self.waits = Waits()

    def fit(self, times: FloatArray, magnitudes: FloatArray) -> None:
        """Everything anew from the events so far."""
        bins = bins_of(magnitudes)
        sums = Sums([(times, bins)])
        waits = Waits()
        for t, k in zip(times.tolist(), bins.tolist(), strict=True):
            waits.follow(t, k)
        if self.given is not None:  # the draws of another model, for the second calculation
            found, height = self.given.fit_of(times, magnitudes), 0.0
        else:
            found, height = evidence(sums, self.prior, DRAWS)
        followed: list[tuple[int, float]] = [(-1, 0.0)]
        if self.missing:
            followed, found, height = self._gaps(sums, bins, waits, found, height)
        chosen, weight = thinned(found.log_weight, self.draws)
        self.x = x = found.x[chosen]
        self.top, self.height, self.waits, self.seen = found.top, height, waits, times.size
        self.followed = [which for which, _ in followed]
        self.branch = Branch(
            np.tile(x, (len(followed), 1)), np.repeat(self.followed, chosen.size),
            scatter=self.scatter, settings=self.settings,
        )  # fmt: skip
        for i, (t, k) in enumerate(zip(times.tolist(), bins.tolist(), strict=True)):
            self.branch.step(t, k, waits.cuts[i])
        before = np.repeat([b for _, b in followed], chosen.size)
        # The draws stand for the first branch's likelihood with every factor 1.
        alone = np.tile(self.branch.log[0, : chosen.size], len(followed))
        rows = self.branch.log.shape[0]
        self.start = np.tile(weight, len(followed)) + before - alone + CLASSES[:rows, None]
        self.fitted = self.branch.log.copy()
        # Plain, it is etas-prior and renews as that does. With a part on, the draws are worth
        # less from the start; begin anew only when they have lost a set share of that again.
        self.fits += 1
        self.worth = float(worth(self._by_draw()))
        if self.plain:
            self.enough = REFIT_BELOW * self.draws / DRAWS
        else:
            self.enough = self.settings.renew * self.worth

    def _gaps(
        self, sums: Sums, bins: IntArray, waits: Waits, found: Posterior, height: float
    ) -> tuple[list[tuple[int, float]], Posterior, float]:
        """Which ``G`` to follow beside "nothing is missed", and the draws of the likelier one."""
        thin = thinning(sums, bins, waits)
        alive = np.flatnonzero(thin.events > GONE)
        nothing = math.log(NOTHING_MISSED)
        if not alive.size:
            return [(-1, nothing)], found, height
        each = math.log((1.0 - NOTHING_MISSED) / GAPS.size)
        mu, jumps = kernels(found.x, sums.bins)
        flat = jumps.reshape(found.x.shape[0], -1).astype(np.float64)
        weight = found.log_weight - log_sum(found.log_weight)
        # How much likelier each G makes the events than "nothing is missed", on the draws so far.
        less = np.outer(mu, thin.days) + flat @ thin.whole.reshape(GAPS.size, -1).T
        gain = np.where(thin.events > GONE, thin.events + log_sum((weight[:, None] + less).T), GONE)
        order = alive[np.argsort(-gain[alive], kind="stable")]
        kept = order[: self.settings.gaps] if self.settings.gaps else order
        # The chance of the values not followed goes to those that are, in proportion.
        share_of = each + float(log_sum(gain[alive])) - float(log_sum(gain[kept]))
        rest = [(int(i), share_of) for i in kept]
        if share_of + float(log_sum(gain[kept])) <= nothing:
            return [(-1, nothing), *rest], found, height
        best = int(kept[0])
        found, height = evidence(thin.of(sums, best), self.prior, DRAWS)
        return [*rest, (-1, nothing)], found, height + float(thin.events[best])

    @property
    def weights(self) -> FloatArray:
        """The log weight of every scatter (rows) and of every ``G`` and draw, given the events."""
        return np.asarray(
            self.start + (self.fitted if self.still else self.branch.log) + self.height
        )

    def _by(self, axis: int) -> FloatArray:
        now = self.weights
        now = now.reshape(now.shape[0], len(self.followed), -1)
        return log_sum(np.moveaxis(now, axis, 0).reshape(now.shape[axis], -1))

    def _by_draw(self) -> FloatArray:
        return self._by(2)

    def by_class(self) -> FloatArray:
        """The chance of "no scatter" and of each scatter, given the events so far."""
        by = log_sum(self.weights)
        return np.asarray(np.exp(by - log_sum(by)))

    def by_draw(self) -> FloatArray:
        """The chance of each draw of the six numbers, which are the rows of ``x``."""
        by = self._by(2)
        return np.asarray(np.exp(by - log_sum(by)))

    def shares_of_gaps(self) -> dict[int, float]:
        """The chance, within this copy, of each followed ``G``; -1 is "nothing is missed"."""
        by = self._by(1)
        return dict(zip(self.followed, np.exp(by - log_sum(by)).tolist(), strict=True))

    def follow(self, times: FloatArray, magnitudes: FloatArray) -> None:
        """The events that have come since, one at a time."""
        bins = bins_of(magnitudes)
        for i in range(self.seen, times.size):
            t, k = float(times[i]), int(bins[i])
            before = self._by(1) if self.missing else None
            self.branch.step(t, k, self.waits.follow(t, k))
            self.seen = i + 1
            if self.still:
                continue
            renew = worth(self._by_draw()) < self.enough
            if before is not None and not renew:  # a G that counted has become impossible
                now = self._by(1)
                renew = bool(
                    ((now <= GONE / 2) & (before > log_sum(before) + math.log(0.01))).any()
                )
            if renew:
                self.fit(times[: i + 1], magnitudes[: i + 1])

    def ahead(self) -> FloatArray:
        """The integral of the rate from now to each edge, as :attr:`weights` is laid out."""
        cut = self.waits.levels.cut(self.waits.last, float(EDGES[-1])) if self.missing else None
        return self.branch.ahead(cut)


# ------------------------------------------------------------------------------- the entrants
def none_yet(weights: FloatArray, whole: FloatArray) -> tuple[float, FloatArray]:
    """The log of the whole weight, and minus the log of the mixture's chance of no event up to
    each edge."""
    keep = weights > GONE / 2
    whole, weights = whole[keep], weights[keep]
    mass = float(log_sum(weights))
    least = whole.min(axis=0)
    return mass, np.asarray(least - np.log(np.exp(weights - mass) @ np.exp(least - whole)))


def rates_of(curve: FloatArray) -> FloatArray:
    """The rate in each slot that gives this chance of no event."""
    return np.asarray(np.maximum(np.diff(curve) / WIDTHS, 1e-9))


@dataclass(frozen=True)
class Warned:
    """What the model says of a catalogue after its training events."""

    number: float
    """Its own probability that the six numbers came from the wide law."""
    threshold: float
    went_off: bool


def thresholds() -> dict[int, float]:
    """The committed thresholds of the warning, by number of training events."""
    if not THRESHOLDS.exists():
        return {}
    held = json.loads(THRESHOLDS.read_text(encoding="utf-8"))
    return {int(n): float(v) for n, v in held["thresholds"].items()}


VIEWS = ("soft", "told", "wide")


class ToldSoft:
    """``told-soft``: the model with the parts named, without the switch of the warning.

    ``parts`` is any of the letters A, B, C, D. With D there are two copies, and every answer is
    kept three ways: both copies ("soft"), the told copy alone, which is the model without D, and
    the wide copy alone, which is ``told-wide``. :class:`View` gives one of them as an entrant.
    ``like`` is another of this class already fitted to the same events, whose fit is copied.
    """

    def __init__(
        self, parts: str = "ABCD", *, settings: Settings = CHOSEN, still: bool = False,
        tell: Told | None = None, like: ToldSoft | None = None,
        given: etas_prior.Bayes | None = None,
    ) -> None:  # fmt: skip
        self.parts, self.settings, self.still = frozenset(parts), settings, still
        self.like, self.given = like, given
        known = tell or etas_prior.TOLD
        if known is None:
            msg = f"{etas_prior.FILE.name} is not there"
            raise RuntimeError(msg)
        self.family = "form" if "B" in self.parts else "etas"
        self.priors = known.priors[self.family]
        self.copies: list[Copy] = []
        self.at_fit: list[Copy] = []
        self.before: FloatArray = np.zeros(1)
        self.training: tuple[FloatArray, FloatArray] | None = None
        self.warning: Warned | None = None
        self.answers: dict[int, dict[str, FloatArray]] = {}

    def fit(self, times: FloatArray, magnitudes: FloatArray) -> None:
        # Nothing is lent to a view, and no warning stands, until the fit has been made.
        self.training, self.answers, self.warning = None, {}, None
        if self.like is not None:
            self.like.fit_of(times, magnitudes)
            self.copies = copy.deepcopy(self.like.at_fit)
            for made in self.copies:
                made.still = self.still
            self.before, self.warning = self.like.before, self.like.warning
            self.training = (times.copy(), magnitudes.copy())
            return
        numbers = etas_prior.FAMILIES[self.family]
        told = self.priors[nearest(list(self.priors), times.size)]
        scatter, missing = "A" in self.parts, "C" in self.parts

        def make(prior: Prior, given: etas_prior.Bayes | None = None) -> Copy:
            return Copy(
                prior, scatter=scatter, missing=missing, settings=self.settings, still=self.still,
                given=given,
            )  # fmt: skip

        self.copies, self.before = [make(told, self.given)], np.zeros(1)
        if "D" in self.parts:
            self.copies.append(make(wide_prior(numbers)))
            self.before = np.log(np.array([1.0 - DOUBT, DOUBT]))
        for made in self.copies:
            made.fit(times, magnitudes)
        self.at_fit = copy.deepcopy(self.copies)
        self.warning = self._warning(times.size)
        self.training = (times.copy(), magnitudes.copy())

    def fit_of(self, times: FloatArray, magnitudes: FloatArray) -> None:
        """Refuses to lend its fit for other events."""
        if self.training is None or not (
            np.array_equal(self.training[0], times) and np.array_equal(self.training[1], magnitudes)
        ):
            msg = "the fit handed over was made on other events"
            raise ValueError(msg)

    def masses(self) -> FloatArray:
        """The log of the chance of the events so far together with each copy."""
        return np.array([
            b + float(log_sum(c.weights.ravel()))
            for b, c in zip(self.before, self.copies, strict=True)
        ])  # fmt: skip

    def _warning(self, events: int) -> Warned | None:
        if len(self.copies) < 2:
            return None
        mass = self.masses()
        number = float(np.exp(mass[1] - log_sum(mass)))
        known = thresholds()
        limit = known[nearest(list(known), events)] if known else math.inf
        return Warned(number, limit, number > limit)

    def answer(self, times: FloatArray, magnitudes: FloatArray) -> dict[str, FloatArray]:
        """The rates after these events, each way. Kept, so that a view costs nothing more."""
        if self.training is None:
            msg = "fit() first"
            raise RuntimeError(msg)
        if times.size in self.answers:
            return self.answers[times.size]
        if any(c.seen > times.size for c in self.copies):  # asked again from further back
            self.copies = copy.deepcopy(self.at_fit)
            for made in self.copies:
                made.still = self.still
        found = []
        for before, made in zip(self.before, self.copies, strict=True):
            made.follow(times, magnitudes)
            ahead = made.ahead()
            found.append(none_yet((before + made.weights).ravel(), ahead.reshape(-1, EDGES.size)))
        out = {"soft": rates_of(found[0][1])}
        if len(found) > 1:
            out["told"], out["wide"] = rates_of(found[0][1]), rates_of(found[1][1])
            both = np.stack([mass - curve for mass, curve in found])
            out["soft"] = rates_of(-log_sum(both.T))
        self.answers[times.size] = out
        return out

    def rates(self, times: FloatArray, magnitudes: FloatArray, edges: FloatArray) -> FloatArray:
        del edges  # always EDGES
        return self.answer(times, magnitudes)["soft"]


class View:
    """One copy of part D as an entrant: "told" is the model without D, "wide" is ``told-wide``.

    The model it looks at must be given the same events first; it is not fitted again.
    """

    def __init__(self, core: ToldSoft, which: str) -> None:
        self.core, self.which = core, which

    def fit(self, times: FloatArray, magnitudes: FloatArray) -> None:
        self.core.fit_of(times, magnitudes)

    def rates(self, times: FloatArray, magnitudes: FloatArray, edges: FloatArray) -> FloatArray:
        del edges  # always EDGES
        return self.core.answer(times, magnitudes)[self.which]


class EtasWide(etas_prior.Bayes):
    """``etas-wide``: ETAS told only the wide law, averaged over and reading on."""

    family = "etas"

    def __init__(self, *, strength: float = 1.0, still: bool = False) -> None:
        self.still, self.fitted, self.draws = still, None, DRAWS
        self.priors = {1: wide_prior(5, strength)}
        self.training = None


class EtasPenalised(Decaying):
    """``etas-penalised``: the most probable ETAS under the wide law. Then held still."""

    def __init__(self, strength: float = 1.0) -> None:
        super().__init__(0.0, np.zeros((BINS, 1)))
        self.strength = strength
        self.found: FloatArray | None = None

    def fit(self, times: FloatArray, magnitudes: FloatArray) -> None:
        sums, prior = Sums([(times, bins_of(magnitudes))]), wide_prior(5, self.strength)
        starts = np.concatenate((prior.points, prior.mixture.means))
        log = sums.log_likelihood(starts) + prior.mixture.log_density(starts)
        tops = [climb(sums, s, prior.mixture) for s in starts[np.argsort(-log)[:3]]]
        self.found = max(tops, key=lambda t: t[1])[0]
        law = law_of(self.found)
        Decaying.__init__(self, law.background, law.jumps())


class ToldModel:
    """``told``: the model, which hands over to ``etas-wide`` when its warning goes off.

    ``soft`` and ``fallback`` may be given, and must then have been given the same events first,
    so that one fit serves several entrants.
    """

    def __init__(self, soft: ToldSoft | None = None, fallback: EtasWide | None = None) -> None:
        self.soft, self.fallback = soft or ToldSoft(), fallback or EtasWide()
        self.own = soft is None, fallback is None
        self.warning: Warned | None = None

    def fit(self, times: FloatArray, magnitudes: FloatArray) -> None:
        if self.own[0]:
            self.soft.fit(times, magnitudes)
        self.soft.fit_of(times, magnitudes)
        self.warning = self.soft.warning
        if self.warning is not None and self.warning.went_off:
            if self.own[1]:
                self.fallback.fit(times, magnitudes)
            self.fallback.fit_of(times, magnitudes)

    def rates(self, times: FloatArray, magnitudes: FloatArray, edges: FloatArray) -> FloatArray:
        if self.warning is not None and self.warning.went_off:
            return self.fallback.rates(times, magnitudes, edges)
        return self.soft.rates(times, magnitudes, edges)


__all__ = [
    "CHOSEN",
    "DEAREST",
    "EtasPenalised",
    "EtasWide",
    "Settings",
    "ToldModel",
    "ToldSoft",
    "View",
    "evidence",
    "wide_law",
    "wide_prior",
]
