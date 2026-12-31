"""The SYNTHETIC check of ADR-0107: its worlds, what a fit is given, and its judging."""

from __future__ import annotations

import dataclasses
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from rupture.pipelines import etas_positive as check
from rupture.scoring.recorded_event.gradient import to_unconstrained


def test_world_p_has_the_published_exponents() -> None:
    p, law = check.published()
    assert p.alpha == pytest.approx(0.41 * 2.32)
    k = np.arange(law.top_level + 1)
    each = np.exp(check.log_kappa0(p) + p.alpha * (k + 0.5) * law.delta_m)
    assert float(np.sum(law.probabilities() * each)) == pytest.approx(0.95)


@pytest.mark.parametrize("world", ["A", "P"])
def test_nothing_above_the_last_recorded_row_is_missing(world: str) -> None:
    lost = check.missing(check.draw(world, 901))
    assert lost["missed"] > 0
    assert lost["missed_above_the_last"] == lost["missed_equal_to_the_last"] == 0


def test_the_other_worlds_change_only_what_is_recorded() -> None:
    a, whole, local = (check.draw(w, 901) for w in ("A", "A0", "S"))
    assert np.array_equal(a.days, whole.days)
    assert np.array_equal(a.bin_index, local.bin_index)
    assert whole.recorded.all()
    assert a.recorded.sum() < local.recorded.sum() < len(a)
    everywhere = check.seen_locally(a, reach_km=20_000.0)
    assert np.array_equal(everywhere, a.recorded)


@pytest.mark.parametrize("name", ["N", "E1 low", "PW", "P1", "P2", "T"])
def test_a_fit_is_given_nothing_from_the_split_on(name: str) -> None:
    cat = check.draw("A", 902)
    after = cat.days >= check.SPLIT
    changed = dataclasses.replace(
        cat,
        bin_index=np.where(after, 0, cat.bin_index),
        lon=np.where(after, 1.0, cat.lon),
        recorded=cat.recorded | after,
    )

    def bits(c: Any) -> bytes:
        seen = check.Seen(c, (check.START, check.SPLIT), every=name == "T")
        if name.startswith("P") and name != "PW":
            d, flat = seen.design(name), seen.flat().catalogue
            arrays = (d.count, d.edges, d.charged, flat.days, flat.lon)
        else:
            scored = {"N": seen.flat, "PW": seen.above_the_last}.get(
                name, lambda: seen.under(check.CURVE[name])
            )()
            rows = scored.catalogue
            arrays = (rows.days, rows.lon, rows.bin_index, rows.level)
            arrays += (scored.steps.edges, scored.steps.level)
        return b"".join(a.tobytes() for a in arrays)

    assert bits(cat) == bits(changed)


def test_the_two_routes_to_the_next_event_agree() -> None:
    """The engine given a level of one bin above the last row, and the weighted score."""
    cat = check.draw("A", 901)
    seen = check.Seen(cat, (check.START, check.SPLIT))
    rows, flat, design = seen.above_the_last(), seen.flat(), seen.design("P1")
    p = cat.setup.parameters
    table = check.evaluate(
        check.plain_etas(p), rows.catalogue, rows.law, rows.steps, rows.geometry,
        [rows.window], options=check.FAST,
    )  # fmt: skip
    at = check.positive_score(
        to_unconstrained(p), check.base_of("P1"), flat.catalogue, flat.law, flat.geometry, design
    )
    assert at.observed == table.n_targets
    assert at.score == pytest.approx(check.gross(table)["score"], rel=1e-9)


def _units(errors: dict[str, list[float]], scores: dict[str, float]) -> list[dict[str, Any]]:
    many = len(next(iter(errors.values())))
    return [
        {
            "fits": {
                n: {"failure": None, "error": dict.fromkeys(check.JUDGED, e[i])}
                for n, e in errors.items()
            },
            "later": {"curve": {"n": 100} | {n: {"score": s} for n, s in scores.items()}},
        }
        for i in range(many)
    ]


def test_the_verdicts_are_the_plans() -> None:
    small, large = [0.01, -0.02, 0.015, -0.01] * 5, [0.31, 0.28, 0.33, 0.29] * 5
    units = _units({"P1": small, "E1": large}, {"P1": 5.0, "E1": 1.0})
    assert check.sounder(units, "P1", "E1")["verdict"] == "sounder"
    assert check.sounder(units, "E1", "P1")["verdict"] == "less sound"
    assert check.sounder(units, "E1", "E1")["verdict"] == "mixed or open"
    assert check.bias(np.array(small))["verdict"] == "recovered"
    assert check.bias(np.array(large))["verdict"] == "biased"
    assert check.bias(np.array([-0.5, 0.6] * 10))["verdict"] == "open"
    won = check.gain(units, "P1", "E1")
    assert won["nats_per_event"] == pytest.approx(0.04)
    assert (won["verdict"], won["matters"]) == ("better", "yes")


def test_a_failed_fit_is_left_out_and_not_counted_as_right() -> None:
    units = _units({"P1": [0.2, 0.2, 0.2]}, {"P1": 1.0})
    units[0]["fits"]["P1"] = {"failure": "refused: x"}
    e = check.errors(units, "P1", "alpha")
    assert math.isnan(e[0])
    assert check.bias(e)["catalogues"] == 2


def test_the_queue_is_the_declared_one() -> None:
    q = check.queue()
    assert len(q) == 4 * 40 + 24
    assert q[:3] == [("A", 0), ("P", 0), ("A", 1)]
    assert q[80:82] == [("A0", 0), ("P0", 0)]
    assert q[-1] == ("S", 23)


def test_the_run_stops_at_its_ceiling_and_refuses_other_code(tmp_path: Path) -> None:
    path = tmp_path / "A-000.json"
    spent = check.CEILING_HOURS * 3600.0
    path.write_text(json.dumps({"code": check.code(), "processor_seconds": spent}))
    assert check.run([("A", 0), ("A", 1)], tmp_path) == 3
    path.write_text(json.dumps({"code": "other", "processor_seconds": 1.0}))
    with pytest.raises(RuntimeError, match="other code"):
        check.run([("A", 0)], tmp_path)
