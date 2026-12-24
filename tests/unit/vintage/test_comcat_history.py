"""ComCat's stored versions, restored: real responses only, network blocked.

Every case is a real event from ``data/fixtures/comcat_history``. The guards each have a twin
that shows them firing, because a leakage guard nobody has seen fire is not a guard.
"""

from __future__ import annotations

import gzip
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from rupture.adapters._http import FetchError, RawPayload
from rupture.adapters.catalogs import comcat_history as ch
from rupture.adapters.catalogs.refresh import COVERAGE_SAMPLE, HISTORY_SLICES
from rupture.adapters.forecasting.leakage import LeakageError, assert_available_before
from rupture.domain import VintagePolicy
from rupture.pipelines.comcat_coverage import REPORT, measure, missing_and_coded, neic_code
from rupture.ports.observation_source import ObservationSource

FIXTURES = Path(__file__).resolve().parents[3] / "data" / "fixtures"
MAINSHOCK = "ci38457511"  # Ridgecrest M7.1, 2019-07-06T03:19:53Z
RETRACTED = "nc73208541"  # M5.14, published 2019-07-06T03:54:38Z and withdrawn at 04:00:23
STRICT = VintagePolicy.EXCLUDE_UNKNOWN


@pytest.fixture(scope="module")
def california() -> ch.ComCatHistorySource:
    return ch.ComCatHistorySource.from_fixtures(FIXTURES, "california-2018-2019.jsonl.gz")


@pytest.fixture(scope="module")
def nepal() -> ch.ComCatHistorySource:
    return ch.ComCatHistorySource.from_fixtures(FIXTURES, "nepal-2005-2015.jsonl.gz")


def _history(source: ch.ComCatHistorySource, event_id: str) -> ch.EventHistory:
    return next(h for h in source.histories if h.event_id == event_id)


def _magnitude(source: ch.ComCatHistorySource, event_id: str, instant: datetime) -> float | None:
    catalog = source.available_as_of(instant, policy=STRICT)
    return next((e.magnitude.value for e in catalog.events if e.source_event_id == event_id), None)


def test_it_is_an_observation_source(california: ch.ComCatHistorySource) -> None:
    assert isinstance(california, ObservationSource)


def test_mainshock_reads_as_it_did_minutes_after_the_event(
    california: ch.ComCatHistorySource,
) -> None:
    """The magnitude is restored to what was published, not dropped for having been revised."""
    at = datetime(2019, 7, 6, 3, 0, tzinfo=UTC)
    assert _magnitude(california, MAINSHOCK, at + timedelta(minutes=20)) is None
    assert _magnitude(california, MAINSHOCK, at + timedelta(minutes=23)) == pytest.approx(7.08)
    assert _magnitude(california, MAINSHOCK, at + timedelta(minutes=30)) == pytest.approx(6.89)
    assert _magnitude(california, MAINSHOCK, at + timedelta(days=1)) == pytest.approx(7.1)


def test_a_version_is_not_readable_at_the_instant_it_was_published(
    california: ch.ComCatHistorySource,
) -> None:
    first = _history(california, MAINSHOCK).versions[0].update_time
    assert _magnitude(california, MAINSHOCK, first) is None
    assert _magnitude(california, MAINSHOCK, first + timedelta(milliseconds=1)) is not None


def test_a_deleted_event_is_present_until_its_deletion(
    california: ch.ComCatHistorySource,
) -> None:
    history = _history(california, RETRACTED)
    assert history.summary["status"] == "deleted"
    listed = datetime(2019, 7, 6, 3, 58, tzinfo=UTC)
    assert _magnitude(california, RETRACTED, listed) == pytest.approx(5.14)
    later = datetime(2019, 7, 6, 4, 1, tzinfo=UTC)
    assert _magnitude(california, RETRACTED, later) is None
    assert california.standings(later)[RETRACTED] is ch.Standing.DELETED


@pytest.mark.parametrize("day", ["2018-06-01", "2019-07-01", "2019-07-06T12:00", "2019-12-28"])
def test_restored_catalogues_pass_the_vintage_assertion(
    california: ch.ComCatHistorySource, day: str
) -> None:
    instant = datetime.fromisoformat(day).replace(tzinfo=UTC)
    restored = california.available_as_of(instant, policy=STRICT)
    assert len(restored) > 0
    assert_available_before(restored, instant, what="restored", policy=STRICT)


def test_the_assertion_refuses_the_same_catalogue_one_cut_earlier(
    california: ch.ComCatHistorySource,
) -> None:
    instant = datetime(2019, 7, 7, tzinfo=UTC)
    restored = california.available_as_of(instant, policy=STRICT)
    with pytest.raises(LeakageError):
        assert_available_before(
            restored, instant - timedelta(hours=1), what="restored", policy=STRICT
        )


@pytest.mark.parametrize("bundle", [*(s.filename for s in HISTORY_SLICES), COVERAGE_SAMPLE])
def test_preference_rule_reproduces_comcats_current_record(bundle: str) -> None:
    """The rule that picks a past version is ComCat's own: applied to now, it returns now."""
    california = ch.ComCatHistorySource.from_fixtures(FIXTURES, bundle)
    now = max(h.provenance.retrieved_at for h in california.histories)
    current = {e.source_event_id: e for e in california.available_as_of(now, policy=STRICT).events}
    live = [h for h in california.histories if h.summary["status"] != "deleted"]
    wrong = [
        h.event_id
        for h in live
        if h.event_id not in current
        or abs(current[h.event_id].magnitude.value - h.summary["mag"]) > 1e-6
        or abs(current[h.event_id].origin_time.timestamp() * 1000 - h.summary["time"]) > 2
    ]
    assert not current.keys() & {
        h.event_id for h in california.histories if h.summary["status"] == "deleted"
    }
    assert wrong == []


def test_the_indexed_clock_withholds_what_comcat_had_not_indexed() -> None:
    """Versions stamped 18-20 February 2023 were mostly indexed on the 21st."""
    instant = datetime(2023, 2, 20, tzinfo=UTC)
    counts = {}
    for clock in ch.AvailabilityClock:
        source = ch.ComCatHistorySource.from_fixtures(
            FIXTURES, "turkiye-2013-2023.jsonl.gz", clock=clock
        )
        restored = source.available_as_of(instant, policy=STRICT)
        assert_available_before(restored, instant, what="restored", policy=STRICT)
        counts[clock] = len(restored)
    assert counts[ch.AvailabilityClock.INDEXED] < counts[ch.AvailabilityClock.UPDATED]


def test_index_times_from_before_the_reindexing_are_not_used(
    california: ch.ComCatHistorySource,
) -> None:
    first = _history(california, MAINSHOCK).versions[0]
    assert first.index_time is not None
    assert first.index_time > first.update_time + timedelta(days=365)
    assert first.available_time(ch.AvailabilityClock.INDEXED) == first.update_time


def test_history_before_2013_is_labelled_unavailable_not_invented(
    nepal: ch.ComCatHistorySource,
) -> None:
    """ComCat kept no version from 2010 of a 2010 event, and the source says so."""
    instant = datetime(2011, 1, 1, tzinfo=UTC)
    standings = nepal.standings(instant)
    lost = [k for k, s in standings.items() if s is ch.Standing.HISTORY_UNAVAILABLE]
    assert lost
    assert len(nepal.available_as_of(instant, policy=STRICT)) == 0
    permissive = nepal.available_as_of(instant, policy=VintagePolicy.INCLUDE_UNKNOWN)
    assert len(permissive) > 0
    assert all(e.available_time is None for e in permissive.events)
    assert all(e.origin_time < instant for e in permissive.events)


def test_every_restored_event_names_the_version_it_came_from(
    california: ch.ComCatHistorySource,
) -> None:
    restored = california.available_as_of(datetime(2019, 7, 1, tzinfo=UTC), policy=STRICT)
    for event in restored.events:
        assert event.provenance.source_url == ch.history_url(event.source_event_id)
        assert event.provenance.sha256
        assert event.available_time is not None
        assert event.available_time.isoformat() in event.contributing_ids[0]


# ---------------------------------------------------------------------- cutting and fetching
def _payload(record: dict[str, Any], status: int = 200) -> RawPayload:
    """A committed cut, put back in the shape ComCat serves it in."""
    feature = {
        "properties": {**record["summary"], "products": {"origin": record["origins"]}},
        "geometry": {"coordinates": record["coordinates"]},
    }
    return RawPayload(
        url=record["source_url"],
        content=json.dumps(feature).encode(),
        retrieved_at=datetime.fromisoformat(record["retrieved_at"]),
        status_code=status,
    )


def _records() -> list[dict[str, Any]]:
    content = (FIXTURES / ch.FIXTURE_SUBDIR / "nepal-2005-2015.jsonl.gz").read_bytes()
    lines = gzip.decompress(content).decode().splitlines()[:3]
    return [json.loads(line) for line in lines]


def test_cut_keeps_every_origin_version_and_bundle_round_trips() -> None:
    records = _records()
    cuts = [ch.cut_response(r["event_id"], _payload(r)) for r in records]
    assert [c["origins"] for c in cuts] == [r["origins"] for r in records]
    assert ch.write_bundle(records) == ch.write_bundle(reversed(records))
    assert len(ch.read_bundle(ch.write_bundle(records))) == len(records)


def test_fetch_is_cached_and_a_refusal_is_raised(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ch, "MIN_REQUEST_INTERVAL_S", 0.0)
    records = {r["source_url"]: r for r in _records()}
    ids = [r["event_id"] for r in records.values()]
    calls: list[str] = []

    def served(url: str) -> RawPayload:
        calls.append(url)
        return _payload(records[url])

    first = ch.fetch_cuts(ids, cache_dir=tmp_path, fetch=served)
    again = ch.fetch_cuts(ids, cache_dir=tmp_path, fetch=served)
    assert first == again
    assert len(calls) == len(ids)

    def missing(url: str) -> RawPayload:
        return _payload(records[url], status=404)

    with pytest.raises(FetchError, match="404"):
        ch.fetch_cuts(ids, fetch=missing)


def test_repeated_events_are_refused(california: ch.ComCatHistorySource) -> None:
    one = california.histories[0]
    with pytest.raises(ValueError, match="repeat"):
        ch.ComCatHistorySource([one, one])


# ---------------------------------------------------------------------- coverage measurements
def test_a_later_public_code_shows_an_absent_event_was_already_in_the_system(
    nepal: ch.ComCatHistorySource,
) -> None:
    assert neic_code("us6000jllz") == ("us6000", "jllz")
    assert neic_code("ci38457511") is None
    counts = missing_and_coded(nepal, datetime(2015, 5, 12, tzinfo=UTC), 4.4)
    assert 0 < counts["of_those_already_coded"] <= counts["missing"]


def test_the_committed_coverage_report_is_what_the_code_measures() -> None:
    committed = json.loads((FIXTURES.parents[1] / REPORT).read_text(encoding="utf-8"))
    assert json.loads(json.dumps(measure(FIXTURES.parents[1]))) == committed
