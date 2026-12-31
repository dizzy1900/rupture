"""Bed S and the judge of the spatial calibration. All SYNTHETIC."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pytest

from rupture.pipelines import spatial_bed_s as bed_s
from rupture.pipelines import spatial_calibration as runner
from rupture.pipelines import spatial_sizes as sizes
from rupture.pipelines import spatial_units as units

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture(scope="module")
def engine() -> units.Engine:
    return units.Engine(ROOT)


@pytest.fixture(scope="module")
def nepal(engine: units.Engine) -> bed_s.BedS:
    return engine.bed_s("nepal/quiet")


def _cut(events: sizes.Schedule, day: float) -> sizes.Schedule:
    keep = events.time < day
    return sizes.Schedule(
        events.time[keep],
        events.latitude[keep],
        events.longitude[keep],
        events.magnitude[keep],
        events.parent[keep],
    )


def test_the_fast_forecast_is_close_to_the_exact_one_and_reads_no_later_event(
    nepal: bed_s.BedS,
) -> None:
    events = sizes.schedules(nepal.truth, "aftershock_1h", 1, seed=11)[0]
    exact = sizes.cell_rates(nepal.truth, events, 3)
    fast = nepal.true.window(events, 3)
    assert fast.sum(axis=1) == pytest.approx(np.ones(3))
    assert bed_s.divergence(exact / exact.sum(), fast[0]) < 0.005
    issue = sizes.BURN_IN_DAYS + 3 * sizes.WINDOW_DAYS
    assert np.array_equal(fast, nepal.true.window(_cut(events, issue), 3))


def test_past_events_sit_where_they_were_and_not_anywhere_in_their_cell(
    engine: units.Engine,
) -> None:
    """The defect that failed IMP-GRID on 2026-12-31: medians up to 0.0017 on these Türkiye fits."""
    where = engine.bed_s("turkiye/aftershock_1h")
    events = sizes.schedules(where.truth, "aftershock_1h", 1, seed=13)[0]
    for w in (10, 40):
        exact = sizes.cell_rates(where.truth, events, w)
        assert bed_s.divergence(exact / exact.sum(), where.true.window(events, w)[0]) < 0.0007


def test_every_pair_is_two_probabilities_and_the_ties_tie(nepal: bed_s.BedS) -> None:
    events = sizes.schedules(nepal.truth, "quiet", 1, seed=12)[0]
    rng = np.random.default_rng(0)
    blocks = (nepal.block(rng), nepal.block(rng))
    pairs, solved = nepal.forecasts(events, 7, blocks)
    assert pairs.shape[:2] == (len(bed_s.PAIRS), 2)
    assert pairs.sum(axis=2) == pytest.approx(np.ones(pairs.shape[:2]))
    assert pairs.min() > 0.0
    true = pairs[0, 0]
    for k, ok in enumerate(solved):
        a, b = pairs[len(bed_s.RIVALS) + k]
        if ok:
            assert float(true @ np.clip(np.log(a / b), -2.0, 2.0)) == pytest.approx(0.0, abs=1e-6)


def _counts(engine: units.Engine, chunk: units.Chunk, claims: int) -> dict[str, Any]:
    if chunk.kind == "ceil":
        return {name: [16_000, 15_990] for name in engine.laws}
    if chunk.kind in ("level", "power", "order"):
        one = {
            **{c: [claims, 0] for c in units.CANDIDATES},
            "events_z": 0,
            "clusters_z": 0,
            "window_log_mean": 0.0,
            "window_log_variance": 1.0,
        }
        names = engine.ties if chunk.kind == "level" else engine.laws
        return one if chunk.kind == "order" else dict.fromkeys(names, one)
    if chunk.kind == "grid":
        return {"true": [0.0005], "refit": [0.0005]}
    shape = (50, len(bed_s.PAIRS), 2, 2)
    return {
        "claims": np.zeros(shape, dtype=int).tolist(),
        "lean": np.zeros(shape[:3]).tolist(),
        "dominated": [0] * 50,
        "no_tie": [[0, 0]] * 50,
        "windows_with_targets": [20] * 50,
    }


@pytest.mark.parametrize(("claims", "status"), [(310, "pass"), (311, "fail")])
def test_the_judge_applies_the_frozen_mark(engine: units.Engine, claims: int, status: str) -> None:
    judge = runner.Judge(engine, lambda c: {"data": _counts(engine, c, claims)})
    rows = judge.rows()
    assert rows["LEVEL-I"]["CLUSTER-BET"]["status"] == status
    assert rows["LEVEL-I"]["CLUSTER-BET"]["cells"] == 2 * 4 * 5 * 8 * 2
    assert rows["TRUTH-S"]["WINDOW-BET"]["cells"] == 4 * 9
    assert rows["CEIL-S"]["etas_i_closed_on_every_bed"] == {"W55": False, "W110": False}


def test_an_unfinished_row_is_not_a_pass(engine: units.Engine) -> None:
    def load(chunk: units.Chunk) -> dict[str, Any] | None:
        if chunk.kind == "truth" and chunk.batch == 3:
            return None
        return {"data": _counts(engine, chunk, 0)}

    rows = runner.Judge(engine, load).rows()
    assert rows["TRUTH-S"]["CLUSTER-BET"]["status"] == "not_run"
    assert rows["outcome"]["CLUSTER-BET"] == "not adopted at 55 windows"
