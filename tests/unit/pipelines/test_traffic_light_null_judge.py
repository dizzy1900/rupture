"""The arithmetic of the traffic-light null's judge, on small made-up row files.

The codes, counts and ratios below are random numbers drawn here with a fixed seed. They are test
inputs for arithmetic: no simulated sequence, no earthquake and no result is among them.
"""

from __future__ import annotations

import itertools
import json
import math
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from scipy import stats

from rupture.pipelines import traffic_light_null_judge

judge: Any = traffic_light_null_judge
Columns = dict[str, np.ndarray]
Made = tuple[Columns, Any]  # the made-up rows and their figures
Figures = dict[str, tuple[float, float, float]]  # value and limits
N_F, N_A = 90, 36
VARIANTS = judge.VARIANTS
FIRST_BATCH = 900  # batches from 900 on are never judged
REGISTERED, FEW = judge.RESAMPLES, 40  # the made-up files need no more than FEW


def made_up(seed: int, n_f: int = N_F, n_a: int = N_A) -> tuple[Columns, Columns]:
    """Random arrays in the shapes of ``formats.md`` section 4. Test inputs, not results."""
    rng = np.random.default_rng([20270101, seed])
    worlds = len(judge.WORLDS)
    n = n_f + n_a
    kind = np.r_[np.where(rng.random(n_f) < 0.2, 2, 1), np.zeros(n_a, dtype=int)]
    t2 = np.r_[10.0 ** rng.uniform(-1.2, 2.0, n_f), np.full(n_a, np.nan)]
    partner = np.r_[np.full(n_f, -1), rng.permutation(n_f)[:n_a]]
    rows: Columns = {
        "batch": np.full(n, FIRST_BATCH), "case": np.arange(n), "kind": kind, "t2": t2,
        "m1": np.full(n, 6.0), "m2": np.where(np.isnan(t2), np.nan, 6.5), "partner": partner,
        "phi": rng.random(n), "n_events": rng.integers(10, 9000, n),
        "pool": rng.random((n, worlds, 2, 2)) < 0.4,
        "refn": rng.integers(50, 400, (n, worlds, 2)),
    }  # fmt: skip

    def codes(shape: tuple[int, ...]) -> np.ndarray:
        weight = [0.02, 0.05, 0.03, 0.1, 0.25, 0.25, 0.3]
        return rng.choice(np.arange(-4, 3), size=shape, p=weight).astype(np.int8)

    def kept(shape: tuple[int, ...]) -> np.ndarray:
        return (10.0 ** rng.uniform(1.9, 3.8, shape)).astype(np.int32)

    for row, count, many, extra in (
        ("F", n_f, 384, ()), ("B", n_f, 768, (2,)), ("A", n_a, 768, (2,)), ("P", n_a, 384, ()),
    ):  # fmt: skip
        rows[f"grid_{row}"] = codes((count, worlds, many))
        rows[f"nk_{row}"] = kept((count, worlds, 4, 2, *extra))
        rows[f"nkc_{row}"] = kept((count, worlds, 4))
        rows[f"var_{row}"] = codes((count, worlds, 4, 2, 6, 4))
        ratio = rng.uniform(0.5, 1.5, rows[f"var_{row}"].shape).astype(np.float32)
        rows[f"rat_{row}"] = np.where(rows[f"var_{row}"] >= 0, ratio, np.float32(np.nan))
    chain = np.flatnonzero(kind[:n_f] == 2)
    rows["grid_B"][chain] = rows["var_B"][chain] = -9
    for row, count in (("F", n_f), ("A", n_a)):
        rows[f"rt_{row}"] = codes((count, worlds, 24))
        rows[f"rtk_{row}"] = kept((count, worlds, 2, 3))
        rows[f"fn_{row}"] = rng.integers(50, 400, (count, worlds, 4))
    gone = t2[:n_f, None] <= np.repeat(np.tile(judge.TIMES, 2), 4)
    rows["rt_F"] = np.where(gone[:, None, :], np.int8(-9), rows["rt_F"])
    more = 40
    labels = {
        k: np.r_[rows[k], np.full(more, v)]
        for k, v in (("batch", FIRST_BATCH + 1), ("m1", 6.0), ("t2", np.nan), ("m2", np.nan))
    }
    labels["case"] = np.r_[rows["case"], np.arange(more)]
    labels["kind"] = np.r_[kind, np.where(np.arange(more) < 5, 3, 0)]
    return rows, labels


def store(work: Path, name: str, rows: Columns, labels: Columns, **stamp: Any) -> None:
    made_by = {"code": "c0de", "plan": judge.plan_hash(), **stamp}
    meta = {"stamp": made_by, "processor_seconds": 1.5}
    for kind, columns in (("rows", rows), ("labels", labels)):
        np.savez(
            work / f"{kind}-{name}.npz",
            meta=np.array(json.dumps(meta)),
            allow_pickle=False,
            **columns,
        )


@pytest.fixture(scope="module", autouse=True)
def fewer_resamples() -> Iterator[None]:
    judge.RESAMPLES = FEW
    yield
    judge.RESAMPLES = REGISTERED


@pytest.fixture(scope="module")
def ga(fewer_resamples: None) -> Made:
    rows, labels = made_up(1)
    # Two catalogue worlds made the same, to see that they share their resamples.
    for values in rows.values():
        if values.ndim > 2 and values.shape[1] == len(judge.WORLDS):
            values[:, 3] = values[:, 1]
    return rows, judge.Skeleton("GA", rows, labels)


@pytest.fixture(scope="module")
def figures(ga: Made) -> Figures:
    found = ga[1].found
    value, low, high, _ = found.columns()
    assert len(set(found.keys)) == len(found.keys)
    return dict(zip(found.keys, zip(value, low, high, strict=True), strict=True))


# --------------------------------------------------------------------------- shares
def gap_class(t: float) -> int:
    return sum(t >= end for end in (0.5, 3.0, 10.0))


def slow_rows(rows: Columns, row: str) -> list[tuple[int, int]]:
    """(index in the row's own arrays, index among all judged cases)."""
    letter, gap = row[0], row[1:]
    out = []
    for i, kind in enumerate(rows["kind"]):
        t2 = rows["t2"][i]
        if letter == "F" and kind in (1, 2):
            out += [(i, i)] if not gap or gap_class(t2) == int(gap) else []
        elif letter == "B" and kind == 1:
            out.append((i, i))
        elif letter in "AP" and kind == 0:
            t2 = rows["t2"][rows["partner"][i]]
            if letter == "A" or not gap or gap_class(t2) == int(gap):
                out.append((i - N_F, i))
    return out


def slow_share(rows: Columns, key: str, take: np.ndarray | None = None) -> float:
    """One share key by a plain loop over the cases."""
    _, world, setting, rv, variant, row, cls, stat = key.split("|")
    if row == "M":
        parts = [
            slow_share(rows, "|".join([*key.split("|")[:5], r, cls, stat]), take) for r in "AB"
        ]
        return parts[0] if stat == "n" else (25 * parts[0] + 2 * parts[1]) / 27
    w, letter = judge.WORLDS.index(world), row[0]
    first, main = {"K": (0, 1), "R": (1, 1), "A": (2, 0)}[setting]
    blind = first if letter in "FP" else main
    ref, value = rv.split(":")
    at = (w, blind, ("text", "program").index(ref), judge.VALUES.index(value))
    x = judge.VARIANTS.index(variant)
    tally, judged = {0: 0.0, 1: 0.0, 2: 0.0}, 0.0
    for own, case in slow_rows(rows, row):
        weight = 1.0 if take is None else float(take[case])
        judged += weight
        code = int(rows[f"var_{letter}"][(own, *at, x)])
        place = (own, w, blind, 0) if letter in "FP" else (own, w, blind, 0, 0)
        kept = rows[f"nkc_{letter}"][own, w, blind] if x >= 2 else rows[f"nk_{letter}"][place]
        pool = bool(rows["pool"][case, w, int(letter == "B"), 0])
        inside = {
            "full": kept >= 400, "small": kept < 400, "mid": 400 <= kept < 2000,
            "big": kept >= 2000, "all": True, "box": kept >= 400 and not pool,
            "pool": kept >= 400 and pool,
        }[cls]  # fmt: skip
        if code >= 0 and inside:
            tally[code] += weight
    n = sum(tally.values())
    if stat in ("n", "usable"):
        return n if stat == "n" else n / judged
    return tally[("red", "yellow", "green").index(stat)] / n if n else math.nan


def test_every_kind_of_share_is_that_of_a_plain_loop(ga: Made, figures: Figures) -> None:
    rows = ga[0]
    rng = np.random.default_rng(3)
    for row, cls, stat in itertools.product(judge.ROWS, judge.CLASSES, judge.STATS):
        for _ in range(2):
            world, setting, ref, value, variant = (
                rng.choice(list(x))
                for x in (judge.WORLDS, judge.SETTINGS, judge.REFERENCES, judge.VALUES, VARIANTS)
            )  # fmt: skip
            tail = f"{setting}|{ref}:{value}|{variant}|{row}|{cls}|{stat}"
            key = f"GA|{world}|{tail}"
            slow = slow_share(rows, key)
            assert figures[key][0] == pytest.approx(slow, rel=1e-12, abs=1e-14, nan_ok=True), key
            if world != "W1":
                added = slow - slow_share(rows, f"GA|W1|{tail}")
                fast = figures[f"d|W1|{key}"][0]
                assert fast == pytest.approx(added, rel=1e-9, abs=1e-12, nan_ok=True), key


def test_limits_are_the_percentiles_over_the_registered_resamples(
    ga: Made, figures: Figures
) -> None:
    rows, skeleton = ga
    rng = np.random.default_rng(np.random.SeedSequence([20270101, 112, 99, 0]))
    take_f = rng.multinomial(N_F, np.full(N_F, 1 / N_F), size=FEW)
    take_a = rng.multinomial(N_A, np.full(N_A, 1 / N_A), size=FEW)
    takes = np.concatenate([take_f, take_a], axis=1)
    assert REGISTERED == 1000
    assert np.array_equal(skeleton.w_f[1:], take_f)
    for key in ("GA|W5|A|text:mean|careful|M|all|green", "GA|PC|K|text:all|plain|P|full|red"):
        slow = [slow_share(rows, key, take) for take in takes]
        assert figures[key][1:] == pytest.approx(np.percentile(slow, [2.5, 97.5]), rel=1e-9)


def test_a_kind_of_row_that_no_case_has_gives_no_share_and_no_error() -> None:
    weights = judge.times_taken(4, np.random.default_rng(1))
    none = np.zeros((0, 2, 6), dtype=bool)
    assert np.array_equal(judge.weigh(weights[:, :0], none), np.zeros((FEW + 1, 2, 6)))
    codes = np.ones((4, 3, 2), dtype=np.int8)
    counts = judge.tally(weights, np.zeros(0, dtype=np.int64), codes, codes)
    assert counts.shape == (FEW + 1, 3, 2, len(judge.CLASSES), 3)
    shares = judge.shares_of(counts, np.zeros(FEW + 1))
    assert np.isnan(shares[..., [0, 1, 2, 4]]).all()
    assert (shares[..., 3] == 0).all()


def test_the_same_figure_in_two_worlds_gets_the_same_limits(ga: Made, figures: Figures) -> None:
    same = [k for k in figures if "|W2a|" in k and not k.startswith("fdist")]
    assert len(same) > 1000
    for key in same[::11]:
        twin = figures[key.replace("|W2a|", "|W3|")]
        np.testing.assert_array_equal(figures[key], twin, err_msg=key)
    again = judge.times_taken(N_F, judge.stream(judge.RESAMPLE, 0))
    assert np.array_equal(again, ga[1].w_f)


def test_limits_are_linear_percentiles_and_none_where_a_resample_has_no_value() -> None:
    draws = np.random.default_rng(5).normal(size=(1000, 3))
    draws[7, 2] = np.nan
    low, high = judge.limits_of(draws.copy())
    want = np.percentile(draws[:, :2], [2.5, 97.5], axis=0)
    np.testing.assert_allclose([low[:2], high[:2]], want, rtol=1e-12)
    assert math.isnan(low[2])
    assert math.isnan(high[2])


# --------------------------------------------------------------------------- derived figures
def test_differences_and_table_figures(ga: Made, figures: Figures) -> None:
    def value(key: str) -> float:
        return float(figures[key][0])

    start = "GA|W2b"
    both = "text:all|plain"
    assert value(f"d|FP|{start}|K|{both}|all|red") == pytest.approx(
        value(f"{start}|K|{both}|F|full|red") - value(f"{start}|K|{both}|P|full|red")
    )
    assert value(f"d|PA|{start}|A|{both}|red") == pytest.approx(
        value(f"{start}|A|{both}|P|full|red") - value(f"{start}|A|{both}|A|full|red")
    )
    r_f, g_f = (value(f"{start}|R|program:all|check|F|full|{c}") for c in ("red", "green"))
    r_m, g_m = (value(f"{start}|R|program:maxg|check|M|full|{c}") for c in ("red", "green"))
    table = f"{start}|R|program|check"
    assert value(f"{table}|acc") == pytest.approx(
        (2 * r_f + 27 * g_m) / (2 * (r_f + g_f) + 27 * (g_m + r_m))
    )
    assert value(f"{table}|bacc") == pytest.approx((r_f / (r_f + g_f) + g_m / (g_m + r_m)) / 2)
    assert value(f"{table}|acc_strict") == pytest.approx((2 * r_f + 27 * g_m) / 29)
    assert value(f"{table}|bacc_strict") == pytest.approx((r_f + g_m) / 2)
    p_f = value(f"{start}|K|text:all|careful|F1|full|red")
    p_f *= value(f"{start}|A|text:all|careful|F3|full|red")
    assert value(f"PF|{start}|text|careful") == pytest.approx(p_f)
    assert value(f"PFany|{start}|K|text|plain") == pytest.approx(
        value(f"{start}|K|{both}|F|full|red") ** 2
    )
    shares = [
        [value(f"{start}|K|text:mean|careful|{r}|full|{c}") for c in ("red", "yellow", "green")]
        for r in "AB"
    ]
    p_m = judge.enumerated(*shares)
    assert value(f"PM|{start}|2d|text:mean|careful") == pytest.approx(p_m, rel=1e-9)
    assert value(f"Ptable|{start}|text|careful") == pytest.approx(p_f * p_m, rel=1e-9)


def test_dependence_linearity_and_arm_x_are_those_of_a_plain_loop(
    ga: Made, figures: Figures
) -> None:
    rows, w = ga[0], 4
    full_f, full_b = rows["nk_F"][:, w, 0, 0] >= 400, rows["nk_B"][:, w, 1, 0, 0] >= 400
    pairs = [
        (rows["var_F"][i, w, 0, 1, 0, 0] == 0, rows["var_B"][i, w, 1, 1, 5, 0] == 2)
        for i in range(N_F)
        if rows["kind"][i] == 1 and full_f[i] and full_b[i]
        and rows["var_F"][i, w, 0, 1, 0, 0] >= 0 and rows["var_B"][i, w, 1, 1, 5, 0] >= 0
    ]  # fmt: skip
    red, green = (float(np.mean([p[k] for p in pairs])) for k in (0, 1))
    joint = float(np.mean([p[0] and p[1] for p in pairs]))
    assert figures["dep|GA|W4a|program"][0] == pytest.approx(joint - red * green)

    lost = []
    for row, blind, count in (("F", 0, N_F), ("A", 1, N_A)):
        for i in range(count):
            kept = rows[f"nk_{row}"][i, w, blind, 0].ravel()[0]
            plain, check = rows[f"var_{row}"][i, w, blind, 0, 0, :2]
            if kept >= 400 and plain >= 0:
                lost.append(check < 0)
    assert figures["linearity|GA|W4a|removed"][0] == pytest.approx(np.mean(lost))

    def chosen(row: str, value: int, colour: int, every: bool) -> float:
        hits = []
        for own, _ in slow_rows(rows, row):
            codes = [c for c in rows[f"var_{row}"][own, w, :, 0, value, 0] if c >= 0]
            if codes:
                hits.append((all if every else any)(c == colour for c in codes))
        return float(np.mean(hits))

    start = "GA|W4a|text"
    assert figures[f"X|kind|{start}|F|red"][0] == pytest.approx(chosen("F", 0, 0, False))
    assert figures[f"X|unkind|{start}|F|red"][0] == pytest.approx(chosen("F", 0, 0, True))
    for end, name, colour, every in (
        ("kind", "green", 2, False), ("unkind", "green", 2, True), ("unkind", "red", 0, False),
    ):  # fmt: skip
        want = (25 * chosen("A", 1, colour, every) + 2 * chosen("B", 1, colour, every)) / 27
        assert figures[f"X|{end}|{start}|M|{name}"][0] == pytest.approx(want)


def test_real_time_figures_and_ranges_are_those_of_a_plain_loop(
    ga: Made, figures: Figures, monkeypatch: pytest.MonkeyPatch
) -> None:
    rows, w = ga[0], 2
    b, t, m, v = 1, 2, 0, 1
    combination = np.ravel_multi_index((b, t, m, v), (2, 3, 2, 2))
    codes = {}
    for row, column in (("F", "F"), ("M", "A")):
        got = rows[f"rt_{column}"][:, w, combination]
        codes[row] = got[(got >= 0) & (rows[f"rtk_{column}"][:, w, b, t] >= 400)]
    start = f"rt|GA|W2b|b{b}t{t}m{m}v{v}"
    (x_f, n_f), (x_m, n_m) = ((int((c == 0).sum()), c.size) for c in codes.values())
    assert figures[f"{start}|F|red"][0] == pytest.approx(x_f / n_f)
    assert figures[f"{start}|M|n"][0] == n_m
    odds = (x_f + 0.5) * (n_m - x_m + 0.5) / ((n_f - x_f + 0.5) * (x_m + 0.5))
    assert figures[f"{start}|psi"][0] == pytest.approx(odds)
    assert figures[f"{start}|coloured|M"][0] == pytest.approx(np.mean(codes["M"] != 1))
    after = int((rows["t2"][:N_F] > 3.0).sum())
    assert figures["rt|GA|ratio|1"][0] == pytest.approx((N_A + 35) / after)

    monkeypatch.setattr(judge, "LEAST_ROWS", 18)
    monkeypatch.setattr(judge, "LEAST_B_ROWS", 20)
    few = object.__new__(judge.Skeleton)
    few.rows, few.found = rows, judge.Found()
    few._ranges("GA|W2b", w)
    found = few.found.flat()
    for name, shape, letters in (("F|red", (4, 2, 2, 2, 2, 6), "F"),
                                 ("M|green", (4, 2, 2, 2, 2, 2, 6), "AB")):  # fmt: skip
        every = []
        for flat in range(int(np.prod(shape))):
            at = np.unravel_index(flat, shape)
            shares = []
            for letter in letters:
                place: Any = (slice(None), w, at[0], at[3], *at[5:-1])
                kept = rows[f"nk_{letter}"][place]
                got = rows[f"grid_{letter}"][:, w, flat]
                got = got[(got >= 0) & (kept >= (400, 250)[at[2]])]
                enough = got.size >= (20 if letter == "B" else 18)
                shares.append(
                    float(np.mean(got == (0 if letters == "F" else 2))) if enough else None
                )
            had = [x for x in shares if x is not None]
            if len(had) == len(letters):
                every.append(had[0] if len(had) == 1 else (25 * had[0] + 2 * had[1]) / 27)
        assert found[f"range|GA|W2b|{name}|count"] == len(every) > 0
        assert found[f"range|GA|W2b|{name}|median"] == pytest.approx(np.median(every))
        assert found[f"range|GA|W2b|{name}|max"] == pytest.approx(max(every))


def test_the_f_distribution_beside_the_pool_rows(ga: Made, figures: Figures) -> None:
    rows, chances = ga[0], []
    for i in range(N_F):
        full = rows["nk_F"][i, 0, 1, 0] >= 400
        if rows["var_F"][i, 0, 1, 0, 0, 0] >= 0 and full and rows["pool"][i, 0, 0, 0]:
            freedom = (2 * rows["refn"][i, 0, 0], 2 * rows["fn_F"][i, 0, 1])
            chances.append(stats.f.cdf(0.9, *freedom))
    assert figures["fdist|GA|R|red"][0] == pytest.approx(np.mean(chances))
    # Plan, section 2: 100 events against 158 give 0.20 red and 0.23 green.
    law = stats.f(2 * 158, 2 * 100)
    assert (law.cdf(0.9), law.sf(1.1)) == pytest.approx((0.20, 0.23), abs=0.01)


# --------------------------------------------------------------------------- the published table
def test_the_table_chance_is_that_of_all_outcomes_for_few_rows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    a, b = (0.2, 0.3, 0.5), (0.1, 0.25, 0.65)
    monkeypatch.setattr(judge, "MANY_A", 5)
    monkeypatch.setattr(judge, "LEAST_GREEN", 4)
    want = 0.0
    for colours in itertools.product(range(3), repeat=7):  # five rows of a, two of b
        if colours.count(2) >= 4 and colours.count(0) <= 1:
            want += math.prod((a if i < 5 else b)[c] for i, c in enumerate(colours))
    assert float(judge.table_chance(np.array(a), np.array(b))) == pytest.approx(want, rel=1e-12)
    assert judge.enumerated(a, b) == pytest.approx(want, rel=1e-12)


@pytest.mark.parametrize("shares", judge.MADE_UP)
def test_the_table_chance_is_that_of_a_count_row_by_row(
    shares: tuple[tuple[float, float], ...],
) -> None:
    (ga_, ra), (gb, rb) = shares
    state = np.zeros((28, 28))  # by green and by red so far
    state[0, 0] = 1.0
    for green, red in [(ga_, ra)] * 25 + [(gb, rb)] * 2:
        after = (1.0 - green - red) * state
        after[1:] += green * state[:-1]
        after[:, 1:] += red * state[:, :-1]
        state = after
    want = state[18:, :2].sum()
    a, b = np.array([ra, 1 - ra - ga_, ga_]), np.array([rb, 1 - rb - gb, gb])
    assert float(judge.table_chance(a, b)) == pytest.approx(want, rel=1e-12)
    assert judge.enumerated(a, b) == pytest.approx(want, rel=1e-12)


def test_published_figures() -> None:
    assert judge.PUBLISHED["published|acc"] == pytest.approx(0.952, abs=5e-4)
    assert judge.PUBLISHED["published|bacc"] == pytest.approx(0.974, abs=5e-4)
    assert judge.PUBLISHED["published|bacc_strict"] == pytest.approx(0.83, abs=5e-3)
    assert judge.PUBLISHED["knownothing|acc"] == pytest.approx(0.905, abs=5e-4)
    # formats.md names one key of the rule that knows nothing, and the recount knows no other
    assert [k for k in judge.PUBLISHED if k.startswith("knownothing")] == ["knownothing|acc"]


# --------------------------------------------------------------------------- sizes
@pytest.mark.parametrize(("k", "odds", "n"), [(19, 1, 3), (19, 5, 4), (30, 10, 6), (19, 2, 9)])
def test_power_is_that_of_scipys_noncentral_law(k: int, odds: int, n: int) -> None:
    hit, alarm, others = 0.75, 0.1, k * n
    want = 0.0
    low, high = stats.binom.ppf([1e-10, 1 - 1e-10], others, alarm).astype(int)
    for x, y in itertools.product(range(n + 1), range(low, high + 1)):
        law = stats.nchypergeom_fisher(others + n, n, x + y, odds)
        if law.pmf(np.arange(x, n + 1)).sum() <= 0.025:
            want += stats.binom.pmf(x, n, hit) * stats.binom.pmf(y, others, alarm)
    assert judge.power_of(judge.rejected(k, odds, n), hit, alarm) == pytest.approx(want, rel=1e-9)


@pytest.mark.parametrize(("g1", "g0"), [(0.8, 0.3), (18 / 27, 0.4), (0.46, 0.2), (0.8, 0.5)])
def test_green_rows_needed_is_the_first_size_with_enough_power(g1: float, g0: float) -> None:
    def power(n: int) -> float:
        for least in range(n + 1):
            if stats.binom.pmf(np.arange(least, n + 1), n, g0).sum() <= 0.025:
                return float(stats.binom.pmf(np.arange(least, n + 1), n, g1).sum())
        return 0.0

    n = judge.need_green(g1, g0)
    assert power(n) >= 0.8
    assert all(power(k) < 0.8 for k in range(1, n))
    assert judge.need_green(0.46, 0.5) == 0


def test_need_is_the_smallest_listed_size() -> None:
    flat = judge.sizes(new_rows=(1, 2, 3, 4, 5, 6, 8)).flat()
    for key, value in flat.items():
        if key.startswith("need|"):
            tail = key.removeprefix("need|")
            good = [n for n in (1, 2, 3, 4, 5, 6, 8) if flat[f"power|{tail}|{n}"] >= 0.8]
            assert value == (good[0] if good else 0)
    assert flat["need|19|1|0.9|0.04"] > 0
    middle, low, high = judge.years(4)
    assert (middle, low, high) == pytest.approx((68.0, 4 * 34 / 7.2247, 4 * 34 / 0.24221), rel=1e-4)


# --------------------------------------------------------------------------- words and marks
@pytest.mark.parametrize(
    ("low", "high", "enough", "word"),
    [
        (0.05, 0.2, True, "reached"),
        (0.0499, 0.2, True, "in between"),
        (0.0, 0.05, True, "in between"),
        (0.0, 0.0499, True, "rare"),
        (0.0, 0.001, True, "rare"),
        (0.0, 0.00099, True, "not found in what was tried"),
        (0.3, 0.4, False, "too few rows"),
        (math.nan, math.nan, True, "too few rows"),
    ],
)
def test_words_at_their_thresholds(low: float, high: float, enough: bool, word: str) -> None:
    assert judge.word_of(low, high, enough) == word


def test_a_word_needs_enough_rows_of_each_kind(ga: Made) -> None:
    skeleton = ga[1]
    assert set(skeleton.words.values()) == {"too few rows"}  # 90 and 36 made-up cases
    key = "PM|GA|W1|2d|text:mean|plain"
    flat = skeleton.found.flat()
    start = "GA|W1|K|text:mean|plain"
    assert skeleton.behind[key] == [flat[f"{start}|{r}|full|n"] for r in "AB"]
    assert all(k.split("|")[0] in ("PF", "PM", "Ptable") for k in skeleton.words)


def test_the_recount_tolerances() -> None:
    assert judge.agree(0.5, 0.5 * (1 + 0.9e-9))
    assert not judge.agree(0.5, 0.5 * (1 + 2e-9))
    assert judge.agree(1e-13, 9e-13)
    assert not judge.agree(1e-13, 2e-12)
    assert judge.agree(math.nan, None)
    assert not judge.agree(0.0, None)
    assert not judge.agree(2000.0, 2001.0)


def test_the_recount_counts_what_differs_and_what_is_missing(ga: Made) -> None:
    found = ga[1].found.shown()
    flat = found.flat()
    same = judge.Recount(flat)
    same.compare(found)
    mark = same.mark()
    assert (mark["state"], mark["compared"], mark["differing"]) == ("passed", len(flat), 0)
    key = "PF|GA|W1|text|plain"
    wrong = judge.Recount({**flat, key: flat[key] + 1e-6})
    wrong.compare(found)
    assert wrong.mark()["state"] == "failed"
    assert wrong.mark()["examples"][0]["key"] == key
    short = judge.Recount({k: v for k, v in flat.items() if k != key})
    short.compare(found)
    assert short.mark()["state"] == "failed"
    assert short.mark()["not_recounted_examples"] == [key]
    assert judge.Recount(None).mark()["state"] == "pending"


def test_marks_are_read_wherever_a_check_keeps_them() -> None:
    assert judge.said({"K1": {"passed": True}}, "K1") is True
    assert judge.said({"passed": {"K1": False}}, "K1") is False
    assert judge.said({"marks": {"K8": {"passed": True}}}, "K8") is True
    assert judge.said({"K1": {"note": 1}}, "K1") is None
    assert judge.said(None, "K1") is None


def test_words_are_withheld_unless_the_marks_pass() -> None:
    passed = {f"K{i}": {"state": "passed"} for i in range(1, 9)}
    words = {"PF|GA|W1|text|plain": "rare", "PM|GA|W1|2d|text:mean|plain": "reached",
             "PM|GA|W1|2d|text:all|plain": "rare"}  # fmt: skip
    assert judge.words_of(words, passed) == words
    assert "K4 failed" in judge.words_of(words, {**passed, "K4": {"state": "failed"}})["withheld"]
    # amendment 1: nothing is stepped, so K8 withholds no word
    assert judge.words_of(words, {**passed, "K8": {"state": "not needed"}}) == words


def test_a_mark_counts_only_for_the_rows_it_was_made_of() -> None:
    made_by = {"code": "c0de", "plan": "p1an", "sizes": {}}
    other = {**made_by, "sizes": {"chunk": 1}}  # the stored cases do not depend on the sizes
    good = {"study": other, "stamp": {"program": "slow", "plan": "p1an"}}
    assert judge.other_making(None, made_by) is None
    assert judge.other_making(good, made_by) is None
    assert judge.other_making({"stamp": made_by}, made_by) is None  # the study's own check
    assert "code" in judge.other_making({**good, "study": {**other, "code": "0"}}, made_by)
    assert "code" in judge.other_making({}, made_by)
    assert "pages" in judge.other_making({**good, "stamp": {"plan": "0"}}, made_by)


def test_every_key_is_compared_with_the_recounts_own_list(ga: Made, tmp_path: Path) -> None:
    found = ga[1].found.shown()  # as many keys as the arithmetic needs
    value = found.columns()[0].copy()
    keys = np.array([k.encode("ascii") for k in found.keys])
    told_right = found.flat()
    path = tmp_path / "recount-judged-GA.npz"

    def mark(values: np.ndarray, names: np.ndarray = keys, **told: str) -> dict[str, Any]:
        np.savez(path, key=names, value=values)
        listed = {path.name: {"sha256": judge.sha256_hex(path.read_bytes()), **told}}
        again = judge.Recount(told_right)
        again.compare(found)
        again.compare_whole("GA", found, {"large_lists": listed}, tmp_path)
        return dict(again.mark())

    fine = mark(value)
    assert fine["state"] == "passed"
    assert fine["every_key_of_the_work_directory"]["GA"]["compared"] == value.size > 10_000
    wrong, place = value.copy(), int(np.flatnonzero(np.isfinite(value))[1000])
    wrong[place] += 1e-6
    bad = mark(wrong)
    assert bad["state"] == "failed"
    examples = bad["every_key_of_the_work_directory"]["GA"]["examples"]
    assert [e["key"] for e in examples] == [found.keys[place]]
    wrong = value.copy()
    wrong[np.isnan(value).argmax()] = 0.0  # a value where there is none
    assert mark(wrong)["state"] == "failed"
    assert mark(value, keys[::-1])["state"] == "failed"
    assert mark(value, sha256="0")["state"] == "failed"
    listed = {path.name: {"sha256": judge.sha256_hex(path.read_bytes())}}
    unknown = judge.Recount(told_right)
    told = {"large_lists": listed, "keys_not_understood": ["x"]}
    unknown.compare_whole("GA", found, told, tmp_path)
    assert unknown.whole["GA"]["state"] == "failed"
    alone = judge.Recount(told_right)
    alone.compare(found)
    alone.compare_whole("GA", found, {}, tmp_path)
    assert alone.mark()["state"] == "pending"


def test_keys_come_back_from_the_evidence_tables(ga: Made) -> None:
    flat = ga[1].found.shown().flat()
    tables = judge.packed(flat, whole=True)
    assert judge.unpacked(tables) == flat
    assert len(tables) < 40
    wanted = [
        "GA|W5|A|program:all|careful+check|P2|full|green", "d|FP|GA|W1|R|text:all|careful|3|red",
        "GA|W2b|K|text:mean|plain|M|big|n", "d|W1|GA|PC2|K|program:maxg|careful|M|full|green",
        "PM|GA|PC|1d|program:all|careful", "rt|GA|W3|b1t2m0v1|coloured|M", "rt|GA|ratio|2",
        "dep|GA|W6a|text", "X|unkind|GA|W1|text|M|red", "GA|unpaired", "GA|cases|3",
    ]  # fmt: skip
    assert set(wanted) <= set(flat)
    assert "GA|W5|A|text:median|plain|M|full|red" not in flat  # in the work directory only
    with pytest.raises(ValueError, match="holes"):
        judge.packed({"PF|GA|W1|text|plain": 0.1, "PF|GA|W2a|text|check": 0.1}, whole=True)


def test_the_positive_control_needs_the_planted_ratio_and_the_planted_colour() -> None:
    rows, labels = made_up(2, n_f=130, n_a=110)
    w = judge.WORLDS.index("PC")
    for row, colour, ratio in (("F", 0, 0.85), ("A", 2, 1.2)):
        rows[f"nk_{row}"][:] = 500
        rows[f"var_{row}"][:, 0] = 1
        rows[f"var_{row}"][:, w] = colour
        rows[f"rat_{row}"][:, w] = ratio
    world = judge.Skeleton("GB", rows, labels)
    mark = judge.mark_control([world])
    assert mark["state"] == "passed"
    assert mark["left_out"] == []
    rows["rat_F"][:, w] = 0.90
    assert judge.mark_control([world])["state"] == "failed"
    rows["nk_F"][:, w] = 100
    assert judge.mark_control([world])["left_out"] == ["GB|K", "GB|R", "GB|A"]
    assert judge.mark_control([world])["state"] == "failed"


# --------------------------------------------------------------------------- files
def test_files_that_disagree_or_hold_held_back_batches_are_refused(tmp_path: Path) -> None:
    rows, labels = made_up(1)
    store(tmp_path, "GA", rows, labels)
    with pytest.raises(RuntimeError, match="never judged"):
        judge.load(tmp_path)
    found = judge.load(tmp_path, development=True)
    assert found.made_by == {"code": "c0de", "plan": judge.plan_hash()}
    np.savez(tmp_path / "part-GA-F-000.npz", meta=np.array('{"processor_seconds": 10.0}'))
    np.savez(tmp_path / "judged-GA.npz", key=np.array([b"a"]))
    spent = judge.load(tmp_path, development=True).seconds
    assert spent == {"every stored file": 13.0}  # the parts too, and nothing twice
    store(tmp_path, "GC", rows, labels, code="0ther")
    with pytest.raises(RuntimeError, match="other code"):
        judge.load(tmp_path, development=True)
    for other, why in (({"plan": "an0ther"}, "other pages"), ({"development": True}, "rehearsal")):
        for name in ("GA", "GC"):
            earlier = {**labels, "batch": labels["batch"] - FIRST_BATCH}
            store(
                tmp_path, name, {**rows, "batch": earlier["batch"][: N_F + N_A]}, earlier, **other
            )
        with pytest.raises(RuntimeError, match=why):
            judge.load(tmp_path)
    store(tmp_path, "GA", rows, labels)
    labels["kind"][0] = 3
    store(tmp_path, "GC", rows, labels)
    with pytest.raises(RuntimeError, match="not that of the labels"):
        judge.load(tmp_path, development=True)


def test_the_command_line_from_rows_to_tables(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(judge, "NEW_ROWS", (2, 5))
    store(tmp_path, "GB", *made_up(4))
    out = tmp_path / "out.json"
    judged = ["judge", "--work", str(tmp_path), "--evidence", str(out), "--beside"]
    judged += [str(tmp_path / "beside"), "--development"]
    assert judge.main(judged) == 0
    evidence = json.loads(out.read_text(encoding="utf-8"))
    assert evidence["synthetic"] is True
    assert {"marks", "words", "flat", "limits", "stamp", "processor_hours"} <= set(evidence)
    flat, limits = (judge.unpacked(evidence[k]) for k in ("flat", "limits"))
    assert set(limits) <= set(flat)
    assert limits["GB|PC2|R|text:mean|check|M|full|green"] is not None
    listed = json.loads((tmp_path / "shown-keys.json").read_text(encoding="utf-8"))
    assert sorted(listed) == sorted(flat)
    assert evidence["development"] is True
    assert evidence["words"]["withheld"].startswith("K1 pending; K2 pending")
    assert evidence["marks"]["K6"]["state"] == "passed"
    with np.load(tmp_path / "judged-GB.npz", allow_pickle=False) as kept:
        assert kept["key"].size > 50 * len(flat)
    with np.load(tmp_path / "beside/named.npz", allow_pickle=False) as named:
        at = named["code_F"] if "code_F" in named else named["GB|code_F"]
        f = at[:, 1, 0, 1, 0]  # W2a, setting K, the text's reading, plain
        full = named["GB|size_F"][:, 1, 0, 0] > 0
        share = float(np.mean(f[(f >= 0) & full] == 0))
    assert flat["GB|W2a|K|text:all|plain|F|full|red"] == pytest.approx(share, rel=1e-5)
    with np.load(tmp_path / "beside/counts.npz", allow_pickle=False) as counts:
        assert counts["GB|grid_F"].sum() == N_F * 11 * 384
        assert counts["GB|var_A"].sum() == N_A * 11 * 192
    capsys.readouterr()
    assert judge.main(["tables", "--evidence", str(out)]) == 0
    text = capsys.readouterr().out
    assert "No verdict" in text
    assert "not a result" in text
    assert "### GB: how often the published table comes out" in text
    assert "### Foreshock rows needed, 19 others for each" in text
    assert "### GB: why rows have no value, shares of the judged rows" in text
    assert "### GB: headline cells by size class" in text
    assert "nan" not in text
    assert "None" not in text
    record = ["judge", "--work", str(tmp_path), "--development", "--beside", str(tmp_path)]
    assert judge.main([*record, "--evidence", str(judge.RECORD / "x.json")]) == 2
    assert judge.main([*record[:4], "--evidence", str(out)]) == 2  # beside the plan
