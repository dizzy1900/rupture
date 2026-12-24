"""Mc(x, t): a spatial background raised by the aftershock-incompleteness curve.

:mod:`rupture.domain.completeness_field` holds Mc(x), estimated on a window that ends at a known
instant. :mod:`rupture.domain.completeness` holds the Helmstetter-type curve Mc(t) that follows a
large earthquake. This module composes them and answers one question: *at this place, at this
instant, above which magnitude is the catalogue believed complete?*

    Mc(x, t) = max( Mc(x),  max over triggers i with t_i < t and |x - x_i| <= R(m_i)
                            of  m_i - offset - decay * log10(t - t_i) )

**The maximum, not a sum.** Taking the larger of the regular spatially varying threshold and the
temporary one is the published practice. Helmstetter & Werner (arXiv:0910.4981, section 6.3,
equations 18 and 19) use ``m0(t, m) = m - 4.5 - 0.75 log10(t)`` beside a spatial m0 estimated from
the mode of a smoothed magnitude distribution; both were read there. It also limits the damage of
a background estimated on a window that itself contained a sequence: such a background is already
partly raised, and a sum would count the raise twice.

**The default curve did not hold up in its one real check.** On ComCat for the first two weeks at
Ridgecrest (2019), Mc(x, t) with :data:`~rupture.domain.completeness.HELMSTETTER_2006` did not
describe the recorded M >= 1.6 magnitudes better than Mc(x) alone: inconclusive overall, worse on
days 3 to 14 (ADR-0074). It also put 73 % of the recorded events below the threshold, where 54 %
would be expected if the threshold were right and detection were as in 2017, so its level looks too
high there. Most recorded events lying below a completeness magnitude is normal in itself; only the
excess counts against the curve. The coefficients were illustrated on sequences of the 1990s. Pass
your own ``coefficients`` if you have measured them, and do not read the default as a statement
about a modern catalogue.

**The reach R(m) is an assumption with no measurement behind it here.** The curve has no spatial
argument. Applied without one, an M7 in California would raise the threshold in Oregon. This module
cuts it off at the radius the aftershock service already uses for a sequence window, which was
chosen to bound where *triggering* happens and not where *detection* suffers. Coda waves do not
stop at that circle. :class:`SpatialReach` therefore requires a stated basis, and its effect on any
result is a thing to vary, not to trust.

**Leakage.** A field estimated on ``[start, end)`` has read events up to ``end``. Asking it about an
earlier instant hands over information from that instant's future, so :meth:`CompletenessXT.at`
raises :class:`CompletenessLeakageError` for ``t < end``. Triggers at or after ``t`` are ignored.
What is *not* checked is record vintage: a trigger's magnitude is the one in the catalogue supplied,
which in the first minutes was not the one a real-time system had (ADR-0064). Filter the catalogue
with ``Catalog.as_of`` first if that matters.

Nothing here estimates completeness from data and nothing here is an alert product.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime

import numpy as np
import numpy.typing as npt
from pydantic import Field, model_validator

from rupture.domain.common import RuptureModel, UTCDatetime
from rupture.domain.completeness import HELMSTETTER_2006, StaiCoefficients
from rupture.domain.completeness_field import CompletenessCell, CompletenessField
from rupture.domain.event import Event, EventType

EARTH_RADIUS_KM = 6371.0088  # IUGG mean radius, as elsewhere in the tree
SECONDS_PER_DAY = 86_400.0


class CompletenessLeakageError(ValueError):
    """A completeness field was asked about an instant its own estimation window reaches past."""


def great_circle_km(
    lon0: float, lat0: float, lons: npt.ArrayLike, lats: npt.ArrayLike
) -> npt.NDArray[np.float64]:
    """Haversine distance in km from ``(lon0, lat0)`` to each ``(lon, lat)``, on a sphere."""
    phi0 = np.radians(lat0)
    phi = np.radians(np.asarray(lats, dtype=np.float64))
    dlam = np.radians(np.asarray(lons, dtype=np.float64) - lon0)
    a = np.sin((phi - phi0) / 2.0) ** 2 + np.cos(phi0) * np.cos(phi) * np.sin(dlam / 2.0) ** 2
    out: npt.NDArray[np.float64] = 2.0 * EARTH_RADIUS_KM * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))
    return out


class SpatialReach(RuptureModel):
    """How far from its epicentre a trigger is taken to raise the threshold.

    ``R(m) = clip(multiplier * 10 ** (log10_intercept + log10_slope * m), min_km, max_km)``.
    ``basis`` is required: this is the least supported number in the composition.
    """

    log10_intercept: float
    log10_slope: float = Field(ge=0.0)
    multiplier: float = Field(gt=0.0)
    min_km: float = Field(gt=0.0)
    max_km: float = Field(gt=0.0)
    basis: str = Field(min_length=1, description="Where the radius comes from, and what for.")

    @model_validator(mode="after")
    def _ordered(self) -> SpatialReach:
        if self.min_km > self.max_km:
            msg = "min_km must be <= max_km"
            raise ValueError(msg)
        return self

    def radius_km(self, magnitude: float) -> float:
        length = 10.0 ** (self.log10_intercept + self.log10_slope * magnitude)
        return float(min(self.max_km, max(self.min_km, self.multiplier * length)))


SEQUENCE_WINDOW_REACH = SpatialReach(
    log10_intercept=-2.44,
    log10_slope=0.59,
    multiplier=1.5,
    min_km=20.0,
    max_km=600.0,
    basis=(
        "The aftershock-sequence radius of rupture.services.aftershock.window: 1.5 times the "
        "Wells & Coppersmith (1994) subsurface rupture length, between 20 and 600 km. Chosen there "
        "to bound where triggered events fall. Its use as a detection radius is an assumption and "
        "is unmeasured."
    ),
)
"""The default reach. A unit test pins it to the aftershock service's own function."""


class StaiTrigger(RuptureModel):
    """One earthquake that may raise the threshold after it."""

    event_id: str
    origin_time: UTCDatetime
    longitude: float = Field(ge=-180.0, le=180.0)
    latitude: float = Field(ge=-90.0, le=90.0)
    magnitude: float


class CompletenessAt(RuptureModel):
    """The answer at one place and instant.

    ``mc`` is None when the background is unknown there. ``stai_mc`` may still be set in that case:
    the curve alone is then a *lower bound* on the threshold, which is less than an estimate and is
    not promoted to one. The interval is the background's, raised with it; the curve is evaluated
    as if exact, so the interval understates the uncertainty wherever a trigger binds.
    """

    mc: float | None
    mc_low: float | None = None
    mc_high: float | None = None
    background_mc: float | None
    stai_mc: float | None = Field(
        default=None, description="Highest curve value from any trigger in reach; None if none."
    )
    trigger_id: str | None = Field(
        default=None, description="The trigger that set mc, when one raised it above background."
    )


class CompletenessXT(RuptureModel):
    """A spatial field plus the earthquakes that temporarily raise it, queryable by time."""

    field: CompletenessField
    triggers: tuple[StaiTrigger, ...] = ()
    coefficients: StaiCoefficients = HELMSTETTER_2006
    reach: SpatialReach = SEQUENCE_WINDOW_REACH
    notes: str | None = None

    @model_validator(mode="after")
    def _is_spatial(self) -> CompletenessXT:
        if self.field.is_scalar_only:
            msg = (
                "the background is labelled is_scalar_only; it is not Mc(x) and cannot be composed"
            )
            raise ValueError(msg)
        return self

    def cell_at(self, longitude: float, latitude: float) -> CompletenessCell | None:
        """The background cell containing a point (cells are half-open), or None off the grid."""
        size = self.field.cell_size_deg
        for cell in self.field.cells:
            # rounding makes adjacent cells meet exactly: neither a gap nor a double hit
            if (
                0.0 <= round(longitude - cell.lon, 9) < size
                and 0.0 <= round(latitude - cell.lat, 9) < size
            ):
                return cell
        return None

    def at(self, longitude: float, latitude: float, time: datetime) -> CompletenessAt:
        """Mc at one place and instant. Refuses any instant before the field's window ends."""
        if time.tzinfo is None:
            msg = "time must be timezone-aware (UTC)"
            raise ValueError(msg)
        if time < self.field.window_end:
            msg = (
                f"the field was estimated on events up to {self.field.window_end.isoformat()} and "
                f"cannot be used at {time.isoformat()}: that would read the future"
            )
            raise CompletenessLeakageError(msg)
        cell = self.cell_at(longitude, latitude)
        background = cell.mc if cell is not None else None
        stai, trigger_id = self._stai(longitude, latitude, time)
        if cell is None or background is None:
            return CompletenessAt(mc=None, background_mc=None, stai_mc=stai)
        if stai is None or stai <= background:
            return CompletenessAt(
                mc=background,
                mc_low=cell.mc_low,
                mc_high=cell.mc_high,
                background_mc=background,
                stai_mc=stai,
            )
        return CompletenessAt(
            mc=stai,
            mc_low=None if cell.mc_low is None else max(cell.mc_low, stai),
            mc_high=None if cell.mc_high is None else max(cell.mc_high, stai),
            background_mc=background,
            stai_mc=stai,
            trigger_id=trigger_id,
        )

    def _stai(
        self, longitude: float, latitude: float, time: datetime
    ) -> tuple[float | None, str | None]:
        earlier = [t for t in self.triggers if t.origin_time < time]
        if not earlier:
            return None, None
        distance = great_circle_km(
            longitude, latitude, [t.longitude for t in earlier], [t.latitude for t in earlier]
        )
        near = [
            t
            for t, d in zip(earlier, distance, strict=True)
            if d <= self.reach.radius_km(t.magnitude)
        ]
        if not near:
            return None, None
        days = [(time - t.origin_time).total_seconds() / SECONDS_PER_DAY for t in near]
        curve = self.coefficients.mc_after([t.magnitude for t in near], days)
        best = int(np.argmax(curve))
        return float(curve[best]), near[best].event_id


def compose_completeness(
    field: CompletenessField,
    events: Iterable[Event],
    *,
    min_trigger_magnitude: float,
    coefficients: StaiCoefficients = HELMSTETTER_2006,
    reach: SpatialReach = SEQUENCE_WINDOW_REACH,
) -> CompletenessXT:
    """Attach every earthquake with Mw at or above ``min_trigger_magnitude`` to a spatial field.

    ``min_trigger_magnitude`` has no default because it decides what is left out: an event below it
    raises nothing. Earthquakes with no homogenised Mw cannot be triggers and are counted in
    ``notes``, since a missing large one would leave its whole sequence looking complete.
    """
    triggers: list[StaiTrigger] = []
    without_mw = 0
    for e in events:
        if e.event_type is not EventType.EARTHQUAKE:
            continue
        if e.mw is None:
            without_mw += 1
        elif e.mw >= min_trigger_magnitude:
            triggers.append(
                StaiTrigger(
                    event_id=e.id,
                    origin_time=e.origin_time,
                    longitude=e.longitude,
                    latitude=e.latitude,
                    magnitude=e.mw,
                )
            )
    triggers.sort(key=lambda t: (t.origin_time, t.event_id))
    return CompletenessXT(
        field=field,
        triggers=tuple(triggers),
        coefficients=coefficients,
        reach=reach,
        notes=(
            f"triggers: Mw >= {min_trigger_magnitude:g} ({len(triggers)} events); "
            f"{without_mw} earthquakes without homogenised Mw could not be triggers"
        ),
    )
