"""The marks on the code of the wrong-curve check that it can make itself (proposed ADR-0109).

N1, N4 and N6 of ``experiments/_sequence-wrong-curve/plan.md`` section 6. SYNTHETIC only::

    python -m rupture.pipelines.sequence_wrong_curve_marks marks --work DIR

The numbers are made by the functions that make the counted ones,
:func:`~.sequence_wrong_curve.measured` and :func:`~.sequence_wrong_curve.own_rows_fit`, so that a
fault in either shows here. ``marks.json`` names the code it was made by, this file included.

It prints pass or fail, counts and the largest difference, never a gain. N2 and N3 compare with
slow programs by someone who has not read the fast ones, and are tests. What they need is here:
:func:`n2_case`, :func:`n3_case` and :func:`n3_numbers`. N5 is asked inside every unit.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections.abc import Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from rupture.pipelines.sequence_check import BASE, BASES, CATALOGUE, LIMITS
from rupture.pipelines.sequence_check import make_catalogue as make_earlier
from rupture.pipelines.sequence_marks import changed, without
from rupture.pipelines.sequence_worlds import NEVER, Drawn, Planted, World, box, draw, law_of
from rupture.pipelines.sequence_wrong_curve import (
    ALPHA_ERROR,
    ROW,
    Spans,
    Truth,
    blank,
    by_age,
    code,
    committed,
    committed_base,
    days_fitted_on,
    fitted_on,
    flags,
    followed,
    highest_for,
    make,
    make_catalogue,
    measured,
    own_rows_fit,
    thinned,
    totals,
    with_alpha_raised,
    write,
)
from rupture.pipelines.sequence_wrong_curve_judge import like_committed, marks_digest
from rupture.scoring.recorded_event.gradient import ALPHA, KAPPA0, model_at, to_unconstrained
from rupture.scoring.recorded_event.kernels import branching_ratio
from rupture.scoring.recorded_event.model import IntensityModel
from rupture.scoring.recorded_event.sequences import (
    PSIS,
    Adaptation,
    apply,
    combinations,
)

FloatArray = npt.NDArray[np.float64]

SEED = (20270401, 13)
"""The small catalogues of the marks. No counted seed begins like this."""
N1_TWINS = ("cat-P-08", "cat-M-04")
N1_INDICES = (4, 8, 900)
N2_CATALOGUES, N3_CATALOGUES, N4_CATALOGUES = 20, 4, 2
INSTANTS = 20
SMALL = Spans(0.0, 80.0, 160.0)
OWN = Spans(30.0, 250.0, 400.0)
UP_TO = 1e-9
LAWS: tuple[Truth, ...] = ("hard", "fitted")


# --------------------------------------------------------------------------- small catalogues
def small_whole(index: int, planted: Sequence[Planted], *, row: str, a_day: float, end: float,
                degrees: float = 4.0) -> tuple[Drawn, FloatArray]:  # fmt: skip
    """A whole process in a box with nothing missing, and a uniform number for each event."""
    whole = draw(
        np.random.default_rng([*SEED, index]), row, World("M", true_curve=NEVER),
        geometry=box(degrees), background_a_day=a_day, end=end, planted=planted,
    )  # fmt: skip
    return whole, uniform_for(index, whole.days.size)


def uniform_for(index: int, many: int) -> FloatArray:
    return np.random.default_rng([*SEED, 1000 + index]).random(many)


def n2_case(index: int) -> tuple[Drawn, FloatArray]:
    """For a slow drawing: a whole process and its uniform numbers.

    What it is compared with is :func:`~.sequence_wrong_curve.flags` of the two, under each truth.
    """
    planted = (Planted(6.2, 10.0, 20.0), Planted(5.4, 20.0, 40.0), Planted(6.8, 40.0, 60.0))
    return small_whole(index, planted, row="R78", a_day=3.0, end=100.0)


def n3_case(index: int, truth: Truth = "fitted") -> tuple[Drawn, IntensityModel, IntensityModel]:
    """For a slow score: what was recorded, E1 and an E0 that is not E1's twin.

    In either span two sequences open 117 km apart while both are open, so their zones share a
    border.
    """
    west, east = (-119.8, 36.0), (-118.5, 36.0)
    planted = (
        Planted(5.6, 5.0, 8.0, west), Planted(5.4, 20.0, 24.0, east),
        Planted(6.2, 85.0, 90.0, east), Planted(5.3, 100.0, 105.0, west),
        Planted(5.2, 118.0, 122.0, (-120.5, 34.6)),
    )  # fmt: skip
    whole, uniform = small_whole(3000 + index, planted, row="R78", a_day=1.5, end=SMALL.end)
    drawn = thinned(whole, flags(whole, truth, uniform))
    e1 = blank("E1", drawn)
    x = to_unconstrained(drawn.parameters)
    x[ALPHA] -= 0.15
    x[KAPPA0] += 0.1
    return drawn, e1, model_at(blank("E0", drawn), x)


def n3_numbers(
    drawn: Drawn, e1: IntensityModel, e0: IntensityModel, limit: float | None = None,
    spans: Spans = SMALL,
) -> dict[str, Any]:  # fmt: skip
    """What a slow score is compared with: the factors of both, ``e_f`` of each scored sequence,
    and for either base the ``c`` and the gain over the scored sequences at each fixed ``psi``.

    All of it is taken out of a unit as :func:`~.sequence_wrong_curve.measured` makes it. Only which
    rows the sequences and targets are is looked up beside it.
    """
    one, _ = followed(drawn, (e1, e0), spans)
    unit = measured(drawn, {"E1": e1}, e0, spans.split, spans, limits={"asked": limit})
    plain, mine = unit["plain"], unit["arms"]["E1"]["asked"]
    return {
        "fitted": [t.sequence.row for t in one.fitted],
        "scored": [t.sequence.row for t in one.scored],
        "targets": [t.target_row[t.target_scored].tolist() for t in one.scored],
        "factors_b": mine["factors"],
        "factors_e0": plain["factors"],
        "e_f": plain["e_f"],
        "psi": PSIS,
        **{
            name: {"c": a["fixed_scale"], "gain": a["fixed_gain"], "highest": a["highest"]}
            for name, a in (("E1", mine), ("E0", plain["limits"]["asked"]["adapting"]))
        },
    }


def own_rows_case(index: int) -> Drawn:
    """World S in a box: long enough for a fit before the split."""
    planted = (
        Planted(5.6, 60.0, 100.0), Planted(6.0, 130.0, 200.0), Planted(6.0, 260.0, 300.0)
    )  # fmt: skip
    whole, uniform = small_whole(4000 + index, planted, row=ROW, a_day=1.5, end=OWN.end)
    return thinned(whole, flags(whole, "fitted", uniform))


# --------------------------------------------------------------------------- N1
def same_rows(new: Drawn, old: Drawn) -> bool:
    """Row for row and bit for bit, with what the model is given."""
    rows, steps = new.seen()
    was, were = old.seen()
    return bool(
        all(
            np.array_equal(getattr(new, k), getattr(old, k)) for k in ("days", "lon", "lat", "bins")
        )
        and (new.events, new.end, new.planted_rows) == (old.events, old.end, old.planted_rows)
        and np.array_equal(rows.level, was.level)
        and np.array_equal(steps.edges, were.edges)
        and np.array_equal(steps.level, were.level)
    )


def earlier_catalogues(
    indices: Sequence[int] = N1_INDICES, bases: Sequence[int] = (900,)
) -> dict[str, Any]:
    """The first half of N1: with the truth at D the earlier catalogues come back."""
    tried = rows = 0
    moved = []
    for process in ("M", "P"):
        for purpose, index in [(CATALOGUE, i) for i in indices] + [(BASE, i) for i in bases]:
            new, again = make_catalogue(process, purpose, index)
            old, was = make_earlier(process, ROW, purpose, index)
            tried, rows = tried + 1, rows + old.days.size
            if again != was or not same_rows(new, old):
                moved.append(f"{process}-{purpose}-{index}")
    return {"catalogues": tried, "rows": rows, "changed": moved, "passed": tried > 0 and not moved}


def earlier_results(work: Path) -> dict[str, Any]:
    """The second half: the committed results of two catalogues that adapted."""
    out: dict[str, Any] = {}
    for name in N1_TWINS:
        _, process, number = name.split("-")
        old = committed()[f"cat-{process}-{ROW}-{number}"]
        out[name] = like_committed(make(name, work), old)
    return out | {"passed": all(v["passed"] for v in out.values())}


# --------------------------------------------------------------------------- N4
def choices(drawn: Drawn, spans: Spans = OWN) -> dict[str, Any]:
    """Everything S's path fits or chooses, as it works it out from the rows it is handed."""
    made = own_rows_fit(drawn, "E1", spans)
    fit = {k: made.get(k) for k in ("x", "score", "evaluations", "failure", "targets")}
    if made.get("x") is None:
        return {"fit": fit}
    e1 = model_at(blank("E1", drawn), made["x"])
    got = measured(drawn, {"E1": e1}, blank("E0", drawn), days_fitted_on("S", spans), spans)
    plain = got["plain"]
    arms = [got["arms"]["E1"][n] for n in LIMITS]
    arms += [plain["limits"][n]["adapting"] for n in LIMITS]
    keep = ("factors", "scale", "psi", "highest", "fixed_scale", "fitted_totals")
    return {
        "fit": fit, "own": plain["factors"], "arms": [{k: a[k] for k in keep} for a in arms],
        "sequences": got["fitted_sequences"],
    }  # fmt: skip


def split_is_closed(catalogues: int = N4_CATALOGUES) -> dict[str, Any]:
    """No bit of a fit or a choice moves with the rows at or after the split."""
    rng = np.random.default_rng([*SEED, 9000])
    moved = tried = sequences = late = failed = 0
    for index in range(catalogues):
        drawn = own_rows_case(index)
        late += int(np.sum(drawn.days >= OWN.split))
        whole = choices(drawn)
        sequences += whole.get("sequences", 0)
        failed += whole["fit"]["failure"] is not None
        for other in (without(drawn, OWN.split), changed(drawn, OWN.split, rng)):
            tried += 1
            moved += choices(other) != whole
    return {
        "compared": tried, "changed": moved, "fitted_sequences": sequences,
        "rows_from_the_split_on": late, "fits_that_failed": failed,
        "passed": moved == 0 and tried > 0 and sequences > 0 and late > 0 and failed == 0,
    }  # fmt: skip


def later_events(whole: Drawn, instant: float, rng: np.random.Generator) -> Drawn:
    """Other events from ``instant`` on: another number of them, at other times and sizes."""
    early = whole.days < instant
    many = int(np.sum(~early)) + int(rng.integers(1, 20))
    days = np.sort(rng.uniform(instant, whole.end, many))
    bins = rng.choice(whole.law.top_level + 1, size=many, p=whole.law.probabilities())
    bins[0] = 40  # an M 6.5 as soon as anything may change
    lon, lat = (np.concatenate((v[early], np.full(many, v[0]))) for v in (whole.lon, whole.lat))
    return replace(
        whole, days=np.concatenate((whole.days[early], days)), lon=lon, lat=lat,
        bins=np.concatenate((whole.bins[early], bins)).astype(np.int64), planted_rows=(),
    )  # fmt: skip


def flags_do_not_look_ahead(instants: int = INSTANTS) -> dict[str, Any]:
    """Under each law: other events after an instant, or none, and the flags before it."""
    out: dict[str, Any] = {}
    for number, truth in enumerate(LAWS):
        rng = np.random.default_rng([*SEED, 9001 + number])
        compared = missing = moved = 0
        for k in range(instants):
            index = k % N2_CATALOGUES
            whole, uniform = n2_case(index)
            kept = flags(whole, truth, uniform)
            # Every second instant is an event's own, among those after the first planted one.
            at_event = whole.days[whole.days > 15.0]
            instant = float(rng.choice(at_event) if k % 2 else rng.uniform(15.0, 90.0))
            n = int(np.sum(whole.days < instant))
            for other in (later_events(whole, instant, rng), without(whole, instant)):
                again = flags(other, truth, uniform_for(index, other.days.size))
                moved += not np.array_equal(again[:n], kept[:n])
            compared += n
            missing += int(np.sum(~kept[:n]))
        out[truth] = {
            "instants": instants, "flags_compared": compared, "of_them_not_recorded": missing,
            "changed": moved, "passed": moved == 0 and missing > 0,
        }  # fmt: skip
    return out | {"passed": all(v["passed"] for v in out.values())}


# --------------------------------------------------------------------------- N6
def small_arithmetic(catalogues: int = N3_CATALOGUES) -> dict[str, Any]:
    """Ages add up, a held ``alpha`` stays, branching ratios are kept, and nought is nought."""
    factors, nought = (1.3, 0.8, 1.2), [0.0]
    apart = [0.0]
    for index in range(catalogues):
        drawn, e1, e0 = n3_case(index)
        for one in followed(drawn, (e1, e0), SMALL):
            for limit in LIMITS.values():
                highest = highest_for(one.base, drawn, limit, SMALL.split)
                nothing = Adaptation(factors, 1.0, 0.0, highest)
                here = int(np.flatnonzero((combinations() == (1.0, 0.0)).all(axis=1))[0])
                nought.append(abs(float(totals(one.scored, factors, highest)[here])))
                for t in (*one.fitted, *one.scored):
                    nought += [abs(v) for v in by_age(t, nothing)]
                    for a in (Adaptation(factors, 0.9, 0.1, highest),
                              Adaptation(factors, 1.25, 1.0, highest)):  # fmt: skip
                        whole = float(apply(t, a).gain[0])
                        apart.append(abs(math.fsum(by_age(t, a)) - whole))
    held = held_alpha(own_rows_case(0))
    ratio = branching_kept()
    return {
        "largest_gap_of_the_ages": max(apart),
        "largest_gain_of_nothing": max(nought),
        "held_alpha": held,
        "branching": ratio,
        "passed": bool(
            max(apart) <= UP_TO and max(nought) == 0.0 and held["passed"] and ratio["passed"]
        ),
    }


def held_alpha(drawn: Drawn) -> dict[str, Any]:
    """The refit of world A in a box: ``alpha`` has the same bits after it, and others moved."""
    span = (OWN.start, OWN.split)
    made = fitted_on(drawn.before(OWN.split), "E1", span, hold_alpha=True)
    start = with_alpha_raised(to_unconstrained(drawn.parameters))
    same = "x" in made and made["x"][ALPHA] == float(start[ALPHA])
    others = "x" in made and any(a != b for a, b in zip(made["x"], start.tolist(), strict=True))
    return {"passed": bool(same and others)}


def branching_kept() -> dict[str, Any]:
    """Each shifted base, and the start of the refit, against the ratio before the shift."""
    law, truth = law_of(ROW), blank("E1", own_rows_case(0))
    apart = []
    for x in [
        np.array(committed_base("M", slot)) for slot in range(BASES)
    ] + [to_unconstrained(truth.parameters)]:  # fmt: skip
        before, after = (
            branching_ratio(model_at(truth, v).parameters, law.probabilities(), law.delta_m)
            for v in (x, with_alpha_raised(x))
        )
        apart.append(abs(after - before))
        assert with_alpha_raised(x)[ALPHA] == x[ALPHA] + ALPHA_ERROR
    return {"bases": len(apart), "largest": max(apart), "passed": max(apart) <= UP_TO}


# --------------------------------------------------------------------------- all of them
def all_marks(work: Path) -> dict[str, Any]:
    rows, results = earlier_catalogues(), earlier_results(work)
    split, ahead = split_is_closed(), flags_do_not_look_ahead()
    return {
        "code": code(),
        "marks_sha256": marks_digest(),
        "N1": {"rows": rows, "results": results, "passed": rows["passed"] and results["passed"]},
        "N4": {"split": split, "flags": ahead, "passed": split["passed"] and ahead["passed"]},
        "N6": small_arithmetic(),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Marks on the wrong-curve check, SYNTHETIC")
    parser.add_argument("what", choices=("marks",))
    parser.add_argument("--work", type=Path, required=True)
    given = parser.parse_args(argv)
    given.work.mkdir(parents=True, exist_ok=True)
    made: Mapping[str, Any] = all_marks(given.work)
    write(given.work / "marks.json", made)
    for name in ("N1", "N4", "N6"):
        said = "passed" if made[name]["passed"] else "FAILED"
        sys.stdout.write(f"{name} {said} {json.dumps(made[name])}\n")
    return 0 if all(made[n]["passed"] for n in ("N1", "N4", "N6")) else 1


__all__: Sequence[str] = [
    "all_marks",
    "earlier_catalogues",
    "earlier_results",
    "flags_do_not_look_ahead",
    "n2_case",
    "n3_case",
    "n3_numbers",
    "small_arithmetic",
    "split_is_closed",
]


if __name__ == "__main__":
    sys.exit(main())
