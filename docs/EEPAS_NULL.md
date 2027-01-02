# Does the published EEPAS gain need precursors? A test on invented catalogues

**Status: accepted 2027-01-02 with [ADR-0108](adr/0108-eepas-null.md). Everything here is SYNTHETIC**: catalogues drawn from laws we chose. No real earthquake row was read, fitted or scored; the only real numbers are ones printed in papers.
Intervals are spreads over simulated catalogues, not calibrated intervals for real data ([ADR-0082](adr/0082-inference-under-clustering.md)).

## For the owner: one page

*Four words first.* **EEPAS** is a model in which a rise in medium-size earthquakes comes years before a large one. **PPE** is the smooth map it was compared with: large earthquakes come near where large ones came before. **ETAS** is the standard aftershock model. **A nat a target** measures skill: 0.81 nats
means about 2.2 times the probability, on average, on each large earthquake that came.

**The question.** Rastin & Rhoades (2026) report that EEPAS beats PPE worldwide for M ≥ 7.45, by 0.54 nats a target where it was fitted (85 earthquakes, 1994 to 2013) and 0.81 where it was tested (19 earthquakes, 2014 to 2019). Does that need precursors, or would a world of ordinary clustering show it too?

**There is no formal verdict.** We fixed rules before the run, and one check failed: our main invented geography makes PPE gain 1.37 nats over an even map where the paper has 1.67, and the rule allowed a miss of 0.25. So both verdicts are withheld. The rest is description.

**What we saw.**

1. **Worlds without any precursor gave EEPAS a large gain over PPE in every setting tried.** In the two geographies that did pass the check, the average was 0.67 and 1.25 nats in the fit and 0.59 and 1.06 in the test, against the published 0.54 and 0.81. That is from about three quarters of the published test gain to more than all of it.
   How often a world reached *both* published numbers depends strongly on the geography: 81 of 100 in one, 9 of 100 in the other. The one with 81 gives EEPAS far more than was published, so it is sharper than the Earth in that respect; the one with 9 fits the published numbers better. Neither copies the paper's pattern in the test years (§ 7).
2. **In these worlds clustering is not the cause; the map is.** Worlds with no clustering at all gave the same gain or a little more. Whether the same holds for the published gain is not shown. PPE draws its map from a few large earthquakes, with a wide blur. EEPAS also uses about 25 times as many medium ones, so it knows better *where* large earthquakes happen, whether or not anything announces *when*.
   A plain fixed map drawn from the same medium earthquakes did as well as EEPAS in the fit, or nearly, and better in the test.
3. **19 earthquakes were too few in our trials.** We planted precursors as strong as the paper's and compared EEPAS with ETAS. With 19 targets the test found them in 36 to 47 % of worlds, or 41 to 59 % when EEPAS was given the sharper map. With 40 it was 58 to 72 %, or 59 to 75 %. Our worlds are kinder than the Earth in some ways: no errors in the catalogue, and we know what "no precursors" looks like.

**What this does not say.** It does not show that EEPAS is wrong. The paper has a harder comparison, which adds EEPAS to a mix that holds a strain-rate map: 0.26 to 0.29 in the fit and 0.37 to 0.43 in the test. Its 95 % limits in the test lie above zero (about 0.14 to 0.62, read off the paper's figure). A strain map may already supply the missing sharpness. **We did not simulate it, so that result stands untouched.** EEPAS has also beaten smooth maps in forecasts made in advance, in New Zealand and California (§ 6).

**What you have to decide.**

- **Accept [ADR-0108](adr/0108-eepas-null.md)?** It proposes no test of EEPAS on these 19 earthquakes, and that any later one must beat a sharp fixed map and ETAS, not only PPE. We advise yes. **Decided 2027-01-02: yes.**
- **Repeat the run with a better main geography, on new random numbers?** About 2 to 3 processor hours. We advise no: the answer depends mostly on an invented geography, and a repeat would only pick another one. But it could come out either way. Without the failed mark the first rule would read "undecided" only because one variant of EEPAS reached both numbers in 1 world of 50, and two of our three clustering laws were not run in a geography that passed.

---

## 1. What was done

The [plan](../experiments/_eepas-null/plan.md) was committed before the code and amended twice before the judged run. Both amendments followed trial worlds whose outcomes had been seen, and both say so; the second (§ 6b) answered a hostile review. Before it: [what has been published](../experiments/_eepas-null/literature.md) and two separate derivations
([ours](../experiments/_eepas-null/derivation.md), [independent](../experiments/_eepas-null/derivation-independent.md)). The independent one predicted that most of the false gain would come from the map. Ours had missed it.

Each world is a globe with events of M ≥ 5.95 over the length of the published record, about 4 targets a year. The models are fitted on 20 years and tested on the next 6, with the published 50-day lag.

| World | What is in it |
|---|---|
| P | No clustering. Places fixed, times random |
| A, B, C | Ordinary aftershock clustering: one published Chinese-trench fit; a long-memory global one; eight margins that differ |
| D | Stress builds and is released, a deliberate stress test; not part of the verdict |
| H1, H2 | World C with planted precursors: 74 % or 37 % of large events follow the published EEPAS pattern |
| E1 | Everything drawn from EEPAS itself; used for checks |

2,160 worlds were drawn, none failed, in 2.64 processor hours of a ceiling of 4. [Evidence](evidence/eepas_null.json); every world's scores are in `experiments/_eepas-null/worlds.tar.gz` (2 MB).
After the run the judging program stopped on a table of expected counts, for worlds where the variant with weights had not been fitted. One line was corrected; no mark, rule or verdict uses it.

## 2. The marks

| Mark | Result |
|---|---|
| K1 A slow program by another agent agrees | **passed**: worst relative difference 5.8e-10, limit 1e-8. Not compared: the even map (a constant) and the mix of ETAS and PPE (a sum of two models that were) |
| K2 The simulator matches theory | **passed**: smallest p 0.0014 of 36, limit 1e-4 |
| K3 Rates of targets and of medium events | **passed**: within 5 % for all five laws |
| K4 Drawn against expected EEPAS counts | **passed**: z = 1.15, limit 4 |
| K5 The optimiser | **passed**: 100 % of worlds, 98 % asked |
| **K6 The main geography gives PPE its published gain** | **failed**: 1.37, needed 1.42 to 1.92 |
| R EEPAS's own parameters are recovered when it is true | **passed**, on worlds E1 only |

K6 withholds both verdicts. The calibration on 20 worlds had given 1.46; on 200 it came out at 1.37. The first version of this mark also asked for PPE's published *test* gain within 0.35; the second amendment dropped that, and the 50 km geography would have missed it (1.70 against 1.22).
Without K6, the rules would have read **"undecided"** for the false gain and **"could not settle it"** for 10, 19 and 40 targets.

## 3. The false gain

Nats a target. Mean, and in brackets where 95 % of single worlds fall. "Both" counts worlds that reach 0.54 in the fit and 0.81 in the test.

| Geography (blur, unevenness) | World | PPE over even map, fit (test) | EEPAS over PPE, fit | EEPAS over PPE, test | Both |
|---|---|---|---|---|---|
| *Published* | | *1.67 (1.22)* | *0.54* | *0.81* | |
| main: 25 km, 0 | no clustering | 1.49 (1.63) | 1.61 [1.25, 1.99] | 1.43 [0.61, 2.11] | 186 of 200 |
| | clustering (C) | 1.37 (1.51) | 1.49 [1.16, 1.91] | 1.32 [0.52, 2.05] | 181 of 200 |
| **50 km, 1** (admissible) | no clustering | 1.54 (1.74) | 1.34 [1.01, 1.72] | 1.12 [0.51, 1.66] | 87 of 100 |
| | clustering (C) | 1.55 (1.70) | 1.25 [0.89, 1.64] | 1.06 [0.48, 1.65] | 81 of 100 |
| **200 km, 2** (admissible) | no clustering | 1.47 (1.57) | 0.70 [0.48, 0.96] | 0.61 [0.17, 1.03] | 22 of 100 |
| | clustering (C) | 1.52 (1.57) | 0.67 [0.43, 0.91] | 0.59 [0.13, 0.94] | 9 of 100 |
| 100 km, 1 | no clustering | 1.26 (1.34) | 1.02 [0.75, 1.36] | 0.86 [0.05, 1.44] | 57 of 100 |
| | clustering (C) | 1.21 (1.31) | 0.99 [0.72, 1.28] | 0.81 [0.12, 1.30] | 57 of 100 |

- **Laws A and B** at the main geography gave 1.40 and 1.45 in the fit, 1.27 and 1.25 in the test.
- **Clustering added nothing.** World C less world P, with standard errors, in the order of the table: fit −0.12 ± 0.02, −0.09 ± 0.03, −0.02 ± 0.02, −0.03 ± 0.02; test −0.11 ± 0.04, −0.07 ± 0.06, −0.02 ± 0.03, −0.05 ± 0.05. So it took gain away in the two sharper geographies in the fit, with no clear difference in the others.
  At the main geography A had 0.21 less in the fit, B 0.16 less, and the stress-release world D 0.69 less.
- **Many fits end at the edge of the ranges the paper allows.** In world C the magnitude step `aM` sat at its upper limit in 36 to 50 % of fits and the spatial scale `σA` in 22 to 50 %. So the gain depends on those ranges; wider ones were not tried. No fit failed to converge.
- **No single earthquake makes the gain.** Without each world's worst target the test gain in world C was 1.41, 1.19, 0.68 and 0.91.
- **With aftershocks weighted down**, as in the Italian studies, little changed: 1.23 in the fit at 50 km. At 200 km, 1 world of 50 reached both.
- **The published gain is smaller than the 50 km worlds' in the fit**, outside their 95 %. Those worlds are sharper than the Earth in this respect. The 200 km worlds contain 0.54 and come close to EEPAS's published total over an even map (2.20 and 2.15, against 2.21 and 2.03; noticed afterwards). There 0.81 or more in the test came in 10 worlds of 100.
- About 0.10 of the published 0.81 is a difference in how many earthquakes the two models expected (our arithmetic), not in where or when.

## 4. Where the gain comes from

World C, nats a target:

| Geography | Fixed map from medium events, over PPE: fit, test | EEPAS over that fixed map: fit, test | Lagged ETAS over that fixed map: fit, test |
|---|---|---|---|
| 25 km, 0 | 1.56, 1.46 | −0.07, −0.14 | 0.01, 0.01 |
| 50 km, 1 | 1.26, 1.17 | −0.01, −0.12 | 0.01, 0.01 |
| 200 km, 2 | 0.67, 0.66 | 0.01, −0.07 | 0.02, 0.02 |
| 100 km, 1 | 0.98, 0.89 | 0.01, −0.08 | 0.02, 0.01 |

Where precursors were planted (H1), EEPAS did beat the fixed map, by 0.19 to 0.24 in the fit and 0.13 to 0.15 in the test. So the comparison with a sharp map can tell the two apart on average, where the comparison with PPE gave large gains in both.

Others have met this before. On simulated catalogues from a physics model without strong aftershock clustering, EEPAS gained 0.54 over PPE in the fit and 0.34 in the test, and 0.65 to 0.91 in a 2017 study. Neither set it against a sharp map or ETAS (literature file, § 1.6).

## 5. Could 19 earthquakes settle it?

Share of H1 worlds in which EEPAS beat its rival by more than worlds of ordinary clustering do 97.5 % of the time (laws A, B and C at the main geography, only C at the others). The rival is the best mix of lagged ETAS and PPE. Brackets: bootstrap interval.

| Geography | 10 targets | 19 targets | 40 targets |
|---|---|---|---|
| 25 km, 0 | 30 % [16, 42] | 47 % [26, 56] | 66 % [51, 75] |
| 50 km, 1 | 21 % [13, 41] | 36 % [16, 48] | 58 % [45, 69] |
| 200 km, 2 | 23 % [14, 55] | 47 % [31, 65] | 72 % [55, 83] |
| 100 km, 1 | 16 % [8, 35] | 38 % [18, 55] | 64 % [44, 79] |

- Giving EEPAS the sharp map as its background helped: 41 to 59 % at 19 targets, 59 to 75 % at 40.
- **These are not upper limits**, though the plan (§ 6b, item 6) called them that. The planted precursors have the published form, but the rest of the world is not PPE. So EEPAS as published fits these worlds badly: its share for PPE went to its limit of 0 in 50 to 64 % of them, where 0.26 was planted.
  In worlds drawn wholly from EEPAS (E1) it was found in 53 % at 19 targets and 84 % at 40. A reviewer who scored the *true* precursor rates over the sharp map found 52 and 57 % at 19, and 84 and 93 % at 40, in the two geographies that passed.
- **Worlds with no clustering (P) pass the line too often** in places: 3 to 5 of 100 at 19 targets, and 9 of 100 at 200 km and 40 targets, where 2.5 was meant. With P among the worlds to beat, the table's 19-target column would read 39, 34, 23 and 31 %. World D passed in 3 of 60, or 5 %, at 19.
- **These worlds do not copy the paper either.** With precursors planted, PPE gains only 0.88 to 1.12 over an even map in the fit (published 1.67), and EEPAS 1.09 to 1.44 over PPE (published 0.54). "Passed" above was judged on worlds without precursors.
- With half as many precursors (H2) the test found them in 2 worlds of 100 at 19 targets, no better than chance.
- The planted effect is worth 0.14 to 0.15 nats a target over the rival.

## 6. Correction to an earlier page

[PROGRAMME_REVIEW](PROGRAMME_REVIEW.md) said that no comparison of EEPAS with ETAS was found. **That was wrong.** There are at least four, all regional: Greece (Console et al. 2006), New Zealand and California (Rhoades 2013), and two for Italy (2023), each [`single-study`]; some we could read only as abstracts.
- The study of New Zealand and California puts the change-over, from ETAS ahead to EEPAS ahead, at six months and two years.
- In Italy EEPAS's lead was significant only at 5 and 10 years, and at no length for first shocks alone, against an ETAS that looks handicapped (our inference). The second Italian study, by alarms, found EEPAS behind ETAS. In Canterbury (Rhoades et al. 2016), tested afterwards, ETAS did better than both EEPAS versions at a 25-year lag.
- We found no comparison with ETAS made in advance. Against smooth maps there are two, in New Zealand (about 0.5 nats) and California, run with the model's authors; both favour EEPAS, though in New Zealand only in the years from 2013. This study does not address them.

We found none for the whole globe at M ≥ 7.45, and no test of EEPAS on catalogues simulated from ETAS.
Details and what we could not open: [literature](../experiments/_eepas-null/literature.md).

## 7. Limits

- **The strain-rate models were not simulated.** The published 0.37 to 0.43 is neither supported nor weakened by this.
- The geographies are inventions: smooth blur around random lines, not real plate boundaries. The answer depends on them more than on anything else.
- **The paper's pattern in the test years is not copied.** There PPE lost 0.45 from fit to test (1.67 to 1.22) and EEPAS's lead grew by 0.27. In our worlds PPE lost nothing on average and EEPAS's lead shrank. A rise of 0.27 or more came in 11 and 6 worlds of 100 in the two geographies that passed. We matched only PPE's gain in the fit.
- **Slow clustering over decades was not tried.** It is close to what EEPAS claims to see, and is a rival explanation that is still open.
- One target count and threshold. No errors in place or size, and no depth. Planted large events have no aftershocks of their own.
- The published value of one EEPAS constant does not match the paper's own figure; we used the printed formula.
- **Published outcomes steered this.** The geographies were chosen to match the paper's fit and test gains, and its test years 2014 to 2019 overlap windows Rupture reserves in Nepal and may overlap others. Nothing was chosen from a row, but no later test should treat those 19 earthquakes as unseen.
- No seismologist has read this.

## 8. Why no real test is drafted

The plan permits a draft, without asking for one, if the first verdict does not close the idea and the recovery mark R passes. R passed, and a withheld verdict closes nothing. So not writing one is **our judgement**, and not the rule's. The reasons: in these trials 19 targets found planted precursors in at most about six worlds of ten,
and the outcomes of those 19 are published and were used here. A fair test would need a sharp fixed map and ETAS as rivals, many more targets, and earthquakes whose outcomes nobody has used. More targets mean either waiting, at about four a year, or a
lower threshold in a region. The second is a different claim, partly tested already (§ 6).
