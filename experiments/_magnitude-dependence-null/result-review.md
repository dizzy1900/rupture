# The results reviewed: what three reviewers found, and what was done

Written 2027-01-01. **SYNTHETIC** study; nothing here touches a real catalogue.

Three agents that wrote neither the plan, the program, the judge nor the page read the results after they were first committed (`468295c`): one recomputed the main tables with a script of its own from the per-catalogue file and then attacked the wording ("R"); one attacked the statistics and then read as a defender of the published claim ("S", "D", "A"); one made mechanical checks ("M"). Together they returned 68 findings, many of them the same fault seen three times. **None disputes a figure in a table**: every mean, spread, percentile and count recomputed agrees with the page and the evidence file. All of them concern sentences.

The first wording was wrong or one-sided in several places, in both directions. Git keeps it. What was done about each finding follows; "page" is [docs/MAGNITUDE_DEPENDENCE_NULL.md](../../docs/MAGNITUDE_DEPENDENCE_NULL.md).

Two small calculations were added after the review, from the committed per-catalogue figures only, and are labelled as not in the plan wherever they are used: [after_review.py](after_review.py), [after_review.json](after_review.json).

## False or broken, now corrected

| Finding | What was wrong | What was done |
|---|---|---|
| R1, M2 | "Our null worlds stayed below their yardsticks" was false: seven of ten null worlds put catalogues above 8.12 nats | Said as it is: the two worlds nearest the authors' nulls never passed; others did, up to 15 of 256 |
| R2, S1, M1 | "Missing aftershocks made the smooth law beat the plain one by 2 to 3 nats": those are differences from the complete world, where the smooth law loses 2.3. In absolute terms it is level with plain laws | Item 5 of the first page and § 5.4 rewritten; the heading is now "not tested at a realistic exposure"; § 5.4's table has a column for the smooth law's gain in each world; the sentence about a dependence against plain laws is limited to R5. ADR, ROADMAP and review note changed to match |
| R3, M4, D4 | The plan says every headline opens with "our version of the procedure or of the worlds is not the authors'" once the check against their nulls fails. None did | It now opens "In short" and the ADR's Finding, and stands in the four dated notes. The page says we have no means of telling program from worlds, and that the planted shares and the counts of earthquakes may therefore understate the authors' |
| M5, R5 | 8.82 was called a figure "after a cut"; it is the forward period. 7.55 was written 7.5 | Corrected everywhere |
| M18 | Two links to ADR-0064 were broken | Corrected |
| R16, S8, M8 | "1.5 to 2.8" in § 7 and § 9 against 1.5 to 3.8 elsewhere | 3.8 everywhere; "so these are floors" is now "if a real catalogue behaves like our null worlds, these counts are too low" |
| M26 | "three test files" | Four |

## One-sided, now balanced

| Finding | What was wrong | What was done |
|---|---|---|
| R4, S3 | "Together with the rest of the published result it came out in none. That stands in the claim's favour": the whole primary result almost never comes out with the law planted either (1 of 256; 0 of 767), and in sequence-rich worlds 24.84 is as rare with the law as without | The first page now says where the gain separates (plain worlds: 0 of 256 each against 12 of 256) and where it does not (sequence-rich), that the contrast separates better (no null catalogue; 109 of 256 and 69 of 255 planted), and that the absence of the whole primary result "carries little" |
| R5, S6, D1, M6, M19 | The first page headlined "up to 11 of 256" for the figures near 8 nats without the dynamic threshold (0 and 2 to 6), without the planted counterpart (110 and 125 of 255), with words beyond the numbers ("about 4 in 100 where the authors' nulls suggest 1 in 100") and without saying it is the largest of many cells | The dynamic threshold comes first, as the plan asks; planted shares stand beside the null ones for 16.00, 14.87 and the caps; the comparison with the authors' 1 in 100 is gone and "the authors print no null after a cut" is said; "the largest of 47 pairs" is said; the idle cap's 12 of 256 is named in § 5.2; the amended sentence on what 256 catalogues can tell is in § 5.2. § 6 has a new table of the planted worlds' shares with the contrast |
| R9, M3, S11 | "The figures after the cuts sit where a planted law puts them" generalised from the one plain planted world | Limited to that world; the sequence-rich planted worlds' counts stand beside it; the idle caps are named; the "at most" shares are given |
| M15 | The published fall of the gain under the cuts was turned into support | Said as a point against the law alone explaining the published figures; the authors' account is named as untested here |
| D2 | The page kept the cautions of the plan's § 2 and dropped several supports of the claim | § 2 now carries the backcast with its caveat, the frozen periods outside the swarm cell, the forward losses of the moved corner, the argument from shape with the authors' own limit on it, and the 2019 study's incompleteness nulls beside its 7.9 % |
| R12, D3, M12 | "The authors say as much ... two swarms hold most of the rest" is in no reading; the plan's "0.86 of the printed error, not in itself a discrepancy" was dropped | Rewritten from what is printed, with the plan's sentence |
| R10, M17 | The median contrasts of A2 and A6 beside the authors' 0.046 and 0.045 were missing | Added to § 4 and the limits: ours are near zero, so our two worlds are milder than their nulls |
| A3 | ADR decision 2 made the null shares a standing companion to the claim | Now: if the figures are quoted, null and planted together, as invented, ours, no verdict, not the authors' program |

## Too firm, now qualified

| Finding | What was wrong | What was done |
|---|---|---|
| S2 | 1,536 and 1,019 are not that many independent catalogues; no upper limit beside "not found"; R5's failed draws | The pooled numbers are gone. Counts are given by world with the 1.2 % limit; § 5.2 says which worlds are the same draws and that the eight sequence-rich catalogues are five distinct ones (checked in after_review.json); § 5.1 says R5's judged catalogues are the calmer ones |
| S4 | "76 of 255, limits 25 to 35 %" ignores the error of the null's 95th percentile | A resampling of both worlds (not in the plan) gives 4 to 62 in 100 for PR39, 2 to 41 and 20 to 70 for the other two; given in § 1, § 6 and the ADR. The column of exact limits is dropped from § 7 and "30 of 100" with it |
| R6, S5, M9 | "29,000 to 36,000" dropped the third sequence-rich world (210,226), and stood without "extrapolation", "no cut" or any range; "sufficed here" was never run | Every occurrence now says by extrapolation, without a cut, invented worlds; the range is 29,000 to 210,000; resampled ranges stand beside each figure (2,900 to 4,200; 20,700 to 40,700; 19,900 to 64,700; 64,200 to 653,200); § 9 no longer says "sufficed" |
| R7 | "The method found it, and the cuts did not lose it" as a heading | Now: nearly always in the plain world, far less often in the sequence-rich ones |
| R8, M13 | "24 % in the sequence-rich one" is outside the plan's sentence, and arm O was not reported | 12 % for PA39 and PA74 only; what not knowing the parents and fitting the constants each cost is given; PR39's row is called description |
| S10 | "A fair test counts large sequences, not earthquakes" asserted a mechanism labelled untested elsewhere | The families are said to differ in three things, untested which matters; the three ways the published catalogue resembles one family or the other are set side by side in § 7 and the limits |
| R17 | The extrapolation's three assumptions were not named | Named in § 7 |
| R18, S9 | The look after K3 covered one of five failing places; the contrast's pass owed to the number of catalogues; the regularisation is ours; the residual was missing from § 1 and the ADR | All four said in § 4; the residual and "one of five places" in § 1 and the ADR |
| R19, S7 | "Makes the test fire" for A3 and A7 goes past the plan's rule; the reason for the small printed error was given as established; "our use" missing from § 1 | Only A4 is "clear of A1"; the reason is "a likely reason ... not tested directly", with the sequence-rich planted worlds it does not account for; "our use" added in § 1 and the ADR |
| M16 | The plan's outcome sentence was quoted without its second half | Quoted in full, with what "more than rarely" means |
| A1 | ADR decisions 3 and 4 bound a future test to a joint statistic whose power was never measured, and to a matching this study did not achieve | Recast as what a later plan must take up and justify from its own simulations; the repeat comes first (decision 6) |
| A2 | The review's row was replaced although the ADR is only proposed | The row keeps its older figure, marked as a rule of 4 nats with no scatter, beside the new ones marked as extrapolated; the ADR's consequence says so |
| R13, M22 | "We expect no figure to move by more than its error" | "by about their errors and the picture to stay" |
| S12 | "holds only for a catalogue with few large sequences" | "came from a rule of 4 nats with no scatter and now stands beside these figures in its row; that the plain world's figure falls inside it is chance" |
| D5 | "Reached", a word the plan defines, used for cells that are "rare" or "in between" | "Came out in" throughout |

## Small things

| Finding | What was done |
|---|---|
| R14, M10 | "the sequence-rich worlds with missing aftershocks" miss the first-hour share; R1 does not. Corrected on the page and in RELEASE_STATUS |
| R15, M11 | A2 named: with few sequences missing aftershocks did not move the gains and moved the contrast by 0.01; R5's 0.12 is credited to the faults together; the share is "after a magnitude 4 or more", 0.3 % to 2.4 % |
| M7 | Spreads are 2.1 to 2.9 and 4.6 to 6.8; the ADR says "about 5 to 19" |
| R20, M14 | "2.8 times as much"; "within 4 %"; R5's 251 judged catalogues |
| M20 | Heading of item 4: too small where nothing is there, most of all where sequences are large |
| M21 | The variant's counts for R2b and R5 added |
| M23 | § 3 now says that family R stops at magnitude 6.5 and that its planted worlds have a lower productivity (amendment 1) |
| M24 | K1 "from the plan and the formats"; K7 and K9 worded as the plan has them |
| M28 | "a tenth to three tenths"; "the one question of the brief" dropped; "about 93 MB" |
| R11 | The planted worlds' shares with the contrast are a new table in § 6; the other quantities of plan § 5 that the page leaves out are named there with their keys in the evidence file |
| M25 | The test now asserts whole phrases and not substrings, holds the published figures, the K3 table and the look afterwards by row, and holds the first page's counts, ranges and test rates. The errors of the first wording passed 21 tests; each kind now has a test that would fail on it |
| M27 | The reviewer counted more than 15 quoted words of the preprint in each reading record (16 in reader A's; 12 of running text and eight quoted headings in reader B's). Two phrases in reader A's and the eight headings in reader B's are now paraphrased, with a dated note at the head of each; nothing else in them changed |

## Not changed, and why

- **The mark K3 is not restated and the run is not repeated.** The plan says a failed mark is not repaired within it. A repeat is the owner's decision.
- **No extrapolation after the dynamic cut.** Two reviewers note that the authors applied the cut and that it raises the share found. It was not in the plan; the page says so and gives the simulated shares after the cut instead.
- **The sequence-rich worlds stay in the results** although they are ours and miss the published exposure once events go missing. They are labelled so wherever their figures stand, and the plan ran them for the reason the defender gave before the run: the authors' own constants give almost no sequences.

## A fourth agent checked the corrections

An agent that wrote none of this read the corrected documents (`b8b7f77`) against the 68 findings, recomputed every count, mean and spread in the changed sentences from the per-catalogue file, and read the first section whole. Of the 41 blocker and major findings it found 34 fixed, 7 partly fixed and none unfixed. It also found that the corrections had brought in errors of their own, and that this file overstated in three places. All are corrected:

| What it found | What was done |
|---|---|
| The ROADMAP note gave the caps' planted counts to "the rate caps and the later period", left out 16.00, and blamed "a program" where the page has no means of telling program from worlds | The note is rewritten; the ADR's decision 2 and § 7 now say "version of the procedure" too |
| "None of these known closer than a factor of about two" is false for the plain world's 3,400, whose range is a factor of 1.4 from end to end; the others are 2.0, 3.3 and 10 | Said as it is in § 1, § 9 and the review note |
| "With few sequences, nothing moved": the gains did not, but catalogue by catalogue the contrast moved by +0.0115 ± 0.0005 | "The gains did not move, and the contrast by only 0.01", in § 1, § 5.4 and here |
| 125 of 255 belongs to 7.55 and 110 to 8.25; "In short" had them the other way | Ordered everywhere |
| § 2: "31.57 ± 8.94 together" read as the sum of the parts outside the swarm cell; it is the two periods whole | Reworded |
| § 1 said the review's older range "is replaced" while the ADR and the row keep it | § 1 now says it stands beside the new figures |
| "235 of 256 of our catalogues with the dependence planted" is the plain planted world alone; the check failed by two catalogues (it fails at 236 or fewer) | Scope said in § 1, the ADR and HANDOVER; § 4 gives the margin and the sequence-rich planted worlds' counts (107 of 255, 72 and 109 of 256) |
| Planted shares were still missing beside the null ones for 16.00 and 14.87 | Added in "In short", item 3, the ADR and the notes |
| "Up to 11 of 256" without "where the cap acts" outside § 5.2 | Added in the ADR and the notes |
| "Too small by 1.9" for four worlds at 1.89 to 1.97 | "About 1.9 to 2.0" |
| "One with nothing wrong": two worlds have nothing wrong | Corrected |
| Item 4 left out that the printed error is about right where the law is planted in the plain world | Added |
| "Yardstick" was not explained in § 1; "found" was used in two senses | The opening says what the yardstick is; the limits say "passes the authors' yardstick" |
| The test read only the page | A test now holds the ADR and the four notes to the main counts |
| The first section runs to about 2,500 words and its fourth "In short" line was hard to follow | That line is cut to one comparison for each cut. The section is still longer than a page; the five "In short" lines and the decisions are what a busy reader needs |

It judged that none of this changes the picture or the absence of a verdict.
