"""Why ADR-0078's gates S1(e) and S2(a) are not met, and ADR-0079's 3 % shortfall. **SYNTHETIC.**

Nothing here is an observation: every catalogue is drawn by
:mod:`rupture.scoring.recorded_event.synthetic` from a declared process. Four experiments.

``ceiling`` (S2(a))
    E1 is asked to recover half of what plain ETAS (E0) loses against a model that is given the
    missed events. How much can *any* forecaster recover that sees only recorded rows? The best one
    issues the conditional intensity given those rows. It is computed here by a particle filter:
    each particle holds one possible set of missed events, is moved forward by the true process,
    and is reweighted by the density of every recorded event and of every quiet interval. The
    filter estimates a probability without bias, so its logarithm is biased *low* with few
    particles; running it with ``PARTICLES`` and a quarter as many shows by how much. The same
    filter without the reweighting is the ``mean-field`` forecaster: it replaces the missed events
    by their expectation, where E1 replaces them by weights on the events that happened to be
    recorded. E1 against mean-field therefore isolates what the weighting itself costs.

``ceiling-upper`` (S2(a), added after ``ceiling`` was seen)
    The same forecaster estimated from the other side, biased *high*: see ``filtered_score``.

``held-out`` (S1(e))
    The fit of the check (``mu0``, ``k0`` and the weight exponent on the first part of the window,
    judged on the rest) repeated on more catalogues, and beside it three things that separate the
    possible causes: the same fit to 4 times as much data; the same fit of the two scales to the
    all-source model, which is exactly right, so that any excess of its is the fit's and not the
    model's; and E1 with nothing fitted. Ratios are taken over the held-out count, as the gate
    asks, and over the held-out compensator of the true intensity. The two denominators have the
    same expectation, and the second removes the scatter of the count.

``beyond`` (ADR-0079)
    The weighted sum over the true one where ``alpha > beta`` and the level is more than one unit
    up. Given the past, one event's contribution to their difference has mean zero and a variance
    known exactly from the magnitude law. Summed over events that gives a standard error that does
    not depend on whether the rare large events happened to occur in the sample, and the same
    sums by magnitude band show where a shortfall comes from.

**Rules**, fixed before the runs they judge (see ``DECLARED``). A threshold of ADR-0078 or
ADR-0079 is never moved by anything found here.

Run in chunks: ``python -m rupture.pipelines.recorded_event_gate_diagnosis run --experiment ceiling
--first 0 --count 10 --work DIR``, then ``summarise --work DIR --out FILE``.
"""

from __future__ import annotations

import argparse
import dataclasses
import itertools
import json
import math
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
from scipy.optimize import minimize_scalar

from rupture.domain.recorded_events import LevelSteps
from rupture.pipelines import synthetic_magnitude_cap as cap
from rupture.pipelines.recorded_event_checks import (
    HELD_OUT_TOLERANCE,
    SEED,
    SMALL_BLOCKS,
    Z_LIMIT,
    _fit_scales,
    _interval,
    _near_one,
    _ratio,
)
from rupture.scoring.recorded_event.geometry import haversine_km
from rupture.scoring.recorded_event.kernels import kappa, omori_cdf, omori_density
from rupture.scoring.recorded_event.kernels import spatial_scale as spatial_scale_of
from rupture.scoring.recorded_event.score import source_kernel_mass
from rupture.scoring.recorded_event.synthetic import (
    SyntheticCatalogue,
    SyntheticSetup,
    _displace,
    _uniform_in_region,
    default_setup,
    simulate,
)

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]

PARTICLES = 400
UPPER_PARTICLES = 800
FRESH_SEED = 20261231
"""Seed of every catalogue no earlier check has used."""
FILTER_SEED = 20261232
LONG_FACTOR = 4
MAGNITUDE_BANDS = (0, 10, 20, 30, 45)
"""Edges, in bins above the reference, of the bands the ``beyond`` differences are split into."""

DECLARED: dict[str, str] = {
    "ceiling": (
        "Catalogues 0-59 of the check's own 'hard' arm (seed 20261227), so nothing is redrawn. "
        "Two others, 1000 and 1001, were used to debug the filter and are not counted. "
        "The gate cannot be met by any forecaster restricted to recorded rows, on this process, if "
        "the upper end of the 95 % interval of the best forecaster's recovered share is below "
        "0.5, both with all the particles and after adding the difference that quadrupling them "
        "made. E1's shortfall is put down to its weights if mean-field scores above E1 with an "
        "interval excluding zero."
    ),
    "ceiling-upper": (
        "ADDED AFTER the ceiling run was seen, and because of it: that run put the best forecaster "
        "below plain ETAS, which the best forecaster cannot be on average, so its estimate is "
        "biased low by more than the comparison with a quarter of the particles shows and its rule "
        "cannot decide. This run estimates the same quantity from above, on the same catalogues "
        "0-59, with 800 particles of which one holds the events really missed. Debugged on "
        "catalogues 1000 to 1003, not counted, where it recovered between a fifth and two fifths. "
        "The gate is out of reach of every forecaster restricted to recorded rows, on this "
        "process, if the upper end of the 95 % interval of this share is below 0.5. Otherwise "
        "the question is reported as open. It is run once."
    ),
    "held-out": (
        "4,000 fresh catalogues of the check's size (seed 20261231) decide S1(e) under its "
        "unchanged thresholds: within 0.005 of 1 and within 3 standard errors. Whatever it gives "
        "is reported, and no further catalogues are drawn. 500 fresh catalogues with 4 times "
        "the fitted span are the comparison. An excess is put down to fitting on few events if "
        "the all-source model shows one of more than 3 standard errors too and E1's falls by more "
        "than 3 standard errors of the difference when the fitted span is 4 times as long."
    ),
    "beyond": (
        "The 20,000 catalogues of ADR-0079's run (its seed) and 20,000 fresh ones (seed 20261231). "
        "The fresh ones alone are judged by ADR-0079's unchanged rule, and their standard error is "
        "the larger of the sample's and the exact one. A bias is reported if either set lies "
        "further than 3 of those standard errors from 1, in total or in any magnitude band."
    ),
}


# --------------------------------------------------------------------------- shared pieces
@dataclass(frozen=True)
class _Tables:
    """Per-bin productivity and scale, the Omori distribution on a grid, and the region."""

    setup: SyntheticSetup
    kappa: FloatArray
    delta: FloatArray
    pmf: FloatArray
    tail: FloatArray
    grid: FloatArray
    cdf: FloatArray

    @classmethod
    def of(cls, setup: SyntheticSetup) -> _Tables:
        p, law = setup.parameters, setup.law
        bins = np.arange(law.top_level + 1)
        grid = np.concatenate(([0.0], np.geomspace(1e-9, setup.end_days, 20_001)))
        return cls(
            setup=setup,
            kappa=kappa(p, bins, law.delta_m),
            delta=spatial_scale_of(p, bins, law.delta_m),
            pmf=law.probabilities(),
            tail=law.tail(),
            grid=grid,
            cdf=omori_cdf(p, grid),
        )

    def share_by(self, age: FloatArray) -> FloatArray:
        """The share of direct aftershocks that have arrived within ``age`` days."""
        return np.interp(np.maximum(age, 0.0), self.grid, self.cdf)

    def mass_inside(self, lon: FloatArray, lat: FloatArray, bins: IntArray) -> FloatArray:
        """The kernel mass inside the box, in the plane, for ``rho = 1``: a closed form.

        Used only for missed events, whose kernels are narrow. A test holds it to the engine's
        boundary integral.
        """
        v = self.setup.geometry.vertices
        per_degree = math.radians(1.0) * float(self.setup.geometry.earth_radius_km or 1.0)
        shrink = np.cos(np.radians(lat))
        east = [(e - lon) * per_degree * shrink for e in (v[:, 0].max(), v[:, 0].min())]
        north = [(e - lat) * per_degree for e in (v[:, 1].max(), v[:, 1].min())]
        d = self.delta[bins]

        def corner(x: FloatArray, y: FloatArray) -> FloatArray:
            a, b = np.sqrt(x * x + d), np.sqrt(y * y + d)
            return np.asarray(
                (x / a * np.arctan(y / a) + y / b * np.arctan(x / b)) / (2.0 * math.pi)
            )

        return np.asarray(
            corner(east[0], north[0])
            - corner(east[1], north[0])
            - corner(east[0], north[1])
            + corner(east[1], north[1])
        )


def _pair_rates(
    tables: _Tables,
    at: tuple[FloatArray, FloatArray, FloatArray],
    source: tuple[FloatArray, FloatArray, FloatArray, IntArray],
) -> FloatArray:
    """``kappa_j h s_j`` for every (instant, source) pair; zero unless the source is earlier."""
    t, lon, lat = at
    s_t, s_lon, s_lat, bins = source
    p, geometry = tables.setup.parameters, tables.setup.geometry
    age = t[:, None] - s_t[None, :]
    earlier = age > 0.0
    r = haversine_km(
        lon[:, None],
        lat[:, None],
        s_lon[None, :],
        s_lat[None, :],
        float(geometry.earth_radius_km or 1.0),
    )
    d = tables.delta[bins][None, :]
    space = (p.rho / math.pi) * d**p.rho * (r * r + d) ** (-1.0 - p.rho)
    time = omori_density(p, np.where(earlier, age, 1.0))
    return np.where(earlier, tables.kappa[bins][None, :] * time * space, 0.0)


def _thinned_shares(
    tables: _Tables, steps: LevelSteps, days: FloatArray, windows: Sequence[tuple[float, float]]
) -> FloatArray:
    """``integral over the window of q(t) h(t - t_j) dt`` per (window, source)."""
    out = np.zeros((len(windows), days.size))
    for w, (lo, hi) in enumerate(windows):
        inner = steps.edges[(steps.edges > lo) & (steps.edges < hi)]
        edges = np.concatenate(([lo], inner, [hi]))
        q = tables.tail[steps.level_before(edges[1:])]
        for first in range(0, q.size, 512):
            piece = slice(first, first + 512)
            arrived = tables.share_by(edges[first : first + 513, None] - days[None, :])
            out[w] += (q[piece, None] * np.diff(arrived, axis=0)).sum(axis=0)
    return out


def _thinned_time(
    tables: _Tables, steps: LevelSteps, windows: Sequence[tuple[float, float]]
) -> FloatArray:
    out = []
    for lo, hi in windows:
        inner = steps.edges[(steps.edges > lo) & (steps.edges < hi)]
        edges = np.concatenate(([lo], inner, [hi]))
        out.append(float(np.sum(np.diff(edges) * tables.tail[steps.level_before(edges[1:])])))
    return np.asarray(out)


# --------------------------------------------------------------------------- the best forecaster
@dataclass
class _Hidden:
    """Every particle's missed events, flat: which particle, when, where and how large.

    ``carried`` is the expected number of direct aftershocks inside the region, ``arrived`` the
    share of them due before the interval now being worked on."""

    owner: IntArray
    days: FloatArray
    lon: FloatArray
    lat: FloatArray
    bins: IntArray
    carried: FloatArray
    arrived: FloatArray

    @classmethod
    def none(cls) -> _Hidden:
        f, i = np.zeros(0), np.zeros(0, dtype=np.int64)
        return cls(i, f, f, f, i, f, f)

    def joined(self, other: _Hidden) -> _Hidden:
        return _Hidden(
            *(
                np.concatenate((getattr(self, f.name), getattr(other, f.name)))
                for f in dataclasses.fields(self)
            )
        )

    def where(self, rows: npt.NDArray[np.bool_]) -> _Hidden:
        return _Hidden(*(getattr(self, f.name)[rows] for f in dataclasses.fields(self)))

    def picked(self, chosen: IntArray) -> _Hidden:
        """Particle ``i`` becomes a copy of particle ``chosen[i]``."""
        order = np.argsort(self.owner, kind="stable")
        count = np.bincount(self.owner, minlength=chosen.size)
        start = np.cumsum(count) - count
        size = count[chosen]
        offset = np.arange(int(size.sum())) - np.repeat(np.cumsum(size) - size, size)
        rows = order[np.repeat(start[chosen], size) + offset]
        fresh = [getattr(self, f.name)[rows] for f in dataclasses.fields(self)[1:]]
        return _Hidden(np.repeat(np.arange(chosen.size), size), *fresh)


def _born(
    rng: np.random.Generator,
    tables: _Tables,
    parent: tuple[FloatArray, FloatArray, FloatArray, IntArray],
    owner: IntArray,
    *,
    span: tuple[float, float],
    level: int,
) -> _Hidden:
    """One missed child per given parent, in the interval and below the level; outside: dropped."""
    setup, p = tables.setup, tables.setup.parameters
    radius = setup.geometry.earth_radius_km
    t, lon, lat, bins = parent
    lo = tables.share_by(np.maximum(span[0] - t, 0.0))
    hi = tables.share_by(span[1] - t)
    delay = np.interp(lo + (hi - lo) * rng.random(t.size), tables.cdf, tables.grid)
    distance = np.sqrt(tables.delta[bins] * ((1.0 - rng.random(t.size)) ** (-1.0 / p.rho) - 1.0))
    x, y = _displace(lon, lat, distance, rng.random(t.size) * 2.0 * math.pi, radius)
    ok = np.ones(t.size, dtype=bool)
    if radius is not None:
        ang = distance / radius
        ok = (ang < math.pi) & (rng.random(t.size) < np.sinc(np.minimum(ang / math.pi, 1.0)))
    ok &= setup.geometry.contains(x, y)
    return _made(rng, tables, owner[ok], ((t + delay)[ok], x[ok], y[ok]), level)


def _made(
    rng: np.random.Generator,
    tables: _Tables,
    owner: IntArray,
    at: tuple[FloatArray, FloatArray, FloatArray],
    level: int,
) -> _Hidden:
    """Missed events at the given instants and places, their magnitudes drawn below the level."""
    days, lon, lat = at
    below = tables.pmf[:level] / tables.pmf[:level].sum()
    bins = rng.choice(level, size=days.size, p=below).astype(np.int64)
    carried = tables.kappa[bins] * tables.mass_inside(lon, lat, bins)
    return _Hidden(owner, days, lon, lat, bins, carried, np.zeros(days.size))


class _Weights:
    """The particles' weights, and the moment they are traded for copies.

    ``keep_first`` pins particle 0: it is never replaced, and the others are drawn independently.
    """

    def __init__(
        self, rng: np.random.Generator, particles: int, *, reweight: bool, keep_first: bool
    ) -> None:
        self.rng, self.particles = rng, particles
        self.reweight, self.keep_first = reweight, keep_first
        self.log_w: FloatArray = np.zeros(particles)

    def average(self, log_increment: FloatArray) -> tuple[float, IntArray | None]:
        """The log of the weighted mean of ``exp(log_increment)``, and its use as new weights.

        Where few particles carry the weight, also which particle each one becomes a copy of. The
        weights are then equal again."""
        n = self.particles
        base = self.log_w - np.logaddexp.reduce(self.log_w)
        value = float(np.logaddexp.reduce(base + log_increment))
        if not self.reweight:
            return value, None
        self.log_w = base + log_increment - value
        w = np.exp(self.log_w)
        if 1.0 / float(np.sum(w * w)) >= 0.5 * n:
            return value, None
        at = self.rng.random(n) if self.keep_first else (self.rng.random() + np.arange(n)) / n
        chosen = np.minimum(np.searchsorted(np.cumsum(w), at), n - 1).astype(np.int64)
        if self.keep_first:
            chosen[0] = 0
        self.log_w = np.zeros(n)
        return value, chosen


def filtered_score(  # noqa: PLR0915 - one recursion, in time order
    rng: np.random.Generator,
    cat: SyntheticCatalogue,
    particles: int,
    *,
    reweight: bool = True,
    keep_truth: bool = False,
) -> float:
    """``sum ln(rate) - compensator`` over the scoring window, for the forecaster that averages
    the true intensity over ``particles`` possible histories of missed events.

    The filter's estimate of a probability is unbiased, so its logarithm is on average too low.
    With ``keep_truth`` the first particle always holds the events really missed and the others
    are resampled independently. The true history is one exact draw from what is possible given the
    recorded rows, so the reciprocal of this estimate is then the unbiased one and its logarithm is
    on average too *high* (Grosse, Ghahramani & Adams 2015). That forecaster is also told every
    event missed before the window, which can only help it. So the two values bracket, on average,
    the best forecaster that sees recorded rows alone.
    """
    setup, tables = cat.setup, _Tables.of(cat.setup)
    p, geometry = setup.parameters, setup.geometry
    keep = cat.recorded
    r_t, r_lon, r_lat = (a[keep] for a in (cat.days, cat.lon, cat.lat))
    r_bin = cat.bin_index[keep]
    row_mass = source_kernel_mass(p, cat.as_recorded(), setup.law, geometry, SMALL_BLOCKS)
    r_carried = tables.kappa[r_bin] * row_mass
    background = p.mu * geometry.area_km2()
    known = p.mu + _pair_rates(tables, (r_t, r_lon, r_lat), (r_t, r_lon, r_lat, r_bin)).sum(axis=1)

    steps = cat.steps()
    lo = setup.window[0]
    edges = np.unique(np.concatenate((steps.edges, r_t, [lo])))
    level_of = steps.level_before(edges[1:])
    event_at = {float(t): i for i, t in enumerate(r_t)}
    hidden = _Hidden.none()
    quiet = np.zeros(particles)
    score = 0.0
    truth = _Hidden.none()
    if keep_truth:
        row = np.repeat(np.flatnonzero(~keep), particles)
        inside = tables.mass_inside(cat.lon[row], cat.lat[row], cat.bin_index[row])
        truth = _Hidden(
            np.arange(row.size) % particles,
            cat.days[row],
            cat.lon[row],
            cat.lat[row],
            cat.bin_index[row],
            tables.kappa[cat.bin_index[row]] * inside,
            np.zeros(row.size),
        )

    weights = _Weights(rng, particles, reweight=reweight, keep_first=keep_truth)

    def average(log_increment: FloatArray) -> float:
        nonlocal hidden
        value, chosen = weights.average(log_increment)
        if chosen is not None:
            hidden = hidden.picked(chosen)
        return value

    for s, e, level in zip(edges[:-1], edges[1:], level_of, strict=True):
        if float(s) == lo:  # the score starts here; what came before only informs the weights
            average(-quiet)
            quiet = np.zeros(particles)
        q = float(tables.tail[level])
        from_rows = r_carried * (tables.share_by(e - r_t) - tables.share_by(s - r_t))
        if level > 0:
            new = _missed_between(
                rng,
                tables,
                hidden,
                (r_t, r_lon, r_lat, r_bin),
                particles=particles,
                span=(float(s), float(e)),
                level=int(level),
            )
            if keep_truth:
                known_to = particles if e <= lo else 1
                new = new.where(new.owner >= known_to).joined(
                    truth.where((truth.days > s) & (truth.days <= e) & (truth.owner < known_to))
                )
            hidden = hidden.joined(new)
        by_now = tables.share_by(e - hidden.days)
        due = hidden.carried * (by_now - hidden.arrived)
        hidden.arrived = by_now
        from_hidden = np.bincount(hidden.owner, weights=due, minlength=particles)
        shared = q * (background * (e - s) + float(from_rows.sum()))
        if reweight:
            quiet += shared + q * from_hidden
        else:
            quiet += shared + q * float(from_hidden.mean())
        i = event_at.get(float(e))
        if i is not None:
            pair = _pair_rates(
                tables,
                (r_t[i : i + 1], r_lon[i : i + 1], r_lat[i : i + 1]),
                (hidden.days, hidden.lon, hidden.lat, hidden.bins),
            )[0]
            rate = known[i] + np.bincount(hidden.owner, weights=pair, minlength=particles)
            value = average(np.log(rate) - quiet)
            quiet = np.zeros(particles)
            if e >= lo:
                score += value
    return score + average(-quiet)


def _missed_between(
    rng: np.random.Generator,
    tables: _Tables,
    hidden: _Hidden,
    rows: tuple[FloatArray, FloatArray, FloatArray, IntArray],
    *,
    particles: int,
    span: tuple[float, float],
    level: int,
) -> _Hidden:
    """The missed events each particle gains in an interval of constant level."""
    setup, p = tables.setup, tables.setup.parameters
    s, e = span
    missed = 1.0 - float(tables.tail[level])
    r_t, r_lon, r_lat, r_bin = rows

    n = rng.poisson(p.mu * setup.geometry.area_km2() * (e - s) * missed, particles)
    x, y = _uniform_in_region(rng, setup.geometry, int(n.sum()))
    owner = np.repeat(np.arange(particles), n)
    new = _made(rng, tables, owner, (s + (e - s) * rng.random(owner.size), x, y), level)

    expected = missed * tables.kappa[r_bin] * (tables.share_by(e - r_t) - tables.share_by(s - r_t))
    total = float(expected.sum())
    if total > 0.0:
        n = rng.poisson(total, particles)
        parent = rng.choice(r_t.size, size=int(n.sum()), p=expected / total)
        given = (r_t[parent], r_lon[parent], r_lat[parent], r_bin[parent])
        new = new.joined(
            _born(rng, tables, given, np.repeat(np.arange(particles), n), span=span, level=level)
        )
    generation = hidden.joined(new)
    while generation.days.size:
        arriving = tables.share_by(e - generation.days) - generation.arrived
        count = rng.poisson(missed * tables.kappa[generation.bins] * arriving)
        parent = np.repeat(np.arange(count.size), count)
        given = (
            generation.days[parent],
            generation.lon[parent],
            generation.lat[parent],
            generation.bins[parent],
        )
        generation = _born(rng, tables, given, generation.owner[parent], span=span, level=level)
        new = new.joined(generation)
    return new


def _hard_catalogue(index: int) -> tuple[SyntheticCatalogue, dict[str, float]]:
    """One catalogue of the check's ``hard`` arm and three models' scores on it, without the terms
    all models share."""
    setup = default_setup("hard")
    cat = simulate(np.random.default_rng([SEED, 0, index]), setup)
    tables, p, law = _Tables.of(setup), setup.parameters, setup.law
    steps, window = cat.steps(), [setup.window]
    full = cat.complete()
    mass = source_kernel_mass(p, full, law, setup.geometry, SMALL_BLOCKS)
    target = np.flatnonzero(cat.recorded & (cat.days >= setup.window[0]))
    pair = _pair_rates(
        tables,
        (cat.days[target], cat.lon[target], cat.lat[target]),
        (cat.days, cat.lon, cat.lat, cat.bin_index),
    )
    carried = tables.kappa[cat.bin_index] * mass
    carried *= _thinned_shares(tables, steps, cat.days, window)[0]
    fixed = p.mu * setup.geometry.area_km2() * float(_thinned_time(tables, steps, window)[0])
    seen = cat.recorded.astype(np.float64)
    weights = {
        "all-source": np.ones(len(cat)),
        "E0": seen,
        "E1": seen * law.source_weight(p.alpha)[cat.level],
    }
    out = {
        name: float(np.sum(np.log(p.mu + pair @ w))) - fixed - float(carried @ w)
        for name, w in weights.items()
    }
    out["n_targets"] = float(target.size)
    return cat, out


def ceiling_replicate(index: int, particles: int = PARTICLES) -> dict[str, float]:
    cat, out = _hard_catalogue(index)
    rngs = np.random.default_rng([FILTER_SEED, index]).spawn(3)
    out["best"] = filtered_score(rngs[0], cat, particles)
    out["best-quarter"] = filtered_score(rngs[1], cat, particles // 4)
    out["mean-field"] = filtered_score(rngs[2], cat, particles, reweight=False)
    return out


def upper_replicate(index: int, particles: int = UPPER_PARTICLES) -> dict[str, float]:
    cat, out = _hard_catalogue(index)
    rng = np.random.default_rng([FILTER_SEED, 1, index])
    out["best-from-above"] = filtered_score(rng, cat, particles, keep_truth=True)
    return out


# --------------------------------------------------------------------------- the held-out fit
def held_out_replicate(index: int, factor: int = 1, seed: int = FRESH_SEED) -> dict[str, float]:
    """The fit of S1(e), its variants and the count, on one catalogue.

    ``factor`` multiplies the fitted span; the held-out span stays what the check used.
    """
    base = default_setup("hard")
    lo, end = base.window
    fitted = 0.8 * (end - lo)
    split = lo + factor * fitted
    setup = dataclasses.replace(base, end_days=split + 0.2 * (end - lo))
    key = [seed, 0, index] if factor == 1 else [seed, factor, index]
    cat = simulate(np.random.default_rng(key), setup)
    tables, p, law = _Tables.of(setup), setup.parameters, setup.law
    steps, windows = cat.steps(), [(lo, split), (split, setup.end_days)]
    mass = source_kernel_mass(p, cat.complete(), law, setup.geometry, SMALL_BLOCKS)
    carried = tables.kappa[cat.bin_index] * mass * _thinned_shares(tables, steps, cat.days, windows)
    fixed = p.mu * setup.geometry.area_km2() * _thinned_time(tables, steps, windows)
    target = np.flatnonzero(cat.recorded & (cat.days >= lo) & (cat.days < split))
    pair = _pair_rates(
        tables,
        (cat.days[target], cat.lon[target], cat.lat[target]),
        (cat.days, cat.lon, cat.lat, cat.bin_index),
    )
    seen = cat.recorded.astype(np.float64)
    level_weight = law.source_weight(p.alpha)[cat.level]
    bg = np.full(target.size, p.mu)

    def fit(weight: FloatArray) -> tuple[float, float, float]:
        return _fit_scales(bg, pair @ weight, float(fixed[0]), float(carried[0] @ weight))

    def held(a: float, b: float, weight: FloatArray) -> float:
        return float(a * fixed[1] + b * (carried[1] @ weight))

    best = minimize_scalar(
        lambda eta: -fit(seen * level_weight**eta)[2],
        bounds=(0.0, 2.0),
        method="bounded",
        options={"xatol": 0.02},
    )
    eta = float(best.x)
    out = {
        "held_out_n": float(np.sum(cat.recorded & (cat.days >= split))),
        "fitted_n": float(target.size),
        "eta": eta,
        "true": held(1.0, 1.0, np.ones(len(cat))),
        "E1-unfitted": held(1.0, 1.0, seen * level_weight),
    }
    for name, weight in (
        ("E1-fitted", seen * level_weight**eta),
        ("E1-scales-only", seen * level_weight),
        ("all-source-fitted", np.ones(len(cat))),
    ):
        a, b, _ = fit(weight)
        out[name] = held(a, b, weight)
        out[f"{name}-mu"], out[f"{name}-k0"] = a, b
    return out


# --------------------------------------------------------------------------- alpha above beta
def beyond_replicate(index: int, seed: int = cap.SEED) -> list[float]:
    """Weighted minus true issued aftershocks above one unit, by magnitude band, and its variance.

    Columns: the true total, then per band the observed difference, its exact conditional
    expectation and its exact conditional variance.
    """
    setup = cap.setup_for("beyond")
    law, p = setup.law, setup.parameters
    cat = simulate(np.random.default_rng([seed, index]), setup)
    bins = np.arange(law.top_level + 1)
    size = kappa(p, bins, law.delta_m)
    per_unit = (
        cap.issued(p, setup, cat.days, cat.bin_index.astype(np.float64)) / size[cat.bin_index]
    )
    high = cat.level > cap.JUDGED_SPLIT_BINS
    weight = law.source_weight(p.alpha)
    # change[l, k]: what an event of bin k at level l adds to (weighted - true), per unit time mass
    change = size * (weight[:, None] * (bins[None, :] >= bins[:, None]) - 1.0)
    pmf = law.probabilities()
    out = [float((per_unit * size[cat.bin_index])[high].sum())]
    observed = per_unit * change[cat.level, cat.bin_index]
    for lo, hi in itertools.pairwise(MAGNITUDE_BANDS):
        band = pmf * ((bins >= lo) & (bins < hi))
        mean = change @ band
        spread = np.square(change) @ band - mean**2
        inside = high & (cat.bin_index >= lo) & (cat.bin_index < hi)
        out += [
            float(observed[inside].sum()),
            float((per_unit * mean[cat.level])[high].sum()),
            float((per_unit**2 * spread[cat.level])[high].sum()),
        ]
    total = np.square(change) @ pmf - (change @ pmf) ** 2
    out.append(float((per_unit**2 * total[cat.level])[high].sum()))
    return out


# --------------------------------------------------------------------------- summaries
def _column(rows: list[dict[str, float]], key: str) -> FloatArray:
    return np.asarray([r[key] for r in rows], dtype=np.float64)


def summarise_ceiling(rows: list[dict[str, float]]) -> dict[str, Any]:
    rng = np.random.default_rng(FILTER_SEED)
    n = _column(rows, "n_targets")
    lost = _column(rows, "all-source") - _column(rows, "E0")

    def gain(a: str, b: str) -> dict[str, Any]:
        g = _column(rows, a) - _column(rows, b)
        return {**_ratio(g, n), "interval_95": _interval(g, n, rng)}

    out: dict[str, Any] = {
        "catalogues": len(rows),
        "targets": int(n.sum()),
        "particles": PARTICLES,
        "gain_per_target": {
            f"{a}_over_{b}": gain(a, b)
            for a, b in (
                ("all-source", "E0"),
                ("best", "E0"),
                ("best-quarter", "E0"),
                ("best", "best-quarter"),
                ("mean-field", "E0"),
                ("E1", "E0"),
                ("mean-field", "E1"),
                ("best", "E1"),
            )
        },
        "share_of_E0_loss_recovered": {},
    }
    for name in ("best", "best-quarter", "mean-field", "E1"):
        won = _column(rows, name) - _column(rows, "E0")
        out["share_of_E0_loss_recovered"][name] = {
            **_ratio(won, lost),
            "interval_95": _interval(won, lost, rng),
        }
    share = out["share_of_E0_loss_recovered"]
    more = share["best"]["value"] - share["best-quarter"]["value"]
    upper = share["best"]["interval_95"][1]
    out["gate_out_of_reach_of_any_forecaster_on_recorded_rows"] = bool(
        upper < 0.5 and upper + max(more, 0.0) < 0.5
    )
    out["E1_shortfall_put_down_to_its_weights"] = bool(
        out["gain_per_target"]["mean-field_over_E1"]["interval_95"][0] > 0.0
    )
    return out


def summarise_upper(rows: list[dict[str, float]]) -> dict[str, Any]:
    rng = np.random.default_rng(FILTER_SEED)
    won = _column(rows, "best-from-above") - _column(rows, "E0")
    lost, n = _column(rows, "all-source") - _column(rows, "E0"), _column(rows, "n_targets")
    low, high = _interval(won, lost, rng)
    share = {**_ratio(won, lost), "interval_95": [low, high]}
    return {
        "catalogues": len(rows),
        "particles": UPPER_PARTICLES,
        "catalogues_with_a_share_above_one_half": int(np.sum((lost > 0.0) & (won > 0.5 * lost))),
        "gain_per_target_over_E0": {**_ratio(won, n), "interval_95": _interval(won, n, rng)},
        "share_of_E0_loss_recovered": share,
        "gate_out_of_reach_of_any_forecaster_on_recorded_rows": bool(high < 0.5),
    }


HELD_OUT_MODELS = ("E1-fitted", "E1-scales-only", "all-source-fitted", "E1-unfitted", "true")


def summarise_held_out(
    short: list[dict[str, float]], long: list[dict[str, float]]
) -> dict[str, Any]:
    rng = np.random.default_rng(FILTER_SEED)
    out: dict[str, Any] = {}
    for name, rows in (("check_size", short), ("four_times_the_fitted_span", long)):
        n, true = _column(rows, "held_out_n"), _column(rows, "true")
        out[name] = {
            "catalogues": len(rows),
            "mean_fitted_targets": float(_column(rows, "fitted_n").mean()),
            "over_count": {m: _ratio(_column(rows, m), n) for m in HELD_OUT_MODELS},
            "over_true_compensator": {
                m: _ratio(_column(rows, m), true) for m in HELD_OUT_MODELS if m != "true"
            },
            "interval_95_of_E1_fitted": {
                "over_count": _interval(_column(rows, "E1-fitted"), n, rng),
                "over_true_compensator": _interval(_column(rows, "E1-fitted"), true, rng),
            },
            "fitted_values": {
                key: {
                    "mean": float(_column(rows, key).mean()),
                    "standard_deviation": float(_column(rows, key).std(ddof=1)),
                }
                for key in (
                    "eta",
                    "E1-fitted-mu",
                    "E1-fitted-k0",
                    "all-source-fitted-mu",
                    "all-source-fitted-k0",
                )
            },
        }
    out["gate_s1e_repeated"] = _near_one(
        out["check_size"]["over_count"]["E1-fitted"], HELD_OUT_TOLERANCE
    )
    a, b = (out[k]["over_true_compensator"] for k in ("check_size", "four_times_the_fitted_span"))
    fall = a["E1-fitted"]["value"] - b["E1-fitted"]["value"]
    error = math.hypot(a["E1-fitted"]["standard_error"], b["E1-fitted"]["standard_error"])
    exact = a["all-source-fitted"]
    out["excess_put_down_to_fitting_on_few_events"] = {
        "fall_with_four_times_the_span": fall,
        "standard_error": error,
        "all_source_excess": exact["value"] - 1.0,
        "all_source_standard_error": exact["standard_error"],
        "established": bool(
            exact["value"] - 1.0 > Z_LIMIT * exact["standard_error"] and fall > Z_LIMIT * error
        ),
    }
    return out


def summarise_beyond(table: FloatArray) -> dict[str, Any]:
    truth = table[:, 0].sum()

    def against(difference: FloatArray, variance: FloatArray) -> dict[str, float]:
        sample = float(difference.std(ddof=1) * math.sqrt(difference.size) / truth)
        exact = float(math.sqrt(variance.sum()) / truth)
        value = float(difference.sum() / truth)
        return {
            "difference_over_truth": value,
            "sample_standard_error": sample,
            "exact_standard_error": exact,
            "z": value / max(sample, exact) if max(sample, exact) > 0.0 else 0.0,
        }

    n_bands = len(MAGNITUDE_BANDS) - 1
    observed = sum(table[:, 1 + 3 * b] for b in range(n_bands))
    out: dict[str, Any] = {
        "catalogues": int(table.shape[0]),
        "total": against(np.asarray(observed), table[:, -1]),
        "bands": {},
    }
    for b in range(n_bands):
        seen, mean, variance = (table[:, 1 + 3 * b + c] for c in range(3))
        out["bands"][f"bins {MAGNITUDE_BANDS[b]} to {MAGNITUDE_BANDS[b + 1] - 1}"] = {
            **against(seen - mean, variance),
            "observed_over_truth": float(seen.sum() / truth),
            "expected_over_truth": float(mean.sum() / truth),
        }
    worst = max(abs(row["z"]) for row in [out["total"], *out["bands"].values()])
    out["ratio"] = 1.0 + out["total"]["difference_over_truth"]
    out["standard_error"] = max(
        out["total"]["sample_standard_error"], out["total"]["exact_standard_error"]
    )
    out["verdict"] = cap.verdict(out["ratio"] - 1.0, out["standard_error"])
    out["biased"] = bool(worst > Z_LIMIT)
    return out


EXPERIMENTS = ("ceiling", "ceiling-upper", "held-out", "held-out-long", "beyond", "beyond-fresh")


def run_chunk(experiment: str, first: int, count: int, work: Path) -> Path:
    out = work / f"{experiment}-{first:06d}-{count}.json"
    if out.exists():
        return out
    indices = range(first, first + count)
    rows: list[Any]
    if experiment == "ceiling":
        rows = [ceiling_replicate(i) for i in indices]
    elif experiment == "ceiling-upper":
        rows = [upper_replicate(i) for i in indices]
    elif experiment == "held-out":
        rows = [held_out_replicate(i) for i in indices]
    elif experiment == "held-out-long":
        rows = [held_out_replicate(i, factor=LONG_FACTOR) for i in indices]
    else:
        seed = cap.SEED if experiment == "beyond" else FRESH_SEED
        rows = [beyond_replicate(i, seed) for i in indices]
    work.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rows))
    return out


def summarise(work: Path) -> dict[str, Any]:
    rows: dict[str, list[Any]] = {}
    for experiment in EXPERIMENTS:
        seen: list[int] = []
        rows[experiment] = []
        for path in sorted(work.glob(f"{experiment}-[0-9]*.json")):
            first, count = (int(v) for v in path.stem.rsplit("-", 2)[1:])
            seen += range(first, first + count)
            rows[experiment] += json.loads(path.read_text())
        if len(seen) != len(set(seen)):
            msg = f"the chunks of {experiment} overlap"
            raise ValueError(msg)
    out: dict[str, Any] = {
        "label": "SYNTHETIC: simulated catalogues with declared parameters; no observation enters",
        "declared_before_the_runs": DECLARED,
        "seeds": {"check": SEED, "fresh": FRESH_SEED, "filter": FILTER_SEED},
    }
    if rows["ceiling"]:
        out["s2a_ceiling"] = summarise_ceiling(rows["ceiling"])
        # The best forecaster cannot score below plain ETAS on average. If its estimate does, the
        # estimate is what failed, and the verdict drawn from it must not be used.
        gain = out["s2a_ceiling"]["gain_per_target"]["best_over_E0"]
        out["s2a_ceiling"]["best_forecaster_estimate_usable"] = bool(gain["interval_95"][1] > 0.0)
    if rows["ceiling-upper"]:
        out["s2a_ceiling_from_above"] = summarise_upper(rows["ceiling-upper"])
    if rows["held-out"] and rows["held-out-long"]:
        out["s1e_held_out"] = summarise_held_out(rows["held-out"], rows["held-out-long"])
    for key in ("beyond", "beyond-fresh"):
        if rows[key]:
            out[f"adr_0079_{key.replace('-', '_')}"] = summarise_beyond(np.asarray(rows[key]))
    if rows["beyond"] and rows["beyond-fresh"]:
        out["adr_0079_both_sets_pooled_not_declared"] = summarise_beyond(
            np.asarray(rows["beyond"] + rows["beyond-fresh"])
        )
    return out


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n", 1)[0])
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run")
    run.add_argument("--experiment", choices=EXPERIMENTS, required=True)
    run.add_argument("--first", type=int, required=True)
    run.add_argument("--count", type=int, required=True)
    run.add_argument("--work", type=Path, required=True)
    summary = sub.add_parser("summarise")
    summary.add_argument("--work", type=Path, required=True)
    summary.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "run":
        sys.stdout.write(f"{run_chunk(args.experiment, args.first, args.count, args.work)}\n")
        return 0
    text = json.dumps(summarise(args.work), indent=2, sort_keys=True, allow_nan=False)
    args.out.write_text(text + "\n")
    sys.stdout.write(f"SYNTHETIC: wrote {args.out}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
