# Practice worlds: could a learned model find something beyond ETAS, if it were there?

**SYNTHETIC catalogues only. No earthquake row was read, fitted or scored, and nothing is registered.** [Plan](../experiments/_practice-worlds/plan.md), committed before the code.

## 1. One page for the owner

The experiment has not been judged yet. This page will hold its result.

## 2. Score a model of your own

```bash
git clone https://github.com/dizzy1900/rupture && cd rupture
uv sync
uv run rupture practice example > my_model.py
uv run rupture practice score my_model.py:MyModel
```

The last command draws 10 catalogues in each of four worlds, fits your model on 1,000 events of each and scores it on the next 500, one at a time. It starts no new catalogue after 8 minutes, once each world has two. It reads no data and has no option for any.

**What a model is.** A class with two methods, in days and events a day:

| Method | Called | Gives back |
|---|---|---|
| `fit(times, magnitudes)` | once a catalogue, with the training events; day 0 is the start | nothing |
| `rates(times, magnitudes, edges)` | before each test event, with everything up to now, which is `times[-1]` | 160 numbers: the rate you expect from `edges[i]` to `edges[i + 1]` days from now, if nothing comes before |

A new object is made for each catalogue. It may keep what it learns between calls. The slots run from nothing to 1,000 days, 20 to a factor of ten in time. Every rate must be above 0 where an event can come.

**The score** of one event is `log(rate at the moment it came) − (rate added up over the wait)`, in nats: the log density you gave to that wait. The program does the adding, so a wrong integral cannot help you. `waits_in_slots` in `rupture.pipelines.practice_worlds` gives the same sum for a training loop, and `more_catalogues(world, training, index)` draws more catalogues to train on, which are never scored.

**How to read the table**

| Column | What it is |
|---|---|
| your model | your score less that of ETAS fitted to the same training events. Above 0 is better than that fit |
| best ETAS | the same for the one ETAS that does best in this world at this size. **A model above fitted ETAS and below this one has found nothing new**: it only suffered less from having few events |
| ceiling | the same for the true law. Nothing beats it on average. In *hidden* and *missing* the ceiling is told what no catalogue shows, so it is out of reach |
| ± | one standard error over the catalogues |

| World | What is true | What can be found |
|---|---|---|
| *nothing* | ETAS | nothing. A model clearly above "best ETAS" here has a fault |
| *clock* | the larger an event, the later its aftershocks start | much of it, from the catalogue alone |
| *hidden* | one event in four has seven times the aftershocks of the others | about a fifth of the gap to the ceiling, by watching how a sequence goes |
| *missing* | ETAS, but small events soon after large ones go unrecorded | not studied; the danger is to take the gap for a pattern |

**What is refused.** A model clearly above the ceiling has seen what it should not have, and is refused. A mild leak is not noticed; the last lines say how large one would have to be. The public seeds are always the same: when you have tried several models on them, use `--fresh`, which draws catalogues nobody has seen.

`uv run rupture practice score learned` scores the repository's own network, and `adaptive` a simple model that adapts. `--help` lists the other options.
