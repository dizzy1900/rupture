"""C1, C2 and C3: the simple ways to let ETAS-I adapt, in the recorded-event score (ADR-0101).

Each is a base model (E1 or E2 of :mod:`rupture.scoring.recorded_event`) with one adaptive device
and no state per event (``docs/FORECASTER_DESIGN.md`` section 4.3). With ``R(t, x)`` the base's
triggered rate and ``v_j`` source ``j``'s part of it:

``C1`` periodic refit
    ``a_b mu(x) + b_b R(t, x)``: at the start of each window the two factors that maximise the score
    of everything from the first day to that instant.
``C2`` one global multiplier
    ``mu(x) + G(t) R(t, x)``, ``G = (1 + psi N) / (1 + psi L)``. ``N`` counts the events so far
    credited to triggering, ``L`` the recordable triggered events the base expected. Both fade once
    a day.
``C3`` a regional multiplier
    ``mu(x) + sum_j M_j v_j(t, x)``. ``M_j`` is fixed when source ``j`` is born, from the same ratio
    over its neighbourhood as it stood at the last 00:00.

**One pass does for C1 and C2.** They move only the sums ``R`` and their integrals, so any number of
values of ``psi``, half-life and scale can be tried after one pair pass of the base. C3 needs each
pair again for every new set of multipliers.

**No look-ahead, in any bit.** Everything at ``t`` comes from rows strictly before it, by array
operations whose shape no later row can change, as in the engine. The background map and the other
parameters of the base are the caller's: a map whose cutoff lies after ``t`` is a fit.

**What is not here**: the filter (RP-ETAS-I), a simulator, and any reading of a catalogue.
"""

from __future__ import annotations

import math
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field

import numpy as np
import numpy.typing as npt

from rupture.domain.fixed_blocks import in_fixed_blocks
from rupture.domain.recorded_events import BinnedMagnitudeLaw, LevelSteps
from rupture.scoring.recorded_event.background import _exponents
from rupture.scoring.recorded_event.fast import omori_modes, pair_rates, swept_masses, swept_rates
from rupture.scoring.recorded_event.geometry import RegionGeometry
from rupture.scoring.recorded_event.kernels import (
    branching_ratio,
    omori_cdf,
    omori_normaliser,
)
from rupture.scoring.recorded_event.model import IntensityModel
from rupture.scoring.recorded_event.score import (
    NS_PER_DAY,
    EngineOptions,
    RecordedCatalogue,
    ScoreTable,
    _background_at,
    _build_sources,
    _check_background,
    _check_read_limit,
    _check_rows,
    _check_windows,
    _pieces,
    _positions,
    _source_weights,
    _Sources,
    source_kernel_mass,
)

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]

BRANCHING_LIMIT = 0.98
"""Section 6 item 7 of the design: ``n_br`` times any multiplier stays at or below this."""
LOWEST, HIGHEST = 0.25, 4.0
"""Section 4.4's clip on ``M``. The upper end is also held by :data:`BRANCHING_LIMIT`."""
FAST = EngineOptions(method="fast")
_NO_SOURCE = np.iinfo(np.int64).max // 2


@dataclass(frozen=True)
class Problem:
    """What a comparator is run on: rows, law, curve, region, windows, first day of its state.

    ``windows`` are what is scored, in days. The state begins at ``first_day``, at or before them.
    """

    catalogue: RecordedCatalogue
    law: BinnedMagnitudeLaw
    steps: LevelSteps
    geometry: RegionGeometry
    windows: tuple[tuple[float, float], ...]
    first_day: float

    def __post_init__(self) -> None:
        if not self.windows or self.first_day > self.windows[0][0]:
            msg = "the state has to begin at or before the first window"
            raise ValueError(msg)
        if any(a[1] != b[0] for a, b in zip(self.windows[:-1], self.windows[1:], strict=True)):
            msg = "the windows have to follow one another without a gap"
            raise ValueError(msg)
        if self.first_day != math.floor(self.first_day):
            msg = "the state begins at 00:00: first_day is a whole day"
            raise ValueError(msg)

    @property
    def span(self) -> tuple[float, float]:
        return self.first_day, self.windows[-1][1]


@dataclass(frozen=True)
class Pass:
    """One pair pass of the base model over the whole span, and its integrals piece by piece."""

    base: IntensityModel
    problem: Problem
    options: EngineOptions
    sources: _Sources
    source_mass: FloatArray
    branching: float
    target_row: IntArray
    target_ns: IntArray
    target_days: FloatArray
    background: FloatArray
    """``mu(x)`` at each target."""
    triggered: FloatArray
    """``R(t, x)`` at each target."""
    triggered_in_time: FloatArray
    """``R`` integrated over the region, at each target's instant."""
    piece_start: FloatArray
    piece_end: FloatArray
    piece_level: IntArray
    piece_background: FloatArray
    piece_triggered: FloatArray
    """Integrals over each piece, before thinning. Pieces end at rows, days, windows and levels."""

    @property
    def thinning(self) -> FloatArray:
        return self.problem.law.tail()


def prepare(
    base: IntensityModel,
    problem: Problem,
    *,
    options: EngineOptions = FAST,
    in_sample: bool = False,
    pairs: bool = True,
) -> Pass:
    """The pass that C1 and C2 need, checked as :func:`~.score.evaluate` checks its own.

    ``in_sample`` as there: the base's map may hold events of the span. ``pairs=False`` leaves the
    pair sum out, for C3, which does its own.
    """
    catalogue, law, geometry = problem.catalogue, problem.law, problem.geometry
    lo, hi = problem.span
    whole = _check_windows([(lo, hi)], problem.steps)
    _check_read_limit(catalogue, whole)
    _check_rows(catalogue, law, problem.steps, geometry, hi)
    scored = np.array([problem.windows[0], (lo, hi)])
    _check_background(base, catalogue, scored[:1], mode="exact", in_sample=in_sample)
    p = base.parameters
    branching = branching_ratio(p, law.probabilities(), law.delta_m)
    if not branching < BRANCHING_LIMIT:
        msg = f"{base.name} has a branching ratio of {branching:.3f}, not below {BRANCHING_LIMIT}"
        raise ValueError(msg)
    chosen, omega = _source_weights(base, catalogue, law, None, None)
    mass = source_kernel_mass(p, catalogue, law, geometry, options)
    rows = np.flatnonzero(chosen & (catalogue.days < hi))
    src = _build_sources(
        base, catalogue, law, geometry, omega=omega, rows=rows, mass=mass, cut_multiplier=None
    )
    targets = np.flatnonzero(
        catalogue.in_domain() & (catalogue.days >= lo) & (catalogue.days < hi)
    ).astype(np.int64)
    days, ns = catalogue.days[targets], catalogue.time_ns[targets]
    smoothed = _background_at(base, catalogue, targets, geometry, options)
    background = np.full(targets.size, p.mu) if smoothed is None else p.mu * smoothed[0]
    modes = omori_modes(p, step=options.omori_step)
    if pairs:
        triggered = pair_rates(
            ns, _positions(catalogue.lon[targets], catalogue.lat[targets], geometry),
            src.ns, src.xyz, src.delta, src.spatial_amplitude, parameters=p,
            earth_radius_km=geometry.earth_radius_km, target_block=options.target_block,
            source_block=options.source_block,
            blocks=range(math.ceil(targets.size / options.target_block)),
        )  # fmt: skip
        in_time = swept_rates(ns, src.ns, src.temporal_amplitude * omori_normaliser(p), modes)
    else:
        triggered = in_time = np.full(targets.size, np.nan)

    cuts = np.concatenate((_midnights(lo, hi), np.ravel(problem.windows), days, [lo, hi]))
    start, end, level = _cut(problem, np.unique(cuts))
    return Pass(
        base=base, problem=problem, options=options, sources=src, source_mass=mass,
        branching=branching, target_row=targets, target_ns=ns, target_days=days,
        background=background, triggered=triggered, triggered_in_time=in_time,
        piece_start=start, piece_end=end, piece_level=level,
        piece_background=p.mu * geometry.area_km2() * (end - start),
        piece_triggered=swept_masses(start, end, src.days, src.expected_offspring, modes),
    )  # fmt: skip


def _midnights(lo: float, hi: float) -> FloatArray:
    return np.arange(math.ceil(lo), math.ceil(hi), dtype=np.float64)


def _cut(problem: Problem, cuts: FloatArray) -> tuple[FloatArray, FloatArray, IntArray]:
    """The span cut at ``cuts`` and wherever the level changes."""
    windows = np.stack((cuts[:-1], cuts[1:]), axis=1)
    start, end, level, _ = _pieces(problem.steps, windows)
    return start, end, level


# --------------------------------------------------------------------------- what comes out
@dataclass(frozen=True)
class Adapted:
    """A comparator's score table, and the multiplier behind every number in it."""

    table: ScoreTable
    background_factor: FloatArray
    """What ``mu(x)`` was multiplied by at each scored target."""
    triggered_factor: FloatArray
    """What ``R`` was multiplied by at each scored target. NaN for C3, which has one per source."""
    at_limit: float
    """Share of windows (C1), days (C2) or sources born in the span (C3) held at the upper limit."""
    piece_spent: FloatArray
    """The thinned compensator of each piece of the pass (:attr:`Pass.piece_end`)."""
    at_floor: float = 0.0
    source_factor: FloatArray = field(default_factory=lambda: np.empty(0))
    """C3 only: ``M_j`` per catalogue row, 1 for a row that is no source."""


def _table(  # noqa: PLR0917 - the pass, then what the comparator made of it
    made: Pass,
    name: str,
    rate: FloatArray,
    rate_in_time: FloatArray,
    background: FloatArray,
    triggered: FloatArray,
) -> ScoreTable:
    """The engine's own table for the scored windows, from values over the whole span."""
    problem, catalogue, law = made.problem, made.problem.catalogue, made.problem.law
    w = np.asarray(problem.windows, dtype=np.float64)
    scored = made.target_days >= w[0, 0]
    rows = made.target_row[scored]
    levels = law.top_level + 1
    middle = 0.5 * (made.piece_start + made.piece_end)
    inside = middle > w[0, 0]
    window = np.searchsorted(w[:, 0], middle[inside], side="right") - 1
    by_level = np.zeros((2, w.shape[0], levels), dtype=np.float64)
    for k, values in enumerate((background, triggered)):
        np.add.at(by_level[k], (window, made.piece_level[inside]), values[inside])
    thinning = law.tail()
    bins, level = catalogue.bin_index[rows], catalogue.level[rows]
    with np.errstate(divide="ignore"):
        log_pmf = np.log(law.probabilities())
    return ScoreTable(
        model=name,
        dataset=catalogue.dataset,
        mode="exact",
        windows=w,
        target_row=rows,
        target_window=(np.searchsorted(w[:, 0], made.target_days[scored], side="right") - 1).astype(
            np.int64
        ),
        target_level=level,
        target_bin=bins,
        log_rate=in_fixed_blocks(np.log, rate)[scored],
        log_temporal_rate=in_fixed_blocks(np.log, rate_in_time)[scored],
        log_mark=log_pmf[bins] - np.log(thinning)[level],
        thinning=thinning,
        exposure_by_level=by_level[0] + by_level[1],
        background_exposure_by_level=by_level[0],
        max_source_weight=float(made.sources.weight.max(initial=1.0)),
        heavy_weight_share=float("nan"),
        n_sources=int(made.sources.row.size),
    )


# --------------------------------------------------------------------------- C1
def best_scales(
    background: FloatArray,
    triggered: FloatArray,
    spent_background: float,
    spent_triggered: float,
    *,
    most: float = math.inf,
) -> tuple[float, float]:
    """The factors ``a`` and ``b <= most`` that maximise
    ``sum ln(a * background + b * triggered) - a * spent_background - b * spent_triggered``.

    The score is concave in them. At the maximum ``a * spent_background + b * spent_triggered`` is
    the number of targets, so one unknown is left: the share ``s`` of the expected count that is
    background. Its score is concave in ``s``; bisection on the slope finds it, ends included.
    """
    n = background.size
    if n == 0 or spent_background <= 0.0 or spent_triggered <= 0.0:
        return 1.0, min(1.0, most)
    x, y = background / spent_background, triggered / spent_triggered

    def slope(s: float) -> float:
        return float(np.sum((x - y) / (s * x + (1.0 - s) * y)))

    low, high = 1e-9, 1.0 - 1e-9
    if slope(low) <= 0.0:
        share = low
    elif slope(high) >= 0.0:
        share = high
    else:
        for _ in range(60):
            share = 0.5 * (low + high)
            low, high = (share, high) if slope(share) > 0.0 else (low, share)
        share = 0.5 * (low + high)
    a, b = share * n / spent_background, (1.0 - share) * n / spent_triggered
    if b <= most:
        return a, b
    # ``b`` is held: sum of background / (a * background + most * triggered) = spent_background.
    held = most * triggered

    def left(a: float) -> float:
        return float(np.sum(background / (a * background + held))) - spent_background

    low, high = 1e-12, n / spent_background
    if left(low) <= 0.0:
        return low, most
    for _ in range(80):
        a = 0.5 * (low + high)
        low, high = (a, high) if left(a) > 0.0 else (low, a)
    return 0.5 * (low + high), most


def periodic_refit(made: Pass, *, refit: bool = True, name: str = "C1") -> Adapted:
    """C1. Each window begins with a refit; ``refit=False`` leaves the base as it is."""
    w = np.asarray(made.problem.windows, dtype=np.float64)
    q = made.thinning[made.piece_level]
    a, b = np.ones(w.shape[0]), np.ones(w.shape[0])
    most = BRANCHING_LIMIT / made.branching
    for k, boundary in enumerate(w[:, 0].tolist() if refit else []):
        n = int(np.searchsorted(made.target_days, boundary, side="left"))
        many = int(np.searchsorted(made.piece_start, boundary, side="left"))
        spent = [
            math.fsum((q[:many] * piece[:many]).tolist())
            for piece in (made.piece_background, made.piece_triggered)
        ]
        a[k], b[k] = best_scales(
            made.background[:n], made.triggered[:n], spent[0], spent[1], most=most
        )
    of_target = np.maximum(np.searchsorted(w[:, 0], made.target_days, side="right") - 1, 0)
    of_piece = np.maximum(
        np.searchsorted(w[:, 0], 0.5 * (made.piece_start + made.piece_end), side="right") - 1, 0
    )
    area = made.base.parameters.mu * made.problem.geometry.area_km2()
    table = _table(
        made, name,
        a[of_target] * made.background + b[of_target] * made.triggered,
        a[of_target] * area + b[of_target] * made.triggered_in_time,
        a[of_piece] * made.piece_background,
        b[of_piece] * made.piece_triggered,
    )  # fmt: skip
    scored = made.target_days >= w[0, 0]
    return Adapted(
        table=table,
        background_factor=a[of_target][scored],
        triggered_factor=b[of_target][scored],
        piece_spent=q * (a[of_piece] * made.piece_background + b[of_piece] * made.piece_triggered),
        at_limit=float(np.mean(b >= most)),
    )


# --------------------------------------------------------------------------- C2
@dataclass(frozen=True, slots=True)
class GlobalMultiplier:
    """C2's two parameters: ``psi`` per event, and the half-life of its memory in days."""

    psi: float
    half_life: float

    def __post_init__(self) -> None:
        if not (self.psi >= 0.0 and self.half_life > 0.0 and math.isfinite(self.psi)):
            msg = f"need psi >= 0 and a positive half-life, got {self}"
            raise ValueError(msg)


@dataclass(frozen=True, slots=True)
class Scales:
    """Factors on the base's ``mu0`` and ``kappa0``, for a fit that moves them."""

    background: float = 1.0
    triggered: float = 1.0


ONE = Scales()


@dataclass(frozen=True)
class _Schedule:
    """The span as a list of steps, for the sequential loop of C2."""

    midnight: list[bool]
    exposure: list[float]
    """Recordable triggered events of the base in each piece."""
    first_target: list[int]
    stop_target: list[int]


def _schedule(made: Pass) -> _Schedule:
    start = made.piece_start
    return _Schedule(
        midnight=(start == np.floor(start)).tolist(),
        exposure=(made.piece_triggered * made.thinning[made.piece_level]).tolist(),
        first_target=np.searchsorted(made.target_days, start, side="left").tolist(),
        stop_target=np.searchsorted(made.target_days, start, side="right").tolist(),
    )


def _run_global(
    made: Pass, c2: GlobalMultiplier, scales: Scales, plan: _Schedule
) -> tuple[FloatArray, FloatArray, float]:
    """``G`` just before each target, its mean over each piece, and how often the limit bound."""
    psi, fade = c2.psi, 2.0 ** (-1.0 / c2.half_life)
    limit = BRANCHING_LIMIT / (made.branching * scales.triggered)
    ground = (scales.background * made.background).tolist()
    triggered = (scales.triggered * made.triggered).tolist()
    ns = made.target_ns.tolist()
    at_target = np.ones(len(ns), dtype=np.float64)
    in_piece = np.ones(len(plan.exposure), dtype=np.float64)
    seen = before = expected = 0.0
    last_ns, today, held, days = -1, 1.0, 0, 0
    for i, exposure in enumerate(plan.exposure):
        if plan.midnight[i]:
            seen, before, expected = seen * fade, before * fade, expected * fade
            now = (1.0 + psi * seen) / (1.0 + psi * expected)
            today = min(1.0, limit / now)
            held += today < 1.0
            days += 1
        for k in range(plan.first_target[i], plan.stop_target[i]):
            if ns[k] != last_ns:  # rows at one instant do not see each other
                before, last_ns = seen, ns[k]
            factor = today * (1.0 + psi * before) / (1.0 + psi * expected)
            at_target[k] = factor
            part = factor * triggered[k]
            seen += part / (ground[k] + part)
        step = scales.triggered * exposure
        if psi > 0.0 and step > 0.0:
            growth = math.log1p(psi * step / (1.0 + psi * expected)) / (psi * step)
            in_piece[i] = today * (1.0 + psi * seen) * growth
        else:
            in_piece[i] = today * (1.0 + psi * seen) / (1.0 + psi * expected)
        expected += step
    return at_target, in_piece, held / max(days, 1)


def global_multiplier(
    made: Pass, c2: GlobalMultiplier, *, scales: Scales = ONE, name: str = "C2"
) -> Adapted:
    """C2 at given parameters."""
    if not made.branching * scales.triggered < BRANCHING_LIMIT:
        msg = "the scaled base has too high a branching ratio"
        raise ValueError(msg)
    at_target, in_piece, held = _run_global(made, c2, scales, _schedule(made))
    a, b = scales.background, scales.triggered * at_target
    area = made.base.parameters.mu * made.problem.geometry.area_km2()
    table = _table(
        made, name,
        a * made.background + b * made.triggered,
        a * area + b * made.triggered_in_time,
        a * made.piece_background,
        scales.triggered * in_piece * made.piece_triggered,
    )  # fmt: skip
    scored = made.target_days >= made.problem.windows[0][0]
    return Adapted(
        table=table,
        background_factor=np.full(int(scored.sum()), a),
        triggered_factor=b[scored],
        piece_spent=made.thinning[made.piece_level]
        * (a * made.piece_background + scales.triggered * in_piece * made.piece_triggered),
        at_limit=held,
    )


class GlobalObjective:
    """C2's score over the scored windows for any parameters, without another pair pass."""

    def __init__(self, made: Pass) -> None:
        self.made, self.plan = made, _schedule(made)
        self.scored = made.target_days >= made.problem.windows[0][0]
        self.inside = made.piece_start >= made.problem.windows[0][0]
        self.exposure = np.asarray(self.plan.exposure)
        self.ground_spent = float(
            np.sum((made.piece_background * made.thinning[made.piece_level])[self.inside])
        )

    def __call__(self, c2: GlobalMultiplier, scales: Scales = ONE) -> float:
        """``sum ln Lambda - C``. Minus infinity where the scaled base breaks the limit."""
        made = self.made
        if not made.branching * scales.triggered < BRANCHING_LIMIT:
            return -math.inf
        at_target, in_piece, _ = _run_global(made, c2, scales, self.plan)
        rate = scales.background * made.background + scales.triggered * at_target * made.triggered
        spent = scales.background * self.ground_spent + scales.triggered * float(
            np.sum((in_piece * self.exposure)[self.inside])
        )
        return float(np.sum(np.log(rate[self.scored]))) - spent


# --------------------------------------------------------------------------- C3
@dataclass(frozen=True, slots=True)
class RegionalMultiplier:
    """C3's three parameters: ``psi`` per event, a length in kilometres, a half-life in days."""

    psi: float
    length: float
    half_life: float

    def __post_init__(self) -> None:
        if not (self.psi >= 0.0 and self.length > 0.0 and self.half_life > 0.0):
            msg = f"need psi >= 0, a positive length and a positive half-life, got {self}"
            raise ValueError(msg)


@dataclass(frozen=True, slots=True)
class RegionalOptions:
    """Array shapes of C3's loop. Results depend on them by rounding only."""

    target_block: int = 8
    source_block: int = 512
    keep_pairs_below: int = 150_000_000
    """Bytes. Pair values are kept between evaluations if they need less, and made again if not."""


@dataclass(frozen=True)
class _Day:
    """What happens from one 00:00 to the next, for a day with a target or a new source."""

    midnight: float
    born: IntArray
    """Sources born this day (places in the source list)."""
    targets: IntArray


class RegionalPass:
    """C3 for any parameters, on the pass of its base."""

    def __init__(
        self,
        base: IntensityModel,
        problem: Problem,
        *,
        options: EngineOptions = FAST,
        blocks: RegionalOptions | None = None,
        in_sample: bool = False,
    ) -> None:
        self.made = prepare(base, problem, options=options, in_sample=in_sample, pairs=False)
        self.blocks = blocks or RegionalOptions()
        made, src, (lo, _) = self.made, self.made.sources, problem.span
        self.p = base.parameters
        self.modes = omori_modes(self.p, step=options.omori_step)
        catalogue, geometry = problem.catalogue, problem.geometry
        self.target_xyz = _positions(
            catalogue.lon[made.target_row], catalogue.lat[made.target_row], geometry
        )
        day_of_source = np.floor(src.days)
        day_of_target = np.floor(made.target_days)
        self.first_born = int(np.searchsorted(src.days, lo, side="left"))
        days = np.unique(np.concatenate((day_of_source[self.first_born :], day_of_target)))
        self.days = [
            _Day(
                float(d),
                np.arange(*np.searchsorted(day_of_source, [d, d + 1.0])),
                np.arange(*np.searchsorted(day_of_target, [d, d + 1.0])),
            )
            for d in days.tolist()
        ]
        for day in self.days:  # the first day is whole, so none begins before the span
            assert day.midnight >= lo
        self._pairs: list[list[FloatArray]] | None = None
        size = sum(
            math.ceil(d.targets.size / self.blocks.target_block)
            * self._source_blocks(d)
            * self.blocks.target_block
            * self.blocks.source_block
            * 8
            for d in self.days
        )
        self.keeps_pairs = size < self.blocks.keep_pairs_below
        kept = 8 * src.days.size * (len(self.days) + 1)
        self._exposure: list[FloatArray] | None = (
            list(self._exposures(lo, self.midnights))
            if kept < self.blocks.keep_pairs_below
            else None
        )

    # ---- what does not depend on C3's parameters
    def _source_blocks(self, day: _Day) -> int:
        if not day.targets.size:
            return 0
        last = self.made.target_ns[day.targets[-1]]
        many = int(np.searchsorted(self.made.sources.ns, last, side="left"))
        return math.ceil(many / self.blocks.source_block)

    @property
    def midnights(self) -> list[float]:
        return [d.midnight for d in self.days]

    def _exposures(self, since: float, instants: Sequence[float]) -> Iterator[FloatArray]:
        """``L_j`` from ``since`` to each instant in turn, for the sources born before it.

        In units of the base's productivity. The Omori density is the engine's sum of exponentials
        ``w_m exp(-r_m u)``: for a source older than the interval, ``S[m, j] = exp(-r_m (a - t_j))``
        carries all that its age matters, and the thinning is integrated once per mode for all of
        them. A source born inside the interval is done piece by piece in closed form.
        """
        src, thinning, modes = self.made.sources, self.made.thinning, self.modes
        total = np.zeros(src.days.size, dtype=np.float64)
        old = int(np.searchsorted(src.days, since, side="left"))
        state = np.zeros((len(modes), src.days.size), dtype=np.float64)
        state[:, :old] = np.exp(-modes.rate[:, None] * (since - src.days[None, :old]))
        a = since
        for b in instants:
            if b > a:
                start, end, level = _cut(self.made.problem, np.array([a, b]))
                q = thinning[level]
                part = -np.expm1(-modes.rate[:, None] * (end - start)[None, :])
                part *= np.exp(-modes.rate[:, None] * (start - a)[None, :]) * q[None, :]
                spent = part.sum(axis=1) * modes.weight / modes.rate
                grown = np.zeros(old, dtype=np.float64)
                for m, value in enumerate(spent.tolist()):
                    grown += value * state[m, :old]
                now = int(np.searchsorted(src.days, b, side="left"))
                young = src.days[old:now]
                late = omori_cdf(self.p, np.maximum(end[:, None] - young[None, :], 0.0))
                early = omori_cdf(self.p, np.maximum(start[:, None] - young[None, :], 0.0))
                total = total.copy()
                total[:old] += src.expected_offspring[:old] * grown
                total[old:now] = src.expected_offspring[old:now] * (
                    (late - early) * q[:, None]
                ).sum(axis=0)
                state[:, :old] *= np.exp(-modes.rate * (b - a))[:, None]
                state[:, old:now] = np.exp(-modes.rate[:, None] * (b - young[None, :]))
                old, a = now, b
            yield total

    def _pair_values(self, rows: IntArray, block: int) -> FloatArray:
        """``v_j`` at the targets ``rows`` for one block of sources, zero for one not yet born."""
        sb, src, p = self.blocks.source_block, self.made.sources, self.p
        begin = block * sb
        have = min(src.ns.size - begin, sb)
        ns = np.full(sb, _NO_SOURCE, dtype=np.int64)
        xyz, delta, size = np.zeros((sb, 3)), np.ones(sb), np.zeros(sb)
        ns[:have] = src.ns[begin : begin + have]
        xyz[:have] = src.xyz[begin : begin + have]
        delta[:have] = src.delta[begin : begin + have]
        size[:have] = src.spatial_amplitude[begin : begin + have]
        gap = self.made.target_ns[rows][:, None] - ns[None, :]
        earlier = gap > 0
        u = np.where(earlier, gap, np.int64(NS_PER_DAY)) / NS_PER_DAY
        # ``_exponents`` with sigma = 1 / sqrt(2) is the squared distance.
        r2 = _exponents(
            self.target_xyz[rows], xyz, math.sqrt(0.5), self.made.problem.geometry.earth_radius_km
        )
        value = np.exp(
            -u / p.tau
            - (1.0 + p.omega) * np.log(u + p.c)
            - (1.0 + p.rho) * np.log(r2 + delta[None, :])
        )
        return np.asarray(np.where(earlier, value * size[None, :], 0.0), dtype=np.float64)

    def _target_blocks(self, day: _Day) -> Iterator[tuple[IntArray, int]]:
        """Targets of a day, always ``target_block`` at once, a short block filled up."""
        tb = self.blocks.target_block
        for begin in range(0, day.targets.size, tb):
            rows = day.targets[begin : begin + tb]
            yield np.concatenate((rows, np.full(tb - rows.size, rows[0]))), rows.size

    def _pairs_of(self, number: int, day: _Day) -> Iterator[FloatArray]:
        for rows, _ in self._target_blocks(day):
            for block in range(self._source_blocks(day)):
                yield self._pair_values(rows, block)

    def _day_pairs(self, number: int, day: _Day) -> Iterator[FloatArray]:
        if not self.keeps_pairs:
            return self._pairs_of(number, day)
        if self._pairs is None:
            self._pairs = [list(self._pairs_of(k, d)) for k, d in enumerate(self.days)]
        return iter(self._pairs[number])

    # ---- the field
    def _field(  # noqa: PLR0917 - the state, then the parameters
        self,
        day: _Day,
        seen: FloatArray,
        expected: FloatArray,
        c3: RegionalMultiplier,
        scale: float,
        limits: tuple[float, float],
    ) -> FloatArray:
        """``M`` for the sources born this day, from the state at its 00:00."""
        src, sb = self.made.sources, self.blocks.source_block
        tb, radius = self.blocks.target_block, self.made.problem.geometry.earth_radius_km
        many = int(np.searchsorted(src.days, day.midnight, side="left"))
        fade = in_fixed_blocks(
            lambda t: np.exp2(-(day.midnight - t) / c3.half_life), src.days[:many], pad=day.midnight
        )
        counted, hoped = fade * seen[:many], scale * fade * expected[:many]
        out = np.empty(day.born.size, dtype=np.float64)
        for begin in range(0, day.born.size, tb):
            rows = day.born[begin : begin + tb]
            place = src.xyz[np.concatenate((rows, np.full(tb - rows.size, rows[0])))]
            above, below = np.zeros(tb), np.zeros(tb)
            for first in range(0, many, sb):
                have = min(many - first, sb)
                xyz, n, e = np.zeros((sb, 3)), np.zeros(sb), np.zeros(sb)
                xyz[:have] = src.xyz[first : first + have]
                n[:have], e[:have] = counted[first : first + have], hoped[first : first + have]
                near = np.exp(-_exponents(place, xyz, c3.length, radius))
                above += (near * n[None, :]).sum(axis=1)
                below += (near * e[None, :]).sum(axis=1)
            ratio = (1.0 + c3.psi * above) / (1.0 + c3.psi * below)
            out[begin : begin + tb] = np.clip(ratio, *limits)[: rows.size]
        return out

    def multipliers(
        self, c3: RegionalMultiplier, scales: Scales = ONE
    ) -> tuple[FloatArray, FloatArray, tuple[float, float]]:
        """``M`` per source, the rate at each target, and the limits ``M`` was held to."""
        made, src, sb = self.made, self.made.sources, self.blocks.source_block
        if not made.branching * scales.triggered < BRANCHING_LIMIT:
            msg = "the scaled base has too high a branching ratio"
            raise ValueError(msg)
        limits = (LOWEST, min(HIGHEST, BRANCHING_LIMIT / (made.branching * scales.triggered)))
        blocks = math.ceil(src.days.size / sb)
        m = np.ones(blocks * sb, dtype=np.float64)
        seen = np.zeros(blocks * sb, dtype=np.float64)
        rate = scales.background * made.background
        exposures = (
            iter(self._exposure)
            if self._exposure is not None
            else self._exposures(self.made.problem.first_day, self.midnights)
        )
        for number, day in enumerate(self.days):
            expected = next(exposures)
            if day.born.size and c3.psi > 0.0:
                m[day.born] = self._field(day, seen, expected, c3, scales.triggered, limits)
            pairs = self._day_pairs(number, day)
            many = self._source_blocks(day)
            for rows, real in self._target_blocks(day):
                parts, total = [], np.zeros(rows.size, dtype=np.float64)
                for block in range(many):
                    part = next(pairs) * m[None, block * sb : (block + 1) * sb]
                    total += part.sum(axis=1)
                    parts.append(part)
                whole = rate[rows] + scales.triggered * total
                share = np.where(np.arange(rows.size) < real, scales.triggered / whole, 0.0)
                for block, part in enumerate(parts):
                    seen[block * sb : (block + 1) * sb] += (part * share[:, None]).sum(axis=0)
                rate[rows[:real]] = whole[:real]
        return m[: src.days.size], rate, limits

    def score(self, c3: RegionalMultiplier, scales: Scales = ONE) -> float:
        """``sum ln Lambda - C`` over the scored windows. Minus infinity past the limit."""
        made, (first, _) = self.made, self.made.problem.windows[0]
        if not made.branching * scales.triggered < BRANCHING_LIMIT:
            return -math.inf
        m, rate, _ = self.multipliers(c3, scales)
        q, inside = made.thinning[made.piece_level], made.piece_start >= first
        spent = float(np.sum((q * made.piece_background)[inside]))
        grown = self._grown_since(first)
        return (
            float(np.sum(np.log(rate[made.target_days >= first])))
            - scales.background * spent
            - scales.triggered * float(np.sum(m * grown))
        )

    def _grown_since(self, first: float) -> FloatArray:
        """``L_j`` over the scored windows alone."""
        held: dict[float, FloatArray] = self.__dict__.setdefault("_grown", {})
        if first not in held:
            instants = [d for d in self.midnights if d > first]
            for total in self._exposures(first, [*instants, self.made.problem.span[1]]):
                held[first] = total
        return held[first]

    def run(self, c3: RegionalMultiplier, *, scales: Scales = ONE, name: str = "C3") -> Adapted:
        """C3 at given parameters, with the engine's table."""
        made, src, p = self.made, self.made.sources, self.p
        m, rate, limits = self.multipliers(c3, scales)
        modes = omori_modes(p, step=made.options.omori_step)
        b, area = scales.triggered, scales.background * p.mu * made.problem.geometry.area_km2()
        in_time = swept_rates(
            made.target_ns, src.ns, b * m * src.temporal_amplitude * omori_normaliser(p), modes
        )
        grown = swept_masses(
            made.piece_start, made.piece_end, src.days, b * m * src.expected_offspring, modes
        )
        table = _table(
            made, name, rate, area + in_time, scales.background * made.piece_background, grown
        )
        scored = made.target_days >= made.problem.windows[0][0]
        born = m[self.first_born :]
        per_row = np.ones(len(made.problem.catalogue), dtype=np.float64)
        per_row[src.row] = m
        return Adapted(
            table=table,
            background_factor=np.full(int(scored.sum()), scales.background),
            triggered_factor=np.full(int(scored.sum()), np.nan),
            piece_spent=made.thinning[made.piece_level]
            * (scales.background * made.piece_background + grown),
            at_limit=float(np.mean(born >= limits[1])) if born.size else 0.0,
            at_floor=float(np.mean(born <= limits[0])) if born.size else 0.0,
            source_factor=per_row,
        )


__all__ = [
    "BRANCHING_LIMIT",
    "Adapted",
    "GlobalMultiplier",
    "GlobalObjective",
    "Pass",
    "Problem",
    "RegionalMultiplier",
    "RegionalOptions",
    "RegionalPass",
    "Scales",
    "best_scales",
    "global_multiplier",
    "periodic_refit",
    "prepare",
]
