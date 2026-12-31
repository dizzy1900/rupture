# The predictability budget: can it be measured?

**Status: proposed with [ADR-0105](adr/0105-predictability-budget.md). Everything here is SYNTHETIC**: catalogues drawn from laws we chose. No real
earthquake was read, fitted or scored. Intervals are spreads over simulated catalogues. None is a calibrated interval for real data ([ADR-0082](adr/0082-inference-under-clustering.md)).

## For the owner: one page

**The question.** How far could earthquakes be forecast at best, and how much of that does our best baseline, ETAS, already take? The roadmap wanted that
second number as the yardstick for every gain. It said: if it cannot be measured, drop it.

**The answer has two halves.**

1. **How predictable ETAS's own earthquakes are can be measured.** It takes about 300 earthquakes with our two best methods and about 1,000 with the simplest.
   Nine times in ten the answer was then within 25 % of the truth, and with 3,000 earthquakes within about 8 %.
2. **How much is left beyond ETAS cannot.** We invented a world where a better forecaster exists and gains 0.09 nats an event over ETAS. The check
   that should say "your model is missing something" said so in 1 of 40 catalogues of 1,000 earthquakes and in 0 of 12 of 3,000. It says that by chance in 1 of 20.

**Why the first half does not help with the second.** The method asks how predictable earthquakes would be if ETAS were the whole truth. It cannot see what ETAS leaves out,
such as stress, slow slip or fluids. A budget made this way is a fact about the model and not about the Earth, and it is no ceiling.

**What does work.** Scoring two real forecasts on the same earthquakes. In the same invented world the better forecaster scored higher in 40 catalogues of 40. To learn that something is
left, somebody has to build the forecast that takes it.

**The ceiling over ETAS, for the worlds we built:**

| World | Best possible gain over ETAS, nats an event |
|---|---|
| ETAS is true | 0, by definition |
| Early aftershocks go unrecorded in the way ETAS-I assumes | about 0.0001: too small to see |
| Each earthquake's productivity is 1.6 or 0.4 times normal, and somebody can tell which | 0.09 |

These are examples and not limits. Another world could leave more.

**How sure is it?** The first run ended with *no verdict*: one of our two ways to compute the truth was 0.8 % off. We found the cause, declared the repair,
and repeated the comparison on simulations never used before. The two ways then agreed. The rules for the verdict were fixed before any result.
The second half of the answer never used the faulty part, so it was not run again. It is shown for one invented world and up to 3,000 earthquakes.

**What you have to decide.**

- **Drop the "share of what is left" from the roadmap?** We advise yes: report the paired gain alone. Layer 4 of [ROADMAP](ROADMAP.md) § 10.1 and the last part of T3's third deliverable would go.
- **Keep the code as a description of a model?** We advise yes. It costs nothing, and it says how much clustering a fit claims.
- **No run on real earthquakes is proposed**, so there is no draft to approve. It would give a number about ETAS that we could not read as anything about the Earth.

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
- **The split depends on the region, the total hardly does.** For law C the time part falls from 1.48 to 0.21 as the square grows from 300 to 30,000 events,
  while the total stays between 4.43 and 4.46. A time part without its region means nothing.
- **ETAS has no magnitude part.** It draws magnitudes independently of the past. One could appear with missing events, but as bookkeeping and not as knowledge of size.
- **With a branching ratio of 1 or more there is no long-run budget**, because there is no long-run rate. The published Türkiye fit is at 1.044. Its number holds only for a stated window, here the 30 years that follow 15 years from an empty start.
- **It is conditional on the information used.** Catalogue history alone gives one budget; strain or waveforms could give a larger one. A budget under ETAS says nothing about them.
- **"H(Poisson) − H(ETAS)" is what ETAS takes, not what is left.** What is left needs the true law.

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

Nats an event, for a window of 30 years after 15 of run-in. The time rows are each for one background rate and compare with each other only there.

**The first run failed here**, and [its file](evidence/predictability_budget.json) stands. Route 2's step in distance was too coarse: law C gave 4.486 against 4.431 ± 0.014. Halving that step settles it (4.451, then 4.448). The repair, its new simulations and
what we already knew were [committed before it ran](../experiments/_predictability-budget/plan.md). Law T failed its first comparison too, only because the simulation's error was larger than allowed. It got three times as many new catalogues.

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

- **The parts are harder than the total.** At 300 events the time part of the realised estimate runs from 0.63 to 1.36 of the truth for law N.
- **It is stable.** Fixing one parameter at zero, or redrawing magnitudes with an error of 0.1 and dropping 3 % of rows, moved the realised total by at most 2.1 %, on 20 catalogues of 1,000.
- **So the roadmap's own failure, a spread of a factor of ten, did not happen.** The widest spread, 97.5th over 2.5th percentile, was 1.8.
- **This is the easy case.** ETAS is the true law, the background is even, the magnitude law is known and nothing is missing. Real catalogues have none of that, and the spread there will be larger.

## 4. Is anything beyond the model visible?

**The over-performance diagnostic.** Zhuang and Sornette say that a model which scores better on real data than on its own synthetics has not reached the ceiling. They give no test, so we made one: flagged if the real score is above all 19 synthetic ones, which happens 1 time in 20 by chance.

| Fitted model | Events | Flagged |
|---|---|---|
| The right one | 300 and 1,000 | 5 of 160 |
| Half the true branching ratio, not fitted | 1,000 | 20 of 20 |
| ETAS where a richer law is true, 0.09 nats left | 1,000 | **1 of 40** |
| | 3,000 | **0 of 12** |

It catches a grossly wrong model and not a slightly wrong one. Fitting makes the model adapt to its catalogue, and scores of synthetic catalogues vary by 0.2 nats at 1,000 events and 0.1 at 3,000.

**The gap itself.** Realised less own synthetics averaged 0.10 at 1,000 events, close to the true 0.094. But one catalogue scatters by 0.12, and by 0.058 at 3,000. We allowed half the gap, 0.047. You have one Earth and not forty.

*If the scatter keeps shrinking with the square root of the number of events (an extrapolation, not tested)*, this gap could be measured from about 5,000 events and flagged from about 20,000. A gap of 0.02, the size
other work here expects, would need about 20 times as many: 100,000 and 500,000. The California catalogue has 55,828.

**ETAS against ETAS-I**, both fitted. The right one scored higher in 7 of 20 catalogues of 1,000 and 5 of 8 of 3,000 where ETAS-I was right, and in 16 of 20 where ETAS was. Even at true parameters they differ by about 0.0001 and 0.002 nats an event.
They are nearly the same forecaster in these worlds. Where more early events are missing, [ADR-0103](adr/0103-fitted-etas-i-and-missing-events.md) found 0.02.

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
| **C4 the gap measured to within half its size** | 0.122 and 0.058 against 0.047 | **failed** |
| **C5 the better of ETAS and ETAS-I scores higher in 95 %** | 7 of 20, 5 of 8, 16 of 20 | **failed** |

The verdict table was fixed before the code: B1 passes and C3 or C4 fails means *"ETAS's own budget can be measured from that size on. What is left beyond ETAS cannot."*

## 6. Limits

- One richer law, one strength, one curve of missing events. A cruder flaw would be easier to see and a subtler one harder.
- **The truth for a square is approximate**, because one mean number stands for the aftershocks lost over its edge. Catalogues at true parameters averaged 3.6 % (N) and 4.8 % (C) above it at 300 events, and 0.8 % and 1.7 % at 3,000. B1 holds against either truth.
- The 12 catalogues of 3,000 in the richer world are few: 0 of 12 still allows a true rate of flags up to about 22 %. The mark asked for 80 %.
- We expect the diagnostic to be weak in general, since it compares one catalogue's score with a wide spread. We showed it for one test built on it.
- Processor time: 9,000 s for the judged run, 3,300 s for the repair, about 400 s thrown away or spent finding the fault.
- No statistician or seismologist has read this.

## 7. Sources, and what the repository had wrong

| Work | Status | What we took from it, and what it does not give |
|---|---|---|
| Zhuang & Sornette 2026, arXiv:2607.26918 | claim, `preprint`; no review, replication or rebuttal found | The definition, per unit of time, and the direction of the diagnostic. Read in full. No formula for a split into time, space and magnitude, no estimator, no error rate, no number for a real region |
| Helmstetter & Sornette 2003 | claim, `established` in the landscape | Simulated alarm gains for ETAS. Read in full. It derives no bound on predictability |
| Kagan 2007 | claim | Scores in bits an event, 1.58 for central California; credits Kagan & Knopoff 1977 for the idea. Read as the author's manuscript |
| Kagan 1991 | claim | Yearly parts of 1.48 ± 0.58 and spatial parts of 1.31 ± 0.88 bits an event, the best published spread we found |
| Harte & Vere-Jones 2005; Vere-Jones 1998 | claim | **Not opened** beyond an abstract. The first applies an entropy score to ETAS, so nothing here is claimed as new until somebody has read it |

We found no published calculation of ETAS's budget without simulation, and none of its bias against catalogue size. That is a statement about our search.
Dated notes in [ROADMAP](ROADMAP.md) and [RESEARCH_LANDSCAPE](RESEARCH_LANDSCAPE.md) correct five sentences.

## 8. Code

`rupture.scoring.predictability_budget` holds Route 2, the realised budget and the rank. `rupture.pipelines.predictability_budget_check` makes the runs, `..._judge` applies the marks, `..._repair` made the second run.
Evidence: [the first run](evidence/predictability_budget.json), [the repaired one](evidence/predictability_budget_repaired.json), [plan](../experiments/_predictability-budget/plan.md).
