*Reader B's recipe, 2027-01-01, as returned and unedited. Written by an AI agent from the paper's main text, earlier papers and public code, without sight of the other reader and without the supplement. It holds no index value for a named earthquake. Our comparison of the two is in [comparison.md](comparison.md).*

# Recipe for the index Q (Lippiello, Petrillo, Godano & Dal Zilio 2025, GRL 52, e2025GL115466) - reader B

## Bottom line

- **The main text does not contain enough to reproduce the authors' number.** It gives the formula up to an unstated constant, the peak rule, the 45 min window and the threshold. It does not give the filter, the station rule, how the plateau level is measured, or how the background level is measured. Several of these are deferred to the supplement, which I did not open.
- The formula as I reconstruct it, with beta = 1 and every level measured above background:
  **Q = n_obs x 10^(-2 (mu_L - mu_B))**, flagged when **Q >= 0.18**. The first earthquake's own peak mu_M cancels, except that it sets the height a peak must reach to be counted.
- The largest lever is **mu_L**, the plateau level. An error of 0.1 in mu_L - mu_B changes Q by a factor 1.6; 0.3 by 4; 0.5 by 10. The main text never says whether mu_L is a mean, a median or a minimum. The arrows in Figure 2 point to the low troughs.
- The paper's false-alarm count disagrees with itself (4 of 57, against "seven of 64"), and the ROC figure matches neither the text nor its companion panel (part 10).

Labels: **PRINTED** = main text, caption or something visible in a figure. **SUPPLEMENT ONLY** = the main text points there. **ELSEWHERE** = earlier paper or code. **NOWHERE** = not found; my **GUESS** follows. "I infer" marks my own reasoning.

Notation: mu(t) = log10 envelope of ground velocity. mu_M = its maximum, at time t_M. mu_B = level before the earthquake. mu_L = plateau level afterwards. mu_i = height of a later peak. m = mu_M - mu_B. L = mu_L - mu_B.

Short names: **NC19** = Lippiello et al. 2019, Nature Communications. **GEO19** = Lippiello et al. 2019, Geosciences review, which restates the 2016 GRL method. **PENG07** = Peng et al. 2007. **CODE** = Zenodo 15460925, v1.0.1.

---

## 1. Signal

- **PRINTED.** Ground velocity (Sec. 2). Event data from the USGS search page; stations and waveforms from IRIS; for Japan, Hi-net continuous waveforms (Data Availability). No component, unit, sampling rate, channel type or response handling is stated.
- **SUPPLEMENT ONLY.** Network and station used per earthquake (Text S5). The envelope definition also points to the supplement.
- **ELSEWHERE.**
  - CODE: one vertical channel per run. The active example is BHZ; commented alternatives include HHZ, EHZ and HNZ (HN is an accelerometer channel, and nothing integrates it to velocity). Sources offered: INGV, IRIS, KOERI, GEOFON, SCEDC, NCEDC, Raspberry Shake, NOA. No response removal, demeaning, detrending or taper, so the amplitude is in raw counts. The 2025 paper says this code computed the envelope.
  - CODE hazard: `timefreq.f` assigns a fixed 0.01 s time step whatever the file's rate. I infer that on a channel not sampled at 100 Hz the real pass-band shifts in proportion to the rate (at 40 Hz, a nominal 2-10 Hz becomes about 0.8-4 Hz).
  - CODE hazard: if a file has gaps, the pieces are joined end to end and the gap time is lost.
  - NC19: vertical component; says the other two give very similar results. GEO19 (the 2016 method): all three components superimposed. PENG07: three components stacked. The 2025 paper does not say which it follows.
- **NOWHERE.** Which channel type was really used; any response correction; any resampling.
- **GUESS.** Vertical, velocity-type channel, 100 Hz, raw counts.
- **Effect of a wrong guess.** Gain: none if all levels are relative to mu_B (a constant shift cancels). Component: I expect small. Accelerometer in place of velocity: moderate, since it reweights the band and usually raises mu_B. A wrong sampling rate could move Q by several times.

## 2. Filter

- **PRINTED.** No band, type or order. The Discussion lists sensitivity to the frequency band as not yet systematically explored, while also saying results are consistent across "stations and parameter choices".
- **SUPPLEMENT ONLY.** Probably there (the envelope definition cites it), but the main text does not promise a band explicitly.
- **ELSEWHERE.**
  - CODE: band-pass **2 to 9.99 Hz**, Butterworth, Octave `butter(2, [f1 f2]/fn)` applied with `filtfilt`. That is zero-phase, second order per band edge per pass, two passes. The README tells the user to edit the band by hand, so these are shipped defaults, not proof of what was used.
  - NC19: [2, 10] Hz, type not given. GEO19: two-pass Butterworth, [1, 10] Hz. PENG07: two-pass Butterworth high-pass at 30 Hz.
- **NOWHERE.** Confirmation that one band was used for all 68 earthquakes.
- **GUESS.** 2-9.99 Hz as in CODE.
- **Effect of a wrong guess.** 1 Hz against 2 Hz for the lower corner: moderate. It changes microseism noise (mu_B) and how fast peaks fall back (mu_L), both of which enter as 10^(2 x level). A 30 Hz high-pass would be a different index.

## 3. Envelope

- **PRINTED.** mu(t) is the logarithm of the envelope of ground velocity (Sec. 2, citing Kanasewich 1981). Plotted as mu(t) - mu_B (Figure 2).
- **SUPPLEMENT ONLY.** The full definition.
- **ELSEWHERE.**
  - CODE: `y = log10(abs(hilbert(filtered)))`, the log10 modulus of the analytic signal. **No smoothing** (a `smooth` line is commented out) and no decimation.
  - NC19 Eq. 2: log10 of the Hilbert transform of the filtered velocity. It then averages in windows of growing length, dt_k = 0.1 s x (1 + 0.005)^k, and fits that average.
  - PENG07: median smoothing, half-width 0.1 s, on the log of the three-component stack.
- **NOWHERE.** Whether mu_M, mu_L and mu_B were read from the raw or a smoothed curve. Figure 2 traces look only lightly smoothed or unsmoothed.
- **GUESS.** log10 |analytic signal|, no smoothing.
- **Effect of a wrong guess.** Large if mu_L is a minimum: an unsmoothed log envelope has deep downward spikes, so smoothing can raise a minimum by tenths of a unit or more, and Q falls by a factor of several. Small if mu_L and mu_B are both medians.

## 4. Windows

- **PRINTED.** n_obs is counted on mu(t) in the first 45 min after the earthquake (Sec. 2.1). Figure 2 measures time from **t_M**, the envelope maximum, not origin time. Its panels run from about 300 s before to about 2400 s (40 min) after t_M, so they do not show the full window. mu_B is the level before the earthquake, with no window. mu_L, mu_B and mu_M are said to be measurable within the first hour (Sec. 2.1), and elsewhere mu_B, mu_L and n_obs "within minutes" of the main peak (Discussion).
- **SUPPLEMENT ONLY.** Text S2 is cited for how Q and its inputs are formed.
- **ELSEWHERE.**
  - NC19: sets time zero where velocity first reaches a fraction q of its maximum (q anywhere in 0.25-0.75) and says the choice does not matter.
  - NC19: the first earthquake's own decay dominates for t < 10 tau_M, with tau_M about 11-58 s over its stations and events.
  - PENG07: uses the average from 180 to 150 s before the mainshock as a zero level, for stacking only. Neither is claimed by the 2025 paper.
  - CODE: start and end times typed by hand; the active example is three hours.
- **NOWHERE.** The mu_B window; the mu_L window; any excluded opening part; whether the clock starts at origin time, P arrival or t_M.
- **GUESS.** Clock from t_M to t_M + 2700 s. mu_B from about 300 s to 30 s before the P arrival. mu_L anywhere after the first decay (say > 10 tau_M) to 2700 s.
- **Effect of a wrong guess.** Clock origin: small (seconds to a minute). mu_B window: moderate to large if another earthquake sits in it. mu_L window: large.

## 5. Formula for Q and its constants

**PRINTED**
- Sec. 2: n_aft is proportional to 10^(-delta_mu), with **delta_mu = (mu_M - mu_B) - 2 (mu_L - mu_B)**. This is the expected number of aftershocks with mu_i > mu_M - 2. Attributed to numerical simulations in the 2016 GRL paper.
- Sec. 2: the plateau is about the smaller of two successive aftershock peaks, mu_L ~ min(mu_1, mu_2) > mu_B.
- Sec. 2.1: **Q = (n_obs / n_aft) x 10^(-beta mu_M)**, with beta = 1 for the headline results.
- Sec. 3: Q is described as formulated "in terms of mu_B, mu_L, and n_obs". mu_M is not in that list.

**SUPPLEMENT ONLY.** Text S2 (derivation or definition of Q); Text S5 and S8 (values, and the version with measured beta).

**Written out**
- Taking the proportionality constant as 1: Q = n_obs x 10^((mu_M - mu_B) - 2 (mu_L - mu_B)) x 10^(-beta mu_M).
- Reading A (all levels relative to mu_B): **Q = n_obs x 10^((1 - beta) m - 2L)**; for beta = 1, **Q = n_obs x 10^(-2L)**.
- Reading B (the last mu_M absolute): for beta = 1, Q = n_obs x 10^(-2L) x 10^(-mu_B). Q then depends on instrument gain and units.

**Why I prefer reading A (inference):**
1. Figure 2 plots everything relative to mu_B.
2. The Discussion lists only mu_B, mu_L and n_obs, and calls Q "universally defined". This fits the cancellation, though mu_B appears in both readings.
3. Figure 3a's non-zero values span roughly 1e-4 to 10, which is what n_obs of order 1-10 and L of 0-2 give. Reading B in m/s would multiply by many powers of ten.

None of this excludes reading B in raw counts.

**What the threshold then means (my algebra).** Q >= 0.18 requires L <= 0.37 for one counted peak, 0.72 for five, 0.87 for ten. With no counted peak Q = 0 and the earthquake can never be flagged. Figure 3a shows many points on a line labelled 0, consistent with that.

**Constants and dependences**

| Item | Status |
|---|---|
| Factor 2 on (mu_L - mu_B) | PRINTED |
| Counting offset 2 (mu_i > mu_M - 2) | PRINTED |
| beta = 1 (headline) | PRINTED |
| Prefactor of n_aft | NOWHERE in what I read; only "proportional to". GUESS: 1. Any other value rescales Q and is absorbed only if the same constant was used when 0.18 was set |
| Catalogue magnitude of the first earthquake | Not in the formula |
| Epicentral distance | Not in the formula; enters only through the recorded levels |
| First earthquake's own decay | Not modelled or subtracted as far as the main text says |

**ELSEWHERE.** NC19 does model the decay: mu(t) = mu_M + F((t - t_0)/tau_M), F(x) = log10(x) - 3.5 log10(x + 0.43). The 2025 paper cites NC19 for a detailed aftershock estimate but does not say Q uses this. Neither NC19 nor GEO19 contains the relation delta_mu = m - 2L. I could not open the 2016 paper to check it.

**How mu_L is measured: NOWHERE**, and this is the key gap. Evidence:
- The words describe a plateau the signal fluctuates around, and also a level the signal is prevented from dropping below. These are different statistics.
- In Figure 2 the mu_L arrows point to **low troughs**, between about 1300 and 2400 s, at or near the lowest point of each trace.
- GEO19 defines a separate lower bound, mu_min(t), below which the envelope never goes. That is conceptually close.
- **GUESS.** mu_L = lowest level reached by mu(t) in the window after the first decay, read by eye. Alternative: median of mu(t) over the later part.
- Minimum against median could differ by about 0.5-1 unit in the plotted traces, so **Q could change by a factor of 10 to 100**.

**How mu_B is measured: NOWHERE.** In Figure 2 the zero line lies within or toward the low side of the pre-event noise band, so it may not be the mean. GUESS: mean or median of mu(t) before the event. If mu_L is a minimum and mu_B a mean, L can be negative and Q can exceed n_obs. An error of 0.2 in mu_B changes Q by 2.5x.

**With measured beta.** m does not cancel: Q gains 10^((1 - beta) m). With m about 5-6, moving beta from 1.0 to 0.7 multiplies Q by about 30-60. The main text gives no new threshold for that version, so it cannot be reproduced from the main text. beta is a maximum-likelihood fit (Aki 1965) on peak heights and needs a longer window than 45 min; neither the window nor the lower cut-off is stated (Figure 2 plots from mu_M - 2).

## 6. Stations

- **PRINTED.** The text refers to the "seismic network and station chosen" in the singular, so I infer **one station per earthquake**. The foreshock/mainshock contrast is said to hold across stations at different azimuths and distances. Station geometry and distance effects are listed as unexplored.
- **SUPPLEMENT ONLY.** The station per earthquake (Text S5); the multi-station comparison (Text S6).
- **ELSEWHERE.** NC19: closest station, to limit background contamination; its stations are 28-91 km from the M >= 6 epicentres, and a few at 101-603 km are shown for comparison. PENG07: the best nearby station, checked against others. CODE: one station per run. The 2025 paper does not say "closest".
- **NOWHERE.** Distance limits; selection rule; how several stations would be combined.
- **GUESS.** Closest unclipped station with a clean pre-event window, within about 100 km; no combining.
- **Effect of a wrong guess.** Large. A distant station lowers mu_M and the peaks while mu_B stays put, so small aftershocks sink into the noise and **L goes toward 0, pushing Q up** for any earthquake that still has countable peaks. A noisy station does the same.

## 7. Quality rules

- **PRINTED.** Only that "additional quality criteria" were applied. Nothing on clipping, gaps, noise, or overlapping earthquakes.
- **SUPPLEMENT ONLY.** Text S3 (quality criteria), Text S5 (selection and classification procedure).
- **ELSEWHERE.** PENG07: a peak must exceed the level just before it by 0.3 log units; its S-P time must match the mainshock's; large events must also appear at other stations. CODE: no checks at all; gaps are silently closed.
- **NOWHERE (as far as readable).** A minimum m; clipping test; treatment of an unrelated or teleseismic arrival.
- **GUESS.** Reject clipped or gapped records; require m > 2 so that the counting threshold lies above background.
- **Effect of a wrong guess.** Clipping lowers mu_M and the counting threshold, raising n_obs. Exclusions also decide which earthquakes form the 68, so reported performance depends on them directly.

## 8. Peak counting

- **PRINTED.** n_obs = number of local maxima with **mu_i > mu_M - 2** in the first 45 min, "following the method" of PENG07, and by **manual count**, justified because such peaks are usually few and well separated (Sec. 2.1). It enters Q linearly. No minimum separation or prominence is stated.
- **SUPPLEMENT ONLY.** Possibly Text S2; not stated.
- **ELSEWHERE.** PENG07: look for the paired P and S peaks; **one event per pair**, taking the larger; keep if at least 0.3 above the level just before it; check S-P time; check other stations. Its filter, components and smoothing differ from CODE. NC19 applies the same procedure but with mu_M - 3 and not within the first hour; GEO19 reports both -2 and -3 for the 2016 work. CODE has no peak counting.
- **NOWHERE.** Whether the 0.3 and S-P rules were applied; whether the first earthquake's own maximum is excluded; whether a peak above mu_M counts; treatment of P and S maxima and of fluctuations in the first earthquake's own coda.
- **GUESS.** One count per P-S pair, 0.3 above the preceding level, own maximum excluded, peaks above mu_M included, counting from where the smoothed coda allows a distinct rise. From NC19's F with tau_M = 25 s, a lone earthquake takes about 140 s to fall 2 units, so earlier peaks are hard to see.
- **Effect of a wrong guess.** Linear: one extra peak on one doubles Q. Counting P and S separately doubles Q. Counting the first earthquake's own maximum would make Q non-zero for every earthquake and contradict the zeros in Figure 3a, so it was evidently not counted. Two people counting by eye could plausibly differ by a factor of up to 2.

## 9. Threshold

- **PRINTED.** **Q_th = 0.18**; anomalous if Q >= 0.18, regular if below (Sec. 2.1, Figure 3). Set for beta = 1. The text just says "setting" it. Varying the threshold gives the ROC curve.
- **SUPPLEMENT ONLY.** No pointer to a derivation.
- **ELSEWHERE.** None.
- **NOWHERE.** How 0.18 was chosen.
- **GUESS (strong inference).** Chosen after seeing the values, on the same 68 earthquakes: no training set is mentioned, and in Figure 3a the line sits immediately above the highest unflagged non-foreshock point and at or immediately below the lowest flagged foreshock point.
- **Effect.** None on Q; large on any claim of skill. Points lie so close to the line on both sides that a change of a few percent in Q reclassifies cases.

## 10. Which earthquakes

- **PRINTED.**
  - Mw 6+. USGS catalogue 2011-2024 is the backdrop of Figure 1. No depth limit is given; source depth is listed as an unexplored influence.
  - Selection sentence (Sec. 2.1), paraphrased: all Mw 6+ worldwide since 2011, including additional foreshock-mainshock pairs from Western South America, and all Mw 6+ since **2015** in three regions (Western North America, Central Europe, East Asia/Japan).
  - Figure 1 caption: a **subset** was selected for waveforms, plus extra pairs since 2011, including some outside the study regions.
  - Foreshock: followed within **10 days** and **50 km** (epicentral) by a larger event.
  - Totals: 68 = 11 foreshocks + 57 others; 10 of 11 and 4 of 57 flagged.
- **SUPPLEMENT ONLY.** Full list, selection and classification (Text S5); quality criteria (Text S3).
- **ELSEWHERE.** EGU 2025 abstract 14111 (same team): **75** Mw 6+ since **2010**, 10 of 11 foreshocks flagged, **7 of 64** others misclassified.
- **Inconsistencies.**
  1. **False alarms.** Abstract: 4 of 57. Body: 53 of 57 correct, i.e. 4, and in the next sentence "seven of 64 normal events are false alarms". 11 + 64 = 75, so I infer the 64 is left over from the conference version.
  2. **Figure 3b does not match Figure 3a.** The false-alarm steps in the ROC curve are about 0.0152 wide, i.e. about **66** non-foreshocks by my measurement, not 57. The curve reaches 10 of 11 only at a false-alarm rate of about **0.12** (the eighth step), not 4/57 = 0.07. It also ranks three non-foreshocks above every foreshock; Figure 3a shows only one. I infer 3b was drawn from another version of the data.
  3. **"Larger" or "equal or greater".** Selection says equal or greater; classification and captions say larger.
  4. **"Worldwide" or "selected regions".** The selection sentence says worldwide since 2011; abstract and introduction say selected regions; Figure 1 shows a subset. If pairs were added because they were pairs, the 11:57 ratio is not a natural rate.
  5. The introduction describes the 68 as occurring shortly before a larger event, which cannot hold for the 57.
  6. An example earthquake is dated 2017 in the text and 2018 in the Figure 2 caption.
- **Several cases from one sequence.** Yes: at least one sequence supplies two M6+ foreshocks (shown in Figure 2).
- **Minimum size of "larger".** None stated; any excess appears to count.
- **Larger event inside the 45 min: NOWHERE.** As written, its peak would count in n_obs and its coda would raise mu_L. GUESS: cut the window at the larger event or drop the case. Keeping it leaks the answer into the index.
- **Effect of a wrong guess.** None on Q for one earthquake, except the 45 min case; decisive for the hit and false-alarm counts.

## 11. What Q measures; could a catalogue give it?

- **PRINTED.** Authors' interpretation (Sec. 3, Figure 4): a locked fault with several weak patches near failure gives separate bursts and quiet gaps; a completed mainshock gives a continuous high plateau. Q compares the number of **large** later peaks with the number expected from the **plateau**. They relate it to a low b-value.
- **My reading.** Q is high when there is at least one aftershock within 2 log units of the first earthquake **and** few small ones, so the signal returns nearly to background. It is a contrast between large and small early aftershocks, close to a b-value measure on 45 min of data.
- **From a catalogue alone? Not exactly.** mu_B is a property of station noise and is in no catalogue. mu_L is set by the overlap of many small events that catalogues miss in the first hour. The 2025 paper says nothing about computing Q from a catalogue.

**ELSEWHERE: turning (time, magnitude, distance) into a synthetic envelope**
- GEO19 Eqs. 14-15 (2016 method): mu_th(t) = log10 of max over t_i < t of [10^(mu_i) g(t - t_i)], with g(t) = t (t/tau + 1)^(-1 - q), **q = 2.5**, tau fitted on the first ~60 s (8 and 11 s in its examples); then shifted so that the mainshock peak matches.
- NC19 Eq. 4: **mu_th(t) = max over t_i < t of [mu_i + F((t - t_i)/tau_M)] + mu_B**, F(x) = log10(x) - 3.5 log10(x + 0.43), tau_M fitted on the first 100 s and the same for all events; 0.05 s time step. The printed equation adds mu_B to the maximum; its Methods section leaves it out. Physically mu_B should be a floor. That is my reading, not theirs.
- Magnitude to peak: GEO19 (after PENG07) gives m ~ mu_max + const, the constant depending on distance. **No attenuation formula is given in anything I opened**; the authors avoid needing one. PENG07 found a slope of 1.6, not 1, for larger events at 30 Hz, where high-frequency amplitude saturates.

**Closest stand-in (my construction, not the authors')**
1. Peak heights relative to the first earthquake (M_1, station distance r_1): mu_i - mu_M = s (M_i - M_1) - a log10(r_i / r_1). Default s = 1, a = 0 (all events at about the same distance). s and a are free choices.
2. n_cat = number of events in (0, 2700 s] with mu_i - mu_M > -2. With the defaults: **M_i > M_1 - 2**.
3. Synthetic envelope: mu_syn(t) - mu_M = max[ max_i( mu_i - mu_M + F((t - t_i)/tau_M) ), -m ], with assumed tau_M (about 25 s) and assumed m (about 5-6). The -m floor stands in for background.
4. L_syn = min (or median) of mu_syn after the first decay, minus (mu_M - m). **Q_cat = n_cat x 10^(-2 L_syn)**.

**What it loses**
- The plateau. Uncatalogued small events are what hold mu_L up. Leaving them out drops L_syn and **inflates Q_cat**, most strongly for productive sequences, which are the ones Q should mark as normal.
- Peaks. GEO19 quotes an early completeness of about M_1 - log10(t / 1e-4 day). By that rule events of M_1 - 2 are incomplete until about **14 minutes**, and at 45 minutes the limit is about M_1 - 2.5. So n_cat is an undercount in the first third of the window, and nothing much below M_1 - 2.5 is reliably listed at any time in it.
- The threshold 0.18 does not transfer.
- In practice most of what the stand-in can know is n_cat. I would report it as its own quantity, not as Q.

## 12. Performance and independence

- **PRINTED.**
  - beta = 1: 10 of 11 foreshocks flagged; 4 of 57 others (or 7 of 64, see part 10). My arithmetic: of all flagged, 10 of 14 (71%) or 10 of 17 (59%) were foreshocks.
  - ROC: random classification rejected at more than 99% confidence. The curve lies above the 99% line except at the lowest false-alarm rates, where it lies below. How that line was computed is not stated.
  - Measured beta: all 11 flagged with three false alarms (details in Text S8).
- **SUPPLEMENT ONLY.** Text S5, S8 (results), S6 (stations), S4 (peak distributions).
- **NOWHERE in the main text.**
  - Independence of cases, or correction for several cases from one sequence.
  - Any out-of-sample or prospective test, held-out set or cross-validation. I infer the result is an in-sample fit.
  - Comparison with a plain aftershock count, with "at least one large peak", or with ETAS. The cascade model is argued against in words from one example. A b-value method is criticised but not scored on the same earthquakes.
  - Blinding. The count is manual and the outcome of every past earthquake was known.
- **ELSEWHERE.** I found no published comment, reply or independent replication, but only from two web searches and a citing-works list, not an exhaustive check.
- **A necessary comparator (my point).** Q >= 0.18 needs n_obs >= 1. How much of the result comes from "there was a large aftershock within 45 min" alone is not shown.

## 13. Ranked guesses and ambiguities

| # | Gap | Effect on Q or on the claim |
|---|---|---|
| 1 | How **mu_L** is measured: minimum, mean, median; by eye; which window | Factor 10-100 |
| 2 | How **mu_B** is measured (window, statistic) and whether it matches mu_L's statistic | Factor 2-10 |
| 3 | Station choice: distance, noise level | Factor of several to 10+, biased upward for distant or noisy stations |
| 4 | Whether mu_M in 10^(-beta mu_M) is relative to mu_B; the prefactor of n_aft | If wrong, Q is off by a fixed or station-dependent power of ten |
| 5 | Filter band used for the published values | Factor of a few |
| 6 | Smoothing before reading levels | Large if mu_L is a minimum, otherwise small |
| 7 | Peak rules: P and S as one, 0.3 rise, separation, early coda, peaks above mu_M | Factor 1-2, sometimes zero against non-zero |
| 8 | A larger earthquake inside the 45 min | Q undefined; outcome leak |
| 9 | Sampling rate not equal to 100 Hz in CODE | Shifts the band; factor of a few |
| 10 | Clock start (origin, P, t_M) and 45 against 40 min | Small |
| 11 | Quality rules and which earthquakes form the 68 | No effect on one Q; decides the hit and false-alarm rates |
| 12 | 4/57 against 7/64 against about 66 in the ROC figure | Reported false-alarm rate 0.07, 0.11 or 0.12 |
| 13 | Threshold 0.18 apparently chosen on the test data | No effect on Q; the skill is not out of sample |
| 14 | "Larger" against "equal or greater" | Could move borderline cases |

**Minimal working recipe (every starred step is a guess)**
1. Take one vertical velocity channel at 100 Hz* from the closest good station*, from 10 min before to 60 min after*.
2. Band-pass 2-9.99 Hz, `butter(2)`, `filtfilt`*.
3. mu(t) = log10 |analytic signal|, no smoothing*.
4. mu_B = median of mu(t) before the P arrival*. mu_M = maximum; t_M = its time.
5. mu_L = lowest sustained trough between about 10 tau_M and 2700 s after t_M*.
6. n_obs = number of distinct later events with peak mu_i > mu_M - 2 in (t_M, t_M + 2700 s], counted by eye, P and S as one*, each at least 0.3 above the level before it*.
7. Q = n_obs x 10^(-2 (mu_L - mu_B)), prefactor 1*.
8. Flag if Q >= 0.18.

With steps 1-5 guessed, I would not expect to match an individual published Q to better than about a factor of 10. **Reading Text S2, S3 and S5 is the obvious way to settle items 1-4 and 11; that is the project owner's decision.**

## 14. Sources

**Opened**

| Source | What | Extent |
|---|---|---|
| web.archive.org capture (2026-12-16) of https://hal.science/hal-05773262/file/Toward_Recognizing_the_Waveform_of_Foreshocks.pdf | The 2025 paper, published version, CC BY | Full main text and figures. 12 pages including a HAL cover page. **No supplement is appended** |
| https://zenodo.org/records/15460925 | CODE: README.md, extract.m, hilbert.m, signal.sh, timefreq.f. No tables, event lists or data files bundled | All five files read; nothing run. Does not compute mu_B, mu_L, n_obs or Q |
| https://www.nature.com/articles/s41467-019-10763-3.pdf | NC19 | Main text and Methods; its supplement not opened |
| https://www.mdpi.com/2076-3263/9/8/355/pdf | GEO19, review restating the 2016 method | Secs. 1-4, 6.2 and 6.3 read |
| web.archive.org capture of https://hal.science/hal-00195470v1/file/Peng_etal_JGR2006_revised.pdf | PENG07, accepted manuscript | Methods and envelope sections read; remainder keyword-searched |
| web.archive.org capture of https://meetingorganizer.copernicus.org/EGU25/EGU25-14111.html | EGU 2025 abstract, same team | Abstract |
| https://earthobservatory.sg/news/blog/cracking-the-code-of-foreshocks-a-new-way-to-spot-earthquake-precursors | Authors' institute blog | Relevant paragraphs; confirms 10 days, 45 min, 68 and 11 |
| Crossref, OpenAlex, HAL search API | Metadata, references, abstracts | Includes abstract only of the 2016 GRL paper (10.1002/2016GL069748) and of de Arcangelis et al. 2018 (10.1029/2018JB015518) |

**Refused or not available**
- hal.science directly (anti-bot page); Wiley/AGU for the 2025 paper (403); NTU repository (human-verification page); University of Campania repository (403); CORE (403). I did not try to get past any of these checks and used the public archive copy instead.
- **Lippiello et al. 2016, GRL, 10.1002/2016GL069748: no open full text found.** This matters: it is the cited source of the relation n_aft ~ 10^(-delta_mu) and its missing prefactor. I know its method only through GEO19.
- Internet Archive began refusing requests (429) late in the session, so further archive copies were not tried.
- Kanasewich 1981 (textbook) not sought.

**Rules kept.** Supplement not opened; no code run; no index value recorded for a named earthquake.
