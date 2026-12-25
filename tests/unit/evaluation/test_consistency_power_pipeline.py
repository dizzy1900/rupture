"""Power of the published windows, computed from the committed bundles and nothing else."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from rupture.pipelines import consistency_power as pipeline
from rupture.pipelines.io import load_region

ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture(scope="module")
def nepal() -> tuple[object, list[pipeline.ScoredWindow]]:
    region = load_region(ROOT / "data" / "regions" / "nepal-himalaya")
    return region, pipeline.load_windows(region, ROOT)


def test_every_committed_window_is_read() -> None:
    counts = {
        r: len(pipeline.load_windows(load_region(ROOT / "data" / "regions" / r), ROOT))
        for r in pipeline.PROTOCOL_REGIONS
    }
    assert sum(counts.values()) == 116


def test_the_recovered_beta_is_the_published_one(nepal) -> None:  # type: ignore[no-untyped-def]
    """docs/ETAS_BASELINE.md publishes 2.3549 for the 2022 Nepal fit; the M statistics agree."""
    region, windows = nepal
    first = [w for w in windows if w.fit_key == windows[0].fit_key]
    assert pipeline.recover_beta(region, first) == pytest.approx(2.3549, abs=5e-4)


def test_a_statistic_no_beta_explains_is_refused(nepal) -> None:  # type: ignore[no-untyped-def]
    region, windows = nepal
    decided = [w for w in windows if w.fit_key == windows[0].fit_key and w.n_observed > 0]
    assert len(decided) > 1
    tampered = [decided[0], replace(decided[1], m_statistic=decided[1].m_statistic + 0.1)]
    with pytest.raises(pipeline.EvidenceError, match="no single beta"):
        pipeline.recover_beta(region, tampered)


def test_a_window_without_events_has_n_power_and_no_m_test(nepal) -> None:  # type: ignore[no-untyped-def]
    region, windows = nepal
    empty = next(w for w in windows if w.n_observed == 0)
    row = pipeline.window_power(
        region, empty, None, n_simulations=100, rng=np.random.default_rng(1)
    )
    assert row.m_power is None
    assert row.m_size is None
    assert 0.0 < row.n_size < 0.05
    assert row.n_detectable_high_rate is not None
    assert row.n_detectable_high_rate > 1.0


def test_the_committed_report_matches_the_evidence_and_blocks_what_it_cannot_support(
    nepal,  # type: ignore[no-untyped-def]
) -> None:
    report = json.loads(
        (ROOT / "reports" / "protocol" / "consistency-power.json").read_text(encoding="utf-8")
    )
    assert sorted(report["blocked"]) == ["CL", "L", "S"]
    assert len(report["windows"]) == 116
    committed = {
        w["issue_time"]: w for w in report["windows"] if w["region_id"] == "nepal-himalaya"
    }
    for window in nepal[1]:
        row = committed[window.issue_time]
        assert row["expected"] == window.total_expected
        assert row["observed"] == window.n_observed
        assert (row["m_power"] is None) == (window.n_observed == 0)
    rendered = pipeline.render_markdown(report)
    assert rendered == (ROOT / "reports" / "protocol" / "consistency-power.md").read_text(
        encoding="utf-8"
    )
