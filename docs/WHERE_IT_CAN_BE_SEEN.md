# Where could a clear yes or no about predictability be seen? A search by cases, 2027-01-02

**Status: proposed, with [ADR-0118](adr/0118-search-by-cases.md). Nothing here is decided, registered or run.** It rests on published papers, abstracts, printed counts and arithmetic on committed values.
No earthquake catalogue, event list or waveform was downloaded or opened, and no earthquake was counted. No seismologist or statistician has read it.

## The first page

**What was looked for.** The [review of 2026-12-31](PROGRAMME_REVIEW.md) started from this project's own lines of work and found that none could give a clear answer on real earthquakes. It said of itself that it was timid. This search started from the other end. It asked **where in the world's records there are many independent cases and a test that can be trusted**, so that a yes or a no about predictability would be believed, whoever's idea it is. Six agents searched apart: dense catalogues of small earthquakes; sequences and swarms; repeating earthquakes; earthquakes caused by injection, volcanoes, ice, mines and the laboratory; forecasts that were published before the events and never fairly scored; and other fields. The plan and the list of what is already closed were committed before anybody searched.

**The answer: no experiment that could be a go was found.** Twenty-nine candidates came back. Six were worth arguing over. **None meets the seven conditions fixed beforehand, and none is one change away from meeting them.**

**One gap is the same for all six: nobody has printed how many independent cases there are.** It is not the only gap in any of them. Papers print how many earthquakes there were, or how many cases in the years their authors used. This search was not allowed to count earthquakes itself. So "missing" does not mean "few": for the world map and the aftershock table (K1 and K4 in § 3) printed figures suggest that there may be enough, while for K2 and K3 what is printed points to too few. Nobody can say for certain today.

**The nearest candidate** is a check of the standard aftershock table of the US Geological Survey, which was fitted to sequences up to 2014: *after the first earthquake of magnitude 6 or more in a cluster, does one as large or larger follow within ten days as often as the table says?* There would be roughly a thousand later sequences (arithmetic on a printed yearly figure, not a count), and the test is a simple one. But it was the only candidate that was attacked, and the attack found four things open where the judge had found two (§ 4). It is the nearest by the judge's scores; the order is not firm.

**What we would do next**

| | What | What a yes commits the owner to |
|---|---|---|
| 1 | **Accept the additions to the review's rule** ([ADR-0118](adr/0118-search-by-cases.md)): count independent cases first; halve a published effect before sizing; name the use before the size is known; have a second program recalculate; and allow a *blind count*, which prints only "enough" or "not enough" | Nothing runs. Later reviews are written this way. Each blind count still needs its own yes |
| 2 | **On invented catalogues only: would the check of the aftershock table mislead?** The table leaves out sequences that were followed by something larger, and sequences in one region are alike. Both could produce a yes with nothing unusual in nature | Nothing. It touches no earthquake and needs no yes. We guess a few processor hours and some code. It may end the candidate |
| 3 | **Only if 2 passes: one blind count** of the later sequences, under a rule committed beforehand, together with one sentence from the owner: "if the table is low by a factor of 2 we change ..., and if not we ..." | A script reads the time, place, depth and magnitude of earthquakes of magnitude 6 or more since 2016, outside the reserved regions, and prints only "enough" or "not enough". Nothing is scored. Any "not enough" stops the candidate |

A yes to the experiment itself would be a later and separate question. It would spend the sequences since 2016 on this one question, and bind the project to publish either answer.

**What each answer would show.** *Yes:* larger earthquakes follow more often than the table says. That corrects a published probability; by itself it does not show that earthquakes can be foreseen, because the table may simply be low (§ 4). *No:* the chance is not more than twice what the table says, which also limits how much any foreshock signal could be hiding in the average; the test does not look for a table that is too high. *Not settled:* neither can be said, and the sequences are spent.

**What was searched without finding anything nearer** is in § 2 and § 5. In short: the best test (does a recognised cluster grow?) has too few long clusters in print; the largest published effects are in the laboratory and on one volcano, and say nothing about tectonic earthquakes; the claim with the most at stake (the world is quieter, or busier, after a very large earthquake) has three published answers that disagree and too few new very large earthquakes to repeat any of them.

**What the owner has to decide** is one question, not urgent: § 9.

**What is weak here.** The search read abstracts and open copies, and 64 sources could not be opened. The best case for going ahead was argued only lightly (§ 6). All agents are the same kind of model. One mark failed: a second program found three wrong figures in ours, which are corrected (§ 7).

## 1. How this search was built

The committed [plan](../experiments/_where-it-can-be-seen/plan.md) keeps the review's rule of 3.92 nats † and its formulas, and changes six things:

- **The best case can only rule out.** A go needs the power of the test that would be run.
- **The effect is shrunk.** A published effect is sized at the lower end of its printed interval or at half its excess, whichever is smaller, because first reports run high.
- **The count is the pessimistic one.** All earthquakes of one sequence, swarm or injection episode are one case. Calendar windows are not cases. A count that is not in print is written "missing".
- **A no must say something.** The size must also let a no rule out the published effect four times in five.
- **A bound can be the aim.** Where nothing is published over the strongest plain opponent, a candidate can still be a go if a use names the size worth knowing about and the test would find it.
- **Three claims are three tests.**

**A go needed all seven**: (1) an effect with a source, or a bound with a named threshold; (2) a test that is exact by construction, or whose error rate is shown; (3) enough independent cases, recalculated by a second program; (4) open data under 5 GB, none reserved; (5) a use, meaning that a yes and a no lead to different actions ([ADR-0114](adr/0114-sequence-go-or-stop.md)); (6) not already done with a fair opponent; (7) a control for the likeliest way it fools us. One condition open with one named mend is a *wait*. Two or more with no single mend is a *stop*.

What was closed before the search, and why, is in [closed.md](../experiments/_where-it-can-be-seen/closed.md): 30 rows, so that nothing closed comes back under a new name.

Figures marked † are printed by [`docs/evidence/where_it_can_be_seen_power.py`](evidence/where_it_can_be_seen_power.py) and a test holds this page to them. **R** marks a figure that rests on reserved earthquakes (California from 2007, and the Nepal and Türkiye windows). "Needs" means the smallest number of independent cases from which the exact test finds the effect four times in five, for that number and the 49 after it.

## 2. What was searched

| Search | Where cases might be many or independent | Records | Of those, stop | Sources opened | Could not be opened |
|---|---|---|---|---|---|
| S1 | Dense catalogues of small earthquakes: where and how, not when | 5 | 2 | 19 | 8 |
| S2 | Many sequences and swarms, each one a case | 5 | 1 | 27 | 12 |
| S3 | Repeating earthquakes and other near-clocks | 4 | 1 | 27 | 12 |
| S4 | Injection, mines, volcanoes, ice, the laboratory | 5 | 2 | 24 | 10 |
| S5 | Forecasts published before the events and never fairly scored | 5 | 3 | 26 | 13 |
| S6 | Other fields and outside forcing; questions other than rate | 5 | 2 | 25 | 9 |
| | | **29** | **11** | **148** | **64** |

The searchers ran 244 queries, and 52 of them found nothing. They considered and dropped 55 further ideas, each with its reason. The whole record is in [search.md](../experiments/_where-it-can-be-seen/search.md), and the 29 candidate records with their quotations in [candidates.md](../experiments/_where-it-can-be-seen/candidates.md).

By the searchers' own reading none of the 29 was a go: 11 were stop and 18 wait, three of those as checks of our tools on systems that are not tectonic earthquakes.

**What could not be opened** is listed source by source in the search record. The ones that matter most:

- **Bayona et al. (2021), Table 3, and the paper that prints 651 earthquakes**: the publisher's site refused the checking agent and the author. These two figures decide K1. *Corrected in review:* the site answered later the same day, and the values are as quoted (§ 8).
- **Page & van der Elst (2022)** in full: refused. It decides the size of K6.
- **Dascher-Cousineau et al. (2020)**, **Grimm et al. (2022, 2024)** and **van der Elst & Shaw (2015)** in full: refused, not answered, or not found in an open copy.
- **Conference abstracts of the European Geosciences Union**: the site was closed until about 2027-01-06.
- **Left closed on purpose**, as data supplements: those of Page et al. (2016), Uchida et al. (2016), Li et al. (2026), Verdon & Eisner (2024) and two others. The supplement of Lippiello et al. (2025), doi 10.1016/j.eqrea.2026.100457 and the two sources of the traffic light were not opened either ([HANDOVER](HANDOVER.md), decisions 19, 25 and 27).

## 3. The short list

Six candidates were argued over. Each has a test that is exact if its cases are independent (for some of them more has to hold: § 4 and § 5), and needs no reserved earthquake. The full brief is [shortlist.md](../experiments/_where-it-can-be-seen/shortlist.md).

| | The question | Needs † | Independent cases in print | What else is open |
|---|---|---|---|---|
| **K4** | After a first M ≥ 6, does an equal or larger earthquake follow within ten days as often as the standard table says? | For a factor of 2: 392, 234 or 159 sequences where the chance is 3, 5 or 7 %; 822 where it is 1.5 %. For a no: 428, 255, 172; 903 | **Missing** for the years after the table. The table itself rests on 2,100 sequences of 1990 to 2014 | § 4 |
| **K1** | Does a world map frozen in 2014, which blends ground strain with past earthquakes, say better where M ≥ 6 falls than past earthquakes alone? | 121 cases if a two-way split keeps half of the published gain, 240 for a quarter, 585 for a tenth (at the shrunk 0.07 nats an event) | **Missing**. About 100 to 160 earthquakes of M ≥ 6 a year are printed (events, in a table whose source is not named) **R** in part | Against the published opponent the answer is largely visible already; against a fairer one, a yes would show a better map and not that strain is the reason |
| **K2** | Is the rest of the world busier, quieter or unchanged in the days after a large earthquake? | To repeat the "quieter" claim: 120 new sources of M ≥ 7.5, or 405 at the shrunk size. For a rate ratio of 1.15: 34 windows if counts were Poisson, 234 at the scatter printed for two-day world counts | **Missing**. About 16 sources of M ≥ 7.5 since the claim (a guess from a yearly average), which gives a power of 0.15 to 0.18 | The shifting test may itself make the world look quieter; the larger sizing is approximate |
| **K6** | Do aftershocks fall where earthquakes fell before, at the same distance from the mainshock? | 54 families at a share of 0.70, 134 at 0.625, 210 at 0.60 | **Missing**. One Japanese study prints 17,700 families, at most 296 of them with a mainshock of M ≥ 4 | No size on the test's own scale, no threshold, and location errors that can imitate the effect. The published effect is Californian **R** in part |
| **K3** | Once a cluster is recognised, do its next earthquakes grow? | 210 clusters for a share of 0.60, 97 for 0.65, 77 for 0.67 | **Missing**. Printed swarms hold 7.5 earthquakes on average; few could have ten more after being recognised | Its searcher doubts the use: a no leaves practice as it is |
| **K5** | Does the plain magnitude law overestimate the largest earthquake still to come in an injection sequence? | 23 sequences for half a magnitude unit, 70 for a quarter | **Missing**: sequences outside the 38 already used, chosen without looking at their largest event | Licences unchecked; the threshold was borrowed from the opposite error; this project has no induced arm |

The checks changed several records before the judging ([checks.md](../experiments/_where-it-can-be-seen/checks.md)). Of 45 quotations, 38 stood word for word, 4 in substance, one did not say what its record said (a count of 1,417 that is not a count of sources), and two could not be opened. All six counts of independent cases came back "missing" from an agent that saw only the quotations.

**One thing was found that the searchers had missed.** For K1, the first author's own page prints yearly scores up to 2023. The frozen map is ahead of a map of past earthquakes alone in each of ten years, by 0.01 to 0.27 bits an earthquake. It is informal, gives no counts and says nothing on clustering, so it is a description. It does mean that much of a yes against that opponent can already be seen.

## 4. The nearest candidate, and why it is not a go

**The question.** The US Geological Survey's generic aftershock table (Page et al. 2016) gives, for each of 15 tectonic regions, how productive a sequence is expected to be. This repository holds a copy of it. From one row one can work out the chance that an earthquake at least as large as the first follows within ten days: 6.4 % in subduction zones, 7.4 % in shallow continental crust and 1.5 % at oceanic boundaries, for a first earthquake of magnitude 6 †. Those figures are **this repository's reading of the table**, not a number its authors print.

**The test.** Each later sequence has a chance fixed by the frozen table. The number of sequences in which a larger earthquake did follow is compared with those chances by an exact calculation. The first earthquake of M ≥ 6 in a cluster opens the case, so nothing is called a mainshock with hindsight.

**What was found open**, after three advocates, a judge and an attack ([judging.md](../experiments/_where-it-can-be-seen/judging.md)):

| Condition | State | Why |
|---|---|---|
| 1 Effect or bound | Met only if the owner accepts a threshold of a factor of 2 | Nothing is published on the size of an error. And the reference has to be fixed first: the same row gives 2.0 % at the table's mean productivity, 4.6 % at its most likely one and 6.4 % averaged over its spread †. The USGS code describes the last |
| 2 Trusted test | **Not shown** | Productivity goes with the tectonic zone, so sequences in one zone are not independent tosses. A published study says that the many twin earthquakes of the Solomon Islands "may be explained simply by a high regional aftershock rate" and earthquake density |
| 3 Enough cases | **Not shown** | The count is missing. At the earlier 84 sequences a year there would be about 900 to 1,000. That is enough if the chance is 3 % or more, and leaves nothing to spare if most cases are oceanic: 822 for a yes, 903 for a no † |
| 4 Data | Met | The public catalogue is a few megabytes. The table that assigns places to regions is in the USGS code under CC0 (658 kB; its description was read, the file was not opened) |
| 5 Use | **Not settled** | The use its searcher named does not match our code: the aftershock service takes only a level from the table. The use the judge put in its place was written after the size was known. The plan leaves that to the owner |
| 6 Not done before | **Not shown** | It is a repeat. Felzer, Abercrombie & Ekström (2004) found in two global catalogues that such rates are "consistent with what would be predicted by the Gutenberg–Richter relationship with b = 1". We did not establish whether that result has been repeated |
| 7 Control | Met, and it has to carry a lot | See below |

**Why a yes would be doubted.** The table was fitted to mainshocks that had no larger earthquake in the ten days after. So the sequences that answer "yes" to our question were left out of it. If the table's own model were the whole truth, that alone would make the real chance higher than the table's by a factor of 1.44 in subduction zones, 1.49 in shallow continental crust and 1.16 at oceanic boundaries †. This is arithmetic on the table's model and not a simulation. **It depends strongly on where the table's range of productivity is cut off**, here at the upper edge that the USGS code uses: for subduction zones, moving that edge down or up by 0.3 gives 1.23 or 1.89 (recalculated in review). Read it as "low, by an amount we do not know", not as a correction.

At these values a threshold of 2 against the table as printed is only about 1.4 against a fair reference (1.7 at oceanic boundaries). A factor of 1.41 above the uncorrected table is hard to see: it would need 1,859, 1,084 or 763 sequences †. Against the corrected, higher chance fewer are needed, about 1,400, 820 or 560 (recalculated in review), so whether the test can see it depends on how the sequences are spread over the regions. An earlier version of this page said that it cannot.

> **Note, 2027-01-02** ([LARGER_AFTERSHOCK_CHANCE](LARGER_AFTERSHOCK_CHANCE.md), [ADR-0120](adr/0120-larger-aftershock-chance.md), proposed; SYNTHETIC, no earthquake read or counted). Steps 1 and 2 below have been worked through. The factors 1.44, 1.49 and 1.16 count an equal earthquake as left out of the table; the paper's rule left out only a larger one, which gives 1.32 for a subduction M 6.0 and 1.22 over the mix of regions. One test passed the marks of that work, and fails in made-up worlds where zones are not independent of each other. With half of productivity tied to the zone it needs two to four times the 234 sequences of § 3. Secondary aftershocks and early missing earthquakes were not simulated, and no upper limit was computed. The advice there is not to ask for step 4.

**So the order of steps matters**, and the count comes last:

1. **Fix the reading of the reference** and read Page et al. (2016) and Felzer et al. (2004) in full. No yes is needed.
2. **The null on SYNTHETIC catalogues.** Worlds in which the plain magnitude law is the whole truth, with productivity tied to zone, with secondary aftershocks, rounding and early missing earthquakes, and with the table refitted by its authors' own selection rule. The whole procedure must say yes in at most 2.5 % of them, find a planted factor of 2 in at least 80 %, and with nothing planted give an upper limit below 2 in at least 80 %. No yes is needed, and it may end the candidate.
3. **The owner's sentence on the use**, written before any count.
4. **One blind count**, as [ADR-0118](adr/0118-search-by-cases.md) describes it: the rule is committed first; the script prints "enough" or "not enough", for a yes and for a no, for all cases and for one case per zone; it prints nothing about what followed any case; "not enough" stops the candidate with no second rule.

**The one change** the question of this search asks for is therefore step 4 with step 3: the owner's yes to a blind count, with a use. It would make K4 a draft to put to the owner only if the count says "enough" and step 2 has passed. We do not claim more than that.

No draft protocol was written, because the plan asks for one only for a winner.

## 5. The others, and what would bring each back

- **K1, the frozen world map.** The advocate who was free to choose picked this one. The judge stopped it as argued: against a fairer opponent than the published one, the exact test shows only that the opponent's map is wrong somewhere, and every map is. Crediting ground strain needs a second comparison that has no exact test. *What would bring it back:* the question is narrowed to the published opponent, whose answer is largely visible, or a valid test for "strain is the reason" is written.
- **K2, the world after a very large earthquake.** Three published answers disagree: busier, unchanged, quieter. Repeating the newest needs 120 new earthquakes of M ≥ 7.5 where about 16 have happened †; at about four a year the rest take more than twenty years. *What would bring it back:* a printed scatter of *remote* counts well below the 7 printed for world counts, which would make the other form of the test, by windows, affordable.
- **K6, where aftershocks fall.** The judge gave it the best use on the list: this repository's models assume round aftershock zones. It has no size on the test's scale. *What would bring it back:* Page & van der Elst (2022) read in full, and a threshold named from it.
- **K3, growth inside a cluster.** The cleanest test on the list: if magnitudes do not depend on the past, each cluster is a fair coin. Printed clusters are too short, and an earlier study of 266 subduction swarms reports that the largest earthquake comes no later than any other (seen in a search summary only). *What would bring it back:* a printed count of clusters with ten further earthquakes after they are recognised, of at least 97 †, and a use.
- **K5, the largest earthquake under injection.** It needs only 23 sequences †, but they must be ones nobody has used, with open licences, chosen blind. *What would bring it back:* this project deciding that it wants an induced arm at all.
- **Repeating earthquakes** stay parked (rows 19 and 20 of the closed list): the searcher found no reason to reopen them.
- **Checks of our tools** on the 62 collapses of Kīlauea in 2018, on laboratory slip and on icequakes under one ice stream: each waits for a second system or a list of runs, and none says anything about tectonic earthquakes.

## 6. The judging in short

Two advocates each argued for a different candidate and a third for "nothing yet"; none saw the others. All three asked for the same ruling: not a go. A fourth agent ruled on the seven conditions and scored on weights fixed in the plan:

| Candidate | Conditions not met or not shown | Total of 100 |
|---|---|---|
| K4(a) | 2 | 60.5 |
| K6 | 4 | 51 |
| K1 | 2 | 48 |
| K2 | 2 | 44 |

A fifth agent attacked the result. It made ten findings; the author accepted eight, one in part, and could not act on the tenth (a paper that the site refused). The plan had asked this agent for the best case for going ahead; most of its findings went the other way, so "none found" itself was attacked only lightly. **The author departs from the judge** on four conditions for K4 and on calling it a wait (§ 4). The attack was made on K4 only, so the author did not re-rank K1 and K2 on uneven scrutiny. By the author's own count, four open conditions, the plan's rule would put K1 or K2 ahead: K4 is "nearest" only by the judge's count. K3 and K5 were not ruled on or scored by the judge; that they fail is the reading of the third advocate and the author.

## 7. The power program and its marks

The marks were fixed in the plan before any figure existed.

| Mark | What it checks | Result |
|---|---|---|
| W1 | The program returns the review's committed smallest gain for 150 targets, 1.482 † | met |
| W2 | The sign test agrees with a direct sum over all outcomes, and its false-yes rate is at most 2.5 % (the largest is 2.07 % †) | met |
| W3 | The chance that a no rules out an effect agrees with a direct search over all outcomes | met |
| W4 | The discount for clustered cases returns all of them when they are unrelated and one per cluster when they are copies | met |
| W5 | The review's own function, imported, returns its committed 0.74 † | met |
| **W6** | **A second agent's own program agrees on every figure** | **failed** |

**W6 failed.** The second program, written without sight of ours, agreed on 49 of 52 figures. Three of ours were wrong: 545, 3,176 and 1,143 where 392, 1,859 and 1,084 are right †. Our search for the number of cases started too high where the chance is small. The program is corrected and all 52 now agree; the mark stays failed, because it was. Both programs and their output are committed ([recount](../experiments/_where-it-can-be-seen/recount/)).

**Added after the recount, and not among its 52 figures**: the table's three readings, the arithmetic of its selection, the scatter of 7 for K2, and the two figures at a chance of 1.5 %. The author ran the second agent's functions on those last two, and they agree. In review, two programs written apart from ours recalculated the readings, the selection and the 1.5 % figures, and agree.

The sizing of K2 by windows and of the regional split of K4 uses an approximation and could not have carried a go.

## 8. What the author read in the source, and what not

The brief asked that the source of every figure that decides a verdict be checked in the text itself.

| Figure | Read by the author? |
|---|---|
| Yearly scores of the frozen map, 2014 to 2023 | Yes, on the first author's page |
| "2100 sequences with Mmain ≥ 6", 1990 to 2014, and the rule that leaves out mainshocks followed by a larger earthquake within ten days (Page et al. 2016) | Yes |
| The table's values | Yes, in this repository's committed copy; not compared again with the USGS file |
| 0.194, 0.078 and 193 sources of M ≥ 7.5 (Zhang et al., preprint version 1) | Yes |
| Mean 7.013 and variance 48.92 of two-day world counts (Kagan 2016, Table 3) | Yes |
| "out of over 100", 38 sequences, 18 rejections, 29 field catalogues (Li et al. 2026) | Yes |
| 453 swarms, 206 and 94 at stricter levels (Nishikawa's thesis) | Yes |
| The abstract of Felzer et al. (2004) | Yes, at its index page; not the paper |
| The licence and description of the USGS region table | Yes; the file was not opened |
| **0.14 nats an event (0.09 to 0.22), and 651 earthquakes** (K1) | **Not by the author: the site refused.** Read in review on the same day, at [Bayona et al. (2021)](https://academic.oup.com/gji/article/224/3/1945/5996192), Table 3 (through a reading tool, not word for word), and [Khawaja et al. (2023)](https://academic.oup.com/gji/article/233/3/2053/7000831), § 2.2. Both are as quoted |
| The size of the effect in Page & van der Elst (2022) (K6) | **No: the site refused** |
| 84 sequences a year, "about 900 to 1,000", "about 16 sources" | These are the author's arithmetic on printed figures, not counts |

Downloaded papers were deleted afterwards and none is committed.

## 9. What the owner has to decide

One question, [decision 31 in the handover](HANDOVER.md). Nothing breaks if it waits: the sequences keep accumulating, and no earthquake has been spent.

**Accept [ADR-0118](adr/0118-search-by-cases.md)? And later, if the null passes, is one blind count made?**

- *Advised:* accept. Let the null on invented catalogues be built, since it touches no earthquake and may end the nearest candidate cheaply. Give a yes to a blind count only after that null has passed and only with a sentence on the use. If no such sentence comes to mind, do not count: a number without a reader is what [ADR-0114](adr/0114-sequence-go-or-stop.md) stopped.
- *If nothing is decided:* nothing runs on real earthquakes, and this page stands as "none found in what was tried".

## 10. Limits

- **"None found" means none found in six searches by one kind of model, reading abstracts and open copies.** It does not mean that no such experiment exists.
- The search was forbidden to count, and every "missing" follows from that. A differently limited search could find a go among these six.
- The scores are one agent's judgement, and only the nearest candidate was attacked.
- The arithmetic of the table's selection assumes that the table's own model is right. Only the null of § 4 can replace it.
- Every yearly figure quoted for 2017 to 2026 is an event count from a table whose source is not named; none was used in a verdict.
- The agents used were 14: 6 searchers, 2 checkers, one for the recount, 3 advocates, a judge and an attacker.
- **Two agents that did not write this page reviewed it**, and the coordinating session recalculated the case numbers, the scores and the table's figures with its own program. "None found" stood. Five statements were wrong or went too far and are corrected; all findings and answers are in [findings.md](../experiments/_where-it-can-be-seen/findings.md).
