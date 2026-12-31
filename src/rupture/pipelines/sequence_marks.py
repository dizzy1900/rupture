"""The marks on the code of the sequence measurement that need no counted catalogue (ADR-0106).

K1, K3, K4 and K5 of ``experiments/_sequence-measurement/plan.md`` section 4, on small SYNTHETIC
catalogues. K2, the comparison with the slow program, is ``tests/unit/recorded_event``'s, because
that program lives there. K6 is judged from the counted controls.

**The wrong versions of K4 are made here, not in the device**, which has no switch to look ahead.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any

import numpy as np
import numpy.typing as npt
from shapely.geometry import Polygon
from shapely.ops import unary_union

from rupture.pipelines.sequence_check import code
from rupture.pipelines.sequence_worlds import WORLDS, Drawn, Planted, box, draw
from rupture.scoring.recorded_event.geometry import haversine_km
from rupture.scoring.recorded_event.model import IntensityModel, recorded_event_etas_i
from rupture.scoring.recorded_event.score import NS_PER_DAY
from rupture.scoring.recorded_event.sequences import (
    Adaptation,
    OpenedSequence,
    SequenceRule,
    Track,
    Tracks,
    apply,
    fit_adaptation,
    follow,
    highest_multiplier,
    open_sequences,
)

FloatArray = npt.NDArray[np.float64]

SEED = [20270401, 3, 0, 2]
SMALL_END, SMALL_SPLIT = 160.0, 80.0
SMALL_BOX, SMALL_BACKGROUND = 4.0, 2.0
CATALOGUES = 60
INSTANTS, LEAST_INSTANTS, CAUGHT = 100, 30, 0.90
LOOKS = 200
DECLARED = Adaptation((1.3, 0.8, 1.2), 0.9, 0.1, None)
LATE_DAYS, EARLY_DAYS = 1.0, 10.0
Rule = Callable[[Drawn], tuple[OpenedSequence, ...]]


def small(index: int) -> Drawn:
    """A catalogue of a few sequences in a box of four degrees, steep productivity.

    The first planted event is followed by a larger one near it, so that version (c) can be seen."""
    return draw(
        np.random.default_rng([*SEED, index]),
        "R78",
        WORLDS["M"],
        geometry=box(SMALL_BOX),
        background_a_day=SMALL_BACKGROUND,
        end=SMALL_END,
        planted=(
            Planted(5.1, 5.0, 15.0, (-119.4, 35.9)),
            Planted(5.8, 16.0, 30.0, (-119.2, 36.0)),
            Planted(5.8, 85.0, 125.0),
        ),
    )


def base_of(drawn: Drawn) -> IntensityModel:
    return recorded_event_etas_i(drawn.parameters)


# --------------------------------------------------------------------------- what is compared
@dataclass(frozen=True)
class Before:
    """Every number that belongs to the time before an instant, by the row it hangs on."""

    openings: tuple[tuple[Any, ...], ...]
    zones: Mapping[int, tuple[Any, ...]]
    rates: Mapping[int, float]
    """``m`` at each target of a zone, by the target's row. A target in none has 1, the base."""
    base_rates: Mapping[int, tuple[float, float]]
    expected: Mapping[int, FloatArray]
    """A's running expected count less the base's, by the row that opened the sequence."""
    base_expected: Mapping[int, FloatArray]


def followed(drawn: Drawn, instant: float, rule: Rule | None = None) -> Tracks:
    """Every sequence of ``drawn``, worked out from all its rows, with a piece ending at
    ``instant``."""
    rows, steps = drawn.seen()
    given = rule(drawn) if rule is not None else None
    return follow(
        base_of(drawn), rows, drawn.law, steps, drawn.geometry, (0.0, drawn.end),
        sequences=given, cuts=(instant,),
    )  # fmt: skip


def before(
    drawn: Drawn,
    made: Tracks,
    instant: float,
    adapt: Callable[[Track], tuple[FloatArray, FloatArray]],
) -> Before:
    """What of ``made`` belongs to the time before ``instant``."""
    rates: dict[int, float] = {}
    plain: dict[int, tuple[float, float]] = {}
    expected: dict[int, FloatArray] = {}
    whole: dict[int, FloatArray] = {}
    for t in made.tracks:
        multiplier, spent = adapt(t)
        early = drawn.days[t.target_row] < instant
        for k in np.flatnonzero(early).tolist():
            row = int(t.target_row[k])
            rates[row] = float(multiplier[k])
            plain[row] = (float(t.rate[k]), float(t.zone_rate[k]))
        done = t.end <= instant
        if done.any():
            expected[t.sequence.row] = (spent - t.exposure)[done]
            whole[t.sequence.row] = np.concatenate((t.exposure[done], t.ground[done]))
    opened = [s for s in made.sequences if drawn.days[s.row] < instant]
    return Before(
        openings=tuple((s.row, s.opens, s.lon, s.lat) for s in opened),
        zones={
            s.row: tuple(
                (z.start, min(z.end, instant), z.corners)
                for z in made.zones[s.number]
                if z.start < instant
            )
            for s in opened
        },
        rates=rates,
        base_rates=plain,
        expected=expected,
        base_expected=whole,
    )


def honest(a: Adaptation) -> Callable[[Track], tuple[FloatArray, FloatArray]]:
    def adapt(track: Track) -> tuple[FloatArray, FloatArray]:
        made = apply(track, a, keep=True)
        assert made.multiplier is not None
        assert made.spent is not None
        return made.multiplier, made.spent

    return adapt


def rates_differ(a: Before, b: Before) -> bool:
    return any(a.rates.get(k, 1.0) != b.rates.get(k, 1.0) for k in {*a.rates, *b.rates})


def counts_differ(a: Before, b: Before) -> bool:
    """A's expected count before the instant, in the zones of either version."""
    for k in {*a.expected, *b.expected}:
        x, y = a.expected.get(k), b.expected.get(k)
        if x is None or y is None:
            one = x if x is not None else y
            if one is not None and bool(np.any(one != 0.0)):
                return True
        elif x.shape != y.shape or not np.array_equal(x, y):
            return True
    return False


def identical(a: Before, b: Before) -> bool:
    same = a.base_expected.keys() == b.base_expected.keys() and all(
        np.array_equal(v, b.base_expected[k]) for k, v in a.base_expected.items()
    )
    return bool(
        same
        and a.openings == b.openings
        and a.zones == b.zones
        and a.rates == b.rates
        and a.base_rates == b.base_rates
        and not counts_differ(a, b)
    )


# --------------------------------------------------------------------------- K1, K3, K5
def without(drawn: Drawn, instant: float) -> Drawn:
    return drawn.altered(drawn.days < instant)


def changed(drawn: Drawn, instant: float, rng: np.random.Generator) -> Drawn:
    """Rows from ``instant`` on keep their times and get other magnitudes and places."""
    late = drawn.days >= instant
    n = int(late.sum())
    pool, mix = np.flatnonzero(late), rng.permutation(n)
    bins, lon, lat = drawn.bins.copy(), drawn.lon.copy(), drawn.lat.copy()
    bins[late] = rng.choice(drawn.law.top_level + 1, size=n, p=drawn.law.probabilities())
    if n:
        bins[pool[0]] = 30  # an M 5.5 at the instant itself, or just after
    lon[late], lat[late] = drawn.lon[pool[mix]], drawn.lat[pool[mix]]
    return replace(drawn, bins=bins, lon=lon, lat=lat, planted_rows=())


def _fitted(drawn: Drawn, made: Tracks, limit: float | None) -> Adaptation:
    """What a measurement would fit on the first half of a small catalogue."""
    highest = (
        None if limit is None else highest_multiplier(made.base, drawn.law, limit, SMALL_SPLIT)
    )
    return fit_adaptation([t for t in made.tracks if t.sequence.closes <= SMALL_SPLIT], highest)


def no_look_ahead(looks: int = LOOKS) -> dict[str, Any]:
    """K3: the numbers before an instant, with the rows from it on deleted, or altered."""
    rng = np.random.default_rng([*SEED, 9_000])
    broken = seen = fits_moved = fits_tried = 0
    for number in range(looks):
        drawn = small(number % CATALOGUES)
        late = drawn.days[drawn.days > 10.0]
        at_row = bool(number % 2)
        instant = float(rng.choice(late)) if at_row else float(rng.uniform(10.0, drawn.end - 1.0))
        highest = highest_multiplier(base_of(drawn), drawn.law, 0.98, SMALL_SPLIT)
        made = followed(drawn, instant)
        others = [
            (o, followed(o, instant))
            for o in (without(drawn, instant), changed(drawn, instant, rng))
        ]
        ways = [DECLARED, replace(DECLARED, highest=highest)]
        if instant >= SMALL_SPLIT:
            for limit in (None, 0.98):
                a = _fitted(drawn, made, limit)
                ways.append(a)
                fits_tried += 1
                fits_moved += any(_fitted(o, m, limit) != a for o, m in others)
        for a in ways:
            whole = before(drawn, made, instant, honest(a))
            seen += len(whole.rates) + sum(v.size for v in whole.expected.values())
            broken += any(not identical(whole, before(o, m, instant, honest(a))) for o, m in others)
    return {
        "instants": looks,
        "numbers_compared": seen,
        "changed": broken,
        "fits_compared": fits_tried,
        "fits_changed": fits_moved,
        "passed": broken == 0 and fits_moved == 0 and seen > 0 and fits_tried > 0,
    }


def targets_do_not_see_themselves(catalogues: int = 10) -> dict[str, Any]:
    """K3's gap: ``m`` and ``R`` at the last target do not move with that row's own magnitude."""
    moved = tried = 0
    for index in range(catalogues):
        drawn = small(index)
        made = followed(drawn, drawn.end)
        for t in made.tracks:
            row = int(t.target_row[-1]) if t.target_row.size else -1
            if row < 0 or row == t.sequence.row:
                continue
            bins = drawn.bins.copy()
            bins[row] = bins[row] + 7
            other = followed(replace(drawn, bins=bins, planted_rows=()), drawn.end)
            again = next(o for o in other.tracks if o.sequence.row == t.sequence.row)
            k = int(np.flatnonzero(again.target_row == row)[0])
            here, there = honest(DECLARED)(t)[0][-1], honest(DECLARED)(again)[0][k]
            tried += 1
            moved += bool(here != there or t.rate[-1] != again.rate[k])
    return {"targets": tried, "moved": moved, "passed": moved == 0 and tried > 0}


def nesting_and_owners(catalogues: int = 10) -> tuple[dict[str, Any], dict[str, Any]]:
    """K1: B is A at ``c = 1, psi = 0``. K5: one owner to a target; no overlap."""
    nought, twice, overlap, pairs = [0.0], 0, [0.0], 0
    for index in range(catalogues):
        drawn = small(index)
        rows, steps = drawn.seen()
        base = base_of(drawn)
        made = follow(base, rows, drawn.law, steps, drawn.geometry, (0.0, drawn.end))
        highest = highest_multiplier(base, drawn.law, 0.98, SMALL_SPLIT)
        for t in made.tracks:
            for h in (None, highest, 0.0):
                got = apply(t, Adaptation((1.3, 0.8, 1.2), 1.0, 0.0, h))
                nought += [abs(float(v[0])) for v in (got.gain, got.in_time)]
        owned = np.concatenate([t.target_row for t in made.tracks])
        twice += owned.size - np.unique(owned).size
        zones = [z for held in made.zones.values() for z in held if len(z.corners) >= 3]
        for day in sorted({z.start for z in zones}):
            open_now = [
                Polygon(z.corners).buffer(0) for z in zones if z.start < day + 1e-6 <= z.end
            ]
            area = sum(p.area for p in open_now)
            pairs += len(open_now) > 1
            overlap.append(abs(area / unary_union(open_now).area - 1.0))
    return (
        {"largest": float(np.max(nought)), "passed": bool(np.all(np.asarray(nought) == 0.0))},
        {
            "targets_owned_twice": twice,
            "largest_overlap": float(np.max(overlap)),
            "times_with_two_zones": pairs,
            "passed": bool(twice == 0 and np.all(np.asarray(overlap) < 1e-6) and pairs > 0),
        },
    )


# --------------------------------------------------------------------------- K4: wrong versions
def peeking(track: Track) -> tuple[FloatArray, FloatArray]:
    """(a) ``N`` and ``L`` as they will stand a day later."""
    made = apply(track, DECLARED, keep=True)
    assert made.multiplier is not None
    triggered = made.multiplier * track.rate
    credited = np.concatenate(([0.0], np.cumsum(triggered / (track.background + triggered))))
    f = np.asarray(DECLARED.factors)[track.age]
    hoped = np.concatenate(([0.0], np.cumsum(DECLARED.scale * f * track.exposure)))
    edges = np.concatenate((track.start[:1], track.end))
    when = track.end[track.target_piece]

    def multiplier(day: FloatArray, factor: FloatArray) -> FloatArray:
        n = credited[np.searchsorted(when, day + LATE_DAYS, side="left")]
        expected = np.interp(day + LATE_DAYS, edges, hoped)
        return np.asarray(
            DECLARED.scale * factor * (1.0 + DECLARED.psi * n) / (1.0 + DECLARED.psi * expected)
        )

    return multiplier(when, f[track.target_piece]), multiplier(track.end, f) * track.exposure


def opened_early(drawn: Drawn) -> tuple[OpenedSequence, ...]:
    """(b) Every zone acts from ten days before its sequence opens, with the first factor."""
    rule = SequenceRule(days=30.0 + EARLY_DAYS, ages=(1.0 + EARLY_DAYS, 7.0 + EARLY_DAYS))
    rows, _ = drawn.seen()
    return tuple(
        replace(
            s,
            opens=s.opens - EARLY_DAYS,
            opens_ns=s.opens_ns - round(EARLY_DAYS * NS_PER_DAY),
            rule=rule,
        )
        for s in open_sequences(rows, drawn.law, SequenceRule())
        if s.opens >= EARLY_DAYS
    )


def largest_first(drawn: Drawn) -> tuple[OpenedSequence, ...]:
    """(c) The committed counting rule: the largest event first, whatever came before it."""
    rule = SequenceRule()
    rows, _ = drawn.seen()
    size = drawn.magnitudes()
    large = np.flatnonzero(size >= rule.magnitude - 1e-9)
    taken: list[int] = []
    for row in large[np.lexsort((large, -size[large]))].tolist():
        near = any(
            abs(drawn.days[row] - drawn.days[o]) <= rule.days
            and _km(drawn, row, o) <= rule.radius_km
            for o in taken
        )
        if not near:
            taken.append(row)
    return tuple(
        OpenedSequence(
            number=k,
            row=row,
            opens=float(drawn.days[row]),
            opens_ns=int(rows.time_ns[row]),
            lon=float(drawn.lon[row]),
            lat=float(drawn.lat[row]),
            bin_index=int(drawn.bins[row]),
            rule=rule,
        )
        for k, row in enumerate(sorted(taken))
    )


def _km(drawn: Drawn, a: int, b: int) -> float:
    return float(haversine_km(drawn.lon[a], drawn.lat[a], drawn.lon[b], drawn.lat[b]))


def _tracks(drawn: Drawn, rule: Rule | None = None) -> tuple[Track, ...]:
    rows, steps = drawn.seen()
    given = None if rule is None else rule(drawn)
    return follow(
        base_of(drawn), rows, drawn.law, steps, drawn.geometry, (0.0, drawn.end), sequences=given
    ).tracks


def instants_for_a(drawn: Drawn) -> list[float]:
    """A target with another of its zone in the day before it."""
    out = []
    for t in _tracks(drawn):
        when = drawn.days[t.target_row]
        near = np.flatnonzero(np.diff(when) <= LATE_DAYS) + 1
        out += when[near].tolist()
    return out


def instants_for_b(drawn: Drawn) -> list[float]:
    """An opening with a target in its future zone, and in no other, in the ten days before."""
    honestly = {int(r) for t in _tracks(drawn) for r in t.target_row}
    out = []
    for t in _tracks(drawn, opened_early):
        opens = float(drawn.days[t.sequence.row])
        mine = [r for r in t.target_row.tolist() if drawn.days[r] < opens and r not in honestly]
        if mine:
            out.append(opens)
    return out


def instants_for_c(drawn: Drawn) -> list[float]:
    """The largest event of a sequence that is not its first, with a target before it."""
    size, out = drawn.magnitudes(), []
    for t in _tracks(drawn):
        s = t.sequence
        inside = (drawn.days >= s.opens) & (drawn.days <= s.closes)
        reach = np.asarray(haversine_km(s.lon, s.lat, drawn.lon, drawn.lat))
        rows = np.flatnonzero(inside & (reach <= s.rule.radius_km))
        top = int(rows[np.argmax(size[rows])])
        when = float(drawn.days[top])
        earlier = np.any(drawn.days[t.target_row] < when)
        if top != s.row and when > s.opens + s.rule.state_from and earlier:
            out.append(when)
    return out


def wrong_versions(catalogues: int = CATALOGUES, instants: int = INSTANTS) -> dict[str, Any]:
    """K4: each wrong version at instants where a look ahead can be seen, in rates and in counts."""
    versions: dict[str, tuple[Callable[[Drawn], list[float]], Any, Rule | None]] = {
        "a day late": (instants_for_a, peeking, None),
        "opens early": (instants_for_b, honest(DECLARED), opened_early),
        "largest first": (instants_for_c, honest(DECLARED), largest_first),
    }
    out: dict[str, Any] = {}
    for number, (name, (choose, adapt, rule)) in enumerate(versions.items()):
        rng = np.random.default_rng([*SEED, 9_001 + number])
        tried = in_rates = in_counts = honest_moved = 0
        for index in range(catalogues):
            drawn = small(index)
            found = choose(drawn)
            some = rng.permutation(len(found))[: math.ceil(3 * instants / catalogues)]
            for instant in (found[k] for k in some.tolist()):
                if tried == instants:
                    break
                tried += 1
                less = without(drawn, instant)
                right = [followed(d, instant) for d in (drawn, less)]
                bad = right if rule is None else [followed(d, instant, rule) for d in (drawn, less)]
                wrong, cut = (
                    before(d, m, instant, adapt) for d, m in zip((drawn, less), bad, strict=True)
                )
                in_rates += rates_differ(wrong, cut)
                in_counts += counts_differ(wrong, cut)
                good, good_cut = (
                    before(d, m, instant, honest(DECLARED))
                    for d, m in zip((drawn, less), right, strict=True)
                )
                honest_moved += not identical(good, good_cut)
        out[name] = {
            "instants": tried,
            "caught_in_rates": in_rates,
            "caught_in_expected_counts": in_counts,
            "right_version_changed": honest_moved,
            "passed": tried >= LEAST_INSTANTS
            and min(in_rates, in_counts) >= CAUGHT * tried
            and honest_moved == 0,
        }
    out["passed"] = all(v["passed"] for v in out.values())
    return out


def all_marks() -> dict[str, Any]:
    nested, owners = nesting_and_owners()
    return {
        "code": code(),
        "K1": nested,
        "K3": no_look_ahead(),
        "K3_a_target_and_itself": targets_do_not_see_themselves(),
        "K4": wrong_versions(),
        "K5": owners,
    }


__all__: Sequence[str] = [
    "all_marks",
    "nesting_and_owners",
    "no_look_ahead",
    "small",
    "wrong_versions",
]
