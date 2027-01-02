# The two readings compared

Written 2027-01-01 by the lead session, after [reader A](reader-a.md) was committed and [reader B](reader-b.md) had returned. Nothing was computed and no catalogue was opened. **SP2026** is Sornette & Petrillo (2026), arXiv:2611.41350v1.

## 1. Where the two agree

On everything a program needs from SP2026, the two records agree, digit for digit where a digit is printed:

- **Data**: one relocated Southern Californian catalogue, a rectangle of 2.5° by 4°, local magnitudes to 0.01 from 1.5, lower edge 1.495. Seven development years; the first 300 days history only; everything fitted before 2019 and frozen; 9,568 targets scored in 2019 to 2022, in 5,309 components.
- **Parents**: none assigned. Every earlier event within 300 days and 50 km is a candidate with a weight from a triggering rate, against a background of forty cells. The weights do not use the target's magnitude. The same five fitted constants and two fixed ones.
- **Laws**: the two-branch density and its normaliser; the smooth law with a slope `g` in the mother's magnitude; three parameters each; local exponents for each cell.
- **Score**: the log of the bin's probability under the mixture, renormalised above the scoring cut; the sum of differences in nats.
- **Error**: components within 1 km and 1 day; the printed variance formula; conditional on the fit.
- **Cuts**: the dynamic threshold in full; the two exclusions; the rate caps by name only.
- **The authors' nulls**: 128 and 128 catalogues; 99th percentiles 8.12 and 6.89 nats; median fitted contrast 0.046 and 0.045; planted runs at 0.37 and 0.74 all above.
- **Every number of Table 2** and of the threshold table.

## 2. Where they differ, and what we take

| Point | Reader A | Reader B | Taken |
|---|---|---|---|
| The gain the fitted law itself expects | "2.6 × 10⁻³ a target" and "15.84 nats summed", noted as not the same quantity | 15.84 nats expected against 24.84 realised | **15.84 nats, 0.00166 a target.** A read an extraction, B the text. The realised gain is 1.57 times what the fitted law expects of itself |
| Source of the rate cap | a published rate-dependent method, unnamed | Hainzl (2016, *SRL*), which B could not open | Hainzl (2016, *SRL*); the rule stays open |
| Smallest mother | not noted | a minimum mother magnitude `H`, 1.5 in the primary run | `H` = 1.5: every kept event is a candidate |
| A test on the development total | not noted | none printed; 24.84 / 10.46 = 2.37 is B's arithmetic | our rule "claimed" (gain above 1.645 errors) is **ours, modelled on the authors' forward test**, and is said so |
| The backcast | a frozen replication | the authors say part of those years was used to screen completeness | not a clean replication |
| Self-checks | not noted | a pair statistic with the opposite sign to the law's expectation, unused by the authors; a histogram of differences with an excess at zero | recorded; not simulated |
| A third party's pilot | not seen | one person's repository: on 8,727 targets the sharp corner gains 0.28 nats over a corner 0.2 wide | recorded as `unverified`; it bears on "sharp or smooth", not on whether there is dependence |

Neither reader found the constants of the authors' null generators, the number of targets the rate caps leave, or any code.

## 3. Open choices, and what the plan does with each

| Open in the source | Plan |
|---|---|
| Objective and algorithm of the occurrence fit; smoothing of the background | maximum likelihood; one rate for each cell, which is also how our worlds are built, so the background is specified rightly. A real background clusters inside a cell: **not simulated** |
| Normalisation of the truncated kernels | unit mass on the truncated supports |
| Local exponent and its regularisation; whose cell | a shrunk maximum-likelihood exponent, 50 pseudo-events; the target's cell |
| Whether each law refits `η_a`, `η_b`; the objective of the magnitude fit | yes; the training log score |
| Whether the contrast may be negative | yes, with a variant that forbids it |
| The rate cap | four readings: whole box or 20 km, limits 100 and 200, target left out |
| Whether a cut refits the occurrence constants | no; magnitude laws only, as the dynamic threshold is printed |
| Distance for components | on the map (our worlds have no depth) |
| The null generators | ours are declared in full; W6 only resembles the authors' second null |
| Magnitude types, depth, harmonisation, elliptical weights, the adaptive and stepwise rivals | **not simulated** |

## 4. The rivals, as far as they were read

Reader B's Part 2 is the record; the lead session did not read these. What bears on the plan:

- **The abstract** (Zhuang, Petrillo, Zhan & Wu 2025) [`unverified`]: declustering above completeness and a neural comparison find nothing significant; no size, no catalogue, no threshold. The paper it announces was **not found**. A seminar listing says that on synthetic catalogues the network learns a false dependence from missing events; no size.
- **Nandan, Ouillon & Sornette (2019)** [`single-study`], read in selected passages: the same corner law, in-sample. Its own null with independent magnitudes gave spurious contrasts of 0 to 0.16 and rejected the plain model in 7.9 % of 10,000 catalogues at a nominal 5 %. Its incompleteness nulls are described as not reproducing the dependence; sizes not read.
- **Corrado, Herrmann & Marzocchi (2025)** [`unverified`: publisher refused, abstract page down]: said in search summaries to show that missing events alone give significant correlation in synthetic catalogues. It may hold part of what this study measures; **we could not open it**.
- **Older statistics** (successive magnitudes against reshuffling: Lippiello et al. 2008, 2024; Xiong et al. 2023; Taroni 2024; Mikami & Hatano 2026): another family of tests. Taroni finds the correlation gone once a day after each magnitude 6 is removed. **None of these is run here.**
- **No source read measures, in one design, what missing events, magnitude error and a patchy b-value each give when magnitudes are independent.** The search agent looked for such a study and did not find one. We do not claim to be first: two likely places (Corrado et al.; Zhan et al.) could not be read.

## 5. Earthquakes of the project's reserved years that were seen

California from 1998-01-01, and Nepal and Türkiye from 2022-01-01, are reserved.

- **Both readers** saw SP2026's results on Southern Californian events of 2008 to 2015, 2016 to 2022 and 2023 to 2025: totals, the share owed to the Westmorland and Calipatria swarms (2020 and 2021), a figure for their cell in 2012, and the share owed to the first hour after events of magnitude 4 and more. No single earthquake's result beyond those.
- **Reader B alone** also saw: a neural model's result for the 2019 Ridgecrest foreshock and mainshock (Berman et al.); a third party's totals for 2019 to 2022; totals over Californian catalogues that run past 1998 in seven older studies (listed in its record); parameter changes named at Hector Mine 1999 and El Mayor-Cucapah 2010.
- **Nepal and Türkiye**: nothing, in any source.

Through this page the two agents that attack the plan, and anyone who reads it, have seen the totals of the first item. **None of them should choose the rules of a real test of this law on Californian events from 1998 on.** No value beyond those the recipe needs is written in this repository.

## Added after the plan was attacked (2027-01-01)

- **The first-hour exclusion** is an evaluation subset of the primary fit; the page states a refit only for the runs with a higher cut. Checked on the page through a fetching tool.
- **The rate caps**: two tools' summaries of the page say the rates are local. The stretch of the page returned verbatim says only that the two cuts are adapted from a published method. Neither reader saw a distance, whether a target is dropped, or how many remain.
- **Which contrast goes with which cap** (0.380 with 100 a day, 0.384 with 200) is read from a summary's "respectively".

