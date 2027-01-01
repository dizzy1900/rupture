# The result under attack

2027-01-01. Three agents that had not written the results page, the ADR or the notes read them with the instruction to break them and to check the main claims for themselves. **A**: the statistics (model `fable`). **B**: an independent recalculation of the main figures from the stored rows, and the case for the published method (model `opus`). **C**: a mechanical recount of every figure, link and rule (model `sonnet`). They read commit `f5e1383`. Every figure of this study is SYNTHETIC.

**What stood.** Every table row on the page was regenerated from the evidence file and matched (C: 132 of 132 rows). B recomputed shares, chances and accuracies for two catalogue worlds from the stored rows with its own code, and first-principles curves by size class; all agreed to the printed digits. A recomputed the power table for the listed cells, the exact interval behind the years, the p values and the noise table; all agreed. The order of commits (plan, then code, then amendments, then judged evidence) and the unchanged code after `ad52ca5` were confirmed.

**What did not stand** was in the sentences around the tables. The first version said more than the tables do, in both directions. Every finding is listed below with what was done. No run was repeated and the evidence file is unchanged; the page, the ADR, the notes, the reading records and the test changed.

## Findings that changed a conclusion

| # | By | Found | Done |
|---|---|---|---|
| 1 | B | Results for earthquakes of the reserved periods stood in the committed reading records, in words or recoverable by subtraction (one place in reader A's record, six in reader B's, one in the reading list). The page said no such value was written in the repository. | Removed and marked in all eight places. The page (§ 2.5), the comparison (§ 5) and the ADR now say that the statement was wrong, that git history keeps the earlier text (`1042881`, `126da29`), and that RESEARCH_LANDSCAPE § 3, which predates this study, gives the 2019 California results in words. History was not rewritten: the rules forbid a forced push. All three reviewers are added to those who have seen results. |
| 2 | A, C | "With the mean, nothing we tried gives so many green rows" was false. A bent scale with the careful cut, read after 1 day, gives the green side 0.38 [0.22, 0.6] and 0.62 [0.31, 0.87] in two worlds ("reached"). The page gave one figure without limits and "up to 7 in 100". | Page 1, § 5.4, the ADR's title, finding and decision 2, and the landscape note now give the exception with its limits and say the bend is our construction. The claim is narrowed to the program's cut, where the largest chance over a mean, a median or one value, both blind times, is below 3 in 100,000; a new test holds that sentence over every cell it speaks of. |
| 3 | A, B | The size class was not named although the word differs between classes (plan § 9). Green side with the largest window, perfect catalogue: "in between" for 400 to 1,999 events in one world, "reached" for longer sequences. Two of two red in W2a: "in between" for the shorter class; only the pooled figure is "reached". The pooled green share of 0.61 to 0.72 is a mixture set by our draw of sizes, and its nearness to the published 0.67 means nothing. | Page 1 finding 3 and § 5.1 now give both classes; § 5.2 has a table by class; the comparison with 0.67 is withdrawn in so many words. The ADR and the notes follow. A test holds the words by class. |
| 4 | A, B | "Red comes from reading early, not from what follows" holds at 1 hour only. At 12 hours and 3 days foreshock rows are about three times as red as in a perfect catalogue and placebo rows are not, so that part goes with the label; and 12 hours is the authors' own later choice. The mechanism the page gave was thought of after the result. | Page 1 finding 2 and § 5.4 now give two routes, with a table by blind time for foreshock and placebo rows, the placebo product beside the two-of-two figure (0.043 and 0.026 against 0.076 and 0.078), and the statement that the explanation is untested. |
| 5 | A, B | "Too few rows to say" was wrong for the careful cut at 12 hours and 3 days in the best-filled world: red falls from 0.19 to 0.11 at 12 hours and stays at 0.16 to 0.17 at 3 days. | § 5.1, § 5.4, § 8 and page 1 corrected; a test holds the counts and shares. |
| 6 | A, B | "The green rows carry no information" was too strong. The largest window matters through the short windows at the start of the program's series: with full windows only the green side is "rare" in one world and "in between" in another. The published table also has a red mainshock row and rises of up to 91 %, which a largest window rarely gives; we compared colours only. | The sentence is gone. Page 1, § 5.1 (a new column for the largest full window), § 5.2, § 8 and the ADR say what the largest window does and does not explain. |
| 7 | A, C | Accuracy was told one-sidedly. With yellow counted, no null catalogue reaches the published 0.83 balanced (highest 0.76); "near one half with the mean" and "0.98 to 0.99" hold for the perfect catalogue only. | Page 1, § 5.3 and the ADR now say both, and that the figures are ratios of expected counts, not the scatter of one table. |
| 8 | A, C | "A fair test asks for odds above 3" was not established: 2.9 is the largest of 392 point values, 40 have an upper limit above 3, and the bent-scale worlds reach 15 with a lower limit of 6. | Called a floor that this null does not establish, with those counts, on page 1, in § 6 and in the ADR. |
| 9 | A, C | The worldwide arithmetic cited a section that does not exist, and its rates appear in no committed file. | Removed. In its place: arithmetic on the method's own candidate list and the article's own base rate, which gives 47 to 94 years for 4 rows. |
| 10 | A | "All marks met" rests on amendment 2's reading of K1's count of 30 rows, settled after the rehearsal had shown the stricter reading would fail. | § 7 and the head of § 5 say so plainly, and that under the stricter reading the count fails for part of two worlds while the comparison itself is untouched. The ADR and RELEASE_STATUS carry the same qualifier. |

## Other findings

| By | Found | Done |
|---|---|---|
| A, C | "In most catalogues at or above the published share": it is 10 of 27. | Corrected, with the rows needed elsewhere; held by a test. |
| A | "40 and 760" is the smallest size among those tried; 35 suffices. | "At most 40"; the page says entries of 25 and more are upper bounds and that 35 is a reviewer's figure, not in the evidence file. |
| A | Years: "roughly doubles" counted twice; the other rows are the slower count at the table's own rate (96 years for 76); "as published" treats 2 of 2 as 9 in 10. | § 6 rewritten; the exact lower limit of 0.16 is given. |
| A, B, C | Readings mixed without a label (text's in § 5.2, program's in § 5.1); figures for the label effect were the text's only. | Each table and bullet now names its reading and gives the other where it differs. |
| A, C | § 3: "a third of rows" is for the window sizes; at the 50-event minimum it is over half. § 5.2 called 5 to 9 in 100 "what noise gives", which is half of one window's noise. | Both corrected. The same sentence in the plan is frozen and stays. |
| A, C | Qualifiers dropped on page 1 ("too few rows", "in between"); PC quoted where PC2 is the fair comparison; W5 mixed into "harsher curve". | Page 1 rewritten; the comparison is PC2; the harsher worlds are no longer on page 1. |
| B | "The program takes the largest window" holds only after the second event of a pair; for the first it takes one b over the period. Reader B's guess about the 25 values was not disclosed. | Page 1, § 2.3 and the ADR corrected; the guess is disclosed without the reserved-period comparison behind it. |
| B | "29 of 58 candidates have a value" counts rows as candidates; "20 of 21" is our arithmetic. | § 2.4, page 1, the ADR and the notes corrected. |
| B | The 1992 row: one reader's recollection, not both; only distance and relation are from memory. | § 2.4 corrected. |
| B | The authors' own case was thin: their robustness range, their chance figure, the six departures they name, their call for prospective tests; their later record was not even listed as unread. | New paragraph in § 2.3; § 2.1 lists the later items as not opened; the ADR's context carries it. |
| B | More than 15 words quoted from the 2019 article across the page and the records. | Five quotations turned into paraphrase. |
| C | § 5.4 "it gives no red row"; settings mixed in the bent-scale sentence; "the limits hold 0" true in one reading only; "no word of § 5.1 changes with the linearity check" false in five cells; "not found anywhere" where some cells are "too few rows". | Each corrected; the five cells are listed and held by a test. |
| C | RELEASE_STATUS: 170,000 were drawn, 8,400 judged. Landscape note: conditions missing. PROGRAMME_REVIEW row: a `contested` work without its rebuttal named. | Corrected. |
| C | The word SYNTHETIC is absent from the amendments and the plan review; the reading records cite the paper without a tag. | Notes added to the plan review and the records. The amendments are frozen and stay as they are; the plan review's note speaks for them. |
| C | The test held strings, not the universal sentences. | 46 tests added: the tables by class and by blind time, every new figure in the running text with the words around it, the sentences with "never", "any" and "no" over every cell they cover, and the words the linearity check changes. |
| C | First page hard to read without statistics. | Rewritten: five lines first, the words defined before use. It is still long; the five lines are what a reader in a hurry needs. |

## Answered, not changed

- **C: the study module imports shapely.** It is an existing dependency of the project, used for the box; no dependency was added. The "numpy and scipy only" rule is the second program's, and it keeps it.
- **A: reviewer's figures not in the evidence file** (35 rows; 4 and 10 rows at 13.5 others for each; the null's median rise of 12 to 18 %; the limits of the placebo product). They are quoted as reviewers' figures and marked where they stand. Recomputing them into the evidence would mean judging again after the result was seen.
- **B: history still holds the removed text.** True, and said on the page. Removing it would need a forced push, which the rules forbid and which would not reach existing clones.
- **A: GB and GC show the label effect less.** They are built with lower triggering; the page says so and does not average it away.

## Slips by the reviewers, for the record

A ran two short calculations without the check for a free slot returning clear, and read the uncommitted judged work directory (SYNTHETIC). C could not run the two other test files for want of a free slot. No reviewer drew a judged batch or read a real earthquake row.

## Found afterwards, by the coordinating session

2027-01-01, on commit `3c34655`. It recounted the main figures from `counts.npz` with a short script of its own; the shares, chances and accuracies it tried agreed with the page.

| Found | Done |
|---|---|
| "At most 3 in 100,000 (every catalogue)" holds with the article's reference only. With the program's rounded reference the largest is 3.3 in 10,000, on the bent scale with missing aftershocks (GC, W6b, median, two days); every value above 3 in 100,000 is on a bent scale. The evidence file has no mean or median with that reference, so the test could not see it. | The page, the ADR and the landscape note name the reference and give the other figure. A new test recounts it from the stored counts. |
| The repository-wide test of refused metrics failed in CI: the judge names an accuracy. | Listed there with its reason: the published claim is an accuracy, and no claim of ours is scored by it. |
| `check.json` held full paths of the machine that ran the study. | Cut to file names; the hashes are unchanged. |
| HANDOVER gave pull request 70 for this study, and a next free ADR number that other open work already uses. | Corrected. |
