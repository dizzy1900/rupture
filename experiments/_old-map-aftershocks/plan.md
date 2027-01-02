# Do aftershocks follow the old map? A fair test, and a forecast that leans on it (SYNTHETIC): plan

Made-up catalogues only. Committed before any code of ours and before any result. No mark moves after a judged result; a failed mark is reported as failed. It serves proposed ADR-0121 and answers candidate K6 of pull request 78, which was stopped for want of a full reading, a size that matters, and a test shown to survive errors in location.

**What had been seen when this was written.** No trial of our own. Two reviewers of the draft ran throwaway programs on their own seeds (11 processor minutes, [§ 13](#13-two-attacks-before-this-was-committed)); their figures changed this plan and are quoted in it, so for those points it is no blind test. We had also read the plan and code of the practice worlds with a map (branch `claude/practice-worlds-map`, commit `1e5417b`), from which the time law, the zones and the closed square are taken.

## 1. The two questions

- **A.** Is there a fair test of "aftershocks fall where earthquakes fell before, beyond what distance alone explains"? Fair means, **in these worlds**: it says yes no more often than it should when zones are round, also when locations are wrong, when all are wrong along the same direction, when the size of the error is misstated, and when some "aftershocks" are background.
- **B.** Does an ETAS whose zones lean on past earthquakes forecast WHERE better than round ETAS and its plain rivals when the pattern is there, and lose little when it is not?

## 2. What was read

**Page & van der Elst (2022)**, *The Seismic Record* 2(2), 100-106, doi 10.1785/0320220005: read in full by the author of this plan, from the first author's page (the paper is CC-BY), and by a second reader, supplement included. `single-study`; no comment, rebuttal or repeat was found.

- *What they did.* 342 isolated mainshocks of M 3 to 5 (348 in a figure's caption) in the centre of the southern Californian network, 2008 to 2017, from a template-matched catalogue (M ≥ 1). The past is the 90 days before, within 50 km; the aftershocks are those of the first hour. In rings of 5 km they sort the directions by past activity and ask where the aftershocks fall. All rings and mainshocks are then added up.
- *What they found.* "approximately 40% of aftershocks occur proportional to background seismicity rates, while the remaining 60% occur at random azimuths. This is due to resolution of the method". Near the mainshock and in wide bins it comes closer to proportional. In the supplement (ComCat, M ≥ 1.8) "9 out of 10 of the far-field aftershocks (5-50 km) occur in the most active half". How many aftershocks a sequence has does not depend on past activity (correlation −0.01).
- *What they did not do.* No formula with a power of the map was fitted, no smallest distance set, no check of location error, no opposing model with stretched zones, and **no forecast scored**. They propose it: "a simple way to improve the forecasts". Ninety days of the past hold older sequences still running, and these would do the same.
- *For us:* their earthquakes fall wholly in the years this project reserves (California from 2007).

**Has it been tried as a forecast? Not found, in a search that is no proof.** Nearest: a Coulomb model gains from an uneven background in Italy, with mixed results in place (Mancini et al. 2019, read in part). The public code of UCERF3-ETAS can multiply the decay with distance by long-term rates, behind a switch that is off where we looked. The papers of Field et al. (2017), Hardebeck (2021, 2022), Cattania et al. (2018) and Bach & Hainzl (2012) were refused or not open, and only their abstracts were read.

**What stretched zones gained, in print**, in nats an event over round zones: about 0.0025 in sample in Japan (Ogata 1998, our arithmetic from its tables); 0.037 looking back and about 0.014 in a forward test with ellipses fitted to the sequence's own first aftershocks (Han, Mizrahi & Wiemer 2026, M ≥ 3.5, Europe; the second is our subtraction, 0.042 − 0.028); about 0.025 from smoothing early aftershocks (Werner et al. 2011, our arithmetic from gains of 6.19 and 6.04) [each `single-study`, read in part].

**Location errors, as printed:** southern California, 90 % under 0.75 km (Hauksson et al. 2012); Italy, 0.9 to 2.2 km on average (Scudero 2021); ComCat, 100 m to tens of km. On errors that share a direction nothing was found in print.

## 3. The worlds

**Common to all.** Events have a time (days), a magnitude and a place in km on a closed square of 100 km. Nothing outside sets off anything inside, and the world begins empty on day 0. Magnitudes `m_k = 2.5 + 0.1 k`, k = 0 … 49, with chances `∝ 10^(−0.1 k)`, independent of everything. An event of magnitude `m` has on average `κ(m) = 0.7 e^{1.3 (m − 2.5)} / E[e^{1.3 (m − 2.5)}]` direct aftershocks before the edge takes some. Delays have density `((p−1)/c)(1 + t/c)^−p`, c = 0.01 day, p = 1.2.
**Round zone** `f(r; m) = Σ_j w_j exp(−r²/2s_j²)/(2π s_j²)`, `s_j = 0.25 · 2^j` km for j = 0 … 9, `w_j ∝ (d²/s_j²)^ρ e^{−d²/(2 s_j²)}` adding up to 1, `d(m) = 2 e^{0.7 (m − 2.5)}` km, ρ = 0.6. All this is the sibling's *nothing*.

**Two things differ from the sibling.** The background is 0.02 events a day, not 0.2, because at 0.2 in so small a square 42 % of the "first aftershocks" were background in a reviewer's trial; *busy* keeps 0.2. And the background comes from **faults**:

- `S(x)`, the lasting structure: 30 % even, 70 % on eight faults. A fault is a line of 20 to 60 km (even), its middle anywhere in the square, its direction normal with 20° about one regional direction (drawn for each catalogue), blurred by a round normal of 1 km. Each weighs by its whole length. A place outside is drawn again from the eight, so `S` on faults is `Σ L_k φ_k(x) / Σ L_k M_k`, `M_k` the share of fault k inside.
- No model is told `S`. It sees past events.

**An aftershock** gets a distance and an even direction from the round zone. If that point is outside the square, in a world without error it does not exist. If it is inside, then with chance λ its direction is drawn again in proportion to `S` along the part of the circle inside. This gives exactly the formula of § 4 with `S` in place of the map.

| World | What is true | The pattern? |
|---|---|---|
| ***round*** | λ = 0: ETAS with round zones is exactly right | none |
| ***little***, ***middling***, ***lot*** | λ = 0.2, 0.4, 0.9 | **yes** |
| ***stretched*** | zones along the local fault: each fifth of the zone is a round zone of size `d` about a point at −4d, −2d, 0, 2d, 4d from the parent, along the direction of the fault whose line (ends included) is nearest to the parent's true place | another one, which looks like it |
| ***blurred*** | *round*; each recorded place has a normal error of 1 km in each direction | none |
| ***leaning*** | *round*; errors all lie the same way: 2.5 km along one direction (drawn for each catalogue), 0.5 km across | none |
| ***misstated*** | *round*; the error is 2 km, and the test is told 1 km | none |
| ***nodes*** | *round*; each event has a chance of 0.2 to be recorded at the nearest node of a 10 km grid (5, 15, … 95), as default places are | none |
| ***busy*** | *round* with 0.2 background events a day | none |
| ***worst*** | *round*, *leaning* and *busy* at once | none |
| ***stretched-blurred*** | *stretched* with the error of *blurred* | another one |
| ***middling-leaning*** | *middling* with the errors of *leaning* | yes |
| ***outdated*** | *middling*; when the training events end, four of the eight faults die and four new ones take over, for background and aftershocks | yes, and the old map is half wrong |
| ***loaded*** | λ = 0.9, and each fault's share of the *background* is its length times `e^{N(0,1)}`, while aftershocks follow faults by length alone | yes, and the old map is a distorted guide |

With errors, a true place may lie anywhere, and an event exists, and has aftershocks, if its **recorded** place is inside. Aftershocks start from the true place. An error that shifts everything alike changes nothing but the edge; one that varies with place, or that changed between the old map and the new events, is **not tried**.

**0.4 is a number borrowed from the paper, not its effect.** It was measured against raw counts of 90 days in coarse bins, and its authors take it for a lower bound; here it is the share that follows a structure known without noise. Their own reading ("approximately linear") is nearer *lot*. We judge at both.

**The best there is**: the true law, told `S`, every number and every true place. Exact without location error; otherwise a ceiling only, and no share of the way is given. A reviewer's trial put it above round ETAS, both told their numbers, by 0.03 to 0.04 nats an event in *middling* and 0.19 in *lot*.

## 4. The model for B, in one line

    rate(t, x) = μ b_t(x) + Σ_i κ(m_i) ω(t − t_i) f(r_i; m_i) · [ 1 − λ + λ b_{t_i}(x) / B_i(r_i) ],   r_i = |x − x_i|

- `b_s(x) = a_0/A + Σ_k a_k K_k(x; s)` is the map of the past at time `s`; `A` = 10⁴ km², the six weights add up to 1, and for widths `h_k` = 1, 2, 4, 8 and 16 km
  `K_k(x; s) = [1/A + Σ_{t_j < s} π_j g_k(x − x_j)/M_k(x_j)] / [1 + Σ_{t_j < s} π_j]`, with `g_k` a round normal, `M_k` its share inside the square and `π_j = μ b(x_j)/rate` the chance that event `j` was background, judged from what came before it.
- `B_i(r)` is the mean of `b_{t_i}` over the part of the circle of radius `r` about event `i` that lies inside the square.
- **One new parameter, λ**, between 0 and 1. At λ = 0 it is `map` below, to the bit.
- **It integrates to one.** On each circle the bracket has mean 1 over the part inside, so the zone keeps its distances and its share inside the square. The total rate, and with it WHEN, does not depend on λ.
- The map of event `i` is the map just *before* it. None of its own aftershocks is in it, so the fit cannot reward itself.

*On the computer* `K_k` is held at the 201 × 201 nodes of a 0.5 km grid, straight lines between (bilinear). `B_i` is the mean over those of 256 directions `2π(n + ½)/256` whose point is inside, at 64 distances from 0.25 to 142 km evenly spaced in `ln r`, straight lines in `ln r` between; where no point is inside it is `1/A`; below 0.25 km the bracket is 1. That is the definition, so that a second program can repeat it.

**Plain rivals**, fitted by maximum likelihood to the same events, with the same time law:

| | |
|---|---|
| `round` | λ = 0, and a map of one width, 10 km, and an even part, as this repository's recipe smooths by 0.1° |
| `map` | λ = 0 and the map `b`: **round ETAS with a better background map** |
| `stretch` | `map`, and part of each zone is stretched along a direction learned from the past. For event `i` and a target at `t`: the second moments about `x_i` of all events before `t`, its own aftershocks too, each with weight `exp(−r²/2W²)`; the long axis gives the direction, and `e = (l₁ − l₂)/(l₁ + l₂ + W²)` how clear it is. A share `σ e` of the zone is spread evenly over five round zones at −2, −1, 0, 1, 2 times `s · d(m)` along it, `d` from the fit of `map`. **Chosen by likelihood:** σ in 0 to 1, `s` of 0.5, 1, 2, 3 and `W` of 3, 10 km. Each normal of the stretched part is scaled so that its share inside the square is that of the round one (the share at 12 directions 15° apart, straight lines between), so it too leaves the total rate alone |
| `oldmap` | the model above |

Maps, `π` and the weights `a` come from the fit of `map`, in three rounds (π = 1 in the first), and are shared by all; `round` uses the same `π`. `oldmap` and `stretch` start from `map` and are fitted again in all their numbers, the map's weights in the bracket held.

**What the contest is, and is not.** In *middling* and *lot* background and aftershocks follow one and the same `S`, so the past map is the right guide by construction: "found" there means that the right part, once given, can be fitted from so few events and pays. It is no discovery. *loaded* is the harder case, where the guide is distorted.

## 5. The score

The log density a model gave to each test event, just before it came: WHEN = `ln Λ(t) − ∫Λ`, WHERE = `ln(rate(t, x)/Λ(t))`, with `Λ` the rate of the whole square. Nats an event. **B is judged on WHERE**; the total is printed beside it. Models are fitted once, on the training events after the first 50; the maps go on growing through the test events. In the worlds with errors, places are the recorded ones.

## 6. The tests for A

**Case rule**, blind to direction. Event `i` opens a family if no event came within 30 km in the 30 days before it. Its case is the first later event, within 10 days, at a recorded distance between `r_min` and 30 km. The point opposite, `x' = 2x_i − x`, must be inside the square too, and neither point may lie within 30 km of another event whose family is open. Cases come after event 400; the numbers of round ETAS and the map's weights are those of `map` fitted to the first 400. Any place recorded twice or more in the catalogue is taken for a default place: such events open no family, are no case and are not in the map. We call the cases *later events*; the shares that were direct aftershocks, other descendants and background are printed.

`r_min` = 3 stated errors. The stated error `σ` (one direction) is 1 km, except in *leaning*, *worst* and *middling-leaning*, where it is the true root mean square, 1.80 km.

- **`circle`, the draft.** Success if the map at the later event is above its median over the points of the circle inside the square. Judged as a fair coin, exact one-sided binomial. *It cannot be fair even in* round, *because background and other families' children follow the map*; a reviewer's trial had it say yes in a third of such catalogues. It is run to measure by how much, also at 2, 5 and 10 errors.
- **`mirror`, described.** Compare the map at `x` and at `x'`. Any zone that looks the same after half a turn gives a fair coin: round, oval, a line along the fault. The chance that the denser point was hit is taken from `N`, the rate of fitted `map` just before the event (background and older families included), with the parent's own zone moved by `σ² ∇ln b_{t_i}(x_i)`: **the pull towards the map**. A parent recorded beside a fault was probably on it, so its aftershocks seem to fall back towards it, by about (shift)/(distance): it fades slowly, and no smallest distance removes it. Successes against the normal limit of a sum of unequal coins.
- **`mirror-pull`, the fairer alternative, and the headline.** The same pairs, but the pull is not assumed: it is `G ∇ln b_{t_i}(x_i)` (at most half the distance), with `G` a symmetric 2 × 2 matrix fitted along with λ. So an error of any size and any lean is allowed for. Given the pair, the chance of the point hit is `N(x)/(N(x) + N(x'))`, with the parent's part in `N` times `1 − λ + λ b(x)/B`. A mild prior ties `G` to what was stated: each of its three numbers normal about `σ²` (diagonal) or 0, standard deviation `2σ²`. Yes if twice the gain in log-likelihood from freeing λ above 0 exceeds 4.218.

`∇ln b` is the central difference over ±1 km, points held inside the square. One-sided, nominal level 2 %. All three levels are large-sample statements; what counts is the measured share (§ 8).

## 7. The size that matters

- **B: 0.05 nats an event in WHERE, over the best plain rival.** Written before any result, and **a convention**: it is the size the project's only draft on places named (there per *cluster*), and it lies just above what stretched zones gained in print (0.0025 to 0.037, § 2), which is what leaning on the map should beat to be worth fitting every baseline again. What 0.05 is worth on a real catalogue, and whether it could be confirmed there, is unknown.
- It follows from the reviewer's trial that in *middling* **no model can reach 0.05**. That answer is known beforehand and is worth having: if 40 % of aftershocks follow a structure like ours, the most anybody can gain is less than we asked for.
- **A: λ = 0.4.**

## 8. Marks

**A, for each test and catalogue size. The headline is `mirror-pull` at 2,400 events.** 200 catalogues a world.

| Verdict | Rule |
|---|---|
| **fair** | in each null world at most 10 of 200 catalogues say yes. For the mirrors: *round, blurred, leaning, misstated, nodes, busy, worst, stretched, stretched-blurred*. For `circle`: the first seven. At a true 2 % all nine pass with chance 0.98; a world at 7.5 % passes with chance 0.11 |
| **a fair test exists** | fair, and at least 80 % say yes in *middling* and in *middling-leaning* |
| **fair but weak** | fair, and less than that; printed with the number of cases that would give 80 % |
| **not fair** | the rest, with the worlds that fool it |

**B, at each size**, in *middling* and in *lot*. "Clearly": one-sided p < 0.001 over catalogues, by a t-test and by a signed-rank test (zeros by Pratt's rule), both.

| Verdict | Rule |
|---|---|
| **found** | `oldmap` is clearly more than 0.05 above `round`, `map` and `stretch`, each |
| **there, but small** | clearly above each, not clearly more than 0.05 above each |
| **not found** | not clearly above one of them, and the 95 % interval of that gain ends below 0.05 |
| **not settled** | the rest |

**Loses little**: in *stretched*, *outdated*, *nodes*, *round*, *blurred* and *leaning* the 95 % interval of `oldmap − map` begins above −0.01. In *round* this is nearly won by construction, because `oldmap` contains `map`.
**Told apart**: `stretch` clearly above `oldmap` in *stretched*, and `oldmap` clearly above `stretch` in *lot*.
**The trap**: `oldmap` clearly above `map` in *round*, *blurred*, *leaning* or *nodes*. Then the page must say that on a real catalogue a gain of that size would not show that aftershocks follow the old map, and the drafts must ask for a gain above it.

**Before the judged run, the program must pass:**

| | |
|---|---|
| K1 | the worlds are what they say, in *round, middling, lot, stretched, loaded* (40 catalogues of 800): the true law's integrals between events are exponential with mean 1, and the place of each event, by column and then by row under the true law, is even on 0 to 1 (Kolmogorov-Smirnov, p > 0.001) |
| K2 | zones integrate: for 200 parents, corners included, the integral over the square equals the round zone's share within 0.002, for `oldmap` at λ = 1 and `stretch` at σ = 1; λ = 0 and σ = 0 give the scores of `map` to the bit |
| K3 | told `S`, λ is found: the mean over 20 catalogues of 2,000 events lies within 0.03 of 0.2, 0.4 and 0.9 |
| K4 | **a slow program written from this plan by an agent that has not seen ours** agrees at given numbers: WHERE and WHEN of every model within 10⁻⁶ an event, both mirrors' chances within 10⁻⁶, the true law's density within 10⁻³ |
| K5 | no look-ahead: with later events changed, every earlier score keeps its bits |
| K6 | the cheap fit (pairs that give less than 10⁻⁵ of a rate dropped) changes the mean WHERE of 10 catalogues by less than 0.002 |

A check that fails is repaired, and the repair is written down, before any judged seed.

## 9. Sizes, seeds, cost, cuts

- **B:** 400, 800 and 2,400 training events, 400 test events, 40 catalogues a cell. Türkiye has 405 and Nepal 772 events in the published fits; California's 55,828 is out of reach here, and 2,400 says which way things go. Worlds: *round, little, middling, lot, stretched, blurred, leaning, nodes, outdated, loaded*.
- **A:** 200 catalogues a world of 2,400 events, of which the first 1,200 are also judged alone; 4,800 in *middling, middling-leaning* and the null worlds if the time allows. Worlds: the nine null ones, *little, middling, lot, middling-leaning*.
- **Seeds** `default_rng([20270121, purpose, world, size, index])`, `world` its place in the table of § 3: 0 debugging, 1 tuning and timing, 2 the second program, 5 checks, **3 judging B and 4 judging A: not drawn before the code, the checks and an amendment with sizes and the measured time are committed.** The judged run is made once.
- **Cost:** 5 processor hours in all, one process, one thread, `nice -n 19`; at most 3.5 for the judged run. It goes index by index over all cells in pieces that can be resumed, and prints no score.
- **Cuts, in order**, in the amendment: 4,800 events in A; *little*; 2,400 down to 1,600 in B; B down to 25 catalogues; A down to 100 (then at most 5 yes, and a world at 7.5 % passes with chance 0.23).
- Tuning seeds may change how the program computes, never the worlds, the marks or the models.

## 10. What we expect

`circle` not fair, in *busy* and *worst* worst of all. `mirror` fooled by *leaning* and *misstated*. `mirror-pull` fair, perhaps not in *stretched-blurred* (a zone narrow across the fault feels a shift more) nor at 1,200 events, and below 80 % at 2,400. B: *there, but small* in *middling*, *found* in *lot* at 2,400, less surely at 400. `stretch` a good second everywhere. In *nodes* and *leaning* a small gain that means nothing.

## 11. What a yes and a no would change

| | Yes | No |
|---|---|---|
| **A** | a draft experiment with this test and its number of cases. K6 would **still** lack a count, a catalogue whose errors are known independently, and a check for uneven detection | K6 stops, and the record names what fools its test |
| **B** | "zones that lean on the past map" **may be tested** as an opponent on real data, by a registered comparison the owner would have to approve. Nothing is required of anybody before that | round ETAS stays the opponent, and FORECASTER_DESIGN's open question on uneven zones gets a dated note |

**How far made-up worlds carry.** A yes says a tool works here, never that the Earth does this. Zone size over error is 2 here, about 1.7 in southern California and 1.2 in Nepal (published fits; zone = square root of `d`; errors as in § 2). **The most misleading thing is how sharp our faults are**: half a zone wide. In Nepal recorded faults are as wide as the zones, so little direction is left to find, and with errors near 10 km the case rule gives no case at all: **the test is not for catalogues with errors above some 5 km.** In California the zones are finer than our 1 km blur. Not in these worlds: depth, ruptures of finite size, missing events, errors that grow with distance from the network, tails heavier than p = 1.2.

## 12. Code

`src/rupture/pipelines/old_map_{worlds,models,tests,run}.py`, tests beside them, the second program kept as text beside this plan. Page `docs/OLD_MAP_AFTERSHOCKS.md`, evidence `docs/evidence/old_map_aftershocks.json`. The models have the sibling's `fit(times, magnitudes, x, y)`, and give a density at a point where its models give a mean over cells. Nothing is imported from its branch. No gate, dependency, CI job or registration rule changes.

## 13. Two attacks before this was committed

One agent (Fable) attacked the geometry and the mathematics, one (Opus) as a seismologist who thinks the effect is location error and smoothing. Both are models of the same family as the author. All findings were taken but one. What they changed:

- **The draft's fair coin is not fair in the plainest world** (background and other families' children): 33 % false yes.
- **The first `mirror` allowed for the pull with the blurred map and took off about half of it**, and for leaning errors it was wrong in both directions. With the error understated by half it said yes in 6 of 24. So the pull is now fitted, not assumed: `mirror-pull`. Its weights also make better use of each pair than a count of sides.
- **Worlds added:** *misstated*, *nodes*, *stretched-blurred*, *loaded*.
- **The rule for aftershocks at the edge** did not give the formula of § 4. Now it does.
- **The answer in *middling* was capped** below the size that matters; *lot* is now judged too, and 0.4 is no longer called the published effect.
- **`stretch` was hobbled**: it now learns from the sequence's own aftershocks and chooses its width.
- "Exact" was wrong for a sum of coins whose chances come from a fit. The reason for 0.05 was wrong in its unit. Two sentences the owner would have over-read were replaced.
- *Not taken:* de-blurring the map to correct the first `mirror`; freeing the pull does the same work without knowing the error.

They tried and failed to break: the zone's integral for any arcs, that the total rate does not depend on λ, WHERE as a proper score, the mirror's coin without errors. Better detection near past events, ruptures of finite length on a fault, and secondary aftershocks did not fool the count by sides in the reviewer's trials (0, 1 and 0 yes in 24 to 30).
