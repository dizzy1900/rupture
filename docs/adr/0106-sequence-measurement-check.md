# ADR-0106: On synthetic catalogues the per-sequence measurement shows almost no false gain; it may be put to the owner, and we advise waiting

- **Status:** proposed. It registers nothing, accepts nothing and approves no reading of earthquakes
- **Date:** 2026-12-31 (UTC)
- **Carries out:** steps 2 and 3 of [FORECASTER_DESIGN_2](../FORECASTER_DESIGN_2.md) § 7 ([ADR-0102](0102-t5-on-whole-sequences.md)); the first experiment of [ADR-0104](0104-programme-order-by-power.md), **except its world with a wrong completeness curve, which was not judged**
- **Related:** [ADR-0078](0078-recorded-event-log-score.md) (the score), [ADR-0088](0088-fast-recorded-event-score.md) (the engine), [ADR-0101](0101-gate-chain-and-adaptive-comparators.md) (mark F2), [ADR-0103](0103-fitted-etas-i-and-missing-events.md) (the base)
- **Results:** [SEQUENCE_CHECK](../SEQUENCE_CHECK.md), whose first page is for the owner
- **Plan and evidence:** [plan](../../experiments/_sequence-measurement/plan.md), committed before the code; [change of sizes](../../experiments/_sequence-measurement/amendment-sizes.md), before the first counted catalogue; [`sequence_check.json`](../evidence/sequence_check.json)
- **Code:** `src/rupture/scoring/recorded_event/sequences.py`; `src/rupture/pipelines/sequence_{worlds,check,marks,report,run}.py`
- **What has run:** SYNTHETIC catalogues. **No earthquake row was read**

> **Note, 2027-01-01.** Decision 3 has been carried out, except plain ETAS on the right-curve catalogues: [ADR-0109](0109-sequence-wrong-curve.md), proposed, SYNTHETIC. The first reason of decision 2 is narrowed: told a badly wrong curve, the measurement was not found to mislead, for the exponents of R44, on the same 21 processes, and by 0.0001 in one condition; a false gain of 0.003 would have passed. A base whose `α` was made 0.3 too high gives a false gain of 0.006 to 0.008. Decision 2, not to ask for the measurement now, is kept there. Nothing else in this record is altered.

## Context

ADR-0102 proposes that T5 end in one measured number: how much ETAS-I gains by adapting its aftershock productivity to each sequence, expected to be 0.009 to 0.018 nats an event.
It found that adapting can gain without any difference between sequences, because ETAS-I is not the exact law of incomplete catalogues. If that, or long ruptures, gave a gain as large as the expected one, the number would mislead. The design asked for a check in the real engine, with a rule that stops the measurement.

## Finding

1. **Where there is nothing to find, almost nothing is shown.** In six cells (missing events, long ruptures, both; two published sets of exponents; fitted bases; 21 catalogues each) the mean gain is −0.0002 to +0.0007 nats a target. The highest upper limit is 0.0024, under the declared bar of 0.0045. All six are "clearly smaller" by the plan.
2. **Where sequences differ as published, the gain is found:** 0.0176 [0.0102, 0.0283], in the one row judged.
3. **A single catalogue can still mislead:** with nothing to find, adapting was switched off in 90 of 126. Of the other 36, 4 show 0.0045 or more and 1 shows 0.009 or more. With real differences 8 of 21 pass 0.02 although the average is 0.018.
4. **With an upper limit of 0.98 on the branching ratio the verdicts are the same**, and the gain found is 0.0166.
5. All six marks on the code pass. Each version made to look ahead is caught in its expected counts as well as in its rates, which mark F2 of ADR-0101 had not managed.
6. **By the plan's table the outcome is "may be put to the owner"**, for both choices of limit.

## Decision proposed

1. Step 3's stopping rule **does not stop** the measurement.
2. **The measurement is not asked for now.** This is a judgement, not an outcome of the plan. A wrong completeness curve was tried on two catalogues only, and the curve the runner would use failed this project's checks on 1990 to 1998; the base is weaker than plain ETAS that is told the curve (ADR-0103); and one read could not tell a gain under 0.02 from one over it.
3. Before it is asked for, a new plan runs the same check with the curve wrong by as much as the two candidates differ (1.6 units after an hour, 0.9 after a day), with plain ETAS beside it, a base whose `α` is too high, and a base fitted on the rows that choose `ψ`. It prints the gain at each fixed `ψ` too. SYNTHETIC, roughly 2 to 4 processor hours, no yes needed.
4. If it is ever made, no limit on productivity is the simpler choice. Both are built.
5. The runner keeps refusing until a scorer for a continuous-time log score is registered ([ADR-0055](0055-hypothesis-sum-type-and-scorer-registry.md) decision 2), whatever registration is committed.

## Consequences

- Design steps 2 and 3 are done. Step 4, registering, is not begun; the [draft](../../experiments/_drafts/sequence-adaptation/preregistration.draft.yaml) is up to date and its owner choices are open. The runner has one setting, the limit; another curve or base needs a change of code.
- One input of a real run needs a choice nobody had noticed: the draft named a completeness curve fitted on 1981 to 1990, while the first fit's protocol uses a published one. They differ by 0.9 units at one day. The fitted one passed the checks on 1990 to 1998 and the published one failed them.
- No forecast, score, registration or accepted record changes.

## Alternatives considered

- **Recommend the measurement now.** The plan allows it. The three reasons under decision 2 are about what the number would mean, which the plan's rule does not ask.
- **Drop it.** The check gives no reason to. ADR-0104's question stays: if no decision would differ between 0.008 and 0.018, those years are better kept unread.
- **More catalogues of the short cells now.** Refused: the ceiling was declared, and nothing is added after a result is seen.

## Limits

The run ended at its ceiling of 3.5 processor hours: the two cells that are only described have 2 of 8 catalogues. Plain ETAS, C1, C2 and C3 were not run in the check, and C1 and C3 are not in the runner. Even background, true magnitude law, one rupture shape, two sets of exponents, bases fitted on 1,600 days from the truth.
Productivity that changes within a sequence was not tried. Nor was a base whose `α` is too high, known before the run to give a false gain of 0.005 to 0.008, or a base fitted on the rows that choose `ψ`, which is what a real run does. Intervals are percentile ones over 7 bases and 21 catalogues and may end too low. No seismologist or statistician has read this.

## Review

An agent attacked the plan before it was committed. A second wrote the slow program of K2 from the plan alone. Two read the code while the run was going on and before any result was seen: they found no path by which a later event reaches an earlier number, and nothing that changes a counted unit. Their eleven findings are answered in the code:
among them, no outcome is printed without the marks, and the runner checks more of the registration.

After the result three more attacked it. One recounted every figure and interval from the units with its own program: no wrong figure and no wrong verdict, also when bases are left out or catalogues weighted equally. One wrote its own calculation of a sequence's gain and agreed on 13 sequences, altered and deleted later rows of a full-size catalogue, and found no earlier number moved. One read the text against its sources. Their 20 findings are answered in the page and here; the heaviest were that the published curve had failed our own checks, that a base with too high an `α` was never met, and that the zeros flatter the count of 126.
