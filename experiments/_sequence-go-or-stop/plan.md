# Plan: the sequence measurement, go or stop

Written 2027-01-01 (UTC) and committed before the code it judges. **SYNTHETIC catalogues, committed counts and published values only.** No earthquake row is read, fitted or scored; nothing is registered; the runner for real rows is not changed and keeps refusing.
It follows proposed [ADR-0106](../../docs/adr/0106-sequence-measurement-check.md) and [ADR-0109](../../docs/adr/0109-sequence-wrong-curve.md), which both ended in "wait". Results go to `docs/SEQUENCE_GO_OR_STOP.md` and proposed ADR-0114. Earlier plans, units and evidence are read and not changed.

**This plan ends the wait.** Its outcome is GO ("the owner may now be asked", never a run) or STOP ("do not ask; keep 1990 to 1998 unread"). If the evidence settles neither, that is said, and the recommendation is STOP with the one thing named that would reopen it: an unread period costs nothing to keep, a third "wait" costs another session.

## 1. What the measurement would buy (V)

What the tree says a reading would change, all written before this plan:

| Reading | Then | Where |
|---|---|---|
| 0.02 or more | *consider* opening later years for a replication | [FORECASTER_DESIGN_2](../../docs/FORECASTER_DESIGN_2.md) § 8 |
| above 0, under 0.02 (**expected: 0.009 to 0.018**) | publish; keep the years from 1998 on unscored | the same |
| 0 or less | publish; the same years stay unscored | the same |
| any | no claim that anything "beats"; no interval (ADR-0082) | the same, § 6 |

[PROGRAMME_REVIEW](../../docs/PROGRAMME_REVIEW.md) § 4 says it "decides little" and that the likely next step "is what happens anyway". **On the documents as they stand, a gain of 0.009 to 0.018 changes nothing in this project, and V is not met.** I looked also at the open owner decisions (HANDOVER 2, 13, 18, 19), ROADMAP T5 and the aftershock service, and found no other reader of the number.

That answer is provisional. **V is met** only if all three hold:

1. An action is named that somebody here would take at a reading of 0.009 to 0.018 and would not take at a reading under **the line, 0.0045**.
2. The action cannot be taken just as well without the reading.
3. One catalogue can tell. In the fresh cell FP of R44 at least **17 of 21** catalogues are at or above the line; in the fresh cell F of R44, and in the repaired off-path cell of § 3, at most **2 of 21** are.

**Condition 3 can be forecast, and it is about a coin toss.** In the stored plain-ETAS cell FP 16 of 21 are at or above 0.0045 (14 at 0.009), in F 1 of 21. With a true share of 16 in 21, a fresh cell reaches 17 with probability 0.42.

After the results one agent argues for GO and one for STOP from the same evidence, and both are answered on the page. I decide conditions 1 and 2 and print the reason; the reviewer of the final recommendation may overturn me, and if we do not agree V is *not settled*, which leads to row 5.

**So, plainly: the simulations cannot give GO by themselves. They can give STOP by themselves, and GO needs them and a named use.** They are run all the same, because the four questions were asked and because whoever reopens this needs the answers.

## 2. What the stored fits already say about `α`

Read before this plan from the 101 fits of the earlier checks in which `α` was free (error = fitted less true):

| World | Fits | Lowest | Highest |
|---|---|---|---|
| sequences alike, right or fitted curve (M, F; both exponents; E0 and E1) | 28 | −0.024 | **+0.045** |
| the same, nine years of the catalogue's own rows (S, ETAS-I) | 7 | −0.048 | +0.002 |
| long ruptures (E, B) | 28 | −0.224 | +0.034 |
| everything under the higher curve lost (H) | 7 | −0.098 | −0.074 |
| productivity differs as published (P, FP; E0 and E1) | 31 | −0.218 | **+0.046** |

Where the model's form is right, fits ended within 0.05. Of the wrong forms, H and everything in R78 moved `α` down in every fit; long ruptures in R44 and the published differences moved it down on average, with single fits up to +0.046. **So +0.3 is not chance, and no mechanism that produces it is known to us or simulated here.** It could come from a slip (a fit that stopped early, a value carried over) or from a wrong form nobody tried.

## 3. The guard: three candidates

All use only what a real run has before it reads the years to be scored: the fit, its rows, and the sequences in them (days 1,000 to 4,287, nine years, like 1981 to 1990; about 45 sequences).

**G1, the fit's own stated error.** `H` = targets × the slope of `negative_score_per_target` in each of the nine free parameters, by forward differences of 0.01, made symmetric; the error of `α` is the root of its entry in the inverse of `H`; an `α` held `δ` off costs `δ² / (2 error²)` nats. Worked out at the 14 stored plain-ETAS fits of F and FP (1,600 days). It catches a slip and cannot see a wrong form, so it *supports* and is in no row of § 6. Reported as stated error over the root mean square of the actual ones, with the range that seven fits allow.

**G2, the `α` the sequences ask for; stop if the fit's is higher.** The given base is followed along the fitted sequences with `α` moved by `δ` = −0.4 to +0.4 in steps of 0.1 and `κ0` moved to keep the branching ratio.

- The *profile* at `δ` is the sum over fitted sequences of `plain_over_b`: the log score with `δ` and its own three fitted age factors, less the same at `δ = 0`.
- `d` is the top of the parabola through the highest grid value and its two neighbours. Values within 1e-9 nats are equal, and the one nearest 0, then the lower, is taken. At an end of the grid `d` is that end, and is counted. If the three values are equal `d` is the grid value.
- Its printed error leaves out one sequence at a time and fits the factors again: root of `(n−1)/n` times the sum of squares; not given at an end.
- **Stop if `−d > t`.** Under 10 fitted sequences the guard says "cannot tell", which is a stop.

**G3, do not stop but repair.** The base is replaced by the one at the grid value nearest `d` (halfway: the one nearer 0), and the whole measurement is made with it.

**Errors on and off the path.** Moving `α` with the branching ratio kept is the path G2 and G3 themselves search, so there G3 can hardly fail. So there is also an **off-path** base: on the 7 base catalogues of F, plain ETAS fitted with `α` held at the truth + 0.3 and the other eight free. G2 and G3 are both judged on it.

**Tuning**, on the *earlier* 21 catalogues of F and of FP with their committed plain-ETAS bases, fitted rows only: `t` is the smallest of 0.05, 0.10, 0.15, 0.20, 0.25 at which at most 2 of 21 honest runs are stopped in F and at most 2 of 21 in FP; if none, 0.25. The amendment (§ 4) prints the spread of `d` and the chance, by resampling bases and then catalogues, that G2 works for `E*` of 0.1, 0.2 and 0.3. **If that chance is under 0.1 for all three, G2 has failed and is not judged again.**

**Judging, on fresh catalogues, in F and FP of R44.** A *false stop* is an honest base stopped. A *miss* is a base whose `α` is `E*` above **the truth** let through: with `ε` the base's own error, `d + ε ≥ E* − t`. Both are read from one profile. `E*` is in § 5.

| G2 | if |
|---|---|
| **works** | at most 4 of 21 false stops and at most 2 of 21 misses, in F **and** in FP, and at most 2 of 21 off-path runs let through |
| **fails** | 9 false stops or more, or 6 misses or more, in either; or `t ≥ E*` |
| not settled | otherwise |

Counts are also given by base, because three catalogues share one. Misses are printed for every `δ0` of 0.1, 0.2, 0.3.

G3 **works** if, after repair, F in R44, F in R78 and the off-path cell are "clearly smaller", and FP in R44 is found and keeps at least half of its gain without repair. It **fails** if one of those three is comparable or FP is not found. T for these cells comes from FP's gain *after* repair.

## 4. Worlds, seeds, sizes

**Plain ETAS (E0) is the base everywhere**, told the published curve D. ETAS-I was done before and is 0.011 behind. The device is `rupture.scoring.recorded_event.sequences`, unchanged, with no limit on productivity: a GO would propose none (ADR-0106), and both earlier checks gave the same outcome with and without.
Worlds as in the [wrong-curve plan](../_sequence-wrong-curve/plan.md): **F** nothing to find, small events lost as the curve that passed says (gradual); **H** the same with everything under that curve lost; **FP**, **HP** the same two with the published differences between sequences. Exponents **R44** and **R78**.

**Fresh processes.** Seeds `[20270601, row, process, purpose, index]`, and `[20270601, 11, row, process, purpose, index]` for the recording. No catalogue with these seeds and an index under 900 is drawn before the amendment is committed; seeds from 20270602 on are held back and named if ever used. 21 catalogues a cell, three to each of 7 bases. Bases are new fits of 1,600 days on fresh base catalogues, from the truth, replaced by index + 7 as before; only F in R44 takes the 7 committed plain-ETAS bases of the earlier check.

| Rank | Work | Questions | Row 4 needs it | Hours, from stored means |
|---|---|---|---|---|
| 1 | F, R44: profile; whole span at −0.2, −0.1, 0, 0.1, 0.2, 0.3 and repaired | 1, 2, 3, 4 (fresh) | yes | 0.8 |
| 2 | FP, R44: 7 fits; profile; whole span at 0 and repaired | 1, 3 | yes | 0.6 |
| 3 | F, R44, off-path: 7 fits; profile; whole span as it is and repaired | 1 | yes | 0.6 |
| 4 | F, R78: 7 fits; profile; whole span at 0, 0.2 and repaired | 2, 4 | yes | 1.0 |
| 5 | H, R44: 7 fits; whole span at 0 | 3 | yes | 0.4 |
| 6 | FP, R78: 7 fits; whole span at 0 | 4 | yes | 0.55 |
| 7 | HP, R44: 7 fits; whole span at 0 | 3 | yes | 0.4 |
| 8 | FP, R44, catalogues 0 to 6: plain ETAS fitted on the catalogue's own nine years; profile | 1, as a real run would have it | no | 0.7 |

Ceiling **5 processor hours** of judged units, every fit included. Tuning and G1 (about 0.4), timing and marks are outside it and are reported. Three debugging draws (index 900 to 902) of each kind are timed. A rank is projected at the larger of the stored mean and the mean of those three, times 1.1.
**One amendment**, before the first fresh catalogue, fixes `t`, says whether G2 is still alive, and names the ranks that fit. If one of ranks 1 to 7 does not fit, GO is out of reach by size and the amendment says so. Each rank runs whole or not at all. Under 16 catalogues judges nothing. Nothing is added after a result is seen; no gain is printed before every unit is on disk. One process, one thread.

## 5. Judging

The *gain* of a cell, its two-stage 95 % interval and the words `comparable`, `clearly smaller`, `not settled` are the earlier plans', with the bar T = 0.0045, or half of FP's gain in R44 if that is smaller. An effect is **found** if the lower end of its interval is at or above T, **not found** if it is at or below 0, else not settled.

**How large an error misleads.** Each `δ` is a cell. `E*` is the smallest `δ` above 0 in R44 that is comparable and above which every larger one tried is comparable too. If there is none, the sentence is "no error up to 0.3 was found to mislead on plain ETAS", misses are counted at 0.3, and row 3 cannot apply. An error that is neither clearly smaller nor comparable is called *doubtful*. Downward errors are read the same way; if one is comparable, G2 has to stop on both sides and is *not settled*. R78 is read at 0.2 alone.

## 6. The decision table

| | If | Outcome |
|---|---|---|
| 1 | condition 1, 2 or 3 of V fails | **STOP** |
| 2 | F (either exponents) or H is comparable at `δ = 0`; or FP (either) or HP is not found | **STOP**: the tool is not honest enough, or too weak |
| 3 | G2 and G3 both fail | **STOP**: a real run could not show, or repair, an `α` that is too high |
| 4 | V is met; F (both) and H clearly smaller; FP (both) and HP found; G2 or G3 works; all marks pass | **GO** |
| 5 | anything else | not settled; the recommendation is STOP, with the one thing that would reopen it |

Every row that applies is printed, so that the reader sees what STOP rests on.

**Power**, from the earlier plain-ETAS cells by resampling bases and then catalogues. Spread between catalogues 0.0017 (F) and 0.0096 (FP). A cell with no false gain is called clearly smaller nearly always; one of 0.003 in about 86 % of redraws, so the words again mean "under 0.0045". An effect of 0.0135 is found nearly always.
G2 hangs on the spread of `d` against `E*`: by a reviewer's simulation of these rules with `E*` = 0.2 it works in 98 % of runs at a spread of 0.03, 26 % at 0.07, 1 % at 0.10. Stops come in threes, so 21 catalogues are worth less than 21 tries: a true rate of 40 %, if it goes by base, passes "at most 4" in 16 % of runs.

**Expected.** V fails. F clearly smaller in both; +0.1 clearly smaller, +0.2 doubtful, +0.3 comparable; downward errors less harmful. G1's stated error right in F and too small by about 3 in FP. G2 good in F; in FP a spread near 0.15, so it fails. G3 works on the path, and I do not know off it. Row 1 alone, or rows 1 and 5.

## 7. Marks

| Mark | Passes if |
|---|---|
| Q1 the earlier results come back | with the old seeds the new drawing gives F 4, 7, 11 and FP 1, 8, 16 row for row; with the committed plain-ETAS bases the same `c` and `ψ`, factors within 1e-5, and every sequence's gain and all 30 fitted totals within 1e-5 nats |
| Q2 moving `α` | `δ = 0` is the base in every bit; any `δ` keeps the branching ratio within 1e-9, in both rows; the `α` called true is the row's own |
| Q3 G2 reads no later row | the function that makes the unit is given 2 whole small catalogues with the rows from the split on altered or deleted: no bit of the profile, `d` or the repaired base changes; and the profile from rows cut at the split equals the one from tracks followed on uncut rows |
| Q4 a slow program | written from § 3 alone by an agent that has not read the code: on 3 small catalogues the profile agrees within 1e-5 nats a sequence and `d` within 1e-3 |

A bug found is fixed, everything is run again from the same seeds, and it is said. If a mark still fails there is no GO.

## 8. What this cannot show

- **No mechanism for an upward error was found or simulated.** The error is put in by hand, on the path and off it. A law in which large earthquakes are less productive than small ones predict was drafted as a world and dropped for room.
- **G2's rates are for bases fitted on other catalogues.** A real run fits on the rows whose sequences G2 reads, so the two are not independent. Rank 8 looks at seven such fits if it runs.
- SYNTHETIC worlds, two sets of exponents, one curve pair, an even background, no location errors. Bases start at the truth. Intervals are percentile ones over 7 bases and may end too low. I knew every earlier result. No seismologist or statistician has read this.

## 9. Before this was committed

Two agents that did not write the draft attacked it: one the statistics, one the code and the cost. 24 findings, all answered above. The heaviest:

- **The line V is read against was not named**, and stored counts already put condition 3 near a coin toss. Both are now printed.
- **G3 was tried only against errors on its own path**, so row 3 could not fire. The off-path fits are new and are in the table.
- **`E*` was the smallest error "not clearly smaller"**, which a harmless gain of 0.003 triggers in about half of redraws. It now has to be comparable, as all larger ones.
- **The ranking put G1, which no row uses, before work that GO needs**, and its cost rule would have cut GO almost surely. Both changed.
- World K could change no row and is dropped. Profiles in R78 had a hole in their grid. Steps of G2 that two programmers would have read differently are now defined. Two sentences under the table of § 2 said more than the fits do.
