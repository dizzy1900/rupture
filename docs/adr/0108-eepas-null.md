# ADR-0108: EEPAS is to be scored against a sharp fixed map and lagged ETAS, not PPE alone; no test on the 19 published earthquakes

- **Status:** accepted
- **Date:** 2026-12-31 (UTC)
- **Decided by:** the owner, 2027-01-02 (UTC), who was asked to "mark proposals 0105, 0107, 0108, 0110, 0111 and 0112 as accepted, in one pull request" and answered "Accept all six". No outside expert has read this record, and accepting it allows no run on real earthquakes
- **Related:** [ADR-0104](0104-programme-order-by-power.md) (the order of the programme, where EEPAS is "wait"); [ADR-0100](0100-tapered-magnitudes-in-the-programs.md) (the magnitude law used); [ADR-0082](0082-inference-under-clustering.md) (intervals suspended)
- **Results:** [EEPAS_NULL](../EEPAS_NULL.md), whose first page is for the owner
- **Plan and evidence:** [plan](../../experiments/_eepas-null/plan.md), committed before the code; [evidence](../evidence/eepas_null.json)
- **What has run:** 2,160 SYNTHETIC catalogues. One mark failed, so there is **no verdict**. No earthquake row was read, and nothing was registered

## Context

Rastin & Rhoades (2026, Geosciences 16:267) [`single-study`] report that EEPAS gains 0.54 nats a target over PPE in the fit (85 targets) and 0.81 in the test (19 targets, M ≥ 7.45, worldwide). ADR-0104 called EEPAS the best reserve project and noted that ordinary clustering might explain it.

## Finding

**One of the seven marks failed (K6), so both declared verdicts are withheld.** The main geography gives PPE a gain of 1.37 over an even map; the paper has 1.67 and the mark allowed 0.25. What follows is description.

1. Worlds without precursors gave EEPAS a mean gain over PPE of 0.67 to 1.49 in the fit and 0.59 to 1.32 in the test (law C, four geographies). In the two that match PPE's published fit gain it was 0.67 and 1.25, then 0.59 and 1.06. Both published numbers were reached in 9 and 81 worlds of 100 there; the geography with 81 gives EEPAS far more than was published. Neither copies the paper's test years, where PPE lost ground and EEPAS's lead grew.
2. In these worlds the gain is not made by clustering: it was as large or slightly larger without any. It comes from a sharper map. A fixed map from the same medium events matched EEPAS in the fit within 0.07 and beat it by 0.07 to 0.14 in the test (law C, four geographies). That the published gain has the same cause is not shown.
3. With precursors planted at the published strength, EEPAS beat a mix of lagged ETAS and PPE in 36 to 47 % of worlds at 19 targets and 58 to 72 % at 40; with the sharp map as its background, in 41 to 59 % and 59 to 75 %. These are not upper limits: the published EEPAS is not the true model of those worlds.

## Decision

1. **An EEPAS claim in Rupture is scored against a fixed map drawn from the same medium events, and against ETAS with the same lag.** A gain over PPE alone is not enough, because invented worlds without precursors gave one too.
2. **No test of EEPAS on the 19 published targets**, and no draft of one. This is a judgement: the plan's rule would have permitted a draft.
3. **EEPAS stays on "wait"**, for a new reason: not its parameter tables, which have been read, but targets. More than 19 are needed; how many was not settled.
4. **The code stays** as a description tool. No command calls it.

## Consequences

- The programme review's row and its "not found" line are corrected by dated notes.
- The failed mark is not repaired. A repeat with another main geography on new seeds is possible (2 to 3 processor hours) and is not advised, because the answer depends mostly on an invented geography. It could come out either way.

## Not covered

The paper's strain-rate models. Its gain of 0.37 to 0.43 in the test for adding EEPAS to a strain-rate and PPE mix has 95 % limits above zero (read off a figure), was not simulated, and this ADR says nothing against it. Slow clustering over decades, a rival explanation, was not tried. Nor does it cover regional EEPAS at lower magnitudes, which others have compared with ETAS. No seismologist has read this.
