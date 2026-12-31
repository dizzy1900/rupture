# ADR-0099: Judging a comparison of forecasts that differ in where they put events

- **Status:** proposed. It adopts nothing
- **Date:** 2026-12-31 (UTC)
- **Extends:** [ADR-0082](0082-inference-under-clustering.md) and [INFERENCE_DESIGN](../INFERENCE_DESIGN.md) §§ 5, 11 and 19 item 8
- **Evidence:** `experiments/_inference-calibration/2026-12-31-spatial-v2.result.json`, judged by `2026-12-31-spatial-v2.yaml` beside it.
  Everything is **SYNTHETIC**; no earthquake row was read

## Context

A comparison of two forecasts can only be described today. Stage 2 left one bound standing, `INT-BET`, and it cannot be used when a model
moves rate from place to place, as ETAS-I does against ETAS (handover item 14). This record asks whether any test could judge such a pair,
and then tries two.

## What was found

**1. ETAS-I against ETAS, as fitted for Nepal, cannot be judged on a schedule like Nepal's.** The best possible test is told both laws and every
cluster. It still finds a correct ETAS-I far less often than the four times in five we ask for (row `CEIL-S`, one-sided 97.5 %; ranges are over
the two exponent sets):

| Target events | 55 windows, quiet history | 55, an hour after an M7.9 | 110, quiet history | 110, after an M7.9 |
|---|---|---|---|---|
| 0.9 a window (quiet) | 4 to 5 % | 9 to 10 % | 5 % | 13 to 14 % |
| 6 a window | 8 to 9 % | 32 to 36 % | 12 to 14 % | 55 to 62 % |
| most in six windows (concentrated) | 6 % | 17 to 19 % | 7 % | 22 to 24 % |
| 30 a window (active) | 25 to 29 % | **91 to 95 %** | 45 to 52 % | **100 %** |

"Quiet history" and "after an M7.9" say which forecasts the size of the difference was taken from. At 0.9 events a window the best test would need
about **7,400 to 8,700 windows (600 to 710 years)** for the first size and 1,100 to 1,300 windows (93 to 109 years) for the second.

By the frozen rule, no later file proposes a method for forecasts this close on quiet, six-a-window or concentrated schedules of 55 or 110 windows.
The rule's wider consequence, that no method is to be waited for at all, does **not** apply: it needed every bed closed, and the active one is not.

**2. Larger differences are within reach.** The 2024 against the 2022 Türkiye fit is out of reach at 0.9 events a window (24 to 63 % at 55 windows) and not at 6
(at least 90 %). ETAS against itself without any memory of past events can be told apart almost everywhere.

**3. `CLUSTER-BET`, one vote per new cluster, fails.** It passed all 640 cells where clusters are independent (`LEVEL-I`, at most 64 claims in 10,000 against
a limit of 310). On the ETAS simulator it claimed one of two equally wrong forecasts in **320 of 4,000** schedules against a limit of 139 (`TRUTH-S`,
Türkiye, schedules that open an hour after a large event). By the frozen rule it is not adopted at 55 windows: its inequality stands, and
what it calls a new cluster does not.

The cause, found afterwards (`docs/evidence/spatial_first_events.json`): a forecast map averages over the whole window. The events that start
the window's clusters come mostly from what was active before it and lie closer to it; events triggered inside the window lie
farther out. Two maps equally good for the window's events are therefore not equally good for its first ones. In that Türkiye setting the mean score is
+0.01 ± 0.02 over all events, +0.14 ± 0.02 over first events, and −0.21 ± 0.04 over those triggered inside. Any method that keeps only the first
event of a cluster meets this problem.

**4. `WINDOW-BET`, one vote per window, is not ruled out at 55 windows, and is weak.** It passed all 640 cells of `LEVEL-I` (at most 49) and all 35 judged cells of
`TRUTH-S` (at most 62 against 139). One more cell was not judged, by the frozen rule. But:

- it never claimed a correct ETAS-I in 10,000 schedules, on any bed at either length;
- on the simulator it found the right forecast often enough for our mark against one rival in one setting only: a map with no information,
  after a large Türkiye event (3,957 of 4,000). Against the 2024 refit there it managed 227 of 4,000;
- **its claim is not about information gain.** It weighs a window with one event like a window with a hundred. Where the other forecast had the larger
  gain, it still claimed the wrong one in 2.0 to 3.3 % of schedules (`ORDER-I`);
- it has the bias of point 3 in weaker form. In the setting that broke `CLUSTER-BET` its votes also lean to the narrow forecast (0.83 standard
  deviations at 55 windows). It passed partly because it is weak. A longer or busier schedule could break it, and none was tested on the simulator.

## Decision proposed

1. A comparison of ETAS-I with ETAS on a schedule like Nepal's is reported as a **description**, and no method is awaited for it.
2. `CLUSTER-BET` is not used.
3. `WINDOW-BET` is not adopted here. If the owner allows it, a registration must name it before any target is read, for at most 55 windows, with its own
   sentence and no other: "Averaged over the windows of this schedule, and given the history at each issue, the window's targets fell where A gave the
   higher probability". It never supports "better", "preferred" or "larger gain". "No claim" never means equal.
4. An experiment about places states beforehand the size of difference expected and what `CEIL-S` gives for it. Below 0.8 it is registered as a description.

## How the run went

- **Two plans.** The first (`2026-12-31-spatial.yaml`, `c017e71`) wrongly said the size files were already committed. It was replaced before any judged code was
  written, governs nothing and is kept.
- **Two runs.** On the first, the fast forecast failed its accuracy mark (`IMP-GRID`: medians up to 0.0017 against 0.001) and `TRUTH-S` was blocked for both
  candidates. All but the 40 strongest past events had been spread over their cell. The frozen file allows a repair for this reason. It came with a test, and every row
  ran again from the same seeds. **The repair was made with the first counts in view**, so compare them: `CLUSTER-BET`'s worst count went from 343 to 320 and
  `WINDOW-BET`'s from 65 to 62. The merit verdicts were the same before and after. Rows that do not use the fast forecast came out identical. The first run is
  kept as `2026-12-31-spatial-v2.superseded-1.*`. The two runs took 5.3 processor hours of the 6 allowed.
- **Predictions.** Wrong: that `CEIL-S` closes everywhere, and that both candidates pass. Right: that `CLUSTER-BET` was the likelier to fail, though we expected
  distant aftershocks to be the reason. Partly wrong: on quiet 55-window beds the candidates were informative for the larger no-memory differences, Nepal's too.

## What this does not show

- Anything about real data. Parameters are known, not fitted.
- The size of the ETAS-I difference comes from the published Nepal fits and five synthetic schedules a setting. It leaves out ETAS-I's weights on past
  events, and both forecasts share a flat background. A real difference may be larger. Sizes were binned at 0.1 nats, which lowers the smallest
  one by about 12 %.
- Anything about two background maps that differ, totals, magnitudes, daily windows or missed events.
- `CEIL-S` binds methods that read target events. One that also reads the smaller events could do better: told of every cluster, the
  ceiling at 0.9 a window is still at most 45 %, but at 6 a window it reaches 91 to 100 % after an M7.9.

## For the owner

Whether ETAS-I against ETAS goes ahead as a description (we recommend it), and whether `WINDOW-BET` may be named in a registration at all
(we recommend waiting for a statistician).
