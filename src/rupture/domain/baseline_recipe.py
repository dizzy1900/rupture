"""What a repaired ETAS baseline was fitted with, and what it was allowed to look at (ADR-0084).

A :class:`BaselineRecipe` is the output of one mechanical rule applied to the events before one
instant. It carries no wall-clock time and no catalogue id, so the same events give the same
bytes, which is what lets a test assert that nothing at or after the cutoff can change it.
"""

from __future__ import annotations

from typing import Literal, NoReturn, Self

from pydantic import Field, model_validator

from rupture.domain.common import RuptureModel, UTCDatetime

RECIPE_NAME = "era-aligned-v1"


class RecipeSwitches(RuptureModel):
    """The three repairs, separately switchable. All off is the published recipe."""

    era: bool = Field(description="E: targets start at T0. Off: every year is a target.")
    vintage: bool = Field(
        description="V: Mc is estimated before the cutoff. Off: the published Mc, estimated on "
        "data to 2026-08-01."
    )
    aligned: bool = Field(
        description="A: training cut, issuance cut and magnitude law share the edge Mc - 0.05. "
        "Off: events with mw >= Mc under a law that starts at Mc - 0.05."
    )

    @property
    def label(self) -> str:
        """``EVA`` with every repair that is off replaced by a dash; ``---`` is as published."""
        return "".join(
            letter if on else "-"
            for letter, on in (("E", self.era), ("V", self.vintage), ("A", self.aligned))
        )


class RuleConstants(RuptureModel):
    """Every constant of the rule. Changing one makes a different rule, not a new default."""

    bin_width: float = 0.1
    low_bins: int = 3
    reference_years: int = 10
    odds_ratio_limit: float = 0.75
    likelihood_ratio_limit: float = 7.0
    min_before: int = 10
    min_after: int = 50
    max_rounds: int = 6
    maxc_correction: float = 0.2
    stability_bins: int = 6
    min_events_b: int = 30
    target_fallback: float = 0.3
    auxiliary_years_without_split: float = 2.0


class EraSplit(RuptureModel):
    """One accepted split: events before ``start`` lack the lowest magnitudes."""

    start: UTCDatetime
    likelihood_ratio: float
    odds_ratio: float
    n_before: int
    n_before_low: int
    n_after: int
    n_after_low: int


class RecipeRound(RuptureModel):
    """One pass of the fixed point: the Mc the era test was run at, and the start it gave."""

    mc: float
    era_start: UTCDatetime | None


class DecidedInputs(RuptureModel):
    """The decided inputs of one baseline fit, from events strictly before ``design_cutoff``."""

    region_id: str
    design_cutoff: UTCDatetime
    constants: RuleConstants = RuleConstants()

    mc: float = Field(description="Completeness magnitude, as a bin centre.")
    mc_shift: float = Field(default=0.0, description="Added to the rule's Mc by a declared arm.")
    mc_source: str
    cut_edge: float = Field(description="Lowest magnitude admitted to the fit and the history.")
    law_edge: float = Field(description="Where the fitted magnitude law starts: mc - width/2.")
    era_start: UTCDatetime | None = Field(description="T0; None when every year is a target.")
    b_value: float | None
    b_uncertainty: float | None
    target_floor: float = Field(description="Lowest target bin an experiment may register.")
    target_source: str
    m_max: float | None = Field(
        default=None,
        description="Upper magnitude bin used at issuance. Outside the rule and outside the fit; "
        "None is the unbounded law. Shown with and without (ADR-0080 is proposed).",
    )

    splits: tuple[EraSplit, ...] = ()
    rounds: tuple[RecipeRound, ...] = ()
    input_event_digest: str = Field(description="sha256 over the events the rule read.")
    input_n_events: int = Field(ge=0)
    input_min_origin_time: UTCDatetime
    input_max_origin_time: UTCDatetime
    n_in_era_at_mc: int = Field(ge=0)
    n_before_era_at_mc: int = Field(ge=0)
    fullest_bin: float
    fullest_bin_margin: int | None = Field(
        description="Events by which the fullest bin leads the next. Small means Mc is fragile."
    )
    low_band_ratio: float | None = Field(
        description="Recorded over expected in the lowest three bins, against the slope above."
    )

    @model_validator(mode="after")
    def _reads_nothing_at_or_after_its_cutoff(self) -> Self:
        if self.input_max_origin_time >= self.design_cutoff:
            msg = (
                f"leakage: the recipe read an event at {self.input_max_origin_time.isoformat()}, "
                f"at or after its design cutoff {self.design_cutoff.isoformat()}"
            )
            raise ValueError(msg)
        if self.era_start is not None and self.era_start >= self.design_cutoff:
            msg = "the era start must precede the design cutoff"
            raise ValueError(msg)
        return self

    def _refuse_edges_unless(self, aligned: bool) -> None:
        if (abs(self.cut_edge - self.law_edge) < 1e-9) != aligned:
            msg = (
                f"cut edge {self.cut_edge} and law edge {self.law_edge} contradict "
                f"aligned={aligned}"
            )
            raise ValueError(msg)


class BaselineRecipe(DecidedInputs):
    """Version 1 (ADR-0084)."""

    name: Literal["era-aligned-v1"] = "era-aligned-v1"
    switches: RecipeSwitches

    @model_validator(mode="after")
    def _edges_follow_the_switch(self) -> Self:
        self._refuse_edges_unless(self.switches.aligned)
        return self


class BaselineRecipeV2(DecidedInputs):
    """Version 1's decisions, with the long-term map drawn from every recorded year (ADR-0090).

    A type and a name of its own, so neither version's recipe can be read as the other's. The two
    alarms repair nothing and change no number: they name what the rule is known to miss.

    It has no switches: version 2 is the full repair or nothing. Version 1's classes choose their
    behaviour by ``switches``, so handing them this recipe raises instead of issuing version 1's
    map under version 1's id (ADR-0094).
    """

    name: Literal["era-aligned-v2"] = "era-aligned-v2"
    map_events: Literal["every event at or above mc before the issue time"] = (
        "every event at or above mc before the issue time"
    )
    lowest_bin_alarm: UTCDatetime | None = Field(
        description="A later start the era test accepts on the lowest bin alone. Set: the era may "
        "still hold incomplete years."
    )
    recent_step_alarm: UTCDatetime | None = Field(
        description="A start three to nine years before the cutoff that the era test accepts with "
        "the 30 days after large events left out. Set: b may be worse than the published "
        "recipe's."
    )

    @property
    def switches(self) -> NoReturn:
        msg = "a version 2 recipe has no switches and no version 1 model: use EraAlignedV2ETAS"
        raise TypeError(msg)

    @model_validator(mode="after")
    def _is_the_full_repair(self) -> Self:
        self._refuse_edges_unless(aligned=True)
        return self
