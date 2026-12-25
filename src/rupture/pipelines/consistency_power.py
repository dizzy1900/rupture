"""Power of the consistency tests already published under ``reports/protocol/``.

ADR-0055 decision 4 says a p-value without a power figure is not a finding, and the 116 scored
ETAS windows were published without one. This module computes what the *committed evidence* can
support, and nothing it cannot. It refits nothing, issues nothing and rescores nothing.

**What is recoverable, and how.** The forecast grids live in ``data/forecasts/``, which is not in
git, so each test is available only as far as the committed files determine its null:

* **N** needs the forecast's total. Every window's ``summary.json`` records it. Exact, no
  simulation (:func:`~rupture.scoring.consistency_power.exact_number_test_power`).
* **M** needs the forecast's magnitude marginal. The ETAS issuance is a spatial density times one
  analytic Gutenberg-Richter mass function, so its marginal has a single unknown, ``beta``. That
  number is published for the 2022 fits only, but the recorded M statistic is a function of the
  committed target magnitudes and ``beta`` alone, so it can be solved for. One ``beta`` must then
  reproduce the statistic of *every* window that shares a fit, to :data:`STATISTIC_TOLERANCE`;
  a fit where it does not is refused (:func:`recover_beta`). This reads a parameter back out of
  published numbers. It is not an estimate from the catalogue.
* **S, L and CL** need the forecast's spatial density, cell by cell. Nothing committed determines
  it: the only trace is a rendered map. They are reported as blocked.

M conditions on the observed count, so a window with no target event has no M-test at all and is
counted as undecidable, as ``docs/EVALUATION_PROTOCOL.md`` section 5 has it.
"""

from __future__ import annotations

import json
import math
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from statistics import median
from typing import Any

import numpy as np
import numpy.typing as npt
import pyarrow.parquet as pq
from scipy.optimize import brentq

from rupture.adapters.forecasting.etas_mizrahi import gr_bin_probabilities
from rupture.adapters.forecasting.grid import build_lattice, magnitude_bin_indices
from rupture.domain import Region
from rupture.pipelines.io import load_region
from rupture.scoring import consistency_power as cp

PROTOCOL_REGIONS: tuple[str, ...] = ("california", "nepal-himalaya", "turkiye-eaf")
PROTOCOL_DIR = Path("reports") / "protocol"
ALPHA = 0.05
TARGET_POWER = 0.8
RATE_ERRORS: tuple[float, ...] = (0.5, 2.0)
B_ERRORS: tuple[float, ...] = (-0.3, 0.3)
B_RATIO_LIMITS: tuple[float, float] = (0.25, 4.0)
MAX_RATE_MULTIPLIER = 1e4
STATISTIC_TOLERANCE = 1e-6
BLOCKED_REASON = (
    "needs the forecast's spatial density per cell; the grids are in data/forecasts/, which is "
    "not in git, and no committed file determines them"
)
BLOCKED_TESTS: tuple[str, ...] = ("S", "L", "CL")


class EvidenceError(ValueError):
    """The committed files do not support the figure that was about to be computed."""


@dataclass(frozen=True, slots=True)
class ScoredWindow:
    """What the committed bundle says about one scored window."""

    region_id: str
    forecast_id: str
    issue_time: str
    fit_key: str
    total_expected: float
    n_observed: int
    magnitude_counts: tuple[int, ...]
    m_statistic: float
    n_passed: bool | None
    m_passed: bool | None


@dataclass(frozen=True, slots=True)
class WindowPower:
    """Power of the published N- and M-tests in one window. ``None`` is "not attainable"."""

    region_id: str
    forecast_id: str
    issue_time: str
    expected: float
    observed: int
    n_passed: bool | None
    n_accepts: tuple[int, int]
    n_size: float
    n_power: dict[str, float]
    n_detectable_low_rate: float | None
    n_detectable_high_rate: float | None
    m_passed: bool | None
    b_value: float | None
    m_size: float | None
    m_power: dict[str, float] | None
    m_detectable_low_b: float | None
    m_detectable_high_b: float | None


# ------------------------------------------------------------------------- reading the evidence
def load_windows(region: Region, repo_root: Path) -> list[ScoredWindow]:
    """Every scored window of ``region``'s ETAS schedule, from the committed bundles."""
    base = Path(repo_root) / PROTOCOL_DIR / region.id / "eval"
    schedule = json.loads(
        (base / f"schedule-{region.id}-etas-mizrahi.json").read_text(encoding="utf-8")
    )
    return [_load_window(region, base, w) for w in schedule["windows"]]


def _load_window(region: Region, base: Path, entry: dict[str, Any]) -> ScoredWindow:
    directory = base / entry["forecast_id"]
    bundles = sorted(directory.glob("*/summary.json"))
    if len(bundles) != 1:
        msg = f"{directory}: expected one committed bundle, found {len(bundles)}"
        raise EvidenceError(msg)
    summary = json.loads(bundles[0].read_text(encoding="utf-8"))
    tests = {r["test"]: r for r in summary["results"]}
    counts = _target_magnitude_counts(region, bundles[0].parent / "target.parquet")
    observed = int(tests["N"]["n_target_events"])
    if sum(counts) != observed:
        msg = f"{entry['forecast_id']}: target.parquet gives {sum(counts)} events, not {observed}"
        raise EvidenceError(msg)
    return ScoredWindow(
        region_id=region.id,
        forecast_id=entry["forecast_id"],
        issue_time=entry["issue_time"],
        # California's aggregate was regenerated without fit hashes; it has one fit and no refits.
        fit_key=str(entry.get("parameter_snapshot_hash") or "single-fit"),
        total_expected=float(summary["total_expected"]),
        n_observed=observed,
        magnitude_counts=counts,
        m_statistic=float(tests["M"]["statistic"]),
        n_passed=tests["N"]["passed"],
        m_passed=tests["M"]["passed"],
    )


def _target_magnitude_counts(region: Region, path: Path) -> tuple[int, ...]:
    """The target slice binned as the evaluator binned it: earthquakes, with Mw, inside the grid."""
    edges = region.magnitude_bin_edges()
    table = pq.read_table(path, columns=["event_type", "mw", "longitude", "latitude"]).to_pydict()
    keep = [
        i
        for i, (kind, mw) in enumerate(zip(table["event_type"], table["mw"], strict=True))
        if kind == "earthquake" and mw is not None and mw >= edges[0]
    ]
    if not keep:
        return (0,) * len(edges)
    cells = build_lattice(region).cell_indices(
        np.asarray([table["longitude"][i] for i in keep], dtype=np.float64),
        np.asarray([table["latitude"][i] for i in keep], dtype=np.float64),
    )
    mags = np.asarray([table["mw"][i] for i in keep], dtype=np.float64)[cells >= 0]
    bins = magnitude_bin_indices(mags, edges, region.magnitude_bin_width)
    return tuple(int(c) for c in np.bincount(bins, minlength=len(edges)))


def magnitude_shape(region: Region, beta: float) -> npt.NDArray[np.float64]:
    """The magnitude marginal of every grid issued from a fit with this ``beta``, normalised."""
    edges = region.magnitude_bin_edges()
    pmf = gr_bin_probabilities(beta, edges[0], edges, None)
    return np.asarray(pmf / pmf.sum(), dtype=np.float64)


def recover_beta(region: Region, windows: Sequence[ScoredWindow]) -> float:
    """The one ``beta`` that reproduces every recorded M statistic among ``windows``.

    A window can admit two roots, so candidates are drawn from the first window and the one that
    fits the rest is kept. Raises :class:`EvidenceError` when none fits all of them.
    """
    decided = [w for w in windows if w.n_observed > 0]
    if not decided:
        msg = "no window with a target event: the magnitude marginal cannot be recovered"
        raise EvidenceError(msg)

    def residual(beta: float, w: ScoredWindow) -> float:
        shape = magnitude_shape(region, beta)[None, :]
        counts = np.asarray(w.magnitude_counts)[None, :]
        return cp.statistic(shape, counts, cp.ConsistencyTest.M, conditioned=True) - w.m_statistic

    grid = np.linspace(1.0, 5.0, 81)
    values = [residual(float(b), decided[0]) for b in grid]
    candidates = [
        float(brentq(residual, grid[i], grid[i + 1], args=(decided[0],), xtol=1e-13))
        for i in range(len(grid) - 1)
        if values[i] * values[i + 1] <= 0.0
    ]
    worst = {b: max(abs(residual(b, w)) for w in decided) for b in candidates}
    best = min(worst, key=lambda b: worst[b], default=None)
    if best is None or worst[best] > STATISTIC_TOLERANCE:
        found = "no root" if best is None else f"best leaves a residual of {worst[best]:.3g}"
        msg = f"{region.id}: no single beta reproduces the {len(decided)} M statistics ({found})"
        raise EvidenceError(msg)
    return best


# ------------------------------------------------------------------------- power
def _detectable_rate(total: float, *, above: bool) -> float | None:
    """The rate multiplier nearest one that the N-test rejects at :data:`TARGET_POWER`."""

    def shortfall(log_k: float) -> float:
        k = math.exp(log_k)
        return cp.exact_number_test_power(total, k * total, alpha=ALPHA) - TARGET_POWER

    if not above and cp.number_test_acceptance(total, alpha=ALPHA)[0] == 0:
        return None  # an empty window passes, so no over-forecast is ever rejected
    far = math.log(MAX_RATE_MULTIPLIER if above else 1.0 / MAX_RATE_MULTIPLIER)
    return math.exp(float(brentq(shortfall, 0.0, far)))


def window_power(
    region: Region,
    window: ScoredWindow,
    beta: float | None,
    *,
    n_simulations: int,
    rng: np.random.Generator,
) -> WindowPower:
    """Power of the published N-test, and of the published M-test where the window has one."""
    total = window.total_expected
    m: dict[str, Any] = dict.fromkeys(
        ("b_value", "m_size", "m_power", "m_detectable_low_b", "m_detectable_high_b")
    )
    if window.n_observed > 0:
        if beta is None:  # pragma: no cover - recover_beta raises first
            msg = f"{window.forecast_id} has events but no recovered beta"
            raise EvidenceError(msg)
        m = _m_test_power(region, window.n_observed, beta, n_simulations=n_simulations, rng=rng)
    return WindowPower(
        region_id=window.region_id,
        forecast_id=window.forecast_id,
        issue_time=window.issue_time,
        expected=total,
        observed=window.n_observed,
        n_passed=window.n_passed,
        n_accepts=cp.number_test_acceptance(total, alpha=ALPHA),
        n_size=cp.exact_number_test_power(total, total, alpha=ALPHA),
        n_power={
            f"x{k:g}": cp.exact_number_test_power(total, k * total, alpha=ALPHA)
            for k in RATE_ERRORS
        },
        n_detectable_low_rate=_detectable_rate(total, above=False),
        n_detectable_high_rate=_detectable_rate(total, above=True),
        m_passed=window.m_passed,
        **m,
    )


def _m_test_power(
    region: Region, n_observed: int, beta: float, *, n_simulations: int, rng: np.random.Generator
) -> dict[str, Any]:
    b_value = beta / math.log(10.0)
    shape = magnitude_shape(region, beta)[None, :]
    test = cp.ConsistencyTest.M
    null = cp.rejection_region(
        shape, test, alpha=ALPHA, n_observed=n_observed, n_simulations=n_simulations, rng=rng
    )

    def truth(b_ratio: float) -> npt.NDArray[np.float64]:
        return magnitude_shape(region, beta * b_ratio)[None, :]

    def power(b_ratio: float) -> float | None:
        return cp.power_of_alternative(
            shape, truth(b_ratio), test, null, n_simulations=n_simulations, rng=rng
        )

    def detectable(extreme: float) -> float | None:
        ratio = cp.minimum_detectable_effect(
            shape,
            test,
            truth,
            null_parameter=1.0,
            extreme_parameter=extreme,
            alpha=ALPHA,
            target_power=TARGET_POWER,
            n_observed=n_observed,
            n_simulations=n_simulations,
            rng=rng,
        )
        return None if ratio is None else ratio * b_value

    return {
        "b_value": b_value,
        "m_size": power(1.0),
        "m_power": {f"b{d:+g}": power((b_value + d) / b_value) for d in B_ERRORS},
        "m_detectable_low_b": detectable(B_RATIO_LIMITS[0]),
        "m_detectable_high_b": detectable(B_RATIO_LIMITS[1]),
    }


def region_power(
    region_id: str, repo_root: Path, *, n_simulations: int = 2000, seed: int = 20261224
) -> list[WindowPower]:
    """Power for every scored window of one region."""
    region = load_region(Path(repo_root) / "data" / "regions" / region_id)
    windows = load_windows(region, repo_root)
    by_fit: dict[str, list[ScoredWindow]] = defaultdict(list)
    for w in windows:
        by_fit[w.fit_key].append(w)
    betas = {
        key: recover_beta(region, group)
        for key, group in by_fit.items()
        if any(w.n_observed > 0 for w in group)
    }
    return [
        window_power(
            region,
            w,
            betas.get(w.fit_key),
            n_simulations=n_simulations,
            rng=np.random.default_rng([seed, i]),
        )
        for i, w in enumerate(windows)
    ]


# ------------------------------------------------------------------------- reporting
def summarise(rows: Sequence[WindowPower]) -> dict[str, Any]:
    """The per-region figures the report quotes, all counted from ``rows``."""
    decided = [r for r in rows if r.m_power is not None]
    out: dict[str, Any] = {
        "windows": len(rows),
        "n_expected_median": median(r.expected for r in rows),
        "n_cannot_reject_over_forecast": sum(r.n_accepts[0] == 0 for r in rows),
        "n_detectable_high_rate_median": median(
            r.n_detectable_high_rate for r in rows if r.n_detectable_high_rate is not None
        ),
        "m_windows": len(decided),
        "m_undecidable": len(rows) - len(decided),
    }
    for key in rows[0].n_power:
        powers = [r.n_power[key] for r in rows]
        out[f"n_power_{key}_median"] = median(powers)
        out[f"n_power_{key}_at_least_target"] = sum(p >= TARGET_POWER for p in powers)
    if decided:
        out["m_observed_median"] = median(r.observed for r in decided)
        for key in decided[0].m_power or {}:
            powers = [r.m_power[key] for r in decided if r.m_power is not None]
            out[f"m_power_{key}_median"] = median(powers)
            out[f"m_power_{key}_at_least_target"] = sum(p >= TARGET_POWER for p in powers)
        out["m_low_b_detectable"] = sum(r.m_detectable_low_b is not None for r in decided)
        out["m_high_b_detectable"] = sum(r.m_detectable_high_b is not None for r in decided)
    return out


def build_report(repo_root: Path, *, n_simulations: int = 2000) -> dict[str, Any]:
    rows = [
        r
        for region_id in PROTOCOL_REGIONS
        for r in region_power(region_id, repo_root, n_simulations=n_simulations)
    ]
    return {
        "alpha": ALPHA,
        "target_power": TARGET_POWER,
        "m_test_simulations": n_simulations,
        "summary": {
            **{r: summarise([w for w in rows if w.region_id == r]) for r in PROTOCOL_REGIONS},
            "all": summarise(rows),
        },
        "blocked": {test: BLOCKED_REASON for test in BLOCKED_TESTS},
        "windows": [asdict(r) for r in rows],
    }


def render_markdown(report: dict[str, Any]) -> str:
    names = [*PROTOCOL_REGIONS, "all"]
    summary = report["summary"]
    blocked = [test for test in BLOCKED_TESTS if test in report["blocked"]]

    def row(label: str, key: str, form: str = "{}", of: str | None = None) -> str:
        cells = []
        for name in names:
            value = summary[name].get(key)
            text = "n/a" if value is None else form.format(value)
            cells.append(f"{text} of {summary[name][of]}" if of and value is not None else text)
        return f"| {label} | " + " | ".join(cells) + " |"

    header = ["| | " + " | ".join(names) + " |", "|---|" + "---|" * len(names)]
    target = f"{report['target_power']:.0%}"
    lines = [
        "# Power of the published consistency tests",
        "",
        "Generated by `rupture evaluate power` from the committed bundles under "
        "`reports/protocol/`. Nothing was refitted, reissued or rescored. Tests run at "
        f"alpha = {report['alpha']}.",
        "",
        "Power is P(the published test rejects | the truth is the named alternative), assuming "
        "events are independent given the forecast. Real aftershock counts are over-dispersed, so "
        "these figures describe the tests' own null and are not calibrated for clustering.",
        "",
        "## N-test (exact)",
        "",
        *header,
        row("scored windows", "windows"),
        row("median expected count", "n_expected_median", "{:.2f}"),
        row("median power, truth = 2x forecast", "n_power_x2_median", "{:.3f}"),
        row(f"windows with power >= {target}, 2x", "n_power_x2_at_least_target", of="windows"),
        row("median power, truth = 0.5x forecast", "n_power_x0.5_median", "{:.3f}"),
        row(f"windows with power >= {target}, 0.5x", "n_power_x0.5_at_least_target", of="windows"),
        row("windows that pass even when empty", "n_cannot_reject_over_forecast", of="windows"),
        row(
            f"median rate error detectable at {target}",
            "n_detectable_high_rate_median",
            "{:.1f}x",
        ),
        "",
        "## M-test (conditioned on the observed count, as pycsep runs it)",
        "",
        f"{report['m_test_simulations']} simulated catalogues per figure (standard error at most "
        f"{0.5 / math.sqrt(report['m_test_simulations']):.3f}).",
        "",
        *header,
        row("windows with an M-test", "m_windows", of="windows"),
        row("median observed count", "m_observed_median", "{:g}"),
        row("median power, truth has b lower by 0.3", "m_power_b-0.3_median", "{:.3f}"),
        row(f"power >= {target}, b lower by 0.3", "m_power_b-0.3_at_least_target", of="m_windows"),
        row("median power, truth has b higher by 0.3", "m_power_b+0.3_median", "{:.3f}"),
        row(f"power >= {target}, b higher by 0.3", "m_power_b+0.3_at_least_target", of="m_windows"),
        row(
            f"any lower b, down to b/4, detectable at {target}",
            "m_low_b_detectable",
            of="m_windows",
        ),
        row(
            f"any higher b, up to 4b, detectable at {target}", "m_high_b_detectable", of="m_windows"
        ),
        "",
        "## S, L and CL: blocked",
        "",
        f"No figure is given for {', '.join(blocked)}: {BLOCKED_REASON}. The conditioned "
        "calculation exists and is checked against pycsep; it needs the grids.",
        "",
        "Per-window figures are in `consistency-power.json`.",
        "",
    ]
    return "\n".join(lines)


def write_report(report: dict[str, Any], out_dir: Path) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "consistency-power.json"
    json_path.write_text(json.dumps(report, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    md_path = out_dir / "consistency-power.md"
    md_path.write_text(render_markdown(report), encoding="utf-8")
    return json_path, md_path
