"""SYNTHETIC. The stage 2 rows that need window counts alone: CEIL-I, GATE-110, INT on Bed I, PC-5.

Each row is a function of the frozen file, a configuration and a batch (for CEIL-I an effect), and
returns integer counts. Nothing is judged here except step 1 of GATE-110, because the file runs step
2 only on its answer.
"""

from __future__ import annotations

import math
from collections.abc import Mapping

import numpy as np
from numpy.typing import NDArray

from rupture.scoring.calibration import candidates as cand
from rupture.scoring.calibration.bed_i import (
    CountLaw,
    ScheduleLaw,
    count_pmf,
    law_of_mean,
    simulate_counts,
)
from rupture.scoring.calibration.frozen import factor
from rupture.scoring.calibration.rows import POWER_SCHEDULES, Config, Counts, LawBatch, Streams
from rupture.scoring.calibration.stage2_bounds import (
    detection_flags,
    miss_flags,
    tally,
    unsafe_side_misses,
)
from rupture.scoring.calibration.stage2_frozen import (
    CEIL_I,
    GATE_110,
    INT_I,
    Stage2,
    find,
    names,
    number,
)

IntArray = NDArray[np.int64]
FloatArray = NDArray[np.float64]

RATIO_BITS = 30
"""Log-likelihood ratios are rounded to multiples of ``2**-RATIO_BITS`` and summed as integers."""

_INFINITE = 1 << 54  # far above any finite sum, and 110 of them still fit in 64 bits
_LARGEST_TERM = 1 << 46


def _schedule(frozen: Stage2, config: Config, name: str) -> ScheduleLaw:
    means = frozen.window_means(config.bed, config.n_windows)
    return frozen.schedule(config.exponents, name, means)


# ---------------------------------------------------------------- CEIL-I
def log_ratio_table(p1: FloatArray, p0: FloatArray) -> IntArray:
    """``log p1(n) - log p0(n)`` for every count either law can give, in units of ``2**-30``."""
    size = max(p1.size, p0.size)
    one, zero = (np.pad(p, (0, size - p.size)) for p in (p1, p0))
    if ((one == 0) & (zero == 0)).any():
        msg = "a count inside the tables has no probability under either law"
        raise ValueError(msg)
    out = np.where(zero == 0, _INFINITE, -_INFINITE).astype(np.int64)
    both = (one > 0) & (zero > 0)
    out[both] = np.rint((np.log(one[both]) - np.log(zero[both])) * 2.0**RATIO_BITS).astype(np.int64)
    if np.abs(out[both]).max() > _LARGEST_TERM:
        msg = "a finite log-likelihood ratio is too large for the exact sum"
        raise ValueError(msg)
    return out


def log_likelihood_ratio(counts: IntArray, world1: ScheduleLaw, world0: ScheduleLaw) -> IntArray:
    """``l`` of each schedule. All infinite values of one sign are equal, so they tie."""
    total = np.zeros(counts.shape[0], dtype=np.int64)
    for (law1, start, stop), (law0, _, stop0) in zip(world1.runs(), world0.runs(), strict=True):
        if stop != stop0:
            msg = "the two worlds do not change law at the same windows"
            raise ValueError(msg)
        table = log_ratio_table(count_pmf(law1), count_pmf(law0))
        total += table[counts[:, start:stop]].sum(axis=1)
    infinite = np.abs(total) >= _INFINITE // 2
    return np.where(infinite, np.sign(total) * _INFINITE, total)


def tie_scale(f: float) -> float:
    """``k*``: the truth, in units of the baseline, at which forecasts at 1 and ``f`` tie."""
    return (f - 1.0) / math.log(f)


def world_0(frozen: Stage2, config: Config, clustering: str, j: int) -> ScheduleLaw:
    """The two forecasts tie: the bed's means times ``k*``, under one clustering."""
    yields = frozen.yield_named(config.exponents, clustering)
    k = tie_scale(factor(j))
    means = frozen.window_means(config.bed, config.n_windows)
    return ScheduleLaw(tuple(law_of_mean(yields, k * m) for m in means))


def ceil_i_effects(frozen: Stage2) -> tuple[int, ...]:
    return tuple(int(j) for j in names(frozen.row("CEIL-I")["effects"], r"^j = (.*)$"))


def ceil_i(frozen: Stage2, config: Config, j: int) -> Counts:
    """Every batch of both worlds for one effect: critical values are order statistics of them all.

    For each clustering of world 0: the critical values, and the upper and lower counts of world 1,
    batch by batch. World 1's schedules are drawn again for each effect from the same streams.
    """
    spec = frozen.row("CEIL-I")
    size = frozen.batch_size(CEIL_I)
    text = spec["draws"]
    n0 = int(number(text, r"([\d ]+) schedules of each world 0"))
    n1 = int(number(text, r"([\d ]+) schedules of world 1"))
    rank_high = int(number(text, r"c_high, the ([\d ]+)th largest"))
    rank_low = int(number(text, r"c_low, the ([\d ]+)st largest"))
    truth = _schedule(frozen, config, "base")

    def draw(law: ScheduleLaw, batch: int, purpose: str) -> IntArray:
        return law.draw(size, frozen.generator(CEIL_I, config.slug, batch, purpose))

    seen = [draw(truth, batch, "world1") for batch in range(n1 // size)]
    out: Counts = {}
    for clustering in spec["world_0_clusterings"]:
        null = world_0(frozen, config, clustering, j)
        purpose = f"world0:{clustering}@{j}"
        under_null = np.concatenate(
            [
                log_likelihood_ratio(draw(null, batch, purpose), truth, null)
                for batch in range(n0 // size)
            ]
        )
        ordered = np.sort(under_null)
        c_high, c_low = int(ordered[-rank_high]), int(ordered[-rank_low])
        ratios = [log_likelihood_ratio(counts, truth, null) for counts in seen]
        out[f"{clustering}|c_high"] = c_high
        out[f"{clustering}|c_low"] = c_low
        out[f"{clustering}|upper"] = [int((ratio >= c_high).sum()) for ratio in ratios]
        out[f"{clustering}|lower"] = [int((ratio > c_low).sum()) for ratio in ratios]
    return out


# ---------------------------------------------------------------- REP-WIN
def total_pmf(schedule: ScheduleLaw) -> FloatArray:
    """The law of a schedule's total count, by convolving its windows' tables."""
    out = np.ones(1)
    for law in schedule.windows:
        out = np.convolve(out, count_pmf(law))
    return out


def probability_worse_scores_higher(pmf: FloatArray, mean_total: float, f: float) -> float:
    """``P(T > 0)`` for a forecast at ``f`` times the right one, given the law of the total."""
    score = np.arange(pmf.size) * math.log(f) - (f - 1.0) * mean_total
    return float(pmf[score > 0].sum())


def rep_win(frozen: Stage2, config: Config) -> dict[int, float]:
    """REP-WIN, by lattice step: exact probabilities and no random draw."""
    steps = names(frozen.row("CEIL-I")["also_reported_REP-WIN"], r"j = ([-\d, ]+):")
    truth = _schedule(frozen, config, "base")
    pmf = total_pmf(truth)
    mean = math.fsum(law.mean for law in truth.windows)
    return {int(j): probability_worse_scores_higher(pmf, mean, factor(int(j))) for j in steps}


def rep_win_configurations(frozen: Stage2) -> list[Config]:
    n_windows = int(number(frozen.row("CEIL-I")["also_reported_REP-WIN"], r"at W = (\d+)"))
    return [c for c in frozen.configurations(CEIL_I) if c.n_windows == n_windows]


# ---------------------------------------------------------------- GATE-110
GATE = ("scaled_k=2", "scaled_k=0.5", "half_clustered", "doubled_yield")
"""The alternatives the gate asks power against. ``grouped_2`` is reported and gates nothing."""


def _alternatives(law: ScheduleLaw) -> dict[str, ScheduleLaw]:
    return {
        "scaled_k=2": law.scaled_k(2.0),
        "scaled_k=0.5": law.scaled_k(0.5),
        "half_clustered": law.altered(CountLaw.half_clustered),
        "doubled_yield": law.altered(CountLaw.doubled_yield),
        "grouped_2": law.altered(lambda window: window.grouped(2)),
    }


def gate_110(
    frozen: Stage2, config: Config, batch: int, forecasts: tuple[str, ...] = ("base",)
) -> Counts:
    """One batch of schedules of the base law, against one forecast in step 1, others in step 2."""
    floor = number(frozen.row("GATE-110")["gate"], r"is at least ([\d.]+) against")
    streams = Streams(frozen, GATE_110, config, batch)
    truth = _schedule(frozen, config, "base")
    observed = truth.draw(frozen.batch_size(GATE_110), streams.open("observe:base"))
    out: Counts = {}
    for name in forecasts:
        law = _schedule(frozen, config, name)
        tested = LawBatch(streams, name, law)
        components = tested.consistency(observed)
        hits = {alt: tested.rejections_under(alt, a) for alt, a in _alternatives(law).items()}
        power = {alt: hits[alt] / POWER_SCHEDULES for alt in GATE}
        issued = cand.supported(components.total, power, floor)
        flags = {
            "rejected": components.total,
            "rejected_location": components.location,
            "rejected_dispersion": components.dispersion,
            "rejected_single_window": components.single,
            "not_rejected": issued,
        }
        out |= {f"{name}|{key}": count for key, count in tally(flags).items()}
        out |= {f"{name}|power:{alt}": count for alt, count in hits.items()}
        out[f"{name}|gate_open"] = int(all(value >= floor for value in power.values()))
    return out


def gate_110_step_2_forecasts(frozen: Stage2, exponents: str) -> tuple[tuple[str, ...], ...]:
    """``(judged, reported)``."""
    spec = frozen.row("GATE-110")
    judged = spec["step_2_judged_forecasts"][exponents]
    return tuple(judged), tuple(spec["step_2_reported_forecasts"])


def gate_110_step_1(
    frozen: Stage2, open_batches: Mapping[str, int], issued: Mapping[str, int]
) -> str:
    """``REACHABLE``, ``NOT REACHABLE`` or ``UNDECIDED``, from full counts by exponent set."""
    text = frozen.row("GATE-110")["step_1_can_a_true_law_earn_it"]
    enough = number(text, r"in at least (\d+) of the 40 batches")
    too_few = number(text, r"in at most (\d+) batches")
    usual = number(text, r"in at least ([\d ]+) of the 2 000 schedules")
    exponents = ("turkiye", "nepal")
    if all(open_batches[e] >= enough and issued[e] >= usual for e in exponents):
        return "REACHABLE"
    if any(open_batches[e] <= too_few for e in exponents):
        return "NOT REACHABLE"
    return "UNDECIDED"


# ---------------------------------------------------------------- INT on Bed I and Bed IU, and PC-5
def _expected(frozen: Stage2, config: Config) -> FloatArray:
    """``mu_w`` for every schedule of a batch: on Bed I the bed's means."""
    means = frozen.window_means(config.bed.removeprefix("uncapped-"), config.n_windows)
    return np.broadcast_to(np.array(means), (frozen.batch_size(INT_I), config.n_windows))


def _observe(frozen: Stage2, config: Config, batch: int, truth: str) -> IntArray:
    rng = frozen.generator(INT_I, config.slug, batch, f"observe:{truth}")
    size = frozen.batch_size(INT_I)
    if config.bed.startswith("uncapped-"):
        mean = frozen.window_means(config.bed.removeprefix("uncapped-"), 1)[0]
        yields = frozen.yield_named(config.exponents, "uncapped")
        drawn = simulate_counts(yields, mean, size * config.n_windows, rng)
        return drawn.reshape(size, config.n_windows)
    return _schedule(frozen, config, truth).draw(size, rng)


def int_bed_i(frozen: Stage2, config: Config, batch: int) -> Counts:
    """Misses under every truth, and detections under the base law.

    The pairs other than the tie are run on the concentrated bed alone. Bed IU has one truth, and no
    detection is asked of it.
    """
    mu = _expected(frozen, config)
    uncapped = config.bed.startswith("uncapped-")
    centre = float(mu[0].mean()) if config.bed == "concentrated" else None
    out: Counts = {}
    for truth in ("base",) if uncapped else frozen.int_truths:
        counts = _observe(frozen, config, batch, truth)
        flags = miss_flags(frozen, counts, mu, centre)
        if truth == "base" and not uncapped:
            flags |= detection_flags(frozen, counts, mu)
        out |= {f"{truth}|{key}": count for key, count in tally(flags).items()}
    return out


def pc_5_configuration(frozen: Stage2) -> Config:
    exponents, bed, w = find(frozen.control("PC-5")["bed"], r"bed_I (\w+) (\w+) W (\d+), base law")
    return Config(exponents, bed, int(w), "Jnone")


def pc_5(frozen: Stage2, config: Config, batch: int) -> Counts:
    """INT's own schedules of the base law, drawn again from their stream."""
    counts = _observe(frozen, config, batch, "base")
    return {"misses": int(unsafe_side_misses(frozen, counts, _expected(frozen, config)).sum())}
