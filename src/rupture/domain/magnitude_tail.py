"""Which magnitude law a region gets, and from what: the rule of ADR-0080 (proposed).

:func:`declare_tail` gives every region a mixture of tapered Gutenberg-Richter laws, one per
plate-boundary class inside its polygon, and lists the alternatives reported beside it. The law is
:mod:`rupture.domain.magnitude_law`; the corners, lengths and dated sources are
:mod:`rupture.domain.magnitude_tail_registry`.

A declaration is refused when any source it rests on is usable only after the fit cutoff. That
covers the sources and nothing else: the region polygons were drawn in 2026 around the earthquakes
being scored, and the rule itself was written in 2026. ADR-0080, "Hindsight and limits", says where
that matters.

No forecast uses this module yet.
"""

from __future__ import annotations

import json
import math
from datetime import datetime

import numpy as np
from pydantic import Field

from rupture.domain.common import RuptureModel, UTCDatetime, sha256_hex
from rupture.domain.magnitude_law import MagnitudeLaw, TaperComponent
from rupture.domain.magnitude_tail_registry import (
    ASSAM_1950_SHIFT,
    CLASS_CORNERS,
    REGION_TECTONICS,
    SOURCES,
    TailSource,
    TectonicClass,
    corner_of,
    events_per_km,
)
from rupture.domain.region import Region


class TailSourceLeakageError(ValueError):
    """A magnitude-tail value rests on a source that is not dated before the fit cutoff."""


class UnknownRegionTectonicsError(LookupError):
    """No plate-boundary class lengths are recorded for this region, or its polygon has changed."""


class TailSensitivityRow(RuptureModel):
    """What one declared law does to a fit: reported beside every forecast."""

    label: str
    kind: str
    is_primary: bool
    productivity_factor: float | None = Field(description="None where the expectation diverges.")
    branching_ratio: float | None
    exceedance: tuple[tuple[float, float], ...] = Field(
        description="(magnitude, P(M >= magnitude | M >= m_lower)) pairs."
    )


class TailDeclaration(RuptureModel):
    """The tail law for one region at one fit cutoff, with its alternatives and its sources.

    ``sources`` were all usable at ``fit_cutoff``. The region polygon is not dated.
    """

    region_id: str
    fit_cutoff: UTCDatetime
    primary: MagnitudeLaw
    alternatives: tuple[MagnitudeLaw, ...]
    sources: tuple[TailSource, ...]
    class_weights: tuple[tuple[TectonicClass, float], ...]
    unassigned_length_share: float = Field(
        ge=0.0, description="Share of step length in classes with no published corner; dropped."
    )

    def laws(self) -> tuple[MagnitudeLaw, ...]:
        return (self.primary, *self.alternatives)

    @property
    def largest_corner(self) -> float:
        """The largest corner magnitude in the primary law. Not a bound on anything."""
        return max(c.corner for c in self.primary.components)

    def contradicted_by(self, magnitude: float) -> tuple[str, ...]:
        """Labels of the declared laws that gave an observed ``magnitude`` zero probability.

        The primary law is never among them. A non-empty answer is a result to publish against
        the named alternative, not a reason to move its bound or to drop the event.
        """
        return tuple(law.label for law in self.laws() if not law.admits(magnitude))

    def sensitivity(
        self,
        *,
        alpha: float,
        beta: float,
        m_lower: float,
        unbounded_branching_ratio: float | None,
        magnitudes: tuple[float, ...] = (7.0, 7.5, 8.0, 8.5, 9.0),
    ) -> tuple[TailSensitivityRow, ...]:
        """One row per declared law, primary first. Arithmetic on stored parameters only."""
        rows: list[TailSensitivityRow] = []
        for law in self.laws():
            factor = law.productivity_factor(alpha, beta=beta, m_lower=m_lower)
            ratio: float | None = None
            if unbounded_branching_ratio is not None and alpha < beta:
                ratio = law.branching_ratio(
                    alpha,
                    beta=beta,
                    m_lower=m_lower,
                    unbounded_branching_ratio=unbounded_branching_ratio,
                )
            exceed = law.survival(np.asarray(magnitudes), beta=beta, m_lower=m_lower)
            rows.append(
                TailSensitivityRow(
                    label=law.label,
                    kind=law.kind,
                    is_primary=law is self.primary,
                    productivity_factor=factor if math.isfinite(factor) else None,
                    branching_ratio=ratio,
                    exceedance=tuple(
                        (float(m), float(p)) for m, p in zip(magnitudes, exceed, strict=True)
                    ),
                )
            )
        return tuple(rows)


NONE = "none"
CORNER_LOWER = "corner-lower"
CORNER_UPPER = "corner-upper"
SMALLEST_CLASS = "smallest-class"
LARGEST_CLASS = "largest-class"
TRUNCATED = "truncated-at-largest-corner"
WITHOUT_ASSAM = "ccb-without-assam-1950"
EVENT_WEIGHTED = "class-mixture-by-event-rate"
SINGLE_TRANSFORM = "single-transform-corner"
PRIMARY = "class-mixture-taper"


def polygon_sha256(region: Region) -> str:
    """Hash of the polygon vertices exactly as the region record lists them."""
    payload = json.dumps([list(p) for p in region.polygon], separators=(",", ":"))
    return sha256_hex(payload)


def assert_sources_precede(sources: tuple[TailSource, ...], fit_cutoff: datetime) -> None:
    """Refuse any source that is not dated strictly before ``fit_cutoff``.

    Half-open, like every cutoff in Rupture: a source whose publication period ends exactly at
    the cutoff is usable; one that could have appeared at or after it is not. A source read from
    a later copy that is said to differ from the original is dated by the copy.
    """
    if fit_cutoff.tzinfo is None or fit_cutoff.utcoffset() is None:
        msg = "fit_cutoff must be timezone-aware (UTC)"
        raise ValueError(msg)
    late = [s for s in sources if s.usable_from > fit_cutoff]
    if late:
        named = "; ".join(
            f"{s.key} (published {s.published}"
            + (
                f"; read from a copy dated before {s.copy_dated_before.date().isoformat()})"
                if s.copy_dated_before is not None
                else ")"
            )
            for s in late
        )
        msg = (
            f"magnitude-tail source(s) not dated before the fit cutoff "
            f"{fit_cutoff.isoformat()}: {named}. A tail value chosen with knowledge the fit "
            "could not have had is leakage (ADR-0080)."
        )
        raise TailSourceLeakageError(msg)


def _taper(label: str, weights: list[float], corners: list[float]) -> MagnitudeLaw:
    total = sum(weights)
    return MagnitudeLaw(
        label=label,
        kind="tapered",
        components=tuple(
            TaperComponent(weight=w / total, corner=c)
            for w, c in zip(weights, corners, strict=True)
        ),
    )


def declare_tail(region: Region, fit_cutoff: datetime) -> TailDeclaration:
    """The declared tail law for ``region`` at ``fit_cutoff``, or a refusal.

    One rule for every region: a mixture of tapered Gutenberg-Richter laws, one per PB2002 step
    class present inside the region polygon, each at the Bird & Kagan (2004) corner of its class,
    weighted by that class's share of step length inside the polygon. Classes with no published
    corner are dropped, the rest renormalised, and the dropped share reported.

    The alternatives always include ``none``. ``ccb-without-assam-1950`` is declared where the
    region has a continental convergent class, ``single-transform-corner`` (the law Werner et al.
    2009 used for California) where it has a continental transform one. For a region of one class
    several alternatives coincide with the primary law.

    Refuses when the region has no recorded class lengths, when its polygon is no longer the one
    the lengths were clipped to, or when any source is not dated before ``fit_cutoff``.
    """
    tectonics = REGION_TECTONICS.get(region.id)
    if tectonics is None:
        msg = (
            f"no PB2002 class lengths are recorded for region {region.id!r}; clip the PB2002 "
            "steps to its polygon and add a RegionTectonics entry (ADR-0080)"
        )
        raise UnknownRegionTectonicsError(msg)
    if polygon_sha256(region) != tectonics.polygon_sha256:
        msg = (
            f"the polygon of region {region.id!r} is not the one its PB2002 class lengths were "
            "clipped to; recompute them before declaring a tail law"
        )
        raise UnknownRegionTectonicsError(msg)

    assigned = [(x, c) for x in tectonics.lengths if (c := corner_of(x)) is not None]
    if not assigned:
        msg = f"no class with a published corner lies inside region {region.id!r}"
        raise UnknownRegionTectonicsError(msg)
    corners = [c for _, c in assigned]
    keys = dict.fromkeys(
        (*tectonics.sources, *(c.source for c in corners), "werner-2009-tapered-etas")
    )
    sources = tuple(SOURCES[k] for k in keys)
    assert_sources_precede(sources, fit_cutoff)

    km = [x.length_km for x, _ in assigned]
    total = sum(km)
    values = [c.corner for c in corners]
    # A corner with no published upper value stays where it is in the upper alternative.
    uppers = [c.corner if c.upper is None else c.upper for c in corners]
    without_assam = [
        c.corner - (ASSAM_1950_SHIFT if c.tectonic_class is TectonicClass.CCB else 0.0)
        for c in corners
    ]
    event_shares = [x.length_km * events_per_km(x) for x, _ in assigned]
    alternatives = [
        MagnitudeLaw(label=NONE, kind="unbounded"),
        _taper(CORNER_LOWER, km, [c.lower for c in corners]),
        _taper(CORNER_UPPER, km, uppers),
        _taper(SMALLEST_CLASS, [1.0], [min(values)]),
        _taper(LARGEST_CLASS, [1.0], [max(values)]),
        _taper(EVENT_WEIGHTED, event_shares, values),
    ]
    present = {c.tectonic_class for c in corners}
    if TectonicClass.CCB in present:
        alternatives.append(_taper(WITHOUT_ASSAM, km, without_assam))
    if TectonicClass.CTF in present:
        transform = CLASS_CORNERS[TectonicClass.CTF].corner
        alternatives.append(_taper(SINGLE_TRANSFORM, [1.0], [transform]))
    alternatives.append(MagnitudeLaw(label=TRUNCATED, kind="truncated", m_max=max(values)))
    return TailDeclaration(
        region_id=region.id,
        fit_cutoff=fit_cutoff,
        primary=_taper(PRIMARY, km, values),
        alternatives=tuple(alternatives),
        sources=sources,
        class_weights=tuple((x.tectonic_class, x.length_km / total) for x, _ in assigned),
        unassigned_length_share=1.0 - total / tectonics.total_km(),
    )
