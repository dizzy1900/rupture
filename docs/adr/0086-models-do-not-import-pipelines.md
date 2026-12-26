# ADR-0086 — Models do not import pipelines, without exceptions

- **Status:** proposed
- **Date:** 2026-12-26 (UTC)
- **Completes:** the `models` contract added on 2026-09-10, which listed six exceptions
- **Related:** [ADR-0002](0002-hexagonal-architecture.md), [ADR-0040](0040-promotion-rule-single-encoding.md),
  [ADR-0071](0071-reporting-and-adapter-family-contracts.md)

## Context

Six imports in `rupture.models` reached into `rupture.pipelines`. Five came from two files that run a
whole schedule: they load a catalogue, issue forecasts, score them and write a report. That is what
`pipelines` is for; the files were in the wrong package. The sixth imported a formula, the Aki (1965)
b-value, from the module that estimates completeness.

## Decision

| Was | Is |
|---|---|
| `models/ensemble/protocol_runner.py` | `pipelines/ensemble_protocol.py` |
| `models/challengers/ntpp/schedule.py` | `pipelines/ntpp_schedule.py` |
| `models/challengers/ntpp/ablation.py` | `pipelines/ntpp_ablation.py` |
| `b_value_aki`, `InsufficientDataError` in `pipelines/completeness.py` | `domain/b_value.py`; `pipelines.completeness` still exports both, and `LOG10_E` |

`ntpp/ablation.py` broke no rule itself. It moves because it calls the schedule.

The contract keeps its name and loses its exceptions, so the next such import fails the build.

## Consequences

- No behaviour changes. No fit, forecast or score was recomputed.
- `python -m rupture.models.ensemble.protocol_runner` is now
  `python -m rupture.pipelines.ensemble_protocol`. The job manifest and `docs/DEPLOYMENT.md` say so. No
  alias is left at the old path. `rupture challenger` commands are unchanged.
- Older ADRs (0023, 0040, 0049) name the old paths. They are left as written.
- Six cross-family adapter imports are still excepted (ADR-0071).
