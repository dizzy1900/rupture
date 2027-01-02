# ADR-0111: Practice worlds are an optional first step for a new model; on them the repository's network finds one planted pattern of two

- **Status:** accepted. It registers nothing and approves no reading of earthquakes
- **Date:** 2027-01-01 (UTC)
- **Decided by:** the owner, 2027-01-02 (UTC), who was asked to "mark proposals 0105, 0107, 0108, 0110, 0111 and 0112 as accepted, in one pull request" and answered "Accept all six". No outside expert has read this record, and accepting it allows no run on real earthquakes. Item 2 is a habit and not a gate
- **Related:** [ADR-0105](0105-predictability-budget.md) (what is left beyond ETAS cannot be measured), [ADR-0101](0101-gate-chain-and-adaptive-comparators.md) (comparator C2), [ADR-0056](0056-preregistration-by-git-ancestry.md) (untouched)
- **Results and how to use it:** [PRACTICE_WORLDS](../PRACTICE_WORLDS.md), whose first page is for the owner
- **Plan and evidence:** [plan](../../experiments/_practice-worlds/plan.md), committed before the code; [amendment](../../experiments/_practice-worlds/amendment-sizes.md), before the first judged seed; [`practice_worlds.json`](../evidence/practice_worlds.json); [the second calculation](../evidence/practice_worlds_ceiling.json)
- **Code:** `src/rupture/pipelines/practice_{worlds,entrants,run}.py`, `src/rupture/commands/practice.py`
- **What has run:** SYNTHETIC catalogues. **No earthquake row was read**

## Context

Somebody new could not score a model here in an afternoon: no command does it, a clone has no catalogues, and a real score needs a registration and the owner's yes. None of that can be relaxed for real data.
And ADR-0105 left a doubt over every null result of a learned model: on real catalogues nobody knows what there was to find.

Made-up catalogues answer both. Their law is known, they cost nothing, and there is nothing to protect from being read.

## Finding

In time only, 200 catalogues a cell, 125 to 8,000 training events, 500 test events each, against ETAS fitted to the same events and against the best ETAS for that world and size:

1. **Where ETAS is right, the network shows no false gain,** and none where small events are missing.
2. **The first planted pattern (aftershocks made to start later after larger events): found from 250 training events on,** with 100,000 test events to judge by. 19 % of what could be found at 250, 66 % at 1,000, 87 % at 8,000. One catalogue with 1,000 training events needs about 900 test events or more. With 250, no number of test events is enough for one catalogue: about three fits in ten are no better than the best ETAS.
   **It depends on where the pattern lies.** Afterwards, not judged, all delays were moved. Ten times shorter: not found at 250 or 1,000 events, though more was there to find. Three and ten times longer: found at 1,000, not at 250. The network's six time scales are fixed, and the planted delays lie on them.
3. **The second planted pattern (productivity made to differ between events of one size): not found at any size up to 8,000.** The network's form cannot hold it. The adapting comparator C2 found 25 to 31 % of it from 2,000 events.
4. **A gain over fitted ETAS is not a finding.** With 125 events the network gained 0.011 clearly, and the best ETAS gained more.
5. **A leak looks like a small gain.** Fitted on the test events as well, the network "gained" 0.005 over ETAS at 1,000 events where nothing was to be found. The check against the true law noticed it at 125 and 250 events only.
6. Of the 0.10 nats in ADR-0105's world with a map, a filter that knows the law gets about a tenth from the catalogue.

## Decision

1. Keep `rupture practice` as an **optional first step** for anybody with a new model. It is not a gate, not evidence for a claim, and not a substitute for a registration.
2. As a habit, somebody who proposes a learned model for real data first shows here that it finds a planted pattern of the kind it claims, and shows nothing where there is nothing. If no world plants that kind, they add one.
3. A practice score never stands beside a score from a real catalogue. Everything the tool writes says SYNTHETIC.
4. A null result of a learned model is reported with what its form could not have expressed.

## Consequences

- A newcomer has one command, `uv run rupture practice score my_model.py:MyModel`. The command takes no data. Its Python functions could be handed rows by somebody who set out to, and the number would mean nothing.
- No gate, dependency, CI job, registration rule or real-data runner changes.
- The worlds are code to keep: a changed law, seed or reference makes earlier practice scores incomparable.

## Alternatives considered

- **Real catalogues with a looser rule for newcomers.** Refused: every look at test data is spent.
- **A world with a map.** Left out: fitting takes far longer, so neither the ten minutes nor 200 catalogues a cell would hold. It is the first thing to add if somebody needs it.
- **A network that can adapt.** Not tried. It is the natural next entrant, and *hidden* is the world for it.
- **Making it a gate.** Refused: it would test one narrow thing and look like a seal of approval.

## Limits

The page lists them (§ 5). The heaviest: we knew what was hidden and how strongly, trial runs had shown the network finding the first pattern before the plan was written, and two patterns of one strength each say nothing about others. No seismologist or statistician has read this.

## Review

Two agents attacked the plan before it was committed, one its statistics and one its design. A third calculated the ceilings with its own program. A fourth attacked the code before any judged seed was drawn. A fifth used the tool as a newcomer. What they changed is in the plan § 9, the amendment and the history.

Three more attacked the finished result. One recounted every figure and found none wrong. One repeated the main finding with its own simulator and score (+0.024 ± 0.002 over the best ETAS at 1,000 events, against our 0.021 ± 0.001), and saw that the planted delays lie on the network's own time scales; the trial at other delays was made because of it. One attacked the wording: the figure of 270,000 test events for one catalogue at 250 training events is withdrawn, since no number is enough there.
