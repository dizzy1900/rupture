# Magnitudes that depend on the parent: what does the method say when they do not?

**Status: proposed with [ADR-0115](adr/0115-magnitude-dependence-null.md).** Written 2027-01-01.
**SYNTHETIC**: 256 invented catalogues of each of sixteen invented worlds. No real earthquake row was read, fitted or scored, and nothing was registered.
**No verdict.** The plan set nine checks on the program ("marks") and said that without all of them there is description and no verdict. One, K3, failed. Every figure below is description. Its spreads are spreads over invented catalogues, not calibrated intervals for real data ([ADR-0082](adr/0082-inference-under-clustering.md)). Nothing here says whether magnitudes depend on their parents.

## 1. For the owner: one page

**In short.**

- By our own rule this study gives **no verdict**: one of nine checks on the program failed (K3, § 4). What follows is what the run showed, as description.
- Where magnitudes were independent of everything before them, the method's gain for the published law averaged close to nothing: between −1.4 and +1.2 nats over about 9,500 earthquakes in nine of the ten worlds, against the published 24.84.
- A gain as large as the published one was **not found in 1,536 catalogues** of worlds with few aftershock sequences, and came out in **8 of 1,019** catalogues of worlds with large ones. Together with the rest of the published result it came out in none. That stands in the claim's favour.
- The smaller gains the authors report after their stricter cuts (7.5 to 8.8 nats) came out without any dependence in up to 11 of 256 catalogues with large sequences: about 4 in 100, where the authors' own nulls suggest 1 in 100.
- How many earthquakes a fair test needs depends on how many large sequences the catalogue has: about 3,400 if few, about 29,000 to 36,000 if many. The published test scored 9,568.

The rest of this page gives the figures behind those five lines.

*Words first.* An aftershock's **parent** (or mother) is the earlier earthquake that set it off. Parents are never observed; a method gives each earlier earthquake a weight for being the parent. The **claim** is that an aftershock's magnitude is not drawn from one law for all: small aftershocks of a given mother are fewer, and large ones more, than the ordinary law says, with a **corner** at the mother's own magnitude. The **contrast** is how sharp that corner is (0 means no dependence). The rival is a **smooth law**, in which magnitudes drift with the mother's without a corner. The **gain** is how much better the corner law forecasts the magnitudes of later earthquakes than the smooth law, summed over all of them, in nats, a unit of forecast score; the published gain is about a quarter of a hundredth of a nat for each earthquake. A **world** is a recipe for invented catalogues. A **null world** has independent magnitudes; a **planted world** has the claimed dependence built in. A **cut** is a rule of the authors that drops earthquakes likely to be affected by missing data.

**The claim.** Sornette & Petrillo (2026) [`contested`, `preprint`] fit the corner law to Southern California and report a gain of 24.84 ± 10.46 nats over the smooth law on 9,568 earthquakes of 2019 to 2022, with a contrast of 0.389. After their stricter cuts the gain is 16.00, 14.87, 7.55 and 8.25 nats; in a later period with nothing refitted it is 8.82. A talk abstract by Zhuang and others [`unverified`] reports no dependence once missing events are controlled, without a size; the paper behind it was not found.

**What we did.** We wrote the published procedure as a program, from two readings made apart (§ 2), and ran it on invented catalogues the size of the published study. Ten worlds have independent magnitudes: one with nothing wrong, and others with early aftershocks missing, magnitude error and rounding, a b-value that differs from place to place, a reporting fault, swarms, and several of these together. Six with few large sequences use the authors' own printed constants ("plain" below); four with large sequences are ours ("sequence-rich"). Six more worlds have the dependence planted at the published size (0.39) or a larger one (0.74). Parents were fitted as the authors fit them, and also given truly, which is possible only in an invented world.

**What came out.**

1. **How much dependence appears when there is none.** The mean gain was within 1.5 nats of zero in nine of the ten null worlds, and −5.7 in the harshest. From catalogue to catalogue it scattered by 2 to 3 nats in the plain worlds, 5 to 7 in three sequence-rich ones and 19 in the harshest. The fitted contrast averaged within 0.012 of zero in the plain worlds. Missing early aftershocks raised it to between 0.04 and 0.12, a tenth to a third of the published 0.389, and the authors' dynamic cut brought it back to between −0.01 and +0.06. The largest contrast in any null catalogue was 0.363.
2. **Is the published size more than that?** For the primary result, yes in what was tried. 24.84 nats was reached in 0 of 1,536 plain catalogues and in 8 of 1,019 sequence-rich ones (3, 4, 0 and 1 by world). The published result has more than a gain: a contrast of 0.389, and a loss of about 15 nats when the corner is moved off the mother's magnitude. All of that together came out in no null catalogue, for the primary figure or any figure after a cut.
3. **The figures after the cuts are less clear.** Gains of 7.5 to 8.8 nats, as published after the rate caps and in the later period, came out in up to 11 of 256 null catalogues with large sequences. The matching contrast did not. The rule of the rate cap is not printed and we had to guess it.
4. **The published error is too small where sequences are large.** Used as a test that should fire 1 time in 20 when nothing is there, it fired in 13 of 256 catalogues of the plain world with nothing wrong, as it should, but in 32 of 256 with a b-value in patches and in 35 of 256 in the sequence-rich world with nothing wrong. There the gain scatters 2.8 times more than the printed error says.
5. **Missing early aftershocks made a dependence of another shape.** They made the smooth law beat the plain one by 2 to 3 nats, and by 13 with the other faults added, but they did not favour the corner. Our worlds with missing aftershocks hold fewer early ones than the published catalogue (1.0 % to 2.4 % of scored earthquakes sit in the first hour after a larger one, against a published 5.7 %), so by the plan's rule this question is **not tested at a realistic exposure**.
6. **Where the dependence was planted, the method found it, and the cuts did not lose it.** At the published contrast the gain averaged 15.6 nats with a spread of 5.7 in the plain world. It stood above 95 in 100 of matched null catalogues in 251 of 256 plain catalogues, but in only 76 of 255 sequence-rich ones, 41 of 256 with early aftershocks missing by one curve and 130 of 256 by the other. The authors' cuts kept nearly every catalogue already found and found more (148 of 255 after the dynamic cut).
7. **The published 24.84 is high for a law of the published size.** In the plain planted world 12 of 256 catalogues reached it, and the whole published result, with its losses when the corner is moved, came out in one. The authors say as much: their fitted law expects 15.84 nats, and two swarms hold most of the rest.

**How many earthquakes would a fair test need?** For 4 chances in 5 of telling a real dependence of the published size from none, by extrapolation from our worlds (§ 7): about **3,400** scored earthquakes in a catalogue like the plain world; about **28,700** in one with large sequences, or 35,700 with early aftershocks missing by the fitted curve. With early aftershocks missing by the declared curve and no cut applied it is 210,200, which says: apply the cut. These are scored earthquakes of a catalogue that is refitted whole, not independent events: one large sequence adds many earthquakes and little information. The review's earlier "1,500 to about 5,000" holds only for a catalogue with few large sequences.

**What limits this.**

- **The failed check.** In worlds where no dependence exists by construction, the fitted slope of the smooth law averaged +0.01 where the plan required 0 within its error. A look afterwards on other catalogues traced most of it to one step of the procedure (§ 4). It is small beside the published −0.127 and has the opposite sign, but the rule was ours and it says no verdict.
- **Our program is not the authors'.** Their procedure found 64 of 64 planted catalogues above their yardstick; ours found 235 of 256 (their planted worlds and ours are not the same). Our null worlds stayed below their yardsticks as theirs did.
- **The plan was corrected twice**, openly and before any judged catalogue, and the sequence-rich worlds still miss the published first-hour share by more than a factor of two.
- **The rate caps did nothing in most worlds**, so little can be said about them.
- **Not simulated:** the published result in three periods at once, location error, a b-value that changes in time, a catalogue still being revised (§ 8).

**What you have to decide.**

- **Accept [ADR-0115](adr/0115-magnitude-dependence-null.md)?** It proposes that the claim stays "contested" and "wait"; that Rupture quotes the published gain with what independent magnitudes gave here and with "no verdict"; that any later test on real data sets its threshold from its own invented catalogues, matched to the region's sequences, and not from the printed error; and that nobody who read the published Californian totals chooses the rules of a test on reserved Californian years. Advised: yes.
- **Run it again so that there is a verdict?** It needs a new plan with the failed check restated before anything is drawn, new catalogues, and about 1.5 processor hours. We expect no figure here to move by more than its error. Advised: only if you want a verdict to quote outside this repository.
- **Build a world that loses as many early aftershocks as the published catalogue?** Two corrections did not reach it; it needs a new design of the sequence-rich family. It is the one question of the brief this study leaves unanswered. Advised: together with the repeat, or not at all.
- **Test on real data?** Not now. § 9 lists what it would need. No registration was drafted.

## 2. The claim and its rivals, as read

Two agents read the sources apart and wrote down the model, the fit, the cuts and the score: [reader A](../experiments/_magnitude-dependence-null/reading/reader-a.md), [reader B](../experiments/_magnitude-dependence-null/reading/reader-b.md), and [the comparison](../experiments/_magnitude-dependence-null/reading/comparison.md), which lists every choice the sources leave open. Only lawfully open text was read; [sources.md](../experiments/_magnitude-dependence-null/reading/sources.md) says what could not be opened. The two agree on every printed number.

**The published numbers** (Sornette & Petrillo 2026, arXiv:2611.41350v1; gain of the corner law in nats ± the authors' error; "per 1,000" is our division).

| Analysis | Earthquakes scored | Over the smooth law | Per 1,000 | Fitted contrast |
|---|---|---|---|---|
| Primary, 2019 to 2022 | 9,568 | 24.84 ± 10.46 | 2.60 | 0.389 |
| Dynamic threshold, refitted (cut C1) | 9,421 | 16.00 ± 5.77 | 1.70 | 0.374 |
| First hour after magnitude 4 and more left out (C2) | 9,020 | 14.87 | 1.65 | as primary |
| Rate cap, 100 a day (C3a) | not printed | 7.55 ± 4.48 | | 0.380 |
| Rate cap, 200 a day (C3b) | not printed | 8.25 ± 4.82 | | 0.384 |
| Forward, 2023 to 2025, nothing refitted | 5,986 | 8.82 ± 4.56 | 1.47 | frozen |

Also printed: the fitted law itself expects 15.84 nats in the primary period; moving the corner by 0.25 down or up costs 14.5 or 15.8 nats; two swarms hold 17.4 % of the primary targets and 59.8 % of the gain; the first hour after events of 4 and more holds 5.7 % of the targets and 40 % of the gain; the authors' own nulls (128 catalogues each with detection loss and with a reporting state) have 99th percentiles of 8.12 and 6.89 nats and median contrasts of 0.046 and 0.045; and 64 of 64 catalogues with a contrast of 0.37 planted exceeded the larger percentile. The constants of their generators are not printed, nor is any null after a cut, with magnitude error, or with a b-value that varies below the size of a cell.

**The rivals.** The abstract (Zhuang, Petrillo, Zhan & Wu 2025 [`unverified`]) gives no size, catalogue or threshold. Nandan, Ouillon & Sornette (2019) [`single-study`] report the same law in-sample and a null of their own in which a nominal 5 % test rejected in 7.9 %. Corrado, Herrmann & Marzocchi (2025) [`unverified`] is said in search summaries to show that missing events alone give a significant correlation; we could not open it. No source we read measures, in one design, what missing events, magnitude error and a patchy b-value each give when magnitudes are independent. We do not claim to be first: two likely places could not be read.

**Earthquakes of the project's reserved years.** California from 1998 and Nepal and Türkiye from 2022 are reserved. Both readers saw the totals above, which are Southern Californian events of 2008 to 2025, the share owed to the Westmorland and Calipatria swarms and to the first hour after larger events, and one cell's figure. Reader B also saw a neural model's result for Ridgecrest 2019 and totals of older Californian studies. Nothing for Nepal or Türkiye. Nobody who read this page should choose the rules of a real test of this law on Californian events from 1998 on.

## 3. What was simulated

The plan, [plan.md](../experiments/_magnitude-dependence-null/plan.md), was committed before its code, after two agents attacked it: one on the statistics and one as a defender of the claim ([plan-review.md](../experiments/_magnitude-dependence-null/plan-review.md) answers every finding). Exact definitions are in [formats.md](../experiments/_magnitude-dependence-null/formats.md).

A catalogue is 2,369 days in a box the size of the authors' rectangle with their forty cells: 300 days of history, 608 of training and 1,461 scored, so that about 4,050 earthquakes train and about 9,570 are scored, as published. Every earthquake keeps its true parent.

| World | Magnitudes | What the catalogue shows |
|---|---|---|
| **A1** | independent | everything |
| **A2** | independent | early aftershocks missing, by the curve the authors' own cut assumes ("declared") |
| **A3** | independent | magnitude error of 0.1 and rounding to 0.1 |
| **A4** | independent given the place; the b-value differs by patch of about 10 km | everything |
| **A6** | independent | a reporting state that stretches or shrinks magnitudes, a week at a time |
| **A7** | independent; three swarms with a lower b-value | everything |
| **R1** | independent | everything |
| **R2a** | independent | early aftershocks missing, declared curve |
| **R2b** | independent | early aftershocks missing, by the curve of [COMPLETENESS_CURVE](COMPLETENESS_CURVE.md) ("fitted"), used a unit below the range it was fitted on |
| **R5** | patches as A4 | R2b's missing events, then magnitude error |
| **PA39**, **PA74** | the corner law planted, contrast 0.39 and 0.74 | everything |
| **PR39** | planted, 0.39 | everything |
| **PR39a** | planted, 0.39 | as R2a |
| **PR39b**, **PR74b** | planted, 0.39 and 0.74 | as R2b |

Worlds named A use the authors' printed constants as the truth. With those a magnitude 6.5 has 23 direct aftershocks, so such a world has almost no sequences. Worlds named R are ours: the number of aftershocks grows faster with the mother's magnitude, and the total is kept the same. Nothing was fitted to a catalogue.

**The procedure**, as printed and with each open choice named in the plan: parent weights from a fitted triggering model; three magnitude laws (corner, smooth, and separate plain laws) fitted on the training days and frozen; the score summed over the scored days. The cuts: **C0** none; **C1** the authors' dynamic threshold, refitted; **C2** the first hour after a magnitude 4 or more left out, not refitted; **C3a**, **C3b** a rate cap at 100 and 200 a day, as we had to guess it. Parents three ways: **T** the true ones, **O** weights from the true constants, **F** weights from fitted constants, which is the published procedure and the one every figure below uses unless it says otherwise.

**How much each cut removes**, in per cent of scored earthquakes, by the median catalogue. The published shares are 1.5 for C1 and 5.7 for C2; for the caps nothing is printed.

| World | Scored (mean) | C1 | C2 | C3a | C3b |
|---|---|---|---|---|---|
| A1 | 9,509 | 0.59 | 0.53 | 0.00 | 0.00 |
| A2 | 9,483 | 0.34 | 0.34 | 0.00 | 0.00 |
| A3 | 10,764 | 0.62 | 0.56 | 0.00 | 0.00 |
| A4 | 9,527 | 0.69 | 0.63 | 0.00 | 0.00 |
| A6 | 9,509 | 0.67 | 0.58 | 0.00 | 0.00 |
| A7 | 9,898 | 0.99 | 1.05 | 6.07 | 1.42 |
| R1 | 9,853 | 5.15 | 5.08 | 4.57 | 3.70 |
| R2a | 9,496 | 2.25 | 2.41 | 2.03 | 1.07 |
| R2b | 9,172 | 0.72 | 1.01 | 0.48 | 0.05 |
| R5 | 10,250 | 1.09 | 1.41 | 0.94 | 0.13 |
| PA39 | 9,570 | 0.42 | 0.42 | 0.00 | 0.00 |
| PA74 | 9,529 | 0.35 | 0.39 | 0.00 | 0.00 |
| PR39 | 9,685 | 2.56 | 2.91 | 1.68 | 1.37 |
| PR39a | 9,486 | 1.16 | 1.60 | 0.61 | 0.23 |
| PR39b | 9,297 | 0.35 | 0.70 | 0.05 | 0.00 |
| PR74b | 9,467 | 0.13 | 0.31 | 0.00 | 0.00 |

Two things follow. Only the complete world R1 has a first-hour share near the published one; once early aftershocks are missing the share falls to 2.4 % and 1.0 %, because those are the earthquakes that go missing. And where a cap removes under half a per cent it is "idle" and no word is given for it, by a rule set in the first amendment.

**What ran.** 256 catalogues of each world (seeds 0 to 255 of the judged range; seeds from 900 were for development), 4,096 results, 1.28 processor hours in one process. Five catalogues of R5 and one of PR39 failed in the parent search and are left out of those worlds; 5 of 256 is just under the 2 % at which a world gets no words.

## 4. The marks: why there is no verdict

The plan set nine marks and said: if K1 to K7 or K9 fail there is no verdict, only description, and a failed mark is not repaired within the plan.

| Mark | Result |
|---|---|
| K1 | passed |
| K2 | passed |
| K3 | **failed** |
| K4 | passed |
| K5 | passed |
| K6 | passed |
| K7 | passed |
| K8 | passed |
| K9 | passed |

K1: a second program, written by another agent from the formats alone, gives the same weights, fits and gains on fixed cases. K2: the generator makes what its formulas say. K4: the planted contrast is recovered and the planted gain is seen. K5: a recount of the tables from the result files by a program of another author. K6: a fit started far from the truth ends in the same place. K7: dropping candidate mothers of negligible weight changes nothing. K8: enough catalogues stand behind every share. K9: in A1 the fitted triggering constants are the true ones.

**K3, "nothing where nothing can be".** In A1 (all three parent arms), A3 and R1 no dependence exists by construction. The mark asked that the mean fitted contrast and the mean fitted slope of the smooth law each be within 3 standard errors of 0, and that neither law beat separate plain laws on average. The contrast passed (−0.011 ± 0.004 in A1) and so did the gains (each law loses about 1 nat to plain laws, as the plan predicted). The slope failed in five places:

| World, arm | Mean fitted slope |
|---|---|
| A1, true parents | +0.0095 ± 0.0019 |
| A1, true constants | +0.0112 ± 0.0021 |
| A1, fitted | +0.0112 ± 0.0021 |
| A3, fitted | +0.0116 ± 0.0020 |
| R1, fitted | +0.0053 ± 0.0015 |

**A look afterwards**, not part of the judged run: 768 development catalogues of A1 with true parents ([after_k3.py](../experiments/_magnitude-dependence-null/after_k3.py), [after_k3.json](../experiments/_magnitude-dependence-null/after_k3.json)). The procedure gives each cell its own b-value, estimated from the same earthquakes that then serve as mothers. With one b-value for all cells in place of that:

| | Mean contrast | Mean slope |
|---|---|---|
| Local b-values, as the procedure has them | −0.0111 ± 0.0023 | +0.0097 ± 0.0011 |
| One b-value for every cell | −0.0009 ± 0.0023 | +0.0029 ± 0.0011 |
| Difference, catalogue by catalogue | −0.0103 ± 0.0002 | +0.0068 ± 0.0001 |

So the local b-value pushes the slope up by about 0.007 and the contrast down by about 0.010 when nothing is there. Both run against the published signs (+0.389 and −0.127) and are under a tenth of their size. A slope of +0.003 is left, 2.6 standard errors from zero, which we have not explained. The plan's argument from symmetry covered the gains and the contrast's direction; it did not cover a small offset from estimating local b-values, and the mark was stricter than the argument. That is a fault of the plan, found by the plan's own check. We did not restate the mark after seeing the result.

**Two amendments**, each committed before any judged catalogue was drawn: [amendment 1](../experiments/_magnitude-dependence-null/amendment-1.md) (the sequence-rich family ran away as first designed and was redefined; a wrong expected value in K2; two ambiguities in A6 and A7; the idle-cap rule) and [amendment 2](../experiments/_magnitude-dependence-null/amendment-2.md) (final constants, 256 catalogues, and the statement, before the run, that the sentence about missing aftershocks would almost certainly be "not tested at a realistic exposure"). One more note before judging, [readings-before-judging.md](../experiments/_magnitude-dependence-null/readings-before-judging.md), fixed how two cells of the power table are worded.

**The check against the authors' own nulls** fell on one side. Of A2, our nearest to their first null, 0 of 256 catalogues exceeded 8.12 nats; of A6, our nearest to their second, 0 of 256 exceeded 6.89; their nulls put 1 in 100 there. But of PA39, 235 of 256 exceeded 8.12 where they report 64 of 64, and the plan's rule then makes every headline open with "our version of the procedure or of the worlds is not the authors'". It is weaker than theirs at finding a planted dependence, by a little.

## 5. What the method says when magnitudes are independent

### 5.1 The gain

Gain of the corner law over the smooth law, no cut, fitted parents, over 256 catalogues (251 for R5). The published primary figure is 24.84 nats, 2.60 per 1,000 earthquakes, with a contrast of 0.389.

| World | Mean ± its error | Spread (sd) | 95th percentile | Largest | Mean per 1,000 | Spread per 1,000 | Mean contrast | Largest contrast |
|---|---|---|---|---|---|---|---|---|
| A1 | -0.31 ± 0.13 | 2.13 | 3.23 | 5.91 | -0.033 | 0.224 | -0.012 | 0.209 |
| A2 | -0.35 ± 0.13 | 2.12 | 3.02 | 7.02 | -0.037 | 0.223 | -0.000 | 0.215 |
| A3 | +0.06 ± 0.15 | 2.33 | 3.98 | 8.90 | +0.006 | 0.216 | -0.010 | 0.210 |
| A4 | -0.24 ± 0.18 | 2.91 | 3.76 | 16.14 | -0.025 | 0.306 | +0.011 | 0.268 |
| A6 | -1.43 ± 0.17 | 2.65 | 2.23 | 5.87 | -0.150 | 0.277 | -0.004 | 0.211 |
| A7 | +0.04 ± 0.14 | 2.25 | 3.84 | 10.92 | +0.004 | 0.226 | -0.006 | 0.192 |
| R1 | +1.22 ± 0.33 | 5.21 | 9.44 | 38.23 | +0.110 | 0.480 | -0.005 | 0.320 |
| R2a | -0.64 ± 0.42 | 6.77 | 9.83 | 37.21 | -0.062 | 0.642 | +0.043 | 0.335 |
| R2b | -0.17 ± 0.29 | 4.59 | 7.12 | 23.23 | -0.018 | 0.471 | +0.069 | 0.342 |
| R5 | -5.72 ± 1.18 | 18.74 | 6.10 | 102.54 | -0.426 | 1.154 | +0.118 | 0.363 |

The spread is over whole catalogues, which is the only spread that means anything here: earthquakes of one catalogue share their fitted parameters.

In R1, where nothing is wrong, the corner law is ahead by 1.22 nats on average, 3.7 of its errors from zero. Neither law is true there; the smooth law loses more to plain laws than the corner law does (2.3 nats against 1.1). A likely reading, not tested: a slope fitted by chance costs most for the largest mothers, which the sequence-rich worlds have. Of that small mean gain, 56 % sits in the 9 % of scored earthquakes that fall in the first hour after an earthquake of magnitude 3 or more within 20 km. The published gain is concentrated in the same place, so that pattern by itself does not tell a real dependence from none.

R5 is wild: a mean of −5.7, a spread of 19 and one catalogue at 102.5 nats. It is the only null world whose 256 catalogues include a gain several times the published one, and it is a world of our own making.

### 5.2 How often a published figure is reached

Catalogues with a gain at or above each published figure, out of those judged. "Cap idle" means the cap removed under half a per cent there; the raw count stands in brackets and carries no word.

| World | 24.84 (no cut) | 16.00 (C1) | 14.87 (C2) | 7.55 (C3a) | 8.25 (C3b) | 8.82 (forward) |
|---|---|---|---|---|---|---|
| A1 | 0 of 256 | 0 of 256 | 0 of 256 | cap idle (0) | cap idle (0) | 0 of 256 |
| A2 | 0 of 256 | 0 of 256 | 0 of 256 | cap idle (0) | cap idle (0) | 0 of 256 |
| A3 | 0 of 256 | 0 of 256 | 0 of 256 | cap idle (2) | cap idle (1) | 0 of 256 |
| A4 | 0 of 256 | 0 of 256 | 0 of 256 | cap idle (6) | cap idle (4) | 0 of 256 |
| A6 | 0 of 256 | 0 of 256 | 0 of 256 | cap idle (0) | cap idle (0) | 0 of 256 |
| A7 | 0 of 256 | 0 of 256 | 0 of 256 | 1 of 256 | 2 of 256 | 1 of 256 |
| R1 | 3 of 256 | 2 of 256 | 3 of 256 | 10 of 256 | 11 of 256 | 8 of 256 |
| R2a | 4 of 256 | 3 of 256 | 2 of 256 | 11 of 256 | 11 of 256 | 7 of 256 |
| R2b | 0 of 256 | 2 of 256 | 1 of 256 | cap idle (12) | cap idle (9) | 5 of 256 |
| R5 | 1 of 251 | 6 of 251 | 5 of 251 | 10 of 251 | cap idle (10) | 5 of 251 |

By the plan's words, had the marks held: "not found in 256 tried" for every zero (the share could still be up to 1.2 %), "rare" for 1 to 6 of 256, "in between" for 7 to 19, "reached" from 20. No null world has "reached" for any figure. Seven cells are "in between", all in sequence-rich worlds and all for the caps and the forward period; the most is 11 of 256, with limits of 2.4 % to 7.0 %.

**With the contrast as well** (a fitted contrast at or above the published one, and for the primary figure both losses when the corner is moved): 0 in every null world for every figure.

The plan's sentence for this outcome would have been: independent magnitudes did not give a gain of the published size more than rarely in any world tried, before or after the authors' cuts, in worlds as we built them. With K3 failed it is not said as a verdict.

### 5.3 How often a dependence would be claimed

Four ways of claiming, each counted over the catalogues of a world with no cut: the gain above the authors' yardstick of 8.12 nats (the 99th percentile of their first null); their printed error used as a one-sided 5 % test over the whole scored span, which is our use of it, and over a window the length of their forward period, which is theirs; and their sign count over quarters. The last three columns compare the error the procedure prints with the spread actually seen.

| World | Above 8.12 | 5 % test, whole span | 5 % test, forward window | Sign count | Mean printed error | Spread over catalogues | Ratio |
|---|---|---|---|---|---|---|---|
| A1 | 0 of 256 | 13 of 256 | 14 of 256 | 8 of 256 | 1.38 | 2.13 | 1.54 |
| A2 | 0 of 256 | 14 of 256 | 19 of 256 | 7 of 256 | 1.33 | 2.12 | 1.59 |
| A3 | 1 of 256 | 25 of 256 | 16 of 256 | 13 of 256 | 1.42 | 2.33 | 1.65 |
| A4 | 4 of 256 | 32 of 256 | 21 of 256 | 16 of 256 | 1.48 | 2.91 | 1.98 |
| A6 | 0 of 256 | 14 of 256 | 15 of 256 | 11 of 256 | 1.82 | 2.65 | 1.46 |
| A7 | 2 of 256 | 28 of 256 | 20 of 256 | 14 of 256 | 1.35 | 2.25 | 1.67 |
| R1 | 15 of 256 | 35 of 256 | 29 of 256 | 24 of 256 | 1.86 | 5.21 | 2.81 |
| R2a | 15 of 256 | 33 of 256 | 21 of 256 | 22 of 256 | 2.78 | 6.77 | 2.43 |
| R2b | 10 of 256 | 34 of 256 | 22 of 256 | 17 of 256 | 2.23 | 4.59 | 2.06 |
| R5 | 11 of 251 | 28 of 251 | 28 of 251 | 16 of 251 | 4.92 | 18.74 | 3.81 |
| PA39 | 235 of 256 | 224 of 256 | 188 of 256 | 185 of 256 | 5.32 | 5.70 | 1.07 |
| PA74 | 256 of 256 | 256 of 256 | 254 of 256 | 254 of 256 | 9.61 | 9.90 | 1.03 |
| PR39 | 107 of 255 | 154 of 255 | 142 of 255 | 133 of 255 | 4.01 | 7.60 | 1.89 |
| PR39a | 72 of 256 | 97 of 256 | 93 of 256 | 87 of 256 | 5.56 | 10.92 | 1.97 |
| PR39b | 109 of 256 | 136 of 256 | 118 of 256 | 112 of 256 | 5.09 | 9.81 | 1.93 |
| PR74b | 162 of 256 | 165 of 256 | 148 of 256 | 147 of 256 | 5.80 | 11.21 | 1.93 |

The false claims, then. Where nothing is wrong and sequences are few, every rule behaves: 13 of 256 is the 5 % it should be. A b-value in patches makes the 5 % test fire in 32 of 256, magnitude error in 25 and swarms in 28. Large sequences, with nothing else wrong, make it fire in 35 of 256 and put 15 of 256 above a yardstick meant to be passed 1 time in 100. The printed error is right where the law is planted in a plain world (ratio 1.07) and too small by a factor of 1.5 to 3.8 in the null worlds, because part of the scatter comes from the fitted parameters, which an error computed from the scored earthquakes alone does not see.

### 5.4 What each fault adds

Each fault world less the complete world of its family, catalogue by catalogue where the two are the same events seen differently (A2, A3, A6, R2a, R2b) and as a difference of means otherwise. "Smooth over plain" is the gain of the smooth law over separate plain laws: a dependence of any shape.

| World | Less | Corner over smooth, added | Smooth over plain, added | Mean contrast, no cut | Mean contrast, C1 |
|---|---|---|---|---|---|
| A2 | A1 | -0.04 ± 0.04 | +0.05 ± 0.06 | -0.000 | -0.011 |
| A3 | A1 | +0.38 ± 0.11 | -0.06 ± 0.10 | -0.010 | -0.009 |
| A4 | A1 | +0.07 ± 0.23 | +0.25 ± 0.26 | +0.011 | +0.010 |
| A6 | A1 | -1.12 ± 0.13 | +0.99 ± 0.14 | -0.004 | -0.008 |
| A7 | A1 | +0.35 ± 0.19 | -0.08 ± 0.20 | -0.006 | -0.006 |
| R2a | R1 | -1.86 ± 0.27 | +2.40 ± 0.35 | +0.043 | -0.014 |
| R2b | R1 | -1.39 ± 0.20 | +2.70 ± 0.27 | +0.069 | +0.030 |
| R5 | R1 | -6.94 ± 1.23 | +13.22 ± 1.69 | +0.118 | +0.058 |

With no cut, only magnitude error and rounding (A3) adds to the corner law's gain beyond three of its errors: 0.38 nats in all, 0.015 of the published gain, one of twelve such tests. (Under the dynamic cut R2a adds 0.22 ± 0.06 nats, as little.) Missing early aftershocks do the opposite of what was feared for the corner: they add to the smooth law, and to the fitted contrast, and take from the corner law's gain. So a catalogue with missing aftershocks and independent magnitudes shows a dependence on the parent when set against plain laws, and shows no preference for a corner. The authors compare with a smooth law for that reason; in these worlds the comparison does what they say it does. The exposure is lower than the published one, so the sentence the plan allows is "not tested at a realistic exposure".

### 5.5 What assigning parents does by itself

Mean gain with the true parents and with fitted ones, and the difference catalogue by catalogue.

| World | True parents | Fitted parents | True less fitted |
|---|---|---|---|
| A1 | -0.01 | -0.31 | +0.30 ± 0.09 |
| A6 | +0.65 | -1.43 | +2.08 ± 0.14 |
| R1 | +1.12 | +1.22 | -0.10 ± 0.18 |
| R2a | -0.02 | -0.64 | +0.62 ± 0.25 |
| R5 | -1.88 | -5.72 | +3.84 ± 0.78 |
| PA39 | +17.78 | +15.61 | +2.16 ± 0.14 |
| PA74 | +58.94 | +51.80 | +7.14 ± 0.27 |
| PR39 | +9.10 | +6.91 | +2.19 ± 0.21 |

Not knowing the parents made no gain where there was none: with fitted parents the null gains are at or below those with the true ones, within their errors. Where the law is planted it costs 12 % of the gain in the plain world and 24 % in the sequence-rich one. Where events are missing the true parents include mothers the catalogue never showed, so that row mixes two things.

**Variants.** With the contrast kept from going negative, the null mean rises by about a nat (A1 to +0.60) and the primary figure is still reached in 0 of 256 catalogues of every plain world, in 4 of 256 of R1 and in 5 of 256 of R2a. With b-values by patch of 10 km in place of cells, A4 reached it in 1 of 256 and R5 in 2 of 251.

## 6. Where the dependence is planted

"Found" means above the 95th percentile of the matched null world under the same cut: what a fair test of the published size would see.

| World | Matched null | Mean gain | Spread | Mean contrast | Found, no cut | Found, C1 | Found, C2 | Of those found with no cut, kept by C1 |
|---|---|---|---|---|---|---|---|---|
| PA39 | A1 | 15.61 | 5.70 | 0.378 | 251 of 256 | 253 of 256 | 253 of 256 | 251 of 251 |
| PA74 | A1 | 51.80 | 9.90 | 0.721 | 256 of 256 | 256 of 256 | 256 of 256 | 256 of 256 |
| PR39 | R1 | 6.91 | 7.60 | 0.324 | 76 of 255 | 148 of 255 | 137 of 255 | 74 of 76 |
| PR39a | R2a | 2.99 | 10.92 | 0.373 | 41 of 256 | 119 of 256 | 111 of 256 | 38 of 41 |
| PR39b | R2b | 6.47 | 9.81 | 0.397 | 130 of 256 | 176 of 256 | 163 of 256 | 129 of 130 |
| PR74b | R2b | 9.39 | 11.21 | 0.717 | 180 of 256 | 204 of 256 | 199 of 256 | 178 of 180 |

The controls did what they had to: the method finds the planted law in the complete worlds and the incomplete ones, and recovers the contrast (0.378 for 0.39 planted; 0.721 for 0.74). Had it not, the code would have been judged broken (mark K4).

**The second half of the question: do the authors' stricter cuts lose real dependence?** Not here. They keep 38 of 41 to 251 of 251 of the catalogues found without them and find more, because they shrink the null's tail more than the planted gain. In the sequence-rich worlds a test without any cut is the weak one.

**The same law gives far less gain where sequences are large**: 6.9 nats on average against 15.6, for the same planted contrast and the same number of scored earthquakes. A likely reading, not tested: most earthquakes of those worlds belong to a few very large mothers, far above their own magnitude, where the corner law and the smooth law say nearly the same.

Mean gain and mean fitted contrast under each cut:

| World | No cut | C1 | C2 | C3a | C3b | Contrast, no cut | Contrast, C1 |
|---|---|---|---|---|---|---|---|
| R1 | +1.22 | +0.68 | +0.67 | +0.63 | +0.70 | -0.005 | -0.006 |
| R2a | -0.64 | +0.90 | +0.37 | +0.03 | +0.00 | +0.043 | -0.014 |
| R2b | -0.17 | +0.71 | +0.30 | +0.18 | -0.09 | +0.069 | +0.030 |
| R5 | -5.72 | -0.09 | -2.36 | -2.52 | -3.96 | +0.118 | +0.058 |
| PA39 | +15.61 | +15.08 | +15.33 | +15.58 | +15.60 | +0.378 | +0.379 |
| PA74 | +51.80 | +50.41 | +50.80 | +51.73 | +51.75 | +0.721 | +0.722 |
| PR39 | +6.91 | +7.13 | +6.86 | +6.82 | +6.89 | +0.324 | +0.332 |
| PR39a | +2.99 | +7.01 | +6.17 | +4.61 | +4.13 | +0.373 | +0.316 |
| PR39b | +6.47 | +8.39 | +7.96 | +7.06 | +6.60 | +0.397 | +0.355 |
| PR74b | +9.39 | +11.43 | +11.25 | +9.63 | +9.45 | +0.717 | +0.680 |

The published pattern is a gain that falls by two thirds under the cuts (24.84 to 16.00 to about 8) while the contrast holds (0.389, 0.374, 0.380). Neither kind of world here shows it. In the planted worlds the gain holds, within 3 %, or rises under the cuts. In the null worlds with missing aftershocks the contrast falls by half or more under the dynamic cut. The published contrast holding is not what these null worlds do, which is a point for the claim; the published gain falling is not what these planted worlds do, which fits the authors' own account that swarms and the first hour carry much of the primary figure.

**How often a planted world reaches a published figure.**

| World | 24.84 (no cut) | 16.00 (C1) | 14.87 (C2) | 7.55 (C3a) | 8.25 (C3b) | 8.82 (forward) |
|---|---|---|---|---|---|---|
| PA39 | 12 of 256 | 111 of 256 | 138 of 256 | cap idle (238) | cap idle (234) | 147 of 256 |
| PA74 | 256 of 256 | 256 of 256 | 256 of 256 | cap idle (256) | cap idle (256) | 256 of 256 |
| PR39 | 4 of 255 | 10 of 255 | 12 of 255 | 125 of 255 | 110 of 255 | 34 of 255 |
| PR39a | 1 of 256 | 8 of 256 | 10 of 256 | 98 of 256 | cap idle (74) | 19 of 256 |
| PR39b | 3 of 256 | 17 of 256 | 24 of 256 | cap idle (127) | cap idle (111) | 38 of 256 |
| PR74b | 6 of 256 | 51 of 256 | 77 of 256 | cap idle (173) | cap idle (161) | 79 of 256 |

The primary 24.84 is 1.6 spreads above what the plain world with the published contrast gives on average, and with both losses of the moved corner it came out in 1 of 256. In the sequence-rich planted worlds 24.84 is as rare as in their null worlds (4 of 255 against 3 of 256). The figures after the cuts sit where a planted law of the published size puts them: about half of PA39's catalogues reach 16.00, 14.87 and 8.82. So the primary total is a high draw even if the law is true, and the later, smaller figures are the ones a law of this size would give.

## 7. Earthquakes for a fair test

**What was simulated, with no assumption.** At the published size of study, the share of planted catalogues above the 95th percentile of the matched null, with no cut; limits are exact 90 % ones.

**An extrapolation, labelled as one.** The whole design is scaled, training and scored earthquakes together. The spread of a gain under a refit has a part that grows with the number of earthquakes and a part that does not; both are fitted from the sixteen quarters of each catalogue (plan § 6). The number given is the smallest count of scored earthquakes at which a planted world would be told from its null 4 times in 5 by a test with a 5 % false-alarm rate. The last column lets the null's own mean grow with the catalogue, and is given only where that mean is clearly above zero.

| Planted world | Matched null | Found at the published size | Limits, % | Scored earthquakes for 4 in 5 | Times the published size | If the null's mean grows too |
|---|---|---|---|---|---|---|
| PA39 | A1 | 251 of 256 | 96 to 99 | 3,365 | 0.35 | not given |
| PA74 | A1 | 256 of 256 | 99 to 100 | 935 | 0.10 | not given |
| PR39 | R1 | 76 of 255 | 25 to 35 | 28,699 | 2.96 | 34,545 |
| PR39a | R2a | 41 of 256 | 12 to 20 | 210,226 | 22.16 | not given |
| PR39b | R2b | 130 of 256 | 45 to 56 | 35,655 | 3.84 | not given |
| PR74b | R2b | 180 of 256 | 65 to 75 | 17,343 | 1.83 | not given |

These rows are for a test with no cut. After the dynamic cut the shares found at the published size are higher in every sequence-rich world (148 of 255, 119 of 256, 176 of 256 and 204 of 256), so fewer earthquakes would do; that extrapolation was not in the plan and was not made. The 210,226 of PR39a is what an uncut test pays where early aftershocks are missing.

**Arithmetic on the printed errors**, assuming the printed error is right and grows as the square root of the count. § 5.3 shows it is too small by 1.5 to 2.8 in null worlds, so these are floors. The third column takes the mean gain of a null world per earthquake off the published gain, where that mean is clearly above zero.

| Gain per earthquake from | Scored earthquakes | Less a null world's mean |
|---|---|---|
| the fitted law's own expectation | 25,806 | R1 29,622 |
| primary as realised | 10,494 | R1 11,446 |
| forward | 9,896 | R1 11,219 |
| dynamic threshold | 7,578 | R1 8,216, R2a 8,432, R2b 8,245 |
| without the swarm cell | 4,297 | R1 5,078 |
| rate cap 100 a day | 20,837 | as it stands |

The first two rows are set by two swarms, which carry over nine tenths of the primary variance.

**None of these counts independent events.** The authors' error groups scored earthquakes into components within 1 km and 1 day: 5,309 for 9,568, and 0.66 to 0.95 for each scored earthquake in our worlds. Components are not independent either, since parents reach 50 km and 300 days. What the worlds say is plainer: the same law, the same count of earthquakes, and a test that finds it in 98 of 100 catalogues or in 30 of 100, depending on how many of the earthquakes sit in large sequences. A fair test counts large sequences, not earthquakes, and no count of them is given here because none was planned.

## 8. What this does not say

- Whether magnitudes depend on their parents. A world without a dependence shows none, and a world with one planted shows only that the method can see it.
- That the published result is wrong, or right. "Not found in 1,536 catalogues" is a statement about six worlds as we built them, with a program that is not the authors', in a study whose own check failed.
- That the authors' nulls are wrong. Ours are others; A2 and A6 only resemble them.
- Anything about Southern California. Nothing was fitted to a catalogue. Worlds R are tuned to one printed share and miss it once events go missing; A7 is our guess at a swarm.
- **The joint result**: a primary gain, then a forward and a backward gain from the same frozen fit, with a contrast that holds under the cuts. Not simulated together.
- **The gain without the swarm cell** (8.68 ± 2.88 over 6,310): no world here has that design.
- **Missing early aftershocks at the published exposure.** Not reached.
- **The rate caps**, whose rule we guessed and which were idle in most worlds.
- What the abstract's authors did, and the older tests on successive magnitudes. Not run.
- Not simulated, so "not found" does not cover them: location error, a background that clusters inside a cell, a b-value that changes in time within a sequence, a bent magnitude scale, network changes, a catalogue still being revised, another geography.
- The recount (K5) covers the tables, not the sentences, and its author knew the judge's output format. It is a check on arithmetic, not a second reading of the plan.

## 9. What a registration for real data would need

None was drafted. One would need:

1. **A region and years nobody here has seen results for.** Not Southern California from 2008 on, whose totals both readers and this page carry; and for California from 1998, rules chosen by someone who has read none of this.
2. **The rule fixed beforehand, in full**: the cut (the dynamic threshold is the only one printed completely), whether parameters are frozen at the published values or refitted, the score, and one headline figure. A frozen test has less freedom and needs its own null.
3. **Its own invented catalogues as the yardstick**, built before the real ones are scored: independent magnitudes, matched to the region on the count of scored earthquakes and on the share in the first hour after larger events, run through the same program. The threshold comes from them and not from the printed error, which was too small here by up to a factor of 2.8.
4. **A judged statistic that is more than a gain**: the gain, the contrast and the losses when the corner is moved, together. No null world here gave all three.
5. **A size set by sequences.** With few large sequences about 3,400 scored earthquakes sufficed here; with many, about 29,000 to 36,000 without a cut. The registration would have to say how many large sequences the region holds and simulate at that number.
6. **A catalogue whose vintage is known** ([ADR-0064](adr/0064-record-vintage.md)) with one magnitude type, since magnitude error and rounding were the one fault that added to the corner law's gain.
7. **From the authors, if they are ever asked**: the rule of the rate cap, the constants of their null generators, and their code. Nobody was contacted.
8. **A repeat of this study first**, with K3 restated, so that the yardstick program carries a verdict of its own.

## 10. Files

| What | Where |
|---|---|
| The readings, the comparison, the sources | [experiments/_magnitude-dependence-null/reading/](../experiments/_magnitude-dependence-null/reading/) |
| The plan, its formats, the attacks on it and the answers | [plan.md](../experiments/_magnitude-dependence-null/plan.md), [formats.md](../experiments/_magnitude-dependence-null/formats.md), [check-format.md](../experiments/_magnitude-dependence-null/check-format.md), [plan-review.md](../experiments/_magnitude-dependence-null/plan-review.md) |
| The amendments and the note before judging | [amendment-1.md](../experiments/_magnitude-dependence-null/amendment-1.md), [amendment-2.md](../experiments/_magnitude-dependence-null/amendment-2.md), [readings-before-judging.md](../experiments/_magnitude-dependence-null/readings-before-judging.md) |
| Settings, tuning, timing, development marks | [settings.json](../experiments/_magnitude-dependence-null/settings.json), [tune.json](../experiments/_magnitude-dependence-null/tune.json), [timing.json](../experiments/_magnitude-dependence-null/timing.json), [dev-marks.json](../experiments/_magnitude-dependence-null/dev-marks.json) |
| The independent reference program and its comparison (K1) | [check_reference.py](../experiments/_magnitude-dependence-null/check_reference.py), [check_compare.py](../experiments/_magnitude-dependence-null/check_compare.py), [k1.json](../experiments/_magnitude-dependence-null/k1.json) |
| The recount (K5) | [recount.py](../experiments/_magnitude-dependence-null/recount.py), [recount.json](../experiments/_magnitude-dependence-null/recount.json) |
| The look after K3 failed | [after_k3.py](../experiments/_magnitude-dependence-null/after_k3.py), [after_k3.json](../experiments/_magnitude-dependence-null/after_k3.json) |
| The worlds, the method, the judge | [magnitude_dependence_worlds.py](../src/rupture/pipelines/magnitude_dependence_worlds.py), [magnitude_dependence_null.py](../src/rupture/pipelines/magnitude_dependence_null.py), [magnitude_dependence_null_judge.py](../src/rupture/pipelines/magnitude_dependence_null_judge.py) |
| The evidence: every table, and every catalogue's figures | [magnitude_dependence_null.json](evidence/magnitude_dependence_null.json), [magnitude_dependence_null_catalogues.json.gz](evidence/magnitude_dependence_null_catalogues.json.gz) |
| The test that holds this page to the evidence | [test_magnitude_dependence_null_evidence.py](../tests/unit/pipelines/test_magnitude_dependence_null_evidence.py) |

The 4,096 result files of the run (93 MB) are not committed. Every table here can be rebuilt from the per-catalogue file; the run can be repeated from the seeds with `python -m rupture.pipelines.magnitude_dependence_null run` and the settings file, in about 1.3 processor hours.
