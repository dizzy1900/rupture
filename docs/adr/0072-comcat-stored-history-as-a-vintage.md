# ADR-0072 — ComCat's stored product history is a past vintage, from March 2013

- **Status:** accepted
- **Date:** 2026-12-24 (UTC)
- **Resolves, for ComCat only:** the first open question of
  [ADR-0054](0054-latency-aware-observation-sources.md) (which providers expose a per-event
  revision history good enough to reconstruct a past vintage). SCEDC, INGV and GeoNet stay open.
- **Amends:** [ADR-0064](0064-data-vintage-and-the-second-clock.md), which said the skill difference
  could not be computed without archived snapshots
- **Related:** [ADR-0065](0065-block-bootstrap-intervals.md) (the intervals),
  [ADR-0056](0056-preregistration-by-git-ancestry.md) (the replays are registered)

## Context

ADR-0054 allows a past vintage to be built only from a revision history the provider itself
publishes, and did not know whether any provider had one. ComCat does. A single-event query with
`includesuperseded=true` returns every `origin` product it still stores for the event, each with
the producer's `updateTime`, status, magnitude and location. For the Ridgecrest M7.1
(`ci38457511`) that is 18 versions: 7.08 `me` two and a half minutes after the origin, 6.89 `mw`
two and a half minutes later, 7.1 within 23 minutes.

### What the history covers

Measured on 2026-12-24 from 327 events drawn at random from six networks (`ci`, `nc`, `nn`, `ak`,
`uw`, `us`) and eleven years between 2003 and 2026, plus 96 more around the turn of 2013.

| Question | Measured |
|---|---|
| How far back | **February 2013.** All 90 sampled events before February 2013 carry nothing older than 23 May 2014, at least 691 days after the event: a bulk reload. From March 2013 the first stored version of the 237 sampled events is a median 5.4 minutes old |
| Which networks | All six, from the same date |
| Is there really more than one version | 234 of the 237 later events have several; in 174 the first stated magnitude differs from today's |
| Deleted events | Kept, with the `DELETE` time and the versions before it. They must be asked for (`includedeleted`), and a magnitude filter drops those that no longer state one |
| Every version kept? | **No.** Version numbers skip in 30 of 40 `ci` events and 27 of 38 `nc` events with integer numbering, against 1 of 39 for `nn`. Whether the missing ones were ever served is not recorded |
| Which event a record belonged to | **Not kept.** Two solutions merged today may have been two events then |

### Whether `updateTime` is a sound `available_time`

It is the producer's stamp, not the moment ComCat served the product. ComCat's own `indexTime`
would be, but everything older than November 2020 was re-indexed then, so it says nothing about
2019. For the 615 sampled versions sent after February 2021, where both clocks are live, `indexTime`
follows `updateTime` by a median 6 seconds, 9 minutes at the 90th percentile and 18 at the 95th.
**3.3 % arrive more than an hour late**, and the slowest took 44 hours. It never runs early.

So `updateTime` is sound to minutes for nineteen versions in twenty, and in the tail it makes a
value look available before it was. The error favours the as-of arm: a replay built on it
*understates* the cost of vintage.

## Decision

1. **`adapters/catalogs/comcat_history.py` implements `ObservationSource` and restores values.**
   `available_as_of(t)` returns each event as its preferred stored version with `updateTime < t`
   states it. A revised event keeps its old magnitude instead of vanishing.

2. **The preference rule is ComCat's own and is tested against it.** The latest version per
   contributor, then highest `preferredWeight`, then latest `updateTime`. Applied to today it must
   reproduce today's record; it did for 327 of 327 sampled events, and a unit test holds it to
   that on the committed fixture.

3. **`updateTime` is the `available_time`,** with the bias above stated wherever it is used.

4. **An absent event says why.** Not published yet, deleted, no magnitude, or history unavailable.
   The last applies to events before March 2013, for which ComCat kept no version from the time.
   `EXCLUDE_UNKNOWN` leaves them out; `INCLUDE_UNKNOWN` returns today's values with
   `available_time` null. Nothing is interpolated.

5. **The replay is a paired comparison with a null arm** (`pipelines/replay.py`,
   `rupture evaluate replay`). Same model, windows, seed and targets; only the vintage of the
   inputs differs. ETAS rates are simulated, so a third arm re-issues the final arm at another
   seed, and a vintage effect must exceed it. The command refuses an experiment whose
   registration is not committed.

6. **Snapshots are still needed, and are drafted but not enabled** (`rupture catalog snapshot`,
   `infra/jobs/snapshot-catalogs.yaml`). ISC and GCMT serve no history, so for them a day not
   captured is lost. For ComCat a snapshot is the only way to measure the serving delay and the
   missing versions. Enabling it needs a storage choice; `docs/SCHEDULER.md` sets out the options.

## Consequences

- T1's retrospective half is open for ComCat from March 2013. That covers Ridgecrest 2019, Gorkha
  2015 and Kahramanmaraş 2023, and does not cover L'Aquila 2009, Tōhoku 2011 or anything earlier.
- The protocol catalogues for Türkiye and Nepal still cannot be rebuilt. They merge ISC and GCMT.
  Their replays run on ComCat alone and must not be read against the published protocol scores.
- ComCat serves histories one event at a time and refuses more than 500 requests in 5 minutes. A
  region-decade at M ≥ 3 is an hour of paced requests, so the bundles are committed as fixtures.
- A restored catalogue is the best *stored* account of a past state. Skipped versions, unrecorded
  associations and late serving all remain, and each can only be closed by snapshots.

## Alternatives considered

- **Use `indexTime`.** Rejected: it is a re-indexing date for everything before November 2020.
- **Add a fixed delay to `updateTime`.** Rejected: the delay is seconds for most versions and
  hours for a few, so a constant would be wrong for nearly all of them. The bias is stated instead.
- **Treat a late first version as a lost earlier one.** This was the adapter's first rule. The
  data refuted it: after March 2013 every late first version in the three regional bundles is
  analyst-reviewed, which is an event added late, not an automatic solution gone missing.
- **Call the service at replay time.** Rejected: results would depend on the day they were run.
