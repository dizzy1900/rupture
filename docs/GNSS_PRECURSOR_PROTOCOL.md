# Can the two-hour GNSS precursor be tested fairly? Power, and a draft protocol

**Answer: only as a bound, and the test should not be run on the earthquakes that exist now.** SYNTHETIC
precursors were added to two quiet years of real GNSS noise, for the unseen earthquakes with enough
stations to measure.

- **What they could detect.** An average precursor of about Mw 6.3 to 6.4, at a 5 % false-alarm rate and
  80 % power. That is near the size the published signal implies (Mw 6.3) and far above the smallest
  size its authors defend (Mw 5.6).
- **Power at the 1 % rate this draft requires for a verdict.** The chance of detecting the published size
  is 12 to 22 % with the best estimate of the threshold, and **3 to 11 %** with the threshold at the
  safe end of its uncertainty, which is what section 4.4 asks for.
- **What a run would most likely give.** Neither *apparent signal* nor *apparent exclusion* in 85 to 94 %
  of cases, whether there is no precursor or one of the published size (section 5). Those odds use the
  best-estimate threshold; the safe end would do worse.
- **No verdict is possible in either direction yet.** It needs a second position solution that uses no
  data from after the origin time, and none has been named.

The published size is probably a high target: it is the peak of a stack chosen after looking, and its
authors accept that part of it may be shared noise. At half that size the 5 % test detects it 20 to 28 %
of the time.

**Status: preparation.** Nothing here is registered, no geodesist has reviewed it, and it says nothing
about whether the claim is true. Roadmap track T4 does not start its adjudication without a geodesist.
The draft registration is
[`experiments/_drafts/gnss-precursor-stack/preregistration.draft.yaml`](../experiments/_drafts/gnss-precursor-stack/preregistration.draft.yaml).

**What was kept unseen.** No stack was computed for any real earthquake. The noise files are from 2019,
2022 and 2023, plus one Venezuelan station's 2025; no other position file from 2024 or later was
downloaded. No position was read from the 3 days before a listed M ≥ 7 earthquake within 1000 km of the
station. Days before more distant ones were read as ordinary noise.

## 1. The claim, and what each side says

Bletery & Nocquet (2023, *Science* 381, 297) stacked five-minute GNSS positions from the 48 hours
before 90 earthquakes of Mw ≥ 7, each projected on the displacement expected from slip at the coming
hypocentre. They report growth over the last two hours or so. Their published notebook prints an
exponential fit with time constant **1.27 h** and an end value of **3.9 × 10¹⁸ N m (Mw 6.3)**. The
stack assumes the same moment at every event. In their reply (2024, *Seismica* 3(2), peer reviewed)
they allow that common-mode noise could account for part of it, but put a floor of **Mw 5.6** on the
remainder. Those two sizes are the alternatives tested here: 3.9 × 10¹⁸ N m, and 3.2 × 10¹⁷ N m.

| Point | Critics (Bradley & Hubbard, posts, not peer reviewed) | Authors (reply, peer reviewed) |
|---|---|---|
| Subtracting the mean of stations beyond 200 km | removes the signal | agree that it does |
| Does that filter also delete real slip? | keeps 93 % at Tohoku and mostly above 90 %, computed on synthetic displacements | it may; one test on 48-24 h noise lost the injected signal, other noise windows did not |
| A few events carry it | dropping the three noisiest events, or El Mayor-Cucapah alone in the original set, removes the spike | the general shape survives removing any single event (the heaviest has 19 to 20 % of the weight); dropping the three heaviest weakens it strongly, but also removes 39.3 % of the expected signal and the three best-recorded events |
| Chance of noise doing this | noise lines up by chance; the window and the statistics were chosen after looking | r ≥ 1.82 in 0.3 % of random-window stacks, r and n together in 0.03 %; a second test with 100,000 phase-shuffled stacks gives 0.2 % and 0.02 %; 6.5 % when Green's functions are shuffled between stations |
| It points to the right place and rake | network shape and shared noise do that by themselves | evidence for slip |

Here *r* is the last point of the stack's 1 h 50 min moving average divided by its maximum in the 46
hours before, and *n* is the number of steadily rising points at the end.

Hirose, Kato & Kimura (2024, GRL) report no acceleration in tiltmeters in the two hours before
Tohoku, and any preslip below 5.0 × 10¹⁸ N m. Only the abstract was read.

**Why the filter argument has not ended.** Both sides treat common-mode removal as a filter applied
before the measurement. A filter can always be accused of removing signal, and its absence can
always be accused of leaving noise. Section 4 replaces it with a joint fit in which neither happens
by construction.

## 2. Which earthquakes are still unseen

**Unseen means after 2024-01-01.** The authors' second package (Zenodo 11198744) already stacks events up
to that date, including both Kahramanmaraş shocks and Noto, so the held-out set in
[roadmap track T4](ROADMAP.md) was corrected on 2026-12-24. ComCat lists 40 events of M ≥ 7 from
2024-01-22 to 2026-12-18; 31 are shallower than 60 km, have a mechanism and have at least one listed
station within 500 km.

Seven pass the draft rules of section 4.2:

| Event | M | Listed stations within 500 km | beyond 200 km |
|---|---|---|---|
| Hualien, 2024-04-02 | 7.4 | 178 | 18 |
| Hyuga-nada, 2024-08-08 | 7.1 | 449 | 307 |
| Cape Mendocino, December 2024 (`nc75095651`) | see below | 363 | 310 |
| Sand Point, 2025-07-16 | 7.3 | 53 | 38 |
| Hubbard Glacier, 2025-12-06 | 7.0 | 41 | 38 |
| Aomori, 2025-12-08 | 7.6 | 400 | 301 |
| off Miyako, 2026-04-20 | 7.4 | 409 | 357 |

Station counts are upper bounds. They come from holdings lists, and the gap check needs the
pre-event files, which stay closed until registration. The Cape Mendocino record belongs to a regional
network that grants no redistribution, so its time, position and magnitude are not in this repository;
look them up in ComCat by the identifier.

## 3. Power

**Noise.** Real NGL five-minute positions (IGS20, final orbits) from quiet years were downloaded for the
most heavily weighted stations of the six heaviest unseen events, plus a sample of stations beyond
200 km: 133 station-years, 508 MB. The two quiet years are 2023 and 2022 for Japan, Taiwan and
California, and 2022 and 2019 for Alaska. Days from 3 before to 30 after any listed M ≥ 7 within
1000 km were skipped without being decompressed. Windows of 48 hours end at made-up origins. One window
per event is drawn at random to make each noise-only stack, and all stations of an event share that
window, so correlated noise stays correlated.

**Signal.** The real event contributes only its location, mechanism, day of the year, time of day and
station list. Displacements come from rupture's Okada (1985) code and a 1 × 1 km patch. SYNTHETIC precursors with the authors' 1.27 h
exponential are then added. Every moment below is the **end moment**, reached at the origin time. The
statistic is the mean of the last 1 h 50 min minus the median of the first 24 hours, which is the
numerator of the authors' r. Only windows with no missing epoch are used, as the authors require.

**Two calculations.** The main one uses both quiet years with an origin every hour, and gives every figure
not marked otherwise. The other uses the first year only, with an origin every 3 hours, thresholds from
the first half of each event's windows, and power from the second half. The figures for lead time, r,
partial precursors, shared noise and tolerated gaps come from it, and are marked "first quiet year".

**Measured noise, SYNTHETIC signal, two quiet years.** Five events, 4 to 20 stations each. The sixth,
Catia La Mar (Venezuela, 2026), is left out: it has two stations within 200 km, and one of them holds
99 % of its weight. Event weights are refitted for each choice of quiet windows. All rates are exact in
the pooled two years. Joint fit (section 4.3):

| Quiet windows used | Mw detectable, 5 % / 1 % | Power at 3.9 × 10¹⁸, 5 % / 1 % | Power at half that, 5 % / 1 % | Power at Mw 5.6, 5 % | True rate of a nominal 1 % test, 95 % range | 1 % power with the threshold at the safe end of that range |
|---|---|---|---|---|---|---|
| whole year | 6.34 / 6.48 | 78 % / 17 % | 28 % / 3 % | 7 % | 0.7-1.4 % | 9 % |
| own season (45 days either side) | 6.42 / 6.54 | 54 % / 12 % | 20 % / 3 % | 6 % | 0.4-1.7 % | 3 % |
| own season and time of day (1 h either side) | 6.40 / 6.50 | 61 % / 22 % | 23 % / 5 % | 7 % | 0.4-2.7 % | 11 % |
| whole year, without Hyuga-nada | 6.48 / 6.60 | 40 % / 8 % | 16 % / 2 % | 6 % | 0.6-1.4 % | 4 % |
| own season, without Hyuga-nada | 6.48 / 6.59 | 41 % / 8 % | 16 % / 2 % | 6 % | 0.3-1.9 % | 1 % |

At the 5 % level the raw and far-mean-removed stacks are worse in these runs: 65 and 71 % power
instead of 78 % with whole-year noise, 46 and 47 % instead of 54 % in the own season. The third row is
the least certain; its range is the widest.

**Does a threshold hold in another year?** Any null has to pass this test.

| Quiet windows | First year sets, second tests: real rate at nominal 5 % / 1 % | Second sets, first tests |
|---|---|---|
| whole year | 4.5 % / 1.1 % | 5.7 % / 0.9 % |
| own season | 4.2 % / 0.7 % | 8.1 % / 2.6 % |
| own season and time of day | **1.6 % / 0.2 %** | **14.2 % / 6.7 %** |

Fixing the season and the time of day is the natural choice (section 4.4), and with one year of data **it
fails**. One year leaves only 6 to 40 independent 48-hour spans per event, too few to fix a 1 %
threshold. This is why section 4.4 asks for many more years.

**More stations, noise model.** The files for all 400-odd stations per event were not downloaded. A
Gaussian model fitted to the measured station correlations extends the result to every listed
station. For the joint fit it is within 20 % of the measured noise at four events with whole-year windows,
and up to 43 % too high in the own season. At Hualien it gives only half (whole-year) or a third (own
season) of what was measured. False alarms are exact by construction.

| Seven eligible events, model, 5 % level | Whole-year noise: Mw detectable / power at 3.9 × 10¹⁸ / heaviest event's weight | Own season |
|---|---|---|
| joint fit, every listed station | 6.32 / 81 % / 61 % | 6.35 / 75 % / 44 % |
| joint fit, stations surviving the no-gap rule | 6.36 / 71 % / 62 % | 6.40 / 62 % / 48 % |
| raw, every listed station | 6.61 / 24 % / 60 % | 6.66 / 20 % / 60 % |
| joint fit weighted by the full noise covariance, every station | 6.28 / 91 % / 57 % | 6.31 / 85 % / 45 % |
| same, surviving stations | 6.33 / 79 % / 54 % | 6.37 / 68 % / 47 % |
| the 2000-2020 station lists, joint fit, for scale | 6.20 / 99 % / 36 % | 6.20 / 99 % / 33 % |

At the 1 % level the first two rows give power 58 % and 44 % (whole-year) or 49 % and 35 % (own
season). Those are too good: the model is Gaussian, and measured noise has heavier tails, which is why
the measured 1 % power is only 12 to 22 %. The last row borrows noise from 2022-2023 stations. It
compares the size of the two data sets and is not a statement about the published result.

What this shows:

- **Two hours before the origin** (first quiet year, 5 % level) the stack detects almost nothing of
  the published size. A joint stack stopped there needs a precursor that will end at Mw 6.77
  (whole-year) or 6.95 (own season), with Mw 6.32 or 6.49 already released. Its power at 3.9 × 10¹⁸ N
  m is 16 % or 5 %, against realised false-alarm rates of 8 % and 3 %. The signal, if real, is
  measurable only in roughly the last hour.
- **Shared noise is the limit.** Treating stations and epochs as independent would understate the raw
  stack's noise about five times (first quiet year). With every station included the raw stack gets
  worse, not better (Mw 6.61 to 6.66), because distant stations add shared motion faster than signal.
  One millimetre of common movement looks like 6 × 10¹⁷ N m at Hyuga-nada and 2 × 10¹⁸ N m at Aomori.
- **One event usually dominates, but which one depends on the quiet windows.** Hyuga-nada's share of the
  measured weight is 69 % with whole-year noise, 38 % (95 % range 32-45) in its own season, and 27 %
  (17-38) with time of day fixed as well. In the last case Mendocino leads with 40 %. Resampling the two
  years, no event exceeds one third in 0, 5 and 4 % of cases. The model gives Hyuga-nada 44 to 62 %.
- **r is a weak statistic.** With a full 3.9 × 10¹⁸ N m signal added, r reaches the published 1.82 in
  only 4 to 14 % of stacks (first quiet year), and it does so in 0.2 to 1.1 % of noise stacks. A future
  stack with r below 1.82 would therefore say almost nothing.
- **The bound.** If there is no precursor, the 95 % upper bound from the five measured events has a
  median of Mw 6.24 (whole-year), 6.31 (own season) or 6.29 (season and time of day). It falls below
  3.9 × 10¹⁸ N m in 77, 54 or 59 % of cases; without Hyuga-nada in 42, 41 or 46 %. A 99 % bound does
  so in 15 to 26 %. These assume slip exactly at the catalogue hypocentre.
- **Slip somewhere else.** The fit is a projection on the hypocentre. If slip with the same mechanism
  is 20 km away in a random direction, the stack recovers 83 % of it on average and a true 3.9 × 10¹⁸
  N m is wrongly excluded 8.6 % of the time by a 95 % bound, not 5 %. At 30 and 40 km it is 12.0 and
  15.7 %. If every event's slip lay in its own worst direction at 20 km, recovery would be 61 % and
  wrong exclusion 15.1 %. Recovery comes from the geometry of every listed station at least 25 km from
  the hypocentre, taken as equally noisy; the noise and event weights are the measured own-season ones.
- **If only some earthquakes have a precursor** and the average is still 3.9 × 10¹⁸ N m, the joint
  stack detects it 59 % of the time when half of them do and 44 % when a quarter do (first quiet year,
  whole-year windows, 5 % level, against 80 % when all do).
- **Waiting.** At about 2.3 eligible events a year, reaching 80 % power at the published size with no
  event above a third of the weight takes a median of 4 to 6 more years at the 5 % level and 6 to 8 at
  the 1 % level (80 % range 1 to 19). For half that size it takes 17 to 18 and 20 to 24 years. For Mw
  5.6 it takes more than 200. These use the Gaussian model with own-season noise, so they are
  optimistic.

**Strongest bound available now:** the joint fit on all seven events with every surviving station,
reported with and without Hyuga-nada. The expected 95 % limit is about Mw 6.2 to 6.3, similar
to the tiltmeter limit for Tohoku alone (5.0 × 10¹⁸ N m, Mw 6.4).

## 4. Draft protocol

Everything in this section is a proposal for a geodesist to change. **(G1)** and so on point to the
review list in section 8.

### 4.1 Two gates before any unseen event is opened

1. **Reproduce both published pipelines on the events already seen** (2000-2020), from their
   descriptions and in our own code, using the authors' published per-station series. The authors'
   side passes if it returns 90 events, 3,026 stations, r = 1.82, last point 3.85 standard deviations,
   n = 23, 1.27 h and 3.9 × 10¹⁸ N m, each to the printed rounding. The critics' side passes if it
   returns preservation ratios of 93 % at 200 km and 97.3 % at 329 km for Tohoku. A failure stops the
   work and is published.
2. **Inject and recover on quiet windows,** with the frozen null of section 4.4 and not a stand-in for
   it. Four conditions, all required:
   - the primary estimator returns the injected moment within 5 % on average, at both target sizes;
   - each quiet year is tested against thresholds from the other years. The pooled real rate is at most
     1.5 times nominal **at each level separately**: 7.5 % at 5 %, and 1.5 % at 1 %;
   - every event has at least 200 independent 48-hour spans of quiet windows (section 4.4);
   - a true 3.9 × 10¹⁸ N m placed in random directions at the agreed distance (20 km proposed, G2) is
     wrongly excluded at no more than the nominal rate. The worst-direction rate is reported beside it.

   **On today's evidence gate 2 is not passed.** One quiet year fixed by season and time of day gives real
   rates of 0.2 % and 6.7 % at nominal 1 % (section 3), and the many-year null of section 4.4 has been
   neither built nor tested.

Details that the descriptions leave out and the scripts settle (read, not run):

- The noise weight is the summed east and north power of the first 24 hours after removing its
  median. The offset test (threshold 10, 12 samples) runs on the stack before noise weighting.
- The last moving-average point stops one sample short of the last position.
- r compares against the maximum up to 24 samples before the end in the main notebook but 22 in the
  noise test.
- The noise test accepts a window with 75 % of the stations; the real stack uses only complete ones.
- In `make_test_1.py` the per-station array is created once per earthquake, not once per window. A
  station missing from one window therefore keeps its row from an earlier one, so some noise stacks
  mix times. Whether this moves the published 0.3 % is unknown. It cannot affect the phase-shuffled
  test. **The random-window null must be rebuilt, not reused.**
- The critics' script drops an event with fewer than three far stations, so its filtered and
  unfiltered stacks can cover different events. Here all arms use one fixed event list.

### 4.2 Events, stations, windows

- **Events:** M ≥ 7.0 in ComCat, preferred magnitude, hypocentre and mechanism frozen at registration;
  depth under 60 km; origin after 2024-01-01; at least 3 usable stations within 200 km and 10 beyond;
  no M ≥ 7 within 500 km in the previous 90 days (afterslip looks like a ramp). (G2, G3)
- **Stations:** within 500 km of the hypocentre with no missing epoch in the 48 hours, the authors'
  rule. It costs many stations: in the quiet year only 41 to 57 % of Japanese station windows were
  complete, 13 % in Taiwan, 79 % in California and 67 % in Alaska. Accepting 90 % of epochs is a
  sensitivity. It gave slightly more power but false-alarm rates up to 12 % at nominal 5 % (first quiet
  year, five-event stacks), because it lets in
  windows with outliers. (G9)
- **Near stations:** those closer than 25 km to the hypocentre are left out of the primary run, because
  a few kilometres of location error can reverse their predicted direction (the authors removed J253
  at Noto for this, after looking). For the seven events this removes one station and 0.4 % of the
  equal-noise weight. (G4)
- **Selection is blind.** A script reads only which epochs exist, never positions, and commits the
  list before the positions are opened.
- **Window:** 48 hours, ending with the last position whose five-minute interval closes before the
  origin.
- **Jumps:** the authors' offset test (largest step in the raw stack; mean of 12 samples after against
  12 before, over 10 standard deviations) is applied in the same way to real events and to quiet
  windows. A flagged event is named and left out of the primary run, and the run is repeated with it
  in. If the outcome row differs, the result is *inconclusive*. In 32,941 quiet windows the test
  flagged 1 to 4 % per event, and adding a SYNTHETIC full-size signal changed no flag.

### 4.3 The statistic

For each event and epoch, fit the moment *M* and one east and one north translation *T* of the whole
network, with **g** the predicted displacement per unit moment:

> **d**ⱼ(t) = **g**ⱼ M(t) + **T**(t) + noise

The fit is least squares over stations with weight 1/sⱼ². Here sⱼ² is the mean of the squared east and
north positions over the first 24 hours of the same window, after removing their medians, divided by
two. That is the authors' weight. It uses the event's own window, but only data from more than 24 hours
before the origin, and quiet windows are treated the same way. Weights fixed beforehand from quiet
data gave the same power within 3 points; they are a sensitivity run.

*M* is unbiased for slip at the hypocentre because the far-field part of the signal is modelled, not
subtracted, which answers the authors' objection. A shift common to the network goes into **T** and
cannot raise *M*, which answers the critics'. The extra unknowns cost some variance, but in measured
noise the joint fit did as well as the raw stack or better. Correlation between stations
beyond a common shift enters through the noise null, not the formula.

- **Primary statistic:** the mean of *M* over the last 1 h 50 min minus its median over the first
  24 hours, divided by the response to a 1.27 h exponential. Its unit is N m, so a null result is a
  bound. It is an **apparent moment projected on the catalogue hypocentre**, not the moment of slip
  wherever it occurs.
- **Event weights** are the inverse variance of this number (from the median absolute deviation) in
  the quiet windows of section 4.4. They are computed once, committed with the station lists before
  registration, and never changed. The one-third rule uses these frozen weights, so it cannot flip
  later.
- **The code** that computes all of this is committed, with its checksum in the registration, before any
  event file is opened.
- **Two fixed companions,** same events, stations and windows: **raw** (the authors' stack) and
  **far mean removed** (the critics'), each corrected for its own exactly known signal gain and judged
  against its own null.
- **Reported, never decisive:** the authors' r and n; a 1 h and a 3 h window; a baseline from 8 h to
  2 h before instead of the first 24 hours; the statistic stopped at 0.5, 1 and 2 hours before the
  origin; 90° and 180° rake changes; sources moved by 100 km. The last two are compared with the same
  scans in noise, since shared noise can favour the true position.

### 4.4 The null

- **Shifted origins.** Same stations, same geometry, same UTC time of day within one hour, within 45
  days of the same day of the year; not within 3 days before or 90 days after any M ≥ 7 within 1000 km.
  Time of day is held because NGL solves each day separately and positions can jump at midnight;
  season because noise differs by season. (G6)
- **Years: as many before the event as it takes to reach 200 independent 48-hour spans per event,**
  not two. A quiet year gave 19 to 26 spans in Japan with these rules, 26 to 37 in Taiwan, 6 to 26 in
  California and 7 to 40 in Alaska, so this means roughly eight years or more. Of the 68 stations used
  here for five events, NGL lists a file for the year eight years before the event at 60; three of the
  other eight are among Sand Point's seven. An event that cannot reach 200 is dropped from the primary
  run before registration. The count is reported for every event. The full station lists would need
  about 60 GB (1,893 listed stations, eight years, 3.8 MB a station-year), which needs the project
  owner's approval.
- **Noise-only stacks:** 100,000 draws of one window per event. The number of draws does not add
  information; the spans do. Stations are never shifted separately. Events on the same network draw
  from separate dates.
- **Thresholds** come from all quiet years together, with a 95 % interval from resampling 48-hour
  spans, and the **safe end** of that interval is used. A SYNTHETIC check with heavy-tailed noise
  shows why: with 25 spans per event a nominal 1 % test really runs anywhere from 0.1 to 5.5 %; with
  200, 0.3 to 2.1 %; with 400, 0.5 to 1.7 %.
- **What this null cannot see:** the earthquake itself leaking backwards. Final orbits, clocks and the
  smoother all use data from after the origin, and a quiet window has no earthquake at its end. The
  published reply calls its own check on this indecisive. Any verdict, for or against, therefore needs
  an independent solution processed only from data before the origin. None has been named, so **no
  verdict in either direction is available yet**. (G7)
  *Added 2026-12-31:* the leak through the clocks is now reported for Tohoku (Freymueller, Peidou & Ries 2026, doi
  10.1007/1345_2026_426, abstract only), and steps at midnight are reported to imitate the signal (Wang et al. 2026).
  A second solution should also process days as one and list the reference stations each earthquake moved.
  See [brief 4](expert-questions/4-geodesist-second-gnss-solution.md).

### 4.5 One event must not decide

The primary statistic is recomputed without each event in turn, without each national network in turn,
and without the two heaviest events. A statement about large earthquakes in general, **for or against**,
needs no event above one third of the frozen weight. If one is above, either result is reported as a
statement about these events only.

### 4.6 What is held out, and when

| Set | Use |
|---|---|
| 2000-2020 (90 events) | gate 1 only |
| 2021 to 2024-01-01 (20 station lists in the second package) | seen by both sides; described, never tested |
| 2024-01-22 to the registration date | the single confirmatory look; unseen as far as we know |
| after the registration date | added to the set for later looks; the only strictly prospective part |

The published reply stacks 109 events in all, so 19 added to the 90; the critics' post counts 110. The
reason for the difference is not known.

The authors, the critics or others may already have looked at events since 2024. Both groups should be
asked before registration and the answer written in the file. Later looks are at fixed dates (every
two years) and share the 1 % false-alarm budget. (G10)

## 5. Decision rules

The same error rate, **1 % one-sided, applies to support and to exclusion**, and so do the
leave-one-out check, the one-third rule and the need for a second solution. The 95 % bound is
published in every case. *F* is the factor that keeps wrong exclusion at its nominal rate when slip
lies up to the agreed distance from the hypocentre (1.23 for 20 km in the present noise). Rows are
read from the top; the first that fits applies.

| Outcome | Rule | What it would mean |
|---|---|---|
| **Arms disagree** | joint p ≤ 0.01 while the raw or the far-mean-removed arm has p > 0.05; or either of those has p ≤ 0.01 while joint p > 0.05 | cannot be told apart from network motion or from the filter; no verdict |
| **Apparent signal** | joint p ≤ 0.01 with both companions at p ≤ 0.05, and joint p ≤ 0.05 without the heaviest event | motion like slip at the hypocentres, not explained by a shared shift |
| **Apparent exclusion** | *F* × joint 99 % bound below 3.9 × 10¹⁸ N m, and *F* × joint 95 % bound below it without the heaviest event | no average apparent moment of the published size at or near the hypocentres; smaller, occasional or more distant slip remains possible |
| **One event only** | either rule met only while the heaviest event is included | a statement about that earthquake |
| **Inconclusive** | anything else | publish the bound; the record keeps its wording |

*Apparent signal* becomes **supports**, and *apparent exclusion* becomes **excludes the published
size**, only when a second solution that stops at the origin gives the same row. Either is about large
earthquakes in general only if no event holds more than a third of the frozen weight. Otherwise it is
about these events only.

**How likely each row is with the events that exist now** (measured noise of five events, exact rates in
two pooled quiet years, SYNTHETIC signals). Each cell gives whole year / own season / own season and time
of day:

| Outcome | No precursor | Half the published size | Published size |
|---|---|---|---|
| Arms disagree | 1 / 1 / 1 % | 3 / 2 / 2 % | 4 / 4 / 6 % |
| Apparent signal | 0.1 / 0.1 / 0.7 % | 1 / 1 / 3 % | 9 / 8 / 14 % |
| Apparent exclusion | 6 / 7 / 11 % | 1 / 2 / 2 % | 0.1 / 0.4 / 0.3 % |
| One event only | 4 / 2 / 3 % | 2 / 1 / 2 % | 3 / 1 / 2 % |
| Inconclusive | 89 / 90 / 84 % | 94 / 94 / 92 % | 83 / 86 / 78 % |
| *Neither apparent result* | *94 / 92 / 88 %* | *99 / 97 / 95 %* | *91 / 91 / 85 %* |

The seven eligible events with all their stations would do somewhat better. The table uses pooled
thresholds, not the safe end, which would do worse.

**Recommendation: do not run the test on these events.** It would most likely end inconclusive
whatever the truth is, it would use up the only unseen events, its null has not been built or tested,
and no second solution has been named. Wait until the frozen null passes gate 2, a second solution is
named, and the table above gives a verdict more often than not. The alternative is for a geodesist to accept
in advance that the product is a bound of about Mw 6.2 to 6.3 and nothing more.

## 6. What would change the project's mind

The project's record currently reads "unresolved, leaning negative".

- **Towards the claim:** the *supports* outcome, with no event above a third of the weight. Support in
  the raw arm alone would not do it, however large.
- **Away from it:** the *excludes the published size* outcome, with no event above a third of the
  weight. That is evidence against a typical Mw 6.3 precursor near the hypocentre. It is not evidence
  against a smaller one, a more distant one, or one that only some earthquakes have.
- **Neither:** an inconclusive run, a run in which one event holds more than a third of the weight, or
  arms that disagree. The record then gains a bound and keeps its wording.
- **Before any run:** a geodesist showing that the joint fit or the null is unsound.

## 7. Limits of the power numbers

- The noise comes from two quiet years (one for the model and for every figure marked "first quiet
  year") and 4 to 20 stations per event. Mendocino has only 6 to 9 seasonal spans in 2022 because its
  far stations have gaps. Hubbard Glacier and off Miyako use noise measured elsewhere. The full-network
  rows are a model, and at Hualien its noise is too low by a factor of two (whole-year) or three (own
  season).
- Sand Point's noise is poorly known. Its 2022 joint-fit windows cover only 16 separate 48-hour spans.
  Its 2019 windows use four stations instead of seven, only one of them near the event, and they are
  5,696 of its 6,341 pooled windows. Its 7 to 13 % of the weight rests mostly on a network that the
  real event would not have.
- The power runs left out only 30 days after a large earthquake, not the protocol's 90.
- In the one-year calculation behind the lead-time and partial-precursor figures, the nominal 5 % was
  really 3 to 8 %.
- The 1.27 h shape comes from the stack in dispute. The source is a point in a uniform half-space.
- Locations and mechanisms are ComCat's. The authors used another catalogue (SCARDEC).
- The primary statistic was chosen after comparing power in noise. No event data were involved, but
  thresholds must be set again on noise not used here.
- Station lists for the seven events are holdings. Files covering the events themselves may have gaps.

## 8. What a geodesist must review

1. **G1. The noise model.** One translation per epoch. Do rotation, scale or a gradient across
   500 km matter at periods of hours? Adding them costs power that has not been computed.
2. **G2. The source.** A 1 × 1 km point at the catalogue hypocentre in a uniform half-space, with the
   mainshock's mechanism. Slip tens of kilometres away is partly missed (section 3). How far away
   should the test still count it? Averaging the Green's functions over a 20 km disc would lower *F*
   from 1.23 to 1.06.
3. **G3. Event rules.** The 90-day and 500 km exclusion, the depth limit, doublets, and foreshocks
   (the authors drop an event only if its stack has an obvious step).
4. **G4. Near stations.** The 25 km cut, and whether to average over the location error instead.
5. **G5. The time shape.** Exponential, 1.27 h, from the disputed stack itself. A different shape
   changes both power and bound.
6. **G6. The null.** Season, time of day, the sidereal repeat, and whether quiet years describe the
   event's own day. Are eight or more years usable, given receiver changes and other earthquakes?
   Severe weather or ionospheric storms on the day are not handled.
7. **G7. Leakage through processing.** Whether NGL's final product can carry the earthquake backwards,
   and which software and orbits would give a solution that stops at the origin.
8. **G8. Mixed products.** The published stack used an older NGL frame and processing. Unseen events
   exist only in the IGS20 series.
9. **G9. Gaps and outliers.** The no-gap rule discards most Taiwanese and many Japanese windows. Could a
   90 % rule with formal-error screening of single epochs replace it safely?
10. **G10. Weights, thresholds and looks:** the inverse-variance weights, the one-third rule, α, and
    the two-year schedule.
11. **G11. The two target sizes** and the reading that one common moment is what the authors claim.
12. **G12. Other instruments.** Whether tilt, strain or seafloor pressure would settle this sooner
    than more GNSS.

## 9. What was opened

Read: the authors' scripts and notebook source and printed text of Zenodo 8064086; the event list,
station lists and notebook source of Zenodo 11198744; most of the Seismica reply, including its
conclusion; the critics' two repositories; parts of their three posts. Which three events the critics'
2024 post calls noisiest is shown in a figure that was not viewed. **Not read:** the *Science* paper itself; the
full text of Hirose et al. No figure was viewed and no downloaded code was run. The reply and
the 2024 post state results for stacks that include 2021 to 2024-01-01 events, so this author is not
blind to those. No result for any later event was seen.

Data: Nevada Geodetic Laboratory, CC BY 4.0 (Blewitt, Hammond & Kreemer 2018,
<https://doi.org/10.1029/2018EO104623>); USGS ComCat; the Zenodo packages, CC BY 4.0. Scripts, checksums
and outputs are in [`experiments/_drafts/gnss-precursor-stack/power/`](../experiments/_drafts/gnss-precursor-stack/power/README.md),
whose README says which output holds each figure and what can be rerun.

The noise archives are not in the repository. The 2023 Japanese copies on the machine that ran this still
contain late December 2023, the two days before Noto (2024-01-01); the extraction script skips every day
after 30 November without decompressing it. Those files must be deleted or locked before registration.
