# ADR-0117: One plain model told beforehand beats fitted ETAS when events are few, as the models we had do; told wrong it loses to a generic rival in four of six laws, and its warning is silent where it loses

- **Status:** proposed. It registers nothing, sets no range for any region and approves no reading of earthquakes
- **Date:** 2027-01-02 (UTC)
- **Related:** [ADR-0113](0113-pretrained-network.md) (what it left open), [ADR-0111](0111-practice-worlds.md) (the practice worlds and the score), [ADR-0101](0101-gate-chain-and-adaptive-comparators.md) (comparators)
- **Results:** [TOLD_BEFOREHAND](../TOLD_BEFOREHAND.md), whose first page is for the owner
- **Plan and evidence:** [plan](../../experiments/_told-beforehand/plan.md), committed before the model's code; [three sealed worlds](../../experiments/_told-beforehand/sealed/README.md), their hashes pushed before the model's code; [what was settled before the freeze](../../experiments/_told-beforehand/design.md); [amendment](../../experiments/_told-beforehand/amendment.md), before the judged run; [evidence](../evidence/told_beforehand.json); [the simplest rival, after the result](../evidence/told_simplest_rival.json)
- **Code:** `src/rupture/pipelines/told_{model,worlds,run}.py`, `told_thresholds.json`. No built-in name, gate, dependency or CI job
- **What has run:** SYNTHETIC catalogues. **No earthquake row was read**

## Context

ADR-0113 found that what saves events is telling a model beforehand which laws are likely, and left three things open: no plain model had every part at once (each event's own productivity, delays that grow with size, events that go missing after large ones); nothing warned that a catalogue lies outside what the model was told; and nobody had measured what being told wrong costs. A comparator that is told something is only an honest opponent if the last two are known.

## Finding

In time only, 1,860 catalogues in 43 cells, 125 to 2,000 training events, eleven worlds, three of them sealed until the model was frozen. Scores are nats an event, each catalogue's difference limited to ±0.1.

1. **Told right, the model is better than fitted ETAS with few events**: by 0.030, 0.021 and 0.014 with 125, 250 and 500 events where laws come from its range (ahead in 70, 71 and 61 of 80 catalogues), and better than fitted ETAS with a mild generic penalty by 0.020, 0.017 and 0.014. It was never found worse than either in any cell.
2. **With 125 and 250 events most of that gain is a cure for bad fits and not knowledge.** ETAS that is told no range, averages over what fits under one wide law and goes on reading (`etas-wide`) is level with the model where ETAS is right, at every size. Where laws come from the model's range it gets 0.024 of the model's 0.030 at 125 events, 0.013 of 0.021 at 250 and 0.006 of 0.014 at 500, and the model keeps 0.008 to 0.013 over it, from its three parts. The numbers it was told added 0.004 at 125 events, not clearly, and 0.001 or less from 500 on. `etas-wide` is not told nothing: its wide law was drawn around the told range.
3. **The models we already had do as much.** Where laws come from its range it was not clearly above the best earlier model told the same at any size, and was level with the network of ADR-0113. Its one addition: where events go missing it is, with 125 to 500 events, better than every earlier plain model and ahead of the network, which closes that point of ADR-0113.
4. **Told wrong, it lost nothing that matters against fitted ETAS** in 17 of 18 cells (not settled in one). **Against `etas-wide` it lost** in 8 of 18, by 0.003 to 0.005, with 125 and 250 events, in four of six laws. Most of that is the cost of three parts those laws do not have. In the other two laws it led `etas-wide`, by 0.002 to 0.005 and by 0.041 to 0.049. The answer fixed beforehand is "no" because one clear loss is enough under the rule.
5. **The warning was silent where the model lost**: in 41 of the 44 catalogues told wrong on which the model was more than 0.01 below the better ETAS, and in the four laws where it lost it went off no more often than in catalogues of its own range (22 of 480 against 15 of 300). It went off clearly more often in two laws where the model was not losing, and handing over there cost 0.004 to 0.017.
6. Two checks with known answers failed by the letter and are reported as failed (the page, § 4).
7. **After the result a reviewer's simple rivals got much of the gain.** Fitted ETAS stands still through 500 test events while the model reads on. ETAS told nothing and fitted again after every 50 events got 0.018 of the model's 0.029 at 125 events where laws come from its range, and 0.013 of 0.015 where ETAS is right (40 catalogues each; compared directly the model led it by 0.017 ± 0.004 and 0.003 ± 0.001; at 500 events it was run on 14 catalogues only, which settles nothing). A fifty-line ETAS pulled to the middle of the told range and fitted again got 0.027, 0.011 and 0.008 of the model's 0.030, 0.021 and 0.014, and the model stayed 0.006 to 0.009 ahead of it ([§ 8 of the page](../TOLD_BEFOREHAND.md#8-who-attacked-it-and-what-changed); not part of the judged run, no verdict).

## Decision proposed

1. **No model told beforehand becomes a comparator for a real region** until the conditions in [§ 6 of the page](../TOLD_BEFOREHAND.md#6-what-would-have-to-be-true-before-such-a-model-is-a-comparator-for-a-real-region) are met. None is today. No range is set for any region.
2. **A gain of any told model over fitted ETAS is reported beside the gain of an ETAS that is told no range but averages and reads on**, on the same catalogues. A gain over fitted ETAS alone does not count as a gain from knowledge.
3. **A model's own doubt is not taken as a safeguard** until it has been shown to go off where the model loses. This one was not.
4. **This model is not developed further and gets no built-in name** in `rupture practice score`: where laws come from its range it is not clearly above `reacting-prior` or the fifth plain model, told wrong it lost to `etas-wide` in 8 of 18 cells, and its switch never helped.
5. If anything is carried on, still on made-up catalogues and under a plan of its own: whether `etas-wide`, or ETAS simply fitted again as it reads, is a fairer opponent than ETAS fitted once when events are few (here `etas-wide` was better than fitted ETAS in 22 of 43 cells and clearly below in none, **but both were built as rivals and not proposed beforehand, so this is a hypothesis**), and a warning that looks at how each part fits.

## Consequences

- The worlds, seeds, references and scores of ADR-0111 and ADR-0113 are unchanged. No baseline in use changes. No gate, dependency, CI job or real-data runner changes.
- The model, its worlds and its runner stay in the tree as the evidence's code, frozen by hash; a test holds the page to the evidence.

## Alternatives considered

- **A built-in name for the model.** Not earned; see decision 4.
- **A built-in name for `etas-wide`.** It would be the one useful thing to come out of this, and it is left to a plan of its own because it was not what this plan judged.
- **Mending the warning and judging again.** The judged seeds are spent. A new warning needs new seeds and a new plan.
- **A hierarchical ETAS pooled over real regions.** Not tried: it reads earthquakes.

## Limits

The page lists them (§ 5). The heaviest: the told range holds the truth by construction where the model was told right; `etas-wide`'s wide law was drawn around the told range; the sizes outside the range stop at 500 events; the chosen settings cost the model about 0.001 at 125 events; a part's worth was measured on 20 catalogues.

## Review

Two agents attacked the plan before it was committed (24 findings, all taken; without one of them the answer to "told wrong" would not have been "no" but "not settled in 1 cell"). One that designs no model wrote the sealed worlds. One attacked the code before the freeze (16 findings; two faults in the model mended, both against it). After the result one recalculated 542 comparisons from the stored scores with its own arithmetic and scored seven catalogues again: every verdict the same; its list of readings that do not follow changed the page, as § 8 of the page lists. One wrote the simplest rival it could think of; see finding 7. Two then tried to break the finished pull request, one by checking every claim and the order of the commits for itself, one by recounting figures and links: 26 findings, all taken, four of which changed what a reader concludes. Detail in [§ 8 of the page](../TOLD_BEFOREHAND.md#8-who-attacked-it-and-what-changed).
