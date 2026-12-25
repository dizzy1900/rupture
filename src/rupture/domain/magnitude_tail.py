"""The upper tail of the magnitude law: a declared, dated corner, not a guessed maximum.

ADR-0080. Rupture's ETAS baseline draws magnitudes from an unbounded Gutenberg-Richter law, so its
expected counts lean on earthquakes no fault system can host. This module holds the declared
replacement and everything needed to check it:

* the **form** — a tapered Gutenberg-Richter law (the survival function written out in Werner,
  Helmstetter, Jackson & Kagan 2009 for exactly this use, an ETAS forecast), which has a *corner*
  magnitude and no hard maximum;
* the **values** — the corner magnitudes Bird & Kagan (2004) published for the plate-boundary
  classes of PB2002 (Bird 2003), mixed by the length of each class's boundary steps inside the
  region polygon;
* the **dates** — every value names its sources, each source carries the first instant after its
  stated publication period (and, where what was read is a later copy said to differ from the
  original, the first instant after that copy's stated date), and :func:`declare_tail` refuses a
  value any of whose sources is usable only after the fit cutoff (principle 2: no leakage,
  asserted against timestamps);
* the **sensitivity** reported beside a forecast — the same arithmetic at the declared
  alternatives, one of which is "none".

**What is and is not a maximum here.** Under the primary law nothing is impossible: an event above
the largest corner has a small, computable probability and is scored like any other. Only the
``truncated-at-largest-corner`` alternative has a hard bound, and :meth:`MagnitudeLaw.admits`
says whether an observed magnitude contradicts it.

**What was read, and what was not.** The class corners and event counts come from Table 5 of Bird
& Kagan (2004), read in full. The class of each boundary step comes
from a third-party mirror of ``PB2002_steps.dat`` read through a text fetch on 2026-12-24 (twice,
independently, for the Nepal and Türkiye rows) and transcribed, not from a byte-verified copy.
Each :class:`TailSource` repeats its own caveats so the limitation travels with the number.

**The continental convergent corner is fragile.** Its 8.46 has no upper limit in the paper and
would be about 0.5 lower without one earthquake, the Assam event of 1950. It is all of the Nepal law
and half of the Türkiye one, so :data:`WITHOUT_ASSAM` is a declared alternative.

**What the date check does not prove.** It proves that every *source* was in print before the fit
cutoff. It says nothing about the region polygon, which was drawn in 2026 around the earthquakes
being scored. The declaration is the same at every cutoff it accepts because its tables are
constants, which is not evidence about the rule. Nor can the check prove that the *rule* combining
the numbers was chosen without knowledge of what happened afterwards; it was written in 2026.
ADR-0080 § Hindsight says where that bites.

Pure numpy, importing nothing from an outer layer: the forecasting adapter, the aftershock service
and any scorer can all ask what the tail law is without importing one another.
"""

from __future__ import annotations

import hashlib
import json
import math
from datetime import UTC, datetime
from enum import StrEnum
from typing import Literal

import numpy as np
import numpy.typing as npt
from pydantic import Field, model_validator

from rupture.domain.common import RuptureModel, UTCDatetime
from rupture.domain.region import Region

FloatArray = npt.NDArray[np.float64]

MOMENT_EXPONENT = 1.5
"""Seismic moment scales as 10**(1.5 m); the additive constant cancels in every expression here."""

_SIMPSON_INTERVALS = 20_000
_TAIL_REACH = 2.5  # magnitude units above the largest corner where the taper is exp(-10**3.75)


class TailSourceLeakageError(ValueError):
    """A magnitude-tail value rests on a source that is not dated before the fit cutoff."""


class UnknownRegionTectonicsError(LookupError):
    """No plate-boundary class lengths are recorded for this region, or its polygon has changed."""


class TectonicClass(StrEnum):
    """The seven plate-boundary step classes of PB2002 (Bird 2003)."""

    CCB = "CCB"  # continental convergent boundary
    CTF = "CTF"  # continental transform fault
    CRB = "CRB"  # continental rift boundary
    OSR = "OSR"  # oceanic spreading ridge
    OTF = "OTF"  # oceanic transform fault
    OCB = "OCB"  # oceanic convergent boundary
    SUB = "SUB"  # subduction zone


class TailSource(RuptureModel):
    """One published source a tail value rests on, with the date it can be used from."""

    key: str
    citation: str
    published: str = Field(description="Publication date as stated on the page that was opened.")
    published_before: UTCDatetime = Field(
        description=(
            "First instant after the stated publication period: a source dated '2004-12' gets "
            "2005-01-01T00:00Z. The source is usable for a fit cutoff at or after this instant."
        )
    )
    copy_dated_before: UTCDatetime | None = Field(
        default=None,
        description=(
            "Set when what was read is a later copy that its own keeper says differs from the "
            "original: the first instant after the copy's stated date. The source is then usable "
            "only from this instant, however old the publication is."
        ),
    )
    read_from: tuple[str, ...] = Field(min_length=1, description="URLs actually opened.")
    retrieved_at: UTCDatetime
    licence: str | None = None
    caveats: tuple[str, ...] = ()

    @model_validator(mode="after")
    def _copy_follows_publication(self) -> TailSource:
        if self.copy_dated_before is not None and self.copy_dated_before < self.published_before:
            msg = "a copy cannot be dated before the publication it copies"
            raise ValueError(msg)
        return self

    @property
    def usable_from(self) -> datetime:
        """The earliest fit cutoff this source may inform: the later of its two dates."""
        return self.copy_dated_before or self.published_before


class ClassCorner(RuptureModel):
    """A published corner magnitude for one plate-boundary class, with its stated bounds."""

    tectonic_class: TectonicClass
    corner: float
    minus: float = Field(ge=0.0)
    plus: float | None = Field(ge=0.0, description="None where the source gives no upper value.")
    upper_is: Literal["likelihood-95", "full-coupling"] | None = Field(
        description=(
            "What the upper value is: a 95 % likelihood limit, or the corner at which the class "
            "would release its whole tectonic moment rate. The second is not a statistical bound."
        )
    )
    source: str

    @property
    def lower(self) -> float:
        return self.corner - self.minus

    @property
    def upper(self) -> float | None:
        return None if self.plus is None else self.corner + self.plus

    @model_validator(mode="after")
    def _upper_is_explained(self) -> ClassCorner:
        if (self.plus is None) != (self.upper_is is None):
            msg = "an upper value needs its kind, and a missing one has none"
            raise ValueError(msg)
        return self


class ClassEvents(RuptureModel):
    """Shallow events above a moment threshold on a known length of one boundary class."""

    events: float = Field(gt=0.0)
    threshold_nm: float = Field(gt=0.0, description="Threshold seismic moment, N m.")
    beta: float = Field(gt=0.0, description="The class's own moment-frequency slope.")
    length_km: float = Field(gt=0.0)

    def per_km(self, threshold_nm: float) -> float:
        """Events per km above a common threshold, scaled along the class's own power law."""
        scale: float = (self.threshold_nm / threshold_nm) ** self.beta
        return self.events * scale / self.length_km


class ClassLength(RuptureModel):
    tectonic_class: TectonicClass
    length_km: float = Field(gt=0.0)
    velocity_mm_a: float | None = Field(
        default=None,
        gt=0.0,
        description="Relative plate velocity. Oceanic transforms have a corner per velocity band.",
    )


class RegionTectonics(RuptureModel):
    """Length of PB2002 boundary steps inside one region polygon, by step class."""

    region_id: str
    polygon_sha256: str = Field(description="Hash of the polygon the lengths were clipped to.")
    lengths: tuple[ClassLength, ...] = Field(min_length=1)
    in_orogen_share: float = Field(ge=0.0, le=1.0)
    steps: str = Field(description="Which PB2002 step sequence numbers were used.")
    sources: tuple[str, ...]

    def total_km(self) -> float:
        return sum(item.length_km for item in self.lengths)


class TaperComponent(RuptureModel):
    weight: float = Field(gt=0.0, le=1.0)
    corner: float


class MagnitudeLaw(RuptureModel):
    """A magnitude law above ``m_lower``: Gutenberg-Richter times an upper-tail modification.

    ``unbounded``  S(m) = exp(-beta (m - m_lower)).
    ``truncated``  the same law conditioned on m <= ``m_max`` (``m_max`` is the upper bound of the
                   continuous law, i.e. what ``MizrahiETAS`` calls ``m_max + delta_m / 2``).
    ``tapered``    S(m) = exp(-beta x) * sum_c w_c exp(e_c - e_c 10**(1.5 x)), x = m - m_lower,
                   e_c = 10**(1.5 (m_lower - corner_c)): a mixture of tapered Gutenberg-Richter
                   laws sharing one ``beta``. One component is the usual form.

    ``beta`` and ``m_lower`` are arguments of every method, not fields, because they belong to a
    fit and the law must be usable with any fit of the region.
    """

    label: str
    kind: Literal["unbounded", "truncated", "tapered"]
    m_max: float | None = None
    components: tuple[TaperComponent, ...] = ()

    @model_validator(mode="after")
    def _consistent(self) -> MagnitudeLaw:
        if (self.kind == "truncated") != (self.m_max is not None):
            msg = "m_max is required for a truncated law and forbidden otherwise"
            raise ValueError(msg)
        if (self.kind == "tapered") != bool(self.components):
            msg = "components are required for a tapered law and forbidden otherwise"
            raise ValueError(msg)
        if self.components and not math.isclose(
            sum(c.weight for c in self.components), 1.0, abs_tol=1e-9
        ):
            msg = "taper weights must sum to 1"
            raise ValueError(msg)
        return self

    # ------------------------------------------------------------------ the law itself
    def _taper(self, x: FloatArray, m_lower: float) -> FloatArray:
        """The factor multiplying the Gutenberg-Richter survival at ``m_lower + x`` (tapered)."""
        out = np.zeros_like(x)
        growth = np.power(10.0, MOMENT_EXPONENT * x)
        for c in self.components:
            eps = 10.0 ** (MOMENT_EXPONENT * (m_lower - c.corner))
            out += c.weight * np.exp(eps * (1.0 - growth))
        return out

    def _span(self, m_lower: float) -> float:
        if self.m_max is None:  # pragma: no cover - guarded by the validator
            msg = "not a truncated law"
            raise ValueError(msg)
        span = self.m_max - m_lower
        if span <= 0.0:
            msg = f"m_max {self.m_max} is not above m_lower {m_lower}"
            raise ValueError(msg)
        return span

    def survival(self, magnitude: npt.ArrayLike, *, beta: float, m_lower: float) -> FloatArray:
        """P(M >= magnitude | M >= m_lower). Magnitudes below ``m_lower`` return 1."""
        x = np.maximum(np.asarray(magnitude, dtype=np.float64) - m_lower, 0.0)
        gr = np.exp(-beta * x)
        if self.kind == "unbounded":
            return np.asarray(gr, dtype=np.float64)
        if self.kind == "truncated":
            floor = math.exp(-beta * self._span(m_lower))
            return np.asarray(np.clip((gr - floor) / (1.0 - floor), 0.0, 1.0), dtype=np.float64)
        return np.asarray(gr * self._taper(x, m_lower), dtype=np.float64)

    def bin_probabilities(
        self, edges: tuple[float, ...], *, beta: float, m_lower: float
    ) -> FloatArray:
        """Mass of each bin ``[edge_j, edge_j+1)`` given M >= m_lower; the last bin is open.

        Same convention as ``gr_bin_probabilities`` in the ETAS adapter, which this reproduces
        for the unbounded and truncated laws.
        """
        s = self.survival(np.asarray(edges, dtype=np.float64), beta=beta, m_lower=m_lower)
        return np.asarray(s - np.append(s[1:], 0.0), dtype=np.float64)

    def binned_cdf(
        self, centres: npt.ArrayLike, *, beta: float, m_lower: float, bin_width: float
    ) -> FloatArray:
        """Cumulative probability of contiguous bins centred at ``centres``; the last one is 1.

        The first bin must start at ``m_lower``. Everything above the last bin is put in it, so
        choose the last centre where the survival function is already negligible. This is the
        row ``etas.simulation`` accepts as ``mfd_zones`` (one zone): the package's own way of
        being handed a magnitude law, which is how a tapered law reaches a simulated
        continuation without changing the package.
        """
        c = np.asarray(centres, dtype=np.float64)
        if c.ndim != 1 or c.size < 2 or bin_width <= 0.0:
            msg = "need at least two bin centres and a positive bin width"
            raise ValueError(msg)
        if not np.allclose(np.diff(c), bin_width, rtol=0.0, atol=1e-9):
            msg = "bin centres must be ascending and one bin width apart"
            raise ValueError(msg)
        if abs(float(c[0]) - bin_width / 2.0 - m_lower) > 1e-9:
            msg = "the first bin must start at m_lower"
            raise ValueError(msg)
        upper_edges = c[:-1] + bin_width / 2.0
        below = 1.0 - self.survival(upper_edges, beta=beta, m_lower=m_lower)
        return np.asarray(np.append(below, 1.0), dtype=np.float64)

    def admits(self, magnitude: float) -> bool:
        """False only when the law gives ``magnitude`` zero probability (above a hard bound)."""
        return self.m_max is None or magnitude <= self.m_max

    # ------------------------------------------------------------------ what it does to ETAS
    def productivity_factor(self, alpha: float, *, beta: float, m_lower: float) -> float:
        """E[exp(alpha (M - m_lower))] under the law; ``inf`` where it diverges.

        The ETAS branching ratio is this expectation times a constant that depends on the
        triggering kernel and not on the magnitude law, so the ratio of two branching ratios is
        the ratio of two of these.
        """
        if self.kind == "unbounded":
            return beta / (beta - alpha) if alpha < beta else math.inf
        if self.kind == "truncated":
            span = self._span(m_lower)
            rate = beta - alpha
            integral = span if rate == 0.0 else -math.expm1(-rate * span) / rate
            return beta * integral / -math.expm1(-beta * span)
        reach = max(max(c.corner for c in self.components) - m_lower, 0.0) + _TAIL_REACH
        x = np.linspace(0.0, reach, _SIMPSON_INTERVALS + 1)
        y = np.exp((alpha - beta) * x) * self._taper(x, m_lower)
        # E = 1 + alpha * integral of exp(alpha x) S(x), by parts; composite Simpson.
        simpson = (y[0] + y[-1] + 4.0 * y[1:-1:2].sum() + 2.0 * y[2:-1:2].sum()) * (x[1] / 3.0)
        return 1.0 + alpha * float(simpson)

    def branching_ratio(
        self, alpha: float, *, beta: float, m_lower: float, unbounded_branching_ratio: float
    ) -> float:
        """The branching ratio under this law, from one computed under the unbounded law.

        Arithmetic on stored fit parameters; no refit. Requires ``alpha < beta``, without which
        the unbounded ratio it starts from does not exist.
        """
        if alpha >= beta:
            msg = "alpha >= beta: the unbounded branching ratio is undefined, nothing to rescale"
            raise ValueError(msg)
        unbounded = beta / (beta - alpha)
        factor = self.productivity_factor(alpha, beta=beta, m_lower=m_lower)
        return unbounded_branching_ratio * factor / unbounded

    def sample(
        self,
        n: int,
        *,
        beta: float,
        m_lower: float,
        rng: np.random.Generator | np.random.RandomState,
    ) -> FloatArray:
        """``n`` continuous magnitudes from the law."""
        if self.kind == "truncated":
            norm = -math.expm1(-beta * self._span(m_lower))
            return np.asarray(m_lower - np.log1p(-norm * rng.uniform(size=n)) / beta)
        gr = m_lower + rng.exponential(size=n) / beta
        if self.kind == "unbounded":
            return np.asarray(gr, dtype=np.float64)
        # A tapered Pareto variable is the smaller of a Pareto draw and an exponential draw in
        # moment: the product of their survival functions is the tapered survival function.
        cuts = np.cumsum([c.weight for c in self.components])
        which = np.minimum(np.searchsorted(cuts, rng.uniform(size=n)), len(cuts) - 1)
        corners = np.asarray([c.corner for c in self.components], dtype=np.float64)[which]
        eps = np.power(10.0, MOMENT_EXPONENT * (m_lower - corners))
        moment_draw = m_lower + np.log10(1.0 + rng.exponential(size=n) / eps) / MOMENT_EXPONENT
        return np.asarray(np.minimum(gr, moment_draw), dtype=np.float64)

    def refit_beta(self, magnitudes: npt.ArrayLike, *, m_lower: float) -> float:
        """Maximum-likelihood ``beta`` of continuous magnitudes >= ``m_lower`` under this law.

        This is the only part of an ETAS fit the tail law touches (ADR-0080 § Refitting). It
        ignores magnitude binning, so compare it with its own unbounded value on the same
        magnitudes, not with a binned estimate.
        """
        x = np.asarray(magnitudes, dtype=np.float64) - m_lower
        if x.size == 0 or np.any(x < 0.0) or not float(x.mean()) > 0.0:
            msg = "need magnitudes at or above m_lower, not all equal to it"
            raise ValueError(msg)
        mean = float(x.mean())
        if self.kind == "unbounded":
            return 1.0 / mean
        if self.kind == "truncated":
            span = self._span(m_lower)
            if float(x.max()) > span:
                msg = "a magnitude lies above m_max: the truncated law gives it zero probability"
                raise ValueError(msg)

            def score(beta: float) -> float:
                return 1.0 / beta - span / math.expm1(beta * span) - mean
        else:
            growth = np.power(10.0, MOMENT_EXPONENT * x)
            taper = np.zeros_like(x)
            slope = np.zeros_like(x)  # -dT/dx
            for c in self.components:
                eps = 10.0 ** (MOMENT_EXPONENT * (m_lower - c.corner))
                part = c.weight * np.exp(eps * (1.0 - growth))
                taper += part
                slope += part * eps * MOMENT_EXPONENT * math.log(10.0) * growth

            def score(beta: float) -> float:
                return float(np.mean(taper / (beta * taper + slope))) - mean

        lo, hi = 1e-6, 1.0 / mean  # the score falls with beta and is <= 0 at the unbounded MLE
        if score(lo) <= 0.0:
            msg = "no positive beta maximises the likelihood under this law"
            raise ValueError(msg)
        for _ in range(200):
            mid = 0.5 * (lo + hi)
            if score(mid) > 0.0:
                lo = mid
            else:
                hi = mid
        return 0.5 * (lo + hi)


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
    """The tail law for one region at one fit cutoff, with its alternatives and its sources."""

    region_id: str
    fit_cutoff: UTCDatetime
    polygon_dated: Literal[False] = Field(
        default=False,
        description="The date check covers the sources, never the region polygon they are cut to.",
    )
    primary: MagnitudeLaw
    alternatives: tuple[MagnitudeLaw, ...]
    sources: tuple[TailSource, ...]
    class_weights: tuple[tuple[TectonicClass, float], ...]
    unassigned_length_share: float = Field(
        ge=0.0, description="Share of step length in classes with no published corner; dropped."
    )
    is_hard_maximum: Literal[False] = False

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


# ---------------------------------------------------------------------- the registry
_RETRIEVED = datetime(2026, 12, 24, tzinfo=UTC)

SOURCES: dict[str, TailSource] = {
    s.key: s
    for s in (
        TailSource(
            key="bird-2003-pb2002",
            citation=(
                "Bird, P. (2003). An updated digital model of plate boundaries. Geochemistry, "
                "Geophysics, Geosystems 4(3), 1027. doi:10.1029/2001GC000252"
            ),
            published="2003-03-14 (published online, Crossref)",
            published_before=datetime(2003, 3, 15, tzinfo=UTC),
            copy_dated_before=datetime(2014, 7, 1, tzinfo=UTC),
            read_from=(
                "https://api.crossref.org/works/10.1029/2001GC000252",
                "https://raw.githubusercontent.com/fraxen/tectonicplates/master/original/PB2002_steps.dat.txt",
                "https://raw.githubusercontent.com/fraxen/tectonicplates/master/original/PB2002_steps_desc.txt",
                "https://raw.githubusercontent.com/fraxen/tectonicplates/master/README.md",
            ),
            retrieved_at=_RETRIEVED,
            licence=(
                "mirror: Open Data Commons Attribution License 1.0; no separate licence stated "
                "for the original files"
            ),
            caveats=(
                "Read from a third-party mirror whose README says the files were downloaded in "
                "June 2014 'with some very minor updates'; the author's own site did not answer. "
                "Because the copy is said to differ, it is dated June 2014, not 2003: a fit "
                "cutoff before 2014-07-01 is refused until the original file is read.",
                "The mirror's history lists one commit to the step file, on 2014-06-13. Whether "
                "that copy differs from the original is still open.",
                "Step rows were transcribed from a text fetch, not copied byte for byte. Each "
                "transcribed row's stated length agrees with the great-circle length of its "
                "endpoints to within 0.13 km, and a second, independent fetch of the Nepal and "
                "Türkiye rows returned the same endpoints, lengths, classes and orogen flags.",
                "The paper itself was not opened; the class definitions were not read.",
            ),
        ),
        TailSource(
            key="bird-kagan-2004",
            citation=(
                "Bird, P. & Kagan, Y. Y. (2004). Plate-tectonic analysis of shallow seismicity: "
                "apparent boundary width, beta, corner magnitude, coupled lithosphere thickness, "
                "and coupling in seven tectonic settings. Bull. Seismol. Soc. Am. 94(6), "
                "2380-2399. doi:10.1785/0120030107"
            ),
            published="2004-12 (SCEC publication record)",
            published_before=datetime(2005, 1, 1, tzinfo=UTC),
            read_from=(
                "https://bemlar.ism.ac.jp/zhuang/Refs/Refs/bird2004bssa.pdf",
                "https://search.isc.ac/Inventory/10/63831.htm",
                "https://central.scec.org/node/3563",
            ),
            retrieved_at=_RETRIEVED,
            licence=None,
            caveats=(
                "The continental convergent corner has no upper limit and would be about 0.5 "
                "lower without the Assam earthquake of 1950-08-15 (magnitude 8.62). The same "
                "class without orogens, 1977-2002, gives 7.48.",
                "The upper values for CCB (8.67) and SUB (10.06) are the corners at full seismic "
                "coupling with beta 0.63, not confidence limits.",
                "The CTF, CCB, CRB, OCB and SUB corners come from 1900-2002 catalogues that "
                "include orogens; the event counts and lengths of Table 5 exclude them.",
                "Magnitudes follow m = (2/3)(log10 M - 9.05), M in N m (its equation 1).",
                "Oceanic ridges have two corners, 5.86 for normal faulting and 7.39 for other "
                "mechanisms. A step has no mechanism, so none is assigned here.",
            ),
        ),
        TailSource(
            key="werner-2009-tapered-etas",
            citation=(
                "Werner, M. J., Helmstetter, A., Jackson, D. D. & Kagan, Y. Y. (2009). High "
                "resolution long- and short-term earthquake forecasts for California. "
                "arXiv:0910.4981"
            ),
            published="2009-10-26 (arXiv)",
            published_before=datetime(2009, 10, 27, tzinfo=UTC),
            read_from=("https://ar5iv.labs.arxiv.org/html/0910.4981",),
            retrieved_at=_RETRIEVED,
            licence=None,
            caveats=(
                "Supplies the functional form (its Section 4.1) and the precedent of using a "
                "Bird & Kagan class corner in an ETAS forecast; its own corner (8.0) is not "
                "used here.",
                "Only the first 100 000 characters of the page were read.",
            ),
        ),
    )
}

CLASS_CORNERS: dict[TectonicClass, ClassCorner] = {
    c.tectonic_class: c
    for c in (
        ClassCorner(tectonic_class=TectonicClass.CRB, corner=7.64, minus=0.26, plus=0.76,
                    upper_is="likelihood-95", source="bird-kagan-2004"),
        ClassCorner(tectonic_class=TectonicClass.CTF, corner=8.01, minus=0.21, plus=0.47,
                    upper_is="likelihood-95", source="bird-kagan-2004"),
        ClassCorner(tectonic_class=TectonicClass.CCB, corner=8.46, minus=0.39, plus=0.21,
                    upper_is="full-coupling", source="bird-kagan-2004"),
        ClassCorner(tectonic_class=TectonicClass.OCB, corner=8.04, minus=0.22, plus=0.52,
                    upper_is="likelihood-95", source="bird-kagan-2004"),
        ClassCorner(tectonic_class=TectonicClass.SUB, corner=9.58, minus=0.46, plus=0.48,
                    upper_is="full-coupling", source="bird-kagan-2004"),
    )
}  # fmt: skip
"""Bird & Kagan (2004): corners and lower limits from Table 5, upper values from the abstract."""

OTF_CORNERS: tuple[tuple[float, ClassCorner], ...] = (
    (39.5, ClassCorner(tectonic_class=TectonicClass.OTF, corner=8.14, minus=0.42, plus=None,
                       upper_is=None, source="bird-kagan-2004")),
    (68.5, ClassCorner(tectonic_class=TectonicClass.OTF, corner=6.55, minus=0.16, plus=0.27,
                       upper_is="likelihood-95", source="bird-kagan-2004")),
    (math.inf, ClassCorner(tectonic_class=TectonicClass.OTF, corner=6.63, minus=0.17, plus=0.38,
                           upper_is="likelihood-95", source="bird-kagan-2004")),
)  # fmt: skip
"""Oceanic transforms by relative plate velocity: up to 39, 40 to 68, and from 69 mm/a."""

CLASS_EVENTS: dict[TectonicClass, ClassEvents] = {
    TectonicClass.CRB: ClassEvents(events=285.9, threshold_nm=1.13e17, beta=0.65, length_km=18126),
    TectonicClass.CTF: ClassEvents(events=198.5, threshold_nm=3.5e17, beta=0.65, length_km=19375),
    TectonicClass.CCB: ClassEvents(events=259.4, threshold_nm=3.5e17, beta=0.62, length_km=12516),
    TectonicClass.OCB: ClassEvents(events=117.7, threshold_nm=3.5e17, beta=0.53, length_km=13236),
    TectonicClass.SUB: ClassEvents(events=2052.8, threshold_nm=3.5e17, beta=0.64, length_km=38990),
}
"""Bird & Kagan (2004) Table 5: events of 1977 to September 2002, outside orogens."""

OTF_EVENTS: tuple[tuple[float, ClassEvents], ...] = (
    (39.5, ClassEvents(events=398.0, threshold_nm=2e17, beta=0.64, length_km=27220)),
    (68.5, ClassEvents(events=406.9, threshold_nm=2e17, beta=0.65, length_km=10351)),
    (math.inf, ClassEvents(events=376.6, threshold_nm=2e17, beta=0.73, length_km=6331)),
)

COMMON_THRESHOLD_NM = 3.5e17

ASSAM_1950_SHIFT = 0.5
"""How much lower the CCB corner "would have been" without the 1950 Assam event (same paper)."""


def corner_of(item: ClassLength) -> ClassCorner | None:
    """The published corner for this stretch of boundary, or None where none can be assigned."""
    if item.tectonic_class is not TectonicClass.OTF:
        return CLASS_CORNERS.get(item.tectonic_class)
    if item.velocity_mm_a is None:
        return None
    return next(c for top, c in OTF_CORNERS if item.velocity_mm_a <= top)


def _events_per_km(item: ClassLength) -> float:
    if item.tectonic_class is TectonicClass.OTF and item.velocity_mm_a is not None:
        velocity = item.velocity_mm_a
        events = next(e for top, e in OTF_EVENTS if velocity <= top)
    else:
        events = CLASS_EVENTS[item.tectonic_class]
    return events.per_km(COMMON_THRESHOLD_NM)


def _lengths(otf_mm_a: float | None = None, **km: float) -> tuple[ClassLength, ...]:
    return tuple(
        ClassLength(
            tectonic_class=TectonicClass(k),
            length_km=v,
            velocity_mm_a=otf_mm_a if k == "OTF" else None,
        )
        for k, v in km.items()
    )


REGION_TECTONICS: dict[str, RegionTectonics] = {
    r.region_id: r
    for r in (
        RegionTectonics(
            region_id="california",
            polygon_sha256="f68b8cbb0a742e07e378434f06af252a6d69d4ea5a1adc3b520c9bcc9e80591a",
            lengths=_lengths(otf_mm_a=55.5, CTF=1082.6, CCB=294.1, SUB=202.6, OTF=55.9, CRB=43.0),
            in_orogen_share=0.973,
            steps="PB2002 steps 2652 (PA-JF), 2695-2706 (JF\\NA), 2866-2899 (NA-PA)",
            sources=("bird-2003-pb2002",),
        ),
        RegionTectonics(
            region_id="nepal-himalaya",
            polygon_sha256="f134c5c6a682fbc1126ecd496eda2dba590da2d5e5b1bcf48fb48f08cb9071f9",
            lengths=_lengths(CCB=963.3),
            in_orogen_share=1.0,
            steps="PB2002 steps 2085-2101 (EU-IN)",
            sources=("bird-2003-pb2002",),
        ),
        RegionTectonics(
            region_id="turkiye-eaf",
            polygon_sha256="0ba903e71fb4eedf524cf58a9e6b43467e7951ec34384e8907d8446019070d36",
            lengths=_lengths(CCB=361.9, CTF=303.0, CRB=79.2),
            in_orogen_share=0.274,
            steps=(
                "PB2002 steps 3433 (AR-AF), 3444-3455 (AT-AR), 3456-3458 (EU-AR), "
                "3469-3470 (AT-EU), 5470 (AT/AF)"
            ),
            sources=("bird-2003-pb2002",),
        ),
    )
}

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
    return hashlib.sha256(payload.encode()).hexdigest()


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
    event_shares = [x.length_km * _events_per_km(x) for x, _ in assigned]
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
