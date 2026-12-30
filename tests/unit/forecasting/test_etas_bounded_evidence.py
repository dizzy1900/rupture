"""The committed SYNTHETIC evidence of ADR-0093 against the marks its plan declared, and the ADR's own
figures for Türkiye against the committed fits. Nothing is simulated or fitted here."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from rupture.adapters.forecasting.etas_bounded import completeness_factor
from rupture.domain import FitResult
from rupture.pipelines import etas_i_bounded_check as check

ROOT = Path(__file__).resolve().parents[3]
ADR = (ROOT / "docs/adr/0093-etas-i-declared-maximum.md").read_text(encoding="utf-8")
FITS = ROOT / "reports/simulation-noise/work/913dfdf1a508/etas/turkiye-eaf/fits"
ETAS_I = ROOT / "experiments/_drafts/needs-expected-counts/etas-i-fits/turkiye-eaf.fit_result.json"


@pytest.fixture(scope="module")
def evidence() -> dict[str, Any]:
    text = (ROOT / "docs/evidence/etas_i_bounded_synthetic.json").read_text(encoding="utf-8")
    found: dict[str, Any] = json.loads(text)
    return found


def _verdicts(e: dict[str, Any]) -> dict[str, str]:
    out = {"W1": e["W1"]["verdict"], "L1": e["limits"]["L1"], "L2": e["limits"]["L2"]}
    for bed in check.BEDS:
        rows = e["W2"][bed]["rows"]
        for kind in ("source", "target"):
            out[f"W2 {kind} {bed}"] = rows[f"{kind}, up to 1"]["verdict"]
        out |= {
            f"{m} {bed}": e["recovery"][bed][m]["verdict"] for m in ("R1", "R2", "R3", "R4", "R5")
        }
        out |= {f"{m} {bed}": e["issue"][bed][m] for m in ("C1", "C2", "C3")}
    return out


def test_the_record_is_synthetic_and_of_the_declared_size(evidence: dict[str, Any]) -> None:
    assert evidence["label"].startswith("SYNTHETIC")
    assert (evidence["seed"], evidence["W1"]["draws"]) == (20270101, 4_000_000)
    assert len(evidence["W1"]["cases"]) == 30
    for bed in check.BEDS:
        assert evidence["W2"][bed]["catalogues"] == 2000
        assert evidence["recovery"][bed]["catalogues"] == 24


def test_every_verdict_follows_from_its_numbers_and_the_declared_mark(
    evidence: dict[str, Any],
) -> None:
    cases = evidence["W1"]["cases"]
    held = all(abs(c["z"]) <= 3.5 and c["standard_error"] <= 0.005 for c in cases)
    assert evidence["W1"]["verdict"] == ("pass" if held else "fail")
    for c in cases:  # the weights judged are the ones the code computes now
        rate = (1.0 - c["alpha_over_beta"]) * check.BETA
        now = float(completeness_factor(rate, c["above"], c["span"]))
        assert now == pytest.approx(c["weight"], rel=1e-9)
    for bed in check.BEDS:
        control = evidence["W2"][bed]["rows"]["source, unbounded weight, up to 1"]
        assert control["verdict"] == "fail"
        for mark, tolerance in (("R1", 0.02), ("R2", 0.10), ("R3", 0.10)):
            r = evidence["recovery"][bed][mark]
            assert r["tolerance"] == tolerance
            low, high = (abs(r["mean"]) + s * 2 * r["standard_error"] for s in (-1, 1))
            expected = "pass" if high <= tolerance else "fail" if low > tolerance else "unresolved"
            assert r["verdict"] == expected
        issued = evidence["issue"][bed]
        assert issued["C2"] == ("pass" if issued["mean_squared_t"] <= 1.8 else "fail")
    away = np.asarray([evidence["limits"]["relative_total_gap"][k] for k in ("7", "25", "40")])
    assert np.all(np.diff(away) < 0.0)


def test_the_adr_reports_every_verdict_that_is_not_a_pass(evidence: dict[str, Any]) -> None:
    table = ADR[ADR.index("## Evidence") : ADR.index("## What stays approximate")]
    for mark, verdict in _verdicts(evidence).items():
        name, *where = mark.split()
        row = next(line for line in table.splitlines() if line.startswith(f"| {name} |"))
        bed = where[-1] if where else None
        cell = row.split("|")[{None: 4, "below": 3, "above": 4}[bed]]
        assert verdict in cell, (mark, verdict, row)


def test_the_turkiye_table_is_arithmetic_on_the_committed_fits() -> None:
    def load(path: Path) -> FitResult:
        return FitResult.model_validate_json(path.read_text(encoding="utf-8"))

    fits = {p.parent.name[:4]: load(p) for p in sorted(FITS.glob("*/fit_result.json"))}
    assert sorted(fits) == ["2022", "2023", "2024", "2025", "2026"]
    assert load(ETAS_I).parameters == fits["2022"].parameters
    rows = re.findall(
        r"^\| (\d\.\d) \| (2\.\d+) \| (0\.\d+) \| (0\.\d+) \| (0\.\d+) \| (\S+) \|$", ADR, re.M
    )
    assert [r[0] for r in rows] == ["9.5", "9.0", "8.5", "8.0", "7.8"]
    for maximum, beta, ratio, within, second, later in rows:
        m = float(maximum)
        both = check.bounded_reading(load(ETAS_I), m)
        assert f"{both['beta']:.4f}" == beta
        assert f"{both['branching_ratio']:.3f}" == ratio
        assert f"{both['horizon_branching_ratio']:.3f}" == within
        assert f"{check.bounded_reading(fits['2023'], m)['branching_ratio']:.3f}" == second
        rest = [
            check.bounded_reading(fits[y], m)["branching_ratio"] for y in ("2024", "2025", "2026")
        ]
        assert f"{min(rest):.3f}-{max(rest):.3f}" == later.replace("\u2013", "-")


def test_a_fit_with_raised_thresholds_is_not_read_by_arithmetic() -> None:
    nepal = FitResult.model_validate_json(
        ETAS_I.with_name("nepal-himalaya.fit_result.json").read_text(encoding="utf-8")
    )
    with pytest.raises(ValueError, match="needs a refit"):
        check.bounded_reading(nepal, 9.0)
