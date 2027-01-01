# Practice worlds: could a learned model find something beyond ETAS, if it were there?

**SYNTHETIC catalogues only. No earthquake row was read, fitted or scored, and nothing is registered.** To score a model of your own, go to [§ 2](#2-score-a-model-of-your-own). [Plan](../experiments/_practice-worlds/plan.md), committed before the code.

## 1. One page for the owner

The experiment has not been judged yet. This page will hold its result.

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
