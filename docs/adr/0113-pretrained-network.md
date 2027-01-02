# ADR-0113: A network trained beforehand on made-up catalogues finds both planted patterns no better than plain models told the same, and does not go to real earthquakes

- **Status:** proposed. It registers nothing and approves no reading of earthquakes
- **Date:** 2027-01-01 (UTC)
- **Related:** [ADR-0111](0111-practice-worlds.md) (the practice worlds and what the present network missed), [ADR-0105](0105-predictability-budget.md), [ADR-0101](0101-gate-chain-and-adaptive-comparators.md) (comparator C2)
- **Results:** [PRETRAINED_NETWORK](../PRETRAINED_NETWORK.md), whose first page is for the owner
- **Plan and evidence:** [plan](../../experiments/_pretrained-network/plan.md), committed before the code; [what was tried before the freeze](../../experiments/_pretrained-network/design.md); [amendment](../../experiments/_pretrained-network/amendment.md), before the first judged seed; [evidence](../evidence/pretrained_network.json); [a fifth plain model, after the result](../evidence/pretrained_fifth_model.json)
- **Code:** `src/rupture/pipelines/pretrained_{worlds,network,run}.py`, `etas_prior.py`; two built-in names of `rupture practice score`
- **What has run:** SYNTHETIC catalogues. **No earthquake row was read**

## Context

ADR-0111 left two limits of the repository's network: it cannot say that one event is unusually productive, and with 250 events about three fits in ten are no better than the best ETAS. Real regions give few events. A network trained beforehand on simulated catalogues only has to read a new one. But if that helps, it may be only because it was told which laws are likely, and ETAS can be told that too.

## Finding

In time only, 100 catalogues a cell (50 at 8,000 events), 125 to 8,000 training events, six worlds, one of them sealed until the network was frozen:

1. **Events of very different productivity (*hidden*): found from 125 events on.** In the judged run the network was clearly above all four plain models told the same range beforehand, by 0.005 to 0.006 nats an event over the strongest, at every size. None of the four could give each event a productivity of its own. **After the result a reviewer wrote one that can. On the same catalogues it was level with the network at 125 events and 0.0028 ± 0.0005 above it at 1,000.** So the lead was a missing part in the plain models, and not something only a network does.
2. **Delays that grow with size (*clock*): found from 125 events on, where the present network needs 250. A plain model told the same does slightly better**, by 0.002 to 0.006.
3. **The same network fitted to one catalogue only did not find *hidden* at any size.** It was a poor fit, so the idea of a network that adapts is not refuted by this.
4. **Where ETAS is right** its mean score is never above the truth's, which would mean a leak. It costs 0.001 to 0.002 from 1,000 events on. With few events ETAS told the same gains more than the network.
5. **Outside its range it loses:** 0.004 to 0.006 against fitted ETAS from 500 events on, and more events do not cure it. Whether it sees patterns that are not there, or only starts from wrong numbers, cannot be told from the score.
6. **In the blind world it was no better than the best of the four plain models, and with 250 to 2,000 events worse than the present network** fitted to that one catalogue, by 0.018 to 0.040 (not run at 8,000). It got little of a law it had never practised.
7. It learns gaps in a catalogue as readily as patterns (*missing*, from 500 events on). There it stays 0.003 to 0.005 above every plain model, the fifth included at the one size tried: none of them can say that events are missing, and none that can was written.

## Decision proposed

1. **No network trained beforehand is proposed for real earthquakes** until the conditions in [§ 5 of the page](../PRETRAINED_NETWORK.md#5-what-would-have-to-be-true-before-anybody-proposes-this-for-real-earthquakes) are met. None is today.
2. **Any model trained beforehand is compared with the best plain model told the same beforehand**, one that can express what the network was trained on, and with a model fitted to the same catalogue alone. A gain over ordinary fitted ETAS does not count as a gain of the network.
3. What it was trained on, and what was left out, is reported with every score.
4. This network is not developed further. If anything is carried on, still on made-up catalogues, it is the plain models told beforehand.

## Consequences

- `pretrained` and `reacting-prior` are built-in names of `rupture practice score`. Weights (0.65 MB) and prior (0.15 MB) are committed, labelled SYNTHETIC.
- The worlds, seeds, references and score of ADR-0111 are unchanged. No gate, dependency, CI job or real-data runner changes.

## Alternatives considered

- **Only a network fitted to one catalogue.** Tried; see finding 3.
- **A light fit after reading.** At 125 and 500 events it was no better than reading alone in *hidden* and *clock*.
- **A plain model with a productivity of its own for each event, and the same prior.** It was missing from the plan and the judged run; see finding 1.
- **Training on real sequences of other regions.** Not tried: it would read earthquakes, and needs a plan and the owner's yes.

## Limits

The page lists them (§ 4). The heaviest: the authors of the training range knew three of the worlds, and two of these lie near its middle; one network, one training run, one blind law; the fifth plain model was run after the result was known, by people who knew what *hidden* plants.

## Review

Two agents attacked the plan before it was committed (20 findings, all taken). One attacked the code before the freeze; its main finding added the strongest plain model. 
Three attacked the finished result. One repeated the main findings with their own simulator, score and seeds, confirmed the figures, and then broke the reading of the first one with the fifth plain model. One attacked the wording: the first version of the page said the network was better than ETAS told the same, called the loss outside the range "no false pattern", and left out the fixed middle law, which beats the network where ETAS is right. One recounted every figure: the number of training events was wrong (330 million, not 128). A fourth read the corrected version cold, found the fifth model sound, and found the new headline too wide: it holds for the two planted patterns, not for missing events.
