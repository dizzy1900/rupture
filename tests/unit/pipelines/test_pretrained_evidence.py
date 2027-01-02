"""The page of ADR-0113 says what its evidence says, recounted from the scores. SYNTHETIC."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from scipy import stats

from rupture.pipelines import pretrained_network

ROOT = Path(__file__).resolve().parents[3]
PAGE = (ROOT / "docs/PRETRAINED_NETWORK.md").read_text(encoding="utf-8").replace("\u2212", "-")
FOLDER = ROOT / "experiments/_pretrained-network"
SIZES = (125, 250, 500, 1000, 2000, 8000)
TOLD = ("etas-prior", "form-prior", "adaptive-prior", "reacting-prior")


@pytest.fixture(scope="module")
def evidence() -> dict[str, Any]:
    text = (ROOT / "docs/evidence/pretrained_network.json").read_text(encoding="utf-8")
    made: dict[str, Any] = json.loads(text)
    return made


def _gain(evidence: dict[str, Any], cell: str, model: str, less: str) -> np.ndarray:
    held = evidence["scores"][cell]
    return np.asarray(np.array(held[model]).mean(axis=1) - np.array(held[less]).mean(axis=1))


def _rows(heading: str) -> list[list[str]]:
    part = PAGE.split(heading)[1].split("\n### ")[0].split("\n## ")[0]
    return [[c.strip(" *`") for c in line.split("|")[1:-1]]
            for line in part.splitlines() if line.startswith("| *")]  # fmt: skip


def _clear(x: np.ndarray) -> bool:
    return bool(stats.ttest_1samp(x, 0.0, alternative="greater").pvalue < 1e-3)


def test_the_main_table(evidence: dict[str, Any]) -> None:
    rows = _rows("### The network trained beforehand, size by size")
    assert len(rows) == 36
    for world, size, *shown, found, more in rows:
        cell = f"{world}-{size.replace(',', '')}"
        for text, less in zip(
            shown, ("etas", "etas-best", "etas-prior", "reacting-prior"), strict=True
        ):
            x = _gain(evidence, cell, "pretrained", less)
            assert x.size == (50 if cell.endswith("-8000") else 100)
            mean, error = (float(v) for v in text.split(" ± "))
            assert mean == pytest.approx(x.mean(), abs=6e-5), cell
            assert error == pytest.approx(stats.sem(x), abs=6e-5), cell
        said = evidence["cells"][cell]["pretrained"]
        assert more == said["more_than_told"]
        assert found == {
            "found": "found", "learned the gap": "yes, the gap", "unclear": "unclear",
        }.get(said["verdict"], "no")  # fmt: skip
        if found in {"found", "yes, the gap"}:
            assert all(
                _clear(_gain(evidence, cell, "pretrained", k)) for k in ("etas", "etas-best")
            )
        if more == "yes":
            assert all(_clear(_gain(evidence, cell, "pretrained", k)) for k in TOLD)
        if world in {"nothing", "far"}:
            assert found == "no"


def test_the_shares_and_the_losses(evidence: dict[str, Any]) -> None:
    for world, model, *shares in _rows("### How much of what was there"):
        for text, n in zip(shares, SIZES, strict=True):
            if text == "–":  # noqa: RUF001 - the page's own dash
                assert model not in evidence["scores"][f"{world}-{n}"]
                continue
            cell, top = f"{world}-{n}", "filter" if world == "hidden" else "truth"
            room = _gain(evidence, cell, top, "etas-best").mean()
            share = 100 * _gain(evidence, cell, model, "etas-best").mean() / room
            assert int(text.split()[0]) == pytest.approx(share, abs=0.51)
    for world, model, *losses in _rows("### Losses where there is nothing to find"):
        for text, n in zip(losses, SIZES, strict=True):
            if text == "–":  # noqa: RUF001 - the page's own dash
                continue
            x = _gain(evidence, f"{world}-{n}", model, "etas")
            assert float(text.rstrip("*")) == pytest.approx(x.mean(), abs=6e-5)


def test_from_how_many_events_each_model_finds_it(evidence: dict[str, Any]) -> None:
    found = evidence["answers"]["1 above fitted and best ETAS at"]
    first = {k: v[0] if v else None for k, v in found.items()}
    assert first["pretrained in hidden"] == first["pretrained in clock"] == 125
    assert (first["reacting-prior in hidden"], first["adaptive in hidden"]) == (500, 2000)
    assert (first["reacting-prior in clock"], first["learned in clock"]) == (125, 250)
    assert first["single in hidden"] is first["learned in hidden"] is None
    events = evidence["answers"]["2 fewer events"]
    assert events["pretrained in hidden"]["says"] == "yes, more than being told"
    assert events["pretrained in hidden"]["more_than_told_at"] == [125, 500, 1000]
    says = "yes, and a plain model told the same does it too"
    assert (events["pretrained in clock"]["says"], events["pretrained in clock"]["earlier_at"]) == (
        says, [125],
    )  # fmt: skip


def test_the_first_page(evidence: dict[str, Any]) -> None:
    lead = [_gain(evidence, f"hidden-{n}", "pretrained", "reacting-prior").mean() for n in SIZES]
    assert (round(min(lead), 3), round(max(lead), 3)) == (0.005, 0.006)
    far = [_gain(evidence, f"far-{n}", "pretrained", "etas").mean() for n in SIZES[2:]]
    assert (round(max(far), 3), round(min(far), 3)) == (-0.004, -0.006)
    behind = [_gain(evidence, f"blind-{n}", "pretrained", "learned") for n in SIZES[1:5]]
    assert (round(behind[0].mean(), 3), round(behind[3].mean(), 3)) == (-0.018, -0.040)
    assert all(_clear(-x) for x in behind)
    told = _gain(evidence, "nothing-125", "etas-prior", "etas").mean()
    read = _gain(evidence, "nothing-125", "pretrained", "etas").mean()
    assert (round(told, 3), round(read, 3)) == (0.035, 0.031)
    x = _gain(evidence, "hidden-1000", "pretrained", "reacting-prior")
    assert round(500 * (3.93 * x.std(ddof=1) / x.mean()) ** 2, -3) == 10_000


def test_the_fifth_plain_model(evidence: dict[str, Any]) -> None:
    text = (ROOT / "docs/evidence/pretrained_fifth_model.json").read_text(encoding="utf-8")
    fifth = json.loads(text)
    assert fifth["data"] == "SYNTHETIC"
    assert fifth["when"].startswith("after the result")
    rows = _rows("### The fifth plain model")
    assert len(rows) == len(fifth["cells"]) == 10
    for world, size, count, *shown in rows:
        cell = f"{world}-{size.replace(',', '')}"
        mine = np.array(fifth["cells"][cell]["scores"])
        assert mine.size == int(count)
        for text, less in zip(shown, ("pretrained", "reacting-prior", "etas-best"), strict=True):
            x = mine - np.array(evidence["scores"][cell][less])[: mine.size].mean(axis=1)
            mean, error = (float(v) for v in text.split(" ± "))
            assert mean == pytest.approx(x.mean(), abs=7e-5), cell
            assert error == pytest.approx(stats.sem(x), abs=7e-5), cell
            if cell == "hidden-125" and less == "etas-best":
                assert _clear(x)  # so a plain model told the same finds it there too
            if cell == "hidden-1000" and less == "pretrained":
                assert _clear(x)


def test_the_held_still_shares_and_the_middle_law(evidence: dict[str, Any]) -> None:
    def share(world: str, n: int, model: str, top: str) -> int:
        room = _gain(evidence, f"{world}-{n}", top, "etas-best").mean()
        return round(100 * _gain(evidence, f"{world}-{n}", model, "etas-best").mean() / room)

    still = [share("hidden", n, "pretrained-still", "filter") for n in SIZES[:2]]
    assert still + [share("clock", n, "pretrained-still", "truth") for n in SIZES[:2]] == [
        27, 31, 32, 49,
    ]  # fmt: skip
    middle = _gain(evidence, "nothing-125", "centre", "etas")
    typical = np.median(_gain(evidence, "nothing-125", "etas-prior", "etas"))
    assert (round(middle.mean(), 3), round(float(typical), 3)) == (0.039, 0.017)


def test_what_was_judged_is_what_was_frozen_and_sealed(evidence: dict[str, Any]) -> None:
    frozen = json.loads((FOLDER / "freeze.json").read_text(encoding="utf-8"))
    assert evidence["code"]["A"] == frozen["A"]["hash"]
    assert evidence["code"]["B"] in (FOLDER / "amendment.md").read_text(encoding="utf-8")
    assert evidence["data"] == frozen["data"] == "SYNTHETIC"
    opened = (ROOT / "docs/evidence/pretrained_blind_world.py").read_bytes()
    sealed = (FOLDER / "blind-world.sha256").read_text(encoding="utf-8")
    assert f"{hashlib.sha256(opened).hexdigest()}  law.py" in sealed
    weights = pretrained_network.WEIGHTS
    assert weights.stat().st_size < 2_000_000
    with np.load(weights) as held:
        assert json.loads(str(held["about"]))["data"] == "SYNTHETIC"
    assert "SYNTHETIC catalogues only" in PAGE.split("##")[0]
