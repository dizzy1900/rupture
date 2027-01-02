# ADR-0114: T5's one measurement on 1990 to 1998 is not made; the question is closed, and only a named use reopens it

- **Status:** proposed. It registers nothing and approves no reading of earthquakes
- **Date:** 2027-01-01 (UTC)
- **Related:** [ADR-0106](0106-sequence-measurement-check.md) and [ADR-0109](0109-sequence-wrong-curve.md), whose advice to wait this ends; [ADR-0102](0102-t5-on-whole-sequences.md), which proposed the measurement; [ADR-0104](0104-programme-order-by-power.md)
- **Results:** [SEQUENCE_GO_OR_STOP](../SEQUENCE_GO_OR_STOP.md), whose first page is for the owner
- **Plan and evidence:** [plan](../../experiments/_sequence-go-or-stop/plan.md), committed before the code; [amendment](../../experiments/_sequence-go-or-stop/amendment.md), before the first counted catalogue; [evidence](../evidence/sequence_go_or_stop.json)
- **Code:** `src/rupture/pipelines/sequence_go_or_stop.py` and `sequence_go_or_stop_judge.py`
- **What has run:** SYNTHETIC catalogues. **No earthquake row was read**

## Context

Two SYNTHETIC checks left the advice at "wait". The reasons left were an `α` that is too high, with no way for a real run to notice, a model (ETAS-I) that is behind plain ETAS, and the question what anybody would do with the number. This check was planned so that it had to end in go or stop.

## Finding

Gains in nats per scored earthquake; 21 fresh catalogues a cell; plain ETAS as the model corrected; the line is 0.0045.

1. **The tool is not what stands in the way.** With nothing to find it shows −0.0003 [−0.0008, +0.0001] with R44, −0.0001 [−0.0004, 0.0000] with R78, and 0.0000 under the harsher law of missing events. It finds the published differences: 0.0110 [0.0058, 0.0164] and 0.0386 [0.0290, 0.0528]. Under the harsher law they show 0.0061 [0.0022, 0.0098], above zero and not settled against the line.
2. **An `α` too high by 0.3 misleads; by 0.1 or 0.2, up or down, it was not found to** on average. At +0.2, 2 of 21 single catalogues still reach the line.
3. **A guard that reads only the fitted years catches an error of 0.3**, in 19 of 21 cases on the path and 19 of 21 off it, with 2 of 42 honest runs stopped. It passes exactly at two of its limits, both through the same two catalogues. It does not catch 0.2 reliably. Moving `α` to what the sequences prefer removed the false gain of 0.3 and kept the effect. The fit's own stated error is no guard.
4. **The value question fails on all three counts.** No action in the tree is taken at 0.009 to 0.018 and not under 0.0045; none needs the reading; and 15 of 21 single catalogues with the published differences reach the line, where 17 were asked. The first two were unmet before the run, and the plan said so: the simulations could give STOP and not GO. The third hangs on the line: at 0.003, looked at afterwards, 17 of 21 reach it.

## Decision (proposed)

1. **T5's one measurement on California 1990 to 1998 is not made**, and those years stay unread. This ends the "wait" of ADR-0106 and ADR-0109, and replaces decision 2 of ADR-0102 if that is accepted.
2. **It is reopened by one thing: a use named by the owner and committed before any reading**, saying who does what at which gain. That gain sets the line. A new plan then has to show that one reading can tell there, that the effect under the harsher law is settled, and that the guard works on models fitted on the years it reads.
3. Another check of false gains alone does not reopen it. Lowering the 17, moving the line or widening the band after this result, without such a use, does not either.
4. The runner for real rows stays as it is and keeps refusing. If this is ever reopened, it would have to correct plain ETAS in place of ETAS-I, with the guard and the repair in it. Nothing of that is built.

## Consequences

- T5 has no measurement on real earthquakes that is planned. Its success criterion (HANDOVER decision 2) is still open, and the option advised there, one measured gain without a verdict, falls with this record.
- What the work leaves: a tool with known behaviour on made-up catalogues, which later work can use as a comparator without any reading.
- The first fit to real rows (ADR-0097) loses this reason for being made.

## Alternatives

- **Go, for the number's own sake.** An honest wish in a project that exists to measure, and the owner's to express. Not advised: it is another reason than the one tested, one reading scatters as widely as the effect, and no interval is allowed on it.
- **Go, with 0.02 lowered to about 0.009 beforehand** and "the self-correcting model becomes the reference" as the action. Only the owner can set that number. It meets the first two conditions and not the third.
- **Wait again.** Nothing that waiting would bring is under way.

## Limits

One mark failed as worded, through the rounding of a stored input, and was read on the full input, which is not in the repository, by an amendment made before the first counted catalogue. The runs with models fitted on a catalogue's own nine years were left out for room. Errors of `α` were put in by hand; no cause for one was found. Fits start at the truth and the distribution of magnitudes is given. Nobody but AI agents has read this.
