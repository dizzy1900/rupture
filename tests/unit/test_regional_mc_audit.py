"""The regional Mc audit: its late-era checks, and that the report says what its JSON says.

Magnitudes here are SYNTHETIC: Gutenberg-Richter draws that exercise the estimators. The committed
JSON is read as evidence; no catalogue is needed.
"""

from __future__ import annotations

import importlib.util
import json
import math
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np
import pandas as pd
import pytest

REPORTS = Path(__file__).resolve().parents[2] / "reports"


@pytest.fixture(scope="module")
def audit() -> ModuleType:
    spec = importlib.util.spec_from_file_location("mc_audit", REPORTS / "regional_mc_audit.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def evidence() -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads((REPORTS / "regional-mc-audit.json").read_text())
    return loaded


def _catalogue(rng: np.random.Generator, b: float, per_year: dict[int, int]) -> pd.DataFrame:
    """SYNTHETIC: complete above 4.0, magnitudes written to two decimals."""
    year = np.repeat(list(per_year), list(per_year.values()))
    mw = np.round(4.0 + rng.exponential(1.0 / (b * math.log(10)), year.size), 2)
    when = pd.to_datetime([f"{y}-06-01" for y in year], utc=True)
    return pd.DataFrame({"origin_time": when, "mw": mw})


def test_a_complete_steep_catalogue_is_not_called_overcomplete(audit: ModuleType) -> None:
    # b = 1.4 and nothing missing. Assuming b = 1 gives a ratio far above 1; measuring b gives 1.
    rng = np.random.default_rng(5)
    d = _catalogue(rng, 1.4, dict.fromkeys(range(1995, 2015), 2000))
    got = audit.recorded_over_expected(d, 4.4, np.arange(1995, 2015), rng)
    assert got["with_b_of_one"] > 1.4
    assert got["recorded_over_expected"] == pytest.approx(1.0, abs=0.08)
    assert got["interval"][0] < 1.0 < got["interval"][1]


def test_a_catalogue_missing_small_events_is_rejected(audit: ModuleType) -> None:
    rng = np.random.default_rng(6)
    d = _catalogue(rng, 1.2, dict.fromkeys(range(1995, 2015), 2000))
    d = d[(d.mw >= 4.65) | (rng.random(len(d)) < 0.3)]
    got = audit.recorded_over_expected(d, 4.4, np.arange(1995, 2015), rng)
    assert got["interval"][1] < 0.5


def test_the_busiest_year_is_left_out_of_the_support_rows(audit: ModuleType) -> None:
    rng = np.random.default_rng(7)
    d = _catalogue(rng, 1.1, {**dict.fromkeys(range(1976, 2022), 300), 2015: 6000})
    got = audit.support(d, "nepal-himalaya", rng)
    assert got["busiest_year"] == 2015
    sizes = {w["window"]: w["n_with_mw"] for w in got["windows"]}
    assert sizes["1995 to 2021"] - sizes["1995 to 2021 without 2015"] == 6000
    assert sizes["1995 to 2014"] == 20 * 300


def test_one_busy_year_can_set_the_direction_and_the_row_shows_it(audit: ModuleType) -> None:
    # SYNTHETIC: the same rate every year except one late sequence. The shorter window holds it at a
    # higher density, so the late rate looks higher; without that year it is lower.
    rng = np.random.default_rng(8)
    d = _catalogue(rng, 1.1, {**dict.fromkeys(range(1978, 2022), 100), 2015: 3000})
    got = audit.direction(d, "nepal-himalaya", rng)
    published = got["published_window_per_year"]
    assert got["busiest_year"] == 2015
    assert got["aligned_late_window_per_year"] > published
    assert got["aligned_late_window_without_it_per_year"] < published


def test_the_report_is_what_the_json_renders_to(
    audit: ModuleType, evidence: dict[str, Any]
) -> None:
    assert (REPORTS / "regional-mc-audit.md").read_text(encoding="utf-8") == audit.report_text(
        evidence
    )


def test_the_verdicts_do_not_outrun_the_evidence(evidence: dict[str, Any]) -> None:
    text = (REPORTS / "regional-mc-audit.md").read_text(encoding="utf-8")
    assert "Usable since 1995" not in text
    assert "up for Nepal and Türkiye" not in text
    for region in ("nepal-himalaya", "turkiye-eaf"):
        low, high = evidence["regions"][region]["direction"]["change_interval"]
        assert low < 0 < high
    nepal = {w["window"]: w for w in evidence["regions"]["nepal-himalaya"]["support"]["windows"]}
    assert nepal["1995 to 2021 without 2015"]["maximum_curvature"] == pytest.approx(4.5)
    assert nepal["1995 to 2014"]["maximum_curvature"] == pytest.approx(4.5)


def test_the_tail_share_falls_when_the_cut_is_aligned(evidence: dict[str, Any]) -> None:
    rows = evidence["regions"]["turkiye-eaf"]["b_against_cut"]
    shares = [row["share_above_8.05"] for row in rows[:5]]
    assert shares == sorted(shares, reverse=True)
    assert shares[0] == pytest.approx(0.183, abs=1e-3)
    assert shares[1] == pytest.approx(0.120, abs=1e-3)
