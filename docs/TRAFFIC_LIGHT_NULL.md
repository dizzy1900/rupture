# The foreshock traffic light: what does the procedure say when nothing is there?

**Status: proposed with [ADR-0112](adr/0112-traffic-light-null.md).** Written 2027-01-01. Two parts.
Part 1 is a reading of the published procedure by two readers apart. Nothing was run and no earthquake catalogue was opened.
Part 2 is **SYNTHETIC**: 170,000 invented sequences drawn from published parameter values, in which the b-value never changes. No real earthquake row was read, fitted or scored. Its limits are spreads over invented cases, not calibrated intervals for real data ([ADR-0082](adr/0082-inference-under-clustering.md)). Nothing here says whether the traffic light works.

## 1. For the owner: one page

*Five words first.* The **b-value** says how many small earthquakes there are for each large one. The **traffic light** compares b after an earthquake of magnitude 6 or more with b before it: **red** if it fell by 10 % or more (a larger earthquake is said to be coming), **green** if it rose by 10 % or more (an ordinary aftershock sequence), **yellow** between. A **foreshock** is a first earthquake that a larger one followed. A **placebo** is an earthquake that nothing followed, read over the same stretch of time as a foreshock. The **value rule** is how one number is taken from the many windows of a sequence.

**The claim.** Gulia & Wiemer (2019) [`contested`] report the light right for 95 % of sequences. Dascher-Cousineau, Lay & Brodsky (2020) [`single-study`] found it sensitive to the analyst's choices on one sequence; the authors replied, and it is not settled. The 95 % is 20 of 21: of 58 candidate sequences 29 have a value, 8 of those are yellow and left out, 18 are green, 3 red. Two of the red ones are the foreshocks, and they are the two case studies the method was built on. Our own pages said "95 % of 58 sequences"; that was wrong.

**Is 95 % more than knowing nothing?** On its own table, **by one row**. "Every sequence is a mainshock" scores 19 of 21 = 0.905 against 20 of 21 = 0.952. That rule never warns, though. Counting the two kinds equally (balanced accuracy), the method has 0.974 and the rule 0.5.

**What the procedure says when b never changes.** We ran it on 6,000 foreshock cases and 2,400 mainshock cases, each in eleven kinds of catalogue, over every choice the sources leave open. Four findings, for sequences with enough events for one full window:

1. **In a perfect catalogue the light is mostly yellow**: red for 6 to 7 in 100 of first earthquakes, green for 5 to 7 in 100. Whether a larger earthquake followed makes no difference to it. Two red rows of two, as published, came out in a perfect catalogue: 0.2 to 1 in 100. That is a point in the claim's favour.
2. **Red appears without any change of b when small aftershocks are missing just after the earthquake and the light is read early.** With the published curve for missing aftershocks that the method's own 2018 paper uses, the program's cut and a blind time of one hour, the light was red for 41 to 55 in 100 of first earthquakes that a larger one followed, and for 40 to 54 in 100 of those that nothing followed. Two red rows of two then came out, with the curve the method uses: 7 to 15 in 100 (in two of our three worlds fewer than 100 rows stand behind the figure); with a harsher curve of ours: 24 to 31 in 100; with the published effect planted: 62 to 73 in 100. An analyst who knew the true curve and cut above it would have had too few events left in most of these rows, so we cannot say what a careful analyst would have seen. The authors say themselves that a cut set too low gives a false red.
3. **Green after a mainshock turns on the value rule, which is not printed.** The authors' public program, for the two sequences it covers, takes the **largest** window. Taken that way the light was green for 61 to 72 in 100 of mainshocks in a perfect catalogue (published: 18 of 27, or 67 in 100), and the published green side came out, with no signal at all, 33 to 79 in 100. Taken as the **mean** of the windows, it was green for 8 to 9 in 100 and red for 5 to 7 in 100. The published green side then came out at most 3.9 × 10^-6 of the time with the program's cut, in every catalogue we tried, and at least 0.97 with the effect planted. (One kind of catalogue, a bent magnitude scale read with a careful cut, gave it up to 7 in 100; it turns foreshock rows green as well; § 5.4.) How the other 25 mainshocks were computed is not printed anywhere we could read.
4. **The whole table: 0.2 to 0.5 in 100 in a perfect catalogue, 2 to 7 in 100 with early aftershocks missing, both with the largest window.** With the mean it was never above 2.4 × 10^-7. With the effect planted it comes out 62 to 73 in 100, so the procedure does find a real change of the published size.

**So is the published result more than what no signal gives?** It depends on a fact we do not have. If the mainshock values are means, **the null does not reproduce the claim**: nothing we tried gives so many green rows, and that stands in the claim's favour. If they are largest windows, the green rows carry no information, and the result rests on two red rows from the two sequences the method was built on, read early in catalogues where early aftershocks are missing. In that reading a b that never changes scores 0.98 to 0.99 in plain accuracy, above the published 0.952, and 0.76 to 0.82 in balanced accuracy in a perfect catalogue, 0.95 to 0.98 with early aftershocks missing. With the mean it scores 0.55 to 0.6 and 0.51 to 0.55 balanced.

**How many new sequences would a fair test need?** The rule must be fixed beforehand and read at a fixed time. In our catalogues without a signal, first earthquakes that a larger one followed were red between 0.6 and 2.9 times as often (in odds) as the others, so a fair test asks for more than 3 times. If the light is as good as published (red for 9 in 10 foreshocks, 1 false alarm in 25), that takes **4 foreshock rows and 76 others**. If it is red for 3 in 4 with 1 false alarm in 10, 10 and 190. If it is red for half, 40 and 760. The method's own record has 2 usable foreshock rows in about 34 years in four regions: at that rate 4 rows are 68 years (19 to 561), unless past sequences that nobody has tuned on can be used, or more regions.

**What stays open because the sources are silent:** the value rule for mainshocks; why 29 of the 58 have no value; how long after and how far away a larger earthquake still counts (one green row of 1992 may be a third foreshock row; § 2.4); the blind time, which is the analyst's choice for each sequence; and the 2024 version with another estimator, which we could not open.

**What you have to decide.**

- **Accept [ADR-0112](adr/0112-traffic-light-null.md)?** It proposes that Rupture never quotes "95 %" for this method without "20 of 21, by one row over knowing nothing"; that a later test fixes the value rule, the blind time and the cut beforehand, uses placebo rows, and is judged by balanced accuracy and against odds of 3; and that nobody who took part here chooses its rules. Advised: yes.
- **Ask the authors one question?** How were the values of the 25 single mainshocks computed, and why do 29 candidates have none? It decides which line of finding 3 applies. Nobody has been contacted. Advised: yes, when the owner is ready to write.
- **Who may open the unread sources?** The 2018 supplement and the 2019 source-data files may answer the same question. They also show earthquakes of our reserved periods, so whoever reads them may not later choose rules for a real test. Both readers and both reviewers of the plan have already seen the method's results for six such earthquakes (§ 2.5).
- **Is a real test wanted at all?** Nothing is drafted or registered. § 9 lists what a registration would need.

---

## 2. The published procedure, and what it leaves open

### 2.1 What was read

Two readers worked apart: the session that led this study, and a second AI agent with a reading list compiled by a third. Both read the 2019 article with its Methods and table, the 2018 paper it builds on, the authors' 2020 application, the 2020 critique, the authors' Comment and the critics' Reply. The second reader also read the text of the authors' public program, taken out of its archive without fetching the earthquake catalogues stored beside it. Nothing was run and no row of a catalogue was read. The two records, the reading list and their comparison are in [the reading folder](../experiments/_traffic-light-null/reading/comparison.md).

Not opened, by either: the supplement of the 2018 paper, which may list the 58 sequences; any Extended Data of the 2019 article; its source-data files; the 2024 paper that replaces the estimator [`unverified`: abstract only]; the conference abstract on the method's 2016 to 2024 record [`unverified`]; van der Elst (2021); Rudolph & DeSalvio (2021).

### 2.2 The procedure in steps

1. An earthquake of magnitude 6 or more, on land, under a dense network.
2. Two candidate fault planes from the moment tensor, sized by a published relation, placed at the network's hypocentre. Keep the plane with more early events within 3 km (3 to 10 km in 2018). Those events are "the box".
3. The background: events in the box from a start date the analyst picks up to the earthquake.
4. Completeness: the fullest 0.1 magnitude bin plus 0.2, found again in every window; at least 50 events above it; b by maximum likelihood.
5. Reference b: windows of 250 background events (150 in 2018), moved one event at a time; the reference is the median of the series. With fewer than 250 events in the box, the 250 nearest events give one value.
6. Drop the first hours to days after the earthquake, a length the analyst picks for each event ("an expert's choice" in the Methods).
7. Windows of 400 events after that; b in each; the change against the reference in per cent.
8. Green at +10 % or more, red at −10 % or less, yellow between. The authors call the 10 % chosen "somewhat arbitrarily".
9. If a larger earthquake follows, start again on a new box around it.
10. Score: red is an alarm, green none, yellow is left out.

### 2.3 Where the text and the program differ, or the text is silent

| Point | The article's text | The public program, as read | What we ran |
|---|---|---|---|
| Reference | median of the window series | mean, rounded to 0.1, of a series that starts with windows of 50 events | both |
| Value between two large events | not said | one b over the whole period, from 50 events on | that |
| Value after the second event | not said | the **largest** of the window series, which starts with windows of 50 events | the largest, and the mean, median, first window and one b over the period |
| Value for the 25 single mainshocks | not said | no program for them | all of the above |
| Cut before the windows | one overall cut | period cut 0.2 higher than the background; a number set by hand after the second event | 0.2 higher, and the same; a "careful" variant for the hand-set number |
| Blind time | 3 days; 1 hour and 1 day | 3 days and 1 day; 0.05 days and 2 days | 1 hour, 12 hours, 3 days and the 2018 rule; 1, 2, 5 days and the rule |
| Limits | 10 % or more | strictly beyond 10 % | both |
| Linearity check | printed in 2018 with the condition reversed | drops a window whose b drifts with the cut-off | as the program has it, as a variant |
| What "a larger one followed" means | not defined | not in the program | within 100 days and 50 km |
| Why 29 of 58 have no value | not said | | not simulated |

The Comment and the Reply agree that the program cuts the period higher than the background and differ on whether that is the method or an error. The authors write that blind time and completeness are free parameters and that a completeness set too low gives a false red.

### 2.4 What counts as right, and what does not fit

- The 58 are the candidates of the 2018 paper. The table has 29 rows with a value: 18 green, 8 yellow, 3 red. Two rows are first events that a larger one followed, both red. One red row is a mainshock that nothing followed. Yellow is left out, so the score is 20 of 21.
- Two of the 18 green rows are the second events of those same two sequences. The 21 scored rows are not 21 independent sequences.
- **How long after, and how far away, a larger event still counts is not defined.** The two foreshock rows were followed after 28 hours and after 67 days, about 20 km away. Both readers recall, without having checked a source here, that one green row of 1992 was followed about two months later by a much larger earthquake about 30 km away. If that is right, a rule of "within 100 days and 50 km" makes it a third foreshock row, green, and the table scores 19 of 21.
- One yellow row carries a foreshock mark in the printed table and not in the table file of the authors' archive; it is probably a slip.
- The article's text gives two further drops, of 55 % and 68 %, for the second events' boxes before they struck. They are not in the table and do not match the b values printed on its figures.

### 2.5 Earthquakes of the project's reserved periods that were seen

California from 1998 and Nepal and Türkiye from 2022 are reserved for later tests. Both readers, and through the first reader's record the two reviewers of the plan, have seen what this method gave for Hector Mine 1999, San Simeon 2003, Parkfield 2004, El Mayor-Cucapah 2010 and both Ridgecrest earthquakes of 2019; the second reader also saw b values for the 2023 Kahramanmaraş earthquakes through a summarising tool. **None of them should choose the rule of a real test of this method on those earthquakes.** No value of theirs is written in this repository.

### 2.6 Has anybody published this null?

Not found in about 30 searches and two readings. Nearest: Li & Luo (2024, GJI 237:1554) [`single-study`; read by one reader through a summarising tool, figures unchecked] compare one b estimate for each of 1,000 synthetic aftershock lists with the true b and find it within 10 % for 58 % of them with the maximum-likelihood estimator. There is no estimated reference, no window, no foreshock label and no split into red and green. Lombardi (2022, GJI 232:1545) [`single-study`] calibrates the significance of b differences on simulated samples. Three items that might hold part of it could not be read. We do not claim to be first.

## 3. What is known before any simulation

**The table.** The method scores 20 of 21 = 0.952. "Every sequence is a mainshock", which knows nothing, scores 19 of 21 = 0.905 on the same rows. The method is ahead by one row. That rule never warns, so it finds neither foreshock row; in balanced accuracy, the mean of the share of foreshock rows called red and the share of mainshock rows called green, the method has 0.974 and the rule 0.5. With yellow rows counted as not recognised the method has 20 of 29 = 0.69 in plain accuracy and 0.83 in balanced accuracy, and the rule 27 of 29 = 0.93 and 0.5.

Against chance, 2 of 2 among 3 red rows in 21 is p = 0.014 (0.007 on all 29 rows), if the rule had been fixed before the two sequences were seen. It was not: the two red rows are the two case studies from which the same article builds the hypothesis.

**Noise alone.** With a constant b, a complete catalogue and a known cut, the ratio of two b estimates follows an F distribution whose degrees of freedom are twice the two counts. So the share of rows that noise colours is arithmetic:

| Events above the cut, after | Events above the cut, reference | Red | Green |
|---|---|---|---|
| 50 | 158 | 0.25 | 0.29 |
| 100 | 158 | 0.20 | 0.23 |
| 252 | 158 | 0.15 | 0.17 |
| 252 | 2,000 | 0.05 | 0.08 |
| 1,000 | 2,000 | 0.003 | 0.007 |

158 and 252 are about what windows of 250 and 400 events leave above their cut. At the method's own minimum sizes noise colours a third of rows. Everything below is therefore given by the number of events, and the words are given only for rows with at least one full window.

## 4. The null: what was simulated

The plan was committed before the code and rewritten after two agents attacked its first draft, one on the statistics and one as a defender of the published method ([what they found](../experiments/_traffic-light-null/plan-review.md)). Two amendments were committed before any judged batch.

**Sequences.** A case is one first earthquake of magnitude 6.0 to 7.4 and everything it triggers in 200 days, in one of three ETAS worlds with published parameter values (GA, GB, GC of [WAVEFORM_INDEX](WAVEFORM_INDEX.md) § 3). Events of magnitude 5 and more come from the batched simulator of [ADR-0083](adr/0083-batched-etas-simulator.md). Each gets small events down to magnitude 1 by the same law, which trigger nothing. **All magnitudes of a case follow one law with one b**, and nothing in the sequence knows what comes next.

**Labels.** A foreshock case (F) is one whose drawn magnitudes happened to include a larger event within 100 days and 50 km. A mainshock case (A) has none within 100 days. The larger event of a foreshock case is judged again after it struck (B), as the article does. Nothing is planted and nothing reweighted. Each mainshock case is also judged over the window of a foreshock case of the same magnitude, a **placebo row** (P): the window of a foreshock row, with nothing coming.

**Sizes of sequences.** The procedure looks only inside a box a few kilometres wide, and the sources print counts for few sequences. Each case keeps a share of its events drawn between 1 % and 100 %, so that every size occurs. Shares over all cases depend on that draw and are description only.

**What the catalogue shows**, all on the same cases:

| World | What differs from a perfect catalogue |
|---|---|
| W1 | nothing |
| W2a | early aftershocks missing, by the curve the 2018 paper itself uses (Helmstetter et al. 2006) |
| W2b | the same with the curve fitted in [COMPLETENESS_CURVE](COMPLETENESS_CURVE.md), harsher than the disturbance the authors report and used below its fitted range |
| W3 | magnitudes with an error of 0.1 |
| W4a, W4b | b differs between four patches of a box by about 10 % or 20 % and never changes in time; our construction, no published value |
| W5 | W2b, the error and the 10 % mix together |
| W6a | a magnitude scale that bends at 2 (after Staudenmaier et al. 2018 [`single-study`; seen in a search summary only]); size and place of the bend are ours |
| W6b | the bend with early aftershocks missing |
| PC | **positive control**: a perfect catalogue with the published changes planted, b × 0.85 between the two events and × 1.20 after a mainshock |
| PC2 | the planted changes with early aftershocks missing |

**The procedure** as § 2.2, over every combination of the open choices of § 2.3 (384 for a foreshock row, 768 for a mainshock row). Three **named settings** take their blind times from the three published applications: K (1 hour, 2 days), R (12 hours, 2 days), A (3 days, 1 day). Each is run in two **readings**, the text's and the program's, and in four variants: plain; with the linearity check; **careful**, where the period is cut at the world's true completeness level at the end of the blind time, as an analyst who looks at the data and knows the curve would; and both.

**How often a table like the published one comes out.** `P_F`: two foreshock rows both red, one with a gap of 12 hours to 3 days under K and one with a gap of 10 to 100 days under A, as the two published rows were. `P_M`: of 27 mainshock rows, at least 18 green and at most 1 red. `P_table` is their product. Words fixed beforehand: **reached** if the lower 95 % limit is at least 0.05; **rare** if the upper limit is below 0.05; **not found in what was tried** if it is below 0.001.

## 5. What the null shows

All marks fixed beforehand were met: K1 to K6 passed, K7 was applied, K8 was not needed after amendment 1 (§ 7). So the plan's fixed words are used. Every figure is a share or a chance in invented catalogues.

### 5.1 How often a table like the published one comes out

"Two of two red": one foreshock row with a gap of 12 hours to 3 days read with a blind time of 1 hour, and one with a gap of 10 to 100 days read with 3 days, as the two published rows were. "Green side": of 27 mainshock rows at least 18 green and at most 1 red, blind time 2 days. Plain variant: the cut as the program sets it, no linearity check. Limits in brackets.

| Skeleton | Catalogue | Two of two red (program's reading) | Green side, largest window | Green side, mean of windows | Whole table, largest window | Whole table, mean |
|---|---|---|---|---|---|---|
| GA | W1 | 0.0064 [0.0035, 0.01]: rare | 0.79 [0.67, 0.89]: reached | 2.3 × 10^-14 [2.4 × 10^-16, 1.5 × 10^-12]: not found in what was tried | 0.0051 [0.0027, 0.0085]: rare | 9.1 × 10^-17 [9.6 × 10^-19, 6.2 × 10^-15]: not found in what was tried |
| GA | W2a | 0.076 [0.054, 0.1]: reached | 0.9 [0.8, 0.96]: reached | 9.1 × 10^-11 [1.7 × 10^-12, 2.9 × 10^-9]: not found in what was tried | 0.068 [0.047, 0.091]: in between | 7.1 × 10^-12 [1.2 × 10^-13, 2.3 × 10^-10]: not found in what was tried |
| GA | W2b | 0.28 [0.22, 0.33]: reached | 0.73 [0.56, 0.86]: reached | 1.0 × 10^-12 [1.2 × 10^-14, 4.4 × 10^-11]: not found in what was tried | 0.2 [0.14, 0.26]: reached | 3.1 × 10^-13 [3.6 × 10^-15, 1.2 × 10^-11]: not found in what was tried |
| GA | W3 | 0.02 [0.012, 0.03]: rare | 0.44 [0.28, 0.63]: reached | 5.1 × 10^-10 [9.2 × 10^-12, 1.9 × 10^-8]: not found in what was tried | 0.0089 [0.0041, 0.016]: rare | 8.3 × 10^-12 [1.1 × 10^-13, 3.1 × 10^-10]: not found in what was tried |
| GA | W4a | 0.022 [0.015, 0.031]: rare | 0.65 [0.51, 0.78]: reached | 1.9 × 10^-10 [5.3 × 10^-12, 4.3 × 10^-9]: not found in what was tried | 0.014 [0.009, 0.021]: rare | 3.4 × 10^-12 [1.0 × 10^-13, 8.4 × 10^-11]: not found in what was tried |
| GA | W4b | 0.067 [0.051, 0.085]: reached | 0.25 [0.15, 0.39]: reached | 1.4 × 10^-7 [1.1 × 10^-8, 1.3 × 10^-6]: not found in what was tried | 0.017 [0.0093, 0.028]: rare | 8.1 × 10^-9 [6.3 × 10^-10, 7.7 × 10^-8]: not found in what was tried |
| GA | W5 | 0.3 [0.25, 0.36]: reached | 0.44 [0.28, 0.61]: reached | 2.2 × 10^-8 [1.1 × 10^-9, 3.2 × 10^-7]: not found in what was tried | 0.13 [0.081, 0.19]: reached | 6.9 × 10^-9 [3.5 × 10^-10, 9.5 × 10^-8]: not found in what was tried |
| GA | W6a | 0.0019 [6.2 × 10^-4, 0.0037]: rare | 0.95 [0.87, 0.98]: reached | 7.1 × 10^-8 [3.6 × 10^-9, 9.6 × 10^-7]: not found in what was tried | 0.0018 [5.8 × 10^-4, 0.0035]: rare | 1.1 × 10^-10 [4.7 × 10^-12, 1.5 × 10^-9]: not found in what was tried |
| GA | W6b | 0.021 [0.012, 0.032]: rare | 0.96 [0.9, 0.99]: reached | 1.3 × 10^-7 [6.9 × 10^-9, 2.1 × 10^-6]: not found in what was tried | 0.02 [0.012, 0.031]: rare | 3.0 × 10^-9 [1.5 × 10^-10, 4.4 × 10^-8]: not found in what was tried |
| GA | PC | 0.62 [0.57, 0.67]: reached | 1 [1, 1]: reached | 1 [0.99, 1]: reached | 0.62 [0.57, 0.67]: reached | 0.73 [0.68, 0.78]: reached |
| GA | PC2 | 0.68 [0.62, 0.74]: reached | 1 [1, 1]: reached | 1 [0.99, 1]: reached | 0.68 [0.62, 0.74]: reached | 0.72 [0.67, 0.78]: reached |
| GB | W1 | 0.0048 [0.0015, 0.0095]: rare | 0.33 [0.16, 0.56]: reached | 7.0 × 10^-14 [3.5 × 10^-17, 1.3 × 10^-11]: not found in what was tried | 0.0016 [4.1 × 10^-4, 0.0038]: rare | 1.3 × 10^-16 [2.3 × 10^-20, 2.1 × 10^-14]: not found in what was tried |
| GB | W2a | 0.15 [0.08, 0.23]: too few rows | 0.1 [0.021, 0.28]: in between | 6.2 × 10^-10 [6.6 × 10^-13, 7.2 × 10^-8]: not found in what was tried | 0.015 [0.0029, 0.047]: too few rows | 9.3 × 10^-11 [1.1 × 10^-13, 1.2 × 10^-8]: too few rows |
| GB | W2b | 0.25 [0.17, 0.33]: too few rows | 0.0093 [9.9 × 10^-4, 0.05]: rare | 2.1 × 10^-11 [1.2 × 10^-14, 4.5 × 10^-9]: not found in what was tried | 0.0023 [2.3 × 10^-4, 0.013]: too few rows | 4.9 × 10^-12 [2.7 × 10^-15, 1.1 × 10^-9]: too few rows |
| GB | W3 | 0.022 [0.0053, 0.049]: too few rows | 0.048 [0.0043, 0.23]: too few rows | 6.7 × 10^-10 [6.8 × 10^-14, 2.8 × 10^-7]: too few rows | 0.0011 [5.5 × 10^-5, 0.0064]: too few rows | 2.1 × 10^-11 [1.2 × 10^-15, 6.7 × 10^-9]: too few rows |
| GB | W4a | 0.017 [0.0084, 0.028]: rare | 0.16 [0.057, 0.34]: reached | 4.2 × 10^-12 [9.1 × 10^-15, 3.7 × 10^-10]: not found in what was tried | 0.0028 [7.8 × 10^-4, 0.0064]: rare | 5.9 × 10^-14 [1.0 × 10^-16, 5.8 × 10^-12]: not found in what was tried |
| GB | W4b | 0.045 [0.027, 0.065]: in between | 0.068 [0.023, 0.16]: in between | 1.0 × 10^-8 [1.7 × 10^-10, 2.8 × 10^-7]: not found in what was tried | 0.003 [8.0 × 10^-4, 0.0074]: rare | 4.0 × 10^-10 [7.1 × 10^-12, 1.0 × 10^-8]: not found in what was tried |
| GB | W5 | 0.27 [0.19, 0.37]: too few rows | 0.0097 [0.001, 0.049]: rare | 1.2 × 10^-10 [2.6 × 10^-13, 1.4 × 10^-8]: not found in what was tried | 0.0027 [2.7 × 10^-4, 0.014]: too few rows | 3.2 × 10^-11 [7.4 × 10^-14, 3.6 × 10^-9]: too few rows |
| GB | W6a | 3.6 × 10^-4 [0, 0.0016]: too few rows | 0.73 [0.45, 0.92]: reached | 2.4 × 10^-7 [1.6 × 10^-9, 1.2 × 10^-5]: not found in what was tried | 2.6 × 10^-4 [0, 0.0012]: too few rows | 0 [0, 0]: too few rows |
| GB | W6b | 0.083: too few rows | 0.93 [0.75, 0.99]: reached | 2.9 × 10^-6 [2.7 × 10^-8, 9.9 × 10^-5]: not found in what was tried | 0.077: too few rows | 2.4 × 10^-7: too few rows |
| GB | PC | 0.63 [0.55, 0.7]: reached | 1 [1, 1]: reached | 1 [1, 1]: reached | 0.63 [0.55, 0.7]: reached | 0.65 [0.58, 0.72]: reached |
| GB | PC2 | 0.76 [0.64, 0.86]: too few rows | 0.99 [0.91, 1]: reached | 0.97 [0.86, 1]: reached | 0.75 [0.62, 0.85]: too few rows | 0.77 [0.66, 0.85]: too few rows |
| GC | W1 | 0.01 [0.0052, 0.017]: rare | 0.39 [0.22, 0.59]: reached | 1.7 × 10^-13 [2.3 × 10^-16, 1.1 × 10^-11]: not found in what was tried | 0.0039 [0.0017, 0.0074]: rare | 9.9 × 10^-16 [1.2 × 10^-18, 6.6 × 10^-14]: not found in what was tried |
| GC | W2a | 0.078 [0.042, 0.12]: too few rows | 0.44 [0.23, 0.66]: reached | 2.0 × 10^-9 [1.1 × 10^-11, 1.0 × 10^-7]: not found in what was tried | 0.034 [0.014, 0.064]: too few rows | 1.4 × 10^-10 [7.0 × 10^-13, 7.0 × 10^-9]: too few rows |
| GC | W2b | 0.25 [0.18, 0.33]: too few rows | 0.08 [0.023, 0.2]: in between | 2.1 × 10^-11 [2.8 × 10^-14, 1.9 × 10^-9]: not found in what was tried | 0.02 [0.0057, 0.053]: too few rows | 5.8 × 10^-12 [7.4 × 10^-15, 5.3 × 10^-10]: too few rows |
| GC | W3 | 0.017 [0.0063, 0.035]: too few rows | 0.26 [0.085, 0.53]: reached | 2.2 × 10^-10 [8.8 × 10^-14, 4.4 × 10^-8]: not found in what was tried | 0.0045 [9.3 × 10^-4, 0.012]: too few rows | 3.8 × 10^-12 [1.5 × 10^-15, 9.6 × 10^-10]: too few rows |
| GC | W4a | 0.024 [0.014, 0.036]: rare | 0.21 [0.092, 0.37]: reached | 1.3 × 10^-9 [1.7 × 10^-11, 3.7 × 10^-8]: not found in what was tried | 0.0051 [0.002, 0.011]: rare | 2.8 × 10^-11 [3.9 × 10^-13, 8.1 × 10^-10]: not found in what was tried |
| GC | W4b | 0.058 [0.039, 0.08]: in between | 0.11 [0.044, 0.22]: in between | 1.2 × 10^-7 [4.1 × 10^-9, 1.7 × 10^-6]: not found in what was tried | 0.0064 [0.0024, 0.014]: rare | 6.6 × 10^-9 [2.3 × 10^-10, 9.8 × 10^-8]: not found in what was tried |
| GC | W5 | 0.25 [0.17, 0.32]: too few rows | 0.2 [0.081, 0.39]: reached | 2.9 × 10^-8 [3.6 × 10^-10, 7.3 × 10^-7]: not found in what was tried | 0.05 [0.019, 0.099]: too few rows | 7.3 × 10^-9 [8.8 × 10^-11, 1.8 × 10^-7]: too few rows |
| GC | W6a | 0.0023 [3.9 × 10^-4, 0.0052]: rare | 0.84 [0.65, 0.95]: reached | 6.6 × 10^-7 [1.4 × 10^-8, 1.3 × 10^-5]: not found in what was tried | 0.0019 [3.2 × 10^-4, 0.0043]: rare | 1.3 × 10^-9 [1.2 × 10^-11, 2.6 × 10^-8]: not found in what was tried |
| GC | W6b | 0.0053 [4.2 × 10^-4, 0.013]: too few rows | 0.89 [0.71, 0.97]: reached | 3.9 × 10^-6 [7.8 × 10^-8, 6.8 × 10^-5]: not found in what was tried | 0.0047 [3.8 × 10^-4, 0.011]: too few rows | 1.8 × 10^-8 [0, 3.4 × 10^-7]: too few rows |
| GC | PC | 0.67 [0.61, 0.73]: reached | 1 [1, 1]: reached | 1 [1, 1]: reached | 0.67 [0.61, 0.73]: reached | 0.67 [0.62, 0.73]: reached |
| GC | PC2 | 0.58 [0.49, 0.67]: too few rows | 1 [1, 1]: reached | 1 [1, 1]: reached | 0.58 [0.49, 0.67]: too few rows | 0.65 [0.56, 0.74]: too few rows |

Read by the plan's sentences:

- **Each side is reached, in different catalogues and under different readings.** The green side is reached with the largest window in the perfect catalogue of all three skeleton worlds, and in most other catalogues. With the mean of the windows it is **not found in what was tried**, in any null catalogue with the program's cut. The red side is **rare** in the perfect catalogue in all three worlds. It is **reached** with early aftershocks missing (W2a) in world GA; in GB and GC fewer than 100 rows stand behind it (**too few rows**; the figures are 0.15 and 0.078).
- **The whole table** with the largest window is **rare** in the perfect catalogue (0.0016 to 0.0051). With early aftershocks missing it is **in between** in GA (0.068) and has too few rows in GB and GC. It is **reached in the harshest worlds only**, W2b and W5 of GA (0.2 and 0.13), and that does not carry a headline alone. With the mean it is not found in what was tried, anywhere.
- **The published effect gives the table** 0.58 to 0.77 of the time (PC and PC2). That is the comparison for every figure above.
- **With the careful cut** (the period cut at the world's true completeness level at the end of the blind time) the red side of W2a, W2b, W5 and W6b has too few rows in every world: most rows lose their value. In GA's W2a the two-of-two figure is then 0.011 [0, 0.042], on fewer than 100 rows. The words for the red side with missing aftershocks therefore hold **only without the careful cut**.
- The linearity check changes none of these words (§ 5.4).

### 5.2 What one row looks like

Named setting K (blind time 1 hour for a first event, 2 days for a mainshock), plain, rows with at least one full window. F: first earthquakes that a larger one followed. P: placebo rows. M: mainshock rows, 25 that nothing followed for every 2 second events. The published table has 2 of 2 F rows red, and of 27 M rows 18 green (0.67), 8 yellow and 1 red (0.04).

| Skeleton | Catalogue | F red | F green | P red | M green, mean | M red, mean | M green, largest | M red, largest |
|---|---|---|---|---|---|---|---|---|
| GA | W1 | 0.061 [0.049, 0.074] | 0.055 | 0.061 [0.042, 0.082] | 0.078 [0.06, 0.1] | 0.061 | 0.72 [0.69, 0.75] | 0.005 |
| GA | W2a | 0.45 [0.41, 0.49] | 0.025 | 0.47 [0.41, 0.53] | 0.13 [0.1, 0.16] | 0.073 | 0.76 [0.72, 0.8] | 0.0062 |
| GA | W2b | 0.84 [0.81, 0.86] | 0 | 0.86 [0.82, 0.9] | 0.099 [0.077, 0.12] | 0.12 | 0.7 [0.66, 0.74] | 0.011 |
| GA | W3 | 0.12 [0.1, 0.15] | 0.14 | 0.12 [0.087, 0.16] | 0.14 [0.11, 0.18] | 0.11 | 0.63 [0.59, 0.68] | 0.0056 |
| GA | W4a | 0.14 [0.12, 0.16] | 0.11 | 0.14 [0.11, 0.17] | 0.14 [0.11, 0.16] | 0.13 | 0.69 [0.66, 0.73] | 0.018 |
| GA | W4b | 0.24 [0.22, 0.26] | 0.17 | 0.23 [0.19, 0.27] | 0.22 [0.18, 0.25] | 0.23 | 0.64 [0.6, 0.68] | 0.074 |
| GA | W5 | 0.79 [0.76, 0.82] | 0.017 | 0.8 [0.75, 0.85] | 0.19 [0.16, 0.22] | 0.19 | 0.65 [0.62, 0.7] | 0.036 |
| GA | W6a | 0.024 [0.015, 0.033] | 0.16 | 0.024 [0.01, 0.041] | 0.19 [0.16, 0.22] | 0.026 | 0.78 [0.75, 0.82] | 4.7 × 10^-5 |
| GA | W6b | 0.29 [0.25, 0.32] | 0.19 | 0.29 [0.23, 0.35] | 0.2 [0.16, 0.23] | 0.025 | 0.79 [0.75, 0.83] | 5.0 × 10^-5 |
| GA | PC | 0.84 [0.83, 0.86] | 7.2 × 10^-4 | 0.0019 [0, 0.0061] | 0.89 [0.87, 0.92] | 0.0016 | 0.98 [0.97, 0.99] | 0 |
| GA | PC2 | 0.92 [0.9, 0.94] | 0 | 0.031 [0.0093, 0.055] | 0.87 [0.84, 0.9] | 5.0 × 10^-5 | 0.98 [0.97, 0.99] | 0 |
| GB | W1 | 0.068 [0.049, 0.089] | 0.07 | 0.051 [0.024, 0.084] | 0.083 [0.054, 0.11] | 0.054 | 0.61 [0.55, 0.66] | 1.8 × 10^-4 |
| GB | W2a | 0.55 [0.48, 0.62] | 0 | 0.54 [0.42, 0.65] | 0.15 [0.098, 0.2] | 0.12 | 0.53 [0.46, 0.59] | 0.012 |
| GB | W2b | 0.78 [0.72, 0.83] | 0 | 0.69 [0.58, 0.79] | 0.12 [0.077, 0.17] | 0.15 | 0.42 [0.36, 0.49] | 0.0077 |
| GB | W3 | 0.11 [0.077, 0.15] | 0.16 | 0.1 [0.038, 0.17] | 0.15 [0.085, 0.21] | 0.12 | 0.49 [0.4, 0.58] | 0.03 |
| GB | W4a | 0.12 [0.096, 0.15] | 0.13 | 0.13 [0.084, 0.17] | 0.11 [0.076, 0.14] | 0.13 | 0.56 [0.5, 0.61] | 0.028 |
| GB | W4b | 0.2 [0.16, 0.23] | 0.2 | 0.23 [0.18, 0.29] | 0.18 [0.14, 0.22] | 0.23 | 0.54 [0.49, 0.59] | 0.091 |
| GB | W5 | 0.72 [0.66, 0.77] | 0.0042 | 0.64 [0.53, 0.75] | 0.14 [0.096, 0.19] | 0.23 | 0.43 [0.36, 0.5] | 0.048 |
| GB | W6a | 0.02 [0.0074, 0.034] | 0.14 | 0.0075 [0, 0.025] | 0.2 [0.15, 0.26] | 0.007 | 0.7 [0.64, 0.77] | 0 |
| GB | W6b | 0.39 [0.32, 0.46] | 0.096 | 0.33 [0.21, 0.44] | 0.24 [0.18, 0.3] | 0.021 | 0.77 [0.71, 0.83] | 0 |
| GB | PC | 0.81 [0.78, 0.84] | 0.0034 | 0 [0, 0] | 0.9 [0.87, 0.94] | 0 | 0.98 [0.96, 1] | 0 |
| GB | PC2 | 0.96 [0.93, 0.98] | 0 | 0.074 [0.015, 0.15] | 0.82 [0.76, 0.87] | 0.0061 | 0.97 [0.95, 0.99] | 0.006 |
| GC | W1 | 0.06 [0.044, 0.076] | 0.069 | 0.067 [0.041, 0.098] | 0.088 [0.06, 0.11] | 0.071 | 0.62 [0.58, 0.67] | 0.0054 |
| GC | W2a | 0.41 [0.35, 0.46] | 0.032 | 0.4 [0.31, 0.49] | 0.15 [0.11, 0.2] | 0.066 | 0.63 [0.58, 0.69] | 0.0043 |
| GC | W2b | 0.75 [0.71, 0.79] | 0.011 | 0.71 [0.64, 0.79] | 0.12 [0.08, 0.16] | 0.11 | 0.52 [0.46, 0.57] | 0.021 |
| GC | W3 | 0.11 [0.078, 0.14] | 0.12 | 0.081 [0.041, 0.13] | 0.13 [0.085, 0.19] | 0.072 | 0.59 [0.52, 0.65] | 0.0067 |
| GC | W4a | 0.13 [0.11, 0.15] | 0.11 | 0.14 [0.1, 0.19] | 0.15 [0.12, 0.19] | 0.11 | 0.58 [0.52, 0.62] | 0.017 |
| GC | W4b | 0.22 [0.19, 0.25] | 0.2 | 0.24 [0.2, 0.29] | 0.21 [0.17, 0.25] | 0.22 | 0.56 [0.51, 0.6] | 0.07 |
| GC | W5 | 0.7 [0.64, 0.74] | 0.032 | 0.65 [0.56, 0.73] | 0.19 [0.14, 0.23] | 0.14 | 0.57 [0.52, 0.62] | 0.021 |
| GC | W6a | 0.025 [0.013, 0.039] | 0.18 | 0.02 [0.0048, 0.041] | 0.22 [0.17, 0.26] | 0.017 | 0.73 [0.68, 0.78] | 2.3 × 10^-4 |
| GC | W6b | 0.18 [0.13, 0.22] | 0.16 | 0.15 [0.08, 0.23] | 0.24 [0.19, 0.3] | 0.031 | 0.75 [0.7, 0.8] | 0.0043 |
| GC | PC | 0.83 [0.8, 0.85] | 0 | 0 [0, 0] | 0.9 [0.87, 0.93] | 6.1 × 10^-5 | 0.99 [0.98, 1] | 0 |
| GC | PC2 | 0.9 [0.87, 0.93] | 0 | 0.033 [0, 0.077] | 0.89 [0.86, 0.93] | 9.4 × 10^-5 | 0.98 [0.96, 0.99] | 0 |

- **W1, nothing wrong with the catalogue.** F, P and M rows look alike with the mean: red and green each for 5 to 9 in 100, the rest yellow. That is what noise gives at these window sizes (§ 3). With the largest window, mainshock rows are green for 0.61 to 0.72 and almost never red, because the largest of many noisy windows is above the reference by more than 10 % most of the time.
- **W2a, W2b, W5, early aftershocks missing.** F rows are red for 0.41 to 0.84. So are the placebo rows. The window just after a large earthquake adds 0.32 to 0.38 to the red share of a row that nothing followed (P minus the ordinary mainshock row, W2a), so the red comes from reading early, not from what follows.
- **W3, W4a, W4b, magnitude error and a spatial mix.** Both colours become more frequent, about alike (0.07 to 0.24 each). Neither gives a table like the published one.
- **W6a, a bent magnitude scale.** Red becomes rarer (about 0.02) and green more frequent (0.14 to 0.19), for F rows as well. W6b adds missing aftershocks to it.
- **PC, PC2, the effect planted.** F rows are red for 0.81 to 0.96, mainshock rows green for 0.82 to 0.99, placebo rows red for at most 0.074.

### 5.3 Accuracy, the paper's way and balanced

Published: 20 of 21 = 0.952, balanced 0.974; with yellow counted as not recognised 20 of 29 = 0.69, balanced 0.83. The rule that knows nothing: 19 of 21 = 0.905, balanced 0.5. The null's figures are ratios of expected counts for 2 foreshock rows and 27 others, setting K, plain.

| Skeleton | Catalogue | Reading | Accuracy | Balanced | Accuracy, yellow counted | Balanced, yellow counted |
|---|---|---|---|---|---|---|
| GA | W1 | program | 0.99 [0.98, 0.99] | 0.82 [0.78, 0.85] | 0.68 [0.64, 0.71] | 0.4 [0.38, 0.42] |
| GA | W1 | text | 0.56 [0.46, 0.65] | 0.55 [0.48, 0.6] | 0.077 [0.06, 0.097] | 0.07 [0.058, 0.082] |
| GA | W2a | program | 0.99 [0.98, 1] | 0.98 [0.97, 0.99] | 0.74 [0.7, 0.77] | 0.6 [0.58, 0.63] |
| GA | W2a | text | 0.68 [0.61, 0.76] | 0.79 [0.75, 0.84] | 0.15 [0.12, 0.18] | 0.29 [0.26, 0.31] |
| GA | PC | program | 1 [1, 1] | 1 [1, 1] | 0.97 [0.96, 0.98] | 0.88 [0.87, 0.89] |
| GA | PC | text | 1 [0.99, 1] | 1 [1, 1] | 0.89 [0.87, 0.91] | 0.87 [0.85, 0.88] |
| GB | W1 | program | 0.99 [0.99, 0.99] | 0.77 [0.73, 0.82] | 0.57 [0.52, 0.62] | 0.35 [0.32, 0.38] |
| GB | W1 | text | 0.6 [0.46, 0.73] | 0.55 [0.46, 0.64] | 0.082 [0.054, 0.11] | 0.076 [0.059, 0.093] |
| GB | W2a | program | 0.98 [0.95, 1] | 0.98 [0.97, 1] | 0.53 [0.46, 0.59] | 0.54 [0.49, 0.59] |
| GB | W2a | text | 0.6 [0.48, 0.72] | 0.77 [0.7, 0.84] | 0.17 [0.13, 0.22] | 0.35 [0.31, 0.39] |
| GB | PC | program | 1 [1, 1] | 1 [1, 1] | 0.97 [0.95, 0.98] | 0.9 [0.88, 0.92] |
| GB | PC | text | 1 [1, 1] | 1 [0.99, 1] | 0.9 [0.86, 0.93] | 0.86 [0.84, 0.88] |
| GC | W1 | program | 0.98 [0.97, 0.99] | 0.76 [0.71, 0.8] | 0.58 [0.54, 0.63] | 0.35 [0.32, 0.37] |
| GC | W1 | text | 0.55 [0.43, 0.65] | 0.51 [0.43, 0.58] | 0.086 [0.06, 0.11] | 0.074 [0.057, 0.088] |
| GC | W2a | program | 0.99 [0.98, 1] | 0.95 [0.93, 0.98] | 0.62 [0.57, 0.67] | 0.53 [0.49, 0.56] |
| GC | W2a | text | 0.73 [0.62, 0.83] | 0.81 [0.75, 0.87] | 0.17 [0.13, 0.21] | 0.28 [0.25, 0.31] |
| GC | PC | program | 1 [1, 1] | 1 [1, 1] | 0.98 [0.97, 0.99] | 0.91 [0.9, 0.92] |
| GC | PC | text | 1 [1, 1] | 1 [1, 1] | 0.89 [0.87, 0.92] | 0.86 [0.84, 0.88] |

With the largest window, a catalogue without a signal scores 0.98 to 0.99 the paper's way: nearly every coloured row is a green mainshock, and foreshock rows are mostly yellow and left out. Plain accuracy cannot tell that from a working method. Balanced accuracy can: 0.76 to 0.82 in the perfect catalogue, against the published 0.974. With early aftershocks missing and a blind time of 1 hour it is 0.95 to 0.98, as high as the published figure. With the mean the null scores near one half on both.

### 5.4 The label, the other settings, the open choices

- **The label adds nothing in a perfect catalogue.** The red share of F rows minus that of placebo rows has limits that hold 0 in 17 of the 18 comparisons (three worlds, three settings, two readings) and is 0.042 [0.0027, 0.077] in the other. One in 18 is what chance gives.
- **With early aftershocks missing the label adds something, with no change of b.** In GA's W2a the F rows are redder than the placebo rows by 0.1 [0.049, 0.15] with a blind time of 12 hours and 0.089 [0.024, 0.15] with 3 days; In GB and GC the limits hold 0 (the largest is 0.1 [-0.0025, 0.19]). The plan named the route: a sequence that goes on to a larger earthquake is a more active one, each of its larger aftershocks hides small events again, and fewer small events read as a lower b. It is smaller here than it may be in a real catalogue, where small earthquakes trigger too.
- **The window after a large earthquake** adds 0.32 to 0.38 to the red share of a row that nothing followed, in W2a with a blind time of 1 hour. With 12 hours or 3 days the limits hold 0.
- **A bent scale with the careful cut turns everything green.** In W6b with the careful cut and the mean, the light was green for 0.44 to 0.51 of mainshock rows, and for 0.71 to 0.99 of foreshock rows too. The green side came out 0.014 to 0.073 at 2 days (rare in GA, in between in GC, too few rows in GB) and 0.38 at 1 day in GA. So a cut placed above a bend of the scale gives green after a mainshock without a change of b. It gives no red row. The size and place of the bend are ours, not a published value.
- **Over all open choices** (384 combinations for a foreshock row, 768 for a mainshock row) in the perfect catalogue, smallest to largest share among rows with a full window:

| Skeleton | F red | M green | M red |
|---|---|---|---|
| GA | 0 to 0.28 (median 0.095) | 0.056 to 0.89 (median 0.15) | 0.0026 to 0.24 (median 0.079) |
| GB | 0 to 0.29 (median 0.097) | 0.036 to 0.81 (median 0.15) | 0 to 0.25 (median 0.072) |
| GC | 0 to 0.23 (median 0.1) | 0.05 to 0.79 (median 0.15) | 1.7 × 10^-4 to 0.22 (median 0.083) |

  The largest green shares are the ones with the largest window.
- **The linearity check** removes at most 0.022 of the values in W1 to W5 and 0.12 to 0.24 in the bent-scale worlds. No word of § 5.1 changes with it.
- **Rows that have no value.** In the perfect catalogue with setting K, 0.29 to 0.68 of the judged foreshock rows have a full window; with early aftershocks missing 0.11 to 0.36. The published table has a value for 29 of 58. The shares depend on how many events we gave a sequence (§ 4), so they are description only.

## 6. A fair future test

A user in real time reads the colour at a fixed time and cannot wait to see what follows. So the comparison is the share of red among first earthquakes that a larger one later followed against the share among those that none followed, both read by one rule fixed beforehand.

**What no signal gives.** For 24 real-time rules (blind time 1 or 12 hours; read at 1, 3 or 10 days; two margins; two values), the odds ratio of red between the two kinds, over the rules with at least 100 rows on each side:

| Skeleton | Catalogue | Rules | Smallest | Median | Largest | Lower limit above 1 |
|---|---|---|---|---|---|---|
| GA | W1 | 24 | 0.71 | 1.15 | 1.79 | 4 |
| GA | W2a | 24 | 0.93 | 1.18 | 2.61 | 3 |
| GA | W2b | 24 | 0.62 | 1.23 | 1.50 | 4 |
| GA | W3 | 24 | 0.87 | 1.23 | 2.53 | 2 |
| GA | W4a | 24 | 1.00 | 1.18 | 1.44 | 1 |
| GA | W4b | 24 | 1.05 | 1.28 | 1.49 | 11 |
| GA | W5 | 24 | 0.91 | 1.30 | 1.69 | 10 |
| GA | W6a | 24 | 0.73 | 1.41 | 2.14 | 2 |
| GA | W6b | 24 | 0.70 | 1.31 | 3.14 | 4 |
| GA | PC | 24 | 141.42 | 534.08 | 3328.10 | 24 |
| GA | PC2 | 24 | 95.97 | 396.91 | 1638.29 | 24 |
| GB | W1 | 20 | 0.85 | 1.14 | 1.70 | 0 |
| GB | W2a | 4 | 0.80 | 0.85 | 0.87 | 0 |
| GB | W2b | 12 | 0.59 | 0.95 | 1.44 | 0 |
| GB | W3 | 8 | 0.65 | 0.78 | 1.04 | 0 |
| GB | W4a | 20 | 0.62 | 0.97 | 1.32 | 0 |
| GB | W4b | 20 | 0.64 | 0.80 | 1.22 | 0 |
| GB | W5 | 8 | 0.80 | 0.98 | 1.23 | 0 |
| GB | W6a | 16 | 0.39 | 1.14 | 6.30 | 1 |
| GB | W6b | 4 | 0.87 | 1.16 | 1.35 | 0 |
| GB | PC | 20 | 249.62 | 949.02 | 2125.29 | 20 |
| GB | PC2 | 4 | 80.53 | 169.48 | 362.19 | 4 |
| GC | W1 | 24 | 0.74 | 1.17 | 2.94 | 3 |
| GC | W2a | 12 | 1.51 | 1.86 | 2.32 | 7 |
| GC | W2b | 16 | 1.14 | 1.50 | 2.22 | 8 |
| GC | W3 | 16 | 1.29 | 1.68 | 2.26 | 4 |
| GC | W4a | 24 | 0.89 | 1.15 | 2.31 | 2 |
| GC | W4b | 24 | 0.84 | 1.00 | 1.64 | 1 |
| GC | W5 | 16 | 1.04 | 1.26 | 1.75 | 2 |
| GC | W6a | 20 | 1.06 | 2.41 | 15.18 | 8 |
| GC | W6b | 12 | 0.91 | 2.33 | 5.65 | 3 |
| GC | PC | 24 | 192.43 | 436.01 | 5015.72 | 24 |
| GC | PC2 | 12 | 50.23 | 527.06 | 1051.56 | 12 |

In W1 to W5 the ratio lies between 0.6 and 2.9. In the bent-scale worlds red is rare under many rules, and single rows move the ratio up to 15. A test against odds of 1 would therefore be passed by some catalogues without a signal. **A fair test asks for odds above 3**, and the authors may fairly ask for another bound once the rule is fixed.

**Foreshock rows needed for a power of 0.80**, with 19 other rows for each, exact conditional test, one-sided at 0.025. (30 others for each changes little; the evidence file has both.)

| True red share of foreshocks | False alarms | odds above 1 | above 2 | above 3 | above 5 | above 10 |
|---|---|---|---|---|---|---|
| 0.9 | 0.04 | 3 | 3 | 4 | 5 | 8 |
| 0.9 | 0.1 | 3 | 5 | 6 | 8 | 15 |
| 0.9 | 0.2 | 5 | 7 | 10 | 16 | 50 |
| 0.75 | 0.04 | 3 | 5 | 6 | 8 | 14 |
| 0.75 | 0.1 | 5 | 7 | 10 | 16 | 50 |
| 0.75 | 0.2 | 8 | 14 | 25 | 75 | more than 200 |
| 0.5 | 0.04 | 7 | 10 | 13 | 25 | 75 |
| 0.5 | 0.1 | 11 | 25 | 40 | 150 | more than 200 |
| 0.5 | 0.2 | 25 | 100 | more than 200 | more than 200 | more than 200 |

- As published (0.9 and 0.04), against odds of 3: **4 foreshock rows and 76 others**. At 0.75 and 0.1: 10 foreshock rows and 190 others. At 0.5 and 0.1: 40 foreshock rows and 760 others.
- **In years.** The method's own record has 2 usable foreshock rows in about 34 years in four regions, 17 years a row. So 4 foreshock rows are 68 years (19 to 561, from the exact interval of a count of 2), 10 are 170 years and 40 are 680 years. Read in real time at 1 day, 0.44 to 0.55 of our foreshock cases were still waiting for their larger earthquake, which roughly doubles these; there were 53 to 58 cases that nothing followed for each.
- **Not in the plan, plain arithmetic on published rates:** worldwide there are about 140 to 150 earthquakes of magnitude 6 or more a year, and 2 to 6 in 100 are followed by a larger one nearby within days (§ 10 of the comparison's sources). That is 3 to 9 foreshock cases a year, if every one had a network dense enough. The method's table has a value for half of its candidates in four well-instrumented regions, so the truth lies between "a year or two" and "longer than anyone will wait". We did not count networks.
- **Past sequences would do**, if nobody who chooses the rule has seen them through this method. That is the only way to a test in less than decades, and it is why § 2.5 matters.

**The mainshock side.** Rows needed to show a green share above the null's, by the null's share:

| True green share | null's 0.1 | 0.2 | 0.3 | 0.4 | 0.5 |
|---|---|---|---|---|---|
| 0.46 | 11 | 26 | 72 | none up to 500 | none up to 500 |
| 0.667 | 6 | 9 | 17 | 28 | 72 |
| 0.8 | 4 | 6 | 10 | 14 | 20 |

With the mean the null's green share is 0.078 to 0.24 (setting K, plain), and 6 to 17 mainshock rows would show the published 0.67. With the largest window the null's share is 0.42 to 0.79: in most catalogues at or above the published share, where no number of rows shows anything. **A test must fix the value rule as a mean, a median or one value over the period.**

This is arithmetic on simulated shares and published counts. It is not a registration and not a rule for a real test.

## 7. The marks, and what went differently

| Mark | Outcome |
|---|---|
| K1 slow reference | passed: a second program, written by another agent from the plan alone, agreed on every compared label, magnitude and colour of the stored cases and on every ratio |
| K2 constants | passed |
| K3 estimator | passed |
| K4 positive control | passed in all nine settings: median ratio of F rows 0.85 to 0.86, of mainshock rows 1.2; red and green shares 0.74 to 0.83 above the perfect catalogue's |
| K5 recount | passed: the second program recomputed all 67,973 figures of the evidence file and 1,388,797 for each skeleton world from the stored rows; none differed |
| K6 formula | passed |
| K7 enough rows | applied: 460 of 2112 headline cells say "too few rows" |
| K8 window step | not needed: no window is stepped |

- **Amendment 1**, before any judged batch: the first-built program took only every tenth window in long sequences. The reference's author showed that this moves the rounded reference and the largest window. Both programs now take a window at every event, and K8 has nothing left to test.
- **Amendment 2**, before any judged batch: the timing after amendment 1, and four readings the rehearsal settled (how K1's 30 rows are counted; that K5's limits are compared as description; no limits where a resample has no value; what the evidence file leaves out).
- **A rehearsal** of the whole chain ran on batches kept for development, at small size. Its figures are reported nowhere. The judging code was committed before a judged batch was drawn.
- **Cost**: 0.46 processor hours of a ceiling of 4. No cut of the plan was needed.
- **Limits of the recount**: the second program draws its own resamples. Of 1,924 limits compared, 1,562 lie within a fifth of the interval's width; the rest are very small, skewed chances. The figures themselves agree exactly.
- **Not in the plan**: the worldwide arithmetic of § 6, marked there.

## 8. What this does not say

- **Whether the traffic light works.** A world without a signal cannot show one. Where the null does not reproduce the claim, that is a point in its favour and not a proof.
- **What the authors did.** Their choices are made by eye for each sequence. A grid, three named settings and a careful variant stand in for that.
- **Which reading is theirs.** The public program covers the two case studies. If the 25 other mainshock values were computed in a way we did not try, our results do not apply to it.
- **Anything about the 2024 version** with another estimator, which we could not open, or about van der Elst (2021), who may already have shown part of this. We do not claim to be first.
- **Whether real catalogues** miss events as W2 does, err as W3 does, mix b as W4 does or bend as W6 does. Nothing was fitted to a sequence. W2b, W4b and W5 are harsher than anything we have a published value for.
- **Selection by b, the 3 km box, the choice of plane, the start date of the background, a catalogue still being revised, first earthquakes inside an active sequence.** None is simulated. "Not found" does not cover them.
- **A careful analyst.** With the cut at the true completeness level most early rows have no value, and we have too few rows to say what remains.
- **Sequences of other sizes.** Every case keeps a share of its events drawn between 1 % and 100 %; shares over all cases depend on that draw.

## 9. What a registration for real data would need

None is drafted. One would need, fixed before any catalogue is opened:

1. **The rule, whole**: blind time, windows, the cut, the reference and the value rule (a mean, a median or one value; not the largest window), chosen by someone who has not seen this method's results for the earthquakes to be scored. Every agent of this session and both reviewers of its plan are out (§ 2.5).
2. **The definition of "a larger one followed"**: how much larger, how long after, how far away.
3. **The reading time**, fixed, and what is done with a sequence whose larger earthquake comes before it.
4. **The list of sequences** by a rule that does not look at b, including those without a value, and what is reported for them.
5. **Placebo rows**: earthquakes that nothing followed, read over the windows of the foreshock rows.
6. **The score**: the odds ratio of red against a bound of at least 3, and balanced accuracy beside plain accuracy, with yellow counted.
7. **The catalogue as it stood at the reading time**, not as revised later ([ADR-0064](adr/0064-data-vintage-and-the-second-clock.md)), because the missing early aftershocks are what finding 2 turns on.
8. **The authors' agreement** on the rule, or their own automated version of 2024, which we could not open.
9. **A null like this one** run with that exact rule before the result is read.

## 10. Files

- [Plan](../experiments/_traffic-light-null/plan.md), committed before the code; [what two agents found in its first draft](../experiments/_traffic-light-null/plan-review.md); [formats](../experiments/_traffic-light-null/formats.md) and [the stored cases](../experiments/_traffic-light-null/formats-k1.md); [amendment 1](../experiments/_traffic-light-null/amendment-1.md); [amendment 2](../experiments/_traffic-light-null/amendment-2.md).
- [The two readings compared](../experiments/_traffic-light-null/reading/comparison.md), with [reader A](../experiments/_traffic-light-null/reading/reader-a.md), [reader B](../experiments/_traffic-light-null/reading/reader-b.md) and [the reading list](../experiments/_traffic-light-null/reading/sources.md).
- Code: `src/rupture/pipelines/traffic_light_null.py` (the study), `src/rupture/pipelines/traffic_light_null_judge.py` (the judge), `experiments/_traffic-light-null/check_reference.py` (the second program; numpy and scipy only). No command of `rupture` calls them, and no gate or CI job was added.
- Evidence: [`docs/evidence/traffic_light_null.json`](evidence/traffic_light_null.json); beside the plan `counts.npz`, `named.npz`, `check.json` and `program-check.json`. `python -m rupture.pipelines.traffic_light_null_judge tables --evidence docs/evidence/traffic_light_null.json` prints every table.
- `tests/unit/pipelines/test_traffic_light_null_evidence.py` holds this page to the evidence file.
- [What the reviewers of the result found](../experiments/_traffic-light-null/result-review.md).
