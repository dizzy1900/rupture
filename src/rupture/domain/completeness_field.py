"""Spatial magnitude of completeness: Mc(x) on a time window, not Mc(t) and not Mc(x, t).

ADR-0060 says completeness is a field with uncertainty, Mc(x, t). Helmstetter Mc(t) already
lives in :mod:`rupture.domain.completeness`. This module is the *spatial* product: a coarse
grid of cells, each of which either carries a named-estimator Mc or is explicitly unknown
(``mc=None``). It is not a space-time cube. :mod:`rupture.domain.completeness_xt` combines the two
into Mc(x, t), and :mod:`rupture.pipelines.completeness_field` estimates the cells (ADR-0074).

``lon`` / ``lat`` on a cell are the **south-west corner** (the cell origin), not the centre.
The cell covers ``[lon, lon + cell_size_deg)`` by ``[lat, lat + cell_size_deg)``. That is the
unambiguous convention for a regular lon/lat grid; a centre would require the reader to
reconstruct the origin.

A cell with too few events has ``mc=None``. Unknown is null, never a guessed Mc.

**Two counts, because an adaptive estimator reads outside its cell.** ``n_events`` counts what
fell *in* the cell. An estimator that borrows the nearest N events from a circle around the cell
centre records that circle in ``n_neighbourhood`` and ``neighbourhood_radius_km``; the radius, not
``cell_size_deg``, is the spatial resolution of such a field. Both are None for an estimator that
used only the events in the cell. A null cell says why in ``unknown_reason``.

``McMethod`` lives here because the field product and the scalar :class:`CompletenessEstimate`
share it; import it from :mod:`rupture.domain`, which exports it with both.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import Field, model_validator

from rupture.domain.common import RuptureModel, UTCDatetime

LOWEST_MC = -2.0
"""The smallest Mw an :class:`~rupture.domain.event.Event` may carry. A dense local catalogue can be
complete below magnitude 0."""


class McMethod(StrEnum):
    """Completeness-magnitude estimators rupture reports."""

    MAXIMUM_CURVATURE = "maximum_curvature"  # Wiemer & Wyss 2000; +0.2 per Woessner & Wiemer 2005
    B_VALUE_STABILITY = "b_value_stability"  # Cao & Gao 2002
    MC_KS = "mc_ks"  # Mizrahi et al. 2021 (etas package cross-check)


class UnknownMcReason(StrEnum):
    """Why a cell carries no Mc. The three call for different remedies, so they are kept apart."""

    TOO_FEW_EVENTS = "too_few_events"
    """The estimator had fewer events than its declared minimum."""

    METHOD_REFUSED = "method_refused"
    """Enough events, but the named estimator found no Mc, or found one too rarely on resampling."""

    AT_CATALOGUE_FLOOR = "at_catalogue_floor"
    """The estimate sits at the smallest magnitude the catalogue was cut to. Completeness is then
    at or below the cut and the catalogue cannot say where: the number is a fact about the query."""


class CompletenessCell(RuptureModel):
    """One grid cell of a spatial completeness field.

    ``lon`` and ``lat`` are the south-west corner of the cell (the origin). ``mc`` is the
    estimate from ``method`` or ``None`` when the cell is unknown. ``n_events`` is the number
    of earthquakes with homogenised Mw that fell in the cell and were offered to the estimator;
    events without Mw are excluded from this count and tallied on the parent field's notes.
    ``n_neighbourhood`` and ``neighbourhood_radius_km`` are set together, by estimators that read
    a neighbourhood wider than the cell.
    """

    lon: float = Field(
        ge=-180.0, le=180.0, description="South-west corner longitude (cell origin)."
    )
    lat: float = Field(ge=-90.0, le=90.0, description="South-west corner latitude (cell origin).")
    mc: float | None = Field(
        default=None,
        ge=LOWEST_MC,
        le=9.0,
        description="Mc in this cell, or None when unknown (see unknown_reason).",
    )
    n_events: int = Field(ge=0, description="Earthquakes with homogenised Mw in this cell.")
    method: McMethod
    mc_low: float | None = Field(
        default=None,
        ge=LOWEST_MC,
        le=9.0,
        description="Lower end of an optional interval; None when no interval is claimed.",
    )
    mc_high: float | None = Field(
        default=None,
        ge=LOWEST_MC,
        le=9.0,
        description="Upper end of an optional interval; None when no interval is claimed.",
    )

    n_neighbourhood: int | None = Field(
        default=None,
        ge=0,
        description=(
            "Events the estimator read, when it borrowed from a neighbourhood around the cell "
            "centre; None when it used only the events in the cell."
        ),
    )
    neighbourhood_radius_km: float | None = Field(
        default=None,
        ge=0.0,
        description=(
            "Distance from the cell centre to the farthest event read: the resolution of this "
            "estimate. None when no neighbourhood was used."
        ),
    )
    unknown_reason: UnknownMcReason | None = Field(
        default=None, description="Why mc is None; None when mc is known or no reason was recorded."
    )

    @model_validator(mode="after")
    def _unknown_is_null(self) -> CompletenessCell:
        if (self.n_neighbourhood is None) != (self.neighbourhood_radius_km is None):
            msg = "n_neighbourhood and neighbourhood_radius_km must both be set or both be None"
            raise ValueError(msg)
        n_read = self.n_events if self.n_neighbourhood is None else self.n_neighbourhood
        if n_read == 0 and self.mc is not None:
            msg = "a cell with no events cannot have an Mc"
            raise ValueError(msg)
        if self.mc is not None and self.unknown_reason is not None:
            msg = "a cell with an Mc cannot carry an unknown_reason"
            raise ValueError(msg)
        if self.mc is None and (self.mc_low is not None or self.mc_high is not None):
            msg = "unknown Mc cannot carry an interval"
            raise ValueError(msg)
        if (self.mc_low is None) != (self.mc_high is None):
            msg = "mc_low and mc_high must both be set or both be None"
            raise ValueError(msg)
        if self.mc_low is not None and self.mc_high is not None and self.mc_low > self.mc_high:
            msg = "mc_low must be <= mc_high"
            raise ValueError(msg)
        if (
            self.mc is not None
            and self.mc_low is not None
            and self.mc_high is not None
            and not self.mc_low <= self.mc <= self.mc_high
        ):
            msg = "the interval [mc_low, mc_high] must contain mc"
            raise ValueError(msg)
        return self


class CompletenessField(RuptureModel):
    """Mc(x) on a declared time window: a grid, an estimator, and a provenance trail.

    ``is_scalar_only`` is the ADR-0060 label: True means this object is a degenerate stand-in
    for a scalar CompletenessEstimate, not a spatial field, and must not be silently read as
    Mc(x). Estimators that actually bin space set it False even when every cell is unknown.
    """

    region_id: str | None = None
    cell_size_deg: float = Field(gt=0.0)
    cells: tuple[CompletenessCell, ...] = ()
    estimator: str = Field(min_length=1, description="Named Mc estimator used for every cell.")
    window_start: UTCDatetime
    window_end: UTCDatetime
    computed_at: UTCDatetime
    notes: str | None = Field(
        default=None,
        description="Provenance and exclusions (events without Mw, cutoff, circularity caveat).",
    )
    is_scalar_only: bool = False

    @model_validator(mode="after")
    def _window_and_cells(self) -> CompletenessField:
        # Windows are half-open [start, end) throughout rupture, so start == end is empty and an
        # Mc estimated on an empty window is not an estimate.
        if self.window_start >= self.window_end:
            msg = "window_start must be strictly before window_end (the window is [start, end))"
            raise ValueError(msg)
        origins = [(cell.lon, cell.lat) for cell in self.cells]
        if len(origins) != len(set(origins)):
            msg = "two cells share an origin; a field has one Mc per cell"
            raise ValueError(msg)
        return self

    def cell_at(self, longitude: float, latitude: float) -> CompletenessCell | None:
        """The cell containing a point (cells are half-open), or None off the grid."""
        for cell in self.cells:
            # rounding makes adjacent cells meet exactly: neither a gap nor a double hit
            if (
                0.0 <= round(longitude - cell.lon, 9) < self.cell_size_deg
                and 0.0 <= round(latitude - cell.lat, 9) < self.cell_size_deg
            ):
                return cell
        return None
