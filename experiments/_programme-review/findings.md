# What two reviewers found, and what was done, 2026-12-31

Neither reviewer wrote the review. One recounted the figures with its own program before opening the script (R). One tried to break the argument (A). They read the first version (the first commit of `docs/PROGRAMME_REVIEW.md`).
All 32 findings were accepted at least in part. Nobody re-reviewed the corrected version.

| Finding | Done |
|---|---|
| R1: T7's 56 years pairs 46 episodes with the wrong clock; 52 is right | Fixed in the script and the page. Counts as a failure of mark M5 |
| R2, A3: T4 has 7 eligible events, not 5; the protocol says 6 to 8 more years; 15 events, not 14 | Fixed. The page quotes the protocol |
| R3: Türkiye's 671 comes from a fit that did not converge, and both T1 figures from a suspended interval | Said in the row |
| R4, A2: 7 of 64 false alarms fits an earlier version with 75 events and the same hits; it weakens every power figure | Explained, and both rates are used |
| R5: the 0.53 for transform faults assumes a quiet time of half a cycle | Stated, with 0.02 at 0.7 of a cycle |
| R6: 0.027 is not ETAS-I against ETAS as this project compares them | The row now says unknown |
| R7: 0.042 passes half the time, not four times in five | Said |
| R8: T6's 2.6 treats the control share as known; the plan's two-group test gives 2.73 | Fixed in the script. Counts as a failure of M5 |
| R9: "at most 14 %" is too strong; ADR-0099's nearest case gives up to 19 % | Now 6 to 19 % |
| R10, A4: "every method failed" is too strong | Reworded; INT-BET and WINDOW-BET named |
| R11: T7's "3 to 6 in hand" is a count to 2022-09 | Said, with the projected 10 to 13 |
| R12: T5's expected and detectable effects were in different units | Now both a sequence: 0.27 to 0.47 against 0.09. **The size is enough there; the valid test is missing** |
| R13: two unstated assumptions (5 % coincidence, 1,000 quiet windows) | Stated |
| R14: 0.0008 is a lower limit | "At least" and "about" added |
| R15: FORECASTER_DESIGN § 1.2 explains 49,246 and 5.62 wrongly, with the same result | Not edited: no figure changes, and that design is meant to stay as it was. Recorded here |
| A1: "few unseen foreshocks remain" does not follow from the paper | **The author's error, corrected** in the review, the ADR and three notes. The number left is not known. The order was kept, for another reason: the supplement must be read before any count |
| A5: the range of gains was too narrow, and QuakeGen was missing | Range widened; QuakeGen has a row |
| A6: the supplement is a list of real earthquakes with outcomes, some reserved | Said on the first page, in § 4, § 7, § 8 and the handover, with a rule on what to note |
| A7: experiment 1 would miss a wrong completeness curve, and one rare sequence can decide a mean | Four worlds; the mark applies to an upper limit; M ≥ 7 reported apart |
| A8: the test compared the index with chance; 8 cases miss a weaker effect | A comparison is named; the weak power is printed |
| A9: "removes most of T6's reason to exist" goes too far | Now "as a warning". The M ≥ 4.5 limit is stated. The preprint's 9 of 7,200 in synthetic catalogues supports "not cascades", which the page does not dispute |
| A10: 78 years includes the 25 already used | Said, for T6 and T7 |
| A11: tides stop and magnitude dependence waits on similar sizes | Reason given: the tidal effect is known, so a null teaches nothing; the other is disputed and one result elsewhere would settle it |
| A12: T1 is stopped with an unknown effect | Reason given: the 0.10 margin is out of reach within ten years |
| A13: M5 was a placeholder while other files counted failed marks | Filled in: **failed on two figures**. The count is now two of five everywhere |
| A14: the reserved list was incomplete and disagreed with the literature record | Both corrected |
| A15: the index's main formula and envelope code are public | Said; step A can start without the owner |
| A16: tags incomplete | Corrected |
| A17: no "worth of a null" for ideas without a track | A paragraph added after that table |
