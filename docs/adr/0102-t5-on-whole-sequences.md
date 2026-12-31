# ADR-0102: T5 asks whether adapting to each sequence pays, and may end in a measurement, not a win

- **Status:** proposed. It adopts nothing and registers nothing
- **Date:** 2026-12-31 (UTC)
- **Design:** [FORECASTER_DESIGN_2](../FORECASTER_DESIGN_2.md), beside [FORECASTER_DESIGN](../FORECASTER_DESIGN.md), which is unchanged
- **Follows:** [ADR-0101](0101-gate-chain-and-adaptive-comparators.md) (the present gates cannot be passed), ADR-0099 (places can seldom be judged; on its own branch when this was written), [ADR-0082](0082-inference-under-clustering.md) (intervals suspended)
- **Evidence:** [`sequence_adaptation.json`](../evidence/sequence_adaptation.json), judged by [`plan.md`](../../experiments/_forecaster-redesign/plan.md), committed before its code. **SYNTHETIC; no earthquake row was read**
- **Code:** `src/rupture/pipelines/sequence_adaptation.py`

## Context

T5's chain of gates cannot be passed. ADR-0101 suggested asking first whether an ETAS-I that adapts beats one that does not. This record asks whether that question can be answered with the sequences the project may use:
about 42 in 1990 to 1998, 24 in 1998 to 2007 (committed counts), and an assumed 35 after 2007.

## Finding

**No rule tried supports a "beats" claim.** The plan asked for at most 35 false claims in 1,000 in three worlds, and for the published scatter of productivity to be found 80 % of the time in all three published rows, on at least one read.

| Rule | Worst false-claim count | Power on 59 sequences, three published rows | Frozen verdict |
|---|---|---|---|
| L1: total gain at least ln 40 | 424 (31 without the world N3) | 89, 92, 98 % | fails the level mark |
| L2: L1 without the largest sequence too | 166 (18 without N3) | 74, 83, 92 % | fails both |
| SEQ-BET: one bounded vote a sequence | 5 | 4, 10, 18 % | fails on power |

In N3 productivity turns over after a day. The plan called a claim there false; the run shows that adapting does gain there. **The mark was badly chosen, and it is not moved**: reading L1 without N3 is a view taken after the result.

L1 tests the non-adapting model's fitted law. It found the published effect in 86, 89 and 97 % of runs on the 42 sequences of 1990 to 1998, but the gain it finds is 0.009 to 0.018 nats an event, below the proposed 0.02. It
cannot tell differing sequences from missing early events.

## Decision proposed

1. T5 makes no claim that one catalogue model beats another on Californian data while no rule passes.
2. T5 may instead publish **one measurement**: the gain of an ETAS-I with a productivity state per sequence over one whose level was refitted on earlier sequences, on 1990 to 1998, described and not judged.
3. L1 may be printed beside it only if the owner allows it, on a statistician's advice, with one wording: "The law of the non-adapting model, as fitted, is rejected on these sequences by the score-difference statistic."
4. Nothing from 1998-01-01 on is opened for this question unless that gain is at least the relevance threshold, and then only by a new ADR.
5. The per-parent filter stays unbuilt.

## Consequences

- The present design's D-score period would be spent on this read.
- The roadmap's T5 criterion would need the owner's change. It is not edited here.
- A draft registration with its open choices is in `experiments/_drafts/sequence-adaptation/`.
- Merging this changes ADR-0097's plan hash, as any merge does.

## Alternatives considered

- **One read of 1998 to 2020.** Three to six points more power for L1, at the price of every unread year.
- **Lower the 80 % or drop N3.** Refused: marks are not moved after a result.
- **A bootstrap or t interval over sequences.** Not tried: ADR-0082's calibration found these to fail, and nothing here would repair them.

## Limits

Times only. The arms know the kernel and exponents. The even split of the 89 training sequences is an assumption. The published exponents and the scatter come partly from data after 2007.
