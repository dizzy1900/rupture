"""Metrics the registry will not compute, and the published result each one produced.

ADR-0055 decision 6. These are functions rather than a documentation list because a rule that
lives only in prose gets rediscovered by the next person to reach for ``sklearn.metrics``. Calling
one raises and hands back the citation, which is cheaper than reviewing the paper that used it.

Nobody has to call them, so ADR-0095 adds the other direction: :func:`metrics_named`,
:func:`metrics_in_payload` and :func:`metrics_claimed_in_text` find a refused metric in a
registration, a result file or a report, and ``validate-prereg`` fails on it. They read names. What
a metric *does* is asked by :mod:`rupture.scoring.metric_probe`.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator
from typing import Any, NoReturn

from rupture.scoring.errors import RefusedMetricError

REFUSED: dict[str, str] = {
    "auc": (
        "AUC or accuracy on imbalanced grid cells. Jover-Alfaro et al. (2026, `negative-result`) "
        "replicated a published Random Forest at 97.97 % accuracy and watched it fall to 21-24 % "
        "under walk-forward validation against a 27.69 % baseline, and to 16 % cross-region. "
        "DeVries et al. (2018, doi 10.1038/s41586-018-0438-y) reported AUC 0.849 on aftershock "
        "location and was matched by a two-parameter logistic regression at AUC 0.85 (Mignan & "
        "Broccardo 2019, doi 10.1038/s41586-019-1582-8; Meade et al. reply doi "
        "10.1038/s41586-019-1583-7) -- `rebutted`, and never cited here without that reply. "
        "For a spatial claim use the area skill score, which weights by events on one axis and "
        "by the reference measure on the other."
    ),
    "accuracy": "@auc (the same refusal, the same replication)",
    "f1": "@auc (the same refusal: it has no baseline in it)",
    "rmse": (
        "RMSE or MAE on power-law targets. Magnitudes and moments are heavy-tailed, so a squared "
        "or absolute error is dominated by the few events anyone cares about predicting and is "
        "minimised by predicting the mean. Score a distribution, not a point."
    ),
    "mae": "@rmse (the same refusal)",
    "parimutuel": (
        "The parimutuel gambling score is improper: a forecaster can raise its expected score by "
        "stating something other than its true belief."
    ),
    "random_split": (
        "Any split that is not chronological (ADR-0022 rule 3). A random split over a clustered "
        "catalogue puts an aftershock in train and its mainshock in test."
    ),
}


USE_INSTEAD = (
    "Use a score measured against the baseline: information gain per event over ETAS for a rate, "
    "or probability gain at a declared alarm fraction, or the area skill score, against a "
    "clustering-aware reference for an alarm (ADR-0095)."
)

_NAMES: dict[str, re.Pattern[str]] = {
    "auc": re.compile(
        r"\b(?:(?:pr|roc)?au(?:c|cs|roc|prc|cpr|croc)|roc|a u c|receiver operating"
        r"|area under (?:the )?(?:roc|curve|receiver|precision)|average precision)\b"
    ),
    "accuracy": re.compile(
        r"\b(?:accurac(?:y|ies)|specificity|true negatives?(?: rate)?"
        r"|(?:fraction|share|proportion|percent|percentage|pct)(?: of)?(?: \w+){0,3}?"
        r" correct(?:ly)?"
        r"|correct (?:rate|fraction|share))\b"
    ),
    "f1": re.compile(r"\b(?:f ?1|f ?1 ?scores?|f scores?|f measure)\b"),
    "rmse": re.compile(r"\b(?:rmse|mse|root mean squared? error|mean squared? error)\b"),
    "mae": re.compile(r"\b(?:mae|mean abs(?:olute)? error)\b"),
    "parimutuel": re.compile(r"\bparimutuel\b"),
    "random_split": re.compile(
        r"\b(?:random(?:ly)? (?:train test )?(?:split|folds?)|shuffled? split|k ?folds?)\b"
    ),
}
_LABEL_LENGTH = 80
"""A string in a payload up to this long may be a metric's name; a longer one is prose."""
_NUMBER = re.compile(r"(?<![\w.])(?:[01]?\.\d+|\d+(?:\.\d+)?\s?(?:%|per\s?cent))", re.IGNORECASE)
_NOTHING = frozenset(  # words that name no fitted reference
    {
        "a",
        "against",
        "an",
        "and",
        "any",
        "applicable",
        "baseline",
        "chance",
        "coin",
        "constant",
        "class",
        "classifier",
        "flip",
        "forecast",
        "guess",
        "guessing",
        "majority",
        "model",
        "n",
        "na",
        "naive",
        "no",
        "none",
        "not",
        "nothing",
        "null",
        "of",
        "only",
        "or",
        "poisson",
        "random",
        "rate",
        "reference",
        "spatially",
        "stationary",
        "tbd",
        "the",
        "uniform",
        "uniformly",
        "unknown",
        "zero",
    }
)


def _words(text: str) -> str:
    """Lower-case words, one space apart, so that ``rocAUC``, ``roc_auc`` and ``ROC AUC`` agree."""
    plain = unicodedata.normalize("NFKC", text)
    plain = re.sub(r"(?<=[a-z0-9])(?=[A-Z][A-Za-z])", " ", plain).lower()
    return " ".join(re.findall(r"[a-z0-9]+", plain))


def metrics_named(text: str) -> tuple[str, ...]:
    """The refused metrics ``text`` names, for or against: a mention is enough."""
    words = _words(text)
    return tuple(name for name, pattern in _NAMES.items() if pattern.search(words))


def metrics_in_payload(payload: Any, at: str = "") -> Iterator[tuple[str, str]]:
    """``(where, metric)`` for each refused metric that a key or a short string names."""
    if isinstance(payload, dict):
        for key, value in payload.items():
            here = f"{at}.{key}".lstrip(".")
            for name in metrics_named(str(key)):
                yield here, name
            yield from metrics_in_payload(value, here)
    elif isinstance(payload, list):
        for i, value in enumerate(payload):
            yield from metrics_in_payload(value, f"{at}[{i}]")
    elif isinstance(payload, str) and len(payload) <= _LABEL_LENGTH:
        for name in metrics_named(payload):
            yield at, name


def metrics_claimed_in_text(text: str) -> Iterator[tuple[str, str]]:
    """``(sentence, metric)`` where a report gives a refused metric a value.

    Naming one without a number is allowed, because a report may say that it does not use it. So is
    a paragraph that cites a doi: the published values of other people's work are quoted that way.
    """
    for paragraph in re.split(r"\n\s*\n", text):
        if re.search(r"\bdoi\b", paragraph, re.IGNORECASE):
            continue
        for sentence in re.split(r"(?<=[.!?])\s+(?=\W*[A-Z])|\n(?=\s*[|*-])", paragraph):
            if not _NUMBER.search(sentence):
                continue
            for name in metrics_named(sentence):
                # A bare "F1" is this repository's forecast layer.
                if name != "f1" or re.search(r"f.?1?.?(?:score|measure)", sentence, re.IGNORECASE):
                    yield " ".join(sentence.split()), name


def names_no_baseline(reference: str) -> bool:
    """Whether a reference baseline says nothing, or only chance, a constant or a uniform rate."""
    return set(_words(reference).split()) <= _NOTHING


def reason_for(metric: str) -> str:
    """The full reason ``metric`` is refused, with any cross-reference resolved in place.

    An entry may point at another with ``@name``, and the pointer is expanded here rather than
    left for the reader to follow: a refusal that says only "see the other one" is a refusal
    somebody will override, because the argument is not in front of them at the moment they are
    deciding.
    """
    key = metric.strip().lower()
    entry = REFUSED.get(key)
    if entry is None:
        return (
            f"{metric!r} is not a registered scorer. Register it with its mandatory reference and "
            "its power calculation, or use one that is."
        )
    if entry.startswith("@"):
        target, _, note = entry[1:].partition(" ")
        return f"{REFUSED[target]} {note}".strip()
    return entry


def refuse(metric: str, **_: Any) -> NoReturn:
    """Raise with the reason ``metric`` is refused. Unknown names are refused too, by default."""
    msg = f"refused metric {metric!r}: {reason_for(metric)} {USE_INSTEAD}"
    raise RefusedMetricError(msg)


def auc(*_: Any, **__: Any) -> NoReturn:
    """Refused. Use :func:`rupture.scoring.molchan.area_skill_score`."""
    refuse("auc")


def accuracy(*_: Any, **__: Any) -> NoReturn:
    """Refused. See :func:`auc`."""
    refuse("accuracy")


def rmse(*_: Any, **__: Any) -> NoReturn:
    """Refused on power-law targets."""
    refuse("rmse")


def parimutuel(*_: Any, **__: Any) -> NoReturn:
    """Refused: improper scoring rule."""
    refuse("parimutuel")
