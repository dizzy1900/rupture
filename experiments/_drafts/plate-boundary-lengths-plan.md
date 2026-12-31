# Plan: repeat the plate-boundary lengths of ADR-0080 from the original file

Written 2026-12-31, before the clipping code was run on the file. Not an experiment on earthquakes: nothing here reads a catalogue, fits or scores.

**Already known when this was written.** The author's file was downloaded and its first, last and two orogen rows were seen, to learn the format. It has 5,819 rows, as its readme says. With Windows line endings removed it has the git hash of the mirror's file that ADR-0080 was transcribed from (`b48506d79c61…`), so a difference below cannot come from the mirror: it comes from the transcription, the clipping or the definition.

## Definitions

- **Inside (the test).** The part of each step's great-circle arc inside the polygon, as a fraction of the arc, times the step's stated length. Polygon edges are straight in longitude and latitude. The registry says "clipped to" and ADR-0080 says "inside"; neither says how a step that crosses the edge was treated. This is my reading of it.
- **Second reading (reported, no pass mark).** A step counts whole if its midpoint is inside, and not at all otherwise.
- **Shifts.** The polygon moved by 0.25° and 0.5° east, west, north and south, compared with ADR-0080. The four diagonals are reported and not compared: ADR-0080 does not say whether it used them.

## Expected values and tolerances

| What | Expected | Tolerance |
|---|---|---|
| Length by class in each region | the nine values in `magnitude_tail_registry.py`; a class not listed there is expected at 0 | 1.0 km |
| Share of each class in the length | from the same values | 0.002 |
| Share in an orogen | Nepal 1.000, Türkiye 0.274, California 0.973 | 0.002 |
| Step numbers | the lists in ADR-0080 | exactly the same set |
| Shifted polygon, Nepal | all CCB | 0.006 |
| Shifted polygon, Türkiye: CCB weight | 0.42 to 0.56 | 0.006 at each end |
| … branching ratio | 0.887 to 0.891 | 0.0006 at each end |
| … P(M ≥ 7.8) over the unbounded value | 0.70 to 0.74 | 0.006 at each end |
| Length of each class outside orogens, whole Earth | Bird & Kagan (2004), Table 5, as recorded in the registry | 0.1 % |

The last row asks whether the file is the model the 2004 paper used. The rounding of the recorded values is 0.05 km; 1 km allows for a different sphere or a different treatment of the edge, and would move no weight by more than 0.002.

## What happens to a difference

It is reported and traced. No registry value is changed. If one is wrong the corrected value goes beside it, and the owner chooses.

## Weights

Three sets for each region: by length, by event rate (both already declared in ADR-0080) and, **as a sensitivity only**, the event rate scaled by the stretch's plate velocity over its class's mean velocity outside orogens. The third was thought of today. It is there to show how much the event weights rest on class averages, and is not proposed as a law.

For Nepal and Türkiye the consequences are computed with the published fits, for their parameters only, and with SYNTHETIC histories. California has no published fit, so its branching ratio is shown for assumed values of α/β.

**What cannot be an argument:** how well either weighting would have forecast any earthquake of the test period.
