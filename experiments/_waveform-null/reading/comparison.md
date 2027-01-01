# The two blind recipes for the index Q, compared

Written 2027-01-01 by the session that set the two readers to work, after both had finished. Nothing here comes from the supplement: neither reader opened it, and it was not attached to either copy they read. No index value of a named earthquake is written down, and no earthquakes are listed or counted.

The paper is Lippiello, Petrillo, Godano & Dal Zilio (2025), *Geophysical Research Letters* 52, e2025GL115466, doi 10.1029/2025GL115466 [`single-study`]. (Our earlier pages give the second and third authors in the other order; the published order is this one.)

## 1. What each reader had

| | Reader A | Reader B |
|---|---|---|
| Main text of the 2025 paper | published version, from a university repository (11 pages) | published version, from a public archive copy of the HAL file (12 pages with a cover page) |
| Public envelope code (Zenodo 15460925) | five files, read, not run | the same |
| Lippiello et al. 2019, *Nature Communications* | main text and methods | the same |
| Lippiello et al. 2019, *Geosciences* (restates the 2016 method) | two sections | several sections |
| Peng et al. 2007 (peak counting) | procedure | methods |
| EGU 2025 abstract of the same team | not reached | abstract |
| Lippiello et al. 2016, *GRL* (doi 10.1002/2016GL069748) | **abstract only** | **abstract only** |
| HAL itself, the journal's site | refused (bot check, 403) | refused |

The 2016 paper matters. The 2025 paper credits it with the relation that turns the plateau of the envelope into an expected number of aftershocks, and that relation carries the constant nobody could find. It is not open access, and neither reader found an open copy.

## 2. Where the two agree

Both wrote the same verdict first: **the main text, the earlier papers and the code are not enough to compute Q and get the authors' number.** Both arrived at the same working formula, each marking it as a guess:

    Q = n_obs × 10^(−2 (μ_L − μ_B)),   flagged when Q ≥ 0.18

- `μ(t)` is the base-10 logarithm of the envelope of band-passed ground velocity; `μ_B` its level before the earthquake; `μ_M` its maximum; `μ_L` the "plateau" it comes back to afterwards.
- `n_obs` is the number of later peaks higher than `μ_M − 2` in the first 45 minutes, counted by hand.
- With the printed choice `β = 1` the height of the first earthquake's own peak cancels, except that it sets how high a peak must be to count.

Both also saw, without being asked:

- **With no counted peak, Q is zero** and the earthquake can never be flagged. Many points in the paper's figure sit at zero. So part of the result may be "there was at least one large aftershock in 45 minutes", and a plain count of large early aftershocks is the first comparison to make. The paper makes none, and none with ETAS.
- **Q falls as the plateau rises.** A productive sequence keeps the signal well above the noise, which makes Q small. Q is high when there is a large later peak *and* the signal still returns almost to the noise. It is a contrast between large and small early aftershocks, close to a b-value on 45 minutes of data, and not a measure of how active the sequence is.
- **The ROC figure does not match the headline.** Read off the figure, its false-alarm axis moves in steps that fit about 66 other earthquakes, not 57, and it reaches 10 of 11 only at a false-alarm rate of about 0.12, not 0.07. Both readers measured this separately. It fits the earlier version with 64 others better than the published 57.
- The text gives 4 of 57 false alarms and, one sentence later, 7 of 64.
- The window is 45 minutes in the text and about 40 in the figure. "Larger" and "equal or greater" both appear in the definition of a foreshock.
- 0.18 is given with the result on the same 68 earthquakes, and in the figure the line passes between points that lie close together.
- The foreshocks were collected more widely (worldwide pairs since 2011) than the others (three regions since 2015), so 11 in 68 is not a natural rate.
- One sequence supplies more than one of the 11.
- Nothing is said about blinding the hand count, about independence, or about any test outside the sample.
- The public code has no smoothing (the line is commented out), no removal of the instrument response, closes gaps silently, and fixes the time step at 0.01 s whatever the channel's real sampling rate. On a 40 Hz channel the nominal 2 to 10 Hz band would really be about 0.8 to 4 Hz.

The definition of a foreshock, **10 days and 50 km**, is printed. (Brief 3 had asked for that to be checked.)

## 3. Where they differ or had to guess

Every row is a finding: a second person would have to choose, and the choice moves Q.

| Step | Reader A's guess | Reader B's guess | Effect of the difference on Q |
|---|---|---|---|
| Smoothing of the envelope | short, about 1 s | none, as the code | up to about 10^4 if `μ_L` is a minimum and `μ_B` a mean; small if both are medians |
| `μ_L`, the plateau | lowest value between the main peak and 45 min | lowest *sustained* trough after the first decay, read by eye; a median as the alternative | 10 to 100 |
| `μ_B`, the background | the same statistic as `μ_L`, about 300 s before the first arrival | mean or median, 300 to 30 s before it | 2 to 10 |
| The constant in front | 1, with every level measured from `μ_B` | 1, the same | a fixed factor, unknown. Reader A ranks this gap first, reader B the plateau |
| Sampling rate | the channel's real one | 100 Hz | a few times |
| Station | the closest clean one | the closest unclipped one within about 100 km | several times to more than 10, and upward for distant or noisy stations |
| Quality floor | main peak at least 2.5 above noise | at least 2 | decides which earthquakes have a Q at all |
| What counts as a peak | first and second arrivals as one, at least 0.3 above the level before, the main peak not counted | the same, and peaks above the main one included | up to about 2, and zero against non-zero |
| A larger earthquake inside the 45 minutes | drop the case | cut the window there, or drop | decides those cases, and can leak the outcome into the index |
| Start of the clock | the envelope maximum | the envelope maximum | small |

The two agree on most guesses because both copied them from the same earlier papers. That is agreement between guesses, not evidence that the guesses are the authors' choices.

## 4. Printed, supplement only, nowhere

| | Printed in the main text | Said to be in the supplement | Found nowhere in what was read |
|---|---|---|---|
| Signal | ground velocity; data centres | station and network for each earthquake (Text S5) | component, unit, sampling rate, response |
| Filter | nothing; the discussion calls the band unexplored | perhaps, with the envelope's definition (S1) | whether the code's 2 to 9.99 Hz was used |
| Envelope | logarithm of the envelope | its definition (S1) | smoothing |
| Windows | 45 minutes after the earthquake; time counted from the envelope maximum in the figure | how the quantities are estimated (S2) | windows for `μ_B` and `μ_L`; any excluded start |
| Formula | `n_aft ∝ 10^(−δμ)`, `δμ = (μ_M − μ_B) − 2 (μ_L − μ_B)`; `Q = (n_obs / n_aft) × 10^(−β μ_M)`; `β = 1` | the definition of Q (S2) | the constant; whether the last `μ_M` is measured from `μ_B`; how `μ_L` and `μ_B` are read |
| Stations | one station for each earthquake, by the wording | which one (S5); a comparison of stations (S6) | distance range, rule of choice |
| Quality | "additional quality criteria" exist | the criteria (S3) | all of it |
| Peaks | local maxima above `μ_M − 2`, counted by hand, after Peng et al. (2007) | perhaps (S2, S4) | which of Peng's rules were kept; who counted, and whether they knew the outcome |
| Threshold | 0.18, flagged at or above | nothing promised | how it was chosen |
| Earthquakes | Mw 6 or more; 10 days, 50 km; 68 = 11 + 57; 10 and 4 flagged | the list, the values, the selection and classification (S5) | the case of a larger earthquake inside the window; earthquakes that are themselves aftershocks |
| Other | `β` fitted instead of 1: all 11 flagged, 3 false alarms, on a longer window | details (S8) | a threshold for that version |

## 5. Judgement

1. **A second person cannot repeat the index from what is published outside the supplement.** *(Corrected 2027-01-01: read this as "we could not write such a recipe from the main text, the earlier papers we could open and the code". One earlier paper was seen only as an abstract, and "cannot" is not shown.)* They can compute *an* index of the same form. Both readers expect it to differ from the authors' value for a single earthquake by a factor of ten or more. *(Corrected 2027-01-01 after the review of the result: this sentence went on to call that "the width of the whole gap between flagged and unflagged". Neither recipe supports that. Both say the paper's figure shows cases so close to the threshold that a change of a few per cent would reclassify them, and one reads the non-zero values as spanning about five powers of ten.)*
2. **The supplement could close most gaps**: the constant, the station for each earthquake, the quality rules, the treatment of the larger earthquake inside the window, perhaps the plateau rule and the band. It cannot close the hand count, which stays a judgement unless its rules are written out there.
3. **One gap is outside the supplement**: the 2016 paper behind the plateau relation is not open.
4. **The threshold cannot be carried over** to any recipe whose constant or plateau rule differs from the authors'. A later test either uses the authors' exact recipe with 0.18, or sets its own threshold on earthquakes that are not in the test.

## 6. Something neither reader was asked for

Reader A came across a 2026 paper by other authors (doi 10.1016/j.eqrea.2026.100457, with a preprint) that says it computes Q after the 2025 paper. Reader A ran one keyword search in the preprint to see whether it was relevant, then stopped, because it was not on the reading list and may repeat what the supplement says. The fragments seen concern that paper's settings (a constant, a filter band, values of one exponent); what they said was printed here at first and was taken out on 2027-01-01, after the review of the result, so that a person who later chooses rules does not meet it (the first wording is in commit `4930352`). **No recipe here uses any of that, nobody has read the paper, and we do not know whether it supports or disputes the claim.** It does mean that the sentence "nobody has repeated or disputed it" in our earlier pages is no longer safe: write "one later paper applies the index; we have not read it". Whether it may be read, and by whom, is for the owner, for the same reason as the supplement.
