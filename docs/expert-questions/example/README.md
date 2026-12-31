# Synthetic example: an interval for a mean when counts come in clusters

**SYNTHETIC. Every number here was drawn by a computer. Nothing in it is an earthquake.** It goes with
[brief 1](../1-statistician-interval.md), which explains the question. This page is enough to try a method.

## Files

| File | What it is |
|---|---|
| [`try_a_method.py`](try_a_method.py) | Draws the counts, runs methods on them, says which pass. It needs Python 3.10 or later and nothing else from this repository: download it, and in a virtual environment `python3 -m pip install numpy scipy` |
| [`counts-heavy-quiet-55.csv`](counts-heavy-quiet-55.csv) | The hardest setting as plain numbers: 2,000 rows (experiments) of 55 counts (windows), no header row. For R or any other tool. `--write` saves all ten settings beside the script |
| [`expected-output.txt`](expected-output.txt) | What `python try_a_method.py --ours` printed for us, with numpy 2 |

`python try_a_method.py` takes about 4 seconds of processor time, `--ours` about 40.

## The set-up

An experiment is a list of 55 or 110 windows. In window *w* the true expected count is `m[w]`. Two forecasts were fixed beforehand: A expected `a[w]` events
and B expected `b[w]`. The score difference of the window is

    d[w] = n[w] * log(a[w] / b[w]) - (a[w] - b[w])

(the Poisson log score of A minus that of B). We want a 95 % interval for **theta**, the average over *w* of the expected value of `d[w]`. The windows, `a` and `b` are fixed; only the counts are random.

The counts are not Poisson. A window holds a Poisson number of clusters, with mean `m[w] / 0.3`. Each cluster independently draws `x` from an exponential law with
rate `beta`, cut off at 3.4, and adds a Poisson number of events with mean `K exp(alpha x)`; `K` makes the average 0.3 a cluster. Windows are independent.

| Clusters | alpha | beta | Variance over mean of a count |
|---|---|---|---|
| heavy | 1.642127 | 2.0895 | 3.25 |
| lighter | 1.309798 | 2.3549 | 1.81 |

| Setting | Expected count in each window |
|---|---|
| quiet-55, quiet-110 | 0.9 |
| busy-55, busy-110 | 30 |
| uneven-55 | 0.9 in 49 windows and 60, 20, 10, 6, 4, 3 in the six in the middle |

In the test, `b = 0.5 m` and `a = 1.7564 m`. The two forecasts are then exactly equally good, so theta is 0, and an interval that excludes 0 has missed.

## The pass mark

In **each** of the ten settings, out of 2,000 experiments: **at most 129 misses, and at most 80 on either side.** (100 is nominal. 129 is three standard errors above it.
Our original mark also refused fewer than 71; an interval that is too wide is now acceptable if it says so.)

A method may use `n`, `a` and `b`. It may not use `m`. If it uses `alpha`, `beta`, 0.3 or 3.4, say so: that is a different and easier question, because for real earthquakes
these are fitted and may be wrong. The last lines of the output show what happens when the clusters are heavier than supposed.

**Passing here is necessary, not sufficient.** A constant tuned on these ten settings can pass (a t interval with 3.2 in place of 2.0 does), so say how you chose any constant. Windows here are independent, no parameter is fitted, and A is one multiple of B everywhere. A real comparison has none of these comforts.

## What our methods got

Misses out of 2,000 (`expected-output.txt`; these are fresh draws, and the bootstrap uses 400 resamples where our original run used 20,000):

| | heavy quiet-55 | heavy quiet-110 | heavy busy-55 | heavy busy-110 | heavy uneven-55 | lighter quiet-55 | lighter quiet-110 | lighter busy-55 | lighter busy-110 | lighter uneven-55 |
|---|---|---|---|---|---|---|---|---|---|---|
| t | **222** | **179** | 116 | 97 | **127** | **120** | **139** | 100 | 97 | 87 |
| Diebold-Mariano | **234** | **184** | **138** | 106 | **147** | **134** | **148** | 114 | 104 | 102 |
| block bootstrap 1 | **220** | **183** | **142** | 117 | **210** | **143** | **148** | 129 | 109 | **158** |
| block bootstrap 2 | **242** | **194** | **150** | 123 | **225** | **150** | **155** | **131** | 113 | **156** |
| block bootstrap 3 | **254** | **191** | **155** | **130** | **227** | **157** | **156** | **146** | 123 | **163** |
| block bootstrap 5 | **260** | **206** | **188** | **137** | **240** | **194** | **159** | **182** | **141** | **191** |
| block bootstrap 8 | **298** | **223** | **228** | **159** | **274** | **233** | **184** | **215** | **148** | **221** |
| subsampling | **330** | **263** | **300** | **194** | **492** | **305** | **204** | **300** | **212** | **461** |

Subsampling uses blocks of 11 (of 55) or 15 (of 110) windows.

Bold: fails. A count of 129 or less can fail because more than 80 are on one side.

In the quiet settings most misses of the first seven are on one side: the interval lies wholly *below* the truth, because the rare large cluster that carries much of the mean was not in the sample.

**Two textbook bounds pass** (`textbook_bounds` in the script, `textbook bounds` in the output), with at most 9 misses. The lower limit for the mean needs no assumption about the tail. The upper one needs a declared variance-to-mean ratio; we gave it 3.25, the true value for the heavy law, so it had help.
They work only when `a/b` is the same in every window. We tried them last, outside any plan. In quiet settings they seldom show anything.

**An interval must also be of some use.** The columns `finds` count how often the interval shows that a correct forecast beats one twice as high, or half as high. In the quiet setting with 55 windows no
valid method can do that often. If the clustering were known exactly, the best possible test at 2.5 % one-sided would reach:

| | against twice as high | against half as high |
|---|---|---|
| heavy, quiet-55 | 54 % | 38 % |
| lighter, quiet-55 | 62 % | 43 % |
| heavy, quiet-110 | 84 % | 63 % |
| lighter, quiet-110 | 90 % | 71 % |
| heavy, uneven-55 | 88 % | 66 % |
| lighter, uneven-55 | 96 % | 81 % |

This is a test of "the two score equally well" (theta = 0). In the busy settings it reaches 100 %. A method that clearly beats this table is probably missing too often: every one of ours that beats a cell fails the pass mark there. (Source: row `CEIL-I` of
[our second calibration run](../../../experiments/_inference-calibration/2026-12-26-stage-2.result.json).)
