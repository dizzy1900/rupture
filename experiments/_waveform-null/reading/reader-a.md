*Reader A's recipe, 2027-01-01, as returned and unedited. Written by an AI agent from the paper's main text, earlier papers and public code, without sight of the other reader and without the supplement. It holds no index value for a named earthquake. Our comparison of the two is in [comparison.md](comparison.md).*

# Recipe for the index Q — reader A

Paper: Lippiello, Petrillo, Godano & Dal Zilio (2025), "Toward Recognizing the Waveform of Foreshocks", Geophys. Res. Lett. 52(15), e2025GL115466. (Author order as printed: Petrillo second, Godano third. The task text had them swapped.)

## Verdict first

**The main text, the earlier papers I could open and the code are not enough to compute Q and get the authors' number.** The main text gives the form of the formula, the 45 min window, the peak threshold, beta = 1 and the decision threshold 0.18. It does not give:

- the constant in front of the formula, or the units or zero of mu that go into it;
- how mu_L and mu_B are measured, although Q goes as 10 to twice their difference;
- the smoothing, the filter band, the stations or the quality rules.

All but the smoothing are, or may be, in the supplement. I did not open it. It is NOT appended to the PDF I read (11 pages, ending with the references).

**Best-guess working formula (GUESS, reasoned in part 5):** with beta = 1,

    Q = n_obs * 10^( -2 * (mu_L - mu_B) )        flagged as "anomalous" if Q >= 0.18

- mu(t) = log10 of the envelope of band-passed vertical ground velocity, smoothed
- mu_B = level before the earthquake
- mu_L = lowest level reached by mu(t) between the main peak and 45 min
- n_obs = hand count of later peaks higher than mu_M - 2, where mu_M is the main peak

Abbreviations: "NatComm 2019" = Lippiello, Petrillo et al. 2019; "Geosciences 2019" = Lippiello, Cirillo et al. 2019; "Peng 2007" = Peng et al. 2007; "the code" = Zenodo 15460926, release v1.0.1.

---

## 1. Signal

**PRINTED**
- Ground velocity (Sec. 2, first paragraph).
- Event data from the USGS search page. Station information and waveforms from IRIS (ds.iris.edu/gmap). Japan from NIED Hi-net continuous waveforms, which needs registration (Data Availability Statement).
- Not stated: component, instrument type, sampling rate, physical unit, instrument response.

**SUPPLEMENT ONLY**
- Supporting Information S1 is cited at the definition of mu(t).
- The network and station used for each earthquake are in Text S5.

**ELSEWHERE**
- Code (the 2025 paper says this code computed the envelope):
  - One channel at a time. Every example request is a vertical channel, and the README tells the user to set the component by hand.
  - Example channels include broadband (HHZ, BHZ), short-period (EHZ) and strong-motion accelerometer (HNZ) codes.
  - Example sources: IRIS, INGV, GEOFON, KOERI, SCEDC, NCEDC, NOA, Raspberry Shake. No Hi-net path.
  - Raw miniSEED is converted with mseed2sac. There is no response removal, gain correction, detrend, demean, taper or integration. So mu is log10 of raw counts, and for HNZ it would be acceleration, not velocity.
  - The time axis is hard-coded at 0.01 s per sample (timefreq.f), which is 100 Hz whatever the real rate. The active example requests a BHZ channel, commonly 40-50 Hz. At 40 Hz the nominal 2-9.99 Hz filter would really act at about 0.8-4 Hz and all times would be compressed 2.5 times. Whether the authors corrected this by hand is unknown.
  - Several SAC segments are simply concatenated, so gaps would be closed up silently.
- NatComm 2019: vertical component, other two "very similar"; velocity (acceleration in one case where velocity was missing).
- Geosciences 2019: three components, envelopes superimposed. Peng 2007: three components stacked, borehole velocity sensors.

**NOWHERE**
- Sampling rate, unit and response handling.
- GUESS: vertical velocity channel (HHZ, else BHZ or EHZ), raw counts, true sampling rate respected.
- Effect of a wrong guess:
  - The unit does not matter if Q uses only mu_L - mu_B, since a constant gain cancels. It changes Q by many powers of ten if an absolute mu enters (part 5).
  - Component: moderate.
  - Accelerometer versus velocity: moderate. An accelerometer's higher noise floor also raises mu_B.

## 2. Filter

**PRINTED** — No band. The Discussion says sensitivity to the frequency band remains to be explored.

**SUPPLEMENT ONLY** — Possibly in S1 at the definition of mu(t). The main text does not say what is there.

**ELSEWHERE**
- Code: Butterworth band-pass, f1 = 2 Hz, f2 = 9.99 Hz, `butter(2, W)` then `filtfilt`. Zero phase. Design order 2 (a 4-pole band-pass), applied forwards and backwards. The README says the band is for the user to set.
- NatComm 2019: [2, 10] Hz, type and order not given.
- Geosciences 2019: two-pass Butterworth, [1, 10] Hz. Peng 2007: two-pass Butterworth, high-pass at 30 Hz.
- The 2025 paper names none of these as its choice; it only points to the code.

**NOWHERE** — Whether the released defaults are the values used.
- GUESS: 2-10 Hz, as in the code.
- Effect: a different band moves mu_B, mu_L, mu_M and the peaks separately. My estimate is a shift of a few tenths in mu_L - mu_B, which is a factor of 2 to 10 in Q.

## 3. Envelope

**PRINTED** — mu(t) is the logarithm of the envelope of ground velocity, citing Kanasewich 1981 (Sec. 2). Symbols: mu_B background, mu_M maximum, t_M time of the maximum, mu_L plateau level. Neither the base of the logarithm nor any smoothing is stated.

**SUPPLEMENT ONLY** — S1 is cited for the definition.

**ELSEWHERE**
- Code: y = log10(|hilbert(filtered signal)|), the modulus of the analytic signal. **The smoothing line is present but commented out**, so the released code outputs an unsmoothed envelope. No decimation.
- NatComm 2019: mu(t) = log10 of the Hilbert envelope of the 2-10 Hz signal. A separate averaged envelope is the mean of mu(t) over windows of growing length dt_k = 0.1 s * 1.005^k.
- A 2025 arXiv preprint with Lippiello as an author (2504.21371, Methods) uses the same: vertical, 2-10 Hz, Hilbert, log, growing windows with 0.1 s and 0.005.
- Peng 2007: log of stacked envelopes, then a median filter of 0.1 s half-width.
- The 2025 paper does not say which it uses.

**NOWHERE** — Smoothing. Fig. 2 suggests it is not uniform: one curve in panel b is a thick band (looks unsmoothed), while the others are thin (look smoothed or decimated).
- GUESS: log10 Hilbert envelope, then a short median or mean over about 1 s or less.
- **Effect: very large.** If mu_L is the minimum of an unsmoothed log envelope, it falls into narrow downward spikes. My rough estimate for noise-like signal with about 8 Hz bandwidth over 45 min is a minimum about 2 log units below the typical level. Compared with a mu_B taken as a mean, that alone changes Q by about 10^4. The bias cancels only if mu_B is also a minimum of an identically processed trace over a similar length.

## 4. Windows

**PRINTED**
- Peaks are counted in mu(t) in the first 45 min "after the mainshock" (Sec. 2.1); the abstract says the first 45 min of waveform data.
- t_M is the time of the envelope maximum, and Fig. 2's axes are t - t_M.
- mu_B is the level around which mu(t) fluctuates before the earthquake (Sec. 2).
- Fig. 2 shows roughly 300 s before to 2400 s after t_M, which is 40 min, not 45.
- The Discussion says mu_B, mu_L and n_obs can be estimated "within minutes of the main envelope peak"; Sec. 2.1 says "within the first hour".

**SUPPLEMENT ONLY** — The Discussion points to Text S2 for how these quantities are estimated.

**ELSEWHERE**
- NatComm 2019 measures from t0, the time before the peak at which velocity reaches a fraction q (0.25-0.75) of its maximum. It fits background from late flat signal and does not use a pre-event window.
- Code: the user sets the window. The examples run from 1 h to several days, mostly 3 h.

**NOWHERE**
- Zero of time (origin, P, S or peak); length of the noise window; whether the first minutes are excluded.
- GUESS: t = 0 at t_M; window (t_M, t_M + 2700 s]; no excluded part except the main peak; mu_B from the 300 s or so before P.
- Effect:
  - Origin versus peak: small (seconds to about a minute), unless a peak sits at the edge.
  - 40 versus 45 min: can change n_obs by one or so, and can lower mu_L.
  - Noise window: as large as the error it makes in mu_B (part 5).

## 5. The formula

**PRINTED**, all in unnumbered inline text:
- Peak distribution: P(mu_i) ~ 10^(-beta * mu_i), the Ishimoto-Iida law, with beta about equal to b (Sec. 2.1).
- Expected number of aftershocks with mu_i > mu_M - 2: **n_aft is PROPORTIONAL to 10^(-dmu)**, with **dmu = (mu_M - mu_B) - 2*(mu_L - mu_B)** (Sec. 2). The scaling is credited to simulations in Lippiello et al. 2016.
- **Q = (n_obs / n_aft) * 10^(-beta * mu_M)** (Sec. 2.1).
- beta = 1 for the headline results.
- No dependence on catalogue magnitude, distance or depth.
- No modelling or removal of the first earthquake's own decaying signal is mentioned.
- mu_L is introduced as a plateau level, about min(mu_1, mu_2) for two successive aftershocks, and is said to estimate n_aft. In Fig. 2 every mu_L arrow points at or near the **lowest point** of the curve after the main peak, usually late in the window.

Substituting, with A the unprinted constant in n_aft = A * 10^(-dmu):

    Q = (n_obs / A) * 10^( (1 - beta)*mu_M + mu_B - 2*mu_L )       mu absolute
    with beta = 1:  Q = (n_obs / A) * 10^( mu_B - 2*mu_L )

**SUPPLEMENT ONLY** — Text S2 is cited for the definition of Q and for estimating the quantities. The constant A and the units of mu are presumably there.

**ELSEWHERE**
- I found neither dmu nor A in any source I opened. Lippiello et al. 2016 would be the source and I could open only its abstract.
- NatComm 2019 estimates productivity differently. It fits Omori-Utsu K and c by matching a synthetic envelope to the observed one: n = K*10^(b*dM)/(p-1) * [(t_in+c)^(1-p) - (t_f+c)^(1-p)], with b = 1 and p = 1.1, and peaks above mu_M - 3, not - 2.
- Geosciences 2019 says the level and slope of the envelope's logarithmic decay map to K and c by simulation. It gives no closed formula.

**NOWHERE**
1. **The constant A.** Only "proportional to" is printed.
2. **Whether mu in 10^(-beta*mu_M) is absolute or measured from mu_B.** As printed (absolute), a pure gain change g shifts every mu by log10(g), and with beta = 1 Q then changes by a factor 1/g. Q would depend on digitizer counts versus m/s, so a fixed threshold would be meaningless across stations.

GUESS: mu is measured from mu_B, and A = 1. Then

    Q = n_obs * 10^( (1-beta)*(mu_M - mu_B) - 2*(mu_L - mu_B) )
    beta = 1:  Q = n_obs * 10^( -2*(mu_L - mu_B) )

Reasons (inference, not proof):
- Fig. 2 plots mu - mu_B.
- The Discussion describes Q as formulated "in terms of mu_B, mu_L, and n_obs", with no mu_M. That holds only when beta = 1 cancels mu_M.
- The authors call Q "universally defined".
- The result ranges from 0 (no peaks) to about n_obs. Fig. 3a's axis runs from 0 to about 10, which fits A = 1 and counts of order 1-10.

Only the combination of A and the zero of mu can be tested against Fig. 3a. Other pairs could give the same numbers.

Effect of a wrong guess:
- A divides Q directly, so a factor of 10 in A moves many earthquakes across 0.18.
- The unit or zero of mu is unbounded (many powers of ten).
- Each 0.1 error in mu_L - mu_B changes Q by 1.6 times, 0.15 by 2 times, 0.5 by 10 times.
- On the guess, an earthquake is flagged when mu_L - mu_B <= 0.5*log10(n_obs/0.18): about 0.37 for one peak, 0.61 for three, 0.87 for ten. **So Q is mostly a test of whether the signal comes back almost to the noise level, given at least one large later peak.**

## 6. Stations

**PRINTED** — The foreshock/mainshock contrast is said to hold at different azimuths and distances, and the Discussion claims consistency across stations while calling for more study. No number, distance range or selection rule. "the seismic network and station chosen" (Sec. 2.1, singular) suggests one station per earthquake.

**SUPPLEMENT ONLY** — Text S5: network and station per earthquake. Text S6: comparison across stations.

**ELSEWHERE**
- NatComm 2019: the closest station, explicitly to reduce background contamination; the distances listed run from about 30 to 90 km. Code: one station per run, no combining step. Peng 2007: one "best" station, neighbours used only to confirm large events.
- The 2025 paper does not say it follows any of these.

**NOWHERE** — Distance range and tie-breaking.
- GUESS: the single closest open station with clean, continuous, unclipped data; no averaging.
- Effect: large. mu_M, and the number of peaks well above noise, fall with distance, and site noise sets mu_B. A noisy or distant station gives a small mu_L - mu_B, which pushes Q up if any peak is counted. Free choice of station by someone who knows the outcome is a real risk of bias.

## 7. Quality rules

**PRINTED** — Only that "additional quality criteria" were applied (Sec. 2.1). Nothing on clipping, gaps, noise or overlapping earthquakes.

**SUPPLEMENT ONLY** — Text S3 (quality criteria) and Text S5 (full selection and classification procedure).

**ELSEWHERE** — Peng 2007 chose sequences with high data quality, kept picks at least 0.3 log units (signal-to-noise 2) above the level just before them, and required S-P times close to the mainshock's. The code has no checks.

**NOWHERE** — All of it, in what I read.
- GUESS: reject clipped records, gaps in [-300, 2700] s, and mu_M - mu_B < about 2.5 (below that, the peak threshold mu_M - 2 sinks into noise).
- Effect: for one earthquake, decides whether Q exists at all. For the data set, decides the totals.
- Clipping lowers mu_M, which lowers the peak threshold and raises n_obs.

## 8. Peak counting

**PRINTED** (Sec. 2.1)
- n_obs is found "following the method by Peng et al. (2007)" in the first 45 min.
- **Counted by hand**, justified by the peaks being few and well separated.
- A peak is a local maximum of mu(t) with mu_i > mu_M - 2. No minimum separation, prominence or smoothing is stated.
- n_obs multiplies Q linearly, so n_obs = 0 gives Q = 0.

**SUPPLEMENT ONLY** — Text S2 may say more. Text S4 covers the peak distribution P(mu).

**ELSEWHERE**
- Peng 2007: one event is a clear **double peak** (P and S); take the larger; S-P close to the mainshock's; peak at least 0.3 above the level just before it; large events confirmed on nearby stations. Filter 30 Hz high-pass.
- NatComm 2019 applied Peng's procedure with mu_peak >= mu_M - 3.
- The 2025 paper names Peng's method but does not say which parts it keeps with a different filter and threshold.

**NOWHERE**
- Whether the main peak itself counts; P and S as one or two; prominence; whether unrelated or distant earthquakes are excluded; how many people counted; whether they knew the outcome.
- GUESS: the main peak does not count (Q would otherwise never be 0); P and S count as one; prominence at least 0.3; remote earthquakes excluded by S-P time.
- Effect: linear in n_obs, so usually under a factor of 2-3. The exception is n_obs of 0 versus 1, which switches Q from 0 to possibly above threshold.

## 9. Threshold

**PRINTED**
- Q_th = 0.18. **Anomalous (larger one expected) if Q >= 0.18**, regular if below (Sec. 2.1, Fig. 3).
- No method is given for choosing 0.18; the text says only "Setting Q_th = 0.18". The ROC curve varies it.
- The threshold and the performance come from the same 68 earthquakes. No separate tuning set is mentioned.
- In Fig. 3a the line passes between two closely spaced points, so small changes in Q would change classifications.

**SUPPLEMENT ONLY** — The main text does not defer the choice. Text S5 and S8 give further details and the version with fitted beta.

**ELSEWHERE** — Nothing.

**NOWHERE** — How 0.18 was chosen. GUESS (inference): picked after seeing the 68 values, to separate the classes. It does not change Q, only the label. 0.18 is usable only if my A and zero of mu are the authors'.

## 10. Which earthquakes

**PRINTED**
- Mw 6 and above, USGS catalogue.
- Sec. 2.1: all Mw6+ earthquakes worldwide since 2011 including added fore-mainshock pairs from western South America, **and** all Mw6+ since 2015 in the three primary regions of Fig. 1b-d (western North America, central Europe/Mediterranean, Japan/East Asia). The sentence is ambiguous: "These are defined as" an Mw6+ event followed by another appears to apply to the pairs only.
- Fig. 1 caption: orange = all Mw6+ events 2011-2024; blue = the subset selected for waveform analysis; additional pairs since 2011 outside the main regions also included.
- So, as I read it, foreshocks were searched for over a longer period and a wider area (2011 on, worldwide) than non-foreshocks (2015 on, three regions). That makes this close to a case-control sample, and 11 in 68 is not a natural rate.
- Foreshock = followed within **10 days** and **50 km** (epicentral) by a larger earthquake.
- Totals: **68 earthquakes, 11 foreshocks, 57 others. 10 of 11 and 4 of 57 flagged, 1 missed.** That is 14 flagged, 10 of them foreshocks.
- More than one earthquake from the same sequence is discussed as a foreshock (Fig. 2 and Discussion), so a sequence can contribute more than one case.
- Depth: no limit given; source depth is listed as an unexplored factor.

**Inconsistencies inside the paper**
1. Same paragraph of Sec. 2.1: 53 of 57 non-foreshocks correct (so 4 false alarms), then "seven of 64 normal events are false alarms". The abstract and Fig. 3a agree with 4 of 57.
2. **The ROC curve (Fig. 3b) does not match Fig. 3a or the 10/11 and 4/57 result.** Read from the figure:
   - The false-alarm axis moves in steps of about 0.015, or about 66 negatives, not 57.
   - The true-positive rate is about 0.64 (7 of 11) at the fourth false alarm. It reaches 0.91 (10 of 11) only at a false-alarm rate of about 0.12, roughly eight false alarms, and 1.0 at about 0.18.
   - The curve starts with three false alarms before any hit, while Fig. 3a shows one non-foreshock above all the foreshocks.
   - The curve seems to come from another version of the data or of Q.
3. "larger" (abstract, Sec. 2.1, Fig. 3 caption) versus "equal or greater magnitude" (Sec. 2.1).
4. Years: since 2011, since 2015 in three regions, 2011-2024, and "the past 15 years" (plain summary).
5. Sec. 1 says the 68 "occurred near and shortly before a larger event", which contradicts 57 of them being non-foreshocks.
6. Window: 45 min in the text, about 40 min in Fig. 2.
7. The year of one example earthquake differs between the text and the Fig. 2 caption, and the magnitude of another differs between the text and the figure.

**SUPPLEMENT ONLY** — Text S3 (quality), Text S5 (full list, Q values, stations, selection and classification).

**ELSEWHERE** — Nothing that defines this set.

**NOWHERE**
- **What happens when the larger earthquake falls inside the 45 min.** As defined, its peak and aftershocks would be counted and could become mu_M.
- What happens to an earthquake that is an aftershock of an earlier, larger one (raised mu_B), and magnitude types or catalogue revision.
- GUESS: drop cases where the larger event comes within 45 min, and say so. Effect: none for most earthquakes, decisive for those.

## 11. What Q measures, and a catalogue-only stand-in

**PRINTED** — The authors read a high Q as a "sawtooth": several strong bursts separated by returns to background, where the plateau level would predict few aftershocks. In their picture several patches of a locked fault are close to failure and break one after another, while small aftershocks are scarce. A high plateau means normal, productive aftershock activity and no larger event expected. A single peak with fast return means isolated slip far from failure. In short: too many large aftershocks for the number of small ones, similar to a low b-value. They report lower beta after some foreshocks, and say Q is largely unaffected by aftershock detection biases.

**SUPPLEMENT ONLY** — Text S4 and S8 (peak distribution, fitted beta).

**Can Q be computed from a catalogue alone? No (my inference).** mu_L and mu_B come from the continuous signal and its noise.

**Closest stand-in (built from ELSEWHERE):**
1. Perceived magnitude of each event: mu_i = m_i + constant(distance, site) (Geosciences 2019). At one station, with aftershocks close together, mu_i - mu_M is about m_i - M. To use distance, add an attenuation term; **none of these papers gives one**, and the authors avoid it on purpose.
2. Synthetic envelope. NatComm 2019, Eq. 4 and Methods, with x = (t - t_i)/tau_M:

        mu_i(t) = mu_i + F(x),   F(x) = log10(x) - 3.5*log10(x + 0.43)
        mu_th(t) = max over i with t_i < t (main event included) of mu_i(t), plus mu_B

   - Time step 0.05 s, then the growing-window smoothing of part 3.
   - Main-event peak at x of about 0.17, where F is 0.
   - tau_M is fitted over the first 100 s (values of about 11-39 s at the closest stations for M6+; larger when farther away).
   - q = 3.5 was fitted only for x below about 10.
   - The printed Eq. 4 *adds* mu_B to the maximum. Used literally that is an offset, not a floor. A floor, max(..., mu_B), is probably what is wanted (GUESS).
   - Geosciences 2019, Eqs. 14-15, gives an equivalent form, g(t) = t*(t/tau + 1)^(-1-q) with **q = 2.5**. The far decay is 2.5 log units per decade in both, since 3.5 - 1 = 2.5, so they agree in the tail despite the different q.
3. Then n_obs = number of catalogue events in 45 min with m_i > M - 2, and mu_L = minimum of mu_th(t).
4. Simplest version: n_obs alone, or n_obs divided by the number of small aftershocks expected or seen (close to a b-value).

What the stand-in loses:
- **Early catalogues miss the small events that set mu_L.** The missing events make the synthetic envelope fall too low, so Q comes out too high. This is worst after large, productive earthquakes, which is the contrast Q relies on.
- mu_B must be invented. In magnitude terms it is the level at which an earthquake at that distance equals the station noise.
- On F(x) the main event's own coda is about 5 log units below its peak at 45 min for tau_M = 25 s (an extrapolation past x = 10, so rough). For a main peak of about 5-6 above noise, mu_L then depends on tau_M and mu_B as well as on aftershocks.
- Site, path, radiation pattern, finite source, unlisted events and remote earthquakes are all lost.
- So 0.18 cannot be carried over. A stand-in needs its own threshold, set on separate data, and should be reported as a different quantity.

## 12. Reported performance and independence

**PRINTED**
- beta = 1: 10 of 11 and 4 of 57 flagged (but see part 10 for 7 of 64 and the ROC mismatch).
- ROC: random classification rejected at more than 99 % confidence; the method behind the dashed 99 % line is not described in the main text.
- beta fitted to peaks by maximum likelihood (Aki 1965): all foreshocks flagged, three false alarms. The authors say this needs a longer window and enough peaks, so it is **not** a 45 min result. Details in Text S8.
- The authors call the method "robust", and also list band, station geometry, distance, depth and rupture extent as unexplored.

**Not found in the main text**
- Any out-of-sample or prospective test, or separation of tuning from testing.
- Any treatment of several cases from one sequence as dependent.
- Any comparison with a simple count of aftershocks, or with ETAS scored on the same earthquakes. The cascade model is argued against in words (Sec. 2), not scored. Gulia & Wiemer's b-value method is discussed, not compared numerically.
- Any blinding of the hand count.

**SUPPLEMENT ONLY** — Text S5 and S8. Whether the missing tests are there I cannot say; the main text does not mention them.

**ELSEWHERE** — NatComm 2019 tested aftershock-number forecasts on nine M6+ earthquakes, retrospectively. It is not a test of Q.

**Comment (mine)** — n_obs = 0 forces Q = 0, and many points in Fig. 3a sit at 0. Part of the separation could therefore come from simply having at least one peak above mu_M - 2. A plain large-aftershock count is the comparison to make first.

## 13. Where I guessed, most consequential first

1. **Constant A and zero/unit of mu in the formula.** Guess: A = 1, mu relative to mu_B. If wrong, Q is off by an unknown factor and 0.18 is meaningless.
2. **How mu_L is measured** (absolute minimum, low percentile, or plateau average). Guess: minimum, from the Fig. 2 arrows. The words "plateau level" point to an average. The gap can be 0.5-2 log units, 10 to 10^4 in Q.
3. **Smoothing before taking mu_L and mu_B.** Guess: short smoothing, same for both. Unsmoothed against smoothed can reach about 10^4. The released code does not smooth.
4. **How mu_B is measured** (mean, median or minimum; window length; what if an earlier sequence is active). Guess: same statistic as mu_L, 300 s before P. A mismatch costs 10^(2 x error).
5. **Station choice.** Guess: the single closest clean station. Large, and open to selection with hindsight.
6. **Filter band, and whether the 100 Hz assumption in the code was corrected.** Guess: 2-10 Hz at the true sampling rate. Factor 2-10.
7. **Zero versus one peak**, and what is a peak (main peak, P and S, prominence, remote events). Factor 2-3, or on/off.
8. **Larger earthquake inside the 45 min.** Guess: exclude. Decisive for those cases.
9. **Quality rules** (Text S3, unread). Decide which earthquakes count.
10. **Sampling of earthquakes** (worldwide 2011+ for pairs, three regions 2015+ for the rest; "equal" or "larger"). Affects totals, not Q.
11. Component, response removal, accelerometers. Moderate; gain cancels under guess 1.
12. Time zero and 40 versus 45 min. Small.

The items the supplement would most likely settle: 1, 5, 8, 9, 10, and perhaps 2, 4 and 6.

## 14. Sources

**Opened in full**
- 2025 paper, published version, CC BY, 11 pages, from NTU Singapore's repository: https://dr.ntu.edu.sg/server/api/core/bitstreams/c5ffeb6b-09fd-4391-8ec1-bbe153a97cb2/content (record: https://hdl.handle.net/10356/204937). No supplement attached or listed there.
- Code: https://zenodo.org/records/15460926. Archive contents: README.md, signal.sh, timefreq.f, hilbert.m, extract.m. **No supplement tables, event lists or data files.** Read as text, not run. The GitHub copy's latest commit is the same one.

**Opened, relevant passages read**
- NatComm 2019: https://www.nature.com/articles/s41467-019-10763-3.pdf (read through Methods; its supplement not opened).
- Geosciences 2019: https://www.mdpi.com/2076-3263/9/8/355/pdf (Secs. 4 and 6.2).
- Peng 2007: https://earthweb.ess.washington.edu/vidale/John_Vidale/Pubs_08-now_files/2007_Peng_JGR.pdf (analysis procedure).
- arXiv 2504.21371 (2025, Lippiello an author): envelope paragraph in Methods only. Not cited by the 2025 paper as far as I saw.
- Earth Observatory of Singapore blog post on the paper: no extra method detail. https://earthobservatory.sg/news/blog/cracking-the-code-of-foreshocks-a-new-way-to-spot-earthquake-precursors

**Abstract only**
- Lippiello et al. 2016, GRL, doi 10.1002/2016GL069748 (not open access; publisher refused, no open copy found). **This is the paper credited with the n_aft scaling, so it is the most important missing non-supplement source.**

**Refused or not reachable**
- HAL (hal-05773262 and the Peng 2007 preprint): a bot-check page. I did not try to get past it.
- Wiley/AGU pages for the 2025, 2016 and 2018 (de Arcangelis et al.) papers: 403. The 2018 paper was therefore not read.
- iris.unicampania.it and core.ac.uk: 403. EGU25-14111 abstract: redirects to the publisher's home page.
- Not sought: Kanasewich 1981 (textbook).

**Found but deliberately not read**
- A 2026 paper by other authors (doi 10.1016/j.eqrea.2026.100457; preprint at eartharxiv.org, object 10943) says it computes Q following the 2025 paper. I downloaded the preprint to check relevance and ran one keyword search. I then stopped, because it is outside the allowed reading list and may relay what the supplement says.
- **Disclosure:** that search showed line fragments about that paper's settings (a constant, a filter band, values of one exponent, and a remark on the 2025 threshold). I saw no Q value.
- I did not use this in the recipe. One fragment bears on guess 1. The owner may want to decide whether this paper can be read.
- *Edited by the lead, 2027-01-01, after the review of the result:* the two bullets above first gave what the fragments said. That has been taken out, so that a person who later chooses rules for this index does not meet it here. The first wording is in commit `4930352`. Nothing else in this recipe was changed.
