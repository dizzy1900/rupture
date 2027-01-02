# What was settled before the freeze, and where it departs from the plan

**SYNTHETIC catalogues only. No earthquake row was read.** This file is committed with the freeze, before the sealed worlds are opened and before any judged seed is drawn. It reports every setting tried, the checks with known answers (both tries), what the attack on the code changed, and **every place where the frozen code departs from [the plan](plan.md)**. No gain of the model over any rival was looked at to decide anything here: the settings study scores the one model against itself, the checks compare two ways of working out the same thing, and the reviewer of the code was forbidden to compare scores.

Evidence: [design.json](design.json), [penalty.json](penalty.json), [checks-first-try.json](checks-first-try.json), [checks.json](checks.json), the thresholds in `src/rupture/pipelines/told_thresholds.json`.

## 1. Settings (§ 2 of the plan)

The plan's rule: the cheapest setting whose mean score is within 0.0005 of the same model at its dearest setting, on 40 catalogues of the told range at 125, 500 and 2,000 events (purpose 0).

**The dearest setting of the plan could not be run.** Following every event's factor, every value of G and every parent exactly needs tens of millions of numbers for each event. In its place stands a *reference*: 32 draws, 128 events followed, two values of G, renewal at 1/2, 16 parents exact. It costs 4.4 to 4.9 processor seconds a catalogue. An error that the reference shares with the cheaper settings (one or two values of G followed; the curve between edges) cannot show in this study. The curve was checked apart (§ 4).

Mean score less the reference, model with parts A, B and C, 40 catalogues a size:

| Setting (draws, events followed, G, renewal, exact parents) | 125 events | 500 | 2,000 | seconds a catalogue |
|---|---|---|---|---|
| 16, 64, 1, 1/3, 8 | −0.0012 | +0.0001 | +0.0001 | 1.0 to 1.3 |
| 12, 32, 1, 1/3, 4 | −0.0008 | −0.0003 | −0.0002 | 0.7 to 0.9 |

At 125 events, one setting changed at a time from the first row (error of the mean about 0.0003 to 0.0004): 32 draws +0.0000 (1.8 s); renewal at 1/2 −0.0007; two values of G −0.0012; 24 draws with renewal at 1/2 −0.0004 (1.8 s). So with few events the number of draws is what matters.

These figures were made before the code was attacked. The attack led to two mends of the model (§ 4). **After the mends, at 125 events only** (the size that had failed): 16, 64, 1, 1/3, 8 gave −0.0013 ± 0.0003; 12, 32, 1, 1/3, 4 gave −0.0006 ± 0.0005.

**Chosen: 12 draws, 32 events followed, one value of G beside "nothing is missed", renewal at 1/3, 4 parents exact.**

**This does not meet the plan's rule at 125 events** (0.0006 where 0.0005 is allowed; at 500 and 2,000 it met it, measured before the mends only). The one setting tried that met it, 32 draws, costs 2.6 times as much, and the whole judged run would then not fit in the time that is left (§ 5). The frozen model is therefore about 0.0006 to 0.0013 worse at 125 events than it could be made. That works against the model. It is smaller than anything the comparison with fitted ETAS can see, and of the size of a lead between two told models, so it can cost the model a "better" against the earlier told models.

## 2. The generic penalty and the warning's thresholds

- **`etas-penalised`:** strengths 1, 1/2 and 1/4 of the wide law, 60 catalogues of the told range at 125 and 500 events, chosen in its favour: mean scores −1.0966, −1.0844, −1.0878 at 125 and −1.2176, −1.2172, −1.2186 at 500. **Chosen: 1/2**, the best at both sizes.
- **Thresholds of the warning** (the value that 15 of 300 catalogues of the told range exceed, purpose 1, made with the frozen model and settings): 0.0393 at 125 events, 0.0569 at 250, 0.0504 at 500, 0.0307 at 1,000, 0.0287 at 2,000. The file records the hash of the model that made it, and the freeze is refused if they do not belong together.

## 3. Checks with known answers (§ 9): both tries

The first try was made before the code was attacked. The model was then mended, so K1 to K5 and K7 were run again **on new seeds**. K6 and K8 do not touch the model and stand as first run.

| Check | First try | After the mends |
|---|---|---|
| **K1** with every part off it is `etas-prior` (and `form-prior` with B) | **failed by the letter**: largest relative difference of a rate 1.1 × 10⁻⁹ where 10⁻⁹ was allowed; largest difference of a score 1.1 × 10⁻¹⁰ | **failed by the letter**: 4.5 × 10⁻⁹; score 1.6 × 10⁻¹⁰ |
| **K2** its own intervals cover as often as they say | shares passed; ranks **failed** | shares **passed**: 2.43 % and 2.57 % outside the 95 % interval's ends, 25.1 % and 25.1 % outside the quartiles, 150,000 waits. Ranks by the plan's recipe **failed** (mean folded rank 0.56 to 0.63 for the six numbers) |
| **K2b** the ranks again, the belief held as 160 draws | passed | **passed**: 0.48 to 0.51, all within 1.5 errors |
| **K3** a second calculation (the fifth model's own program) | passed | **passed**: −0.0002 at 125, −0.0001 at 500; with scatter off in both, the same |
| **K4** the missing part against its simulator | passed | **passed**: mean 1.009, 1.6 errors, p = 0.07 |
| **K5** nothing carried from catalogue to catalogue | passed | **passed** |
| **K6** *near*: the true law's integrals are exponential | **passed**: mean 0.992, p = 0.08 | not run again |
| **K7** the warning is not dead | passed | **passed**: it went off in 91 of 100 catalogues of the wide law at 500 events and 88 of 100 at 2,000 |
| **K8** the generic rivals are no straw men | **passed in part** | not run again |

**K1 stands as failed by the letter, and is not mended.** The allowed difference was set tighter than the arithmetic can keep: `etas-prior` itself, asked to add up its draws in the opposite order, differs from itself by as much (0.9 to 4.5 × 10⁻⁹). The differences sit in the earliest slots, where a rate is multiplied by a hundred-thousandth of a day. No score differs by more than 2 × 10⁻¹⁰ nats.

**K2's ranks stand as failed by the plan's recipe.** The recipe takes fifteen draws from the few weighted draws the model keeps, and such ranks are not even when the belief is right (with equal weights the folded rank has mean 0.56, not 0.50). The second version takes the rank from 160 weighted draws and passes. **Not checked at all:** the rank of G itself. Only "are events missed or not" is ranked, since the model follows one value of G. The forecast's own intervals, which is what the plan's sentence asks, passed in both tries.

**K8:** neither generic rival is clearly below fitted ETAS at 2,000 events. `etas-wide` is clearly above it at 125 and at 250 events (ahead in 85 and 80 of 100). `etas-penalised` is clearly above at 125 (ahead in 75 of 100, +0.013) **and not at 250** (+0.002, ahead in 70). By the plan the page has to say: **no generic penalty that helps at 250 events was found** among the three strengths tried; the generic rival that does help there is `etas-wide`.

## 4. The attack on the code, and what it changed

One agent that wrote none of the code read the plan and the three modules and was allowed 150 processor seconds (it used 118). It found no leak. It made sixteen findings. All were taken, or are declared here.

**Mended in the model (both worked against it):**

1. **What missing events take from the likelihood.** The weight of a value of G charged the logarithm of the recorded share at every event. That is wrong: an event's size is part of what was seen, and the share cancels against the chance of that size among the sizes that are recorded. The model therefore believed too little that events are missing (0.42 where 0.50 was right, on the reviewer's own catalogues). Mended; a test holds it.
2. **The curve between edges.** The exact part of a forecast is worked out at every fourth edge. Drawn straight between them, single draws had negative rates after a large event. Now a smooth curve is laid through the logarithms and nothing may fall. Against the same calculation at every edge, rates agree within 0.3 % and mean scores within 0.0001 (five catalogues).

**Mended in the program that judges** (each could only have flattered the model): answer 2 said "yes" when cells had no verdict; a harm that showed under only one way of filling in failed answers counted as "nothing that matters"; an entrant refused as a leak was listed and not held back; one failed fit would have stopped the judged run for good; the code that feeds and scores was hashed at the freeze and never compared again; deep losses were not asked over the sizes of a world together; several counts of § 3 and § 8 were missing (share warned where `told-soft` loses, warning rate among undamaged catalogues, the sealed worlds' own line, the smallest gain a cell could show, the sealed files' own labels); any world could be dropped and any value given to a cut; the judged seeds could be drawn by calling a function directly. Each has a unit test.

## 5. Departures from the plan, all made before the freeze

1. **Settings:** the dearest setting was not run, and the chosen one misses the rule at 125 events (§ 1).
2. **Renewal.** The plan says draws are made anew when their worth falls under a share "of their number". The draws are made without part A, so with A on they are worth less than their number from the start and that rule would never stop. The code renews when the worth falls under a third **of what it was at the last fit**. Where a fit starts out worth fewer than three draws, it is never renewed. The worth at the fit is written to every judged row, and the share of catalogues under three will be reported.
3. **Which events keep a factor of their own.** The plan says "the latest events". The code keeps those whose factor matters most for what is still to come. With 32 kept, the worst error of one event's likelihood fell from 0.5 to 0.02.
4. **The levels of G** are exact for the smallest G. For the others they differ from the world's own rule in the first seven seconds after an event.
5. **The switched-off runs.** The plan runs the model without A, without B, without C and without B and C, each with part D. Those four cost more than all the rest of the judged run. They are run **without the second copy** (`only-BC`, `only-AC`, `only-AB`, `only-A`) and compared with the model without D, which costs nothing more. **A part's worth is therefore its worth in the model without D.** The worth of D is `told-soft` less `without-D`, as planned.
6. **The worth of part A is mixed with the number of draws:** a model without A follows 160 draws of the law, one with A follows 12.
7. **The fifth model and the truth** are scored by exact densities, all other entrants in the practice ground's slots. On 17 catalogues the same law scored 0.0002 ± 0.0001 higher the exact way. That favours the fifth model.
8. **The time.** Design, the attack and both tries of the checks cost 1.5 processor hours where 0.9 were planned. The ceiling of 4 hours stands. What is left for the judged run is about 2 hours, not 2.3, and for the reviewers of the result about a quarter of an hour, not half. The cuts are made by the plan's list in the one amendment.

## 6. What the model is, as frozen

`src/rupture/pipelines/told_model.py`, hash A of [freeze.json](freeze.json). Twelve draws of six numbers from what fits the training events under the told range; beside "no scatter", five strengths of scatter between events, each event's factor followed by the waits that come after it; beside "nothing is missed", the one value of G that fits best; a second copy under one wide law with 5 % of the belief beforehand. `told` answers as `etas-wide` when the second copy's share after the training events is above the threshold of its size.
