"""Marks N2 and N3 of the wrong-curve check (proposed ADR-0109), on small SYNTHETIC catalogues.

The slow program, ``slow_wrong_curve.py``, was written from the two plans by someone who had not
read the fast one. What is asked of the two is in ``experiments/_sequence-wrong-curve/plan.md``
section 6. Where they disagree, neither is edited to follow the other.
"""

from __future__ import annotations

import functools
from typing import Any

import numpy as np
import pytest

from rupture.pipelines import sequence_wrong_curve as wc
from rupture.pipelines import sequence_wrong_curve_marks as marks
from rupture.pipelines.sequence_worlds import Drawn
from rupture.scoring.recorded_event.gradient import KAPPA0, MU, model_at, to_unconstrained
from rupture.scoring.recorded_event.model import IntensityModel
from rupture.scoring.recorded_event.sequences import PSIS, follow
from tests.unit.pipelines.test_sequence_wrong_curve import load_wrong
from tests.unit.recorded_event import slow_wrong_curve as slow

LIMITS = (None, 0.45, 0.65)
"""The 0.98 of the plan rarely holds in a small catalogue. 0.45, as in mark K2, is under the
branching ratio of E1, so B's own factor is the limit; 0.65 is over it, as 0.98 is in the run."""


# --------------------------------------------------------------------------- N2
def _slow_flags(index: int) -> dict[str, list[bool]]:
    whole, uniform = marks.n2_case(index)
    days, size = whole.days.tolist(), whole.magnitudes().tolist()
    return {
        "declared": slow.recorded_hard(days, size, 4.5, 0.75),
        "hard": slow.recorded_hard(days, size, 3.6, 1.25),
        "fitted": slow.recorded_gradual(
            days, size, uniform.tolist(), 3.6, 1.25, sigma=0.65, z=2.0, floor=1.0
        ),
    }


@pytest.mark.parametrize("index", range(marks.N2_CATALOGUES))
def test_the_slow_drawing_records_the_same_rows(index: int) -> None:
    """N2. Every event of the whole process, recorded or not, under each of the three laws."""
    whole, uniform = marks.n2_case(index)
    for truth, kept in _slow_flags(index).items():
        quick = wc.flags(whole, truth, uniform)  # type: ignore[arg-type]
        assert len(kept) == quick.size > 100
        assert np.flatnonzero(quick != np.array(kept)).tolist() == [], truth


def test_the_three_laws_differ_on_these_catalogues() -> None:
    """Otherwise N2 would say little. Judged on the slow program's flags alone."""
    lost_to_hard = under_declared = lost_to_declared = 0
    for index in range(marks.N2_CATALOGUES):
        whole, _ = marks.n2_case(index)
        kept = {name: np.array(v) for name, v in _slow_flags(index).items()}
        lost_to_declared += int(np.sum(~kept["declared"]))
        lost_to_hard += int(np.sum(kept["declared"] & ~kept["hard"]))
        rows, _ = wc.thinned(whole, kept["fitted"]).seen()
        under_declared += int(np.sum(rows.bin_index < rows.level))
    assert min(lost_to_declared, lost_to_hard, under_declared) > 0


# --------------------------------------------------------------------------- N3
@functools.cache
def _case(index: int) -> tuple[Drawn, IntensityModel, IntensityModel]:
    """A catalogue thinned by the gradual law, E1, and an E0 that differs in four parameters."""
    drawn, e1, e0 = marks.n3_case(index, "fitted")
    x = to_unconstrained(e0.parameters)
    x[MU] += 0.25
    x[KAPPA0] -= 0.25
    return drawn, e1, model_at(e0, x)


def _package(base: IntensityModel) -> dict[str, float]:
    return {k: v for k, v in base.parameters.as_package().items() if v is not None}


@functools.cache
def _slow_score(index: int, limit: float | None) -> dict[str, Any]:
    drawn, e1, e0 = _case(index)
    rows, steps = drawn.seen()
    return slow.slow_plain(
        rows.days, rows.lon, rows.lat, rows.bin_index, rows.level,
        m_ref=2.5, delta_m=0.1, pmf=drawn.law.probabilities(),
        params_e1=_package(e1), params_e0=_package(e0),
        region=list(drawn.geometry.lon_lat_vertices),
        level_edges=steps.edges, level_values=steps.level,
        start=marks.SMALL.start, split=marks.SMALL.split, end=marks.SMALL.end,
        limit=limit, fitted_days=marks.SMALL.split,
    )  # fmt: skip


@pytest.mark.parametrize("index", range(marks.N3_CATALOGUES))
def test_the_slow_score_agrees(index: int, monkeypatch: pytest.MonkeyPatch) -> None:
    """N3. The factors of B and of plain ETAS, ``e_f``, and the gain at each fixed ``psi``."""
    # The mass of a kernel in a zone does not depend on the limit, and is nearly all of the cost.
    once = functools.cache(slow.zone_mass)
    monkeypatch.setattr(slow, "zone_mass", lambda *a: once(*a[:-1], tuple(a[-1])))
    for limit in LIMITS:
        _compare(index, limit)


def _compare(index: int, limit: float | None) -> None:
    """The slow program against numbers out of a unit as the counted ones are made."""
    drawn, e1, e0 = _case(index)
    quick, by_hand = marks.n3_numbers(drawn, e1, e0, limit), _slow_score(index, limit)
    one, _ = wc.followed(drawn, (e1, e0), marks.SMALL)
    assert quick["fitted"] == by_hand["fitted_opened"] != []
    assert quick["scored"] == by_hand["scored_opened"] != []
    assert quick["targets"] == by_hand["scored_targets"]
    np.testing.assert_allclose(quick["factors_e0"], by_hand["factors_e0"], rtol=0, atol=1e-6)
    np.testing.assert_allclose(quick["factors_b"], by_hand["factors_b"], rtol=0, atol=1e-6)
    np.testing.assert_allclose(quick["e_f"], by_hand["e_f"], rtol=0, atol=1e-5)
    highest = wc.highest_for(e1, drawn, limit, marks.SMALL.split)
    assert highest == (None if limit is None else pytest.approx(by_hand["highest_multiplier"]))
    assert quick["E1"]["highest"] == highest
    for k, psi in enumerate(PSIS):
        theirs, c = by_hand["fixed_psi"][psi], quick["E1"]["c"][k]
        assert c == theirs["c"], psi
        chosen = wc.Adaptation(quick["factors_b"], c, psi, highest)
        gains = [float(wc.apply(t, chosen).gain[0]) for t in one.scored]
        np.testing.assert_allclose(gains, theirs["gains"], rtol=0, atol=1e-5)
        assert quick["E1"]["gain"][k] == pytest.approx(sum(gains), abs=1e-9)
        assert quick["E1"]["gain"][k] == pytest.approx(sum(theirs["gains"]), abs=1e-5)


# ------------------------------------------------------------------- a wrong version is caught
WRONG = {
    "plain ETAS has the factors of B": (
        "plain_beside", "fit_factors(e0.fitted)", "fit_factors(e1.fitted)"
    ),
    "c at each fixed psi is the chosen c": (
        "device", "best_at(on_fitted, psi)",
        "int(np.flatnonzero((combos == (a.scale, psi)).all(axis=1))[0])",
    ),
}  # fmt: skip


@pytest.mark.parametrize("fault", WRONG)
def test_the_slow_score_catches_a_wrong_version(
    fault: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The counted path with one line of it wrong, in memory. N3 has to fail."""
    _compare(0, None)
    load_wrong(monkeypatch, *WRONG[fault])
    with pytest.raises(AssertionError):
        _compare(0, None)


def test_the_catalogues_have_what_n3_asks_for() -> None:
    """Sequences, raised levels, rows under them, shared borders, and limits that hold."""
    sequences = raised = under = before = shared = after = 0
    held = dict.fromkeys(LIMITS[1:], 0)
    for index in range(marks.N3_CATALOGUES):
        drawn, e1, e0 = _case(index)
        rows, steps = drawn.seen()
        made = follow(e1, rows, drawn.law, steps, drawn.geometry, (0.0, drawn.end))
        fitted, scored = wc.parts(made.tracks, marks.SMALL)
        assert fitted
        assert scored
        sequences += len(fitted) + len(scored)
        raised += int(np.sum(rows.level > 0))
        under += int(np.sum(rows.bin_index < rows.level))
        for t in (*fitted, *scored):
            zones = made.zones[t.sequence.number]
            # A zone that changes did so because a neighbour within 200 km opened or closed.
            if len(zones) > 1:
                sizes = [t.area[(t.start >= z.start) & (t.end <= z.end)] for z in zones]
                areas = [float(a[0]) for a in sizes if a.size]
                days = rows.days[t.target_row]
                shared += len(areas) > 1 and min(areas) < 0.99 * max(areas)
                before += int(np.sum(days <= zones[0].end))
                after += int(np.sum(days > zones[-1].start))
        for limit in held:
            highest = wc.highest_for(e1, drawn, limit, marks.SMALL.split)
            assert highest is not None
            assert (highest > 1.0) == (limit == 0.65)
            a = wc.Adaptation(wc.fit_factors(fitted), 1.25, 1.0, highest)
            held[limit] += sum(float(wc.apply(t, a).held[0]) > 0 for t in scored)
        assert all(
            abs(e0.parameters.as_package()[k] - e1.parameters.as_package()[k]) > 0.01  # type: ignore[operator]
            for k in ("log10_mu", "log10_k0", "a")
        )
    assert sequences >= 12
    assert min(raised, under, shared, before, after, *held.values()) > 0


def test_plain_etas_has_sources_that_etas_i_drops() -> None:
    """Rows under the declared level: with them gone plain ETAS scores otherwise, E1 does not."""
    for index in range(marks.N3_CATALOGUES):
        drawn, e1, e0 = _case(index)
        rows, _ = drawn.seen()
        under = rows.bin_index < rows.level
        if not under.any():
            continue
        without = wc.thinned(drawn, ~under)
        now, then = (
            [t.rate for one in wc.followed(d, (e1, e0), marks.SMALL) for t in one.scored]
            for d in (drawn, without)
        )
        half = len(now) // 2
        alike = [np.allclose(a, b, rtol=1e-12) for a, b in zip(now, then, strict=True)]
        if all(alike[:half]) and not all(alike[half:]):
            return
    pytest.fail("no catalogue in which the two bases have different sources")
