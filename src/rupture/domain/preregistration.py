"""A pre-registration is a frozen, committed declaration of what would count as being wrong.

ADR-0056: the file is the hypothesis; git ancestry is the timestamp. This module holds the
schema only. It imports nothing outside :mod:`rupture.domain`. Git, YAML discovery and the
gate live in :mod:`rupture.preregistration` and :mod:`rupture.validation.prereg` — not in
:mod:`rupture.scoring`, which import-linter restricts to domain.
"""

from __future__ import annotations

from datetime import timedelta
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import BeforeValidator, Field, model_validator

from rupture.domain.common import RuptureModel, UTCDatetime
from rupture.domain.forecast import parse_horizon
from rupture.domain.hypothesis import HypothesisArm


def _coerce_duration(value: object) -> object:
    """Accept the project's ``7d`` form as well as ISO-8601 timedeltas."""
    if isinstance(value, timedelta):
        return value
    if isinstance(value, str):
        stripped = value.strip()
        try:
            return parse_horizon(stripped)
        except ValueError:
            return stripped
    return value


Duration = Annotated[timedelta, BeforeValidator(_coerce_duration)]


class StatisticalPower(RuptureModel):
    """The power the design claims against a named alternative, written before any result.

    A p-value without this is not a finding (ADR-0055 decision 4). The alternative is named
    here rather than inferred later from a result that happened to look good.
    """

    alpha: float = Field(gt=0.0, lt=1.0, description="Type I error of the planned test.")
    target_power: float = Field(gt=0.0, lt=1.0, description="Power the design is sized for.")
    effect: str = Field(
        min_length=1,
        description=(
            "Named alternative the test is powered against, e.g. "
            "'probability gain G=2 against the clustering-aware reference'."
        ),
    )


class AlarmRun(RuptureModel):
    """The scoring run an ``alarm_set`` registration fixes, in a form a program can compare.

    ``scoring_rule`` and ``reference_baseline`` are prose, so a score can be checked against them
    only by a reader. These fields are what ``rupture.pipelines.experiment`` compares instead.
    """

    alarm_model_id: str = Field(min_length=1)
    alarm_model_version: str = Field(min_length=1)
    issue_time: UTCDatetime = Field(description="When the alarm window opens.")
    reference_model_id: str = Field(min_length=1, description="e.g. 'etas-mizrahi'.")
    catalog: str = Field(
        min_length=1,
        description=(
            "Repository-relative path of the catalogue the targets are read from. Its ancestry is "
            "checked with test_data_paths, whether or not it is repeated there."
        ),
    )
    n_simulations: int = Field(ge=1)
    seed: int = Field(ge=0)


OPEN_FIELD = "<<"
"""How a draft marks a choice nobody has made. A registration that still holds one is refused."""


class RateRun(RuptureModel):
    """A paired comparison of two calculated rate forecasts, in fields a program can compare.

    The simulated comparisons left all of this to prose (ADR-0072 decision 5). The runner refuses to
    score unless every field here is what it runs, and copies the block into the result. The fields
    that change the forecast and have no agreed value have no default either (ADR-0089).
    """

    model_id: str = Field(min_length=1, description="The model whose score comes first.")
    reference_model_id: str = Field(min_length=1, description="The model subtracted from it.")
    fit_cutoff: UTCDatetime = Field(description="The first fit uses only events before this.")
    refit: Literal["none", "yearly"]
    first_issue: UTCDatetime
    n_windows: int = Field(ge=1, description="Back-to-back windows, each one horizon long.")
    mc: float = Field(ge=-2.0, le=10.0)
    auxiliary_years: float = Field(gt=0.0)
    catalog_event_hash: str | None = Field(
        description="Hash of a catalogue that is not in git; null when every input is a named file."
    )
    catalog_content_hash: str | None = Field(
        description=(
            "``catalogue_content_hash`` of the same catalogue, which also covers magnitudes and "
            "places; the event hash covers ids and times only. Null when every input is a file."
        )
    )
    mc_t_offset: float | None = Field(
        description="Offset of an ETAS-I arm's Mc(t) law (ADR-0073); null when neither arm has one."
    )
    mc_t_decay: float | None = Field(
        description="Fall of Mc(t) per tenfold time since the mainshock; null like mc_t_offset."
    )
    count_method: Literal["calculated"] = Field(description="ADR-0077. Nothing is simulated.")
    background_parents: Literal["uniform", "smoothed"] = Field(
        description="Where the parents of background descendants are placed (ADR-0087, proposed)."
    )
    maximum_magnitude: float | Literal["unbounded"] = Field(
        description="Largest magnitude in the law, as a bin centre, or the word 'unbounded'."
    )
    max_branching_ratio: float = Field(
        gt=0.0,
        allow_inf_nan=False,
        description="A law whose branching ratio is not below this is refused; 1 is critical.",
    )
    max_horizon_branching_ratio: float = Field(
        gt=0.0,
        allow_inf_nan=False,
        description="Ceiling on direct offspring inside the horizon (ADR-0077 decision 4).",
    )
    judging_rule: str = Field(
        min_length=1,
        description=(
            "How the owner will read the result. Copied into it and never applied by the code: no "
            "interval method has passed calibration (ADR-0082)."
        ),
    )


class PrimaryMetric(StrEnum):
    """What a registration without a run block may be judged by (ADR-0095). Closed on purpose.

    Each one that claims skill is measured against the baseline, and its implementation passes
    :func:`rupture.scoring.metric_probe.probe`. Add one there, with that evidence, not by name.
    """

    INFORMATION_GAIN = "information_gain_per_event"
    PROBABILITY_GAIN = "probability_gain_at_declared_alarm_fraction"
    AREA_SKILL = "area_skill_score"
    NO_SKILL_CLAIM = "no_skill_claim"
    """An audit or a description. Its result may not be quoted as evidence of skill."""


class Preregistration(RuptureModel):
    """Committed experiment declaration (ADR-0056 decision 1). Frozen; extra fields forbidden."""

    experiment_id: str = Field(min_length=1)
    hypothesis: str = Field(
        min_length=1,
        description="The hypothesis in one sentence, written before any result exists.",
    )
    arm: HypothesisArm
    region_id: str = Field(min_length=1)
    magnitude_min: float = Field(ge=-2.0, le=10.0)
    magnitude_max: float = Field(ge=-2.0, le=10.0)
    magnitude_scale: str = Field(
        min_length=1,
        description=(
            "Named magnitude scale and authoritative catalogue, e.g. 'Mw (ANSS preferred)'."
        ),
    )
    lead_time: Duration
    horizon: Duration
    alarm_rate: float | None = Field(
        default=None,
        gt=0.0,
        le=1.0,
        description="Declared alarm fraction. Required when arm is AlarmSet (ADR-0056).",
    )
    alarm_run: AlarmRun | None = Field(
        default=None,
        description=(
            "The run in comparable fields. Optional only because registrations frozen before "
            "2026-12-24 lack it; `rupture alarm score` refuses a registration without it."
        ),
    )
    rate_run: RateRun | None = Field(
        default=None,
        description=(
            "The paired run of a rate_forecast in comparable fields. Absent if frozen before "
            "2026-12-30; a comparison with calculated counts is refused without it."
        ),
    )
    primary_metric: PrimaryMetric | None = Field(
        default=None,
        description=(
            "The metric the claim is judged by, when no run block fixes the scorer. Absent if "
            "frozen before 2026-12-30; a new registration with neither is refused (ADR-0095)."
        ),
    )
    scoring_rule: str = Field(min_length=1)
    reference_baseline: str = Field(
        min_length=1,
        description="The reference the claim must beat (ADR-0059).",
    )
    as_of: UTCDatetime = Field(description="As-of instant for the evaluation vintage (ADR-0054).")
    data_vintage: str = Field(
        min_length=1,
        description="Prose description of the data vintage the experiment will be scored on.",
    )
    statistical_power: StatisticalPower
    failure_criterion: str = Field(
        min_length=1,
        description="What result would count as the hypothesis being wrong.",
    )
    test_data_paths: tuple[str, ...] = Field(
        description=(
            "Repository-relative paths whose introduction commits are C_D for the ancestry "
            "check (the DVC pointer, not the remote bytes). Empty if the test data does not "
            "exist yet (prospective); the ancestry check is then vacuous."
        ),
    )
    preregistration_commit: str | None = Field(
        default=None,
        description=(
            "Optional back-reference to the add-commit (C_P). The gate derives C_P from git and "
            "never writes this field; a registration cannot name its own add-commit, so it is "
            "normally absent. When present it must equal C_P or the gate fails."
        ),
    )

    @model_validator(mode="after")
    def _invariants(self) -> Self:
        if self.magnitude_min >= self.magnitude_max:
            msg = "magnitude_min must be strictly less than magnitude_max"
            raise ValueError(msg)
        if self.lead_time <= timedelta(0):
            msg = "lead_time must be positive"
            raise ValueError(msg)
        if self.horizon <= timedelta(0):
            msg = "horizon must be positive"
            raise ValueError(msg)
        if self.arm is HypothesisArm.ALARM_SET and self.alarm_rate is None:
            msg = "alarm_rate is required when arm is alarm_set"
            raise ValueError(msg)
        if self.alarm_run is not None and self.arm is not HypothesisArm.ALARM_SET:
            msg = "alarm_run is only meaningful when arm is alarm_set"
            raise ValueError(msg)
        if self.rate_run is not None and self.arm is not HypothesisArm.RATE_FORECAST:
            msg = "rate_run is only meaningful when arm is rate_forecast"
            raise ValueError(msg)
        if self.primary_metric is not None and (self.alarm_run or self.rate_run):
            msg = "leave primary_metric out: the run block already fixes the scorer and its metric"
            raise ValueError(msg)
        if OPEN_FIELD in self.model_dump_json():
            msg = f"a field still holds an open choice, marked {OPEN_FIELD!r}"
            raise ValueError(msg)
        run_paths = () if self.alarm_run is None else (self.alarm_run.catalog,)
        for path in (*self.test_data_paths, *run_paths):
            if not path or path.startswith("/") or ".." in path.split("/"):
                msg = f"data paths must be relative repository paths, got {path!r}"
                raise ValueError(msg)
        return self
