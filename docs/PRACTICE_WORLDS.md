# Practice worlds: could a learned model find something beyond ETAS, if it were there?

**SYNTHETIC catalogues only. No earthquake row was read, fitted or scored, and nothing is registered.** To score a model of your own, go to [§ 2](#2-score-a-model-of-your-own). Written 2027-01-01 with [ADR-0111](adr/0111-practice-worlds.md), accepted 2027-01-02. [Plan](../experiments/_practice-worlds/plan.md), committed before the code; [the one amendment](../experiments/_practice-worlds/amendment-sizes.md), before the judged run; [evidence](evidence/practice_worlds.json).

## 1. One page for the owner

**The question.** No learned model has beaten ETAS, the standard aftershock model, in this project. Is that because there is nothing more to find, or because our tools could not find it? On real earthquakes nobody can tell. So we made catalogues in which we had hidden something, and looked.

**The answer, on made-up catalogues and in time only: it found one planted pattern and missed the other.** The model is the repository's own neural network, without its map. Every size below was judged on 200 catalogues, 100,000 test events in all.

| What we planted in the made-up catalogues | What the network did |
|---|---|
| **Nothing:** ETAS is exactly right | **No false gain** at any size. It scored slightly below fitted ETAS, by 0.001 to 0.003 |
| **Planted pattern 1** (invented): in these catalogues, the larger an event, the later its aftershocks start | **Planted pattern found from 250 training events on**, not at 125. It got a fifth of what was there at 250 events, two thirds at 1,000 and about 85 % from 4,000 |
| **Planted pattern 2:** in these catalogues, some events have seven times as many aftershocks as others of the same size, and nobody is told which | **Not found at any size up to 8,000 training events.** A much simpler model that adapts as it goes found a quarter to a third of what can be found, from 2,000 events |
| **Small events missing** just after large ones, nothing else to find | **No false pattern** |

**How much data would one catalogue need?** With 1,000 events to learn from, about 900 later ones, at least, to show a gain over the best ETAS. But nobody with one real catalogue has that best ETAS; over the ETAS fitted to the same events, it takes about 700, and such a gain can also come from that fit being poor. With 250 events to learn from, **no number of later events is enough**: in about three catalogues of ten the network was no better than the best ETAS. "Found from 250" is true of the average of 200 fits, not of any one.

**What it means**

- **A model finds only what its form can express.** The network treats all events of one size alike, so it has no way to say that one of them is unusually productive, and more data would not change that. That can be read from its code; the run confirmed it. The simple adapting model is blind to the first pattern in the same way. "The network found nothing" therefore says little about what is there.
- **Its one success depends on where we put the pattern.** We chose a strong pattern (knowing it fully is worth 0.03 nats an event, about 3 % more probability given to each) of a kind the network can express, with delays on the time scales built into it. Trial runs had shown it being found before the plan was written. So this was a check that tool and network work, not a blind test.
  Afterwards we moved the same pattern in time: with all delays ten times shorter there is more to find, and the network did not find it with 250 or 1,000 events; with delays three or ten times longer it needed more than 250 (§ 3).
- **Two traps showed up.** With 125 events the network scored clearly above the ETAS fitted to the same events, and had found nothing: the best ETAS we could fit for that world was better still. And a network allowed to see the test events looked better than fitted ETAS where there was nothing to find, at sizes up to 4,000 events; our check for leaks noticed it only up to 250.

**What it does not mean.** *These are made-up catalogues. This says how a method behaves. It says nothing about real earthquakes or whether they can be predicted.* Nothing here shows that real earthquakes hold either pattern.

**A newcomer can now score a model in about ten minutes**, with one command and no data. An AI agent that had read only our README and CONTRIBUTING had its own model scored 6 minutes after it started, on this Mac with the Python packages already downloaded. No person has tried it yet.

**What you have to decide**

1. **Accept ADR-0111?** It keeps the tool as an optional first step for newcomers, not a gate. We advise yes. **Decided 2027-01-02: yes.**
2. **Should a learned model first show here that it can find a planted pattern of the kind it claims, before it asks for a test on real earthquakes?** We advise yes, as a habit and not a rule. The ten-minute run is enough for a pattern as strong as the first. A gain like the adapting model's in the second needed 200 catalogues: with 10 catalogues and 1,000 events it would have shown in about one run of eight. **Decided 2027-01-02: yes.**

Nothing breaks if you do not answer.

## 2. Score a model of your own

```bash
git clone https://github.com/dizzy1900/rupture && cd rupture
make setup                                         # about 1.5 GB of Python packages, once
uv run rupture practice example > my_model.py      # about 30 lines; change them
uv run rupture practice score my_model.py:MyModel
```

The last command draws 10 catalogues in each of four worlds, fits your model on 1,000 events of each and scores it on the next 500, one at a time. It starts no new catalogue after 8 minutes, once each world has two. It reads no data and has no option for any.

**What a model sees.** An event is a time and a magnitude; there are no places. Times are in days from 0, rates in events a day, and magnitudes start at 2.5. A model is a class with two methods:

| Method | Called | Gives back |
|---|---|---|
| `fit(times, magnitudes)` | once a catalogue, with the training events | nothing |
| `rates(times, magnitudes, edges)` | before each test event, with everything up to now, which is `times[-1]` | 160 numbers: the mean rate you expect from `edges[i]` to `edges[i + 1]` days from now, as long as nothing comes before |

A new object is made for each catalogue. It may keep what it learns between calls. The slots run from 0 to 1,000 days, 20 to a factor of ten in time. Every rate must be above 0 where an event can come.

**The score** of one event is `log(rate in the slot where it came) − (rate added up over the wait)`, in nats: the log density you gave to that wait. 0.01 nats is about 1 % more probability given to each event that came. The program does the adding, so a wrong integral cannot help you.
To train on the same score, `waits_in_slots(waits)` in `rupture.pipelines.practice_worlds` returns two arrays, one row a wait: the days spent in each slot, and the number of the slot it ended in. `more_catalogues(world, training, index)` draws more catalogues to train on, which are never scored.

**How to read the table.** All but the last column are scores less that of ETAS fitted to the same training events.

| Column | What it is |
|---|---|
| your model | above 0 is better than that fit, which has only these events to learn from |
| best ETAS | the one ETAS that does best in this world at this size |
| ceiling | the true law. Nothing beats it on average. In *hidden* and *missing* it is told what no catalogue shows, so it is out of reach |
| you − best ETAS | **whether you found something ETAS cannot say.** Above fitted ETAS but not above this one means only that your model suffered less from having few events |
| ± | one standard error over the catalogues. With 10 of them, a single bad fit can halve a mean, so look at `--out` before you believe a small difference |

| World | What is true | What can be found |
|---|---|---|
| *nothing* | ETAS | nothing. A model clearly above "best ETAS" here has a fault |
| *clock* | the larger an event, the later its aftershocks start | much of it, from the catalogue alone |
| *hidden* | one event in four has seven times the aftershocks of the others | about a fifth of the gap to the ceiling, by watching how a sequence goes |
| *missing* | ETAS, but small events soon after large ones go unrecorded | not studied; the danger is to take the gap for a pattern |

**You have now read what is hidden in each world.** A model built from this table shows that the pattern can be fitted, not that your method would have found it.

**What is refused.** A model clearly above the ceiling has seen what it should not have, and is refused. The line "leak check" says how large a leak would have to be: how far your model lies below the bar, which is three to four standard errors above the ceiling. Where that is more than the ceiling itself, the check is blind, and it always is in *hidden*.

**The last word.** The public seeds are always the same, so a model improved by looking at their table fits them. `--fresh` draws catalogues nobody has seen and prints a number; `--repeat NUMBER` draws the same ones again.

`uv run rupture practice score learned` scores the repository's own network, and `adaptive` a simple model that adapts. `--help` lists the other options.

## 3. Results

Each row: 200 catalogues, a new one each time, and 500 test events in each. Mean difference in practice score, nats an event, ± one standard error. "Found" needs the model clearly above **both** references, by two tests at p < 0.001. All the numbers are about the planted pattern and in time only.

### The network (`learned`)

| World | Training events | Above fitted ETAS | Above the best ETAS | Verdict | Share of what could be found | Test events one catalogue needs, at least: against the best ETAS | against its own fitted ETAS |
|---|---|---|---|---|---|---|---|
| *nothing* | 125 | −0.0013 ± 0.0022 | −0.0298 ± 0.0023 | no false gain | – | – | – |
| *nothing* | 250 | −0.0034 ± 0.0015 | −0.0179 ± 0.0013 | no false gain | – | – | – |
| *nothing* | 500 | −0.0033 ± 0.0006 | −0.0097 ± 0.0006 | no false gain | – | – | – |
| *nothing* | 1,000 | −0.0023 ± 0.0004 | −0.0052 ± 0.0004 | no false gain | – | – | – |
| *nothing* | 2,000 | −0.0021 ± 0.0003 | −0.0032 ± 0.0003 | no false gain | – | – | – |
| *nothing* | 4,000 | −0.0013 ± 0.0002 | −0.0022 ± 0.0002 | no false gain | – | – | – |
| *nothing* | 8,000 | −0.0016 ± 0.0002 | −0.0019 ± 0.0002 | no false gain | – | – | – |
| *clock* | 125 | +0.0113 ± 0.0021 | −0.0137 ± 0.0023 | not found: above the fitted ETAS, not clearly above the best | – | – | – |
| *clock* | 250 | +0.0187 ± 0.0014 | +0.0062 ± 0.0013 | **found** | 19 % | none is enough | none is enough |
| *clock* | 500 | +0.0247 ± 0.0012 | +0.0167 ± 0.0009 | **found** | 52 % | 1,800 | 1,800 |
| *clock* | 1,000 | +0.0253 ± 0.0008 | +0.0207 ± 0.0008 | **found** | 66 % | 870 | 710 |
| *clock* | 2,000 | +0.0281 ± 0.0008 | +0.0251 ± 0.0007 | **found** | 77 % | 500 | 450 |
| *clock* | 4,000 | +0.0299 ± 0.0009 | +0.0274 ± 0.0009 | **found** | 85 % | 590 | 560 |
| *clock* | 8,000 | +0.0300 ± 0.0010 | +0.0282 ± 0.0009 | **found** | 87 % | 640 | 620 |
| *hidden* | 125 | −0.0009 ± 0.0041 | −0.0469 ± 0.0053 | not found | – | – | – |
| *hidden* | 250 | −0.0022 ± 0.0012 | −0.0225 ± 0.0020 | not found | – | – | – |
| *hidden* | 500 | −0.0024 ± 0.0008 | −0.0130 ± 0.0014 | not found | – | – | – |
| *hidden* | 1,000 | −0.0020 ± 0.0004 | −0.0068 ± 0.0010 | not found | – | – | – |
| *hidden* | 2,000 | −0.0019 ± 0.0003 | −0.0047 ± 0.0009 | not found | – | – | – |
| *hidden* | 4,000 | −0.0012 ± 0.0003 | −0.0028 ± 0.0005 | not found | – | – | – |
| *hidden* | 8,000 | −0.0013 ± 0.0002 | −0.0020 ± 0.0003 | not found | – | – | – |
| *missing* | 125 | +0.0066 ± 0.0109 | −0.0375 ± 0.0065 | no false gain | – | – | – |
| *missing* | 250 | −0.0014 ± 0.0012 | −0.0181 ± 0.0018 | no false gain | – | – | – |
| *missing* | 500 | −0.0006 ± 0.0009 | −0.0088 ± 0.0022 | no false gain | – | – | – |
| *missing* | 1,000 | −0.0006 ± 0.0003 | −0.0055 ± 0.0008 | no false gain | – | – | – |
| *missing* | 2,000 | −0.0001 ± 0.0002 | −0.0025 ± 0.0004 | no false gain | – | – | – |
| *missing* | 4,000 | −0.0001 ± 0.0002 | −0.0009 ± 0.0003 | no false gain | – | – | – |
| *missing* | 8,000 | −0.0002 ± 0.0002 | −0.0010 ± 0.0002 | no false gain | – | – | – |

The share is of the distance between the best ETAS and the true law in *clock*, and between the best ETAS and a filter that knows the law in *hidden*. The last two columns are for 80 % power at the 5 % level. "None is enough": the two halves of one catalogue's test move together, so part of the scatter comes from the fit, and more test events do not remove it. No figure is given beyond 5,000, ten times what was tested.

In *hidden* the network is clearly below the best ETAS at every size: the upper 95 % limit of its gain is −0.038 at 125 events and −0.0014 at 8,000. The two starts of fitted ETAS ended more than 0.01 nats apart in 0 to 11 of 200 catalogues a cell. The skewness and the upper limit of every row are in the evidence file.

In *nothing* the network was ahead of fitted ETAS in 26 to 46 % of single catalogues. One catalogue proves little.

### The simple model that adapts (`adaptive`)

| World | Training events | Above fitted ETAS | Above the best ETAS | Verdict | Share of what could be found | Test events one catalogue needs, at least: against the best ETAS | against its own fitted ETAS |
|---|---|---|---|---|---|---|---|
| *clock* | 125 | +0.0003 ± 0.0003 | −0.0246 ± 0.0018 | not found | – | – | – |
| *clock* | 250 | +0.0005 ± 0.0003 | −0.0120 ± 0.0009 | not found | – | – | – |
| *clock* | 500 | −0.0001 ± 0.0002 | −0.0081 ± 0.0007 | not found | – | – | – |
| *clock* | 1,000 | +0.0002 ± 0.0001 | −0.0044 ± 0.0004 | not found | – | – | – |
| *clock* | 2,000 | +0.0001 ± 0.0001 | −0.0029 ± 0.0002 | not found | – | – | – |
| *clock* | 4,000 | +0.0003 ± 0.0002 | −0.0021 ± 0.0002 | not found | – | – | – |
| *clock* | 8,000 | +0.0005 ± 0.0002 | −0.0013 ± 0.0002 | not found | – | – | – |
| *hidden* | 125 | +0.0099 ± 0.0018 | −0.0361 ± 0.0079 | not found: above the fitted ETAS, not clearly above the best | – | – | – |
| *hidden* | 250 | +0.0096 ± 0.0016 | −0.0107 ± 0.0014 | not found: above the fitted ETAS, not clearly above the best | – | – | – |
| *hidden* | 500 | +0.0085 ± 0.0011 | −0.0020 ± 0.0013 | not found: above the fitted ETAS, not clearly above the best | – | – | – |
| *hidden* | 1,000 | +0.0074 ± 0.0008 | +0.0026 ± 0.0010 | not found: above the fitted ETAS, not clearly above the best | – | – | – |
| *hidden* | 2,000 | +0.0080 ± 0.0012 | +0.0052 ± 0.0008 | **found** | 25 % | over 5,000 | over 5,000 |
| *hidden* | 4,000 | +0.0079 ± 0.0008 | +0.0063 ± 0.0008 | **found** | 31 % | over 5,000 | over 5,000 |
| *hidden* | 8,000 | +0.0062 ± 0.0007 | +0.0055 ± 0.0007 | **found** | 30 % | over 5,000 | over 5,000 |

In *nothing* and *missing* it is never clearly above either reference. At 1,000 events in *hidden* it is +0.0026 above the best ETAS, p = 0.005 and 0.001: not enough by the rule. Its correction is clipped nowhere and it switched itself off in 113 to 139 of 200 catalogues of *nothing*.

### The same planted pattern at other times (after the result, not judged)

A reviewer saw that the network's time scales are fixed at 0.001, 0.01, 0.1, 1, 10 and 100 days, and that the planted delays run from 0.001 to 1 day. So every delay was multiplied by one factor, with 200 new catalogues and a new best ETAS each time ([program](evidence/practice_worlds_delays.py), [results](evidence/practice_worlds_delays.json)).

| Delays planted, days | Training events | To be found | Network above the best ETAS | Share |
|---|---|---|---|---|
| 0.0001 to 0.1 | 250 | 0.050 | −0.0071 ± 0.0013 | – |
| 0.0001 to 0.1 | 1,000 | 0.049 | +0.0016 ± 0.0011 | 3 % |
| 0.0003 to 0.3 | 250 | 0.043 | +0.0146 ± 0.0015 | 34 % |
| 0.0003 to 0.3 | 1,000 | 0.043 | +0.0271 ± 0.0009 | 64 % |
| **0.001 to 1, as judged** | 250 | 0.033 | +0.0062 ± 0.0013 | 19 % |
| **0.001 to 1, as judged** | 1,000 | 0.031 | +0.0207 ± 0.0008 | 66 % |
| 0.003 to 3 | 250 | 0.022 | −0.0015 ± 0.0011 | – |
| 0.003 to 3 | 1,000 | 0.022 | +0.0132 ± 0.0008 | 59 % |
| 0.01 to 10 | 250 | 0.013 | −0.0088 ± 0.0011 | – |
| 0.01 to 10 | 1,000 | 0.012 | +0.0031 ± 0.0006 | 27 % |

Found here means clearly above both references by the paired t test alone, p < 0.001. So the network finds the pattern at both sizes only as judged and with delays three times shorter. With longer delays it finds it at 1,000 events and not at 250. With delays ten times shorter it finds it at neither, though more is there to find. Larger sizes were not tried.

### The leak

`leaky` is the same network fitted on the test events too. Difference from fitted ETAS, and whether the tool refused it:

| Training events | 125 | 250 | 500 | 1,000 | 2,000 | 4,000 | 8,000 |
|---|---|---|---|---|---|---|---|
| *nothing*, honest | −0.001 | −0.003 | −0.003 | −0.002 | −0.002 | −0.001 | −0.002 |
| *nothing*, leaky | +0.035 refused | +0.020 refused | +0.009 | +0.005 | +0.002 | +0.001 | −0.001 |
| *clock*, honest | +0.011 | +0.019 | +0.025 | +0.025 | +0.028 | +0.030 | +0.030 |
| *clock*, leaky | +0.064 refused | +0.051 refused | +0.044 refused | +0.038 | +0.035 | +0.034 | +0.032 |

In *nothing* everything above 0 is false. The check sees only what rises above the true law. In *hidden* and *missing* it never saw the leak.

## 4. What was run

**The worlds.** Each begins empty on day 0: 0.2 background events a day, magnitudes from 2.5 with b = 1, and 0.7 direct aftershocks an event on average, whose rate falls as `(1 + t/c)^−1.2`. `c` is 0.01 days, except in *clock*, where it grows from 0.001 days at magnitude 2.5 to 1 day from magnitude 4.5. In *hidden* one event in four has 2.8 times the usual number of aftershocks and the others 0.4 times. In *missing* about 4 % of events go unrecorded. No map, no depth.

**The entrants.** *Fitted ETAS*: five numbers, by maximum likelihood on the training events, from two starts. *Best ETAS*: one for each world and size, fitted to the test stretches of 100 other catalogues. *The network*: the part in time of `NeuralKernelHawkes` ([CHALLENGER_NTPP](CHALLENGER_NTPP.md)), its own starting values, optimiser and stopping rule, one setting of its four chosen on 40 tuning catalogues. It has six fixed time scales, from 0.001 to 100 days, and a fixed `p` of 1.15. *The adapting model*: fitted ETAS whose aftershock rate is multiplied by how many were seen against how many were expected, comparator C2 of [FORECASTER_DESIGN](FORECASTER_DESIGN.md) § 4.3.

**What could be found, by two routes.** An agent that had not seen the tool calculated it with a program of its own ([program](evidence/practice_worlds_ceiling.py), [results](evidence/practice_worlds_ceiling.json)).

| | This tool | The other program |
|---|---|---|
| *nothing*: the true law over a constant rate | 0.787 ± 0.009 | 0.779 |
| *clock*: the true law over the best ETAS | 0.0322 ± 0.0004 | 0.0327 |
| *hidden*, 1,000 training events: a filter that knows the law, over the same law without factors | 0.022 ± 0.001 | 0.022 ± 0.001 |
| the same, for somebody told every factor | 0.100 ± 0.002 | 0.098 ± 0.001 |
| [ADR-0105](adr/0105-predictability-budget.md)'s world with a map: what the catalogue gives of the 0.098 ± 0.002 that knowing every factor is worth | | 0.0085 ± 0.0006, **about a tenth** |

The last row answers a question ADR-0105 left open: most of its 0.09 nats could not have been had from a catalogue by this filter.

**Cost.** The judged run took 1.15 processor hours, all 28 cells at full size; nothing was left out. It used the code of commit `f1aa07f`, whose hash is in the evidence. Small changes since (a type annotation, refusals of odd answers) alter that hash and no score: one index of all 28 cells repeated to the last digit after the first, and a reviewer's five cells agree.

## 5. Limits

- **We knew what was hidden.** Trial runs made while the worlds were being designed, and the 50 debugging catalogues, already showed the network finding the first pattern. The worlds, sizes and rules were fixed before any judged catalogue was drawn, but this was no blind test.
- **The best ETAS was made stronger before judging.** On the judged catalogues of *clock* the one first planned scores lower by 0.023 nats at 125 events, 0.012 at 1,000 and 0.004 at 8,000, so the change made "found" harder.
- **One network, one setting, two patterns, one strength each.** The 250 events and the shares hold for the delays we planted, not for every pattern of this kind (§ 3). Another network could find the second pattern if its form allowed it. That was not tried. "Not found" means not found by what was tried.
- **A pattern in time only.** Real catalogues have places, depths, changing completeness, magnitude errors and a changing background, and processes nobody has thought of.
- **How small a gain could be seen** differs by cell: 0.0004 to 0.015 nats by the [amendment](../experiments/_practice-worlds/amendment-sizes.md). The judged scatter was larger in places: in *missing* about four times at 125 events, three times at 500 and twice at 250. At 125 events only gains of 0.02 to 0.06 would have been seen in *hidden* and *missing*.
- **"Clearly" can be wrong by chance** in an estimated 0.1 to 0.3 of the 56 verdicts, and perhaps more: the judged differences were more skewed than those the estimate was made for. Of the patterns found, *clock* at 250 events is nearest the edge (p = 0.000003 and 0.0001). Two results on the other side are nearer (0.0011 and 0.0014, both `adaptive`); another random seed could call one of them unclear.
- The "best ETAS" has seen the kind of stretch it is scored on, which no fitted model has. That makes "found" harder, not easier.
- One mark failed once by a fault in the check, and the reference was changed before judging; the amendment says how.
- No seismologist or statistician has read this. The review was by AI agents.
