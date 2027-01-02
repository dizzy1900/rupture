"""The blind count: its places, its rule, its one word and its refusals.

**Every earthquake here is SYNTHETIC**: made up in this file or drawn by the program from a seed.
"""

from __future__ import annotations

import ast
import csv
import dataclasses
import hashlib
import json
import shutil
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from rupture.pipelines import larger_aftershock_count as lac
from rupture.pipelines.larger_aftershock_chance_judge import REGION_NAMES, REGION_POINTS
from rupture.services.aftershock.generic import GENERIC_RJ

DAY0 = datetime(2018, 1, 1, tzinfo=UTC)
END = lac.microseconds(datetime(2027, 1, 2, tzinfo=UTC))
FEW = 40
"""Repetitions where only the shape of the output matters."""
Row = tuple[float, float, float, float, float, bool]


def quake(
    day: float,
    magnitude: float = 6.0,
    lat: float = 0.0,
    lon: float = 150.0,
    *,
    depth: float = 10.0,
    moment: bool = True,
) -> Row:
    """One SYNTHETIC earthquake, ``day`` days after 2018-01-01."""
    return day, magnitude, lat, lon, depth, moment


def synthetic(*rows: Row) -> lac.Earthquakes:
    day, magnitude, lat, lon, depth, moment = zip(*rows, strict=True)
    return lac.Earthquakes(
        np.array([lac.microseconds(DAY0 + timedelta(days=d)) for d in day], dtype=np.int64),
        np.array(lat),
        np.array(lon),
        np.array(depth),
        np.array([round(10 * m) for m in magnitude], dtype=np.int64),
        np.array(moment, dtype=np.bool_),
    )


def cases(*rows: Row, retrieved: int = END) -> list[int]:
    """The magnitudes, in tenths and by time, of the cases a SYNTHETIC list opens."""
    return lac.open_cases(synthetic(*rows), retrieved, lac.places()).tenths.tolist()


def same(a: lac.Found, b: lac.Found, first: int | None = None) -> bool:
    return all(
        np.array_equal(getattr(a, f.name), getattr(b, f.name)[:first])
        for f in dataclasses.fields(lac.Found)
    )


# ---------------------------------------------------------------- places
def test_the_reader_returns_the_region_the_usgs_unit_test_prints() -> None:
    read = lac.places().regime
    assert [read(y, x) for y, x, _, _ in REGION_POINTS] == [name for *_, name in REGION_POINTS]


def test_longitude_180_is_the_last_column_and_minus_180_the_first() -> None:
    # a made-up table: in every row the last column is region 1 and the rest are region 0
    counts = [lac.ROWS * (lac.COLUMNS - 1), lac.ROWS] + [0] * (len(REGION_NAMES) - 2)
    text = " ".join(map(str, counts)) + f" 2 0 {lac.COLUMNS - 1} 0 1" * lac.ROWS
    read = lac.regime_reader(text.encode())
    for latitude in (-90.0, 0.0, 90.0):
        assert read(latitude, 180.0) == REGION_NAMES[1]
        assert read(latitude, -180.0) == REGION_NAMES[0]
        assert read(latitude, 180.1) == read(latitude, -179.9) == REGION_NAMES[0]
    assert lac.places().regime(0.0, 180.0) in REGION_NAMES
    with pytest.raises(lac.CountRefusedError):
        lac.regime_reader(text.encode() + b" 7")


def test_a_changed_regime_table_is_refused(tmp_path: Path) -> None:
    shutil.copytree(lac.ROOT / lac.REGIME, tmp_path / lac.REGIME)
    with (tmp_path / lac.REGIME / lac.REGIME_FILE).open("ab") as f:
        f.write(b"\n")
    with pytest.raises(lac.CountRefusedError, match="provenance"):
        lac.places(tmp_path)


def test_the_names_map_to_the_rows_of_the_table_with_those_labels() -> None:
    assert tuple(lac.TABLE_KEY) == REGION_NAMES
    assert set(lac.TABLE_KEY.values()) == set(lac.REGIONS)
    by_label = {row.description.split(" - ")[0]: key for key, row in GENERIC_RJ.items()}
    above_slab = {"SCR (above slab)": "SCR-ABVSLAB", "SOR (above slab)": "SOR-ABVSLAB"}
    for name, key in lac.TABLE_KEY.items():
        assert by_label[name] == above_slab.get(name, key)
    for name, own in above_slab.items():
        generic = GENERIC_RJ[lac.TABLE_KEY[name]]
        renamed = dataclasses.replace(
            GENERIC_RJ[own], regime=generic.regime, description=generic.description
        )
        assert renamed == generic


def test_zones_are_squares_of_15_degrees_with_the_far_edges_folded_in() -> None:
    assert lac.zone_of(-90.0, -180.0) == 0
    assert lac.zone_of(90.0, 180.0) == lac.zone_of(89.0, 179.0) == 12 * 24 - 1
    assert lac.zone_of(0.0, 0.0) == 6 * 24 + 12
    assert lac.zone_of(-0.1, 0.0) == 5 * 24 + 12


# ---------------------------------------------------------------- the rule, on SYNTHETIC lists
def test_a_smaller_earlier_earthquake_blocks_for_90_days() -> None:
    assert cases(quake(0, 6.0), quake(90, 6.5)) == [60]
    assert cases(quake(0, 6.0), quake(91, 6.5)) == [60, 65]


@pytest.mark.parametrize(
    ("magnitude", "days"), [(6.9, 90), (7.0, 365), (7.9, 365), (8.0, 1095), (8.5, 1095)]
)
def test_how_long_an_earthquake_blocks_goes_by_its_size(magnitude: float, days: int) -> None:
    first = round(10 * magnitude)
    assert cases(quake(0, magnitude), quake(days)) == [first]
    assert cases(quake(0, magnitude), quake(days + 1)) == [first, 60]


def test_the_blocking_distance_is_that_of_the_larger_whichever_comes_first() -> None:
    # 1 degree is 111 km; three fault lengths are 38 km at M 6 and 147 km at M 7
    assert cases(quake(0, 6.0), quake(10, 7.0, lat=1.0)) == [60]
    assert cases(quake(0, 7.0), quake(10, 6.0, lat=1.0)) == [70]
    assert cases(quake(0, 6.0), quake(10, 6.0, lat=1.0)) == [60, 60]


def test_distance_and_reach() -> None:
    one = lac.distance_km(0.0, 179.5, np.array([0.0]), np.array([-179.5]))
    assert one[0] == pytest.approx(6371.0 * np.pi / 180.0)
    assert lac.reach_km(np.array([60]))[0] == pytest.approx(3.0 * 10.0**1.1)


@pytest.mark.parametrize(
    ("other", "opened"),
    [
        (quake(0, 6.2, depth=60.0), []),  # blocks, and is no case
        (quake(0, 6.2, depth=70.0), []),
        (quake(0, 6.2, depth=80.0), [60]),  # does neither
        (quake(0, 6.2, moment=False), [60]),
        (quake(0, 5.9), [60]),
        (quake(0, 6.2, depth=50.0), [62]),
    ],
)
def test_what_is_off_the_list_opens_nothing_and_blocks_nothing(
    other: Row, opened: list[int]
) -> None:
    assert cases(other, quake(10, 6.0)) == opened


def test_a_same_second_pair_opens_no_case_and_still_blocks() -> None:
    later = 0.4 / 86400.0
    assert cases(quake(0, 6.1), quake(later, 6.2)) == []
    assert cases(quake(0, 6.1), quake(0, 6.2)) == []
    assert cases(quake(0, 6.1), quake(0, 6.2), quake(30, 6.3), quake(121, 6.4)) == [64]
    assert cases(quake(0, 6.1), quake(0, 6.2, lat=5.0)) == [61, 62]


def test_no_case_before_the_first_day_or_in_the_last_ten() -> None:
    first = (lac.FIRST_DAY - DAY0) / timedelta(days=1)
    assert cases(quake(first - 0.001)) == []
    assert cases(quake(first)) == [60]
    assert cases(quake(first - 1, 6.1), quake(first + 1)) == []  # it blocks all the same
    retrieved = lac.microseconds(DAY0 + timedelta(days=100))
    assert cases(quake(90), retrieved=retrieved) == []
    assert cases(quake(89.9), retrieved=retrieved) == [60]


def test_a_case_in_or_beside_a_reserved_area_is_left_out() -> None:
    for lat, lon in ((36.0, -120.0), (28.0, 84.0), (38.0, 38.5)):
        assert cases(quake(0, lat=lat, lon=lon)) == []
    # M 7.5 reaches 289 km; (28, 83) lies in the Nepal polygon and 222 km from the case
    case = quake(0, 7.5, lat=26.0, lon=83.0)
    assert cases(case) == [75]
    assert cases(case, quake(5, lat=28.0, lon=83.0)) == []
    assert cases(case, quake(11, lat=28.0, lon=83.0)) == [75]
    assert cases(case, quake(5, lat=25.0, lon=83.0)) == [75]  # as near, and not reserved
    # out of the reach of a smaller case
    assert cases(quake(0, 6.5, lat=26.0, lon=83.0), quake(5, lat=28.0, lon=83.0)) == [65]


def test_a_magnitude_above_the_tables_end_is_capped() -> None:
    assert cases(quake(0, 9.4)) == cases(quake(0, 9.6)) == [94]


# ---------------------------------------------------------------- never what followed
def test_a_case_is_a_zone_a_region_and_a_magnitude() -> None:
    assert [f.name for f in dataclasses.fields(lac.Found)] == ["zone", "region", "tenths"]
    found = lac.open_cases(synthetic(quake(0)), END, lac.places())
    assert all(getattr(found, f.name).dtype == np.int64 for f in dataclasses.fields(found))
    assert not hasattr(found, "__dict__")


@pytest.mark.parametrize("magnitude", [6.0, 6.9, 7.5, 8.2])
def test_an_earthquake_after_a_case_leaves_the_cases_as_they_were(magnitude: float) -> None:
    alone = lac.open_cases(synthetic(quake(0, magnitude)), END, lac.places())
    assert len(alone.zone) == 1
    for size in (6.0, magnitude, magnitude + 0.3):
        both = synthetic(quake(0, magnitude), quake(1, size))
        assert same(alone, lac.open_cases(both, END, lac.places()))


def test_a_follower_blocks_a_later_earthquake_and_so_reaches_the_number_of_cases() -> None:
    """Found by the attack on the result: the program records nothing about what followed a case,
    but a follower is an earlier earthquake for whatever comes next."""
    two = lac.open_cases(synthetic(quake(0), quake(95)), END, lac.places())
    one = lac.open_cases(synthetic(quake(0), quake(6), quake(95)), END, lac.places())
    assert (len(two.zone), len(one.zone)) == (2, 1)


def test_what_comes_later_than_ten_days_after_cannot_change_a_case() -> None:
    """On a whole SYNTHETIC catalogue: cut at any day, it opens the same cases up to there."""
    every = lac.synthetic_catalogue(7, 300)
    whole = lac.open_cases(every, END, lac.places())
    for year in (2018, 2021, 2024):
        cut = lac.microseconds(datetime(year, 6, 1, tzinfo=UTC))
        part = lac.open_cases(every.take(np.flatnonzero(every.time < cut)), cut, lac.places())
        assert 0 < len(part.zone) < len(whole.zone)
        assert same(part, whole, len(part.zone))


def test_the_code_names_nothing_that_followed() -> None:
    tree = ast.parse(Path(lac.__file__).read_text(encoding="utf-8"))
    for node in ast.walk(tree):  # docstrings out; comments are not in a tree
        for name, value in ast.iter_fields(node):
            if name == "body" and isinstance(value, list):
                value[:] = [
                    s
                    for s in value
                    if not (
                        isinstance(s, ast.Expr)
                        and isinstance(s.value, ast.Constant)
                        and isinstance(s.value.value, str)
                    )
                ]
    code = ast.unparse(tree).lower()
    assert "open_cases" in code
    for word in ("success", "followed_by", "as_large", "apply_rule"):
        assert word not in code


# ---------------------------------------------------------------- the word
def test_the_marks() -> None:
    assert lac.REPETITIONS == 1000
    assert lac.needed(1000) == 838


def layout(n: int, zones: int) -> lac.Found:
    """SYNTHETIC cases in subduction zones, M 6.0 to 7.0."""
    rng = np.random.default_rng(5)
    region = np.full(n, lac.REGIONS.index("SZ-GENERIC"), dtype=np.int64)
    return lac.Found(rng.integers(0, zones, n), region, rng.integers(60, 71, n))


def test_many_cases_are_enough_and_few_are_not() -> None:
    assert lac.is_enough(layout(1500, 150), 60)
    assert not lac.is_enough(layout(150, 40), 60)
    assert not lac.is_enough(layout(0, 1), 60)


@pytest.mark.parametrize("n", [150, 900])
def test_stopping_early_does_not_change_the_word(n: int) -> None:
    found = layout(n, 150)
    assert lac.is_enough(found, FEW) == lac.is_enough(found, FEW, stop_early=False)


def test_the_word_needs_both_truths(monkeypatch: pytest.MonkeyPatch) -> None:
    for bad in lac.TRUTH_TIES:
        monkeypatch.setattr(lac, "made_up_outcomes", lambda _found, tie, _rng: tie)
        monkeypatch.setattr(lac, "says_too_low", lambda tie, _rng, bad=bad: tie != bad)
        assert not lac.is_enough(layout(5, 2), FEW)
    monkeypatch.setattr(lac, "says_too_low", lambda _tie, _rng: True)
    assert lac.is_enough(layout(5, 2), FEW)


def test_a_synthetic_run_prints_one_line_and_writes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(lac, "REPETITIONS", FEW)
    monkeypatch.chdir(tmp_path)
    said = []
    for _ in range(2):
        assert lac.main(["--synthetic", "3", "--about", "200"]) == 0
        out, err = capsys.readouterr()
        assert out in {"SYNTHETIC: enough\n", "SYNTHETIC: not enough\n"}
        assert err == ""
        said.append(out)
    assert said[0] == said[1]
    assert list(tmp_path.iterdir()) == []


def test_an_error_is_not_repeated(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def fails(*_: object) -> None:
        msg = "shape (1234, 999)"
        raise MemoryError(msg)

    monkeypatch.setattr(lac, "open_cases", fails)
    assert lac.main(["--synthetic", "3", "--about", "50"]) == 2
    assert capsys.readouterr() == ("", "refused: the count could not be finished\n")


# ---------------------------------------------------------------- refusals
def write_synthetic_csv(path: Path, every: lac.Earthquakes) -> None:
    """A SYNTHETIC catalogue under ComCat's column names, with a column that is not read."""
    with path.open("w", newline="", encoding="utf-8") as f:
        out = csv.writer(f)
        out.writerow([*lac.COLUMNS_READ, "place"])
        out.writerow(["2013-01-01T00:00:00.000Z", 0, 0, 10, 5.0, "mb", "SYNTHETIC"])
        for i in range(len(every.time)):
            when = lac.EPOCH + timedelta(microseconds=int(every.time[i]))
            out.writerow(
                [
                    when.isoformat().replace("+00:00", "Z"),
                    every.latitude[i],
                    every.longitude[i],
                    every.depth[i],
                    every.tenths[i] / 10.0,
                    "Mww" if every.moment[i] else "mb",
                    "SYNTHETIC",
                ]
            )


def test_a_written_list_reads_back_and_bad_ones_are_refused(tmp_path: Path) -> None:
    every = lac.synthetic_catalogue(4, 50)
    path = tmp_path / "synthetic.csv"
    write_synthetic_csv(path, every)
    read = lac.read_catalogue(path.read_bytes())
    for f in dataclasses.fields(every):
        assert np.array_equal(getattr(read, f.name)[1:], getattr(every, f.name))
    head = ",".join(lac.COLUMNS_READ)
    row = "{},0,0,10,{},mww"
    old = "2013-03-22T00:00:00Z"
    good = f"{head}\n{row.format(old, '6.05')}\n{row.format(old, '5.95')}\n"
    assert lac.read_catalogue(good.encode()).tenths.tolist() == [61, 60]
    for bad in (
        "",
        head,
        f"{head}\n{row.format('2013-03-22T00:00:01Z', 6)}",  # starts too late
        f"{head}\n{row.format('2013-03-22T00:00:00', 6)}",  # no time zone
        f"{head}\n{row.format(old, '')}",
        f"{head}\n{row.format(old, 'nan')}",
        f"time,latitude,longitude,depth,mag\n{old},0,0,10,6",
    ):
        with pytest.raises(lac.CountRefusedError):
            lac.read_catalogue(bad.encode())


def refused(capsys: pytest.CaptureFixture[str], file: Path, root: Path) -> str:
    assert lac.main(["--catalogue", str(file)], root) == 2
    out, err = capsys.readouterr()
    assert out == ""
    assert err.startswith("refused: ")
    assert err.count("\n") == 1
    return err.removeprefix("refused: ").strip()


def test_the_real_repository_refuses_every_file_today(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert not (lac.ROOT / lac.APPROVAL).exists()
    path = tmp_path / "synthetic.csv"
    write_synthetic_csv(path, lac.synthetic_catalogue(4, 50))
    assert refused(capsys, path, lac.ROOT) == "the rule is a draft"


def git(root: Path, *words: str) -> None:
    subprocess.run(["git", "-C", str(root), *words], check=True, capture_output=True)


def commit(root: Path) -> None:
    git(root, "add", "-A")
    git(root, "commit", "-q", "--allow-empty", "-m", "made up for a test")


def approve(root: Path, approval: dict[str, Any]) -> None:
    path = root / lac.APPROVAL
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(approval), encoding="utf-8")


def made_up_tree(root: Path) -> Path:
    """Copies of the files the program reads, in a folder of pytest's; returns the rule's place."""
    shutil.copytree(lac.ROOT / lac.REGIME, root / lac.REGIME)
    for region in lac.RESERVED:
        folder = root / "data/regions" / region
        folder.mkdir(parents=True)
        shutil.copy(lac.ROOT / "data/regions" / region / "region.json", folder)
    rule = root / lac.RULE
    rule.parent.mkdir(parents=True)
    return rule


def test_a_file_needs_a_committed_approval_that_names_it(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The file is SYNTHETIC, and the rule without its draft line and the approval exist only in a
    git repository made in pytest's temporary folder. Nobody approved anything."""
    monkeypatch.setattr(lac, "REPETITIONS", FEW)
    for name in [k for k in lac.os.environ if k.startswith("GIT_")]:
        monkeypatch.delenv(name)
    root, file = tmp_path / "repository", tmp_path / "synthetic.csv"
    write_synthetic_csv(file, lac.synthetic_catalogue(4, 120))
    rule = made_up_tree(root)
    draft = (lac.ROOT / lac.RULE).read_text(encoding="utf-8")
    assert draft.count("Status:") == 1
    for spelt in ("Status:  DRAFT", "**Status: DRAFT**", "Status: draft", "- Status: FROZEN", ""):
        rule.write_text(draft.replace(lac.DRAFT_LINE, spelt), encoding="utf-8")
        assert refused(capsys, file, root) == "the rule is a draft"
    rule.write_text(draft.replace(lac.DRAFT_LINE, lac.FROZEN_LINE), encoding="utf-8")
    assert lac.ZONES_ARE_A_STAND_IN
    assert refused(capsys, file, root) == "the zones in the program are a stand-in"
    monkeypatch.setattr(lac, "ZONES_ARE_A_STAND_IN", False)  # only here, to reach the rest
    assert refused(capsys, file, root) == "no committed approval"  # not a repository yet
    git(root, "init", "-q")
    git(root, "config", "user.name", "nobody")
    git(root, "config", "user.email", "nobody@example.invalid")
    git(root, "config", "commit.gpgsign", "false")
    git(root, "config", "core.autocrlf", "false")
    git(root, "config", "maintenance.auto", "false")
    git(root, "config", "gc.auto", "0")
    git(root, "config", "core.hooksPath", str(tmp_path / "no-hooks"))
    commit(root)
    assert refused(capsys, file, root) == "no committed approval"

    right = {
        "approved_by": "nobody, a test",
        "approved_on": "2027-01-02",
        "rule_sha256": hashlib.sha256(rule.read_bytes()).hexdigest(),
        "catalogue_sha256": hashlib.sha256(file.read_bytes()).hexdigest(),
        "program_sha256": lac.program(),
        "retrieved_at": "2027-01-02T00:00:00Z",
    }
    approve(root, right)
    assert refused(capsys, file, root) == "no committed approval"  # on disk alone
    commit(root)
    approve(root, right | {"approved_on": "2027-01-03"})
    assert refused(capsys, file, root) == "the approval on disk is not the committed one"

    incomplete = "the approval is incomplete or cannot be read"
    another_rule = "the rule is not the committed rule that was approved"
    for wrong, reason in (
        *(({k: v for k, v in right.items() if k != key}, incomplete) for key in right),
        (right | {"approved_by": " "}, incomplete),
        (right | {"retrieved_at": "2027-01-02T00:00:00"}, incomplete),
        (right | {"rule_sha256": "0" * 64}, another_rule),
        (right | {"program_sha256": "0" * 64}, "the program is not the one that was approved"),
        (right | {"catalogue_sha256": "0" * 64}, "the file is not the one that was approved"),
    ):
        approve(root, wrong)
        commit(root)
        assert refused(capsys, file, root) == reason

    approve(root, right)
    commit(root)
    before = sorted(tmp_path.rglob("*"))
    assert lac.main(["--catalogue", str(file)], root) == 0
    out, err = capsys.readouterr()
    assert out in {"enough\n", "not enough\n"}
    assert err == ""
    assert sorted(tmp_path.rglob("*")) == before

    kept = rule.read_bytes()
    rule.write_bytes(kept + b"edited\n")
    assert refused(capsys, file, root) == another_rule
    rule.write_bytes(kept + f"{lac.DRAFT_LINE}\n".encode())
    assert refused(capsys, file, root) == "the rule is a draft"
