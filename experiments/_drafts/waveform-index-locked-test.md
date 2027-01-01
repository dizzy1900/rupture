# DRAFT: the rule for one locked test of the waveform index

**A draft with open fields. Not a registration, not accepted, nothing scored.** Written 2027-01-01 from the paper's main text only ([comparison of two blind readings](../_waveform-null/reading/comparison.md)). It follows the [count](waveform-index-count-rule.md), needs 8 or more usable cases there, and needs the owner's yes of its own. **Disclosure, 2027-01-01:** the session that wrote this draft had seen, in one reader's report, a few fragments about the settings of a later paper's preprint (doi 10.1016/j.eqrea.2026.100457). No field here uses them; the owner may want someone else to fill the open fields on the constant, the band and the exponent.
Fields marked **OPEN** must be closed before it can become a registration.

## 1. The claim under test

Lippiello, Petrillo, Godano & Dal Zilio (2025) [`single-study`]: an index Q from the first 45 minutes after an earthquake of magnitude 6 or more is at or above 0.18 for 10 of 11 foreshocks and 4 of 57 others.

**Two questions, in this order.** First: does Q flag foreshock cases it has never seen more often than comparison earthquakes? Second, the one that matters: does it do so beyond what **a plain count of early aftershocks from the same records** does? Q is zero unless at least one large later peak is counted, so part of any success may be that count.

## 2. Before the test: can the index be computed at all?

From the main text, the earlier papers we could open and the code, we could not ([WAVEFORM_INDEX](../../docs/WAVEFORM_INDEX.md) § 2). So the test has a step 0, and stops there if it fails.

- **Step 0, repeat the authors' own values.** With the recipe as the supplement gives it, compute Q for the authors' earthquakes and compare with their printed values. **OPEN:** the pass mark. Proposed: the same side of 0.18 for at least 9 in 10, and within a factor of 3 for at least 8 in 10.
  This needs the supplement's values, so it is done by someone who chooses no rule of this draft.
- If step 0 fails, the test is not of Q. It may go on as a test of a **named stand-in** with a threshold set on the authors' earthquakes, and says so in its title. **OPEN:** whether that is worth the cases. Proposed: no; wait for the authors' code.
- **OPEN, each needing the supplement or the authors:** the constant of the formula; how the plateau and the background are read; the band; the station; the quality rules; the peak rules.

## 3. Cases and comparisons

- Cases: the usable foreshock cases of the count, all of them.
- Comparisons: for each case up to 10 comparison earthquakes of the count, **matched on magnitude and on distance to the station**, without replacement. **OPEN:** the tolerances. Proposed: magnitude within 0.3, distance within a factor of 1.5, nearest in time first.
  A case with fewer than 5 matches is reported and kept; the test is exact only if the matching holds.
- Earthquakes set aside by the count stay out.

## 4. Scoring without the outcome

1. The station is chosen by the count's rule, before any record is opened.
2. Records are cut at 45 minutes after the origin time by a program. Cases and comparisons are mixed and given codes; the scorer does not know which is which, the magnitude of any later earthquake, or the date.
3. **Whether a record is usable** (clipped, gaps, another earthquake in the window, too little above noise) is decided on the cut record by written rules, before its index is computed. **OPEN:** the rules; the supplement has the authors'.
4. **Peaks are counted by a program**, or by two people apart whose counts are both kept. A hand count by one person who knows the cases cannot be part of a locked test. **OPEN:** the program's rules. Proposed: those of Peng et al. (2007) as the earlier papers use them.
5. The same envelopes give the comparator: `n`, the number of counted peaks, and whether there is at least one.

## 5. The tests

| | Question | Test | Level |
|---|---|---|---|
| A | more hits than false alarms | Fisher's exact test on flagged or not (Q ≥ 0.18) by case or comparison, one-sided | 0.025 |
| B | more than the plain count | **OPEN.** Proposed: among earthquakes with at least one counted peak, Fisher's exact test of flagged or not by case or comparison, one-sided. It asks whether Q separates cases among the earthquakes the count already picks out | 0.025 |
| C | against the published size | 4 hits or fewer in 8 exclude a hit share of 10 in 11; one hit or none puts it below 0.53, under even the lower limit of 10 of 11 (0.59) | description |

- A alone is not support for the claim. B is what would be new.
- **OPEN:** whether B should instead compare with what ETAS worlds give. The SYNTHETIC study could not compute Q, so its hit shares are for stand-ins and cannot serve as a null for B.
- No threshold other than 0.18 is tried, and no other `β`. The version with a fitted `β` needs a longer window and has no printed threshold.

## 6. What 8 cases can show

From [WAVEFORM_INDEX](../../docs/WAVEFORM_INDEX.md) § 5 and the review (its figures are against chance, with ten comparisons for each case):

- the published size would almost surely pass test A;
- a hit share of one half would pass it 59 to 74 % of the time, and 30 % only 19 to 33 %;
- against what a plain count reaches through clustering alone in invented worlds (SYNTHETIC, no verdict, no index computed), 8 cases show a hit share of 10 in 11 in an unpaired test with a power of 0.98 if sequences are equally productive, and 0.65 to 0.81, 0.44 to 0.58 and 0.03 to 0.17 if they scatter by 0.35, 0.5 and 0.71, by how the count's hit share is taken. That is not test B, which compares the index with a count from the same records;
- test B has fewer earthquakes in it, and its power is **not worked out**. It depends on how many comparisons have a counted peak, which nobody knows before records are opened.

So a failure would refute the published size, not a weaker effect.

## 7. What is published, whatever happens

The registration, the coded table of every earthquake with its usable flag, `n`, Q and class, the three results, and the list of earthquakes that could not be scored with the reason. A test that stops at step 0 is published as that.

## 8. Not decided here

- Whether to write to the authors for their code and list. That is a separate choice for the owner; nobody has been contacted.
- Whether the 2026 paper that applies the index (doi 10.1016/j.eqrea.2026.100457, unread) changes which earthquakes are unused.
- Who scores. The project has no seismologist; [brief 3](../../docs/expert-questions/3-seismologist-waveform-index.md) asks one.
