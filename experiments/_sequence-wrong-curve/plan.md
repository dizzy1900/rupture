# Plan: does the sequence measurement mislead when it is told a badly wrong completeness curve?

Written 2026-12-31 (UTC) and committed before the code it judges. **SYNTHETIC catalogues, committed counts and published values only.** No earthquake row is read, fitted or scored; nothing is registered; the runner is not changed.
It carries out decision 3 of proposed [ADR-0106](../../docs/adr/0106-sequence-measurement-check.md). Results go to `docs/SEQUENCE_WRONG_CURVE.md` and proposed ADR-0109. The [earlier plan](../_sequence-measurement/plan.md) and its amendment are not edited; its device, worlds, seeds and stored units are used as they are.

## The question

[SEQUENCE_CHECK](../../docs/SEQUENCE_CHECK.md) found almost no false gain (−0.0002 to +0.0007 nats a target, bar 0.0045) and found the published effect (0.0176). All but 2 of its catalogues gave the model the right curve for missing early aftershocks.
The runner would use the published curve, which failed this project's checks on 1990 to 1998. The curve that passed lies higher ([evidence](../../docs/evidence/completeness_curve_comcat25.json)). So:

1. **Told a curve that is wrong by that much, does the tool still show almost nothing where there is nothing to find?**
2. **Does it still find a real effect of the published size, and does a false part ride along with it?**
3. **Is a gain it shows one that plain ETAS, told the same curve, gives as well?** Then it is repair of the base, not skill.
4. Two gaps the earlier page names: a base whose `α` is 0.3 too high, and a base fitted on the very rows that choose `ψ`.

## 1. The two curves, and what "recorded" means

After a recorded event of magnitude `M`, `t` days later, an event has to reach

- **D**, the published curve, which the runner declares as a hard threshold: `M − 4.5 − 0.75 log10 t`;
- **U**, the curve that passed: `M − 3.6 − 1.25 log10 t`.

`U − D = 0.9 − 0.5 log10 t`: **1.59 magnitude units after an hour, 0.90 after a day, 0.48 after a week**. They cross at 63 days, when both are below the reference magnitude 2.5 for every magnitude of the law. For an M 7.3, D is back at 2.5 after 2.5 days and U after 9.1 days; for an M 6.0, after 0.05 and 0.83 days.

**U was fitted as the upper edge of a gradual law, not as a threshold.** At U 98 % of events are recorded, 1.3 units lower half of them. So there are two honest readings of "the truth is the curve that passed", and both are worlds here:

- **As fitted (gradual).** The raw curve `c` at an event is the largest, over rows recorded **strictly before** it, of `min(M − 3.6 − 1.25 log10 t, M)`, and not below 1.0 (1.5 under the reference, the repository's own floor). An event whose bin starts at magnitude `m` is recorded if `u < Φ((m − c + 2σ)/σ)`, `σ = 0.65`, with `u` one uniform number for each event of the whole process, in time order, from seed `[20270401, 11, row, world of the process, purpose, index]`.
  Every recorded row raises the curve for later ones, until its own curve is back at 1.0. Under this law an event at D's height is recorded 33 % of the time after an hour, 73 % after a day, 90 % after a week, **and rows under the declared level exist**, which ETAS-I drops as sources and plain ETAS keeps.
- **Hard.** Exactly as in the earlier worlds, with U in place of D: the level at an event is the largest of `min(curve, M)` over rows recorded strictly before it, not below 2.5, moved up to the next bin edge; the event is recorded if its bin is at or above that level. Everything under the higher curve is gone. **This removes several times more than the fitted law says** (about 6.6 % of rows against 1.2 % on a debugging draw) and is a stress test, not what the checks found.

Nothing later than an event can change whether it is recorded. **The model is always given the rows and the declared curve D as a hard threshold, never the truth.** Levels, targets (rows at or above the declared level) and `q(t)` come from D, as in the runner.

## 2. Worlds

California's benchmark polygon, bins 2.5 to 7.9, the laws of row **R44** (`α/β` 0.44, branching ratio 0.94, standing for the published fits), an M 6.9 planted in the fitted span and an M 7.3 in the scored one, background 0.8 a day: all as in the earlier plan § 2 and its amendment.
**Each catalogue is the same drawn process as the earlier catalogue of the same index**: the whole process is drawn by the earlier code with the earlier seed vector `[20270401, 1, world of the process, purpose, index]` (world 0 for M, 4 for P) and its curve switched off, then thinned by new code, and the planted rows are found again. A draw that the earlier code refused for its size is refused here too, so twins keep their index.
So every new catalogue has an earlier twin, and differences are paired. The price is in § 8.

| World | Process | Truly recorded under | Model told | Judged as |
|---|---|---|---|---|
| **F** | M: all sequences alike | **U as fitted** | D | nothing to find. **The primary cell** |
| **FP** | P: every event its own productivity, scatter 1.05 | **U as fitted** | D | the published effect |
| **M, P** | the earlier catalogues themselves | D | D | the twins, computed again for what the earlier run did not store |
| **H** | M | **U, hard** | D | nothing to find, a stress test |
| **A** | M | D | D, but the base's `α` is 0.3 above the truth | nothing to find |
| **S** | F, catalogues 0 to 6 | U as fitted | D, and E1 is fitted on the catalogue's own fitted span | described, against F |

**F is the main case**: the real run would declare D, and the checks say the truth is near the fitted law. H bounds it from the harsh side: a clean H supports a clean F; a false gain in H alone reads "only if nothing under the higher curve is recorded".

**The opposite direction is not run.** It arises only if the owner has the runner changed to declare U while the truth is nearer D. [ADR-0103](../../docs/adr/0103-fitted-etas-i-and-missing-events.md) measured its main harm for a shift of 0.3: E1 throws away the rows under its curve and loses 0.15 nats an event to plain ETAS, a loud failure that plain ETAS beside it exposes.
What it does to the gain from adapting is unknown; the page has to say so. It is ranked last (§ 5) because everything before it is either what the task names as needed or bears on the curve the runner has today.

## 3. Bases: fitted while told the declared curve

For F and FP, and for each of **E1** (ETAS-I, the runner's base) and **E0** (plain ETAS: every recorded row a source at weight 1, told the same curve), nine parameters are fitted by `recorded_event_fit.climb` with its bounds on **7 base catalogues** of the same world (the earlier base processes, indices 0 to 6: 1,000 days of sources, 1,600 fitted, an M 6.9 planted), **with levels from D**. The start is the truth. H has E1 alone (§ 4).
Counted catalogue `i` uses the fits of slot `i mod 7`, so these bases never saw the rows they are judged on. **E0 and E1 of a slot always come from the same base catalogue.** If either is refused or does not converge, both are replaced by the next index (`+7`, up to five times); after that the slot is empty and its three catalogues are not run. A replaced slot is named, and paired figures are also given without its catalogues. A fit that ends on a bound is kept and named.
Every attempt counts to the ceiling. `α`, `τ`, the branching ratio and the three factors are printed for every base.

- **M and P twins:** the committed fitted bases of the earlier run (`docs/evidence/sequence_check.json`, stored to 7 digits). Nothing is fitted.
- **A, shifted:** each committed base of M in R44, `α` raised by 0.3 and `κ0` lowered to keep that base's branching ratio. Nothing is refitted. This is the error of the earlier simple test.
- **A, refitted:** on M's 7 base catalogues, E1 with `α` held at the truth + 0.3 = 1.325 and the other eight free. Start: the truth with `κ0` lowered so that the branching ratio is the true one.
- **S:** E1 fitted on the counted catalogue's own rows before day 4,287, window days 1,000 to 4,287, told D, started at the truth. The rows from day 4,287 on are cut off before the fit sees the catalogue. A fit that fails leaves that pair out and is counted.

The limit `0.98` needs the length of the rows a base was fitted on: 2,600 days everywhere, 4,287 in S.

## 4. What is computed on each counted catalogue

The device is `rupture.scoring.recorded_event.sequences`, unchanged: sequences, zones, B with three age factors, A with `(c, ψ)` chosen on the sequences of days 1,000 to 4,287 and scored on those after (earlier plan § 1). New code lives in `src/rupture/pipelines/` only, because every file of the scoring package is hashed into the earlier units.
A new unit is bound to the new module, `sequence_worlds.py`, `sequence_check.py`, `sequence_run.py`, `recorded_event_fit.py`, `gate_chain.py` and the engine. For each limit (`none`, `0.98`):

1. **The chosen gain** `g*`: A less B at the chosen `(c, ψ)`, nats over scored targets. This is what the tool would report.
2. **The gain at each fixed `ψ`** of 0, 0.01, 0.03, 0.1, 0.3, 1: `c` chosen for that `ψ` on the fitted sequences by the plan's tie rule, then scored. "Switched off" can hide a gain; this shows it. The largest of these on the fitted sequences must be the `(c, ψ)` the device chose.
3. **Plain ETAS on the same targets** (F, FP). **E0f** is E0 with three age factors of its own, fitted by the device's `fit_factors` on E0's fitted sequences, so that plain ETAS is given what B is given. For each scored sequence, `e_f` = E0f less B: at each scored target `ln (μ0 + f0 R0) − ln (μ + f R)`, less the difference of the two expected counts over the scored ages in the zone.
   Then **A less E0f** `= g* − e_f`. Printed beside them: A less E0 without factors, which is what the runner's `over_e0` reports, and **the device run with E0 as its base** (its own factors, `c`, `ψ`): the gain from adapting plain ETAS, which says whether a gain is special to ETAS-I.
   The two models must have been followed over identical targets, pieces, levels, ages and zone areas, or the unit is refused.
4. Per sequence: targets, first magnitude, planted or not; and, at the chosen `(c, ψ)` and at `ψ = 0.1`, the gain by age range (up to 1 day, 1 to 7, over 7).
5. **Exposure**, a count: the share of scored targets at instants where U's hard level, worked out from the recorded rows, is above D's; and the number of rows under the declared level. Printed beside every verdict.

## 5. Sizes, order, ceiling

A full cell is **21 counted catalogues, three to each of 7 bases**, as before. **The list is ranked; each rank runs whole or not at all. No cell is thinned.** Hours are from timing on debugging draws by a reader of this draft (17 s to follow E1 over a catalogue, 13 s for E0, about 150 s for a fit of 1,600 days, 2.6 times that for 3,287 days); fits under a wrong curve may take more passes.

| Rank | Cells | Fits | Catalogues | Expected processor hours | Running total |
|---|---|---|---|---|---|
| 1 | F, FP, and the twins M and P | 14 E1 + 14 E0 | 84 | 1.8 | 1.8 |
| 2 | H | 7 E1 | 21 | 0.4 | 2.2 |
| 3 | A, shifted and refitted | 7 E1 | 21, each with both bases | 0.5 | 2.7 |
| 4 | S | 7 E1 on 3,287 days | 7 | 0.6 | 3.3 |
| 5 | Plain ETAS on the twins P, then M | 7 + 7 E0 | 42 | 0.7 | 4.0 |
| 6 | HP: the effect under hard U | 7 E1 | 21 | 0.4 | |
| 7 | F in R78, then F on fresh processes | | | 1.2 each | |
| 8 | The opposite direction | | | 0.8 | |

Ceiling: **4 processor hours** for all counted units, every fit attempt included. Timing, debugging draws (index 900 and up) and the marks are outside the ceiling and are reported.
**One amendment is allowed**, after timing on debugging draws and before any counted unit, with no gain, factor, `c`, `ψ` or fitted parameter read (counts of rows, targets and passes may be): it fixes, from the measured seconds, the last rank that fits whole under the ceiling with a tenth kept in hand. Ranks after it are *left out* and named. I expect ranks 1 to 4 to run and 5 to 8 to be left out.
If a rank that was started cannot finish, what it has is reported as unfinished and judges nothing; under 16 catalogues in a full cell gives no verdict.
**Nothing is added after a result is seen**, and no gain is printed before every unit of the ranks that run is on disk.

One process, or two on separate units when no other rupture calculation runs; `nice -n 10`; one thread each; files that resume; a unit made by other code is refused.

## 6. Marks on the new code

The device's own marks K1 to K5 stand, because the device is not changed; its tests are run again.

| Mark | Passes if |
|---|---|
| N1 the earlier results come back | With the truth at D, the new drawing gives the earlier M and P catalogues row for row and bit for bit, for 3 indices each. With the committed bases, the new program gives the committed results of `cat-P-R44-08` (which chose `ψ` 0.3, `c` 0.8) and `cat-M-R44-04` (`ψ` 0.03): the same `c`, `ψ` and target counts, factors within 1e-5, and every sequence's gain within 1e-5 nats, both limits. In the counted run the same is asked of all 42 twins, and a twin that fails it stops the judging |
| N2 a slow drawing by someone who has not read the fast one | Written from § 1 alone. The same recorded rows, every one, on 20 small catalogues under D hard, U hard, and U as fitted with the same uniform numbers |
| N3 a slow plain-ETAS score by someone who has not read the program | Written from § 4 and the earlier plan § 1. On 4 small catalogues with at least 12 sequences, one raised level and two zones that share a border: E0's three factors within 1e-6, `e_f` of each sequence within 1e-5, and the gain at each fixed `ψ` within 1e-5 |
| N4 nothing from the split on reaches a fit or a choice | In S's path, on 2 small catalogues: rows at or after the split are deleted, and altered in magnitude and place. No bit changes in E1's fitted parameters, in B's or E0's factors, or in `c` at any `ψ` for either base. And at 20 instants under each of the two laws: altering events after the instant changes no recorded flag before it |
| N5 same targets | In every counted unit E0 and E1 were followed over identical targets, pieces, levels, ages, scored flags and zone areas |
| N6 the small arithmetic | The gains by age range add up to the sequence's gain within 1e-9. A held `α` is unchanged in every bit after the fit. The branching ratio of a shifted base and of the refit's start equal the intended ones within 1e-9. With `ψ = 0, c = 1` every new gain is exactly 0 |

A bug found by a mark is fixed, everything is run again from the same seeds, and it is said. If a mark still fails there is no verdict.

## 7. Judging, fixed now

The *gain* of a cell is the sum over its catalogues divided by the sum of its scored targets. A *paired difference* of two cells is the difference of their two gains, each with its own targets. Intervals: 95 % percentile, 10,000 resamples in two stages (bases, then catalogues within a base), seed `[20270401, 12]`; for a paired difference the same picks are used in both cells and the difference is worked out in each resample.
Beside every judged interval, judging nothing: the 99.5th percentile of the same resamples, the range with each base left out, how many catalogues show exactly 0, more and less, and for a paired difference how many of the pairs are above 0, with both target counts.

**The bar.** `T` for a limit is **0.0045 nats a target**, half of the smallest expected gain, or half of FP's own `g*` under that limit if that is smaller: the earlier plan's rule, with the effect cell of this plan. If FP is not found, `T` is not defined. Whether each upper limit is under a flat 0.0045 and under the programme review's 0.003 is printed beside it and judges nothing.

**A nothing-to-find cell read by `g*`** (F, H, each base of A) is

| | if |
|---|---|
| **comparable** | `g*` is at or above T, **or** more than 1 catalogue in 5 shows 2T or more by itself |
| **clearly smaller** | the upper end of its interval is below T, at most 1 of the 7 bases is at or above T, **and** at most 1 catalogue in 10 shows 2T or more |
| **not settled** | otherwise |

**A difference that should be 0** (every paired difference below, and A less E0f where there is nothing to find) gets one of six words, the first that applies:

| | if |
|---|---|
| **below 0** | the upper end is below 0 |
| **above 0 by T or more** | the lower end is above 0 and the value is at or above T |
| **above 0, by less than T** | the lower end is above 0 and the upper end below T |
| **above 0, size not settled** | the lower end is above 0 |
| **none shown, under T** | the upper end is below T |
| **not settled** | otherwise |

**Fixed `ψ` rides along.** Adapting where there is nothing to adapt to costs score: the committed control gives −0.0093 nats a target at `ψ = 0.1`. So a gain at a fixed `ψ` is never read against 0. It is read as the paired difference from the right-curve twin at the same `ψ`: F less M, H less M, A less M, FP less P, each with its word.
**The ride-along `Δ`** of F (and of H) is that difference at the `ψ` which FP's catalogues choose most often under the limit, the smaller on a tie. It is what a wrong curve adds to the number once something real has made the tool adapt, and it stands for "inflated" in the outcome. The other `ψ` are printed and change nothing.

**The effect (FP).** *Found* if the lower end of `g*` is above 0. Described, not judged: `I` = FP's gain less the committed gain of P (0.0176 and 0.0166), as a paired difference with its word, the total nats and targets of both, how many of the 21 pairs have FP above P and the median pair. `I` mixes lost targets, lost signal and false gain, so its word is not a verdict on inflation.

**Plain ETAS (F, FP).** Printed with intervals: `g*`; `e_f`; A less E0f; B less E0 without factors; the gain from adapting plain ETAS. In FP, A less E0f gets one of: *ahead of plain ETAS by T or more* (lower end at or above T), *ahead* (lower end above 0), *not ahead* (upper end below 0), *not settled*.
*Plain ETAS gives at least half of it* if the lower end of `e_f − g*/2` is above 0; *less than half* if its upper end is below 0; else not settled. In F, A less E0f gets one of the six words.

**A.** Both bases are judged by the table and **the worse verdict is A's**. Its sentence gives a size, not only a word: A less M on the same rows, paired, with its interval, for each base.

**S.** Seven paired differences, own-rows base less other-rows base, each as nats over that catalogue's targets: their mean, range and signs. A warning, not a verdict, if the mean is at or above T, or all seven have one sign, or 2 of the 7 differences are 2T or more. S changes two things at once, the rows and the length of the fit, and cannot tell them apart.

**Outcome.** The primary verdict is **F read by `g*`**. The outcome is worked out for each limit, the one for no limit is printed first, and **the headline is the worse of the two**; if they differ the page says that it hangs on the limit. The first row that applies:

| | If | Then |
|---|---|---|
| 1 | F is comparable, or F's `Δ` is above 0 by T or more | **Told the published curve where the truth is the fitted law, the number ADR-0102 proposes misleads.** The measurement is not to be made as A less B with that curve. What A less E0f shows in F is said beside it |
| 2 | F is clearly smaller and its `Δ` is "below 0", "above 0, by less than T" or "none shown, under T"; but H is comparable or H's `Δ` is above 0 by T or more | **Not found to mislead under the fitted law; it misleads if nothing under the higher curve is recorded.** |
| 3 | F and H are clearly smaller; each `Δ` is one of those three words; FP is found, and its lower end is above the upper ends of F and of H | **In what was tried, a curve this wrong was not found to make the tool mislead**, with the sizes, what would have passed unseen (§ 8) and what was not tried, in the same sentence |
| 4 | anything else | **Not settled.** What would settle it is said |

Two riders are added to any row. **If FP is not found and `I` is below 0**: a real effect of the published size can be lost under this curve, and a small reading would not mean there is little to find. **If FP is found and `I` or F's `Δ` is below 0**: the wrong curve shrinks a real effect, and a reading would understate. FP not found without `I` below 0 is "not settled".
A's verdict and size go into the same headline paragraph: if comparable, a real run has to show that its `α` is not too high, which its own fit cannot show. None of the other printed words changes the headline. They are printed in the order of this section.

**Whatever the outcome, this plan cannot by itself advise making the measurement.** ADR-0106's other reasons (one read cannot tell 0.018 from 0.02; the base is weaker than plain ETAS; the read spends 1990 to 1998) stand, and row 3 narrows its first reason for one pair of curves and one set of exponents only. The page must say what would still be needed.

**Expected, so that a surprise shows.** Written after the readers' counts in § 10 and before any gain.

- **F**: the fitted law removes about 1 % of rows and few targets, so `g*` between −0.001 and +0.003, `ψ` above 0 in 6 to 12 of 21, clearly smaller.
- **H**: hard U removes 6 to 7 % of rows and most targets of the first day after the M 7.3. Three shared age factors cannot follow a shortfall that lasts 0.1 days after an M 5 and 9 days after an M 7.3, and a state for each sequence can: `g*` between 0 and +0.006, `ψ` above 0 in 8 to 16 of 21, more than half of any gain in the planted sequences, not settled or comparable.
- **Twins at `ψ = 0.1`**: M about −0.009 (between −0.012 and −0.004). **`Δ`** at that `ψ`: −0.002 to +0.003 in F, 0 to +0.008 in H.
- **FP** found, `g*` between 0.010 and 0.025; `I` between −0.006 and +0.003; FP's most frequent `ψ` 0.1 with no limit.
- **`e_f`** between 0 and +0.010 in F and FP (ADR-0103 has fitted E0 ahead of fitted E1 by 0.003 to 0.013 on all targets; the factors may take part of it). So A less E0f in FP between 0.000 and 0.020, and I do not know whether it is ahead. The gain from adapting plain ETAS in FP: within 0.005 of `g*`.
- **Bases**: under hard U a fitted `α` below the truth and a first factor of 0.5 to 0.9; under the fitted law both near the truth.
- **A**: 0.003 to 0.008 with the shifted base, 0.000 to 0.004 with the refitted one; not settled or comparable. **S**: sign unknown.
- **Outcome**: row 2 or row 4.

## 8. Power: what these sizes would miss

From the committed evidence (no limit), a nothing-to-find cell of 21 catalogues in R44 had a bootstrap standard error of 0.0003 (M) to 0.0007 (B) and a spread between catalogues of 0.0016 to 0.0025. B's figure rests on one catalogue; without it it is 0.0002.

- **Best case, a standard error of 0.0007 that does not grow with the gain:** a true false gain of 0.0045 passes as clearly smaller in about 1 run in 50; of **0.003 in 2 runs in 5**; of 0.002 in 6 of 7. A true 0.006 is called comparable in 49 of 50.
- **If the error grows with the gain as it did in P** (0.0012): 0.003 passes in about 1 run in 5, and 0.006 is called comparable in 9 of 10. **So these sizes cannot tell 0.003 from 0.0045**, and "clearly smaller" means "probably under 0.0045", not "under 0.003".
- **If the wrong curve triples the spread** (0.002): a cell with no false gain at all is called clearly smaller in about half of runs, and the rest end not settled. The power is computed again from the measured spread and labelled as after the fact.
- **The ride-along** is a difference of two cells at a fixed `ψ`, where no catalogue is exactly 0; its error is not known beforehand. If it is above 0.0023 the word "none shown, under T" could hardly have been reached, and the page says so.
- **`I`**: unpaired, an inflation under 0.013 is not told from none. It is described only.
- **A less E0f** is several times noisier than `g*`: by ADR-0103's spread its standard error is 0.002 to 0.0035, so it cannot be told from 0 within about 0.005, and "at least half" may end not settled.
- **A**: if the truth is the 0.004 that a reviewer's draws gave, the table ends not settled in about 6 runs in 10. That is why A's sentence gives a size.
- **S**: with a spread of the differences of 0.0025 to 0.0035, the warning on the mean fires in half of runs at a true shift of 0.0045, in 9 of 10 only at about 0.006, and in 1 of 10 at 0.003. If F is noisier, S shows nothing under about 0.01.
- **Shared processes.** F, H and A use the 21 processes of M, and FP those of P, whose results are known: M has 13 catalogues at exactly 0 and a largest of 0.0051; P has one sequence with 56 of its 319 nats. The 21 were fixed before anything was seen and none is dropped, so an interval keeps its meaning.
  But the earlier check and this one together have seen 21 processes, not 42: a kind of catalogue that occurs once in 10 is absent from all of them with probability 0.11, once in 20 with 0.34. Every rule here was written with the earlier results known.
- The two-stage interval is, if anything, wide in variance. Its weakness is skew (B's bootstrap has a skew of +1.1) and kinds of catalogue that are not in the sample ([ADR-0082](../../docs/adr/0082-inference-under-clustering.md)). Here intervals judge a tool against a bar, not a claim on data.

## 9. What this cannot show

**One set of exponents.** In R44 the planted M 7.3 gives about 6 % of scored targets; in R78 about 17 %, so a wrong curve has about three times the hold there, and R78 is not run unless rank 7 is. One pair of curves in one direction: U's own 95 % range at one day is 2.8 units wide, and the truth may be neither.
Plain ETAS is not run on the right-curve twins unless rank 5 is, so what a wrong curve adds to `e_f` cannot be told from ETAS-I's known deficit of 0.005 to 0.010. An even background, the true magnitude law, no long ruptures together with the wrong curve, no location error.
Productivity that changes within a sequence is not tried. Bases start at the truth and are fitted on 1,600 days. S's E0 is not fitted on the catalogue's own rows. C1, C2 and C3 are not run. No seismologist or statistician has read this. It says how the tool behaves on these worlds, not what real sequences do.

## 10. Before this was committed

Two agents that did not write the draft attacked it. One read it against the code and, on six debugging draws (index 900 and up, no counted index), counted rows and targets under the three laws and timed the engine; it computed no gain, factor, `c`, `ψ` or fit. One attacked the statistics, recomputing the committed intervals and every power figure. Twenty-six findings. All are answered here: two by stating a limit where a cell could not be afforded (R78, and plain ETAS on the twins), the rest by a change. The heaviest:

- **The draft's main world treated U as a hard threshold.** The fitted law is gradual and leaves rows under the declared level, a path the hard world cannot show. The primary cell is now the fitted law; the hard world is a stress test.
- **"A less plain ETAS" gave the age factors to A and not to plain ETAS.** Plain ETAS now gets its own factors.
- **A gain at a fixed `ψ` has a negative null** (−0.0093 in the committed control), so reading it against 0 was wrong by about twice the bar. It is now read against the right-curve twin, which had to be added to rank 1, and that difference replaces FP less P as the measure of inflation: FP less P nets false gain against lost signal.
- **Mark N1 compared a catalogue whose gains are all exactly 0.** It now uses two that adapted, and all 42 twins in the run.
- The outcome table had overlapping words, no row for an effect that shrinks, no rule for two limits that disagree and no primary verdict. The power of the first bullet was a best case; the figure for inflation was too small; the second reading and A had no power statement. A's judged base was the gentler one. S's warning was not about a difference.
- In R44 little of the score lies where the curve is wrong. R78 cannot be afforded; § 9 says so and every verdict carries its exposure.

The draft's costs were about a fifth too high; the room went to the twins and the hard world. Adding a file to the scoring package would have made the stored units of the earlier run unreadable; new code stays out of it.
