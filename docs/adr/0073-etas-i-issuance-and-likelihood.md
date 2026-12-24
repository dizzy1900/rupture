# ADR-0073 — ETAS-I can be issued; its likelihood is still refused, and why

- **Status:** proposed
- **Date:** 2026-12-24 (UTC)
- **Amends:** [ADR-0066](0066-etas-i.md) decisions 7 (shared baselines directory) and 9 (issuance refused);
  [ADR-0046](0046-etas-log-likelihood.md) decision 1 (no value where completeness varies)
- **Partly implements:** [ADR-0059](0059-reference-baseline-set.md) (ETAS-I as the mandatory reference below completeness), for rate forecasts scored on grids and with a declared `Mc(t)`, not the detection model that ADR names (§ The model)
- **Extends:** [ADR-0018](0018-etas-issuance-without-refit.md)

## Context

ADR-0066 made ETAS-I fittable and refused everything downstream of the fit, for two stated reasons:
issuance fixed every source's responsibility factor at 1, and the likelihood assumed a constant
completeness. A baseline that cannot forecast is not a baseline, so ADR-0059's requirement could
not be met. This ADR derives both pieces and checks them on synthetic catalogues with known
parameters. **Issuance passed, so its refusal is lifted. The likelihood failed, so its refusal
stays.** Scoring on grids needs only the first.

## The model

All events above `m_ref` follow ETAS with rate `λ(t,x)`; magnitudes are independent and exponential
with rate `β`. An event at `t` is recorded if and only if its magnitude reaches `Mc(t)`, a declared
function of the events recorded **before** `t`. Write `Δ(t) = Mc(t) − m_ref`. A fraction
`q(t) = exp(−βΔ(t))` of events is recorded.

**This is not the detection model of Mizrahi et al. (2021).** That paper also publishes an ETAS-I in
which the probability of recording an event depends on the current rate and on its magnitude, and is
estimated with the other parameters. It is not implemented here. What is implemented is the package's
variable-completeness inversion with an `Mc(t)` declared from outside, by Helmstetter et al. (2006).
Results from it are not results about their model, and it does not claim to reproduce their `Mc(t)`.

### Issuance

The aftershocks expected from an event of magnitude `m` grow as `exp(αm)` with `α = a − ργ`.
Averaged over the magnitude law, the triggering expected from *all* events at an instant, over the
triggering expected from the *recorded* ones, is

```
∫_{m_ref}^∞ e^{(α−β)m} dm / ∫_{Mc}^∞ e^{(α−β)m} dm  =  e^{(β−α)Δ}  =  ξ + 1
```

So a sum over recorded sources, each weighted by `ξ_j + 1`, has the same expectation as the sum over
every source. That is the package's `responsibility_factor`, used by its inversion and by
`etas.simulation` when a source table carries it; the adapter had overwritten it with 1.

**The simulated continuation keeps a factor of 1 and a single cut at `m_ref`.** ADR-0066 named the
scalar cut as a second obstacle. It is not one: simulated events are the entire process, not a
recorded subset, so there is nothing unrecorded for them to answer for.

### Likelihood

Recorded events are a thinning of the full process by `q(t)`, which is predictable, so their
intensity is `q(t)λ(t,x)` and

```
LL = Σ_i log[ q(t_i) λ(t_i,x_i) ]  −  ∫ q(t) [ μA + Σ_j g_j(t) ] dt        (j over ALL events)
```

This is exact, and unusable: the second sum runs over events nobody recorded. The obvious
substitute sums over recorded events with weight `ξ_j + 1`, as issuance does. **It is biased.** A
recorded event raises `Mc(t)` for its own aftershocks, so its `g_j` is integrated exactly where `q`
is small. The missed events it stands in for were too small to raise anything, and theirs was not.
The substitute therefore expects too few recorded events. Issuance escapes this because it forecasts
events that occur, so no `q` appears.

ADR-0046's form, which weights each target by the package's `ζ_i + 1 = 1/q(t_i)` and integrates the
unthinned rate, is not a likelihood of the recorded events either. `fit()` persisted it for ETAS-I
fits. None was committed.

## Decision

1. `issuance_state` gives each source `ξ_j + 1` under ETAS-I and 1 under plain ETAS. `forecast()`
   and `issuance_state()` no longer refuse.
2. **`log_likelihood()` still refuses under ETAS-I**, and `fit()` now persists `null` with the
   reason in `diagnostics.log_likelihood_note`.
3. **`α ≥ β` is refused** wherever a source has `Δ > 0`. Both integrals above then diverge; the
   package's formula still returns a number, below 1, as if missing events removed aftershocks.
   Issuance raises. `fit()` uses the same factor in every EM step, so a fit that *ends* there is
   persisted with `converged=false` and the reason in its notes.
4. **`m_max` is refused** under ETAS-I issuance wherever a source has `Δ > 0`. The factor is derived
   for an unbounded magnitude law, and the inversion uses the unbounded form.
5. ETAS-I fits live in `baselines/etas-i/<region>/`. Plain ETAS keeps `baselines/etas/<region>/`, so
   no DVC output moves. `--model etas-i` selects it in `forecast fit`, `forecast issue` and
   `evaluate schedule`, and `dvc.yaml` gains a `fit_etas_i` stage.
6. `forecast(superpose=k)` draws `k` continuations per simulator call by repeating each source `k`
   times and scaling the background. Continuations are independent and offspring counts are Poisson,
   so the sum has the same law. **The default stays 1**, the path behind every published number.
7. **Plain ETAS is unchanged.** Rebuilding the catalogues and refitting at 2022-01-01 with this
   code reproduces the published snapshot hashes for Türkiye and Nepal exactly.

## Evidence

`reports/protocol/synthetic/eval/etas-i-synthetic-check.json`, from
`python -m rupture.pipelines.synthetic_etas`. **Synthetic**: catalogues drawn from a declared ETAS
process by a generator that shares no code with the `etas` package, then thinned by a declared
`Mc(t)` far harsher than any real network's. Everything is evaluated at the true parameters.

**What was declared before the run below** (commit 62ff219). Seed 20261225, 2,000 catalogues. A ratio passes if it
is within 0.02 of 1 and within 3 standard errors. Issuance is judged only on sources with
`0 < Δ ≤ 1`; larger `Δ` is listed and not judged.

**Result**, 15.9 % of events missed:

| Quantity | Ratio ± s.e. | z | Verdict |
|---|---|---|---|
| Issuance, factor `ξ + 1`, `0 < Δ ≤ 1`, over the truth | 0.998 ± 0.003 | −0.7 | passes |
| Issuance, factor fixed at 1 (control) | 0.604 ± 0.007 | −58 | fails, as it must |
| Likelihood integral, all events as sources, over recorded events | 0.9997 ± 0.0010 | −0.3 | passes: the thinning is right |
| Likelihood integral, recorded events with `ξ + 1`, over the row above | 0.9939 ± 0.0003 | −24 | **biased low** |
| The same substitute, `Mc(t)` from an unrelated catalogue, over recorded events | 1.0006 ± 0.0009 | 0.7 | passes |
| Issuance, `Δ > 1` (listed, not judged) | 0.954 ± 0.036 | none | infinite variance |

No single catalogue holds more than 4 % of the variance of a judged row. The bias is inside the 0.02
tolerance, and the refusal stands anyway: it is systematic, and it grows with incompleteness. The
fifth row is the diagnosis. When completeness is set by an unrelated catalogue, recorded events do
not lower their own `q`, and the bias goes.

**Runs this one replaces.** They are recorded because the statistic changed after they were seen.
The code that produced them was never committed, so this table cannot be reproduced from git.

| Run (seed 20261224) | Issuance, all `Δ`, over truth | Likelihood substitute |
|---|---|---|
| 3 catalogues | 1.001, z = 0.06 | 1.002, z = 0.05 |
| 100 catalogues | 1.210, z = 0.96 | 0.987, z = −3.0 |
| 2,000 catalogues | 1.013 ± 0.013, z = 1.0 | 0.9959 ± 0.0010, z = −4.0 |

The issuance column cannot support anything. Summed over every `Δ`, the inflated total has infinite
variance (its second moment grows as `e^{αM}e^{βΔ}`, and `Δ` rises one for one with `M`), so its z
has no reference distribution; in the 100-catalogue run one catalogue held 98.6 % of the squared
difference. A review found this, and the restriction to `Δ ≤ 1` is its remedy. The likelihood
column is the reason for decision 2.

Tests tie this to the code: the adapter applies the same factors to a synthetic catalogue as the
study does, and where no event was recorded under a raised `Mc(t)`, ETAS-I and plain ETAS issue
grids equal bit for bit from real data.

## What is approximate

- **Completeness is declared, not estimated.** See "This is not the detection model" above.
- **Unrecorded events enter issuance by expectation.** The total is unbiased at a fixed issue time;
  the timing and location of missed events are borrowed from recorded neighbours, and a moment with
  no recorded event contributes nothing.
- **Unbiased is not precise.** The factor multiplies whatever was recorded, so after a large
  mainshock a few recorded events can carry most of an issued total, and that total has infinite
  variance over catalogues.
- **Borrowed triggering is spread too widely.** Kernel area scales as `e^{γm}`, and the recorded
  events standing in are larger than the missed ones, so the area is too large by `e^{γΔ}`: 1.31 at
  Türkiye's `γ` for `Δ = 0.6`. Cell rates are slightly too diffuse early in a sequence. Totals are
  not affected.
- **The fitted parameters are not validated.** The check is at true parameters. The package's
  inversion would be unbiased if its plug-in rate were the true conditional rate. It is not, and
  the bias has not been measured.
- **Counts are of events that occur, not events that get recorded.** A window containing its own
  large mainshock records fewer than the grid expects, and that is scored as over-forecasting. It
  is not corrected here.

## Consequences

- A reference of the kind ADR-0059 requires can now be computed for any region with a declared
  `Mc(t)`, for grid-based scores. It is not the detection-probability model that ADR describes. A next-event log-likelihood comparison, which is what EarthquakeNPP reports, still cannot
  be made against ETAS-I here.
- ETAS-I fits exist at 2022-01-01 for both rebuilt regions. **Türkiye's is plain ETAS's, to the same
  snapshot hash**, because no training event there was recorded under a raised `Mc(t)`. Nepal's
  differs (branching 0.642 against 0.689), on 33 affected events of 772 and through an inversion
  this ADR has not validated. Three of its parameters fall outside the bands `validate-etas` applies
  to the fixture fit (`docs/ETAS_BASELINE.md` § ETAS-I).
- **No comparison with plain ETAS has been scored.** Simulated rates from the published fits are not
  safe to compare: both have `α ≥ β/2` (Türkiye 1.64 against 2.09, Nepal 1.31 against 2.35) and no
  `m_max`, so the productivity of simulated events has infinite variance and the seed could decide
  the result. The comparison waits for a deterministic expected-rate calculation.
- The `Mc(t)` law is still Helmstetter et al.'s southern Californian one, applied elsewhere by
  assumption. Nothing here tests it.
- **How much ETAS-I can differ from ETAS depends on the background Mc.** The curve for a magnitude-M
  trigger stays above `Mc` for `10^((M − 4.5 − Mc)/0.75)` days. After an M7.8 that is 1.1 hours at
  Türkiye's 4.3 and 49 minutes at Nepal's 4.4, against 12 days at 2.5. On this repository's two
  rebuilt regions the models are nearly the same model by construction. Testing one against the
  other needs low-completeness catalogues.

## Alternatives considered

- **Keep refusing issuance.** Rejected: its derivation holds and is checked against known parameters.
- **Accept the substitute likelihood with a caveat**, since its bias is under one per cent even here.
  Rejected: the bias grows with incompleteness, which is where ETAS-I would be used, and ADR-0066
  already declined to let a note carry a number that should not be quoted.
- **Simulate the unrecorded events explicitly** and average the forecast over them. This is the
  exact treatment, and it would give a valid likelihood. Deferred: it needs a sampler conditioned on
  what was recorded.
- **Thin the simulated continuation by its own `Mc(t)`** to forecast recorded counts. Deferred: it
  changes what the grid means, and consumers of a rate forecast want the events that occur.
