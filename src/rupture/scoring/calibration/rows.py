"""SYNTHETIC. One batch of every stage 1 row, as counts.

A batch is 50 replicate schedules (1 000 windows for IMP-1). It draws its observations and its
reference sets from streams seeded by the frozen file's blob hash, the row, the configuration, the
batch number and a purpose, so the counts of a batch do not depend on what ran before it.

The functions return ``{metric: count}``. No limit is applied here: judging is
:mod:`rupture.scoring.calibration.judge`.
"""

from __future__ import annotations

import base64
import math
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from functools import cached_property

import numpy as np
from numpy.typing import NDArray
from scipy.special import ndtri

from rupture.scoring import rank
from rupture.scoring.calibration import candidates as cand
from rupture.scoring.calibration.bed_i import (
    CountLaw,
    ScheduleLaw,
    count_pmf,
    law_of_mean,
    simulate_counts,
)
from rupture.scoring.calibration.frozen import Frozen, factor

IntArray = NDArray[np.int64]
FloatArray = NDArray[np.float64]
BoolArray = NDArray[np.bool_]
Counts = dict[str, int | str | list[int]]

BATCH = 50
WINDOWS_PER_IMP1_BATCH = 1000
POWER_SCHEDULES = 2000
FAMILY_POOL = 20_000
ONE_LAW_POOL = 100_000
FAMILY_REACH = 14
"""The family spans ``j = -14 .. 14`` lattice steps about the baseline's total."""

_SIDE = rank.DEFAULT_ALPHA / (2 * rank.N_COMPONENTS)
_IMP1_SLICE = 20


@dataclass(frozen=True, slots=True)
class Config:
    exponents: str
    bed: str
    n_windows: int
    level: str

    @property
    def slug(self) -> str:
        return f"{self.exponents}/{self.bed}/W{self.n_windows}/{self.level}"


@dataclass(frozen=True)
class Streams:
    """The random streams of one batch of one row."""

    frozen: Frozen
    row: str
    config: Config
    batch: int

    def open(self, purpose: str) -> np.random.Generator:
        return self.frozen.generator(self.row, self.config.slug, self.batch, purpose)


@dataclass(frozen=True)
class Components:
    """Which component rejects, per schedule."""

    location_low: BoolArray
    location_high: BoolArray
    dispersion_low: BoolArray
    dispersion_high: BoolArray
    single: BoolArray

    @property
    def location(self) -> BoolArray:
        return self.location_low | self.location_high

    @property
    def dispersion(self) -> BoolArray:
        return self.dispersion_low | self.dispersion_high

    @property
    def total(self) -> BoolArray:
        return self.location | self.dispersion | self.single


class LawBatch:
    """One law's reference sets for one batch, and the tests that rank schedules in them."""

    def __init__(
        self,
        streams: Streams,
        name: str,
        law: ScheduleLaw,
        *,
        pool_size: int = ONE_LAW_POOL,
        signs: Mapping[str, IntArray] | None = None,
        region: str = "",
    ) -> None:
        self.streams, self.name, self.law = streams, name, law
        self.signs, self.region = signs, region
        self.pool_size = pool_size
        n_windows = streams.config.n_windows
        self.size = streams.frozen.reference_size(streams.config.level, n_windows)
        self.single_on = rank.single_window_available(self.size, n_windows)
        self.reference = rank.CountReference(
            law.reference_histogram(self.size, self._open("reference"))
        )

    def _open(self, purpose: str) -> np.random.Generator:
        return self.streams.open(f"{purpose}:{self.name}{self.region}")

    @cached_property
    def _extension(self) -> IntArray:
        further = self.streams.frozen.extended_size(self.streams.config.n_windows) - self.size
        return self.law.reference_histogram(further, self._open("extension"))

    @cached_property
    def _packed(self) -> IntArray:
        return self.reference.packed_values()

    @cached_property
    def pool(self) -> rank.LawProduct:
        return rank.draw_law_product(self._packed, self.pool_size, self._open("pool"), self.signs)

    @cached_property
    def pool_extended(self) -> rank.LawProduct:
        n = self.pool_size * rank.ESCALATION_FACTOR
        return rank.draw_law_product(self._packed, n, self._open("pool-extended"), self.signs)

    def single_window(self, observed: IntArray) -> BoolArray:
        if not self.single_on:
            return np.zeros(observed.shape[0], dtype=np.bool_)
        return np.asarray(
            self.reference.named_windows(observed, lambda: self._extension).any(axis=1)
        )

    # -------------------------------------------------------- one-sided tests, escalated
    def rejects(
        self,
        observed: IntArray,
        pick: Callable[[rank.LawProduct], IntArray],
        *,
        high: bool,
        at: float,
    ) -> BoolArray:
        """One-sided p-value at or below ``at``, recomputed once if it is close to it."""
        drawn = pick(self.pool)
        n = drawn.size
        beyond = _count_beyond(np.sort(drawn), observed, high=high)
        p = (1 + beyond) / (n + 1)
        near = np.abs(p - at) <= rank.escalation_band(at, n)
        if near.any():
            again = pick(self.pool_extended)
            for i in np.flatnonzero(near):
                r = np.count_nonzero(again >= observed[i] if high else again <= observed[i])
                p[i] = (1 + r) / (again.size + 1)
        return np.asarray(p <= at)

    def rejects_location(self, z: IntArray, *, high: bool, at: float) -> BoolArray:
        return self.rejects(z, lambda law: law.location, high=high, at=at)

    def consistency(self, observed: IntArray) -> Components:
        """The three-component seed-free test, with escalation near a threshold."""
        z, q = self.reference.pooled(observed)

        def dispersion(law: rank.LawProduct) -> IntArray:
            return law.dispersion

        return Components(
            location_low=self.rejects_location(z, high=False, at=_SIDE),
            location_high=self.rejects_location(z, high=True, at=_SIDE),
            dispersion_low=self.rejects(q, dispersion, high=False, at=_SIDE),
            dispersion_high=self.rejects(q, dispersion, high=True, at=_SIDE),
            single=self.single_window(observed),
        )

    # -------------------------------------------------------- without escalation
    @cached_property
    def _critical(self) -> tuple[tuple[int, int], tuple[int, int]]:
        return (
            rank.critical_values(self.pool.location, _SIDE),
            rank.critical_values(self.pool.dispersion, _SIDE),
        )

    def pooled_rejects(self, observed: IntArray) -> BoolArray:
        z, q = self.reference.pooled(observed)
        (z_low, z_high), (q_low, q_high) = self._critical
        return np.asarray((z < z_low) | (z > z_high) | (q < q_low) | (q > q_high))

    def family_member_rejects(self, observed: IntArray) -> BoolArray:
        rejected = self.single_window(observed)
        if not rejected.all():
            rejected |= self.pooled_rejects(observed)
        return rejected

    def randomised(self, observed: IntArray, uniforms: FloatArray) -> tuple[FloatArray, Components]:
        """``W^-1/2 sum z`` and the three components in the randomised form."""
        below, equal = self.reference.ranks(observed)
        scores = rank.randomised_scores(below, equal, self.size, uniforms)
        n_windows = observed.shape[1]
        limit, narrow, wide = rank.randomised_limits(n_windows)
        location = np.asarray(scores.sum(axis=1) / math.sqrt(n_windows))
        dispersion = (scores**2).sum(axis=1)
        return location, Components(
            location_low=location <= -limit,
            location_high=location >= limit,
            dispersion_low=dispersion < narrow,
            dispersion_high=dispersion > wide,
            single=self.single_window(observed),
        )

    # -------------------------------------------------------- power
    def rejections_under(
        self, alternative: str, law: ScheduleLaw, *, randomised: bool = False
    ) -> int:
        """How many of 2 000 pseudo-schedules drawn from ``law`` the consistency test rejects."""
        rng = self.streams.open(f"power:{self.name}:{alternative}")
        drawn = law.draw(POWER_SCHEDULES, rng)
        if randomised:
            rejected = self.randomised(drawn, rng.random(drawn.shape))[1].total
        else:
            rejected = self.single_window(drawn) | self.pooled_rejects(drawn)
        return int(rejected.sum())


def _count_beyond(ordered: IntArray, observed: IntArray, *, high: bool) -> FloatArray:
    if high:
        return np.asarray(ordered.size - np.searchsorted(ordered, observed, "left"), dtype=float)
    return np.asarray(np.searchsorted(ordered, observed, "right"), dtype=float)


def _tally(**flags: BoolArray) -> Counts:
    return {name: int(flag.sum()) for name, flag in flags.items()}


def _component_tally(components: Components, prefix: str = "") -> Counts:
    names = (
        "total",
        "location",
        "location_low",
        "location_high",
        "dispersion",
        "dispersion_low",
        "dispersion_high",
        "single",
    )
    return {prefix + name: int(getattr(components, name).sum()) for name in names}


def _base(streams: Streams) -> ScheduleLaw:
    config = streams.config
    means = streams.frozen.window_means(config.bed, config.n_windows)
    return streams.frozen.schedule(config.exponents, "base", means)


# ---------------------------------------------------------------- IMP-1
def imp_1(streams: Streams) -> Counts:
    """Randomised rank exactness for one window, each with a reference set of its own."""
    config, n = streams.config, WINDOWS_PER_IMP1_BATCH
    frozen = streams.frozen
    size = frozen.reference_size(config.level, 1)
    uncapped = config.bed.startswith("uncapped-")
    mean = frozen.window_means(config.bed.removeprefix("uncapped-"), 1)[0]
    observe, reference = streams.open("observe:base"), streams.open("reference:base")
    if uncapped:
        yields = frozen.yield_named(config.exponents, "uncapped")
        observed = simulate_counts(yields, mean, n, observe)
        below, equal = np.empty(n, dtype=np.int64), np.empty(n, dtype=np.int64)
        for start in range(0, n, _IMP1_SLICE):
            stop = start + _IMP1_SLICE
            drawn = simulate_counts(yields, mean, _IMP1_SLICE * size, reference)
            sets, seen = drawn.reshape(_IMP1_SLICE, size), observed[start:stop, None]
            below[start:stop] = (sets < seen).sum(axis=1)
            equal[start:stop] = (sets == seen).sum(axis=1)
    else:
        law = law_of_mean(frozen.base_yield(config.exponents), mean)
        observed = ScheduleLaw((law,)).draw(n, observe)[:, 0]
        sets = reference.multinomial(size, count_pmf(law), size=n)
        padded = np.concatenate([sets, np.zeros((n, 1), dtype=np.int64)], axis=1)
        at = np.minimum(observed, sets.shape[1])
        rows = np.arange(n)
        below = (np.cumsum(padded, axis=1) - padded)[rows, at]
        equal = padded[rows, at]
    u = (below + streams.open("pit").random(n) * (equal + 1)) / (size + 1)
    p_two = rank.p_values(below, equal, size)[2]
    return {
        "randomised_two_sided": int((2 * np.minimum(u, 1 - u) <= rank.DEFAULT_ALPHA).sum()),
        "conservative_p_two": int((p_two <= rank.DEFAULT_ALPHA).sum()),
        "u": base64.b64encode(u.astype("<f8").tobytes()).decode("ascii"),
    }


# ---------------------------------------------------------------- CAL-A
def cal_a(streams: Streams) -> Counts:
    """Size of the seed-free components and of the test of B's law; the truth is the forecast."""
    law = _base(streams)
    observed = law.draw(BATCH, streams.open("observe:base"))
    signs = None
    if streams.config.bed == "concentrated":
        means = np.array(streams.frozen.window_means("concentrated", streams.config.n_windows))
        signs = {"pooled": np.sign(means.mean() - means).astype(np.int64)}
    batch = LawBatch(streams, "base", law, signs=signs)
    out = _component_tally(batch.consistency(observed))
    z = batch.reference.pooled(observed)[0]
    alpha = rank.DEFAULT_ALPHA
    out |= _tally(
        **{
            "b_law:-6": batch.rejects_location(z, high=False, at=alpha),
            "b_law:6": batch.rejects_location(z, high=True, at=alpha),
        }
    )
    uniforms = streams.open("pit").random(observed.shape)
    location, components = batch.randomised(observed, uniforms)
    out |= _component_tally(components, "randomised_")
    one_sided = _normal_quantile(1 - alpha)
    out |= _tally(
        **{
            "randomised_b_law:-6": location <= -one_sided,
            "randomised_b_law:6": location >= one_sided,
        }
    )
    if signs is not None:
        signed = batch.reference.signed_location(observed, signs["pooled"])
        out |= _tally(
            **{
                "b_law:pooled": batch.rejects(
                    signed, lambda drawn: drawn.signed["pooled"], high=True, at=alpha
                )
            }
        )
    out["windows_extended"] = (
        int(batch.reference.needs_extension(observed).sum()) if batch.single_on else 0
    )
    return out


def _normal_quantile(q: float) -> float:
    return float(ndtri(q))


# ---------------------------------------------------------------- CAL-B and PC-2
def tie_pair_differences(
    streams: Streams, observed: IntArray, means: Sequence[float]
) -> FloatArray:
    pair = streams.frozen.row("CAL-B")["pair"]
    b, a = tie_pair(pair)
    return observed * math.log(a / b) - (a - b) * np.asarray(means)


def tie_pair(text: str) -> tuple[float, float]:
    """``(B, A)`` from the frozen wording ``"B = 0.5, A = 1.756... times ..."``."""
    words = text.replace(",", " ").split()
    return float(words[2]), float(words[5])


def _miss(interval: tuple[FloatArray, FloatArray], name: str) -> Counts:
    lower, upper = interval
    return _tally(**{f"{name}:high": lower > 0, f"{name}:low": upper < 0})


def cal_b(streams: Streams) -> Counts:
    """How often each interval on ``theta`` misses a true value of exactly zero."""
    config, level = streams.config, 0.95
    law = _base(streams)
    observed = law.draw(BATCH, streams.open("observe:base"))
    means = streams.frozen.window_means(config.bed, config.n_windows)
    d = tie_pair_differences(streams, observed, means)
    out = _miss(cand.t_interval(d, level), "t")
    out |= _miss(cand.diebold_mariano_interval(d, level), "diebold_mariano")
    for block in (1, 2, 3, 5, 8):
        rng = streams.open(f"bootstrap:{block}")
        interval = cand.moving_block_interval(d, level, block, 20_000, rng)
        out |= _miss(interval, f"moving_block_{block}")
    return out | _miss(cand.subsampling_interval(d, level), "subsampling")


def pc_2(streams: Streams) -> Counts:
    """The t-interval on an uncapped quiet bed: known to miss."""
    config = streams.config
    mean = streams.frozen.window_means("quiet", 1)[0]
    yields = streams.frozen.yield_named(config.exponents, "uncapped")
    drawn = simulate_counts(yields, mean, BATCH * config.n_windows, streams.open("observe:base"))
    observed = drawn.reshape(BATCH, config.n_windows)
    d = tie_pair_differences(streams, observed, [mean] * config.n_windows)
    return _miss(cand.t_interval(d, 0.95), "t")


# ---------------------------------------------------------------- PC-3 and PC-4
def pc_3(streams: Streams) -> Counts:
    """The withdrawn preference rule: B's mean is right and the truth has three times its yield."""
    config, frozen = streams.config, streams.frozen
    means = frozen.window_means(config.bed, config.n_windows)
    observed = frozen.schedule(config.exponents, "yield_x3", means).draw(
        BATCH, streams.open("observe:yield_x3")
    )
    ratio = factor(-2)
    base = _base(streams)
    own = LawBatch(streams, "base", base)
    other = LawBatch(streams, "as_issued@-2", base.scaled_k(ratio))
    gain = np.asarray(observed.sum(axis=1) * math.log(ratio) - (ratio - 1.0) * sum(means))
    # A < B, so D falls with the count: B's law is tested on its low side and A's on its high side.
    b_rejected = own.rejects_location(own.reference.pooled(observed)[0], high=False, at=0.05)
    a_rejected = other.rejects_location(other.reference.pooled(observed)[0], high=True, at=0.20)
    uniforms = streams.open("pit").random((2, *observed.shape))
    b_location = -own.randomised(observed, uniforms[0])[0]
    a_location = other.randomised(observed, uniforms[1])[0]
    b_random, a_random = b_location >= _normal_quantile(0.95), a_location >= _normal_quantile(0.80)
    return _tally(
        prefers_worse=cand.withdrawn_rule(gain, b_rejected, a_rejected),
        randomised_prefers_worse=cand.withdrawn_rule(gain, b_random, a_random),
        gain_positive=gain > 0,
        b_law_rejected=b_rejected,
        a_law_rejected_at_0_20=a_rejected,
    )


def pc_4(streams: Streams) -> Counts:
    """Revision 1's support verdict for a law with three times the yield."""
    config, frozen = streams.config, streams.frozen
    means = frozen.window_means(config.bed, config.n_windows)
    observed = _base(streams).draw(BATCH, streams.open("observe:base"))
    forecast = frozen.schedule(config.exponents, "yield_x3", means)
    batch = LawBatch(streams, "yield_x3", forecast)
    uniforms = streams.open("pit").random(observed.shape)
    rejected = batch.randomised(observed, uniforms)[1].total
    counts = {
        name: batch.rejections_under(name, law, randomised=True)
        for name, law in _rate_alternatives(forecast)
    }
    power = {name: count / POWER_SCHEDULES for name, count in counts.items()}
    out = _tally(support=cand.supported(rejected, power, 0.8), rejected=rejected)
    return out | {f"power:{name}": count for name, count in counts.items()}


def _rate_alternatives(law: ScheduleLaw) -> list[tuple[str, ScheduleLaw]]:
    return [(f"scaled_k={k:g}", law.scaled_k(k)) for k in (2.0, 0.5)]


# ---------------------------------------------------------------- CAL-E
GATE = ("scaled_k=2", "scaled_k=0.5", "half_clustered", "grouped_2")
DOUBLED_GATE = ("scaled_k=2", "scaled_k=0.5", "half_clustered", "doubled_yield")


def cal_e(streams: Streams) -> Counts:
    """Is a law with the truth's mean and the wrong clustering recorded as support?"""
    config, frozen = streams.config, streams.frozen
    means = frozen.window_means(config.bed, config.n_windows)
    observed = _base(streams).draw(BATCH, streams.open("observe:base"))
    out: Counts = {}
    for name in ("base", *frozen.wrong_tail_truths):
        forecast = frozen.schedule(config.exponents, name, means)
        batch = LawBatch(streams, name, forecast)
        rejected = batch.consistency(observed).total
        alternatives = [
            *_rate_alternatives(forecast),
            ("half_clustered", forecast.altered(CountLaw.half_clustered)),
            ("grouped_2", forecast.altered(lambda law: law.grouped(2))),
            ("doubled_yield", forecast.altered(CountLaw.doubled_yield)),
        ]
        counts = {alt: batch.rejections_under(alt, law) for alt, law in alternatives}
        power = {alt: count / POWER_SCHEDULES for alt, count in counts.items()}
        out |= _tally(
            **{
                f"{name}|rejected": rejected,
                f"{name}|not_rejected": cand.supported(rejected, {a: power[a] for a in GATE}, 0.8),
                f"{name}|not_rejected_doubled_gate": cand.supported(
                    rejected, {a: power[a] for a in DOUBLED_GATE}, 0.8
                ),
            }
        )
        out |= {f"{name}|power:{alt}": count for alt, count in counts.items()}
    return out


# ---------------------------------------------------------------- CAL-C (e)
THREE_REGION_CHALLENGERS = (6, -6)


def cal_c_e(streams: Streams) -> Counts:
    """'Rejected in at least two of three regions' when it is true in one."""
    base = _base(streams)
    rejected: dict[int, list[BoolArray]] = {j: [] for j in THREE_REGION_CHALLENGERS}
    for region in (1, 2, 3):
        suffix = f":region{region}"
        batch = LawBatch(streams, "base", base, region=suffix)
        shared: IntArray | None = None
        for j in THREE_REGION_CHALLENGERS:
            if region == 1:
                truth = base.scaled_k(factor(j))
                observed = truth.draw(BATCH, streams.open(f"observe:scaled_k@{j}{suffix}"))
            else:
                if shared is None:
                    shared = base.draw(BATCH, streams.open(f"observe:base{suffix}"))
                observed = shared
            z = batch.reference.pooled(observed)[0]
            rejected[j].append(batch.rejects_location(z, high=j > 0, at=0.025))
    out: Counts = {}
    for j, regions in rejected.items():
        out |= _tally(**{f"claim:{j}": np.sum(regions, axis=0) >= 2})
        out |= _tally(**{f"region{r + 1}:{j}": flag for r, flag in enumerate(regions)})
    return out


# ---------------------------------------------------------------- CAL-C (a) to (d) and CAL-D
@dataclass(frozen=True, slots=True)
class Pair:
    """Baseline at ``10^(b/20)`` and challenger at ``a`` times the truth's mean."""

    key: str
    truth: str
    b: int
    a: float

    @property
    def ratio(self) -> float:
        return self.a / factor(self.b)


CLUSTERINGS: dict[str, Callable[[CountLaw], CountLaw]] = {
    "as_issued": lambda law: law,
    "half_clustered": CountLaw.half_clustered,
    "poisson_same_mean": CountLaw.poisson_same_mean,
    "grouped_2": lambda law: law.grouped(2),
    "grouped_3": lambda law: law.grouped(3),
}


def family(streams: Streams, pairs: Iterable[Pair]) -> Counts:
    """Outcomes of the preference candidate for every pair, ordered as :class:`Preference`."""
    config, frozen = streams.config, streams.frozen
    means = frozen.window_means(config.bed, config.n_windows)
    chosen = list(pairs)
    reach: dict[str, set[int]] = {}
    for pair in chosen:
        span = range(pair.b - FAMILY_REACH, pair.b + FAMILY_REACH + 1)
        reach.setdefault(pair.truth, set()).update(span)
    observed = {
        truth: frozen.schedule(config.exponents, truth, means).draw(
            BATCH, streams.open(f"observe:{truth}")
        )
        for truth in reach
    }
    base = _base(streams)
    retained: dict[str, dict[int, BoolArray]] = {truth: {} for truth in reach}
    for j in sorted(set().union(*reach.values())):
        truths = [truth for truth, span in reach.items() if j in span]
        stacked = np.concatenate([observed[truth] for truth in truths])
        kept = _retained_at(streams, base, j, stacked)
        for i, truth in enumerate(truths):
            retained[truth][j] = kept[i * BATCH : (i + 1) * BATCH]
    steps = range(-FAMILY_REACH, FAMILY_REACH + 1)
    scales = np.array([factor(j) for j in steps])
    out: Counts = {}
    for pair in chosen:
        kept = np.stack([retained[pair.truth][pair.b + j] for j in steps], axis=1)
        out[pair.key] = cand.outcome_counts(cand.family_preference(kept, scales, pair.ratio))
    out |= {
        f"true_scale_retained:{truth}": int(retained[truth][0].sum())
        for truth in reach
        if 0 in retained[truth]
    }
    return out


def _retained_at(streams: Streams, base: ScheduleLaw, j: int, observed: IntArray) -> BoolArray:
    """Is at least one clustering at total ``10^(j/20)`` not rejected?

    A schedule that one clustering retains needs no further test at this scale. Streams belong to
    laws, so skipping work changes no count.
    """
    kept = np.zeros(observed.shape[0], dtype=np.bool_)
    at_scale = base.scaled_k(factor(j))
    for name, change in CLUSTERINGS.items():
        open_rows = np.flatnonzero(~kept)
        if open_rows.size == 0:
            break
        member = LawBatch(streams, f"{name}@{j}", at_scale.altered(change), pool_size=FAMILY_POOL)
        kept[open_rows] = ~member.family_member_rejects(observed[open_rows])
    return kept
