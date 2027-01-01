# ADR-0108: A gain over PPE is not evidence of precursors; EEPAS is not put to a test on 19 earthquakes

- **Status:** proposed
- **Date:** 2026-12-31 (UTC)
- **Related:** [ADR-0104](0104-programme-order-by-power.md) (the order of the programme, where EEPAS is "wait"); [ADR-0100](0100-tapered-magnitudes-in-the-programs.md) (the magnitude law used); [ADR-0082](0082-inference-under-clustering.md) (intervals suspended)
- **Results:** [EEPAS_NULL](../EEPAS_NULL.md), whose first page is for the owner
- **Plan and evidence:** [plan](../../experiments/_eepas-null/plan.md), committed before the code; [evidence](../evidence/eepas_null.json)
- **What has run:** 2,160 SYNTHETIC catalogues. No earthquake row was read, and nothing was registered

## Context

Rastin & Rhoades (2026, Geosciences 16:267) [`single-study`] report that EEPAS gains 0.54 nats a target over PPE in the fit (85 targets) and 0.81 in the test (19 targets, M ≥ 7.45, worldwide). ADR-0104 called EEPAS the best reserve project and noted that ordinary clustering might explain it.

## Finding

**One of the seven marks failed (K6), so both declared verdicts are withheld.** The main geography gives PPE a gain of 1.37 over an even map; the paper has 1.67 and the mark allowed 0.25. What follows is description.

1. Worlds without precursors gave EEPAS a mean gain over PPE of 0.67 to 1.49 in the fit and 0.59 to 1.32 in the test (law C, four geographies). In the two that match PPE's published fit gain it was 0.67 and 1.25, then 0.59 and 1.06. Both published numbers were reached in 9 and 81 worlds of 100 there.
2. The gain is not made by clustering: it was as large or slightly larger without any. It comes from a sharper map. A fixed map from the same medium events matched EEPAS in the fit within 0.07 and beat it by 0.07 to 0.14 in the test.
3. With precursors planted at the published strength, EEPAS beat a mix of lagged ETAS and PPE in 36 to 47 % of worlds at 19 targets and 58 to 72 % at 40. These are best cases.

## Decision proposed

1. **A gain over PPE alone is not read as evidence of precursors.** An EEPAS claim in Rupture is scored against a fixed map drawn from the same medium events, and against ETAS with the same lag.
2. **No test of EEPAS on the 19 published targets**, and no draft of one.
3. **EEPAS stays on "wait"**, for a new reason: not its parameter tables, which have been read, but targets. It would take more than 40 at this threshold.
4. **The code stays** as a description tool. No command calls it.

## Consequences

- The programme review's row and its "not found" line are corrected by dated notes.
- The failed mark is not repaired. A repeat with another main geography on new seeds is possible (2 to 3 processor hours) and is not advised: by the same rules the present numbers read "undecided" and "could not settle it".

## Not covered

The paper's strain-rate models. Its gain of 0.37 to 0.43 in the test for adding EEPAS to a strain-rate and PPE mix was not simulated, and this ADR says nothing against it. Nor does it cover regional EEPAS at lower magnitudes, which others have compared with ETAS. No seismologist has read this.
