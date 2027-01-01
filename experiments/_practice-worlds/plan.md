# Practice worlds (SYNTHETIC): could this repository's learned model find a planted pattern, and with how much data? Plan

Made-up catalogues only. Committed before any code of the tool or of the experiment. No mark moves after a judged result; a failed mark is reported as failed.
It serves proposed ADR-0111. It is not in the roadmap. [PROGRAMME_REVIEW](../../docs/PROGRAMME_REVIEW.md) § 5 item 8 warns against foundations without a named experiment; this is the experiment.

## 1. Two things are made

1. **A practice ground.** A newcomer with a clone and no catalogue runs one command and sees their own model beside fitted ETAS and beside the best possible score.
2. **One experiment on it.** *If something beyond ETAS were there to be learned, in time only, could this repository's learned model find it from a catalogue, and how much data would it need?*

**What had been seen when this was written.** Throwaway programs on throwaway seeds (777, 997 to 999) chose the laws and sizes, and two reviewers ran their own. Two to 40 catalogues a cell. They suggest that the learned model gains about 0.01 at 250 events and 0.02 at 1,000 over fitted ETAS in *clock*;
about +0.006 at 250 events in *nothing*, where there is nothing to find; and about 0 in *hidden*. So none of these would be a surprise. Nothing is judged on them and none of their seeds or code is used again.

## 2. The worlds

One region, no map: an event is a time (days) and a magnitude. Each world begins empty on day 0 and the catalogue starts there, so no history is hidden. Background 0.2 events a day. Magnitudes in 50 bins of 0.1 from 2.5, Gutenberg-Richter with b = 1,
drawn independently of everything. An event of bin `k` has on average `κ_k` direct aftershocks, `κ_k` proportional to `exp(1.3 · 0.1 k)`, 0.7 over all events. Their delays have density `((p-1)/c)(1 + u/c)^(-p)`, `p` = 1.2, whose median is 31 `c`.

| World | What is true | What could be gained over ETAS |
|---|---|---|
| **nothing** | ETAS exactly, `c` = 0.01 day | Nothing. Only the errors of the fit |
| **clock** | `c` depends on the magnitude: `0.001 · 10^(1.5 (m − 2.5))` days, at most 1. The median aftershock comes after 45 minutes for the smallest events and after a month for m 4.5 and above | A pattern that is in the catalogue. About 0.03 in the scratch trial |
| **hidden** | Each event has a productivity factor nobody is told: 2.8 (one in four) or 0.4. Mean 1, scatter 1.04. `c` = 0.01 | Told the factors, about 0.1. From the catalogue alone, less: an event's factor shows only in its first aftershocks |
| **missing** | *nothing*, but events below `M − 3.5 − 0.75 log10(days since)` after a recorded event of magnitude `M` are not in the catalogue. The rule was chosen so that it shows | A repair of the catalogue, not a pattern of the earthquakes |

**Two of these are controls for the learned model, and its architecture decides them more than the data do.** It is a network that reads an event's magnitude and returns a mixture of decays.

- ***clock* is its POSITIVE control**: the planted pattern lies inside what it can express. The open question there is how much data it needs, not whether it can.
- ***hidden* is its NEGATIVE control**: nothing in it can react to how many aftershocks an event has had so far. Not recovering that pattern is expected, and says nothing about learned models that read recent counts. None was tried. *hidden* is the open challenge for a newcomer's own model, and `adaptive` is tested there.

*clock* is invented. It is often suspected that missing early aftershocks make the decay after large events look slow. Hence *missing*: would a learned model report that as a pattern?
**The hidden world of ADR-0105** (factors 1.6 and 0.4, with a map) needs knowledge nobody has. What part of its 0.09 nats a catalogue can give is checked apart (§ 5, C4), because this tool has no map.

## 3. The score, and why it cannot look ahead

Training is the first `n` events. The test is the next 500, one at a time. Before each, the model is given copies of the times and magnitudes so far and nothing else. It answers with one number for each of 160 fixed time slots from now (20 a decade, 10⁻⁵ to 10³ days, the first beginning at 0):
the mean rate it expects there if nothing happens first. **The program, not the model, integrates.** With `u` the wait that came, the score is `ln rate(u) − integral of the rate from 0 to u`: the log of the density given to that wait.
A model cannot gain by a wrong integral, and is not handed the future. Its parameters are fitted once, before the test.

- The score of a catalogue is the mean over its 500 events, in nats an event. Counting events, not days, leaves no catalogue to throw away. These are means of catalogue means, and not the "budget" of ADR-0105.
- Every entrant gives the mean rate in a slot, the truth too. What that loses against a smooth curve is at most 0.001, nearly the same for all (mark M2).
- Magnitudes are not scored. They are independent of the past in every world but *missing*, where the recorded ones are not; what could be had from that is not offered.

**Baseline, `etas`.** ETAS with five parameters (`μ`, `n`, `α`, `c`, `p`) fitted by maximum likelihood to the same training events; `α` from 0 to 2.25, `c` from 10⁻⁴ to 30 days, `p` from 1.01 to 4, `n` free. Two starts, neither at the truth in any parameter: (half the mean rate, 0.5, 1, 0.03, 1.1) and (0.9 of it, 0.3, 2, 0.003, 1.5).
The better is kept, and how often they differ by more than 0.01 nats in total is reported. In *missing* it takes the catalogue as complete, as a newcomer would.
**Reference, `etas-best`.** ETAS at one set of parameters a world, fitted once to a catalogue of 200,000 events: about the best that any ETAS can do there. It carries no error of a small fit, so **a mean gain over it is something ETAS cannot express**. In *nothing* it is the true law, to within that one fit.
**Ceilings.** The true law, in *nothing* and *clock*. In *hidden*, the true law told every factor, out of reach; beside it a Bayes filter that knows the law and not the factors, which shows that *at least* so much can be had from the catalogue.
In *missing*, the true rate given every event, missed ones included, times the chance that an event is large enough to be recorded: out of reach. The best from the catalogue alone is not known there.

## 4. The entrants

| Entrant | What it is |
|---|---|
| `etas` | The baseline |
| `adaptive` | Comparator C2 of [FORECASTER_DESIGN](../../docs/FORECASTER_DESIGN.md) § 4.3 without a map: fitted ETAS, its triggered rate times `(1 + ψN)/(1 + ψL)`. `N` counts events credited to triggering, `L` those expected, both fading with half-life `H` and updated at each event. `ψ` in {0, 0.01, 0.03, 0.1, 0.3, 1}, `H` in {1, 10, 100, 1000} days, by likelihood on the training events. No limit on the multiplier |
| `learned` | **The time part of the repository's network** (`NeuralKernelHawkes`): its class, its starting values, its optimiser settings and its stopping rule. Departures: no map, depth held constant, no auxiliary period, a fit that did not converge is scored all the same. The sums are done by a faster route that must agree with the class (M3) |
| `constant` | One rate. For scale, never judged |
| `leaky` | `learned` with the fault this repository knows to be dangerous: **fitted on the test events too**, through a private door that the command does not offer. Shown beside the honest one in every world |

**Settings of `learned`:** the four of its own `DEFAULT_GRID`. One is chosen for all worlds and sizes by the mean score on 10 tuning catalogues a world at `n` = 1,000. Tuning seeds are used for nothing else.
An entrant that fails (an error, or a rate that is not positive where an event comes) is scored twice: as `etas`, and with the lowest gain seen in its cell. A verdict must hold both ways.

## 5. Marks on the tool, before any judged catalogue

| Mark | Passes if |
|---|---|
| M1 the worlds are what they say | 200 catalogues a world: the true law's integral between events averages 1 within 3 errors, and is exponential by a Kolmogorov-Smirnov test at p > 0.001. The simulator's own count of direct aftershocks an event is 0.7 and the share of the smallest magnitude bin is as declared, within 3 errors |
| M2 slots cost little | the true law in slots is within 0.001 of the exact density, in *nothing* and *clock* |
| M3 `learned` is the repository's network | at its starting values and at two random ones, its loss and gradient equal those of the temporal and mark terms of `NeuralKernelHawkes.log_likelihood_terms`, within 10⁻⁶ of their size |
| M4 a look-up is caught | a test-only entrant that redraws a public catalogue and looks up the next event is refused on public seeds, and on fresh seeds scores as `etas` |
| M5 no look-ahead | after the later events are changed, every earlier answer of every honest entrant is the same to the bit |

**The ceilings, by two routes.** Route 1 is this program. Route 2 is written by an agent that is given §§ 2, 3 and 5 and not our code.

| | Route 1 | Route 2 | Agree if |
|---|---|---|---|
| C1 *nothing*: the true law's gain over a constant rate | simulated catalogues, totals over totals in days 1,000 to 3,000, against the mean rate of that window | the integral equation of `rupture.scoring.predictability_budget` | the difference is within 3 errors, and the error is below 3 % of the gain |
| C2 *clock*: the true law's gain over `etas-best` | the same window | the integral equation for two rates at once, `E[λ ln λ − λ ln λ_E − λ + λ_E]`: no simulation | the same, with 5 % |
| C3 *hidden*: what the filter gets from the catalogue | the filter, each factor's odds held apart from the others' | a sampler over all factors together, itself checked against all 2¹² patterns on catalogues of 12 events | reported with the difference; "at least" is all that is claimed |
| C4 ADR-0105's world with a map | | the same kind of filter on that world: how much of its 0.09 can be had | reported, not judged |

A ceiling that fails is not quoted as a ceiling.

## 6. The judged run

- **Sizes** `n`: 125, 250, 500, 1,000, 2,000, 4,000, 8,000. **200 independent catalogues** in each of 4 × 7 cells, each used once, at one size. 5,600 in all.
- **Seeds.** `default_rng([20270601, purpose, world, n, index])`, purpose 0 practice (public, used by the command), 1 tuning and pre-training, 2 debugging, 4 the 200,000 events, 5 marks and ceilings, **3 judging: not drawn before the code, its marks and the amendment of sizes are committed.**
- Catalogues are independent, so an ordinary paired t test on 200 differences is valid up to heavy tails. A studentised bootstrap with 20,000 resamples is the second test. "Clearly" means one-sided p below 0.001 by both; if they disagree, "unclear".

**Verdicts**, for `learned` and `adaptive`, at each size. 2 × 7 × 4 = 56, so at most 0.06 wrong "clearly" would be expected if nothing were ever there.

| Verdict | Rule |
|---|---|
| **Planted pattern recovered** at `n`, in *clock* or *hidden* | the mean score is clearly above `etas-best` **and** clearly above fitted `etas` |
| **Planted pattern not recovered** at `n` | otherwise, with the largest gain the interval still allows |
| **False gain over the fitted baseline** at `n`, in *nothing* | clearly above fitted `etas`. That is the baseline's fitting error, and it is how a model with nothing to say can look good |
| **False pattern** at `n`, in *nothing* | clearly above `etas-best` |
| **False pattern from missing rows** at `n`, in *missing* | the same rule as "recovered" |
| **Training events needed, when 100,000 test events are there to judge by** | a bracket: between the largest size not recovered and the smallest from which it always is; "not determined" if there is a gap |

**Always printed in the same row:** how many test events *one* catalogue would need for 80 % power at the 5 % level against fitted `etas`. Each test is scored in two halves as well; the ratio of the variances says how far errors shrink with length, and the figure is scaled by it and printed as "at least". Somebody with one catalogue needs both numbers.
Also described, never judged: the share of the possible gain that was reached; the share of single catalogues where the model scored above `etas`; the gain of `leaky`, and in which worlds the refusal rule of § 8 sees it.

**Power.** With 200 catalogues a paired difference with scatter `s` between catalogues is clearly seen in 80 % of runs if it is 0.28 `s` or more. Scratch trials gave `s` of 0.01 to 0.02 and once 0.04, with long lower tails: **0.003 to 0.006, and up to 0.011.** The amendment of sizes gives `s` and this figure for each cell, from 50 debugging catalogues.
Smaller gains would be missed, and so would any pattern of a kind not planted here.

**Stopping.** One process, one thread. Ceiling 4 processor hours, tuning and training included. Timed first on debugging seeds; if the list does not fit, sizes 8,000 and then 125 go first, then catalogues a cell, never below 100, in one amendment committed before the first judged seed is drawn. The run goes index by index over all worlds and sizes, so that a run cut short is smaller and not lopsided. Nothing is added after a result.

## 7. What a good result would say

**It would say that a program can find what we put there.** Nothing in these worlds came from an earthquake. Whether real earthquakes hold any such pattern is not touched, by a success or by a failure, and no number made here may stand beside one from a real catalogue.

- Every file and every line of results the tool makes begins with `SYNTHETIC`, and every file carries the sentence: *Made-up catalogues. This says how a method behaves. It says nothing about real earthquakes or whether they can be predicted.*
- The tool never prints "information gain", "skill" or "beats ETAS". It prints "practice score".
- Every headline says "the planted pattern" and "in time only". A number of training events is never given without the number of test events beside it.
- What these worlds lack: a map, depth, drifting completeness, magnitude errors, changing background, and every process nobody has thought of.

## 8. The command

`uv run rupture practice score` scores an example in all four worlds beside `etas`, `etas-best` and the ceiling, at 1,000 events and 10 catalogues a world. `uv run rupture practice example > my_model.py` writes that example, about 25 lines, to start from; `uv run rupture practice score my_model.py:MyModel` scores yours.

- **The contract:** `fit(times, magnitudes)` once a catalogue, then `rates(times, magnitudes, edges)` before each test event, in days and events a day. A model may keep state. A public function turns waits into the time spent in each slot, so that a training loop, in torch too, can use the same score; another gives more catalogues to train on, from seeds never scored.
- A clock stops cleanly after 8 minutes and prints what was finished. A failure of the model is printed on its line, and no mean is given then.
- `--fresh` takes seeds from the operating system at that moment: no model can have seen them and no choice can have been fitted to them. Repeated tries on the public seeds do fit those seeds.
- **Refused as a leak:** a mean above the ceiling, on the same catalogues, by more than 0.003 with one-sided p below 0.001. In *hidden* and *missing* the ceiling is far out of reach, so the rule is nearly blind there, and a mild leak passes everywhere. The line says how large a leak would have been seen.
- **No argument for data.** The public functions take the name of a world and an index, never rows. A user's own file is a program and can open what it likes; a practice score of that would mean nothing. It stops accidents, not fraud.

No gate, dependency, CI job, registration rule or real-data runner changes.
Code: `src/rupture/pipelines/practice_worlds.py` (worlds, score, entrants), `practice_run.py` (the experiment), `src/rupture/commands/practice.py`. Evidence: `docs/evidence/practice_worlds.json`.

## 9. Two attacks before this was committed

One agent attacked the statistics and one the design, each with small runs of its own. All 20 findings were taken except these. A twin of `learned` that cannot read magnitudes was proposed as its reference: `etas-best` answers the same doubt for both entrants with one rule. Dropping the tuning was proposed: it is kept, because the setting must come from somewhere, and its 40 catalogues are named above.
What they changed: the reference `etas-best` in place of a comparison across worlds; the words "positive" and "negative control"; `leaky`, which had been a look-up that any rule would catch; the two-way treatment of failures; a fixed window for C1 and C2; the filter claimed only as "at least"; the number of test events beside every number of training events; the shorter clock; the bootstrap; and a sentence that set these numbers beside published ones from California.
