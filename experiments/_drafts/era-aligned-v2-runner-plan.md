# DRAFT, UNREGISTERED: how the runner for `era-aligned-v2` is checked

Committed before any code of the runner exists, so that the history shows that the pass marks came first. Everything here is
SYNTHETIC. The runner is not run on a real catalogue, and `validate-prereg` ignores this folder.
Design: [ADR-0090](../../docs/adr/0090-era-aligned-v2.md). The run it is for: [the draft](era-aligned-v2-exploratory.md).

## Marks the runner applies to its own run

G1 to G6 are the draft's. What each means in code is fixed here. A failure stops the run and no result is written.

| Mark | In code |
|---|---|
| G1 | event hash and content hash of the catalogue equal the registered ones |
| G2 | the version 2 recipe has version 1's Mc, T0, cut, b and target floor exactly, and each fitted parameter differs from the committed version 1 fit by at most 1e-6 (absolute) |
| G3 | every committed fit is the file in git at HEAD, its recipe hash equals the registered one and the one decided again from the catalogue, and its training slice hashes to the stored value |
| G4 | version 1 and version 2 have the same background total (relative 1e-9) and, with uniform parents, the same triggered count in every cell (at most 1e-9 of the largest cell). With smoothed parents the background's descendants move with the map by design, so there the sources and parameters must be identical and the lattice total of the *background* equal |
| G5 | the latest event in each history precedes its issue time |
| G6 | no law or window is refused by the calculation |

G1 to G3 are checked before any forecast, and G4 to G6 on every forecast of the run before the first score.

## Marks for the runner itself

| Mark | Threshold |
|---|---|
| T1 recount | on one small SYNTHETIC run, the score difference of every pair, tail and window, and its count and conditional terms, recounted by code that shares neither the runner's scoring nor the model classes' history, background weights, map or magnitude law, agree to 1e-7 nats. The recount takes the triggered counts from `expected_triggered_counts`, fed with a source table it builds itself; that function has its own checks (ADR-0077) |
| T2 resume | a run stopped after a fit, after some windows and before scoring, then resumed, writes a result with the same bytes as an uninterrupted one |
| T3 no look-ahead | adding events at and after an issue time, and changing the magnitude of those already there, leaves that window's stored forecast identical bit for bit, in every arm and tail |
| T4 version 1 | on the committed California slice and on SYNTHETIC catalogues, version 1's recipes, fits and grids are bit-identical before and after this change (the code before it is taken from git at `763c47d`) |
| T5 refusals | every refusal has a test that makes it fire and shows that no result was written |
| T6 no rows | no event id, origin time or coordinate of the catalogue appears in any file the run writes |

T1's tolerance covers rounding only: both routes are meant to be exact.

## Cost

One process, `nice -n 15`, one thread. The regions, windows, arms and tails are the draft's, with the parameters of the committed fits. The histories are **invented**, of the
size of the real ones. Measured: processor time and wall time per window for each region under both background laws, and peak
memory. The estimate for the real run is processor time per window times the number of windows, plus the fits. It is an estimate for this machine, not a mark.

Anything changed in this file after a result has been seen is listed below.

## Changes after the first commit

- **T1 failed at its first run**, by 0.0012 nats on the first difference it compared, version 2 minus the published recipe. The recount was wrong and the runner was not: the
  published recipe leaves binning to the package, whose floating-point division puts a magnitude of 4.35 in the bin 4.3 (one of 184 SYNTHETIC sources differed). The
  repaired recipes' sources and background weights agreed to 1e-14. The recount now bins as the package does for the published arm. The tolerance is unchanged.
- **The SYNTHETIC test region has cells of 1° instead of 0.5°** (16 instead of 64), because CI ran into its time limit of 30 minutes on a slow machine. T1 to T3 held on both. The synthetic fits of T4 use the array form of
  the EM steps, as the runner does, and the California one the default form. No threshold, arm, tail or window changed.
