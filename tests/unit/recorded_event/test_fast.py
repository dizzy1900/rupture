"""The fast pass gives the exact pass's numbers (ADR-0088). SYNTHETIC catalogues only."""

from __future__ import annotations

import json
import math
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from rupture.domain.recorded_events import CompletenessCurve
from rupture.pipelines import recorded_event_fast_check as check
from rupture.pipelines.recorded_event_inputs import ScoringInputs
from rupture.scoring.recorded_event import fast
from rupture.scoring.recorded_event.geometry import RegionGeometry, kernel_mass_in_region
from rupture.scoring.recorded_event.kernels import EtasParameters, omori_density, omori_mass
from rupture.scoring.recorded_event.model import (
    plain_etas,
    probit_detection,
    recorded_event_etas_i,
    soft_recorded_event_etas_i,
)
from rupture.scoring.recorded_event.score import (
    NS_PER_DAY,
    Checkpoint,
    EngineOptions,
    EvaluationPaused,
    ScoreTable,
    evaluate,
)
from rupture.scoring.recorded_event.synthetic import TRUE_PARAMETERS, SyntheticCatalogue

from .conftest import ELEMENTWISE, SMALL, round_by_position

REPO = Path(__file__).resolve().parents[3]
SMALL_FAST = replace(SMALL, method="fast")
MODELS = [plain_etas, recorded_event_etas_i, soft_recorded_event_etas_i]
BOX = RegionGeometry(((0.0, 1.0), (4.0, 1.0), (4.0, 5.0), (0.0, 5.0)))


def _score(make, cat: SyntheticCatalogue, options: EngineOptions, windows=None, **kw) -> ScoreTable:
    s = cat.setup
    return evaluate(
        make(s.parameters),
        cat.as_recorded(),
        s.law,
        cat.steps(),
        s.geometry,
        windows or [s.window],
        detection=probit_detection(CompletenessCurve(coefficients=s.curve, sigma=0.2)),
        options=options,
        **kw,
    )


# ----------------------------------------------------------------- the mixture
@pytest.mark.parametrize("omega", [-0.6, -0.05, 0.0, 0.4, 0.95])
@pytest.mark.parametrize("log10_c", [-5.0, -2.5, 0.0])
@pytest.mark.parametrize("log10_tau", [1.0, 3.6, 6.0])
def test_the_mixture_is_the_omori_density_and_its_integral(
    omega: float, log10_c: float, log10_tau: float
) -> None:
    p = replace(TRUE_PARAMETERS, omega=omega, log10_c=log10_c, log10_tau=log10_tau)
    modes = fast.omori_modes(p)
    assert modes.largest_error < 1e-9
    assert np.all(modes.weight > 0.0)
    # Delays the constructor does not test itself on, short of where the density underflows.
    u = np.random.default_rng(1).uniform(0.0, 1.0, 200) ** 6 * min(600.0 * p.tau, 1e4)
    mixed = (np.exp(-modes.rate * u[:, None]) * modes.weight).sum(axis=1)
    assert np.max(np.abs(mixed / omori_density(p, u) - 1.0)) < 1e-9
    one = fast.swept_masses(
        np.array([2.0, 5.0]), np.array([5.0, 5.5]), np.array([1.5]), np.array([1.0]), modes
    )
    assert one == pytest.approx(omori_mass(p, [0.5, 3.5], [3.5, 4.0]), rel=1e-9, abs=1e-15)


def test_a_mixture_that_is_not_accurate_enough_is_refused(
    hard_catalogue: SyntheticCatalogue,
) -> None:
    with pytest.raises(fast.ModeError, match="off by"):
        fast.omori_modes(TRUE_PARAMETERS, step=1.0)
    with pytest.raises(fast.ModeError, match="exact method"):
        fast.omori_modes(replace(TRUE_PARAMETERS, omega=-0.99))
    with pytest.raises(fast.ModeError, match="past the mixture"):
        fast.swept_rates(
            np.array([int(2**18 * NS_PER_DAY)]),
            np.array([0]),
            np.array([1.0]),
            fast.omori_modes(TRUE_PARAMETERS),
        )
    with pytest.raises(fast.ModeError):
        _score(plain_etas, hard_catalogue, replace(SMALL_FAST, omori_step=1.0))


def test_the_sweeps_treat_ties_and_overlaps_as_the_exact_pass_does() -> None:
    modes = fast.omori_modes(TRUE_PARAMETERS)
    day = int(NS_PER_DAY)
    ns = np.array([day, 2 * day, 2 * day, 3 * day])
    rates = fast.swept_rates(ns, ns, np.array([1.0, 2.0, 4.0, 8.0]), modes)
    h1, h2 = omori_density(TRUE_PARAMETERS, [1.0, 2.0])
    assert rates == pytest.approx([0.0, h1, h1, h2 + 6.0 * h1], rel=1e-9)
    with pytest.raises(ValueError, match="must not overlap"):
        fast.swept_masses(
            np.array([0.0, 1.0]), np.array([2.0, 3.0]), np.array([0.0]), np.array([1.0]), modes
        )


# ----------------------------------------------------------------- the kernel mass
@pytest.mark.parametrize("radius", [6378.1, None])
def test_fast_kernel_mass_matches_the_exact_routine_everywhere(radius: float | None) -> None:
    """Inside, on the boundary, at corners, metres from an edge, and outside."""
    region = replace(BOX, earth_radius_km=radius)
    rng = np.random.default_rng(3)
    lon = np.concatenate((rng.uniform(-1.0, 5.0, 300), [0.0, 4.0, 2.0, 2.0, 1e-7, 4.0 - 1e-5]))
    lat = np.concatenate((rng.uniform(0.0, 6.0, 300), [1.0, 5.0, 1.0, 1.0 + 1e-6, 3.0, 2.0]))
    delta = np.exp(rng.uniform(-4.0, 6.0, lon.size))
    args = (lon, lat, delta, 0.6, region)
    exact = kernel_mass_in_region(*args, nodes=24, max_edge=0.025)
    quick = fast.fast_kernel_mass_in_region(*args, nodes=12, max_edge=0.05)
    away = np.ones(lon.size, dtype=bool)
    away[300:304] = False  # on an edge or a corner to rounding, where half the mass is a convention
    assert np.max(np.abs(quick - exact)[away]) < 1e-10
    assert np.all(np.isfinite(quick))


@pytest.mark.parametrize("nudged", [False, True])
def test_fast_kernel_mass_of_a_source_does_not_depend_on_later_ones(
    nudged: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Also with numpy made to round by position, which shows an array cut at the last source."""
    if nudged:
        for name in ELEMENTWISE:
            monkeypatch.setattr(np, name, round_by_position(getattr(np, name)))
    rng = np.random.default_rng(4)
    lon, lat = rng.uniform(0.0, 0.3, 700), rng.uniform(1.0, 5.0, 700)
    delta = np.exp(rng.uniform(-3.0, 4.0, 700))
    whole = fast.fast_kernel_mass_in_region(lon, lat, delta, 0.6, BOX, nodes=12, max_edge=0.05)
    for n in (1, 97, 256, 257, 600):
        part = fast.fast_kernel_mass_in_region(
            lon[:n], lat[:n], delta[:n], 0.6, BOX, nodes=12, max_edge=0.05
        )
        assert part.tobytes() == whole[:n].tobytes()


# ----------------------------------------------------------------- the whole pass
@pytest.mark.parametrize("make", MODELS)
@pytest.mark.parametrize("which", ["hard", "soft"])
def test_the_fast_pass_gives_the_exact_passs_numbers(
    make, which: str, hard_catalogue: SyntheticCatalogue, soft_catalogue: SyntheticCatalogue
) -> None:
    cat = hard_catalogue if which == "hard" else soft_catalogue
    lo, hi = cat.setup.window
    windows = [(lo, lo + 60.0), (lo + 70.0, hi)]
    exact, quick = (_score(make, cat, o, windows) for o in (SMALL, SMALL_FAST))
    assert np.array_equal(exact.target_row, quick.target_row)
    assert np.max(np.abs(exact.log_rate - quick.log_rate)) < 1e-11
    assert np.max(np.abs(exact.log_temporal_rate - quick.log_temporal_rate)) < 1e-9
    assert np.any(exact.exposure_by_level[:, 1:] > 0.0)
    gap = np.abs(exact.compensator_by_level() - quick.compensator_by_level())
    assert float(np.max(gap)) / exact.n_targets < 1e-10
    assert quick.max_source_weight == exact.max_source_weight


@pytest.mark.parametrize("make", MODELS)
def test_refining_the_fast_pass_moves_the_score_by_less_than_its_limit(
    make, soft_catalogue: SyntheticCatalogue
) -> None:
    fine_options = SMALL_FAST.refined()
    assert (fine_options.method, fine_options.omori_step) == ("fast", 0.5 * SMALL_FAST.omori_step)
    plain, fine = (_score(make, soft_catalogue, o) for o in (SMALL_FAST, fine_options))
    assert abs(plain.total() - fine.total()) / plain.n_targets < 1e-9


def test_the_method_is_checked_and_never_applies_a_distance_cut(
    hard_catalogue: SyntheticCatalogue,
) -> None:
    assert EngineOptions().method == "exact", "the reference stays the default"
    with pytest.raises(ValueError, match="unknown method"):
        EngineOptions(method="quick")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="distance cut"):
        _score(
            plain_etas,
            hard_catalogue,
            SMALL_FAST,
            mode="package-equivalence",
            package_area_km2=1.0,
        )


def test_a_paused_fast_pass_resumes_to_the_same_bits_and_shares_no_sums_with_the_exact_one(
    hard_catalogue: SyntheticCatalogue, tmp_path: Path
) -> None:
    options = replace(SMALL_FAST, target_block=2)  # enough blocks to pause between groups
    straight = _score(plain_etas, hard_catalogue, options)
    exact = _score(plain_etas, hard_catalogue, SMALL, checkpoint=Checkpoint(tmp_path, 1e9))
    pauses = 0
    while True:
        try:
            resumed = _score(
                plain_etas, hard_catalogue, options, checkpoint=Checkpoint(tmp_path, 0.0)
            )
            break
        except EvaluationPaused:
            pauses += 1
            assert pauses < 500
    assert pauses >= 1
    for name in ("log_rate", "log_temporal_rate", "exposure_by_level"):
        assert getattr(resumed, name).tobytes() == getattr(straight, name).tobytes()
    assert exact.log_temporal_rate.tobytes() != resumed.log_temporal_rate.tobytes()


# ----------------------------------------------------------------- the check command
def test_the_limits_are_the_declared_ones() -> None:
    assert (check.LOG_RATE_LIMIT, check.COMPENSATOR_LIMIT) == (1e-3, 1e-4)
    assert (check.REFINEMENT_LIMIT, check.RANDOM_TARGETS) == (1e-4, 1000)


def test_brute_force_agrees_with_the_engine_and_can_disagree(
    soft_catalogue: SyntheticCatalogue,
) -> None:
    cat, s = soft_catalogue, soft_catalogue.setup
    detection = probit_detection(CompletenessCurve(coefficients=s.curve, sigma=0.2))
    given = ScoringInputs(cat.as_recorded(), cat.steps(), detection, s.geometry)
    table = _score(soft_recorded_event_etas_i, cat, SMALL_FAST)
    model = soft_recorded_event_etas_i(s.parameters)
    brute = check.brute_force_log_rate(model, given, s.law, table.target_row)
    assert np.max(np.abs(brute - table.log_rate)) < 1e-10
    other: EtasParameters = s.parameters.replaced(log10_d=s.parameters.log10_d + 0.1)
    moved = check.brute_force_log_rate(
        soft_recorded_event_etas_i(other), given, s.law, table.target_row
    )
    assert np.max(np.abs(moved - table.log_rate)) > check.LOG_RATE_LIMIT


def test_unit_costs_are_positive_and_the_table_is_close() -> None:
    costs = check.unit_costs(repeats=1)
    assert costs["closed_form_nanoseconds"] > 0.0
    assert costs["table_nanoseconds"] > 0.0
    assert math.isfinite(costs["table_largest_error"])
    assert costs["table_largest_error"] < 1e-5


def test_combining_keeps_every_part_and_timing_and_refuses_a_part_given_twice(
    tmp_path: Path,
) -> None:
    files = []
    for name, body in (
        ("a", {"leakage": {"passed": True}}),
        ("b", {"processor_seconds": 1.0, "model": "E0"}),
        ("c", {"processor_seconds": 2.0, "model": "E0"}),
        ("d", {"refinement-E1": {"passed": False}}),
    ):
        files.append(tmp_path / f"{name}.json")
        files[-1].write_text(json.dumps(body))
    out = tmp_path / "all.json"
    assert check.main(["--combine", *map(str, files[:3]), "--out", str(out)]) == 0
    whole = json.loads(out.read_text())
    assert [t["processor_seconds"] for t in whole["timings"]] == [1.0, 2.0]
    assert whole["leakage"] == {"passed": True}
    assert check.main(["--combine", *map(str, files)]) == 1, "a failed part fails the whole"
    later = tmp_path / "e.json"
    later.write_text(json.dumps({"processor_seconds": 3.0, "model": "E0"}))
    longer = check.combine([out, later])
    assert [t["processor_seconds"] for t in longer["timings"]] == [1.0, 2.0, 3.0]
    for twice in ([files[0], files[0]], [files[1], files[1]], [out, files[1]]):
        with pytest.raises(ValueError, match="already given"):
            check.combine(twice)


def test_the_committed_evidence_meets_the_limits_and_the_gate() -> None:
    """S1(f) reads: under 120 s of processor time and under 8 GB, SCEDC_20 before 1998."""
    whole = json.loads((REPO / "docs/evidence/recorded_event_fast_path.json").read_text())
    checks = {k: v for k, v in whole.items() if isinstance(v, dict) and "passed" in v}
    assert set(checks) == {
        "leakage",
        *(f"{part}-{model}" for part in ("reference", "refinement") for model in ("E0", "E1")),
    }
    assert all(v["passed"] for v in checks.values())
    assert checks["leakage"]["label"] == "SYNTHETIC"
    full = [t for t in whole["timings"] if (t["dataset"], t["fold"]) == ("SCEDC_20", "training")]
    fast_ones = [t for t in full if t["method"] == "fast"]
    assert {t["model"] for t in fast_ones} == {"E0", "E1"}
    assert all(t["processor_seconds"] < 120.0 and t["peak_memory_gb"] < 8.0 for t in fast_ones)
    dated = [v for v in checks.values() if "dataset" in v] + whole["timings"]
    assert all(v["read_before"] <= "1998-01-01T00:00:00+00:00" for v in dated)
