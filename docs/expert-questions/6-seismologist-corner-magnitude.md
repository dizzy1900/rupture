# Brief 6, for a seismologist: how large can earthquakes get on an oblique continental fault?

*For someone who builds regional or global seismicity models, or source models for hazard maps. Reading: 10 minutes. Answering: about an hour.*

## The question

Our forecasts need a magnitude law for two regions: the East Anatolian Fault corridor (Türkiye) and the Himalaya of Nepal. One region's catalogue cannot fix its upper end, so we borrow it from global values by type of plate boundary (Bird & Kagan 2004, BSSA 94, 2380) [`widely-used`].

1. **Which population do larger earthquakes of the East Anatolian corridor belong to**: continental transform (corner 8.01), continental convergent (corner 8.46), or a mixture? If a mixture, in what shares of *events*?
2. **Is 8.46 defensible for the Himalaya**, or should one regional value replace it?

## The law

The share of earthquakes above magnitude *m*, among those above *m0*:

    S(m) = exp(-beta (m - m0)) * exp( e - e * 10^(1.5 (m - m0)) ),    e = 10^(1.5 (m0 - mc))

*mc* is the **corner**: there the rate has dropped to about 1/e of a plain Gutenberg-Richter law. It is **not a maximum**. A largest credible magnitude of 8.2 is not a corner of 8.2.

| Boundary class | Corner | Range |
|---|---|---|
| continental rift | 7.64 | 7.38 to 8.40 |
| continental transform | 8.01 | 7.80 to 8.48 |
| continental convergent | 8.46 | 8.07 to 8.67 (upper end by an argument about coupling: the likelihood has no upper limit) |

## Why the choice is awkward

- **The label is geometric.** The plate model behind the classes (PB2002) uses "transform" only where the boundary runs within 20 degrees of the plate motion. Seven of the twelve steps between Anatolia and Arabia are labelled "convergent", though the fault is mostly strike-slip. We take the 20-degree rule to be the reason, but did not recompute the angles.
- **The authors have done both.** In 2004, earthquakes beside a "convergent" step count towards the 8.46 population, strike-slip ones included. In 2010 Bird, Kreemer & Holt (SRL 81, 184) [`single-study`] chose the class from the strain-rate tensor, giving mainly strike-slip continental areas 8.01.
- **8.46 leans on one earthquake.** Its 1900 to 2002 estimate (8.43) would be about 0.5 lower without Assam 1950 (magnitude 8.62).
- **Both regions lie partly or wholly in "orogens"**, where the authors call their plate model inaccurate: all of the Nepal boundary, 27 % of the Türkiye one.

## What we do now, and how much it matters

We mix the class laws by boundary length. For Türkiye that is 49 % convergent, 41 % transform and 11 % rift. Weighted by published event rates, convergent rises to 67 to 69 %. Nepal is all convergent.

| Türkiye, fit of 2022 | Average number of direct offspring per event | Chance of M 7.8 or more, relative to no corner |
|---|---|---|
| no corner | 1.04 (above 1: sequences could grow without end) | 1 |
| mixture by length | 0.888 | 0.71 |
| mixture by event rate | 0.896 | 0.78 |
| transform only, 8.01 | 0.877 | 0.62 |

One standard error of *beta* moves the offspring number from 0.80 to 1.00, more than this whole choice. For Nepal, a corner 0.5 lower takes 38 % off the expected number of M 7.8 and above. So: **the choice moves the largest magnitudes and little else.**

## What we found in the literature

- *Himalaya, upward:* Michel et al. (2021, GRL, doi 10.1029/2021GL093106) [`single-study`; read in part] find a most likely maximum near 8.65 for Nepal in a tapered model; whether their "maximum" is our corner needs checking. Stevens & Avouac (2016, GRL 43, 1118) [`single-study`; read in part, as a thesis chapter] argue that the whole arc needs earthquakes above Mw 9.0.
  Neither supports a corner near 8.0.
- *East Anatolia:* published largest magnitudes from before 2023 run from 6.8 to 7.7. After the 2023 earthquakes, 8.2 for an end-to-end rupture (Carena et al. 2023, *Tectonics*) [`single-study`; read in part]. These are maxima by segment or rupture, not corners. We found no published corner for this fault.

**Please separate what was known before from what was learned from the earthquakes of 2015 (Nepal, Mw 7.8) and 2023 (Türkiye, Mw 7.8).** We may use a later value for new forecasts, but not to re-score old ones.

## What a useful answer looks like, and what we would do with it

| Answer | What we would do |
|---|---|
| "Transform; the convergent label is an artefact" | Propose 8.01 for the East Anatolian corridor, already one of our declared alternatives |
| "Convergent or mixed, by shares of events" | Propose event-rate weights in place of length |
| "The class approach does not work here; use X" | Compare X with the rule, for new forecasts only |
| "For the Himalaya use Y" | Propose Y, with its date |

**What it would unlock.** Little at once, and we say so plainly. No forecast uses this law yet, and the project's owner can adopt the *rule* without your answer; you would settle two of its *values*. It matters for simulations of rare large sequences.

---
*Written 2026-12-31 for an open research project on how far earthquakes can be forecast (<https://github.com/dizzy1900/rupture>). Nothing it produces is a warning. It was drafted with AI agents and no expert has checked it, so doubt it. An answer of a few lines helps, "wrong question" included. We would publish nothing you write without your consent, and would not call it a review or an endorsement.*
