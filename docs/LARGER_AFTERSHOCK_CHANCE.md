# Is there a trustworthy test of the aftershock table's chance of an equal or larger earthquake?

**SYNTHETIC worlds, committed counts and published values only. No earthquake row was read, fitted or scored; no earthquake data was downloaded; nothing is registered; the aftershock service is unchanged.** Written 2027-01-02 with proposed [ADR-0120](adr/0120-larger-aftershock-chance.md). [Plan](../experiments/_larger-aftershock-chance/plan.md), committed before the code and before any result; [the attacks on the plan](../experiments/_larger-aftershock-chance/attacks.md); [evidence](evidence/larger_aftershock_chance.json) and [the reference figures](evidence/larger_aftershock_reference.json); [the attacks on this result](../experiments/_larger-aftershock-chance/result-attacks.md), with [the second program](../experiments/_larger-aftershock-chance/recount/README.md); [the draft of a counting rule](../experiments/_drafts/larger-aftershock-count-rule.md).

## 1. One page for the owner

**In short:** by the marks fixed beforehand, one of four tests passed. That is not enough to trust it. After the result a reviewer built made-up worlds we had not tried, in which the table is right and that test still says "too low" in 8 to 16 % of them. The test holds only if zones are independent of each other, and nobody knows that of real zones. Our advice is not to count. It was fixed before the run, and the run gave no reason to change it.

**The question.** This repository holds the USGS table of generic aftershock numbers (Page et al. 2016). The table implies a chance that an earthquake of magnitude 6 or more is followed within ten days by one as large or larger. The second search for an experiment that can be seen (pull request 78) found none; its nearest candidate, K4(a), was to check that chance on later sequences, and its attacker listed what could end the idea before anybody counts an earthquake. This work is that list.
The question put to us: on made-up worlds whose truth is known, is there a test of this chance that says "wrong" no more often than it should when the table is right, and finds a table wrong by a factor of 2, or less, with the number of sequences that could plausibly exist? We tried a table that is *low* by that factor, and not one that is high.

*Words.* A *sequence* is a mainshock and what follows it; a *case* is an earthquake that opens one under a fixed rule. *Productivity* is how many aftershocks a mainshock makes; by the table, sequences differ in it severalfold. A *zone* is a stretch of the earth whose sequences may be alike. A *tie* of one half means that half of that difference goes with the zone. Zones are *independent* if one zone's sequences say nothing about another's. *Too low* is a test's verdict that the table's chance is too low.

**What the table's chance really is.** The same table can be read three ways. For a subduction earthquake of M 6.0 and ten days:

| Reading | Chance |
|---|---|
| at the table's mean productivity | 1.96 % |
| at its most likely productivity | 4.64 % |
| **averaged over the spread between sequences, as the USGS software does** | **6.04 %** |

The software issues the third; we read that in its source and did not run it. The readings lie 3.1 times apart, further than the factor of 2 we were asked to find, so "wrong by 2" means nothing until the reading is fixed. We fixed it as the software's.
Over the paper's mix of regions and magnitudes that is 5.15 % for ten days from the origin, and 4.39 % for the week that starts thirty minutes after, which is nearer to what is issued. Nobody issues the ten-day figure.

**What we found.** Four tests were named beforehand and judged once, on seeds held back until then, in 20 kinds of made-up world. Where the table is right, "too low" should be said in about 2.5 % of worlds at most.

| Test | Says "too low" in the six worlds the plan calls right (worst) | Finds a table low by 2 at 1,000 cases, sequences independent | The same, tie of one half |
|---|---|---|---|
| T1, the exact sum of coin tosses | 17.4 % | 100.0 % | 98.5 % |
| T2, one case a zone | 1.7 % | 25.5 % | 26.1 % |
| T3, zone-robust | 2.6 % | 100.0 % | 88.5 % |
| T4, the table's own worst case | 2.4 % | 85.9 % | 68.8 % |

1. **Which test holds? T3, in the plan's worlds.** It compares zones with each other, and takes its yardstick from the table's own account of how sequences differ, at the least favourable tie. In the plan's other worlds where the table is also right, with magnitudes revised, zones drawn too fine, or the case rule applied to a made-up catalogue, it says "too low" in up to 4.8 %; our mark there was 10 %, and the figure rose with the number of cases. T1 is the test the short list had in mind: it is exact if sequences are independent, and says "too low" up to seven times too often as soon as those of a zone are alike. T2 and T4 hold and find too little.
2. **Where T3 fails: when zones are not independent of each other.** A reviewer's worlds, which we then checked with code and seeds of our own: every case alone has exactly the table's chance, but zones are alike in groups of five, or zones of one tectonic region are alike, or a tenth of the difference between sequences is shared by the whole world. T3 then says "too low" in 8 to 16 % of worlds (in our check 10 to 13 %), and "too high" about as often. More cases do not mend it. The plan named this condition; the first version of this page did not.
3. **How many sequences? More than 500 and at most 1,000, if half of the difference goes with the zone and there are about 50 independent zones.** At 500 cases T3 found the factor of 2 in 98.5 % of worlds with independent sequences and in 79.6 % with a tie of one half. Our mark was 80 %; the miss is smaller than the simulation error (±0.9), and no size between 500 and 1,000 was tried. With independent sequences 250 cases do (84.8 %). With 10 zones in place of 50, a reviewer's run found the factor in 32 % of worlds at 1,000 cases.
4. **Do that many exist? Nobody has counted.** The rule of the table's own paper found 84 sequences a year, which makes at most about 900 from March 2016 to the end of 2026. The draft rule is stricter in nearly every respect, so fewer, by an amount nobody knows.
5. **A "too low" would say only "higher than printed", and not by how much.** T3 says "too low" in 34.0 % of worlds, at 1,000 cases, where the table is exactly what its own selection rule would fit, so that its printed chance is low by 1.22 and nothing else is wrong. It says so in 56.6 % where aftershocks are a little larger than the plain magnitude law gives (about 1.3 times the chance).
6. **If all of the difference went with the zone,** no test that holds found a factor of 2 in more than 65.0 % of worlds at up to 1,000 cases; T3 found it in 55.4 %. More cases and other zones were not tried. Nobody has measured the tie.
7. **A count has been published, and it leans the other way.** Felzer et al. (2004) counted, worldwide for 1976 to 2001, 0.0238 smaller earthquakes in the two days before a mainshock, for each mainshock. Twelve of those years are among the table's own. For the same window and lowest magnitude the table gives 0.033, and 0.029 from M 6.0 up. So the count stood at about 0.7 of the table, with about a tenth either way from its own size (some 100 earthquakes with one): if anything the table is high at two days. A table low by 2 would have needed about 0.06.

**The one decision: may the blind count run?** It would read a list of real earthquakes, which needs your yes, and print one word, "enough" or "not enough". It records nothing about what followed any earthquake, and it scores nothing. A draft of its rule and the program exist. The rule has seven open fields, and the program refuses every real list today.

**Our advice: no.** It was fixed in the plan before any simulation of ours and before the judged run. The passing test had by then replaced an earlier one, after the plan's attacker had simulated both on seeds of its own.

- **No use is named.** No rate model here issues this ten-day chance, and the service's default is ETAS. The service's other rate model takes its level from the same table, and [AFTERSHOCK](AFTERSHOCK.md) § 8 proposes it for the first day of a sequence after a test on new sequences; but no action there is tied to a factor of this chance. ADR-0114, which is proposed and not yet accepted, says for T5 that a measurement with no use named beforehand is not made. We apply the same here.
- **The question is largely answered** by the count in point 7, for two days and for 1976 to 2001, and it does not point to a table that is low.
- **The likely answer could not be read.** The table's own making leaves it off by a factor somewhere between 1.0 and 1.3, in either direction. At 1,000 cases T3 finds a table low by 1.41 in 77.9 % of worlds if sequences are independent and in 27.4 % with a tie of one half, and by point 5 a "too low" would not say by how much.
- **The test's own condition cannot be checked** without looking at what followed (point 2).

**What speaks for yes.** The count is cheap, scores nothing and spends no sequence. The number of independent sequences since 2016 would serve any later candidate whose cases are sequences. It would be the first step of the test on new sequences that AFTERSHOCK § 8 asks for. The published count does not cover the years after 2001, the days from two to ten, or the table's split by region. And you may want the number for its own sake.

**What a yes would start, in this order.** First your sentence on the use, committed: who does what, at which factor. HANDOVER's decision 31 already asks for it, and without it the draft's window cannot be fixed. Then the seven open fields are closed, three of them with a seismologist, by rules written down before anybody looks at what followed. Then the rule is frozen, the stand-in zones in the program are replaced, and your approval reaches `main`. Then the program prints its word. A test of what followed would be a second decision.
The word would mean less than ADR-0118 (proposed) asks of a blind count. That record wants a word for the most pessimistic reading of independence as well, which the search's page spells out as one case a zone, and says that any "not enough" stops the candidate. One case a zone is our T2, which found a factor of 2 about one time in four at every size; a full tie gave at most 65.0 %. So that word was "not enough" in all we tried. This program's "enough" means: enough if at most half of the difference goes with the zone, and if zones are independent.

**If you say no,** K4(a) waits for a use and the draft stays a draft. K4(b), the split between regions, was not looked at here. Whether to accept ADR-0120 is asked separately in HANDOVER; two of its rules reach beyond this candidate.

**Three things stand whatever you decide.** The reading of the table is fixed (§ 2). A test that is "exact if the cases are independent" is not safe for sequences, and a zone-robust one is safe only for independent zones, which bears on other candidates of the search (§ 8). And the USGS software's own map puts central Nepal in a different region from the one this repository's service chooses by judgement ([AFTERSHOCK](AFTERSHOCK.md) § 8).

## 2. What the reference is

**The chance the USGS software computes is the one averaged over the spread between sequences.** In `opensha/opensha-oaf` (CC0-1.0, commit `287978f775f757f43da83e3bc6b7e4b621189c74`), `USGS_AftershockForecast` fills its "probability of one or more aftershocks" from `getProbOneOrMoreEvents` and adds a row at the mainshock's own magnitude. That function averages `1 − exp(−N(a))` over the productivity `a`. The weights are a Gaussian with the table's mean and the spread `sqrt(σ0² + σ1²/10^max(M, 6))`, on the grid −4.50 to −0.50 in steps of 0.01, renormalised, with the smallest weights that add up to at most 0.0001 dropped. The source was read and not run.

**The reference of this work, `p(region, M)`, is that number for the ten days from the origin time.** It is the software's prior, and not a number anybody issues: the software issues windows of a day, a week, a month and a year from the time the forecast is made; by the plan's attacker's reading of USGS pages, which the author did not read, the public forecast is for M 5 or more in the United States and its territories from about thirty minutes on; and the software treats the printed magnitude as exact.

| Row, ten days from the origin | At the mean `a` | At the most likely `a` | As the software averages |
|---|---|---|---|
| Subduction (SZ-GENERIC), M 6.0 | 1.96 % | 4.64 % | 6.04 % |
| the same, M 6.5 | 1.96 % | 4.64 % | 4.35 % |
| the same, M 7.0 | 1.96 % | 4.64 % | 3.77 % |
| Shallow continental (ANSR-SHALCON), M 6.0 | 2.34 % | 4.21 % | 6.93 % |
| Oceanic boundary (ANSR-OCEANBD), M 6.0 | 0.44 % | 1.39 % | 1.53 % |

At M 6.0 the software's figure is 3.1 times the figure at the mean `a` in subduction zones, 3.0 and 3.5 in the other two rows, and 1.3 times the figure at the most likely `a`. The chance falls with magnitude only because the spread does. Over the paper's mix of regions and the plain magnitude law: 5.15 % for ten days from the origin, 4.80 % for a week from the origin, 4.39 % for a week starting thirty minutes after.

**Checked by known answers.**

- Page et al. print in their Table 2 the median difference between a mainshock and its largest aftershock in ten days that their numbers imply, for 13 regions, once from the most likely `a` and once from the distribution of `a`. Our arithmetic gives the same to within 0.036 and 0.048 magnitude units. That checks the rate, the window and the numbers to about a twentieth of a unit. **It does not settle the reading.** The plan said the figure at the mean `a` is "as close" to their distribution column; it is less close (0.084 at worst), so the check leans towards the distribution and does not prove it. The reading rests on the source code.
- The region of a place: the software's own unit test gives the region for 37 lines outside California (31 different places); a reader written from the format described in the Java file returns all 37.
- A second program, written from the plan alone by an agent that had not seen the first, gives the same `p` for 30 rows to 3 parts in 10^17 (§ 7).

**How a place gets its region.** `TectonicRegimeTable.dat` of the same commit gives one of 15 regions for every point of a 0.05-degree grid; depth plays no part. It holds no earthquake. It is now in [`data/reference/oaf_tectonic_regime/`](../data/reference/oaf_tectonic_regime/provenance.json) with its provenance and the software's licence, because a counting program was drafted (§ 6). The software lays four Californian regions over it from a second file, which is not here; California is left out of any count.

**What the weights of the mix are, and are not.** The made-up worlds draw regions with the numbers of sequences in Page's Table 2. Those numbers carry a lowest magnitude that differs by region (6.0 to 6.6) and add up to 1,622, not to the paper's 2,100. They are weights for a made-up mix and nothing more.

## 3. What is already published, against the table

| Published count | What it measured | What the 2016 table gives for the same window (ours) |
|---|---|---|
| Felzer, Abercrombie & Ekström (2004), p. 92, read | Worldwide 1976 to 2001, M 5.6 or more: **0.0238** foreshocks a mainshock, a foreshock being a smaller earthquake in the two days before and within 2.5 fault lengths. From aftershock rates and the plain magnitude law they expected 0.0271 ± 0.0104 (their 98 % limits). The numbers of earthquakes with foreshocks printed beside the 13 points of their Figure 2 add up to 102 | two days from the origin, strictly larger: **0.033** from M 5.6 up, which is their lowest magnitude, and **0.029** from M 6.0 up. Count over table: **about 0.7** (0.8 against the M 6 figure), and about a tenth either way from the size of the count alone |
| the same, p. 91, read | Pairs within 0.4 units: 0.0694 a mainshock measured, 0.057 ± 0.015 expected | not converted |
| USGS public text, by the plan's attacker's report, not read by the author | "about 5 %" worldwide within a week | 4.80 % for a week from the origin |

A table low by a factor of 2 would need about 6 % where 2.4 % was counted. **So at two days, on 1976 to 2001, a shortfall of 2 is contradicted by a published count, which if anything leans towards a table that is high.**

*Why the two can be compared.* They count the same pairs from two ends: a smaller earthquake and a larger one within two days and a few fault lengths. Felzer et al. divide by the later, larger earthquakes; the table's chance divides by the earlier ones. With one list and one lowest magnitude nearly every earthquake is in both denominators, so the two shares are nearly the same number. That is our reasoning and not theirs, and it holds less well near the lowest magnitude.

*What the count does not cover.* Twelve of its 26 years, 1990 to 2001, are among the table's own, so it is partly a look at the table's fitting period and not at later sequences. It says nothing of the years after 2001, of the days from two to ten, or of the table's split by region, and its box is not ours.

**What the table may miss by its own making: about 1.0 to 1.3 in either direction, and the figure depends on the model.**

- *Selection.* Page et al. kept a mainshock only if no larger earthquake followed within ten days. If their distribution of `a` describes the sequences they kept, the chance before selection is higher by 1.22 on average (1.32 for a subduction M 6.0). The figure hangs on where the Gaussian is cut: 1.14 if the weights stopped at −0.8 and 1.10 at −1.0, where the software cuts at −0.5. ADR-0118 gave 1.44 for subduction; it had counted an equal earthquake as excluded, where the paper's rule excludes only a larger one.
- *The other way.* For a subduction M 6.0 the paper's stacked fit gives a mean number of 0.047 followers of that size in ten days, and a chance cannot exceed the mean number; the printed chance is 0.060. Half of it (53 %) comes from the Gaussian's upper tail, `a` above −1.5.

## 4. What was run

The [plan](../experiments/_larger-aftershock-chance/plan.md) has the definitions; this is a list.

**The worlds (SYNTHETIC).** 50 zones of unequal size, worth about 31 equal ones; 250, 500 or 1,000 cases; regions by the weights above; magnitudes 6.0 to 9.4 by the plain law.

| World | Truth |
|---|---|
| A | the table is right and sequences are independent |
| B25, B50, B100 | the table is right for each case alone; a quarter, a half or all of the difference in productivity goes with the zone |
| C, C50 | the table is what Page's selection rule would fit, so the chance before selection (the *corrected* chance) is 1.22 higher than printed. C50 is tied as B50 |
| D | as A, with every printed magnitude moved by a tenth up or down in 30 % of earthquakes |
| Z50, Z100 | as B50 and B100, but the test is given a map of zones twice as fine as nature's |
| K, K50 | a catalogue of 11 years with followers for 90 days, 15 % deep earthquakes removed, and the case rule applied to it |
| F141, F2, F3 | as A, with the chance 1.41, 2 or 3 times the table's |
| G141, G2, G3 | the same, tied as B50 |
| G2full | a factor of 2 under a full tie |
| K2 | as K, a factor of 2 |
| E | as A, with aftershock magnitudes a little larger: 1.26 times the chance at M 6, 1.58 at M 7 |

**The tests.** T1: the number of successes against the exact distribution of a sum of unequal coin tosses. T2: the first case of each zone only, then T1. T3: the sum over zones of successes less expected, divided by the root of the sum of its squares; compared with 999 tables drawn from the table's own weights at each of five ties; the least favourable tie decides. T4: the number of successes against the draws at a full tie. Each says "too low" or "too high" at 2.5 %.

**The marks.** A test *holds* at a size if it says "too low" in at most 3.4 % of every world where the table is right (2.5 % and three standard errors; C and C50 against the corrected chance) and in at most 10 % of D, K, K50, Z50 and Z100. It *finds a factor of 2* if it says "too low" in at least 80 % of both F2 and G2. It *passes* if it holds and finds at some size and holds at every larger one.

**The run.** 3,000 repetitions in each right world and size, 2,000 in F2 and G2, 1,000 elsewhere: 102,000 made-up worlds in 60 files, drawn once from the held-back seeds (base 20270102) in 43 processor minutes, after a rehearsal on other seeds. Nothing was tuned afterwards and nothing was cut. The program that drew them applied the marks; the test beside this page applies them again with code of its own.

## 5. The results in full

Per cent of repetitions, at 250, 500 and 1,000 cases. One standard error is about 0.3 points at 2.5 % with 3,000 repetitions, 0.9 at 80 % with 2,000 and 1.6 at 50 % with 1,000.

### Too low

| World | T1 | T2 | T3 | T4 |
|---|---|---|---|---|
| A | 1.6, 1.9, 2.0 | 1.0, 0.8, 1.5 | 2.0, 1.8, 2.6 | 0.0, 0.0, 0.0 |
| B25 | 3.2, 3.5, 7.3 | 1.4, 1.4, 1.5 | 1.7, 1.5, 1.8 | 0.3, 0.0, 0.0 |
| B50 | 4.2, 7.5, 11.8 | 1.1, 1.4, 1.2 | 1.1, 1.2, 1.4 | 0.4, 0.4, 0.4 |
| B100 | 8.5, 12.6, 17.4 | 1.0, 1.5, 1.4 | 0.9, 0.6, 0.6 | 2.1, 2.1, 2.4 |
| C, against the corrected chance | 1.8, 1.8, 2.4 | 1.1, 1.7, 1.3 | 2.3, 2.1, 2.6 | 0.0, 0.0, 0.0 |
| C50, against the corrected chance | 5.7, 8.6, 14.2 | 1.6, 1.1, 1.5 | 1.5, 1.3, 1.0 | 0.4, 0.3, 0.2 |
| C, against the printed chance | 9.8, 19.2, 34.2 | 2.7, 4.0, 3.7 | 11.4, 20.1, 34.0 | 0.8, 0.1, 0.0 |
| C50, against the printed chance | 16.3, 24.8, 39.1 | 3.4, 3.2, 3.4 | 6.8, 7.4, 8.4 | 4.0, 3.9, 3.0 |
| D | 1.5, 1.7, 2.2 | 1.1, 1.0, 2.0 | 1.8, 2.4, 2.6 | 0.1, 0.0, 0.0 |
| Z50 | 5.1, 6.1, 11.3 | 1.8, 2.0, 2.1 | 3.5, 2.6, 3.4 | 2.4, 1.4, 2.4 |
| Z100 | 7.3, 13.6, 16.1 | 1.5, 2.7, 1.8 | 2.7, 2.4, 2.4 | 4.4, 4.3, 5.2 |
| K | 1.8, 2.0, 4.3 | 1.7, 1.7, 1.2 | 2.3, 2.7, 4.8 | 0.1, 0.0, 0.0 |
| K50 | 3.5, 7.1, 15.5 | 1.2, 0.9, 1.1 | 0.7, 1.3, 2.0 | 0.1, 0.3, 0.3 |
| F141 | 23.0, 49.0, 80.4 | 6.5, 8.0, 6.2 | 23.7, 51.4, 77.9 | 3.6, 3.7, 1.5 |
| G141 | 28.2, 47.9, 65.4 | 5.4, 7.5, 6.2 | 15.9, 21.1, 27.4 | 7.9, 9.9, 10.0 |
| F2 | 86.0, 98.9, 100.0 | 22.5, 25.7, 25.5 | 84.8, 98.5, 100.0 | 53.9, 71.1, 85.9 |
| G2 | 79.1, 93.5, 98.5 | 23.1, 26.6, 26.1 | 64.4, 79.6, 88.5 | 49.4, 60.5, 68.8 |
| G2full | 72.4, 86.2, 91.2 | 24.0, 25.5, 26.5 | 44.2, 52.6, 55.4 | 47.6, 57.8, 65.0 |
| K2 | 85.5, 99.5, 100.0 | 23.3, 26.5, 25.4 | 84.1, 98.9, 100.0 | 54.7, 73.6, 91.2 |
| F3 | 100.0, 100.0, 100.0 | 62.3, 66.7, 69.0 | 99.9, 100.0, 100.0 | 99.3, 100.0, 100.0 |
| G3 | 99.4, 100.0, 100.0 | 58.6, 66.3, 67.1 | 98.3, 99.8, 99.9 | 96.2, 99.2, 99.8 |
| E | 14.7, 31.6, 58.9 | 4.2, 5.7, 6.2 | 16.1, 32.2, 56.6 | 2.1, 0.9, 0.2 |

### Too high

| World | T1 | T2 | T3 | T4 |
|---|---|---|---|---|
| A | 1.7, 1.6, 2.4 | 0.0, 0.0, 0.0 | 0.7, 0.6, 0.3 | 0.3, 0.0, 0.0 |
| B25 | 2.5, 4.3, 6.3 | 0.0, 0.0, 0.0 | 1.0, 0.6, 0.4 | 0.5, 0.1, 0.0 |
| B50 | 3.6, 5.7, 11.3 | 0.0, 0.0, 0.0 | 1.3, 1.0, 1.1 | 0.5, 0.6, 0.3 |
| B100 | 5.8, 12.7, 21.0 | 0.0, 0.0, 0.0 | 1.9, 2.8, 2.5 | 1.6, 2.4, 2.3 |
| C, against the corrected chance | 1.4, 2.2, 2.2 | 0.0, 0.0, 0.0 | 0.5, 0.3, 0.3 | 0.1, 0.0, 0.0 |
| C50, against the corrected chance | 3.9, 7.7, 14.4 | 0.0, 0.0, 0.0 | 0.8, 0.5, 0.6 | 0.4, 0.2, 0.1 |
| C, against the printed chance | 0.2, 0.1, 0.0 | 0.0, 0.0, 0.0 | 0.1, 0.0, 0.0 | 0.0, 0.0, 0.0 |
| C50, against the printed chance | 0.7, 1.1, 1.9 | 0.0, 0.0, 0.0 | 0.3, 0.0, 0.0 | 0.1, 0.0, 0.0 |
| D | 1.6, 1.2, 1.9 | 0.0, 0.0, 0.0 | 0.7, 0.2, 0.1 | 0.3, 0.1, 0.0 |
| Z50 | 3.2, 6.7, 10.3 | 1.2, 0.9, 0.7 | 1.6, 2.2, 2.2 | 0.9, 1.5, 1.3 |
| Z100 | 6.6, 12.9, 21.2 | 1.4, 0.5, 0.8 | 3.7, 6.3, 6.6 | 2.8, 4.8, 5.8 |
| K | 1.3, 1.7, 1.0 | 0.0, 0.0, 0.0 | 0.5, 0.2, 0.1 | 0.1, 0.0, 0.0 |
| K50 | 3.2, 5.7, 7.3 | 0.0, 0.0, 0.0 | 1.5, 0.3, 0.9 | 0.6, 0.0, 0.3 |
| F141 | 0.0, 0.0, 0.0 | 0.0, 0.0, 0.0 | 0.0, 0.0, 0.0 | 0.0, 0.0, 0.0 |
| G141 | 0.2, 0.6, 0.2 | 0.0, 0.0, 0.0 | 0.1, 0.1, 0.0 | 0.1, 0.0, 0.0 |
| F2 | 0.0, 0.0, 0.0 | 0.0, 0.0, 0.0 | 0.0, 0.0, 0.0 | 0.0, 0.0, 0.0 |
| G2 | 0.0, 0.0, 0.0 | 0.0, 0.0, 0.0 | 0.0, 0.0, 0.0 | 0.0, 0.0, 0.0 |
| G2full | 0.0, 0.0, 0.0 | 0.0, 0.0, 0.0 | 0.0, 0.0, 0.0 | 0.0, 0.0, 0.0 |
| K2 | 0.0, 0.0, 0.0 | 0.0, 0.0, 0.0 | 0.0, 0.0, 0.0 | 0.0, 0.0, 0.0 |
| F3 | 0.0, 0.0, 0.0 | 0.0, 0.0, 0.0 | 0.0, 0.0, 0.0 | 0.0, 0.0, 0.0 |
| G3 | 0.0, 0.0, 0.0 | 0.0, 0.0, 0.0 | 0.0, 0.0, 0.0 | 0.0, 0.0, 0.0 |
| E | 0.1, 0.0, 0.0 | 0.0, 0.0, 0.0 | 0.1, 0.0, 0.0 | 0.1, 0.0, 0.0 |

### The marks applied

| Test | Holds | Finds a factor of 2 | Outcome |
|---|---|---|---|
| T1 | at no size: B50, B100 and C50 break it at 250 cases, B25 too from 500 | from 500 | does not pass |
| T2 | at every size | at none: about one time in four | does not pass |
| **T3** | at every size; in K at 1,000 cases it says "too low" in 4.8 %, under the mark of 10 % for such worlds and over the 3.4 % asked of the right ones | at 1,000; at 500 in F2 and, by 0.4 points, not in G2 | **passes from 1,000 cases, for ties up to one half** |
| T4 | at every size | at none: in F2 at 1,000, never in G2 | does not pass |

By the plan's rule the outcome is **PASS**. What the attack on this result added is in § 8: the pass needs zones that are independent of each other. The smallest factor T3 finds in both kinds of world is 2 at 1,000 cases and 3 at 250 and 500; a factor of 1.41 is found in 77.9 % of independent worlds and 27.4 % of tied ones at 1,000.

"Too high" was reported and was not a mark. T1 says it too often in the tied right worlds, as it says "too low". T3 and T4 stay under 3.4 % in every right world. Where the map of zones is twice too fine and the tie is full (Z100), T3 says "too high" in up to 6.6 % and T4 in up to 5.8 %.

### The forecast in the plan, against the result

| Forecast, written before any run of ours | Result |
|---|---|
| T1 finds a factor of 2 from 250 cases in F2 and says "wrong" in a fifth to two fifths of B50 and B100 | F2 at 250: 86.0 %. "Wrong" either way: 8 % to 23 % in B50 and 14 % to 38 % in B100. The lower end was too high a forecast |
| T2 holds and finds a factor of 2 about one time in four | as forecast |
| T4 holds everywhere and falls short at 1,000, about 80 % of G2 at best, under 70 % under a full tie | holds; 68.8 % of G2 and 65.0 % under a full tie at 1,000 |
| T3 holds and finds G2 in a little over 80 % from 500 cases | holds; **79.6 % at 500: the forecast was wrong by a little**, and the pass moved to 1,000 |
| Under a full tie no test on the list finds a factor of 2 in more than about 60 % | **wrong as worded**: T1 finds it in 91.2 % at 1,000, and T1 does not hold. Of the tests that hold, T4 reaches 65.0 % and T3 55.4 % |

## 6. The draft, and the program that prints one word

Because a test passed by the plan's marks, the plan asked for a draft: [the counting rule](../experiments/_drafts/larger-aftershock-count-rule.md) and a program, `src/rupture/pipelines/larger_aftershock_count.py`.

**What the program does.** Given a list of earthquakes it finds the cases under the rule, and for each keeps three things only: its zone, its region and its magnitude. It then asks, with those held fixed, how often T3 would say "too low" in 1,000 made-up outcomes of a table low by 2, once with independent sequences and once with a tie of one half. If both reach 838 of 1,000, which is 80 % and three standard errors, it prints `enough`; otherwise `not enough`. It prints nothing else, writes no file, and replaces the text of any error by a fixed sentence.

**What it never does.** It never records, for a case, whether anything followed it, or how large that was. It looks past a case in two places: whether an earthquake within ten days lay in a reserved area (its place only), and whether another has the same second. Followers matter in one further way, which the attack on this result pointed out: a follower blocks later earthquakes, so it lowers the number of cases and can reach the word.

**What it refuses.** Three locks, each of which refuses every real list today:

- the rule must carry the one line `Status: FROZEN`; it says `Status: DRAFT`, and any other spelling counts as a draft;
- the zones in the program must not be a stand-in; they are squares of 15 degrees, **which nobody should count with**, and the program says so of itself;
- an approval must be committed that names the approver, the committed rule's hash, the file's hash and the program's hash, and all must match. **No approval file exists, and this work creates none.**

The locks guard against an accident, not against intent. They are on the command line only, "committed" means at the head of whatever is checked out, and the approver's name is free text. The draft therefore asks that the frozen rule and the approval reach `main` through a pull request of the owner's before any run.

**Tried on SYNTHETIC catalogues only**, drawn by the program from a seed ([record](../experiments/_larger-aftershock-chance/result-attacks/count_synthetic_runs.json)):

| Made-up catalogue | Word | Processor time |
|---|---|---|
| seed 1, aimed at 1,000 cases | `SYNTHETIC: enough` | 82 s |
| seed 2, aimed at 400 | `SYNTHETIC: not enough` | 47 s |
| seed 3, aimed at 2,000 | `SYNTHETIC: enough` | 109 s |

Its tests check the rule item by item on small made-up lists; that an earthquake added a day after a lone case leaves the cases as they were, and that one added before a later earthquake removes that later case; that cutting a list leaves every case more than ten days before the cut as it was; each refusal, in a temporary repository that pytest makes and removes; and that the real repository refuses.

**What the draft leaves open, and what still leaks.** Seven fields are open: the catalogue, the first day, what a zone is, whether an earthquake without a moment magnitude blocks, whether a row that is not an earthquake can be listed, the window, and how the program is kept from being timed. The word bounds the number of cases roughly. The running time grows with the number of cases, so a real run must not be timed. Followers reach the word through blocking and through the reserved areas. And whoever closes the zones and the first day knows the well-known sequences of those years, so those fields are to be closed by rules written down first, or the choice is not blind.

**What `enough` would mean, against ADR-0118.** That record, proposed, defines a blind count as four words: for a yes and for a no, with all cases and with the most pessimistic reading of independence, and any "not enough" stops the candidate. Here a yes and a no are the same sum, and the program gives one word for two readings: independent sequences, and a tie of one half. It leaves out the most pessimistic reading. The search's page spells that out as one case a zone, which is T2 here and found a factor of 2 about one time in four at every size; under a full tie no test that holds found it in more than 65.0 % at any size tried (§ 5, G2full). So its `enough` is weaker than that record's, and says so here. Proposed ADR-0120 records the difference; it does not settle which is right.

## 7. How it was checked

- **A second program**, kept in [recount](../experiments/_larger-aftershock-chance/recount/README.md). An agent that had not seen the first wrote a plain program from the plan alone. The two give the same reference chance for 30 rows (largest difference 3 parts in 10^17) and the same exact tail probabilities for five fixed lists (2 parts in 10^16). On 400 repetitions each of A, B50, F2 and G2 at 500 cases, with different seeds, all sixteen "too low" rates lie within 1.9 combined standard errors; the widest was T3 in G2, 85.3 % against 80.3 %. The judged run then gave 79.6 %. Every earlier look at that cell was higher than the judged one, the plan's attacker's 83 % included.
- **A fragile point the second program found.** The software's dropping of the smallest weights compares two weights that are equal on paper where a region's mean lies on the grid. How the grid is computed then decides which is dropped, and `p` moves by up to about 1 part in 100,000, by that agent's report. Both programs build the grid the same way; the software's own way was not seen. It is far below anything a count could see.
- **A recount of the plan's sources.** An agent checked the plan's quotations, page numbers, counts, hashes and licences against the two papers and the source files. It found nothing wrong, and two wordings to sharpen: the 37 test lines are 31 places, and the Table 2 numbers carry different lowest magnitudes (§ 2). Its report is not in the repository.
- **Attacks on this result** by three agents that did not write it: one on the judgement and the wording, one that recalculated the reference with a script of its own, built worlds of its own and attacked the counting program, and one that recounted figures, links, hashes and labels. They made 29 findings: none called fatal, 11 major, 14 minor, 4 notes. All were taken, three of them in part; [what each said and what was changed](../experiments/_larger-aftershock-chance/result-attacks.md). The largest: T3 fails where zones are not independent of each other; "about 1,000" was an effect of the three sizes tried; a "too low" does not say "more than 1.2"; and the first page had left out the worlds where the table is right and T3 says "too low" in 4.8 %. The reference figures were reproduced to every printed digit, and all 528 cells of § 5 were recounted from the evidence.

## 8. What this does and does not show

**It shows, on the plan's worlds:**

- T3 says "too low" in at most 2.6 % of the six worlds the plan calls right, at any size tried, and in at most 4.8 % of the worlds where the table is also right but magnitudes are revised, zones are drawn twice too fine or the rule is applied to a catalogue.
- With 1,000 cases in 50 zones it finds a table low by 2 in 88.5 % of worlds when half of productivity goes with the zone.
- T1, the exact test for independent cases, says "too low" in up to 17.4 % of worlds where the table is right, and in up to 15.5 % when the rule is applied to a catalogue whose zones are tied. **This bears on every candidate of the search whose test is "exact if the cases are independent"**: for sequences, that condition is the whole question. The search sized this candidate at 234 sequences where the chance is 5 % ([WHERE_IT_CAN_BE_SEEN](WHERE_IT_CAN_BE_SEEN.md)); that was for independent cases. With a tie of one half the test that holds needs two to four times as many, and that is the price of the tie and not of the test: with independent sequences T3 finds the factor in 84.8 % at 250 cases.

**It does not show:**

- **That T3 holds when zones are not independent of each other.** It does not. In the worlds of the attack on this result every case alone has exactly the table's chance. Where zones are alike in groups of five, T3 said "too low" in 8.4 % of worlds at 500 cases and 11.2 % at 1,000; where a tenth of the difference is shared by the whole world, in 11.2 % and 12.4 %; where zones of one region are alike, in 15.3 % and 15.8 %. Our own check, with a world written separately and other seeds, gave 10.4 %, 10.0 % and 13.0 % at 500 cases, against 1.5 % with independent zones ([record](../experiments/_larger-aftershock-chance/result-attacks/own_check.out.txt)). "Too high" was said as often. Pairs of zones alike did not break it (2.6 %). The same attack found no break with independent zones: other ties, ties that differ by zone, ten zones, one zone with a third of the cases, zones either "hot" or "cold", one magnitude, one region. A worldwide share is what a decade that differs from the table's decades would look like.
- **That 1,000 cases are enough with other zones.** T3 compares zones, so its power hangs on their number. With 10 equal zones, a tie of one half and 1,000 cases the attack found a factor of 2 in 31.8 % of worlds, and with the 50 zones alike in groups of five in 75.8 %.
- **That a "too low" means a factor of 2, or any factor.** Against the printed chance T3 says "too low" in 34.0 % of world C and 56.6 % of world E at 1,000 cases. A "too low" against the printed chance says "higher than printed" and does not bound by how much. To say "more than 1.2" the corrected chance would have to be the reference, and on real sequences that is our arithmetic on the table's model, moving from 1.10 to 1.22 with the cut of the Gaussian alone.
- **Anything about a table that is too high, or wrong in its spread.** Every wrong world is a table too low, made by moving every productivity up by one shift. A table too high by any factor was not simulated, though the one published count leans that way, and a table wrong in its upper tail, where half of the chance comes from, was not tried.
- **That the rule is neutral.** In world K the rule applied to a catalogue finds 1.04 times the expected successes at 1,000 cases, because an unrelated earthquake in the same cell can count; T3's "too low" rises there to 4.8 %, and rose with the number of cases. A real count is denser in some places than any cell here.
- **Anything beyond the table's own model.** Followers are Poisson given `a`, with no cascade and no swarms. T3 and T4 draw their yardstick from that model. The search's page asked its null for worlds with secondary aftershocks and with early missing earthquakes, and for an upper limit where nothing is planted; none of the three was made.
- **What the tie is, or what a zone is.** 50 zones with these shares are made up. With zones drawn twice too fine T3 still holds on the "too low" side and says "too high" too often; at four times too fine the attack found "too low" in 4.8 %. The squares in the counting program cut natural zones.
- **Anything about place.** Place is a cell. Location errors, great earthquakes whose zones last for years, and a second shock measured worse than the first are not in the worlds.
- **That T3 was chosen blind.** It replaced a first version after the plan's attacker had simulated both on seeds of its own; the plan says so. The judged seeds were not used for that.
- A "wrong" would be about a printed number. A right one would say nothing about whether earthquakes can be predicted.

**What would reopen K4(a):** a use named by the owner and committed first. Then: the seven open fields of the draft closed, zones that can be argued to be independent of each other, a world with the rule's own blocking and real zone shapes, and a pass mark set by the factor the use needs.

## 9. What was read, what was refused, what was changed

**Read.** Page et al. (2016) in full, 12 pages, from the first author's copy; its electronic supplement was not read. Felzer et al. (2004), pages 88 to 97, from the second author's page; page 98, the end of the reference list, was not opened. The publisher, USGS Publications Warehouse, CORE and ResearchGate refused both papers. In `opensha-oaf`: the licence, the generic model, the averaging function, the loop that fills the forecast table, the region table's reader and four unit-test answer files. **Not opened:** the `fcrj` and `comcat` unit-test folders, which hold forecasts for real earthquakes. The plan's § 1 has the hashes.

**Choices where the plan was silent** (the program's author's, none made after a judged result):

- One stream of random numbers for each world and size, used for the worlds and for the tests' draws. T3's draws are fresh at each tie.
- In T3 and T4 the case's own normal is averaged out exactly and the result tabulated in steps of 0.002, in place of drawing it. A unit test compares it with the literal drawing; fewer than 1 in 1,000 zone totals differ, never by more than 1.
- World D's followers are thinned exactly instead of listed. In K, followers have no upper magnitude, regions are drawn anew each repetition, and the plan's "same printed time" is not coded because times are continuous.
- K's rates were fixed from rehearsal seeds: a mean of 250.5, 502.6 and 996.6 cases in the judged run.
- The program refuses a judged run with fewer repetitions than the plan's, so the plan's cuts would have needed a change of code. None was needed.
- The figures for a Gaussian cut at −0.8 and −1.0 are computed without the dropping of small weights.

**Three things the plan has wrong, which stay in it because a plan is not edited.**

- Its § 7 says that factors of 1.2 and 1.5 are "about one standard deviation apart" with 1,000 cases and independent sequences. They are about two: 62 and 78 expected successes, each scattering by about 8. The page's own statement is now the one in § 1, from worlds that were run.
- Its § 2 says the figure at the mean `a` is "as close" to Page's Table 2 as the other two readings. It is less close (§ 2 here).
- Its § 2 lists what the published count does not cover as "the years after 2014". The count ends in 2001. The years 1990 to 2001 are in both the count and the table's own data, and 2002 to 2014 are in the table's data alone (§ 3 here).

**Two things in the evidence that read oddly now.** The reference file says of the regions table "not committed here": that was so when the file was written, and the table was committed afterwards with the draft. And the first version of the draft rule was written while the judged run was going, before its outcome was known; it would have been deleted on any other outcome.

**Capacity.** One process at a time, one thread, at the lowest priority; at most 320 MB of memory. About 1.5 processor hours were metered, or estimated by the agents that used them: 43 minutes for the judged run, about 19 for the two programs' rehearsals and comparison, 14 for the counting program and its made-up catalogues, 12 for the attacks on the result and our check of them, and the rest for tests. The two attackers of the plan ran simulations of their own that were not metered. Nine agents worked on it beside the author, and two more only fetched web pages. The limit was 4 processor hours.
