# Plan: what does the foreshock traffic light say when there is no signal?

Written 2027-01-01, before any code of this experiment, and rewritten the same day after two agents that had not written it attacked the first draft ([plan-review.md](plan-review.md)). **SYNTHETIC throughout.** Inputs: published parameter values as § 2 of the [waveform null's plan](../_waveform-null/plan.md) records them; the completeness curves of [COMPLETENESS_CURVE](../../docs/COMPLETENESS_CURVE.md); the printed counts of one published table. No earthquake row is read, fitted or scored, no dataset is downloaded, nothing is registered. What the sources say the procedure is, and where they are silent or disagree, is in [reading/comparison.md](reading/comparison.md). Names and file layouts that two programs must share are in [formats.md](formats.md).

## 1. The question

Gulia & Wiemer (2019) [`contested`] say that after an earthquake of magnitude 6 or more the b-value of the following events, compared with the b-value before, tells whether a larger earthquake is still to come: 10 % or more below is "red", 10 % or more above is "green", between is "yellow". They report 95 % right. Dascher-Cousineau, Lay & Brodsky (2020) [`single-study`] found the colour sensitive to choices the method leaves to the analyst; the authors' comment and the reply did not settle it.

**In catalogues where every magnitude is drawn from one fixed law, with no knowledge of what comes next, how often does the published procedure say red before a larger event and green after a mainshock? And how many new sequences would separate the claim from that?**

## 2. What is known before any run

**The published table**, counts only:

| Rows | Red | Yellow | Green |
|---|---|---|---|
| First events that a larger one followed (2) | 2 | 0 | 0 |
| Events that none followed (27; two of them are the larger events of the two rows above) | 1 | 8 | 18 |

- 58 sequences were candidates; 29 rows have a value. Yellow is neutral, so the accuracy is (2 + 18) of 21 = **0.952**. With yellow counted as not recognised it is 20 of 29 = 0.69.
- The rule "every sequence is a mainshock", which knows nothing, scores 19 of 21 = **0.905** on the same rows, and 27 of 29 = 0.93 with yellow rows counted. So the method is ahead **by one row in plain accuracy**. That rule never warns and finds neither foreshock row: in **balanced accuracy** (the mean of the share of foreshock rows called red and the share of mainshock rows called green) the method has 0.974 and the rule 0.5. With yellow counted as not recognised the method has 0.83.
- Against chance the table is unlikely: 2 of 2 among 3 red rows is p = 0.014 on the 21 coloured rows and 0.007 on all 29, **if the rule had been fixed beforehand**. The two red rows are the two case studies on which the same paper builds the hypothesis, and it calls the 10 % chosen "somewhat arbitrarily". The rows are not independent either: two of the 27 are the second events of the same two sequences.
- One yellow row of the printed table carries the mark of a foreshock row; the table file in the authors' archive does not have it, so it is probably a slip. If it were one, balanced accuracy with yellow counted as not recognised would be ½(2/3 + 18/26) = 0.68. Two offshore rows are shown and left out of the statistics. The paper's own expectation is that more than 80 % of sequences are green.
- **What "a larger one followed" means is printed nowhere.** The two foreshock rows were followed after 28 hours and after 67 days, about 20 km away. One green row of 1992 is, from the readers' memory and not checked against a source here, an earthquake that a larger one followed about two months later and about 30 km away. By the rule this plan uses (100 days, 50 km) it would be a third foreshock row, green, and the table would score 19 of 21, the same as the rule that knows nothing. We do not rest anything on it; it shows that the table depends on a definition the paper does not give.

**Noise alone.** With constant b, complete data and a known cut, the ratio of two b estimates follows an F distribution with twice the two counts as its degrees of freedom. So the share of colours from noise is arithmetic (the statistics reviewer's figures):

| Events above the cut, period | Reference | Red | Green |
|---|---|---|---|
| 50 | 158 | 0.25 | 0.29 |
| 100 | 158 | 0.20 | 0.23 |
| 252 | 158 | 0.15 | 0.17 |
| 252 | 2,000 | 0.05 | 0.08 |
| 1,000 | 2,000 | 0.003 | 0.007 |

158 and 252 are about what windows of 250 and 400 events leave above their cut. **At the method's own minimum sizes noise colours a third of the rows, green a little more often than red.** A verdict on a table probability would therefore be decided by how many events the simulated sequences have. So every share below is also given by the number of events, the plain world W1 is the reference for "what a fault adds", and no verdict rests on sequences smaller than the method's window.

**The peak.** The authors' program for the two case studies, as two readers read it without running it (comparison.md), takes for the period between the two events one b over all its events, and for the event after a foreshock the **largest** value of its series of windows, a series that starts with windows of 50 events. The largest of many noisy values lies above their mean. Whether the 25 other mainshock rows were made that way no source says. Both readings are run.

## 3. The worlds

### 3.1 Time and size: the skeleton

A **case** is one first earthquake of magnitude `M1` at time 0, from silence, and everything it triggers in 200 days. `M1` is 6.0, 6.1, …, 7.4 with probabilities proportional to `exp(−β M1)`.

Three ETAS worlds with published parameter values, exactly as § 2 of the waveform-null plan defines them (rows GA, GB, GC: the delay law, the constants in the simulator's terms, magnitudes continuous between `m0` and `m_top`), with scatter 0. Events of magnitude at least `m0` (5.0, 5.1, 5.5) are drawn by the batched simulator of ADR-0083. They are the **skeleton**: each has a time, a magnitude and a distance from the first earthquake.

**Small events.** Every skeleton event `j`, the first included, gets a Poisson number of small events with mean

    φ · G0 · exp(α (m_j − m0)) · (exp(β (m0 − 0.95)) − 1) / (1 − exp(−β (m_top − m0))) · Ω(200 d − t_j)

with delays from the delay law cut off at day 200 and magnitudes of density proportional to `exp(−β m)` between 0.95 and `m0`. They trigger nothing and have no place. This continues each law below its threshold with the same exponents, so that all magnitudes of a case follow one law with one b (1.17 in GA, 1.0 in GB and GC). It is an extrapolation by 4 to 4.5 units that no fit supports.

**The box share `φ`.** Continued this way, a magnitude 6.0 has about 44,000 (GA), 5,600 (GB) or 7,600 (GC) direct small events in 200 days, and the procedure looks only inside a box a few kilometres wide. The sources print counts for few sequences. Each case draws `φ` log-uniform between 0.01 and 1. Skeleton events other than the judged ones enter a sample with probability `φ` too, so that a box holds one law. `φ` is a device to fill every size class. **The shares over all cases depend on it and are description only; what is judged is stated by the number of events** (§ 5).

**Labels**, from the skeleton alone. "Larger" means magnitude at least 0.05 above.
- *Follower* `M2` at time `t2`: the first event larger than `M1` within 100 days and 50 km. The two published gaps are 28 hours and 67 days.
- **F case**: it has a follower. **A case**: no event larger than `M1` within 100 days at any distance. *Far*: a larger event within 100 days, but only beyond 50 km; set aside and counted.
- *Chain*: an F case with an event larger than `M2` within 100 days after `t2`. Its first row is kept, its second set aside.
- **Gap classes** of F rows: under 12 hours; 12 hours to 3 days; 3 to 10 days; 10 to 100 days.
- **Rows.** F: the first event of an F case, judged on the events between the two. B: the follower of an F case that is no chain, judged on the events after it. A: the first event of an A case. The paper counts B rows with A rows as "none followed"; **M** means A and B together, 25 to 2.
- **Placebo rows, P.** Each judged A case is paired with a judged F case of the same `M1` and is also judged as if it were an F row, over the period that ends at its partner's gap. A P row has the window of a foreshock row and nothing coming. F against P shows what the label adds; P against A shows what the short early window adds.

No planting and no reweighting: an F case is one only because the drawn magnitudes happened to include a larger one. Judged A cases are chosen to have the `M1` of the F cases (formats.md § 3).

**No geometry.** The worlds have no fault planes. The box of an event holds share `φ` of its case. What the 3 km box, the choice of plane and the start date do is not simulated.

**Background.** Each judged event gets its own background sample from before the sequence: `n_bg` magnitudes from the world's law, in random order, `n_bg` log-uniform between 150 and 5,000 (our choice; the sources show boxes from under 250 to about 1,300 events, and the larger sizes make the reference quieter than a real one). A **regional pool** of 2,000 more stands for "the nearest events" when the box has too few. Rows on the pool are reported apart from rows on their own box.

### 3.2 What the catalogue shows

Reported magnitudes are rounded to the nearest 0.1 (halves up), and events that round below 1.0 are dropped, in every world.

| World | What is recorded | Source |
|---|---|---|
| **W1** complete | every event, true magnitude | the plain null and the reference for the others |
| **W2a** early aftershocks missing, declared curve | an event of true magnitude `m` at time `t` is recorded with probability `min(q(m), min_j s_j(m, t))`: `q(m) = Φ((m − 1.5 + 0.4)/0.2)` for the quiet network; `s_j = Φ((m − c_j(t) + 2σ)/σ)` with `c_j(t) = m_j − 4.5 − 0.75 log10((t − t_j)/day)` for every skeleton event `j` of 5.0 and more before `t`. The background sees `q` only | the curve of Helmstetter et al. (2006), which the 2018 paper itself uses; the width `σ = 0.2` is ours |
| **W2b** the same, fitted curve | `c_j(t) = m_j − 3.6 − 1.25 log10(…)`, `σ = 0.65` | fitted in COMPLETENESS_CURVE to a Californian list of magnitude 2.5 and more; used here below that range. **Harsher than the disturbance the authors report** (12 hours after a 7.1 its level is 3.9, W2a's 2.6; the sources record rises of 0.5 to 2 above a background near 1.5) |
| **W3** magnitude error | W1, reported = true + 0.1 Z; events reported below 1.5 are not listed | rounding and error; sizes ours |
| **W4a**, **W4b** a mix of b in space | W1, but every box has 4 patches with `b_k = b · exp(s Z_k)`, `s` = 0.1 and 0.2; background events fall in patch `k` with weights `u`, events after the earthquake with weights `v`, both Dirichlet(1,1,1,1) and independent; small events and background take their magnitude from their patch's law; the pool has one more draw `b · exp(s Z)`; the follower's box draws all anew. Nothing changes in time | **our construction, no published value.** It assumes that background and aftershocks fill unrelated parts of one box, and adds a spread of about 0.55 `s` to the logarithm of the ratio: 5.5 % and 11 %. W4b would colour about a third of rows by that alone |
| **W5** all together | W2b, error 0.1 Z, patches with `s = 0.1` | |
| **W6a** a magnitude scale that bends | W1, but reported = true where true is 2.0 or more, and `2.0 − 1.5 (2.0 − true)` below | Staudenmaier et al. (2018, GRL, doi 10.1029/2018GL078316) [`single-study`; seen in a search summary only, not read]: local magnitude against moment magnitude about 1.5 to 1 for small events, the frequency law in local magnitude bent near 2. Size and place of the bend here are ours |
| **W6b** bend and missing events | W2a with the bend of W6a | the procedure cuts the period higher than the background; a bent scale turns a higher cut into a higher b |
| **PC** positive control | W1 with the published changes planted: small events between `M1` and `M2` of an F case have b × 0.85; small events after the first earthquake of an A case and after the follower of an F case have b × 1.20 | −17 % and −12 % in the two case studies; +20 % the published average |
| **PC2** | W2a with the same planted changes | what the claim looks like in an incomplete catalogue |

W4 and W5 have a b that does not change in time but differs between patches; the others have one b. Skeleton events keep their drawn magnitudes in every world. Only events of magnitude 5 and more blind the network, which makes W2 milder than a real sequence in that respect.
All eleven are evaluated on the **same** simulated cases, with stored random marks, so two programs can agree and worlds can be compared case by case.

### 3.3 Which way the simplifications push

| Likely to add colour a real catalogue would not show | Likely to hide colour a real one would show | Unknown |
|---|---|---|
| fixed blind times for every magnitude; W4's unrelated weights; W2b below magnitude 2.5 | only events of 5 and more blind the network; small events trigger nothing, so a run of larger small events cannot lead to the follower; every case starts from silence; W1's perfect floor; a background up to 5,000 events | a law continued 4 units below its fit; no geometry |

Not run: a b on the fault that is permanently higher than around it (the published observation under another name); networks that change over decades; a real-time list against a final one; **selection by b**. On the last: where b differs between places, a place with lower b is more likely to produce the larger event, so foreshock cases sit in low-b places (roughly 3 % lower for `s = 0.1` and 13 % for `s = 0.2` at `M1` 1.5 above the threshold). It shows only where the reference comes from outside the box. Here labels come from one b, so W4 does not contain it (§ 10).

## 4. The procedure, and the choices the sources leave open

One **row** has a background sample and the events of its period in order of time.

1. **Blind time.** Events before the blind time ends are removed. The period of an F or P row ends at the follower's time (its partner's gap); of an M row at `P` days after its event.
2. **Pre-cut.** `m*` of a sample is its fullest 0.1 bin (the lowest, if tied). The background is cut at its own `m*`. The period is cut at its own `m*` (`same`) or at `m* + 0.2` (`plus`). The Comment and the Reply both describe the program as cutting the period 0.2 higher than the background, relative to one overall value; taking each sample's own fullest bin is our stand-in, and for the period after the second event the program has a number set by hand, which the careful variant below stands in for.
3. **Completeness and b of a sample.** `Mc = m* + margin`; if at least 50 events are at or above it, `b = log10(e) / (mean − Mc + 0.05)` over those, else none.
4. **Reference.** If at least `Npre` background events remain after the pre-cut: windows of `Npre` consecutive events, each by step 3. `text`: the median of the full windows (the Methods). `program`: the mean, rounded to 0.1, of a series that starts with the first 50 events and grows to `Npre` before it slides (the program as read). Otherwise: the first `Npre` events of the regional pool that pass the pool's own pre-cut, as one sample. No reference, no value.
5. **The value.** `all`: step 3 on all events of the period after the pre-cut. Windows of `Npost`: `mean`, `median`, `first`, and `max`, the largest; `maxg`, the largest of a series that starts with the first 50 events and grows to `Npost` (the program as read). The row's value is the ratio to the reference. Under the `program` reference the value is rounded to 0.01 first.
6. **Colour.** Green at a ratio of 1.10 or more, red at 0.90 or less, yellow between (`text`); strictly above and below (`program`). A row without a value is **not usable**, with its reason (no reference; nothing left after the blind time; too few events; not linear).
7. **Size.** Each row carries the number of events its period keeps after the pre-cut: under one window (`Npost`), one window to 1,999, 2,000 and more. The program as read gives a value from 50 events on. The two published foreshock rows have about 560 and 1,070 events above their cut, by their printed errors. **Words (§ 9) are given for rows with at least one full window**; smaller rows are shown beside them.

**Open choices**, run in full combination:

| Choice | Values | From |
|---|---|---|
| Blind time after a first event (F and P rows) | 1 h; 12 h; 3 d; the rule | the paper's text (1 hour; the program as read has 0.05 days); the 2020 application; the first case study; the 2018 paper |
| Blind time after a mainshock (M rows) | 1 d; 2 d; 5 d; the rule | text and program (they differ for one case: 1 day, 2 days); the top of the range the 2020 critique sampled; the 2018 paper |
| Margin | 0.2; 0.4 | the Methods; the maps and the critique |
| `Npre`, `Npost` | (250, 400); (150, 250) | the Methods and their stated ranges |
| Pre-cut of the period | `plus`; `same` | Comment and Reply; the Methods' text |
| Reference (with rounding and limits, step 6) | `text`; `program` | the Methods; the program as read |
| Period after a mainshock `P` (M rows) | 60 days; 30 days | silent. The paper analyses two years; 60 days is the nearest we run |
| The value | `all`; `mean`; `median`; `first`; `max`; `maxg` | silent for the table; the program as read has `all` between two events and `maxg` after the second; the 2020 critique used `median` |

The rule: blind until `m_event − 4.5 − 0.75 log10(t/day)` has fallen to the background's `m*` plus 0.2 (`plus`) or plus 0 (`same`). It was written for mainshocks and long periods; here it leaves nothing above about magnitude 7.

**Three named settings**, K, R and A, take their blind times from the three published applications: (1 h, 2 d), (12 h, 2 d), (3 d, 1 d). Everything else in them is margin 0.2, (250, 400), `plus`, 60 days, in two **readings**: *the program's* (reference `program`; value `all` for F and P rows and `maxg` for M rows) and *the text's* (reference `text`; value `all` for F and P rows and `mean` for M rows, with `median`, `all` and `max` beside it). Only the blind times are published as such; each was chosen by an analyst for one sequence and one network, two of them together with a cut set by hand. The rest is our reading.

Each named setting is run in four **variants**:
- *plain*, as above;
- *check*: with the linearity check. A sample is linear if the standard deviation of the b values at cut-offs `Mc`, `Mc + 0.1`, … (as long as 50 events remain; at least five of them) is no more than the largest of their Shi & Bolt errors; a sample that is not gives no b. The 2018 paper prints the condition the other way round; the program has it this way. How often it removes a sample is reported, and said if it is almost never;
- *careful*: the analyst the authors describe, who looks at the data. The period is cut at the larger of its own cut and the world's true completeness level at the end of the blind time (the highest `c_j` there, rounded up to 0.1). This analyst knows the curve, which no real one does, and does not know the label;
- *careful and check*.

**Reading in real time** (for § 6): only first events, judged at a fixed time after them whatever comes later. Blind time 1 h or 12 h; read at 1, 3 and 10 days; margin 0.2 or 0.4; (250, 400); `plus`; reference `text`; value `all` or `last` (the latest full window). F rows are F cases whose follower comes after the reading time; M rows are A cases.

**Largest and smallest effect of choosing by row** (arm X; in no summary and no verdict): with everything else as in the named settings, the blind time alone is chosen for each row among the four, once in the way kindest to the method (red for F rows if any gives red, green for M rows if any gives green) and once in the way least kind. Nothing suggests either was done. The two ends show how much room the one published expert choice leaves.

## 5. What is reported

For each skeleton world and catalogue world:

1. **Shares** red, yellow, green and not usable, by reason, for F rows (by gap class), P, A and B rows: for the named settings in their four variants, and for every combination of the grid.
2. **By size**: the same for the named settings by size class (step 7) and by reference (own box; pool), with the F-distribution value of § 2 beside the pool rows of W1.
3. **What a fault adds**: each share minus the same share in W1, on the same cases. **What the label adds**: F minus P, by gap class. **What the window adds**: P minus A.
4. **The published table against the null's**: the table of § 2 beside the null's expected one of the same shape; its accuracy the paper's way as a ratio of expected counts, `(2 r_F + 27 g_M) / (2 (r_F + g_F) + 27 (g_M + r_M))`; balanced accuracy `½ (r_F/(r_F + g_F) + g_M/(g_M + r_M))`; both with yellow counted as not recognised; the know-nothing rule beside them.
5. **How often the null gives a table like the published one.**
   - `P_F`: two foreshock rows both red, one with a gap of 12 hours to 3 days under setting K and one with a gap of 10 to 100 days under setting A, as the two published rows were. Beside it `P_F` for two rows of any gap under each setting.
   - `P_M`: of 25 A rows and 2 B rows, at least 18 green and at most 1 red; for blind times of 1 and 2 days, in both readings and for the values beside them.
   - `P_table = P_F · P_M`, the rows taken as independent; the dependence of an F row and its B row is reported beside it.
   - The same three numbers in **PC and PC2**, so that "constant b gives the table this often" always stands beside "the published effect gives it this often".
6. **Limits**: 1,000 resamples of the judged cases, one draw of cases for all worlds, settings and rows together; 95 % limits are the 2.5 and 97.5 percentiles of the statistic itself. They cover sampling only, not the choice of `φ` and `n_bg`.
7. **Ranges over the open choices**: smallest, median and largest of the red share of F rows and of the green and red shares of M rows over the grid, with the number of combinations that had enough rows, and which never had. Description, without limits and without a word.

## 6. Sizes for a future test

A real-time user reads the colour at a fixed time and cannot wait for the outcome. So the sizes are for a comparison of the share of red among first events that a larger one later followed with the share among those that none followed, both read by one rule fixed beforehand.

- For each real-time rule and world: the null's odds ratio of red between F and M rows with its limits, and the number of M rows for each F row at that reading time.
- **Test**: the exact conditional test that the odds ratio is at most `ψ0`, one-sided at 0.025, on `n` new F rows and `k n` M rows, with `k` = 19, and 30 beside it.
- **Power** for a true red share among F rows of 0.9, 0.75 and 0.5 (the exact lower limit of 2 of 2 is 0.16; the grid stops at 0.5) and a false-alarm share of 0.04 (the published 1 of 27), 0.10 and 0.20, on a fixed grid of `ψ0`: 1, 2, 3, 5, 10. Reported: the smallest `n` up to 200 with power at least 0.80, and where each world's odds ratio lies on that grid. No "largest over worlds" is taken.
- **The mainshock side**: the smallest number of M rows that shows a green share of 0.46, 18/27 and 0.80 (the lower limit of the published share, the share, the paper's expectation) above the null's, for each named setting's null share.
- **Years**: `n` divided by the rate of usable foreshock rows in the method's own record, 2 in about 34 years in four regions, with the exact Poisson interval of a count of 2 (0.24 to 7.2), and with the share of the null's F rows that can still be read at each reading time.
- Scoring among coloured rows only, as the paper does, is the same test on fewer rows; the coloured share is reported so the sizes can be scaled.
- This is arithmetic on simulated shares and published counts. It is not a registration and not a rule for a real test. A real test needs the rule agreed with the method's authors, who may fairly ask for their 2024 version, which we could not open.

## 7. Sizes, seeds, cost

- Skeleton batches of 2,000 cases, for each world until it has 2,000 F cases or 120 batches. All of those F cases are dressed with small events and judged, and 800 A cases paired with them.
- Seeds: `SeedSequence([20270101, 112, world, stream, batch, …])`; streams in formats.md. **Batches 0 to 899 are judged. Batches from 900 on are for timing, tests and development and are never judged**; no judged batch is looked at before the marks' code is committed.
- One process, `nice -n 10`, one thread, stages that resume, each naming its code and this plan.
- **Ceiling: 4 processor hours of judged runs**, resampling included. A stretch of batch 900 of each world is timed first. If the whole would take more, cut in this order and say so in an amendment committed before any judged batch: the (150, 250) windows; worlds W4b and W3; the 30-day period; world GC; 1,500 F cases and 600 A cases. No cut removes a named setting or W1, W2a, W2b, W6b, PC.
- **Stopping rule.** The programme is fixed by the timing and runs once. Nothing is extended because of what it shows.

## 8. Marks, fixed now

| Mark | Passes if |
|---|---|
| K1 slow reference | a second program, written by another agent from this file and formats.md alone, gets the same labels, recorded events, `m*`, `Mc`, b, ratios (within 10^−6) and colours, for every world, on stored cases from each skeleton world: 12 F cases (at least 2 of each gap class and 1 on the pool), 8 A cases with their P rows, and the labels of 4 chains and 4 far cases; for the named settings in both readings and all variants, 40 grid combinations and 8 real-time ones fixed in formats.md; by the direct form of § 4 with a window at every event and no shortcut. At least 30 compared rows with a value in each world, or the mark fails |
| K2 constants | in each skeleton world: the number of direct followers of the first earthquake against `G0 exp(α (M1 − m0)) Ω`; the small events of all skeleton events against their Poisson mean given the skeleton; the skeleton events kept by `φ`; background sizes (each absolute z below 4); magnitudes of small events against their law and uniform marks against uniformity (p at least 10^−4); the recorded share in W2a and W2b against the integral of the detection law over the drawn times (z below 4) |
| K3 estimator | on 2,000 samples of 400 magnitudes from each world's law, rounded, with the cut given as 1.2: the mean of b by step 3 is within 1 % of the truth; and in a sample of 200,000 the fullest bin is 1.0 |
| K4 positive control | in PC, for each named setting in the text's reading, plain, and each skeleton world, among rows with at least one full window: the median ratio of F rows lies within 0.85 ± 0.04 and of A rows (`all`) within 1.20 ± 0.05; and the red share of F rows and the green share of A rows (`all`) are each at least 0.30 above the same share in W1. A setting with under 100 such rows is left out of the mark and named. **If it fails, the code or the procedure as we read it does not find a planted effect, and there is no verdict** |
| K5 recount | the second program recomputes every figure of the result tables from the stored values of the rows: shares and probabilities within 10^−9; limits within resampling error |
| K6 formula | `P_M` from the formula equals full enumeration on three made-up sets of shares fixed in formats.md, and agrees with 200,000 drawn tables within 4 standard errors (taken from the formula's value) in PC of each skeleton world |
| K7 enough rows | a share enters a word only with at least 100 rows with a value behind it (30 for B rows, which weigh 2 in 27). Otherwise it is shown and the word is "too few rows" |
| K8 window step | on the stored K1 cases, every windowed value and reference computed with the program's step equals the direct one within 0.01 in the ratio, in at least 95 % of rows where both exist |

If K1 to K6 fail there is **no verdict**, only description. K8 failing withholds the words of the windowed values. A failed mark is not repaired in this plan. K2 has about 40 comparisons at z below 4, under 1 % for a correct program; K3 has margins of more than 4 standard errors; K4's margins are about three standard errors of a median over 100 rows.

## 9. What will be said, written now

**Words** for a probability with its limits: **"reached"** if the lower limit is at least 0.05; **"rare"** if the upper limit is below 0.05; **"not found in what was tried"** if the upper limit is below 0.001; "in between" otherwise; "too few rows" by K7. The number is printed beside every word, and `P_F` is always called "two of two rows".

**Headline cells**, for each skeleton world and catalogue world, plain and careful, in the program's reading and in the text's: `P_F`; `P_M` at 2 days; and their product. The check variants, the other blind time and the other values stand in the table beside them. A word that holds only without the linearity check, or only without the careful cut, says so in the same sentence. A word found only in W2b, W4b or W5 is said with "in the harshest worlds only" and does not carry the headline alone. The headline names the size class if the word differs between classes. Arm X, rows under one window, the grid's ranges and the real-time rows enter no word.

What each outcome lets us say, each as plainly as the others:

- *The whole table reached in a world*: "a catalogue with a b that never changes and (that world's fault) gives the published table this often; the published effect gives it this often". Not: that the published result is that artefact.
- *Foreshock side reached, mainshock side not*: "red before a larger event needs no change of b in such a catalogue; green after mainshocks was not produced by missing events, error, a spatial mix or a bent scale as tried".
- *Mainshock side reached, foreshock side not*: "green after a mainshock needs no change of b under (the named value rule); two red rows before a larger event were not produced".
- *Each side reached, in different worlds or settings only*: said as that, with the product.
- *Neither reached, rare or not found everywhere*: "In none of the catalogues tried did a b that never changes give the published table more often than (the number). These faults do not explain it." This is a point in the claim's favour and takes the same place in the headline as the others would.
- *In between*: the numbers, and no word beyond that.
- *F differs from P with limits that exclude 0*: "a sequence that went on to a larger event already looked different, with no change of b". One route exists here: a period that happens to hold more large events has a lower estimated b and also triggers more. It is said with its size, and it is smaller here than in a real catalogue, where small events trigger too.
- *K4 or another mark fails*: only what failed.

"95 % is more than knowing nothing" may be said of the published table only as § 2 has it: by one row in plain accuracy, 0.974 against 0.5 in balanced accuracy, on two cases that were not out of sample.

## 10. What this cannot say

- Whether the traffic light works. A world without a signal cannot show one.
- What the authors would have done with these catalogues. Their choices are made by eye for each sequence; a grid and a careful variant stand in for that.
- How the 25 other mainshock rows of the table were computed, or why 29 of the 58 candidates have no value. The public program covers the two case studies only. A reader who knows can pick the matching line of our tables; if the answer is outside what we tried, our results do not apply to it.
- Anything about the 2024 version with another estimator, which we could not open, or about van der Elst (2021), who may already have shown part of this; we do not claim to be first.
- Whether real catalogues miss events as W2 does, err as W3 does, mix b as W4 does or bend as W6 does. Nothing here was fitted to a sequence.
- Selection by b (§ 3.3), the 3 km box, the choice of plane, the start date of the background, a catalogue still being revised, first earthquakes inside an active sequence. None is simulated. "Not found" does not cover them.
- What the authors' program does when run. Two readers read its text out of the public archive without fetching the catalogues beside it, and ran nothing.
- Not opened: the supplement of the 2018 paper, which may list the 58; any Extended Data of the 2019 paper; its source-data files and the catalogues archived with the program (data); the 2024 paper; the 2016 to 2024 record presented as a conference abstract; the news article on the 2019 paper; van der Elst (2021); Rudolph & DeSalvio (2021). Li & Luo (2024), the nearest published synthetic check (one estimate against the true b, no reference, no label), was read by one reader through a summarising tool only.
