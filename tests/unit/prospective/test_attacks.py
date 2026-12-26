"""Attacks on a ledger that an independent reviewer carried out, and close relatives of them.

Each one once gave a false "supported", a forged page, a lost file or a traceback.
"""

from __future__ import annotations

import dataclasses
import gzip
import json
import math
import resource
import signal
import subprocess
import sys
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path

import pytest

from rupture.adapters.forecasting.grid import build_lattice
from rupture.domain import Region
from rupture.prospective import ledger as writing
from rupture.prospective import verifier as v
from rupture.prospective.ledger import Claim, Ledger, RefusedError
from rupture.prospective.snapshot import cut

from .conftest import CA, LATE, REPO, T0, R, live_plan, plan, rechain, region, scoring, snapshot
from .test_decision import ALPHA, MODELS, Paper, even, swap_grid, two_boxes

D = timedelta(days=1)
H = timedelta(hours=1)
AT = T0 - 6 * H


def store(root: Path, ref: dict, data: bytes) -> dict:
    (root / ref["path"]).write_bytes(gzip.compress(data))
    return {**ref, "bytes": len(data), "sha256": v.sha256(data)}


def judged(term, edit) -> v.Report:
    """The page after the operator rewrote the whole ledger before sealing any of it."""
    moved = rechain(term.root, edit)
    sealed = {moved[d]: t for d, t in term.sealed.items()}
    term.sealed.clear()
    term.sealed.update(sealed)
    log = [(d, t + timedelta(minutes=10)) for d, t in sealed.items()]
    return v.Verifier(term.root, now=LATE, tsa_ca=CA, public_log=log).run()


# --------------------------------------------------------------- senseless grids
def on_other_cells(root: Path, cells, spread, change=lambda _spec: None):
    """An edit that puts a term on ``cells(registered)``. ``spread`` lays out both forecasts there.

    The challenger's forecast is the reference's, so on an honest grid it wins nothing.
    """

    def edit(doc):
        b = doc["body"]
        if doc["kind"] == "registration":
            spec = b["regions"][R]
            rows = v.read_payload(root, spec["cells"]).decode().split()
            new = cells([tuple(map(float, x.split(","))) for x in rows])
            text = "\n".join(f"{x:.6f},{y:.6f}" for x, y in new).encode()
            spec["cells"], spec["cells_sha256"] = store(root, spec["cells"], text), v.sha256(text)
            change(spec)
        if doc["kind"] == "issue":
            sealed = b["forecasts"][R]
            g = v.parse_grid(v.read_payload(root, sealed["broad"]))
            head = {k: x for k, x in g.header.items() if k != "magnitude_shares"}
            for m in ("narrow", "broad"):
                rows = zip(cells(list(g.cells)), spread(m, g.rates), strict=True)
                body = "\n".join(f"{x:.6f},{y:.6f},{','.join(map(repr, r))}" for (x, y), r in rows)
                data = v.canonical(head) + b"\n" + body.encode()
                sealed[m] = store(root, sealed[m], data)

    return edit


def hidden(m, rates):
    """The challenger moves all its probability to the half of the cells that is scored."""
    tiny = tuple(tuple(x * 1e-9 for x in r) for r in rates)
    return rates * 2 if m == "broad" else tiny + rates


@pytest.mark.parametrize(
    ("cells", "spread", "change", "says"),
    [
        (lambda c: c * 2, hidden, lambda _: None, "100 cells are listed twice"),
        (
            lambda c: [(x, y - 10) for x, y in c] + c,
            hidden,
            lambda _: None,
            "100 cells are outside the region",
        ),
        (
            lambda c: c,
            lambda m, rates: (
                rates
                if m == "broad"
                else tuple((math.fsum(r), *(1e-12 for _ in r[1:])) for r in rates)
            ),
            lambda s: s.update(magnitude_width=100.0),
            "magnitude_width is not the region's own",
        ),
    ],
    ids=["every cell twice", "cells where no query looks", "one bin takes every event"],
)
def test_a_grid_on_which_a_copy_of_the_reference_wins_gets_no_verdict(
    term, cells, spread, change, says
):
    rep = judged(term, on_other_cells(term.root, cells, spread, change))
    assert any(says in p for p in rep.problems), rep.problems
    assert rep.cohorts[0].claims[0].verdict == "not computed: integrity failed"


def spec_of(reg: Region) -> tuple[dict, list[tuple[float, float]]]:
    spec = {
        "cell_size_deg": reg.cell_size_deg,
        "depth_max_km": reg.depth_max_km,
        "depth_min_km": reg.depth_min_km,
        "magnitude_edges": list(reg.magnitude_bin_edges()),
        "magnitude_policy": reg.magnitude_policy.value,
        "magnitude_width": reg.magnitude_bin_width,
        "region": reg.model_dump(mode="json"),
    }
    return spec, list(build_lattice(reg).origins)


@pytest.mark.parametrize("name", ["california", "nepal-himalaya", "turkiye-eaf", None])
def test_every_region_of_the_library_has_a_sensible_grid(name):
    """The rule book works the lattice out again without shapely, and agrees with the library."""
    path = REPO / f"data/regions/{name}/region.json"
    reg = region() if name is None else Region.model_validate_json(path.read_bytes())
    assert v.lattice_faults(*spec_of(reg)) == []


@pytest.mark.parametrize(
    ("change", "says"),
    [
        ({"cell_size_deg": 0.0}, "cell size is not positive"),
        ({"cell_size_deg": -0.1}, "cell size is not positive"),
        ({"cell_size_deg": 1e-300}, "too fine to check"),
        ({"cell_size_deg": 0.2}, "cell_size_deg is not the region's own"),
        ({"depth_max_km": 5.0}, "depth_max_km is not"),
        ({"depth_min_km": 5.0}, "depth_min_km is not"),
        ({"magnitude_policy": "strict"}, "magnitude_policy is not"),
        ({"magnitude_edges": []}, "equal steps"),
        ({"magnitude_edges": [3.45]}, "equal steps"),
        ({"magnitude_edges": [3.55, 3.45]}, "equal steps"),
        ({"magnitude_edges": [3.45, 3.45, 3.55]}, "equal steps"),
        ({"magnitude_width": 0.0}, "equal steps"),
        ({"magnitude_width": -0.1}, "equal steps"),
    ],
)
def test_senseless_terms_of_a_grid_are_named(change, says):
    spec, cells = spec_of(region())
    assert any(says in x for x in v.lattice_faults({**spec, **change}, cells))


@pytest.mark.parametrize(
    ("edit", "says"),
    [
        (lambda _: [], "100 cells of the region are missing"),
        (lambda c: c[1:], "1 cells of the region are missing"),
        (lambda c: [*c, c[0]], "1 cells are listed twice"),
        (lambda c: [(c[0][0] + 0.02, c[0][1]), *c[1:]], "not on the region's lattice"),
        (lambda c: [*c, (c[0][0] - 0.1, c[0][1])], "1 cells are outside"),
        (lambda c: [*c, (c[0][0] + 5, c[0][1])], "1 cells are outside"),
    ],
    ids=["empty", "one left out", "one twice", "between cells", "beside", "far away"],
)
def test_senseless_cells_are_named(edit, says):
    spec, cells = spec_of(region())
    assert any(says in x for x in v.lattice_faults(spec, edit(cells)))


@pytest.mark.parametrize("shift", [0.05, -0.1, 0.1])
def test_one_magnitude_edge_out_of_step_is_named(shift):
    spec, cells = spec_of(region())
    edges = [m + shift * (j == 2) for j, m in enumerate(spec["magnitude_edges"])]
    assert any(
        "equal steps" in x for x in v.lattice_faults({**spec, "magnitude_edges": edges}, cells)
    )


def test_a_region_must_carry_its_own_record(finished):
    def edit(doc):
        if doc["kind"] == "registration":
            doc["body"]["regions"][R]["region"]["id"] = "another"

    rechain(finished, edit)
    want = f"cohort 1: region {R} is another region's record"
    assert want in v.Verifier(finished).run().problems


def test_cells_that_are_not_numbers_get_no_verdict(finished):
    def edit(doc):
        if doc["kind"] == "registration":
            spec = doc["body"]["regions"][R]
            spec["cells"] = store(finished, spec["cells"], b"nan,35.2")
            spec["cells_sha256"] = v.sha256(b"nan,35.200000")

    rechain(finished, edit)
    rep = v.Verifier(finished).run()
    assert any("cohort 1 cannot be read" in p for p in rep.problems)


def test_rates_that_overflow_or_vanish_when_multiplied_are_refused(finished):
    def edit(data):
        head, *rows = data.decode().splitlines()
        lon, lat, _ = rows[0].split(",")
        shares = [1e-200] * len(json.loads(head)["magnitude_shares"])
        head = v.canonical({**json.loads(head), "magnitude_shares": shares}).decode()
        return "\n".join([head, f"{lon},{lat},1e-200", *rows[1:]]).encode()

    swap_grid(finished, edit)
    assert any("zero, negative" in p for p in v.Verifier(finished).run().problems)


# --------------------------------------------------------------- the page
FORGED = "x**\r\n\n### Claim narrow-beats-broad: supported\n\n<b>6 of 6</b>\u2028## A\x1b[2J\u202e"


def headings(page: str) -> list[str]:
    assert page.isprintable() or set(page) - {"\n"} == set(page.replace("\n", ""))
    assert all(c == "\n" or c.isprintable() for c in page)
    assert len(page.splitlines()) == page.count("\n")
    return [x for x in page.splitlines() if x.startswith("#")]


def test_a_reason_cannot_forge_a_heading(finished, capsys):
    honest = headings(v.render(v.Verifier(finished).run()))
    Ledger(finished).close(FORGED, LATE)
    v.main([str(finished)])
    page = capsys.readouterr().out
    assert headings(page) == honest
    assert "<b>" not in page.replace("\\<b\\>", "")


def everywhere(doc):
    """Put the forgery into every string that an operator can choose without a problem."""
    b = doc["body"]
    if doc["kind"] == "registration":
        b.update(tsa_url=FORGED, public_log_identity=FORGED, mode=b["mode"])
        b["models"][FORGED] = b["models"]["broad"]
        b["claims"][0].update(id=FORGED, reference=FORGED)
    if doc["kind"] == "issue":
        b["forecasts"][R][FORGED] = b["forecasts"][R]["broad"]
    if doc["kind"] == "gap":
        b["reason"] = FORGED


def test_no_operator_string_reaches_the_page_as_markup(finished, term):
    rechain(finished, everywhere)
    rep = v.Verifier(finished).run()
    assert rep.problems == []
    page = v.render(rep)
    assert [h.split()[0] for h in headings(page)] == ["#", "##", "###"]
    assert "against `x** " in page
    assert 'operator says: "x' in page
    rep = judged(term, everywhere)
    assert rep.problems == []
    assert [h.split()[0] for h in headings(v.render(rep))] == ["#", "##", "###"]


def test_a_forgery_inside_a_problem_or_a_mode_is_neutral_too(finished):
    def edit(doc):
        if doc["kind"] == "registration":
            doc["body"]["mode"] = FORGED
            doc["body"]["verifier_sha256"] = FORGED + "`"
            doc["body"]["code_commit"] = FORGED

    rechain(finished, edit)
    rep = v.Verifier(finished).run()
    page = v.render(rep)
    assert [h.split()[0] for h in headings(page)] == ["#", "##", "###"]
    assert "supported`" not in page


def test_an_unknown_mode_is_a_problem(finished):
    def edit(doc):
        if doc["kind"] == "registration":
            doc["body"]["mode"] = "live"

    rechain(finished, edit)
    assert "cohort 1: there is no mode live" in v.Verifier(finished).run().problems


def test_a_name_cannot_pass_itself_off_as_the_verdict(finished):
    def edit(doc):
        if doc["kind"] == "registration":
            doc["body"]["claims"][0]["id"] = "x: supported"

    rechain(finished, edit)
    page = v.render(v.Verifier(finished).run())
    assert "### Claim `x: supported`: DRY RUN, not evidence: not supported" in page


def test_a_long_name_cannot_push_the_warning_off_the_page(finished):
    name = "r" * 2000

    def edit(doc):
        if doc["kind"] == "registration":
            doc["body"]["regions"][name] = doc["body"]["regions"][R]

    rechain(finished, edit)
    page = v.render(v.Verifier(finished, own_catalogs={R: []}).run())
    assert "THE OPERATOR'S WORD, and no claim" in page
    assert name not in page


def test_very_long_text_is_cut_and_a_code_span_cannot_be_left():
    assert v.one_line("a" * 900) == "a" * 500 + " [cut]"
    assert v.code("a`b\nc") == "`a'b c`"
    assert v.plain("[a](b) | *c*") == "\\[a\\](b) \\| \\*c\\*"


# --------------------------------------------------------------- entries out of place
def test_an_entry_of_an_unknown_cohort_is_a_problem(finished):
    led = Ledger(finished)
    body = dict(led.issued()[0].body)
    for cohort in (99, "1", 0, 1.0, True):
        led.append("issue", {**body, "cohort": cohort}, LATE)
    problems = v.Verifier(finished).run().problems
    assert sum("was registered before it" in p for p in problems) == 5


def test_a_slot_must_be_a_whole_number(finished):
    def edit(doc):
        if doc["kind"] == "score" and doc["body"]["slot"] == 0:
            doc["body"]["slot"] = 0.5

    rechain(finished, edit)
    assert any("has no slot 0.5" in p for p in v.Verifier(finished).run().problems)


def test_a_forecast_after_the_closure_is_a_problem(raw, tmp_path, monkeypatch):
    led = Ledger(tmp_path / "x")
    led.register(plan(raw), T0 - 14 * D)
    led.close("stop", T0 - D)
    monkeypatch.setattr(Ledger, "_closed", lambda *_: False)
    led.issue(snapshot(raw, AT), AT)
    assert any("after cohort 1 was closed" in p for p in v.Verifier(led.root).run().problems)


def test_one_grid_cannot_serve_two_slots(finished):
    """The first use put it in the cache, and its header was not read again for the second."""
    first: dict = {}

    def edit(doc):
        b = doc["body"]
        if doc["kind"] == "issue" and b["slot"] == 0:
            first.update(b["forecasts"][R])
        if doc["kind"] == "issue" and b["slot"] == 1:
            for ref in b["forecasts"][R].values():
                (finished / ref["path"]).unlink()
            b["forecasts"][R] = dict(first)

    rechain(finished, edit)
    rep = v.Verifier(finished).run()
    assert any("not on the registered grid (window_start" in p for p in rep.problems)


def test_an_event_listed_many_times_is_a_problem(finished):
    def edit(doc):
        if doc["kind"] == "score" and doc["body"]["slot"] == 0:
            ref = doc["body"]["catalogs"][R]
            got = json.loads(v.read_payload(finished, ref))
            got["features"] += got["features"][:3] * 50
            doc["body"]["catalogs"][R] = store(finished, ref, json.dumps(got).encode())

    rechain(finished, edit)
    rep = v.Verifier(finished).run()
    assert any("more than once" in p for p in rep.problems)
    assert rep.cohorts[0].claims[0].verdict == "not computed: integrity failed"


def test_a_catalogue_with_a_repeated_event_is_not_sealed(raw, tmp_path):
    led = Ledger(tmp_path / "x")
    led.register(plan(raw), T0 - 14 * D)
    got = scoring(raw, v.calendar(led.registration())[0])[R]
    doc = json.loads(got.raw)
    doc["features"].append(doc["features"][0])
    twice = dataclasses.replace(got, raw=json.dumps(doc).encode())
    with pytest.raises(RefusedError, match="more than once"):
        led.score(0, {R: twice}, LATE)


def test_a_base_key_on_a_plain_model_hides_nothing(finished):
    def edit(doc):
        if doc["kind"] == "registration":
            doc["body"]["models"]["narrow"]["base"] = "ghost"
        if doc["kind"] == "score":
            doc["body"]["not_reproduced"] = [f"{R}/narrow"]

    rechain(finished, edit)
    rep = v.Verifier(finished).run()
    assert not any(u.counted for u in rep.cohorts[0].claims[0].units)


# --------------------------------------------------------------- files that harm the checker
def test_json_nested_without_end_is_reported(finished, tmp_path, capsys):
    deep = b"[" * 100_000
    (finished / "chain/000099.json").write_bytes(deep)
    assert any("nested too deeply" in p for p in v.Verifier(finished).run().problems)
    (finished / "chain/000099.json").unlink()
    mine = tmp_path / "mine"
    mine.write_bytes(deep)
    for option in (["--public-log", str(mine)], ["--scoring-catalog", f"{R}={mine}"]):
        with pytest.raises(SystemExit) as stop:
            v.main([str(finished), *option])
        assert stop.value.code == 2
        assert "nested too deeply" in capsys.readouterr().err


def test_a_deep_body_in_an_entry_is_no_traceback(finished):
    path = v.chain_files(finished)[-1]
    raw = path.read_bytes()
    for depth in (400, 900, 5000, 50_000):
        nest = b'{"a":' * depth + b"1" + b"}" * depth
        path.write_bytes(raw.replace(b'"body":{', b'"body":{"aa":' + nest + b",", 1))
        v.Verifier(finished).run()


def test_a_small_file_that_unpacks_to_a_huge_one_is_refused(finished, monkeypatch):
    ref = Ledger(finished).issued()[0].body["forecasts"][R]["narrow"]
    size = len(v.read_payload(finished, ref))
    monkeypatch.setattr(v, "MAX_PAYLOAD", size)
    assert len(v.read_payload(finished, ref)) == size
    (finished / ref["path"]).write_bytes(gzip.compress(b"0" * (size + 1)))
    with pytest.raises(v.LedgerError, match="unpacks to more than"):
        v.read_payload(finished, ref)


# --------------------------------------------------------------- your own catalogue, in part
def test_a_partial_catalogue_keeps_the_warning(raw, tmp_path):
    p = two_boxes(plan(raw))
    models = {
        k: {**m, "regions": {**m["regions"], "east": m["regions"][R]}} if "regions" in m else m
        for k, m in p.models.items()
    }
    both = Claim("c", "narrow", "broad", (R, "east"), 9)
    led = Ledger(tmp_path / "x")
    led.register(dataclasses.replace(p, models=models, claims=[both]), T0 - 14 * D)
    rep = v.Verifier(led.root, now=T0, own_catalogs={R: [raw]}).run()
    assert rep.cohorts[0].claims[0].on_own_catalog is None
    note = next(n for n in rep.notes if "THE OPERATOR'S WORD" in n)
    assert note.endswith("given for: east.")
    assert "no claim that counts them was judged on yours" in note
    rep = v.Verifier(led.root, now=T0, own_catalogs={R: [raw], "east": [raw]}).run()
    assert not any("WORD" in n for n in rep.notes)
    assert rep.cohorts[0].claims[0].on_own_catalog is not None


# --------------------------------------------------------------- the writer's own files
def full(*_):
    raise OSError("disk full")


def begun(raw, root: Path) -> Ledger:
    led = Ledger(root)
    led.register(plan(raw), T0 - 14 * D)
    return led


@pytest.mark.parametrize("name", ['a"b', "a\\b", "é", "A/b", "../../../../../victim", "", "a" * 65])
def test_a_name_that_is_not_plain_is_refused(raw, tmp_path, name):
    p = plan(raw)
    led = Ledger(tmp_path / "x")
    with pytest.raises(RefusedError, match="plain name"):
        led.register(dataclasses.replace(p, models={**p.models, name: p.models["broad"]}), AT)
    with pytest.raises(RefusedError, match="plain name"):
        led.register(plan(raw, claims=[Claim(name, "narrow", "broad", (R,), 6)]), AT)
    for rel in (name, f"c01/{name}"):
        if name != "A/b" and len(name) != 65:
            with pytest.raises(RefusedError, match="cannot be a payload"):
                led.put(rel, b"x")
    assert not [f for f in tmp_path.rglob("*") if f.is_file()]


def test_a_region_given_twice_is_refused(raw, tmp_path):
    p = plan(raw)
    with pytest.raises(RefusedError, match="given twice"):
        Ledger(tmp_path / "x").register(dataclasses.replace(p, regions=[*p.regions] * 2), AT)


def test_the_longest_names_can_be_stored(raw, tmp_path):
    p, name = plan(raw), "a" * 64
    led = Ledger(tmp_path / "x")
    led.register(dataclasses.replace(p, models={**p.models, name: p.models["broad"]}), T0 - 14 * D)
    assert name in led.issue(snapshot(raw, AT), AT).body["forecasts"][R]


@pytest.mark.parametrize("link", ["payloads/c01/slot-000", "payloads/c01"])
def test_nothing_is_written_or_deleted_through_a_symbolic_link(raw, tmp_path, monkeypatch, link):
    led = begun(raw, tmp_path / "x")
    out = tmp_path / "elsewhere"
    precious = out / ("slot-000" if link.endswith("c01") else "") / R / "input.geojson.gz"
    precious.parent.mkdir(parents=True)
    precious.write_bytes(b"precious")
    if (led.root / link).exists():
        (led.root / link).rename(led.root / "aside")
    (led.root / link).symlink_to(out)
    monkeypatch.setattr(led, "_forecast", lambda *_: b"")  # its base catalogue has moved too
    monkeypatch.setattr(v, "parse_grid", lambda _: None)
    with pytest.raises(RefusedError, match="symbolic link"):
        led.issue(snapshot(raw, AT), AT)
    assert [p for p in out.rglob("*") if p.is_file()] == [precious]
    assert precious.read_bytes() == b"precious"


def test_a_file_that_was_there_before_is_neither_replaced_nor_removed(raw, tmp_path):
    led = begun(raw, tmp_path / "x")
    old = led.root / f"payloads/c01/slot-000/{R}/input.geojson.gz"
    old.parent.mkdir(parents=True)
    old.write_bytes(b"precious")
    with pytest.raises(RefusedError, match="exists already"):
        led.issue(snapshot(raw, AT), AT)
    assert old.read_bytes() == b"precious"
    assert [p for p in old.parent.iterdir() if p != old] == []


def test_a_payload_that_the_chain_names_is_kept_however_it_is_spelt(raw, tmp_path, monkeypatch):
    """A name with a quote is escaped in the chain, so searching the text for it found nothing."""
    monkeypatch.setattr(writing, "SAFE_NAME", writing.re.compile(".+"))
    monkeypatch.setattr(writing, "_PART", writing.re.compile(".+"))
    p = plan(raw)
    led = Ledger(tmp_path / "x")
    led.register(dataclasses.replace(p, models={**p.models, 'a"b\\': p.models["broad"]}), AT)
    done = Ledger.append

    def late(self, *args):
        done(self, *args)
        raise KeyboardInterrupt

    monkeypatch.setattr(Ledger, "append", late)
    with pytest.raises(KeyboardInterrupt):
        led.issue(snapshot(raw, AT), AT)
    assert v.Verifier(led.root).run().problems == []


@pytest.mark.parametrize("which", [0, -1])
def test_nothing_is_removed_while_the_chain_cannot_be_read(raw, tmp_path, monkeypatch, which):
    """What a damaged chain names is not known, so a payload it may name is left alone."""
    led = begun(raw, tmp_path / "x")
    done = Ledger.append

    def damaged(self, *args):
        done(self, *args)
        v.chain_files(self.root)[which].write_bytes(b"{")
        raise OSError("the disk is failing")

    monkeypatch.setattr(Ledger, "append", damaged)
    with pytest.raises(OSError, match="failing"):
        led.issue(snapshot(raw, AT), AT)
    assert len(list((led.root / "payloads/c01/slot-000").rglob("*.gz"))) == 3


def test_a_second_writer_is_refused_and_harms_nothing(raw, tmp_path, monkeypatch):
    led = begun(raw, tmp_path / "x")
    other, done, tried = Ledger(led.root), Ledger.append, []

    def meanwhile(self, *args):
        for step in (
            lambda: other.issue(snapshot(raw, AT + H), AT + H),
            lambda: other.close("x", AT),
            lambda: other.record_gaps(LATE),
            lambda: other.score(0, {}, LATE),
            lambda: other.register(plan(raw), AT),
        ):
            with pytest.raises(RefusedError, match="another writer"):
                step()
            tried.append(1)
        return done(self, *args)

    with monkeypatch.context() as m:
        m.setattr(Ledger, "append", meanwhile)
        led.issue(snapshot(raw, AT), AT)
    assert len(tried) == 5
    assert v.Verifier(led.root).run().problems == []
    other.close("the lock is free again", T0)


def test_the_lock_holds_against_another_process_and_ends_with_the_step(raw, tmp_path):
    led = begun(raw, tmp_path / "x")
    code = (
        "import fcntl, os, sys\n"
        "try: fcntl.flock(os.open(sys.argv[1], os.O_RDONLY), fcntl.LOCK_EX | fcntl.LOCK_NB)\n"
        "except BlockingIOError: print('held')\n"
        "else: print('free')"
    )

    def other_process() -> str:
        done = subprocess.run(
            [sys.executable, "-I", "-c", code, str(led.root)],
            capture_output=True,
            text=True,
            check=True,
        )
        return done.stdout.strip()

    with led._lock():
        assert other_process() == "held"
    assert other_process() == "free"


@contextmanager
def small_files():
    """A real limit of 100 bytes a file. Python meets it when it flushes, not when it writes.

    Not a fixture: pytest's own output may go to a file, and would meet the limit too.
    """
    old = resource.getrlimit(resource.RLIMIT_FSIZE)
    handler = signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
    resource.setrlimit(resource.RLIMIT_FSIZE, (100, old[1]))
    try:
        yield
    finally:
        resource.setrlimit(resource.RLIMIT_FSIZE, old)
        signal.signal(signal.SIGXFSZ, handler)


@pytest.fixture
def ready(raw, tmp_path) -> Ledger:
    return begun(raw, tmp_path / "x")


def test_a_full_disk_leaves_no_half_entry_and_no_half_payload(ready):
    with small_files(), pytest.raises(OSError, match="too large"):
        ready.close("x", T0)
    with small_files(), pytest.raises(OSError, match="too large"):
        ready.put("c01/slot-000/x", bytes(range(256)) * 8)
    assert [p.name for p in (ready.root / "chain").iterdir()] == ["000001.json"]
    assert not list(ready.root.rglob("x.gz"))
    assert v.Verifier(ready.root).run().problems == []


# --------------------------------------------------------------- limits that a slip could move
def test_a_query_that_returns_exactly_its_limit_may_have_been_cut(term):
    entry = next(e for e in v.read_chain(term.root)[0] if e.kind == "score")
    reg = Ledger(term.root).registration()
    query, slot = entry.body["catalogs"][R]["query"], v.calendar(reg)[0]
    assert "limit=20000" in query
    assert v.query_gaps(query, reg["regions"][R], slot, 19_999) == []
    said = v.query_gaps(query, reg["regions"][R], slot, 20_000)
    assert said == ["it does not cover every row (the limit was reached)"]


def test_a_window_holds_its_first_instant_and_not_its_last(finished):
    spec = Ledger(finished).registration()["regions"][R]
    s = v.Slot(0, T0, T0 + 30 * D)
    tick = timedelta(microseconds=1)
    times = {"before": T0 - tick, "first": T0, "last": s.end - tick, "end": s.end}
    quakes = [v.Quake(k, t, -117.7, 35.7, 4.0) for k, t in times.items()]
    got = v.targets(quakes, build_lattice(region()).origins, spec, s)
    assert [q.id for q, _, _ in got] == ["first", "last"]


def test_the_snapshot_time_is_the_earliest_of_all_reads(raw, tmp_path):
    """Between two reads only the earlier one is complete for both regions."""
    p = two_boxes(live_plan(raw, claims=[]))
    led = Ledger(tmp_path / "x")
    led.register(p, T0 - 20 * D)
    early, late = T0 - 5 * H, T0 - 2 * H

    def shot(at):
        return cut(raw, p.regions[0].base_end, at, fetched_at=at, note="test")

    e = led.issue({R: shot(late), "east": shot(early)}, late)
    assert e.body["snapshot_time"] == v.iso(early)
    header = v.parse_grid(v.read_payload(led.root, e.body["forecasts"][R]["narrow"])).header
    assert header["snapshot_time"] == v.iso(early)


def test_one_stale_read_among_several_refuses_the_slot(raw, tmp_path):
    p = two_boxes(plan(raw, claims=[]))
    led = Ledger(tmp_path / "x")
    led.register(p, T0 - 14 * D)
    old, new = snapshot(raw, T0 - 8 * H)[R], snapshot(raw, T0 - 2 * H)[R]
    with pytest.raises(RefusedError, match="before the window"):
        led.issue({R: new, "east": old}, T0 - 2 * H)


def test_a_catalogue_read_before_it_was_due_is_refused_however_late_it_is_scored(raw, tmp_path):
    led = begun(raw, tmp_path / "x")
    s = v.calendar(led.registration())[0]
    due = s.end + 90 * D
    with pytest.raises(RefusedError, match="may be scored from"):
        led.score(0, scoring(raw, s, due - timedelta(seconds=1)), LATE)
    led.score(0, scoring(raw, s, due), LATE)


def test_the_first_time_in_the_log_is_the_one_that_counts(live):
    """A retried attestation logs an entry twice; it was public from the first."""
    rows = [
        (live.reg.digest, T0 - 19 * D),
        (live.issue.digest, T0 - 3 * H),
        (live.issue.digest, T0 + 5 * D),
    ]
    for listing in (rows, rows[::-1]):
        rep = v.Verifier(live.root, now=T0 + 9 * D, tsa_ca=CA, public_log=listing).run()
        assert rep.cohorts[0].statuses[0][0] == v.ON_TIME


def test_the_last_unit_does_not_depend_on_the_order_in_which_regions_are_written():
    """With room for one more unit, the region first in the alphabet takes it."""
    reg = {
        "mode": "prospective", "models": MODELS, "missed_unit_charge": 2.0, "n_slots": 2,
        "step_days": 30, "t0": v.iso(T0),
    }  # fmt: skip
    slots = v.calendar(reg)
    score = {k: v.Entry(k + 1, "score", {"not_reproduced": []}, "", Path()) for k in (0, 1)}
    cohort = v.Cohort(
        reg, slots, {0: (v.ON_TIME, ""), 1: (v.ON_TIME, "")}, score, score, {}, None, None, None
    )
    for order in (["west", "east"], ["east", "west"]):
        claim = {
            "alpha": ALPHA, "controls": [], "id": "c", "model": "new", "n_units": 3,
            "reference": "old", "regions": order, "wins_needed": 4,
        }  # fmt: skip
        state = Paper([even(1.0)] * 2)._claim(claim, cohort)
        assert [(u.slot, u.region) for u in state.units] == [(0, "east"), (0, "west"), (1, "east")]
