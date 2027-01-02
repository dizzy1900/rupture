# Plan: is there a trustworthy test of the aftershock table's chance of an equal or larger earthquake?

Written 2027-01-02 (UTC) and committed before the code it judges and before any result. **SYNTHETIC worlds, committed counts and published values only.** No earthquake row is read, fitted or scored; no earthquake data is downloaded; nothing is registered; the aftershock service is not changed.
It follows the second search for an experiment that can be seen (pull request 78, a draft, branch `claude/where-it-can-be-seen`), whose nearest candidate was K4(a) and whose attacker listed what could end K4(a) before anybody counts an earthquake. This plan is that list. Results go to `docs/LARGER_AFTERSHOCK_CHANCE.md` and proposed ADR-0120.

**The question.** On made-up worlds whose truth is known, is there a test of this chance that says "wrong" no more often than it should when the table is right, and finds a table that is wrong by a factor of 2, or less, with the number of sequences that could plausibly exist? If not: stop.

**Two answers are given, and they are kept apart.**

- *About the tests* (§ 4 to § 6): PASS, STOP or NOT SETTLED, from the simulations.
- *About asking the owner* (§ 7): **the advice is already "do not count", before any simulation**, for two reasons found while this plan was attacked: a published count has largely answered the question, and no decision hangs on the answer. The simulations cannot change that advice. They are run because the question about the tests was asked, because its answer bears on every candidate of the search whose test is "exact if the cases are independent", and because whoever names a use later needs it.

## 1. What was read, and what was refused

| Source | Read |
|---|---|
| Page, van der Elst, Hardebeck, Felzer & Michael (2016), BSSA 106(5), doi 10.1785/0120160073 | **In full**, all 12 pages of the BSSA Early Edition, from the first author's own copy (`www.its.caltech.edu/~pagem/Page_etal_2016.pdf`, sha256 `dad1ac15…7817`, not committed). **The electronic supplement (Figures S1 to S5) was not read.** The publisher, USGS Publications Warehouse, CORE and ResearchGate refused (HTTP 403); Unpaywall and Semantic Scholar list no open copy |
| Felzer, Abercrombie & Ekström (2004), BSSA 94(1):88–98, doi 10.1785/0120030069 | **Pages 88 to 97, all of the text and figures**, from the second author's page (`sites.bu.edu/rea/files/2016/02/SSA03069_felzer_feb04.pdf`, sha256 `29817341…6073`, not committed). Page 98, the end of the reference list, was not opened. A first attempt found the abstract only; **the attacker who played the forecaster found this copy** |
| `opensha/opensha-oaf` (USGS forecasting code, CC0-1.0), commit `287978f775f757f43da83e3bc6b7e4b621189c74` | `LICENSE`; `RJ_AftershockModel_Generic.java` in full; in `RJ_AftershockModel.java` the set-up of the weights and `getProbOneOrMoreEvents`; in `USGS_AftershockForecast.java` the durations and the loop that fills the table; `AftershockStatsCalc.getExpectedNumEvents`; `TectonicRegimeTable.java` (file format and lookup); `PageEtAlGenericParams_032116.csv`; the unit-test answers `deployment/unittest/configs/rj01.txt` to `rj04.txt` (test points and parameter rows). **Not opened:** the `fcrj` and `comcat` unit-test folders, which hold forecasts for real earthquakes |
| Read by the attacking agent and **not by the author**; quoted in § 2 as its report | A poster and part of a report by Christophersen & Smith on foreshock probabilities; the USGS questions-and-answers page ("about 5 %" worldwide within a week); slides by Hardebeck (2019, 2020) on when and where the public forecast is issued. Reasenberg (1999) and van der Elst et al. (2022) were refused to it |
| In this repository | `generic.py`, `docs/AFTERSHOCK.md` § 8, ADR-0104, ADR-0111, ADR-0114, `docs/PRACTICE_WORLDS.md` § 1, and on the other branch `shortlist.md` and `judging.md` in full |

## 2. What the reference is

**The chance the USGS software computes is the one averaged over the spread between sequences.** `USGS_AftershockForecast` fills its "probability of one or more aftershocks" from `getProbOneOrMoreEvents`, and adds a row at the mainshock's own magnitude. That function averages `1 − exp(−N(a))` over the productivity `a`, where `N(a) = 10^a × ∫(t + c)^−p dt` at the mainshock's magnitude. The weights are a Gaussian with the table's mean and the magnitude-dependent spread `sqrt(σ0² + σ1²/10^max(M, 6))`, on the grid −4.50 to −0.50 in steps of 0.01, "renormalized" over that range, with the smallest weights that add up to at most 0.0001 dropped.

**The reference of this plan, `p(region, M)`, is that number for the ten days from the origin time. It is the software's prior, and it is not a number anybody issues**, for three reasons that are said wherever it is printed:

- The software issues windows of 1 day, 1 week, 1 month and 1 year from the time the forecast is made. Ten days from the origin is the window of the table's own selection rule and of the question as it was put. Over the paper's mix of regions and the plain magnitude law: 5.15 % for ten days from the origin, 4.80 % for a week from the origin, 4.39 % for a week starting thirty minutes after.
- By the attacking agent's reading of USGS pages, the public forecast is made for earthquakes of M 5 or more in the United States and its territories, first at about thirty minutes, and is updated with the sequence's own aftershocks within hours. Nearly all cases of a worldwide count would never have had a public forecast.
- The software treats the printed magnitude as exact.

| Row, ten days from the origin | At the mean `a` | At the most likely `a` | **As the software averages** |
|---|---|---|---|
| Subduction (SZ-GENERIC), M 6.0 | 1.96 % | 4.64 % | **6.04 %** |
| the same, M 7.0 | 1.96 % | 4.64 % | **3.77 %** |
| Shallow continental (ANSR-SHALCON), M 6.0 | 2.34 % | 4.21 % | **6.93 %** |
| Oceanic boundary (ANSR-OCEANBD), M 6.0 | 0.44 % | 1.39 % | **1.53 %** |

**The readings lie further apart than the factor under test.** At M 6.0 the software's figure is 3.1 times the figure at the mean `a` in subduction zones (3.0 and 3.5 in the other two rows) and 1.3 times the figure at the most likely `a`. "Wrong by a factor of 2" means nothing until the reading is fixed; it is fixed here as the software's. The chance falls with magnitude only because the spread does.

**Checked by known answers.**

- Page et al. print, in their Table 2, the median difference between a mainshock and its largest aftershock in ten days that their parameters imply, for 13 regions, once from the most likely `a` and once from the distribution of `a`. Our arithmetic gives the same to within 0.04 and 0.05 magnitude units (on average 0.02 lower). That checks the rate, the window and the parameters to about a tenth. **It does not tell the readings apart**: the figure at the mean `a` is as close. The reading rests on the source code, which was read and not run.
- The region of a place: the software's own unit test prints the region for 37 test points outside California; a reader of `TectonicRegimeTable.dat` written from the format described in the Java file returns all 37.

**How a place gets its region.** `TectonicRegimeTable.dat` (658,260 bytes, sha256 `0d000db9…0de6`, CC0-1.0, the same commit) gives one of the 15 regions for every point of a 0.05-degree grid; depth plays no part. It holds no earthquake. It was fetched to a scratch folder for the check above and **is not committed by this plan**; it is committed, with its provenance, only if a counting program is drafted. The software lays four Californian regions over it from a second file; California is left out of any count.
Seen on the way and **not acted on**: the software's unit test gives "ACR (deep)" (mean `a` −2.13) for a point in central Nepal, where this repository's service chooses "ACR (shallow)" (−2.42) by judgement. It goes to AFTERSHOCK as a dated note.

**What is already published, against the table.** This is the attacker's main finding, checked by the author.

| Published count | What it measured | What the 2016 table gives for the same window (ours) |
|---|---|---|
| Felzer et al. (2004), p. 92, read | Worldwide 1976 to 2001, M 5.6 or more: **0.0238** of potential mainshocks had a smaller earthquake in the two days before, within 2.5 fault lengths. From aftershock rates and the plain magnitude law they expected 0.0271 ± 0.0104 (their 98 % limits). The regional counts printed on their Figure 2 add up to about 100 | two days from the origin, strictly larger: **0.029** from M 6.0 up, **0.033** from M 5.6 up. Measured over table: **about 0.7 to 0.8** |
| the same, p. 91, read | Pairs within 0.4 units: 0.0694 a mainshock measured, 0.057 ± 0.015 expected | not converted |
| USGS public text, by the attacker's report | "about 5 %" worldwide within a week | 4.8 % for a week from the origin |

A table low by a factor of 2 would need about 6 % where 2.4 % was counted. **So at two days, on 1976 to 2001, a shortfall of 2 is contradicted by a published count.** What that count does not cover: the years after 2014, the window from two to ten days, the table's split by region, and its box is not ours. The magnitudes, the box and the first minutes would have to hide more than half of all larger followers to rescue a factor of 2.

**What the table may miss by its own making: about 1.0 to 1.3 in either direction, and it is a figure that depends on the model.** The first draft of this plan said "low by 1.3 to 1.5". Both attackers showed that to be wrong in two parts, and the author's recalculation agrees:

- *Selection.* Page et al. kept a mainshock only if no **larger** earthquake followed within ten days. If their distribution of `a` describes the sequences they kept, the chance before selection is higher by **1.22** on average (1.32 for a subduction M 6.0). That figure hangs on where the Gaussian is cut: 1.14 if the weights stopped at −0.8 and 1.10 at −1.0, where the software cuts at −0.5.
- *Rounding* cancels: the table was fitted to a catalogue printed in tenths. The factor of 1.12 in the first draft is withdrawn.
- *The other way.* For a subduction M 6.0 the paper's stacked fit gives a mean number of 0.047 followers of that size in ten days, and a chance cannot exceed the mean number; the printed chance is 0.060. Half of it (53 %) comes from the Gaussian's upper tail, `a` above −1.5. Over the mix the stack's mean number is 0.049 against a printed chance of 0.052.

## 3. The case rule

It looks only backwards. It is frozen here for the SYNTHETIC worlds, and is what a counting rule would be drafted from. Items marked † were changed after the forecaster's attack.

1. **The list.** Earthquakes of magnitude 6.0 or more as printed, of one magnitude family (moment magnitude)†; an earthquake without one is set aside and counted. Cases are 50 km deep or less, as in Page et al.; a follower or a blocker may be up to 70 km deep†, so that a revised depth does not decide whether a follower exists.
2. **A case** is a listed earthquake with no listed earthquake **of any size** within the blocking distance in the blocking time before. The blocking distance is three fault lengths of the **larger** of the two (Wells & Coppersmith 1994), at least 5 km. The blocking time is 90 days, one year after M 7 or more and three years after M 8 or more†, so that a great earthquake's zone does not go on opening cases. Page's rule asked only for no *larger* one; "any" is stricter, keeps members of a running sequence from opening cases, and selects a population that is not the table's (§ 9).
3. **Its chance** is `p(region of its epicentre, its printed magnitude)` of § 2.
4. **A success** is at least one listed earthquake within three fault lengths **of the case itself**†, at least 5 km, and within ten days after it, of printed magnitude equal or larger.
5. **Doublets.** The first opens the case; the second is its success if it is as large, and never a case. Two with the same printed time to the second are set aside and counted.
6. **Swarms.** The first listed member opens one case with the table's chance; the others are followers. A world with swarms is a world where the table is wrong, and none is simulated.
7. **Edges in time.** No case in the first three years of the list or the last ten days.
8. **Edges in place.** The region is that of the case's own epicentre, and followers count wherever they lie. A sequence with any member inside a reserved area (California; Nepal and Türkiye in this project) is left out whole.
9. **Magnitudes revised by a tenth.** One retrieval, one magnitude for each earthquake, as printed that day. Nothing is done about later revisions; world D shows what they do.

In the worlds, place is a **cell**: two earthquakes are within either distance exactly when they are in the same cell, and the blocking time is 90 days for all. There are no location errors, no distances and no great earthquakes (§ 9).

## 4. The worlds (SYNTHETIC)

**Common to all but K.** A repetition has `n` cases, `n` = **250, 500 or 1,000**. There are **50 zones**; each case falls in zone `k` (1 to 50) independently with probability proportional to `1/(k + 4)`, so the largest zone expects 8 % of the cases and the shares are worth about 31 equal zones. Each zone draws one region anew in every repetition, with the weights of Page's Table 2 (40, 31, 9, 86, 3, 74, 40, 5, 3, 935, 29, 225, 142 for ANSR-ABSLDEC, ANSR-ABSLOCB, ANSR-ABSLSHC, ANSR-DEEPCON, ANSR-HOTSPOT, ANSR-OCEANBD, ANSR-SHALCON, SCR-GENERIC, SOR-GENERIC, SZ-GENERIC, SZ-INLBACK, SZ-ONSHORE, SZ-OUTERTR). Magnitudes are 6.0, 6.1, …, 9.4 with `P(M) ∝ 10^−M`; they are exact. Cases are in a random order, and "first in its zone" means lowest in that order.
Why these sizes: Page's rule found 84 sequences a year; from the table's file date (March 2016) to the end of 2026 that is about 900, before reserved areas are taken out and with a rule that differs. 1,000 is that arithmetic, 500 a cautious half, 250 a pessimistic quarter. **None is a count.**

**The table's weights** for a region and magnitude are the 401 values of `a` and their weights `w` as in § 2, the dropping of the smallest included. `λ(a)` is `N(a)` for ten days from the origin. A case with productivity `a` succeeds with probability `1 − exp(−λ(a))`.

| World | Truth | Kind |
|---|---|---|
| **A** | each case draws `a` from the table's weights, independently | right |
| **B25, B50, B100** | a case's place in the table's distribution is shared within its zone: `z = sqrt(ρ)·U_zone + sqrt(1 − ρ)·E_case`, both standard normal; `a` is the smallest grid value whose cumulative weight reaches `Φ(z)`. ρ = 0.25, 0.5, 1 | right: each case alone has exactly the table's chance, and successes cluster |
| **C, C50** | the **corrected weights**: `w × exp(+10^−0.1 × λ(a))`, renormalised, which after Page's selection leave exactly the table's. C independent, C50 tied as B50. The **corrected chance** is the mean of `1 − exp(−λ)` under them | right against the corrected chance; against the printed chance the table is low by 1.22 on average, and that is reported and not capped |
| **D** revised magnitudes | as A; then every printed magnitude, of cases and followers, moves by −0.1, 0 or +0.1 with probabilities 0.15, 0.70, 0.15, independently. Mainshocks are drawn from 5.9 up and are cases if they read 6.0 or more afterwards; followers from 0.2 below the mainshock, with the plain law. The test sees the revised magnitudes | nuisance |
| **F141, F2, F3** | as A with every `a` of a region and magnitude moved up by one shift, weights unchanged and not cut again, chosen so that the mean chance over the weights is exactly 1.41, 2 or 3 times the table's | wrong |
| **G141, G2, G3** | as B50, with the same shifts | wrong, and successes cluster |
| **G2full** | as B100, with the shift of F2 | wrong under a full tie; reported |
| **E** larger magnitudes | as A, with `λ` multiplied by `10^(0.1 × (M − 5.0))`: small aftershocks as the table says and a slightly flatter magnitude law (1.26 at M 6, 1.58 at M 7) | reported |
| **Z50, Z100** zones misdrawn | as B50 and B100, but the test is told each case's zone as `2k − 1` or `2k`, each with chance one half: a map twice as fine as nature's | nuisance |
| **K, K50** a catalogue, the rule applied | 4,018 days and 100 before; 50 zones of 20 cells. Spontaneous earthquakes of M 6.0 or more: Poisson in time, zone `k` with rate proportional to `1/(k + 4)`, equal over its cells, the total set so that the mean number of cases is the size wanted (found in the rehearsal and fixed before the judged run). Each draws `a` from the table's weights (K50: tied as B50) and has followers of M 6.0 or more for 90 days, Poisson with mean `10^(a + M − 6.0) × ∫` over those days, at times drawn from the decay law, with magnitudes `∝ 10^−M`, in its own cell. Followers trigger nothing. 15 % of spontaneous earthquakes are deep, with their followers, and are removed. Then rule § 3 is applied | nuisance: an unrelated earthquake in the same cell can be a success |
| **K2** | as K with the shift of F2 | wrong, through the rule |

## 5. The tests, named beforehand

Each gives two one-sided answers, "too low" and "too high", each at 2.5 %. `D_z` is the successes less the expected number in zone `z`; `S` is the number of successes.

| | Test | Exact if |
|---|---|---|
| **T1** | **The exact sum of unequal coin tosses.** `S` against its exact distribution when each case is an independent coin with its own chance | cases are independent |
| **T2** | **One case a zone.** Only the first case of each zone is kept; then T1 | zones are independent, whatever happens inside one |
| **T3** | **A zone-robust test, calibrated on the table.** The statistic is `ΣD_z / sqrt(ΣD_z²)`. For each tie ρ in {0, 0.25, 0.5, 0.75, 1}, 999 tables of successes are drawn from the weights that go with the reference, with the zones, regions and magnitudes as they are; `p(ρ) = (1 + number as extreme or more) / 1,000`; each one-sided answer uses the **largest** `p` over the five | zones are independent, and sequences differ as the table says, with any tie on the list |
| **T4** | **The table's own worst case.** `S` against its 999 draws at ρ = 1 (the same draws); `p` as in T3 | zones are independent and no more than all of the table's spread goes with the zone |

T1 is the test on the short list. T2 is the cautious one. T3 is the one a statistician would call robust to clustering: a cluster-robust statistic, with its reference found by simulation and the least favourable tie taken (a maximised Monte Carlo test). T4 uses only what the table says about how much sequences differ.
Where the reference is the corrected chance, T3 and T4 draw from the corrected weights.

**T3 was changed by the attack, and the author had seen simulated results when it was.** The first draft compared the same statistic with Student's t. The attacker of the probability simulated it on seeds of its own and found it saying "too high" in about 10 % of B100 and "too low" in 0.1 %: the statistic is skewed. It proposed this calibration and reported, from its own runs, that it held in A and the B worlds and found G2 in about 83 % of repetitions at 500 cases. So the test now on the list was chosen knowing roughly how it would do. The judged seeds were not used, and the attacker's program is not the one judged.

**Forecast, written before any run of ours.** T1 finds a factor of 2 from 250 cases in F2 and says "wrong" in a fifth to two fifths of B50 and B100. T2 holds and finds a factor of 2 about one time in four. T4 holds everywhere; the total it must exceed settles near 1.7 times the expected number however many cases there are, so it reaches all of F2 with enough cases, about 80 % of G2 at best and under 70 % under a full tie: short of the mark at 1,000. T3 holds and finds G2 in a little over 80 % from 500 cases. **Under a full tie no test on the list finds a factor of 2 in more than about 60 %.**

## 6. The pass marks

Repetitions: 3,000 in each right world and size; 2,000 in F2 and G2; 1,000 elsewhere. Simulation error is allowed as three standard errors, since many cells are looked at.

**A test holds at a size** if:

- M1. In every right world (A, B25, B50, B100; C and C50 against the corrected chance), "too low" is said in at most 3.4 % of repetitions (2.5 % and the allowance).
- M2. In the nuisance worlds D, K, K50, Z50 and Z100, "too low" is said in at most 10 %.

"Too high" is reported for every cell and is not a mark: the question and its use (§ 7) are about a table that is too low. A test that says "too high" in more than 3.4 % of a right world is named as such on the page.

**A test finds a factor of 2 at a size** if "too low" is said in at least 80 % of repetitions in **both** F2 and G2. K2 and G2full are reported beside it, and the same for 1.41 and 3; the smallest factor found is named.

**A test passes** if at some size it holds and finds a factor of 2, and holds at every larger size tried. A pass is a pass **for ties up to one half**, and is printed so.

If only T2 holds, it needs more cases than can exist: STOP. If a test holds and finds a factor of 2 in F2 and not in G2, the answer hangs on how much of productivity goes with the zone, which nobody has measured: NOT SETTLED, advised as a stop.

## 7. What each outcome changes, written before the results

**Of the simulations.**

| Outcome | Then |
|---|---|
| **PASS** | A draft goes to `experiments/_drafts/`: the frozen counting rule and a program that prints only "enough" or "not enough", tested on SYNTHETIC catalogues, refusing anything real without a committed approval. The page puts one question to the owner, may the blind count run, **and advises no** |
| **STOP** or **NOT SETTLED** | K4(a) is closed by proposed ADR-0120 and no draft is written. The page says what would reopen it |

**Of the experiment on real sequences, if it were ever run.**

| Its answer | Who would do what |
|---|---|
| The printed chance is low by 2 or more | Against a published count (§ 2). If it held, it would be a fact about the upper tail of one table after 2014, and no more about how earthquakes trigger than that. It would go to RESEARCH_LANDSCAPE, and a correction would be a condition on AFTERSHOCK § 8's proposal |
| Not low by 2 | What Felzer et al. (2004) lead one to expect. The chance would stand with a printed bound |
| In between | The likely answer. **It could not be told from either**: with 1,000 cases and 52 expected successes, independent scatter alone is 14 %, so 1.2 and 1.5 are about one standard deviation apart before any clustering |

**No decision hangs on any row.** Nothing this repository issues uses the chance: the service's default is ETAS, and no rate model issues the prior alone. At USGS, by the attacker's report, the generic figure stands for hours before the sequence's own data replace it, and a single worldwide factor would not say which part of the table to mend. Nobody at USGS has been asked, and nobody is contacted by this work.

**So the advice to the owner is fixed now: do not run the count**, whatever the tests do. It is the standard of ADR-0114: a measurement with no use named beforehand is not made. What would change the advice is a use named by the owner and committed first, saying who does what at which factor; that factor, and not 2, would then set the pass mark, and a factor between 1.2 and 1.5 is out of reach by the arithmetic above.

## 8. Order, capacity and cuts

One process, `nice -n 19`, one thread, under 1 GB, in pieces that resume: one file of results for each world and size, skipped if present. At most 4 processor hours in all, counting the attackers' own runs; the judged run may take 2.

1. The program and its unit tests. Rehearsal on **rehearsal seeds** (base 777), 100 repetitions a cell, for the time and for K's rates.
2. A second, plain program written from this plan alone by an agent that has not seen the first. Marks: the reference `p` for 30 rows agrees to 1e-9; T1's two tail probabilities for 5 fixed lists agree to 1e-9; and in A, B50, F2 and G2 at 500 cases, with 400 repetitions of its own, each of its "too low" rates for the four tests lies within three combined standard errors of the first program's.
3. **The judged run, once**, on the held-back seeds: base 20270102, one stream for each world and size. Nothing is tuned after it. If it has to be repeated for a fault in the code, the fault and both results are reported.

**Cuts if time runs short, in this order:** E; K50 and K2; the size 250; G141, F141, G3 and F3; then half the repetitions, with the allowance widened to match. Never cut: A, the three B worlds, C, C50, F2, G2, G2full, Z50, Z100, and the four tests.

## 9. What this cannot show

- **The worlds are the table's own model.** Followers are Poisson given `a`, with no cascade and no swarms. T3 and T4 draw their reference from that model, so they hold against the table's own idea of how sequences differ, and no further.
- **Nobody knows ρ, or what a zone is.** 50 zones with these shares are made up. Z halves them once.
- **The rule selects a population that is not the table's.** "Any size" blocks first earthquakes in places already active at M 6, which the table was fitted with. The B and G worlds apply no blocking. Which way that moves a real count is unknown without counting.
- **Place is a cell.** Location errors, great earthquakes whose zones last for years, and a second shock whose magnitude is measured worse than the first are not simulated.
- **The corrected chance is exact in C because we made C.** On real sequences it would be our arithmetic on the table's model, and it moves from 1.10 to 1.22 with the cut of the Gaussian alone.
- **A "wrong" is about a printed number**, and a right one says nothing about whether earthquakes can be predicted.
- Page's supplement was not read. All agents are the same kind of model as the author.

## 10. Before this was committed

Two agents attacked the first draft, one its probability and one as a USGS aftershock forecaster who holds that the question is foreseeable or already answered. Eighteen findings, three of them called fatal; what each said and what was changed is in [attacks.md](attacks.md). In short: the third test was replaced, the corrections of § 2 were recalculated and the rounding factor withdrawn, a published count was found and read, six rule and world definitions were made exact, and the advice of § 7 was fixed before any run.
