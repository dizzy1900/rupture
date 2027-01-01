"""The per-sequence device (ADR-0106) on small SYNTHETIC catalogues.

The full marks are ``rupture.pipelines.sequence_marks``; here is what keeps them true, and the whole
of K2, whose slow program (``slow_sequences.py``) was written from the plan by someone who had not
read the device.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from rupture.pipelines import sequence_marks as marks
from rupture.pipelines.sequence_worlds import (
    WORLDS,
    Drawn,
    Planted,
    _curve,
    box,
    draw,
    recorded,
)
from rupture.scoring.recorded_event import sequences as sq
from rupture.scoring.recorded_event.fast import fast_kernel_mass_in_region
from rupture.scoring.recorded_event.model import recorded_event_etas_i
from rupture.scoring.recorded_event.synthetic import SyntheticSetup, _observe
from tests.unit.recorded_event.slow_sequences import slow_sequences

F, C, PSI = (1.3, 0.8, 1.2), 0.9, 0.1


def _pair(index: int) -> Drawn:
    """Three planted events: the second opens and closes while the third, its neighbour, is open."""
    return draw(
        np.random.default_rng([*marks.SEED, 8_000 + index]),
        "R78",
        WORLDS["M"],
        geometry=box(3.0),
        background_a_day=0.7,
        end=100.0,
        planted=(
            Planted(5.4, 20.0, 22.0, (-119.8, 35.5)),
            Planted(5.3, 32.0, 34.0, (-119.1, 35.5)),
            Planted(5.1, 60.0, 62.0, (-119.8, 35.3)),
            Planted(5.1, 5.0, 8.0, (-118.4, 36.7)),
            Planted(5.1, 45.0, 48.0, (-120.8, 34.2)),
        ),
    )


@pytest.mark.parametrize(("index", "limit"), [(0, None), (2, 0.45), (4, None), (6, 0.98)])
def test_the_slow_program_agrees(index: int, limit: float | None) -> None:
    """K2. A limit of 0.45 is there because 0.98 rarely holds in a small catalogue."""
    d = _pair(index)
    rows, steps = d.seen()
    base = recorded_event_etas_i(d.parameters)
    made = sq.follow(base, rows, d.law, steps, d.geometry, (0.0, d.end))
    highest = None if limit is None else sq.highest_multiplier(base, d.law, limit, 100.0)
    a = sq.Adaptation(F, C, PSI, highest)
    slow = slow_sequences(
        rows.days, rows.lon, rows.lat, rows.bin_index, rows.level,
        m_ref=2.5, delta_m=0.1, pmf=d.law.probabilities(),
        params={k: v for k, v in d.parameters.as_package().items() if v is not None},
        region=list(d.geometry.lon_lat_vertices), level_edges=steps.edges, level_values=steps.level,
        end=d.end, f=F, c=C, psi=PSI, limit=limit, fitted_days=100.0,
    )  # fmt: skip
    assert len(slow) == len(made.tracks) >= 2
    assert (rows.level > 0).any()
    for s, t in zip(slow, made.tracks, strict=True):
        got = sq.apply(t, a, keep=True)
        f = np.asarray(F)[t.age]
        assert got.multiplier is not None
        assert got.spent is not None
        assert s["opened"] == t.sequence.row
        assert list(s["targets"]) == t.target_row.tolist()
        b_rate = np.log(t.background + f[t.target_piece] * t.rate)
        a_rate = np.log(t.background + got.multiplier * t.rate)
        np.testing.assert_allclose(b_rate, s["log_rate_b"], rtol=0, atol=1e-6)
        np.testing.assert_allclose(a_rate, s["log_rate_a"], rtol=0, atol=1e-6)
        on = t.scored
        assert (t.ground + f * t.exposure)[on].sum() == pytest.approx(s["expected_b"], rel=1e-6)
        assert (t.ground + got.spent)[on].sum() == pytest.approx(s["expected_a"], rel=1e-6)
        assert float(got.gain[0]) == pytest.approx(s["gain"], abs=1e-5)


def test_the_pair_has_what_k2_asks_for() -> None:
    """At least 12 sequences, and targets in the shared part before, during and after."""
    sequences, before, during, after = 0, 0, 0, 0
    for index in (0, 2, 4, 6):
        d = _pair(index)
        rows, steps = d.seen()
        made = sq.follow(
            recorded_event_etas_i(d.parameters), rows, d.law, steps, d.geometry, (0.0, d.end)
        )
        sequences += len(made.tracks)
        for one in made.tracks:
            zones = made.zones[one.sequence.number]
            if len(zones) < 2:
                continue
            days = rows.days[one.target_row]
            before += int(np.sum(days <= zones[0].end))
            during += int(np.sum((days > zones[0].end) & (days <= zones[-1].start)))
            after += int(np.sum(days > zones[-1].start))
    assert sequences >= 12
    assert min(before, during, after) > 0


def test_b_is_a_at_one_and_nought() -> None:
    nested, owners = marks.nesting_and_owners(2)
    assert nested["passed"]
    assert owners["passed"], owners


def test_no_number_before_an_instant_moves_when_the_rows_after_it_do() -> None:
    made = marks.no_look_ahead(6)
    assert made["passed"], made
    assert made["numbers_compared"] > 1000


def test_a_target_does_not_move_its_own_rate() -> None:
    made = marks.targets_do_not_see_themselves(2)
    assert made["passed"], made


def test_a_version_that_looks_ahead_is_caught_in_rates_and_in_expected_counts() -> None:
    made = marks.wrong_versions(2, 3)
    for name in ("a day late", "opens early", "largest first"):
        got = made[name]
        assert got["right_version_changed"] == 0, name
        assert got["caught_in_rates"] >= 0.9 * got["instants"], (name, got)
        assert got["caught_in_expected_counts"] >= 0.9 * got["instants"], (name, got)


def test_a_sequence_opens_only_where_none_is_open() -> None:
    d = marks.small(0)
    rows, _ = d.seen()
    made = sq.open_sequences(rows, d.law, sq.SequenceRule())
    assert len(made) > 2
    opened = {s.row for s in made}
    for row in np.flatnonzero(d.magnitudes() >= 5.0 - 1e-9).tolist():
        earlier = [s for s in made if s.row < row and d.days[row] <= s.closes]
        near = [
            s for s in earlier
            if sq._apart(s.lon, s.lat, float(d.lon[row]), float(d.lat[row])) <= 100.0
        ]  # fmt: skip
        assert (row in opened) == (not near)


def test_mass_in_a_zone_is_the_engines() -> None:
    d = marks.small(1)
    rows, steps = d.seen()
    base = recorded_event_etas_i(d.parameters)
    made = sq.follow(base, rows, d.law, steps, d.geometry, (0.0, d.end))
    t = max(made.tracks, key=lambda t: t.start.size)
    src = _sources_like(d)
    zone = made.zones[t.sequence.number][0]
    geometry = zone.geometry()
    assert geometry is not None
    quick = sq.zone_mass(
        zone, src, len(src.row), d.parameters.rho, (t.sequence.lon, t.sequence.lat),
        (rows.lon[src.row], rows.lat[src.row]),
    )  # fmt: skip
    slow = fast_kernel_mass_in_region(
        rows.lon[src.row], rows.lat[src.row], src.delta, d.parameters.rho, geometry,
        nodes=12, max_edge=sq.FAST.max_edge,
    )  # fmt: skip
    np.testing.assert_allclose(quick, slow, rtol=5e-5, atol=1e-10)


def _sources_like(d: Drawn):  # type: ignore[no-untyped-def]
    rows, _ = d.seen()
    base = recorded_event_etas_i(d.parameters)
    chosen, omega = sq._source_weights(base, rows, d.law, None, None)
    return sq._build_sources(
        base, rows, d.law, d.geometry, omega=omega, rows=np.flatnonzero(chosen),
        mass=np.ones(len(rows)), cut_multiplier=None,
    )  # fmt: skip


def test_the_recording_rule_is_the_simulators() -> None:
    d = marks.small(2)
    assert recorded(d.days, d.bins, 4.5).all(), "what was recorded once is recorded again"
    rng = np.random.default_rng(5)
    days = np.sort(rng.random(600) * 30.0)
    bins = np.minimum(rng.geometric(0.05, 600) - 1, 54)
    setup = SyntheticSetup(
        parameters=d.parameters, law=d.law, curve=_curve(4.5), geometry=d.geometry,
        auxiliary_days=1.0, end_days=30.0,
    )  # fmt: skip
    kept, _, _ = _observe(rng, setup, days, bins)
    assert 100 < kept.sum() < 590
    assert np.array_equal(recorded(days, bins, 4.5), kept)


def test_the_limit_and_the_grid() -> None:
    d = marks.small(3)
    base = recorded_event_etas_i(d.parameters)
    high = sq.highest_multiplier(base, d.law, 0.98, 120.0)
    assert high > 1.0
    assert sq.highest_multiplier(base, d.law, 0.1, 120.0) == 0.0
    combos = sq.combinations()
    assert combos[0].tolist() == [1.0, 0.0]
    assert combos[:5, 0].tolist() == [1.0, 0.9, 1.1, 0.8, 1.25]
    assert len(combos) == 30
    rows, steps = d.seen()
    made = sq.follow(base, rows, d.law, steps, d.geometry, (0.0, d.end)).tracks
    for t in made:
        got = sq.apply(t, sq.Adaptation(F, 1.25, 1.0, high), keep=True)
        assert got.multiplier is not None
        f = np.asarray(F)[t.age[t.target_piece]]
        assert np.all(got.multiplier <= np.maximum(f, high) * (1 + 1e-12))


def test_the_description_adds_up() -> None:
    d = marks.small(4)
    rows, steps = d.seen()
    base = recorded_event_etas_i(d.parameters)
    made = sq.follow(base, rows, d.law, steps, d.geometry, (0.0, d.end)).tracks
    a = sq.Adaptation(F, C, PSI, None)
    told = sq.describe(made, a, d.law)
    assert told["gain"] == pytest.approx(sum(s["gain"] for s in told["by_sequence"]))
    assert told["targets"] == sum(t.targets for t in made)
    assert told["from_times"] + told["from_places"] == pytest.approx(told["gain_a_target"])
    low, high = told["leaving_one_out"]
    assert low <= told["gain_a_target"] <= high
    assert sq.describe([], a, d.law)["gain_a_target"] is None


def test_a_smoothed_background_is_refused() -> None:
    d = marks.small(5)
    rows, steps = d.seen()
    base = replace(recorded_event_etas_i(d.parameters), background=object())  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="background map"):
        sq.follow(base, rows, d.law, steps, d.geometry, (0.0, d.end))
