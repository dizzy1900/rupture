from __future__ import annotations

import ast
import dataclasses
import json
import shutil
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import csep
import numpy as np
import pytest
import typer

from rupture.adapters.catalogs._common import normalise_magnitude_type
from rupture.adapters.forecasting.grid import build_lattice, magnitude_bin_indices
from rupture.adapters.forecasting.leakage import LeakageError
from rupture.adapters.forecasting.smoothed_poisson import SmoothedPoisson
from rupture.domain import ForecastGrid, MagnitudePolicy, MagnitudeRecord, Region
from rupture.pipelines.magnitudes import SourcedMagnitude, preferred_mw
from rupture.prospective import __main__ as cli
from rupture.prospective import dryrun, snapshot
from rupture.prospective import verifier as v
from rupture.prospective.ledger import Claim, Ledger, RefusedError, export_csep
from rupture.prospective.models import IssueTimes, PortForecaster

from .conftest import FIXTURE, LATE, REPO, SKIPPED, T0, R, live_plan, plan, region, scoring
from .conftest import snapshot as shot

H = timedelta(hours=1)
D = timedelta(days=1)


def read(raw: bytes) -> snapshot.Snapshot:
    return snapshot.Snapshot(raw, LATE, "test")


# --------------------------------------------------------------- an outsider's check
def test_the_rule_runs_with_nothing_but_the_files(finished):
    """Isolated interpreter, no site-packages: the verifier needs the standard library only."""
    cmd = [sys.executable, "-I", "-S", v.__file__, str(finished)]
    done = subprocess.run(cmd, capture_output=True, text=True, check=False, cwd="/")
    assert done.returncode == 0, done.stderr
    assert "Integrity: the files agree with each other" in done.stdout
    assert v.NOTICE in done.stdout


def test_the_rule_runs_on_the_python_that_macos_ships(finished, tmp_path):
    """With a listing whose times end in ``Z``, which Python 3.9 cannot read by itself."""
    listing = tmp_path / "log.jsonl"
    digests = [e.digest for e in v.read_chain(finished)[0]]
    listing.write_text(
        "".join(f'{{"digest": "{d}", "logged_at": "2026-12-16T10:00:00Z"}}\n' for d in digests)
    )
    old = shutil.which("python3.9") or "/usr/bin/python3"
    if not Path(old).exists():
        pytest.skip("no older Python here")
    minor = subprocess.run(
        [old, "-c", "import sys; print(sys.version_info[1])"], capture_output=True, text=True,
        check=False,
    ).stdout.strip()  # fmt: skip
    if minor not in ("9", "10"):
        pytest.skip(f"{old} is Python 3.{minor}, which does not test the older versions")
    cmd = [old, "-I", v.__file__, str(finished), "--public-log", str(listing)]
    done = subprocess.run(cmd, capture_output=True, text=True, check=False, cwd="/")
    assert done.returncode == 0, done.stderr


def test_the_rule_uses_nothing_newer_than_python_3_9():
    text = Path(v.__file__).read_text(encoding="utf-8")
    ast.parse(text, feature_version=(3, 9))
    assert "import UTC" not in text
    assert "strict=" not in text


def test_the_rule_imports_the_standard_library_only():
    names = set()
    for node in ast.walk(ast.parse(Path(v.__file__).read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom):
            assert node.level == 0
            names.add(node.module.split(".")[0])
        elif isinstance(node, ast.Import):
            names |= {a.name.split(".")[0] for a in node.names}
    assert "json" in names
    assert names <= sys.stdlib_module_names


# --------------------------------------------------------------- what the checker brings
AA = "a" * 64
GOOD = f'{{"digest": "{AA}", "logged_at": "2026-12-16T10:00:00+00:00"}}'


@pytest.mark.parametrize(
    "written",
    ['"2026-12-16T10:00:00Z"', '"2026-12-16T11:00:00+01:00"', "1797415200", '"1797415200"'],
)
def test_a_listing_may_state_the_time_as_the_log_does(tmp_path, written):
    path = tmp_path / "log.jsonl"
    path.write_text(f'\n{{"digest": "sha256:{AA.upper()}", "logged_at": {written}}}\n')
    want = datetime.fromisoformat("2026-12-16T10:00:00+00:00")
    assert v.read_public_log(path) == [(AA, want)]


@pytest.mark.parametrize(
    ("line", "says"),
    [
        ("not json", "line 2 of the listing"),
        ("[1, 2]", "line 2 of the listing"),
        (f'{{"digest": "{AA}"}}', "logged_at"),
        (f'{{"digest": "{AA}", "logged_at": "2026-12-16T10:00:00"}}', "without a timezone"),
        (f'{{"digest": "{AA}", "logged_at": "yesterday"}}', "line 2 of the listing"),
        (f'{{"digest": "{AA}", "logged_at": null}}', "neither an ISO time"),
        (f'{{"digest": "{AA}", "logged_at": true}}', "neither an ISO time"),
        (f'{{"digest": "{AA}", "logged_at": 1797415200000000}}', "line 2 of the listing"),
        (f'{{"digest": "{AA}", "logged_at": 0}}', "gives no time"),
        ('{"digest": "000001.json", "logged_at": 1797415200}', "is not a sha256"),
    ],
)
def test_a_bad_listing_is_named_and_not_a_traceback(finished, tmp_path, capsys, line, says):
    path = tmp_path / "log.jsonl"
    path.write_text(f"{GOOD}\n{line}\n")
    assert refused(capsys, str(finished), "--public-log", str(path)).count(says) == 1


def refused(capsys, *args: str) -> str:
    """What the checker is told when an argument cannot be used. Exit 1 would blame the ledger."""
    with pytest.raises(SystemExit) as stop:
        v.main(args)
    assert stop.value.code == 2
    return capsys.readouterr().err


@pytest.mark.parametrize(
    "text", ["nonsense", "[]", "{}", '{"features": [{}]}', '{"features": 3}', None]
)
def test_a_bad_scoring_catalogue_is_not_blamed_on_the_ledger(finished, tmp_path, capsys, text):
    path = tmp_path / "mine.geojson"
    if text is not None:
        path.write_text(text)
    err = refused(capsys, str(finished), "--scoring-catalog", f"{R}={path}")
    assert "is not a ComCat GeoJSON file" in err


def test_other_bad_arguments_are_named(finished, tmp_path, capsys):
    none = str(tmp_path / "none")
    assert "is not a ledger" in refused(capsys, none)
    assert "there is no file" in refused(capsys, str(finished), "--tsa-ca", none)
    assert "is not a program" in refused(capsys, str(finished), "--openssl", none)
    assert "the listing cannot be read" in refused(capsys, str(finished), "--public-log", none)
    assert "REGION=FILE" in refused(capsys, str(finished), "--scoring-catalog", "file")
    spelt = refused(capsys, str(finished), "--scoring-catalog", f"nepal={FIXTURE}")
    assert "no region 'nepal'" in spelt, "unused, it would silence THE OPERATOR'S WORD"


def test_every_forecast_is_reproducible_from_the_files(finished):
    for s in range(6):
        if s != SKIPPED:
            assert Ledger(finished).reproduce(s) == {f"{R}/broad": 0.0, f"{R}/narrow": 0.0}


def test_unreproducible_forecast_is_a_loss(raw, tmp_path, monkeypatch):
    led = Ledger(tmp_path / "x")
    led.register(plan(raw, n_slots=1, claims=[]), T0 - 14 * D)
    led.issue(shot(raw, T0 - 6 * H), T0 - 6 * H)
    monkeypatch.setattr(SmoothedPoisson, "__init__", _wider(SmoothedPoisson.__init__))
    e = led.score(0, scoring(raw, v.calendar(led.registration())[0]), LATE)
    assert e.body["not_reproduced"] == [f"{R}/broad", f"{R}/narrow"]


def _wider(init):
    def patched(self, *a, **k):
        init(self, *a, **{**k, "sigma_deg": 2 * k["sigma_deg"]})

    return patched


# --------------------------------------------------------------- refusals
def test_slot_is_filled_once_and_only_from_a_fresh_snapshot(raw, tmp_path):
    led = Ledger(tmp_path / "x")
    led.register(plan(raw), T0 - 14 * D)
    with pytest.raises(RefusedError, match="before the window"):
        led.issue(shot(raw, T0 - 24 * H), T0 - 24 * H)
    with pytest.raises(RefusedError, match="before the window"):
        led.issue(shot(raw, T0 - 1 * H), T0 - 2 * H)  # a snapshot from the future
    led.issue(shot(raw, T0 - 6 * H), T0 - 6 * H)
    with pytest.raises(RefusedError, match="already filled"):
        led.issue(shot(raw, T0 - 4 * H), T0 - 4 * H)


def test_scoring_waits_and_goes_in_order(raw, tmp_path):
    led = Ledger(tmp_path / "x")
    led.register(plan(raw), T0 - 14 * D)
    slots = v.calendar(led.registration())
    early = slots[0].end + 89 * D
    with pytest.raises(RefusedError, match="may be scored from"):
        led.score(0, scoring(raw, slots[0], early), early)
    with pytest.raises(RefusedError, match="slot 0 is next"):
        led.score(1, scoring(raw, slots[1]), LATE)
    led.score(0, scoring(raw, slots[0]), LATE)
    with pytest.raises(RefusedError, match="first score stands"):
        led.score(0, scoring(raw, slots[0]), LATE)


def test_scoring_needs_a_catalogue_for_every_region(raw, tmp_path):
    led = Ledger(tmp_path / "x")
    led.register(plan(raw), T0 - 14 * D)
    got = scoring(raw, v.calendar(led.registration())[0])
    for wrong in ({}, {"elsewhere": got[R]}, {**got, "elsewhere": got[R]}):
        with pytest.raises(RefusedError, match="one scoring catalogue per registered region"):
            led.score(0, wrong, LATE)
    assert len(led.entries()) == 1


# --------------------------------------------------------------- interrupted steps
def files(led: Ledger) -> set[str]:
    return {str(p.relative_to(led.root)) for p in led.root.rglob("*") if p.is_file()}


@pytest.mark.parametrize("stop", [KeyboardInterrupt, OSError("disk full")])
@pytest.mark.parametrize("step", ["register", "issue", "score"])
@pytest.mark.parametrize("where", ["put", "append"])
def test_an_interrupted_step_leaves_no_orphan_and_can_be_repeated(  # noqa: PLR0917
    raw, tmp_path, monkeypatch, stop, step, where
):
    led, at = Ledger(tmp_path / "x"), T0 - 6 * H
    steps = {
        "register": lambda: led.register(plan(raw), T0 - 14 * D),
        "issue": lambda: led.issue(shot(raw, at), at),
        "score": lambda: led.score(0, scoring(raw, v.calendar(led.registration())[0]), LATE),
    }
    for earlier in list(steps)[: list(steps).index(step)]:
        steps[earlier]()
    before = files(led)
    done = getattr(Ledger, where)

    def fail(self, *args):
        """Stop once the bytes are on the disk (a payload) or before they are (an entry)."""
        if where == "put":
            done(self, *args)
        raise stop

    with monkeypatch.context() as m:
        m.setattr(Ledger, where, fail)
        with pytest.raises(stop if isinstance(stop, type) else type(stop)):
            steps[step]()
    left = files(led) - before - {v.rule_file(1)}
    assert all(name.startswith("chain/") for name in left), "gap records may stay, payloads not"
    if step != "register":
        assert v.Verifier(led.root).run().problems == []
    steps[step]()
    assert v.Verifier(led.root).run().problems == []


def test_an_interruption_after_the_entry_keeps_what_the_entry_names(raw, tmp_path, monkeypatch):
    led, at = Ledger(tmp_path / "x"), T0 - 6 * H
    led.register(plan(raw), T0 - 14 * D)
    done = Ledger.append

    def late(self, *args):
        done(self, *args)
        raise KeyboardInterrupt

    with monkeypatch.context() as m:
        m.setattr(Ledger, "append", late)
        with pytest.raises(KeyboardInterrupt):
            led.issue(shot(raw, at), at)
    assert len(led.entries()) == 2
    assert v.Verifier(led.root).run().problems == []


def test_half_an_entry_is_not_left_behind(raw, tmp_path, monkeypatch):
    led = Ledger(tmp_path / "x")
    led.register(plan(raw), T0 - 14 * D)
    usual = Path.open

    class Full:
        def __init__(self, f):
            self.f = f

        def __enter__(self):
            return self

        def __exit__(self, *_):
            self.f.close()

        def read(self):
            return self.f.read()

        def write(self, data):
            self.f.write(data[:10])
            raise OSError("disk full")

    with monkeypatch.context() as m:
        m.setattr(Path, "open", lambda p, *a, **k: Full(usual(p, *a, **k)))
        with pytest.raises(OSError, match="disk full"):
            led.close("x", T0)
    assert len(led.entries()) == 1


def test_prospective_registration_needs_notice_and_its_witnesses(raw, tmp_path):
    led = Ledger(tmp_path / "x")
    with pytest.raises(RefusedError, match="14 days before"):
        led.register(plan(raw, mode="prospective"), T0 - 13 * D)
    with pytest.raises(RefusedError, match="tsa_url"):
        led.register(plan(raw, mode="prospective"), T0 - 15 * D)


@pytest.mark.parametrize(
    ("change", "says"),
    [
        ({"code_commit": "main"}, "full commit hash"),
        ({"tsa_expires": T0 + 200 * D}, "expires before the last score"),
        ({"tsa_expires": None}, "tsa_expires"),
    ],
)
def test_prospective_registration_refuses_what_would_fail_later(raw, tmp_path, change, says):
    with pytest.raises(RefusedError, match=says):
        Ledger(tmp_path / "x").register(live_plan(raw, **change), T0 - 20 * D)


def test_registration_asks_comcat_low_enough_for_every_scale(raw, tmp_path):
    """Ms 3.78 becomes Mw 4.60, so a query from M 3.8 can miss a target of the 4.6 regions."""
    assert v.moment_magnitude(3.78, "ms", "strict") == 4.6
    assert v.lowest_reported(4.6) < 3.78
    p = live_plan(raw)
    high = dataclasses.replace(p.regions[0], snapshot_min_magnitude=3.2)
    with pytest.raises(RefusedError, match="or targets are lost"):
        Ledger(tmp_path / "x").register(dataclasses.replace(p, regions=[high]), T0 - 20 * D)


def test_unfit_scoring_catalogue_is_refused_before_it_is_sealed(raw, live):
    s = v.calendar(live.ledger.registration())[0]
    got = {R: dataclasses.replace(scoring(raw, s)[R], query="from a friend")}
    with pytest.raises(RefusedError, match="not a ComCat query"):
        live.ledger.score(0, got, LATE)


def test_slot_scored_without_a_re_run_is_a_loss(raw, tmp_path):
    led = Ledger(tmp_path / "x")
    led.register(plan(raw), T0 - 14 * D)
    led.issue(shot(raw, T0 - 6 * H), T0 - 6 * H)
    led.score(0, scoring(raw, v.calendar(led.registration())[0]), LATE, check=False)
    unit = v.Verifier(tmp_path / "x").run().cohorts[0].claims[0].units[0]
    assert (unit.counted, unit.why) == (False, "scored without re-running the forecasts")


def test_claim_must_be_covered_and_decidable(raw, tmp_path):
    led = Ledger(tmp_path / "x")
    with pytest.raises(RefusedError, match="does not cover"):
        led.register(plan(raw, claims=[Claim("c", "narrow", "broad", ("nepal",), 20)]), T0)
    with pytest.raises(RefusedError, match="cannot reach"):
        led.register(plan(raw, claims=[Claim("c", "narrow", "broad", (R,), 4)]), T0)


def test_overlapping_regions_are_not_independent_units(raw, tmp_path):
    """One earthquake would win, or lose, two region-months at once."""
    p = plan(raw)
    box = p.regions[0]
    moved = tuple((lon + 0.5, lat) for lon, lat in box.region.polygon)
    twin = dataclasses.replace(
        box, region=box.region.model_copy(update={"id": "twin", "polygon": moved})
    )
    models = {
        k: {**m, "regions": {**m["regions"], "twin": m["regions"][R]}} if "regions" in m else m
        for k, m in p.models.items()
    }
    p = dataclasses.replace(p, regions=[box, twin], models=models)
    for regions in ((R, R), (R, "twin")):
        claim = Claim("c", "narrow", "broad", regions, 12)
        with pytest.raises(RefusedError, match="count twice"):
            Ledger(tmp_path / "x").register(dataclasses.replace(p, claims=[claim]), T0)
    cells = [(0.0, 0.0), (0.1, 0.0)]
    beside = [(x + 0.2, y) for x, y in cells]
    assert v.shared_ground(["a", "b"], {"a": (cells, 0.1), "b": (beside, 0.1)}) == []


def test_restarting_does_not_refresh_the_error_budget(raw, tmp_path):
    led = Ledger(tmp_path / "x")
    first = led.register(plan(raw), T0 - 14 * D)
    led.close("fell behind", T0 + D)
    claim = Claim("again", "narrow", "broad", (R,), 20)
    second = led.register(plan(raw, claims=[claim]), T0 + 2 * D)
    a, b = first.body["claims"][0]["alpha"], second.body["claims"][0]["alpha"]
    assert a == pytest.approx(4 * b)
    rep = v.Verifier(tmp_path / "x").run()
    assert rep.problems == []
    assert 'Stopped by the operator, who says:** "fell behind"' in v.render(rep)
    assert sum(v.cohort_alpha(k, 0.05) for k in range(1, 5000)) < 0.05


# --------------------------------------------------------------- the hours before the window
def test_mainshock_between_snapshot_and_window_is_unseen_and_on_the_record(raw, tmp_path):
    """M7.1 at 2019-07-06T03:19Z. A window opening at 06:00Z from a snapshot at 02:00Z misses it."""
    t0 = datetime.fromisoformat("2019-07-06T06:00:00+00:00")
    led = Ledger(tmp_path / "x")
    led.register(plan(raw, t0=t0, n_slots=1, claims=[]), t0 - 14 * D)
    e = led.issue(shot(raw, t0 - 4 * H), t0 - 4 * H)
    assert (e.body["snapshot_time"], e.body["window_start"]) == (v.iso(t0 - 4 * H), v.iso(t0))
    text = v.read_payload(tmp_path / "x", e.body["inputs"][R])
    seen = snapshot.history([read(text)], region(), t0)
    all_of_it = snapshot.history([read(raw)], region(), t0)
    assert max(q.mw for q in seen.events) < 7 < max(q.mw for q in all_of_it.events)


def test_history_carries_the_read_time_and_checksum_of_each_snapshot(raw, tmp_path):
    led = Ledger(tmp_path / "x")
    led.register(plan(raw), T0 - 14 * D)
    base = led.registration()["regions"][R]["base_catalog"]
    asked = "https://earthquake.usgs.gov/fdsnws/event/1/query?x=1"
    new = dataclasses.replace(shot(raw, T0 - 6 * H)[R], query=asked)
    got = snapshot.history([led._sealed(base), new], region(), T0 - 6 * H)
    seen = {
        (p.retrieved_at, p.sha256, p.source_url, p.notes)
        for p in (e.provenance for e in got.events)
    }
    assert seen == {
        (v.when(base["fetched_at"]), base["sha256"], None, "test"),
        (T0 - 6 * H, v.sha256(new.raw), asked, None),
    }


def test_the_floor_refuses_a_history_that_reaches_the_issue_time(raw):
    hist = snapshot.history([read(raw)], region(), T0 + 5 * D)
    floor = SmoothedPoisson(region(), training_start=T0 - 365 * D, mc=3.0)
    last = hist.max_origin_time()
    with pytest.raises(LeakageError, match="smoothed-poisson"):
        floor.forecast(hist, last, 30 * D)
    assert floor.forecast(hist, last + timedelta(microseconds=1), 30 * D).total_expected() > 0


def test_history_after_the_snapshot_never_reaches_a_model(raw):
    snap = T0 + 5 * D
    got = snapshot.history([read(raw)], region(), snap)
    assert len(got) > 50
    assert got.max_origin_time() < snap


def test_difference_rule_equals_the_window_alone_for_a_poisson_model(raw):
    times = IssueTimes(T0 - 6 * H, T0, T0 + 30 * D)
    hist = snapshot.history([read(raw)], region(), times.snapshot)
    m = SmoothedPoisson(region(), training_start=T0 - 365 * D, mc=3.0)
    whole = PortForecaster(m, "difference")(hist, times)
    fixed = m.forecast(hist, times.snapshot, times.end - times.start)
    assert (whole.issue_time, whole.window_end) == (times.start, times.end)
    np.testing.assert_allclose(whole.counts(), fixed.counts(), rtol=1e-9)


# --------------------------------------------------------------- the score
def grid(rates) -> v.Grid:
    return v.Grid({}, tuple((float(i), 0.0) for i in range(len(rates))), tuple(rates))


def test_allocation_score_ignores_the_total_and_keeps_the_joint_score_separate():
    a, b = grid([(1.0, 0.1), (3.0, 0.3)]), grid([(2.0, 0.2), (2.0, 0.2)])
    ten = grid([tuple(10 * x for x in row) for row in a.rates])
    t = [(1, 0), (1, 1), (0, 0)]
    one, two = v.pair_score(a, b, t), v.pair_score(ten, b, t)
    assert one.allocation == pytest.approx(two.allocation)
    assert one.allocation == pytest.approx(2 * np.log(1.5) + np.log(0.5))
    assert two.joint - one.joint == pytest.approx(3 * np.log(10) - 9 * 4.4)


def test_tempering_keeps_the_total_and_flattens():
    a = grid([(1.0, 0.1), (9.0, 0.9)])
    soft = v.temper(a, 0.5)
    assert soft.total() == pytest.approx(a.total())
    assert soft.rates[1][0] / soft.rates[0][0] == pytest.approx(3.0)
    assert soft.rates[1][1] / soft.rates[1][0] == pytest.approx(0.1)


def test_pooled_gain_is_per_event_with_an_error_between_units():
    units = [v.Unit(i, "r", n, True, "", {"b": m}, None) for i, (n, m) in enumerate(
        [(1, 1.0), (1, 1.0), (8, -0.5)])]  # fmt: skip
    gain, half, k = v.pooled_gain(units, "b")
    assert (gain, k) == (pytest.approx(-0.2), 3)
    assert half == pytest.approx(1.96 * (((1.2**2) * 2 + 2.4**2) * 3 / 2) ** 0.5 / 10)
    assert v.pooled_gain(units[:1], "b") is None


def test_pooled_gain_is_printed_beside_a_verdict(finished):
    page = v.render(v.Verifier(finished).run())
    assert "descriptive, decides nothing: " in page
    assert "nats per event over 5 counted units" in page


def test_win_counts_are_exact():
    assert v.wins_needed(53, 0.025) == 35
    assert v.wins_needed(33, 0.025) == 23
    assert v.binomial_tail(8, 8) == pytest.approx(1 / 256)
    assert v.wins_needed(4, 0.03) == 5  # impossible, and says so


def test_worse_by_construction_is_not_declared_better_when_events_cluster():
    """SYNTHETIC. The reference is exactly right; the rival shades 10 % of the mass by 5 %.

    Every event of a unit lands in one place, the extreme of aftershock clustering. The win count
    alone is fooled, and so is a threshold on the summed log ratio; the per-unit mean is not.
    """
    rng = np.random.default_rng(1)
    up, down = np.log1p(0.05), np.log1p(-0.45)
    n = rng.choice([1, 1, 1, 2, 3, 12, 160], size=(4000, 53))
    s = np.where(rng.random(n.shape) < 0.1, down, up)
    wins = (s > 0).sum(axis=1) >= v.wins_needed(53, 0.025)
    limit = np.log(1 / 0.025)
    assert wins.mean() > 0.9
    assert (wins & ((n * s).sum(axis=1) >= limit)).mean() > 0.2
    assert (wins & (s.sum(axis=1) >= limit)).mean() <= 0.025


# --------------------------------------------------------------- agreement with the library
FILES = {
    "tests/fixtures/forecasting/comcat-california-2018-2019-m3.geojson": None,
    "tests/fixtures/aftershock/comcat-nepal-2005-2015-m3.8.geojson": "nepal-himalaya",
    "tests/fixtures/aftershock/comcat-turkiye-2013-2023-m3.8.geojson": "turkiye-eaf",
}


@pytest.mark.parametrize("name", FILES)
def test_standalone_magnitudes_and_bins_agree_with_the_library(name):
    raw = (REPO / name).read_bytes()
    rid = FILES[name]
    reg = (
        region()
        if rid is None
        else Region.model_validate_json((REPO / f"data/regions/{rid}/region.json").read_bytes())
    )
    spec = {
        "depth_min_km": reg.depth_min_km,
        "depth_max_km": reg.depth_max_km,
        "magnitude_policy": reg.magnitude_policy.value,
        "cell_size_deg": reg.cell_size_deg,
        "magnitude_edges": reg.magnitude_bin_edges(),
        "magnitude_width": reg.magnitude_bin_width,
    }
    far = datetime.fromisoformat("2030-01-01T00:00:00+00:00")
    lib = [e for e in snapshot.history([read(raw)], reg, far).events if e.mw is not None]
    mine = v.parse_comcat(raw, spec)
    assert [(q.id, q.mw) for q in mine] == [(e.source_event_id, e.mw) for e in lib]
    lat = build_lattice(reg)
    cell = lat.cell_indices([q.lon for q in mine], [q.lat for q in mine])
    bins = magnitude_bin_indices(
        [q.mw for q in mine], reg.magnitude_bin_edges(), reg.magnitude_bin_width
    )
    want = [(int(i), int(j)) for i, j in zip(cell, bins, strict=True) if i >= 0 and j >= 0]
    slot = v.Slot(0, datetime.fromisoformat("2000-01-01T00:00:00+00:00"), far)
    got = v.target_bins(mine, lat.origins, spec, slot)
    assert got == want
    assert len(got) > 20


def test_library_and_rule_book_convert_every_scale_alike():
    for policy in MagnitudePolicy:
        for scale in ("mw", "mwr", "mwp", "mb", "mb_lg", "ms", "ms_20", "ml", "md", "mlv", "mh"):
            for m in (2.9, 3.0, 3.5, 6.1, 6.15, 6.2, 6.3, 8.3):
                rec = MagnitudeRecord(value=m, type=normalise_magnitude_type(scale))
                lib = preferred_mw(
                    [SourcedMagnitude("usgs-comcat", rec)], policy=policy, preferred=rec
                )
                assert v.moment_magnitude(m, scale, policy.value) == lib.mw, (scale, m, policy)


def test_exported_grid_is_read_by_pycsep(finished, tmp_path):
    led = Ledger(finished)
    spec = led.registration()["regions"][R]
    ref = led.entries()[1].body["forecasts"][R]["narrow"]
    out = tmp_path / "narrow_2019-07-01_2019-07-31.dat"
    out.write_text(export_csep(finished, ref, spec))
    got = csep.load_gridded_forecast(str(out))
    assert got.event_count == pytest.approx(v.parse_grid(v.read_payload(finished, ref)).total())
    assert got.data.shape == (100, len(spec["magnitude_edges"]))


def test_export_writes_the_notice_beside_the_grid(finished, tmp_path):
    out = tmp_path / "narrow.dat"
    cli.export(finished, 2, R, "narrow", out)
    assert v.NOTICE in (tmp_path / "narrow.dat.NOTICE.txt").read_text(encoding="utf-8")


# --------------------------------------------------------------- the reference model
def test_etas_grids_are_accepted_although_they_hold_zeros(tmp_path):
    led = Ledger(tmp_path / "x")
    p, raw = dryrun.california(REPO, led, 5)
    led.register(p, T0 - 14 * D)
    rid, spec = p.regions[0].region.id, led.registration()
    f = led.forecasters()[rid, "etas"]
    times = IssueTimes(T0 - 6 * H, T0, T0 + 30 * D)
    direct = f(snapshot.history([read(raw)], p.regions[0].region, times.snapshot), times)
    assert (direct.counts() == 0).any(), "if this stops being true the uniform share can go"
    at = times.snapshot
    e = led.issue({rid: snapshot.cut(raw, p.regions[0].base_end, at, fetched_at=at, note="t")}, at)
    g = v.parse_grid(v.read_payload(tmp_path / "x", e.body["forecasts"][rid]["etas"]))
    assert g.total() == pytest.approx(direct.total_expected(), rel=1e-4)
    assert spec["uniform_share"] == 0.001


def test_failed_model_is_recorded_and_does_not_stop_the_others(raw, tmp_path):
    def broken(history, times) -> ForecastGrid:
        msg = "no convergence"
        raise RuntimeError(msg)

    led = Ledger(tmp_path / "x")
    led.register(plan(raw), T0 - 14 * D)
    fs = {**led.forecasters(), (R, "broad"): broken}
    e = led.issue(shot(raw, T0 - 6 * H), T0 - 6 * H, fs)
    got = e.body["forecasts"][R]
    assert got["broad"] == {"failed": "RuntimeError: no convergence"}
    assert "sha256" in got["narrow"]
    led.score(0, scoring(raw, v.calendar(led.registration())[0]), LATE)
    unit = v.Verifier(tmp_path / "x").run().cohorts[0].claims[0].units[0]
    assert not unit.counted


# --------------------------------------------------------------- the evidence file
def test_the_evidence_names_the_rule_and_the_commit(tmp_path, monkeypatch):
    monkeypatch.setattr(dryrun, "committed", lambda _: "c" * 40)
    monkeypatch.setattr(dryrun, "run", lambda *_, case, n_simulations: [case, n_simulations])
    out = tmp_path / "e.json"
    cli.evidence(out, REPO)
    assert json.loads(out.read_text()) == {
        "california": ["california", 100],
        "turkiye": ["turkiye", 100],
        "made_by": {
            "code_commit": "c" * 40,
            "command": "python -m rupture.prospective evidence",
            "verifier_sha256": v.sha256(Path(v.__file__).read_bytes()),
        },
    }


def test_the_committed_evidence_was_made_by_this_rule():
    """After any edit of the rule, replay: ``python -m rupture.prospective evidence``."""
    got = json.loads((REPO / "docs/evidence/ledger_dry_run.json").read_bytes())
    assert got["made_by"]["verifier_sha256"] == v.sha256(Path(v.__file__).read_bytes())
    assert set(got) == {"made_by", *dryrun.CASES}
    for case in dryrun.CASES:
        assert got[case]["problems"] == []
        assert got[case]["claim"]["verdict"].startswith("DRY RUN, not evidence")
        assert got[case]["label"] == "DRY RUN on past data; not a prospective result"


def test_no_evidence_is_written_from_uncommitted_code(tmp_path, monkeypatch):
    out = tmp_path / "e.json"
    said = [" M src/rupture/prospective/verifier.py\n", "c" * 40]
    answer = lambda *_, **__: SimpleNamespace(stdout=said.pop(0))  # noqa: E731
    monkeypatch.setattr(dryrun.subprocess, "run", answer)
    with pytest.raises(typer.Exit):
        cli.evidence(out, REPO)
    with pytest.raises(typer.Exit):  # the code that runs is not the code of that repository
        cli.evidence(out, tmp_path)
    assert not out.exists()


# --------------------------------------------------------------- nothing is switched on
def test_no_job_is_enabled():
    job = REPO / "infra/ledger/ledger.workflow.yml.disabled"
    assert job.exists()
    for path in (REPO / ".github").rglob("*"):
        if path.is_file():
            assert "rupture.prospective" not in path.read_text(encoding="utf-8")


def test_the_adr_names_the_hash_of_the_rule():
    """Checkers compare against the published hash, so an edited rule needs an edited record."""
    adr = (REPO / "docs/adr/0081-prospective-forecast-ledger.md").read_text(encoding="utf-8")
    assert v.sha256(Path(v.__file__).read_bytes()) in adr


def test_example_job_logs_an_entry_only_after_it_was_pushed():
    """An entry that is logged but not published cannot be told from a hidden second version."""
    text = (REPO / "infra/ledger/ledger.workflow.yml.disabled").read_text(encoding="utf-8")
    after_push = text[text.index("Which recent entries are not in the public log") :]
    assert after_push.count("steps.publish.outcome == 'success'") == 2
