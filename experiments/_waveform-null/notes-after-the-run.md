# Notes after the run

Written 2027-01-01, after the judged run. **SYNTHETIC.** The plan, `formats.md` and the review of the plan are as they were committed before the code; nothing in them was edited. This file says what went differently.

## The run

- 580,000 cases in 17 cells, 233 processor seconds (0.065 hours) against a ceiling of 2 hours. None of the plan's cuts was needed. (The commit message of the evidence says 586,000; that is a slip, and 580,000 is right.)
- One process, `nice -n 10`, one thread. `check` took 87 processor seconds, the slow reference about 3 minutes, a judge pass about 35 seconds, the recount 13 seconds.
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

1. *No scatter, `P_split`.* Closed form 3.2 × 10^−10; simulated 9.0 × 10^−12, limits 1.5 × 10^−12 to 7.3 × 10^−11. The mark asked 814 foreshock cases to settle a chance of a few in ten thousand million inside their own limits or within 15 %. They cannot. The mark was badly made for values this small, and the plan's author should have seen it.
2. *Scatter 0.71, `P_split`.* Closed form 0.0079; simulated 0.0148, limits 0.0088 to 0.0237.

**A later, unjudged look** ([k7_diagnostic.py](k7_diagnostic.py), [its output](k7-diagnostic.json); batches from 1,000 on, which the plan keeps for checks): 120,000 fresh cases of PG at scatter 0.71 give 0.0085 for n2 and 0.026 for n3, against closed forms of 0.0079 and 0.025. Forty pools of the judged size drawn from them range from 0.0054 to 0.012 for n2. So the closed form and the simulator agree, and the judged pool of PG at 0.71 was a high draw: **its figures for the counts are too high, by about 1.4 times for n3 and 1.8 times for n2.** The result page says so wherever it quotes them.
With 24 comparisons, each against 95 % limits, a miss somewhere was likely even with everything right. The mark did not allow for that either.

None of this repairs the mark. It is why we describe the figures and still give no verdict.

## What differs from the plan and `formats.md`

1. **Stage 1 keeps less on disk.** Of the events after 2,700 s only those of magnitude at least `M1 − 0.05` are stored, with a count of the rest. Labels, counts and indices are unchanged; it spares the shared disk. Changed by the lead before any judged batch.
2. **The cases for the slow reference are one file a cell** (`k1_cases-<cell>.npz`), not one file. The reference was run on each; [reference.json](reference.json) is their sum. The files are not committed (490 MB).
3. **K5's label-free check.** The plan says `P_split` for values that do not depend on the label "equals the hypergeometric tail". That holds for an endless pool or on average over labellings, not for one finite pool. It was checked on two evenly spread pools of 1,000,000: 3.5483 × 10^−8 against 3.5496 × 10^−8.
4. **The wider event with 64 others has five parts, not four**: (7, 0), (8, 1), (9, 3), (10, 7), (11, 11). `formats.md` gives the rule; the plan's "four" is right for 57 only.
5. **PG has no β in the plan.** Both programs took ln 10 for the magnitudes of first earthquakes, from its b of 1. Both read "the expected number is the printed rate at the lower limit" as: the number above the lower limit is the printed one, and the cap at 8.5 only reshapes it.
6. **Limits are shifted upward a little.** A resampled pool holds copies of cases, so a selection without replacement from it behaves like one with replacement, which the review of the plan found 6 to 15 % higher. This makes "not found" harder to reach and "reached" slightly easier. Not corrected.
7. **Arm limits** are resampled inside each arm's own pool; the matched arm is not matched again in each resample.
8. **`h0`** is taken over every usable cell, CR78 included. **Crossings** use the cells of PG and GB whether usable or not (all are).
9. **K2's offspring and second generation** use their own batches from 901 on, as many as bring the standard error of the second generation to 1.25 %.

## What no mark reaches

The index with one free choice (arm H) and which case gets which value; the label under "at least as large"; the draw of the 4,000 others; and `h0`, which the second program reads from the evidence because it needs the same resamples. An error in `h0` would pass into every power unnoticed. The powers themselves were recounted from it.

## Readings the two programs had to choose

Listed by their authors and kept in the pull request: "within 50 km" is at most 50.0; "above `v*`" is strict; the first earthquake stays in the envelope of `Qs-cat`; a selection larger than its pool gives no figure; arm K moves early followers into the foreshock pool and leaves the others as they were; the magnitude split at 6.5 is the same as 6.45 on a grid of 0.1.
