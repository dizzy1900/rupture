"""The published evidence behind the declared magnitude tails (ADR-0080): data, no rule.

Corner magnitudes and event counts by plate-boundary class, the length of each class inside each
region polygon, and the dated sources they come from. :mod:`rupture.domain.magnitude_tail` combines
them. Every :class:`TailSource` carries its own caveats, so a limitation travels with its number.
"""

from __future__ import annotations

import math
from datetime import UTC, datetime
from enum import StrEnum
from typing import Literal

from pydantic import Field, model_validator

from rupture.domain.common import RuptureModel, UTCDatetime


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
    """Length of PB2002 boundary steps inside one region polygon, by step class.

    The hash ties the lengths to a polygon; nothing here dates that polygon.
    """

    region_id: str
    polygon_sha256: str = Field(description="Hash of the polygon the lengths were clipped to.")
    lengths: tuple[ClassLength, ...] = Field(min_length=1)
    in_orogen_share: float = Field(ge=0.0, le=1.0)
    steps: str = Field(description="Which PB2002 step sequence numbers were used.")
    sources: tuple[str, ...]

    def total_km(self) -> float:
        return sum(item.length_km for item in self.lengths)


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
"""The moment threshold (N m) every class's event rate is brought to before comparison."""

ASSAM_1950_SHIFT = 0.5
"""How much lower the CCB corner "would have been" without the 1950 Assam event (same paper)."""


def corner_of(item: ClassLength) -> ClassCorner | None:
    """The published corner for this stretch of boundary, or None where none can be assigned."""
    if item.tectonic_class is not TectonicClass.OTF:
        return CLASS_CORNERS.get(item.tectonic_class)
    if item.velocity_mm_a is None:
        return None
    return next(c for top, c in OTF_CORNERS if item.velocity_mm_a <= top)


def events_per_km(item: ClassLength) -> float:
    """The class's shallow events per km of boundary above ``COMMON_THRESHOLD_NM``."""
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
