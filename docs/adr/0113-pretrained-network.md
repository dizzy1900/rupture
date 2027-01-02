# ADR-0113: A network trained beforehand on made-up catalogues is compared with ETAS told the same, and does not go to real earthquakes yet

- **Status:** proposed. It registers nothing and approves no reading of earthquakes
- **Date:** 2027-01-01 (UTC)
- **Related:** [ADR-0111](0111-practice-worlds.md) (the practice worlds and what the present network missed), [ADR-0105](0105-predictability-budget.md), [ADR-0101](0101-gate-chain-and-adaptive-comparators.md) (comparator C2)
- **Results:** [PRETRAINED_NETWORK](../PRETRAINED_NETWORK.md), whose first page is for the owner
- **Plan and evidence:** [plan](../../experiments/_pretrained-network/plan.md), committed before the code; [what was tried before the freeze](../../experiments/_pretrained-network/design.md); [amendment](../../experiments/_pretrained-network/amendment.md), before the first judged seed; [evidence](../evidence/pretrained_network.json)
- **Code:** `src/rupture/pipelines/pretrained_{worlds,network,run}.py`, `etas_prior.py`; two built-in names of `rupture practice score`
- **What has run:** SYNTHETIC catalogues. **No earthquake row was read**

## Context

ADR-0111 left two limits of the repository's network: it cannot say that one event is unusually productive, and with 250 events about three fits in ten are no better than the best ETAS. Real regions give few events. A network trained beforehand on simulated catalogues only has to read a new one. But if that helps, it may be only because it was told which laws are likely, and ETAS can be told that too.

## Finding

In time only, 100 catalogues a cell (50 at 8,000 events), 125 to 8,000 training events, six worlds, one of them sealed until the network was frozen:

1. **Events of very different productivity (*hidden*): found from 125 events on, and by more than four plain models told the same range beforehand** (+0.005 to +0.006 nats an event over the strongest, at every size). The strongest of these finds it from 500 events on.
2. **Delays that grow with size (*clock*): found from 125 events on, where the present network needs 250. A plain model told the same does slightly better**, by 0.002 to 0.006.
3. **The same network fitted to one catalogue only did not find *hidden* at any size.** It was a poor fit, so the idea of a network that adapts is not refuted by this.
4. **Where ETAS is right: no false pattern.** It costs 0.001 to 0.002 from 1,000 events on. With few events ETAS told the same gains more than the network.
5. **Outside its range it does not invent patterns, but it loses:** 0.004 to 0.006 against fitted ETAS from 500 events on, and more events do not cure it.
6. **In the blind world it was no better than the plain model told the same, and from 250 events on worse than the present network** fitted to that one catalogue, by 0.018 to 0.040. It did not see a law it had never practised.
7. It learns gaps in a catalogue as readily as patterns (*missing*, from 500 events on).

## Decision proposed

1. **No network trained beforehand is proposed for real earthquakes** until the conditions in [§ 5 of the page](../PRETRAINED_NETWORK.md#5-what-would-have-to-be-true-before-anybody-proposes-this-for-real-earthquakes) are met. None is today.
2. **Any model trained beforehand is compared with a plain model told the same beforehand** (`reacting-prior` or a stronger one), and with a model fitted to the same catalogue alone. A gain over ordinary fitted ETAS does not count as a gain of the network.
3. What it was trained on, and what was left out, is reported with every score.
4. If somebody goes on, the next step is a check that notices a catalogue outside the range, tried on new sealed worlds. Synthetic only.

## Consequences

- `pretrained` and `reacting-prior` are built-in names of `rupture practice score`. Weights (0.65 MB) and prior (0.15 MB) are committed, labelled SYNTHETIC.
- The worlds, seeds, references and score of ADR-0111 are unchanged. No gate, dependency, CI job or real-data runner changes.

## Alternatives considered

- **Only a network fitted to one catalogue.** Tried; see finding 3.
- **A light fit after reading.** At 125 and 500 events it was no better than reading alone in *hidden* and *clock*.
- **A plain model with a productivity of its own for each event, and the same prior.** Not tried. It is the strongest opponent still missing.
- **Training on real sequences of other regions.** Not tried: it would read earthquakes, and needs a plan and the owner's yes.

## Limits

The page lists them (§ 4). The heaviest: the authors of the training range knew three of the worlds, and two of these lie near its middle; one network, one training run, one blind law.

## Review

Two agents attacked the plan before it was committed (20 findings, all taken). One attacked the code before the freeze; its main finding added the strongest plain model. Reviews of the finished result are in the pull request and the page.
