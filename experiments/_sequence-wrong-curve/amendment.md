# The one amendment: which ranks run, and readings of the plan fixed before any counted unit

Committed 2027-01-01 (UTC), after timing on debugging draws (index 900) and **before any counted unit of a new world was drawn, fitted or scored**. [plan.md](plan.md) § 5 allows one amendment. The plan is not edited.

**What was read:** processor seconds, and counts of events, rows, rows under the declared level, sequences, targets and passes of a fit. **No gain, factor, `c`, `ψ` or fitted parameter of a new world was read or printed.** The files of the timing run that hold fitted parameters were not opened.
Two things were computed that are not new: mark N1 made the committed twins `cat-P-R44-08` and `cat-M-R44-04` again and printed only whether they came back and the largest difference (3.1e-6 and 2.2e-6 nats); and the unit tests and marks N2 to N6 use small catalogues in a box of a few degrees, which are not the worlds of the plan.

## 1. Timing, one debugging draw of each kind

| Unit | Processor seconds | | Unit | Processor seconds |
|---|---|---|---|---|
| Base of F, E1 and E0 (35 and 37 passes) | 220.5 | | Catalogue of F | 43.2 |
| Base of FP, E1 and E0 | 164.8 | | Catalogue of FP | 42.9 |
| Base of H, E1 | 86.9 | | Catalogue of a twin, M / P | 19.6 / 18.7 |
| Base of A, refitted | 96.0 | | Catalogue of H | 16.0 |
| Base of S, E1 on 3,287 days | 212.2 | | Catalogue of A, both bases | 35.1 |
| E0 on a twin's base catalogue | 97.7 | | Catalogue of S | 21.6 |
| | | | Catalogue of a twin with plain ETAS | 42.7 |

Counts on that draw: 34,520 events; recorded 34,293 under D, 33,896 under the fitted law, 32,029 under hard U; 37 rows under the declared level in F and 56 in FP; 47 fitted and 54 scored sequences; scored targets 824 (M), 798 (F), 693 (H).

## 2. Which ranks run

| Rank | Cells | Processor hours | Running total |
|---|---|---|---|
| 1 | F, FP and the twins M and P | 1.47 | 1.47 |
| 2 | H | 0.26 | 1.74 |
| 3 | A, shifted and refitted | 0.39 | 2.13 |
| 4 | S | 0.45 | 2.58 |
| 5 | Plain ETAS on the twins P, then M | 0.88 | 3.46 |
| 6 | HP | 0.26 | 3.72 |

The plan's rule is the last rank that fits whole under 4 hours with a tenth kept in hand, that is under 3.6. **Ranks 1 to 5 run. Ranks 6, 7 and 8 are left out**: the effect under hard U, R78, fresh processes, and the opposite direction. The plan had expected rank 5 to be left out; the fits are quicker than it assumed.
The margin for rank 5 is thin, and each figure is one draw with no fit replaced. If the ceiling stops rank 5, what it has is reported as unfinished and judges nothing, as the plan says; ranks 1 to 4 come first and are not at risk from it.

## 3. Readings of the plan, fixed now

The code was written from the plan by an agent that did not write the plan, and read before any counted unit by another. Where the plan left a choice, this is what the code does. None was made with a result in sight.

1. **Which of two limits is worse.** Row 1 is worst, then 2, then 4 (not settled), then 3. So if one limit gives row 2 and the other row 4, the headline is row 2.
2. **Ties in `c`.** Sums over the fitted sequences that differ by less than 1e-9 nats are equal, and the tie goes to the `c` nearest 1, then the smaller. The slow program found the case: where the limit holds B's own factor, `c` = 1, 1.1 and 1.25 are one model, and rounding had chosen among them.
   The device itself, which is not changed, can for the same reason report `c` = 1.1 at `ψ` = 0 with a gain of about 1e-15 instead of exactly 0. So in the count of catalogues "at exactly 0", a gain under 1e-9 nats a target in size counts as 0. No judged number depends on it.
3. **If T is not defined** (FP not found), "below 0" is still said where it holds, because a rider needs it; every other word becomes "T is not defined" and the outcome is row 4.
4. **An unfinished rank judges nothing**, not only its short cell. Without F, FP, M or P there is no verdict at all. Without H only rows 1 and 4 can be reached.
5. **Replacing a fit** (+7, up to five times) holds for H and for A's refit too. S has one try, and so has plain ETAS on a twin, which must share the base catalogue of a committed E1. If a slot of A's refit ends empty, its three catalogues still run with the shifted base.
6. **The uniform numbers** of the fitted law are seeded by the index of the catalogue, also where the process had to be drawn again.
7. **"At least half"** is said for FP only. For F the interval of `e_f − g*/2` is printed without a word.
8. **S's warning on signs** needs seven pairs that are all above 0 or all below; a pair at exactly 0 breaks it. Its other two parts look upward: a mean at or above +T, two differences at or above +2T.
9. **Judging uses the units as they are stored in the evidence file**, rounded to 7 significant digits, so that every judged number can be recomputed from the file. Mark N1 in the run uses the unrounded ones.
10. **`I`** is FP less the twin P as computed again here, which N1 ties to the committed units within 1e-5 nats a sequence.
11. **Rank 5 is described and changes no headline.** For the twins with plain ETAS beside them: `e_f`, A less E0f, B less E0 and the gain from adapting plain ETAS; and, as paired differences with one of the six words, `e_f` of FP less P's and of F less M's, and the same for A less E0f. That is what the wrong curve adds to the comparison with plain ETAS.
12. **The power after the fact** moves the measured catalogue gains of a cell by a constant to a stated true value, redraws in two stages and applies the whole table, with the upper end kept at its measured distance above the gain.
13. **The evidence file is written only when every unit of ranks 1 to 5 is on disk**, or when the ceiling has been reached; in the second case the unfinished rank is named.
14. **Mark N3 does not compare the gain from adapting plain ETAS** with the slow program, which does not compute it. That number comes from the same device code as A less B, with plain ETAS as the base.

## 4. What the review of the code changed

A reader found no number that would have come out wrong, and four wrong versions (plain ETAS given B's factors; `c` at a fixed `ψ` taken from the chosen one; S's rows not cut at the split; S's limit on the wrong number of days) that no mark would have caught, because the marks called copies of the glue. The marks now go through the code that makes the counted units, and a test holds that each of the four is caught.
Also changed: the ranks are a constant of the code, so no part of the result can be combined before the rest; a unit that is killed is charged to the ceiling; two processes cannot make one unit twice.
