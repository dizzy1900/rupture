# Follow-up plan: plain ETAS that takes the catalogue as complete

Committed 2026-12-31 (UTC), after the results of [`plan.md`](plan.md) and after an independent review, before its own code. **SYNTHETIC only.**

## Why

The first run fitted E0 on the recorded-event score. Its sources carry no correction, but **its fit is told the completeness curve**, through the thinned expected count. The design's § 4.3 defines E0 differently: the package's fit at constant `m_ref`, which
takes the catalogue as complete. ADR-0097 (departure 8) made that change for the first fit; ADR-0103's draft did not say so. The reviewer fitted the second kind with a program of their own and found E1 *ahead* of it:

**Already known:** +0.0176 ± 0.0033 nats an event (40 catalogues of A) and +0.0192 ± 0.0073 (24 of P), shares of 12 % and 10 %. So this run confirms or refutes; it does not discover.

## What is run

- **E0c**: plain ETAS, with every level set to 0 in the fit: all recorded rows are targets and nothing is thinned. Start `g`, ADR-0097's bounds, the same fitted days. It stands for the package's fit; the package itself is not run.
- **Scored exactly as the others were**: the later span, the right curve's targets and thinning.
- The first **32** catalogues of A and of P, whose other scores are stored. Seeds, intervals and rules as in `plan.md`. The spread the reviewer saw (0.02 to 0.035) gives a standard error of 0.004 to 0.006.
- Expected 0.3 processor hours, ceiling 0.5. **This is on top of the 4 hours already used**: the answer cannot be stated properly without it.

## What is judged

G, S and M of `plan.md`, with E0c in the place of E0. And D, the part of the gain that comes from telling the fit about the curve and not from the weight: E0 less E0c, with its interval.

| Outcome | What it would mean |
|---|---|
| S is *E1 better* and G *clearly not met* in both | ETAS-I beats plain ETAS as the design defines it, and still not by half of the loss. The gate fails under either definition |
| D's interval lies above 0 in both as well | The gain is in the fit's expected count, which plain ETAS can have too, and not in ETAS-I's source weight |
| S is anything else | The reviewer's figure is not confirmed. Both are reported |

The first run's verdicts stand, for the E0 that was run.
