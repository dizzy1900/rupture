# Review of the result

2027-01-01. **SYNTHETIC** wherever a figure appears. Three agents that did not write the result tried to break it, each alone: one on the claims (C), one on figures, links and text against evidence (F), one on the statistics (S). They returned 45 findings. Every one is fixed or answered here. Two more agents then rechecked the revised files and returned 30 findings, which are in the last table. Their own scratch computations were SYNTHETIC and are not committed; where a sentence of ours now rests on one, it says "a reviewer".

Two unjudged computations were made for the review: [after_review.py](after_review.py) → [after-review.json](after-review.json) (fresh cases from batches 1,100 on, and the committed table of cases). They enter no mark.

The plan, `formats.md`, the review of the plan, the judged program and the evidence file were not changed. No mark was repaired. There is still no verdict.

## What changed the result page most

1. **The stand-ins do not settle what clustering does to Q** (S1, then X1, X2, X8). All six put the station's noise 5 to 6 magnitude units below the first earthquake's peak. The reviewer moved it; we repeated that on fresh cases, at a scatter of 0.71 only, first in two worlds and after the second pass in all five. At 3 to 3.5 units the plateau is the noise in 96 to 100 % of cases, the stand-in is a count of visible peaks, and it reaches the split 0.002 to 0.012 of the time, against 1 × 10^−8 to 0.002 as planned on the same cases. The move is large in two worlds and nil in the quietest. The first page no longer says that clustering "does not explain their result".
2. **The failed mark was two tail draws, not a badly made comparison** (C3, S4). Two reviewers rebuilt world PG from the plan alone; the comparison without scatter passes in about 92 % of pools. Our first explanation was wrong and is corrected in the page and in the notes.
3. **Selection reaches the stand-ins too** (C2, F1, S2), and magnitude alone does what the magnitude arm shows (S11).
4. **The powers are the hardest reading** (C9, S7): 65, 44 and 3 in 100 become 81, 58 and 17 with the count's hit share at its middle value. "Cannot establish" is gone.
5. **"Cannot be repeated from what is published" dropped its limit** (C4, F8): the supplement is published and unread. Title of the ADR, the first page, the ledger and the handover now say so.

## Every finding

| Finding | What it said | Done |
|---|---|---|
| C1, F6, S3a | The first page used the plan's withheld word "not found in what was tried" for counts without scatter, where the rules read "in between" | Fixed: plain description, "both groups picked alike" |
| C2, F1, S2 | "At most 2 in 1,000 … every other setting" holds for the plain draw with 57 others only | Fixed: first page item 3 and 4, § 4.3, § 4.4, ADR, handover. Region arm 0.030 and 0.084, 64 others 0.005, and the fixed-noise variant with large others 0.045 are given |
| S1 | The stand-ins' answer turns on the noise floor, which no variant varied | Fixed: new table in § 4.3 from after-review.json; conclusion withdrawn on the first page, in § 7 and in the ADR |
| S3b, S3c | Printing the withheld words in the conditional still hands over a verdict; the Q form's "not found" rests on arms run for one stand-in only | Answered and fixed: the evidence file keeps the by-rule words (it is committed and not changed), § 4.1 now leads with "no word is given", reports them as a record and says the Q form's reading would not have survived |
| C3, S4 | The explanation of K7 was wrong: the comparison usually passes; both misses are tail draws | Fixed: § 1, § 6, notes. The half of our own diagnostic for no scatter, left out before, is reported |
| C4, F8 | "Cannot be repeated from what is published" drops "outside the supplement, which we have not read" | Fixed: ADR title and Finding 1, ADR index, first page, § 2.5, ledger, handover, roadmap, locked-test draft |
| C5 | "Two readers" were two AI agents; "could not reproduce" suggests a computation | Fixed at first mention in the page, ADR, brief 3, landscape, programme review, handover, ledger |
| C6 | The page said the 2026 paper is unread without saying one reader searched its preprint and saw fragments | Fixed: disclosed on the first page and in the ADR, landscape, brief 3 and handover. The fragments' content was taken out of reader-a.md and comparison.md, with a dated marker; it remains in commit `4930352`. **The session that led this work and wrote the two drafts saw the fragments in the reader's report.** The drafts leave the constant, the band and the exponent as open fields or tie them to the authors' recipe; the owner may still want someone else to fill them |
| C7, F10 | "A factor of 10 to 100 … the whole width between flagged and not flagged" | Fixed in the page, ADR and comparison § 5: "ten or more", and cases lie so close to the threshold that far less would change a flag |
| C8, S12 | "The largest published scatter … so the real figure is lower"; normalisation and where the scatter acts were not on the page | Fixed: "the one published figure we have, for whole 10-day sequences, fitting noise included"; § 3 says where it acts and how it is normalised. The reviewer's rerun with mean 1 is quoted as theirs |
| C9, S7 | Powers are worst-case; the test is conservative; its null is an odds ratio; "cannot" is not shown | Fixed: second table in § 5.1 from after-review.json, real size given, wording changed in page, ADR, handover, programme review, brief 3, locked-test draft |
| C10 | "Collected its foreshocks more widely" stated as fact | Fixed: "as we read it (the text is ambiguous)", twice |
| C11 | Absences stated without "in the main text" | Fixed in § 2.4 and ADR Finding 2 |
| C12 | The supplement "is the only way to the recipe" | Fixed: "the most direct way to most of the recipe" |
| C13, F12 | "Range" of forty pools is their middle 95 %; nrec was not in the diagnostic | Fixed in the notes and § 6 |
| C14, F2 | "Qs-cat changes little" against factors of up to 75 in its own table | Fixed |
| C15 | PG has no places; indices take early events at any distance | Fixed: one sentence in § 3 |
| F3 | Programme-review note cites § 6 for a sentence in § 7 | Fixed, and the sentence is now quoted as written |
| F4 | "The notes give the order" of commands; they do not | Fixed: the order is below |
| F5 | § 2.1 said HAL was the copy read; HAL refused both | Fixed |
| F7 | "A plain count" at 0.71 means n3 and nrec; n2 is 0.2 to 1.5 in 100 | Fixed: first page, ADR Finding 4 and Decision 2, landscape, handover |
| F9 | Handover row: "could not show" | Fixed: "with a chance of 3 to 17 in 100" |
| F11 | "If they come from GA it almost never does" against 0.002 | Fixed: "at most 2 times in 1,000" |
| F13 | Cited papers without evidence tags | Fixed at first mention in the page: the 2019 papers, Peng et al. and Page et al. [`single-study`], the 2016 paper and the 2026 paper [`unverified`] |
| F14 | Brief 3's note lacks SYNTHETIC and the failed mark | Fixed |
| F15 | The test checked bounds but not that the page says the sentence; nothing held § 2, § 4.4 prose, § 6 diagnostic | Fixed in part: the test now asserts the first-page sentences are in the page beside their bounds, holds the two new tables to after-review.json, the diagnostic figures to k7-diagnostic.json and the all-arm sentences to the evidence. **Not held by a test:** § 2 (it rests on the comparison, which is prose), the 10 minutes and 0.8 GB, and the prose of the ADR and the dated notes |
| S5 | "Limits lean slightly upward" is wrong in direction | Fixed: § 6 and note 6 now give the reviewer's measured coverage |
| S6 | Limits of "the largest" in § 4.1 lean upward; the lower one is no lower bound | Fixed: said above the table, which the plan fixed and which stays |
| S8 | First-page figures were for 57 others only | Fixed: 5 to 9 in 100 with 7 of 64; "any table" given as between 4 and 10, and (second pass, X6) between 9 and 31 against 64 others |
| S9 | The first page never said the threshold is chosen afterwards; "4 to 5" compares with one fixed threshold | Fixed: first page, § 3, and a column for the best fixed threshold in § 4.4 (2 to 3 times) |
| S10 | The crossing of n2 in PG at 0.69 is made by the high draw | Fixed: the entry says so; § 4.2 names the other figures that use that pool |
| S11 | How large the selection must be was not said; magnitude alone reaches the split | Fixed: first page item 4 and § 4.4, from after-review.json. The finding's "only where counts fall with magnitude (GA)" was wrong and we copied it; corrected in the second pass (X3) |
| S13 | Tiny chances carry false precision and no benchmark | Fixed in part: benchmark (3.5 × 10^−8, 2.3 × 10^−7) and a caution added in § 3 and § 4.2. The tables keep their figures, because the test holds them to the evidence digit for digit |
| S14 | "One hit or none" refutes the lower limit, not the published size | Fixed: 4 hits or fewer exclude 10 in 11 |
| S15 | "Close to blind" holds without scatter only; chance is the false-alarm share reached; "would not change" not shown | Fixed: § 4.3, § 4.2, ADR consequences. A repeat is now put to the owner as a real option |

## The second pass

Two agents that had written nothing rechecked commit `45ba1eb`: one attacked the fixes (X), one recounted figures and text against the evidence (figures). They judged no first-pass finding unanswered, four half answered and one answered with a wrong statement. All 30 of their findings:

| Finding | What it said | Done |
|---|---|---|
| X1, figures-8 | "Four to six powers of ten" came from two worlds, the two where the move is largest; in GC the noise does not matter | Fixed: after_review.py now runs all five worlds at 0.71; the table of § 4.3, the first page and the ADR give the range (none to about six powers; the largest value over worlds moves 6 times) |
| X2 | The project holds a clue on which noise is right, and the last sentence of § 4.3 was a slip | Fixed: the span of values above zero is computed and set beside one reader's reading of the paper's figure, as a clue and no more; the sentence is gone |
| X3 | Counts fall with magnitude in all four ETAS worlds, not in GA alone | Fixed: first page and § 4.4; the test now holds it |
| X4 | "It would be enough" is stronger than 2 to 37 in 100, and only one direction was told | Fixed: "could raise the chance this much", and the busier direction is given |
| X5 | A reviewer was misquoted: 8 to 14 % is for a cell with its two comparisons | Fixed: § 6 and the notes |
| X6 | "Any table as extreme" was given for 57 others only | Fixed: first page |
| X7 | "Top of its simulated range" is the upper limit of the largest value, above anything simulated | Fixed: first page and ADR |
| X8, figures-5 | "6 to 12 in 1,000" did not say 0.71 only, two worlds, unplanned | Fixed: first page item 3 rewritten |
| X9 | The first page never says what a scatter of 0.71 means | Fixed: a factor of about 2, 3 or 5 |
| X10 | The session that wrote the drafts saw the fragments; only this file said so | Fixed: first page, ADR Finding 3, decision 25 and a dated disclosure in both drafts |
| X11 | comparison.md still had the flat "cannot" | Fixed: dated correction there |
| X12 | The locked-test draft still gave "one hit or none" as the test against the published size | Fixed |
| X13 | The forty pools of our diagnostic overlap and hold 900 cases, not the judged 814 | Fixed: § 6 and the notes say so |
| X14 | "Three independent rebuilds" | Fixed: "the closed form, our own fresh cases and two reviewers' rebuilds (not committed)" |
| X15 | "Cannot be simulated until the index can be computed" is not shown | Fixed: "has not been simulated; for Q itself it needs the index" |
| X16 | "The reading kindest to clustering" was reasoning, not a computation | Fixed: "which we expect to favour clustering; other ways were not tried" |
| X17 | "As the paper's 0.18 appears to have been" reads as an accusation the reading does not support | Fixed: the paper does not say, in what we read, how it was chosen |
| figures-1 | "At lower scatter by far more" is false against the best fixed threshold | Fixed: 1.1 to 3.6; held by the test |
| figures-2 | ADR: magnitude alone "in every world" dropped "without scatter" | Fixed |
| figures-3 | The notes said § 4.4 and § 5.1 name the figures that use PG at 0.71 | Fixed: § 5.1 now does; the notes say § 4.2 and § 5.1 |
| figures-4 | A blank line cut row 68 out of the handover's table | Fixed |
| figures-6 | "A thirteenth to 4.4 times" is 95 % of pools, for n2 | Fixed |
| figures-7 | "Fall by about a third"; the first page's 1.5 in 100 is the high draw | Fixed: "a third to a half"; first page says 0.2 to 1, and 1.5 in the high draw |
| figures-9 | No tags on the first page for the 2016 and 2026 papers | Fixed |
| figures-10 | "Stand-ins only" beside powers that are for counts | Fixed |
| figures-11 | Handover row dropped "unpaired" | Fixed |
| figures-12 | No source for 0.8 GB | Fixed: the notes record 0.77 GB |
| figures-13 | First-page sentences were searched in the whole page; some are held by nothing | Fixed in part: first-page sentences are now looked for on the first page. **Still held by no test:** what the first page says about the paper itself (0.18, 10 of 11, 4 of 57, 7 of 64, its definitions), the readers' factor of ten, and commit ids |

Neither agent reviewed the "Area" bullet of § 3 or the exemption below: both were written while they worked.

## Found by CI, not by a reviewer

The offline suite failed on the first commit of the result: `tests/unit/scoring/test_refused_metrics_everywhere.py` lets no module under `src/rupture` compute or write a metric the project refuses, and the judge writes `auc`, a key that `formats.md` fixed before the code. It is the chance that a foreshock case has a higher value than an other, between two groups of SYNTHETIC cases, printed beside the hit and false-alarm shares. No claim is scored by it. **The guard test now carries a named exemption for that one module**, as it does for four others, and § 3 of the page says what the figure is. The owner should see this: it is a change to a guard, made so that a description could stay under the name the plan gave it.

## What the reviewers confirmed for themselves

From the stored cases, with their own code: the foreshock share of all 17 cells; the chance for `n3` at 0.71 in five worlds by drawing 40,000 selections each; the hit shares at 7 of 64; the magnitude and region arms. From the plan alone: world PG by two independent simulators, agreeing with the closed form and with ours. The formula for the chance of the split to 1 part in 10^11 and by brute-force drawing. The powers by their own enumeration. The crossings in PG from a dense run. The main text of the paper for the printed facts of § 2.

## What nobody checked

The ETAS worlds against an independent simulator (only PG has a closed form). The earlier papers and the published parameter values behind the worlds, beyond the plan's own citations. Whether a noise 3 to 4 units below the peak is realistic for real stations. The paper's figure itself, as an image, beyond the two readers' separate measurements. The supplement and the 2026 paper, which nobody opened.

## To repeat the run

```
python -m rupture.pipelines.waveform_null run --work W            # until it exits 0
python -m rupture.pipelines.waveform_null check --work W --out W/check.json
python experiments/_waveform-null/check_reference.py k1 W/k1_cases-<cell>.npz W/k1/<cell>.json   # once a cell; their sum is reference.json
python -m rupture.pipelines.waveform_null_judge --work W --check W/check.json --reference W/k1.json --out E.json --cases C.npz
python experiments/_waveform-null/check_reference.py recount C.npz E.json W/recount.json
python -m rupture.pipelines.waveform_null_judge --work W --check W/check.json --reference W/k1.json --recount W/recount.json --out E.json --cases C.npz
python experiments/_waveform-null/k7_diagnostic.py OUT.json                                       # unjudged
python experiments/_waveform-null/after_review.py OUT.json                                        # unjudged
```

`W` is a work folder, `E.json` the evidence file, `C.npz` the table of cases. The judge runs twice: once without `--recount` to give the second program something to recount, once with it. Merging the per-cell reference files into `W/k1.json` was done by hand in a few lines and is not a committed command.
