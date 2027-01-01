# The plan under attack, before any code

> Note, 2027-01-01, after the review of the result: every simulated figure in this record is SYNTHETIC, from runs at small size on batches kept for development. The same holds for the figures in [amendment 1](amendment-1.md) and [amendment 2](amendment-2.md), which are frozen and cannot carry the word themselves.


2027-01-01. Two agents that had not written the plan read its first draft, which was never committed, with the instruction to break it: one on the statistics (S), one as a defender of the published method who wants it treated fairly (D). Both could read the repository, reader A's record and run a minute of arithmetic; neither opened an earthquake list. Reader B's record arrived while they worked. Their 50 findings and what was done are below. The plan and [formats.md](formats.md) were then rewritten, still before any code, and only the rewritten plan is committed.

**The finding that changed the study (S1).** With a constant b and complete data the ratio of two b estimates follows an F distribution, so the colours from noise are arithmetic: at the method's own window sizes noise colours about a third of rows. The first draft's words rested on the chance of two red rows in two, which is the square of one share, and that share was decided by how many events the simulated sequences were given. The verdict was therefore settled by a nuisance choice (the box share) before any run. The study now states everything by the number of events, gives words only for rows with at least one full window, and uses the complete world as the reference for what each fault adds.

**The second (reader B, then D23).** The authors' public program, read by the second reader, takes the largest value of the series after the second event. The first draft had no such value. It is the one null route to "green after a mainshock" that needs no fault in the catalogue at all.

| | Severity | Finding | What was done |
|---|---|---|---|
| S1 | verdict | The words were mostly decided before any run, by event counts | § 2 states the arithmetic; size classes; words for rows with a full window; W1 as reference; the F-distribution value beside W1's pool rows |
| S2 | verdict | The box share thinned small events and not the skeleton, which pushed every world to red | Skeleton events enter a sample with probability `φ`; K2 checks it |
| S3 | verdict | Foreshock and mainshock rows were processed differently by label; nothing separated "what comes next" from "short early window" | Placebo rows P: mainshock cases judged over a foreshock row's window. F against P and P against A are reported |
| S4 | verdict | No world could produce green, so "a point in favour" would have been empty | A magnitude scale that bends (W6a, W6b), tagged as seen in a search summary only; and the peak value |
| S5, D2 | verdict | A 30-day label made one of the two published foreshock rows (67 days) a mainshock case | Follower within 100 days; horizon 200 days; `P_F` built as the two published rows were: one short gap under its setting, one long gap under its setting |
| D3 | verdict | Half the null's foreshock rows had gaps of hours, which the paper does not have | Gap classes; the headline `P_F` uses gaps of 12 hours to 3 days and of 10 to 100 days |
| S6 | verdict | `φ` and the background size are priors; the marginal answer is their choice | Shares over all cases are description only; everything by size class and by reference (box, pool) |
| S7 | verdict | The spatial mix left out selection by b | Not built. § 3.3 and § 10 say so with the reviewer's rough sizes; "not found" does not cover it |
| S8 | verdict | "Under some choice" was a largest of about 6,000 cells with one-at-a-time limits | Words only for named cells; the grid's ranges are description without a word |
| S9, D7 | verdict | The null's analyst was an automaton; the published practice is a cut set by eye | The careful variant, in every headline cell |
| D4 | verdict | Sequences far below the method's window got a colour | Words need a full window. The program as read does give a value from 50 events on; those rows are shown beside |
| D5 | verdict | The linearity check was left out of what gives a verdict | A variant of every named setting; a word that holds only without it says so |
| D6 | number | The pre-cut called "the program's" was ours for mainshock rows | Renamed `plus`; attribution and the stand-in stated in § 4 |
| D8 | number | The 2018 rule used the wrong level and was cut off by the short period | Uses the pre-cut level; period of 60 days; the plan says where it still leaves nothing |
| D9 | verdict | 14 and 30 days are too short for the published observation | 60 and 30 days |
| D10 | verdict | The words leaned against the method between 0.001 and 0.05 | "Rare" below 0.05; the number beside every word; "two of two rows" |
| D11 | verdict | The null was never set beside the claim | `P_F`, `P_M`, `P_table` in PC and in PC2 (planted changes with missing events) beside every null world |
| D12 | wording | Outcomes missing from § 9; the favourable one worded more weakly | All outcomes listed; the favourable one has a full sentence and the same place |
| S10, D1 | blocks | K3 could not pass: the fullest bin of a law starting at 1.0 is 1.1 | Laws start at 0.95; K3 tests the estimator at a given cut and the fullest bin on a large sample |
| S11, D20 | blocks | K4's 0.60 could fail for correct code on short rows | K4 checks the median ratio and the excess over W1, on rows with a full window; its failure is worded as "the code or the procedure as we read it" |
| S12 | number | K6 was empty where applied (probabilities near 10^−5) | Full enumeration on made-up shares; drawn tables in PC |
| S13 | verdict | K8's tolerance could not hold for short rows | Every-event windows below three window lengths; K8 covers references too |
| S14 | number | Limits treated the same cases as independent across cells | One draw of cases for everything; the limits cover sampling only |
| S15, D13 | number | `ψ0` as the upper limit of a largest of hundreds was noise | A fixed grid of `ψ0`; each world's odds ratio placed on it; no largest |
| S16 | number | Years and the 19-to-1 ratio were optimistic | Poisson interval of the count of 2; the null's own ratio at each reading time; 30 beside 19 |
| S17 | number | Powers at point estimates of tiny samples | The grid's end is stated against the exact lower limit 0.16; the mainshock side at 0.46, 18/27 and 0.80 |
| S18 | number | `P_acc` counted nearly empty tables as successes | Dropped |
| S19 | verdict | K7 counted the wrong rows; a cost cut could remove a named setting | K7 on the rows behind each number; no cut removes a named setting |
| S20 | wording | K2's skeleton count had no expected value | First generation against its closed form; small events given the skeleton |
| S21 | coverage | K1 never checked a chain, a far case or the pool path | Stored; at least 30 compared rows with a value in each world |
| S22 | number | Printed sizes were all-time counts; one world was 2.4 times smaller | Recomputed for 200 days |
| S23, S25 | wording | Definitions open to two readings; "exactly" too strict; a slow power recipe | Stated in formats.md; tolerances; the direct computation allowed |
| S24 | wording | The linearity check passes almost anything | Its removal rate is reported and said if near zero |
| D14 | wording | "A fair test" changed the claim it tests | Renamed "sizes for a test"; scoring among coloured rows noted; the rule is to be agreed with the authors |
| D15 | number | W2b is harsher than the authors report and used below its fitted range | Said in the table; a word found only in W2b, W4b or W5 does not carry the headline |
| D16 | number | W4's unrelated weights are an assumption; W4b is strong | Marked as our construction with the spread it adds |
| D17 | number | The pool always supplies a reference, so the usable share is not comparable with 29 of 58 | Pool rows reported apart; the comparison dropped |
| D18 | wording | Arm X read as an accusation and chose with the answer in hand | Only the blind time varies; kindest and least kind both shown; in no summary |
| D19, S23 | number | p = 0.014 is the less generous of two | Both printed |
| D21, D22 | wording | The know-nothing comparison was one-sided; details of the table missing | § 2 rewritten: both accuracies in one sentence, 0.69, the marked yellow row, the offshore rows, the paper's 80 % |
| D23 | wording | "The three published applications" claimed too much | "Three named settings" with what is and is not published in them; the peak is now run |
| D24 | wording | § 10 did not list everything unopened, and might claim to be first | Listed; "we do not claim to be first" |
| D25 | wording | Limits need a direction | § 3.3 |

**Added from reader B, not from a reviewer.** Two readings of every named setting, the text's and the program's (reference as a rounded mean of a series with early short windows; strict limits; the peak with early short windows). The doubt about what "a larger one followed" means, with one row of 1992 that another definition would score differently (from memory, unconfirmed). The null route by which a period rich in larger events both has a low b and triggers more, which F against P measures.

**Not taken up.**
- Selection by b in a spatial mix (S7). It needs skeletons at several b with other parameters held, and two of the three published parameter sets run away when b is lowered. Named in § 3.3 and § 10.
- A second follow window as an arm (S5). The 100-day label with gap classes covers the two published gaps.
- A verdict within each size class (S6). Words are given for rows with a full window, and the headline must name the class if the two upper classes differ.
- A chi-square test of the fullest bin against its exact distribution (S10). K1 compares the fullest bin of every sample with the second program instead.
- Scaling the blind time with magnitude (D7, second form). The careful cut does the same work with one parameter fewer.

**What the reviewers confirmed.** The published-table figures (0.952, 0.905, 0.931, 0.974, 0.83, p = 0.014). The Poisson mean of the small events continues each world's law in expectation, and with `φ = 1` selection on the follower does not bias b in the complete world. The half-bin estimator is the standard one and its bias is 0.4 to 0.6 % in the limit. Yellow as neutral, the 58 as candidates, second events counted as "none followed", the median of the window series as reference, the nearest events as one sample, a new background for the follower's box: all match reader A's record. The conditional test with a null odds ratio other than 1 is the right test, and one-sided 0.025 is the house convention.
