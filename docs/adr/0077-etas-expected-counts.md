# ADR-0077 — The ETAS expected count is calculated, not simulated

- **Status:** proposed; used for new forecasts since 2026-12-31 by [ADR-0096](0096-new-forecasts-calculated-one-law.md)
- **Date:** 2026-12-24 (UTC)
- **Extends:** [ADR-0018](0018-etas-issuance-without-refit.md) (issuance: the triggered component
  is the mean over stochastic continuations)
- **Related:** [ADR-0073](0073-etas-i-issuance-and-likelihood.md) (ETAS-I issuance),
  [ADR-0080](0080-magnitude-tail-declared-corner.md) (tapered magnitude tail; **not supported
  here**, see "Not done"),
  [ADR-0065](0065-block-bootstrap-intervals.md) (intervals),
  [ADR-0046](0046-etas-log-likelihood.md), [ADR-0066](0066-etas-i.md)
- **Code:** `src/rupture/adapters/forecasting/etas_expected.py`,
  `tests/unit/forecasting/test_etas_expected.py`. No published number changes with
  this ADR. Amended 2026-12-26 and 2026-12-31, at the foot.

## Context

`MizrahiETAS.forecast` estimates the triggered rate per cell by counting events in simulated
continuations of the history (ADR-0018). The estimate is a Monte Carlo mean, and for two of the
three published fits it is the mean of a quantity with no variance:

| fit | α = a − ργ | β | β/α | branching ratio n |
|---|---|---|---|---|
| Türkiye (`f0b0865d`) | 1.6422 | 2.0895 | 1.272 | 1.0438 |
| Nepal (`bcd6f66f`) | 1.3098 | 2.3549 | 1.798 | 0.6891 |
| California (table values, `docs/ETAS_BASELINE.md`) | 0.8575 | 2.1374 | 2.492 | 0.9532 |

An event of magnitude `m` has `κ0·exp(α(m − m0))` expected direct aftershocks and magnitudes are
exponential with rate β, so the productivity of a random event is Pareto with index β/α. Below 2
it has no variance, and neither Türkiye nor Nepal is run with an `m_max`. A separate as-of replay
reported one Türkiye window at 71.6 expected events with one seed and 12,495.9 with another (not
reproduced here; the parameters of those fits are examined below).

The mean itself is a deterministic functional of the fit and the history. This ADR records how it
is calculated, what in the calculation is exact and what is approximate, how two independent
derivations of it were reconciled, and whether the mean is the right thing to score.

Everything below that involves a simulated catalogue is **synthetic** and says so. "Measured"
means a number produced in this work by the stated procedure; "derived" means it follows from the
formulas and was not separately measured.

## What is calculated

The mean, over the simulator's randomness and given the history, of exactly what
`MizrahiETAS.forecast` averages: the count of non-background simulated events in
`[issue, issue + horizon)` in each lattice cell. The definitions are the pinned package's
(`etas/simulation.py`, `etas/inversion.py`), read from its source as the adapter calls it:

- **One reference magnitude.** The adapter passes `mc = m0 = m_ref − δm/2` and leaves the
  simulator's own `delta_m` at 0, so `m0` serves productivity, kernel width and the magnitude law.
  Write `x = m − m0`. Observed sources are bin centres, so a source at `m_ref` has `x = δm/2`.
- **Time.** `g(t) = exp(−t/τ)(t + c)^(−1−ω) / I_T`, `I_T = exp(c/τ) τ^(−ω) Γ(−ω, c/τ)`;
  `G(t) = 1 − Γ(−ω, (t+c)/τ)/Γ(−ω, c/τ)`. `c`, `τ`, `d`, `k0`, `μ` are `10^log10_*`.
- **Space.** An offspring is displaced by `r` km at a uniform angle, `P(r² > s) = (1 + s/d_x)^(−ρ)`,
  `d_x = d·exp(γx)`, and converted to degrees on a flat map: 111.3188 km per degree of latitude
  (`2R·asin(sin 0.5°)`, `R = 6378.1`), and `2R·asin(cos φ · sin 0.5°)` per degree of longitude
  **at the parent's latitude**. The inversion uses haversine distances; the simulator does not,
  and the mean follows the simulator.
- **Productivity.** `κ(x) = κ0·exp(αx)`, `κ0 = k0·π·d^(−ρ)·I_T/ρ`. Observed sources carry the
  ETAS-I factor: `κ_j = (ξ_j + 1)·κ(x_j)` (`prepare_auxiliary_catalog` multiplies by
  `xi_plus_1`); every simulated event carries 1.
- **Magnitudes of simulated events** are independent of everything, with density
  `β·exp(−βx)/(1 − exp(−βX))` on `[0, X)`, `X = m_max + δm/2 − m0`, or `X = ∞`.
- **No polygon cut.** `generate_aftershocks` is called with `polygon=None` and the continuation
  with `filter_polygon=False`. The process lives on the whole plane; offspring leave the region
  and trigger back into it. Only the final binning restricts to cells.
- **Background.** In-window background events are Poisson with mean `μ·|A|·L` (`|A|` =
  `polygon_surface`), uniform in time and uniform **in degrees** over the polygon. The adapter
  discards them and keeps their descendants.
- **A cut that never binds.** The simulator drops any delay longer than
  `simulation_end − auxiliary_start`. The package filters its catalogue on `auxiliary_start`, so
  no source the adapter passes is older than that and the cut removes nothing. It is not
  modelled.

The branching ratio of what is simulated is

    n = κ0·β·(1 − exp(−(β−α)X)) / ((β−α)(1 − exp(−βX))),   n = κ0·β/(β−α) for X = ∞.

The package's own `branching_ratio(theta, beta, dm_max)` omits the factor `1/(1 − exp(−βX))`
that its magnitude sampler applies; the unit suite pins both.

## The calculation

**The mean satisfies a linear Volterra equation.** Simulated magnitudes are independent of time,
place and parent, so averaging over the parent's magnitude leaves one kernel, and by linearity of
expectation over the Poisson offspring the mean rate of triggered events is

    Λ(t, ·) = Λ0(t, ·) + n ∫_0^t g(t − s) · T Λ(s, ·) ds,

with `T` the one-step displacement of a parent of random magnitude and `Λ0` the first generation
of the observed sources plus that of the background. Time and space separate generation by
generation.

**Time: one scalar equation.** `D(t; z) = Σ_{k≥1} z^k G_k(t)`, with `G_k` the distribution of a sum
of `k` delays, solves `D = z·G + z·(g * D)`. `1 + D(t; n)` is the mean number of events descended
within `t` from one event, itself included; call it `M(t; n)`. Because `G_k(t) ≤ G(t)^k` and `g`
is bounded, the series converges for every complex `z`: **`M` is entire in `z`, so a
supercritical fit has a finite mean over any finite horizon**, growing like `exp(sL)` with
`n·ĝ(s) = 1`. The equation is solved once per fit and horizon, for all `z` at once, by product
integration on a mesh uniform in `log(t + c)` with the kernel integrated exactly against the
hat functions (incomplete-gamma closed forms near the singularity, six-point Gauss elsewhere).

**Space: every kernel is a Gaussian scale mixture.** With `S ~ Gamma(ρ, 1)` the displacement is
`N(0, V·I)` with `V = d_x/(2S)`. Variances add under convolution, so a chain of steps is again a
scale mixture and the algebra of generations is multiplication of Laplace transforms in `V`:

    ν̂_x(p) = (2/Γ(ρ)) (w/2)^ρ K_ρ(w),  w = √(2p·d_x)
    Z(p)   = κ0·β/(1 − exp(−βX)) ∫_0^X exp((α−β)x) ν̂_x(p) dx,   Z(0) = n.

`Z(p)` is the branching ratio seen at spatial frequency `|ξ|² = 2p`; the magnitude-dependent
kernel width is carried exactly through it. All descendants of source `j` in the window are a
Gaussian scale mixture centred on the source, with mixing transform

    Ω̂_j(p) = κ_j ν̂_{x_j}(p) · [ G(Δ_j + L) − G(Δ_j) + ∫_0^L g(Δ_j + L − t) D(t; Z(p)) dt ],

`Δ_j` the source's age at issue. The first term inverts in closed form; the second is inverted
on a fixed Talbot contour, which needs `D` at complex `z = Z(p)`: the same Volterra solve in
complex arithmetic. No generation is ever truncated.

**Cells: integrate, never evaluate at the centre.** A Gaussian of variance `V` centred on a
source puts a product of two normal-CDF differences in a rectangular cell, using the source's own
east-west scale. No cell area enters the method. For a source at a cell centre the centre value
times the cell's area exceeds the source's whole mass (unit test); the two derivations measured
centre/integral ratios from 0.58 to 61 depending on kernel and position.

**Background descendants.** `B̂(p) = μ|A| ∫_0^L D(t; Z(p)) dt` per unit parent density. The
polygon is cut into thin east-west strips, each the polygon's exact cross-section at the strip's
mid-latitude; a parent uniform on an interval, displaced by a Gaussian and binned, is a
difference of `z·Φ(z/σ) + σ·φ(z/σ)`, so the field is one separable sum per variance.

**Invariant.** Integrating space out,
`N_plane = Σ_j κ_j [G(Δ_j+L) − G(Δ_j) + ∫ g(Δ_j+L−t) D(t; n) dt] + μ|A| ∫_0^L D(t; n) dt`,
from the time equation alone. Every result carries it, and every result carries the Laplace
transform of the recovered mixing density checked against the transform it was inverted from.

**ETAS-I** enters only as the weight on observed sources. The mean is linear in it.

**m_max** enters through `X` in `n`, `Z(p)` and the magnitude law. With a finite `X` every moment
of productivity is finite for any α, and the mean is smooth through α = β (unit test).

**α → β without m_max.** `n` diverges like `1/(β−α)`, and the share of `n` owed to simulated
parents above `m*` is `exp(−(β−α)(m* − m0))`: the mean is carried by ever larger magnitudes. The
mixed kernel's tail index is `min(ρ, (β−α)/γ)`, which goes to zero, so the diverging mass is
spread over a diverging area (derived). At α ≥ β the mean is infinite for every horizon and the
calculation refuses.

## Two derivations, reconciled

Two derivations were made independently, each with its own prototype. Where they disagreed the
question was settled from the package source or by a numerical experiment.

| Point | Derivation A | Derivation B | Settled by | Outcome |
|---|---|---|---|---|
| Summing generations | Laplace transform in the variance, Talbot inversion, no cut-off | generation series cut off by a bound, variances summed by a quadrature operator | both run on the same problems: four synthetic ones and 26 real issue times | they agree on the observed sources' cascades: largest relative cell difference 1.7e-5 (synthetic), 1.8e-5 (Türkiye), 1.4e-5 (Nepal), in line with B's own stated quadrature error. (The background part differs for the reason given under "Background parents".) The module uses A's method: it has no generation cut-off and treats `n > 1` like any other value |
| Supercritical fits | "nothing changes in the algorithm" on a log-time mesh | the mesh must resolve the growth; an unrefined one did not converge | the as-of fit's parameters, 30 days | **B is right.** A's mesh gives `M(30 d)` = −1.4e32, 3.1e30, 4.1e27 at 24, 48, 96 nodes per e-fold where the converged value is 6.065e26. The module caps the step at `1/(nodes × growth)` and solves for `exp(−st)·D`, which levels off: 6.06435e26 and 6.06545e26 at 24 and 48. A's illustrative 3.6e15 (Türkiye's kernel, n = 3.9) was unconverged; the value is 9.515e14, also with the growth limit bypassed |
| The as-of fits | not computed | `M(30 d)` = 6.07e26 and 4.33e22; 3.39 and 3.32 with `m_max` 8.0 | the module | 6.065e26 and 4.329e22; 3.3928 and 3.3229. B's figures stand. The two large values were obtained with the module's growth limit bypassed: as shipped it refuses both fits without an `m_max`, because their means grow by more than 30 e-folds in 30 days |
| `m_max` convention | n = 0.9218 at `m_max` 9.0 | 0.919 "with an upper edge of 9.0" | the adapter passes `m_max + δm/2` | both right for what each states: 0.9218 (bin centre 9.0) and 0.9191 (edge 9.0). The module takes the bin centre, as the adapter does |
| km per degree of latitude | `2R·asin(sin 0.5°)` = "111.3195" | `Rπ/180` | arithmetic; the package's `haversine` | the same expression. With the package's `R = 6378.1` it is 111.3188; A's digits belong to `R = 6378.137`. The unit suite compares with the package's function to 1e-13 |
| Size of the frozen east-west scale (below) | 0.47 % of a cell per 0.25° of shift, "not a bound" | 0.13 % (Türkiye) and 0.18 % (Nepal) of a second-generation cell | quadrature over the intermediate parent's latitude, rerun | B's is the right kind of number (an error, not a sensitivity) and is reproduced: see the table of approximations |
| Background parents | uniform inside each cell, edge cells by their covered share; "removable by subdividing" | the same; effect "not isolated" | halving the boxes on the two real polygons | **neither measured it and it was the largest error in the calculation**: up to 2.6 % in cells at the polygon's edge. Replaced by strips; see below |
| When to refuse | α ≥ β without `m_max`; a ceiling on `M(L; n)` declared in advance | also refuse `n·G(L) ≥ 1` without `m_max` | a decision, not a measurement | decision 4 |
| The count distribution | quantiles from simulation | a generating-function solve, no random draws | not reconciled | not implemented here; see "Not done" |

## What is exact and what is approximate

Exact, in the sense that no approximation is made beyond floating point:

- the time kernel, its distribution function and first moment (closed forms); the first
  generation's time factor `G(Δ+L) − G(Δ)`, including a source seconds before the issue time;
- the generation sum, for subcritical and supercritical fits alike;
- the separation of time and space, generation by generation;
- the power-law kernel as a Gaussian scale mixture, and the magnitude-dependent width through
  `Z(p)`;
- cell integrals, the source's position inside its cell, and the first generation's geometry;
- triggering outside the region and back into it: the calculation has no boundary;
- the ETAS-I weights, `m_max`, the half-bin conventions and the split over magnitude bins.

Approximate. Every row except the last two is a resolution setting, is refined by
`Resolution.refined()`, and is therefore inside the per-cell numerical error the function returns
(`cell_error`). That is not the total error: the frozen east-west scale is outside it and is the
larger of the two in many cells. Every result names it in `diagnostics.not_covered_by_rtol`.

| What | Size, and how it was obtained |
|---|---|
| Time mesh: `D` piecewise linear, 24 nodes per e-fold of `t + c`, of τ and of the growth | second order (unit test: error ratios above 3 per doubling). Measured relative error of `M(30 d; n)`: 1.2e-5 (Türkiye), 5.8e-6 (Nepal), 1.1e-5 (California), by Richardson against the doubled mesh; reported per call as `time_relative_error` |
| Trapezoid rule in `log V`, step 1/3 | the integrand is analytic in a strip, so the error falls like `exp(−π²/step)` (derived). First-generation cell masses agree with brute-force 2-D quadrature of the power law to 1e-7 (unit test) |
| Talbot inversion, 20 nodes | reported per call as `transform_relative_defect`; measured 5e-11 to 3e-10 on the test problems |
| Variances above 4e10 km² dropped | a Gaussian that wide puts at most `A_cell/(2πV)` = 5e-10 of its mass in a 0.1° cell (derived) |
| Magnitude quadrature for `Z(p)`: 24-point Gauss–Legendre on panels of 0.5, stopped at `34.5/(β−α)` | measured against 48 points on panels of 0.125 on the whole contour: at most 1.6e-10 (γ = 1.5), 1e-15 (γ = 0.45) |
| Polygon as strips, 32 per cell row | a sloping edge becomes a staircase. Measured against 128 strips on the real polygons with the published parameters: largest cell change 2.9e-5 (Türkiye), 8.6e-5 (Nepal). With a 0.6 km kernel (California's table parameters on the Türkiye polygon, a synthetic combination): 7.0e-5 at 32, 1.8e-5 at 64. East-west polygon edges are exact at any setting |
| All of the above together | the function returns the per-cell change between the requested resolution and its refinement and refuses (`ToleranceError`) when the lattice total or the largest cell moved by more than `rtol` (1e-4). Measured on 26 real issue times: total 1.5e-5 to 2.3e-5 |
| **Frozen east-west scale.** From the second generation on, east-west distances use the km-per-degree of the *observed ancestor's* latitude; the simulator uses each parent's own. The first generation is exact | **not a resolution setting and not covered by `rtol`.** Measured for the second generation of one source by quadrature over the intermediate parent's latitude, largest relative cell error on a 3.5° × 6° box: 0.128 % (Türkiye kernel, M7.8 at 37.7° N), 0.059 % (same, M4.3), 0.145 % (Nepal kernel, M7.8 at 27.7° N), 0.027 % and 0.007 % (California kernel, M6.0 and M3.0 at 36.2° N), **0.290 % at 60.2° N**; mean absolute error 0.001 % to 0.05 %; the box total moves by less than 1e-6. It grows as `tan(latitude)`. **All later generations together, measured on 2026-12-25** (SYNTHETIC source one day old, 30 days, the same box): Fourier in longitude and convolution in latitude, every parent at its own scale, against the same scheme with the scale frozen. Largest relative cell error of the later generations: **0.262 %** (Türkiye, M7.8), 0.193 % (Türkiye, M4.3), 0.263 % (Nepal, M7.8), 0.036 % and 0.025 % (California, M6.0 and M3.0), **0.595 % at 60.2° N**; of the whole cell, first generation included: 0.225 %, 0.189 %, 0.147 %, 0.021 %, 0.022 % and 0.513 %; the average over expected events is 0.001 % to 0.042 %. So the whole cascade is about twice the second generation alone for the M6.0 and M7.8 sources, and over three times for the M4.3 and M3.0 ones. The scheme's own second generation gives 0.128 %, 0.059 %, 0.144 %, 0.007 % (California M3.0) and 0.290 %, the figures above, but 0.017 % for California M6.0. A third calculation, in real space and written by the reviewer, also gives 0.017 %, so the earlier 0.027 % is superseded; a step too coarse in the parent's latitude would explain it, which was not confirmed. Towards the regions' northern limits it is larger: 0.295 % for Nepal's kernel at 30.5° N, and 0.305 % for Türkiye's at 42° N, beyond its region's 39.5° N. **Not measured for background parents, for many sources together or for other horizons.** The simulator comparisons below could not resolve an error this small |
| Background parents share the simulator's law | none against the simulator, which also places them uniformly (ADR-0018). Its difference from the smoothed background law was not measured; switching is a model change the method supports by adding the smoothing variance |

**What was wrong in the first version, and is recorded because it was found by measuring.**
Both derivations placed background parents uniformly inside each 0.1° box, weighted by the share
of the polygon the box holds, and both called the effect small without isolating it. Halving the
boxes twice on the real polygons moved the descendants of background events by up to 2.6 % in
cells next to the polygon's edge (0.6 % and 0.9 % elsewhere) and by −0.19 % (Türkiye) and −0.22 %
(Nepal) in their lattice total; and the refinement check could not see it, because it never
refined the boxes. The strips replaced it.

## Decision

1. **The calculation is `etas_expected.expected_triggered_counts`**, and it reproduces the
   simulator's law as the adapter calls it, not a textbook ETAS. Where the package's simulator
   and its inversion differ (flat map against haversine; the normaliser of the truncated
   magnitude law) the calculation follows the simulator, because the simulator is what the
   published numbers came from.

2. **It is opt-in and changes no default.** `MizrahiETAS.forecast` gains a keyword whose default
   keeps simulation; every published number reproduces as before. Replacing a published
   baseline's triggered component is a separate, pre-registered step, because scores against
   that baseline will move (see "Consequences").

3. **Infinite means are refused, not returned.** α ≥ β with no `m_max` raises
   `InfiniteMeanError`. So do the kernel branches that were not derived (`ω ≥ 0`, narrowed to `ω ≥ 1` by the amendment; `τ = ∞`),
   a source at or after the issue time (`LeakageError`), and growth beyond `exp(30)` over the
   horizon.

4. **"Not forecastable" is declared by the caller before scoring, and the calculation enforces
   it.** Two ceilings are arguments, not constants: `max_horizon_branching_ratio` on
   `n_H = n·G(L)`, the mean number of *direct* offspring of a simulated event that fall inside
   the horizon, and `max_mean_progeny` on `M(L; n)`. The recommended registration is
   `max_horizon_branching_ratio = 1` (derivation B's rule): below it every generation inside the
   window is smaller than the last and `M ≤ 1/(1 − n_H)`; above it the mean is dominated by
   generations that have not happened yet. It is not hard-coded because the mean above it is
   still computed correctly (a synthetic fit with `n_H` = 1.06 agrees with the simulator, unit
   test) and because a threshold chosen after seeing which fits it removes is not a threshold.
   The published fits are below it at 30 days: `n_H` = 0.567 (Türkiye), 0.467 (Nepal), 0.573
   (California). The as-of replay fits are far above: 2.68 and 2.55.

5. **Every expected-count grid carries its diagnostics**: `n`, `n_H`, `M(L; n)`, the growth rate
   if supercritical, the tail index β/α, the upper magnitude edge, the whole-plane totals from
   the time equation, the split of the lattice total into first generation, later generations
   and background descendants, and the four numerical checks with the resolution used.

6. **The mean is the forecast that is scored, and it is never reported alone** (next section).

## Is the mean a sensible forecast when productivity has no variance?

**Yes as the number a Poisson grid score should be given; no as a description of what will
happen; and for a fit like the as-of replay's, no in either sense.**

*Why yes.* The grid scores are Poisson log-likelihoods per cell, `N·log λ − λ`. Its expectation
over any count distribution with a finite mean is maximised at `λ = E[N]`: the rule asks for the
mean and needs no variance. An infinite productivity variance does not make the mean wrong. It
makes the mean expensive to estimate by simulation, and that is the problem the calculation
removes. The mean exists if and only if α < β or `m_max` is set.

*What a simulated mean is instead.* A Monte Carlo average of N continuations of a Pareto(β/α)
quantity converges like `N^−(1 − α/β)`: `N^−0.21` for Türkiye, `N^−0.44` for Nepal (derived from
the tail index; ten times more simulations cut Türkiye's error by 1.6). It is usually below the
mean and occasionally far above it. Measured:

- **Real fits and histories.** For the 13 published 2022 windows of each region the published
  total (mean of 1,000 continuations) over the calculated one is 0.777 to 1.152 for Türkiye,
  **below 1 in 10 of 13**, mean 0.904; and 0.938 to 1.139 for Nepal, below 1 in 7 of 13, mean
  1.007. The windows of a region share almost all their sources, so 13 is not 13 independent
  trials.
- **Synthetic** (Türkiye's parameters, raised background, five invented sources, 30 days;
  calculated whole-plane mean 25.16): the means of 40 batches of 500 continuations run from
  20.6 to 34.9, median 22.8, and 32 of the 40 fall below the calculated mean. With `m_max` 6.4
  the same problem has mean 17.80, and the 40 batch means run from 17.3 to 18.6 with 22 below.

*Why not alone.* Three things remain true after the Monte Carlo noise is gone.

1. **The mean leans on magnitudes nobody has observed.** From the published parameters, the
   share of Türkiye's branching ratio owed to simulated parents above M8.05 is 18.3 %, above
   M9.0 12.0 %, above M9.55 9.3 %; `n` is 1.044 unbounded, 0.946 with `m_max` 9.5, 0.853 with
   8.0. Its "supercritical" branching ratio is a statement about earthquakes larger than any
   recorded. For Nepal the shares are 2.1 %, 0.8 %, 0.4 %; for California 0.1 % and below. On the
   real 2022-01-01 window Türkiye's expected total is 0.5190 unbounded and 0.4734 with the
   region's own `magnitude_max` 8.95 (−8.8 %); Nepal's is 0.5450 and 0.5427 (−0.4 %).
2. **The mean is not typical.** In the same synthetic problem 79 % of 4,000 single
   continuations fall below the mean of 25.16; their median is 18, their 5 % to 95 % range 8 to
   44, and the largest is 2,752. With `m_max` 6.4 the tail goes but the clustering stays: 2,000
   continuations with mean 17.9 have variance 48.7, where a Poisson count would have 17.9. A
   Poisson N-test centred on the mean therefore rejects too often with or without `m_max`. The
   exception is the first generation, which is exactly Poisson given the history.
3. **The scores inherit the tail.** Under the model the window count has no variance when
   α ≥ β/2 and there is no `m_max`, and the score is linear in the count, so score differences
   have none either (derived). The normal approximation behind a paired t-test on information
   gain then has no footing, and block-bootstrap intervals (ADR-0065) should be read beside the
   single largest window's contribution. *(Corrected 2026-12-31, at the foot: this holds for the
   whole plane. A count inside a region can have a variance where the whole plane's has none.)*

*And for the as-of replay fits the mean is not a forecast at all.* Their parameters give
`n` = 4.12 and 3.92, `n_H`(30 d) = 2.68 and 2.55, growth of 2.02 and 1.70 per day, and a mean of
6.1e26 and 4.3e22 events within 30 days of one event. 71.6 and 12,495.9 are not two noisy
estimates of a moderate number; both are finite-sample artefacts of an astronomically large
expectation, and the 32 nats per event between them compares two artefacts. With `m_max` 8.0
the same fits give 3.39 and 3.32. That replay needs an `m_max` or a refusal, not more seeds.

**What is reported beside the mean**, as a rule of this repository from here on:

- `n`, `n_H`, `M(L; n)` and β/α, and which moments exist;
- the `m_max` used and why, and the mean recomputed at the largest magnitude in the training
  catalogue and at one or two declared caps, so that the share owed to unobserved magnitudes is
  a number;
- the split into first generation, later generations and background descendants;
- the median, the 5 % and 95 % quantiles and `P(N = 0)` of the regional count, by simulation:
  quantiles converge at the ordinary rate whatever the moments, so simulation stays the right
  tool for them and the wrong one for the mean;
- for a comparison, the per-window score differences themselves with a block bootstrap or a
  sign test, not only their mean. *(Block-bootstrap intervals are suspended; see the foot.)*

The mean is not replaced by the median in a Poisson score: the median does not optimise it.

## Evidence

Unit suite, 67 tests, offline, about two minutes in one process (`tests/unit/forecasting/test_etas_expected.py`):

- **The package's definitions**: productivity against `expected_aftershocks`, the delay law
  against `upper_gamma_ext`, both distance scales against `haversine`, the branching ratio
  against `branching_ratio` (unbounded) and against quadrature of the simulator's truncated law
  (bounded).
- **Time only**: the closed form `M(t) = 1 + n(exp((n−1)t/τ) − 1)/(n−1)` for an exponential
  kernel (`ω = −1`) at n = 0.5, 0.97, 2.5, 4.0; the closed-form Laplace transform
  `1/(s(1 − n·ĝ(s)))` with the Omori kernel at n = 0.9 and 1.6; the second generation against
  direct quadrature; second-order convergence; a supercritical mean resolved over twelve
  e-folds.
- **First generation**: brute-force 2-D quadrature of the power law over five cells; the
  Student-t marginal of a full north–south strip.
- **The simulator, where it is a fair judge** (all simulated catalogues synthetic), judged
  against the standard error of independent simulator calls:
  - α = 0.8 < β/2, n = 0.9, six sources, 7 days, 24,000 continuations: plane and lattice totals
    within 4 standard errors, mean squared per-cell t below 1.8 over 144 cells; without the
    later generations the same statistic exceeds 20;
  - n = 3 with `m_max` (supercritical, `n_H` > 1, mean progeny 8.6 in one day), 3,600
    continuations: totals within 4 standard errors; without later generations the total is
    more than 10 standard errors off. A longer scratch run of 38,400 continuations gave the
    lattice total 104.59 ± 0.43 against 104.26 calculated (z = +0.78);
  - the committed California fixture fit (α < β/2) with its **real** history of 214 sources on
    4,400 cells, through the adapter's own issuance state: total within 4 standard errors;
  - background descendants on a triangle whose edges all cut cells, 4,800 continuations;
    spreading the same parents over the bounding box fails.
  - a scratch comparison against derivation A's own 1,731,500 saved continuations of the first
    problem: lattice total 7.19516 ± 0.00351 simulated, 7.19276 calculated (z = +0.68);
    χ² = 136.9 on 144 cells; without later generations χ² = 607,315.
- **Space, by a second route** (synthetic source, the three published kernels, an 8 × 8 cell
  lattice): the characteristic function of all later generations at real frequencies, with its own
  magnitude quadrature, inverted by a Hankel transform. No random draws. The time solver, source
  weights and law constants are shared with the module, so this does not test them; the reference
  uses twice the module's finest time mesh. Largest cell difference 1.3e-5, nearly all of it the
  module's time mesh: on the same mesh the two agree to 5e-10 (2.6e-8 at β − α = 0.02). The test
  allows 1e-4.
- **α just below β.** The same comparison at β − α = 0.02, with each kernel's published branching
  ratio kept: largest cell difference 5e-6. The magnitude integral then reaches kernel widths
  that overflow a float: the first version gave NaN at 7 of 160 sampled contour points (Nepal)
  and 9 of 150 (California), and was finite but about a hundred times slower for Türkiye. The
  transform is now formed from its logarithm and is zero beyond its reach; where the first
  version was finite the two agree to 1.1e-14; any result that is still not finite raises
  `NonFiniteResultError`, whatever `rtol` is. Refused before anything is calculated: a parameter,
  `m_ref`, `delta_m`, `m_max`, declared ceiling or source position, magnitude or weight that is not
  finite; a `log10_*` parameter whose value overflows or underflows to zero; and a horizon or
  background area that is not positive. A missing source time is caught by the check on the result.
- **Convergence under refinement**, **ETAS-I weights** (weights of 1 are plain ETAS bit for bit;
  a weight acts linearly on its own source's whole cascade; a duplicated source is a weight of
  two), **refusals**, **no boundary** (a cell's value does not depend on which other cells
  exist).

Real fits and histories, read from the published baselines (scratch, not in the suite because
the fits are DVC-tracked): the 13 windows of 2022 for Türkiye (405–416 sources, 1,409 cells,
8-vertex polygon) and Nepal (772–793 sources, 2,079 cells). Derivation B's prototype and the
module agree on the observed sources' cascades in every window to 1.8e-5 of a cell (Türkiye) and
1.4e-5 (Nepal). On the descendants of background events the prototype, which still spreads parents
over 0.1° boxes, differs by up to 2.8 % in a cell and 0.2 % in the lattice total: the error the
strips removed.

## Cost

Measured, one BLAS thread at low priority on a loaded laptop, 30-day horizon:

| case | sources | cells | seconds |
|---|---|---|---|
| Türkiye, real, per further window of a schedule | 405–416 | 1,409 | 0.2–0.3 (first window 7.8) |
| Nepal, real, per further window | 772–793 | 2,079 | 0.4–0.6 (first window 5.2) |
| **synthetic** sources at California's size, California's table parameters | 55,000 | 14,384 | 44.8 and 70.4 (two runs: the first before the strips, the second on a busier machine); peak memory 602 MiB |

The tables that depend only on the fit and the horizon (the time solve on the contour, the
background descendants) are computed once and cached; the first window of a schedule pays for
them.

**Extrapolation, labelled as one.** California's schedule is 55 windows and its simulated
issuance was estimated at 35 to 60 core-hours for the remaining 49. At the measured
45 to 70 s per window the triggered component of all 55 would take about 41 to 65 minutes on one
core. This is an extrapolation from invented sources: it measures cost and says nothing
about California's forecast. It leaves out what the adapter still needs for the background
weights (the package's `prepare` and one expectation step over the 55,000-event history), which
was not measured. For the real windows above that step already took longer than the calculation
(1 to 5 s for 405 to 793 sources), so for California it may be the larger
cost. No real California issue was run because California's fit and catalogue are not in this tree.

## Consequences

- California's schedule becomes practical, pending the unmeasured expectation step.
- The published Türkiye totals sit below the calculated mean in 10 of 13 windows checked. Scores
  against that baseline may move when it is recomputed; **by how much, and in whose favour, is
  untested.** Nothing is recomputed by this ADR.
- A prediction worth testing, and untested: California is the one published fit with a finite
  productivity variance, so its simulated grids should agree with the calculation within Monte
  Carlo error cell by cell; Türkiye's and Nepal's should not be expected to.
- The as-of replay's comparison should be rerun with an `m_max` declared in advance or reported
  as refused.

## Not done

- **The frozen east-west scale was measured but not removed.** It can be: convolve later
  generations by FFT in longitude and a dense matrix in latitude, since the kernel depends on the parent's latitude only. California
  spans 11° of latitude and should be checked this way before its numbers are published.
- **The count distribution is not calculated.** Derivation B prototyped the probability
  generating function of the whole-plane count (a fixed-point solve on the same time mesh,
  inverted by FFT), which gives quantiles with no random draws and needs no moments. It is not
  in the module and was not checked here.
- **`ω ≥ 1` and `τ = ∞`** use other package code paths and are refused.
- **A 365-day horizon, latitudes above 45°, and a real issue with `m_max` set** were not run end
  to end against anything independent (the real Türkiye and Nepal windows were run with
  `m_max` 8.95, with nothing to compare them to).
- **ETAS-I with real weights** was not run: the weights are tested on synthetic sources only.
- **The tapered magnitude law of ADR-0080 is not supported.** Magnitudes here are exponential, or
  exponential cut at `m_max`. A taper changes `n`, `Z(p)` and the magnitude bins together, so a
  forecast that declares one must not use this calculation until all three are derived for it.
  *Note, 2026-12-31:* they are, and the taper is an option ([ADR-0100](0100-tapered-magnitudes-in-the-programs.md), proposed); no default uses it.
- The smoothed background law for the parents of background descendants (a model change).

## Amendment, 2026-12-26 (ADR-0085)

- **`MizrahiETAS.forecast` now takes `calculated=CalculatedCounts(max_horizon_branching_ratio=…)`.** It is
  off by default, the ceiling has no default, and a non-finite count raises. With it off, a forecast is
  bit for bit what it was.
- **Fits with 0 ≤ ω < 1 are now covered.** This ADR refused them. Four of the audit's ten refits
  for Türkiye and Nepal have ω > 0.
- The simulation-noise audit is the first caller ([ADR-0085](0085-simulation-noise-audit.md)). Issuing
  still simulates.

## Amendment, 2026-12-31 (after a review of the proposed ADRs)

The status is unchanged. No forecast rate changed: 42 forecasts of the committed California fixture (ETAS and ETAS-I,
simulated and calculated, both background laws, two issue times, 1, 30 and 365 days, with and without a maximum) are equal in every field but
`created_at` before and after, the rates compared bit for bit on one machine.

**1. Decisions 5 and 6 were not carried out by `rupture forecast issue`.** It kept `n`, `n_H`, `M` and β/α in a sentence of the notes,
dropped the rest and printed one total. Now:

- *Stored with every grid that command calculates* (`ForecastCalculation`; `ZarrGridStore.load_calculation(id)`): all of decision 5, the east-west
  approximation that no check sees, the largest past magnitude and the share of offspring owed to new events above it, and per cell the
  background, the three triggered parts and the numerical error. It lies in the grid's own zarr store, so the `forecast-grid.v0` contract did not
  change, a grid stored earlier still loads (its record is `None`), and saving a grid again replaces both.
- *Printed*: the split, the branching figures, the largest magnitude allowed, which moments exist, the change under a finer calculation and what
  that leaves out.
- `branching_share_above` was wrong under a maximum magnitude (a factor `exp(−(β − α)x)` was missing: 98 % instead of 3.6 % above M 5.3 for
  the committed California fit cut at 8.0). Only a unit test had called it, so no published number changes. A review of this change found it.

**Not built**, so decision 6 and "What is reported beside the mean" are met only in part. The command says so with every forecast:

- the median, the 5 % and 95 % quantiles and `P(N = 0)`. No distribution of the count is calculated, and `forecast issue` does not simulate one;
- the mean recomputed at the largest past magnitude and at declared caps. Nobody has declared the caps. The share of offspring above
  the largest past magnitude is printed instead; it is a share of `n`, not of the mean.

Only `rupture forecast issue` stores and prints this. The comparison runners keep what their registrations declare.

**2. "The window count has no variance when α ≥ β/2 and there is no `m_max`" is wrong for a count inside a region.** It holds for the whole
plane. The kernel's area grows like `exp(γx)`, so no point receives more than a density proportional to `exp((α − γ)x)`:

- Let `m(x)` be the expected number of events inside a region `A` descended within the window from an event of excess `x`, wherever it
  is. Its direct offspring have density at most `κ0·exp(αx)·ρ/(π·d·exp(γx))` per km². Summed over all places, an event of random
  magnitude has `|A|·M(L; n)` expected descendants in `A`, itself included. So `m(x) ≤ C·exp((α − γ)x)`.
- Offspring are Poisson given the parent. So the largest second moment of a cluster's count in `A`, over all birthplaces, is at most
  `E[(1 + m(X))²]·M(L; n)`. That is finite if `α − γ < β/2`, for all generations together.
- An event inside `A` attains the exponent `α − γ` for large `x`, so at or above `β/2` the variance is infinite.

This takes `α < β` and `γ > 0`; with `γ ≤ 0` the old condition stands. It is a derivation. A unit test checks the condition by quadrature for direct
offspring on the ten published fits; no simulation was made.

| Fit | (α − γ)/β | Variance of the count in the region | Kernel as wide as the region at |
|---|---|---|---|
| Nepal, 2022 to 2026 | 0.25 to 0.32 | finite | M 12.7 to 14.5 |
| Türkiye, 2022 and 2023 | 0.57, 0.55 | infinite | M 19.1, 18.6 |
| Türkiye, 2024 to 2026 | 0.04 | finite | M 10.5 |

**Finite is not small, and the warning stands.** The kernel outgrows the region only at the magnitudes in the last column. One simulated event in
3 × 10⁸ or more is that large for Nepal and one in 10¹² or more for Türkiye 2022 and 2023, which no simulation of practical size draws; for Türkiye
2024 to 2026 it is one in 1.6 million, so a large run meets a few. Well below those magnitudes the count behaves as this ADR says. For direct offspring of an event at the centre of a disc as large
as the region, 59 % or more of the finite second moments comes from parents above M 8.5. The rates `N^−0.21` and `N^−0.44`
are likewise whole-plane rates: they describe simulations of practical size and are not the limit for a region.

**3. Block-bootstrap intervals are not recommended.** [ADR-0082](0082-inference-under-clustering.md) and the calibration that followed suspended
them for claims. Print the per-window differences and the largest window's share.

**4. Out of date above:**

- "It is opt-in and changes no default" (decision 2) and "Issuing still simulates" (previous amendment) hold for `MizrahiETAS.forecast` and the
  schedule. `rupture forecast issue` calculates since ADR-0096.
- Decision 1's "the simulator's law as the adapter calls it" holds for uniform background parents. New forecasts place them by the smoothed
  law, which that simulator never draws. ADR-0087 built and measured it, so the last item of "Not done" is done.
- The unit suite holds 89 tests, not 67.

**5. The mean is not exact in a single cell.** The command's help called it "the exact mean". From the second generation on a cell can be off
by about 0.3 % inside the Türkiye and Nepal regions, because of the frozen east-west scale. Totals over the region are not affected to
that degree.
