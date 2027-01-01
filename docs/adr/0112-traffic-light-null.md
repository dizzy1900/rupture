# ADR-0112: With a b that never changes, the traffic-light procedure gives the published green rows only under one unprinted value rule, and red rows when early aftershocks are missing; a later test fixes the rule beforehand

- **Status:** proposed
- **Date:** 2027-01-01 (UTC)
- **Related:** [ADR-0104](0104-programme-order-by-power.md) (the order of the programme; the traffic light is the row it marks "wait"); [ADR-0083](0083-batched-etas-simulator.md) (the simulator used); [ADR-0082](0082-inference-under-clustering.md) (intervals suspended); [ADR-0064](0064-data-vintage-and-the-second-clock.md) (the catalogue as it stood); [ADR-0108](0108-eepas-null.md) and [ADR-0110](0110-waveform-index-reading-and-null.md) (nulls of the same kind)
- **Results:** [TRAFFIC_LIGHT_NULL](../TRAFFIC_LIGHT_NULL.md), whose first page is for the owner
- **Plan and evidence:** [plan](../../experiments/_traffic-light-null/plan.md), committed before the code and attacked before it was committed; two amendments, both before any judged batch; [the two readings compared](../../experiments/_traffic-light-null/reading/comparison.md); [evidence](../evidence/traffic_light_null.json)
- **What has run:** a reading of the published procedure by two readers apart, which ran nothing; 170,000 SYNTHETIC sequences with a constant b, of which 6,000 foreshock cases and 2,400 mainshock cases were judged in eleven kinds of catalogue; a second program that recomputed every figure; and a review of the result by agents that did not write it ([what they found](../../experiments/_traffic-light-null/result-review.md)). All marks fixed beforehand were met. No real earthquake row was read, fitted or scored; nothing was registered; nobody was contacted.

## Context

Gulia & Wiemer (2019, Nature 574) [`contested`] report that the b-value falls by 10 % or more after a first earthquake that a larger one follows ("red") and rises by 10 % or more after a mainshock ("green"), right for 95 % of sequences. Dascher-Cousineau, Lay & Brodsky (2020, SRL, doi 10.1785/0220200082) [`single-study`] found the result sensitive to the analyst's choices on one sequence; the Comment and Reply of 2021 did not settle it. The programme review marked the method "wait". Nobody, as far as about 30 searches and two readings found, has published what the procedure gives on catalogues in which b never changes.

## Finding

1. **The published 95 % is 20 of 21.** Of 58 candidates 29 have a value; 8 are yellow and left out; 18 are green and 3 red. "Every sequence is a mainshock" scores 19 of 21 on the same rows. The method is ahead by one row in plain accuracy and by 0.974 against 0.5 in balanced accuracy, on two foreshock rows that are the two case studies of the same article. Our pages said "95 % of 58 sequences"; that was wrong.
2. **The sources do not fix the procedure.** Open in what was read: the value taken from the window series of a mainshock (the public program takes the largest window for the two sequences it covers; the text says nothing, and there is no program for the other 25); the blind time, chosen for each sequence; the cut; the reference (median in the text; rounded mean in the program); what "a larger one followed" means; why 29 candidates have no value.
3. **SYNTHETIC, all marks met.** For sequences with at least one full window, three skeleton worlds:
   - **Perfect catalogue.** With the mean of the windows a row is red for 0.051 to 0.071 and green for 0.055 to 0.088, whatever followed. Two red rows of two, as published, came out 0.0018 to 0.01 of the time ("rare" in all three worlds and both readings).
   - **Early aftershocks missing**, by the curve the method's 2018 paper uses (Helmstetter et al. 2006), the program's cut and a blind time of 1 hour: red for 0.41 to 0.55 of first earthquakes that a larger one followed and 0.4 to 0.54 of those that nothing followed. Two of two red: 0.068 to 0.15 ("reached" in one world; fewer than 100 rows in the other two). With the cut at the true completeness level most of these rows have no value, and there are too few to say more.
   - **Green after a mainshock.** With the largest window: green for 0.61 to 0.72 in the perfect catalogue (published 0.67), and at least 18 green with at most 1 red of 27 came out 0.33 to 0.79 of the time ("reached"). With the mean: green for 0.078 to 0.088, and the published green side at most 3.9 × 10^−6 in every null catalogue with the program's cut ("not found in what was tried"). With a bent magnitude scale and the careful cut it came out 0.014 to 0.073, and foreshock rows turned green as well.
   - **The whole table.** With the largest window 0.0016 to 0.0051 in the perfect catalogue ("rare"), 0.015 to 0.068 with early aftershocks missing ("in between" in one world, too few rows in two), and "reached" only in the two harshest worlds of one skeleton world. With the mean never above 2.4 × 10^−7. With the published changes planted: 0.58 to 0.77.
   - **Accuracy.** With the largest window a catalogue without a signal scores 0.98 to 0.99 the paper's way, and 0.76 to 0.82 balanced (0.95 to 0.98 with early aftershocks missing). With the mean about one half on both.
   - **Real time.** Over 24 rules, the odds of red for first earthquakes that a larger one followed were 0.6 to 2.9 times those of the others in the catalogues without a bent scale. Part of that is a real route without a change of b: more active sequences lose more small events.
4. **A fair test** against odds of 3 needs 4 foreshock rows and 76 others if the light is as good as published, 10 and 190 if it is red for 3 in 4 with 1 false alarm in 10, and 40 and 760 if it is red for half. At the method's own rate of usable foreshock rows, 2 in about 34 years in four regions, 4 rows are 68 years (19 to 561).

## Decision proposed

1. **Rupture does not quote "95 %" for this method without "20 of 21, ahead of knowing nothing by one row"**, and gives balanced accuracy beside plain accuracy for any claim about foreshocks, where one kind is about 1 in 20.
2. **The published result is not called an artefact, and not called confirmed.** If the mainshock values are means, the null does not reproduce it, which is a point in its favour. If they are largest windows, the green rows carry no information. Which it is, is not printed.
3. **A later test on real data fixes beforehand**: the whole rule including the value rule (a mean, a median or one value; not the largest window), the reading time, the definition of "a larger one followed" and the list of sequences; reads the catalogue as it stood at the reading time (ADR-0064); carries placebo rows; and is judged by the odds ratio of red against a bound of at least 3 and by balanced accuracy with yellow counted. A null like this one is run with that exact rule first.
4. **Nobody who took part here chooses the rule of such a test.** Both readers and both reviewers of the plan have seen the method's results for earthquakes of the reserved periods ([comparison](../../experiments/_traffic-light-null/reading/comparison.md) § 5).
5. **The row of the programme review stays "wait"**, with a second reason beside real-time catalogues: the rule is not fixed until the authors say how the values were taken, or a registration fixes it.
6. **The code stays** as a description tool. No command of `rupture` calls it; no gate, dependency or CI job is added.

## Consequences

- The programme review, the research landscape, the roadmap, the ledger and the handover get dated notes; the figure "95 % of 58 sequences" is corrected by note.
- The owner is asked whether to accept this ADR, whether to ask the authors how the 25 values were computed, and who may open the unread sources. Nothing is drafted for real data.
- Not covered: the 2024 version with another estimator, selection of sequences by b, the 3 km box, the choice of plane, the start date of the background, revised catalogues. "Not found" does not extend to them.

## Alternatives considered

- **Pick one reading of the procedure and give one number.** Rejected: the sources are silent, and the answer turns on exactly the choice they leave open.
- **Call the green rows an artefact of the largest window.** Rejected: the program covers two sequences, and we do not know how the other 25 were computed.
- **Draft the registration now.** Rejected: its rule would be chosen by people who have seen results for the reserved earthquakes.
