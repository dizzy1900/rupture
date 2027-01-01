"""SYNTHETIC. Try an interval method on the counts where eight ordinary ones failed.

Needs Python 3.10 or later, numpy and scipy, and nothing else from this repository.

    python try_a_method.py            your method, the t interval and two textbook bounds
    python try_a_method.py --ours     the eight methods that failed as well (under a minute)
    python try_a_method.py --write    also save every setting as CSV, for use in R or elsewhere

Write your method in ``my_method`` below. README.md says what the numbers mean.
"""

from __future__ import annotations

import math
import sys
from collections.abc import Callable
from pathlib import Path

import numpy as np
from scipy import stats

SEED = 20261231
SCHEDULES = 2000  # synthetic experiments per setting
LEVEL = 0.95
MEAN_YIELD = 0.3  # counted events per cluster
CAP = 3.4  # largest magnitude excess
DECLARED_RATIO = 3.25  # variance over mean of a count, assumed by ``textbook_bounds`` only
MAX_MISSES, MAX_ONE_SIDE = 129, 80  # the pass mark, out of 2,000
# Forecast totals as multiples of the true mean, chosen so that theta is exactly 0.
B_TIE, A_TIE = 0.5, 1.75643120862617

LAWS = {"heavy": (1.642127, 2.0895), "lighter": (1.309798, 2.3549)}  # alpha, beta
QUIET, BUSY = 0.9, 30.0
UNEVEN = [0.9] * 25 + [60.0, 20.0, 10.0, 6.0, 4.0, 3.0] + [0.9] * 24
SETTINGS = [
    (law, name, np.array(means))
    for law in LAWS
    for name, means in [
        ("quiet-55", [QUIET] * 55),
        ("quiet-110", [QUIET] * 110),
        ("busy-55", [BUSY] * 55),
        ("busy-110", [BUSY] * 110),
        ("uneven-55", UNEVEN),
    ]
]

Array = np.ndarray
Method = Callable[[Array, Array, Array], tuple[Array, Array]]


def my_method(n: Array, a: Array, b: Array) -> tuple[Array, Array]:
    """Return the lower and upper ends of a 95 % interval for theta, one per row of ``n``.

    ``n[s, w]`` is the count of window ``w`` in experiment ``s``. ``a[w]`` and ``b[w]`` are the
    counts that forecasts A and B expected; both were fixed before the counts were seen. ``a`` may
    be smaller than ``b``. Every limit must be a number (or infinite), the lower one first.
    This placeholder is the t interval on the score differences. Replace it.
    """
    return t_interval(n, a, b)


# ---------------------------------------------------------------- the synthetic counts
def draw_counts(
    rng: np.random.Generator,
    means: Array,
    law: tuple[float, float],
    mean_yield: float = MEAN_YIELD,
    cap: float = CAP,
) -> Array:
    """A Poisson number of clusters a window; each has a magnitude excess and a Poisson yield."""
    alpha, beta = law
    top = -math.expm1(-beta * cap)
    average = beta / (beta - alpha) * -math.expm1(-(beta - alpha) * cap) / top
    clusters = rng.poisson(means / mean_yield, size=(SCHEDULES, means.size))
    excess = -np.log1p(-top * rng.random(clusters.sum())) / beta
    yields = rng.poisson(mean_yield / average * np.exp(alpha * excess))
    window = np.repeat(np.arange(clusters.size), clusters.ravel())
    return np.bincount(window, weights=yields, minlength=clusters.size).reshape(clusters.shape)


def score_difference(n: Array, a: Array, b: Array) -> Array:
    """Poisson log score of A minus that of B, window by window, in nats."""
    return n * np.log(a / b) - (a - b)


# ---------------------------------------------------------------- the methods that failed
def t_interval(n: Array, a: Array, b: Array) -> tuple[Array, Array]:
    d = score_difference(n, a, b)
    w = d.shape[1]
    half = stats.t.ppf(0.5 + LEVEL / 2, w - 1) * d.std(axis=1, ddof=1) / math.sqrt(w)
    return d.mean(axis=1) - half, d.mean(axis=1) + half


def diebold_mariano(n: Array, a: Array, b: Array) -> tuple[Array, Array]:
    d = score_difference(n, a, b)
    half = stats.norm.ppf(0.5 + LEVEL / 2) * d.std(axis=1) / math.sqrt(d.shape[1])
    return d.mean(axis=1) - half, d.mean(axis=1) + half


def moving_blocks(length: int, resamples: int = 400) -> Method:
    """Circular moving-block bootstrap, percentile interval."""

    def method(n: Array, a: Array, b: Array) -> tuple[Array, Array]:
        d = score_difference(n, a, b)
        w = d.shape[1]
        rng = np.random.default_rng([SEED, length, w])
        blocks = math.ceil(w / length)
        sums = np.concatenate([np.zeros((len(d), 1)), np.cumsum(np.hstack([d, d]), axis=1)], axis=1)
        full = sums[:, length : length + w] - sums[:, :w]
        last = w - (blocks - 1) * length
        part = sums[:, last : last + w] - sums[:, :w]
        ends = np.empty((2, len(d)))
        for s in range(len(d)):
            start = rng.integers(0, w, size=(blocks, resamples))
            means = (full[s].take(start[1:]).sum(axis=0) + part[s].take(start[0])) / w
            ends[:, s] = np.quantile(means, [(1 - LEVEL) / 2, (1 + LEVEL) / 2])
        return ends[0], ends[1]

    return method


def subsampling(n: Array, a: Array, b: Array) -> tuple[Array, Array]:
    """Self-normalised, over every run of floor(1.5 sqrt(W)) neighbouring windows."""
    d = score_difference(n, a, b)
    w = d.shape[1]
    size = math.floor(1.5 * math.sqrt(w))
    runs = np.lib.stride_tricks.sliding_window_view(d, size, axis=1)
    mean, scale = d.mean(axis=1), d.std(axis=1, ddof=1) / math.sqrt(w)
    gap = runs.mean(axis=2) - mean[:, None]
    gap[np.abs(gap) < 1e-12] = 0.0
    flat = runs.max(axis=2) == runs.min(axis=2)
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = math.sqrt(size) * gap / runs.std(axis=2, ddof=1)
    ratio[flat] = np.where(gap[flat] == 0, 0.0, np.copysign(np.inf, gap[flat]))
    low, high = np.quantile(
        ratio, [(1 - LEVEL) / 2, (1 + LEVEL) / 2], axis=1, method="inverted_cdf"
    )
    return mean - high * scale, mean - low * scale


OURS: dict[str, Method] = {
    "Diebold-Mariano": diebold_mariano,
    **{f"block bootstrap {k}": moving_blocks(k) for k in (1, 2, 3, 5, 8)},
    "subsampling": subsampling,
}


# ---------------------------------------------------------------- two bounds that pass
def textbook_bounds(n: Array, a: Array, b: Array) -> tuple[Array, Array]:
    """Two exact 97.5 % bounds on the mean count: constant ratio ``a / b``, independent windows.

    Lower: ``prod(1 + g n[w])`` has mean at most ``(1 + g m)**W`` if the average expected count is
    ``m``, for any clusters whatever; averaged over six values of ``g`` it seldom reaches 40 times
    that (Markov). Upper: a compound Poisson total ``N`` with mean ``M`` and variance at most
    ``r M`` falls short of ``M`` by ``t`` with probability at most ``exp(-t**2 / (2 r M))``. The
    ratio ``r`` is DECLARED, not estimated. We tried this last, outside any plan.
    """
    windows, evidence = n.shape[1], math.log(2 / (1 - LEVEL))
    bets = np.array([0.01, 0.03, 0.1, 0.3, 1.0, 3.0])[:, None]
    growth = np.log1p(bets[..., None] * n).sum(axis=2)
    low, high = np.zeros(len(n)), n.mean(axis=1)
    for _ in range(40):
        middle = (low + high) / 2
        log_e = growth - windows * np.log1p(bets * middle)
        rejected = np.logaddexp.reduce(log_e, axis=0) - math.log(len(bets)) >= evidence
        low, high = np.where(rejected, middle, low), np.where(rejected, high, middle)
    centre = n.sum(axis=1) + DECLARED_RATIO * evidence
    top = (centre + np.sqrt(centre**2 - n.sum(axis=1) ** 2)) / windows
    slope, gap = math.log(a[0] / b[0]), (a - b).mean()
    ends = np.stack([slope * low - gap, slope * top - gap])
    return ends.min(axis=0), ends.max(axis=0)


# ---------------------------------------------------------------- judging
def checked(method: Method, n: Array, a: Array, b: Array) -> tuple[Array, Array]:
    """The method's interval, refused if a limit is not a number or the ends are swapped."""
    low, high = method(n, a, b)
    if not np.all(low <= high):  # false for NaN too
        sys.exit(f"{int((~(low <= high)).sum())} intervals have a NaN limit or low > high: no verdict")
    return low, high


def judge(method: Method, n: Array, means: Array) -> tuple[int, int]:
    """How often an interval lies wholly above, and wholly below, a true theta of 0."""
    low, high = checked(method, n, A_TIE * means, B_TIE * means)
    return int((low > 0).sum()), int((high < 0).sum())


def finds(method: Method, n: Array, means: Array) -> tuple[int, int]:
    """How often the right forecast is shown to be better than one twice, or half, as high."""
    twice = checked(method, n, means, 2 * means)[0] > 0
    half = checked(method, n, means, means / 2)[0] > 0
    return int(twice.sum()), int(half.sum())


def main(arguments: list[str]) -> None:
    methods: dict[str, Method] = {
        "my_method": my_method,
        "t": t_interval,
        "textbook bounds": textbook_bounds,
    }
    if "--ours" in arguments:
        methods |= OURS
    failed = dict.fromkeys(methods, 0)
    print("SYNTHETIC. Out of 2,000 experiments a line. Pass: misses <= 129 and neither side > 80.")
    print("'finds' = shows the right forecast beats one twice as high / half as high.\n")
    print(f"{'clusters':9}{'setting':11}{'method':19}{'misses':>7}{'above':>7}{'below':>7}  finds")
    for index, (law, name, means) in enumerate(SETTINGS):
        n = draw_counts(np.random.default_rng([SEED, index]), means, LAWS[law])
        if "--write" in arguments:
            path = Path(__file__).with_name(f"counts-{law}-{name}.csv")
            np.savetxt(path, n, fmt="%d", delimiter=",")
        for label, method in methods.items():
            above, below = judge(method, n, means)
            bad = above + below > MAX_MISSES or max(above, below) > MAX_ONE_SIDE
            failed[label] += bad
            twice, half = finds(method, n, means)
            print(
                f"{law:9}{name:11}{label:19}{above + below:7}{above:7}{below:7}"
                f"  {twice:4} /{half:5}{'  FAIL' if bad else ''}"
            )
    print()
    for label, count in failed.items():
        print(f"{label:19}{'passes' if count == 0 else f'fails in {count} of 10 settings'}")
    print("\nSame means, other clusters (not part of the pass mark; heavy law, quiet-55):")
    means = SETTINGS[0][2]
    for index, (what, size, cap) in enumerate(
        [("three times the yield, a third of the clusters", 0.9, CAP), ("cap 4.9", 0.3, 4.9)]
    ):
        n = draw_counts(np.random.default_rng([SEED, 100 + index]), means, LAWS["heavy"], size, cap)
        for label in ("my_method", "t", "textbook bounds"):
            above, below = judge(methods[label], n, means)
            print(f"  {what}: {label} misses {above + below} ({above} above, {below} below)")


if __name__ == "__main__":
    main(sys.argv[1:])
