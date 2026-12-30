# DRAFT, UNREGISTERED: how the changes proposed for `era-aligned-v2` are tested on SYNTHETIC catalogues

Committed before any code for version 2 exists and before any run, so that the history shows the marks
came first. There was no pilot: no result of any candidate below was known when this was written, apart from
what version 1's committed evidence shows (named below). Everything here is SYNTHETIC. Nothing reads a real catalogue.
The `validate-prereg` gate ignores this folder.

Background: [ADR-0084](../../docs/adr/0084-era-aligned-baseline-recipe.md),
[ETAS_BASELINE_REPAIRED](../../docs/ETAS_BASELINE_REPAIRED.md).

## Candidate changes to `era-aligned-v1`

| | Fault in version 1 | Change |
|---|---|---|
| **M** map | The long-term map is drawn from targets only, so moving T0 also removes the early epicentres | The map uses every event at or above Mc in the record before the issue time, each weighted by its background probability under the fit. Rate, targets and parameters do not change |
| **L** lowest bin | An early histogram that peaks inside the three lowest bins passes the era test (Türkiye 2015) | When the era test accepts no more, it is repeated with the low band cut to the lowest bin, at the same limits (7.0 and 0.75). Alternate until neither accepts |
| **R1** recent step | T0 cannot be less than ten years before the cutoff, so a later step leaves b worse than the published recipe does | Candidate years start 3 years before the cutoff instead of 10. The minimum of 50 events after a split stays |
| **R2** recent step, sequences left out | R1 may mistake the hours of missing small events after a large earthquake for an incomplete era, and discard the sequence | R1, and the era test does not count events in the 30 days after any event of Mc + 1.5 or more. They stay targets and stay in Mc |

R2 is judged only if R1 fails. L was picked knowing Türkiye 2015, and M knowing the Gorkha window. These tests ask
whether they do what they claim in general. They are not evidence about those two cases.

Known beforehand from `reports/repaired-baseline/rule-sensitivity.json`: L alone raises a false alarm in 2.8 % to 4.8 % of
no-step catalogues, and version 1's own false-split share is at most 4.8 %.

## Beds for L and R

`repaired_rule_check.draw`: Gutenberg-Richter magnitudes, Poisson times, soft detection step. 400 catalogues a bed, cutoffs 2015
and 2022, seed 20261230. "+0.3" is how far the early completeness lies above the late one.

| Group | Beds |
|---|---|
| fault for L | 10/yr +0.2; 10/yr +0.3; 6/yr +0.3; step in a random year, 1980 to ten years before the cutoff |
| fault for R | 17/yr +0.6 with the step 5 years before the cutoff; 10/yr +0.7 with the step 7 years before |
| clean | 17/yr, 10/yr and 6/yr with no step |
| clean, with a sequence | 17/yr, no step, one M 7.8 and 450 aftershocks at or above the late edge, small events missing for 3 days; the mainshock 6.7 or 4.0 years before the cutoff |
| old faults | 17/yr +0.6; 10/yr +0.7; step in a random year at least ten years back |

Reported, no mark: 17/yr with two steps; 10/yr +0.7 with the step 5 years before the cutoff, where about 50 events follow the
step and the change often cannot act.

Quantities, for each catalogue and rule:

- **b error**: Tinti-Mulargia b on the chosen era minus the true b.
- **rate error**: ln of (events at or above Mc per year of the era) over the true rate above that Mc. Not used for beds with a sequence.
- **false split**: a T0 is returned where there is no step.
- **incomplete era admitted**: T0 is missing or three or more years before the step, *and* the chance that an early event in the lowest
  bin at the adopted Mc was recorded is below 0.9 by the bed's own detection law.
- **sequence lost**: T0 is after the mainshock.

RMS is over catalogues. "Pooled" means over all beds of the group and both cutoffs.

## Marks for L and R

| Mark | Threshold |
|---|---|
| L1 helps | fault-for-L beds, pooled: incomplete era admitted at most 0.75 times version 1's share |
| L2 estimates | same beds, pooled: RMS b error and RMS rate error no larger than version 1's |
| S1 helps | fault-for-R beds, pooled: absolute mean b error at most 0.05 and at most half of version 1's |
| S2 estimates | same beds, pooled: RMS b error below version 1's and below the published recipe's |
| N1 no invention | each clean bed: false split in at most 10 % |
| N2 clean estimates | each clean bed, with a sequence or without: RMS b error at most 1.10 times version 1's; without a sequence, RMS rate error too |
| N3 sequences kept | each bed with a sequence: sequence lost in at most 5 % |
| N4 old faults | each old-fault bed: RMS b and RMS rate error at most 1.10 times version 1's |

A candidate needs its own two marks (L1 and L2, or S1 and S2 for R1 or R2) and N1 to N4. If L and the surviving R both pass alone, the pair is judged by N1 to N4 as well. If
the pair fails, the one with the larger mean false-split share over the clean beds is dropped.

**R also has to survive a fit**, because it can leave few targets. Bed: `turkiye-2022-like` of `repaired_recovery` with 0.2 added to `log10_mu` and the step at
2017-01-01, cutoff 2022-01-01, 16 catalogues, fitted by version 1 and by the candidate.

| Mark | Threshold |
|---|---|
| F1 | median absolute error of b below version 1's |
| F2 | median absolute errors of the branching ratio and of the log background rate, each at most 1.10 times version 1's |
| F3 | at least 14 of 16 converge with no parameter at a bound |

## Beds for M

The ETAS generator of `repaired_recovery`, with the background placed by a declared density instead of evenly: 80 % on 12 random line segments of
0.5 to 1.5 degrees, blurred by 0.15 degrees, and 20 % uniform. 100 catalogues a bed, both of that module's processes, seed 20261230. Version 1's rule decides Mc
and T0. Background probabilities use the true parameters, so no fit is needed: M does not change the fit.

| Bed | Early years (before the step) |
|---|---|
| fault | incomplete, as in `repaired_recovery` |
| clean | complete: no step |
| adverse: location | fault, and early epicentres carry normal errors of 25 km on each axis |
| adverse: coverage | fault, and 90 % of early events in the western half are missing |
| adverse: moved | fault, and the early background sat on 12 other segments |

**Gain**: mean of ln(map with M) minus ln(version 1's map) over the *true* background density, computed by cell, in nats per background event. Each map is
mixed with a uniform floor, because an issued forecast has one: the descendants of new background events are placed evenly today (ADR-0018). Floor share
0.40 stands for today's law, and 0.01 for the smoothed law proposed on another branch (ADR-0087), under which almost no floor is left.
The first is rounded from the synthetic Türkiye example in that record (0.18 of 0.46 expected events). Both are stand-ins.

| Mark | Threshold |
|---|---|
| M1 helps | fault bed, each process: mean gain at least +0.05 at floor 0.40, above 0 at floor 0.01, and positive in at least 75 % of catalogues at both |
| M2 clean | clean bed, each process, both floors: mean gain at least -0.01 |
| M3 adverse | location and coverage beds, each process, both floors: mean gain at least -0.02 |

M needs M1 and M2. A failure of M3 does not drop it, because that bed is neither the fault it repairs nor the clean case. It is then a stated limit of version
2 that a real run has to check. "Moved" is reported without a mark: no map made from the past survives it.

## The whole of version 2

Whatever survives is frozen as one recipe and checked once more with seed 20261231:

| Mark | Threshold |
|---|---|
| V1 | N1 to N4 hold |
| V2 | version 1's marks A1 (at most 10 % instead of 8 %), A2 and A3 hold on version 1's beds |
| V3 | recovery marks D1 to D4 and D7 hold on version 1's 32 catalogues. Where version 2 decides the same Mc and T0 as version 1, the fit is the same and version 1's committed row is used; the others are fitted |

If V1 to V3 fail, version 2 is not recommended, and the ADR says so. No constant is tuned afterwards.

## Limits on the runs

Batches that can be resumed, about a minute each, one process at a time. Debugging uses other seeds and at most 20 catalogues a bed; any
change to this plan after a result has been seen is listed in the evidence as such.
