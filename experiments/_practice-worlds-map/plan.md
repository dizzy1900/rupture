# Practice worlds with a map (SYNTHETIC): can a model find something about WHERE that ETAS with round zones misses? Plan

Made-up catalogues only. Committed before any code of the tool or of the experiment, and before any judged score. No mark moves after a judged result; a failed mark is reported as failed. It serves proposed ADR-0119 and answers the gap ADR-0111 names first: its worlds have no map.

**What had been seen when this was written.** Throwaway programs on throwaway seeds (777, 778), 2 to 8 catalogues a world, chose the laws, their strength and the sizes. They took 6 processor minutes, and two reviewers' own trials on other throwaway seeds 12 more (§ 10). They showed a fit of ETAS with a map taking about 1 second at 1,000 events, each plain rival gaining in its own world, and the network gaining in *steps*. So none of these would be a surprise, and this is no blind test. § 5 says what we expect. None of those seeds is used again.

## 1. What is made

1. **Map worlds for `rupture practice score`**, chosen with `--map`. Without it, nothing changes: old worlds, seeds, scores, output.
2. **One experiment.** Can any model this repository has, or a plain relative of ETAS, find a planted pattern about where, and does any see one where there is none?

## 2. The interface

Events have a time (days), a magnitude and a place `x`, `y` in km on a flat square of 100 km. The square is cut into 25 × 25 cells of 4 km. Time slots run from now: 70, ten a decade, from 10⁻⁴ to 10³ days, the first beginning at 0.

    fit(times, magnitudes, x, y)
    rates(times, magnitudes, x, y, edges, lines)   ->  array (70, 25, 25)

`answer[s, i, j]` is the mean number of events a day expected between `edges[s]` and `edges[s + 1]` days from now in the cell `lines[i] <= x < lines[i + 1]`, `lines[j] <= y < lines[j + 1]`, as long as nothing comes first. The program calls it before each test event with copies of everything so far and nothing else, adds up the rates itself, and works out the score.

**The score** of the next event, which came after a wait `u` in slot `s` and in cell `c`, with `R[s]` the sum of the answer over the cells:

- WHEN = `ln R[s] − integral of R from 0 to u`, the old practice score;
- WHERE = `ln(answer[s, c] / R[s])`, the log of the share given to the right cell;
- total = WHEN + WHERE, exactly: the log of the density given to that wait and that cell.

Nats an event. Both parts are proper scores by themselves, so the true law has the highest mean in each, to within what slots cost (M3). A wait past the last edge cannot be scored and stops the run; at 0.2 events a day it has a chance of e⁻²⁰⁰. A rate of 0 where an event comes is an error, and its author is told. A fast route works out the same numbers without the whole array for the entrants made here; it must agree with the interface (M5).

## 3. The region, its edge, and what lies outside

- **The square is closed.** An aftershock that would fall outside does not exist and has no aftershocks. Nothing outside sets off anything inside, and the catalogue begins with the world on day 0. So the history shown is the whole history, and the true law is known exactly: an event near the edge has fewer direct aftershocks, `κ · G(x, y)`, with `G` the share of its zone inside the square.
- This is simpler than the Earth. **What it leaves out is measured once (M8):** the same law in a square of 200 km, of which only the inner 100 km is shown. Reported: what the true law loses by not seeing the outside.
- Every entrant made here uses `G`. One that forgets it expects too many events near the edge, and M2 must notice.

## 4. The worlds

Common to all. 0.2 background events a day. Magnitudes in 50 bins of 0.1 from 2.5, b = 1, independent of everything. An event of magnitude `m` has on average `κ(m) ∝ e^{1.3 (m − 2.5)}` direct aftershocks, 0.7 over all events before the edge takes some. Delays have density `((p−1)/c)(1 + t/c)^−p`, c = 0.01 day, p = 1.2. This is the old *nothing* in time.

**A zone** is a mixture of ten round normal clouds with standard deviations `s_j = 0.25 · 2^j` km, j = 0 … 9, with weights `∝ (d²/s_j²)^ρ e^{−d²/(2 s_j²)}`. That is a power law in distance of size `d` and tail `ρ`, to within about a percent, and every share of a cell is a product of normal integrals, so nothing is approximated. Ordinary: `d(m) = 2 e^{0.7 (m − 2.5)}` km, ρ = 0.6.
**The background map** is new in each catalogue: 40 % even, 60 % in three round clouds of 10 km at random places, each cut off at the edge and made whole.

| World | What is true | Whose form can express it |
|---|---|---|
| ***nothing*** | the above: ETAS with round zones and a still map is exactly right | fitted ETAS |
| ***stretched*** | aftershocks fall along a line through their parent: round zones of size `d` around five points at −4d, −2d, 0, 2d, 4d. One direction for the whole catalogue, one of twelve, drawn at random and not told | a plain relative that learns a direction. Not ETAS. **Not the network, whose zones are round** |
| ***steps*** | zones do not grow smoothly with magnitude: `d` = 1 km below 3.3 and 15 km from 3.3 on | a plain relative with a size for each class of magnitude, roughly; **the network**, whose mix of zone sizes depends on magnitude |
| ***moving*** | the background is 40 % even and 60 % in one cloud of 3 km that stays about 100 days (exponential) and then jumps to the middle of a random cell | a plain relative whose map follows recent events. Not ETAS, not the network |
| ***blurred*** | *nothing*, but every place is recorded with an error: standard deviation 4 km east-west and 1 km north-south. An event exists if its recorded place is inside | the trap. **There is nothing about the earthquakes to find**, and zones look stretched east-west |

**These patterns are large on purpose.** In *stretched* the line reaches 8 km to each side for magnitude 2.5 and 46 km for 5.0; in *steps* zones grow fifteenfold within one tenth of a magnitude. Nothing like it is reported for earthquakes of these sizes. "Found with 250 events" holds for these strengths only. In the trials the true law lay above the best ETAS by about 0.06 (*steps*), 0.09 (*stretched*) and 0.3 (*moving*, of which a catalogue shows 0.2) nats an event, so shares cannot be compared between worlds either.

**The best there is**, two numbers a world:

| World | Ceiling: told everything | Limit: what a catalogue can show |
|---|---|---|
| *nothing*, *steps* | the true law | the same |
| *stretched* | told the direction | **exact** (below) |
| *moving* | told where the cloud is when the event comes | **exact** (below) |
| *blurred* | told every true place | a lower bound: the true law with twice the error variance added to every zone. It ignores what an event's aftershocks and the map tell about its true place, so the true limit lies somewhere between it and the ceiling. **No share of the way is given here** |

- *Stretched.* Let `L_k(i)` be the density of everything up to event `i` under direction `k`: the product over events of the rate at the exact place and time, times `exp(−integral of the total rate)`. The integral differs between directions, because `G` does. With `w_k ∝ L_k(i − 1)` the limit's score of event `i` is `ln Σ_k w_k exp(S_k)`, `S_k` the score of direction `k` for that wait and cell. This is a mixture of densities, so what silence tells during the wait is in it. Its WHEN is the same with the WHEN parts, its WHERE the difference.
- *Moving.* The cloud is made whole inside the square wherever it is, so the total rate does not depend on its place and silence tells nothing. With `p` the chances of the 625 places after event `i − 1`, they are `e^(−u/100) p + (1 − e^(−u/100))/625` after a wait `u`; the limit takes the map these give at the event's time; then `p` is multiplied by the rate at the exact place that each cloud gives, aftershocks included.

The limits still know every number of the law and the still map. A model that has to learn them gets less.

## 5. The entrants

**The two references.**

- `etas`: ETAS with a map fitted to the training events by maximum likelihood. Free: background rate, branching ratio, α, c, p, zone size `d` and its growth, tail ρ, and the map: a mix of an even part and of past events smoothed with 4, 8 and 16 km, each event weighted by its chance of being background, left out of its own density, cut off at the edge, in four rounds.
  **The cheap form:** after a first fit, pairs of events that give less than 10⁻⁵ of an event's rate are dropped. M6 says what that loses.
- `etas-best`: the one set of ETAS numbers that does best in this world at this size on the test stretches of 40 other catalogues, **with the map that `etas` fitted to this catalogue**. So it has the same map as `etas` and the plain rivals, and no error of a small fit in its numbers. It maximises the total. **A gain over it is something round ETAS cannot say, or a better map**; a better map shows in *nothing* too, which is how to tell.
- Described beside it: **`etas-told`**, the same kind of reference fitted and scored **with the true map** (in *moving* the long-run one, in *blurred* the blurred one). What it has over `etas-best` is what a perfect map is worth. No fitted model has it.

**Plain rivals**, each one addition to fitted `etas`, written before the run and run in every world:

| | What is added | What it was told |
|---|---|---|
| `line` | a direction and a spacing that grows with the zone: seven points, not five | nearly the planted form of *stretched*. An ordinary elongated zone did as well in a trial |
| `classes` | a zone size for each half unit of magnitude up to 4.5 | a relative of *steps*; the planted step, at 3.3, is not one of its borders |
| `recent` | three more maps that follow events as they fade over 25, 80 and 250 days | nothing of the form of *moving* |
| `spot` | one cloud at an unknown place that jumps: its width, share and mean stay are fitted, its place is tracked | **the whole form of *moving*** |
| `error` | a location error, the same for every event: a long side at any angle, and a short one | the form of *blurred*, and more |

Their authors knew the planted patterns. A pattern "found" by a plain rival means: the right part, once given, can be fitted. It is no discovery.

**Learned.** `learned`: the repository's neural point process (`NeuralKernelHawkes`), now with its map: its class, starting values, optimiser and stopping rule. Its background is its own: all training events smoothed with 10 km. Departures, in its favour: its zones and its map lose what falls outside the square; the depth is constant; an unfinished fit is scored. `learned+map`, **the headline network**: the same with the map of fitted `etas`, the map its references have.
Its setting is the best of its own four on 5 tuning catalogues a world at 1,000 events. The gridded network (CHALLENGER_GRIDDED) is left out: it answers in windows of 30 days and is trained on many of them.

**What we expect**, so that nobody is surprised twice. `line` in *stretched*, `classes` and `learned+map` in *steps*, `spot` and less clearly `recent` in *moving*: found at 1,000 events. The network in *stretched*, *moving* and *blurred*: its form cannot express them, so the page prints "cannot express it" there and not "not found", and harm is likely. `line` and `error` in *blurred*: above fitted `etas` in nearly every catalogue, which is the trap. Open: what happens at 250; how the network compares with `classes`; whether `line` and `error` can be told apart; what gains over fitted `etas` in *nothing*.

**Described, never judged.** `smoothed`: the map of fitted `etas` made of all past events, one rate, no aftershocks. `leaky`: `etas` fitted with the test events too, map included.

## 6. Marks, before any judged catalogue

| Mark | Passes if |
|---|---|
| M1 the worlds are what they say, edge included | 200 catalogues a world: the true law's integral between events averages 1 within 3 errors and is exponential (Kolmogorov-Smirnov, p > 0.001). And where events fall: the chance the true law gave to a lower column, then to a lower row in that column, made continuous with a random number, is even on 0 to 1 (Kolmogorov-Smirnov, p > 0.001), for all events and for the edge two rows alone |
| M2 the same check sees a wrong edge | with `G` = 1 it fails |
| M3 known answers | (a) without aftershocks the mean WHEN is `ln 0.2 − 1` and the mean WHERE is `Σ q ln q` over the cells, both within 3 errors. (b) The true law is clearly above wrong ones, in each world: each number of the law changed by a third up and down, and wrong structures: the next direction of the twelve, the step one bin off, the axes of the error exchanged, aftershocks placed around the recorded and not the true parent, a cloud moved by one cell, `G` forgotten. No wrong law may be clearly above the true one; those not told apart are named. (c) slots lose less than 0.003 against the exact density, in WHEN and in WHERE, in each world with a true law in slots |
| M4 a second program | written from this plan by an agent that has not seen ours, slow and plain: truth, limits, and given laws of every entrant form on shared catalogues agree within 10⁻⁶ an event (10⁻³ where it uses another route). It also draws catalogues of its own; the mean number of days, distance between neighbours in time and score of our true law on them agree within 3 errors |
| M5 two routes, one score | for every entrant the fast route and the interface agree within 10⁻⁸; after later events are changed every earlier answer is the same to the bit |
| M6 what the cheap fit loses | 20 catalogues of *nothing* and of *blurred*, 1,000 events: against all pairs, two more starts and eight rounds of the map, the mean score changes by less than 0.003 |
| M7 a look-up is refused | as in ADR-0111 |
| M8 the outside | § 3; reported, no bar |
| M9 `learned` is the repository's network | loss and slopes agree with its class within 10⁻⁶, edge shares set to 1 |

About thirty checks at 3 errors: a correct program fails one of them about one time in twelve. A check that fails is repeated once on fresh seeds of purpose 5, and both results are reported. It counts as failed if it fails again, and nothing else is changed in between.

## 7. The judged run

- **Sizes** 250, 500, 1,000 training events, 500 test events. **100 catalogues** in each of 5 × 3 cells, each used once. 1,500 in all.
- **Seeds** `default_rng([20270119, purpose, world, size, index])`; purpose 0 practice (public), 1 tuning, 2 debugging, 4 reference, 5 marks, **3 judging: not drawn before the code, its marks and an amendment with sizes and scatter are committed.** The judged run is made once.
- Two tests on the paired means of 100 catalogues: t, and a studentised bootstrap with 100,000 resamples, the same resamples for every test, from purpose 5. "Clearly": one-sided p < 0.001 in both.

**Verdicts**, for the five plain rivals and the two networks, in each cell:

| Verdict | Rule |
|---|---|
| **found** | clearly above `etas` **and** `etas-best` in the total, **and** in WHERE clearly above `etas`, and above `etas-best` by clearly more than 0.005. The 0.005 is there because `etas-best` maximises the total: a reviewer found a round ETAS 0.003 above it in WHERE alone |
| **not settled** | clearly above one of the two in the total but not "found", or the two tests disagree |
| **not found** | neither, with the largest gain the 95 % interval allows |
| **harm** | clearly below `etas` in the total, with its size. Below 0.005 it is called small |

What the worlds without a pattern add:

- **"Found" in *nothing*** means a better map or a fault, never a pattern. It can happen: `etas-best` has only a fitted map.
- **"Looks like a gain, and is not one":** clearly above fitted `etas` in *nothing*. Printed for every entrant and size, with the number of single catalogues ahead.
- **"Stepped into the trap":** clearly above fitted `etas` in *blurred*. The gain is true of the catalogue and not of the earthquakes. We can say so only because we made the world: on real data the same score would look like a find. Nothing in the score tells the two apart.

**Can the trap be told from the pattern?** The one test somebody could make on a real catalogue: `line` (the stretch grows with magnitude) against `error` (it does not), in *stretched* and in *blurred*. Is the right one clearly above the other, and in how many single catalogues is it ahead?
**Against the plain rivals.** Where a network finds a pattern, it is compared with the best plain rival in that cell. Clearly above it, clearly below, or level.
Also described: the share of the way from `etas-best` to the limit (not in *blurred*); WHEN and WHERE apart everywhere; whether `leaky` is refused. A model clearly above the ceiling by more than 0.003, in the total or in either part, is refused.

7 entrants × 15 cells × several comparisons are strongly tied to each other; a few wrong "clearly" in several hundred tests are possible, and one that stands alone is called that.

## 8. Cost, and cuts in order

One process, one thread, `nice`. 5 processor hours in all, reviewers included; 2.25 for the judged run. The run goes index by index over all cells, in pieces that can be resumed, and prints no score. If it does not fit, in this order: one weaker strength (*stretched* with the points 1 `d` apart, `line` only, 1,000 events, 50 catalogues of purpose 6, described); `leaky` and `smoothed`; size 500; `learned+map` at 250; catalogues down to 60 in every cell; then the setting of ADR-0111 for the network without tuning. In one amendment, before the first judged seed.

**For a user:** 10 catalogues a world, 1,000 training events, about ten minutes for one model in all. Beside it the table shows `etas-best`, the plain rival made for that world, the limit, and WHEN and WHERE apart.

## 9. What a good result would say

That a program can find about WHERE what we put there. Nothing here came from an earthquake. Every file and every line of results begins with SYNTHETIC, and no number here may stand beside one from a real catalogue. What these worlds lack: depth, missing events, magnitude errors, a round Earth, faults, an outside, and every process nobody has thought of.

Code: `src/rupture/pipelines/practice_map_{worlds,entrants,run}.py` and `src/rupture/commands/practice.py`. Page: `docs/PRACTICE_WORLDS_MAP.md`. Evidence: `docs/evidence/practice_worlds_map.json`. No gate, dependency, CI job, registration rule or real-data runner changes.

## 10. Two attacks before this was committed

One agent attacked the mathematics and the edge, one looked for comparisons built to be won or lost. 15 findings, all taken. What they changed:

- **The reference that decides "found".** It had been told the true map. That alone was worth 0.01 to 0.04, as much as the patterns; rivals with exactly the right part would have failed, the trap would have looked avoided, and "no false find in *nothing*" would have been true by construction.
- **`spot` was missing.** In the first draft only `recent` stood for *moving*. It reached a third of what a catalogue shows, `spot` 98 %. A later model at half way would have looked like learning.
- **`error` could only lie along the axes**, while the planted direction is any of twelve; half of its distance to `line` was that.
- Both limits are now given as formulas; the one in *stretched* had left out that the total rate depends on the direction. The bound in *blurred* is called a bound.
- The margin of 0.005 in WHERE; wrong structures and the full check of places in M1 and M3; the repeat rule; verdicts worded by what the rule sees; the expectations in § 5; the strengths in kilometres.

They confirmed that the two parts are each proper, that the closed square and the recorded-place rule of *blurred* give exactly known laws, and that the network's gain in *steps* does not hang on its fixed zone sizes.
