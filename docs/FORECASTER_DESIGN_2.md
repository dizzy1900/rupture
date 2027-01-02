# T5, second design: does it pay to adapt to each sequence?

**Status: proposed beside [FORECASTER_DESIGN.md](FORECASTER_DESIGN.md), which stays as it is.** Written 2026-12-31 with proposed
[ADR-0102](adr/0102-t5-on-whole-sequences.md). Every power figure is **SYNTHETIC**. No earthquake row was read, fitted or scored, and nothing is registered.

## 1. The five-minute page, for the owner

**The question.** After a large earthquake, does an ETAS-I that corrects its aftershock productivity from what the sequence has done so far score better than one that keeps
the value learned from earlier sequences?

**Can T5 succeed?** Not as a claim that one model *beats* another. **None of the three rules tried is good enough on the data this project may use**, by marks fixed before the run. What is possible is to *measure* how
much adapting gains, once, and publish it without a verdict.

A *nat* is the unit of the score: 0.01 nats an event means about 1 % more probability given to each earthquake that happened.

| Rule tried | Finds an effect of the published size, 59 sequences | Why it fails |
|---|---|---|
| **L1**: the total gain passes a fixed bar (3.69 nats) | 89, 92 and 98 % of the time, on three published sets of California parameters | It also says yes when the reason is something else: productivity that changes within a sequence (up to 42 %), or missing early events |
| **L2**: the same without the largest sequence | 74, 83 and 92 % | The same, less often (up to 17 %); and 74 % is below the 80 % asked |
| **SEQ-BET**: one limited vote for each sequence | 4, 10 and 18 % | Far too weak, though it seldom claims falsely |

**How this fits with pull request 54 (ADR-0101).** That record suggests asking this question *first*, on the ground that it has more signal. **We agree with the order and not with that reason.** Its 0.15 nats an event is for knowing every
earthquake's own productivity. A correction shared by a whole sequence is expected to gain about a tenth of that (0.009 to 0.018), about as little as the per-earthquake filter could at best (0.014 to 0.022, counted differently). The question still comes first, because it is
cheap, needs no filter, and any later model has to beat this simple correction. So there is **one recommendation**: ask it first (once the first fit is done), expect a small number, and do not expect a win. Decisions 1 and 2 below are how we propose to carry out 54's fourth suggestion. They go further than it: no verdict, and 1990 to 1998 is spent. Its suggestions 1 to 3 can then wait; they matter only if the per-earthquake filter is taken up again.

**What changes from the present design.** One simple correction with one new number replaces the per-earthquake filter, its ceiling gate and the chain of three reads. The unit of evidence is the whole
sequence. The product is a measured gain, not a win.

**What it costs.** About 1 to 1.5 processor hours on real earthquakes with the simpler ETAS-I, 3 to 4 with the fuller one, and about 2.9 more to show the regional version (C3) beside it [arith]. Before that, up to 4 hours of synthetic checks and the code of § 7. No money and no large download.

**What it could show.** How much adapting adds in California from 1990 to 1998. At the published parameters we expect **0.009 to 0.018 nats an event, below the 0.02 this project proposed as worth acting on**. It would be about 0.06 only
if large earthquakes are much more productive than those published fits say.

**The strongest argument against it.** Nobody believes that every sequence is equally productive, and USGS forecasts already update productivity as a sequence unfolds. The likely answer is "yes, a little". A gain also
cannot say *why*: adapting partly repairs ETAS-I's own guess about missing early events, and in the simulation it gained from that after M 7.3 earthquakes even when all sequences were alike.

**What you have to decide.**

1. Whether T5 may end in **a measured gain with no verdict**, instead of "beats ETAS-I". If not, our advice is to close T5's claim on Californian catalogues.
2. Whether to spend 1990 to 1998 on it (about 42 sequences). It needs no permission to open later years. The present design meant to choose its filter on those years.
3. Whether 0.02 nats an event still marks what is worth acting on.
4. Whether this description may go ahead while gate S2(a) is undecided. ADR-0078 asks fitted comparisons to wait for that decision, and this is one, so a yes to 1 and 2 has to say so.

The first fit of E0, E1 and E2 (ADR-0097) has to come first in any case.

**Our recommendation.** *Replaced 2026-12-31 by [ADR-0106](adr/0106-sequence-measurement-check.md): not now; since 2027-01-01 [ADR-0114](adr/0114-sequence-go-or-stop.md), proposed, advises not at all.* Make the measurement once on 1990 to 1998, as a description. Do not use L1. Do not spend the years from 1998 on for this question unless the measured gain is at least 0.02.

## 2. The contrast

Sequences start with an M ≥ 5.0 earthquake (2.5 above `m_ref`) and are scored from 1 hour to 30 days after it.

- **B, does not adapt.** ETAS-I in the recorded-event score (E1), its triggered rate times three factors for ages under 1 day, 1 to 7 days and over 7 days. The factors are fitted on earlier
  sequences and frozen. B is given everything a refit could learn about *sequences in general*.
- **A, adapts.** B times one number `c` and C2's multiplier, started afresh at each sequence: `G(t) = (1 + ψN)/(1 + ψL)`, with `N` the aftershocks credited so far and `L` those expected. `ψ = 0`, `c = 1` is B.

`D_s` is A's score minus B's over sequence `s`, compensators included. Reported: `Σ D_s`, per sequence and per event; the largest sequence's share; the range when one sequence is left out;
the fitted `ψ`; times and places separately; and the same against E0, C1 and C3.

**Is A only a refit under another name?** Not of the kind B is. When productivity is 20 % lower everywhere, B absorbs it, the fit chooses `ψ = 0` in 58 to 83 % of fits and L1 claims in
at most 2.8 %. But A **is** a familiar thing: `G` is the mean of a gamma prior updated by Poisson counts, which is the Bayesian updating of productivity that others describe (§ 3).

**What was not simulated: C2 and C3 as built** (ADR-0101). C2 has one state for all California and C3 fixes each source's factor at its birth. The device here is C2 with a state for each sequence. It is
the simplest one aimed at the question. How C2 and C3 compare with it is untested. In ADR-0101's own SYNTHETIC
worlds C2 gained 0.007 to 0.018 and C3 0.012 to 0.014 nats an event over a base that does not adapt, where the world suited them, and 0.004 to 0.005 where productivity rose: again below 0.02.

**An upper limit the simulation left out.** C2 and C3 are held to a branching ratio of at most 0.98. At the published 0.93 to 0.95 that lets C3 raise productivity by only 3 to 5 %, and lower it freely, so ADR-0101 calls it
**a one-sided correction**. A gain over C3 is therefore partly a gain over a rule that can hardly follow productive sequences. C2 is held to the same limit once a day, so it is nearly one-sided too. Our `G` had no such limit. With one, it would be nearly one-sided too and its gain would differ;
how much is untested. Step 3 of § 7 must declare which is used.

**Why 54's reason does not hold.** Its fourth suggestion notes that C2 and C3 pool over parents, and that § 3.1 of the present design puts 0.15 nats an event on all parents together. That figure is for learning every parent's *own* productivity. If parents scatter independently, pooling averages the
scatter away. In world P, which has exactly that scatter, the pooled device gained 0.008 to 0.018 in the published rows. The two figures are not alike: the first is for each event of a whole catalogue with every parent known, the second
for each scored event inside a sequence and for our device. Pooling reaches more only if neighbours share a productivity, and nobody has measured that here.

## 3. How much is already known

Opened on 2026-12-31 through a summarising fetch; abstracts only, except the USGS page.

| Work | What it says | Status |
|---|---|---|
| [USGS aftershock forecast background](https://earthquake.usgs.gov/data/oaf/background.php) | The forecasts usually keep `b`, `p` and `c` and update productivity, in a Bayesian way, as a sequence unfolds. The page reports no score | claim; `widely-used` |
| [Llenos & Michael (2017)](https://www.usgs.gov/publications/forecasting-unproductivity-2014-m-60-south-napa-aftershock-sequence) | On **one** sequence, updating only productivity forecast better than the generic Reasenberg-Jones model, and a local ETAS better than either generic model | claim; `single-study` |
| [Hardebeck et al. (2018)](https://www.usgs.gov/publications/updated-california-aftershock-parameters) | The spread of productivity between California sequences can serve as a prior for updating. No test of it in the abstract | claim; `single-study` |
| [Page et al. (2016)](https://www.usgs.gov/publications/three-ingredients-improved-global-aftershock-forecasts-tectonic-region-time-dependent) | Regional mean productivity varies almost tenfold; updating is made possible, not scored | claim; `single-study` |
| [Marsan & Helmstetter (2017)](https://agris.fao.org/search/en/records/65df99a60f3e94b9e5da59d2) | Direct aftershocks at fixed magnitude scatter with a coefficient of variation of about 1.0 to 1.1 | claim; `single-study` |
| [Schneider et al., SSA abstract](https://seismosoc.secure-platform.com/a/gallery/rounds/43/details/12304) | USGS is building an evaluation of an ETAS system with Bayesian updating; the abstract gives first findings on simulated forecasts and no comparison | claim; `unverified` |

**Not opened today:** Han, Mizrahi & Wiemer (EGU26-12197, `unverified`), which FORECASTER_DESIGN § 1.2 quotes as finding a "modest positive information gain" from updating
productivity; it is the nearest prior art. Omi et al. (2015) on Bayesian aftershock forecasts could not be reached either, nor
EGU23-17634, on updating an ETAS during the 2023 Türkiye sequence (known to us from a search summary only; it touches a test window of this project and set nothing here).

So the *practice* is old. We found **no scored test over many sequences against ETAS, and none against ETAS-I**, no replication and no rebuttal. That is a short search, not a review. ETAS already adapts in part, because each
aftershock raises its rate. The open part is how much is left after that.

**What a sceptical seismologist would say.** (1) You are testing something known to be false. (2) Your gain may come from missing early events, a wrong Omori law or a round kernel on a long rupture, and not from
productivity. (3) Forty sequences in one state under one network are one case. We agree with (1) and (3). On (2) see § 5.

## 4. Sequences the project may use

From committed counts (`evidence/dense_benchmark_discrimination.json`, ComCat_25, 100 km and 30 days, largest first). No row was read.

| Read | Fitted on | Sequences M ≥ 5 (M ≥ 6) | Needs |
|---|---|---|---|
| **S42**, 1990 to 1998 | 1981 to 1990 | about 42 of the 89 (18) in training. **Assumed even in time**: the split has not been counted | the owner's yes. Inside today's limit |
| **V24**, 1998 to 2007 | 1981 to 1998 | 24 (2) | a new ADR (ADR-0078 decision 6) |
| **X35**, 2007 to 2020 | 1981 to 1998 here; the real one would add 1998 to 2007 | **not looked up**; 35 is V24's rate over 13 years | the one registered California test |
| **VX59** | 1981 to 1998 | V24 and X35 in one read | both |

- Rows only through the loader that stops at 1998-01-01. For S42 a sequence must start by 1997-12-01, so that its 30 days end before the limit.
  A sequence used for fitting must start by 1989-12-02, so that it ends before scoring begins.
- **Each period is read once for this question.** S42 is also the present design's D-score period, where its filter was to be chosen. Using it here spends it. The completeness curve was already checked on it.
- SCEDC holds mostly the same earthquakes: a sensitivity check, never a second result. No row is committed (ADR-0075).
- The years from 1998 on are *unscored*, not unseen: counts, detection shares and b-values of 1998 to 2007 are already committed.
- The committed rule picks the largest event first, which looks ahead. A real run needs a forward rule: a sequence opens at any M ≥ 5 that no open sequence covers, and closes after 30 days. Its count will differ. Where two zones overlap, each event and its share of the expected count belong to one sequence only.
- Nepal and Türkiye are left out: their catalogues start near M 4.4, so a sequence holds too few aftershocks to learn from [judgement].

**What later earthquakes may have influenced.** The published exponents come from fits to 1970 to 2019, and the period behind the 1.05 is not known. One abstract we read is about a Californian earthquake of 2014. None of it set a
threshold, magnitude or window: M ≥ 5, 100 km and 30 days are the repository's earlier rule.

## 5. The simulation

Plan, seeds and marks: [`plan.md`](../experiments/_forecaster-redesign/plan.md), committed before the code. Results: [`sequence_adaptation.json`](evidence/sequence_adaptation.json). 1,000 or 400 runs of
the whole programme per world, all fits included, 0.34 processor hours. The four checks of the code passed.

**How often L1 finds the published effect** (world P: each event has its own productivity, coefficient of variation 1.05; standard error at most 2.5 points; expected gain per event in brackets):

| Row (α/β) | S42 | V24 | X35 | VX59 |
|---|---|---|---|---|
| R41 (0.41) | 86 % (0.009) | 56 % (0.008) | 68 % (0.008) | 89 % (0.008) |
| R44 (0.44) | 89 % (0.014) | 63 % (0.012) | 78 % (0.012) | 92 % (0.012) |
| R46 (0.46) | 97 % (0.018) | 76 % (0.015) | 86 % (0.016) | 98 % (0.015) |
| R78 (0.78) | 100 % (0.060) | 100 % (0.056) | 100 % (0.057) | 100 % (0.057) |

**How often it claims when it should not**, highest over the four reads and rows R44 and R78, against a limit of 35 in 1,000:

| World | L1 | L2 | SEQ-BET |
|---|---|---|---|
| N0: B is true | 31 | 18 | 4 |
| N1: productivity 20 % lower everywhere | 28 | 13 | 3 |
| N3: productivity turns over after day 1 | **424** | **166** | 5 |

- **N3 fails L1 and L2, and that stands.** In the declared run all of it is in R78 (R44: at most 16). *Seen afterwards:* adapting really does gain there, +0.12 nats a sequence, because each phase lasts long enough to learn. The plan was wrong to call that world false. The mark is not
  moved. The lesson is real: **a claim by L1 does not mean that sequences keep one productivity.**
- **R44 passed N3 only because the plan capped the factor**, at 1.04 there, so that productivity hardly turned over. With a cap of 1.7, L1 claims in 79 % of runs on S42 and on VX59 and L2 in 54 and 58 %
  ([`sequence_adaptation_review.json`](evidence/sequence_adaptation_review.json), made after the result). A turnover triggers L1 and L2 in either row.
- **L1 can reject B when ETAS-I is exactly true.** B replaces the events nobody recorded by an average, so it is not the exact law of the recorded ones (ADR-0078). With nothing fitted and `ψ` = 0.1, a single M 7.3 sequence passes ln 40 by itself in
  2.7 ± 0.4 % (R44) and 6.0 ± 1.4 % (R78) of cases, once by 269 nats, and adapting then gains 0.2 and 0.8 nats on average. With every event recorded it is 0.3 and 0.7 %, and the average is a loss. N0 stayed under its limit because such
  sequences are rare and the fit mostly chose `ψ = 0`. **This touches the measurement too, not only L1.**
- **Missing events can produce the claim.** If the true completeness curve is 0.3 above the declared one and sequences do not differ, L1 claims in 0 to 2.5 % (R44) and 18 to 31 % (R78) of runs.
- A wrong Omori shape did not: at most 4.3 %. The three age factors absorb it.

**Smallest effect L1 finds four times in five**, when all events of a sequence share one factor. σ is the scatter of its logarithm before clipping; the last two are the mean gains.
The clip matters: in R44 at σ 0.73 a third of the sequences sit at the highest factor, the mean factor is 0.73 and not 1, and the scatter left is 0.48. So the R44 lines describe sequences that are *less* productive than usual, not more:

| Row | Read | σ | Nats a sequence | Nats an event |
|---|---|---|---|---|
| R44 | S42 | 0.77 | 0.22 | 0.012 |
| R44 | VX59 | 0.73 | 0.16 | 0.010 |
| R78 | S42 | 0.14 | 0.58 | 0.006 |
| R78 | VX59 | 0.14 | 0.33 | 0.005 |

R44 on V24 or X35 alone does not get there at any σ tried (up to 0.8). SEQ-BET gets there only in R78, at a gain of about 0.05 (S42) or 0.03 (VX59) an event.

**What "no claim" would bound.** An effect of the size above would have been found four times in five *under these laws and that lopsided scatter*. That is a statement about the design. It is not a confidence limit on the gain, and none is offered.

**Limits.** Times only, no places. Both arms know the row's kernel and exponents and fit only the factors, `c` and `ψ`; a real fit is less certain and may be wrong in more ways. The two arms see a completeness curve from the mainshock alone.
Magnitudes stop at 8.0, and a sequence at 20,000 events (this cut one sequence of world P in R78; the plan does not mention it). Sequences are independent and events from outside arrive at a known 0.2 a day.

## 6. How it would be judged

- **Intervals are suspended** (ADR-0082). None is proposed. The gain is described, with its leave-one-out range.
- **So the proposal is a description**: the gain, the largest sequence's share, the leave-one-out range, and the same for sequences of M < 6 alone and for the days after the completeness curve is back at `m_ref`, where the repair of missing events matters less. It does not vanish: events missed early stay unknown parents afterwards.
- **What L1 would mean, had it passed.** If B were exactly the law of the *recorded* events, and its parameters were fixed beforehand, `exp(Σ D_s)` would pass 40 with probability at most 1 in 40, however heavy the tail (Ville). A rejection would say that B's
  fitted law does not describe these sequences. It would **not** say that A is true, that sequences differ, that the gain is positive elsewhere, or that A "beats" B. **ETAS-I can be true and L1 still reject** (§ 5). The error rates of § 5, at most 3.1 % in N0, are
  measured for that mixture of sequences and are not guaranteed.
- **A reference simulated from thinned ETAS-I**, with the fits repeated in every simulation, could repair that fault, and not the one shown by N3. Not tried.
- ADR-0082 also set this statistic aside because one window can make it arbitrarily large. L2 was meant to answer that and failed.
- A gain near zero does not mean the models are equal.
- **Places** (ADR-0099): the part of the gain that comes from places is a description. That record allows judgement only on busy schedules, for differences known beforehand; a sequence has 22 to 29 scored events on average in the published rows, so few are busy.

## 7. Work, cost and what stops it

| Step | Processor hours | Stop if |
|---|---|---|
| 1. The first fit (ADR-0097), already planned | 4 to 7 | a fit does not settle |
| 2. Code: the forward sequence rule, a state per sequence, the compensator inside a sequence's zone, a runner that refuses without a registration | 0 | |
| 3. The device in the real engine on SYNTHETIC catalogues with places, elongated ruptures and missing events; marks declared first, among them that a version made to look ahead is caught in its expected counts as well as its rates (ADR-0101's mark F2 failed on that: C3 looking a day ahead was caught in its totals 3 times in 100, where 10 were asked, partly because few instants fell near a window's end; choose some that do) | up to 4 | ETAS-I exactly true, with missing events and M ≥ 7 sequences, or elongated zones alone, give a gain comparable with the 0.009 to 0.018 expected |
| 4. Register. Count the sequences of 1990 to 1998, and nothing else, after that | 0 | fewer than 30 sequences: report as a description only |
| 5. Fit E1 on 1981 to 1990 (100 to 163 passes of about 31 s), then the factors and `ψ` | 0.9 to 1.4 | the fitted `ψ` is 0: publish that; scoring would give zero by construction |
| 6. Score 1990 to 1998 once | under 0.1 | |

Step 5 is [arith] from ADR-0088's 22 s a pass, ADR-0091's factor 1.43 and ADR-0097's pass counts. With E2 it is about 3 to 4 hours. Reporting C3 beside it adds about 2.9 hours
(142 evaluations, 140 ns a pair, ADR-0101, on the 5.2 × 10⁸ pairs of 1981 to 1990; the number of evaluations is from SYNTHETIC catalogues); C1 and C2 add almost nothing. Ceiling proposed for 5 and 6 together: 6 hours, or 8 for E2 with C3.

## 8. What each outcome would mean

| Outcome | Say | Then |
|---|---|---|
| Gain ≥ 0.02 | Adapting scored this much higher on these sequences | Consider, by a new ADR, adding A to the comparators and opening later years for a replication |
| Gain above 0 and below 0.02 (**expected**) | The same, and smaller than what was called worth acting on | Publish. Keep the years from 1998 on unscored |
| The gain is gone in the M < 6 sequences or after the curve is back | The gain is where events are missing | Publish as a probable repair of ETAS-I's guess, not as differing sequences |
| Gain at or below 0, or a fitted `ψ` of 0 | No gain on these sequences | Publish as a negative result. It does not show that the models are equal |

## 9. Other questions considered

- **The per-parent filter (present design).** Its room is 0.014 to 0.022 at published exponents, and with its present gates it could seldom succeed (ADR-0101). Not better.
- **A single read of 59 sequences.** One to three points more power for L1 than 1990 to 1998, at the price of every unread Californian year. Not worth it for this question.
- **A lower mainshock magnitude, such as 4.5.** About three times the sequences, each with less in it. Untested; no committed count exists.
- **Do sequences differ at all, without a forecast?** Comparing totals with B's simulated spread would answer it more directly, but it needs B's clustering to be right. It could be added to the same read as a description.
- **Forecasts made in advance** (the ledger, ADR-0081) are the only answer to the objection that all these earthquakes are already known. At 2.7 to 5.2 sequences a year in California, 42 take 8 to 16 years.
