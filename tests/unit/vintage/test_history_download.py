"""ComCat histories that are fetched, not committed.

The download path is exercised on committed Nepal records served in place of ComCat's answers;
nothing here claims they are California's. What only the real California and sample bundles can
show is checked when they are present and skipped, with the command that fetches them, when not.
"""

from __future__ import annotations

import gzip
import json
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

import pytest
from typer.testing import CliRunner

from rupture.adapters._files import TrackedDestinationError
from rupture.adapters._http import FetchError, RawPayload
from rupture.adapters.catalogs import comcat_history as ch
from rupture.adapters.catalogs import history_download as hd
from rupture.adapters.catalogs import refresh
from rupture.adapters.sources.regions import load_region
from rupture.commands.catalog import app
from rupture.pipelines import comcat_coverage
from rupture.pipelines.snapshot import take_snapshot

ROOT = Path(__file__).resolve().parents[3]
HISTORY = ROOT / "data" / "fixtures" / ch.FIXTURE_SUBDIR
CALIFORNIA = hd.CALIFORNIA.filename


class NepalForComCat:
    """Answers any list query with the first Nepal events, and serves their committed cuts."""

    def __init__(self, n: int, *, stamp: str | None = None) -> None:
        content = (HISTORY / "nepal-2005-2015.jsonl.gz").read_bytes()
        lines = gzip.decompress(content).decode().splitlines()[:n]
        self.records = {r["event_id"]: r for r in map(json.loads, lines)}
        self.stamp = stamp
        self.requests: list[str] = []

    def __call__(self, url: str) -> RawPayload:
        self.requests.append(url)
        query = parse_qs(urlparse(url).query)
        if "eventid" not in query:
            listed = [{"id": i, "properties": r["summary"]} for i, r in self.records.items()]
            return self._payload(url, {"features": listed}, "2026-12-24T00:00:00+00:00")
        record = self.records[query["eventid"][0]]
        feature = {
            "properties": {**record["summary"], "products": {"origin": record["origins"]}},
            "geometry": {"coordinates": record["coordinates"]},
        }
        return self._payload(url, feature, self.stamp or record["retrieved_at"])

    @staticmethod
    def _payload(url: str, body: dict[str, Any], at: str) -> RawPayload:
        return RawPayload(url, json.dumps(body).encode(), datetime.fromisoformat(at), 200)


@pytest.fixture
def checkout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A root that holds the tracked manifest and nothing else."""
    monkeypatch.setattr(ch, "MIN_REQUEST_INTERVAL_S", 0.0)
    (tmp_path / hd.MANIFEST).parent.mkdir(parents=True)
    shutil.copy(ROOT / hd.MANIFEST, tmp_path / hd.MANIFEST)
    return tmp_path


def test_a_download_says_what_it_is_first_and_that_it_is_not_the_recorded_cut(
    checkout: Path,
) -> None:
    said: list[str] = []
    asked_before: list[int] = []
    comcat = NepalForComCat(4)

    def say(line: str) -> None:
        said.append(line)
        asked_before.append(len(comcat.requests))

    found = hd.download(checkout, CALIFORNIA, fetch=comcat, say=say)

    assert asked_before[0] == 0
    for told in ("earthquake.usgs.gov", "about 466 MB", "4009 requests", "does not separately"):
        assert told in said[0]
    assert not found.same_content
    recorded = hd.recorded_cut(checkout, CALIFORNIA)
    for shown in ("NOT the recorded cut", "4009 events", "4 events"):
        assert shown in said[-1]
    for digest in (recorded["sha256"], found.found["sha256"], recorded["content_sha256"]):
        assert digest in said[-1]
    with pytest.raises(hd.NotTheRecordedCutError, match="different set of events"):
        hd.require_recorded_cut(checkout, CALIFORNIA)

    assert (checkout / hd.MANIFEST).read_bytes() == (ROOT / hd.MANIFEST).read_bytes()
    written = {p.relative_to(checkout).parts[:3] for p in checkout.rglob("*") if p.is_file()}
    assert written == {hd.DIRECTORY.parts}
    assert len(hd.open_history(checkout, CALIFORNIA).histories) == 4

    asked = len(comcat.requests)
    hd.download(checkout, CALIFORNIA, fetch=comcat, say=say)
    assert len(comcat.requests) == asked


def test_a_failed_download_leaves_no_bundle_and_resumes(checkout: Path) -> None:
    comcat = NepalForComCat(4)
    broken = list(comcat.records)[-1]

    def flaky(url: str) -> RawPayload:
        if broken in url:
            raise FetchError(url)
        return comcat(url)

    with pytest.raises(FetchError):
        hd.download(checkout, CALIFORNIA, fetch=flaky, say=lambda _line: None)
    with pytest.raises(hd.HistoryNotDownloadedError, match="download-history california-2018-2019"):
        hd.open_history(checkout, CALIFORNIA)

    comcat.requests.clear()
    hd.download(checkout, CALIFORNIA, fetch=comcat, say=lambda _line: None)
    assert sum("eventid" in url for url in comcat.requests) == 1


def test_the_same_records_fetched_at_another_time_are_recognised(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The file digest moves with the fetch time; the content digest moves with the records."""
    monkeypatch.setattr(ch, "MIN_REQUEST_INTERVAL_S", 0.0)
    ids = list(NepalForComCat(4).records)
    cuts = [
        ch.write_bundle(ch.fetch_cuts(ids, fetch=NepalForComCat(4, stamp=at)))
        for at in ("2026-12-24T00:00:00+00:00", "2027-01-01T00:00:00+00:00")
    ]
    first, second = map(hd.describe, cuts)
    assert first["sha256"] != second["sha256"]
    later = hd.Comparison("nepal", first, second)
    assert later.same_content
    assert "fetched at another time" in later.render()
    assert "byte for byte" in hd.Comparison("nepal", first, first).render()

    records = [json.loads(line) for line in gzip.decompress(cuts[0]).decode().splitlines()]
    longest = max(records, key=lambda r: len(r["origins"]))
    longest["origins"].pop()
    fewer = hd.Comparison("nepal", first, hd.describe(ch.write_bundle(records)))
    assert not fewer.same_content
    assert "the same events, but ComCat has changed" in fewer.render()


# ------------------------------------------------------------------ nothing reaches a tracked file
def test_git_ignores_every_download() -> None:
    names = [n for f in hd.DOWNLOADED for n in (f, f"{f.split('.')[0]}/x.json")]
    paths = [(hd.DIRECTORY / n).as_posix() for n in names]
    done = subprocess.run(
        ["git", "-C", str(ROOT), "check-ignore", *paths], capture_output=True, text=True, check=True
    )
    assert done.stdout.split() == paths


def test_the_committed_bundles_hold_no_contributed_solution() -> None:
    names = {p.name for p in HISTORY.glob("*.gz")}
    assert names == {s.filename for s in refresh.HISTORY_SLICES}
    assert names.isdisjoint(hd.DOWNLOADED)
    for name in names:
        for history in ch.read_bundle((HISTORY / name).read_bytes()):
            assert history.contributing_networks() == set(), history.event_id
            restated = history.restated_catalogues()
            label = history.provenance.licence or ""
            assert (label == "public-domain (USGS)") == (not restated), history.event_id
            assert all(name in label for name in restated), history.event_id


def test_a_restated_solution_carries_the_terms_of_the_catalogue_it_restates() -> None:
    """USGS issued these products, but the values are ISC-GEM's, GCMT's and others'."""
    restated: dict[str, set[str]] = {}
    labels: dict[str, str | None] = {}
    for name in ("nepal-2005-2015.jsonl.gz", "turkiye-2013-2023.jsonl.gz"):
        histories = ch.read_bundle((HISTORY / name).read_bytes())
        restated[name] = set().union(*(h.restated_catalogues() for h in histories))
        labels |= {h.event_id: h.provenance.licence for h in histories}
    assert restated["nepal-2005-2015.jsonl.gz"] == {
        "iscgem",
        "gcmt",
        "hrv",
        "dmn",
        "duputel",
        "ndi",
    }
    assert restated["turkiye-2013-2023.jsonl.gz"] == {"iscgem", "gcmt", "isk"}
    assert "iscgem [CC-BY-SA-3.0" in (labels["iscgem607260025"] or "")
    whole = json.loads((HISTORY / "provenance.json").read_text(encoding="utf-8"))["licence"]
    assert whole == ch.licence_for(["us"], set().union(*restated.values()))


@pytest.mark.parametrize("ignored", [False, True])
def test_a_repository_that_would_track_the_records_is_refused(
    checkout: Path, *, ignored: bool
) -> None:
    subprocess.run(["git", "init", "--quiet", str(checkout)], check=True)
    if ignored:
        shutil.copy(ROOT / ".gitignore", checkout / ".gitignore")
    comcat = NepalForComCat(2)
    store = checkout / "data" / "vintages"
    region = load_region(ROOT / "data" / "regions", "california")
    at = datetime(2026, 12, 24, tzinfo=UTC)
    if ignored:
        hd.download(checkout, CALIFORNIA, fetch=comcat, say=lambda _line: None)
        take_snapshot(region, store, at, fetch=comcat)
        shown = subprocess.run(
            ["git", "-C", str(checkout), "status", "--porcelain", "--untracked-files=all"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.split()
        assert [p for p in shown if p.endswith((".gz", ".json"))] == [
            hd.MANIFEST.as_posix(),
            "data/vintages/manifests/california/20261224T000000Z.json",
        ]
        return
    with pytest.raises(TrackedDestinationError, match="not ignored by git"):
        hd.download(checkout, CALIFORNIA, fetch=comcat, say=lambda _line: None)
    with pytest.raises(TrackedDestinationError, match="not ignored by git"):
        take_snapshot(region, store, at, fetch=comcat)
    assert comcat.requests == []
    for command in (
        ["download-history", "california-2018-2019", "--root", str(checkout)],
        ["snapshot", "--region", "california", "--store", str(store)],
    ):
        result = CliRunner().invoke(app, command)
        assert result.exit_code == 1
        assert "refused" in result.output
    assert not store.exists()


def test_a_refresh_refuses_to_commit_a_contributed_solution(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Shown on a real two-producer event, with its second producer taken off the list."""
    monkeypatch.setattr(ch, "MIN_REQUEST_INTERVAL_S", 0.0)
    comcat = NepalForComCat(655)
    comcat.records = {"us200029bt": comcat.records["us200029bt"]}
    refresh.refresh_comcat_history(tmp_path / "allowed", fetch=comcat)

    monkeypatch.setattr(ch, "US_GOVERNMENT_SOURCES", frozenset({"us", "atlas"}))
    label = ch.licence_for(["us", "pt"])
    assert "contributed by pt, which that statement does not separately address" in label
    with pytest.raises(FetchError, match="contributed by pt"):
        refresh.refresh_comcat_history(tmp_path / "refused", fetch=comcat)
    assert not (tmp_path / "refused").exists()


def test_the_command_knows_two_datasets() -> None:
    result = CliRunner().invoke(app, ["download-history", "nepal-2005-2015"])
    assert result.exit_code == 1
    assert "california-2018-2019, coverage-sample" in result.output


def test_the_coverage_report_names_the_command_when_a_bundle_is_missing(
    checkout: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(comcat_coverage, "REPO_ROOT", checkout)
    with pytest.raises(SystemExit, match="download-history california-2018-2019"):
        comcat_coverage.main()
    assert not (checkout / comcat_coverage.REPORT).exists()


def test_a_revised_download_never_replaces_the_committed_report(
    checkout: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for filename in hd.DOWNLOADED:
        hd.download(checkout, filename, fetch=NepalForComCat(4), say=lambda _line: None)
    monkeypatch.setattr(comcat_coverage, "REPO_ROOT", checkout)
    monkeypatch.setattr(comcat_coverage, "measure", lambda _root: {})
    comcat_coverage.main()
    assert not (checkout / comcat_coverage.REPORT).exists()
    assert (checkout / hd.DIRECTORY / comcat_coverage.REPORT.name).exists()


# ------------------------------------------------------------------ only the real bundles show this
def _need(filename: str) -> None:
    if not hd.bundle_path(ROOT, filename).exists():
        pytest.skip(
            f"{filename} is not in the repository; fetch it with: {hd.command_for(filename)}"
        )
    if not (found := hd.compare(ROOT, filename)).same_content:
        pytest.skip(f"ComCat has revised records since the recorded cut. {found.render()}")


@pytest.mark.parametrize("filename", hd.DOWNLOADED)
def test_preference_rule_reproduces_comcats_current_record_across_networks(filename: str) -> None:
    """Several networks compete for an event here; the committed bundles are nearly all NEIC."""
    _need(filename)
    counts = comcat_coverage.reproduces_current(hd.open_history(ROOT, filename))
    assert counts["n_live"] > 0
    assert counts["n_mismatched"] == 0


def test_the_whole_coverage_report_is_what_the_code_measures() -> None:
    for filename in hd.DOWNLOADED:
        _need(filename)
    committed = json.loads((ROOT / comcat_coverage.REPORT).read_text(encoding="utf-8"))
    assert json.loads(json.dumps(comcat_coverage.measure(ROOT))) == committed
