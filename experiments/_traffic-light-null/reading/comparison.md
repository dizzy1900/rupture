# Two readings of the published procedure, compared

> Note, 2027-01-01, after the review of the result. Evidence tags for every place these records cite them: Gulia & Wiemer (2019) [`contested`], with Dascher-Cousineau, Lay & Brodsky (2020) [`single-study`] as the published rebuttal and the authors' Comment and the critics' Reply of 2021 after it. Figures here that come from this study are SYNTHETIC.


2027-01-01. Reader A ([reader-a.md](reader-a.md)) is the lead of this study; its record was committed (`1042881`) before reader B's existed. Reader B ([reader-b.md](reader-b.md)) is a second AI agent that worked apart from a reading list a search agent compiled ([sources.md](sources.md)). Neither computed anything or read a row of an earthquake catalogue. Everything is paraphrased. Where the two differ, or the sources are silent or disagree among themselves, the choice is **open** and the [plan](../plan.md) runs over it instead of picking.

## 1. What each could open

| Source | A | B |
|---|---|---|
| Gulia & Wiemer (2019), published article with Methods and table | whole | whole |
| Gulia et al. (2018), the 58-sequence paper | whole | whole |
| Gulia, Wiemer & Vannucci (2020), author manuscript | whole | whole |
| Dascher-Cousineau, Lay & Brodsky (2020) | whole | whole |
| The authors' Comment (2021) and the Reply (2021) | both | both, and the Reply's public program text |
| **The authors' program** for the 2019 paper | **not opened** (it is archived in one file with the earthquake catalogues) | **read**, program files only, by partial requests to the public archive; the catalogue files beside them were not fetched; nothing was run |
| Later critiques (Nanjo et al. 2022; Lombardi 2022; Herrmann et al. 2022; Li & Luo 2024; the 2023 Entropy paper) | search summaries only | passages, some through a summarising tool |
| The 2018 supplement; any Extended Data; the 2024 paper; the 2016 to 2024 conference abstract; the news article on the paper; van der Elst (2021); Rudolph & DeSalvio (2021) | not opened | not opened |

The second reader's route to the program is within this task's rules as we read them: it is published code, openly served, and no data file was fetched. It is the reason the two records differ, and most of what is new below comes from it.

## 2. Where the two agree

Trigger of magnitude 6 or more; two planes from the moment tensor with published size relations; events within 3 km of the plane with more early events (3 to 10 km in 2018); background from a start date the analyst picks; completeness as the fullest magnitude bin plus 0.2, found again in every window; at least 50 events above it; b by maximum likelihood with the half-bin term; windows by number of events, 250 before (150 in 2018) and 400 after; the nearest 250 events as one sample when the box has too few; a blind time after the event that the analyst picks; plus and minus 10 % for the colours, yellow neutral; everything started again on a new box when a larger event comes; 58 candidates, 29 rows with a value, 18 green, 8 yellow, 3 red; accuracy 20 of 21.

## 3. Where they differ, and what the plan does

| # | Point | Reader A (papers only) | Reader B (papers and program) | In the plan |
|---|---|---|---|---|
| 1 | Reference | median of the window series | text: median; program: mean rounded to 0.1 | both (`text`, `program`) |
| 2 | The value between two large events | one b over the whole period, inferred from the printed figures | program: one b over the whole period, cut 0.4 above the fullest bin, from 50 events on | `all`, with `plus` and margin 0.2 |
| 3 | The value after the second event | silent; first, mean, median or peak possible | program: the **largest** of the window series | `maxg` and `max` beside `mean`, `median`, `first`, `all` |
| 4 | The value for the 25 single mainshocks | silent | silent; no program for them. B infers the peak or a late value from one printed example | all value kinds; two readings in the headline |
| 5 | Early windows | not seen | program: the series starts at 50 events and grows to the window size | `program` reference and `maxg` have them; the others not |
| 6 | Pre-cut | background at the overall fullest bin, period 0.2 higher (Comment, Reply); a number set by hand after the second event | the same, read in the program: fullest bin; + 0.2; fixed 1.8 | `plus` and `same`; the careful variant stands in for the hand-set number |
| 7 | Blind times | 3 days; 1 hour and 1 day (text) | 3 days and 1 day; 0.05 days and 2 days (program). Text and program differ for one case | 1 h, 12 h, 3 d and the 2018 rule after a first event; 1, 2, 5 days and the rule after a mainshock |
| 8 | Limits | 10 % or more | text: 10 % or more; program: strictly beyond | with the reference reading |
| 9 | Rounding | not seen | program: reference to 0.1, value to 0.01, which can move the ratio by about 5 points | with the `program` reading |
| 10 | Linearity check | printed in 2018 as "1 or more is linear", direction doubtful | program: 1 or less is linear; with fewer than 5 cut-offs a window passes untested; it can only drop a window | run as the program has it, as a variant |
| 11 | Hours of data to pick the plane | 1 hour; 24 hours per the Comment, "not documented" | 1 hour, a few hours, 24 hours: the sources differ | not simulated (no geometry) |
| 12 | The foreshock mark on one yellow row | unexplained | absent from the table file in the archive: probably a slip | stated in plan § 2 |
| 13 | What "a larger event followed" means | not defined; gaps of 28 hours and 67 days | not defined; and one green row of 1992 may be such a case by another definition (from memory, unconfirmed) | 100 days and 50 km; gap classes; stated in plan § 2 |
| 14 | Uncertainty band | Shi & Bolt | captions say bootstrap, program has Shi & Bolt; plays no part in the colour | not used |

## 4. Silent in everything either reader opened

1. The list of the 58, and why 29 have no value.
2. How the value of the 25 single-mainshock rows was computed, and at what time it was read.
3. What makes a value "robust" enough to enter the table.
4. How long after and how far away a larger event still counts.
5. Any rule for the blind time, the start date or the hand-set cut. They are the analyst's.
6. The declustering windows that make an event "independent".
7. Everything about the 2024 version beyond its abstract.

## 5. Earthquakes of the project's reserved periods that the readers saw

California from 1998 (strictly from 2007); Nepal and Türkiye from 2022. **Both readers, and the two reviewers of the plan through reader A's record, have seen results of this method for these earthquakes and should choose no rule for a real test of it on them.**

| Earthquake | Seen by | What kind of result |
|---|---|---|
| Hector Mine 1999, San Simeon 2003, Parkfield 2004, El Mayor-Cucapah 2010 | A and B | each one's percentage and colour in the 2019 table; for Parkfield also the worked example of the 2018 paper |
| Ridgecrest 2019, both events | A and B | b values, percentages, colours from two groups, blind times, cuts, counts, a scan and a Monte Carlo over choices |
| Kahramanmaraş 2023 | B, through a summarising tool | b values from three estimators for early aftershocks; no colour |
| Nepal | neither | nothing |

**Corrected 2027-01-01 after the review of the result.** This paragraph said that no value of these is written into this folder. That was wrong: a reviewer found results for them, in words or recoverable by subtraction, in one place of reader A's record, six of reader B's and one of the reading list. Those were removed and marked on that day; two places of reader B's record and one of the reading list had been removed before. Git history keeps the earlier text (commits `1042881` and `126da29`), and `docs/RESEARCH_LANDSCAPE.md` § 3, written before this study, states in words what the authors and their critics reported for the 2019 California sequence. Whoever reads those has seen results. The blind times of 12 and 48 hours and the sizes marked [R] by reader B come from the 2019 California case. The plan uses 12 hours and 2 days as one of three named settings because the method's authors published them, not because of what they gave.

## 6. A published null?

Neither reader, nor the search agent in about 30 searches, found a study that runs this procedure on catalogues with a constant b and counts the colours. Nearest: Li & Luo (2024) [`single-study`; read through a summarising tool, figures unchecked] compare one estimate for each of 1,000 synthetic aftershock lists with the true b and find it within 10 % in 58 % of them for the maximum-likelihood estimator; there is no estimated reference, no window, no foreshock label and no split into red and green. Lombardi (2021, 2022, 2024) [`single-study`] calibrates the significance of b differences on simulated samples and concludes a fixed percentage performs poorly. Three items that could hold a partial null were not readable: van der Elst (2021), the 2024 paper, Rudolph & DeSalvio (2021). This is "not found", not "does not exist".

## 7. Doubts both readers leave standing

- The program was read, not run. Reader B is least sure of the 0.4 for the period between the events, and of what the program does with fewer than 50 events there.
- The 58 include, as scored rows, the two second events, which an independence filter would have removed. The 21 scored rows are not 21 independent sequences.
- Figures quoted in the text for the second events' boxes (drops of 55 % and 68 % before the second events) are not in the table and do not match the b values printed on the figures.
- The 2020 manuscript is the authors' final text, not the typeset article.
