# What can this programme find out? A power-first review, 2026-12-31

**Status: proposed, with [ADR-0104](adr/0104-programme-order-by-power.md). Nothing here is decided, registered or run.** It uses arithmetic on committed counts and published values.
No earthquake row was read, fitted or scored. No seismologist, geodesist or statistician has read it.

*Added 2027-01-02:* a second search was built the other way, from where independent cases are many and not from this project's lines of work ([WHERE_IT_CAN_BE_SEEN](WHERE_IT_CAN_BE_SEEN.md), [ADR-0118](adr/0118-search-by-cases.md), proposed; a reading, no earthquake read or counted). It found no go either. Of 29 candidates, six were argued over, and the same thing is missing in all six: a printed count of independent cases, which that search was not allowed to make. The additions it proposes to this review's rule are in ADR-0118; the rule itself is unchanged.

## The first page

The project wants to measure how far earthquakes can be predicted. Before building more, we asked of every line of work: **how big an effect can we expect, and could we see an effect that small?**

**The answer: on real earthquakes, no line of work passes today.** Either the effect to expect is too small for the earthquakes that exist, or there is no test we can trust, or a count or a person is missing.
That does not say earthquakes cannot be predicted. It says these questions, asked this way, would mostly end in "we could not tell".

Three reasons come back again and again:

1. **Few independent cases.** A large earthquake brings thousands of aftershocks, but they count as about one case. The world gives few cases of anything large.
2. **Small gains.** Published improvements on a good aftershock model are mostly 0.01 to 0.08 nats an earthquake (a nat is the unit of forecast score; 0.01 means about 1 % more probability on what happened). One preprint, not repeated by anybody, reports 0.17.
3. **No trusted judge.** Every method we tried for deciding whether one rate forecast beats another either makes false claims too often, is too weak to help, or answers another question. None is adopted. Exact tests exist for simple yes-or-no alarms, but only where the cases are independent; our own alarm p-values, on clustered earthquakes, are suspended.

**The order of the roadmap.** Building the foundations first was right: that work found errors in this repository's own results. That stage has done its job as a gate. More foundations should wait until a named experiment needs them.

**The three things we would do next**

*Added 2026-12-31:* the first is done except with a wrong completeness curve ([SEQUENCE_CHECK](SEQUENCE_CHECK.md), ADR-0106). It did not stop the third, and the advice there is still to wait. *Added 2027-01-01:* the advice on the third is now to stop ([ADR-0114](adr/0114-sequence-go-or-stop.md), proposed).

| | What | What a yes commits the owner to |
|---|---|---|
| 1 | **On synthetic catalogues: does "adapting to each sequence" show a gain even when there is nothing to adapt to?** If so, the planned real measurement would mislead | Nothing. It needs no yes. We estimate up to 4 processor hours, and some code |
| 2 | **Can the 45-minute waveform index be checked at all?** It is the largest short-term claim we found. Read its supplement, then count the earthquakes its authors have not used | Downloading one supplement in a browser (the site refused us). It lists 68 real earthquakes and what followed them, some in our reserved periods. Later, one yes to read a list of times, places and sizes, and to be bound by marks fixed before the count |
| 3 | **The one real measurement of T5**, on 1990 to 1998, only if 1 passes. It gives a number, not a verdict | Accepting ADR-0097 and 0102, a pause in merges, and spending those years once. **We advise not saying yes yet** (§ 4) |

**What to stop**: T6 as a forecast, T7 as a forecast, more vintage replays as evidence about latency, T5's filter for each earthquake, the search for a place test between ETAS-I and ETAS on quiet schedules, and the hunt for new interval methods without a statistician. § 5 has the list.

**What surprised us most.** The roadmap says foreshock acceleration before large earthquakes is not explained by ordinary clustering. The same authors also found it before
ordinary earthquakes: in 2 % of them, against 4 % of large ones (9 cases), a difference chance could produce. The roadmap leaves that out, and it removes most of T6's value as a warning. Whether the acceleration is slow slip remains an open question of physics.

**What the owner has to decide** is in § 8: five questions, none urgent.

## 1. How to read the numbers

- **The rule of 4 nats.** If a model is right, even the best possible test needs about 3.9 nats of total gain to find that four times in five (one-sided 2.5 %). So expected gain × independent cases must reach 3.9. Real tests need more.
- **Detectable** below means: the smallest effect such a test finds four times in five. For rate forecasts it is a best case for a test that does not exist yet.
- Every figure marked † is printed by [`programme_power.py`](evidence/programme_power.py) (about a second, no data) and stored in [`programme_power.json`](evidence/programme_power.json).
- **Verdicts** follow rules written before the numbers ([plan](../experiments/_programme-review/plan.md) § 4). *Go*: the effect to expect is at least the detectable one, the test's error rate is shown or exact, and the data can be had.
  *Only as a description*: worth a number, but not a verdict. *Wait*: one named thing would change it. *Stop*: nothing within ten years changes it, or a null would teach nothing. Engineering is judged by what waits for it.
- Tags such as [`preprint`] are those of [RESEARCH_LANDSCAPE](RESEARCH_LANDSCAPE.md) § 1.1. **R** marks figures that rest partly on reserved earthquakes (§ 7).

## 2. The tracks

| Track | Plausible effect | Detectable effect | Verdict | Reason |
|---|---|---|---|---|
| **T1** as-of layer, replays | Unknown; no published size was found | One replay (Nepal) sees 0.82 nats an event. To see 0.10 takes about 67 such sequences † **R**. Türkiye's figure, 671 †, comes from a fit that did not converge. Both are rough: they start from a suspended interval | **Stop** the replays as evidence; keep the layer | The effect is unknown, but even the project's own margin of 0.10 is out of reach within ten years. The layer prevents leaks and stays in use |
| **T2** completeness field | 0.027 nats an event at M ≥ 3.1 †, none seen from M 3.5 up [`single-study`], against an ETAS without small sources **R** | Needs at least 145 independent events (3.9 / 0.027); aftershocks are not independent | **Wait** for an experiment that is a go and needs it | Engineering. Nothing waiting for it is a go |
| **T3** scoring layer | None: engineering | None | **Wait** for a statistician with a method | All eight interval methods of the first stage and the preference rule failed. Two later ones (INT-BET, WINDOW-BET) are not ruled out, but are weak or narrow. Until then: exact test, or description |
| **T4** GNSS two hours before | Mw 6.3 of slip, as claimed [`contested`: Bradley & Hubbard and Hirose et al. 2024 dispute it]; the authors' own floor is Mw 5.6 | At the 1 % level, the five events with measured noise see Mw 6.5. The claimed size needs 15 to 22 events †; the protocol puts that 6 to 8 more years away. The floor needs 2,100 to 3,200 † | **Wait** for events, a geodesist and a second position solution. **Stop** the Mw 5.6 half | Seven events pass the draft rules today. A test on them would most likely say "could not tell" |
| **T5** adapting to each sequence | 0.009 to 0.018 nats an event, or 0.27 to 0.47 a sequence [SYNTHETIC, from published values] **R** | 0.09 a sequence † for the best possible test; none of three rules tried is usable | **Only as a description**, after experiment 1 | Here the size is enough; the valid test is missing. Three rules were tried and none passed. The gain can also come from missing events |
| **T5** filter for each earthquake; a neural model said to beat ETAS-I | At most 0.014 to 0.022 for the filter **R**; unknown for neural models | 0.042 passes only half the time; four in five needs more | **Stop** the filter and any "beats" claim | Below what its reads can see. No published neural model was compared with ETAS-I |
| **T5** ETAS-I against ETAS, Nepal and Türkiye | Unknown. The 0.027 above is a different comparison | On Nepal's 66 events the best test of places finds a correct ETAS-I in 6 to 19 % of cases, depending on how clustering is counted **R** | **Wait** for a valid method for total counts | It would spend reserved windows on a number nobody can judge |
| **T6** foreshock acceleration, then geodesy | 9 of 240 large against 144 of 7,200 ordinary earthquakes, a ratio of 1.9 † [`single-study`, `preprint`, `negative-result` as a warning] | 240 earthquakes show a ratio of 2.7 †; 1.9 needs about 750, or 78 years of earthquakes, 25 of them already used † | **Stop** as a forecast | Half the signal is in the control, and chance could give the rest (one-sided p about 0.06). Of the 9, over 40 % would have to show slow slip if 5 % do so by chance †. The study counts only M ≥ 4.5, so a signal in smaller events stays open |
| **T7** Cascadia slow slip | A clock alone already reaches 0.93 on the published measure (SYNTHETIC) | 29 to 46 episodes, 35 to 52 years in all †; 3 to 6 listed to 2022-09, perhaps 10 to 13 by now | **Stop** as a forecast | The small audit to 2017 stays optional; it can correct the record, not confirm the effect |
| **T8** regional reanalysis | None: engineering | None | **Wait** for a go that needs it | Its global stage also needs money the project does not have |
| **T9** multimodal fault state | Unknown. The nearest field test caught 3 of 20 events [`negative-result`] | AUC 0.68 with 20 held-out sequences, 0.63 with 40, with 1,000 quiet windows † | **Wait** for a published result of that size on unseen sequences | A corpus built first would answer nothing |

### What each track asks, costs, and would teach if it failed

"Hours" are processor hours. "Unknown" means nobody has worked it out.

| Track | The question in one sentence | Independent cases that exist | Cost, data, people, permission | Worth of a null |
|---|---|---|---|---|
| T1 | How much skill disappears if a forecast may use only what was known at the time? | 2 replayed sequences | Two replays done; more: hours each, private catalogues, the owner's yes | Low: it could not exclude a loss of 0.10 |
| T2 | Does a map of what the catalogue misses improve forecasts? | About 8,760 events in 20 years, in few sequences | Unknown hours; a seismologist | Low now: a small gain is already published |
| T3 | Can one rate forecast be shown to beat another? | None needed | Up to weeks; a statistician | Already taught: eight methods failed |
| T4 | Does the ground creep in the two hours before a large earthquake? | 7 pass the draft rules since 2024; noise measured for 5 | Hours unknown; free data; a geodesist | High with 15 or more events, low now |
| T5 adapting | Is a sequence's own first days worth using to correct its forecast? | About 42 sequences in 1990 to 1998 (assumed, not counted), about 1,000 to 1,200 events | 4 + (4 to 7) + (1 to 4) hours; 12 MB; the owner's yes | Fair: a bar for later models |
| T5 ETAS-I | Does allowing for missing events help elsewhere? | 66 events (Nepal draft) | Hours; private catalogues; the owner's yes | Low |
| T6 | Is foreshock acceleration a sign of slow slip, and does it warn? | 240 large earthquakes in 25 years, 9 with acceleration | Unknown; needs T2, a seismologist, a geodesist | Already published |
| T7 | Does seismic noise tell when the next slow slip comes, better than a clock? | 3 to 6 listed to 2022-09 | Audit: about 2 GB, few hours; a licence to check | Low as a forecast |
| T8 | Can one uniform catalogue be built for a region? | None needed | Unknown, large; money for stage 2 | None |
| T9 | Do many raw data streams together show a fault's state? | 20 to 40 held-out sequences at best | Unknown, large | Low below AUC 0.63 to 0.68 |

## 3. Ideas that have no track

| Idea | Plausible effect | Cases and detectable effect | Cost | Verdict and reason |
|---|---|---|---|---|
| **Waveform index "Q"**, 45 minutes after M ≥ 6: is a larger one coming? (Lippiello et al. 2025 [`single-study`]) | 10 of 11 foreshocks flagged, 4 of 57 others: a likelihood ratio of 13 †, or 8 † with the paper's other count. Expect less: see below **R** | 3 or 4 new foreshocks if the claim is right; 9 to 12 if it catches half; 24 to 41 if 30 % † | A few GB at most (a guess); little computing | **Wait** for the supplement and a count. A null would close the largest claim we found |
| **b-value "traffic light"** after M ≥ 6 (Gulia & Wiemer 2019 [`contested`: Dascher-Cousineau et al. 2020 find it sensitive to expert choices, and b fails with real-time gaps]) | 20 of 21 coloured rows, claimed (the table has 29 rows with a value for 58 candidates; corrected 2027-01-01) | The same scarce foreshocks as Q; how many have real-time catalogues is unknown | Unknown | **Wait** for real-time catalogues and a fixed rule. Final ones cannot settle it. See the note below the table |
| **Oceanic transform faults** that repeat like clocks (McGuire 2008 [`single-study`]) | 1.22 nats a repeat over chance †. Over "none in the first half of the cycle" 0.53 †; if none comes in the first 0.7, about 0.02 † | 4 to 8 repeats † at best, far more with the longer quiet time. 15 to 24 since 2008 is a guess, and already described in print | Small, but at least ten years | **Wait** for a real count and an owner willing to score it for ten years |
| **Small repeating earthquakes**, clock plus creep (Okada et al. 2012 [`single-study`]) | The clock: 34.5 nats in 365 forecasts, 0.095 each †. Creep on top: unknown | 0.011 if all are independent, 0.11 if one in ten is † | 6 MB; light | **Wait** for a size for creep. That a clock beats chance is already measured |
| **EEPAS**, slow build-up before M ≥ 7.45 (Rastin & Rhoades 2026 [`single-study`]) | 0.37 to 0.43 nats an earthquake over a model without clustering **R** | 9 to 11 targets †; 19 exist | One to two weeks of code, SYNTHETIC first | **Wait** for its parameter tables. Ordinary clustering may explain it. Best reserve project |
| **Magnitudes that depend on the parent** (Sornette & Petrillo 2026 [`contested`, `preprint`: a talk abstract by Zhuang et al., `unverified`, finds none once gaps are controlled but gives no size]) | 0.0026 nats an event over a smooth law, at least 0.0008 after stricter cuts † **R** | 1,500 to about 5,000 independent events † (a rule of 4 nats, no scatter). By extrapolation from invented worlds, uncut test: about 3,400 scored earthquakes with few sequences, 29,000 to 210,000 with large ones (SYNTHETIC, no verdict; note below) | Hours | **Wait** for a result outside California. Whether missing events look the same: not tested at a realistic exposure |
| **Aftershock decay that depends on magnitude** (Nandan et al. 2021 [`single-study`]) | Said to win "almost always"; no size read **R** | Unknown | Hours | **Wait** for a size |
| **Background that changes in swarms** | No size published; ETAS models lead least in swarms | No count of swarms exists | Unknown | **Wait** for a swarm rule that uses only the past, then a count |
| **Fault state from physics** (data assimilation) | 75 % of synthetic slow slips caught [`single-study`] | Real cases: T7's 3 to 6 | Large; a specialist | **Wait** for a specialist, as the roadmap says |
| **Tides** (Ide et al. 2016 for, Hough 2018 against) | 0.0004 to 0.003 nats an event (an agent's arithmetic) | 1,300 to 9,800 independent events, by the rule of 4 nats | Small | **Stop**: a null would teach nothing. By that arithmetic the effect is too small to forecast with |
| **Electric, ionospheric, radon, animals** (Nakatani 2020 [`established`]) | Probability gain mostly about 2, `rebutted` wherever tested | About 230 independent targets for a gain of 2 with 5 % alarm time † | None planned | **Stop** making claims; score other people's alarms if they ask |
| **Generated rate maps** (QuakeGen, Zhu 2026 [`single-study`, `preprint`]) | 1.66 against 1.49 nats for a tuned ETAS, so 0.17 **R**; the landscape calls it a match | 23 independent sequences at best (3.9 / 0.17, if each gave one event); how many there were is not known to us | Large; its code was not available in September | **Wait** for the code. The first published result to repeat, but its windows are Californian and reserved |
| **Stress maps by deep learning** for aftershock places | Matched by a two-parameter model [`rebutted`] | None needed | None | **Stop**: stays closed |
| **Kīlauea collapses, induced earthquakes** | Large and known | Dozens of repeats in one place | Unknown | **Wait**: useful to check that our tools can find a real effect, not as science |

**The waveform index, after reading the paper.** The journal's site refused us, but an open copy is on [HAL](https://hal.science/hal-05773262). We read it after the agents had argued. It changes the plan:

- **How many foreshocks its authors have not used is not known.** They kept 11 from 2011 to 2024. One sentence says they analysed all M ≥ 6 earthquakes worldwide, the abstract says "selected regions", and nobody outside knows how many they rejected or why.
  What is left could be one or two, or dozens. If their yield, 0.8 a year †, is what quality allows, 8 new ones take about 10 years †.
- The foreshocks seem to have been collected more widely (since 2011) than the others (mostly three regions since 2015). Place, period and network could make part of the difference.
- The threshold (0.18) is given with the result on the same earthquakes; no independent choice of it is described. The peaks were counted by hand.
- The paper gives 4 of 57 false alarms and then 7 of 64. The first fits its 68 earthquakes. The second matches an earlier conference version with 75, which had the same 10 of 11 hits. So the sample seems to have changed while the hits did not.
- Its foreshocks include Ridgecrest 2019, which is reserved here, and at least two from one sequence (Iquique 2014), so they may not be 11 independent cases.
- The main formula is printed, and code for the envelopes is public. The scale factor, the station and quality rules and the event list are in the supplement, which we could not open (HTTP 403).

*Added 2027-01-01, step A of experiment 2* ([WAVEFORM_INDEX](WAVEFORM_INDEX.md), [ADR-0110](adr/0110-waveform-index-reading-and-null.md), accepted 2027-01-02; its second part is SYNTHETIC). Two AI agents apart, reading what is published outside the supplement, could not write a recipe that gives the authors' number, so the reading stops at the supplement, as step A said it might. Three corrections to this page: the published order of authors is Lippiello, Petrillo, Godano, Dal Zilio; the paper's curve of hits against false alarms fits about 66 others and reaches 10 of 11 near a false-alarm share of 0.12, not 57 and 0.07;
and one later paper by other authors says it computes the index (doi 10.1016/j.eqrea.2026.100457, unread), so "No replication, rebuttal or comment on it was found" (§ 7) no longer holds as written. The "why 8" figures below are against chance and stand as arithmetic. Against a plain count of early aftershocks in invented worlds without precursors (SYNTHETIC; no verdict: one mark failed), 8 cases show the published hit rate in an unpaired test with a power of 0.98 if sequences are equally productive, and 0.65 to 0.81, 0.44 to 0.58 and 0.03 to 0.17 if they scatter by 0.35, 0.5 and 0.71, by how the count's hit share is taken. So 8 can refute the published size; against a plain count they are enough only if sequences differ little, and the paired test is not worked out.

*Added 2027-01-01, the traffic light* ([TRAFFIC_LIGHT_NULL](TRAFFIC_LIGHT_NULL.md), [ADR-0112](adr/0112-traffic-light-null.md), accepted 2027-01-02; SYNTHETIC, all marks met). The published 95 % is 20 of 21, one row ahead of "every sequence is a mainshock". In invented catalogues with a constant b, a first earthquake was red for 6 to 7 in 100 in a perfect catalogue and for 41 to 55 in 100 when early aftershocks are missing and the light is read after an hour, whether or not a larger one followed. Read after 12 hours or 3 days it was still red for 16 to 23 in 100 of those a larger one followed and 6 to 19 in 100 of the others. Green after a mainshock turns on a value rule and on the length of the sequence, and the sources print neither: with the largest window of the authors' program 50 to 58 in 100 for sequences of 400 to 1,999 earthquakes and 79 to 87 in 100 for longer ones, with the mean 8 to 9. With yellow rows counted, no catalogue without a signal reached the published balanced accuracy. A fair test against odds of at least 3 needs 4 foreshock rows and 76 others if the light is as good as the table at face value, at most 40 and 760 if it is red for half.

*Added 2027-01-01, magnitude dependence* ([MAGNITUDE_DEPENDENCE_NULL](MAGNITUDE_DEPENDENCE_NULL.md), [ADR-0115](adr/0115-magnitude-dependence-null.md), proposed; SYNTHETIC, **no verdict**: one of nine marks failed; our version of the procedure or of the worlds is not the authors'). The row's "1,500 to about 5,000 independent events" used a rule of 4 nats and no scatter. In invented catalogues with independent magnitudes the published 24.84 nats came out in 0 of 256 in each of six worlds with few sequences (12 of 256 with the dependence planted) and in 3, 4, 0 and 1 of about 256 with large ones, as seldom as with it planted; no catalogue without a dependence gave the published contrast. After the dynamic cut 16.00 came out in 0 of 256 and in 2 to 6 of about 256 (planted: 111 of 256 and 10 of 255); the 7.55 and 8.25 nats after the rate caps in up to 11 of 256 where the cap acts, against 125 and 110 of 255 planted. A planted dependence of the published size was found in 251 of 256 catalogues with few sequences and in 76 of 255 with large ones (4 to 62 in 100 on resampling). By extrapolation and without a cut that is about 3,400 scored earthquakes for the first kind, known to within about a quarter, and 29,000 to 210,000 for the second, each known only to a factor of two to ten from end to end. Missing early aftershocks were not tested at a realistic exposure. The verdict stays "wait".

*Corrected 2026-12-31, the EEPAS row* ([EEPAS_NULL](EEPAS_NULL.md), [ADR-0108](adr/0108-eepas-null.md), accepted 2027-01-02, SYNTHETIC): the parameter tables have been read, so that is no longer what it waits for. In invented worlds without precursors EEPAS also gained much over the smooth map PPE, in those worlds through a sharper map and not through clustering. At 19 targets a comparison with ETAS
found planted precursors in 36 to 47 % of worlds, or 41 to 59 % with a sharper background. The study has no formal verdict, because one mark failed, and it did not simulate the strain-rate models behind the 0.37 to 0.43 in the row. Proposed: still **wait**, now for targets.

**What a null would be worth** in this table: high for the waveform index and EEPAS, because each is a large claim nobody has checked; fair for transform faults, creep on repeaters and QuakeGen; low for magnitude dependence, decay and swarms, where a null could also be missing events; none for the rows marked stop.
Detection, new instruments (fibre, satellites) and foundation models in the landscape have no published forecast effect to judge; they feed T8 and T9.

## 4. The three experiments

### 1. Is the gain from adapting real, or a side effect of missing events? (SYNTHETIC)

- **Question.** If ETAS-I is exactly right and no sequence differs from another, how much does an ETAS-I that adapts still appear to gain?
- **Design.** Step 3 of [FORECASTER_DESIGN_2](FORECASTER_DESIGN_2.md) § 7: the device in the real engine, on synthetic catalogues with places, long ruptures and missing early events. Marks committed first.
- **Four worlds, each with its own mark**: ETAS-I exact; the completeness curve wrong by 0.3 (known to mislead one rule in 18 to 31 % of runs); parameters fitted, not known; and, as a control, the published scatter present, which must be found.
- **Proposed stopping mark** (a judgement, to be fixed in its own plan): stop T5's measurement if the upper limit on the mean false gain is above **0.003** nats an event, a third of the smallest gain expected. One rare M ≥ 7 sequence can decide a mean, so those are
  drawn separately, given their true share, and reported apart, with the median.
- **Decides.** Above the mark, 1990 to 1998 stays unread. Below it, one known reason to distrust experiment 3 is gone, not all of them.
- **Cost.** Up to 4 processor hours and code. **A yes commits the owner to nothing**: it needs none.
- **Weak point.** It is a check of a tool, not a finding about earthquakes. If the four worlds do not fit in 4 hours, the ceiling needs a new estimate first.

### 2. Can the waveform index be checked on earthquakes its authors did not use?

- **Step A, reading.** Start with the paper and the public code; then the supplement. Write down the formula, station and quality rules and hand-counting rule first. From the event list note only which earthquakes to exclude, not their index values. If a second person could not repeat the index from that, stop and say so.
- **Step B, a count.** Commit the rule, then list M ≥ 6 earthquakes since 2011 that were followed within 10 days and 50 km by one at least as large, leaving out the authors' own, California from 2007, Nepal and Türkiye in all years,
  and any whose larger follower came within 45 minutes. One case per sequence. No waveform is opened.
- **Marks, proposed now:** 8 or more usable cases, offer a locked test to the owner. 3 to 7, publish the count and the year in which 8 is likely. Fewer than 3, close the line until new earthquakes come.
- **Why 8.** With ten comparison earthquakes each, 8 cases find the published effect almost surely. They find a hit rate of one half 74 % of the time if false alarms are 7 %, 59 % if they are 11 %, and a hit rate of 30 % only 19 to 33 % of the time †. One hit or none in 8 puts the hit rate below 0.53 †, under the lower end of the published range (0.59 †). So 8 can refute the published size, and would probably miss a weaker real effect.
- **Decides.** Whether the largest short-term claim can be tested now, in some years, or not. A low count says nothing about whether the index works.
- **Cost.** A few days of reading, a list of a few MB. **A yes commits the owner to**: fetching one file by browser; later, letting us read the list once under those marks. Writing to the authors is a separate choice.
- **The later test's comparison** is not chance. It is a plain count of early aftershocks from the same records, matched on size and distance to the station; the index may only be measuring that. The test is exact only if the matching holds.
- **Weak point.** The count shows which earthquakes were foreshocks, so the rule must be frozen first. Matching and unusable stations will raise the number needed. Whether an earthquake can be scored must be decided without knowing its outcome.

### 3. The one real measurement of T5, on 1990 to 1998 (a description)

- **Question.** After an M ≥ 5 earthquake in California, how many nats an event does ETAS-I gain by learning from what the sequence has done so far?
- **Design.** ADR-0102 as proposed: first the fit of ADR-0097, then one read of about 42 sequences. No interval, no p-value, no "beats".
- **Decides little.** The gain to expect, 0.009 to 0.018, is below the 0.02 the project called worth acting on. The likely next step, leaving later years unread, is what happens anyway.
- **Cost.** 4 to 7 processor hours for the fit, 1 to 4 for the read, about 3 more to show C3 beside it.
- **A yes commits the owner to**: accepting ADR-0097 and 0102, writing the approval file, holding merges until the fit ends, allowing it while gate S2(a) is undecided, and spending 1990 to 1998 for good.
- **Our advice: wait** until experiment 1 is done, and then say yes only if some decision would differ between a gain of 0.008 and one of 0.018. If none would, keep those years unread.

## 5. What to stop

1. Vintage replays offered as evidence of what latency costs. The as-of layer stays in use.
2. T6's census and geodetic search as a forecasting line. Whether acceleration is slow slip remains a fair question for physics.
3. T7 as a forecast, and proposition 3's slow-slip clause.
4. T4 against the authors' Mw 5.6 floor, and any verdict on the five earthquakes in hand.
5. T5's filter for each earthquake, its three reads, and "5 of the 7 datasets".
6. Any claim that one rate forecast beats another while the intervals are suspended.
7. Looking for more interval methods, or a test of places on quiet schedules, unless a statistician brings one.
8. New foundations (a station-based completeness field, T8) with no named experiment that is a go.
9. Counting gains over chance or a static map as predictability where a clock or ETAS is the fair comparison.

Stopping a line removes nothing: code, records and results stay.

## 6. How the order was argued

Three agents argued for different orders without seeing each other. A fourth scored them on weights fixed beforehand; a fifth argued against the winner. The full record is in [orderings.md](../experiments/_programme-review/orderings.md).

| Case | Decides (30) | Attainable (25) | Null (15) | Time (15) | Needs nobody (10) | Clean (5) | Total |
|---|---|---|---|---|---|---|---|
| The present order | 5 | 5 | 6 | 7 | 8 | 5 | 57.5 |
| Largest effect first | 7 | 5 | 7 | 5 | 8 | 4 | 61.5 |
| **Nothing real is worth scoring yet** | 7 | 6 | 8 | 7 | 8 | 5 | **69** |

The scores are one agent's judgement, and all five agents are the same kind of model, so their agreement is weak evidence. All three advocates wanted T6 and T7 stopped as forecasts and the replays ended or only described.

**The judge's order** was: count foreshocks for the waveform index, test it if there are 20, then T5's measurement.

**The opposite case at its best.** The authors' own numbers already suggest there are too few unseen foreshocks. The count would probably end in "too few" and be reported as if it closed a claim. T5's measurement probably ends where the project already stands.
Two of three steps change nothing and the middle one never runs. So the honest decision is "nothing on real data yet", and three cheap things: read the paper, run T5's synthetic check, write down what would make each track a go.

**What we did with it.** The paper, once read, settles less than we hoped: it does not say how many earthquakes were left out or why. It does show that the supplement has to be read before any count. So **we changed the judge's order ourselves**: the synthetic check moved to first, the count now starts with the supplement, its mark went from 20 to 8 because it asks only about the published size, the test left the top three until the count is known, and T5's real measurement is advised against for now.
No agent has judged this changed order against the others.

**The best argument against what we now propose** is that it is timid. A project can count and check for ever. Large effects nobody has looked for would not show up in a review of published sizes, and a description on 1990 to 1998 might teach something we cannot foresee. If the owner values that, saying yes to experiment 3 is reasonable.

## 7. What the search found, and what limits this review

**Results from 2024 to 2026 that changed a verdict.** Four agents searched by method, observable, group and rebuttal ([record](../experiments/_programme-review/literature.md)).

- **T6: stop.** Koyama & Nishikawa (2025 [`single-study`, `preprint`, `negative-result`] and a 2026 abstract): the control the roadmap leaves out. The preprint prints 2.08 % where its own counts, 144 of 7,200, give 2.00 %.
- **T5: no neural win to chase.** Seis-DeepSTPP (Tian et al. 2026 [`single-study`, `preprint`]) gains 0.023 to 0.077 nats an event over plain ETAS in four of five Californian catalogues, mostly from one sequence in each **R**. It was not compared with ETAS-I.
- **T3, T5: whole sequences matter.** Mansilla Sanchez & Mansilla Corona (2026 [`single-study`, `preprint`]): in Mexico even ETAS over a static map is no longer clear once whole clusters are resampled. ETAS variants did not clearly beat basic ETAS in Europe (Han et al. 2025 [`single-study`]).
- **T2: a way round it.** ETAS-positive (van der Elst & Hainzl 2026 [`single-study`], abstract only) recovers parameters from incomplete catalogues without a completeness map. *Tried since on SYNTHETIC catalogues, from the abstract:* undetected parents still bias it ([ADR-0107](adr/0107-positive-targets.md)).
- **Magnitude dependence** moves from closed to contested.
- **The largest effect with no track** is the waveform index. No replication, rebuttal or comment on it was found.

**Searched for and not found:** a published measure of skill lost to latency; a neural model against ETAS-I; a peer-reviewed new test of the two-hour GNSS signal since the authors' reply; a test of time-varying background over many swarms; EEPAS against ETAS; any prospective test of a foreshock discriminator.
*Corrected 2026-12-31:* two such tests of the GNSS signal do exist: Wang et al. (2026, doi 10.1016/j.eqrea.2025.100392; an apparent signal before Türkiye 2023 vanished when days were processed as one) and Zhang et al. (2026, doi 10.1016/j.eqs.2025.11.004; 15 earthquakes in China, no clear acceleration; abstract only)
[both `single-study`, `negative-result`]. A third paper, on how the signal can arise, is in [brief 4](expert-questions/4-geodesist-second-gnss-solution.md). The verdict on T4 does not change.

*Corrected 2026-12-31:* EEPAS **has** been compared with ETAS, in at least four regional studies: Greece (Console et al. 2006), New Zealand and California (Rhoades 2013), and Italy (two in 2023) [each `single-study`]. One puts EEPAS ahead beyond six months in New Zealand and two years in California; in Italy its lead was significant only at 5 and 10 years and not for first shocks, and the second Italian study found it behind ETAS. What was not found is such a comparison for the whole globe at M ≥ 7.45,
or a test of EEPAS on catalogues simulated from ETAS. Sources: [literature](../experiments/_eepas-null/literature.md). Rastin & Rhoades's main tables, listed below as not opened, have been read since.

**Could not be opened:** the waveform paper's supplement; Gong et al. 2026 (*Science*, transform faults); Rastin & Rhoades's main tables; the 2024 traffic-light paper; several others listed in the record. Most works were read once, by one agent.
We checked ourselves, in the text: the waveform paper, Koyama & Nishikawa's counts, Okada et al.'s scores and McGuire's 16 pairs.

**What reserved earthquakes may have steered** (California from 2007, the Nepal and Türkiye windows):

- T1's two numbers come from replays on the Nepal and Türkiye windows; the 6 to 19 % for ETAS-I uses fits made for Nepal. They are used as sizes of noise.
- T2's and T5's effects rest on published Californian values that include years after 2007. They helped rank both low. The failed rules on synthetic catalogues point the same way, but use the same published values.
- The waveform index rests partly on Ridgecrest 2019, and its published hit rate is why it is in the top three. EEPAS and magnitude dependence rest partly or wholly on reserved years; neither got a go.
- T6's 240 earthquakes are global and may include reserved ones.
- Seis-DeepSTPP and QuakeGen were scored on reserved Californian years. The first supports stopping "beats" claims.
- Reading the waveform paper already showed us that Ridgecrest 2019 was flagged. Its supplement would show more, so whoever reads it should not later choose rules for that index.

**The marks of this review's own arithmetic.** Of five fixed beforehand:

| Mark | Result |
|---|---|
| M1, repeat two committed alarm figures within 0.02 | **Failed**: 1.512 against 1.48. The plan had used a rounded alarm share; with the exact one the script gives 1.482. The failure stands |
| M2, a known closed form | Passed |
| M3, the rule of 4 nats against an exact case | Passed, but the check is close to a tautology |
| M4, two committed conversions | Passed |
| M5, another agent's own program agrees within 2 % | **Failed on 2 of about 40 figures.** T6's smallest ratio (2.6; the plan's own two-group test gives 2.7) and T7's longest wait (56 years; a count paired with the wrong clock, 52 is right). Both are corrected here |

**Other limits.** "Best possible test" assumes the model is exactly right and its parameters known, so real needs are larger. Independent cases are often guesses. The effects are published ones, which tend to shrink. The waveform yield and the second false-alarm count were added to the script after the orderings were judged, and the agents' record still shows the old figures.
Two more agents reviewed this page; their 32 findings and our answers are in [findings.md](../experiments/_programme-review/findings.md).
About twelve agents were used, not the ten planned.

## 8. What the owner has to decide

1. **Accept ADR-0104?** It adopts the verdicts of § 2 and the stop list, and one rule: *exact test or description*.
2. **Fetch the waveform paper's supplement** in a browser, so step A can finish. It is a published list of 68 earthquakes with their outcomes, some of them in our reserved periods.
3. **ADR-0097's first fit**: leave it unapproved until experiment 1 is done? We advise yes. Nothing that waits for it is a go.
4. **What would a gain of 0.018 rather than 0.008 change?** If nothing, close T5's measurement and keep 1990 to 1998 unread.
5. **Look for a statistician and a geodesist?** They are the named missing piece for T3 and T4, and no program replaces them.
   *Added 2026-12-31:* what to ask them, and a seismologist, is written down in [expert-questions](expert-questions/README.md).

**When to look again:** when experiment 1 or step A ends; when a statistician brings a method; when T4 reaches 15 usable earthquakes; or when somebody publishes an effect tested on unseen sequences above the detectable column.
