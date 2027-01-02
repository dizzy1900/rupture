# One plain model, told beforehand: a stronger opponent than fitted ETAS when events are few? (SYNTHETIC) Plan

Made-up catalogues only. Committed before the model's code and before any score. No rule moves after a judged result; a failed check is reported as failed. It serves proposed ADR-0117. The worlds, seeds and scores of ADR-0111 and ADR-0113 are not touched.

## 1. The question

Every model here is scored against ETAS fitted to the same events. Where events are few that fit is poor, so a newcomer can look good for beating a bad fit. [PRETRAINED_NETWORK](../../docs/PRETRAINED_NETWORK.md) (ADR-0113) found that what saves events is telling a model beforehand which laws are likely, and left three things open:

1. no plain model has all the parts at once: a productivity of its own for each event, delays that grow with size, and events that go missing after large ones;
2. nothing warns anybody that a catalogue lies outside what the model was told;
3. nobody has measured what being told something wrong costs.

**Can one readable model, told beforehand, be a stronger opponent than fitted ETAS when events are few, lose nothing that matters when it was told wrong, and say so when its assumptions do not fit?** A "no" to any of the three parts is a full result.

**What had been seen when this was written.** No line of the model existed and no catalogue had been scored for it. Known to the author: every result of ADR-0111 and ADR-0113, so the four practice worlds, *far* and the old blind world (§ 6). The two reviewers of § 14 did arithmetic on the committed scores of ADR-0113, which is where the figures quoted in § 8 come from. Processor times are from the committed rehearsal of ADR-0113. § 12 lists what was published.

## 2. The model

The rate of *recorded* events at time `t`, given the recorded events before it:

```
rate(t) = q(t) × [ μ + Σ over earlier events j of  f_j × k(m_j) × g(t − t_j ; c·10^(s·(m_j − 2.5)), p) ]
```

`μ` is the background, `k(m)` the mean number of direct aftershocks of an event of size `m` (`n` on average, growing as `exp(α·(m − 2.5))`), `g` the usual decay `((p−1)/c)(1 + u/c)^−p`. That is ETAS. Four things are added, and each can be switched off:

| Part | What it adds | Off means | Open point |
|---|---|---|---|
| **A, own productivity** | each event has a factor `f_j` on its aftershocks, unknown, with mean 1; every later wait updates what the model thinks it is | every `f_j` = 1 | 1 (*hidden*) |
| **B, delays grow with size** | `s`, the sixth number of `form-prior` | `s` = 0 | 1 (*clock*) |
| **C, missing events** | `q(t)`: the share of events large enough to be recorded at `t`. After a recorded event of size `M`, events below `M − G − 0.75·log10(days since)` are taken as missed | `q` = 1 | 1 (*missing*) |
| **D, doubt** | 5 % of what it believes beforehand is kept for "none of the numbers I was told": a second copy of the model whose six numbers come from one very wide law | no second copy | 2 and 3 |

With A, B, C and D off the model **is** `etas-prior` of ADR-0113, to the last digit (check K1). With only B on it is `form-prior`.

**What it is told**, and no more than the network of ADR-0113 was ([its plan § 3](../_pretrained-network/plan.md)):

- the six numbers: the prior of `form-prior`, from the committed file `etas_prior.json`, unchanged (with B off, that of `etas-prior`). It was made from 300 laws of that range, for models without A and C; it is not made again, so that the new model is told exactly what the old ones were. With A and C on it is a little too wide;
- part A: in half of the laws every factor is 1; in the rest the factors scatter, the standard deviation of their logarithm being 0.42, 0.66, 0.90, 1.14 or 1.38 with equal chance (the middles of five equal parts of the range 0.3 to 1.5). The factors are taken as gamma numbers with the same variance. This is the grid of [the reviewer's fifth model](../../docs/evidence/pretrained_fifth_model.py), unchanged;
- part C: in half of the laws nothing is missed; in the rest `G` is 3.05, 3.15, … or 4.45 with equal chance (the middles of fifteen equal parts of the range 3 to 4.5). So the `G` of *missing*, 3.5, is not on the grid;
- part D: the wide law is one Gaussian. For the five numbers of ETAS its centre and standard deviations are the middle and a quarter of the width of the box in which `etas_prior.py` searches (`LOWEST`, `HIGHEST`); for `s` the centre is 0, no growth, with a quarter of that box's width. It knows the parts and not the range of the numbers. **It is not told nothing:** the box was drawn around the told range and its middle lies inside it.

**The forecast** is the Bayes one, as for `etas-prior`: the density of the next wait averaged over everything the model still holds possible, and it goes on reading through the test. Two shortcuts are known beforehand. The factors of different events are followed as if they were independent (the usual approximation, as in the fifth model). And the model does not know the missed events, so it takes them to have no aftershocks of their own; what they set off is credited to recorded events.

**What may still be settled before the freeze, and how.** Only these, each from the values named: how many draws of the law are kept where A is on (12, 16, 24, 32); for how many of the latest events a factor of its own is followed before it is frozen (32, 64, 128, all); how many values of `G` are followed at once (the most probable, two, all still possible); when the draws are made anew (their worth under a quarter, a third or a half of their number); how many recent parents are treated exactly within one forecast (4, 8, 16, all).
**The only criterion is agreement with the same model at its dearest setting**: the cheapest setting whose mean score lies within 0.0005 of it on 40 catalogues of the told range at 125, 500 and 2,000 events (purpose 0 of § 7). The program that settles this prints differences between settings of this one model, and its distance from the truth, which is a limit and no rival. **No gain over any rival is looked at before the judged run.** Every setting tried is reported.

## 3. The warning

**One number, from the training events alone: the model's own probability, after reading them, that the six numbers came from the wide law of D and not from what it was told.**

- **Threshold:** for each size, the value that 5 % of 300 catalogues drawn from the told range exceed (purpose 1). The five thresholds are committed with the freeze. **The false-alarm rate is thereby set to 5 % on average over the told range.** In any one law it will differ, so the rate is printed for each world told right and each size, and in *home* split by which parts a law has and by whether any number lies in the outer tenth of its range. The number depends on how wide the wide law is, which is why its threshold is set by trial and it is not read as a probability.
- **What the model does when it goes off:** it says so, drops what it was told, and answers as `etas-wide` (§ 4): ETAS with no more than the wide law, fitted to this catalogue. This is the entrant **`told`**, the one that is judged.
- **`told-soft`** is the same model without the switch: it only shifts weight to its wide copy as the evidence grows. It is scored on every catalogue, so the worth of the switch is the difference of the two.

**Silent when it should warn.** Never pooled over worlds, always as "silent in x of y" with an exact 95 % interval:

1. **By world and size**, for the six worlds outside the range (§ 6), beside the loss of `told-soft` in that cell. *Near* and *far* are labelled "outside in the numbers the warning looks at"; the worlds wrong in kind stand apart. *Clock* has a line of its own, "outside in one number".
2. **Among damaged catalogues.** A catalogue is damaged if `told-soft` scored more than 0.01 below the better of `etas` and `etas-wide` on it. Given: silent among the damaged, for worlds told right and told wrong apart, beside the warning rate among the other catalogues of the same cells. Under 20 damaged catalogues: "too few to say". Such a count selects on a noisy score of 500 events, and much of what it selects is bad luck; this is said with it.
3. **By cell:** in each cell where `told-soft` does harm against `etas` or `etas-wide` (§ 8), or has a mean more than 0.003 below either, the share warned.

**Not shown to warn:** a world whose warning rate over all its sizes is not clearly above that of *home* (Fisher's exact test, one-sided p < 0.001). No "yes" is claimed for any world, only "warned in x of y".
**The false-alarm rate is checked once,** on all 360 judged catalogues of *home* together: 8 to 33 warnings is the range a correct threshold from 300 catalogues keeps to 19 times in 20. Outside it the warning is reported as miscalibrated.

The number looks only at whether the six numbers lie outside the range. A law that is wrong in kind moves it only if the ETAS that fits such a catalogue best lies outside the range. That is known beforehand and will be counted, not mended.

## 4. The rivals, all on the same catalogues

| Entrant | What it is |
|---|---|
| `etas` | ETAS fitted to the training events (ADR-0111), unchanged. Held still after training |
| **`etas-penalised`** | **fitted ETAS with a mild, generic penalty:** the most probable ETAS (five numbers) under the wide law and the training events; then held still, like `etas`. Its strength is the wide law's standard deviations times 1, 1/2 or 1/4, whichever scores highest on 60 catalogues of the told range at 125 and 500 events (purpose 0); all three are reported. That choice looks at the told range, which favours this rival |
| **`etas-wide`** | ETAS (five numbers) under the wide law, averaged over and reading on through the test, exactly as `etas-prior` does. Told only the search box |
| **`told-wide`** | **the model with A, B and C, its six numbers from the wide law only.** It is the wide copy of part D, scored alone. So `told` less `told-wide` is what being told the range of the numbers is worth, and `told-wide` less `etas-wide` what having the parts is worth |
| `etas-prior`, `form-prior`, `adaptive-prior`, `reacting-prior` | the four plain models told beforehand of ADR-0113, unchanged |
| the fifth plain model | the reviewer's program of ADR-0113, unchanged in what it calculates: 16 draws of the law, never made anew |
| `pretrained` | the network of ADR-0113, weights unchanged |
| `adaptive` | the simple adapting model C2 on fitted ETAS (ADR-0101, ADR-0111) |
| `etas-best`, truth, `centre` | limits: the best ETAS for a world and size (from 100 catalogues used for nothing else), the true law told all it alone knows, and the fixed middle law that reads nothing |
| **`told`**, `told-soft` | the model, with and without the switch of § 3 |
| `told` without D | the told copy of part D alone; from the same run |
| `told-still` | `told-soft` with what it learned about the law held still after training (the factors of single events go on being followed, as the network's reacting part did in ADR-0113). At 125 and 250 events, first 40 catalogues of a cell in the worlds told right. It shows how much of a gain is reading 500 more events |
| `told` without A, without B, without C, without B and C | each part's worth: `told-soft` less the same with that off. At 125, 500 and 2,000 events on the first 40 catalogues of a cell in the worlds told right and the first 30 elsewhere, or all if there are fewer. "Without B and C" only in *home*, *clock* and *missing*: B and C can stand in for each other (§ 12), and leaving out one at a time would then show nothing for either |

Every model that was told anything was told the same range. `etas` and `adaptive` were told nothing; the three with the wide law were told the box. `etas`, `etas-penalised` and `centre` do not read on through the test; all others do.

## 5. Sizes and score

**Sizes:** 125, 250, 500, 1,000 and 2,000 training events. **Score:** ADR-0111's, through its own code: mean log density of each of the next 500 waits, nats an event; 0.01 is about 1 % more probability for each event. Not comparable with any score from real earthquakes.

**Catalogues in a cell** (a world at a size):

| Worlds | 125 | 250 | 500 | 1,000 | 2,000 |
|---|---|---|---|---|---|
| *home* | 100 | 100 | 100 | 30 | 30 |
| the four practice worlds | 60 | 60 | 60 | 30 | 30 |
| the three wrong worlds and the three sealed worlds | 50 | 50 | 50 | 30 | 30 |

More where events are few, because that is the question. 2,580 catalogues in all. **A cell with fewer than 30 catalogues gets figures and no verdict.**

## 6. The worlds

**Told right**

| World | What is true |
|---|---|
| *home* | each catalogue has a law of its own drawn from the told range. **Here the model is right by construction**, so doing well is a check that it works and not news. No best ETAS exists for it; the truth is known where nothing is missed |
| *nothing*, *hidden*, *missing* | ADR-0111's, drawn by its code from new seeds. *Nothing* and *missing* lie inside the range; *hidden* has the kind but not the form (two values, not a smooth spread). In *nothing* ETAS is true and only its fit is poor |
| *clock* | ADR-0111's. **Outside in one number** (`s` = 1.5, told 0 to 1; longest delay 1 day). Counted with the worlds told right in answer 1, and apart for the warning |

The range was written by people who knew these four, and two lie near its middle.

**Told wrong**

| World | Wrong | What is true |
|---|---|---|
| *near* | by a little | ETAS with three numbers just outside: `α` = 0.55 (told 0.7 to 2.0), `c` = 0.15 day (0.001 to 0.1), `p` = 1.5 (1.05 to 1.45); background 0.2 and 0.6 aftershocks an event are inside. Each is outside by about a tenth of its range |
| *far* | by a lot | ADR-0113's: ETAS with `α` = 0.3, `c` = 0.5 day, `p` = 1.8 |
| *blind* | in kind | ADR-0113's opened blind world: events below magnitude 3.5 have no aftershocks at all |

**These three were known to the author when the 5 % of part D and the wide law were fixed.** The sealed worlds were not, and have a line of their own in every answer.

**Sealed.** Three worlds written by an agent that designs no model. It works in an empty folder outside the repository, is told nothing of § 2 to § 4 and § 8, and gets [`sealed-brief.md`](sealed-brief.md), committed with this plan word for word: the told range, the contract of a world, and the order *one law wrong by a little, one by a lot, one in kind; the one wrong in kind must be something the range never mentions*.
Each file states under its hash which of the three it is and in which numbers it lies outside; that label decides how it is counted, and nothing is re-labelled after opening. Each law leaves its background rate to be multiplied by a factor between 0.8 and 1.25 that is worked out from the hash of the freeze commit, so nobody knows the exact law before the freeze.
The author checks each law at both ends of that factor: the integrals of the true rate are exponential; no wait reaches 1,000 days; 2,500 events are drawn in under a second; where the law is wrong in kind the truth beats the best ETAS by 0.01 to 0.3 nats an event. It encrypts the three files, deletes the plain ones and reports only the sha256 of each plain and each encrypted file, "checks passed", how many laws it tried and what it read.
**The hashes and the encrypted files are committed and pushed before any code of the model.** The pass phrase lies in a file on this Mac that nobody opens before the freeze is pushed. Sealed by instruction and by the order on the server, not by a lock. Its author is the same kind of AI model as the designer.
A sealed world that fails its check after opening (K6) is dropped and reported as dropped; the others stand. None is mended or replaced.

The six worlds outside the range, for § 3 and answer 2: *near*, *far*, *blind* and the three sealed ones.

## 7. Seeds

`default_rng([20270801, purpose, world, n, index])`, always five numbers; no seed is shared with ADR-0111 (20270601) or ADR-0113 (20270701). Purposes: 0 design, 1 the thresholds of the warning, 2 checks, 3 best ETAS of the new worlds, 4 rehearsal of the time, **5 judging**. The runner refuses purpose 5 until the freeze and the amendment of § 10 are in the history of a clean tree.

## 8. What counts

All comparisons are between two entrants on the same catalogues: one difference a catalogue. **95 % limits are one-sided**, as in ADR-0113.

ADR-0113 showed that a few terrible fits of ETAS carry mean gains; the reviewers showed on its scores that they also spoil tests of the mean (with 80 catalogues `etas-prior` would not have been "clearly above" fitted ETAS in one size of three in every practice world, while ahead in 61 to 73 of 80). So:

- **The clipped mean.** For tests and limits each catalogue's difference is clipped to ±0.1. The unclipped mean and the median are always printed beside it.
- **Clearly above (below)** is ADR-0111's rule on the clipped differences: one-sided p < 0.001 by the paired t test and by the studentised bootstrap. If the two disagree, "unclear".
- **Typical catalogue:** the share of catalogues in which the first entrant is ahead, with a sign test both ways (one-sided p < 0.001). Exact ties are left out and counted.
- **Deep losses:** at least two catalogues, and 2 % of the cell, more than 0.1 below (unclipped). Also asked over the five sizes of a world together. A cell without them reads "none seen; deep losses in up to x % not excluded".

**One verdict a comparison, the first that applies:**

| Verdict | Rule |
|---|---|
| **Harm** | deep losses, **or** clearly below with an unclipped mean under −0.003 |
| **Better** | clearly above, **and** ahead in the typical catalogue, **and** an unclipped mean above 0 |
| **A clear small loss** | clearly below, mean not under −0.003. Listed; it is not harm |
| **Better in the mean only**, or **ahead in the typical catalogue only** | one of the two legs of "better" |
| **Not settled** | none of these. "Unclear" is not settled, and blocks a "yes" |

**Level** is printed beside any verdict when both 95 % limits of the clipped mean lie within ±0.003 (a third of a per cent of probability an event; the leads discussed in ADR-0113 were 0.003 to 0.006).
Where `told` answered as `etas-wide` in more than half of a cell, its comparison with `etas-wide` reads "answered as `etas-wide` in x of y" in place of a verdict, and the verdict of `told-soft` is given. The share of catalogues so answered is printed in every cell.
A failed answer is scored as `etas` and as the worst of its cell, and a verdict must hold both ways (ADR-0113's rule). ADR-0111's refusal rule against the truth is applied to every entrant; what it refuses is held back as a leak.

**Smallest mean gain that would be seen** in 80 % of runs, as a share of the scatter between catalogues: 0.40, 0.53, 0.58 and 0.78 for 100, 60, 50 and 30 catalogues; and "better" also needs 66 of 100, 43 of 60, 37 of 50 or 24 of 30 ahead. In ADR-0113 the scatter of `etas-prior` less `etas` was 0.024 to 0.108 at 125 events (0.56 in *blind*) and 0.001 to 0.012 from 1,000 (0.04 to 0.15 in *blind*), before clipping; between two told models it was some ten times smaller. Each judged cell prints its own figure.
Some 2,000 tests, strongly tied to each other: a few wrong "clearly" are to be expected. One that stands alone among its neighbours is called that.

**The three answers, by these rules**

1. ***Stronger than fitted ETAS when events are few, when told right?*** The fifteen cells are *home*, *nothing*, *clock*, *hidden* and *missing* at 125, 250 and 500 events. **"Yes, up to n events"** for the largest n such that at every size up to n `told` is **better** than `etas` and than `etas-penalised` in *home*, provided it does no **harm** against either in any of the fifteen. If not at 125: "not found in what was tried", with the smallest gain that cell could show. A "yes" in *home* is expected; the same sentence therefore gives:
   - the verdict in *nothing*, where ETAS is true and only its fit is poor, and in the sealed worlds;
   - **`told` less the best earlier told model** of the cell (of `etas-prior`, `form-prior`, `adaptive-prior`, `reacting-prior`, the fifth). If `told` is not better than it in *home*, the answer reads "yes, but models we already had do it";
   - what was told: `told` less `told-wide` (the numbers), `told-wide` less `etas-wide` (the parts), and `told-soft` less `told-still` (reading on);
   - `told` less `etas-wide`. "No more than averaging and reading on" is said only if that is level at the three sizes; else "not shown to be more; up to x not excluded".
2. ***Loses nothing that matters when told wrong?*** Thirty cells: the six worlds outside the range at five sizes, each against `etas` **and** against `etas-wide`. For the lower limit only, gains are capped at +0.1 and losses are not capped. A cell is
   - **"nothing that matters"**: no harm, and the lower 95 % limit above −0.003;
   - **"a loss that matters"**: harm;
   - **"not settled: a loss of up to x not excluded"**: otherwise.

   **"Yes"** if every cell is the first against both; **"no"** if any is the second; else "not settled in k cells". If it holds against `etas` only: "nothing against a poorly fitted ETAS, but a loss of x against one that was told only the box and reads on". Where the switch answered for more than half of a cell, the outcome of `told-soft` counts. The three sealed worlds are given on a line of their own. In *near* and *far*, where the best ETAS is the truth, the distance to it is given.
3. ***Says so?*** The counts of § 3. No pass mark for a "yes": nobody knows what rate is tolerable. The floor "not shown to warn" is fixed there. Also given, as description: what the switch was worth by world (`told` less `told-soft`), with the number of catalogues it acted on.

**Did any model beat it?** For every rival, three counts of cells: `told` better, `told` harmed or clearly below, not settled; and the largest lead of the rival that is not excluded (95 % limit). The words are "not found to be beaten in N cells", never "unbeaten". **A part's worth** is given as clipped mean, median and share ahead, with the smallest worth that cell could show beside every "none seen".

**What the first page may say.** If `told` wins everywhere: *"On made-up catalogues from the range it was told, this model scored X above fitted ETAS with 125 events to start from, of which Y came from reading on and Z from being told the numbers; in six laws outside the range no loss above 0.003 was found, and the warning stayed silent in K of N."* **Not to be used:** "a better baseline"; "safe when told wrong"; "it knows when it is wrong"; "needs fewer earthquakes" without "if the range is right". A made-up range that holds the truth says nothing about how often a range chosen for a real region would.

## 9. Checks with known answers, before the freeze

| Check | Passes if |
|---|---|
| K1 nesting | with A to D off, the model's rates equal `etas-prior`'s within 10⁻⁹ of the rate on 20 catalogues at each of 125, 500 and 2,000 events; with only B on, `form-prior`'s |
| K2 its own intervals | on 100 catalogues a size (125, 500, 2,000) drawn from the model's own prior with D off (missed events having no aftershocks, as the model takes it): the share of waits below the model's 2.5 % point and the share above its 97.5 % point are each within 0.5 point of 2.5 %, and those below its 25 % and above its 75 % point within 1 point of 25 %, or within 3 standard errors if that is wider. And for each of the six numbers the folded rank \|2r − 1\| of the truth in its posterior, pooled over the sizes, has mean 1/2 within 3 errors (a posterior too narrow or too wide by a quarter would show); the class of scatter and `G` get randomised ranks |
| K3 a second calculation | with A on and C, D off, on the same draws of the law, the model's score agrees with the fifth model's program, which was written by somebody else and sums over every pair of events, within 0.001 nats an event on 20 catalogues at 125 and 500 events |
| K4 the missing part | on catalogues drawn from a law that misses events as part C says (true numbers given, so nothing is fitted), the integrals of the model's rate over the waits are exponential (p > 0.001) with mean 1 within 3 errors |
| K5 nothing carried over | changing later events changes no earlier answer; five catalogues scored in order, in reverse and each in a fresh program give the same answers to the bit |
| K6 the new worlds | *near* now, the sealed worlds after opening: the true law's integrals are exponential (p > 0.001), mean 1 within 3 errors |
| K7 the warning is not dead | on 100 catalogues whose five numbers are drawn from the wide law itself, it goes off in at least half at 2,000 events; the rate at 500 is reported. (That it goes off in about 5 % on the told range holds by construction and is not a check) |
| K8 the generic rivals are no straw men | on 100 plain ETAS laws of the range: at 2,000 events neither `etas-penalised` nor `etas-wide` is clearly below `etas`; and at 125 and 250 events `etas-penalised` is clearly above `etas`. If the second fails, the page says that no useful generic penalty was found. The same figures on laws drawn from the wide law are reported |

A check that fails is mended before the freeze, with new seeds, and both tries are reported; if it cannot be mended it stands as failed on the first page. K6 for the sealed worlds comes after the freeze and can only drop a world.

## 10. Order, so that nothing leaks

1. This plan and the sealed brief, attacked by two agents (§ 14), committed and pushed. 2. The sealed hashes and encrypted files, pushed. 3. The model's code; its settings by § 2's rule on purpose 0 only. 4. An agent that wrote none of it attacks the code; checks K1 to K8.
5. **Freeze, pushed:** one hash over the model's code, the prior file, the thresholds and everything they stand on; one over the code that feeds and scores. 6. The sealed files are opened and committed; K6; best ETAS of *near* and the sealed worlds.
7. Rehearsal on purpose 4: **processor times only**, no mean, sign or share. 8. One amendment, which may only cut from the list of § 11. 9. The judged run, once. 10. Verdicts by the program, in the words of § 8.

After step 5 a fault in the model is reported, not mended. What is added after the result is labelled so.

## 11. Time and stopping

One process at a time, lowest priority, one thread, under 1.5 GB. **Ceiling: 4 processor hours in all**: design and checks about 0.9, the sealed worlds' author 0.1, rehearsal 0.1, judged run 2.3, reviewers 0.5. Every run goes through one wrapper that writes its processor seconds to a ledger.
The judged run goes index by index over all cells, in pieces that can be taken up again, so that a run cut short is smaller and not lopsided. It stops by itself at 2.4 processor hours and is then reported as cut short; cells it leaves under 30 catalogues get no verdict, and answers 1 and 2 say how many cells were left out.

**If the rehearsal says it does not fit, cut in this order and no other.** First the rivals that enter no answer, then the switched-off runs, then catalogues:

1. the fifth plain model runs at 125, 250 and 500 events only;
2. `adaptive-prior` is dropped;
3. the switched-off runs and `told-still` on the first 30 catalogues of a cell, then on 20;
4. the switched-off runs at 125 and 500 events only;
5. 125, 250 and 500 events: *home* 80, the practice worlds 50, the others 40;
6. 1,000 and 2,000 events in the wrong and the sealed worlds are left out, and answer 2 then speaks of eighteen cells.

No world, rule or rival other than these is cut. There is one judged run and no second look.

## 12. What is published, and what this reuses

A short search, not a review; "claim only" means no independent replication was found in it.

- **Being told beforehand.** The three ingredients of [Page et al. 2016](https://doi.org/10.1785/0120160073) for aftershock forecasts are nearly this model's: a prior by tectonic region, catalogue incompleteness that depends on time, and productivity that differs between sequences. It is for the Reasenberg-Jones law and not ETAS, updates productivity only, and is what the USGS forecasts use (claim only; in operational use). [Omi et al. 2015](https://doi.org/10.1002/2014JB011456) found that averaging ETAS forecasts over plausible parameters beat the single best fit, with a day of data (claim only). **Reused: the prior, and the averaging.**
- **Missing events (part C).** The curve of the told range is the form of [Helmstetter, Kagan & Jackson 2006](https://doi.org/10.1785/0120050067), who give `M − 4.5 − 0.75 log10(days)` for California (read in a later paper of overlapping authors, not in the original). ETAS that allows for it: [Omi et al. 2014](https://doi.org/10.1002/2013GL058958), [Hainzl 2022](https://doi.org/10.1785/0120210146), [Mizrahi et al. 2021](https://doi.org/10.1029/2021JB022379) (each claim only). **Reused: the curve, and thinning the rate by it.**
- **Own productivity (part A).** Measured: direct aftershock counts at one magnitude scatter about as much as their mean ([Marsan & Helmstetter 2017](https://doi.org/10.1002/2016JB013807), claim only). [Lin 2011](https://doi.org/10.1016/j.csda.2010.09.031) put a gamma factor on the whole rate, not on each parent's aftershocks. **Not found:** a forecast test of a factor for each parent. The fifth model of ADR-0113 is the nearest, and part A is that model.
- **Delays that grow with size (part B)** are disputed for real earthquakes: [Shcherbakov et al. 2004](https://doi.org/10.1029/2004GL019808) reported them, and [Hainzl 2016](https://doi.org/10.1002/2016JB013319) attributes most of the effect to missing events. **So B and C can imitate each other**, and a gain of one may be the other's. The run without both is there to show it.
- **Doubt (part D)** is the robust mixture prior of clinical statistics ([Schmidli et al. 2014](https://doi.org/10.1111/biom.12242)): an informative part and a vague one, so that the data can overrule the first. Checks for conflict between prior and data: [Evans & Moshonov 2006](https://doi.org/10.1214/06-BA129). **Not found:** its use for ETAS, or the vague part's weight used as a warning.
- **Not found:** a measurement of what a wrong informative prior costs an ETAS forecast, nor a hierarchical ETAS scored against an unpooled one with few events in a reviewed journal.

## 13. What a good result would and would not say

It would say how one plain model, told a range of made-up laws, scores against fitted ETAS on made-up catalogues in or near that range, how much of that is being told, and how far its warning can be relied on there. **It would not say that real earthquakes lie in or near any range**, nor set a range for any region, nor make this model a baseline: those need a registration, a person who knows the field and the owner's yes. The worlds lack a map, depth, magnitude errors, a changing background and all that nobody has thought of. Every file made here says SYNTHETIC. No real run is proposed.

Code, added and not changed: `src/rupture/pipelines/told_{model,worlds,run}.py`; perhaps one built-in name of `rupture practice score`. No gate, dependency or CI job.

## 14. Two attacks before this was committed

One agent attacked the statistics, one looked for a comparison built to be won. Each did arithmetic on the committed scores of ADR-0113 and ran no model. **All 24 findings were taken.** What they changed:

- **The rules would have given wrong answers.** On ADR-0113's own scores the earlier told models failed the first draft's "better" in every practice world and "nothing that matters" in *blind* about half the time, while gaining: one terrible fit of ETAS widens the error as fast as it raises the mean. Hence the clipped mean, the cap on gains in answer 2, "yes, up to n events", and one ordered table of verdicts in which a clear loss under 0.003 is not harm.
- ***Home* is the model's own prior**, so a "yes" there was close to certain and not news. Answer 1 now carries the verdict in *nothing* and the sealed worlds and the lead over the best earlier told model, and says "when told right".
- **A rival was missing: `told-wide`**, the parts without the range. Without it a gain from a richer formula would have been credited to being told. ADR-0113 made that kind of mistake once.
- **Reading on.** `told` reads 500 more events while fitted ETAS stands still: `told-still` was added.
- **Answer 2 was judged against the weak opponent only**; now against `etas-wide` as well, with the sealed worlds apart. Where the switch makes `told` the same as its rival, that is said and `told-soft` is judged.
- **The warning:** counts are never pooled; "damaged" is measured against the better of two rivals; *clock* stands apart; "5 %" is an average over the range, with the rate in each world beside it; a floor for "not shown to warn"; one band for the check, worked out for the counts; and a check that can fail (K7 on laws of the wide law).
- **The generic rivals:** five numbers, a strength chosen in their favour, and a K8 that asks the penalty to help. The wide law is said to know the box.
- **The sealed worlds:** the brief is committed word for word without examples that name the model's parts; the label is under the hash; no re-labelling; the author works outside the repository; the encrypted files are committed; one number of each law depends on the freeze commit.
- **Design freedom** is a closed list with one criterion, agreement with the dearest setting, and no look at any rival.
- K2 now tests each tail and the width of the posterior; the cut list takes rivals that enter no answer first; cells under 30 catalogues get no verdict; "without B and C" was added; the power figures use the t law; the allowed first-page sentence and the over-claims are written down.

Catalogue counts were lowered from the first draft (80 and 60 a cell to 60 and 50, and 400 to 300 for the thresholds) to pay for `told-wide`, `told-still` and the second copy of part D.
