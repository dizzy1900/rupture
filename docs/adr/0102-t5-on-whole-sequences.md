# ADR-0102: T5 asks whether adapting to each sequence pays, and may end in a measurement, not a win

- **Status:** proposed. It adopts nothing and registers nothing
- **Date:** 2026-12-31 (UTC)
- **Design:** [FORECASTER_DESIGN_2](../FORECASTER_DESIGN_2.md), beside [FORECASTER_DESIGN](../FORECASTER_DESIGN.md), which is unchanged
- **Follows:** [ADR-0101](0101-gate-chain-and-adaptive-comparators.md) (with the present gates T5 could seldom succeed), ADR-0099 (places can seldom be judged; on its own branch when this was written), [ADR-0082](0082-inference-under-clustering.md) (intervals suspended)
- **Evidence:** [`sequence_adaptation.json`](../evidence/sequence_adaptation.json), judged by [`plan.md`](../../experiments/_forecaster-redesign/plan.md), committed before its code. **SYNTHETIC; no earthquake row was read**
- **Code:** `src/rupture/pipelines/sequence_adaptation.py`

## Context

With its present gates T5 could seldom succeed, whatever the gain: one gate is very unlikely to pass on synthetic catalogues, and those behind it ask for more than published exponents allow (ADR-0101).
ADR-0101 suggested asking first whether an ETAS-I that adapts beats one that does not, because there is more signal. **This record keeps that order and corrects the reason**: the gain to expect is 0.009 to 0.018 nats an event, not
the 0.15 of all parents together. It comes first because it is cheap and because any later model has to beat it. This record asks whether that question can be answered with the sequences the project may use:
about 42 in 1990 to 1998, 24 in 1998 to 2007 (committed counts), and an assumed 35 after 2007.

## Finding

**No rule tried supports a "beats" claim.** The plan asked for at most 35 false claims in 1,000 in three worlds, and for the published scatter of productivity to be found 80 % of the time in all three published rows, on at least one read.

| Rule | Worst false-claim count | Power on 59 sequences, three published rows | Frozen verdict |
|---|---|---|---|
| L1: total gain at least ln 40 | 424, in N3; 31 in the others | 89, 92, 98 % | fails the level mark |
| L2: L1 without the largest sequence too | 166, in N3; 18 in the others | 74, 83, 92 % | fails both |
| SEQ-BET: one bounded vote a sequence | 5 | 4, 10, 18 % | fails on power |

In N3 productivity turns over after a day. The plan called a claim there false; the run shows that adapting does gain there. **The mark was badly chosen, and it is not moved.**
Nor is N3 an oddity of one row: R44 passed it only because the plan capped the factor at 1.04; with a cap of 1.7 L1 claims there in 79 % of runs (checked after the result).

**L1 has a deeper fault, found by the review.** ETAS-I replaces unrecorded events by an average, so it is not the exact law of the recorded ones. With ETAS-I exactly true and nothing fitted, one M 7.3 sequence passes L1's bar by itself in 2.7 % (R44)
and 6.0 % (R78) of cases ([`sequence_adaptation_review.json`](../evidence/sequence_adaptation_review.json)). Adapting gains there without any difference between sequences, so the measured gain carries the same doubt.

The published scatter gives a gain of 0.009 to 0.018 nats an event on the 42 sequences of 1990 to 1998, below the proposed 0.02. L1 found it in 86, 89 and 97 % of runs.

## Decision proposed

1. T5 makes no claim that one catalogue model beats another on Californian data while no rule passes.
2. T5 may instead publish **one measurement**: the gain of an ETAS-I with a productivity state per sequence over one whose level was refitted on earlier sequences, on 1990 to 1998, described and not judged. It is also given for sequences of M < 6 alone and for the days after completeness has recovered, where missing events matter less.
3. L1, L2 and SEQ-BET are not used. A reference simulated from thinned ETAS-I, refitted each time, would need its own plan first.
4. Nothing from 1998-01-01 on is opened for this question unless that gain is at least the relevance threshold, and then only by a new ADR.
5. The per-parent filter stays unbuilt, so ADR-0101's first three suggestions can wait.
6. This description may go ahead while gate S2(a) is undecided. ADR-0078 asks fitted comparisons to wait for that decision, so accepting this record would be an exception to it.

## Consequences

- The present design's D-score period would be spent on this read.
- The roadmap's T5 criterion would need the owner's change. It is not edited here.
- A draft registration with its open choices is in `experiments/_drafts/sequence-adaptation/`.
- Merging this changes ADR-0097's plan hash, as any merge does.

## Alternatives considered

- **One read of 1998 to 2020.** One to three points more power for L1, at the price of every unread year.
- **Lower the 80 % or drop N3.** Refused: marks are not moved after a result.
- **A bootstrap or t interval over sequences.** Not tried: ADR-0082's calibration found these to fail, and nothing here would repair them.

## Limits

Times only. The arms know the kernel and exponents. The multiplier had no upper limit; C2 and C3 have one, which at published parameters makes C3 a one-sided correction (ADR-0101). The even split of the 89 training sequences is an assumption. The published exponents and the scatter come partly from data after 2007.

## Review

An agent that did not write this built its own simulator from the plan before reading the code. For R44 it found L1's power as 89.2 ± 1.0 % (S42) and 92.4 ± 0.8 % (VX59), against 89.0 and 91.5 % here; gains of 0.0143 and 0.0122 an event against
0.0137 and 0.0119; and false claims in N0 of 1.7 and 1.4 % against 1.5 and 1.9 %. It recounted every world from the stored programmes without a mismatch, and found no look-ahead. Of its twelve findings four were major: the fault of L1 above, the cap that hid N3 in
R44, the lopsided scatter behind the smallest-effect table, and a sequence rule that could score an event twice. All twelve are answered. **An earlier version of this record offered L1 as an option; it no longer does.** The frozen plan
keeps the words "in the direction of A", which ADR-0082 does not allow; no result uses them. R41, R46 and R78 were recounted from stored numbers only. No statistician or seismologist has reviewed this.

On 2026-12-31 the text was brought into line with the final ADR-0101. No mark, seed or result changed. A second agent checked the changed text: it found no wrong number, and that the owner was not told about S2(a). That and its smaller points are answered; the ADR index gets its line at merge.
