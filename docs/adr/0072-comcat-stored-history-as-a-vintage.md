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

Measured on 2026-12-24 from real responses: a random sample of 421 events (six networks, eleven
years from 2003 to 2026, plus the months either side of the turn of 2013), and every event in the
three regional bundles. `python -m rupture.pipelines.comcat_coverage` computes every number here;
the result is `reports/replay/comcat-coverage.json`.

**Only the Türkiye and Nepal bundles are committed.** Regional networks contributed most of the
California bundle and the sample, and no grant to redistribute their solutions was found (decision 7).
An offline test recomputes the Türkiye and Nepal figures. The California and sample figures can be
recomputed only after a download, and only if ComCat still returns the records it returned then.

| Question | Measured |
|---|---|
| How far back | **February 2013.** No version in any bundle is stamped before 6 February 2013. From March 2013 the first stored version of the 247 sampled events is a median 5 minutes old, and 77 % are under an hour |
| Which networks | `ci`, `nc`, `nn`, `ak`, `uw` and `us`, from the same date |
| Is there really more than one version | 238 of those 247 events have several; in 183 the first stated magnitude differs from today's |
| Deleted events | Kept, with the `DELETE` time. 102 of the 108 in the regional bundles still carry a solution from before it. They must be asked for (`includedeleted`), and a magnitude filter drops those that no longer state one |
| Every version kept? | **No.** Whole version numbers skip in 30 of 71 sampled `ci` events, 40 of 95 `nc`, 10 of 38 `uw`, 3 of 48 `nn` and 0 of 17 `ak`. **In the California bundle it is most of them:** 2,628 of 3,524 `ci` events (75 %) and 377 of 405 `nc` (93 %). `us` origins carry no version number, so for them the question cannot be asked |
| Which event a record belonged to | **Not kept.** Two solutions merged today may have been two events then |

A six-network median says little about a sequence. In the month each replay covers, among events at
or above its magnitude floor, the first stored version is a median 2 minutes old for California, 55
for Nepal and 48 for Türkiye, but a tenth of them come later than 234, 35 and 22 days.

### Whether `updateTime` is a sound `available_time`

It is the producer's stamp, not the moment ComCat served the product. ComCat's `indexTime` is closer
to that, but everything older than November 2020 was re-indexed then, so it says nothing about 2015
or 2019. Where both clocks are live, from February 2021, `indexTime` is never earlier:

| Versions stamped since February 2021 | n | Median | 95th percentile | Over an hour late | Slowest |
|---|---|---|---|---|---|
| Random sample | 629 | 6 s | 12 min | 1.4 % | 6.8 days |
| California bundle | 1,992 | 3 s | 1.7 h | 5.5 % | 3.2 days |
| Nepal bundle | 84 | 2 s | 8 s | 0 % | 28 min |
| Türkiye bundle | 2,055 | 10 s | 11 h | **23.5 %** | 14 days |
| Türkiye, the replayed month | 561 | 9 s | 51 h | **18.0 %** | 3.8 days |

So `updateTime` is sound to minutes in most places and **not in the largest sequence replayed**.
Versions stamped from 17 to 21 February 2023 were nearly all indexed on the 21st. That looks like an
outage in serving, but a re-index of those days would leave the same trace, and nothing stored
tells the two apart.

### Which way the errors push

A replay's delta is final minus as-of skill. The errors do not all lean one way, so **no net
direction is claimed**.

- *Stamps that run early* put values into the as-of arm before anyone could read them. That shrinks
  the delta.
- *Versions ComCat dropped* make an event enter the as-of arm later than it really appeared. That
  inflates it.

How much of the second is possible differs by region.

**California: little sign that first versions of the late events were lost.** Intermediate versions
often are missing there (table above), so its as-of arm can carry a value that had already been
replaced. 265 of the 968 events at M ≥ 3 in the replayed month have a first
version more than 30 days late. All 265 were reviewed from the start and 263 have ids in the `ci37`
block. Of the prompt events, 606 of 703 began as automatic solutions and 621 are in `ci38`. The late
ones are what they look like: events analysts added over the following months. The real-time
catalogue lacked about 360 of them for most of the month.

**Nepal and Türkiye: not established.** There every prompt first version is also reviewed, so status
says nothing. Event codes say something. NEIC hands them out in rising order, so a missing event
with a lower code than one already public was in NEIC's system by then, whether or not ComCat showed
it. In Nepal that holds for almost none of the 30 or so missing events up to 5 May 2015, and nearly
all of them from 6 to 12 May. In Türkiye it holds for 9 to 20 of about 100 up to 14 February 2023 and
over four fifths from the 15th. A delta is therefore best supported in the first week or so after
the mainshock. For later windows dropped versions may inflate it by an unknown amount, and in
Türkiye late serving may also shrink it.

## Decision

1. **`adapters/catalogs/comcat_history.py` implements `ObservationSource` and restores values.**
   `available_as_of(t)` returns each event as the version ComCat would have
   preferred among those with `updateTime < t`. A revised event keeps its old magnitude instead of vanishing.

2. **The preference rule is ComCat's own and is tested against it.** The latest version per
   contributor, then highest `preferredWeight`, then latest `updateTime`. Applied to today it must
   reproduce today's record. It did for all 5,733 live events in the four bundles. A unit test holds
   it to that on the two committed ones (1,407 events), and on the other two when they are downloaded.

3. **`updateTime` is the primary `available_time`.** `AvailabilityClock.INDEXED` uses the later of
   `updateTime` and `indexTime` for versions stamped from February 2021. A replay that covers such
   versions reports both.

4. **An absent event says why.** Not published yet, deleted, no magnitude, or history unavailable.
   The last applies to events before March 2013, for which ComCat kept no version from the time.
   `EXCLUDE_UNKNOWN` leaves them out; `INCLUDE_UNKNOWN` returns today's values with
   `available_time` null. Nothing is interpolated. "Not published yet" is an inference for events
   since March 2013, with the limits above.

5. **The replay is a paired comparison with four possible outcomes** (`pipelines/replay.py`; each
   sequence and its plan in `pipelines/replay_experiments.py`; `rupture evaluate replay`). Same
   model, windows, seeds and targets; only the vintage of the inputs differs. Outcomes are read off
   the family-wise (Bonferroni) intervals at every registered block length. *Effect shown* needs
   every interval to exclude zero. *Practically null* needs every interval to lie wholly within
   ±0.10 nats/event. Where both hold, the outcome is *effect shown, smaller than the margin*, which
   counts towards abandoning T1 as a practical null does. Everything else is *inconclusive* and is
   evidence for neither. Only windows issued after the first mainshock are pooled, because before it
   both arms have nearly the same inputs.

   The command refuses a registration that does not pass the `validate-prereg` check, or whose
   region, horizon, minimum magnitude or `as_of` (the first issue time) is not the one it runs. It
   refuses uncommitted code or inputs, never overwrites a report, and records its whole plan and the
   hashes of the registration and of every input file. The fit cutoff, the number of windows, Mc,
   the auxiliary years, the simulation count and the seeds have no field of their own in a
   registration. They are stated in its prose and **not checked by the command**: a reader compares
   them with the plan in the report. A replacement should get fields for them, as `alarm_run` gives
   the alarm arm, once expected rates no longer come from simulation and it is known what is left
   to state.

6. **Snapshots are still needed, and are drafted but not enabled** (`rupture catalog snapshot`,
   `infra/jobs/snapshot-catalogs.yaml`). ISC and GCMT serve no history, so for them a day not
   captured is lost. For ComCat a snapshot is the only way to measure the serving delay and the
   missing versions. Enabling it needs a storage choice; `docs/SCHEDULER.md` sets out the options.

7. **Histories that hold regional networks' solutions are downloaded, not committed.** ComCat serves
   them, but the USGS public-domain statement covers USGS-authored data and does not separately
   address contributed solutions. `rupture catalog download-history <dataset>` writes them under
   `data/raw/comcat_history/`, which git ignores. `manifest.json` there is tracked and records each
   original cut's query, counts and digests. The command compares a download with them and says when
   they differ, and a replay refuses a download that is not the recorded cut. The re-cut command for
   the committed bundles refuses to write a contributed solution. `download-history` and `snapshot`
   both refuse a destination that a git repository would track.

8. **A restated solution is labelled as one.** Some `us` products in the committed bundles reissue
   another catalogue's solution: ISC-GEM, GCMT, HRV, KOERI (`isk`), Nepal's DMN, Duputel and NDI.
   USGS issued them, but its public-domain statement does not separately address the values. Each
   such record's licence label names the catalogue, with its terms where rupture has them on record
   (ISC-GEM: CC BY-SA 3.0; GCMT: free for research with citation). Whether they stay committed is
   the owner's decision and is open.

## Consequences

- **The first two replays are inconclusive** (`RELEASE_STATUS.md` § Past vintages from ComCat). They
  used an earlier rule with a single null re-issue and no margin, and Türkiye's simulated rates did
  not converge. Their four siblings were withdrawn unscored. Replacements wait for expected rates
  computed without simulation.
- **What a delta means is narrow.** Plain ETAS reads an unpublished event as one that did not happen,
  so the delta mixes missing events with revised values, and the harness reports the split. Mc is a
  constant shared by both arms, and for Nepal (4.4) and Türkiye (4.3) it was fitted on data up to
  August 2026. An operator who raised Mc or corrected for missing events would lose less.
- T1's retrospective half is open for ComCat from March 2013. That covers Ridgecrest 2019, Gorkha
  2015 and Kahramanmaraş 2023, and does not cover L'Aquila 2009, Tōhoku 2011 or anything earlier.
- The protocol catalogues for Türkiye and Nepal still cannot be rebuilt. They merge ISC and GCMT.
  Their replays run on ComCat alone and must not be read against the published protocol scores.
- ComCat serves histories one event at a time and refuses more than 500 requests in 5 minutes. A
  region-decade at M ≥ 3 is an hour of paced requests, so the Türkiye and Nepal bundles are committed
  as fixtures.
- **The California figures and the sample's rest on files the repository does not hold.** If ComCat
  revises any of those records, nobody without the original files can recompute them exactly.
  The recorded digests then show that the records changed, but not which ones.
- The California bundle takes events now at M ≥ 2.5, for a replay at M ≥ 3. None of 200 sampled
  events now at M 2.0 to 2.49 ever read 3 or more, so at most about 1.5 % of the 6,185 such events
  could be missing (95 % bound). That check was made once and its sample is not committed.
- A restored catalogue is the best *stored* account of a past state. Skipped versions, unrecorded
  associations and late serving all remain, and each can only be closed by snapshots.

## Alternatives considered

- **Use `indexTime`.** Rejected: it is a re-indexing date for everything before November 2020.
- **Add a fixed delay to `updateTime`.** Rejected: the delay is seconds for most versions and
  hours for a few, so a constant would be wrong for nearly all of them. The bias is stated instead.
- **Treat a late first version as a lost earlier one.** This was the adapter's first rule. It is
  wrong for California, where the late events are analyst additions, and unproven either way for
  `us` events. Treating them as unpublished keeps to what the stored record says, and the event-code
  count reports how far to trust it.
- **Call the service at replay time.** Rejected: results would depend on the day they were run. The
  California download has the same weakness, which is why a replay checks it against the recorded cut.
