"""What ComCat's stored history covers, measured from real responses (ADR-0072).

Every number the ADR states about the history comes from here. The Türkiye and Nepal bundles are
committed. The California bundle and the random sample are not, because regional networks
contributed most of what they hold, so recomputing the whole report starts with two downloads
(about 520 MB, an hour):

    uv run rupture catalog download-history california-2018-2019
    uv run rupture catalog download-history coverage-sample
    uv run python -m rupture.pipelines.comcat_coverage

ComCat revises its records. A report measured on a download that is not the recorded cut is
written beside the download and never over the committed one.

Descriptive only. No forecast is issued and nothing is scored.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterable, Sequence
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from rupture.adapters.catalogs.comcat_history import (
    HISTORY_START,
    INDEX_TIME_LIVE_FROM,
    ComCatHistorySource,
    EventHistory,
    Standing,
)
from rupture.adapters.catalogs.history_download import (
    COVERAGE_SAMPLE,
    DIRECTORY,
    DOWNLOADED,
    HistoryNotDownloadedError,
    compare,
    open_history,
)
from rupture.domain import VintagePolicy

REPO_ROOT = Path(__file__).resolve().parents[3]
REPORT = Path("reports") / "replay" / "comcat-coverage.json"


def _quantiles(values: Sequence[float]) -> dict[str, float | int]:
    ordered = sorted(values)
    if not ordered:
        return {"n": 0}

    def at(q: float) -> float:
        return round(ordered[round(q * (len(ordered) - 1))], 2)

    return {"n": len(ordered), "p50": at(0.5), "p90": at(0.9), "p95": at(0.95), "max": at(1.0)}


def _share(flags: Iterable[bool]) -> float | None:
    values = list(flags)
    return round(sum(values) / len(values), 4) if values else None


def first_version_lag_hours(history: EventHistory) -> float | None:
    """Origin time to the oldest stored version, in hours."""
    origin = history.first_origin_time()
    if origin is None or not history.versions:
        return None
    return (history.versions[0].update_time - origin).total_seconds() / 3600.0


def index_lag(
    histories: Iterable[EventHistory], start: datetime, end: datetime | None = None
) -> dict[str, Any]:
    """``indexTime - updateTime`` for versions stamped in ``[start, end)``, in minutes."""
    lags = [
        (v.index_time - v.update_time).total_seconds() / 60.0
        for h in histories
        for v in h.versions
        if v.index_time is not None
        and start <= v.update_time
        and (end is None or v.update_time < end)
    ]
    return {
        **_quantiles(lags),
        "n_over_one_hour": sum(m > 60.0 for m in lags),
        "share_over_one_hour": _share(m > 60.0 for m in lags),
        "share_negative": _share(m < 0.0 for m in lags),
    }


def reproduces_current(source: ComCatHistorySource) -> dict[str, int]:
    """Apply the preference rule to now and count events that differ from ComCat's own summary."""
    now = max(h.provenance.retrieved_at for h in source.histories)
    current = {
        e.source_event_id: e
        for e in source.available_as_of(now, policy=VintagePolicy.EXCLUDE_UNKNOWN).events
    }
    live = [
        h
        for h in source.histories
        if h.summary["status"] != "deleted" and h.summary.get("mag") is not None
    ]

    def differs(h: EventHistory) -> bool:
        e = current.get(h.event_id)
        return (
            e is None
            or abs(e.magnitude.value - h.summary["mag"]) > 1e-6
            or abs(e.origin_time.timestamp() * 1000.0 - h.summary["time"]) > 2.0
        )

    return {"n_live": len(live), "n_mismatched": sum(differs(h) for h in live)}


def version_gaps(histories: Iterable[EventHistory]) -> dict[str, dict[str, int]]:
    """Per network: events whose own origins carry whole version numbers, and how many skip one."""
    out: dict[str, dict[str, int]] = {}
    for h in histories:
        net = str(h.summary["net"])
        stated = [v.properties.get("version", "") for v in h.versions if v.source == net]
        if not stated or not all(s.isdigit() for s in stated):
            continue
        numbers = {int(s) for s in stated}
        row = out.setdefault(net, {"events": 0, "with_a_gap": 0})
        row["events"] += 1
        row["with_a_gap"] += len(numbers) < max(numbers) - min(numbers) + 1
    return dict(sorted(out.items()))


def _describe(source: ComCatHistorySource) -> dict[str, Any]:
    """The measurements that make sense for any set of histories."""
    old: list[EventHistory] = []
    new: list[EventHistory] = []
    for h in source.histories:
        origin = h.first_origin_time()
        if origin is not None and h.versions:
            (old if origin < HISTORY_START else new).append(h)
    lags = [lag for h in new if (lag := first_version_lag_hours(h)) is not None]
    old_lags = [lag for h in old if (lag := first_version_lag_hours(h)) is not None]
    deleted = [h for h in source.histories if h.summary["status"] == "deleted"]

    def first_magnitude(h: EventHistory) -> float | None:
        return next(
            (float(v.properties["magnitude"]) for v in h.versions if "magnitude" in v.properties),
            None,
        )

    comparable = [
        (first, h.summary["mag"])
        for h in new
        if (first := first_magnitude(h)) is not None and h.summary.get("mag") is not None
    ]
    return {
        "n_events": len(source.histories),
        "n_versions": sum(len(h.versions) for h in source.histories),
        "n_deleted": len(deleted),
        "n_deleted_with_an_earlier_solution": sum(
            any(not v.deleted and "magnitude" in v.properties for v in h.versions) for h in deleted
        ),
        "preference_rule": reproduces_current(source),
        "before_history_start": {
            "n_events": len(old),
            "smallest_first_version_lag_days": round(min(old_lags) / 24.0, 1) if old_lags else None,
            "earliest_stored_update": (
                min(h.versions[0].update_time for h in old).isoformat() if old else None
            ),
        },
        "from_history_start": {
            "n_events": len(new),
            "first_version_lag_hours": _quantiles(lags),
            "share_first_version_within_one_hour": _share(x < 1.0 for x in lags),
            "share_first_version_after_one_day": _share(x > 24.0 for x in lags),
            "n_with_more_than_one_version": sum(len(h.versions) > 1 for h in new),
            "n_first_magnitude_differs_from_today": sum(
                abs(first - now) > 1e-6 for first, now in comparable
            ),
        },
        "index_lag_minutes": index_lag(source.histories, INDEX_TIME_LIVE_FROM),
        "version_number_gaps": version_gaps(source.histories),
    }


# ------------------------------------------------------ was a missing event already in the system?
def neic_code(event_id: str) -> tuple[str, str] | None:
    """``us6000jllz`` -> ``("us6000", "jllz")``. NEIC hands these out in rising order per prefix."""
    if not event_id.startswith("us") or len(event_id) != 10:
        return None
    return event_id[:6], event_id[6:]


def missing_and_coded(source: ComCatHistorySource, issue: datetime, mc: float) -> dict[str, int]:
    """Events absent at ``issue`` that today's catalogue puts before it, at stated magnitude >= mc.

    One "already had a code" if another event with a later code from the same series was public by
    then. That is a lower bound, because only this bundle's events are looked at. A code shows the
    event was in NEIC's system, not that ComCat was serving it; so for these events "not published
    yet" is unproven, and an unkept early version would inflate the replay's delta.
    """
    public: dict[str, str] = {}
    missing: list[str] = []
    for h in source.histories:
        code = neic_code(h.event_id)
        if h.versions and h.versions[0].update_time < issue and code is not None:
            public[code[0]] = max(public.get(code[0], ""), code[1])
        s = h.summary
        if s["status"] == "deleted" or s.get("mag") is None or s["mag"] < mc:
            continue
        if s["time"] / 1000.0 >= issue.timestamp():
            continue
        if h.preferred_before(issue)[0] is Standing.NOT_YET_PUBLISHED:
            missing.append(h.event_id)
    codes = [neic_code(i) for i in missing]
    return {
        "missing": len(missing),
        "missing_with_a_neic_code": sum(c is not None for c in codes),
        "of_those_already_coded": sum(
            c is not None and c[1] <= public.get(c[0], "") for c in codes
        ),
    }


def late_against_prompt(histories: Iterable[EventHistory], late_days: int = 30) -> dict[str, Any]:
    """Do events whose first version came late look like additions, or like lost early versions?

    An event added by an analyst starts out reviewed and takes its id from another block than the
    automatic system uses. If late events look like the prompt ones, nothing here can tell.
    """
    groups: dict[str, list[EventHistory]] = {"late": [], "prompt": []}
    for h in histories:
        lag = first_version_lag_hours(h)
        if lag is not None and h.summary["status"] != "deleted":
            groups["late" if lag > 24.0 * late_days else "prompt"].append(h)
    return {
        name: {
            "n": len(found),
            "first_version_status": dict(
                Counter(h.versions[0].properties.get("review-status", "unstated") for h in found)
            ),
            "id_block": dict(Counter(h.event_id[:4] for h in found).most_common(4)),
        }
        for name, found in groups.items()
    }


def measure_replay_bundle(root: Path, experiment: str) -> dict[str, Any]:
    """The measurements on one replay's history bundle, and on the month it covers."""
    from rupture.commands.replay import EXPERIMENTS, SEQUENCES, plan_for  # noqa: PLC0415

    sequence = SEQUENCES[EXPERIMENTS[experiment]]
    source = open_history(root, sequence.bundle)
    issues = plan_for(sequence).issues()
    end = issues[-1] + timedelta(days=1)
    in_sequence = [
        h
        for h in source.histories
        if (t := h.first_origin_time()) is not None
        and issues[0] <= t < end
        and (h.summary.get("mag") or 0.0) >= sequence.mc
    ]
    lags = [x for h in in_sequence if (x := first_version_lag_hours(h)) is not None]
    return {
        **_describe(source),
        "replayed_month": {
            "experiment": experiment,
            "from": issues[0].isoformat(),
            "to": end.isoformat(),
            "first_version_lag_hours": _quantiles(lags),
            "first_version_over_30_days_late": late_against_prompt(in_sequence),
            "index_lag_minutes": (
                index_lag(source.histories, issues[0], end)
                if issues[0] >= INDEX_TIME_LIVE_FROM
                else None
            ),
            "missing_at_issue": {
                issue.date().isoformat(): missing_and_coded(source, issue, sequence.mc)
                for issue in issues
            },
        },
    }


def measure(root: Path) -> dict[str, Any]:
    """Everything ADR-0072 quotes. Needs both downloads."""
    from rupture.commands.replay import EXPERIMENTS, SEQUENCES  # noqa: PLC0415

    return {
        "sample": _describe(open_history(root, COVERAGE_SAMPLE)),
        "bundles": {
            SEQUENCES[name].bundle: measure_replay_bundle(root, experiment)
            for experiment, name in EXPERIMENTS.items()
        },
    }


def main() -> None:
    """Write the report."""
    try:
        comparisons = [compare(REPO_ROOT, name) for name in DOWNLOADED]
    except HistoryNotDownloadedError as exc:
        raise SystemExit(str(exc)) from exc
    for comparison in comparisons:
        print(comparison.render())  # noqa: T201
    recorded = all(c.same_content for c in comparisons)
    path = REPO_ROOT / (REPORT if recorded else DIRECTORY / REPORT.name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(measure(REPO_ROOT), indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(f"wrote {path}")  # noqa: T201


if __name__ == "__main__":
    main()
