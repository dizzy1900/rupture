"""The regional Mc audit: its estimators, its questions, and a report that says what the JSON says.

Magnitudes here are SYNTHETIC: Gutenberg-Richter draws that exercise the estimators. The committed
JSON is read as evidence; no catalogue is needed.
"""

from __future__ import annotations

import copy
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest

from rupture.domain import MagnitudeType
from rupture.pipelines.completeness import (
    b_value_aki,
    b_value_stability,
    maximum_curvature,
)
from rupture.pipelines.magnitudes import scordilis_2006
from rupture.pipelines.regional_mc_audit.b_positive import b_positive, positive_differences
from rupture.pipelines.regional_mc_audit.counts import Histogram, Sample, bin_index, spread_matrix
from rupture.pipelines.regional_mc_audit.inputs import MIN_EVENTS, N_BOOT, REGIONS
from rupture.pipelines.regional_mc_audit.published_fits import (
    b_against_cut,
    direction,
    lattice_edge,
)
from rupture.pipelines.regional_mc_audit.published_mc import recorded_over_expected, support
from rupture.pipelines.regional_mc_audit.records import half_cells, load, scordilis_line
from rupture.reporting.regional_mc_audit import (
    JSON_PATH,
    MD_PATH,
    StaleConclusionError,
    report_text,
)

NEPAL = REGIONS["nepal-himalaya"]


@pytest.fixture(scope="module")
def evidence() -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    return loaded


def _magnitudes(rng: np.random.Generator, b: float, n: int, decimals: int = 2) -> np.ndarray:
    """SYNTHETIC: Gutenberg-Richter above 4.0."""
    return np.round(4.0 + rng.exponential(1.0 / (b * math.log(10)), n), decimals)


def _catalogue(
    rng: np.random.Generator, b: float, per_year: dict[int, int], decimals: int = 2
) -> pd.DataFrame:
    year = np.repeat(list(per_year), list(per_year.values()))
    when = pd.to_datetime([f"{y}-06-01" for y in year], utc=True)
    return pd.DataFrame({"origin_time": when, "mw": _magnitudes(rng, b, year.size, decimals)})


# ------------------------------------------------------------------------------------ estimators
@pytest.mark.parametrize(("n", "detected"), [(4000, 0.3), (400, 0.6), (60, 1.0)])
def test_the_count_forms_equal_the_pipelines_own_estimators(n: int, detected: float) -> None:
    rng = np.random.default_rng(1)
    unstable = 0
    for _ in range(20):
        mw = _magnitudes(rng, 1.0, n)
        mw = mw[(mw >= 4.6) | (rng.random(n) < detected)]
        idx = bin_index(mw)
        h = Histogram(np.bincount(idx - idx.min()), int(idx.min()))
        assert h.maxc()[0] == pytest.approx(maximum_curvature(mw))
        expected = b_value_stability(mw)
        unstable += expected is None
        if expected is None:
            assert np.isnan(h.stability()[0])
        else:
            assert h.stability()[0] == pytest.approx(expected[0])
    assert unstable < 20 or n == 60  # the comparison must meet real answers, not only refusals


def test_goodness_of_fit_is_the_misfit_of_the_cumulative_counts() -> None:
    # Wiemer & Wyss R written out cut by cut, on a sample that misses events below 4.6.
    rng = np.random.default_rng(10)
    mw = _magnitudes(rng, 1.0, 5000, decimals=1)
    mw = mw[(mw >= 4.55) | (rng.random(mw.size) < 0.3)]
    idx = bin_index(mw)
    h = Histogram(np.bincount(idx - idx.min()), int(idx.min()))
    by_hand = []
    for i, cut in enumerate(h.centres):
        b, _, n = b_value_aki(mw, float(cut))
        if n < MIN_EVENTS:
            break
        observed = np.array([(mw >= c - 0.05).sum() for c in h.centres[i:]])
        predicted = n * 10 ** (-b * (h.centres[i:] - cut))
        by_hand.append(100 - 100 * np.abs(observed - predicted).sum() / observed.sum())
    r = np.array(by_hand)
    np.testing.assert_allclose(h.goodness()[0][: r.size], r, rtol=1e-6)
    assert r[0] < 90.0 < r.max()
    assert h.gft(90.0)[0] == h.centres[np.argmax(r >= 90.0)]


def test_empty_bins_below_the_data_are_never_an_answer() -> None:
    # spread_matrix pads with an empty bin, where a lenient level would otherwise be reached first.
    counts = 1000 * 10 ** -(np.arange(30) / 10)
    padded = Histogram(np.concatenate([np.zeros(3), counts]), 40)
    assert padded.goodness()[0][2] > 50.0
    assert padded.gft(50.0)[0] == pytest.approx(4.3)


def test_spreading_shares_a_cell_between_the_bins_it_overlaps() -> None:
    # A converted 0.1 cell is 0.085 wide: 4.34 covers 4.2975 to 4.3825, across the edge at 4.35.
    share, first = spread_matrix(np.array([4.34, 4.40]), np.array([0.0425, 0.0425]))
    assert share.sum(axis=1) == pytest.approx([1.0, 1.0])
    assert share[0, 43 - first] == pytest.approx(0.0525 / 0.085)
    assert share[0, 44 - first] == pytest.approx(0.0325 / 0.085)
    assert share[1, 44 - first] == pytest.approx(1.0)


def test_spreading_leaves_magnitudes_that_were_never_converted_alone() -> None:
    mw = _magnitudes(np.random.default_rng(2), 1.0, 500, decimals=1)
    share, first = spread_matrix(mw, np.full(mw.size, 0.05))
    idx = bin_index(mw)
    np.testing.assert_allclose(share.sum(axis=0)[idx.min() - first :][: np.ptp(idx) + 1],
                               np.bincount(idx - idx.min()), atol=1e-6)  # fmt: skip


def test_spreading_removes_the_lattice_the_conversion_makes() -> None:
    # Ten events at every 0.1 mb. Converted, some Mw bins receive two mb values and some one.
    slope, intercept = scordilis_line(MagnitudeType.MB, 4.0)
    exact = slope * np.repeat(np.arange(35, 60) / 10, 10) + intercept
    raw = np.bincount(bin_index(np.round(exact, 2)))
    assert set(raw[raw > 0][1:-1]) == {10, 20}
    share, _ = spread_matrix(exact, np.full(exact.size, slope * 0.05))
    interior = share.sum(axis=0)[3:-3]
    np.testing.assert_allclose(interior, 10 / slope, rtol=1e-9)


def test_resamples_keep_the_event_count_or_whole_years() -> None:
    d = _catalogue(np.random.default_rng(3), 1.0, {2000: 5, 2001: 0, 2002: 50})
    s = Sample(d.assign(native=d.mw, mw_exact=d.mw, half=0.005))
    assert s.point().sum() == 55
    events = s.weights(np.random.default_rng(4), by_year=False)
    years = s.weights(np.random.default_rng(4), by_year=True)
    assert events.shape[0] == years.shape[0] == N_BOOT
    assert set(events.sum(axis=1)) == {55}
    # three draws from years holding 5, 0 and 50 events: the empty year can be drawn too
    assert set(years.sum(axis=1)) <= {5 * i + 50 * j for i in range(4) for j in range(4 - i)}
    assert 0 in years.sum(axis=1)


def test_b_positive_recovers_b_from_a_catalogue_that_misses_small_events() -> None:
    rng = np.random.default_rng(5)
    mw = _magnitudes(rng, 1.0, 60_000, decimals=1)
    # detection switches between two thresholds in long runs, which biases an ordinary b
    threshold = np.where(np.arange(mw.size) // 5000 % 2 == 0, 4.05, 4.65)
    d = pd.DataFrame({"native": mw, "longitude": 85.5, "latitude": 28.5})[mw > threshold]
    b, sigma = b_positive(positive_differences(d, 0.1), 0.1)
    assert sigma < 0.02
    assert b == pytest.approx(1.0, abs=5 * sigma)


def test_differences_are_taken_only_within_one_cell() -> None:
    d = pd.DataFrame(
        {
            "native": [4.0, 5.0, 4.3, 5.1],
            "longitude": [85.5, 90.5, 85.6, 90.4],
            "latitude": [28.5, 28.5, 28.4, 28.6],
        }
    )
    assert positive_differences(d, 0.1) == pytest.approx([0.3, 0.1])


# --------------------------------------------------------------------------------------- records
def test_the_rounding_step_is_read_from_the_values_an_agency_writes() -> None:
    d = pd.DataFrame(
        {
            "native": [4.3, 4.4, 4.5, 4.3, 4.37, 4.41, 4.52],
            "scale": "mb",
            "magnitude_agency": ["COARSE"] * 3 + ["FINE"] * 4,
            "origin_time": pd.Timestamp("2000-01-01", tz="UTC"),
        }
    )
    # 4.3 from an agency that writes two decimals is a two-decimal value
    assert list(half_cells(d)) == [0.05] * 3 + [0.005] * 4


def test_loading_recovers_the_native_value_behind_each_mw(tmp_path: Path) -> None:
    def row(kind: str, value: float, mw: float | None, how: str | None, other: Any = ()) -> Any:
        return {
            "origin_time": pd.Timestamp("2000-01-01", tz="UTC"),
            "latitude": 28.0,
            "longitude": 85.0,
            "event_type": "earthquake",
            "mw": mw,
            "mw_conversion": how,
            "magnitude_type": kind,
            "magnitude_value": value,
            "magnitude_agency": "ISC",
            "other_magnitudes_json": json.dumps(list(other)),
        }

    rows = [
        row(
            "ml",
            4.9,
            scordilis_2006(MagnitudeType.MB, 4.5),
            "scordilis2006:mb",
            [{"type": "mb", "value": 4.5}],
        ),
        row("ms", 6.5, scordilis_2006(MagnitudeType.MS, 6.5), "scordilis2006:ms"),
        row("mww", 7.8, 7.8, "identity:mww"),
        row("mb", 3.4, None, None),
        {**row("mb", 5.0, 5.28, "scordilis2006:mb"), "event_type": "explosion"},
    ]
    pd.DataFrame(rows).to_parquet(tmp_path / "events.parquet")
    d = load(tmp_path)
    assert list(d.scale) == ["mb", "ms", "moment", "mb"]
    assert list(d.native) == [4.5, 6.5, 7.8, 3.4]
    assert d.mw_exact[:3].tolist() == pytest.approx([4.855, 6.515, 7.8])
    assert d.half[:3].tolist() == pytest.approx([0.85 * 0.05, 0.99 * 0.05, 0.05])

    pd.DataFrame([row("mb", 4.5, 4.99, "scordilis2006:mb")]).to_parquet(tmp_path / "events.parquet")
    with pytest.raises(ValueError, match="no source record explains"):
        load(tmp_path)


# ------------------------------------------------------------------------------- the published Mc
def test_a_complete_steep_catalogue_is_not_called_overcomplete() -> None:
    # b = 1.4 and nothing missing. Assuming b = 1 gives a ratio far above 1; measuring b gives 1.
    rng = np.random.default_rng(5)
    d = _catalogue(rng, 1.4, dict.fromkeys(range(1995, 2015), 2000))
    got = recorded_over_expected(d, 4.4, np.arange(1995, 2015), rng)
    assert got["with_b_of_one"] > 1.4
    assert got["recorded_over_expected"] == pytest.approx(1.0, abs=0.08)
    assert got["interval"][0] < 1.0 < got["interval"][1]


def test_a_catalogue_missing_small_events_is_rejected() -> None:
    rng = np.random.default_rng(6)
    d = _catalogue(rng, 1.2, dict.fromkeys(range(1995, 2015), 2000))
    d = d[(d.mw >= 4.65) | (rng.random(len(d)) < 0.3)]
    got = recorded_over_expected(d, 4.4, np.arange(1995, 2015), rng)
    assert got["interval"][1] < 0.5


def test_the_busiest_year_is_left_out_of_the_support_rows() -> None:
    rng = np.random.default_rng(7)
    d = _catalogue(rng, 1.1, {**dict.fromkeys(range(1976, 2022), 300), 2015: 6000})
    got = support(d, NEPAL, rng)
    assert got["busiest_year"] == 2015
    sizes = {w["window"]: w["n_with_mw"] for w in got["windows"]}
    assert sizes["1995 to 2021"] - sizes["1995 to 2021 without 2015"] == 6000
    assert sizes["1995 to 2014"] == 20 * 300


# ----------------------------------------------------------------------------- the published fits
def test_a_cut_off_the_bin_edge_biases_b_low_and_aligning_it_does_not() -> None:
    rng = np.random.default_rng(9)
    per_year = dict.fromkeys(range(1978, 2022), 3000)
    fine = {r["case"]: r for r in b_against_cut(_catalogue(rng, 1.1, per_year), NEPAL)}
    published, aligned = fine["as published"], fine["aligned, cut 4.4"]
    assert aligned["b"] == pytest.approx(1.1, abs=4 * aligned["b_se"])
    assert published["b"] < 1.1 - 10 * published["b_se"]
    assert aligned["branching_ratio"] < published["branching_ratio"]
    assert aligned["share_above_8.05"] < published["share_above_8.05"]
    # Magnitudes written to 0.1 have nothing between the bin edge and Mc, so the two agree.
    coarse = {r["case"]: r for r in b_against_cut(_catalogue(rng, 1.1, per_year, 1), NEPAL)}
    assert coarse["as published"]["b"] == coarse["aligned, cut 4.4"]["b"]


def test_the_published_branching_ratio_is_returned_at_the_published_beta() -> None:
    for region in REGIONS.values():
        fit = region.fit
        assert fit.branching_ratio_at(fit.beta) == pytest.approx(fit.branching_ratio)
        assert fit.branching_ratio_at(fit.beta * 1.05) < fit.branching_ratio


def test_the_lattice_edge_is_where_the_lowest_kept_cell_begins() -> None:
    assert lattice_edge("moment", 0.05, 4.4) == pytest.approx(4.35)
    # mb 3.9 converts to 4.345, recorded as 4.34 or 4.35; mb 4.0 to 4.43 is the first kept.
    assert lattice_edge("mb", 0.05, 4.4) == pytest.approx(0.85 * 3.95 + 1.03)


def test_one_busy_year_can_set_the_direction_and_the_row_shows_it() -> None:
    # The same rate every year except one late sequence. The shorter window holds it at a higher
    # density, so the late rate looks higher; without that year it is lower.
    rng = np.random.default_rng(8)
    d = _catalogue(rng, 1.1, {**dict.fromkeys(range(1978, 2022), 100), 2015: 3000})
    got = direction(d, NEPAL, rng)
    published = got["published_window_per_year"]
    assert got["busiest_year"] == 2015
    assert got["aligned_late_window_per_year"] > published
    assert got["aligned_late_window_without_it_per_year"] < published


# ------------------------------------------------------------------------------------- the report
def test_the_report_is_what_the_json_renders_to(evidence: dict[str, Any]) -> None:
    assert MD_PATH.read_text(encoding="utf-8") == report_text(evidence)


def test_the_answer_table_is_filled_from_the_evidence(evidence: dict[str, Any]) -> None:
    changed = copy.deepcopy(evidence)
    regions = changed["regions"]
    regions["nepal-himalaya"]["aliasing"]["shift_events"]["mean"] = 0.07
    regions["nepal-himalaya"]["support"]["windows"][2]["b_stability"] = 4.9
    regions["turkiye-eaf"]["support"]["windows"][1]["interval"][0] = 0.5
    regions["turkiye-eaf"]["eras"][0]["native_mb"]["maximum_curvature"]["mc"] = 5.4
    answer = report_text(changed).split("The defect is real")[0]
    for words in ("+0.07 on average", "give 4.5 to 4.9", "about 50 % is not", "about 4.5 to 5.4"):
        assert words in answer


@pytest.mark.parametrize(
    ("path", "value", "claim"),
    [
        (("nepal-himalaya", "support", "windows", 0, "interval"), [0.6, 1.1], "wrong before"),
        (("turkiye-eaf", "support", "windows", 1, "interval"), [0.4, 0.8], "not rejected after"),
        (("nepal-himalaya", "support", "windows", 3, "maximum_curvature"), 4.4, "busiest year"),
        (("turkiye-eaf", "direction", "change_interval"), [0.1, 1.4], "direction"),
        (("california", "composition", "mode"), 2.7, "query floor"),
    ],
)
def test_a_conclusion_the_evidence_no_longer_supports_is_not_rendered(
    evidence: dict[str, Any], path: tuple[Any, ...], value: Any, claim: str
) -> None:
    changed = copy.deepcopy(evidence)
    *parents, last = path
    node = changed["regions"]
    for key in parents:
        node = node[key]
    node[last] = value
    with pytest.raises(StaleConclusionError, match=claim):
        report_text(changed)
