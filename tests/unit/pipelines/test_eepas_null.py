"""The synthetic worlds and the bookkeeping of the EEPAS null (ADR-0108, proposed)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest

from rupture.models.eepas.rates import M_INPUT, M_TARGET, RADIUS
from rupture.pipelines import eepas_null
from rupture.pipelines.eepas_null import critical_value, exact_interval, make_world, programme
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


def test_the_critical_value_keeps_its_level() -> None:
    values = np.arange(1.0, 201.0)
    assert critical_value(values) == 196.0  # 4 of 200 above; a new draw exceeds it 5 times in 201
    assert critical_value(values[:10]) == math.inf


def test_exact_intervals() -> None:
    assert exact_interval(0, 200)[0] == 0.0
    assert exact_interval(0, 200)[1] == pytest.approx(1.0 - 0.025 ** (1.0 / 200))
    assert exact_interval(200, 200)[1] == 1.0


def test_every_world_is_made_once() -> None:
    batches = programme({"main": 40, "stress": 20, "neighbour": 30})
    assert len(set(batches)) == len(batches) == 6 * 4 + 2 + 4 * 3


def test_a_batch_made_by_other_code_is_refused(tmp_path: Path) -> None:
    settings = {"counts": {"main": 10, "stress": 10, "neighbour": 10}}
    (tmp_path / "P-0-0000.json").write_text(json.dumps({"code": "other", "worlds": []}))
    with pytest.raises(RuntimeError, match="other code"):
        eepas_null.run(tmp_path, 1.0, settings)


def test_a_whole_world_is_scored() -> None:
    settings = {
        "geographies": [[50.0, 1.0]],
        "background_a_year": {"0": {"C": 110.0}},
    }
    record = make_world("E1", 0, 60, settings)
    assert "failed" not in record
    assert set(record["fit"]) == {"SUP", "PPE", "PPE-all", "SMAP", "LETAS", "EEPAS", "EEPAS-S"}
    assert record["fit"]["PPE"] > record["fit"]["SUP"]
    assert record["over_truth"] > -0.05
    json.dumps(record)
