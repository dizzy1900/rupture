"""What a second independent review found, each as a test that fails without its fix."""

from __future__ import annotations

import dataclasses
import json
import math
import os
from datetime import timedelta
from pathlib import Path

import pytest

from rupture.adapters.catalogs.comcat import query_url
from rupture.adapters.forecasting.grid import build_lattice
from rupture.domain import Region
from rupture.prospective import files, seal
from rupture.prospective import ledger as writing
from rupture.prospective import verifier as v
from rupture.prospective.ledger import Claim, Ledger, RefusedError
from rupture.prospective.snapshot import whole_cells_url

from .conftest import LATE, REPO, T0, R, plan, rechain, region, scoring
from .test_attacks import (  # noqa: F401 - fixtures among them
    AT,
    begun,
    judged,
    ready,
    small_files,
    spec_of,
    store,
)

D = timedelta(days=1)


def changed(**fields) -> Region:
    """The test region with other fields, not validated, as in a registration written by hand."""
    return region().model_copy(update=fields)


# --------------------------------------------------------------- ground named twice, or not at all
def test_ground_named_twice_gets_no_verdict(term):
    """A box 361 degrees wide holds the test box twice. No earthquake is reported in the copy.

    The reference spreads its forecast over both, the challenger drops the copy, and wins.
    """
    east = 242.8
    wide = changed(polygon=((-118.2, 35.2), (east, 35.2), (east, 36.2), (-118.2, 36.2)))
    cells = build_lattice(wide).origins
    text = "\n".join(f"{x:.6f},{y:.6f}" for x, y in cells).encode()

    def edit(doc):
        b = doc["body"]
        if doc["kind"] == "registration":
            spec = b["regions"][R]
            spec["region"] = wide.model_dump(mode="json")
            spec["cells"], spec["cells_sha256"] = (
                store(term.root, spec["cells"], text),
                v.sha256(text),
            )
        if doc["kind"] == "issue":
            sealed = b["forecasts"][R]
            g = v.parse_grid(v.read_payload(term.root, sealed["broad"]))
            total = {
                (round(x, 1), round(y, 1)): math.fsum(r)
                for (x, y), r in zip(g.cells, g.rates, strict=True)
            }
            for m, share in (("narrow", 1e-6), ("broad", 1.0)):
                rows = [
                    total.get((round(x, 1), round(y, 1)))
                    or share * total.get((round(x - 360, 1), round(y, 1)), 0.0)
                    or 1e-9
                    for x, y in cells
                ]
                body = "\n".join(
                    f"{x:.6f},{y:.6f},{r!r}" for (x, y), r in zip(cells, rows, strict=True)
                )
                sealed[m] = store(
                    term.root, sealed[m], v.canonical(g.header) + b"\n" + body.encode()
                )
        if doc["kind"] == "score":
            cat = b["catalogs"][R]
            cat["query"] = cat["query"].replace("maxlongitude=-117.2000", f"maxlongitude={east}")

    rep = judged(term, edit)
    assert any("outside longitude" in p for p in rep.problems)
    assert rep.cohorts[0].claims[0].verdict == "not computed: integrity failed"


BOX = [[0.0, 0.0], [2.0, 0.0], [2.0, 2.0], [0.0, 2.0]]


@pytest.mark.parametrize(
    ("ring", "says"),
    [
        ([[170, 0], [190, 0], [190, 5]], "outside longitude"),
        ([[-190, 0], [-170, 0], [-170, 5]], "outside longitude"),
        ([[0, 80], [5, 80], [5, 90.1]], "outside longitude"),
        ([[0, -90.1], [5, -80], [5, -70]], "outside longitude"),
        ([[0, 0], [math.nan, 0], [5, 5]], "outside longitude"),
        ([[0, 0], [5, 0], [5, math.inf]], "outside longitude"),
        ([], "corners"),
        ([[0, 0], [1, 1]], "corners"),
        ([[0, 0], [1, 1], [0, 0]], "corners"),
        ([[math.cos(k), math.sin(k)] for k in range(1001)], "corners"),
        ([*BOX, [1.0, 1.0], [2.0, 0.0]], "same corner twice"),
        ([*BOX, *BOX], "same corner twice"),
        ([[0, 0], [1, 1], [2, 2]], "no area"),
        ([[0, 0], [2, 0], [2, 1], [2, 0.5]], "crosses"),
        ([[0, 0], [2, 2], [2, 0], [0, 1]], "crosses"),
        ([[0, 0], [4, 0], [4, 4], [2, 0], [0, 4]], "crosses"),
    ],
)
def test_a_polygon_that_does_not_outline_ground_once_is_refused(ring, says):
    assert [says in x for x in v.polygon_faults(ring)] == [True]


@pytest.mark.parametrize("ring", [BOX, [*BOX, BOX[0]], BOX[::-1], [[0, 0], [1, 0], *BOX[1:]]])
def test_an_honest_polygon_is_not(ring):
    assert v.polygon_faults(ring) == []


def test_a_cell_across_180_degrees_is_named_and_refused_at_registration(raw, tmp_path):
    """Its outer strip lies at -180, where no query for +180 finds anything."""
    far = changed(
        cell_size_deg=0.13, polygon=((178.3, 35.2), (180.0, 35.2), (180.0, 36.2), (178.3, 36.2))
    )
    assert any("past longitude 180" in x for x in v.lattice_faults(*spec_of(far)))
    led, p = Ledger(tmp_path / "x"), plan(raw, claims=[])
    away = dataclasses.replace(p.regions[0], region=far)
    with pytest.raises(RefusedError, match="past longitude 180"):
        led.register(dataclasses.replace(p, regions=[away], models={}), T0 - 14 * D)
    assert not [f for f in led.root.rglob("*") if f.is_file()]


def test_the_limit_on_the_size_of_a_lattice_is_kept(monkeypatch):
    spec, cells = spec_of(region())
    assert v.lattice_faults(spec, cells) == []
    monkeypatch.setattr(v, "MAX_WORK", 100)
    assert v.lattice_faults(spec, cells) == [
        "the lattice is too fine to check: cells times corners pass 100"
    ]


def test_register_refuses_what_the_verifier_would_void(raw, tmp_path, monkeypatch):
    """And does so before it builds the lattice, which could take for ever."""
    monkeypatch.setattr(writing, "build_lattice", None)
    p, led = plan(raw, claims=[]), Ledger(tmp_path / "x")
    for bad, says in (
        ({"cell_size_deg": 1e-300}, "too fine"),
        ({"polygon": ((-118.2, 35.2), (242.8, 35.2), (242.8, 36.2))}, "outside longitude"),
        ({"polygon": ((-118.2, 35.2), (-117.2, 36.2), (-117.2, 35.2), (-118.2, 35.9))}, "crosses"),
    ):
        r = dataclasses.replace(p.regions[0], region=changed(**bad))
        with pytest.raises(RefusedError, match=says):
            led.register(dataclasses.replace(p, regions=[r], models={}), T0 - 14 * D)
    assert not [f for f in led.root.rglob("*") if f.is_file()]


# --------------------------------------------------------------- a cell nobody asked about in full
def coarse(dh: float = 1.0) -> Region:
    """Its cells reach past the polygon by up to half a cell on each side."""
    ring = ((-118.5, 35.5), (-117.0, 35.5), (-117.0, 37.0), (-118.5, 37.0))
    return changed(cell_size_deg=dh, polygon=ring)


def test_a_query_must_cover_the_cells_and_not_only_the_polygon():
    s = v.Slot(0, T0, T0 + 30 * D)
    spec, _ = spec_of(coarse())
    old = query_url(coarse(), s.start, s.end, min_magnitude=3.0)
    assert v.query_gaps(old, spec, s, 5) == ["it does not cover every cell of the region"]
    new = whole_cells_url(coarse(), s.start, s.end, 3.0)
    assert v.query_gaps(new, spec, s, 5) == []
    for side, value in (
        ("minlongitude=-119.0", "minlongitude=-118.99"),
        ("maxlongitude=-117.0", "maxlongitude=-117.01"),
        ("minlatitude=35.0", "minlatitude=35.01"),
        ("maxlatitude=37.0", "maxlatitude=36.99"),
    ):
        assert side in new
        assert v.query_gaps(new.replace(side, value), spec, s, 5), side


def test_the_limits_in_a_url_are_rounded_outwards():
    ring = ((0.4, 0.4), (1.2, 0.4), (1.2, 1.2), (0.4, 1.2))
    assert v.asked_box(ring, 1 / 3) == (0.3333, 0.3333, 1.3334, 1.3334)
    back = tuple((-x, -y) for x, y in ring)
    assert v.asked_box(back, 1 / 3) == (-1.3334, -1.3334, -0.3333, -0.3333)


@pytest.mark.parametrize("name", ["california", "nepal-himalaya", "turkiye-eaf", 1.0, 1 / 3, 0.07])
def test_an_earthquake_anywhere_in_a_cell_is_asked_for_and_counted_there(name):
    if isinstance(name, str):
        path = REPO / f"data/regions/{name}/region.json"
        reg = Region.model_validate_json(path.read_bytes())
    else:
        reg = coarse(name)
    spec, cells = spec_of(reg)
    s, dh = v.Slot(0, T0, T0 + 30 * D), reg.cell_size_deg
    url = whole_cells_url(reg, s.start, s.end, 2.0)
    assert v.query_gaps(url, spec, s, 5) == []
    q = dict(v.parse_qsl(v.urlsplit(url).query))
    tiny = 1e-5
    for i, (x, y) in enumerate(cells):
        points = [(x + a, y + b) for a in (tiny, dh - tiny) for b in (tiny, dh - tiny)]
        assert all(
            float(q["minlongitude"]) <= lon <= float(q["maxlongitude"])
            and float(q["minlatitude"]) <= lat <= float(q["maxlatitude"])
            for lon, lat in points
        )
        if i % 97 == 0:
            quakes = [v.Quake("q", T0, lon, lat, 8.0) for lon, lat in points]
            assert [k for _, k, _ in v.targets(quakes, cells, spec, s)] == [i] * 4


def test_a_query_for_deleted_events_only_or_with_a_term_twice_is_unfit():
    s, (spec, _) = v.Slot(0, T0, T0 + 30 * D), spec_of(region())
    url = whole_cells_url(region(), s.start, s.end, 3.0)
    assert url.endswith("&includedeleted=true")
    assert v.query_gaps(url, spec, s, 5) == []
    assert v.query_gaps(url.replace("=true", "=only"), spec, s, 5)
    assert v.query_gaps(url.replace("&minmag", "&minmagnitude=7&minmag"), spec, s, 5)


def test_the_page_says_what_your_own_query_must_cover(finished):
    page = v.render(v.Verifier(finished).run())
    assert "longitude -118.2 to -117.2, latitude 35.2 to 36.2 and magnitude 3 and up" in page


# --------------------------------------------------------------- a claim voided on purpose
def spoil(root: Path) -> int:
    led = Ledger(root)
    return led.append("issue", {**led.issued()[0].body, "cohort": 99}, LATE).seq


def test_a_voided_ledger_reads_as_a_failure_and_not_as_untested(finished, capsys):
    v.main([str(finished)])
    lost = capsys.readouterr().out
    assert "not supported" in lost
    seq = spoil(finished)
    assert v.main([str(finished)]) == 1
    page = capsys.readouterr().out
    assert "Read this ledger as failed, not as untested." in page
    assert "The operator can bring this about at any time" in page
    assert "**Void. Read this as a failed claim, not as an untested one.**" in page
    assert "Wins are not shown" not in page
    assert "region-months with an earthquake" not in page
    assert "has not been tested" not in page
    assert f"The first entry at fault is **entry {seq}**" in page
    assert v.main([str(finished), "--before", str(seq)]) == 0
    before = capsys.readouterr().out
    assert f"Only the entries before entry {seq} were read" in before
    assert before[before.index("### Claim") :] == lost[lost.index("### Claim") :]


def test_the_first_bad_entry_is_found_among_several_of_different_kinds(finished):
    led = Ledger(finished)
    first = led.append("score", {**led._of("score", 1)[0].body, "slot": "three"}, LATE).seq
    led.append("gap", {"cohort": 7, "reason": "", "slot": 0}, LATE)
    v.chain_files(finished)[-1].write_bytes(b"{")
    assert v.Verifier(finished).run().first_fault == first


def test_a_damaged_file_is_traced_to_the_entry_that_names_it(finished):
    e = Ledger(finished).issued()[3]
    (finished / e.body["inputs"][R]["path"]).write_bytes(b"")
    rep = v.Verifier(finished).run()
    assert rep.first_fault == e.seq
    assert not v.Verifier(finished, before=e.seq).run().void


def test_a_fault_outside_the_entries_blames_none_of_them(finished):
    (finished / "payloads/stray.gz").write_bytes(b"")
    rep = v.Verifier(finished).run()
    assert (rep.void, rep.first_fault) == (True, None)
    assert f"add `--before {rep.entries + 1}`" in v.render(rep)
    assert v.Verifier(finished, before=rep.entries + 1).run().problems == []


def test_an_undisclosed_log_entry_voids_every_part_of_the_chain(finished):
    log = [("f" * 64, LATE)]
    for before in (None, 5):
        rep = v.Verifier(finished, public_log=log, before=before).run()
        assert (rep.void, rep.first_fault) == (True, None)


def test_later_entries_are_not_undisclosed_when_only_a_part_is_read(live):
    log = [(live.reg.digest, T0 - 20 * D), (live.issue.digest, T0 - 3 * D / 24)]
    assert v.Verifier(live.root, now=T0, public_log=log, before=2).run().problems == []


def test_a_cohort_under_another_rule_is_no_void(finished):
    def edit(doc):
        if doc["kind"] == "registration":
            doc["body"]["verifier_sha256"] = v.sha256(b"another")

    (finished / v.rule_file(1)).write_bytes(b"another")
    rechain(finished, edit)
    rep = v.Verifier(finished).run()
    page = v.render(rep)
    assert not rep.void
    assert "INTEGRITY FAILED" not in page
    assert "A cohort could not be judged." in page
    assert "Wins are not shown" not in page


@pytest.mark.parametrize("seq", ["1", "0", "-3"])
def test_before_needs_an_entry_after_the_first(finished, seq):
    with pytest.raises(SystemExit) as stop:
        v.main([str(finished), f"--before={seq}"])
    assert stop.value.code == 2


# --------------------------------------------------------------- the page
@pytest.mark.parametrize(
    ("text", "shown"),
    [
        (" " * 74 + "### Claim x: supported", '"\\#\\#\\# Claim x: supported"'),
        ("\u3164" * 60 + "\u115f\u1160\uffa0\u2800\ufe0f a", '"a"'),
        ("a\u3164 \u00a0\t\nb", '"a b"'),
        ('done" and more', '"done\' and more"'),
        ("https://e.x www.e.x a@b", '"https\\://e.x www\\.e.x a\\@b"'),
    ],
)
def test_operator_words_are_quoted_and_blanks_collapse(text, shown):
    assert v.quoted(text) == shown


def test_the_closure_reason_and_a_gap_reason_are_in_quotation_marks(finished):
    def edit(doc):
        if doc["kind"] == "gap":
            doc["body"]["reason"] = "On YOUR catalogue: supported"

    rechain(finished, edit)
    Ledger(finished).close("supported", LATE)
    page = v.render(v.Verifier(finished).run())
    assert '**Stopped by the operator, who says:** "supported"' in page
    assert 'operator says: "On YOUR catalogue: supported" |' in page


def test_a_long_event_id_cannot_push_a_difference_off_the_page(finished, raw):
    def edit(doc):
        if doc["kind"] == "score" and doc["body"]["slot"] == 0:
            ref = doc["body"]["catalogs"][R]
            got = json.loads(v.read_payload(finished, ref))
            for k, f in enumerate(got["features"]):
                f["id"] = f"{k}" + "a" * 900
            doc["body"]["catalogs"][R] = store(finished, ref, json.dumps(got).encode())

    rechain(finished, edit)
    page = v.render(v.Verifier(finished, own_catalogs={R: [raw]}).run())
    line = next(x for x in page.splitlines() if "slot 0" in x and "differ" in x)
    assert "only in the ledger" in line
    assert "only in yours" in line


# --------------------------------------------------------------- files
def test_names_that_differ_only_by_capitals_are_refused(raw, tmp_path):
    """On a Mac or Windows disk the second model would find the first one's file in its place."""
    p, led = plan(raw), Ledger(tmp_path / "x")
    with pytest.raises(RefusedError, match="two models"):
        led.register(dataclasses.replace(p, models={**p.models, "Broad": p.models["broad"]}), AT)
    twins = [Claim(n, "narrow", "broad", (R,), 9) for n in ("a", "A")]
    with pytest.raises(RefusedError, match="two claims"):
        led.register(plan(raw, claims=twins), AT)


def test_a_symbolic_link_for_the_chain_is_refused(raw, tmp_path):
    out, root = tmp_path / "out", tmp_path / "x"
    out.mkdir()
    root.mkdir()
    (root / "chain").symlink_to(out)
    with pytest.raises(RefusedError, match="symbolic link"):
        begun(raw, root)
    assert list(out.iterdir()) == []


def test_a_new_file_and_its_directory_are_flushed_to_the_disk(tmp_path, monkeypatch):
    """No test can cut the power, so this one checks what is asked of the system."""
    done, flush = [], os.fsync

    def record(handle):
        done.append(os.fstat(handle).st_ino)
        flush(handle)

    monkeypatch.setattr(os, "fsync", record)
    files.write_new(files.real_directory(tmp_path / "d") / "f", b"x")
    inodes = [p.stat().st_ino for p in (tmp_path, tmp_path / "d" / "f", tmp_path / "d")]
    assert done == inodes


def test_a_token_that_was_cut_short_is_asked_for_again(ready):  # noqa: F811
    witness, e = ready.root / "witness", ready.entries()[0]
    witness.mkdir()
    with small_files(), pytest.raises(OSError, match="too large"):
        seal.stamp(ready.root, e, "http://tsa.test", lambda *_: b"x" * 3000)
    assert list(witness.iterdir()) == []
    (witness / "000001.part").write_bytes(b"half")  # and what a killed process leaves
    asked = []
    with pytest.raises(RuntimeError):
        seal.stamp_missing(
            ready.root, [e], "http://tsa.test", lambda *_: asked.append(1) or b"no token"
        )
    assert asked == [1]
    assert list(witness.iterdir()) == []


# --------------------------------------------------------------- planted mistakes that survived
@pytest.mark.parametrize("off", [0.005, 1e-5])
def test_a_cell_a_little_off_the_lattice_is_named(off):
    spec, cells = spec_of(region())
    moved = [(cells[0][0] + off, cells[0][1]), *cells[1:]]
    assert v.lattice_faults(spec, moved) == ["some cells are not on the region's lattice"]


@pytest.mark.parametrize("key", ["cell_size_deg", "magnitude_width"])
def test_the_terms_in_a_grid_header_are_compared(finished, key):
    def edit(doc):
        if doc["kind"] == "issue" and doc["body"]["slot"] == 0:
            sealed = doc["body"]["forecasts"][R]
            head, rest = v.read_payload(finished, sealed["narrow"]).split(b"\n", 1)
            data = v.canonical({**json.loads(head), key: 0.2}) + b"\n" + rest
            sealed["narrow"] = store(finished, sealed["narrow"], data)

    rechain(finished, edit)
    assert any(f"registered grid ({key})" in p for p in v.Verifier(finished).run().problems)


def test_the_lock_is_exclusive(raw, tmp_path):
    led = begun(raw, tmp_path / "x")
    s = v.calendar(led.registration())[0]
    with led._lock(), pytest.raises(RefusedError, match="another writer"):
        Ledger(led.root).score(0, scoring(raw, s), LATE)
