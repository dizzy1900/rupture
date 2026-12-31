"""The PB2002 step loader and the clipping behind ADR-0080's lengths.

Every step built here is SYNTHETIC. The real file has no licence and is not in git, so the numbers
it gives are checked from the committed evidence, and recomputed only where someone fetched it.
"""

from __future__ import annotations

import json
import math
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from shapely.geometry import Point, Polygon, box

from rupture.adapters._files import TrackedDestinationError, require_untracked
from rupture.adapters._http import FetchError, RawPayload
from rupture.adapters.sources import plate_boundaries as pb
from rupture.domain.magnitude_tail_registry import (
    CLASS_EVENTS,
    COMMON_THRESHOLD_NM,
    REGION_TECTONICS,
    TectonicClass,
)
from rupture.pipelines import plate_boundary_lengths as pbl

REPO = Path(__file__).resolve().parents[3]
EVIDENCE: dict[str, Any] = json.loads(
    (REPO / "docs/evidence/plate_boundary_lengths.json").read_text(encoding="utf-8")
)


def _row(number: int = 1, kind: str = "CTF", flag: str = " ", length: float = 50.0) -> str:
    """A SYNTHETIC row in the documented columns."""
    return (
        f"{number:4d} :AA-BB {10.5:8.3f} {-1.25:7.3f} {-170.25:8.3f} {-1.0:7.3f} {length:5.1f} "
        f"{90:3d} {12.5:5.1f} {180:3d} {-1.0:6.1f} {12.0:6.1f} {-100:6d} {260:3d} :{kind}{flag}"
    )


def _step(
    start: tuple[float, float],
    end: tuple[float, float],
    *,
    kind: TectonicClass = TectonicClass.CTF,
    number: int = 1,
    velocity: float = 10.0,
    length: float = 50.0,
    orogen: bool = False,
) -> pb.PlateStep:
    return pb.PlateStep(number, "AA-BB", start, end, length, velocity, kind, orogen)


# --------------------------------------------------------------------------- the loader
def test_a_row_is_read_by_its_columns() -> None:
    first, second = pb.parse_steps((_row() + "\r\n" + _row(2, "SUB", "*") + "\r\n").encode())
    assert first == pb.PlateStep(
        1, "AA-BB", (10.5, -1.25), (-170.25, -1.0), 50.0, 12.5, TectonicClass.CTF, False
    )
    assert second.tectonic_class is TectonicClass.SUB
    assert second.in_orogen


@pytest.mark.parametrize(
    "bad",
    [
        _row()[:-1],
        _row(kind="XYZ"),
        _row(number=2),
        _row(flag="?"),
        _row(length=0.0),
        _row(length=500.0),
        _row().replace("10.500", "10.x00"),
        "",
    ],
    ids=["short", "class", "sequence", "flag", "zero", "long", "number", "blank"],
)
def test_a_row_that_cannot_be_read_is_refused_and_not_skipped(bad: str) -> None:
    with pytest.raises(pb.PlateBoundaryError, match="row 1 cannot be read"):
        pb.parse_steps((bad + "\r\n" + _row(2)).encode())


def test_a_missing_or_altered_file_is_refused(tmp_path: Path) -> None:
    with pytest.raises(pb.PlateBoundaryError, match="plate_boundary_lengths fetch"):
        pb.load_steps(tmp_path)
    path = tmp_path / pb.LOCAL_PATH
    path.parent.mkdir(parents=True)
    path.write_text(_row())
    with pytest.raises(pb.PlateBoundaryError, match="refusing to read it"):
        pb.load_steps(tmp_path)
    with pytest.raises(pb.PlateBoundaryError, match="refusing to read it"):
        pb.download(tmp_path, say=lambda _: None)


def test_a_download_is_checked_before_it_is_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def wrong(url: str, **_: object) -> RawPayload:
        return RawPayload(url, _row().encode(), datetime(2026, 12, 31, tzinfo=UTC), 200)

    monkeypatch.setattr(pb, "fetch_bytes", wrong)
    said: list[str] = []
    with pytest.raises(pb.PlateBoundaryError, match="refusing to read it"):
        pb.download(tmp_path, say=said.append)
    assert not (tmp_path / pb.LOCAL_PATH).exists()
    assert any("do not commit" in line for line in said)

    def down(url: str, **_: object) -> RawPayload:
        raise FetchError(url)

    monkeypatch.setattr(pb, "fetch_bytes", down)
    with pytest.raises(pb.PlateBoundaryError, match="fetch failed"):
        pb.download(tmp_path, say=said.append)

    content = _row().encode()
    monkeypatch.setattr(pb, "fetch_bytes", wrong)
    monkeypatch.setattr(pb, "SHA256", pb.sha256_hex(content))
    assert pb.download(tmp_path, say=said.append).read_bytes() == content


def test_nothing_is_fetched_where_git_would_track_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / ".git").mkdir()

    def never(url: str, **_: object) -> RawPayload:
        raise AssertionError(url)

    monkeypatch.setattr(pb, "fetch_bytes", never)
    with pytest.raises(TrackedDestinationError):
        pb.download(tmp_path, say=lambda _: None)


def test_this_repository_ignores_the_file() -> None:
    require_untracked(REPO / pb.LOCAL_PATH)


# --------------------------------------------------------------------------- the clipping
def test_an_arc_is_a_great_circle() -> None:
    arc = pbl.great_circle((0.0, 60.0), (90.0, 60.0), 2)
    # the midpoint of a great circle between two points at 60 N, 90 degrees apart
    assert arc[1] == pytest.approx((45.0, math.degrees(math.atan(math.sqrt(6.0)))))
    across = pbl.great_circle((179.5, 0.0), (-179.5, 0.0), 4)
    assert across[:, 0] == pytest.approx([179.5, 179.75, 180.0, 180.25, 180.5])


def test_a_step_counts_for_the_part_of_it_that_is_inside() -> None:
    region = box(0.0, -1.0, 1.0, 1.0)
    crossing = _step((-0.25, 0.0), (0.75, 0.0))
    assert pbl.fraction_inside(crossing, region) == pytest.approx(0.75)
    assert pbl.fraction_inside(_step((0.1, 0.0), (0.9, 0.0)), region) == 1.0
    assert pbl.fraction_inside(_step((2.0, 0.0), (2.5, 0.0)), region) == 0.0
    # out and in again through a notch
    notched = region.difference(box(0.4, -0.5, 0.6, 0.5))
    assert pbl.fraction_inside(_step((0.0, 0.0), (1.0, 0.0)), notched) == pytest.approx(0.8)


def test_the_fraction_agrees_with_counting_points() -> None:
    rng = np.random.default_rng(20261231)
    region = Polygon([(35.5, 36.6), (37.5, 36.0), (41.5, 38.4), (38.8, 39.5), (35.5, 38.0)])
    partial = 0
    for _ in range(60):
        lon, lat = rng.uniform(34.5, 42.0), rng.uniform(35.5, 40.0)
        end = (lon + rng.uniform(-0.6, 0.6), lat + rng.uniform(-0.6, 0.6))
        step = _step((lon, lat), end)
        dots = pbl.great_circle(step.start, step.end, 2000)
        share = np.mean([region.contains(Point(p)) for p in (dots[1:] + dots[:-1]) / 2.0])
        assert pbl.fraction_inside(step, region) == pytest.approx(share, abs=2e-3)
        partial += 0.0 < share < 1.0
    assert partial >= 5


def test_lengths_add_up_by_class_and_the_midpoint_rule_differs() -> None:
    region = box(0.0, -1.0, 1.0, 1.0)
    steps = [
        _step((-0.25, 0.0), (0.75, 0.0), length=100.0, orogen=True),
        _step((0.2, 0.5), (0.8, 0.5), length=60.0, velocity=30.0, number=2),
        _step((0.9, 0.0), (1.3, 0.0), length=40.0, kind=TectonicClass.OTF, number=3, velocity=50.0),
    ]
    found = pbl.clip(steps, region)
    assert found.km == pytest.approx({(TectonicClass.CTF, 0): 135.0, (TectonicClass.OTF, 1): 10.0})
    assert found.velocity[TectonicClass.CTF, 0] == pytest.approx((75 * 10 + 60 * 30) / 135)
    assert found.orogen_km == pytest.approx(75.0)
    assert found.numbers == (1, 2, 3)
    whole = pbl.clip_by_midpoint(steps, region)
    assert whole.km == {(TectonicClass.CTF, 0): 160.0}


@pytest.mark.parametrize("turn", [-360.0, 0.0, 360.0])
def test_a_region_on_the_date_line_finds_its_steps(turn: float) -> None:
    region = box(179.0 + turn, -1.0, 181.0 + turn, 1.0)
    whole, crossing = _step((-179.8, 0.0), (-179.4, 0.0)), _step((-179.2, 0.0), (-178.8, 0.0))
    over = _step((179.8, 0.0), (-179.8, 0.0))
    assert pbl.fraction_inside(whole, region) == pytest.approx(1.0)
    assert pbl.fraction_inside(over, region) == pytest.approx(1.0)
    assert pbl.fraction_inside(crossing, region) == pytest.approx(0.5)
    assert pbl.midpoint_inside(whole, region)


# --------------------------------------------------------------------------- weights and report
def _somewhere_else() -> list[pb.PlateStep]:
    """One SYNTHETIC step of 100 km for every class and band, far from every region."""
    speeds = [(k, 20.0) for k in TectonicClass if k is not TectonicClass.OTF]
    speeds += [(TectonicClass.OTF, v) for v in (20.0, 39.7, 50.0, 80.0)]
    return [
        _step((0.0, -50.0 + i), (1.0, -50.0 + i), kind=k, velocity=v, length=100.0, number=100 + i)
        for i, (k, v) in enumerate(speeds)
    ]


def test_the_three_weightings_by_hand() -> None:
    lengths = pbl.gather(
        [
            (_step((0, 0), (1, 0), kind=TectonicClass.CCB, length=60.0, velocity=40.0), 1.0),
            (_step((0, 0), (1, 0), kind=TectonicClass.CTF, length=40.0, velocity=10.0), 1.0),
            (_step((0, 0), (1, 0), kind=TectonicClass.OSR, length=90.0), 1.0),
        ]
    ).class_lengths()
    mean = {(TectonicClass.CCB, 0): 20.0, (TectonicClass.CTF, 0): 20.0}
    ccb, ctf = 259.4 / 12516, 198.5 / 19375  # Table 5; both counts share one threshold
    want = {
        "length": 60.0 / 100.0,
        "event-rate": 60 * ccb / (60 * ccb + 40 * ctf),
        "velocity-scaled-event-rate": 120 * ccb / (120 * ccb + 20 * ctf),
    }
    found = pbl.raw_weights(lengths, mean)
    assert set(found) == set(want)
    for rule, weighted in found.items():
        law = pbl.law_from(rule, weighted)
        assert {c.corner for c in law.components} == {8.46, 8.01}
        share = next(c.weight for c in law.components if c.corner == 8.46)
        assert share == pytest.approx(want[rule])


def test_the_world_total_leaves_orogens_out_and_the_trace_moves_the_bands() -> None:
    steps = [*_somewhere_else(), _step((0, 0), (1, 0), length=30.0, orogen=True)]
    assert pbl.outside_orogens(steps).km[TectonicClass.CTF, 0] == 100.0
    assert pbl.outside_orogens(steps).km[TectonicClass.OTF, 1] == 200.0  # 39.7 is over 39.5
    trace = pbl.table5_trace(steps)
    assert trace["CTF"]["km_file"] == 100.0
    assert trace["OTF under 40 mm/a"]["km_file"] == 200.0  # and under 40


def test_a_wrong_length_fails_its_check_and_a_shift_moves_the_answer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    corridor = [
        _step((37.0, 37.2), (37.6, 37.6), length=70.0, kind=TectonicClass.CCB, number=3444),
        _step((41.0, 38.2), (41.6, 38.5), length=60.0, number=9999),
    ]
    monkeypatch.setattr(pbl, "load_steps", lambda _: (*_somewhere_else(), *corridor, *_others()))
    found = pbl.compute(REPO)["regions"]["turkiye-eaf"]
    assert found["steps_missing_from_the_registry"] == [9999]
    assert 3445 in found["steps_in_the_registry_but_outside"]
    km = {row["what"]: row for row in found["checks"]}["km CCB"]
    assert km["found"] == pytest.approx(70.0)
    assert km["within"] is False
    whole = found["clipped"]["km"]["CTF"]
    assert found["shifted"]["E 0.5"]["km"]["CTF"] > whole + 1.0
    assert found["shift_ranges"]["length: ccb_weight"]["within"] is False


def _others() -> list[pb.PlateStep]:
    """Something SYNTHETIC inside the other two regions, which the report also needs."""
    return [
        _step((84.0, 28.0), (84.4, 28.0), kind=TectonicClass.CCB, length=40.0),
        _step((-120.0, 37.0), (-119.6, 37.0), kind=TectonicClass.CTF, length=40.0),
    ]


# --------------------------------------------------------------------------- the committed numbers
@pytest.mark.parametrize("region_id", pbl.REGIONS)
def test_the_registry_agrees_with_the_original_file(region_id: str) -> None:
    found = EVIDENCE["regions"][region_id]
    recorded = REGION_TECTONICS[region_id]
    km = {k.split("-band-")[0]: v for k, v in found["clipped"]["km"].items()}
    assert set(km) == {x.tectonic_class.value for x in recorded.lengths}
    for item in recorded.lengths:
        assert km[item.tectonic_class.value] == pytest.approx(item.length_km, abs=0.2)
    assert all(row["within"] for row in found["checks"])
    assert found["clipped"]["in_orogen_share"] == pytest.approx(recorded.in_orogen_share, abs=6e-4)


def test_the_differences_that_were_found_are_still_the_ones_reported() -> None:
    assert EVIDENCE["source"]["sha256"] == pb.SHA256
    outside = {r: v["steps_in_the_registry_but_outside"] for r, v in EVIDENCE["regions"].items()}
    assert outside == {"nepal-himalaya": [], "turkiye-eaf": [], "california": [2702]}
    assert not any(v["steps_missing_from_the_registry"] for v in EVIDENCE["regions"].values())
    missed = {k for k, v in EVIDENCE["class_lengths_outside_orogens"].items() if not v["within"]}
    assert missed == {"OCB", "OTF-band-0", "OTF-band-1", "OTF-band-2"}
    trace = EVIDENCE["trace_of_table_5"]
    exact = {
        k
        for k, v in trace.items()
        if abs(v["km_table"] - v["km_file"]) <= 0.55
        and v["mm_a_table"] is not None
        and v["mm_a_table"] == pytest.approx(v["mm_a_file"], abs=0.0051)
    }
    assert set(trace) - exact == {"OCB", "OSR", "OTF from 69 mm/a"}


def test_the_evidence_holds_lengths_and_counts_and_no_rows_of_the_file() -> None:
    text = json.dumps(EVIDENCE)
    for word in ("start", "azimuth", "elevation", "longitude", "latitude"):
        assert word not in text


def test_velocity_scaled_weights_are_equation_3_of_the_2004_paper() -> None:
    found = EVIDENCE["regions"]["turkiye-eaf"]["clipped"]
    raw = {}
    for name in ("CCB", "CTF", "CRB"):
        events = CLASS_EVENTS[TectonicClass(name)]
        length, velocity = pbl.TABLE5[name]
        assert velocity is not None
        count = events.events * (events.threshold_nm / COMMON_THRESHOLD_NM) ** events.beta
        speed = found["mean_velocity_mm_a"][name]
        raw[name] = count * found["km"][name] * speed / (length * velocity)
    total = sum(raw.values())
    weights = found["laws"]["velocity-scaled-event-rate"]["weights"]
    assert weights == pytest.approx({k: v / total for k, v in raw.items()}, abs=2e-3)


def test_the_consequences_belong_to_the_laws_they_name() -> None:
    path = REPO / "docs/evidence/magnitude_tail_weights.json"
    found: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    assert found["synthetic_histories"] is True
    assert found["scored"] is False
    turkiye, nepal = found["turkiye-eaf"]["2022"], found["nepal-himalaya"]["2022"]
    want = {"none": 1.0438, "length": 0.8884, "event-rate": 0.8956, "velocity-scaled": 0.8964}
    got = {k: turkiye[k]["branching_ratio"] for k in want}
    assert got == pytest.approx(want, abs=2e-4)
    for name in ("event-rate", "velocity-scaled"):  # one class: the weights cannot matter
        assert nepal[name]["branching_ratio"] == pytest.approx(nepal["length"]["branching_ratio"])


def test_the_evidence_is_what_the_code_gives() -> None:
    if not (REPO / pb.LOCAL_PATH).is_file():
        pytest.skip(f"PB2002_steps.dat is not in git (no licence); run `{pb.FETCH_COMMAND}`")
    assert json.loads(json.dumps(pbl.compute(REPO))) == EVIDENCE
