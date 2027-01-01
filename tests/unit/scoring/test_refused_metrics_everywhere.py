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
    metrics_named_in_registration,
    names_no_baseline,
)

SRC = Path(__file__).resolve().parents[3] / "src" / "rupture"
ALLOWED = {
    ("scoring/refusals.py", "accuracy"),
    ("scoring/refusals.py", "auc"),
    ("scoring/refusals.py", "mae"),
    ("scoring/refusals.py", "parimutuel"),
    ("scoring/refusals.py", "random_split"),
    ("scoring/refusals.py", "rmse"),
    ("validation/alarm.py", "auc"),  # the gate that calls the refusals
    ("validation/alarm.py", "parimutuel"),
    ("validation/alarm.py", "rmse"),
    ("adapters/exposure/serac_export.py", "accuracy"),  # positional_accuracy_m, in metres
    ("scoring/recorded_event/score.py", "accuracy"),  # ``acc``, an accumulator
    ("validation/prereg.py", "mae"),  # the exemption for the same error
    # the error of an estimated completeness magnitude, not a forecast score
    ("pipelines/completeness_curve_synthetic.py", "mae"),
    ("pipelines/completeness_validation.py", "mae"),
    # P(F > O) between two groups of SYNTHETIC cases, printed beside the hit and false-alarm
    # shares as a description of an index; no claim is scored by it (docs/WAVEFORM_INDEX.md § 3)
    ("pipelines/waveform_null_judge.py", "auc"),
    # the published claim is an accuracy; the SYNTHETIC null is described in the same unit, with
    # balanced accuracy and the score of knowing nothing beside it, to show that plain accuracy
    # cannot tell a working method from none; no claim is scored by it (docs/TRAFFIC_LIGHT_NULL.md)
    ("pipelines/traffic_light_null_judge.py", "accuracy"),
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
        ("test_acc", "accuracy"),
        ("misclassification rate", "accuracy"),
        ("proportion of correctly labelled cells", "accuracy"),
        ("random split 80/20 into train and test", "random_split"),
        ("99 per cent correct", "accuracy"),
        ("99 % of cells called right", "accuracy"),
        ("auc1", "auc"),
        ("AUROCs", "auc"),
        ("AUPR", "auc"),
        ("macroF1", "f1"),
        ("fscore", "f1"),
        ("nrmse", "rmse"),
        ("RMSEs", "rmse"),
        ("rms_error", "rmse"),
        ("random 80/20 split", "random_split"),
        ("random stratified split", "random_split"),
        ("random cells held out", "random_split"),
        ("split at random", "random_split"),
        ("random hold-out", "random_split"),
        ("5-fold cross-validation", "random_split"),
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
        "A challenger improves the F1 rate forecast over ETAS",
        "in 5 % of schedules a correct model is rejected",
        "a matched random alarm set",
        "probability gain against a matched random alarm set on held-out windows",
        "a random alarm set, split by year",
        "random seeds, held-out years",
    ],
)
def test_legitimate_scores_and_ordinary_words_are_not_refused(text: str) -> None:
    assert metrics_named(text) == ()


def test_a_bare_f1_is_a_metric_as_a_key_and_the_forecast_layer_as_a_label() -> None:
    assert list(metrics_in_payload({"f1": 0.8})) == [("f1", "f1")]
    assert list(metrics_in_payload({"f1_baseline": 0.7})) == [("f1_baseline", "f1")]
    assert list(metrics_in_payload({"layer": "F1"})) == []
    assert metrics_named_in_registration("the F1 model score is 0.8") == ("f1",)
    assert metrics_named_in_registration("improves the F1 rate forecast") == ()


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
        ("| model | AUC |\n|---|---|\n| ours | 0.97 |", True),
        ("# AUC\n\nOurs is 0.97.", True),
        ("AUC by region:\n- Nepal: 0.97", True),
        ("We report AUC. It was 0.97.", True),
        ("RMSE of 2.31", True),
        ("AUC = 1", True),
        ("The AUC is .97", True),
        ("Accuracy: 98/100", True),
        ("- AUC is not used.\n- The gain is 0.11 nats.", False),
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
    "text",
    [
        "none",
        "N/A",
        "TBD",
        "random chance",
        "a uniform Poisson rate",
        "the majority class",
        "chance level",
        "a coin toss",
        "spatially homogeneous Poisson process",
        "constant rate per cell",
        "uniform rate over the region",
        "always predicts no event",
        "None: this is an audit",
        "no baseline is used",
        "random guessing (50 %)",
        "an empty map",
        "flat prior",
        "uniform rate per cell per day",
        "uniform over the polygon",
    ],
)
def test_a_reference_that_says_nothing_is_no_baseline(text: str) -> None:
    assert names_no_baseline(text)


@pytest.mark.parametrize(
    "text",
    [
        "No baseline is refitted: the published ETAS schedule",
        "None other than plain ETAS",
        "No simulated baseline: the calculated ETAS forecast",
        "etas-mizrahi",
        "a clustering-aware reference",
        "a random alarm set matched on rate",
    ],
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
