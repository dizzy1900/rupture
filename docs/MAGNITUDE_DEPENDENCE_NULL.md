# Magnitudes that depend on the parent: what does the method say when they do not?

**Status: proposed with [ADR-0115](adr/0115-magnitude-dependence-null.md).** Written 2027-01-01.
**SYNTHETIC**: 256 invented catalogues of each of sixteen invented worlds. No real earthquake row was read, fitted or scored, and nothing was registered.
**No verdict.** The plan set nine checks on the program ("marks") and said that without all of them there is description and no verdict. One, K3, failed. Every figure below is description. Its spreads are spreads over invented catalogues, not calibrated intervals for real data ([ADR-0082](adr/0082-inference-under-clustering.md)). Nothing here says whether magnitudes depend on their parents.

## 1. For the owner: one page

**In short.** Our version of the procedure or of the worlds is not the authors': in our world with few sequences and the dependence planted, 235 of 256 catalogues gave more than 8.12 nats, the yardstick that the authors' own catalogues without a dependence passed 1 time in 100; they report 64 of 64 of theirs with one planted.

- By our own rule this study gives **no verdict**: one of nine checks on the program failed (K3, § 4). What follows is what the run showed in invented worlds, as description. It is not a statement about real earthquakes.
- Where magnitudes were independent of everything before them, the method's gain for the published law averaged within 1.5 nats of zero in nine of the ten worlds, against the published 24.84.
- A gain as large as the published 24.84 came out in 0 of 256 catalogues in each of six worlds with few aftershock sequences, and in 12 of 256 with the dependence planted. In worlds with large sequences it came out in 3, 4, 0 and 1 of about 256, and about as seldom with the dependence planted. No catalogue without a dependence gave a contrast as sharp as the published one.
- After the authors' main cut against missing data, the published 16.00 nats came out in 0 of 256 in each of those six worlds and in 2 to 6 of about 256 where sequences are large (with the dependence planted: 111 of 256, and 10 of 255). The smaller gains published after two further cuts (7.55 and 8.25 nats) came out without any dependence in up to 11 of 256 catalogues with large sequences, and in 125 and 110 of 255 with it planted.
- How many earthquakes a fair test needs, by extrapolation from invented worlds and for a test with no cut: about 3,400 in a world like ours with few sequences, and from about 29,000 to about 210,000 in our three worlds with large ones. The first is known to within about a quarter, the others only to a factor of two to ten from end to end. The published test scored 9,568; which kind of world its catalogue resembles we do not know.

The rest of this page gives the figures behind those lines.

*Words first.* An aftershock's **parent** (or mother) is the earlier earthquake that set it off. Parents are never observed; a method gives each earlier earthquake a weight for being the parent. The **claim** is that an aftershock's magnitude is not drawn from one law for all: small aftershocks of a given mother are fewer, and large ones more, than the ordinary law says, with a **corner** at the mother's own magnitude. The **contrast** is how sharp that corner is (0 means no dependence). The rival is a **smooth law**, in which magnitudes drift with the mother's without a corner; a **plain law** has no dependence at all. The **gain** is how much better the corner law forecasts the magnitudes of later earthquakes than the smooth law, summed over all of them, in nats, a unit of forecast score; the published gain is about a quarter of a hundredth of a nat for each earthquake. A **world** is a recipe for invented catalogues. A **null world** has independent magnitudes; a **planted world** has the claimed dependence built in. A **cut** is a rule of the authors that drops earthquakes likely to be affected by missing data. A **spread** is the standard deviation over whole catalogues.

**The claim.** Sornette & Petrillo (2026) [`contested`, `preprint`] fit the corner law to Southern California and report a gain of 24.84 ± 10.46 nats over the smooth law on 9,568 earthquakes of 2019 to 2022, with a contrast of 0.389. After their stricter cuts the gain is 16.00, 14.87, 7.55 and 8.25 nats; in a later period with nothing refitted it is 8.82, and in an earlier one 22.75. They ran nulls of their own and argue that missing events do not make a corner (§ 2). A talk abstract by Zhuang and others [`unverified`] reports no dependence once missing events are controlled, without a size; the paper behind it was not found.

**What we did.** We wrote the published procedure as a program, from two readings made apart (§ 2), and ran it on invented catalogues the size of the published study. Ten worlds have independent magnitudes: two with nothing wrong, and others with early aftershocks missing, magnitude error and rounding, a b-value that differs from place to place, a reporting fault, swarms, and several of these together. Six with few large sequences use the authors' own printed constants ("plain" below); four with large sequences are ours ("sequence-rich"). Six more worlds have the dependence planted at the published size (0.39) or a larger one (0.74). Parents were fitted as the authors fit them, and also given truly, which is possible only in an invented world.

**What came out.**

1. **How much dependence appears when there is none.** The mean gain was within 1.5 nats of zero in nine of the ten null worlds, and −5.7 in the harshest. From catalogue to catalogue it scattered by 2.1 to 2.9 nats in the plain worlds, 4.6 to 6.8 in three sequence-rich ones and 19 in the harshest. The fitted contrast averaged within 0.012 of zero in the plain worlds; missing aftershocks moved it there by 0.01. With large sequences, missing early aftershocks raised it to 0.04 and 0.07, and to 0.12 with the other faults added: a tenth to three tenths of the published 0.389. The authors' dynamic cut brought those to −0.01, +0.03 and +0.06. The largest contrast in any null catalogue was 0.363.
2. **Is the published primary gain more than that?** In the plain worlds it was not found: 0 of 256 in each of the six, so the share in any one could still be up to 1.2 %; four of the six are the same 256 drawn catalogues seen four ways. With the dependence planted at the published size it came out in 12 of 256. So in these plain worlds the figure is likelier with the dependence than without, which speaks for the claim; it is description, not a verdict. In the sequence-rich worlds the gain says little: 24.84 came out in 3, 4, 0 and 1 of about 256 null catalogues (five distinct drawn catalogues, since three of those worlds are the same draws) and in 4, 1 and 3 of about 256 with the dependence planted. The contrast tells more than the gain: no null catalogue had a contrast of 0.389 or more under any cut, and 109 of 256 and 69 of 255 planted ones had. The whole published primary result, which is the gain, the contrast and a loss of about 15 nats when the corner is moved off the mother's magnitude, came out in no null catalogue; it came out in only 1 of 256 and 0 of 767 catalogues with the dependence planted at the published size, so its absence from the null worlds carries little.
3. **After the cuts.** The dynamic cut is the only one printed in full. After it, 16.00 nats came out in 0 of 256 in each plain world and in 2, 3, 2 and 6 of about 256 in the sequence-rich ones; with the dependence planted, in 111 of 256 (plain) and 10 of 255 (sequence-rich). With the first hour left out, 14.87 came out in 0 of 256 in each plain world and in 3, 2, 1 and 5 of about 256; with the dependence planted, in 138 of 256 and 12 of 255. After the rate caps, whose rule is not printed and which we had to guess, 7.55 and 8.25 nats came out in up to 11 of 256 null catalogues of sequence-rich worlds where the cap acts, and the 8.82 of the later period in up to 8 of 256. Eleven of 256 is the largest of 47 world-and-figure pairs looked at. The same figures came out in 125, 110 and 34 of 255 sequence-rich catalogues with the dependence planted. With the published contrast as well, in no null catalogue for any figure, against 60 of 256 (plain, dynamic cut) and 32 to 34 of 255 (sequence-rich, caps) planted ones. The authors print no null of their own after a cut.
4. **The printed error is too small where nothing is there, most of all where sequences are large.** Used as a test that should fire 1 time in 20 when nothing is there, which is our use of it and not the authors' for their primary figure, it fired in 13 of 256 catalogues of the plain world with nothing wrong, as it should, but in 32 of 256 with a b-value in patches and in 35 of 256 in the sequence-rich world with nothing wrong. There the gain scatters 2.8 times as much as the printed error says. Where the dependence is planted in the plain world the printed error is about right (1.07).
5. **Missing early aftershocks: not tested at a realistic exposure.** The worlds that miss them hold 0.3 % to 2.4 % of their scored earthquakes in the first hour after a magnitude 4 or more, against a published 5.7 %, so the plan allows a description only. Set against the same catalogues with nothing missing, and with large sequences, missing aftershocks moved the smooth law up by 2.4 and 2.7 nats against the plain law, which left the two about level (+0.1 ± 0.5 and +0.4 ± 0.4), and took 1.9 and 1.4 nats from the corner law's gain over the smooth one. With the other faults added, the smooth law beat the plain one by 10.93 ± 1.65 nats. With few sequences the gains did not move, and the contrast by only 0.01.
6. **Where the dependence was planted at the published size, the method found it nearly always in the plain world and far less often in the sequence-rich ones; the cuts lost almost none.** "Found" means above 95 in 100 of matched null catalogues. With no cut: 251 of 256 plain catalogues, and 76 of 255, 41 of 256 and 130 of 256 sequence-rich ones. Those three counts are unsteady, because the null's tail is steep there: on resampling the catalogues they run from 4 to 62, 2 to 41 and 20 to 70 in 100. After the dynamic cut the method found more (148 of 255, 119 of 256 and 176 of 256) and lost at most 3 of those found without it.
7. **The published 24.84 against a law of the published size.** Our plain planted world gave 15.6 nats on average with a spread of 5.7, which is what the authors' fitted law itself expects (15.84). There 24.84 is 1.6 spreads above the mean and 12 of 256 catalogues gave it or more. By the authors' own error it is 0.86 errors above their expectation, which is not in itself a discrepancy. In the sequence-rich planted world the same law gave 6.9 nats on average.

**How many earthquakes would a fair test need?** For 4 chances in 5 of telling a dependence of the published size from none, **by extrapolation** from invented worlds and for a test **with no cut** (§ 7): about **3,400** scored earthquakes in a world like the plain one (2,900 to 4,200 on resampling the catalogues); about **28,700** in the sequence-rich world with nothing missing (20,700 to 40,700); 35,700 with early aftershocks missing by the fitted curve (19,900 to 64,700); and 210,200 with them missing by the declared curve (64,200 to 653,200). After the dynamic cut the method found more at the published size, so fewer would do; that extrapolation was not planned and not made. These are scored earthquakes of a catalogue that is refitted whole, not independent events. The programme review's earlier "1,500 to about 5,000" came from a rule of 4 nats with no scatter and now stands beside these figures in its row; that the plain world's figure falls inside it is chance.

**What limits this.**

- **The failed check.** In worlds where no dependence exists by construction, the fitted slope of the smooth law averaged +0.01 where the plan required 0 within its error. A look afterwards, at one of the five places and on other catalogues, traced about two thirds of it to one step of the procedure as we wrote it, whose details the source does not print; a slope of +0.003 is left unexplained (§ 4). The offsets are small beside the published contrast and slope and have the opposite signs, but the rule was ours and it says no verdict.
- **Our version is not the authors'**, program or worlds, and we have no means of telling which. It passes the authors' yardstick with a planted dependence less often than they report (235 of 256 against 64 of 64), so the shares found here and the counts of earthquakes needed may understate what their procedure would give. Our two worlds nearest their nulls never passed their yardsticks; other null worlds did, up to 15 of 256. Our two nearest worlds also gave a median contrast near zero, where theirs gave 0.05.
- **The sequence-rich worlds are ours**, tuned to one printed share. They differ from the plain ones in the size of sequences, the largest magnitude and the background rate, and which of these matters was not tested. The published catalogue resembles each kind in something: its fitted law expects about what the plain planted world gives, and its first-hour share is that of the sequence-rich world with nothing missing.
- **The plan was corrected twice**, openly and before any judged catalogue, and the sequence-rich worlds with missing aftershocks still miss the published first-hour share by more than a factor of two.
- **The rate caps did nothing in most worlds**, so little can be said about them.
- **Not simulated:** the published result in its three periods at once, location error, a b-value that changes in time, a catalogue still being revised (§ 8).

**What you have to decide.**

- **Accept [ADR-0115](adr/0115-magnitude-dependence-null.md)?** It proposes that the claim stays "contested" and "wait"; that if Rupture quotes these figures it quotes the null and the planted ones together, as invented, ours, and without a verdict; that a later plan for real data must take its threshold from invented catalogues of its own and justify it there, not from the printed error; and that nobody who read the published Californian totals chooses the rules of a test on reserved Californian years. Advised: yes.
- **Run it again so that there is a verdict?** It needs a new plan with the failed check restated before anything is drawn, new catalogues, and about 1.5 processor hours. We expect the figures to move by about their errors and the picture to stay. Advised: only if you want a verdict to quote outside this repository.
- **Build a world that loses as many early aftershocks as the published catalogue?** Two corrections did not reach it; it needs a new design of the sequence-rich family. Advised: together with the repeat, or not at all.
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
| Backcast, 2008 to 2015, nothing refitted | 15,841 | 22.75 ± 7.70 | 1.44 | frozen |

**What speaks for the claim, as printed.** Moving the corner by 0.25 down or up costs 14.5 or 15.8 nats in the primary period and 5.14 or 8.89 in the forward one. The contrast holds under the cuts while the gain falls. In the primary period two swarms hold 17.4 % of the targets and 59.8 % of the gain, and the first hour after events of 4 and more holds 5.7 % of the targets and 40 % of the gain; in the two frozen periods it is the other way, with 17.76 of the backcast's 22.75 nats and 8.03 of the forward period's 8.82 from outside the swarm cell; the two periods whole give 31.57 ± 8.94. (Part of the backcast years was used to screen the data, so it is not a clean replication.) The authors ran nulls of their own, 128 catalogues each with detection loss and with a reporting state: the 99th percentiles of the gain are 8.12 and 6.89 nats and the median contrasts 0.046 and 0.045, and 64 of 64 catalogues with a contrast of 0.37 planted under detection loss exceeded the larger percentile. They argue from shape that a detection probability rising with magnitude does not make the falling side above the mother's magnitude, and say that the argument does not cover detection, state changes and magnitude error combined; our world R5 is such a combination.

**Two cautions, as printed.** The fitted law itself expects 15.84 nats in the primary period against 24.84 realised; the excess is 0.86 of the printed error and not in itself a discrepancy. The constants of the authors' generators are not printed, nor is any null after a cut, with magnitude error, or with a b-value that varies below the size of a cell.

**The rivals.** The abstract (Zhuang, Petrillo, Zhan & Wu 2025 [`unverified`]) gives no size, catalogue or threshold. Nandan, Ouillon & Sornette (2019) [`single-study`] report the same law in-sample; three sets of 1,000 catalogues of theirs with short-term incompleteness did not reproduce the dependence, and in a null of theirs with independent magnitudes a nominal 5 % test rejected in 7.9 %. Corrado, Herrmann & Marzocchi (2025) [`unverified`] is said in search summaries to show that missing events alone give a significant correlation; we could not open it. No source we read measures, in one design, what missing events, magnitude error and a patchy b-value each give when magnitudes are independent. We do not claim to be first: two likely places could not be read.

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

Worlds named A use the authors' printed constants as the truth. With those a magnitude 6.5 has 23 direct aftershocks, so such a world has almost no sequences. Worlds named R are ours: the number of aftershocks grows faster with the mother's magnitude, and the total is kept the same. By amendment 1 their magnitudes stop at 6.5 (7.5 in the worlds named A), and their planted worlds have a lower productivity so that they do not run away; their background rates differ too. Nothing was fitted to a catalogue.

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

Two things follow. Of the null worlds only the complete world R1 has a first-hour share near the published one; once early aftershocks are missing the share falls to 2.4 % and 1.0 %, because those are the earthquakes that go missing. And where a cap removes under half a per cent it is "idle" and no word is given for it, by a rule set in the first amendment.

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

K1: a second program, written by another agent from the plan and the formats alone, gives the same weights, fits and gains on fixed cases. K2: the generator makes what its formulas say. K4: the planted contrast is recovered and the planted gain is seen. K5: a recount of the tables from the result files by a program of another author. K6: a fit started far from the truth ends in the same place. K7: dropping candidate mothers of negligible weight changes no gain by more than a hundredth of a nat. K8: enough catalogues stand behind every share. K9: in A1 the fitted triggering constants are the true ones within set tolerances.

**K3, "nothing where nothing can be".** In A1 (all three parent arms), A3 and R1 no dependence exists by construction. The mark asked that the mean fitted contrast and the mean fitted slope of the smooth law each be within 3 standard errors of 0, and that neither law beat separate plain laws on average. The contrast passed (−0.011 ± 0.004 in A1, 2.6 errors from zero) and so did the gains (each law loses about 1 nat to plain laws, as the plan predicted). The slope failed in five places:

| World, arm | Mean fitted slope |
|---|---|
| A1, true parents | +0.0095 ± 0.0019 |
| A1, true constants | +0.0112 ± 0.0021 |
| A1, fitted | +0.0112 ± 0.0021 |
| A3, fitted | +0.0116 ± 0.0020 |
| R1, fitted | +0.0053 ± 0.0015 |

**A look afterwards**, not part of the judged run, and at one of the five places only: 768 development catalogues of A1 with true parents ([after_k3.py](../experiments/_magnitude-dependence-null/after_k3.py), [after_k3.json](../experiments/_magnitude-dependence-null/after_k3.json)). The procedure gives each cell its own b-value, estimated from the same earthquakes that then serve as mothers. How that estimate is steadied is not printed in the source; the rule is ours. With one b-value for all cells in place of that:

| | Mean contrast | Mean slope |
|---|---|---|
| Local b-values, as the procedure has them | −0.0111 ± 0.0023 | +0.0097 ± 0.0011 |
| One b-value for every cell | −0.0009 ± 0.0023 | +0.0029 ± 0.0011 |
| Difference, catalogue by catalogue | −0.0103 ± 0.0002 | +0.0068 ± 0.0001 |

So the local b-value pushes the slope up by about 0.007 and the contrast down by about 0.010 when nothing is there. Both run against the published signs (+0.389 and −0.127) and are under a tenth of their size. A slope of +0.003 is left, 2.6 standard errors from zero, which we have not explained. On these 768 catalogues the contrast's offset is 4.8 errors from zero: it is real, and it passed the mark in the judged run only because 256 catalogues do not resolve it. A3, R1 and the fitted-parent arms were not looked at. The plan's argument from symmetry covered the gains and the contrast's direction; it did not cover a small offset from estimating local b-values, and the mark was stricter than the argument. That is a fault of the plan, found by the plan's own check. We did not restate the mark after seeing the result.

**Two amendments**, each committed before any judged catalogue was drawn: [amendment 1](../experiments/_magnitude-dependence-null/amendment-1.md) (the sequence-rich family ran away as first designed and was redefined; a wrong expected value in K2; two ambiguities in A6 and A7; the idle-cap rule) and [amendment 2](../experiments/_magnitude-dependence-null/amendment-2.md) (final constants, 256 catalogues, and the statement, before the run, that the sentence about missing aftershocks would almost certainly be "not tested at a realistic exposure"). One more note before judging, [readings-before-judging.md](../experiments/_magnitude-dependence-null/readings-before-judging.md), fixed how two cells of the power table are worded.

**The check against the authors' own nulls** fell on one side. Of A2, our nearest to their first null, 0 of 256 catalogues exceeded 8.12 nats; of A6, our nearest to their second, 0 of 256 exceeded 6.89; their nulls put 1 in 100 there. The median fitted contrast was -0.002 in A2 and -0.005 in A6, where theirs were 0.046 and 0.045, and the largest gains 7.02 and 5.87 nats: our two worlds are milder than their nulls on the contrast and do not reproduce that feature of them. And of PA39, 235 of 256 exceeded 8.12 where they report 64 of 64 (theirs planted at 0.37 under a detector, ours at 0.39 in a complete catalogue). By amendment 2 the check fails at 236 or fewer, so it failed by two catalogues. The planted worlds with large sequences passed that mark far less often (107 of 255, 72 of 256 and 109 of 256). The plan's rule then makes every headline open with "our version of the procedure or of the worlds is not the authors'", and § 1 does. Whether the program or the worlds differ we have no means of telling: they print neither their generators' constants nor the size of their catalogues. If ours finds less, the planted shares of § 6 and the counts of § 7 may understate what their procedure would give.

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

R5 is wild: a mean of −5.7, a spread of 19 and one catalogue at 102.5 nats. It is the only null world whose catalogues (251 judged) include a gain several times the published one, and it is a world of our own making; it is also the combination of faults that the authors' argument from shape leaves open. Its five failed catalogues were given up for their size, so those judged are the calmer ones.

### 5.2 How often a published figure comes out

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

By the plan's words, had the marks held: "not found in 256 tried" for every zero (the share could still be up to 1.2 %), "rare" for 1 to 6 of 256, "in between" for 7 to 19, "reached" from 20. With 256 catalogues a true share of 1 % gets "rare" or "not found" 98 times in 100, and a true share of 4 % 11 times in 100. No null world has "reached" for any figure. Seven cells are "in between", all in sequence-rich worlds and all for the caps and the forward period; the most is 11 of 256, with limits of 2.4 % to 7.0 %. It is the largest of the 47 cells that carry a word, so its limits flatter it. (R2b gave 12 of 256 under a cap that is idle there.)

**With the contrast as well** (a fitted contrast at or above the published one, and for the primary figure both losses when the corner is moved): 0 in every null world for every figure. That zero is the contrast's doing: no null catalogue had a contrast at or above the published one under any cut (the largest is 0.363 with no cut and 0.328 after the dynamic cut). The planted worlds' shares at this level are in § 6.

**The counts are not that many independent catalogues.** A1, A2, A3 and A6 are the same 256 drawn catalogues seen four ways, and R1, R2a and R2b the same 256 seen three ways; A4, A7 and R5 are drawn apart. So the six plain worlds are three independent sets, and the eight sequence-rich catalogues at or above 24.84 are five distinct draws: four of the shared set and one of R5 ([after_review.json](../experiments/_magnitude-dependence-null/after_review.json)). The seven "in between" cells rest on the shared set and on R5.

The plan's sentence for this outcome would have been, in full: independent magnitudes did not give a gain of the published size more than rarely in any world tried, before or after the authors' cuts; the most was 11 of 256 in R1 for the rate cap at 200 a day, upper limit 0.070; in worlds as we built them. "More than rarely" there means the word "reached"; seven cells are above "rare". With K3 failed the sentence is not said as a verdict, and by the plan it would open with "our version of the procedure or of the worlds is not the authors'".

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

The false claims, then. Where nothing is wrong and sequences are few, every rule behaves: 13 of 256 is the 5 % it should be. A b-value in patches makes the 5 % test fire in 32 of 256, which is clear of A1's 13 beyond the 90 % limits of both. With magnitude error it fired in 25 and with swarms in 28, neither clear of A1 by that rule. Large sequences, with nothing else wrong, make it fire in 35 of 256 and put 15 of 256 above a yardstick meant to be passed 1 time in 100. The printed error is right where the law is planted in a plain world (ratio 1.07) and too small by a factor of 1.5 to 3.8 in the null worlds. A likely reason, which fits the split of the variance used in § 7 and was not tested directly: part of the scatter comes from the fitted parameters, which an error computed from the scored earthquakes alone does not see. It does not account for the sequence-rich planted worlds, where the error is too small by about 1.9 to 2.0.

### 5.4 What each fault adds

Each fault world less the complete world of its family, catalogue by catalogue where the two are the same events seen differently (A2, A3, A6, R2a, R2b) and as a difference of means otherwise. "Smooth over plain" is the gain of the smooth law over separate plain laws: a dependence of any shape. It is given twice: what the fault adds to it, and what it is in the fault world. In the complete worlds it is -1.18 ± 0.15 (A1) and -2.29 ± 0.36 (R1): with nothing to find, the smooth law loses.

| World | Less | Corner over smooth, added | Smooth over plain, added | Smooth over plain, in this world | Mean contrast, no cut | Mean contrast, C1 |
|---|---|---|---|---|---|---|
| A2 | A1 | -0.04 ± 0.04 | +0.05 ± 0.06 | -1.12 ± 0.15 | -0.000 | -0.011 |
| A3 | A1 | +0.38 ± 0.11 | -0.06 ± 0.10 | -1.23 ± 0.15 | -0.010 | -0.009 |
| A4 | A1 | +0.07 ± 0.23 | +0.25 ± 0.26 | -0.92 ± 0.21 | +0.011 | +0.010 |
| A6 | A1 | -1.12 ± 0.13 | +0.99 ± 0.14 | -0.18 ± 0.17 | -0.004 | -0.008 |
| A7 | A1 | +0.35 ± 0.19 | -0.08 ± 0.20 | -1.25 ± 0.14 | -0.006 | -0.006 |
| R2a | R1 | -1.86 ± 0.27 | +2.40 ± 0.35 | +0.11 ± 0.53 | +0.043 | -0.014 |
| R2b | R1 | -1.39 ± 0.20 | +2.70 ± 0.27 | +0.41 ± 0.36 | +0.069 | +0.030 |
| R5 | R1 | -6.94 ± 1.23 | +13.22 ± 1.69 | +10.93 ± 1.65 | +0.118 | +0.058 |

With no cut, only magnitude error and rounding (A3) adds to the corner law's gain beyond three of its errors: 0.38 nats in all, 0.015 of the published gain, one of twelve such tests. (Under the dynamic cut R2a adds 0.22 ± 0.06 nats, as little.) Missing early aftershocks, where sequences are large, do the opposite of what was feared for the corner: set against the same catalogues with nothing missing they add to the smooth law and to the fitted contrast, and take from the corner law's gain. That brings the smooth law about level with plain laws (+0.11 ± 0.53 and +0.41 ± 0.36); it does not make it beat them. Only with magnitude error and a patchy b-value added (R5) does the smooth law beat plain laws, by 10.93 ± 1.65 nats, and the dynamic cut takes that down to 0.90 ± 0.74. Where sequences are few (A2), missing aftershocks did not move the gains, and moved the contrast by 0.01. So in R5, a world of our own making, independent magnitudes show a dependence on the parent when set against plain laws, and no preference for a corner; the authors' comparison with a smooth law guards against that. The exposure is lower than the published one, so the sentence the plan allows is "not tested at a realistic exposure".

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

Not knowing the parents made no gain where there was none: with fitted parents the null gains are at or below those with the true ones, within their errors. Where the law is planted in the plain worlds it costs 12 % of the gain (PA39 and PA74, the two worlds the plan names for this sentence). Nearly all of that is not knowing the parents (2.15 ± 0.14 and 7.11 ± 0.27 nats); fitting the triggering constants adds 0.01 ± 0.01 and 0.03 ± 0.02. The PR39 row is description. Where events are missing the true parents include mothers the catalogue never showed, so those rows mix two things.

**Variants.** With the contrast kept from going negative, the null mean rises by about a nat (A1 to +0.60) and the primary figure still came out in 0 of 256 catalogues of every plain world, and in 4, 5 and 2 of 256 and 2 of 251 of R1, R2a, R2b and R5. With b-values by patch of 10 km in place of cells, A4 gave it in 1 of 256 and R5 in 2 of 251.

## 6. Where the dependence is planted

"Found" means above the 95th percentile of the matched null world under the same cut: what a fair test of the published size would see, if it knew that percentile exactly.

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

**How firm the found shares are.** The 95th percentile of a null world is itself an estimate from 256 catalogues, and in the sequence-rich worlds the tail is steep. Resampling whole catalogues of both worlds 2,000 times (after the review, not in the plan; [after_review.py](../experiments/_magnitude-dependence-null/after_review.py)) gives these 5th to 95th percentiles of the share found, in per cent:

| Planted world | Matched null | Found, no cut | Range, % | Found, C1 | Range, % |
|---|---|---|---|---|---|
| PA39 | A1 | 251 of 256 | 96 to 100 | 253 of 256 | 97 to 100 |
| PR39 | R1 | 76 of 255 | 4 to 62 | 148 of 255 | 28 to 76 |
| PR39a | R2a | 41 of 256 | 2 to 41 | 119 of 256 | 22 to 68 |
| PR39b | R2b | 130 of 256 | 20 to 70 | 176 of 256 | 41 to 80 |

So "76 of 255" says only that a planted dependence of the published size is found clearly less often with large sequences than without, not how often.

**The same law gives far less gain in the sequence-rich family**: 6.9 nats on average against 15.6, for the same planted contrast and the same number of scored earthquakes. The two families differ in the size of sequences, the largest magnitude and the background rate, and which of these does it was not tested. A likely reading: most earthquakes of the sequence-rich worlds belong to a few very large mothers, far above their own magnitude, where the corner law and the smooth law say nearly the same.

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

The published pattern is a gain that falls by two thirds under the cuts (24.84 to 16.00 to about 8) while the contrast holds (0.389, 0.374, 0.380). Neither kind of world here shows it. In the null worlds with large sequences and missing aftershocks the contrast falls by half or more under the dynamic cut; the published contrast holding is not what those null worlds do, which is a point for the claim. In the planted worlds the gain holds, within 4 %, or rises under the cuts; the published gain falling is not what a law of this size does as we planted it, which is a point against the law alone explaining the published figures. The authors print that two swarms and the first hour carry much of the primary gain; whether that accounts for the fall was not tested here.

**How often a planted world gives a published figure or more.**

| World | 24.84 (no cut) | 16.00 (C1) | 14.87 (C2) | 7.55 (C3a) | 8.25 (C3b) | 8.82 (forward) |
|---|---|---|---|---|---|---|
| PA39 | 12 of 256 | 111 of 256 | 138 of 256 | cap idle (238) | cap idle (234) | 147 of 256 |
| PA74 | 256 of 256 | 256 of 256 | 256 of 256 | cap idle (256) | cap idle (256) | 256 of 256 |
| PR39 | 4 of 255 | 10 of 255 | 12 of 255 | 125 of 255 | 110 of 255 | 34 of 255 |
| PR39a | 1 of 256 | 8 of 256 | 10 of 256 | 98 of 256 | cap idle (74) | 19 of 256 |
| PR39b | 3 of 256 | 17 of 256 | 24 of 256 | cap idle (127) | cap idle (111) | 38 of 256 |
| PR74b | 6 of 256 | 51 of 256 | 77 of 256 | cap idle (173) | cap idle (161) | 79 of 256 |

The primary 24.84 is 1.6 spreads above what the plain world with the published contrast gives on average. In that world about half of the catalogues give at least 16.00, 14.87 and 8.82 (at most those figures: 145, 118 and 109 of 256), so there the figures after the dynamic cut, after the first hour is left out and in the forward period sit where a law of the published size puts them. The caps are idle there and allow no comparison; almost every catalogue lies above 7.55 and 8.25. In the sequence-rich planted worlds it is otherwise: 16.00 and 14.87 came out in 8 to 24 of about 256, and 24.84 as seldom as in their null worlds (4 of 255 against 3 of 256); there it is the capped figures that a planted law gives in 110 and 125 of 255 (PR39).

**With the contrast as well**, which no null catalogue gave for any figure:

| World | 24.84 (no cut) | 16.00 (C1) | 14.87 (C2) | 7.55 (C3a) | 8.25 (C3b) | 8.82 (forward) |
|---|---|---|---|---|---|---|
| PA39 | 1 of 256 | 60 of 256 | 57 of 256 | cap idle (108) | cap idle (101) | 60 of 256 |
| PA74 | 216 of 256 | 256 of 256 | 256 of 256 | cap idle (256) | cap idle (256) | 256 of 256 |
| PR39 | 0 of 255 | 8 of 255 | 6 of 255 | 34 of 255 | 32 of 255 | 12 of 255 |
| PR39a | 0 of 256 | 6 of 256 | 8 of 256 | 42 of 256 | cap idle (34) | 12 of 256 |
| PR39b | 0 of 256 | 13 of 256 | 19 of 256 | cap idle (66) | cap idle (59) | 24 of 256 |
| PR74b | 0 of 256 | 50 of 256 | 76 of 256 | cap idle (168) | cap idle (157) | 78 of 256 |

For the primary figure this level also asks for both losses of the moved corner, and a law of the published size almost never gives all of it (1 of 256, and 0 of 767 in the three sequence-rich worlds). After a cut, a gain together with its contrast is what separates the planted worlds from the null ones most clearly here: no null catalogue of any of the ten worlds, against 60 of 256 and 6 to 13 of about 256 planted ones after the dynamic cut.

**Also in the evidence file and not on this page**: the gain over separate plain laws by world (`gains.<world>.<cut>.SEP`; published 84.73; here -1.49 in A1, -1.07 in R1, +5.21 in R5, +34.19 in PA39 and +16.57 in PR39); the 5th and 50th percentiles; the shares per earthquake (`figures.<world>.<figure>.per event`); how many spreads each published figure lies above each world's mean (`deviations above the mean`; for the primary figure 11.8 in A1, 4.5 in R1 and 1.6 in R5 and in PA39); where the gain sits for every world (`where_the_gain_sits`); and the losses of the moved corner in the forward window (`forward`).

## 7. Earthquakes for a fair test

**What was simulated, with no assumption.** At the published size of study, the share of planted catalogues above the 95th percentile of the matched null, with no cut. § 6 shows how unsteady that share is in the sequence-rich worlds.

**An extrapolation, labelled as one.** The whole design is scaled, training and scored earthquakes together. The spread of a gain under a refit has a part that grows with the number of earthquakes and a part that does not; both are fitted from the sixteen quarters of each catalogue (plan § 6). Three things are assumed: the planted mean grows in proportion to the count; the null's total mean stays where it is (the last column lets it grow instead, and is given only where that mean is clearly above zero); and the test is a normal one, 1.645 null spreads plus 0.842 planted ones, not the simulated percentile of the column beside it. The number is the smallest count of scored earthquakes at which a planted world would then be told from its null 4 times in 5 at a 5 % false-alarm rate. Its digits are the calculation's, not its precision: the range is the 5th to 95th percentile on resampling the catalogues of both worlds (after the review, not in the plan).

| Planted world | Matched null | Found at the published size | Scored earthquakes for 4 in 5 | Range on resampling | Times the published size | If the null's mean grows too |
|---|---|---|---|---|---|---|
| PA39 | A1 | 251 of 256 | 3,365 | 2,900 to 4,200 | 0.35 | not given |
| PA74 | A1 | 256 of 256 | 935 | not resampled | 0.10 | not given |
| PR39 | R1 | 76 of 255 | 28,699 | 20,700 to 40,700 | 2.96 | 34,545 |
| PR39a | R2a | 41 of 256 | 210,226 | 64,200 to 653,200 | 22.16 | not given |
| PR39b | R2b | 130 of 256 | 35,655 | 19,900 to 64,700 | 3.84 | not given |
| PR74b | R2b | 180 of 256 | 17,343 | not resampled | 1.83 | not given |

These rows are for a test with no cut, in invented worlds, with a version of the procedure that passes the authors' yardstick less often than they report of theirs. After the dynamic cut the shares found at the published size are higher in every sequence-rich world (148 of 255, 119 of 256, 176 of 256 and 204 of 256), so fewer earthquakes would do; that extrapolation was not in the plan and was not made. The 210,226 of PR39a is what an uncut test pays where early aftershocks are missing by the curve the authors' own cut assumes.

**Arithmetic on the printed errors**, assuming the printed error is right and grows as the square root of the count. In our null worlds it is too small by 1.5 to 3.8 (§ 5.3); if a real catalogue behaves like them, these counts are too low. The third column takes the mean gain of a null world per earthquake off the published gain, where that mean is clearly above zero.

| Gain per earthquake from | Scored earthquakes | Less a null world's mean |
|---|---|---|
| the fitted law's own expectation | 25,806 | R1 29,622 |
| primary as realised | 10,494 | R1 11,446 |
| forward | 9,896 | R1 11,219 |
| dynamic threshold | 7,578 | R1 8,216, R2a 8,432, R2b 8,245 |
| without the swarm cell | 4,297 | R1 5,078 |
| rate cap 100 a day | 20,837 | as it stands |

The first two rows are set by two swarms, which carry over nine tenths of the primary variance.

**None of these counts independent events.** The authors' error groups scored earthquakes into components within 1 km and 1 day: 5,309 for 9,568, which is 0.55 for each scored earthquake, against 0.66 to 0.95 in our worlds. Components are not independent either, since parents reach 50 km and 300 days. What the worlds say is plainer: the same law and the same count of earthquakes, and a test that finds it in 98 of 100 catalogues of one family and in somewhere between 4 and 62 of 100 of the other. The published catalogue resembles each family in something: its fitted law expects 15.84 nats, which is what the plain planted world gives (15.6) and not what the sequence-rich one gives (6.9); its first-hour share of 5.7 % is that of the sequence-rich world with nothing missing (5.1 %) and not of the plain one (0.5 %); and it has fewer components for each earthquake than any world here. So a count of earthquakes does not size a fair test. It would have to be sized from invented catalogues matched to its region.

## 8. What this does not say

- Whether magnitudes depend on their parents. A world without a dependence shows none, and a world with one planted shows only that the method can see it.
- That the published result is wrong, or right. "Not found in 256 tried" is a statement about each of six worlds as we built them, four of them the same draws, with a version of the procedure that is not the authors', in a study whose own check failed.
- That the authors' nulls are wrong. Ours are others; A2 and A6 only resemble them.
- Anything about Southern California. Nothing was fitted to a catalogue. Worlds R are tuned to one printed share and miss it once events go missing; A7 is our guess at a swarm.
- **The joint result**: a primary gain, then a forward and a backward gain from the same frozen fit, with a contrast that holds under the cuts. Not simulated together.
- **The gain without the swarm cell** (8.68 ± 2.88 over 6,310): no world here has that design.
- **Missing early aftershocks at the published exposure.** Not reached.
- **The rate caps**, whose rule we guessed and which were idle in most worlds.
- What the abstract's authors did, and the older tests on successive magnitudes. Not run.
- Not simulated, so "not found" does not cover them: location error, a background that clusters inside a cell, a b-value that changes in time within a sequence, a bent magnitude scale, network changes, a catalogue still being revised, another geography.
- The recount (K5) covers the tables, not the sentences, and its author knew the judge's output format. It is a check on arithmetic, not a second reading of the plan. Three reviewers that wrote none of this then recomputed the main tables from the per-catalogue file and attacked the wording; [result-review.md](../experiments/_magnitude-dependence-null/result-review.md) lists what they found and what was done.

## 9. What a registration for real data would need

None was drafted. One would need:

1. **A region and years nobody here has seen results for.** Not Southern California from 2008 on, whose totals both readers and this page carry; and for California from 1998, rules chosen by someone who has read none of this.
2. **The rule fixed beforehand, in full**: the cut (the dynamic threshold is the only one printed completely), whether parameters are frozen at the published values or refitted, the score, and one headline figure. A frozen test has less freedom and needs its own null.
3. **Its own invented catalogues as the yardstick**, built before the real ones are scored: independent magnitudes, matched to the region on the count of scored earthquakes and on the share in the first hour after larger events, run through the same program. The threshold comes from them and not from the printed error, which was too small here by up to a factor of 3.8. Two attempts here did not reach the published first-hour share with aftershocks missing; a plan would have to say what it does if the match fails.
4. **A judged statistic that is more than a gain**: after the dynamic cut, the gain together with the contrast separated planted from null worlds most clearly here. Its power was not measured in this study and would have to be simulated first. The full primary result, with the losses of the moved corner, is too rare even where the law holds to serve.
5. **A size set from the region's own invented catalogues.** By extrapolation, and without a cut, about 3,400 scored earthquakes in our plain world (known to within about a quarter) and from about 29,000 to about 210,000 in our sequence-rich ones (each known only to a factor of two to ten from end to end). What sets the difference was not tested.
6. **A catalogue whose vintage is known** ([ADR-0064](adr/0064-data-vintage-and-the-second-clock.md)) with one magnitude type, since magnitude error and rounding were the one fault that added to the corner law's gain.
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
| The recount (K5), and the review of the results | [recount.py](../experiments/_magnitude-dependence-null/recount.py), [recount.json](../experiments/_magnitude-dependence-null/recount.json), [result-review.md](../experiments/_magnitude-dependence-null/result-review.md) |
| The look after K3 failed, and the checks made after the review | [after_k3.py](../experiments/_magnitude-dependence-null/after_k3.py), [after_k3.json](../experiments/_magnitude-dependence-null/after_k3.json), [after_review.py](../experiments/_magnitude-dependence-null/after_review.py), [after_review.json](../experiments/_magnitude-dependence-null/after_review.json) |
| The worlds, the method, the judge | [magnitude_dependence_worlds.py](../src/rupture/pipelines/magnitude_dependence_worlds.py), [magnitude_dependence_null.py](../src/rupture/pipelines/magnitude_dependence_null.py), [magnitude_dependence_null_judge.py](../src/rupture/pipelines/magnitude_dependence_null_judge.py) |
| The evidence: every table, and every catalogue's figures | [magnitude_dependence_null.json](evidence/magnitude_dependence_null.json), [magnitude_dependence_null_catalogues.json.gz](evidence/magnitude_dependence_null_catalogues.json.gz) |
| The test that holds this page to the evidence | [test_magnitude_dependence_null_evidence.py](../tests/unit/pipelines/test_magnitude_dependence_null_evidence.py) |

The 4,096 result files of the run (about 93 MB) are not committed. Every table here can be rebuilt from the per-catalogue file; the run can be repeated from the seeds with `python -m rupture.pipelines.magnitude_dependence_null run` and the settings file, in about 1.3 processor hours.
