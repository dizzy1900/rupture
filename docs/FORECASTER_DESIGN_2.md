# T5, second design: does it pay to adapt to each sequence?

**Status: proposed beside [FORECASTER_DESIGN.md](FORECASTER_DESIGN.md), which stays as it is.** Written 2026-12-31 with proposed
[ADR-0102](adr/0102-t5-on-whole-sequences.md). Every power figure is **SYNTHETIC**. No earthquake row was read, fitted or scored, and nothing is registered.

## 1. The five-minute page, for the owner

**The question.** After a large earthquake, does an ETAS-I that corrects its aftershock productivity from what the sequence has done so far score better than one that keeps
the value fitted on earlier sequences?

**The answer to "can T5 succeed?"** Not as a claim that one model *beats* another. By the marks frozen before the run, **none of the three rules tried is
good enough on the data this project may use.** Something smaller is possible: to measure the gain, and to test whether the non-adapting model's law can be true.

| Rule | What a "yes" would say | Finds the published effect, 59 sequences | Fails because |
|---|---|---|---|
| **L1** total gain ≥ ln 40 (3.69 nats) | "The non-adapting law, as fitted, is rejected" | 89, 92 and 98 % on the three published rows | it also says yes in up to 42 % of runs where productivity turns over after a day, which the plan had called false |
| **L2** the same without the largest sequence | the same, and not one sequence's doing | 74, 83 and 92 % | the same world (up to 17 %), and 74 % is below the 80 % asked |
| **SEQ-BET** one bounded vote per sequence | "The average clipped gain is above zero" | 4, 10 and 18 % | far too weak. Its false claims are rare (at most 5 in 1,000) |

**What changes from the present design.** One device with one new number (`ψ`) replaces the filter, the ceiling gate and the chain of three reads. The unit is the sequence.
The result is a measured gain and one test of a law, not a win.

**What it costs.** About 1 to 1.5 processor hours on real rows for an E1 base, 3 to 4 for E2 [arith], after an engine check on synthetic catalogues with places (up to 4 hours) and
the code of § 7. No download over 5 GB and no money.

**What it could show.** That sequences differ enough for adapting to matter, and by how much. The expected gain is **0.008 to 0.018 nats an event** at the published California
exponents, **below the 0.02 this project proposed as worth acting on**; it is 0.06 only if productivity rises with magnitude as steeply as in the ADR-0066 fixture.

**The strongest argument against it.** Nobody believes every sequence has the same productivity. USGS forecasts already update it as a sequence unfolds. Rejecting a law that is known to
be wrong is close to a foregone conclusion, and a rejection cannot say *why* it was wrong.

**What you have to decide.**

1. Whether T5 may end in **a measured gain and a test of a law**, instead of "beats ETAS-I". Without that, our advice is to close T5's claim on Californian catalogues.
2. Whether L1 may be used at all. INFERENCE_DESIGN § 5.5 lets this statistic decide nothing today. We advise asking a statistician.
3. Which sequences: **we recommend 1990 to 1998 only** (about 42). They need no new permission to open later years and leave everything from 1998 on unread.
4. Whether 0.02 nats an event still marks what is worth acting on. If it does, the likely result is "real and too small".
5. The first fit of E0, E1 and E2 (ADR-0097) comes first in any case.

**Our recommendation.** Do 1990 to 1998 once, as a measurement with L1 beside it if a statistician agrees. Do not spend the 1998 to 2020 data on this question unless that gain is at least 0.02.

## 2. The contrast

Sequences start with an M ≥ 5.0 earthquake (2.5 above `m_ref`) and are scored from 1 hour to 30 days after it.

- **B, does not adapt.** ETAS-I in the recorded-event score (E1), its triggered rate times three factors for ages under 1 day, 1 to 7 days and over 7 days. The factors are fitted on earlier
  sequences and frozen. B is given everything a refit could learn about *sequences in general*.
- **A, adapts.** B times one number `c` and C2's multiplier, started afresh at each sequence: `G(t) = (1 + ψN)/(1 + ψL)`, with `N` the aftershocks credited so far and `L` those expected. `ψ = 0`, `c = 1` is B.

`D_s` is A's score minus B's over sequence `s`, compensators included. Reported: `Σ D_s`, per sequence and per event; the largest sequence's share; the range when one sequence is left out;
the fitted `ψ`; times and places separately; and the same against E0, C1 and C3.

**Is A only a refit under another name?** Not of the kind B is. When productivity is 20 % lower everywhere, B absorbs it, the fit chooses `ψ = 0` in 58 to 80 % of runs and L1 claims in
at most 2.8 %. But A **is** a familiar thing: `G` is the mean of a gamma prior updated by Poisson counts, which is the Bayesian updating of productivity that others describe (§ 3).

**What was not simulated: C2 and C3 as built** (ADR-0101). C2 has one state for all California and C3 fixes each source's factor at its birth. The device here is C2 with a state for each sequence. It is
the simplest one aimed at the question. How C2 and C3 compare with it is untested.

**A correction to a hope in ADR-0101.** Its fourth suggestion is that C2 and C3 pool over parents, where § 3.1 puts 0.15 nats an event. That figure is for learning every parent's *own* productivity. If parents scatter independently, pooling averages the
scatter away. In world P, which has exactly that scatter, the pooled device gained 0.008 to 0.018 an event in the published rows. Pooling reaches more only if neighbours share a productivity, and nobody has measured that here.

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
productivity; it is the nearest prior art. Omi et al. (2015) on Bayesian aftershock forecasts could not be reached either.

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
- **Each period is read once for this question.** S42 is also the present design's D-score period, where its filter was to be chosen. Using it here spends it. The completeness curve was already checked on it.
- SCEDC holds mostly the same earthquakes: a sensitivity check, never a second result. No row is committed (ADR-0075).
- The committed rule picks the largest event first, which looks ahead. A real run needs a forward rule: a sequence opens at any M ≥ 5 that no open sequence covers, and closes after 30 days. Its count will differ.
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

- **N3 fails L1 and L2, and that stands.** All of it is in R78 (R44: at most 16). *Seen afterwards:* adapting really does gain there, +0.12 nats a sequence, because each phase lasts long enough to learn. The plan was wrong to call that world false. The mark is not
  moved. The lesson is real: **a claim by L1 does not mean that sequences keep one productivity.**
- **Missing events can produce the claim.** If the true completeness curve is 0.3 above the declared one and sequences do not differ, L1 claims in 0 to 2.5 % (R44) and 18 to 31 % (R78) of runs.
- A wrong Omori shape did not: at most 4.3 %. The three age factors absorb it.

**Smallest effect L1 finds four times in five**, when all events of a sequence share one factor. σ is the scatter of its logarithm before clipping; the last two are the mean gains:

| Row | Read | σ | Nats a sequence | Nats an event |
|---|---|---|---|---|
| R44 | S42 | 0.77 | 0.22 | 0.012 |
| R44 | VX59 | 0.73 | 0.16 | 0.010 |
| R78 | S42 | 0.14 | 0.58 | 0.006 |
| R78 | VX59 | 0.14 | 0.33 | 0.005 |

R44 on V24 or X35 alone does not get there at any σ tried (up to 0.8). SEQ-BET gets there only in R78, at a gain of about 0.05 (S42) or 0.03 (VX59) an event.

**What "no claim" would bound.** An effect of the size above would have been found four times in five *under these laws*. That is a statement about the design. It is not a confidence limit on the gain, and none is offered.

**Limits.** Times only, no places. Both arms know the row's kernel and exponents and fit only the factors, `c` and `ψ`; a real fit is less certain and may be wrong in more ways. The two arms see a completeness curve from the mainshock alone.
Magnitudes stop at 8.0. Sequences are independent and events from outside arrive at a known 0.2 a day.

## 6. How it would be judged

- **Intervals are suspended** (ADR-0082). None is proposed. The gain is described, with its leave-one-out range.
- **L1 needs no interval and no simulation.** If B's fitted law were exactly true, `exp(Σ D_s)` would exceed 40 with probability at most 1 in 40, however heavy the tail. The inequality is Ville's; it also covers places, and it stays valid if sequences are added later.
  In the simulation, with fitted factors, B was rejected when true in at most 3.1 %, against the nominal 2.5 % and a limit of 3.5 %.
- **A rejection means**: B's law, as fitted, does not describe these sequences. **It does not mean** that A is true, that A's expected gain is positive elsewhere, that sequences differ in productivity, or that A "beats" B.
- **No rejection** does not mean the models are equal.
- **ADR-0082 set this statistic aside as a decision rule** because one window can make it arbitrarily large. L2 was meant to answer that and failed its mark. So L1 would always be printed with the largest sequence's share.
- **Places** (ADR-0099): the part of the gain that comes from places is a description. That record allows judgement only on busy schedules, for differences known beforehand; a sequence has 22 to 29 scored events on average in the published rows, so few are busy.

## 7. Work, cost and what stops it

| Step | Processor hours | Stop if |
|---|---|---|
| 1. The first fit (ADR-0097), already planned | 4 to 7 | a fit does not settle |
| 2. Code: the forward sequence rule, a state per sequence, the compensator inside a sequence's zone, a runner that refuses without a registration | 0 | |
| 3. The device in the real engine on SYNTHETIC catalogues with places, elongated ruptures and missing events; marks declared first | up to 4 | B true is rejected more often than the mark allows, or elongated zones alone produce the claim |
| 4. Register. Count the sequences of 1990 to 1998, and nothing else, after that | 0 | fewer than 30 sequences: report as a description only |
| 5. Fit E1 on 1981 to 1990 (100 to 163 passes of about 31 s), then the factors and `ψ` | 0.9 to 1.4 | the fitted `ψ` is 0: publish that; scoring would give zero by construction |
| 6. Score 1990 to 1998 once | under 0.1 | |

Step 5 is [arith] from ADR-0088's 22 s a pass, ADR-0091's factor 1.43 and ADR-0097's pass counts. With E2 it is about 3 to 4 hours. Ceiling proposed for 5 and 6 together: 6.

## 8. What each outcome would mean

| Outcome | Say | Then |
|---|---|---|
| L1 claims, gain ≥ 0.02 | The non-adapting law is rejected; adapting scored this much higher on these sequences | Adopt A as a comparator. Consider an ADR to open 1998 to 2020 for a replication |
| L1 claims, gain < 0.02 (**expected**) | The same, and smaller than what was called worth acting on | Publish. Do not build the per-parent filter for gains of this kind. Keep 1998 on unread |
| No claim | An effect of § 5's size was not seen | Publish with § 5's table |
| Gain below zero | Adapting scored lower on these sequences | Publish as a negative result |

## 9. Other questions considered

- **The per-parent filter (present design).** Its room is 0.014 to 0.022 and its gates cannot be passed (ADR-0101). Not better.
- **A single read of 59 sequences.** Three to six points more power than 1990 to 1998, at the price of every unread Californian year. Not worth it for this question.
- **A lower mainshock magnitude, such as 4.5.** About three times the sequences, each with less in it. Untested; no committed count exists.
- **Do sequences differ at all, without a forecast?** Comparing totals with B's simulated spread would answer it more directly, but it needs B's clustering to be right. It could be added to the same read as a description.
- **Forecasts made in advance** (the ledger, ADR-0081) are the only answer to objection (1)'s cousin, that all these earthquakes are already known. At 2.7 to 5.2 sequences a year in California, 42 take 8 to 16 years.
