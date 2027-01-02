# A network trained beforehand on simulated catalogues (SYNTHETIC): does it need fewer events? Plan

Made-up catalogues only. Committed before any code of the experiment. No rule moves after a judged result; a failed mark is reported as failed. It serves proposed ADR-0113.

## 1. The question

[PRACTICE_WORLDS](../../docs/PRACTICE_WORLDS.md) left two gaps. The repository's network cannot say that one event is unusually productive, and with 250 training events about three of its fits in ten are no better than the best ETAS. So:
**does a network that can react find what that one missed, and does training it beforehand on simulated catalogues cut the number of events it needs, without harm on laws it was not trained on, and by more than a plain model gains when it is told the same?**

The last clause is the heart. Training on simulated catalogues tells a model two things: which numbers are likely, and **which kinds of law exist**. A plain model can be told both, with no network. Only what is left over that may be credited to the network.

**What is published.** Found: a transformer trained on 72,000 simulated point processes that reads new ones, compared with other networks only ([FIM-PP](https://arxiv.org/abs/2509.24762), ICLR 2026); the general argument that such training imitates Bayes' rule under the simulator's prior ([Müller et al. 2022](https://arxiv.org/abs/2112.10510));
a network that reads early aftershocks and gives ETAS parameters, trained on real sequences, whose gain over an ETAS with an empirical prior has an interval that includes 0 ([QuakeZero](https://eartharxiv.org/repository/view/16599/), **preprint**); and a warning that such networks fail outside the simulated range ([Cannon et al. 2022](https://arxiv.org/abs/2209.01845), **preprint**).
Not found: a point-process network trained on simulated catalogues of many laws and compared with ETAS given the same prior. So a tie with the plain models is what theory expects wherever they can say the truth.

**What had been seen when this was written.** A throwaway program on throwaway seeds: timing, and one 8-minute training, looked at only on catalogues from the training range. With 125 to 500 events it was about 0.02 nats behind the truth, near what fitted ETAS loses there. Its start and one of its built-in functions held the numbers of *nothing*; neither is used again. **No trial network was run on any world of § 4.**
Two reviewers ran plain Bayes rules, no network, on throwaway catalogues: going on learning through the test is worth 0.01 to 0.02 nats at 125 events, and being told that laws like *clock* exist is worth 0.03 there. The entrants below were changed because of it (§ 8).

## 2. The entrants

**The network.** About 50,000 numbers. It sees what every model in the practice ground sees: times and magnitudes so far. Between two events its answer is a steady rate plus a sum of 26 decaying exponentials, so **its rate can only fall until the next event comes**; a law whose rate rises in between is outside its form.
Three parts. *Reader:* looks at each past event once (the wait, the size, the recent activity) and averages what it saw; from the averages it makes a table, how many aftershocks follow an event of each size after each delay. *Reacting part:* a small recurrent network follows the events, sees how many came against how many its own table expected, and turns the rates up or down. *Answer:* the table applied to the history, times those factors.
It starts from the first published start of fitted ETAS, not from any number of a judged world. Details may change until the freeze (§ 6) by looking at catalogues from the training range and nothing else; how many designs were tried is reported.

| Entrant | What it is |
|---|---|
| (a) `single` | This network, its weights fitted to the training events of one catalogue only. The number of steps is chosen by the last fifth of those events, which the reader has not seen then |
| (b) `pretrained` | The same network, its weights fitted beforehand on simulated catalogues (§ 3) and never changed after. It only reads, and goes on reading through the test |
| (c) `pretrained-fit` | (b), then the fitting of (a) from there, on the one catalogue. It may choose no step at all. Step size and penalty of (a) and (c) come from one short list, by the same validation catalogues |
| `etas`, `etas-best`, `learned`, `adaptive` | ADR-0111's, unchanged. For the two new worlds `etas-best` is made the same way, from 100 catalogues used for nothing else |
| **`etas-prior`** | **ETAS told which numbers are likely.** Many laws of § 3 are not ETAS, so the prior is the spread of the ETAS that fits each of 300 training laws best, made at 125, 500 and 2,000 events (the nearest is used), a mixture of Gaussians whose size is chosen on other training laws. The forecast is the Bayes one: an average over the posterior, whose draws go on being reweighted by each test event |
| **`form-prior`** | **The plain model told the same as the network.** ETAS with a sixth number, `s`: `c` grows with size as in § 3. Prior and forecast as in `etas-prior`, from the same 300 laws |
| **`adaptive-prior`** | C2, the two-number rule that reacts, on top of the most probable law of `form-prior`, its settings with a prior from the same laws. It is told that events may differ |
| truth; `filter`; `centre` | The true law, told what it alone knows. In *hidden* also the Bayes filter. `centre` is the middle law of § 3, with no fitting and no reading |

(a), (b), (c), the three with a prior and `adaptive` go on learning, or reacting, through the test; `etas` and `learned` do not. So (b), `etas-prior` and `form-prior` are also scored with what they know **held still** after the training events (in (b), the reader; the reacting part goes on).
The plain models are written by an agent that does not write the network. If they are bad, (b) wins for nothing: hence mark P4.

## 3. The training range

Each simulated catalogue has its own law. It begins empty on day 0, magnitudes in 50 bins from 2.5 with b = 1, as in the practice ground. Drawn independently:

| | Range |
|---|---|
| Background a day | 0.05 to 1, even in the logarithm |
| Direct aftershocks an event, on average | 0.3 to 0.9 |
| `α`, how they grow with size | 0.7 to 2.0 |
| `c` for the smallest events | 0.001 to 0.1 day, even in the logarithm |
| `p` | 1.05 to 1.45 |
| Half the laws: `c` grows with magnitude, `c · 10^(s (m − 2.5))`, at most 10 days | `s` from 0 to 1 |
| Half the laws: each event has a factor of its own on its aftershocks, log-normal with mean 1 | scatter of its logarithm 0.3 to 1.5 |
| Half the laws: small events after large ones are missed, below `M − G − 0.75 log10(days)` | `G` from 3 to 4.5 |

One law in eight is thus plain ETAS. Lengths 250 to 4,000 events.

**Left out on purpose:** anything that changes with time (background, productivity, completeness outside that rule); rhythms; rates that rise before an event; delays that get *shorter* with size, or growth steeper than `s` = 1; decays that are not of this power-law form; two-valued factors; factors that parents hand on; magnitudes that depend on the past; `b` other than 1; and ETAS outside the ranges above.

**The range was written by people who knew the four old worlds, and those lie near its middle:** background 0.2 (middle 0.22), 0.7 aftershocks (0.6), `α` 1.3 (1.35), `c` 0.01 (0.01), `p` 1.2 (1.25). A model that reads nothing and answers with the middle does well there. `centre` shows how well, beside every claim about events saved.

## 4. The worlds it is judged on

| World | Against the training range | Truth |
|---|---|---|
| *nothing* | inside, near the middle | ADR-0111 |
| *missing* | inside (`G` = 3.5) | ADR-0111 |
| *clock* | **just outside**: `s` = 1.5, cap 1 day | ADR-0111 |
| *hidden* | the kind is inside, **the form is not**: two values, 2.8 and 0.4, scatter like a log-normal of 0.86 | ADR-0111 |
| ***far*** | **outside in three of five**: ETAS with `α` = 0.3, `c` = 0.5 day, `p` = 1.8; background 0.2 and 0.6 aftershocks an event are inside | ETAS: nothing to find |
| ***blind*** | **outside, unknown to us** | see below |

A gain in *clock* or *hidden* shows that a network told roughly what to expect can use it. The reacting part was designed after C2 was seen to gain in *hidden*. **Only *blind* is a test of the unexpected**, and it is one law.

**The blind world.** An agent that designs no model gets a copy of § 3, this table and the contract, and nothing about the network. It writes one law outside the range as a Python file (a simulator, and the exact log density of each wait under the law).
It checks that the true law beats the best ETAS by 0.02 to 0.3 nats an event, so that there is something to find, that the law's integrals are exponential, and that no wait reaches 1,000 days. It encrypts the file, deletes the plain one, and reports only the sha256 of the plain file, "checks passed" and how many laws it tried.
**The sha256 is committed and pushed before training starts.** The pass phrase lies in a file on this Mac, `pretrained-blind/pass-phrase` beside the job's working files, which nobody opens before the freeze is pushed. So it is sealed by instruction and by the order on the server, not by a lock. Its author is the same kind of AI model as the designers; a stranger would have been better.
If the blind world fails mark P1 it is dropped and reported as dropped. No mending, no second one. There is no prediction for it: we say what (b) found or lost.

**Seeds.** `default_rng([20270701, purpose, world, n, index])`, always five numbers; for purposes 0 to 2 `world` is 0 and `n` the length. Torch takes its seed from the same five. ADR-0111's begin with 20270601, so none is shared. Purposes: 0 training, 1 validation, 2 prior, 3 reference ETAS, 4 rehearsal, 5 marks, **6 judging**: the runner refuses it until the amendment is in the history of a clean tree.

## 5. Scores, sizes and verdicts

Score, test length (500 events) and slots are ADR-0111's, through its own code. Nats an event. Not comparable with any score from real earthquakes.

**Sizes:** 125, 250, 500, 1,000 and 2,000 training events, 200 catalogues in each of six worlds. 8,000 with 100: shown, and outside the rule for answer 2. All entrants on the same catalogues.
"Clearly" is ADR-0111's: one-sided p < 0.001 by the paired t test **and** by the studentised bootstrap; if they disagree, "unclear". A failed answer is scored as `etas` and as the worst of its cell, and a verdict must hold both ways. ADR-0111's refusal rule against the truth is applied to every entrant; what it refuses is held back as a leak.

| Verdict in a cell, for (a), (b), (c) and the three with a prior | Rule |
|---|---|
| **Found** (*clock*, *hidden*, *blind*) | clearly above `etas` **and** `etas-best` |
| **Learned the gap** (*missing*) | the same. True, and about the catalogue, not about earthquakes |
| **False pattern** (*nothing*, *far*) | the same. There `etas-best` is the truth, so it would mean a leak |
| **More than ETAS with a prior** (networks) | clearly above `etas-prior`. Where ETAS is wrong, "found" nearly implies it |
| **More than being told** (networks) | clearly above `etas-prior`, `form-prior` **and** `adaptive-prior` |
| **Only what it was told** (networks) | clearly above `etas`, and the upper 95 % limit of its gain over the best of those three is below the smallest gain that cell could show. Otherwise "not shown to be more" |
| **Harm** | clearly below `etas`, **or** 2 % or more of the catalogues below it by over 0.1 nats. "Bad" if the lower 95 % limit of the mean is below −0.01. Without harm: "no harm shown, loss at most" that limit |

A network that invents patterns where ETAS is true shows it by scoring **below** the truth, never above. So in *nothing* and *far* the distance below the truth is the figure to read, for every entrant.

**The three answers**

1. *Does it find what was missed?* In *hidden*: where (a), (b), (c) are "found", the share of the filter's gain, and whether that is more than `adaptive-prior`.
2. *Does training beforehand cut the events needed?* On sizes 125 to 2,000, in *clock* and *hidden*. **Earlier** means: at some size (b) or (c) is "found" and none of (a), `learned`, `adaptive` is; it is clearly above the best of those three there, on the same catalogues; and (b) held still is "found" there too. Then:
   **"yes, more than being told"** if at that size it also has that verdict; **"yes, and a plain model told the same does it too"** if not. If not earlier: **"not shown"**, with the largest gain not excluded.
   Also described: how many events `etas` needs to score as (b), `etas-prior`, `form-prior` and `centre` do at 125. No figure where `centre` does as well as (b).
3. *What happens outside its range?* In *far* and in one blind law: harm, or the largest loss not excluded; for the networks and for the plain models with a prior, so that harm by the prior and by the network can be told apart. The word "safe" is not used.

**Power.** With 200 catalogues a difference whose scatter between catalogues is `s` is seen in 80 % of runs if it is 0.28 `s`; with 100, 0.40 `s`. From ADR-0111's judged scatter: **at 125 events gains under 0.01 (*nothing*, *clock*) or under 0.02 to 0.06 (*hidden*, *missing*) would be missed, and from 1,000 those under 0.001 to 0.004.** Each judged cell prints its own figure, from its judged scatter.
About 650 tests, strongly tied to each other, each wrong 0.2 to 0.6 % of the time under long tails: **1 to 4 wrong "clearly" in all.** One that stands alone among its neighbours is called that.

**Marks**

| Mark | Passes if |
|---|---|
| P1 the simulator | at the laws of *nothing*, *hidden* and *far*, direct aftershocks an event and the share of smallest events agree with the declared within 3 errors, and the true law's integrals are exponential (Kolmogorov-Smirnov p > 0.001). *Blind*, after the freeze: the integrals |
| P2 the network answers as it was trained | answers given one event at a time equal those of the training code within 10⁻³ of the rate; the score in slots is within 0.001 of the exact one |
| P3 nothing carried over | changing later events changes no earlier answer; five catalogues scored in order, in reverse and each in a fresh program give the same answers to the bit; the weights of (b) are the same before and after each index |
| P4 the plain models are strong | on 200 new catalogues of plain ETAS laws from the range (purpose 5), `etas-prior` is clearly above `etas` at 125 and 250 events, never clearly below, and no network is clearly above it at any size. On laws drawn from the prior, the rank of each true number in its posterior is even (p > 0.001). On the whole range at 2,000 events neither plain model is clearly below `etas` |
| P5 the weights can be remade | training has a fixed number of steps and no clock. The first and the last tenth, run again from the stored state, give the same weights within 10⁻⁵ |

## 6. Order, so that nothing leaks

1. This plan. 2. The blind world's hash, pushed. 3. Code, committed before the final training; training and choices, all on training-range catalogues. 4. An agent attacks the code. Marks P1 to P5. If P4 fails something is mended, new catalogues are drawn, and both tries are reported.
5. **Freeze, pushed:** hash A over weights, prior, settings and the code of the networks and plain models, never remade; hash B over the code that feeds and scores. 6. The blind file is opened and committed; `etas-best` for *far* and *blind*. 7. Rehearsal: 20 catalogues a cell. The program writes **processor times and scatters only**, no mean, sign or share. 8. The one amendment, which may only cut from the list below. 9. Judged run. 10. Result.

After 5 a fault in a network or plain model is reported, not mended. If the code under hash B has to change, the difference and the reason are committed, and the rehearsal is run with old and new.

**Stopping.** One process, two threads at most, `nice -n 10`. Ceiling **7 processor hours in all**: the throwaway trial, reviewers' runs, training, checks and judged run together; about 3 for design and training, 3 for judging, 1 for the rest. If the list does not fit: first 8,000 goes to 50 catalogues, then `learned` and (c) are dropped at 8,000, then catalogues at every size go to no fewer than 100. Index by index over all cells, so that a run cut short is smaller and not lopsided. What is added after the result is labelled so.

## 7. What a good result would and would not say

It would say that training beforehand on a range of made-up laws helps on made-up catalogues near that range. **It would not say that real earthquakes follow a law in or near the range**; nothing here can, and the worlds lack a map, depth, magnitude errors, changing background and all that nobody has thought of. Every file made here says SYNTHETIC. No real run is proposed.

Code, added and not changed: `src/rupture/pipelines/pretrained_{worlds,network,run}.py` and `etas_prior.py`. `practice_*.py` keeps its worlds, seeds, references and score. No gate, dependency or CI job. Weights under 2 MB, labelled.

## 8. Two attacks before this was committed

One agent attacked the statistics, one the ways to leak, each with small runs. All 20 findings were taken, some in another form. What they changed: `form-prior`, without which "more than a prior" could be won by knowing that laws like *clock* exist; the plain models go on learning through the test, as the network does; "earlier" needs a paired difference, and against `learned` too; "safe" is gone, and harm counts rare large failures;
the gap in *missing* is not called a false pattern; a prior for each length; `centre`; the neutral start; the code attack and P4 before the freeze; a rehearsal that shows no result; the encrypted blind file. One thing was taken otherwise: an ETAS with the sixth number and *no* prior was proposed as well. `form-prior` is the stronger opponent, so that one is left out.
