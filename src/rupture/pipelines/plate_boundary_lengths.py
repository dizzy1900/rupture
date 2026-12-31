"""Clip PB2002 steps to the region polygons, and compare with the registry of ADR-0080 (proposed).

``experiments/_drafts/plate-boundary-lengths-plan.md`` fixed the definitions, the expected values
and the tolerances before this ran on the real file. No earthquake is read, and the registry is
never written: a difference is reported beside the recorded value. ::

    python -m rupture.pipelines.plate_boundary_lengths fetch      # network, 0.6 MB, once
    python -m rupture.pipelines.plate_boundary_lengths compute --json FILE

*Inside* means the part of a step's great-circle arc that lies in the polygon. Its length is the
stated length of the step times the fraction of the arc inside. The polygon's edges are straight in
longitude and latitude, as everywhere in rupture. The ``midpoint`` rule, where a step counts
whole or not at all, is reported as a second reading.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon

from rupture.adapters.sources.plate_boundaries import (
    LICENCE,
    README_URL,
    SHA256,
    URL,
    PlateStep,
    download,
    load_steps,
)
from rupture.adapters.sources.regions import default_regions_root, load_region
from rupture.domain.magnitude_law import MagnitudeLaw, TaperComponent
from rupture.domain.magnitude_tail import polygon_sha256
from rupture.domain.magnitude_tail_registry import (
    CLASS_EVENTS,
    OTF_CORNERS,
    OTF_EVENTS,
    REGION_TECTONICS,
    ClassLength,
    TectonicClass,
    corner_of,
    events_per_km,
)

FloatArray = npt.NDArray[np.float64]

REGIONS = ("nepal-himalaya", "turkiye-eaf", "california")
SHIFTS_DEG = (0.25, 0.5)
COMPASS = {"E": (1, 0), "W": (-1, 0), "N": (0, 1), "S": (0, -1)}
DIAGONALS = {"NE": (1, 1), "NW": (-1, 1), "SE": (1, -1), "SW": (-1, -1)}

# ADR-0080 as committed on 2026-12-24, for the comparison.
EXPECTED_STEPS: dict[str, tuple[int, ...]] = {
    "nepal-himalaya": tuple(range(2085, 2102)),
    "turkiye-eaf": (3433, *range(3444, 3459), 3469, 3470, 5470),
    "california": (2652, *range(2695, 2707), *range(2866, 2900)),
}
FIT_CONSTANTS: dict[str, dict[str, float]] = {
    "turkiye-eaf": {"alpha": 1.6422, "beta": 2.0895, "m_lower": 4.25, "unbounded": 1.0438},
    "nepal-himalaya": {"alpha": 1.3098, "beta": 2.3549, "m_lower": 4.35, "unbounded": 0.6891},
}
"""The two fits of ADR-0080, to the four decimals printed there."""
EXPECTED_SHIFT_RANGE: dict[str, dict[str, tuple[float, float]]] = {
    "nepal-himalaya": {"ccb_weight": (1.0, 1.0)},
    "turkiye-eaf": {
        "ccb_weight": (0.42, 0.56),
        "branching_ratio": (0.887, 0.891),
        "p78_of_unbounded": (0.70, 0.74),
    },
}
LENGTH_TOLERANCE_KM = 1.0
WEIGHT_TOLERANCE = 0.002
SHARE_TOLERANCE = 0.002
SHIFT_TOLERANCE = {"ccb_weight": 0.006, "branching_ratio": 0.0006, "p78_of_unbounded": 0.006}
TABLE5_TOLERANCE = 0.001

# Bird & Kagan (2004), Table 5: length (km) and mean velocity (mm/a) outside orogens.
# Ridges have two velocities there, one for each kind of faulting, so none is compared.
TABLE5: dict[str, tuple[float, float | None]] = {
    "CRB": (18126, 18.95),
    "CTF": (19375, 21.54),
    "CCB": (12516, 18.16),
    "OTF under 40 mm/a": (27220, 20.68),
    "OTF 40 to under 69 mm/a": (10351, 57.53),
    "OTF from 69 mm/a": (6331, 97.11),
    "OCB": (13236, 19.22),
    "SUB": (38990, 61.48),
    "OSR": (61807, None),
}

Key = tuple[TectonicClass, int]  # class, and the velocity band of an oceanic transform (else 0)


# --------------------------------------------------------------------------- geometry
def _unit(point: tuple[float, float]) -> FloatArray:
    lon, lat = math.radians(point[0]), math.radians(point[1])
    return np.array([math.cos(lat) * math.cos(lon), math.cos(lat) * math.sin(lon), math.sin(lat)])


def great_circle(start: tuple[float, float], end: tuple[float, float], n: int = 64) -> FloatArray:
    """``n + 1`` points equally spaced along the arc, as (longitude, latitude)."""
    a, b = _unit(start), _unit(end)
    angle = math.atan2(float(np.linalg.norm(np.cross(a, b))), float(a @ b))
    t = np.linspace(0.0, 1.0, n + 1)[:, None]
    xyz = (np.sin((1.0 - t) * angle) * a + np.sin(t * angle) * b) / math.sin(angle)
    lon = np.degrees(np.arctan2(xyz[:, 1], xyz[:, 0]))
    lat = np.degrees(np.arctan2(xyz[:, 2], np.hypot(xyz[:, 0], xyz[:, 1])))
    lon = lon[0] + (lon - lon[0] + 180.0) % 360.0 - 180.0  # no jump across the date line
    return np.column_stack([lon, lat])


def _arc_km(points: FloatArray) -> float:
    """Length of a densely sampled path on a sphere. Only ratios of these are used."""
    lon, lat = np.radians(points[:, 0]), np.radians(points[:, 1])
    h = (
        np.sin(np.diff(lat) / 2.0) ** 2
        + np.cos(lat[:-1]) * np.cos(lat[1:]) * np.sin(np.diff(lon) / 2.0) ** 2
    )
    return float((2.0 * 6371.0 * np.arcsin(np.sqrt(h))).sum())


def _far(step: PlateStep, polygon: Polygon) -> bool:
    """True when no point of a step can reach the polygon's box: saves drawing 5,800 arcs."""
    west, south, east, north = polygon.bounds
    lat = 2.0  # degrees, twice the longest step (111 km)
    lon = lat / math.cos(math.radians(min(max(abs(south), abs(north)) + lat, 89.0)))
    x, y = step.start
    x = west + (x - west + 180.0) % 360.0 - 180.0
    return not (west - lon <= x <= east + lon and south - lat <= y <= north + lat)


def _in_frame(arc: FloatArray, polygon: Polygon) -> FloatArray:
    """The arc with its longitudes moved by whole turns to where the polygon is."""
    west, _, east, _ = polygon.bounds
    turns = round(((west + east) / 2.0 - float(arc[:, 0].mean())) / 360.0)
    return np.asarray(arc + np.array([360.0 * turns, 0.0]), dtype=np.float64)


def fraction_inside(step: PlateStep, polygon: Polygon) -> float:
    """Share of the step's arc that lies in ``polygon``."""
    if _far(step, polygon):
        return 0.0
    arc = _in_frame(great_circle(step.start, step.end), polygon)
    line = LineString(arc)
    if not line.intersects(polygon):
        return 0.0
    if polygon.contains(line):
        return 1.0
    cut = line.intersection(polygon)
    parts = [g for g in getattr(cut, "geoms", [cut]) if isinstance(g, LineString)]
    return min(1.0, sum(_arc_km(np.asarray(g.coords)) for g in parts) / _arc_km(arc))


def midpoint_inside(step: PlateStep, polygon: Polygon) -> bool:
    return bool(
        polygon.contains(Point(_in_frame(great_circle(step.start, step.end, 2), polygon)[1]))
    )


# --------------------------------------------------------------------------- lengths and laws
def band(step: PlateStep) -> int:
    """Which published velocity band an oceanic transform belongs to; 0 for any other class."""
    if step.tectonic_class is not TectonicClass.OTF:
        return 0
    return next(i for i, (top, _) in enumerate(OTF_CORNERS) if step.velocity_mm_a <= top)


@dataclass(frozen=True, slots=True)
class Clipped:
    """Boundary length by class inside one polygon."""

    km: dict[Key, float]
    velocity: dict[Key, float]  # length-weighted mean, mm/a
    orogen_km: float
    numbers: tuple[int, ...]

    @property
    def total_km(self) -> float:
        return sum(self.km.values())

    def class_lengths(self) -> tuple[ClassLength, ...]:
        return tuple(
            ClassLength(tectonic_class=k[0], length_km=v, velocity_mm_a=self.velocity[k])
            for k, v in sorted(self.km.items(), key=lambda item: -item[1])
        )


def gather(pieces: Iterable[tuple[PlateStep, float]]) -> Clipped:
    """Add up (step, fraction) pairs by class."""
    km: dict[Key, float] = defaultdict(float)
    moving: dict[Key, float] = defaultdict(float)
    orogen, numbers = 0.0, []
    for step, share in pieces:
        if share <= 0.0:
            continue
        key, inside = (step.tectonic_class, band(step)), share * step.length_km
        km[key] += inside
        moving[key] += inside * step.velocity_mm_a
        orogen += inside if step.in_orogen else 0.0
        numbers.append(step.number)
    return Clipped(dict(km), {k: moving[k] / km[k] for k in km}, orogen, tuple(numbers))


def clip(steps: Iterable[PlateStep], polygon: Polygon) -> Clipped:
    return gather((s, fraction_inside(s, polygon)) for s in steps)


def clip_by_midpoint(steps: Iterable[PlateStep], polygon: Polygon) -> Clipped:
    return gather((s, 1.0) for s in steps if midpoint_inside(s, polygon))


def outside_orogens(steps: Iterable[PlateStep]) -> Clipped:
    """The whole model without its orogens: the lengths Bird & Kagan (2004) divide by."""
    return gather((s, 1.0) for s in steps if not s.in_orogen)


def table5_trace(steps: Iterable[PlateStep]) -> dict[str, dict[str, float | None]]:
    """Lengths and mean velocities with the oceanic transform bands cut at 40 and 69 mm/a.

    Written after the first run, to trace a difference: with the registry's breaks (39.5 and 68.5)
    the three oceanic transform lengths missed the table, and with these two of them meet it.
    Ridges were added after a review.
    """
    names = [n for n in TABLE5 if n.startswith("OTF")]
    km: dict[str, float] = defaultdict(float)
    moving: dict[str, float] = defaultdict(float)
    for s in steps:
        if s.in_orogen:
            continue
        name = s.tectonic_class.value
        if s.tectonic_class is TectonicClass.OTF:
            name = names[(s.velocity_mm_a >= 40.0) + (s.velocity_mm_a >= 69.0)]
        km[name] += s.length_km
        moving[name] += s.length_km * s.velocity_mm_a
    return {
        n: {
            "km_table": length,
            "km_file": round(km[n], 1),
            "mm_a_table": velocity,
            "mm_a_file": round(moving[n] / km[n], 2) if km[n] else None,
        }
        for n, (length, velocity) in TABLE5.items()
    }


def raw_weights(
    lengths: Iterable[ClassLength], class_velocity: Mapping[Key, float]
) -> dict[str, list[tuple[ClassLength, float]]]:
    """Unnormalised weights of the classes that have a corner, under three rules.

    ``event-rate`` is ADR-0080's alternative: length times the class's events per km.
    ``velocity-scaled-event-rate`` is not declared there. It multiplies that by the stretch's
    velocity over the class's mean outside orogens, adapted from equation 3 of Bird & Kagan (2004),
    who use that product to assign earthquakes to steps and not to mix magnitude laws.
    """
    assigned = [x for x in lengths if corner_of(x) is not None]
    out: dict[str, list[tuple[ClassLength, float]]] = {
        "length": [(x, x.length_km) for x in assigned],
        "event-rate": [(x, x.length_km * events_per_km(x)) for x in assigned],
    }
    scaled = []
    for x in assigned:
        velocity = x.velocity_mm_a
        if velocity is None:
            return out
        top = 0
        if x.tectonic_class is TectonicClass.OTF:
            top = next(i for i, (t, _) in enumerate(OTF_CORNERS) if velocity <= t)
        ratio = velocity / class_velocity[(x.tectonic_class, top)]
        scaled.append((x, x.length_km * events_per_km(x) * ratio))
    out["velocity-scaled-event-rate"] = scaled
    return out


def law_from(label: str, weighted: list[tuple[ClassLength, float]]) -> MagnitudeLaw:
    total = sum(w for _, w in weighted)
    components = []
    for x, w in weighted:
        corner = corner_of(x)
        if corner is None:  # pragma: no cover - raw_weights leaves these out
            msg = "a class without a published corner has no taper"
            raise ValueError(msg)
        components.append(TaperComponent(weight=w / total, corner=corner.corner))
    return MagnitudeLaw(label=label, kind="tapered", components=tuple(components))


def share_of_unbounded(law: MagnitudeLaw, magnitude: float, m_lower: float) -> float:
    """P(M >= magnitude) under ``law`` over the unbounded value. ``beta`` cancels."""
    return float(law.survival(magnitude, beta=2.0, m_lower=m_lower)) / math.exp(
        -2.0 * (magnitude - m_lower)
    )


def ratio_under(region_id: str, law: MagnitudeLaw) -> float | None:
    fit = FIT_CONSTANTS.get(region_id)
    if fit is None:
        return None
    return law.branching_ratio(
        fit["alpha"],
        beta=fit["beta"],
        m_lower=fit["m_lower"],
        unbounded_branching_ratio=fit["unbounded"],
    )


# --------------------------------------------------------------------------- the report
def _name(key: Key) -> str:
    return key[0].value if key[0] is not TectonicClass.OTF else f"OTF-band-{key[1]}"


def _of_length(x: ClassLength) -> str:
    if x.tectonic_class is not TectonicClass.OTF or x.velocity_mm_a is None:
        return x.tectonic_class.value
    top = next(i for i, (t, _) in enumerate(OTF_CORNERS) if x.velocity_mm_a <= t)
    return _name((x.tectonic_class, top))


def _check(name: str, expected: float, found: float, tolerance: float) -> dict[str, Any]:
    return {
        "what": name,
        "expected": expected,
        "found": round(found, 5),
        "tolerance": tolerance,
        "within": abs(found - expected) <= tolerance + 1e-9,
    }


def _summary(region_id: str, found: Clipped, class_velocity: Mapping[Key, float]) -> dict[str, Any]:
    m_lower = FIT_CONSTANTS.get(region_id, {"m_lower": 3.95})["m_lower"]
    laws: dict[str, Any] = {}
    for rule, weighted in raw_weights(found.class_lengths(), class_velocity).items():
        if not weighted:
            continue
        law, total = law_from(rule, weighted), sum(w for _, w in weighted)
        ratio = ratio_under(region_id, law)
        laws[rule] = {
            "weights": {_of_length(x): round(w / total, 4) for x, w in weighted},
            "branching_ratio": None if ratio is None else round(ratio, 5),
            "p78_of_unbounded": round(share_of_unbounded(law, 7.8, m_lower), 4),
            "p85_of_unbounded": round(share_of_unbounded(law, 8.5, m_lower), 4),
        }
    return {
        "km": {_name(k): round(v, 2) for k, v in sorted(found.km.items(), key=lambda i: -i[1])},
        "mean_velocity_mm_a": {_name(k): round(v, 1) for k, v in found.velocity.items()},
        "total_km": round(found.total_km, 2),
        "in_orogen_share": round(found.orogen_km / found.total_km, 4) if found.km else None,
        "n_steps": len(found.numbers),
        "laws": laws,
    }


def compute(root: Path) -> dict[str, Any]:
    """Everything the plan asks for, as one JSON document of lengths and counts."""
    steps = load_steps(root)
    world = outside_orogens(steps)
    table5 = {(k, 0): v.length_km for k, v in CLASS_EVENTS.items()}
    table5 |= {(TectonicClass.OTF, i): e.length_km for i, (_, e) in enumerate(OTF_EVENTS)}
    out: dict[str, Any] = {
        "what": "PB2002 boundary lengths by class inside the region polygons (ADR-0080, proposed)",
        "plan": "experiments/_drafts/plate-boundary-lengths-plan.md",
        "source": {"url": URL, "readme": README_URL, "sha256": SHA256, "licence": LICENCE},
        "class_lengths_outside_orogens": {
            _name(k): _check("km", v, world.km[k], TABLE5_TOLERANCE * v) for k, v in table5.items()
        },
        "class_mean_velocity_outside_orogens_mm_a": {
            _name(k): round(v, 2) for k, v in sorted(world.velocity.items())
        },
        "trace_of_table_5": table5_trace(steps),
        "regions": {},
    }
    for region_id in REGIONS:
        region = load_region(default_regions_root(root), region_id)
        recorded = REGION_TECTONICS[region_id]
        if polygon_sha256(region) != recorded.polygon_sha256:
            msg = f"the polygon of {region_id} is not the one the registry's lengths belong to"
            raise ValueError(msg)
        polygon = Polygon(region.polygon)
        found, whole = clip(steps, polygon), clip_by_midpoint(steps, polygon)
        by_class: dict[str, float] = defaultdict(float)
        for key, km in found.km.items():
            by_class[key[0].value] += km
        expected = {x.tectonic_class.value: x.length_km for x in recorded.lengths}
        checks = [
            _check(f"km {c}", expected.get(c, 0.0), by_class.get(c, 0.0), LENGTH_TOLERANCE_KM)
            for c in sorted({*expected, *by_class})
        ]
        checks += [
            _check(
                f"weight {c}",
                round(expected.get(c, 0.0) / recorded.total_km(), 5),
                by_class.get(c, 0.0) / found.total_km,
                WEIGHT_TOLERANCE,
            )
            for c in sorted({*expected, *by_class})
        ]
        share = found.orogen_km / found.total_km
        checks.append(_check("in-orogen", recorded.in_orogen_share, share, SHARE_TOLERANCE))

        want = set(EXPECTED_STEPS[region_id])
        shifted: dict[str, Any] = {}
        for name, (dx, dy) in (COMPASS | DIAGONALS).items():
            for size in SHIFTS_DEG:
                moved = affinity.translate(polygon, dx * size, dy * size)
                shifted[f"{name} {size:g}"] = _summary(
                    region_id, clip(steps, moved), world.velocity
                )
        out["regions"][region_id] = {
            "clipped": _summary(region_id, found, world.velocity),
            "midpoint_rule": _summary(region_id, whole, world.velocity),
            "steps_missing_from_the_registry": sorted(set(found.numbers) - want),
            "steps_in_the_registry_but_outside": sorted(want - set(found.numbers)),
            "checks": checks,
            "shifted": shifted,
            "shift_ranges": _shift_ranges(region_id, shifted),
        }
    return out


def _shift_ranges(region_id: str, shifted: Mapping[str, Any]) -> dict[str, Any]:
    def values(names: Iterable[str], rule: str, field: str) -> list[float]:
        rows = [shifted[f"{n} {s:g}"]["laws"][rule] for n in names for s in SHIFTS_DEG]
        if field == "ccb_weight":
            return [row["weights"].get("CCB", 0.0) for row in rows]
        return [row[field] for row in rows if row[field] is not None]

    out: dict[str, Any] = {}
    for rule in ("length", "event-rate"):
        for field in ("ccb_weight", "branching_ratio", "p78_of_unbounded"):
            four, eight = values(COMPASS, rule, field), values(COMPASS | DIAGONALS, rule, field)
            if not four:
                continue
            row: dict[str, Any] = {
                "four_directions": [min(four), max(four)],
                "eight_directions": [min(eight), max(eight)],
            }
            want = EXPECTED_SHIFT_RANGE.get(region_id, {}).get(field)
            if rule == "length" and want is not None:
                row["expected"] = list(want)
                row["tolerance"] = SHIFT_TOLERANCE[field]
                row["within"] = all(
                    abs(a - b) <= SHIFT_TOLERANCE[field] + 1e-9
                    for a, b in zip(want, row["four_directions"], strict=True)
                )
            out[f"{rule}: {field}"] = row
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("action", choices=("fetch", "compute"))
    parser.add_argument("--root", type=Path, default=Path())
    parser.add_argument("--json", type=Path, default=None)
    args = parser.parse_args()
    if args.action == "fetch":
        download(args.root, say=print)
        return
    text = json.dumps(compute(args.root), indent=1, ensure_ascii=False) + "\n"
    if args.json is None:
        sys.stdout.write(text)
    else:
        args.json.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
