"""The synthetic worlds and the bookkeeping of the EEPAS null (ADR-0108, proposed)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest

from rupture.models.eepas.rates import M_INPUT, M_TARGET, RADIUS
from rupture.pipelines import eepas_null
from rupture.pipelines.eepas_null import make_world, programme
from rupture.pipelines.eepas_null_judge import (
    critical_value,
    exact_interval,
    load,
    power_of,
    verdict_false_gain,
)
from rupture.pipelines.eepas_worlds import (
    BETA,
    END,
    FIT_FROM,
    LAWS,
    TAILS,
    YEAR,
    Geography,
    displace,
    draw_eepas,
    offspring,
    simulate,
    uniform_points,
)

GEOGRAPHY = Geography(50.0, 1.0)


def test_displaced_points_are_where_they_were_sent() -> None:
    rng = np.random.default_rng(1)
    origin, r2 = uniform_points(rng, 500), rng.uniform(0.0, 4.0 * RADIUS**2, 500)
    gap = displace(rng, origin, r2) - origin
    np.testing.assert_allclose(RADIUS**2 * (gap**2).sum(axis=1), r2, rtol=1e-9)


@pytest.mark.parametrize("name", ["A", "B", "D"])
def test_the_branching_ratio_is_the_declared_one(name: str) -> None:
    law = LAWS[name]
    factor = TAILS[0].productivity_factor(law.alpha, beta=BETA, m_lower=law.m0)
    declared = {"A": 0.559, "B": 0.73, "D": 0.80}[name]
    assert law.productivity * factor == pytest.approx(declared)


def test_children_come_after_their_parent_and_inside_the_cuts() -> None:
    law, rng = LAWS["C"], np.random.default_rng(2)
    parents = (np.zeros(200), np.full(200, 8.0), uniform_points(rng, 200))
    i, t, xyz = offspring(rng, law, parents, 1e5)
    gap = RADIUS * np.linalg.norm(xyz - parents[2][i], axis=1)
    assert t.size > 300
    assert 0.0 <= t.min() <= t.max() <= 3650.0
    assert gap.max() <= 400.0


def test_a_world_is_repeatable_and_holds_only_what_a_catalogue_would() -> None:
    one, two = (
        simulate(np.random.default_rng(3), LAWS["B"], GEOGRAPHY, 60.0).catalog for _ in range(2)
    )
    np.testing.assert_array_equal(one.t, two.t)
    np.testing.assert_array_equal(one.xyz, two.xyz)
    assert one.m.min() >= M_INPUT
    assert 0.0 <= one.t.min() <= one.t.max() < END * YEAR


def test_an_eepas_world_changes_only_large_events_after_the_fit_starts() -> None:
    history = simulate(np.random.default_rng(4), LAWS["C"], GEOGRAPHY, 120.0).catalog
    draw = draw_eepas(np.random.default_rng(5), history, 0.26)
    begin = FIT_FROM * YEAR
    fixed = (history.t < begin) | (history.m < M_TARGET)
    kept = (draw.catalog.t < begin) | (draw.catalog.m < M_TARGET)
    np.testing.assert_array_equal(history.t[fixed], draw.catalog.t[kept])
    assert np.count_nonzero(~kept) == draw.drawn
    assert abs(draw.drawn - draw.expected) < 5.0 * math.sqrt(draw.expected)


def test_a_hybrid_world_keeps_the_declared_share_of_the_large_events() -> None:
    history = simulate(np.random.default_rng(4), LAWS["C"], GEOGRAPHY, 400.0).catalog
    draw = draw_eepas(np.random.default_rng(5), history, 0.63, hybrid=True)
    late = history.window(FIT_FROM * YEAR, END * YEAR, M_TARGET)
    kept = np.isin(late.t, draw.catalog.t).mean()
    assert abs(kept - 0.63) < 4.0 * math.sqrt(0.63 * 0.37 / late.t.size)


def test_only_the_smaller_events_are_thinned() -> None:
    whole, thin = (
        simulate(np.random.default_rng(7), LAWS["P"], GEOGRAPHY, 200.0, keep).catalog
        for keep in (1.0, 0.5)
    )
    assert np.count_nonzero(whole.m >= M_TARGET) == np.count_nonzero(thin.m >= M_TARGET)
    assert thin.t.size == pytest.approx(0.5 * whole.t.size, rel=0.05)


def test_the_critical_value_keeps_its_level() -> None:
    values = np.arange(1.0, 201.0)
    assert critical_value(values) == 196.0  # 4 of 200 above; a new draw exceeds it 5 times in 201
    assert critical_value(values[:10]) == math.inf


def test_exact_intervals() -> None:
    assert exact_interval(0, 200)[0] == 0.0
    assert exact_interval(0, 200)[1] == pytest.approx(1.0 - 0.025 ** (1.0 / 200))
    assert exact_interval(200, 200)[1] == 1.0


def test_every_world_is_made_once() -> None:
    batches = programme({"0": {"P": 40, "D": 25}, "1": {"P": 10}})
    assert len({b[:3] for b in batches}) == len(batches) == 4 + 3 + 1
    assert sum(b[3] for b in batches) == 75


def test_other_code_is_refused_and_an_unfinished_programme_is_not_judged(tmp_path: Path) -> None:
    settings = {"counts": {"0": {"P": 20}}}
    batch = {"stamp": {"code": "other"}, "worlds": [{}] * 10}
    (tmp_path / "P-0-0000.json").write_text(json.dumps(batch))
    with pytest.raises(RuntimeError, match="other code"):
        eepas_null.run(tmp_path, 1.0, settings)
    with pytest.raises(FileNotFoundError, match="not finished"):
        load(tmp_path, settings)
    batch["stamp"] = {"code": "a third"}
    (tmp_path / "P-0-0010.json").write_text(json.dumps(batch))
    with pytest.raises(ValueError, match="one code"):
        load(tmp_path, settings)


def _cell(
    low: float, high: float, weighted: float, spread: tuple[float, float]
) -> dict[str, float]:
    keys = ("both_low", "both_high", "weighted_low", "p2.5", "p97.5")
    return dict(zip(keys, (low, high, weighted, *spread), strict=True))


def test_the_rule_for_the_false_gain() -> None:
    inside, above = (0.2, 0.9), (0.7, 1.9)
    assert verdict_false_gain([]).startswith("undecided")
    assert verdict_false_gain([_cell(0.1, 0.3, 0.05, inside)]) == "ordinary worlds can produce it"
    assert verdict_false_gain([_cell(0.1, 0.3, 0.01, inside)]) == "undecided"
    assert "more than was published" in verdict_false_gain([_cell(0.6, 0.9, 0.5, above)])
    assert verdict_false_gain([_cell(0.0, 0.03, 0.0, inside)]) == "they do not explain it"
    mixed = [_cell(0.6, 0.9, 0.5, above), _cell(0.1, 0.3, 0.05, inside)]
    assert verdict_false_gain(mixed) == "ordinary worlds can produce it"


def test_power_uses_the_hardest_null_and_counts_short_worlds_as_misses() -> None:
    rng = np.random.default_rng(6)
    easy, hard = rng.normal(0.0, 1.0, 200), rng.normal(1.0, 1.0, 200)
    truth = np.append(rng.normal(9.0, 1.0, 150), np.full(50, -math.inf))
    row = power_of([easy, hard], truth, rng)
    assert row["critical"] == critical_value(hard)
    assert row["power"] == pytest.approx(0.75, abs=0.01)
    assert row["low"] < 0.75 < row["high"]


@pytest.mark.parametrize("name", ["E1", "H1", "C"])
def test_a_whole_world_is_scored(name: str) -> None:
    settings = {
        "geographies": [[50.0, 1.0]],
        "background_a_year": {"C": 110.0},
        "keep_small": {"C": 0.6},
    }
    record = make_world(name, 0, 60, settings)
    assert "failed" not in record
    both = {"SUP", "PPE", "PPE-all", "SMAP", "LETAS", "LETAS-M", "EEPAS", "EEPAS-S"}
    assert set(record["fit"]) == both
    assert record["fit"]["PPE"] > record["fit"]["SUP"]
    assert record["fit"]["LETAS-M"] >= max(record["fit"][k] for k in ("PPE", "LETAS")) - 1e-3
    if name == "E1":
        assert record["over_truth"] > -0.05
    json.dumps(record)
