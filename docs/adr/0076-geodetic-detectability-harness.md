# ADR-0076 — A geodetic detectability harness: linear, held out, and calibrated on its own noise

- **Status:** proposed (the design is implemented and tested; acceptance waits for a geodesist's
  review of the choices listed in `docs/DETECTABILITY.md`)
- **Date:** 2026-12-24 (UTC)
- **Implements (partly):** roadmap track T4, the detectability half only
- **Related:** [ADR-0067](0067-ngl-gnss-observation-source.md) (the GNSS source and its latency),
  [ADR-0055](0055-hypothesis-sum-type-and-scorer-registry.md) (a null states the smallest effect it
  could have detected), [ADR-0065](0065-block-bootstrap-intervals.md) (resample blocks)

## Context

T4 has two halves: adjudicating a contested claim about GNSS precursors, and the curve that any
such claim should be scored against, the minimum detectable precursory moment by lead time and
station geometry. The first needs a geodesist, a pre-registration and data access that is not
settled. The second is a measurement of an instrument and needs none of those to be built, only to
be believed.

Injection-recovery tests go wrong in known ways. The null is computed on data that contain the
signal. The noise is treated as white. The threshold is tuned and scored on the same windows. Daily
origins under a 90-day window are counted as independent.

## Decision

1. **A new package, `rupture.geodesy`,** importing numpy, scipy and `rupture.domain` only. An
   import-linter contract enforces it.
2. **The forward model is Okada (1985)**, implemented from the paper and tested against its Table 2.
3. **The detector is linear in the data at a fixed pattern of gaps.** Detrending, common-mode
   removal, ramp fitting and stacking are all linear, so the response to an injected moment is
   exact. Outliers may be dropped on formal sigma only, never on position, because a rule that
   looks at positions can delete the signal.
4. **The null is the detector at shifted origins on the same uninjected series.** The series records
   its injections and the null refuses a series that has any. A white-noise threshold is reported as
   a contrast and never used.
5. **Calibration and measurement use disjoint spans, calibration first.** The declared and the
   realised false-positive rates are both reported.
6. **A rate the calibration span cannot resolve is refused**: at least one expected exceedance among
   non-overlapping windows is required.
7. **The result is the minimum detectable moment at 80 % power, with a moving-block bootstrap
   interval** that resamples both spans, so the uncertainty of the threshold is included. `None` is
   returned when no moment reaches the target power. The opposite case, an evaluation span whose
   noise alone reaches it, is refused: the threshold does not transfer and there is no result.
8. **Demonstrations use invented faults and quiet years** and say so in their output. No earthquake
   origin time enters the harness until a pre-registration (ADR-0056) says which and why.

## Consequences

- Any future geodetic precursor claim in this repository can be asked for its minimum detectable
  moment, and a null result can state one.
- On synthetic noise the realised false-positive rate is 5.3 % at a declared 5 % with 40 independent
  calibration windows, and 5.6 % with 24. The excess is small, real, and not corrected.
- On real noise the realised rate ranged from 1.2 to 8.4 % at a declared 5 % across the
  demonstration's configurations. The realised rate must be quoted beside any threshold,
  and so must the slip it means on the declared patch. `rupture.pipelines.detectability_tables`
  prints all three together, and a test holds `docs/DETECTABILITY.md` to its output.
- Rows whose realised rates differ are not directly comparable. Each result therefore also carries
  the moment at a matched rate, with the threshold set on the evaluation span. That is a diagnostic,
  is not held out, and is never the reported threshold. It moved the demonstration's magnitudes by
  up to 0.06 (daily) and 0.11 (five-minute).
- The demonstration's settings are not pre-registered. The five-minute origin spacing was changed
  for compute cost after a run had been stopped, and the history cannot show what preceded what.
- The thresholds are those of this detector with a known fault and a known ramp. They are neither a
  lower bound for all detectors nor what a blind search would achieve.
- NGL's products are covered by CC BY 4.0 through the NBMG data policy, which its disclaimer page
  links. ADR-0067 had recorded "no SPDX" from the homepage alone and is amended with this ADR.

## Alternatives considered

- **Shuffling epochs, or an analytic white-noise threshold.** Rejected as the null: both destroy
  temporal correlation. On the demonstration data the white-noise threshold fires at 7 to 28 % of
  origins at a nominal 5 %.
- **A fitted parametric noise model** (white plus power law). Deferred. It would allow generalised
  least squares and a more sensitive detector, but the threshold would then rest on the fit.
- **Shifting each station separately in time.** Rejected as the null: it destroys the correlation
  between stations, which is the noise a stack is most exposed to.
- **A grid of injected moments.** Kept as a test, not as the method: the closed form is exact and
  the tests hold it to literal injection.
- **Demonstrating on a subduction zone before a known earthquake.** Rejected here. It would read as
  a result about that earthquake, without the pre-registration that would make it one.
