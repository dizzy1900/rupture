"""The fitted S2(a) run (ADR-0103): its hard cut, its levels and its verdicts. SYNTHETIC only."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from rupture.pipelines import fitted_recovery as fr
from rupture.pipelines import fitted_recovery_followup as followup
from rupture.pipelines.recorded_event_fit import mean_productivity
from rupture.scoring.recorded_event.gradient import log_kappa0, model_at
from rupture.scoring.recorded_event.model import all_source_intensity, plain_etas

INDEX = 901


@pytest.mark.parametrize("world", ["A", "P"])
def test_the_levels_are_the_generators(world: str) -> None:
    cat = fr.draw(world, INDEX)
    every = fr.under(cat, fr.RIGHT, before=fr.END, every=True)
    assert np.array_equal(every.catalogue.level, cat.level)
    seen = fr.under(cat, fr.RIGHT, before=fr.END)
    assert np.array_equal(seen.catalogue.level, cat.as_recorded().level)
    assert np.array_equal(seen.steps.edges, cat.steps().edges)


@pytest.mark.parametrize("way", ["deleted", "altered", "added"])
def test_a_fit_is_given_nothing_from_the_split_on(way: str) -> None:
    cat = fr.draw("A", INDEX)
    known, other = (fr.training(c, fr.RIGHT) for c in (cat, fr._changed(cat, way)))
    assert known.catalogue.days.max() < fr.SPLIT
    assert known.steps.window[1] == fr.SPLIT == known.window[1]
    assert known.targets > 0
    for name in ("days", "lon", "lat", "bin_index", "level"):
        same = getattr(known.catalogue, name).tobytes() == getattr(other.catalogue, name).tobytes()
        assert same, name
    assert known.steps.edges.tobytes() == other.steps.edges.tobytes()
    assert known.steps.level.tobytes() == other.steps.level.tobytes()


@pytest.mark.parametrize("offset", [*fr.WRONG.values(), fr.RIGHT])
def test_the_true_model_is_scored_on_the_same_events(offset: float) -> None:
    cat = fr.draw("A", INDEX)
    p = cat.setup.parameters
    e0 = fr.later(plain_etas(p), fr.under(cat, offset, before=fr.END))
    whole = fr.under(cat, min(offset, fr.RIGHT), before=fr.END, every=True)
    truth = fr.later(all_source_intensity(p), whole)
    assert truth["n"] == e0["n"] > 0
    if offset > fr.RIGHT:  # a curve that is too low throws no recorded row away
        assert e0["n"] == int(np.sum(cat.recorded & (cat.days >= fr.SPLIT)))


def test_world_p_has_the_published_exponents() -> None:
    p, law = fr.published()
    assert p.alpha / 2.32 == pytest.approx(0.41)
    assert np.exp(log_kappa0(p)) * mean_productivity(p.alpha, law) == pytest.approx(0.95)
    assert p.mu * fr.setup_of("P").geometry.area_km2() * 1200.0 == pytest.approx(200.0)


@pytest.mark.parametrize(
    ("interval", "shares", "expected"),
    [
        ((0.01, 0.05), [(0.6, 0.8), (0.7, 0.9)], ("met", "E1 better", "open")),
        ((-0.01, 0.01), [(0.1, 0.4), (0.2, 0.45)], ("clearly not met", "not resolved", "no")),
        ((-0.01, 0.01), [(0.1, 0.4), (0.2, 0.55)], ("open", "not resolved", "no")),
        ((-0.06, -0.03), [(-0.5, -0.2)], ("clearly not met", "E0 better", "yes")),
    ],
)
def test_the_verdicts_are_the_plans(
    interval: tuple[float, float], shares: list[tuple[float, float]], expected: tuple[str, ...]
) -> None:
    found = fr.verdicts(
        {"interval_95": interval}, [{"value": v, "interval_95": (-1.0, hi)} for v, hi in shares]
    )
    assert (found["G"], found["S"], found["M"]) == expected


def _row(n: int, **score: float) -> dict[str, Any]:
    return {k: {"n": n, "score": v, "score_raised": 0.0, "expected": n} for k, v in score.items()}


def test_gains_and_shares_are_ratios_of_sums() -> None:
    rows = [_row(100, E0=0.0, E1=2.0, T=10.0), _row(300, E0=5.0, E1=3.0, T=45.0)]
    assert fr.gain(rows, "E1", "E0")["value"] == 0.0
    assert fr.gain(rows, "T", "E0")["value"] == pytest.approx(50.0 / 400.0)
    assert fr.share(rows, "E1", "T")["one_left_out"] == [pytest.approx(-0.05), pytest.approx(0.2)]
    with pytest.raises(ValueError, match="same targets"):
        fr.gain([rows[0] | {"E1": rows[1]["E1"]}], "E1", "E0")


def test_the_run_stops_at_its_ceiling_and_refuses_other_code(tmp_path: Path) -> None:
    unit = {"label": "SYNTHETIC", "code": "other", "processor_seconds": 5 * 3600.0}
    (tmp_path / "truth-C-900.json").write_text(json.dumps(unit))
    with pytest.raises(RuntimeError, match="other code"):
        fr.run(["truth-C-900"], tmp_path)
    assert fr.run(["truth-C-901"], tmp_path) == 3
    assert not (tmp_path / "truth-C-901.json").exists()


def test_the_queue_is_the_declared_one() -> None:
    names = fr.queue()
    assert len(names) == len(set(names))
    assert not any(int(n.rsplit("-", 1)[1]) >= 900 for n in names)
    first = [n for n in names if n.startswith("fitted")][:4]
    assert first == ["fitted-A-000", "fitted-P-000", "fitted-A-001", "fitted-P-001"]


def test_the_evidence_follows_from_its_own_units() -> None:
    path = Path(__file__).parents[3] / "docs" / "evidence" / "fitted_recovery.json"
    held = json.loads(path.read_text(encoding="utf-8"))
    for world, value in (("A", -0.0045), ("P", -0.0097)):
        units = [held["units"][f"fitted-{world}-{i:03d}"] for i in range(fr.CATALOGUES)]
        found, said = fr.comparison(units), held["answers"][f"{world} right"]
        assert found["E1 less E0"]["value"] == pytest.approx(value, abs=5e-5)
        assert found["verdicts"] == said["verdicts"]
        assert found["share R"]["value"] == pytest.approx(said["share R"]["value"], rel=1e-9)
    # A stored fit still gives its stored score.
    unit = held["units"]["fitted-P-001"]
    seen = fr.under(fr.draw("P", 1), fr.RIGHT, before=fr.END)
    again = fr.later(model_at(fr.base_of("E1"), unit["fits"]["E1"]["x"]), seen)
    assert again["score"] == pytest.approx(unit["later"]["E1"]["score"], abs=1e-6)


def test_a_fit_as_if_complete_has_every_row_and_no_curve() -> None:
    known = fr.training(fr.draw("A", INDEX), fr.WRONG["high"])
    whole = followup.as_if_complete(known)
    days = known.catalogue.days
    assert whole.targets == int(np.sum(days >= fr.START)) > known.targets
    assert not whole.steps.level.any()
    assert whole.steps.window == known.steps.window
    assert whole.catalogue.days.max() < fr.SPLIT


def test_the_follow_up_follows_from_its_own_units() -> None:
    folder = Path(__file__).parents[3] / "docs" / "evidence"
    held = json.loads((folder / "fitted_recovery_e0c.json").read_text(encoding="utf-8"))
    first = json.loads((folder / "fitted_recovery.json").read_text(encoding="utf-8"))["units"]
    for world, value in (("A", 0.0170), ("P", 0.0223)):
        names = [f"{world}-{i:03d}" for i in range(followup.CATALOGUES)]
        found = followup.judge(
            [held["units"][n] for n in names], [first[f"fitted-{n}"] for n in names]
        )
        assert found["E1 less E0c"]["value"] == pytest.approx(value, abs=5e-5)
        assert found["verdicts"] == {"G": "clearly not met", "S": "E1 better", "M": "open"}
