"""The committed SYNTHETIC evidence of ADR-0093 against its plan's marks, and the ADR's figures.

Those for Türkiye are checked against the committed fits. Nothing is simulated or fitted here.
"""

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


def _pass(held: bool) -> str:
    return "pass" if held else "fail"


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
    for run in (evidence["W1"], evidence["W1_with_more_draws"]):
        cases = run["cases"]
        off = sum(abs(c["z"]) > 3.5 for c in cases)
        wide = sum(c["standard_error"] > 0.005 for c in cases)
        assert (run["cases_too_far_from_1"], run["cases_with_too_large_an_error"]) == (off, wide)
        assert run["verdict"] == _pass(off + wide == 0)
    for c in cases:  # the weights judged are the ones the code computes now
        rate = (1.0 - c["alpha_over_beta"]) * check.BETA
        now = float(completeness_factor(rate, c["above"], c["span"]))
        assert now == pytest.approx(c["weight"], rel=1e-9)
    for bed in check.BEDS:
        rows = evidence["W2"][bed]["rows"]
        for kind in ("source", "target", "source, unbounded weight"):
            row = rows[f"{kind}, up to 1"]
            assert row["verdict"] == check.ratio_verdict(row)
            assert row["z"] == pytest.approx((row["ratio"] - 1.0) / row["standard_error"])
        assert rows["source, unbounded weight, up to 1"]["verdict"] == "fail"  # the control
        recovered = evidence["recovery"][bed]
        for mark, tolerance in (("R1", 0.02), ("R2", 0.10), ("R3", 0.10)):
            r = recovered[mark]
            assert r["tolerance"] == tolerance
            low, high = (abs(r["mean"]) + s * 2 * r["standard_error"] for s in (-1, 1))
            expected = "pass" if high <= tolerance else "fail" if low > tolerance else "unresolved"
            assert r["verdict"] == expected
        assert recovered["R4"]["verdict"] == _pass(recovered["R4"]["usable"] >= 22)
        r5 = recovered["R5"]
        if r5["catalogues"]:
            assert r5["verdict"] == _pass(r5["rms_bounded"] <= 1.10 * r5["rms_unbounded"])
        else:
            assert r5["verdict"] == "unresolved"
        issued = evidence["issue"][bed]
        more = evidence["issue_with_more_continuations"][bed]
        for r, suffix in ((issued, ""), (more, "_follow_up")):
            error = r["standard_error"]
            z = (r["simulated"] - r["calculated"]) / error
            assert z == pytest.approx(r["z"])
            tight = error <= 0.015 * r["simulated"]
            assert r[f"C1{suffix}"] == (_pass(abs(z) <= 3.0) if tight else "unresolved")
            assert r[f"C2{suffix}"] == _pass(r["mean_squared_t"] <= 1.8)
        control = (issued["simulated"] - issued["control_unbounded_weights"]) / issued[
            "standard_error"
        ]
        assert issued["C3"] == _pass(abs(control) > 3.0)
        million = evidence["issue_batched"][bed]
        z = (million["simulated"] - million["calculated"]) / million["standard_error"]
        assert z == pytest.approx(million["z"])
        assert million["calculated"] == issued["calculated"]
        close = million["mean_squared_t"] <= 1.3 and million["largest_t"] <= 4.5
        assert million["verdict"] == _pass(abs(z) <= 3.0 and close)
    limits = evidence["limits"]
    assert limits["L1"] == _pass(limits["largest_parameter_gap"]["25"] <= 1e-3)
    away = [limits["relative_total_gap"][k] for k in ("7", "8", "10", "12", "16", "25", "40")]
    assert limits["L2"] == _pass(bool(np.all(np.diff(away) < 0.0)) and away[-1] <= 1e-4)


def test_the_adr_gives_every_verdict_as_declared(evidence: dict[str, Any]) -> None:
    table = ADR[ADR.index("**As declared:**") : ADR.index("**Follow-ups")]
    for mark, verdict in _verdicts(evidence).items():
        name, *rest = mark.split()
        lines = [x for x in table.splitlines() if x.startswith(f"| {name} |")]
        kind = rest[0] if len(rest) == 2 else ""
        row = next(x for x in lines if kind in x.lower())
        cell = row.split("|")[3 if rest and rest[-1] == "below" else 4]
        assert verdict in cell, (mark, verdict, row)
        assert ("fail" in cell or "unresolved" in cell) == (verdict != "pass"), (mark, cell)


def test_the_follow_up_and_wrong_maximum_tables_are_the_record(evidence: dict[str, Any]) -> None:
    text = ADR.replace("\u2212", "-")
    more, million = evidence["issue_with_more_continuations"], evidence["issue_batched"]
    for line, found in (
        ("| C1 and C2 with 24,000", more),
        ("| The same against 1,000,000", million),
    ):
        cells = next(x for x in text.splitlines() if x.startswith(line)).split("|")[3:5]
        for cell, bed in zip(cells, check.BEDS, strict=True):
            assert f"z = {found[bed]['z']:.2f}, mean t² {found[bed]['mean_squared_t']:.2f}" in cell
    table = text[text.index("**A wrong maximum**") : text.index("**The declared maximum does not")]
    for k, shift in enumerate(("0.5", "1.0", "2.0"), start=2):
        row = next(x for x in table.splitlines() if x.startswith(f"| {shift} |")).split("|")[2:6]
        for n, cell in enumerate(row):
            bed, model = ("below", "above")[n // 2], ("etas_i", "plain")[n % 2]
            line = evidence["wrong_maximum"][bed][k]
            assert line["shift"] == float(shift)
            times = line[f"{model}_total_times"]
            largest = f"{max(times):.2f}" if max(times) < 1e6 else "2 million"
            assert cell.strip() == f"{np.median(times):.2f} ({min(times):.2f} to {largest})"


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
