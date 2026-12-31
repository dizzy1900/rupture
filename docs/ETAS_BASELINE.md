# The ETAS baseline

Its operational baseline is the ETAS model of Mizrahi,
Nandan & Wiemer (2021), through the `etas` package pinned in ADR-0009, wrapped by
`rupture.adapters.forecasting.etas_mizrahi.MizrahiETAS` (the `ForecastModel` port). This page
says how a fit is configured, what is persisted, how a forecast is issued and what the known
limitations are. ADR-0018 records the design decisions behind issuance.

## Fit configuration per region

| Input | Source | Notes |
|---|---|---|
| Training events | `catalog.earthquakes().before(cutoff).at_least(Mc)`, then inside the region polygon and `depth_min_km ≤ depth ≤ depth_max_km` (events with unknown depth are kept) | Non-earthquake entries never reach the fit. `origin_time < cutoff` is asserted after filtering (`LeakageError`). |
| Mc | `region.mc.mc` if the region record carries a fitted estimate; else `catalog.preferred_mc()`; else an explicit `mc=` argument (`--mc`) | With none of the three the fit refuses to run. `diagnostics.mc_source` says which one was used. |
| Auxiliary window | `[training_start, training_start + auxiliary_years)`; default 2.0 years | Auxiliary events trigger but are not targets. Must leave a non-empty primary window before the cutoff. |
| Primary window | `[timewindow_start, cutoff)` | Events here are sources and targets. |
| `delta_m` | `region.magnitude_bin_width` (0.1) | Magnitudes are rounded to bin centres by the package. |
| `shape_coords` | region polygon as `[[lat, lon], ...]` | The package works in (lat, lon) order. |
| `coppersmith_multiplier` | 100 | Pairs farther apart than 100 × the Wells–Coppersmith subsurface rupture length are treated as uncorrelated. |
| `beta` | estimated (Tinti) unless `fixed_beta` is given | `b = beta / ln 10` is in the diagnostics. |
| `theta_0` | `DEFAULT_THETA_0`, a fixed EM start | Makes the fit reproducible run to run; the package would otherwise draw a random start. |

Parameters are the package's (`log10_mu, log10_k0, a, log10_c, omega, log10_tau, log10_d,
gamma, rho`) plus `beta`; see `GLOSSARY.md` § ETAS for their roles. They are recorded as stored,
never re-parametrised.

## What is persisted

`save_fit` writes `baselines/etas/<region_id>/`:

- `fit_result.json` — the full `FitResult` (`contracts/fit-result.v0.json`);
- `parameters.json` — the parameter dictionary with `parameter_snapshot_hash`, `fit_cutoff`
  and model version, for humans;
- `diagnostics.json` — `iterations`, `n_target_events`, `n_source_events`, `n_hat_background`,
  `branching_ratio` (`etas.inversion.branching_ratio`; `null` with a note when undefined),
  `b_value`, `mc`, `mc_source`, window bounds, `training_max_origin_time`, `area_km2`,
  `runtime_s`, `at_bound` (parameters sitting on an inversion bound), the package `ranges`,
  `theta_0`, the etas commit.

`log_likelihood` is the space-time ETAS log-likelihood of the primary window at the fitted
parameters (ADR-0046). The `etas` package exposes only the EM's expected complete-data objective —
a Q function defined relative to the current responsibilities, so not comparable across cut-offs or
regions — but every piece of the observed-data likelihood is produced by its own expectation step,
and `point_process_log_likelihood` assembles them:

```
lambda(t, x, y) = mu + sum_{j: t_j < t} (xi_j + 1) g(t - t_j, r_ij, m_j)

LL = sum_i log lambda(t_i, x_i, y_i)  -  mu * area * T  -  sum_j (xi_j + 1) G_j
```

That is the form at constant completeness, where every `xi_j` is 0. ETAS-I fits have no
log-likelihood: the field is `null` and the note says why (ADR-0073).

`diagnostics.log_likelihood_terms` carries the three terms separately (`observed_term`,
`background_integral`, `triggering_integral`) with `n_targets` and `n_sources`, so a reader can see
which part of a fit moved. What the number is conditional on — the auxiliary catalogue, fixed
`beta` (no magnitude term), and no spatial boundary correction, matching the package's own EM
objective — is in ADR-0046; two values are comparable when the region, `mc`, `delta_m` and window
agree, and not otherwise. For plain ETAS at an EM optimum, `background_integral + triggering_integral` equals the
target count, which is the sharpest check on the assembly and is asserted in
`tests/unit/forecasting/test_etas_log_likelihood.py`.

If the value cannot be computed (a variant the formula does not cover, or a non-finite term) it is
persisted as `null` with the reason in `diagnostics.log_likelihood_note` — never a substitute
quantity under the same name.

`MizrahiETAS.log_likelihood(catalog)` scores a stored fit again without refitting, refusing unless
the reconstructed training slice hashes to the fit's `training_catalog_hash`.

`converged` is `true` when the EM loop met the package's tolerance (summed absolute parameter
change < 0.001) with finite parameters. The package's own `invert()` has no iteration cap and
would run until that tolerance is met; rupture drives the same EM step sequence itself
(`MizrahiETAS._invert_capped`, step for step as upstream) under `max_iterations` (default 200)
and `max_seconds` (default 1800). Hitting a cap returns `converged=false` with
`diagnostics.converged_reason` naming it; the fit is persisted so the failure is on record, and
`forecast()` refuses to use it.

### The snapshot hash

`parameter_snapshot_hash = rupture.domain.snapshot_hash(parameters)` — SHA-256 over
`key=repr(value)` lines sorted by key. `FitResult` validates it on construction, every
`ForecastGrid` carries it, and the schedule runner fails (`LeakageError`) if it changes between
windows without a logged refit at a declared boundary.

## Issuance semantics

`forecast(history, issue_time, horizon, *, n_simulations=100, seed=None)`:

1. Requires a loaded fit with `fit_cutoff ≤ issue_time` (otherwise `LeakageError`: the parameters
   would have seen data after the issue time).
2. `history` must be earthquakes only, every event with `mw ≥ Mc` and `origin_time < issue_time`.
   Violations raise; nothing is filtered silently. Events outside the polygon or depth range are
   dropped because the region defines the process.
3. The package state is rebuilt at `issue_time` with the stored parameters (no `invert()`;
   ADR-0018). The simulation's source catalogue is asserted to end before `issue_time`.
4. By default in Python, and with `forecast issue --counts simulated`, `n_simulations` continuations of the history over `[issue_time, issue_time + horizon)` are
   simulated with numpy's global generator seeded from `seed`. `forecast issue` without that option **calculates** their mean
   instead, with no draws (ADR-0077, ADR-0096).
5. Expected counts per cell and magnitude bin are formed as in ADR-0018: triggered
   counts + analytic background term, times the analytic Gutenberg–Richter bin probabilities
   above the region threshold.

The grid's cells are the 0.1° lattice anchored at the polygon's bounding box, keeping cells whose
centre lies inside the polygon; magnitude bins come from `Region.magnitude_bin_edges()` (last bin
open). `ForecastGrid.id = <model>-<region>-<issue>-<horizon>`, with
`-smoothed-parents` after it when the smoothed law also places the parents of background aftershocks.

### Simulation count guidance

Only the triggered component is simulated. For a cell with triggered expectation λ per
continuation, the estimate after `n` continuations has relative standard error ≈ 1/√(nλ). With
the fixture (quiet California year, 30-day horizon) 100 continuations produce ~800 simulated
events above Mc and a total expected count of ~1.2 events at M ≥ 3.95, i.e. the *total* is known
to a few per cent but individual cells far from recent activity rest on 0–3 simulated events.
Guidance:

- gates and unit tests: 5–50 continuations (they check plumbing, not precision);
- protocol schedules: ≥ 1 000 continuations per issue time (minutes per window on a laptop for
  California-sized histories); record `n_simulations` and `seed` (both are on the grid and in
  the run log);
- when a cell's expected count matters (S-, L-tests on sparse regions), report the simulated
  event count from `ForecastGrid.notes` alongside.

> **Note, 2026-12-27 ([ADR-0085](adr/0085-simulation-noise-audit.md)).** 1,000 continuations are
> too few to score a window that holds a large sequence. In the Türkiye window issued 2023-01-26
> the score was still 17 nats short, on average, at 64,000. Use the calculated count (ADR-0077),
> or show how the score moves as continuations are added.

> **Note, 2026-12-24 ([ADR-0082](adr/0082-inference-under-clustering.md), proposed).** *The error
> formula 1/√(nλ), and "known to a few per cent"*: `interval-suspended`. Interval and p-value
> suspended: not shown to hold their nominal level on a schedule of this length and concentration.
> The point value describes this schedule. See ADR-0082; calibration test CAL-B decides. The error
> formula assumes a finite variance that a simulated total under these fits may not have without a
> maximum magnitude.

Zero-rate cells: cells with no simulated triggered event and negligible background mass have
expected count 0. An observed event in such a cell makes the M/S/L/CL log-likelihood −∞; the
evaluator records that as a rejection (statistic = most negative finite float, `passed=false`)
rather than hiding it. More continuations shrink but do not remove this; it is the model's own
statement about far-field cells.

## Determinism and seeds

`seed` seeds `numpy.random` (the legacy global generator the package uses). Reproducibility holds
for the same history, parameters, `n_simulations`, region and package version; it does not hold
across the package's own entry points (`ETASSimulation.simulate` reseeds from OS entropy), which
rupture therefore does not use. Fits are reproducible through the fixed `theta_0`.

## Published fits (2026-09-03)

Non-negotiable 3 requires the baseline's parameters and fit diagnostics to be published. The fits
are outputs of the `fit_etas` DVC stages (`baselines/etas/<region>/`, DVC-tracked, not in git);
this table is the published record — and, today, the only recoverable one. The DVC remote is a
placeholder directory that does not exist and has never been pushed to (`dvc.yaml` header), so a
fresh clone cannot `dvc pull` these fits: the numbers below are committed prose, the artefacts are
not committed at all. Treat the table as the record and `baselines/etas/` as a local cache until a
real remote exists and `dvc push` has run. All three are at the protocol's training cutoff
`2022-01-01T00:00:00Z`, use the region's published maximum-curvature Mc, and a 2-year auxiliary
window. Every fit is also archived under `baselines/etas/<region>/fits/<cutoff>/`, so a schedule's
refits never destroy the fit its own DVC stage declares.

| | `nepal-himalaya` | `turkiye-eaf` | `california` |
|---|---|---|---|
| Mc (fit) | 4.4 | 4.3 | 2.7 |
| Training events ≥ Mc | 772 | 405 | 55,828 |
| Training start | 1976-05-10 | 1976-01-07 | 1976-01-01 |
| EM iterations | 28 | 27 | 14 |
| Converged | true | true | true |
| Branching ratio | 0.689 | 1.044 | 0.953 |
| Any parameter at a bound | none | none | none |
| `log10_mu` | -7.1428 | -7.1908 | -6.4601 |
| `log10_k0` | 1.5137 | 0.2515 | -2.4114 |
| `a` | 2.4577 | 2.2663 | 1.8227 |
| `log10_c` | -2.4902 | -2.3516 | -2.8084 |
| `omega` | -0.0029 | -0.0687 | -0.0481 |
| `log10_tau` | 3.5733 | 3.7436 | 3.7316 |
| `log10_d` | 2.1779 | 1.7503 | -0.4531 |
| `gamma` | 0.7240 | 0.4475 | 1.5036 |
| `rho` | 1.5855 | 1.3948 | 0.6419 |
| `beta` | 2.3549 | 2.0895 | 2.1374 |
| implied b = beta/ln 10 | 1.02 | 0.91 | 0.93 |
| Snapshot hash | `bcd6f66f8bb3` | `f0b0865d9603` | `72e2f58edb60` |
| log-likelihood | -9,797.12 | -5,388.76 | -429,058.55 |
| — observed term | -9,036.12 | -4,999.76 | -374,857.49 |
| — background integral | 259.45 | 142.64 | 4,212.46 |
| — triggering integral | 501.55 | 246.36 | 49,988.60 |
| — primary-window targets | 761 | 389 | 54,201 |

`omega` is the Omori exponent offset (`p = 1 + omega`); `beta = b ln 10`.

**Known defects in these inputs.** `reports/regional-mc-audit.md` finds that all three betas are biased low,
because the fits cut at Mc but assume a bin edge at Mc − 0.05, and that the Nepal and Türkiye Mc is wrong for
1976 to 1994. No fit has been redone, and the table stands as published.

The fits date from 2026-09-03, before ADR-0046, so the log-likelihood row was **not** produced by
them. It was computed on 2026-09-04 with `MizrahiETAS.log_likelihood(catalog)`, which rebuilds
each fit's own window from its diagnostics, runs one expectation step at the stored parameters and
**refuses unless the reconstructed training slice hashes to the fit's `training_catalog_hash`** — so
each number is certified to belong to the parameter set in the column above it, on the catalogue
that produced it (`ee624a98462e`, `21ee1d78885f`, `c30a1e17e7e4`). No parameter moved. Each column satisfies
`background_integral + triggering_integral = targets` to within 1e-5 relative, the EM-optimum
identity.

**Reproduced on 2026-12-24.** Both catalogues were rebuilt from the live providers and refitted with
the `dvc.yaml` commands. Türkiye and Nepal came back **exactly**: the same training-slice hashes,
event counts, iteration counts, parameter snapshot hashes and log-likelihoods as the table above.
The provider catalogues did change (the whole-catalogue hashes are different), but no revision
touched an event these fits train on. Their `fit_result.json` files now carry `log_likelihood`.
California was not rebuilt or refitted: its column still rests on the 2026-09-03 run, and any
surviving copy of that file has `log_likelihood: null`.

Two diagnostics deserve a reader's attention rather than a footnote.

**Türkiye's branching ratio is 1.04**, at or just above criticality: on the fitted parameters an
average event's descendants do not die out in expectation. No maximum magnitude is applied, so
what keeps a simulated sequence finite is only the forecast horizon. It rests on 405 training events. rupture publishes
this rather than tuning it away; it is the reason to treat Türkiye rates as weakly constrained,
and the schedule below shows the model still scoring well there.

> **Note, 2026-12-26 ([ADR-0084](adr/0084-era-aligned-baseline-recipe.md), proposed).** The 1.044 stands as
> what this fit stores. It does not show that Türkiye is at or above criticality. The fit's early years
> are incomplete and its cut sits half a bin above its magnitude law; with those repaired the stored
> ratio is 0.827, and with a maximum magnitude of 8.0 this fit's own ratio is 0.853. Nor is Türkiye shown
> to be below it: the ratio counts offspring for ever, on a taper time the likelihood disfavours and sets
> no upper limit to, and at the maximum the repaired fit exceeds 1 as well. No published number changes.

> **Note, 2026-12-24 (ADR-0082).** *"Still scoring well there"*: `stands-as-description`,
> `pending-reference`. Describes this schedule. No inferential reading is attached (ADR-0082). To be
> examined against simulated reference sets (ADR-0082). This figure stays; a new result will be
> printed beside it.

**California cost 94 minutes of EM** over 55,828 events at Mc 2.70 (14 iterations). An earlier
attempt under the default 1800 s cap stopped after 6 iterations and was persisted with
`converged=false`; the adapter refused to issue from it, which is what the cap is for. The
converged fit used `--max-seconds 21600`.

## ETAS-I

`--model etas-i` fits, issues and schedules the variant for short-term aftershock incompleteness:
`Mc(t)` rises after a large event (Helmstetter et al. 2006, a southern Californian law applied
elsewhere by assumption), and each recorded source answers for the aftershocks of the events the
network missed. ADR-0066 covers the fit. ADR-0073 derives issuance, checks it on synthetic
catalogues, and says why `log_likelihood()` still refuses. Fits go to `baselines/etas-i/<region>/`.
At 2022-01-01 Türkiye's equals plain ETAS exactly and Nepal's does not. The parameters themselves are
not validated, and no comparison between the two models has been scored.
Plain ETAS is still the default everywhere.

**This is not the detection model of Mizrahi et al. (2021)**, who also publish an ETAS-I whose
probability of recording an event depends on the rate and the magnitude. It is the package's
variable-completeness inversion with an `Mc(t)` declared from outside, and it does not claim to
reproduce their `Mc(t)`.

**Nepal's ETAS-I fit leaves the plausibility bands** that `validate-etas` applies to the plain fit of
its fixture. The 33 events that change it were all recorded between 06:15 and 07:14 UTC on
2015-04-25. No gate looks at `baselines/etas-i/`, or at the regional plain fits.

| Nepal at 2022-01-01 | plain ETAS | ETAS-I | band |
|---|---|---|---|
| `log10_mu` | −7.143 | −7.115 | −9 to −2 |
| `log10_k0` | 1.514 | **2.344** | −6 to 2 |
| `a` | 2.458 | **3.528** | 0.5 to 3.5 |
| `log10_c` | −2.490 | −2.735 | −6 to 0 |
| `omega` | −0.003 | 0.013 | −0.9 to 1 |
| `log10_tau` | 3.573 | 3.591 | 1 to 5 |
| `log10_d` | **2.178** | **2.181** | −4 to 2 |
| `gamma` | 0.724 | 0.999 | 0 to 3 |
| `rho` | 1.585 | 1.980 | 0.05 to 3 |
| `beta` | 2.355 | 2.432 | 1.15 to 3.91 |
| branching ratio | 0.689 | 0.642 | 0 to 1 |

Bold values are outside the band.

### With a declared maximum magnitude

`BoundedETAS(m_max=..., incompleteness=...)` in `rupture.adapters.forecasting.etas_bounded` is plain ETAS or ETAS-I with one
maximum magnitude in the fit **and** in the forecast ([ADR-0093](adr/0093-etas-i-declared-maximum.md), proposed). It is an opt-in for
the adapter and for the comparison runner; no command-line option reaches it. `MizrahiETAS` is unchanged, bit for bit.

- With `D` the height of `Mc(t)` above the reference and `X` that of the maximum's upper edge above `m0`, a recorded source has weight
  `(1 - e^{-uX}) / (e^{-uD} - e^{-uX})`, `u = beta - alpha`, and a recorded target the same with `u = beta`. `beta` is the
  maximum-likelihood value for magnitudes cut off at both ends.
- `alpha >= beta` is admitted. The branching ratio in the diagnostics is the one under the maximum.
- The models are called `etas-mizrahi-bounded` and `etas-i-mizrahi-bounded`. `model_version` and the grid's `id` carry the maximum,
  and a fit is refused by a model with another one. An event above the maximum is refused too.
- `MizrahiETAS(m_max=...)` is something else: it bounds the forecast only, and its ETAS-I still refuses a maximum.
- It has run on SYNTHETIC catalogues only. No maximum has been chosen for any region.

## Known limitations

- **Uniform background in the fit, smoothed in the forecast.** The inversion estimates a spatially
  constant μ; the package's forecast (and rupture's analytic form of it) places background near
  past background events. flETAS (`free_background`) would fit a spatially varying μ and is not
  enabled in Prompt 1.
- **The issued grid mixes two background laws.** It places background events by the smoothed law and
  the parents of *their* aftershocks uniformly. `CalculatedCounts(..., background_parents="smoothed")`
  uses the smoothed law for both, in the calculated path only. `rupture forecast issue` does so since
  2026-12-31 ([ADR-0096](adr/0096-new-forecasts-calculated-one-law.md)), and such a grid says so in its `id`,
  `model_version` and `notes`. No published number used it.
- **Constant Mc in plain ETAS.** `mc` is one number per fit. ETAS-I is the variant with a declared
  `Mc(t)`; see § ETAS-I above. Completeness varying in space is not wired.
- **Sparse regions.** With few primary-window targets the background-location law rests on a
  handful of points and the branching ratio carries wide uncertainty; the diagnostics report
  `n_target_events` and `at_bound` so a reviewer can see it. A fit with zero primary-window
  targets cannot issue (the background law is undefined) and says so.
- **Parameters fixed within windows** (protocol § 6): a large sequence inside a window is
  forecast with pre-sequence parameters. The fixture shows this: fitted to mid-2019, the model
  puts ~1.2 events at M ≥ 3.95 on the 30 days that contain Ridgecrest (123 observed); the N-test
  fails, as it should.
- **The log-likelihood has no spatial boundary correction and no magnitude term** (ADR-0046), so
  it ranks fits of the same region, `mc` and window against each other and nothing else. It is not
  a model-selection score against a challenger: paired comparison is the evaluator's T- and W-tests
  on gridded rates (ADR-0010).
- **California's log-likelihood was scored after the fact**, by a hash-certified recomputation. The
  2026-12-24 refits confirmed the other two. See § Published fits.
- **Test fixture magnitudes are reported, not homogenised Mw.** `tests/fixtures/forecasting/`
  labels them `reported-as-mw:<type>`; production goes through `rupture catalog build`.
