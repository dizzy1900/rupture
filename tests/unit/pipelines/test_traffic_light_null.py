"""The SYNTHETIC worlds, labels, procedure and bookkeeping of the traffic light null.

Every draw here is from batch 900 or later: the earlier ones are held back for judging.
"""

from __future__ import annotations

import functools
import math
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from rupture.pipelines import traffic_light_null as tl
from rupture.pipelines import waveform_null as wn

WORLD = {c.name: c for c in tl.CATALOGUES}
TINY = tl.Sizes(batch=300, foreshocks=7, first_batch=900, chunk=3, skeletons=("GB",))


@pytest.fixture(autouse=True)
def _only_batches_that_are_never_judged(monkeypatch: pytest.MonkeyPatch) -> None:
    real = tl.generator

    def guarded(world: int, stream: int, *key: int) -> np.random.Generator:
        assert key[0] >= tl.DEVELOPMENT, "a test drew a batch that is held back for judging"
        return real(world, stream, *key)

    monkeypatch.setattr(tl, "generator", guarded)


# --------------------------------------------------------------------------- the direct form
def phi_of(x: float) -> float:
    return 0.5 * math.erfc(-x / math.sqrt(2.0))


def size_of(u: float, beta: float, high: float) -> float:
    return 0.95 - math.log(1.0 - u * (1.0 - math.exp(-beta * (high - 0.95)))) / beta


def patch_at(weights: np.ndarray, mark: float) -> int:
    total = 0.0
    for k in range(4):
        total += weights[k]
        if total > mark:
            return k
    return 3


SPREAD = {"W4a": 0.1, "W4b": 0.2, "W5": 0.1}
MISSING = {n: (4.5, 0.75, 0.2) for n in ("W2a", "W6b", "PC2")}
MISSING |= {n: (3.6, 1.25, 0.65) for n in ("W2b", "W5")}


def listed(name: str, m: float, z: float) -> int:
    if name in ("W6a", "W6b") and m < 2.0:
        m = 2.0 - 1.5 * (2.0 - m)
    if name in ("W3", "W5"):
        m += 0.1 * z
    k = math.floor(10.0 * m + 0.5)
    return -1 if k < (15 if name == "W3" else 10) else k


def slow_events(case: tl.Case, name: str) -> list[int]:
    """Formats, section 2, an event at a time."""
    s, w = case.skeleton, case.skeleton.world
    out = [math.floor(10.0 * m + 0.5) for m in s.m]
    for i, u in enumerate(case.u):
        e = s.t.size + i
        t = float(case.t[e])
        late = s.kind in (1, 2) and t >= s.t2
        factor = 1.0
        if name in SPREAD:
            box = case.boxes[1 if late else 0]
            factor = math.exp(SPREAD[name] * box.z[patch_at(box.after, case.patch[e])])
        if name in ("PC", "PC2"):
            factor = 0.85 if s.kind in (1, 2) and not late else 1.2
        m = size_of(u, w.beta * factor, w.m0)
        if name in MISSING:
            offset, decay, sigma = MISSING[name]
            chance = phi_of((m - 1.5 + 0.4) / 0.2)
            for tj, mj in zip(s.t, s.m, strict=True):
                if mj >= 5.0 and tj < t:
                    c = mj - offset - decay * math.log10(t - tj)
                    chance = min(chance, phi_of((m - c + 2.0 * sigma) / sigma))
            if not case.det[e] < chance:
                out.append(-1)
                continue
        out.append(listed(name, m, case.err[e]))
    return out


def slow_background(case: tl.Case, name: str, b: int) -> tuple[list[int], list[int]]:
    w, box, lists = case.skeleton.world, case.boxes[b], []
    for pool, marks in (
        (False, zip(box.u, box.det, box.err, box.patch, strict=True)),
        (True, zip(box.pool_u, box.pool_det, box.pool_err, box.pool_u, strict=True)),
    ):
        out = []
        for u, det, err, patch in marks:
            factor = 1.0
            if name in SPREAD:
                z = box.z_pool if pool else box.z[patch_at(box.before, patch)]
                factor = math.exp(SPREAD[name] * z)
            m = size_of(u, w.beta * factor, w.m_top)
            hidden = name in MISSING and not det < phi_of((m - 1.1) / 0.2)
            out.append(-1 if hidden else listed(name, m, err))
        lists.append(out)
    return lists[0], lists[1]


def fullest(k: list[int]) -> int:
    values, counts = np.unique(k, return_counts=True)
    return int(values[np.argmax(counts)])  # in rising order, so the lowest of a tie


def slow_b(k: list[int], margin: int, check: bool = False) -> float | None:
    """Plan, section 4 step 3, and the linearity check as formats.md writes it."""
    tenths = np.array(k)
    mc = int(np.bincount(tenths).argmax()) + margin

    def at(cut: int) -> tuple[float, float] | None:
        x = tenths[tenths >= cut]
        n = x.size
        if n < 50:
            return None
        mean = int(x.sum()) / n / 10.0
        b = math.log10(math.e) / (mean - cut / 10.0 + 0.05)
        if not check:
            return b, math.nan
        spread = float(((x / 10.0 - mean) ** 2).sum()) / (n * (n - 1))
        return b, 2.30 * b * b * math.sqrt(spread)

    first = at(mc)
    if first is None:
        return None
    if check:
        found, cut = [], mc
        while (one := at(cut)) is not None:
            found.append(one)
            cut += 1
        if len(found) >= 5 and np.std([f[0] for f in found]) > max(f[1] for f in found):
            return None
    return first[0]


def slow_windows(k: list[int], width: int) -> tuple[list[list[int]], list[list[int]]]:
    """Growing and full windows, one at every position (amendment 1)."""
    n = len(k)
    growing = [k[:end] for end in range(50, min(width - 1, n) + 1)]
    return growing, [k[i : i + width] for i in range(n - width + 1)]


def slow_value(k: list[int], width: int, margin: int, value: str, check: bool) -> float | int:
    if value == "all":
        if not k or slow_b(k, margin) is None:
            return -3
        b = slow_b(k, margin, check)
        return -4 if b is None else b
    growing, full = slow_windows(k, width)
    if value == "maxg":
        full = growing + full
    if value in ("first", "last"):
        full = full[:1] if value == "first" else full[-1:]
    found = [slow_b(x, margin, check) for x in full]
    good = [b for b in found if b is not None]
    if not good:
        return -3
    if value == "mean":
        return float(np.mean(good))
    return float(np.median(good)) if value == "median" else max(good)


def slow_reference(
    before: list[int], pool: list[int], width: int, margin: int, *, program: bool, check: bool
) -> float | None:
    cut = fullest([x for x in before if x >= 0])
    kept = [k for k in before if k >= cut]
    if len(kept) < width:
        cut = fullest([x for x in pool if x >= 0])
        sample = [k for k in pool if k >= cut][:width]
        b = slow_b(sample, margin, check) if len(sample) == width else None
        found = [] if b is None else [b]
    else:
        growing, full = slow_windows(kept, width)
        every = growing + full if program else full
        found = [b for x in every if (b := slow_b(x, margin, check)) is not None]
    if not found:
        return None
    if program:
        return math.floor(10.0 * float(np.mean(found)) + 0.5) / 10.0
    return float(np.median(found))


def slow_colour(value: float | int, reference: float | None, program: bool) -> tuple[int, float]:
    if reference is None:
        return -1, math.nan
    if isinstance(value, int):
        return value, math.nan
    if program:
        v, r = math.floor(100.0 * value + 0.5), math.floor(10.0 * reference + 0.5)
        return (2 if v > 11 * r else 0 if v < 9 * r else 1), v / (10.0 * r)
    ratio = value / reference
    return (2 if ratio >= 1.1 else 0 if ratio <= 0.9 else 1), ratio


class Slow:
    """One case in one world by the direct form: an event, a window and a cut-off at a time."""

    def __init__(self, case: tl.Case, name: str, gap: float) -> None:
        self.case, self.name, self.gap, s = case, name, gap, case.skeleton
        k = slow_events(case, name)
        rows = [
            (float(case.t[e]), k[e])
            for e in range(len(k))
            if k[e] >= 0
            and (e >= s.t.size or (e > 0 and s.t[e] != s.t2 and case.keep[e] < case.phi))
        ]
        self.events = sorted(rows, key=lambda r: r[0])
        self.boxes = [slow_background(case, name, b) for b in (0, 1)]
        self.reference = functools.cache(self._reference)

    def _reference(
        self, box: int, width: int, margin: int, program: int, check: bool
    ) -> float | None:
        return slow_reference(*self.boxes[box], width, margin, program=bool(program), check=check)

    def period(self, row: str, blind: int, precut: int, long: int) -> tuple[list[int], float] | int:
        s = self.case.skeleton
        size, box = (s.m2, 1) if row == "B" else (s.m1, 0)
        fixed = (1 / 24, 0.5, 3.0) if row in "FP" else (1.0, 2.0, 5.0)
        if blind < 3:
            wait = fixed[blind]
        else:
            star = fullest([x for x in self.boxes[box][0] if x >= 0])
            wait = 10 ** ((size - 4.5 - (star + (2, 0)[precut]) / 10) / 0.75)
        length = {"F": s.t2, "P": self.gap}.get(row, (60.0, 30.0)[long])
        if wait >= length:
            return -2
        start = s.t2 if row == "B" else 0.0
        end = start + length
        inside = [
            k for t, k in self.events if start + wait < t and (t < end if row in "FP" else t <= end)
        ]
        return inside, start + wait

    def careful(self, until: float) -> int:
        if self.name not in MISSING:
            return 0
        offset, decay, _ = MISSING[self.name]
        s = self.case.skeleton
        level = 1.5
        for t, m in zip(s.t, s.m, strict=True):
            if m >= 5.0 and t < until:
                level = max(level, m - offset - decay * math.log10(until - t))
        if self.name == "W6b" and level < 2.0:
            level = 2.0 - 1.5 * (2.0 - level)
        return math.ceil(10.0 * level - 1e-9)

    def code(
        self, row: str, blind: int, *, margin: int = 0, windows: int = 0, precut: int = 0,
        program: int = 0, long: int = 0, value: str = "all", variant: int = 0,
    ) -> tuple[int, float]:  # fmt: skip
        widths, tenths = ((250, 400), (150, 250))[windows], (2, 4)[margin]
        check = variant in (1, 3)
        reference = self.reference(int(row == "B"), widths[0], tenths, int(program), check)
        found = self.period(row, blind, precut, long)
        if isinstance(found, int):
            return slow_colour(found, reference, bool(program))
        inside, until = found
        kept: list[int] = []
        if inside:
            cut = fullest(inside) + (2, 0)[precut]
            kept = [k for k in inside if k >= max(cut, self.careful(until) if variant > 1 else 0)]
        b = slow_value(kept, widths[1], tenths, value, check)
        return slow_colour(b, reference, bool(program))


@functools.cache
def skeletons(number: int) -> dict[str, np.ndarray]:
    return tl.skeleton_batch(number, 900, 2000)


def pick(number: int, kind: int, low: int, high: int, gap: tuple[float, float]) -> tl.Skeleton:
    """The first case of a kind with so many small events and such a gap."""
    made = skeletons(number)
    for i in np.flatnonzero(made["kind"] == kind):
        s = tl.Skeleton.of(number, made, int(i))
        inside = math.isnan(s.t2) or gap[0] <= s.t2 < gap[1]
        if inside and low <= int(s.small_counts()[2].sum()) < high:
            return s
    raise AssertionError("no such case")


def agree(fast: tuple[int, float], slow: tuple[int, float], what: object) -> None:
    assert int(fast[0]) == slow[0], what
    assert float(fast[1]) == pytest.approx(slow[1], rel=1e-6, nan_ok=True), what


@pytest.mark.parametrize(
    ("number", "kind", "name"),
    [
        *((2, k, n) for k in (tl.F_CASE, tl.A_CASE) for n in ("W1", "W2b", "W3", "W4b", "PC2")),
        (0, tl.F_CASE, "W5"),
        (0, tl.A_CASE, "W6b"),
    ],
)
def test_a_case_from_batch_900_is_the_direct_one(number: int, kind: int, name: str) -> None:
    few = (1500, 3000) if number == 2 else (5000, 9000)
    case = tl.dress(pick(number, kind, *few, (4.0, 100.0)))
    gap = 7.5 if kind == tl.A_CASE else math.nan
    found, slow, w = tl.judge_case(case, gap), Slow(case, name, gap), tl.NUMBER[name]
    shown = tl.Shown(case)
    assert shown.events(tl.CATALOGUES[w]).tolist() == slow_events(case, name)
    for b in (0, 1):
        both = shown.background(tl.CATALOGUES[w], b)
        assert (both[0].tolist(), both[1].tolist()) == slow_background(case, name, b)
    usable = 0
    for row in ("F", "B") if kind == tl.F_CASE else ("A", "P"):
        main = row in "AB"
        shape = (4, 2, 2, 2, 2, 2, 6) if main else (4, 2, 2, 2, 2, 6)
        grid = found[f"grid_{row}"][w].reshape(shape)
        rng = np.random.default_rng([tl.NUMBER[name], ord(row)])
        for trial in range(8):
            usual = np.argwhere(grid >= 0) if trial else np.zeros((0, 1))  # one at random
            at = tuple(int(rng.integers(n)) for n in shape)
            if len(usual):
                at = tuple(int(x) for x in usual[rng.integers(len(usual))])
            long = at[5] if main else 0
            code, _ = slow.code(
                row, at[0], margin=at[1], windows=at[2], precut=at[3], program=at[4], long=long,
                value=tl.VALUES[at[-1]],
            )  # fmt: skip
            assert grid[at] == code, (row, at)
        for trial in range(8):
            usual = np.argwhere(found[f"var_{row}"][w] >= 0)
            blind, program, value, variant = (int(rng.integers(n)) for n in (4, 2, 6, 4))
            if trial and len(usual):
                blind, program, value, variant = usual[rng.integers(len(usual))].tolist()
            here = (w, blind, program, value, variant)
            fast = (found[f"var_{row}"][here], found[f"rat_{row}"][here])
            expected = slow.code(
                row, blind, program=program, value=tl.VALUES[value], variant=variant
            )
            agree(fast, expected, (row, here))
            usable += expected[0] >= 0
        inside = slow.period(row, 1, 0, 0)
        assert isinstance(inside, tuple)
        cut = fullest(inside[0]) + 2
        n_kept = sum(k >= cut for k in inside[0])
        assert found[f"nk_{row}"][(w, 1, 0, 0) if main else (w, 1, 0)] == n_kept
        mc = fullest([k for k in inside[0] if k >= cut]) + 2
        assert found[f"fn_{row}"][w, 1] == sum(k >= mc for k in inside[0])
        strict = max(cut, slow.careful(inside[1]))
        assert found[f"nkc_{row}"][w, 1] == sum(k >= strict for k in inside[0])
    assert usable > 0
    # read in real time: blind 12 h, read at 3 days, margin 0.2, both values
    k = [x for t, x in slow.events if 0.5 < t <= 3.0]
    cut = fullest(k) + 2
    kept = [x for x in k if x >= cut]
    reference = slow_reference(*slow.boxes[0], 250, 2, program=False, check=False)
    for v, which in enumerate(("all", "last")):
        code = slow_colour(slow_value(kept, 400, 2, which, False), reference, False)[0]
        assert found["rt"][w].reshape(2, 3, 2, 2)[1, 1, 0, v] == code
    assert found["rtk"][w, 1, 1] == len(kept)


# --------------------------------------------------------------------------- b and windows
def sample_of(k: np.ndarray, cut: int = 10) -> tl.Sample:
    kept = k[k >= cut]
    return tl.Sample(tl.Kept(kept, cut), 0, kept.size)


def test_b_of_a_sample_worked_by_hand() -> None:
    # 30 at 1.0, 30 at 1.2, 20 at 1.3, 10 at 1.7: Mc 1.2, 60 above it with the mean 79/60
    k = np.repeat([10, 12, 13, 17], [30, 30, 20, 10])
    sample = sample_of(k)
    mean = (30 * 1.2 + 20 * 1.3 + 10 * 1.7) / 60
    assert (sample.n, sample.at_mc) == (90, 60)
    assert sample.b[0] == pytest.approx(0.4342944819 / (mean - 1.2 + 0.05), rel=1e-9)
    assert math.isnan(sample.b[1])  # 10 events at 1.4 or more
    fewer = k[:-11]
    assert math.isnan(sample_of(fewer).b[0])  # 49 above the cut


def test_the_fullest_bin_is_the_lowest_of_a_tie() -> None:
    k = np.repeat([10, 11, 12, 30], [60, 80, 80, 60])
    sample = sample_of(k)
    assert sample.at_mc == 60  # Mc is 1.3, not 1.4, and only the 60 at 3.0 lie above either
    assert sample.b[0] == pytest.approx(tl.LOG_E / (3.0 - 1.3 + 0.05))
    assert sample_of(k, 12).b[0] == pytest.approx(tl.LOG_E / (3.0 - 1.4 + 0.05))


def test_a_fullest_bin_far_up_is_found() -> None:
    rng = np.random.default_rng(5)
    k = np.concatenate([rng.integers(10, 30, 300), rng.integers(40, 48, 500)])
    for check in (False, True):
        found = sample_of(k).windows(250, check=check)
        assert found.values[0, 3] == pytest.approx(
            slow_value(k.tolist(), 250, 2, "max", False), rel=1e-12
        )
        assert found.values[1, 4] == pytest.approx(
            slow_value(k.tolist(), 250, 4, "maxg", False), rel=1e-12
        )


@pytest.mark.parametrize("n", [49, 50, 149, 150, 151, 449, 450, 700])
def test_windows_against_a_loop(n: int) -> None:
    rng = np.random.default_rng([3, n])
    k = 10 + np.floor(rng.exponential(4.3, n)).astype(np.int64)
    k[n // 2 :] += 2
    found = sample_of(k).windows(150, check=True)
    growing, full = slow_windows(k.tolist(), 150)
    assert len(full) == max(0, n - 149)  # no step, however long the sample
    assert len(growing) == max(0, min(149, n) - 49)
    for i, value in enumerate(tl.VALUES[1:]):
        for margin in (0, 1):
            expected = slow_value(k.tolist(), 150, (2, 4)[margin], value, False)
            expected = math.nan if isinstance(expected, int) else expected
            assert found.values[margin, i] == pytest.approx(expected, rel=1e-12, nan_ok=True)
        expected = slow_value(k.tolist(), 150, 2, value, True)
        expected = math.nan if isinstance(expected, int) else expected
        assert found.checked[i] == pytest.approx(expected, rel=1e-12, nan_ok=True)
    last = slow_value(k.tolist(), 150, 2, "last", False)
    last = math.nan if isinstance(last, int) else last
    assert found.last[0] == pytest.approx(last, rel=1e-12, nan_ok=True)


def test_periods_share_their_windows_in_whatever_order_they_ask() -> None:
    """A wider or a stricter question after a narrow one must not change any answer."""
    rng = np.random.default_rng(21)
    k = 10 + np.floor(rng.exponential(4.3, 1500)).astype(np.int64)
    k[600:900] += rng.integers(0, 6, 300)
    kept = tl.Kept(k, 10)
    asked = [(500, 900, False), (700, 1400, False), (200, 1000, True), (0, 1500, False)]
    asked += [(30, 1450, True), (500, 900, True)]
    for begin, end, check in asked:
        shared = tl.Sample(kept, begin, end).windows(250, check=check)
        alone = sample_of(k[begin:end]).windows(250, check=True)
        assert np.array_equal(shared.values, alone.values, equal_nan=True)
        assert np.array_equal(shared.last, alone.last, equal_nan=True)
        if check:
            assert np.array_equal(shared.checked, alone.checked, equal_nan=True)
            assert shared.every == pytest.approx(alone.every, nan_ok=True)


def test_every_window_has_the_b_of_a_direct_count() -> None:
    """Also where the fullest bin lies far above the cut, or is tied."""
    rng = np.random.default_rng(22)
    k = np.concatenate([
        10 + np.floor(rng.exponential(4.3, 300)), rng.integers(10, 14, 200),
        rng.integers(10, 60, 250), np.full(160, 31), rng.integers(25, 45, 200),
    ]).astype(np.int64)  # fmt: skip
    found = tl.Kept(k, 10).full(150, 0, k.size - 149, check=True, group=0)
    assert found.fine is not None
    for i, x in enumerate(slow_windows(k.tolist(), 150)[1]):
        for m, margin in enumerate((2, 4)):
            b = slow_b(x, margin)
            expected = math.nan if b is None else b
            assert found.b[m, i] == pytest.approx(expected, rel=1e-12, nan_ok=True), i
        if slow_b(x, 2) is not None:
            assert bool(found.fine[i]) is (slow_b(x, 2, True) is not None), i


def test_the_linearity_check_removes_a_bent_sample_and_keeps_a_straight_one() -> None:
    rng = np.random.default_rng(11)
    straight = 10 + np.floor(rng.exponential(4.3, 3000)).astype(np.int64)
    bent = np.append(rng.integers(10, 30, 20_000), np.full(500, 10))  # b rises with every cut
    for k, fine in ((straight, True), (bent, False)):
        assert sample_of(k).is_linear() is fine
        assert (slow_b(k.tolist(), 2, True) is not None) is fine


def test_a_short_background_takes_the_pool() -> None:
    rng = np.random.default_rng(12)
    few = 10 + np.floor(rng.exponential(4.3, 200)).astype(np.int64)
    pool = np.where(rng.random(2000) < 0.1, -1, 10 + np.floor(rng.exponential(4.3, 2000)))
    found = tl.reference_of(few, pool.astype(np.int64))
    assert found.pool.tolist() == [True, False]
    first = [int(k) for k in pool if k >= 10][:250]
    assert found.b[0, 0, 0] == pytest.approx(slow_b(first, 2))
    assert found.n == sum(k >= fullest(first) + 2 for k in first)
    for w, width in enumerate((250, 150)):
        for margin in (0, 1):
            for program in (False, True):
                expected = slow_reference(
                    few.tolist(), pool.astype(int).tolist(), width, (2, 4)[margin],
                    program=program, check=False,
                )  # fmt: skip
                got = found.b[margin, w, int(program)]
                assert got == pytest.approx(
                    math.nan if expected is None else expected, rel=1e-12, nan_ok=True
                )
    nothing = tl.reference_of(few, np.full(2000, -1))
    assert np.isnan(nothing.b[:, 0]).all()


# --------------------------------------------------------------------------- labels and pairing
def labelled(*events: tuple[float, float, float]) -> tuple[int, float, float]:
    t, m, dist = (np.array([e[i] for e in events], dtype=np.float64) for i in range(3))
    return tl.label(6.0, t, m, dist)


def test_labels_of_skeletons_made_by_hand() -> None:
    small = (1.0, 5.9, 3.0)
    assert labelled()[0] == tl.A_CASE
    assert labelled(small)[0] == tl.A_CASE
    assert labelled((2.0, 6.049, 3.0))[0] == tl.A_CASE  # under 0.05 larger
    assert labelled(small, (2.0, 6.05, 50.0)) == (tl.F_CASE, 2.0, 6.05)
    assert labelled((100.0, 6.5, 1.0))[0] == tl.F_CASE
    assert labelled((100.01, 6.5, 1.0))[0] == tl.A_CASE  # too late at any distance
    assert labelled((2.0, 6.5, 50.01))[0] == tl.FAR
    assert labelled((2.0, 7.5, 60.0), (3.0, 6.5, 10.0)) == (tl.F_CASE, 3.0, 6.5)
    assert labelled((3.0, 6.5, 10.0), (4.0, 6.54, 10.0))[0] == tl.F_CASE
    assert labelled((3.0, 6.5, 10.0), (103.0, 6.56, 400.0)) == (tl.CHAIN, 3.0, 6.5)
    assert labelled((3.0, 6.5, 10.0), (103.1, 6.56, 10.0))[0] == tl.F_CASE


def test_gap_classes() -> None:
    gaps = np.array([0.01, 0.499, 0.5, 2.99, 3.0, 9.99, 10.0, 100.0])
    assert tl.gap_class(gaps).tolist() == [0, 0, 1, 1, 2, 2, 3, 3]


def test_pairing_takes_the_first_free_case_of_the_same_size() -> None:
    kind = np.array([0, 1, 0, 2, 1, 1, 1, 1, 0, 3, 1, 0])
    m1 = np.array([6.1, 6.0, 6.0, 6.0, 6.0, 6.0, 6.0, 6.1, 6.0, 6.0, 6.0, 6.1])
    first, others, partner, unpaired = tl.judged(kind, m1, 100)
    assert first.tolist() == [1, 3, 4, 5, 6, 7, 10]
    # the F cases 0, 1, 5 and 6 of every five ask: sizes 6.0, 6.0, 6.1, 6.0
    assert others.tolist() == [2, 8, 0]
    assert partner.tolist() == [0, 1, 5]
    assert unpaired == 1
    assert tl.judged(kind, m1, 3)[0].tolist() == [1, 3, 4]


# --------------------------------------------------------------------------- worlds and cuts
def test_bend_error_floor_and_dropping() -> None:
    m, z = np.array([0.95, 1.449, 1.45, 1.94, 2.0, 3.149, 3.15]), np.zeros(7)
    assert tl.reported(WORLD["W1"], m, z, None).tolist() == [10, 14, 15, 19, 20, 31, 32]
    assert tl.reported(WORLD["W3"], m, z, None).tolist() == [-1, -1, 15, 19, 20, 31, 32]
    # 2 - 1.5 (2 - 1.45) = 1.175, and 1.449 gives 1.1735; 0.95 gives 0.425
    assert tl.reported(WORLD["W6a"], m, z, None).tolist() == [-1, 12, 12, 19, 20, 31, 32]
    assert tl.reported(WORLD["W3"], m, z + 1.0, None).tolist() == [-1, 15, 16, 20, 21, 32, 33]
    assert tl.reported(WORLD["W5"], m, z - 1.2, None).tolist() == [-1, 13, 13, 18, 19, 30, 30]
    seen = np.array([True, False] * 3 + [True])
    assert tl.reported(WORLD["W2a"], m, z, seen).tolist() == [10, -1, 15, -1, 20, -1, 32]


def test_the_level_is_the_highest_of_all_earlier_events() -> None:
    rng = np.random.default_rng(8)
    when = np.append(0.0, np.sort(30.0 * rng.random(40)))
    size = np.append(6.5, 4.9 + rng.exponential(0.4, 40))
    t = np.sort(np.append(40.0 * rng.random(200), when[:5]))
    for curve, found in zip(tl.CURVES, tl.levels(when, size, t), strict=True):
        for x, level in zip(t, found, strict=True):
            c = [
                m - curve.offset - curve.decay * math.log10(x - y)
                for y, m in zip(when, size, strict=True)
                if m >= 5.0 and y < x
            ]
            assert level == pytest.approx(max(c, default=-math.inf))


def test_the_careful_cut() -> None:
    t, m = np.array([0.0, 1.0, 1.5]), np.array([7.0, 6.0, 4.99])
    # a day after the 7.0: 2.5; the 6.0 is at the same instant and does not count
    assert tl.careful_cut(WORLD["W2a"], t, m, 1.0) == 25
    # 2 days after: 2.5 - 0.75 log10 2 = 2.274; the 6.0 gives 1.5
    assert tl.careful_cut(WORLD["W2a"], t, m, 2.0) == 23
    assert tl.careful_cut(WORLD["W2b"], t, m, 2.0) == math.ceil(10 * (3.4 - 1.25 * math.log10(2)))
    assert tl.careful_cut(WORLD["W2a"], t, m, 100.0) == 15  # never below the quiet network
    assert tl.careful_cut(WORLD["W6b"], t, m, 100.0) == 13  # 1.5 on the bent scale is 1.25
    assert tl.careful_cut(WORLD["W1"], t, m, 1.0) == 0


def test_the_rule_for_the_blind_time() -> None:
    assert tl.rule_blind(6.0, 10, 2) == pytest.approx(10.0 ** (0.3 / 0.75))
    assert tl.rule_blind(6.0, 15, 0) == pytest.approx(1.0)
    assert tl.rule_blind(7.0, 10, 2) == pytest.approx(54.1, abs=0.1)


def test_colours_at_the_limits() -> None:
    def one(value: float, reference: float, program: bool) -> int:
        code, _ = tl.colours(
            np.array([value]), np.array([-3]), np.array([reference]), np.array(program)
        )
        return int(code[0])

    assert (0.9 / 1.0, 1.1 / 1.0) == (0.9, 1.1)
    assert [one(v, 1.0, False) for v in (0.9, 0.9000001, 1.0999999, 1.1)] == [0, 1, 1, 2]
    # the program rounds the value to 0.01 and asks for more than the limit
    assert [one(v, 1.0, True) for v in (0.894, 0.896, 0.9, 1.1, 1.104, 1.106)] == [0, 1, 1, 1, 1, 2]
    for tenths in range(5, 20):
        r = tenths / 10.0
        assert one(11 * tenths / 100.0, r, True) == one(9 * tenths / 100.0, r, True) == tl.YELLOW
        assert one((11 * tenths + 1) / 100.0, r, True) == tl.GREEN
        assert one((9 * tenths - 1) / 100.0, r, True) == tl.RED


def test_reasons_come_in_the_order_of_the_plan() -> None:
    nan = math.nan
    code, ratio = tl.colours(
        np.array([nan, nan, nan, 1.0, 1.0]), np.array([-2, -3, -9, -3, -3]),
        np.array([1.0, nan, nan, nan, 0.8]), np.array(False),
    )  # fmt: skip
    assert code.tolist() == [-2, -1, -9, -1, 2]
    assert np.isnan(ratio[:4]).all()
    assert ratio[4] == np.float32(1.25)
    assert code.dtype == np.int8
    assert ratio.dtype == np.float32


# --------------------------------------------------------------------------- draws and bookkeeping
def test_a_case_is_drawn_from_its_own_streams() -> None:
    s = pick(1, tl.F_CASE, 100, 3000, (0.0, 100.0))
    case = tl.dress(s)
    rng = np.random.default_rng(np.random.SeedSequence([20270101, 112, 1, 3, 900, s.case]))
    assert case.phi == 0.01 * 100.0 ** rng.random()
    counts = rng.poisson(case.phi * s.small_means())
    u = rng.random(int(counts.sum()))
    w = wn.WORLDS["GB"]
    parents = np.repeat(s.t, counts)
    omega = w.p - 1.0
    born = 1.0 - (1.0 + (200.0 - parents) / w.c) ** -omega
    delay = w.c * ((1.0 - u * born) ** (-1.0 / omega) - 1.0)
    assert case.t[s.t.size :] == pytest.approx(parents + delay, rel=1e-9)
    assert case.t.max() <= 200.0
    assert np.array_equal(case.u, rng.random(u.size))
    below = (math.exp(w.beta * (w.m0 - 0.95)) - 1.0) / (1.0 - math.exp(-w.beta * (8.5 - w.m0)))
    first = w.g0 * math.exp(w.alpha * (s.m1 - w.m0)) * below
    assert s.small_means()[0] == pytest.approx(first * (1.0 - (1.0 + 200.0 / w.c) ** -omega))
    for b, box in enumerate(case.boxes):
        rng = np.random.default_rng(np.random.SeedSequence([20270101, 112, 1, 4, 900, s.case, b]))
        assert box.n == math.floor(150.0 * math.exp(rng.random() * math.log(5000.0 / 150.0)))
        assert np.array_equal(box.u, rng.random(box.n))
        assert np.array_equal(box.pool_u, rng.random(2000))
        assert box.before.sum() == pytest.approx(1.0)


def test_a_chain_has_no_second_row() -> None:
    made = skeletons(0)
    chains = [tl.Skeleton.of(0, made, int(i)) for i in np.flatnonzero(made["kind"] == tl.CHAIN)]
    case = min(chains, key=lambda s: int(s.small_counts()[2].sum()))
    assert [r.name for r in tl.rows_of(case)] == ["F"]
    empty = tl.no_second_row()
    assert (empty["grid_B"] == tl.NO_ROW).all()
    assert (empty["var_B"] == tl.NO_ROW).all()
    assert np.isnan(empty["rat_B"]).all()


@pytest.fixture
def tiny(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tl, "SIZES", TINY)


@pytest.mark.usefixtures("tiny")
def test_the_run_resumes_and_refuses_parts_of_another_plan(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    work = tmp_path / "work"
    calls = 0
    while (code := tl.run(work, 1e-9)) == 3:  # one part at a time
        calls += 1
    assert code == 0
    assert calls > 3
    assert tl.run(work, 1e-9) == 0
    labels, rows = tl.load(work / "labels-GB.npz"), tl.load(work / "rows-GB.npz")
    assert set(labels) == set(tl.LABELS)
    assert labels["batch"].min() == 900
    n_first = int((rows["partner"] < 0).sum())
    n_other = rows["partner"].size - n_first
    assert n_first == TINY.foreshocks
    assert n_other + int(rows["unpaired"]) == 4
    assert rows["grid_F"].shape == (n_first, 11, 384)
    assert rows["grid_B"].shape == (n_first, 11, 768)
    assert rows["grid_A"].shape == (n_other, 11, 768)
    assert rows["grid_P"].shape == (n_other, 11, 384)
    for name, n in (("F", n_first), ("B", n_first), ("A", n_other), ("P", n_other)):
        assert rows[f"var_{name}"].shape == rows[f"rat_{name}"].shape == (n, 11, 4, 2, 6, 4)
        assert rows[f"var_{name}"].dtype == np.int8
        assert rows[f"rat_{name}"].dtype == np.float32
        assert rows[f"nkc_{name}"].shape == (n, 11, 4)
    assert rows["nk_F"].shape == (n_first, 11, 4, 2)
    assert rows["nk_A"].shape == (n_other, 11, 4, 2, 2)
    assert rows["rt_F"].shape == (n_first, 11, 24)
    assert rows["rtk_A"].shape == (n_other, 11, 2, 3)
    assert rows["fn_A"].shape == (n_other, 11, 4)
    assert rows["pool"].shape == (n_first + n_other, 11, 2, 2)
    assert rows["refn"].shape == (n_first + n_other, 11, 2)
    partner = rows["partner"][n_first:]
    assert np.array_equal(rows["m1"][n_first:], rows["m1"][partner])
    # the grid and the plain variant hold the same rows
    grid = rows["grid_A"].reshape(n_other, 11, 4, 2, 2, 2, 2, 2, 6)[:, :, :, 0, 0, 0, :, 0]
    assert np.array_equal(grid, rows["var_A"][..., 0])
    found = tl.check(work, ["GB"])
    assert set(found["K2"]["skeletons"]["GB"]) >= {"direct_followers", "recorded_W2b"}

    path = work / "labels-GB.npz"
    real = tl.stamp()
    monkeypatch.setattr(tl, "stamp", lambda: {**real, "plan": "another"})
    with pytest.raises(RuntimeError, match="other code, sizes or plan"):
        tl.load(path)
    with pytest.raises(RuntimeError, match="other code, sizes or plan"):
        tl.run(work, 1.0)
    monkeypatch.setattr(tl, "stamp", lambda: real)
    monkeypatch.setattr(tl, "CEILING_HOURS", 0.0)
    (work / "rows-GB.npz").unlink()
    assert tl.run(work, 1.0) == 4


def test_the_stamp_follows_the_plan_files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    before = tl.stamp()["plan"]
    amendments = [p.name for p in tl.PLAN.glob("amendment-*.md")]
    assert "amendment-1.md" in amendments
    for name in (*tl.PLAN_FILES, *amendments):
        (tmp_path / name).write_bytes((tl.PLAN / name).read_bytes())
    monkeypatch.setattr(tl, "PLAN", tmp_path)
    assert tl.stamp()["plan"] == before
    (tmp_path / "notes.md").write_text("no part of the plan\n", encoding="utf-8")
    assert tl.stamp()["plan"] == before
    with (tmp_path / "formats-k1.md").open("a", encoding="utf-8") as file:
        file.write("another line\n")
    changed = tl.stamp()["plan"]
    (tmp_path / "amendment-2.md").write_text("another page\n", encoding="utf-8")
    assert len({before, changed, tl.stamp()["plan"]}) == 3


def test_a_rehearsal_is_small_and_says_what_it_is(monkeypatch: pytest.MonkeyPatch) -> None:
    assert tl.REHEARSAL.first_batch == tl.DEVELOPMENT
    assert tl.stamp()["development"] is False
    real = tl.stamp()
    monkeypatch.setattr(tl, "SIZES", tl.REHEARSAL)
    assert tl.stamp()["development"] is True
    assert {k: v for k, v in tl.stamp().items() if k in ("code", "plan")} == {
        k: real[k] for k in ("code", "plan")
    }
    assert {k for k, v in tl.stamp()["sizes"].items() if v != real["sizes"][k]} == {
        "foreshocks", "first_batch", "chunk",
    }  # fmt: skip


def test_a_cut_leaves_holes_and_changes_nothing_else() -> None:
    case = tl.dress(pick(1, tl.F_CASE, 500, 3000, (1.0, 100.0)))
    whole = tl.judge_case(case, sizes=tl.Sizes())
    less = replace(tl.Sizes(), worlds=("W1", "PC"), windows=(0,), periods=(0,))
    cut = tl.judge_case(case, sizes=less)
    kept = [tl.NUMBER["W1"], tl.NUMBER["PC"]]
    gone = [w for w in range(11) if w not in kept]
    assert (cut["grid_B"][gone] == tl.NO_ROW).all()
    a, b = (x["grid_B"][kept].reshape(2, 4, 2, 2, 2, 2, 2, 6) for x in (whole, cut))
    assert np.array_equal(a[:, :, :, 0, :, :, 0], b[:, :, :, 0, :, :, 0])
    assert (b[:, :, :, 1] == tl.NO_ROW).all()
    assert (b[:, :, :, :, :, :, 1] == tl.NO_ROW).all()
    assert np.array_equal(whole["var_F"][kept], cut["var_F"][kept])


def test_marks_k2_and_k3_on_cases_that_are_never_judged() -> None:
    assert tl.mark_estimator(["GB"])["passed"]
    made = skeletons(1)
    rows = [tl.judge_case(tl.dress(tl.Skeleton.of(1, made, i))) for i in range(40, 60)
            if made["kind"][i] != tl.FAR]  # fmt: skip
    k2 = {k: np.stack([r[k] for r in rows]) for k in tl.K2_COLUMNS}
    k2 |= {f"sim_{k}": made[k] for k in ("m1", "n_direct", "e_direct")}
    found = tl.constants_of("GB", k2)
    assert found["passed"], found
    assert found["direct_followers"]["expected"] == pytest.approx(float(made["e_direct"].sum()))
