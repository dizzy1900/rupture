# Can a Cascadia slow-slip forecast from seismic energy be tested in a useful time?

**Status, 2026-12-24: a desk study of roadmap track T7. Nothing here is registered, and no geodesist
or seismologist has reviewed it.** No seismic feature was computed, no model was fitted to data, and
no signal was compared with any onset. It does not say whether the published result is true.

- Simulated numbers are labelled SYNTHETIC. They are statements about invented worlds.
- Event dates and counts come from published lists and are labelled ALREADY SEEN.
- **This track is about slow slip. Nothing in it is, or may be presented as, an earthquake
  forecast.**

## 1. The answer

**Do not start T7 as the roadmap describes it. No forecast test of this effect has enough power this
decade. One smaller piece of work is worth doing: an audit of the published result on data to the
end of 2017 (section 5).**

The published result is Hulbert et al. (2020): continuous 8 to 13 Hz seismic energy at borehole
stations rises before Cascadia slow-slip episodes. The useful question is whether that energy tells
a forecaster more than two things already known: the date of the last episode, and the tremor
catalogue.

1. **A test would need 35 to 52 years.** Large episodes near the stations are nearly periodic, so a
   clock is already a sharp forecast. For energy added to clock plus tremor, seven days ahead, 80 %
   power needs 29 to 46 episodes even if the energy rises about 30 days before 95 % of onsets
   (SYNTHETIC, section 4.2). Weaker precursors need more.
2. **The episodes since 2018 are too few.** Three near the stations are published for 2019 to
   2022-09, or six if a second patch about 100 km away is counted (ALREADY SEEN, section 3). With
   those, the same strong precursor is detected in 5 to 22 % of runs. With the 10 to 13 that might
   be listed by the end of 2026, it is detected in 25 to 41 % on a regular clock.
3. **The roadmap's rule does not decide.** It would abandon the track after three failures to beat
   the clock and names no test. Read as "significant at 5 %", a real weeks-ahead precursor fails it
   two times in three. Read as "better on average", a model with no skill passes in 38 to 52 % of
   runs (SYNTHETIC, section 4.3).
4. **A prospective Cascadia slow-slip forecast already exists** (Gualandi, Darcy and Corbi, 2026,
   unreviewed preprint). It uses slip and tremor, not seismic energy.
5. **The published evidence was never scored against a clock.** Its measure is the correlation
   between estimated and true time to the next episode. A clock alone reaches a median of 0.93 on
   that measure for a cycle as regular as this one (SYNTHETIC, section 4.5).

**What the audit can and cannot show.** It can show that the published correlation is within a
clock's reach, that the build-up does not reproduce in independent code, or that the apparent lead
comes from late onset dates or from season. Each would correct the record. It scores about five
episodes that the authors already used as their test set, so it cannot confirm the effect, and it
cannot rule it out. If only a result that can end in a confirmed forecast is wanted, the
recommendation is not to start.

## 2. The record, corrected

These are statements made or implied in [`ROADMAP.md`](ROADMAP.md) T7 and
[`RESEARCH_LANDSCAPE.md`](RESEARCH_LANDSCAPE.md) § 3.8, checked against the sources in section 9.
Both documents now carry dated notes that point here.

| Statement | Finding |
|---|---|
| There is no prospective record; T7 would be the first | **False.** Gualandi, Darcy and Corbi forecast moment release 1 to 5 weeks ahead by segment from 2024-08-01, with persistence, autoregressive and renewal-clock baselines. Two northern episodes fall in their test period. |
| Nobody else has looked at seismic noise before these onsets | **False.** Papin and Thomas (SSA 2023, poster abstract) compute noise power at 1 to 10 Hz before onsets and report it growing. One episode is examined in detail. The episodes and years are not stated, so some after 2018 may already have been used. |
| Hulbert et al. reach "Pearson correlation about 0.56" | **Not found.** The article names the metric and prints no value in its text. The figures and supplement were not read. |
| The labels are independent of the model and the evaluation stream updates itself | **Only partly.** The live stream is run by the competing forecaster and states no licence. The independent catalogues (Costantino et al., 2026) end in September 2022. |
| GNSS-derived labels can replace tremor logs | **Hulbert et al. argue against it.** Finding slow slip in GPS needs smoothing in time. They say this can misplace an onset by days to weeks and so flatter the result. They also reject local labels, because the stations may record an episode that began elsewhere and is migrating in. They report similar or better results with local labels, which is consistent with that warning. |
| Six more cycles, 2018 to 2026 | PNSN lists six large episodes from Spring 2018 to Summer 2024. The 2018 one is in the original test set. The preprint reports a second northern episode before April 2026. |
| The stations are on Vancouver Island | **Mostly wrong.** Five of nine are on Washington's Olympic Peninsula (B001, B004 to B007), including the best one, B001. Four are in British Columbia (B009 to B011, B926). B005 to B007 lie within 300 m of each other, as do B009 to B011. |
| The build-up starts about 100 days ahead | Holds as a description of a stack over all cycles, training and test together. The features are 90-day trailing means. |
| The 2018 episode was missed; the split was 50/50 in time | Holds. |
| The predictability horizon is 2 to 65 days by segment [`established`] | **Overstated.** It is the envelope of bounds over 13 segments from one study of 2007 to 2017. It applies to slip rate passed through a filter with a 115-day delay, which the authors say rules out real-time use. Without the filter they cannot tell the series from a linear stochastic process. |
| A lead time beyond that horizon is rejected mechanically | **Not supported**, for that reason. The same paper says a stochastic approach remains the best tool at longer range. |
| The slip stream "updates in place" | **Wrong in detail.** Each day is a separate folder holding the full history, so versions are kept. The listing read on 2026-12-24 has 849 folders dated 2024-07-08 to 2026-12-22, with 49 days missing. The past is re-estimated every day, so splitting one day's solution in time still leaks. Every folder dated before 2026-09-02 was uploaded on or after 2026-09-03, so the server cannot show that it existed on its own date. |

**Which episodes are used up.** Hulbert et al. used every northern episode to Spring 2018. Gualandi,
Darcy and Corbi used 2019 to 2026 for slip and tremor, not for seismic energy. The onset dates to
2022-09 were read for this study, so no later test in this repository would be blind. No study was
found that scores a forecast from continuous seismic energy on an episode after 2018; the search was
not exhaustive.

## 3. What one unit is, and how many exist

One unit is **one inter-onset cycle of one patch of the fault**. A forecast issued every day for a
year is still one or two units.

All counts are ALREADY SEEN and are printed in
[`evidence/slow_slip/catalogue.md`](evidence/slow_slip/catalogue.md). "Northern" means a centroid at
or above 47 N, which is this study's cut, not the catalogue authors'. The catalogue is Costantino et
al. (2026) at slip threshold 0.3 unless stated.

| Clock | Intervals before 2018 | Mean | CV | Episodes 2019 to 2022-09 |
|---|---|---|---|---|
| **A.** Large northern episodes, University of Washington list, 1998 to 2010 | 10 | 441 d | 0.14 (0.23 and 401 d if one Mw 6.0 entry is kept) | not covered |
| **N.** Northern episodes (Mw 6.0 or larger, merged at 30 days) with a row within 105 km of B001 | 9 | 409 d | 0.10 | 3 |
| **C.** Every northern row of Mw 6.0 or larger, unmerged | 14 | 265 d | 0.55 (0.37 and 307 d merged at 30 days) | 8 rows, 6 episodes |

A and N describe the regular cycle near the stations and are the main case. C is an upper bound on
irregularity, and so on power.

- **C mixes two places.** The six merged episodes of 2019 to 2022-09 alternate. Three (2019-08,
  2020-10, 2021-10) have a row within 27 to 37 km of B001. Three (2019-11, 2021-01, 2022-03) lie 143
  to 162 km from B001, beneath southern Vancouver Island, and 39 to 57 km from B926. Before 2018 the
  list also holds episodes 233 to 360 km away. One clock reset by all of them looks irregular
  because it is several clocks.
- **The regular list depends on a radius.** At 105 km clock N has CV 0.10. At 80 km it loses
  episodes centred between the two places, and has mean 526 d and CV 0.57. The radius was chosen
  with the list in view. Clock A does not depend on it. A geodesist has to define the patch by
  rupture extent.
- **Episodes, not rows.** One episode is often several rows. Merging rows that start within 15 days
  of the previous one's end turns 83 rows into 39 episodes. Two pairs, in early 2017 and in May and
  June 2018, are 20 and 25 days apart, so a 30-day merge joins them and a 15-day merge does not.
- **The count depends on the detection threshold.** Northern rows of Mw 6.3 or larger since 2018
  number 8, 2 and 1 at thresholds 0.07, 0.3 and 0.5.
- **The stricter catalogue dates onsets late.** Before 2018, threshold-0.3 onsets follow the
  earliest overlapping threshold-0.07 row by a median of 4 days, and by more than 7 days in 4 of 15
  cases. Some of those early starts may be unrelated slip, so this is an upper bound. No two
  independent catalogues were compared at day resolution.
- **Counting the whole margin does not help.** It gives 26 merged episodes before 2018 (mean
  interval 159 d, CV 0.70), but nobody has reported the energy signal away from these nine stations.
  Whether segments slip independently is unsettled: 7 of 19 central onsets fall within 30 days of a
  northern one, where 5.5 are expected by chance.

**By the end of 2026** there may be 10 to 13 northern episodes since 2019, in both patches together.
That carries a past rate forward; it is not a count. A rule on the tremor catalogue could date them,
but such labels share their physical signal with the 8 to 13 Hz energy and their source with the
tremor baseline, so they cannot stand alone.

**Other subduction zones** are not a quick way out. Hikurangi has a list of 92 shallow events and
Nankai has 284 short-term ones, both seen only in summaries. Tremor at Hikurangi is weak, and Nankai
waveforms are understood to need a registered account.

## 4. Power

### 4.1 Method (SYNTHETIC)

Onsets follow a Brownian-passage-time renewal process with the mean and CV of a clock above. Before
a share of onsets an "energy" state switches on, and it stays on into the episode. It is also on
falsely for a share of other days.

| Precursor | Mean lead | Share of onsets preceded | False share of days | Stands for |
|---|---|---|---|---|
| reliable weeks | 30 d | 95 % | 2 % | the strongest form |
| weeks | 30 d | 80 % | 5 % | the paper's "estimates are close to zero for several weeks" |
| two weeks | 14 d | 80 % | 3 % | a shorter, cleaner one |
| build-up | 100 d | 80 % | 10 % | the paper's stacked 100-day rise, one episode missed |

A "tremor" state is on about 5 days before 90 % of onsets. Four models are compared: the clock
(**B1**), clock plus energy (**M1**), clock plus tremor (**B2**), and clock plus tremor plus energy
(**M2**). **The primary contrast is M2 against B2:** what energy adds to both.

A forecast for a day uses the states some days earlier (the lead). The 25 days after an onset are
not scored. Labelled onsets carry a symmetric error with a 5.5-day scale. The score is the log score
of the daily onset probability summed over one cycle, in nats per episode. Power is the share of
samples in which a one-sided *t* test on the per-cycle differences rejects, at a nominal 0.01.

### 4.2 Energy added to clock plus tremor

Seven days ahead. The last column is the number of episodes for 80 % power. Every row, both
contrasts and a second seed are in
[`evidence/slow_slip/simulations.md`](evidence/slow_slip/simulations.md); the second seed moves a
power by at most 0.04.

| Clock | Precursor | Gain (nats) | n = 3 | n = 6 | n = 12 | n = 15 | n = 30 | n for 0.8 |
|---|---|---|---|---|---|---|---|---|
| N (409 d, CV 0.10) | reliable weeks | 0.48 | 0.05 | 0.13 | 0.25 | 0.32 | 0.60 | 46 |
| N | weeks | 0.31 | 0.04 | 0.07 | 0.15 | 0.19 | 0.42 | 70 |
| N | two weeks | 0.40 | 0.03 | 0.04 | 0.11 | 0.15 | 0.41 | 65 |
| N | build-up | 0.02 | 0.01 | 0.02 | 0.03 | 0.03 | 0.06 | over 200 |
| A (441 d, CV 0.14) | reliable weeks | 0.73 | 0.08 | 0.22 | 0.41 | 0.50 | 0.82 | 29 |
| A | weeks | 0.47 | 0.05 | 0.10 | 0.23 | 0.29 | 0.62 | 45 |
| A | two weeks | 0.55 | 0.03 | 0.05 | 0.18 | 0.25 | 0.59 | 45 |
| A | build-up | 0.09 | 0.02 | 0.04 | 0.08 | 0.09 | 0.16 | over 200 |
| C (265 d, CV 0.55), upper bound | reliable weeks | 1.15 | 0.11 | 0.29 | 0.55 | 0.66 | 0.93 | 20 |
| C | weeks | 0.73 | 0.07 | 0.13 | 0.30 | 0.39 | 0.74 | 36 |
| C | two weeks | 0.72 | 0.04 | 0.06 | 0.20 | 0.28 | 0.65 | 42 |
| C | build-up | 0.28 | 0.05 | 0.10 | 0.16 | 0.18 | 0.35 | 90 |

Three episodes exist near the stations, six in both patches, and perhaps 10 to 13 by the end of
2026. **None of those samples reaches 0.8 for any precursor on any clock.** At one episode per 409
to 441 days, 29 to 46 episodes is 35 to 52 years; counting two patches would halve that.

What changes the figures, and by how much:

- **A 14-day lead** gives reliable weeks 0.15 at six episodes on clock N and 0.27 on C, and needs 35
  and 19 episodes. The gain is slightly larger because tremor knows less at that lead.
- **Models learned from 14 cycles**, as they would be, give 0.13 on N and 0.23 on C at six episodes.
- **The clock alone as the reference** is easier to beat (M1 against B1 needs 19 to 41 episodes for
  the two 30-day precursors on N and A), but does not answer the question.
- **The simulation favours the energy model** in that the world never changes and, unless stated,
  the model learns from thousands of cycles. It is hard on it in that the clock knows its true
  parameters.
- **The test does not hold its nominal level.** With the gain removed and the skewed shape kept, a
  nominal 0.01 rejects M2 against B2 in 0.7 to 3.0 % of samples of 3 to 15 episodes at a seven-day
  lead and in up to 4.4 % at 14 days. A nominal 0.05 gives up to 10 % and 13 %. If the difference is
  nearly constant with rare large losses, as in the no-precursor world with exact dates on clock N,
  the same calculation gives up to 63 %. A level above nominal flatters the powers above, so this
  makes the case against the test stronger. Any later test needs a rule a statistician has
  confirmed.

### 4.3 The roadmap's rule

T7 is abandoned "if prospective forecasts do not beat the inter-event-time baseline across three
consecutive slow-slip events". On clock A, energy against the clock alone, on the day of onset, with
exact dates, which is the easiest case:

| Precursor | Significant at a nominal 5 % in three episodes | Better average score in three episodes |
|---|---|---|
| reliable weeks | 0.51 | 0.93 |
| weeks | 0.33 | 0.87 |
| build-up | 0.10 | 0.69 |
| none (clocks N and C, seven-day lead) | 0.03 to 0.08 | 0.38 to 0.52 |

The first reading discards real effects. The second passes models with none. The success criterion,
three to five episodes won on mean absolute error and Brier skill, names no test either. It was not
simulated; these figures use the log score.

### 4.4 Onsets dated late can manufacture a lead

If a catalogue dates an onset after slip has begun, a forecast "seven days ahead" may be issued from
inside the episode. This is the paper's warning about GPS labels. The check has **no precursor**:
the state comes on one day before slip, and labels are late by the lags measured in section 3 with
the 65-day value left out.

| Lead | Clock | M1 against B1: gain, rejected at n = 15 and 30 | M2 against B2: gain, rejected at n = 15 |
|---|---|---|---|
| 7 d | N | 0.49 nats, 14 % and 43 % | 0.09 nats, 2 % |
| 7 d | C | 0.68 nats, 21 % and 57 % | 0.20 nats, 5 % |
| 14 d | N and C | 0.04 to 0.06 nats, 0 % and 1 to 2 % | 0.01 to 0.03 nats, 0 to 1 % |
| 21 d | N and C | 0.05 to 0.08 nats, 0 % and 1 to 2 % | 0.12 to 0.14 nats, 0 % |
| 7 d, exact dates | N and C | within 0.02 of zero | within 0.02 of zero |

At seven days, late labels alone produce a gain over the clock as large as a real 30-day precursor
does on clock N (0.42 nats). A longer lead removes most of it, not all: one label in fourteen is 20
days late. So the onset date itself has to be right, and every lead needs a control that knows only
that an episode is in progress.

### 4.5 A clock scores well on the published measure

The correlation between the true days to the next onset and the clock's expected remaining time,
over spans of 6.5 years (the length of the paper's test half), has median 0.93 at CV 0.14 (5th to
95th percentile 0.83 to 0.98), 0.83 at CV 0.23 (0.62 to 0.94) and 0.67 at CV 0.39 (0.31 to 0.88)
(SYNTHETIC). The paper's model was not told the time since the last episode, so this does not show
that its result is empty. It shows that the correlation cannot be read as skill until the same
number is printed for a clock.

### 4.6 What a null would mean

Failure to detect is not evidence of absence at these sample sizes. With six episodes and a real
reliable-weeks precursor, M1 beats B1 in 25 to 48 % of runs and M2 beats B2 in 13 to 29 %, so
"energy beats the clock but adds nothing to tremor" is a common outcome when the claim is true. A
stated effect may be called excluded only if the upper 95 % limit lies below the gain **in this
contrast, for this clock**. That excludes a true effect in 1 to 6 % of samples at seven days, and in
up to 10 % at 14 days with three episodes. A gain measured in another contrast is the wrong
yardstick: on the day of onset, energy is worth 0.92 nats over the clock on A and 0.30 over clock
plus tremor.

## 5. The audit (Stage 0)

**Question.** On the cycles the paper used, does the published evidence survive what it never faced:
a clock, a tremor-only model, a seasonal term, and onset dates that are not late?

This is a proposal. It is not started and not registered.

### 5.1 Two dates, two rules

The published split is half and half in time. Here it is **train before 2012-01-01, score 2012 to
2017**.

1. **2012-01-01 is the cut.** Everything that is fitted or chosen uses data before it: the clock's
   parameters, the day-of-year climatology, scaling constants, outlier filters, hyperparameters, the
   models and the constants of the label rules. Hyperparameters are tuned time-forward inside the
   training half. After the cut only the time since the last confirmed onset moves. A test asserts
   this against real timestamps before anything is scored.
2. **2018-01-01 is a separate limit.** No spectrum or waveform dated on or after it is requested.
   The tremor bundle and the slip catalogues run later than that, so they are cut at the limit when
   loaded, before anything else reads them.
3. **No lead is chosen.** Leads of 7, 14 and 21 days are all reported, each with its controls. A
   lead at which a control gains is void. This rule is fixed here, before any score exists.
4. **Known breaches, to be disclosed with the result.** The label constants in this study (30-day
   merge, Mw 6.0, threshold 0.3) were set with the whole list in view. Stage 0 re-derives them
   before the cut or reports every label set. The factor of 1.55 for the tremor catalogue's change
   of detector on 2017-01-01 is the preprint's, estimated from later data; results are printed with
   and without it.
5. Features are causal. Each value uses days up to its index day. An onset resets the clock only
   once the label rule could have confirmed it.
6. Input files are pinned by sha256. No onset is moved, merged or dropped by hand.

### 5.2 Steps

1. Build daily features for B001 from 2005-07 to 2017-12 from EarthScope's hourly power spectra,
   then for B005 and B926. For each of the six spectral bins between 8.3 and 12.8 Hz take the 25-75
   and 40-60 inter-quantile ranges of the day's 47 values, then a 90-day trailing mean. Build one
   band outside the tremor band the same way, as a control.
2. On 28 days of waveforms before 2012, check that these track the paper's features, which come from
   clipped waveforms. If they do not, only the 32 GB waveform route is faithful, and that needs the
   owner's approval.
3. Build three label sets to 2017: the slip catalogue (expected late), a rule on the PNSN tremor
   catalogue (not independent of the tremor baseline), and the PNSN tremor logs the paper used.
   Measure how late each one is. **The onset is the earliest evidence of the connected episode
   anywhere on the margin**, not of the local patch. This can only shorten an apparent precursor.
4. Fit the models of section 5.3 before the cut and score them after it. Print the paper's
   correlation for the energy model, the clock and the tremor-only model.
5. Run the controls. None may gain.
6. Report every per-cycle difference, their mean, and the mean with each cycle left out in turn. No
   confidence interval or significance claim is made from five cycles; ADR-0082 (proposed) would
   suspend one in any case. The Brier skill score against the clock at 7, 14, 21 and 28 days is
   secondary, for comparison with the preprint.

**Missing data.** A day needs 36 of 47 spectra and a trailing mean needs 60 valid days (proposals,
for a seismologist to set). Nothing is interpolated. When a model lacks its features it issues its
reference's probability, so that day scores zero difference. Days lost are reported per cycle, and
no cycle is dropped afterwards. B001 has a 130-day gap in 2005 to 2006.

### 5.3 Models

A day is scored if no episode is in progress in the segment or its neighbours and none ended in the
previous ten days. Every model knows the same past onsets with the same delay and carries the same
annual harmonic, so no contrast can be won by knowing the month. Season is not excluded as a driver:
merged at 30 days, none of the 21 northern episodes of 2007 to 2022-09 starts in June or July;
merged at 15 days, one does (2018-06-21).

| Model | Inputs |
|---|---|
| B1 | renewal clock (Brownian passage time by maximum likelihood; Weibull and lognormal as declared sensitivity; diagnostics published) plus an annual harmonic |
| B2 | B1 plus trailing 7, 30 and 90 day counts from the PNSN tremor catalogue |
| M1 | B1 plus seismic energy, as an anomaly from each station's day-of-year mean before the cut |
| M2 | B2 plus the same energy. **Primary contrast: M2 against B2** |
| controls | B2 plus an "episode in progress" state; M2 with the day-of-year mean in place of the energy; M2 with the out-of-band energy |

The tremor catalogue begins in 2009, so B2 learns from about two cycles before the cut. A slip-only
baseline would need a geodesist, and must use raw daily positions rather than the daily inversion,
whose past is re-estimated every day.

### 5.4 When it stops, and what that means

"At every lead" means every lead that is not void.

| Outcome | Meaning |
|---|---|
| **G0-a.** The stacked feature does not rise in the 100 days before onsets, against shuffled onset dates, in each half taken separately | The build-up did not reproduce in independent code |
| **G0-b.** The clock's correlation is at least the energy model's, or M1 does not score above B1 at any lead | The published evidence is within a clock's reach |
| **G0-c.** A control gains at all three leads | The apparent lead comes from label dates or season |
| **G0-d.** M2 does not score above B2 at any lead | On these cycles energy adds nothing visible to catalogued tremor. Not evidence of absence |
| None of these | An exploratory positive on cycles the authors already used |

Every outcome is published, and every outcome ends the work. None supports a forecast claim, a
prospective claim or any statement about earthquakes. None opens a test on later cycles by itself.

These rules use the sign of a mean over about five cycles, and they filter weakly. SYNTHETIC, seven
days ahead, clocks N and A, share of runs in which a real precursor would show no gain:

| Precursor | M1 against B1 | M2 against B2 |
|---|---|---|
| reliable weeks | 4 to 8 % | 8 to 13 % |
| weeks | 9 to 12 % | 13 to 18 % |
| two weeks | 8 to 10 % | 14 to 18 % |
| build-up | 26 to 33 % | 28 to 38 % |

A model with no skill shows a gain in 36 to 49 % of runs. The last row matters most: even if the
paper's own 100-day build-up is real, one run in three or four shows no gain over the clock at a
seven-day lead. Any stop under G0-b or G0-d is reported with this table.

## 6. When a forecast test could be reconsidered

A test with a hard cut at 2018-01-01, scoring later episodes once, stays closed. Those are the only
episodes on which no seismic-energy forecast is known to have been scored, and a test with power
below one half would use them up and decide nothing. It may be reconsidered only when all four hold:

- **R1.** The audit ended without G0-a to G0-d.
- **R2.** A geodesist has reviewed a written onset rule, frozen on data before 2018. It defines the
  patch by rupture extent with one clock per patch, dates each onset by the earliest evidence of the
  connected episode, and lists the later units without reference to seismic energy. A slip catalogue
  must confirm each one; tremor may move its start earlier but cannot create it.
- **R3.** Power for M2 against B2 is at least 0.8 at a nominal 0.01, with the measured one-sided
  label error and that patch's own clock, at a deliberately low estimate of the gain rather than the
  audit's point estimate. A statistician sets that estimate.
- **R4.** A statistician has confirmed the decision rule, including its real false-positive rate,
  and the literature has been searched again for work on the same episodes.

On present counts R3 fails for every precursor named here, by a wide margin. Such a test would then
need its own registration under ADR-0056, committed before any later spectrum is requested.

A prospective log is not proposed either. It would take decades to reach a verdict, and one already
runs for slip and tremor.

## 7. Data and cost of the audit

| Item | Size | Terms |
|---|---|---|
| Hourly power spectra (EarthScope MUSTANG `noise-psd`, channel EHZ), three stations to 2017 | 1.9 GB (estimate, from 149 KB measured for one station-day); B001 alone 0.7 GB | network PB licence not checked |
| Waveform check, 28 days | 0.2 GB (estimate) | as above |
| PNSN tremor, CRESCENT bundle (2010 to 2025, cut at 2018 when loaded) | 297 MB | CC BY 4.0 |
| Slip catalogues (Costantino et al.) | under 50 KB | GPL-3.0 repository, no separate data licence seen. A committed fixture needs a decision under ADR-0062 |
| **Total** | **about 2.4 GB** | under the 5 GB rule |

Spectra are parsed day by day and only features are kept. Compute is minutes. The work is two to
three weeks, or four with review (estimate). For scale, waveforms for one station to 2017 are about
32 GB, and for nine stations to 2026 about 460 GB; both would need approval and neither is proposed.

## 8. Open, and who could settle it

- **Seismologist.** Whether quantiles of hourly spectra can stand in for quantiles of clipped
  waveforms; the out-of-band control; coverage limits; instrument changes at the stations.
- **Geodesist.** What a patch is, whether the two are one renewal process or two, how to date a
  connected episode, and how far away an episode in progress must be for a day to count.
- **Statistician.** The decision rule for a handful of skewed per-cycle differences.
- **Owner.** Whether to ask Papin and Thomas which episodes they used, and Gualandi about terms for
  the slip stream and about scoring an energy model inside his experiment. Nobody was contacted.

Not resolved here:

- The paper's supplement and figures were not read, so its correlation value, its seasonal test and
  its tremor-only test are unverified.
- The simulation assumes one stationary clock. The two patches seem to have ruptured apart since
  2019, which a clock fitted earlier would describe badly. That would weaken the baseline and
  flatter every candidate.
- Power for a real precursor was computed with symmetric label error, not with one-sided lags.
- Whether EarthScope recomputes past spectra when station metadata change was not measured.
- Terms for the PNSN tremor catalogue, network PB and the slip stream were not found.

## 9. Sources, and how the numbers were made

Read in full text: Hulbert et al. (2020, Nature Communications 11:4139); Gualandi et al. (2020,
Science Advances 6:eaaz5548); the preprint and supplement of Gualandi, Darcy and Corbi (2026, doi
10.21203/rs.3.rs-9510758/v1, CC BY 4.0, unreviewed). Read as published: the abstracts of Papin and
Thomas (SSA
[2023](https://seismosoc.secure-platform.com/a/solicitations/28/sessiongallery/679/application/9966)
and
[2026](https://seismosoc.secure-platform.com/a/solicitations/44/sessiongallery/1607/application/13853);
the second is a joint tremor and GNSS inversion, not a forecast); the [Costantino et al. catalogue
files](https://github.com/gcostantino/sse-cascadia); the [University of Washington
list](https://faculty.washington.edu/dasc/site/research:catalog); the [PNSN tremor-log
index](https://pnsn.org/tremor/tremor-log); FDSN metadata for network PB; one day of hourly spectra
(B001, 2012-03-01), for size and frequency bins only. Listings only, no file opened: the [slip
stream](https://near-real-time-sse.esc.cam.ac.uk/cascadia/solutions/).

Seen in summaries only, and not relied on: Perez-Silva et al. (2025) and the Hikurangi list; Okada
et al. (2022) and Ide and Nomura (2022) for Nankai; Itoh, Socquet and Radiguet (2025), reported as
finding tremor rising about a day before slow slip accelerates.

Every count in section 3 and every simulated figure in sections 1, 4 and 5 is printed by one script,
[`evidence/slow_slip/slow_slip.py`](evidence/slow_slip/README.md), whose outputs are committed
beside it. They are design calculations, not a scorer. Quote them with their label and assumptions.
