"""The SYNTHETIC check of ADR-0107: its worlds, what a fit is given, and its judging."""

from __future__ import annotations

import dataclasses
import itertools
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from scipy.integrate import quad

from rupture.pipelines import etas_positive as check
from rupture.pipelines import etas_positive_followup as followup
from rupture.pipelines import recorded_event_fit
from rupture.scoring.recorded_event.gradient import model_at, to_unconstrained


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


@pytest.mark.parametrize("name", [*check.MAIN, *check.DESCRIBED])
def test_a_fit_gives_the_same_bits_whatever_comes_after_the_split(
    name: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(check, "MAX_EVALUATIONS", 3)
    monkeypatch.setattr(recorded_event_fit, "MAX_EVALUATIONS", 3)
    cat = check.draw("A", 902)
    after = cat.days >= check.SPLIT
    changed = dataclasses.replace(
        cat,
        bin_index=np.where(after, 30, cat.bin_index),
        lon=np.where(after, 1.0, cat.lon),
        recorded=cat.recorded | after,
    )
    a, b = (check.fit(name, c) for c in (cat, changed))
    assert a["x"] == b["x"]
    assert a["score"] == b["score"]
    assert a["x"] != a["start"]
    moved = dataclasses.replace(cat, lon=np.where(after, cat.lon, 2.0))
    assert check.fit(name, moved)["score"] != a["score"]


def test_each_fit_climbs_its_own_score() -> None:
    """The height a fit starts from, for each name, against the score declared for it."""
    cat = check.draw("A", 901)
    x = to_unconstrained(cat.setup.parameters)
    at = check.Seen(cat, (check.START, check.SPLIT))
    whole = check.Seen(cat, (check.START, check.SPLIT), every=True)
    assert (check.LOW, check.RIGHT, check.HIGH) == (2.3, 2.0, 1.7)
    want = {
        "P1": (at.flat(), at.design("P1")),
        "P2": (at.flat(), at.design("P2")),
        "P1w": (at.under(2.0), at.design("P1")),
        "P1w low": (at.under(2.3), at.design("P1")),
        "P1 true": (whole.flat(), at.design("P1")),
    }
    began: list[float] = []

    def spy(model: Any, x0: Any, rows: Any, design: Any) -> dict[str, Any]:
        began.append(check.score_positive(x0, model, rows, design).score)
        return {}

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(check, "climb_positive", spy)
        for name in want:
            check.fit(name, cat, after=x)
    heights = []
    for name, (rows, design) in want.items():
        heights.append(check.score_positive(x, check.base_of(name), rows, design).score)
    assert began == heights
    assert len(set(heights)) == len(heights)


def test_each_ordinary_fit_climbs_its_own_score(monkeypatch: pytest.MonkeyPatch) -> None:
    cat = check.draw("A", 901)
    x = to_unconstrained(cat.setup.parameters)
    at = check.Seen(cat, (check.START, check.SPLIT))
    plain, weighted = check.plain_etas, check.recorded_event_etas_i
    want = {
        "N": (at.flat(), plain),
        "E0": (at.under(2.0), plain),
        "E1": (at.under(2.0), weighted),
        "E1 low": (at.under(2.3), weighted),
        "E1 high": (at.under(1.7), weighted),
        "PW": (at.above_the_last(), weighted),
    }

    def height(model: Any, rows: Any) -> tuple[int, float]:
        given = (rows.catalogue, rows.law, rows.steps, rows.geometry, [rows.window])
        table = check.evaluate(model, *given, options=check.FAST)
        return rows.targets, check.gross(table)["score"]

    began: list[tuple[int, float]] = []

    def spy(model: Any, x0: Any, rows: Any, free: Any) -> dict[str, Any]:
        assert list(free) == list(range(check.ETA))
        began.append(height(model_at(model, x0), rows))
        return {}

    monkeypatch.setattr(check, "climb", spy)
    for name in want:
        check.fit(name, cat, after=x)
    p = cat.setup.parameters
    assert began == [height(made(p), rows) for rows, made in want.values()]
    assert len(set(began)) == len(began)


def test_a_unit_begins_each_fit_where_declared_and_signs_its_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    truth = to_unconstrained(check.setup_of("A").parameters)
    asked: list[tuple[str, str, Any]] = []

    def one(name: str, cat: Any, start: str = "g", after: Any = None) -> dict[str, Any]:
        asked.append((name, start, after))
        higher = truth.copy()
        higher[0] += 0.2 if name == "E1" else 0.1  # ln mu
        return {"failure": None, "x": higher.tolist()}

    monkeypatch.setattr(check, "fit", one)
    monkeypatch.setattr(check, "later", lambda *_: {})
    found = check.unit("A", 0)
    assert found["fits"]["E1"]["error"]["ln_mu"] == pytest.approx(0.2)
    assert found["fits"]["P1"]["error"]["ln_mu"] == pytest.approx(0.1)
    first, second = asked[: len(check.names_for("A", 0))], asked[len(check.names_for("A", 0)) :]
    from_e1 = {n for n, _, after in first if after == found["fits"]["E1"]["x"]}
    assert from_e1 == {"E1 low", "E1 high", "P1w", "P1w low"}
    assert all(start == "g" for _, start, _ in first)
    assert second == [(n, "p", None) for n in ("N", "E0", "E1", "P1", "P2")]


def test_the_later_span_has_its_declared_targets_and_truth() -> None:
    cat, whole = check.draw("A", 901), check.draw("A0", 901)
    seen = check.Seen(cat, (check.SPLIT, check.END))
    found = check.later("A", {}, cat)
    assert found["curve"]["n"] == seen.under(2.0).targets
    assert found["positive"]["n"] == seen.above_the_last().targets < found["curve"]["n"]
    assert check.later("A0", {}, whole)["curve"]["n"] == int(np.sum(whole.days >= check.SPLIT))
    every = check.Seen(cat, (check.SPLIT, check.END), every=True).under(2.0)
    table = check.evaluate(
        check.all_source_intensity(cat.setup.parameters),
        every.catalogue, every.law, every.steps, every.geometry, [every.window],
        options=check.FAST,
    )  # fmt: skip
    assert found["curve"]["truth"] == check.gross(table)


def test_the_follow_up_gives_each_wrong_curve_its_own_fit(tmp_path: Path) -> None:
    cat = check.draw("A", 901)
    low = to_unconstrained(cat.setup.parameters)
    high = low + np.array([0.3, *[0.0] * (low.size - 1)])
    made = {c: {"fits": {"E0": {"x": x.tolist()}}} for c, x in (("low", low), ("high", high))}
    (tmp_path / "wrong-A-901.json").write_text(json.dumps(made))
    unit: dict[str, Any] = {"fits": {}, "later": {"curve": {}}}
    found = followup.with_wrong_curves(unit, "A", 901, tmp_path)
    assert found["fits"]["E0 low"]["error"]["ln_mu"] == pytest.approx(0.0, abs=1e-12)
    assert found["fits"]["E0 high"]["error"]["ln_mu"] == pytest.approx(0.3)
    as_e0 = {n: {"failure": None, "x": x.tolist()} for n, x in (("N", low), ("E0", high))}
    want = check.later("A", as_e0, cat)["curve"]
    assert found["later"]["curve"]["E0 low"]["score"] == pytest.approx(want["N"]["score"])
    assert found["later"]["curve"]["E0 high"]["score"] == pytest.approx(want["E0"]["score"])


@pytest.mark.parametrize("name", ["P1", "E1 low", "E1 high", "P1w low", "PW"])
def test_the_later_span_is_scored_as_a_direct_sum(name: str) -> None:
    """The rates at the targets, summed pair by pair with this test's own weights and kernel."""
    cat = check.draw("P", 903)
    p, law = cat.setup.parameters, cat.setup.law
    one = {"failure": None, "x": to_unconstrained(p).tolist()}
    here = check.later("P", {name: one}, cat)["curve"]

    r = cat.recorded
    days, bins = cat.days[r], cat.bin_index[r]
    lon, lat = np.radians(cat.lon[r]), np.radians(cat.lat[r])

    def level(offset: float) -> np.ndarray:
        out = np.zeros(days.size, dtype=int)
        for i in range(1, days.size):
            age = days[i] - days[:i]
            curve = np.minimum(bins[:i] * 0.1, bins[:i] * 0.1 - offset - 0.75 * np.log10(age))
            out[i] = max(0, math.ceil(curve.max() / 0.1 - 1e-9))
        return out

    last = np.concatenate(([-1], bins[:-1]))
    levels = {"P1": 0 * bins, "PW": last + 1, "E1 low": level(2.3), "P1w low": level(2.3)}
    lowest = levels[name] if name in levels else level(1.7)
    share = law.probabilities() * np.exp(p.alpha * 0.1 * np.arange(law.top_level + 1))
    weight = np.array(
        [
            share.sum() / share[v:].sum() if k >= v else 0.0
            for k, v in zip(bins, lowest, strict=True)
        ]
    )
    targets = np.flatnonzero((bins >= level(2.0)) & (days >= check.SPLIT))
    height = (bins + 0.5) * 0.1
    total = 0.0
    for i in targets:
        age = days[i] - days[:i]
        half = np.sin((lat[i] - lat[:i]) / 2) ** 2
        half += np.cos(lat[i]) * np.cos(lat[:i]) * np.sin((lon[i] - lon[:i]) / 2) ** 2
        away = 2.0 * float(cat.setup.geometry.earth_radius_km or 0.0) * np.arcsin(np.sqrt(half))
        rate = weight[:i] * p.k0 * np.exp(p.a * height[:i] - age / p.tau)
        rate *= (age + p.c) ** (-1.0 - p.omega)
        rate *= (away**2 + p.d * np.exp(p.gamma * height[:i])) ** (-1.0 - p.rho)
        total += math.log(p.mu + rate.sum())
    assert here["n"] == targets.size
    assert here[name]["score"] + here[name]["expected"] == pytest.approx(total, rel=1e-8)


def test_the_numbers_read_off_a_fit() -> None:
    cat = check.draw("B", 901)
    p, law = cat.setup.parameters, cat.setup.law
    got = check.readable(to_unconstrained(p), law)

    def h(u: float) -> float:
        return math.exp(-u / p.tau) * (u + p.c) ** (-1.0 - p.omega)

    cuts = [0.0, 0.01, 1.0, 10.0, 100.0]
    time = sum(quad(h, a, b)[0] for a, b in itertools.pairwise(cuts))
    k = (np.arange(law.top_level + 1) + 0.5) * law.delta_m
    space = math.pi / p.rho * p.d**-p.rho * np.exp((p.a - p.rho * p.gamma) * k)
    n = p.k0 * time * float(np.sum(law.probabilities() * space))
    assert got["ln_n100"] == pytest.approx(math.log(n), rel=1e-6)
    assert got["alpha"] == pytest.approx(0.9 * math.log(10.0))
    a = check.setup_of("A")
    first, second = (
        math.exp(check.log_kappa0(q)) * check.mean_productivity(q.alpha, law)
        for q in (a.parameters, p)
    )
    assert first == pytest.approx(second)


def test_at_the_truth_every_event_is_a_source() -> None:
    cat = check.draw("A", 901)
    whole = check.at_the_truth(cat)["P1"]
    fewer = check.at_the_truth(
        dataclasses.replace(
            cat,
            **{
                k: getattr(cat, k)[cat.recorded]
                for k in ("days", "lon", "lat", "bin_index", "recorded", "level", "raw_curve")
            },
        )
    )["P1"]
    assert whole["observed"] == fewer["observed"]
    assert whole["expected"] > fewer["expected"]
    assert whole["effective_targets"] == pytest.approx(whole["observed"])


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


def test_the_queue_is_the_declared_one() -> None:
    q = check.queue()
    assert len(q) == 3 * 30 + 2 * 12 + 16
    assert q[:7] == [("A", 0), ("P", 0), ("B", 0), ("A0", 0), ("B0", 0), ("S", 0), ("A", 1)]
    assert q[-1] == ("B", 29)
    assert check.names_for("A", 12) == check.MAIN
    assert check.names_for("A", 11) == check.MAIN + check.DESCRIBED
    assert check.names_for("A0", 0) == ("N", "P1", "P2")


def test_the_run_stops_at_its_ceiling_and_refuses_other_code(tmp_path: Path) -> None:
    path = tmp_path / "A-000.json"
    spent = check.CEILING_HOURS * 3600.0
    path.write_text(json.dumps({"code": check.code(), "processor_seconds": spent}))
    assert check.run([("A", 0), ("A", 1)], tmp_path) == 3
    path.write_text(json.dumps({"code": "other", "processor_seconds": 1.0}))
    with pytest.raises(RuntimeError, match="other code"):
        check.run([("A", 0)], tmp_path)
