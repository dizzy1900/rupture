# Notes after the run

Written 2027-01-01, after the judged run. **SYNTHETIC.** The plan, `formats.md` and the review of the plan are as they were committed before the code; nothing in them was edited. This file says what went differently.

## The run

- 580,000 cases in 17 cells, 233 processor seconds (0.065 hours) against a ceiling of 2 hours. None of the plan's cuts was needed. (The commit message of the evidence says 586,000; that is a slip, and 580,000 is right.)
- One process, `nice -n 10`, one thread. The git-ignored work files came to about 0.77 GB, 490 MB of them the stored cases for the slow reference. `check` took 87 processor seconds, the slow reference about 3 minutes, a judge pass about 35 seconds, the recount 13 seconds.
- Every cell is usable by marks K3 and K4: shares from 1.4 % to 9.2 %, 803 to 915 foreshock cases.

## The marks

| Mark | Result |
|---|---|
| K1 slow reference | passed: 850 stored cases, every label, count, `L` and Q-form value identical |
| K2 constants | passed in all 17 cells |
| K5 formula | passed |
| K6 recount | passed: 9,441 figures, none different, none left out |
| K7 closed form | **failed**: 2 of 24 comparisons |

So by the plan **there is no verdict**, and the fixed words of its section 7 are withheld. The evidence keeps what the rules alone would read, under "by rule, before the marks are applied", as description. That key was added to the judge after the first pass; it calls the same function on the same figures and changes none.

**The two comparisons that failed**, both for the count n2 in world PG:

1. *No scatter, `P_split`.* Closed form 3.2 × 10^−10; simulated 9.0 × 10^−12, limits 1.5 × 10^−12 to 7.3 × 10^−11. *(Corrected 2027-01-01 after the review of the result. This item first said that 814 foreshock cases cannot settle so small a chance inside their own limits and that the mark was badly made. Two reviewers rebuilt world PG and found that the comparison passes in about 92 % of pools of this size. The judged pool is a low draw: 61 of its 814 foreshock cases have two or more events within 2 units where 82 are expected.)*
2. *Scatter 0.71, `P_split`.* Closed form 0.0079; simulated 0.0148, limits 0.0088 to 0.0237.

**A later, unjudged look** ([k7_diagnostic.py](k7_diagnostic.py), [its output](k7-diagnostic.json); batches from 1,000 on, which the plan keeps for checks): 120,000 fresh cases of PG at scatter 0.71 give 0.0085 for n2 and 0.026 for n3, against closed forms of 0.0079 and 0.025. The middle 95 % of forty pools of 900 foreshock cases drawn from them runs from 0.0054 to 0.012 for n2 (the pools overlap, so their spread is somewhat too narrow); the judged 0.0148 is above it. So the closed form and the simulator agree, and the judged pool of PG at 0.71 was a high draw: **its figures for n2 and n3 are too high, by about 1.9 and 1.4 times against the closed form.** (nrec was not run in this look.)
The same look without scatter: 120,000 fresh cases give 1.5 × 10^−10 for n2 against a closed form of 3.2 × 10^−10, and the middle 95 % of forty pools runs from 1.5 × 10^−11 to 4.8 × 10^−10; the judged 9.0 × 10^−12 is below it. So both failures are draws in the tail.
*(Corrected 2027-01-01 after the review.)* This paragraph first said a miss somewhere was likely. One reviewer measured it: with everything right a cell of PG, with its two comparisons of the chance, fails at least one of them in 8 to 14 % of pools, so a failure somewhere in the four cells had a chance of about 1 in 3 and failures in two cells, as happened, about 1 in 20. By the reviewers' estimates, which differ, pools as far out as each of these two come up about 1 time in 150 to 700. The result page names the figures that use PG at 0.71 in its § 4.2 and § 5.1, not at every mention.

None of this repairs the mark. It is why we describe the figures and still give no verdict.

## What differs from the plan and `formats.md`

1. **Stage 1 keeps less on disk.** Of the events after 2,700 s only those of magnitude at least `M1 − 0.05` are stored, with a count of the rest. Labels, counts and indices are unchanged; it spares the shared disk. Changed by the lead before any judged batch.
2. **The cases for the slow reference are one file a cell** (`k1_cases-<cell>.npz`), not one file. The reference was run on each; [reference.json](reference.json) is their sum. The files are not committed (490 MB).
3. **K5's label-free check.** The plan says `P_split` for values that do not depend on the label "equals the hypergeometric tail". That holds for an endless pool or on average over labellings, not for one finite pool. It was checked on two evenly spread pools of 1,000,000: 3.5483 × 10^−8 against 3.5496 × 10^−8.
4. **The wider event with 64 others has five parts, not four**: (7, 0), (8, 1), (9, 3), (10, 7), (11, 11). `formats.md` gives the rule; the plan's "four" is right for 57 only.
5. **PG has no β in the plan.** Both programs took ln 10 for the magnitudes of first earthquakes, from its b of 1. Both read "the expected number is the printed rate at the lower limit" as: the number above the lower limit is the printed one, and the cap at 8.5 only reshapes it.
6. **How the limits behave.** *(Corrected 2027-01-01 after the review. This item first said the limits are shifted upward, because a resampled pool holds copies of cases, and that this makes "not found" harder to reach. A reviewer measured it in world PG, where the truth is known, with 600 pools at each scatter.)* The limits covered the truth in 92 to 97 % of pools. When they missed, the truth was usually above the upper limit: in 3 to 7 % of pools against a nominal 2.5 %, most at the smallest chances, because one pool's estimate is right on average but its typical value is low (0.63 to 0.75 of the truth without scatter, 0.97 at 0.71). So the upper limit is slightly too low, which makes "not found" slightly easier to reach, not harder. Not corrected.
7. **Arm limits** are resampled inside each arm's own pool; the matched arm is not matched again in each resample.
8. **`h0`** is taken over every usable cell, CR78 included. **Crossings** use the cells of PG and GB whether usable or not (all are).
9. **K2's offspring and second generation** use their own batches from 901 on, as many as bring the standard error of the second generation to 1.25 %.

## What no mark reaches

The index with one free choice (arm H) and which case gets which value; the label under "at least as large"; the draw of the 4,000 others; and `h0`, which the second program reads from the evidence because it needs the same resamples. An error in `h0` would pass into every power unnoticed. The powers themselves were recounted from it.

## Readings the two programs had to choose

Listed by their authors and kept in the pull request: "within 50 km" is at most 50.0; "above `v*`" is strict; the first earthquake stays in the envelope of `Qs-cat`; a selection larger than its pool gives no figure; arm K moves early followers into the foreshock pool and leaves the others as they were; the magnitude split at 6.5 is the same as 6.45 on a grid of 0.1.

## After the review of the result

Three agents that did not write the result tried to break it; [result-review.md](result-review.md) lists what they found and what was done. Two unjudged computations were made for it: [after_review.py](after_review.py) with [its output](after-review.json), on fresh cases from batches 1,100 on and on the committed table of cases (about one processor minute). The order of commands that repeats the whole run is in result-review.md.
