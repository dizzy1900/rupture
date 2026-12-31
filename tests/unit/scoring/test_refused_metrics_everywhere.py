"""Where a metric is read by name: the text rules, and every module under ``src/rupture``."""

from __future__ import annotations

import ast
from collections.abc import Iterator
from pathlib import Path

import pytest

from rupture.domain.preregistration import PrimaryMetric
from rupture.scoring.refusals import (
    metrics_claimed_in_text,
    metrics_in_payload,
    metrics_named,
    names_no_baseline,
)

SRC = Path(__file__).resolve().parents[3] / "src" / "rupture"
ALLOWED = {
    ("scoring/refusals.py", "accuracy"),
    ("scoring/refusals.py", "auc"),
    ("scoring/refusals.py", "f1"),
    ("scoring/refusals.py", "mae"),
    ("scoring/refusals.py", "parimutuel"),
    ("scoring/refusals.py", "random_split"),
    ("scoring/refusals.py", "rmse"),
    ("validation/alarm.py", "auc"),  # the gate that calls the refusals
    ("validation/alarm.py", "parimutuel"),
    ("validation/alarm.py", "rmse"),
    ("adapters/exposure/serac_export.py", "accuracy"),  # positional_accuracy_m, in metres
    ("adapters/groundmotion/bssa14.py", "f1"),  # a coefficient of the ground-motion model
    ("models/challengers/gridded/features.py", "f1"),  # a local variable
    # the error of an estimated completeness magnitude, not a forecast score
    ("pipelines/completeness_curve_synthetic.py", "mae"),
    ("pipelines/completeness_validation.py", "mae"),
}


@pytest.mark.parametrize(
    ("text", "metric"),
    [
        ("AUC over grid cells", "auc"),
        ("roc_auc", "auc"),
        ("rocAUC", "auc"),
        ("ROCAUC", "auc"),
        ("test AUCs", "auc"),
        ("average_precision", "auc"),
        ("the area under the receiver operating characteristic", "auc"),
        ("balancedAccuracy", "accuracy"),
        ("fraction of cells classified correctly", "accuracy"),
        ("percent_correct", "accuracy"),
        ("specificity", "accuracy"),
        ("f1", "f1"),
        ("F1-score", "f1"),
        ("RMSE of the next magnitude", "rmse"),
        ("mean_squared_error", "rmse"),
        ("mean absolute error", "mae"),
        ("parimutuel gambling score", "parimutuel"),
        ("random train/test split", "random_split"),
        ("5-fold: k-fold", "random_split"),
    ],
)
def test_a_refused_metric_is_found_in_its_usual_spellings(text: str, metric: str) -> None:
    assert metric in metrics_named(text)


@pytest.mark.parametrize(
    "text",
    [
        *(m.value for m in PrimaryMetric),
        "information gain in nats per target event (Rhoades et al. 2011)",
        "Molchan trajectory, area skill score, probability gain",
        "a random alarm set matched on alarm rate and spatial footprint",
        "f1f9915b8cee4b5fe4f5d273788c933c",
        "Brier skill score against the clock",
        "a correct law is rejected",
        "process, microcrack, aftershock",
        "mean_standard_error",
    ],
)
def test_legitimate_scores_and_ordinary_words_are_not_refused(text: str) -> None:
    assert metrics_named(text) == ()


def test_a_payload_is_searched_at_any_depth_in_keys_and_labels() -> None:
    payload = {"windows": [{"scores": {"cell_auc": 0.97}}, {"metric": "accuracy"}], "n": 3}
    assert list(metrics_in_payload(payload)) == [
        ("windows[0].scores.cell_auc", "auc"),
        ("windows[1].metric", "accuracy"),
    ]


@pytest.mark.parametrize(
    ("text", "refused"),
    [
        ("The model reaches an AUC of 0.97 in Nepal.", True),
        ("It is right in 99.5 % of cells. Accuracy is 99.5 %.", True),
        ("| model | AUC |\n|---|---|\n| ours, AUC | 0.97 |", True),
        ("The F1 score is 0.8.", True),
        ("No AUC is reported here.", False),
        ("DeVries et al. (doi 10.1038/s41586-018-0438-y) reported AUC 0.849.", False),
        ("The operational F1 baseline gained 0.11 nats per event.", False),
        ("Information gain is 0.11 nats per event.", False),
    ],
)
def test_a_report_may_name_a_refused_metric_but_not_give_it_a_value(
    text: str, refused: bool
) -> None:
    assert bool(list(metrics_claimed_in_text(text))) is refused


@pytest.mark.parametrize(
    "text", ["none", "N/A", "TBD", "random chance", "a uniform Poisson rate", "the majority class"]
)
def test_a_reference_that_says_nothing_is_no_baseline(text: str) -> None:
    assert names_no_baseline(text)


@pytest.mark.parametrize(
    "text", ["etas-mizrahi", "a clustering-aware reference", "a random alarm set matched on rate"]
)
def test_a_named_reference_is_a_baseline(text: str) -> None:
    assert not names_no_baseline(text)


def _identifiers(tree: ast.AST) -> Iterator[str]:
    """Names a module defines, imports, reads or uses as a key. Prose is not an identifier."""
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            yield node.name
        elif isinstance(node, ast.Name):
            yield node.id
        elif isinstance(node, ast.Attribute):
            yield node.attr
        elif isinstance(node, ast.arg | ast.keyword):
            yield node.arg or ""
        elif isinstance(node, ast.alias):
            yield node.name
        elif (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and node.value.replace("-", "_").isidentifier()
        ):
            yield node.value


def test_no_module_computes_or_writes_a_refused_metric() -> None:
    """The scoring paths are all in ``src/rupture``, so all of it is read (CONTRIBUTING, Path A)."""
    files = sorted(SRC.rglob("*.py"))
    assert len(files) > 200
    found: set[tuple[str, str]] = set()
    for path in files:
        rel = path.relative_to(SRC).as_posix()
        for name in _identifiers(ast.parse(path.read_text(encoding="utf-8"))):
            assert not name.startswith("sklearn"), f"{rel} imports {name}"
            found.update((rel, metric) for metric in metrics_named(name))
    assert found == ALLOWED
