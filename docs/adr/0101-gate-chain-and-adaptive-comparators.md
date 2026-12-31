# ADR-0101: The forecaster's gates cannot be passed as written; the adaptive comparators C1, C2 and C3 are built

- **Status:** proposed
- **Date:** 2026-12-31 (UTC)
- **For:** [the forecaster design](../FORECASTER_DESIGN.md) §§ 4.3, 8.3 and 10 (stage S2)
- **Uses:** [ADR-0078](0078-recorded-event-log-score.md) (the score), [ADR-0082](0082-inference-under-clustering.md) (intervals suspended), [ADR-0088](0088-fast-recorded-event-score.md) (the fast pass), [ADR-0092](0092-background-map-of-e2.md) (E2)
- **Code:** `src/rupture/pipelines/gate_chain.py`; `src/rupture/scoring/recorded_event/comparators.py` (C1, C2, C3); `src/rupture/pipelines/comparator_fit.py`, `comparator_truth.py`, `comparator_check.py`, `comparator_judge.py`
- **Evidence:** [`forecaster_gate_chain.json`](../evidence/forecaster_gate_chain.json), [`forecaster_gate_chain_move.json`](../evidence/forecaster_gate_chain_move.json), [`forecaster_comparators.json`](../evidence/forecaster_comparators.json), by the plans and marks of [`gate-chain-plan.md`](../../experiments/_forecaster-stage-2/gate-chain-plan.md) and [`comparator-plan.md`](../../experiments/_forecaster-stage-2/comparator-plan.md), each committed before its code
- **What has run:** SYNTHETIC numbers and catalogues, and published values. **No earthquake row was read, fitted or scored.**

## Part A: can the programme find a gain as written?

**No.** Two rules stop it, whatever the true gain is. A third part, the chain of three reads, needs a gain larger than the design expects to exist.

| What stops it | Finding |
|---|---|
| **S2(a)**: E1 must recover half of what plain ETAS loses to missing events | On ADR-0078's SYNTHETIC catalogues the best forecaster that sees only recorded events recovers 34 %, estimated from above. The chance that 20 such catalogues average one half is about 10⁻⁹. E1 itself, at true parameters, recovers −4 % |
| **§ 12's condition (2)**: no worse than any comparator on up to 18 consistency comparisons, with no tolerance | If two models are equally good and disagree on 1 % of days, the chance of passing is **0.8 %**, even for a true gain of 0.3 nats. Over the assumptions tried it runs from 0.1 % to 64 % |
| **The three reads** (S3's futility rule, S4(a), S6), with Part C and A2 | With those two rules set aside, the gain that passes half the time is **0.023, 0.042 or 0.083 nats an event** for a standard error of 0.0065, 0.013 or 0.026. The published exponents allow at most 0.014 to 0.022 |

At the middle standard error a true gain of 0.022, the largest of those ceilings, passes the three reads, Part C and A2 in **2.4 %** of runs, and the whole chain in 0.004 %.
With a true gain of zero the three reads alone passed in 2 of 400,000 draws at that standard error, and in at most 1 of the 2,000 simulated worlds of any row. The gates protect well against a false claim. They do so by refusing nearly everything.

**All five marks passed**, among them: § 8.3's own table comes out again within 0.01 (M1), and § 3.1's nine ceilings (M2).

**What § 8.3's table leaves out.** It has three gates, and says itself that the ceiling gate, Part A, the oracle test and the consistency tests are missing. This run adds all of them but Part A's A1 and A3. Part C alone passes a true gain of 0.02 only 53 % of the time, because the threshold is the gain itself.

**The simulated sequences agree with the normal arithmetic.** For the three published rows, 2,000 worlds each, the three reads alone need 0.054 to 0.056 at a validation standard error of 0.013. This is more than the table's 0.041, because the widest of six intervals is used.
With no noise but the mechanism's own (median standard error 0.002 to 0.003), three reads and Part C need 0.019 to 0.020. So even a forecaster with nothing to estimate would be at the ceiling.

**These figures are upper limits.** Every gate whose chance could not be computed was counted as passed: A1, the profile at `ψ = 0`, both shuffles, S4(b), S5(a) to (d).

### Where this meets ADR-0082

ADR-0082 suspends the interval that S3's futility rule, S4(a), S2(c) and S6 all use. None of the eight interval methods tried there passed its first calibration.
**While it stands, no claim can be made at all**, whatever the chain says. The conflict is owner item 3 of [HANDOVER](../HANDOVER.md). The simulation uses the design's intervals because the design's rules name them, not because they are calibrated.
In these worlds the six-interval rule found a gain that was not there in 2.5 to 5.8 % of reads. That is no calibration: these worlds are less clustered than the real catalogue (about 100 effective validation windows of 109 for the published rows, 85 for the fourth; the repository measured 58.7 of 110 on ComCat_25).

### What would have to change

Suggestions for the owner. **No threshold is changed here.**

1. **S2(a) needs another yardstick.** For example, the share of what a recorded-only forecaster *can* recover, or a test against plain ETAS alone. E1 would fail either at true parameters, so its fitted version has to be measured first.
2. **Condition (2) needs a tolerance**, or one pooled comparison instead of 18.
3. **One read instead of three.** Validation and test pooled in a single read need 0.023 to 0.024 at a standard error of 0.013, and 0.012 at 0.0065 (published rows). That is still not below every ceiling. It also gives up the chance to choose on validation.
4. **Ask a question with more signal first.** Parents learned one at a time carry 0.014 to 0.022 nats an event; all parents together carry about 0.15 (§ 3.1). C2 and C3 pool over parents. "ETAS-I that adapts against ETAS-I that does not" needs no filter, no ceiling gate and one main contrast.

## Part B: the comparators

The code is on this branch. Its judged runs have not finished; this section will hold their marks.

## Consequences

- **Merging this changes the plan hash of the first fit** (ADR-0097), because that hash covers every file of the package. No approval has been given. The owner takes the hash last, after everything that is to be merged has been.
- Part A's run was made by the same code at another path, `src/rupture_stage2/gate_chain.py` at commit `b03e2cb`. The code was then moved into `rupture`, with two type annotations and the module path in its help text changed. The run was not repeated: 200 worlds across the four rows, 20 judgements, and Parts 1 and 3 in full come out identical from both ([record](../evidence/forecaster_gate_chain_move.json)).
- The branch comes from `claude/first-fit-protocol` (pull request 52), whose fitting code it stands beside. It should merge after it.

## Limits

- The disagreement rate behind the 0.8 % is an assumption; nobody has measured it for these models. The conclusion does not rest on it: S2(a) alone stops the chain.
- S2(a)'s figure is at **true** parameters. A fitted E1 is untested. ADR-0078 marks that step as inferred.
- The worlds have no places, one productivity spread (1.05) and published exponents that nobody has fitted with E2.
- The steps of a chain that share data are treated as independent in Part 1.
