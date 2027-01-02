# The predictability budget: can it be measured?

**Status: accepted 2027-01-02 with [ADR-0105](adr/0105-predictability-budget.md). Everything here is SYNTHETIC**: catalogues drawn from laws we chose. No real
earthquake was read, fitted or scored. Intervals are spreads over simulated catalogues. None is a calibrated interval for real data ([ADR-0082](adr/0082-inference-under-clustering.md)).

## For the owner: one page

*Three words first.* **ETAS** is the standard aftershock model and our best baseline. **ETAS-I** is a version for catalogues that miss small early aftershocks. **A nat an event** measures skill: 0.09 nats
means about 9 % more probability, on average, on each earthquake that came.

**The question.** How far could earthquakes be forecast at best, and how much of that is left for something better than ETAS? The roadmap wanted "what is left" as the yardstick for every gain, and
said to drop it if it could not be measured. We tried it on invented catalogues, where the right answer is known.

**The answer has two halves.**

1. **If ETAS is exactly right, its predictability can be measured.** In catalogues made by ETAS itself, two of our three methods came within 25 % of the known answer nine times in ten from about 300 earthquakes. The simplest method, the
   model's own score, needed 1,000. Real catalogues will need more, and how many was not tested.
2. **We found no way to measure what is left beyond ETAS.** We invented a world where a perfect forecaster gains about 0.09 nats an event over ETAS. A published warning sign should
   say "your model is missing something". Our test of it fired in 1 of 40 catalogues of 1,000 earthquakes and in 0 of 12 of 3,000. It tells you *that* a model fits badly, if the fault is gross. It never tells you how much is left.

**Why more data is not the cure.** The first half assumes that ETAS is the whole truth. It cannot see what ETAS leaves out, such as stress, slow slip or fluids. So a budget made this way is a fact about the model and not
about the Earth, and it is no ceiling. In a catalogue as large as California's (55,828 earthquakes) the warning sign might fire for a gap this big. We did not test that, and any flaw in our ETAS would set it off too.

**What does show a gain** is a better forecast, scored on the same earthquakes. In the invented world the perfect forecaster, told the true law and every earthquake's hidden productivity, beat fitted ETAS in 40 catalogues of 40. That is the best case: nobody has
built such a forecast. Where the gain was tiny, between ETAS and ETAS-I, the same comparison did not find the better model reliably.

**What the true law gains over ETAS, in the worlds we built.** Examples, not limits:

| World | Gain, nats an event |
|---|---|
| ETAS is true | 0, by definition |
| Early aftershocks go unrecorded in the way ETAS-I assumes, and ETAS is told which | not distinguishable from 0 (below about 0.0003) |
| Each earthquake's productivity is 1.6 or 0.4 times normal, and somebody can tell which | 0.09 over ETAS fitted to the same catalogue, 0.10 over ETAS at its true parameters |

**How sure is it?** The rules for the verdict were fixed before any result. The first run ended with *no verdict*, because one of our two ways to calculate the known answer was 0.8 % off. We found the cause, declared the repair, and repeated the comparisons that had
failed on simulations never used before. They then agreed. The second half never used the faulty part and was not run again. It rests on one invented world, one test and at most 3,000 earthquakes. Three agents
who did not write this tried to break it. One recounted the main figures with its own program and they held; the reasons given for the second half were wrong at first and are corrected here.

**What you have to decide.**

- **Drop "share of what is left" from the roadmap?** We advise yes, and to report only the difference between two forecasts. Three things would go: the fourth layer of the evaluation plan ([ROADMAP](ROADMAP.md) § 10.1), the same share
  in track T3, and T3's promised table of budgets for 5 to 10 regions. **Decided 2027-01-02: yes.**
- **Keep the code as a description of a model?** We advise yes. It costs nothing. **Decided 2027-01-02: yes.**
- **No run on real earthquakes is proposed**, so there is no draft to approve. Its number would be about ETAS, not about the Earth.

---

## 1. Definition

Let `λ` be the rate of a point process given its past, and `λ̄` its mean. The information rate over the Poisson process with the same even mean rate is

- per event: `G = E[λ ln(λ / λ̄)] / λ̄`, in **nats an event** (divide by 0.693 for bits);
- per unit of time: `R = λ̄ G`, in **nats a day**, for a stated region.

A forecaster who knows the law gains `G` over Poisson on average, and nobody with the same information gains more. For law C in a square with 1,000
events in 30 years, `G` = 4.45 nats an event and `R` = 0.41 nats a day.

**Parts.** The chain rule splits `G`, in an order that has to be declared. Ours: *time* (when, for the whole region), then *space* (where, given when), then *magnitude* (how large, given when and where).

What the definition does not say, and the roadmap did not notice:

- **The reference is even in space.** Most of the space part is that earthquakes happen near earthquakes. A better reference makes it smaller.
- **The split depends on the region.** For law C the time part falls from 1.48 to 0.21 as the square grows from 300 to 30,000 events. A time part without its region means nothing.
  The total changes little (law C 4.43 to 4.46, law N 2.71 to 2.87), but only because our background is even. With a real, uneven one it would depend on the region too. That was not tested.
- **ETAS has no magnitude part.** It draws magnitudes independently of the past. One could appear with missing events, but as bookkeeping and not as knowledge of size.
- **With a branching ratio of 1 or more there is no long-run budget**, because there is no long-run rate. The published Türkiye fit is at 1.044. Its number holds only for a stated window, here the 30 years that follow 15 years from an empty start.
- **It is conditional on the information used.** Catalogue history alone gives one budget; strain or waveforms could give a larger one. A budget under ETAS says nothing about them.
- **"H(Poisson) − H(ETAS)" is what ETAS would take if it were true.** What it takes from real earthquakes is its score over Poisson. What is left is the true law's score less that, and the true law is unknown.

## 2. The truth, by two routes

**Route 1** draws catalogues from the law and sums `ln λ` at the true parameters. **Route 2** simulates nothing: the rate is a sum over independent clusters, so its Laplace transform solves a
non-linear integral equation, and `E[λ ln λ]` follows from the transform. They share the law's formulas and no other code. A separate derivation by an agent that had not seen ours matched Route 2 within 0.1 %, on parameters of its own.

The laws take their numbers from published fits (N: Nepal, C: California, T: Türkiye), with an even background and magnitudes cut at the top. M is invented: every event is equally productive, and magnitudes run larger for a day after an event.

| Law | Part | Route 2 | Route 1 ± standard error |
|---|---|---|---|
| N (branching 0.689) | time | 1.158 | 1.144 ± 0.012 |
| | time and space | 2.888 | 2.885 ± 0.007 |
| C (0.953) | time | 1.289 | 1.287 ± 0.009 |
| | time and space | 4.451 | 4.452 ± 0.006 |
| T (1.044) | time | 2.400 | 2.336 ± 0.050 |
| M (0.70) | time | 0.660 | 0.661 ± 0.003 |
| | magnitude | 0.0079 | 0.0079 ± 0.0002 |

Nats an event, for a window of 30 years after 15 of run-in. The time-and-space rows and law T are from new simulations made for the repair; the others passed in the first run and were kept. The time rows are each for one background rate and compare with each other only there.

**The first run failed here**, and [its file](evidence/predictability_budget.json) stands. Route 2's step in distance was too coarse: law C gave 4.486 against 4.431 ± 0.013. Halving that step settles it (4.451, then 4.448). The repair, its new simulations and
what we already knew were [committed before it ran](../experiments/_predictability-budget/plan.md). Law T failed its first comparison too, only because the simulation's error was larger than allowed. It got three times as many new catalogues. It is checked to 2 or 3 % only, and every simulation of it, a reviewer's included, lay about one error below Route 2.

## 3. Estimating it from one catalogue

Three estimates, all from an ETAS fit: *realised* (the fitted model's score over Poisson), *own synthetics* (the mean of that score over 19 catalogues drawn from the fit), and *calculated* (Route 2 at the fitted parameters).
The table gives the median and, in brackets, the 5th to 95th percentile, as a share of the truth.

| Events | Law | Realised | Own synthetics | Calculated |
|---|---|---|---|---|
| 300 | N | 0.97 (0.78 to 1.27) | 0.96 (0.82 to 1.12) | 0.97 (0.84 to 1.12) |
| | C | 1.05 (0.89 to 1.18) | 1.02 (0.85 to 1.11) | 1.01 (0.82 to 1.12) |
| 1,000 | N | 1.01 (0.88 to 1.13) | 1.02 (0.89 to 1.10) | 1.00 (0.91 to 1.07) |
| | C | 1.02 (0.96 to 1.10) | 1.02 (0.95 to 1.07) | 0.99 (0.93 to 1.05) |
| 3,000 | N | 0.98 (0.92 to 1.04) | 1.00 (0.96 to 1.04) | 0.99 (0.97 to 1.04) |
| | C | 1.02 (0.99 to 1.04) | 1.01 (0.99 to 1.03) | 1.00 (0.97 to 1.02) |

40, 40 and 15 catalogues a row. At 10,000 events, scored at the true parameters, 12 catalogues each lay between 0.97 and 1.04.

- **Two shortcuts, both declared.** Catalogues with less than half or more than twice the nominal number of events were thrown away: 11 to keep 40 for law C at 300, 1 at 1,000, none for law N. Fits started at the true
  parameters; from another start, eight fits a cell at 300 and 1,000 reached the same score. The fitted branching ratio reached 1 in 5 of 40 (C, 300), 4 of 40 (C, 1,000) and 2 of 40 (N, 300). Means are in the evidence file.
- **The parts are harder than the total.** At 300 events the time part of the realised estimate runs from 0.63 to 1.36 of the truth for law N.
- **It is stable.** Fixing one parameter at zero, or redrawing magnitudes with an error of 0.1 and dropping 3 % of rows, moved the realised total by at most 2.1 % and the calculated one by at most 6.5 %, on 20 catalogues of 1,000 of law C.
- **So the roadmap's own failure, a spread of a factor of ten, did not happen in the cases tried.** The widest spread of a total, 97.5th over 2.5th percentile, was 1.8.
- **This is the easy case.** ETAS is the true law, the background is even, the magnitude law is known and nothing is missing. Real catalogues have none of that, and the spread there will be larger.

## 4. Is anything beyond the model visible?

**The over-performance diagnostic.** Zhuang and Sornette say that a model which scores better on real data than on its own synthetics has not reached the ceiling. They give no test, so we made one: flagged if the real score is above all 19 synthetic ones, which happens 1 time in 20 by chance.

| Fitted model | Events | Flagged |
|---|---|---|
| The right one | 300 and 1,000 | 5 of 160 |
| Half the true branching ratio, not fitted | 1,000 | 20 of 20 |
| ETAS where a richer law is true, 0.09 nats left | 1,000 | **1 of 40** |
| | 3,000 | **0 of 12** |

It catches a grossly wrong model and not a slightly wrong one. **Part of that is our construction.** The synthetics are scored at the fitted parameters and not fitted again, while the real score comes from parameters
adapted to its own catalogue. For law C at 1,000 events the synthetics scatter by 0.19 nats and the real score, about their mean, by 0.11, so the test fires too rarely. Fitting every synthetic again would sharpen it.
A reviewer's rough correction, made after the fact, gives 5 of 40 and 3 of 12: still far below the 80 % asked for.

**It does not measure what is left.** We had meant "realised less own synthetics" as an estimate of the gap, and set mark C4 on its scatter. A reviewer showed that it is no such thing: the true law's score appears nowhere in it.

| Fitted model | Events | True gap | Realised less own synthetics: mean ± error (scatter) |
|---|---|---|---|
| ETAS where ETAS is true (law C) | 300 | 0 | 0.125 ± 0.030 (0.187) |
| | 1,000 | 0 | 0.043 ± 0.017 (0.111) |
| | 3,000 | 0 | 0.012 ± 0.018 (0.070) |
| ETAS where the richer law is true | 1,000 | 0.094 | 0.100 ± 0.019 (0.122) |
| | 3,000 | 0.095 | 0.088 ± 0.017 (0.058) |
| Half the true branching ratio | 1,000 | about 0.3 to 0.4 | 2.38 ± 0.03 (0.153) |
| An even Poisson process, whatever is true | any | up to all of it | 0, by algebra |

That it came near 0.09 in the richer world is chance. More events would make it precise, not right. **Mark C4 was badly designed**: it asks for a small scatter and never for the right value. It failed anyway, and it stays failed.

**ETAS against ETAS-I**, both fitted, and ETAS told which events could be missed. The right one scored higher in 7 of 20 catalogues of 1,000 and 5 of 8 of 3,000 where ETAS-I was right, and in 16 of 20 where ETAS was. At true parameters the right one gains
nothing we can resolve in the first world (−0.00002 ± 0.00006, then 0.00008 ± 0.00011) and 0.002 in the second. With more events missing, [ADR-0103](adr/0103-fitted-etas-i-and-missing-events.md) found fitted ETAS-I 0.005 and 0.010
*behind* this ETAS, and about 0.02 ahead only of an ETAS that takes the catalogue as complete.

## 5. The marks

| Mark | Result | |
|---|---|---|
| A1 to A3 the two routes agree | first run: A2 failed for C, A1 for T. Repaired run: all agree | passed at the second run |
| A4 finer mesh moves Route 2 by at most 0.5 % | first run 0.77 %; repaired 0.06 % | passed at the second run |
| A5 no clustering gives zero | yes | passed |
| B0 truth for a square of 1,000 events within 3 % or 3 errors | N 1.8 %, C 2.5 % | passed |
| B1 an estimate is useful | from 300 (own synthetics, calculated), from 1,000 (realised) | passed |
| B2 the roadmap's failure: a factor of ten | at most 1.8 | not met |
| B3, B4 stable to parametrisation and catalogue version | 20 of 20, 20 of 20 | passed |
| C1 false flags at most 10 % | 5 of 160 | passed |
| C2 flags half the branching ratio | 20 of 20 | passed |
| **C3 flags a richer law in 80 %** | 1 of 40; 0 of 12 | **failed** |
| **C4 scatter of realised less own synthetics at most half the gap** (a badly chosen mark, § 4) | 0.122 and 0.058 against 0.047 | **failed** |
| **C5 the better of ETAS and ETAS-I scores higher in 95 %** | 7 of 20, 5 of 8, 16 of 20 | **failed** |

The verdict table was fixed before the code: B1 passes and C3 or C4 fails means *"ETAS's own budget can be measured from that size on. What is left beyond ETAS cannot."* Those are the plan's words. "Cannot" covers
what was tried: one richer law, one statistic, at most 3,000 events, and an estimator that turned out not to be one.

## 6. Limits

- One richer law, one strength, one curve of missing events. A cruder flaw would be easier to see and a subtler one harder.
- **The truth for a square is approximate**, because one mean number stands for the aftershocks lost over its edge. Catalogues at true parameters averaged 3.6 % (N) and 4.8 % (C) above it at 300 events, and 0.8 % and 1.7 % at 3,000. B1 holds against either truth.
- The 12 catalogues of 3,000 in the richer world are few: 0 of 12 still allows a true rate of flags up to about 22 %. The mark asked for 80 %.
- The diagnostic was tried in one form, on the total alone. A version that fits its synthetics again, or one that looks at the counts in each cluster, was not tried. Either might see a misfit sooner; neither would say what is left.
- Processor time: 9,000 s for the judged run, 3,300 s for the repair, about 400 s thrown away or spent finding the fault.
- No statistician or seismologist has read this.

## 7. Sources, and what the repository had wrong

| Work | Status | What we took from it, and what it does not give |
|---|---|---|
| Zhuang & Sornette 2026, arXiv:2607.26918 | claim, `preprint`; no review, replication or rebuttal found | The definition, per unit of time, and the direction of the diagnostic. Read in full. It plots the entropy rate of ETAS for invented parameters, in time only, and we found no word on how that was computed. No formula for a split into time, space and magnitude, no estimator, no error rate, no number for a real region |
| Helmstetter & Sornette 2003 | claim, `established` in the landscape | Simulated alarm gains for ETAS. Read in full. In time only, and called a lower bound on what is achievable with locations. It proves no upper bound |
| Kagan 2007 | claim | Scores in bits an event, 1.58 for central California; credits Kagan & Knopoff 1977 for the idea. Read as the author's manuscript |
| Kagan 1991 | claim | Yearly parts of 1.48 ± 0.58 and spatial parts of 1.31 ± 0.88 bits an event, the best published spread we found. Read in full |
| Harte & Vere-Jones 2005; Vere-Jones 1998 | claim | **Not opened** beyond an abstract. The first applies an entropy score to ETAS, so nothing here is claimed as new until somebody has read it |

We found no published method to calculate ETAS's budget without simulation, and none of its bias against catalogue size. That is a statement about our search.
Dated notes in [ROADMAP](ROADMAP.md) and [RESEARCH_LANDSCAPE](RESEARCH_LANDSCAPE.md) correct what the repository said.

## 8. Code

`rupture.scoring.predictability_budget` holds Route 2, the realised budget and the rank. `rupture.pipelines.predictability_budget_check` makes the runs, `..._judge` applies the marks, `..._repair` made the second run.
Evidence: [the first run](evidence/predictability_budget.json), [the repaired one](evidence/predictability_budget_repaired.json), [plan](../experiments/_predictability-budget/plan.md).
