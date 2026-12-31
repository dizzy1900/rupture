# Brief 4, for a GNSS processing specialist: a position solution an earthquake cannot leak into

*For someone who has run kinematic precise point positioning, or produced orbits and clocks. Reading: 15 minutes. Answering: one to two hours.*

## The question

A published stack of five-minute positions shows motion in the two hours before large earthquakes. We want to check it with a second solution that the earthquake itself cannot have contaminated.

1. **Is it enough to use orbits and clocks from a network without the stations the earthquake moved, or must orbits, clocks and biases stop at the origin time?** If leaving stations out is enough, at what displacement: 1 cm, or 1 to 2 mm? Can shaking, cycle slips or wrongly fixed ambiguities still carry anything back?
2. **Which software, products and settings would you use** for earthquakes of M 7.0 to 7.6 since 2024, and is their noise at periods of 1 to 24 hours low enough to be of use?
3. **Is one east and one north shift per epoch, common to all stations within 500 km, a fair model of the shared error at those periods?** Or do troposphere, satellite geometry or ambiguities leave a gradient or rotation that could look like slip?

## The claim

Bletery & Nocquet (2023, *Science* 381, 297) [`contested`] stacked positions from the 48 hours before 90 earthquakes of Mw 7 or more, each projected on the displacement that slip at the coming hypocentre would cause. They report growth with a time constant of 1.27 h to 3.9 x 10^18 N m
(Mw 6.3) at the origin. Bradley & Hubbard (2023 and 2024, web posts) find that it vanishes when the mean of stations beyond 200 km is removed. The authors reply (2024, *Seismica* 3(2)) that the filter may remove signal, and hold to at least Mw 5.6.

The positions are the Nevada Geodetic Laboratory's: GipsyX, precise point positioning, a filter with a smoother, orbits and clocks fixed to JPL final products. All of these use data from after the origin.

## What is already known

- **The clocks can leak.** Freymueller, Peidou & Ries (2026, [doi 10.1007/1345_2026_426](https://doi.org/10.1007/1345_2026_426)) [`single-study`; **abstract only**, the publisher refused our program] report that one station in JPL's global network, moved about 20 mm by the 2011 Tohoku earthquake but given one position for the day,
  biased the satellite clocks. Positions *before* the earthquake were off by about 2 mm, those after by about 0.5 mm. They conclude that this common error mimicked the precursory signal at Tohoku, in the same positions the claim used.
  With JPL's newer strategy (IGS20) one such station has about half the effect, but its published products used two other displaced stations. They recommend leaving out stations displaced by about a centimetre, and warn about surface waves passing through the network.
- **So can day boundaries.** Wang et al. (2026, [doi 10.1016/j.eqrea.2025.100392](https://doi.org/10.1016/j.eqrea.2025.100392)) [`single-study`, `negative-result`] used PRIDE PPP-AR on 24 stations before the 2023 Mw 7.8 Türkiye earthquake. Day-by-day processing gave an accelerating signal that survived
  common-mode removal. Continuous multi-day processing, with Wuhan University's rapid products, made it vanish; the authors blame the day boundary. Rapid products still use data from after the origin.
- **The receiver filter probably does not leak.** With the reported process noise (1 m per root second, about 17 m between epochs) and phase precision near 1 cm, one epoch hardly constrains the position before it. This is our arithmetic, and it says nothing about ambiguities or troposphere, which also link epochs.

What is still open is whether excluding displaced stations is *enough*, whether any archived real-time product is strictly causal, and how noisy either is.

## Sizes that matter

| | |
|---|---|
| What 1 mm of motion common to all stations looks like in the raw stack | 6 x 10^17 N m at a dense, close network (Hyuga-nada, Japan, 2024); 2 x 10^18 N m at a more distant one (Aomori, Japan, 2025) |
| So 2 mm, in proportion | about 1 to 4 x 10^18 N m: the size of the claimed signal, *if* it had the same sign at every earthquake. The 2 mm is from a Mw 9; smaller earthquakes move fewer stations |
| Earthquakes after 2024-01-01 that pass our draft rules (M 7 or more, shallower than 60 km, at least 3 stations within 200 km and 10 beyond, no other M 7 near by in the 90 days before) | 7: Hualien 2024, Hyuga-nada 2024, Cape Mendocino 2024, Sand Point 2025, Hubbard Glacier 2025, Aomori 2025, off Miyako 2026 |
| Smallest average precursor that a stack of five of them would show (the five whose noise we measured; 1 % false alarms, four times in five) | about Mw 6.5, more than the claimed 6.3 |
| Raw observations | Japan's need an application; ready-made positions are public |

**Our method.** For each epoch we fit one moment and one network-wide shift *together*: `d_j(t) = g_j M(t) + T(t) + noise`, where `g_j` is the predicted displacement of station *j* per unit moment. A common clock error goes into `T`. Its false-alarm rate comes from the same stations in quiet periods.
**Where it failed:** with one quiet year, matched by season and time of day, a nominal 1 % test ran at 0.2 % or 6.7 %, depending on the year. A year holds only 6 to 40 independent 48-hour spans per earthquake, so this may be too little data and not changing noise. And no quiet period contains the leak an earthquake causes.

**A candidate, not a choice:** PRIDE PPP-AR in continuous mode, observations cut at the origin, run once with rapid products (not causal, but on continuous days) and once with archived real-time products. We have run nothing.

## What a useful answer looks like, and what we would do with it

| Answer | What we would do |
|---|---|
| "Excluding displaced stations is enough; use products P" | Name P in the plan, and list each earthquake's displaced reference stations |
| "Only products that stop at the origin will do; use R" | The same with R, after measuring its noise in quiet periods |
| "Neither is quiet enough at these periods" | Give up a GNSS verdict, and turn to [brief 5](5-geodesist-tilt-or-strain.md) |
| "Your shift model misses a gradient" | Add it, and work out the power again |

**What it would unlock.** Our draft test plan forbids any verdict, for or against, without a second solution. Your answer would tell us which one to build. A verdict would still need that solution run, a false-alarm rate that holds (ours does not yet), and an estimated 15 to 22 earthquakes instead of seven.
Sooner, and on earthquakes already studied, one could measure how much of the *published* stack is clock error and day boundaries. If you know a simple way, tell us.

---
*Written 2026-12-31 for an open research project on how far earthquakes can be forecast (<https://github.com/dizzy1900/rupture>). Nothing it produces is a warning. It was drafted with AI agents and no expert has checked it, so doubt it. An answer of a few lines helps, "wrong question" included. We would publish nothing you write without your consent, and would not call it a review or an endorsement.*

*Tags in brackets are our judgement of a cited work: `established` (reproduced or in use for years), `widely-used`, `single-study` (one group, not repeated that we know of), `contested` (challenged in public), `negative-result`, `preprint`.*
