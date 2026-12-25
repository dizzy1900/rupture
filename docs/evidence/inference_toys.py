"""SYNTHETIC toy simulations behind docs/INFERENCE_DESIGN.md and ADR-0082.

Not evidence about any model, region or published result: the count laws are invented, hold direct
offspring only, and read no catalogue. Run it with

    python docs/evidence/inference_toys.py > docs/evidence/inference_toys.md

It needs numpy and scipy, takes a few minutes, and repeats exactly for one numpy version. Bed I of
the design (sections 12 and 16) replaces it.

The count law. A window holds a Poisson number of root clusters. Each root draws a magnitude excess
from an exponential law truncated at CAP and contributes a Poisson number of target events whose
mean grows exponentially in that excess. ALPHA and BETA are the published Turkiye exponents
(docs/ETAS_BASELINE.md, alpha = a - rho * gamma), rounded. Every law below is computed exactly on
0..TOP; only the uncapped rows are sampled.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from functools import cache

import numpy as np
import scipy
from numpy.typing import NDArray
from scipy import stats

Array = NDArray[np.float64]
Counts = NDArray[np.int64]

ALPHA, BETA, CAP = 1.642, 2.089, 3.4
YIELD = 0.3  # mean target events per root in the base law; its variance is 3.25 times its mean
TOP = 2048
J = 10_000  # used only in the single-window p-value; every other rank uses the exact law
LEVEL = 0.05
Z_COMPONENT = float(stats.norm.ppf(1 - LEVEL / 6))
SEED = 20261224


# --------------------------------------------------------------------------------- count laws
@cache
def root_pmf(mean_yield: float, alpha: float = ALPHA, cap: float = CAP) -> Array:
    """Target events from one root."""
    width = cap / 400
    excess = (np.arange(400) + 0.5) * width
    weight = np.exp(-BETA * excess)
    weight /= weight.sum()
    growth = np.exp(alpha * excess)
    rate = mean_yield * growth / (weight @ growth)
    pmf: Array = weight @ stats.poisson.pmf(np.arange(TOP)[None, :], rate[:, None])
    return pmf


def compound(roots: float, per_root: Array) -> Array:
    """The count of a Poisson number of independent clusters."""
    pmf = np.fft.irfft(np.exp(roots * (np.fft.rfft(per_root) - 1.0)), TOP)
    return np.clip(pmf, 0.0, None)


def convolve(first: Array, second: Array) -> Array:
    return np.clip(np.fft.irfft(np.fft.rfft(first) * np.fft.rfft(second), TOP), 0.0, None)


@dataclass
class Law:
    """A count law with the seed-free scores of design section 3 tabulated for every count."""

    pmf: Array
    cdf: Array = field(init=False)
    score: Array = field(init=False)  # mean normal score over the tied rank interval
    square: Array = field(init=False)  # mean squared normal score over it, minus one
    window_p: Array = field(init=False)

    def __post_init__(self) -> None:
        self.pmf = self.pmf / self.pmf.sum()
        self.cdf = np.minimum(np.cumsum(self.pmf), 1.0)
        below = np.concatenate([[0.0], self.cdf[:-1]])
        width = np.maximum(self.cdf - below, 1e-13)
        edges = stats.norm.ppf(np.stack([below, self.cdf]))
        density = stats.norm.pdf(edges)
        moment = np.where(np.isfinite(edges), edges, 0.0) * density
        known = self.cdf - below > 1e-13
        last = np.maximum.accumulate(np.where(known, np.arange(TOP), 0))
        self.score = ((density[0] - density[1]) / width)[last]
        self.square = ((moment[0] - moment[1]) / width)[last]
        low = (1 + J * self.cdf) / (J + 1)
        high = (1 + J * (1 - below)) / (J + 1)
        self.window_p = np.minimum(1.0, 2 * np.minimum(low, high))

    @property
    def mean(self) -> float:
        return float(self.pmf @ np.arange(TOP))

    @property
    def dispersion(self) -> float:
        """Variance over mean."""
        return float(self.pmf @ (np.arange(TOP) - self.mean) ** 2) / self.mean

    def draw(self, rng: np.random.Generator, shape: tuple[int, ...]) -> Counts:
        return np.minimum(np.searchsorted(self.cdf, rng.random(shape)), TOP - 1)


def cluster_law(
    mean: float, mean_yield: float = YIELD, alpha: float = ALPHA, cap: float = CAP
) -> Law:
    return Law(compound(mean / mean_yield, root_pmf(mean_yield, alpha, cap)))


def poisson_pmf(mean: float) -> Array:
    pmf: Array = stats.poisson.pmf(np.arange(TOP), mean)
    return pmf


def grouped_law(mean: float, group: int) -> Law:
    """`grouped_c` of design section 7: roots arrive in groups of `group`."""
    per_root = root_pmf(YIELD)
    together = per_root
    for _ in range(group - 1):
        together = convolve(together, per_root)
    return Law(compound(mean / (YIELD * group), together))


def half_clustered_law(mean: float) -> Law:
    """`half_clustered` of design section 7: half the clusters, plus a Poisson count."""
    return Law(convolve(compound(mean / (2 * YIELD), root_pmf(YIELD)), poisson_pmf(mean / 2)))


# ------------------------------------------------------------------------------ the rank tests
@dataclass
class Components:
    """Rejections per schedule: the three components of design section 4."""

    location: Array  # standardised
    dispersion: Array
    window: NDArray[np.bool_]

    @property
    def any(self) -> NDArray[np.bool_]:
        outside = np.maximum(np.abs(self.location), np.abs(self.dispersion)) > Z_COMPONENT
        return np.asarray(outside | self.window)


def seed_free(law: Law, counts: Counts) -> Components:
    """Against a normal reference, not the law-product reference of the design."""
    windows = counts.shape[1]
    var_score = law.pmf @ law.score**2
    var_square = law.pmf @ law.square**2
    return Components(
        law.score[counts].sum(axis=1) / np.sqrt(windows * var_score),
        law.square[counts].sum(axis=1) / np.sqrt(windows * var_square),
        (law.window_p[counts] <= LEVEL / (3 * windows)).any(axis=1),
    )


def randomised(law: Law, counts: Counts, rng: np.random.Generator) -> Components:
    windows = counts.shape[1]
    rank = law.cdf[counts] - rng.random(counts.shape) * law.pmf[counts]
    z = stats.norm.ppf(np.clip(rank, 1 / (J + 1), J / (J + 1)))
    total = stats.chi2.cdf((z**2).sum(axis=1), windows)
    return Components(
        z.sum(axis=1) / np.sqrt(windows),
        stats.norm.ppf(np.clip(total, 1e-15, 1 - 1e-15)),
        (law.window_p[counts] <= LEVEL / (3 * windows)).any(axis=1),
    )


# ------------------------------------------------------------------------------------ output
def table(header: Sequence[str], rows: Sequence[Sequence[object]]) -> None:
    print("| " + " | ".join(header) + " |")
    print("|" + "---|" * len(header))
    for row in rows:
        cells = [f"{c:.3f}" if isinstance(c, float) else str(c) for c in row]
        print("| " + " | ".join(cells) + " |")
    print()


def heading(text: str, note: str) -> None:
    print(f"## {text}\n\n{note}\n")


# --------------------------------------------------------------------------------- the tables
def poisson_n_test() -> None:
    heading(
        "1. The Poisson N-test on the true model",
        "Share of windows in which a two-sided 5 % Poisson N-test rejects the law that produced "
        "the count. Exact, not simulated.",
    )
    rows: list[list[object]] = []
    for name, law in (("quiet", cluster_law(0.9)), ("active", cluster_law(30, 1.0))):
        n = np.arange(TOP)
        poisson = stats.poisson(law.mean)
        rejects = (poisson.sf(n - 1) < LEVEL / 2) | (poisson.cdf(n) < LEVEL / 2)
        rows.append([name, law.mean, law.dispersion, float(law.pmf[rejects].sum())])
    table(["Toy", "Mean", "Variance / mean", "Rejected"], rows)


def uncapped_counts(mean: float, rng: np.random.Generator, shape: tuple[int, int]) -> Counts:
    """Sampled: with no cap the yield has infinite variance and no finite table holds the law."""
    counts = np.empty(shape, dtype=np.int64)
    for schedule in counts:
        roots = rng.poisson(mean / YIELD, schedule.size)
        excess = rng.exponential(1 / BETA, roots.sum())
        rate = YIELD * (BETA - ALPHA) / BETA * np.exp(ALPHA * excess)
        owner = np.repeat(np.arange(roots.size), roots)
        schedule[:] = np.bincount(owner, weights=rng.poisson(rate), minlength=roots.size)
    return counts


def interval_miss_rates(rng: np.random.Generator) -> None:
    heading(
        "2. 95 % intervals for a mean score difference that is exactly zero",
        "Two forecasts at 0.5 and 1.756 times the true mean tie on expected score. Share of 4 000 "
        "schedules whose interval misses zero, with the larger one-sided share in brackets; "
        "bootstrap 1 000 schedules of 1 000 window resamples.",
    )
    low, high, schedules, resamples = 0.5, 1.756, 4_000, 1_000
    beds = (
        ("quiet, mean 0.9", 0.9, YIELD, True),
        ("active, mean 30, variance 3.25 x mean", 30.0, YIELD, True),
        ("active, mean 30, variance 8.5 x mean", 30.0, 1.0, True),
        ("quiet, uncapped", 0.9, YIELD, False),
        ("active, uncapped", 30.0, YIELD, False),
    )
    rows: list[list[object]] = []
    for name, mean, mean_yield, capped in beds:
        cells: list[object] = [name]
        for windows in (55, 110):
            shape = (schedules, windows)
            counts = (
                cluster_law(mean, mean_yield).draw(rng, shape)
                if capped
                else uncapped_counts(mean, rng, shape)
            )
            gain = counts * np.log(low / high) - (low - high) * mean
            half = stats.t.ppf(1 - LEVEL / 2, windows - 1) * gain.std(axis=1, ddof=1)
            centre = gain.mean(axis=1)
            above = float((centre > half / np.sqrt(windows)).mean())
            below = float((centre < -half / np.sqrt(windows)).mean())
            cells.append(f"{above + below:.3f} ({max(above, below):.3f})")
            if windows == 55 and capped:
                missed = 0
                for one in gain[:1_000]:
                    means = one[rng.integers(0, windows, (resamples, windows))].mean(axis=1)
                    lower, upper = np.quantile(means, [LEVEL / 2, 1 - LEVEL / 2])
                    missed += bool(lower > 0 or upper < 0)
                bootstrap = f"{missed / 1_000:.3f}"
            elif windows == 55:
                bootstrap = "not run"
        rows.append([*cells, bootstrap])
    table(["Toy", "t, 55 windows", "t, 110 windows", "Window bootstrap, 55"], rows)


def rank_test_size_and_power(rng: np.random.Generator) -> None:
    schedules = 10_000
    heading(
        "3. The three-component rank test: size, and power by component",
        f"Law under test: the base law at mean 0.9, 55 windows, {schedules:,} schedules. "
        "Nominal: any component 0.05; one side of one component 0.0083.",
    )
    law = cluster_law(0.9)
    truths = (
        ("the law itself", law),
        ("rate x 2", cluster_law(1.8)),
        ("rate x 0.5", cluster_law(0.45)),
        ("rate x 1.25", cluster_law(1.125)),
        ("same mean, yield x 2", cluster_law(0.9, 2 * YIELD)),
        ("same mean, yield x 3", cluster_law(0.9, 3 * YIELD)),
        ("same mean, yield x 0.5", cluster_law(0.9, YIELD / 2)),
        ("same mean, Poisson", Law(poisson_pmf(0.9))),
    )
    rows: list[list[object]] = []
    for name, truth in truths:
        counts = truth.draw(rng, (schedules, 55))
        free = seed_free(law, counts)
        sides = [
            f"{float((x < -Z_COMPONENT).mean()):.3f} / {float((x > Z_COMPONENT).mean()):.3f}"
            for x in (free.location, free.dispersion)
        ]
        drawn = randomised(law, counts, rng)
        rows.append([name, float(drawn.any.mean()), float(free.any.mean()), *sides])
    table(
        [
            "Truth",
            "Randomised: any",
            "Seed-free: any",
            "Seed-free location low / high",
            "Seed-free dispersion low / high",
        ],
        rows,
    )


def dispersion_gate(rng: np.random.Generator) -> None:
    schedules = 4_000
    heading(
        "4. What the dispersion gate asks for",
        "Power of the seed-free test of the base law (variance 3.25 x mean) against same-mean "
        f"alternatives, {schedules:,} schedules. `grouped_2` and `half_clustered` are the gate of "
        "design section 7; `yield x 2` is shown because it is what 'clustering doubled' "
        "suggests and is not what the gate uses. The gate needs 0.8.",
    )
    rows: list[list[object]] = []
    for mean in (0.9, 3.0, 6.0, 30.0):
        law = cluster_law(mean)
        truths = (
            grouped_law(mean, 2),
            grouped_law(mean, 3),
            cluster_law(mean, 2 * YIELD),
            half_clustered_law(mean),
        )
        for windows in (55, 110, 400, 1_600):
            powers = [
                float(seed_free(law, truth.draw(rng, (schedules, windows))).any.mean())
                for truth in truths
            ]
            rows.append([mean, windows, *powers])
        if mean == 6.0:
            spread = [law.dispersion, *(truth.dispersion for truth in truths)]
    table(["Mean", "Windows", "`grouped_2`", "`grouped_3`", "yield x 2", "`half_clustered`"], rows)
    print(
        "Variance over mean: base {:.2f}, grouped_2 {:.2f}, grouped_3 {:.2f}, yield x 2 {:.2f}, "
        "half_clustered {:.2f}.\n".format(*spread)
    )


def vague_and_sharp_laws(rng: np.random.Generator) -> None:
    schedules = 10_000
    heading(
        "5. A forecast law with the right mean and the wrong spread",
        f"The truth is the base law; 55 windows, {schedules:,} schedules; seed-free, randomised in "
        "brackets. The power columns are the forecast law's own.",
    )
    rows: list[list[object]] = []
    for mean in (6.0, 0.9):
        truth = cluster_law(mean)
        for name, factor in (
            ("the truth", 1.0),
            ("yield x 2", 2.0),
            ("yield x 3", 3.0),
            ("yield x 0.5", 0.5),
            ("Poisson", 0.0),
        ):

            def forecast(at: float, factor: float = factor) -> Law:
                return cluster_law(at, factor * YIELD) if factor else Law(poisson_pmf(at))

            law = forecast(mean)
            cells = []
            for source in (truth, forecast(2 * mean), forecast(mean / 2)):
                counts = source.draw(rng, (schedules, 55))
                free = float(seed_free(law, counts).any.mean())
                drawn = float(randomised(law, counts, rng).any.mean())
                cells.append(f"{free:.3f} ({drawn:.3f})")
            against_poisson = seed_free(
                law, Law(poisson_pmf(mean)).draw(rng, (schedules, 55))
            ).any.mean()
            rows.append([mean, name, law.dispersion, *cells, float(against_poisson)])
    table(
        [
            "Mean",
            "Forecast law",
            "Variance / mean",
            "Rejected",
            "Power, rate x 2",
            "Power, rate x 0.5",
            "Power, Poisson truth",
        ],
        rows,
    )


# ------------------------------------------------------------- preferring one of two forecasts
SCALES = [10 ** (step / 20) for step in range(-14, 15)]  # 0.200 to 5.01, centred on 1


def family_members(scale: float, mean: float, wide: bool) -> list[Law]:
    """The clusterings of design section 5.4 at one intensity scale."""
    at = scale * mean
    members = [
        cluster_law(at),
        grouped_law(at, 2),
        grouped_law(at, 3),
        half_clustered_law(at),
        Law(poisson_pmf(at)),
    ]
    if wide:
        members += [cluster_law(at, 2 * YIELD), cluster_law(at, 3 * YIELD)]
    return members


def preference_rates(
    family: Sequence[Sequence[Law]], mean: float, counts: Counts, base: int, other: int
) -> tuple[float, float, float]:
    """Share of schedules preferring A under the withdrawn rule, the candidate, and undecidable.

    `base` and `other` are steps of the scale grid: B's and A's totals over the truth's mean.
    """
    b, a = SCALES[base + 14], SCALES[other + 14]
    log_ratio = np.log(a / b)
    direction = np.sign(log_ratio)
    gain = counts.sum(axis=1) * log_ratio - (a - b) * mean * counts.shape[1]
    forward = direction * seed_free(family[base + 14][0], counts).location
    reverse = -direction * seed_free(family[other + 14][0], counts).location
    withdrawn = (gain > 0) & (forward > stats.norm.ppf(0.95)) & (reverse <= stats.norm.ppf(0.80))

    kept = np.stack(
        [np.any([~seed_free(law, counts).any for law in members], axis=0) for members in family]
    )
    theta_positive = np.array([scale * log_ratio - (a - b) > 0 for scale in SCALES])
    at_end = kept[0] | kept[-1]
    prefers_a = kept.any(axis=0) & ~at_end & ~(kept & ~theta_positive[:, None]).any(axis=0)
    return float(withdrawn.mean()), float(prefers_a.mean()), float(at_end.mean())


def preference_rules(rng: np.random.Generator) -> None:
    schedules = 2_000
    beds = ((0.9, 55), (6.0, 55), (3.0, 110))
    families = {
        (mean, wide): [family_members(scale, mean, wide) for scale in SCALES]
        for mean, _ in beds
        for wide in (False, True)
    }
    heading(
        "6. Preferring a strictly worse challenger: right mean, wrong clustering",
        f"B's mean is exact, A is at 0.79 times it. Share of {schedules:,} schedules preferring A: "
        "the withdrawn rule / the candidate / the candidate with yield x 2 and x 3 added to its "
        "family. 29 scales from 0.20 to 5.01, centred on 1; reaching either end is not decidable.",
    )
    truths: tuple[tuple[str, dict[str, float]], ...] = (
        ("B's own law", {}),
        ("half the roots, yield x 2", {"mean_yield": 2 * YIELD}),
        ("a third of the roots, yield x 3", {"mean_yield": 3 * YIELD}),
        ("a fifth of the roots, yield x 5", {"mean_yield": 5 * YIELD}),
        ("productivity exponent 1.95", {"alpha": 1.95}),
        ("cap 1.5 units higher", {"cap": CAP + 1.5}),
        ("twice the roots, yield x 0.5", {"mean_yield": YIELD / 2}),
    )
    rows: list[list[object]] = []
    for name, change in truths:
        cells: list[object] = [name]
        for mean, windows in beds:
            counts = cluster_law(mean, **change).draw(rng, (schedules, windows))
            old, small, _ = preference_rates(families[mean, False], mean, counts, 0, -2)
            _, wide, _ = preference_rates(families[mean, True], mean, counts, 0, -2)
            cells.append(f"{old:.3f} / {small:.3f} / {wide:.3f}")
        rows.append(cells)
    table(["Truth", *(f"mean {mean}, W = {windows}" for mean, windows in beds)], rows)

    heading(
        "7. Preferring the worse forecast: right clustering, both means wrong",
        "B at 1.12 to 1.58 and A at 0.50 to 0.79 times the truth, every cell in which A is worse. "
        "Largest share over cells.",
    )
    rows = []
    for mean, windows in beds[:2]:
        worst = {"withdrawn": (0.0, ""), "candidate": (0.0, "")}
        for base in (1, 2, 3, 4):
            for other in (-6, -4, -3, -2):
                b, a = SCALES[base + 14], SCALES[other + 14]
                if np.log(a / b) - (a - b) >= 0:
                    continue
                counts = cluster_law(mean).draw(rng, (schedules, windows))
                old, small, _ = preference_rates(families[mean, False], mean, counts, base, other)
                where = f"B {b:.2f}, A {a:.2f}"
                worst["withdrawn"] = max(worst["withdrawn"], (old, where))
                worst["candidate"] = max(worst["candidate"], (small, where))
        rows += [[mean, windows, rule, *cell] for rule, cell in worst.items()]
    table(["Mean", "Windows", "Rule", "Largest share", "Cell"], rows)

    heading(
        "8. Power of the candidate: the challenger is exactly right",
        "Share preferring A, by B's total over the truth; smaller family / wider family. "
        "'At end' is the share the end-of-grid rule makes undecidable (smaller family).",
    )
    rows = []
    for mean, windows in beds[:2]:
        for base in (6, 3, -4, -6):
            counts = cluster_law(mean).draw(rng, (schedules, windows))
            _, small, at_end = preference_rates(families[mean, False], mean, counts, base, 0)
            _, wide, _ = preference_rates(families[mean, True], mean, counts, base, 0)
            total = f"{SCALES[base + 14]:.2f}"
            rows.append([mean, windows, total, f"{small:.3f} / {wide:.3f}", at_end])
    table(["Mean", "Windows", "B / truth", "Prefers A", "At end"], rows)


def sequential_dependence(rng: np.random.Generator) -> None:
    schedules, draws, windows = 4_000, 1_000, 55
    heading(
        "9. Size under sequential dependence",
        "The mean number of roots in a window is n0 + eta x (the previous window's count, at most "
        f"60). {windows} windows, {schedules:,} schedules, law-product reference of {draws:,} "
        "draws a schedule. Nominal: 0.0167 per two-sided component, 0.05 for any; the normal "
        "reference column is the dispersion component on its high side, nominal 0.0083.",
    )
    rows: list[list[object]] = []
    for name, base, eta in (("quiet", 1.65, 1.5), ("stronger", 0.75, 2.5), ("active", 11.0, 1.5)):
        laws = [Law(compound(base + eta * n, root_pmf(YIELD))) for n in range(61)]
        cdf = np.stack([law.cdf for law in laws])
        previous = np.zeros(schedules, dtype=np.int64)
        observed = np.zeros((2, schedules))
        variance = np.zeros((2, schedules))
        reference = np.zeros((2, schedules, draws))
        single = np.zeros(schedules, dtype=bool)
        events = 0
        for step in range(-30, windows):
            state = np.minimum(previous, 60)
            previous = np.minimum((cdf[state] < rng.random((schedules, 1))).sum(axis=1), TOP - 1)
            if step < 0:
                continue
            events += int(previous.sum())
            for index in np.unique(state):
                law, here = laws[index], np.flatnonzero(state == index)
                simulated = law.draw(rng, (here.size, draws))
                single[here] |= law.window_p[previous[here]] <= LEVEL / (3 * windows)
                for part, values in enumerate((law.score, law.square)):
                    observed[part, here] += values[previous[here]]
                    variance[part, here] += law.pmf @ values**2
                    reference[part, here] += values[simulated]
        less = 1 + (reference <= observed[:, :, None]).sum(axis=2)
        more = 1 + (reference >= observed[:, :, None]).sum(axis=2)
        p_value = 2 * np.minimum(less, more) / (draws + 1)
        rejects = p_value <= LEVEL / 3
        normal_high = float((observed[1] / np.sqrt(variance[1]) > Z_COMPONENT).mean())
        rows.append(
            [
                name,
                events / (schedules * windows),
                float(rejects[0].mean()),
                float(rejects[1].mean()),
                float((rejects.any(axis=0) | single).mean()),
                normal_high,
            ]
        )
    table(["Toy", "Mean", "Location", "Dispersion", "Any", "Dispersion high, normal ref."], rows)


def main() -> None:
    print(
        "# SYNTHETIC toy simulations behind INFERENCE_DESIGN.md\n\n"
        "Written by `docs/evidence/inference_toys.py`; do not edit. The laws are invented. "
        "Nothing here is evidence about any model, region or published result. A share p from n "
        "schedules has a standard error of sqrt(p (1 - p) / n). "
        f"Seed {SEED}, numpy {np.__version__}, scipy {scipy.__version__}.\n"
    )
    streams = np.random.default_rng(SEED).spawn(6)
    poisson_n_test()
    interval_miss_rates(streams[0])
    rank_test_size_and_power(streams[1])
    dispersion_gate(streams[2])
    vague_and_sharp_laws(streams[3])
    preference_rules(streams[4])
    sequential_dependence(streams[5])


if __name__ == "__main__":
    main()
