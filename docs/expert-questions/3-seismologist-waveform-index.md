# Brief 3, for a seismologist: does the "Q index" measure more than an early aftershock count?

*For someone who works with early aftershocks, seismic coda or envelopes, or source processes, and who had no part in the paper. Reading: 10 minutes, plus one short open paper. Answering: one to two hours.*

> **Added 2027-01-01.** Since this brief was written we have tried question 1 ourselves ([what we found](../WAVEFORM_INDEX.md)). Two AI agents, working apart from the main text, the earlier papers and the public code, could not write a recipe that gives the authors' number. We could not find a constant in the formula, how the plateau and the background level are read, the band and smoothing, the station, the quality rules or the rules of the hand count.
> The question stands: you may know what we could not find. Two corrections to what follows: the published order of authors is Lippiello, Petrillo, Godano & Dal Zilio, and one later paper by other authors says it computes Q (doi 10.1016/j.eqrea.2026.100457; we have not read it, though one of the agents saw a few fragments of its preprint), so "neither repeated nor challenged" below is no longer safe.
> "Against an aftershock count it is harder still, and we have not worked out how much": in invented sequences without precursors (SYNTHETIC; no verdict, because one of its seven checks failed), 8 cases would show the published hit rate to be above a plain count's with a chance of 98 in 100 if all sequences are equally productive, and 3 to 17 in 100 if they differ by the one published figure we have (0.71 in the logarithm of productivity, for whole sequences). That is an unpaired test in a simulation of ours, not a statement about Q.

## The question

Lippiello, Godano, Petrillo & Dal Zilio (2025, *Geophysical Research Letters*, [doi 10.1029/2025GL115466](https://doi.org/10.1029/2025GL115466), open copy at [HAL](https://hal.science/hal-05773262)) [`single-study`] report that an index Q, taken from the ground-velocity envelope in
the first 45 minutes after an earthquake of magnitude 6 or more, separates foreshocks of a larger earthquake from the rest.

1. **From the paper alone, could you compute Q for a new earthquake and get the number its authors would get?** If not, what is missing?
2. **What would you expect Q to add to a plain count of early aftershocks** in the same records, given the magnitude and the distance to the station?
3. **What comparison group would convince you?**

**You will need the paper** (a short letter). In outline, Q is computed from the envelope and involves counted peaks; an earthquake is flagged by comparing Q with 0.18. The exact formula is printed there. We do not restate it, because we could not reopen the paper when we wrote this page and will not quote it from memory.
What follows comes from notes of an earlier full reading. We have not seen the supplement, which holds the station and quality rules, the scale factor and the event list. Code for the envelopes, not for Q as far as we saw, is public ([Zenodo 15460925](https://doi.org/10.5281/zenodo.15460925)).

## What is claimed

| | Flagged by Q | Not flagged |
|---|---|---|
| Followed by a larger earthquake (11) | 10 | 1 |
| Not followed (57) | 4 | 53 |

A hit rate of 91 % against a false-alarm rate of 7 %, a ratio of about 13. By that ratio it is the largest short-term claim we know of that has neither been repeated nor challenged; we found no comment, replication or prospective test.

## What makes us cautious

- **Threshold.** The value 0.18 is given with the result on the same earthquakes. We found no independent choice of it.
- **Counting.** Peaks were counted by hand.
- **Two totals.** The paper gives 4 of 57 false alarms and, elsewhere, 7 of 64. The second fits an earlier conference version with 75 earthquakes, which had the same 10 of 11 hits. So seven earthquakes left the sample, three of them false alarms if nothing else changed. We found no reason given.
- **Two collections.** As we read it (the text is not explicit), the foreshocks come from anywhere since 2011 and the others mostly from three regions since 2015. Network, place and period could make part of the difference.
- **Not independent.** At least two of the 11 belong to one sequence (Iquique 2014).
- **Rejected cases.** How many foreshocks were looked at and left out is not stated, as far as we could find.

Any of these may have a good answer in the supplement. We have not asked the authors.

## What we propose to do

None of this is decided. If Q can be repeated, we would first ask the project's owner to allow a *count*: earthquakes of magnitude 6 or more since 2011 that were followed within 10 days and 50 km by one at least as large, not used by the authors, one per sequence, with the larger one coming after the 45 minutes. We would leave out California since 2007, Nepal and Türkiye, which are kept unread for other tests. The 10 days come from the authors' conference abstract. We have not confirmed that the paper uses them, nor the 50 km; please check.
Then, if there are enough, we would test Q once against a plain early-aftershock count, matched on magnitude and distance.

| New foreshocks found | What we would do |
|---|---|
| 8 or more | propose one locked test |
| 3 to 7 | publish the count, wait |
| fewer than 3 | close the matter until new earthquakes come |

With 8 foreshocks and ten comparison earthquakes each, the published effect would almost surely show against chance (one-sided 2.5 %). If Q really catches 30 % of foreshocks, the test would find that only 19 % (false alarms 11 %) to 33 % (7 %) of the time. Against an aftershock count it is harder still, and we have not worked out how much.
So a failure would refute the published size, not a weaker effect.

## What a useful answer looks like, and what we would do with it

| Answer | What we would do |
|---|---|
| "It can be repeated; these rules are needed" | Write them down, and ask the owner to allow the count |
| "It cannot be repeated without X" | Stop until X is public, and say so |
| "It is an aftershock count in other clothes, because ..." | Make that count the thing to beat, or drop the idea |
| "Compare with this group instead" | Change the plan before anything is counted |

**What it would unlock.** This is the only one of our open questions in seismology that could lead to a test on real earthquakes within a year or so. It may also show that ten more years of earthquakes are needed: the authors' own yield is 11 foreshocks in 14 years, 0.8 a year.

---
*Written 2026-12-31 for an open research project on how far earthquakes can be forecast (<https://github.com/dizzy1900/rupture>). Nothing it produces is a warning. It was drafted with AI agents and no expert has checked it, so doubt it. An answer of a few lines helps, "wrong question" included. We would publish nothing you write without your consent, and would not call it a review or an endorsement.*

*Tags in brackets are our judgement of a cited work: `established` (reproduced or in use for years), `widely-used`, `single-study` (one group, not repeated that we know of), `contested` (challenged in public), `negative-result`, `preprint`.*
