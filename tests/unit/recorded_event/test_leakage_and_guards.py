"""Nothing at or after ``t`` reaches the rate at ``t``; no real row at or after 1998 is scored.

The first half is the load-bearing rule of the repository applied to this engine, asserted on
bits. The second half is the calendar: every Californian benchmark catalogue holds largely the
same earthquakes, so the engine refuses a real row at or after 1998-01-01 whatever the dataset is
called (ADR-0078, decisions 1 and 2). The rows used for those refusals are doctored inputs to a
validator and are not data.
"""

from __future__ import annotations

import ast
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from rupture.domain.recorded_events import (
    WORKFLOW_READ_END,
    CompletenessCurve,
    LevelSteps,
    event_levels,
    event_raw_curve,
    level_steps,
)
from rupture.pipelines import recorded_event_checks as checks
from rupture.scoring.recorded_event import kernels
from rupture.scoring.recorded_event import model as model_module
from rupture.scoring.recorded_event.model import (
    plain_etas,
    probit_detection,
    recorded_event_etas_i,
    soft_recorded_event_etas_i,
)
from rupture.scoring.recorded_event.score import (
    Method,
    ReadLimitError,
    RecordedCatalogue,
    evaluate,
)
from rupture.scoring.recorded_event.synthetic import SyntheticCatalogue

from .conftest import SMALL, small_setup

REPO = Path(__file__).resolve().parents[3]
ENGINE = [
    *sorted((REPO / "src/rupture/scoring/recorded_event").glob("*.py")),
    REPO / "src/rupture/domain/recorded_events.py",
    REPO / "src/rupture/domain/completeness.py",
    REPO / "src/rupture/domain/fixed_blocks.py",
]
CHECKS = REPO / "src/rupture/pipelines/recorded_event_checks.py"
"""The command-line runner of the engine's checks. It may multiply matrices; it scores nothing."""
THESE_TESTS = sorted(Path(__file__).parent.glob("*.py"))
INSTANTS = 40


# ----------------------------------------------------------------- acceptance test 4
def _leakage_counts(
    cat: SyntheticCatalogue, instants: int, method: Method = "exact"
) -> dict[str, int]:
    """Delete, alter or append rows after random instants, for E0, E1 and E1s."""
    setup = cat.setup
    law, curve = setup.law, setup.curve
    rec = cat.as_recorded()

    def relevel(days: np.ndarray, bins: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        mags = law.m_ref + law.delta_m * bins
        return (
            event_levels(
                days,
                mags,
                curve=curve,
                m_ref=law.m_ref,
                delta_m=law.delta_m,
                max_level=law.top_level,
            ),
            event_raw_curve(days, mags, curve=curve, m_ref=law.m_ref),
        )

    def make_steps(days: np.ndarray, bins: np.ndarray, window: tuple[float, float]) -> LevelSteps:
        return level_steps(
            days,
            law.m_ref + law.delta_m * bins,
            curve=curve,
            m_ref=law.m_ref,
            delta_m=law.delta_m,
            window=window,
            max_level=law.top_level,
        )

    level, raw = relevel(rec.days, rec.bin_index)
    assert np.array_equal(level, rec.level), "the generator and the domain routine give one curve"
    base = RecordedCatalogue(
        days=rec.days,
        lon=rec.lon,
        lat=rec.lat,
        bin_index=rec.bin_index,
        level=level,
        raw_curve=raw,
        dataset=rec.dataset,
    )
    p = setup.parameters
    return checks.leakage_mismatches(
        base,
        relevel,
        make_steps,
        [plain_etas(p), recorded_event_etas_i(p), soft_recorded_event_etas_i(p)],
        law,
        setup.geometry,
        setup.window,
        instants=instants,
        seed=4,
        detection=probit_detection(CompletenessCurve(coefficients=curve, sigma=0.2)),
        options=replace(SMALL, method=method),
    )


MOVED = ("level", "thinning", "rate", "temporal_rate", "compensator")


@pytest.mark.parametrize("method", ["exact", "fast"])
@pytest.mark.parametrize("which", ["hard", "soft"])
def test_changing_rows_at_or_after_t_leaves_everything_before_t_bit_identical(
    which: str,
    method: Method,
    hard_catalogue: SyntheticCatalogue,
    soft_catalogue: SyntheticCatalogue,
) -> None:
    """Random instants on two catalogues; E0, E1 and E1s; delete, alter, append.

    The 200-instant run the specification asks for is in the committed evidence file
    (``numerical_checks.leakage``); this is the same routine on fewer instants.
    """
    counts = _leakage_counts(
        hard_catalogue if which == "hard" else soft_catalogue, INSTANTS, method
    )
    assert counts["instants"] == INSTANTS
    assert counts["compared_rates"] > 5_000
    assert counts["compared_compensators"] > 2_000
    for key in MOVED:
        assert counts[key] == 0, f"{key}: {counts}"


ELEMENTWISE = [
    "exp",
    "expm1",
    "log",
    "log10",
    "log1p",
    "power",
    "sin",
    "cos",
    "arcsin",
    "sinh",
    "cosh",
    "arcsinh",
    "arctan2",
    "hypot",
]


def _round_by_position(real: Callable[..., Any]) -> Callable[..., Any]:
    """``real``, its last digit moved by an amount set by the array's shape and the place in it."""

    def nudged(*args: Any, **kwargs: Any) -> Any:
        out = real(*args, **kwargs)
        if not isinstance(out, np.ndarray) or out.size < 2:
            return out
        steps = np.random.default_rng([out.size, *out.shape]).integers(-1, 2, out.shape)
        return np.where(steps == 0, out, np.nextafter(out, np.where(steps > 0, np.inf, -np.inf)))

    return nudged


@pytest.mark.parametrize("method", ["exact", "fast"])
@pytest.mark.parametrize("which", ["hard", "soft"])
def test_bit_identity_does_not_rest_on_how_a_machine_rounds(
    which: str,
    method: Method,
    hard_catalogue: SyntheticCatalogue,
    soft_catalogue: SyntheticCatalogue,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The same check on a machine made to round by position, the hardest case there can be.

    A processor may return another last digit for the same number at another place in an array or
    in an array of another length. Here every one does, in every elementwise function the engine
    and the curve call, so a value before ``t`` stays bit-identical only if each number met the
    same place in an array of the same shape. This holds or fails alike on every platform.
    """
    for name in ELEMENTWISE:
        monkeypatch.setattr(np, name, _round_by_position(getattr(np, name)))
    monkeypatch.setattr(kernels, "gammaincc", _round_by_position(kernels.gammaincc))
    detect = _round_by_position(model_module.ndtr)
    monkeypatch.setattr(model_module, "ndtr", lambda x: np.clip(detect(x), 0.0, 1.0))
    counts = _leakage_counts(hard_catalogue if which == "hard" else soft_catalogue, 12, method)
    assert counts["compared_rates"] > 1_000
    for key in MOVED:
        assert counts[key] == 0, f"{key}: {counts}"


PRODUCTS = {"dot", "vdot", "inner", "matmul", "matvec", "vecmat", "vecdot", "einsum"} | {
    "einsum_path",
    "tensordot",
    "multi_dot",
    "matrix_power",
    "linalg",
    "blas",
}
"""Names under which numpy or scipy hands an array to BLAS."""


def _matrix_products(tree: ast.AST) -> list[int]:
    """Lines with a matrix product, spelt as an operator, an attribute, a name or an import."""
    allowed = {
        id(node)
        for function in ast.walk(tree)
        if isinstance(function, ast.FunctionDef) and function.name == "near_boundary"
        for node in ast.walk(function)
    }
    lines = []
    for node in ast.walk(tree):
        if id(node) in allowed:
            continue
        operator = isinstance(node, ast.BinOp | ast.AugAssign) and isinstance(node.op, ast.MatMult)
        named = (isinstance(node, ast.Attribute) and node.attr in PRODUCTS) or (
            isinstance(node, ast.Name) and node.id in PRODUCTS
        )
        imported = isinstance(node, ast.Import | ast.ImportFrom) and any(
            PRODUCTS & set(name.split("."))
            for name in (getattr(node, "module", None) or "", *(a.name for a in node.names))
        )
        if operator or named or imported:
            lines.append(node.lineno)
    return sorted(set(lines))


@pytest.mark.parametrize("path", ENGINE, ids=lambda p: p.name)
def test_no_rate_or_weight_goes_through_a_matrix_product(path: Path) -> None:
    """BLAS rounds a row by its place among the rows, and no patch above can reach it.

    That was the cause of the failure on Linux: the detection weights were one matrix product
    over all rows. The one product left decides whether a row lies on the region's edge.
    """
    assert _matrix_products(ast.parse(path.read_text())) == []


@pytest.mark.parametrize(
    "line",
    [
        "c = a @ b",
        "a @= b",
        "c = a.dot(b)",
        "c = np.matmul(a, b)",
        "c = np.einsum('ij,j', a, b)",
        "c = np.inner(a, b)",
        "c = np.vdot(a, b)",
        "c = np.tensordot(a, b, 1)",
        "c = np.linalg.multi_dot([a, b])",
        "from numpy import inner as product",
        "from scipy.linalg.blas import dgemv",
    ],
)
def test_the_product_guard_sees_every_spelling(line: str) -> None:
    assert _matrix_products(ast.parse(line)) == [1]


def test_the_leakage_check_can_fail() -> None:
    """A check that cannot fail proves nothing: hand it a level routine that looks ahead."""
    setup = small_setup("soft", sigma=0.2)
    from .conftest import draw  # noqa: PLC0415

    cat = draw(setup, 2, min_below_curve=5)
    law, curve = setup.law, setup.curve
    rec = cat.as_recorded()

    def leaky(days: np.ndarray, bins: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        mags = law.m_ref + law.delta_m * bins
        level = event_levels(
            days, mags, curve=curve, m_ref=law.m_ref, delta_m=law.delta_m, max_level=law.top_level
        )
        raw = event_raw_curve(days, mags, curve=curve, m_ref=law.m_ref)
        # Rows below the reference take a value that depends on how many rows follow them. Their
        # level is still 0, so the engine cannot see anything wrong: only the check can.
        ahead = law.m_ref - 0.3 * (days.size - np.arange(days.size)) / days.size
        return level, np.where(raw < law.m_ref, ahead, raw)

    def make_steps(days: np.ndarray, bins: np.ndarray, window: tuple[float, float]) -> LevelSteps:
        return level_steps(
            days,
            law.m_ref + law.delta_m * bins,
            curve=curve,
            m_ref=law.m_ref,
            delta_m=law.delta_m,
            window=window,
            max_level=law.top_level,
        )

    level, raw = leaky(rec.days, rec.bin_index)
    base = RecordedCatalogue(
        days=rec.days,
        lon=rec.lon,
        lat=rec.lat,
        bin_index=rec.bin_index,
        level=level,
        raw_curve=raw,
        dataset=rec.dataset,
    )
    counts = checks.leakage_mismatches(
        base,
        leaky,
        make_steps,
        [soft_recorded_event_etas_i(setup.parameters)],
        law,
        setup.geometry,
        setup.window,
        instants=10,
        seed=5,
        detection=probit_detection(CompletenessCurve(coefficients=curve, sigma=0.2)),
        options=SMALL,
    )
    assert counts["rate"] > 0
    assert counts["compensator"] > 0
    assert counts["largest_ulp"] > 1_000_000, "a look-ahead is not a rounding difference"


# ----------------------------------------------------------------- the calendar
def _doctored(
    dataset: str, *, origin: datetime, read_before: datetime, days: list[float]
) -> RecordedCatalogue:
    n = len(days)
    return RecordedCatalogue(
        days=np.asarray(days, dtype=np.float64),
        lon=np.full(n, 2.0),
        lat=np.full(n, 3.0),
        bin_index=np.zeros(n, dtype=np.int64),
        level=np.zeros(n, dtype=np.int64),
        dataset=dataset,
        origin=origin,
        read_before=read_before,
    )


NAIVE = datetime(1990, 1, 1)  # noqa: DTZ001 - a naive timestamp is the thing being refused
REAL_NAMES = ["ComCat_25", "SCEDC_20", "SCEDC_25", "SCEDC_30", "WHITE_06", "a-name-nobody-declared"]


@pytest.mark.parametrize("dataset", REAL_NAMES)
def test_no_real_catalogue_may_claim_a_read_past_1998(dataset: str) -> None:
    origin = datetime(1997, 12, 1, tzinfo=UTC)
    with pytest.raises(ReadLimitError, match="past the limit"):
        _doctored(
            dataset,
            origin=origin,
            read_before=WORKFLOW_READ_END + timedelta(seconds=1),
            days=[1.0],
        )
    with pytest.raises(ReadLimitError, match="past the limit"):
        _doctored(dataset, origin=origin, read_before=datetime(2007, 1, 1, tzinfo=UTC), days=[1.0])


@pytest.mark.parametrize("dataset", REAL_NAMES)
def test_a_real_row_at_the_cut_is_refused_at_construction(dataset: str) -> None:
    origin = datetime(1997, 12, 1, tzinfo=UTC)
    with pytest.raises(ReadLimitError, match="holds a row at or after"):
        _doctored(dataset, origin=origin, read_before=WORKFLOW_READ_END, days=[1.0, 31.0])
    ok = _doctored(dataset, origin=origin, read_before=WORKFLOW_READ_END, days=[1.0, 30.999])
    assert len(ok) == 2
    assert not ok.synthetic


@pytest.mark.parametrize("dataset", REAL_NAMES)
def test_a_scoring_window_ending_after_1998_returns_no_number(dataset: str) -> None:
    """Acceptance tests 3 and 6 at the engine: the validation period cannot be scored here."""
    setup = small_setup()
    origin = datetime(1997, 12, 1, tzinfo=UTC)
    cat = _doctored(dataset, origin=origin, read_before=WORKFLOW_READ_END, days=[1.0, 20.0])
    flat = LevelSteps(edges=np.array([0.0, 40.0]), level=np.array([0]))
    model = plain_etas(setup.parameters)
    with pytest.raises(ReadLimitError, match="no number is returned"):
        evaluate(model, cat, setup.law, flat, setup.geometry, [(0.0, 32.0)], options=SMALL)
    with pytest.raises(ReadLimitError, match="no number is returned"):
        evaluate(model, cat, setup.law, flat, setup.geometry, [(0.0, 31.0 + 1e-6)], options=SMALL)
    table = evaluate(model, cat, setup.law, flat, setup.geometry, [(0.0, 31.0)], options=SMALL)
    assert table.n_targets == 2  # a window that ends exactly at the limit is half-open and allowed


def test_a_catalogue_is_either_synthetic_or_dated_never_both_or_neither() -> None:
    origin = datetime(1990, 1, 1, tzinfo=UTC)
    with pytest.raises(ValueError, match="must state its origin"):
        RecordedCatalogue(
            days=np.array([1.0]),
            lon=np.array([2.0]),
            lat=np.array([3.0]),
            bin_index=np.array([0]),
            level=np.array([0]),
            dataset="ComCat_25",
        )
    with pytest.raises(ValueError, match="has no calendar"):
        _doctored("SYNTHETIC-x", origin=origin, read_before=WORKFLOW_READ_END, days=[1.0])
    with pytest.raises(ValueError, match="timezone-aware"):
        _doctored("ComCat_25", origin=NAIVE, read_before=WORKFLOW_READ_END, days=[1.0])
    with pytest.raises(ValueError, match="only a SYNTHETIC catalogue"):
        RecordedCatalogue(
            days=np.array([1.0]),
            lon=np.array([2.0]),
            lat=np.array([3.0]),
            bin_index=np.array([0]),
            level=np.array([0]),
            dataset="ComCat_25",
            origin=origin,
            read_before=WORKFLOW_READ_END,
            recorded=np.array([False]),
        )
    with pytest.raises(ValueError, match="time order"):
        RecordedCatalogue(
            days=np.array([2.0, 1.0]),
            lon=np.zeros(2),
            lat=np.zeros(2),
            bin_index=np.zeros(2, dtype=np.int64),
            level=np.zeros(2, dtype=np.int64),
            dataset="SYNTHETIC-x",
        )


def test_the_read_limit_is_the_start_of_the_validation_period() -> None:
    assert datetime(1998, 1, 1, tzinfo=UTC) == WORKFLOW_READ_END


# ----------------------------------------------------------------- what the code may touch
FORBIDDEN_TEXT = (
    "fixtures/forecasting",
    "fixtures.forecasting",
    "earthquakenpp",
    "EarthquakeNpp",
    "read_csv",
    ".csv",
    "comcat-california",
)


def _strings_and_names(tree: ast.AST) -> list[str]:
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            found.append(node.value)
        elif isinstance(node, ast.Name):
            found.append(node.id)
        elif isinstance(node, ast.Attribute):
            found.append(node.attr)
        elif isinstance(node, ast.ImportFrom):
            found.append(node.module or "")
            found.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.Import):
            found.extend(alias.name for alias in node.names)
    return found


def _without_docstrings(tree: ast.Module) -> ast.Module:
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                node.body = node.body[1:] or [ast.Pass()]
    return tree


@pytest.mark.parametrize("path", [*ENGINE, CHECKS, *THESE_TESTS], ids=lambda p: p.name)
def test_no_engine_module_or_test_reads_a_benchmark_file_or_the_2018_fixture(path: Path) -> None:
    """The ADR-0066 fixture is Californian 2018-2019 and is out of bounds here."""
    tree = _without_docstrings(ast.parse(path.read_text()))
    hits = [
        (text, bad)
        for text in _strings_and_names(tree)
        for bad in FORBIDDEN_TEXT
        if bad.lower() in text.lower() and "FORBIDDEN_TEXT" not in text
    ]
    if path.name == Path(__file__).name:
        hits = [h for h in hits if h[0] not in FORBIDDEN_TEXT]
    assert hits == []


@pytest.mark.parametrize("path", [*ENGINE, CHECKS], ids=lambda p: p.name)
def test_the_engine_imports_only_domain_numpy_and_scipy(path: Path) -> None:
    allowed_rupture = ("rupture.domain", "rupture.scoring.recorded_event")
    allowed_third = {"numpy", "scipy", "pydantic"}
    stdlib = {
        "__future__",
        "argparse",
        "collections",
        "dataclasses",
        "datetime",
        "enum",
        "functools",
        "hashlib",
        "json",
        "math",
        "pathlib",
        "sys",
        "time",
        "typing",
    }
    for node in ast.walk(ast.parse(path.read_text())):
        modules: list[str] = []
        if isinstance(node, ast.ImportFrom):
            modules = [node.module or ""]
        elif isinstance(node, ast.Import):
            modules = [alias.name for alias in node.names]
        for module in modules:
            root = module.split(".")[0]
            if root == "rupture":
                assert module.startswith(allowed_rupture), f"{path.name} imports {module}"
            else:
                assert root in allowed_third | stdlib, f"{path.name} imports {module}"


@pytest.mark.parametrize("path", [*ENGINE, CHECKS], ids=lambda p: p.name)
def test_nothing_in_the_engine_is_called_a_likelihood(path: Path) -> None:
    """The score is not an ETAS-I likelihood (ADR-0073 refuses one), and no name may suggest it."""
    for node in ast.walk(ast.parse(path.read_text())):
        names: list[str] = []
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            names = [node.name]
        elif isinstance(node, ast.Assign):
            names = [t.id for t in node.targets if isinstance(t, ast.Name)]
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names = [node.target.id]
        elif isinstance(node, ast.arg):
            names = [node.arg]
        for name in names:
            assert "likelihood" not in name.lower(), f"{path.name}: {name}"
