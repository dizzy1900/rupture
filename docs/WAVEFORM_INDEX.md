# The 45-minute waveform index: can it be repeated, and would ordinary clustering give its result?

**Status: accepted 2027-01-02 with [ADR-0110](adr/0110-waveform-index-reading-and-null.md).** Written 2027-01-01. Two parts.
Part 1 is a reading of one paper's main text, the earlier papers it builds on and its public code. The supplement was not opened, no list of earthquakes was read, and no index value of a named earthquake is written down.
Part 2 is **SYNTHETIC**: invented sequences drawn from published parameter values. No real earthquake row was read, fitted or scored. Its limits are spreads over invented cases, not calibrated intervals for real data ([ADR-0082](adr/0082-inference-under-clustering.md)).

## 1. For the owner: one page

*Five words first.* The **index Q** is a number computed from 45 minutes of a seismometer's record after an earthquake of magnitude 6 or more. A **foreshock** here is such an earthquake that was followed within 10 days and 50 km by a larger one. A **stand-in** is an index of ours with the printed form of Q and our own choices where the paper is silent. **Clustering** is the ordinary way aftershocks trigger more aftershocks (the ETAS model), with nothing that announces a larger earthquake. **Scatter** is how much sequences differ in how many aftershocks follow a first earthquake of the same size: a scatter of 0.35, 0.5 or 0.71 means that sequences commonly differ from the middle one by a factor of about 2, 3 or 5.

**The claim.** Lippiello, Petrillo, Godano & Dal Zilio (2025) [`single-study`] report Q at or above 0.18 for 10 of 11 foreshocks and for 4 of 57 other earthquakes (elsewhere in the same paper: 7 of 64). It is the largest short-term claim the programme review found.

**Can a second person repeat the index from what is published outside its supplement? Not from what we could read.**
Two AI agents, working apart with the same reading list, each wrote the full recipe from the paper's main text, the earlier papers that could be opened and the public code. Nothing was computed. Both arrived at the same formula and both marked it as a guess. Missing are a constant in the formula; how the "plateau" and the background level are read off the record; the frequency band and the smoothing; which station; the quality rules; and the rules of the hand count of peaks.
By the readers' own estimates the choices they had to make move Q by a factor of ten or more for one earthquake (10 to 100 from the plateau rule alone), and the paper's figure shows earthquakes so close to the threshold that far less would change a flag. The supplement, which we have not read, is said to hold most of what is missing. It may not settle the hand count, and one earlier paper (2016) [`unverified`: abstract only] that the formula rests on is not open.
The reading also found that the paper's own figure does not match its headline (§ 2.4), and that one later paper by other authors [`unverified`: not read] says it computes Q. We have not read that paper. One reader ran a keyword search in its preprint and saw a few fragments about its settings, and the session that led this work and wrote the drafts saw them in that reader's report; they were not used and have been taken out of the files here. So "nobody has repeated it" is no longer safe to say.

**Would ordinary clustering give such a result?** There is **no formal verdict**: of seven checks fixed beforehand one failed, on 2 of its 24 comparisons, and the plan then withholds its fixed words (§ 6: two unlucky draws, as far as the closed form, our own fresh cases and two reviewers' rebuilds can tell). What follows is description, from 580,000 invented sequences. In each trial 11 foreshock cases and 57 others are drawn, and the threshold is set afterwards on those same 68. The paper gives its 0.18 together with the result on the same earthquakes and does not say, in what we read, how it was chosen.

1. **If every sequence is equally productive and both groups are picked alike, a plain count of early aftershocks hardly ever did it**: at most about 2 times in a million, in every world tried. An index that knows nothing does it 4 times in a hundred million.
2. **The answer turns on how much sequences differ.** The one published figure we have for that scatter is 0.71, for whole 10-day sequences, fitting noise included. With it, two of our three counts reached the split 2 to 4 times in 100 (5 to 9 with the paper's other total, 7 of 64) and the narrowest count 0.2 to 1 time in 100 (1.5 in the one pool that § 6 shows to be a high draw). Where it was most frequent, some table at least as extreme as the published one came up between 4 and 10 times in 100 (between 9 and 31 against 64 others). With a threshold fixed beforehand the two counts reached it 0.3 to 1.5 times in 100. The chance passes 1 in 1,000 at a scatter near 0.45 and 1 in 100 near 0.6. How much real sequences differ in their first 45 minutes we do not know.
3. **Our stand-ins of the Q form reached it less often than the counts, and how much less turns on one choice of ours.** As planned, with the station's noise 5 to 6 magnitude units below the first earthquake's peak, at most 2 times in 1,000 when both groups are picked alike (5 in 1,000 against 64 others). The printed form divides by the plateau, which is high in a productive sequence. An unplanned check after the review, at the largest scatter only, put the noise 3 to 3.5 units below the peak. The plateau is then the noise and the stand-in is a count of visible peaks. It reached the split 2 to 12 times in 1,000 in the five worlds, where as planned it had ranged from 1 in a hundred million to 2 in 1,000; in the quietest world the noise made no difference. Which noise fits real records we do not know (§ 4.3 has one clue against the pure count). And a stand-in is not Q. So **the stand-ins do not settle what clustering does to the authors' index.**
4. **How the earthquakes were picked can matter as much as clustering.** If the 57 others all came from a much quieter kind of region than the foreshocks (typical early counts 2.5 to 10 times lower), a count reached the split 2 times in 100 without any scatter and 29 in 100 with 0.71, and the main stand-in 3 in 100 with 0.71. If the others were all of magnitude 6.5 or more, the first earthquake's magnitude alone reached it 9 to 65 times in 100 without scatter, and a count up to 37 in 100 in the world where counts fall most steeply with magnitude. As we read the paper (its text is ambiguous) it collected its foreshocks more widely than its others. **None of these figures says that this happened.** They say that such a choice could raise the chance this much. If the others came from a busier kind of region instead, the chance falls, to 2 in 1,000 or less.

**Would 8 new cases show a real discriminator?** Against chance, yes: the review's figures stand. Against what a plain count already does through clustering, it depends on the scatter. In an unpaired test, with the count's hit share taken at the upper limit of its largest simulated value, as the plan fixed, the chance that 8 cases show a hit share of 10 in 11 to be above the count's is 98 in 100 with no scatter, 65 with a scatter of 0.35, 44 with 0.5 and 3 with 0.71; 20 cases give 47 in 100 at 0.71. With the count at its middle value the last four are 81, 58, 17 and 73.
So 8 cases can refute the published size (4 hits or fewer exclude a hit share of 10 in 11; one or none excludes even its lower limit), and against a plain count they are enough only if sequences differ little. The test that matters, index against count on the same records, has not been simulated, and for Q itself it needs the index.

**What you have to decide.**

- **Fetch the supplement** (decision 19)? Still advised: it is the most direct way to most of the recipe. Whoever reads it may not choose rules afterwards. New from this work: it is said to list the 68 earthquakes, and their sizes and regions are what point 4 turns on.
- **May the later paper be read, and by whom?** (doi 10.1016/j.eqrea.2026.100457.) It may repeat what the supplement says. Advised: by the same person who reads the supplement, and nobody else. The fragments one reader saw are in the history of this branch (commit `4930352`) and nowhere in the tree. Because the session that wrote the two drafts saw them too, the owner may want someone else to fill the drafts' open fields on the constant, the band and the exponent.
- **Accept [ADR-0110](adr/0110-waveform-index-reading-and-null.md)?** It proposes that nothing here is called Q until the authors' own values have been repeated; that a later test compares the index with a plain count from the same records; and that "8 cases" is read as enough to refute the published size, and against a plain count enough only if sequences differ little. Advised: yes. **Decided 2027-01-02: yes.**
- **Repeat the invented study under a new plan?** Two unlucky draws in one run are a reason to. It costs minutes of computing. Advised: only if the owner wants a formal verdict on stand-ins, which would still say nothing about Q.
- **The count of unused earthquakes** (step B) still needs its own yes. Its rule and the later test are [drafted](../experiments/_drafts/waveform-index-count-rule.md) with open fields. Nothing was listed or counted.
- **Writing to the authors** for their code and their counting rules is a separate choice. Nobody has been contacted.

---

## 2. Can the index be repeated from what is published?

### 2.1 What was read

Two AI agents worked apart, with the same reading list and no sight of each other. They read the main text of the 2025 paper in its published version (one copy from a university repository, one from an archive copy of the file on [HAL](https://hal.science/hal-05773262); HAL itself and the journal's site refused both), the public envelope code (Zenodo 15460925; read, not run), Lippiello et al. (2019, *Nature Communications*; 2019, *Geosciences*) [`single-study`] and Peng et al. (2007) [`single-study`] on counting peaks. Neither computed anything. Their recipes are kept as they were returned ([A](../experiments/_waveform-null/reading/reader-a.md), [B](../experiments/_waveform-null/reading/reader-b.md)), with [the comparison](../experiments/_waveform-null/reading/comparison.md).
Neither could open Lippiello et al. (2016, *GRL*, doi 10.1002/2016GL069748) [`unverified`: abstract only] beyond its abstract. The 2025 paper credits it with the relation that turns the plateau into an expected number of aftershocks.
The paper is quoted almost nowhere here and is not in the repository.

### 2.2 The recipe as far as it is printed

- The signal is ground velocity at one station; `μ(t)` is the base-10 logarithm of its envelope. `μ_B` is its level before the earthquake, `μ_M` its maximum, `μ_L` the "plateau" it returns to.
- Printed: `n_aft ∝ 10^(−δμ)` with `δμ = (μ_M − μ_B) − 2 (μ_L − μ_B)`, and `Q = (n_obs / n_aft) × 10^(−β μ_M)` with `β = 1`. `n_obs` is the number of later peaks higher than `μ_M − 2` in the first 45 minutes, counted by hand. An earthquake is flagged when Q is at or above 0.18.
- Both readers reduced this to the same working form, each calling it a guess: `Q = n_obs × 10^(−2 (μ_L − μ_B))`, with an unknown constant in front.
- Two consequences that both readers saw without being asked. **With no counted peak Q is zero**, and the earthquake can never be flagged, so part of the result may be "there was at least one large aftershock in 45 minutes". And **Q falls as the plateau rises**: it is high when there is a large later peak and the record still returns almost to the noise. That is a contrast between large and small early aftershocks, not a measure of how active the sequence is.

### 2.3 Printed, in the supplement only, nowhere

| | Printed in the main text | Said to be in the supplement | Found nowhere in what was read |
|---|---|---|---|
| Signal | ground velocity; the data centres | station and network for each earthquake | component, unit, sampling rate, instrument response |
| Filter | nothing; the discussion calls the band unexplored | perhaps, with the envelope's definition | whether the code's 2 to 9.99 Hz was used |
| Envelope | logarithm of the envelope | its definition | smoothing |
| Windows | 45 minutes; time counted from the envelope's maximum in the figure | how the quantities are estimated | the windows for `μ_B` and `μ_L` |
| Formula | as in § 2.2 | the definition of Q | **the constant**; how `μ_L` and `μ_B` are read |
| Station | one for each earthquake, by the wording | which one; a comparison of stations | distance range, rule of choice |
| Quality | that "additional quality criteria" exist | the criteria | all of it |
| Peaks | maxima above `μ_M − 2`, counted by hand | perhaps | the rules; who counted, and whether they knew what followed |
| Threshold | 0.18 | nothing promised | how it was chosen |
| Earthquakes | magnitude 6 or more; 10 days, 50 km; 68 = 11 + 57 | the list, the values, the selection | what is done when a larger earthquake falls inside the 45 minutes |

Where the two readers had to choose, the choices move Q: the plateau rule by a factor of 10 to 100, smoothing by up to 10^4 under one pair of choices and little under another, the background level by 2 to 10, the station by several times to more than 10, the peak rules by up to 2 and between zero and not zero. The full table is § 3 of the comparison. The two agree on most guesses because both copied them from the same earlier papers; that is agreement between guesses, not evidence of the authors' choices.

### 2.4 What does not fit inside the paper

- **The curve of hits against false alarms does not match the headline.** Read off the figure by both readers separately, its steps fit about 66 other earthquakes, not 57, and it reaches 10 of 11 only at a false-alarm share near 0.12, not 0.07. That fits the earlier version with 64 others better than the published 57.
- The text gives 4 of 57 false alarms and, one sentence later, 7 of 64.
- The window is 45 minutes in the text and about 40 in a figure; "larger" and "equal or greater" both appear in the definition of a foreshock.
- 0.18 is given with the result on the same 68 earthquakes, and in the figure the line passes between points that lie close together.
- As we read it (the text is ambiguous), the foreshocks were collected more widely (pairs worldwide since 2011) than the others (three regions since 2015). One sequence supplies more than one of the 11.
- In the main text nothing is said about blinding the hand count or about any test outside the sample, and no comparison is made with a count of aftershocks or with ETAS. Whether the supplement has any of these we cannot say.
- The public code has no smoothing (the line is commented out) and no removal of the instrument response, closes gaps silently, and fixes the time step at 0.01 s whatever the channel's real sampling rate.

Printed, and confirmed: a foreshock's larger earthquake must come within **10 days and 50 km**. The published order of authors is Lippiello, Petrillo, Godano, Dal Zilio; our earlier pages had the second and third the other way round.
One later paper by other authors (doi 10.1016/j.eqrea.2026.100457) [`unverified`: not read] says it computes Q after this one.

### 2.5 Judgement

1. From the main text, the earlier papers we could open and the code, we could not write a recipe that a second person could follow to the authors' number. They could compute an index of the same form. Both readers expect it to differ from the authors' value for one earthquake by a factor of ten or more.
2. The supplement could close most gaps. It cannot close the hand count unless its rules are written out there.
3. The threshold cannot be carried over to any recipe whose constant or plateau rule differs from the authors'. A later test either uses their exact recipe with 0.18, or sets its own threshold on earthquakes that are not in the test.
4. So the review's step A ends as it said it might: "if a second person could not repeat the index from that, stop and say so." It stops here until the supplement has been read.

## 3. The null: what was simulated

The [plan](../experiments/_waveform-null/plan.md) was committed before its code and rewritten, still before any code, after two agents that had not written it attacked it ([the 24 findings and the answers](../experiments/_waveform-null/plan-review.md)).

- **A case** is one first earthquake of magnitude 6.0 to 7.4 and everything it triggers in 10 days. It is a *foreshock case* if a larger earthquake follows after the first 45 minutes, within 10 days and 50 km; an *other* if none does. Cases with a larger one inside the 45 minutes are set aside. World PG has no places, so every event there counts as within 50 km; in all worlds the indices take every event of the first 45 minutes, whatever its distance.
- **Five worlds.** GA, GB and GC are ETAS models with published parameter values (a trench zone, one global fit, eight subduction margins). PG is the generic aftershock law for subduction zones of Page et al. (2016) [`single-study`], with no cascade. CR78 is a design row of our own, not a published fit. None was fitted to early aftershocks, and all continue their law 3 to 5.5 magnitude units below where it was fitted, to give the record its small events.
- **Scatter `s`**: the first earthquake's own aftershock number is multiplied by `10^(s Z)`, `Z` standard normal, drawn for each case. Values 0, 0.35, 0.5 and 0.71. Page et al. report 0.71 for the spread between sequences. It is the one published figure we have, it is for whole 10-day sequences, and part of it is fitting noise.
  We put all of it into one factor shared by the first 45 minutes and the 10 days after, which we expect to favour clustering; other ways of placing the scatter were not tried. In the ETAS worlds the factor acts on the first earthquake's direct aftershocks and has mean 1; in PG it acts on the whole sequence and has median 1, so its mean there is 1.4, 1.9 and 3.8 at the three scatters, which is why PG's foreshock share rises with scatter. A reviewer's rerun of PG with mean 1 left `n3` unmoved and lowered `n2` about 3 times.
- **Indices.** Because we could not compute Q, six **stand-ins of the Q form** (`Qs` and five variants: another noise floor, two decay times, another plateau rule, every peak counted) built on the envelope model of the 2019 paper, all with the station's noise 5 to 6 magnitude units below the first earthquake's peak; and three **plain counts** of events in the first 45 minutes (`n2`: within 2 magnitude units of the first earthquake; `n3`: within 3; `nrec`: above a detection level that falls with time). Nothing here is a statement about Q.
- **The measure.** Draw 11 foreshock cases and 57 others from a world. The published split is *reached* if some threshold, chosen after the draw, flags at least 10 of the 11 and at most 4 of the 57. Its chance is worked out exactly for each pool. The same for 64 others and at most 7. An index unrelated to the outcome, without ties, reaches the first 3.5 × 10^−8 of the time and the second 2.3 × 10^−7.
- **"Area"** in the tables is the chance that a foreshock case has a higher value than an other (one half for an index that knows nothing). The project refuses the area under a curve as a score for a prediction claim, because it hides how rare the events are. Here it only describes two groups of invented cases, beside the hit and false-alarm shares, and no claim rests on it. The guard test carries an exemption for this one module, which the owner should see (pull request text).
- 17 cells (world and scatter), 580,000 cases, at least 800 foreshock cases a cell; 0.065 processor hours.

## 4. What the null shows

Everything in this section is description. **No verdict is given** (§ 6).

### 4.1 The main table

The largest chance of reaching the published split, over the four worlds with published values. The limits are those of the largest value recomputed in each resample, as the plan fixed. Being the largest of 12 or 24 noisy figures, the value and both limits lean upward, and the lower limit is not a lower bound; § 4.2 has each cell's own.

| Family | Scatter | Largest chance, 11 and 57 [95 % limits] | Where | Largest chance, 11 and 64 [95 % limits] | Where |
|---|---|---|---|---|---|
| Plain counts | 0 | 2.2 × 10^−6 [7.8 × 10^−7, 6 × 10^−6] | nrec in GA | 1.2 × 10^−5 [4.6 × 10^−6, 3 × 10^−5] | nrec in GA |
| Plain counts | 0.35 | 0.00048 [0.00031, 0.001] | nrec in GA | 0.0019 [0.0012, 0.0035] | nrec in GA |
| Plain counts | 0.5 | 0.0027 [0.0019, 0.0052] | n3 in GB | 0.0085 [0.0058, 0.015] | n3 in GB |
| Plain counts | 0.71 | 0.039 [0.032, 0.062] | nrec in GA | 0.092 [0.075, 0.13] | nrec in GA |
| Stand-ins of the Q form | 0 | 5.7 × 10^−7 [2.2 × 10^−7, 1.9 × 10^−6] | Qs_abs in GC | 2.3 × 10^−6 [1.1 × 10^−6, 8 × 10^−6] | Qs_abs in GC |
| Stand-ins of the Q form | 0.35 | 8.6 × 10^−6 [4 × 10^−6, 2.2 × 10^−5] | Qs_abs in GC | 4.4 × 10^−5 [2 × 10^−5, 0.0001] | Qs_abs in GC |
| Stand-ins of the Q form | 0.5 | 3 × 10^−6 [1.3 × 10^−6, 8.3 × 10^−6] | Qs_58 in GB | 2.2 × 10^−5 [9.9 × 10^−6, 5.7 × 10^−5] | Qs_58 in GB |
| Stand-ins of the Q form | 0.71 | 0.002 [0.00099, 0.0039] | Qs_abs in GC | 0.0052 [0.0028, 0.0099] | Qs_all in GC |

**No word of the plan is given.** For the record, the evidence file keeps what its rules alone would have read before the failed mark: "in between" for the counts at every scatter, at 0 only because of the two selection arms of § 4.4; for the Q form "not found in what was tried" at scatter 0, 0.35 and 0.5 and "in between" at 0.71; "reached" nowhere.
The Q form's reading would not have survived a fuller run: the arms were run for the main stand-in only, and the variant with one noise level for every station reaches 0.045 when the others are all of magnitude 6.5 or more (§ 4.4), above the rule's 0.01.

### 4.2 A plain count, world by world

The count `n3`. `nrec` is within a factor of 2.5 of it everywhere; `n2` is lower in every cell. "Area" is the chance that a foreshock case has a higher count than an other (0.5 is no skill). The 95 % limits are spreads over resampled cases.

| World, scatter | Foreshock share | Area | Hits at 7 of 64 false alarms | Chance, 11 and 57 [95 % limits] | Chance, 11 and 64 | Any table as extreme, 57 | 10 cases, 9 flagged |
|---|---|---|---|---|---|---|---|
| GA, 0 | 2.9 % | 0.61 | 16 % | 9.5 × 10^−7 [3.3 × 10^−7, 2.7 × 10^−6] | 5.4 × 10^−6 | 9.5 × 10^−7 to 2.4 × 10^−6 | 3.3 × 10^−6 |
| GA, 0.35 | 2.8 % | 0.75 | 35 % | 0.00042 [0.0002, 0.00087] | 0.0016 | 0.00042 to 0.00097 | 0.00087 |
| GA, 0.71 | 2.5 % | 0.87 | 64 % | 0.037 [0.024, 0.058] | 0.087 | 0.037 to 0.099 | 0.053 |
| GB, 0 | 2.3 % | 0.52 | 9 % | 2 × 10^−8 [4.8 × 10^−9, 7 × 10^−8] | 1.3 × 10^−7 | 2 × 10^−8 to 5.1 × 10^−8 | 9.4 × 10^−8 |
| GB, 0.35 | 2.1 % | 0.73 | 37 % | 0.00029 [0.00013, 0.00062] | 0.001 | 0.00029 to 0.00075 | 0.00064 |
| GB, 0.5 | 2.0 % | 0.79 | 46 % | 0.0027 [0.0014, 0.005] | 0.0085 | 0.0027 to 0.0064 | 0.0048 |
| GB, 0.71 | 1.9 % | 0.85 | 61 % | 0.026 [0.016, 0.042] | 0.061 | 0.026 to 0.066 | 0.038 |
| GC, 0 | 2.4 % | 0.55 | 11 % | 7.7 × 10^−8 [2 × 10^−8, 2.9 × 10^−7] | 4 × 10^−7 | 7.7 × 10^−8 to 1.8 × 10^−7 | 3.3 × 10^−7 |
| GC, 0.35 | 2.4 % | 0.71 | 33 % | 0.0002 [9 × 10^−5, 0.00045] | 0.00072 | 0.0002 to 0.0005 | 0.00046 |
| GC, 0.71 | 2.1 % | 0.84 | 64 % | 0.024 [0.015, 0.04] | 0.053 | 0.024 to 0.061 | 0.036 |
| PG, 0 | 3.7 % | 0.50 | 9 % | 2.6 × 10^−9 [5.1 × 10^−10, 1.1 × 10^−8] | 1.8 × 10^−8 | 2.6 × 10^−9 to 7.4 × 10^−9 | 1.4 × 10^−8 |
| PG, 0.35 | 4.8 % | 0.70 | 31 % | 8.3 × 10^−5 [3.5 × 10^−5, 0.00019] | 0.00035 | 8.3 × 10^−5 to 0.00022 | 0.0002 |
| PG, 0.5 | 6.1 % | 0.78 | 45 % | 0.0019 [0.00099, 0.0036] | 0.0056 | 0.0019 to 0.0052 | 0.0036 |
| PG, 0.71 | 9.2 % | 0.86 | 65 % | 0.035 [0.023, 0.054] | 0.081 | 0.035 to 0.086 | 0.05 |
| CR78, 0 | 1.5 % | 0.53 | 10 % | 3.5 × 10^−8 [9.2 × 10^−9, 1.3 × 10^−7] | 2.2 × 10^−7 | 3.5 × 10^−8 to 8.8 × 10^−8 | 1.5 × 10^−7 |
| CR78, 0.35 | 1.5 % | 0.71 | 31 % | 0.00014 [6.4 × 10^−5, 0.00032] | 0.00057 | 0.00014 to 0.00032 | 0.00033 |
| CR78, 0.71 | 1.4 % | 0.85 | 59 % | 0.02 [0.012, 0.032] | 0.05 | 0.02 to 0.051 | 0.03 |

- **Without scatter a count knows almost nothing**: areas of 0.50 to 0.61, and hits of 9 to 16 % where an index that knows nothing would have the false-alarm share itself, which ties bring to 7 to 9 % here.
- **Figures below about one in a million say only that.** They are a tail share of some 800 cases raised to about the tenth power. Of a reviewer's pools of this size in PG without scatter, 95 % lay between a thirteenth of the truth and 4.4 times it for `n2`, and between a seventh and 2.9 times for `n3`. Several are below what an index that knows nothing would give (3.5 × 10^−8), because of ties and zeros and not because of anything about clustering.
- **With scatter it knows a good deal**: at 0.71 it catches 59 to 65 % of foreshock cases at that false-alarm share. Catching 10 of 11 is still uncommon.
- The figures for PG at 0.71 come from a pool that was a high draw (§ 6): the exact figure there is 0.025, not 0.035. The same pool supplies a quarter of the foreshock cases of the region arm at 0.71 and enters the hit shares of § 5.1.
- Where the chance passes a level, read off the four scatters by straight lines in its logarithm:

| World | Count | 1 in 1,000 | 1 in 100 | 1 in 20 |
|---|---|---|---|---|
| PG | n2 | 0.57 | 0.69 in the judged pool, a high draw; by the closed form not reached | not reached |
| PG | n3 | 0.47 | 0.62 | not reached |
| PG | nrec | 0.46 | 0.61 | not reached |
| GB | n2 | 0.60 | not reached | not reached |
| GB | n3 | 0.43 | 0.62 | not reached |
| GB | nrec | 0.43 | 0.62 | not reached |

### 4.3 The stand-ins of the Q form

| World, scatter | Area, Qs | Hits at 7 of 64 false alarms, Qs | Chance, 11 and 57, Qs [95 % limits] | Largest of the six stand-ins | From a catalogue only (Qs-cat) |
|---|---|---|---|---|---|
| GA, 0 | 0.49 | 7 % | 1.9 × 10^−9 [4.3 × 10^−10, 8.4 × 10^−9] | 2.3 × 10^−7 (Qs_abs) | 2.7 × 10^−8 |
| GA, 0.35 | 0.54 | 4 % | 3.9 × 10^−10 [1 × 10^−10, 1.4 × 10^−9] | 2.4 × 10^−8 (Qs_abs) | 9.6 × 10^−9 |
| GA, 0.71 | 0.65 | 4 % | 6.7 × 10^−7 [2.4 × 10^−7, 1.9 × 10^−6] | 2.4 × 10^−6 (Qs_abs) | 6.6 × 10^−7 |
| GB, 0 | 0.48 | 8 % | 9.3 × 10^−9 [2.2 × 10^−9, 3.9 × 10^−8] | 2.1 × 10^−8 (Qs_abs) | 1.1 × 10^−9 |
| GB, 0.35 | 0.60 | 12 % | 1.1 × 10^−7 [3.6 × 10^−8, 3.6 × 10^−7] | 4.4 × 10^−6 (Qs_58) | 8.1 × 10^−6 |
| GB, 0.5 | 0.61 | 7 % | 7.6 × 10^−8 [2.5 × 10^−8, 2.2 × 10^−7] | 3 × 10^−6 (Qs_58) | 4.5 × 10^−6 |
| GB, 0.71 | 0.68 | 9 % | 1.5 × 10^−5 [6 × 10^−6, 3.6 × 10^−5] | 5.3 × 10^−5 (Qs_58) | 2.2 × 10^−5 |
| GC, 0 | 0.54 | 14 % | 3.2 × 10^−7 [9.2 × 10^−8, 1.1 × 10^−6] | 5.7 × 10^−7 (Qs_abs) | 3.2 × 10^−7 |
| GC, 0.35 | 0.58 | 12 % | 4.7 × 10^−6 [1.7 × 10^−6, 1.2 × 10^−5] | 8.6 × 10^−6 (Qs_abs) | 6.4 × 10^−6 |
| GC, 0.71 | 0.69 | 35 % | 0.0017 [0.00084, 0.0034] | 0.002 (Qs_abs) | 0.0018 |
| PG, 0 | 0.48 | 10 % | 1.8 × 10^−8 [4.5 × 10^−9, 7.2 × 10^−8] | 1.8 × 10^−8 (Qs) | 4.8 × 10^−9 |
| PG, 0.35 | 0.54 | 8 % | 1.1 × 10^−8 [3.1 × 10^−9, 3.9 × 10^−8] | 1.9 × 10^−7 (Qs_58) | 2.1 × 10^−7 |
| PG, 0.5 | 0.58 | 5 % | 4.1 × 10^−9 [1.4 × 10^−9, 1.4 × 10^−8] | 2.1 × 10^−7 (Qs_58) | 3 × 10^−7 |
| PG, 0.71 | 0.63 | 4 % | 1.6 × 10^−8 [5.3 × 10^−9, 5 × 10^−8] | 1.9 × 10^−7 (Qs_abs) | 8.4 × 10^−8 |
| CR78, 0 | 0.51 | 12 % | 4.8 × 10^−8 [1.3 × 10^−8, 1.8 × 10^−7] | 9.3 × 10^−8 (Qs_abs) | 1.9 × 10^−8 |
| CR78, 0.35 | 0.59 | 13 % | 1.5 × 10^−6 [5.7 × 10^−7, 4.3 × 10^−6] | 7.1 × 10^−6 (Qs_abs) | 3.3 × 10^−6 |
| CR78, 0.71 | 0.69 | 14 % | 0.00058 [0.00029, 0.0012] | 0.001 (Qs_abs) | 0.00066 |

The main stand-in is close to blind without scatter (areas of 0.48 to 0.54). At a scatter of 0.71 its areas are 0.63 to 0.69, and it still stays far from the split when both groups are picked alike. The variant with one noise level for every station (`Qs_abs`) does slightly better because it partly measures the first earthquake's magnitude. Building the envelope from a catalogue instead of the record (`Qs-cat`) moves the chance by up to about 75 times in single cells and never above 0.002.

**How much of this rests on where we put the noise** (added after the review; unplanned, unjudged, fresh cases, the largest scatter only). Every stand-in above has the station's noise 5 to 6 magnitude units below the first earthquake's peak, and small events continued 6 units down, which fill the plateau. With the noise nearer the peak the plateau is the noise itself, the division by it does nothing, and the stand-in is a count of visible peaks. Chance of the split at a scatter of 0.71, 11 and 57:

| Index | PG | GA | GB | GC | CR78 | Plateau is the noise | Powers of ten its values span |
|---|---|---|---|---|---|---|---|
| Qs, noise 5.5 units below the peak (as planned) | 1.2 × 10^−8 | 2.2 × 10^−6 | 2.4 × 10^−5 | 0.0019 | 0.00068 | 0 to 0 % | 2.9 to 4.0 |
| Qs, noise 5 units below the peak | 1.2 × 10^−8 | 2.2 × 10^−6 | 2.4 × 10^−5 | 0.0019 | 0.00068 | 34 to 79 % | 2.7 to 3.9 |
| Qs, noise 4.5 units below the peak | 4.7 × 10^−6 | 2.2 × 10^−6 | 0.00026 | 0.0018 | 0.00083 | 66 to 95 % | 2.0 to 3.3 |
| Qs, noise 4 units below the peak | 0.0021 | 0.0012 | 0.0052 | 0.002 | 0.002 | 86 to 99 % | 1.2 to 2.5 |
| Qs, noise 3.5 units below the peak | 0.0062 | 0.011 | 0.0062 | 0.002 | 0.002 | 96 to 100 % | 1.4 to 1.8 |
| Qs, noise 3 units below the peak | 0.0064 | 0.012 | 0.0062 | 0.002 | 0.002 | 100 to 100 % | 1.5 to 1.7 |
| the count n2, same cases | 0.0072 | 0.014 | 0.0071 | 0.0019 | 0.003 | | |
| the count n3, same cases | 0.023 | 0.039 | 0.028 | 0.026 | 0.028 | | |

Foreshock cases and others, all fresh: PG 4,981 and 22,400; GA 1,984 and 6,000; GB 1,459 and 6,000; GC 1,697 and 6,000; CR78 1,119 and 6,000.

- In PG and GA the chance moves by about six and about four powers of ten with this one choice; in GB about 260 times, in CR78 3 times, in GC not at all. The largest chance over the five worlds moves 6 times, from 0.002 to 0.012.
- At 3 to 3.5 units the stand-in does about what the count `n2` does on the same cases, and less than `n3`.
- **One clue against the pure count.** One reader reads the non-zero values in the paper's figure as spanning about five powers of ten (the other gives only its axis, 0 to about 10). A count of visible peaks spans less than two here; the stand-in as planned spans three to four. This is one agent's reading of a figure, and real stations differ in noise, so it is a clue and no more.
- Lower scatters were not run. A second reviewer's one run without scatter, in GC, stayed near 1 in a hundred million at every noise level.

### 4.4 What would make the null stronger

For the count `n3`; the chance of the split with 11 and 57.

| World, scatter | Plain | Others only M1 ≥ 6.5 | Others only M1 < 6.5 | Others matched on M1 | Early followers kept | Threshold fixed beforehand at 4 of 57 | Best threshold fixed beforehand |
|---|---|---|---|---|---|---|---|
| GA, 0 | 9.5 × 10^−7 | 0.32 | 8.2 × 10^−8 | 4.1 × 10^−8 | 1.7 × 10^−5 | 1.2 × 10^−9 | 2.9 × 10^−7 |
| GA, 0.35 | 0.00042 | 0.11 | 0.0001 | 9.1 × 10^−5 | 0.0012 | 1 × 10^−5 | 0.00015 |
| GA, 0.71 | 0.037 | 0.21 | 0.021 | 0.026 | 0.053 | 0.009 | 0.013 |
| GB, 0 | 2 × 10^−8 | 4 × 10^−5 | 1.7 × 10^−9 | 1 × 10^−8 | 3 × 10^−5 | 7.7 × 10^−13 | 1.2 × 10^−8 |
| GB, 0.35 | 0.00029 | 0.0018 | 0.00015 | 0.00024 | 0.0032 | 1.7 × 10^−5 | 8.1 × 10^−5 |
| GB, 0.5 | 0.0027 | 0.0089 | 0.0017 | 0.0027 | 0.012 | 0.00017 | 0.00094 |
| GB, 0.71 | 0.026 | 0.06 | 0.019 | 0.023 | 0.066 | 0.0057 | 0.01 |
| GC, 0 | 7.7 × 10^−8 | 6 × 10^−5 | 6.9 × 10^−9 | 2.1 × 10^−8 | 5.1 × 10^−7 | 1.6 × 10^−13 | 6.8 × 10^−8 |
| GC, 0.35 | 0.0002 | 0.0048 | 5.7 × 10^−5 | 9.2 × 10^−5 | 0.0004 | 1 × 10^−5 | 0.00011 |
| GC, 0.71 | 0.024 | 0.071 | 0.016 | 0.022 | 0.032 | 0.0047 | 0.013 |
| PG, 0 | 2.6 × 10^−9 | 2.3 × 10^−9 | 2.6 × 10^−9 | 2.4 × 10^−9 | 4 × 10^−9 | 2.3 × 10^−13 | 1.7 × 10^−9 |
| PG, 0.35 | 8.3 × 10^−5 | 5.6 × 10^−5 | 9.5 × 10^−5 | 8.4 × 10^−5 | 9.5 × 10^−5 | 3.5 × 10^−6 | 3.4 × 10^−5 |
| PG, 0.5 | 0.0019 | 0.0021 | 0.0018 | 0.002 | 0.0021 | 0.0003 | 0.00063 |
| PG, 0.71 | 0.035 | 0.03 | 0.038 | 0.035 | 0.042 | 0.0067 | 0.015 |
| CR78, 0 | 3.5 × 10^−8 | 7 × 10^−6 | 5 × 10^−9 | 2.2 × 10^−8 | 1.2 × 10^−5 | 2.1 × 10^−13 | 2.3 × 10^−8 |
| CR78, 0.35 | 0.00014 | 0.0011 | 6.3 × 10^−5 | 0.00012 | 0.00099 | 2.5 × 10^−6 | 6.4 × 10^−5 |
| CR78, 0.71 | 0.02 | 0.039 | 0.015 | 0.019 | 0.04 | 0.0037 | 0.0079 |

- **Scatter between sequences** is the main axis: from 10^−6 or less at 0 to 0.02 to 0.04 at 0.71.
- **The threshold chosen on the same earthquakes** (the plain column against the last two): at a scatter of 0.71 it multiplies the chance by 4 to 5 against a threshold set beforehand at a false-alarm share of 4 in 57, and by 2 to 3 against the best single threshold that could have been fixed beforehand. At lower scatter it multiplies by far more against the 4-in-57 threshold, on far smaller numbers, and by 1.1 to 3.6 against the best fixed one.
- **Magnitude mix.** If the others are all of magnitude 6.5 or more, the chance rises to 0.32 in GA without scatter (0.37 for `nrec`), and stays below 0.001 in the other worlds without scatter. In GA a first earthquake's aftershocks grow more slowly with its magnitude than their number above "3 units below it" falls, so large first earthquakes have low counts. The same happens more weakly in GB, GC and CR78, where large others raise far smaller chances 200 to 2,000 times; only PG is flat. Matching the others to the foreshocks on magnitude removes the effect.
  What this arm shows is what any index that follows magnitude does: 68 to 91 % of foreshock cases are below 6.5, so with such others the first earthquake's magnitude alone reaches the split 9 to 65 times in 100 without scatter, in every world (worked out after the review from the stored cases). The stand-in with one noise level for every station reaches it 4.5 times in 100 in GA without scatter and at most 1.7 in 100 elsewhere.
- **Early followers kept as foreshock cases** raises the chance by 1.2 to 2.5 times at a scatter of 0.71.
- **Missing early events** were tried in two ways: `nrec` counts only what a network would record, and `Qs-cat` builds the stand-in from those alone. Neither moved the chance by more than a factor of 2.5 against `n3` (counts) or away from "hardly ever" (Q form).
- **Fewer independent cases** (10 with at least 9 flagged, last column of § 4.2): 1.4 to 1.5 times the chance at a scatter of 0.71.
- **Regions.** Foreshock cases drawn in equal parts from the four published worlds, the others all from one:

| Scatter | Others all from | n3 [95 % limits] | nrec | Qs |
|---|---|---|---|---|
| 0 | GA | 9.8 × 10^−13 [2.6 × 10^−13, 3.1 × 10^−12] | 2.6 × 10^−12 | 2.8 × 10^−5 |
| 0 | GB | 3.4 × 10^−6 [1.8 × 10^−6, 6.1 × 10^−6] | 6.1 × 10^−6 | 1.6 × 10^−10 |
| 0 | GC | 0.021 [0.016, 0.027] | 0.013 | 1.2 × 10^−5 |
| 0 | PG | 0.00029 [0.00019, 0.00044] | 0.00018 | 1.3 × 10^−9 |
| 0.35 | GA | 3.8 × 10^−8 [1.7 × 10^−8, 8.1 × 10^−8] | 1.6 × 10^−8 | 4.2 × 10^−5 |
| 0.35 | GB | 0.00017 [0.0001, 0.00028] | 0.00045 | 5.2 × 10^−10 |
| 0.35 | GC | 0.071 [0.055, 0.089] | 0.061 | 0.00018 |
| 0.35 | PG | 0.00049 [0.0003, 0.00076] | 0.00053 | 3.7 × 10^−9 |
| 0.5 | GB | 0.0029 [0.0018, 0.0047] | 0.0042 | 3.2 × 10^−8 |
| 0.5 | PG | 0.0016 [0.00095, 0.0027] | 0.0012 | 2.6 × 10^−8 |
| 0.71 | GA | 0.002 [0.0014, 0.0031] | 0.0014 | 1.2 × 10^−5 |
| 0.71 | GB | 0.029 [0.022, 0.038] | 0.041 | 9.8 × 10^−6 |
| 0.71 | GC | 0.29 [0.25, 0.34] | 0.27 | 0.03 |
| 0.71 | PG | 0.0044 [0.003, 0.0065] | 0.005 | 5.3 × 10^−9 |

If the others all come from GC, which has few early events, a count reaches the split 2 times in 100 without scatter and 29 in 100 at 0.71, and the main stand-in 3 in 100 at 0.71 (8 in 100 against 64 others). If they come from GA a count reaches it at most 2 times in 1,000.
"Few" is a large difference: without scatter the typical other has 2 events within 3 units in GC, 5 in PG, 8 in GB and 19 in GA. Those gaps come from each world's threshold, delay constant and unfitted continuation to small events, not from a measured contrast between regions. This arm copies no real selection; it shows the size of the effect that mixing kinds of region can have.

**One free choice made knowing the outcome** enters no verdict and nothing suggests it was made. It shows the room that one unblinded choice leaves: the noise floor is picked among three values, for each case, in the direction that helps.

| World, scatter | Qs as planned | Qs with the floor chosen knowing the outcome [95 % limits] |
|---|---|---|
| GA, 0 | 1.9 × 10^−9 | 0.13 [0.091, 0.18] |
| GA, 0.35 | 3.9 × 10^−10 | 0.18 [0.13, 0.25] |
| GA, 0.71 | 6.7 × 10^−7 | 0.27 [0.2, 0.35] |
| GB, 0 | 9.3 × 10^−9 | 0.004 [0.002, 0.0073] |
| GB, 0.35 | 1.1 × 10^−7 | 0.083 [0.054, 0.12] |
| GB, 0.5 | 7.6 × 10^−8 | 0.14 [0.093, 0.19] |
| GB, 0.71 | 1.5 × 10^−5 | 0.16 [0.12, 0.23] |
| GC, 0 | 3.2 × 10^−7 | 2 × 10^−5 [6.5 × 10^−6, 5.6 × 10^−5] |
| GC, 0.35 | 4.7 × 10^−6 | 0.00045 [0.00019, 0.00098] |
| GC, 0.71 | 0.0017 | 0.0088 [0.0048, 0.016] |
| PG, 0 | 1.8 × 10^−8 | 0.00024 [9.7 × 10^−5, 0.00056] |
| PG, 0.35 | 1.1 × 10^−8 | 0.016 [0.0091, 0.026] |
| PG, 0.5 | 4.1 × 10^−9 | 0.13 [0.085, 0.18] |
| PG, 0.71 | 1.6 × 10^−8 | 0.37 [0.29, 0.45] |
| CR78, 0 | 4.8 × 10^−8 | 0.00023 [8.8 × 10^−5, 0.00057] |
| CR78, 0.35 | 1.5 × 10^−6 | 0.0036 [0.0018, 0.0069] |
| CR78, 0.71 | 0.00058 | 0.049 [0.031, 0.077] |

## 5. What 8 new cases can show

### 5.1 Against what clustering alone gives

The later test would have a threshold fixed beforehand, `n` new foreshock cases and `10 n` comparison earthquakes. The column "hit share clustering alone may reach" is the upper 95 % limit, largest over worlds, of the share of foreshock cases that the named index flags at a false-alarm share of 7 in 64. The test asks whether the index's hit share is above that. Powers are for a one-sided level of 0.025 and a false-alarm share of 7 in 64.

| Family | Scatter | Hit share clustering alone may reach (index) | 8 cases, true share 10 of 11 | 8 cases, 0.587 | 8 cases, one half | 8 cases, 0.3 | 20 cases, 10 of 11 | 8 cases, false-alarm share known, 10 of 11 |
|---|---|---|---|---|---|---|---|---|
| Plain counts | 0 | 0.22 (nrec) | 98 % | 42 % | 26 % | 4 % | 100 % | 100 % |
| Plain counts | 0.35 | 0.41 (nrec) | 65 % | 6 % | 3 % | 0 % | 100 % | 84 % |
| Plain counts | 0.5 | 0.51 (n3) | 44 % | 2 % | 1 % | 0 % | 95 % | 47 % |
| Plain counts | 0.71 | 0.69 (nrec) | 3 % | 0 % | 0 % | 0 % | 47 % | 0 % |
| Stand-ins of the Q form | 0 | 0.21 (Qs_abs) | 98 % | 42 % | 26 % | 4 % | 100 % | 100 % |
| Stand-ins of the Q form | 0.35 | 0.26 (Qs_58) | 94 % | 30 % | 17 % | 2 % | 100 % | 97 % |
| Stand-ins of the Q form | 0.5 | 0.22 (Qs_58) | 97 % | 39 % | 23 % | 3 % | 100 % | 100 % |
| Stand-ins of the Q form | 0.71 | 0.54 (Qs_58) | 31 % | 1 % | 0 % | 0 % | 90 % | 47 % |

The plan took the count's hit share at the upper limit of its largest value over worlds, which is the hardest reading and, at a scatter of 0.71, leans on the high draw of PG (§ 6). The power steps sharply with that share, so here it is for a plain count with two other readings (worked out after the review; at 0.5 the "middle world" is the middle of only two):

| Scatter | Count's hit share: upper limit (as planned) | 8 cases | 20 cases | Largest simulated | 8 cases | 20 cases | Middle world | 8 cases | 20 cases | Real size of the test |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 0.22 | 98 % | 100 % | 0.19 | 99 % | 100 % | 0.10 | 100 % | 100 % | 0.009 to 0.011 |
| 0.35 | 0.41 | 65 % | 100 % | 0.36 | 77 % | 100 % | 0.35 | 81 % | 100 % | 0.008 to 0.011 |
| 0.5 | 0.51 | 44 % | 95 % | 0.46 | 57 % | 98 % | 0.45 | 58 % | 98 % | 0.008 to 0.010 |
| 0.71 | 0.69 | 3 % | 47 % | 0.65 | 10 % | 62 % | 0.61 | 17 % | 73 % | 0.003 to 0.009 |

- With no scatter, 8 cases are enough for the published size. At 0.35 they give 65 to 81 %, at 0.5 44 to 58 %, and at 0.71 3 to 17 %, by how the count's hit share is taken.
- A real effect of half the published size is missed most of the time at every scatter.
- The test is cautious: its real size is 0.003 to 0.011 where 0.025 is allowed. Its null is stated as an odds ratio, which is "a hit share no higher than the count's" only if the comparisons' false-alarm share is 7 in 64.
- This is arithmetic on simulated shares. It is not the comparison the later test would make, which is between the index and a count **from the same records**; that paired test may be much sharper or no sharper. It has not been simulated, though it could be for a stand-in, and for Q itself it needs the index.

### 5.2 The review's marks, checked against the best recipe

The review proposed: 8 or more usable cases, offer a locked test; 3 to 7, publish the count; fewer than 3, close the line. Its "why 8" figures are against chance, and as arithmetic they stand: 8 cases with 80 comparisons find the published effect almost surely, find a hit share of one half 59 to 74 % of the time, and one hit or none in 8 puts the hit share below 0.53, under the lower limit of the published 10 in 11 (0.59). A hit share of 10 in 11 itself is excluded by 4 hits or fewer of 8.

Against the recipe as it can now be written, four things change what 8 cases buy:

1. **The threshold.** 0.18 belongs to the authors' constant. Unless their values are first repeated (step 0 of the [draft test](../experiments/_drafts/waveform-index-locked-test.md)), the test must set its own threshold on other earthquakes, and those cannot be the 8.
2. **Q is zero without a counted peak.** Many comparison earthquakes will have no peak, so a test of "more than a plain count" is made among fewer earthquakes than 8 and 80. Its power is not worked out; it depends on records nobody has opened.
3. **The comparison is not chance.** § 5.1: if sequences differ much, a count alone catches half of the foreshock cases or more, and in the unpaired test 8 cases seldom tell 10 in 11 from that.
4. **The hand count.** A locked test needs peaks counted by a program, or by two people who do not know the outcome. Either is a different index from the authors' until step 0 shows otherwise.

So the marks for the **count** can stay: it costs little and decides whether a test is possible at all. What changes is the sentence after "8 or more". It should read: enough to refute the published size; against a plain count, enough only if sequences differ little, and not worked out for the paired test. The usability rule of the draft (a station listed in an inventory, decided without the outcome) and the rule of one case for each sequence hold against everything the recipe says; the paper's own quality rules are in the supplement.

## 6. The marks, and what went differently

| Mark | What it asks | Result |
|---|---|---|
| K1 | a second program, by another agent from the plan alone, gets the same labels, counts and index values on stored cases | passed: 850 cases, all identical |
| K2 | the simulated numbers of aftershocks, of small events and of second-generation events match their formulas in every cell | passed |
| K3, K4 | a cell's foreshock share is between 1 % and 15 %, with at least 300 foreshock cases | every cell usable |
| K5 | the formula for the chance of the split equals a count over every selection, and drawn selections | passed |
| K6 | the second program recounts every figure of the tables from the stored cases | passed: 9,441 figures |
| K7 | in world PG the share, the hits and the chance of the split agree with a closed form worked out by the second program | **failed**: 2 of 24 |

**K7 failed, so there is no verdict.** The eight comparisons of the chance:

| Scatter | Count | Closed form | Simulated [95 % limits] | |
|---|---|---|---|---|
| 0 | n2 | 3.2 × 10^−10 | 9 × 10^−12 [1.5 × 10^−12, 7.3 × 10^−11] | **failed** |
| 0 | n3 | 6.5 × 10^−9 | 2.6 × 10^−9 [5.1 × 10^−10, 1.1 × 10^−8] | passed |
| 0.35 | n2 | 4.5 × 10^−6 | 3.3 × 10^−6 [1.1 × 10^−6, 9.2 × 10^−6] | passed |
| 0.35 | n3 | 0.00011 | 8.3 × 10^−5 [3.5 × 10^−5, 0.00019] | passed |
| 0.5 | n2 | 0.00022 | 0.00023 [0.00011, 0.00048] | passed |
| 0.5 | n3 | 0.0022 | 0.0019 [0.00099, 0.0036] | passed |
| 0.71 | n2 | 0.0079 | 0.015 [0.0088, 0.024] | **failed** |
| 0.71 | n3 | 0.025 | 0.035 [0.023, 0.054] | passed |

Both misses are for the count `n2`, and both look like draws in the tail, not errors.

- *Without scatter the judged pool is low.* Fresh cases from our own generator (unjudged) give 1.5 × 10^−10 where the closed form has 3.2 × 10^−10, and the middle 95 % of forty pools of 900 foreshock cases drawn from them runs from 1.5 × 10^−11 to 4.8 × 10^−10, above the judged 9 × 10^−12. (The forty pools overlap, being drawn from one set of 4,355, so their spread is somewhat too narrow.)
- *At scatter 0.71 the judged pool is high.* 120,000 fresh cases give 0.0085 for `n2` and 0.026 for `n3`, against closed forms of 0.0079 and 0.025; the middle 95 % of forty such pools runs from 0.0054 to 0.012, below the judged 0.015. The judged figures for `n2` and `n3` in PG at 0.71 are too high by about 1.9 and 1.4 times.
- *Two reviewers rebuilt world PG from the plan alone.* Their simulators, the closed form and ours agree. By their estimates, which differ, pools as far out as these two come up about 1 time in 150 to 700 each. One found that with everything right a cell of PG, with its two comparisons of the chance, fails at least one of them in 8 to 14 % of pools, so that a failure somewhere in the four cells had a chance of about 1 in 3 and failures in two cells about 1 in 20. Their work is not committed.
- We first wrote that the comparison without scatter was badly made, because it asks 800 cases about a chance of a few in ten thousand million. The reviewers showed that it usually passes all the same. So: two unlucky draws in one run.

The failed mark is not repaired, as the plan says. Two tail draws in one run are uncommon enough to be a reason for a repeat under a new plan; the figures above would be expected to change little, except PG at 0.71.

**The limits.** One reviewer measured, in world PG where the truth is known, how the 95 % limits of the tables behave: they covered the truth in 92 to 97 % of pools, and when they missed the truth was usually above the upper limit (in 3 to 7 % of pools against a nominal 2.5 %), most at the smallest chances. Our notes first said the limits lean upward; that was wrong.

Other differences from the plan are in [the notes after the run](../experiments/_waveform-null/notes-after-the-run.md): less kept on disk, the stored cases in one file a cell, one sentence of mark K5 that holds only for an endless pool, and five parts instead of four in one event. What the three reviewers of the result found, and what was done about each finding, is in [result-review.md](../experiments/_waveform-null/result-review.md).

## 7. What this does not say

- **Whether Q works.** A world without precursors cannot show a precursor, and the index was not computed for any earthquake, real or invented.
- **What Q would be in these worlds.** The stand-ins share its printed form. They differ from it by a constant, by the plateau rule, by a real station's noise and path, and by a person counting peaks. Whether a stand-in behaves like a count or is nearly blind to clustering turns on how far the noise lies below the first earthquake's peak (§ 4.3), so neither behaviour can be claimed for Q.
- **Whether real sequences look like these worlds in their first 45 minutes.** No world was fitted to early aftershocks. Relative size is taken as the difference of magnitudes, though high-frequency amplitude grows more slowly for large earthquakes.
- **How much real sequences differ in productivity** in their first 45 minutes. The answer turns on that number and it is not measured here. 0.71 is one published figure, for whole sequences, and includes fitting noise; sequences may also differ in how fast they start, which would add to it.
- **Anything about a first earthquake inside an active sequence**, where every case here starts from silence; or about two cases that share a sequence.
- **The selection of the 68.** We copied its sizes, not its regions, years or rejected cases, which we do not know. The selection arms are invented.
- No seismologist has read this. Brief 3 of [the expert questions](expert-questions/3-seismologist-waveform-index.md) asks the questions an expert could settle.

## 8. Files

| | |
|---|---|
| Plan, its review, the shared formats | [plan.md](../experiments/_waveform-null/plan.md), [plan-review.md](../experiments/_waveform-null/plan-review.md), [formats.md](../experiments/_waveform-null/formats.md) |
| The two recipes and their comparison | [reading/](../experiments/_waveform-null/reading/) |
| Programs | `src/rupture/pipelines/waveform_null.py`, `waveform_null_judge.py`; the slow reference [check_reference.py](../experiments/_waveform-null/check_reference.py) |
| Evidence | [waveform_null.json](evidence/waveform_null.json); the stored cases `experiments/_waveform-null/cases.npz`; marks in `check.json`, `reference.json`, `recount.json` beside it |
| Unjudged, after the run and after the review | [k7-diagnostic.json](../experiments/_waveform-null/k7-diagnostic.json), [after-review.json](../experiments/_waveform-null/after-review.json), each with its script; [result-review.md](../experiments/_waveform-null/result-review.md) |
| Test that holds this page to the evidence | `tests/unit/pipelines/test_waveform_null_evidence.py` |
| Drafts, with open fields | [count rule](../experiments/_drafts/waveform-index-count-rule.md), [locked test](../experiments/_drafts/waveform-index-locked-test.md) |

To repeat the run: `python -m rupture.pipelines.waveform_null run --work DIR` until it exits 0, then `check`, the reference's `k1` on each stored file, and `python -m rupture.pipelines.waveform_null_judge`; [result-review.md](../experiments/_waveform-null/result-review.md) gives the commands in order. About 10 minutes on one processor and 0.8 GB of disk.
