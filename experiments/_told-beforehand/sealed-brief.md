# Brief for the author of the three sealed worlds (SYNTHETIC)

Committed with the [plan](plan.md), word for word as it is given to the author. The author designs no model and is told nothing about any model that will be scored.

## What you are asked for

Three made-up laws for earthquake catalogues in time, each as one Python file. Models that were told a range of laws beforehand will later be scored on catalogues drawn from yours. Yours must lie **outside** that range:

- **one wrong by a little:** a law of the kinds the range describes, with one or more of its numbers somewhat outside their ranges;
- **one wrong by a lot:** the same, far outside;
- **one wrong in kind:** a law that the range's table does not contain at all. It must **not** be a variant of anything in that table, nor of the seven worlds already in use (below).

Which file is which you decide, and you tell nobody. Nothing here is about real earthquakes, and no real catalogue is read.

## The range the models were told

Each law is ETAS in time. A catalogue begins empty on day 0. Magnitudes are independent of the past, in 50 bins of 0.1 from 2.5, with shares proportional to `10^-(m − 2.5)` (b = 1). Drawn independently for each law:

| | Range |
|---|---|
| Background events a day | 0.05 to 1, even in the logarithm |
| Direct aftershocks an event, averaged over magnitudes | 0.3 to 0.9 |
| `α`: the number of aftershocks grows as `exp(α (m − 2.5))` | 0.7 to 2.0 |
| `c` of the decay `((p − 1)/c)(1 + u/c)^−p`, for the smallest events | 0.001 to 0.1 day, even in the logarithm |
| `p` | 1.05 to 1.45 |
| Half the laws: `c` grows with magnitude, `c · 10^(s (m − 2.5))`, at most 10 days | `s` from 0 to 1 |
| Half the laws: each event has a factor of its own on its number of aftershocks, log-normal with mean 1 | standard deviation of its logarithm 0.3 to 1.5 |
| Half the laws: small events after large ones go unrecorded, those below `M − G − 0.75 log10(days since)` after a recorded event of size `M` | `G` from 3 to 4.5 |

**Worlds already in use**, which yours must differ from: plain ETAS near the middle of the range; `c` growing with `s` = 1.5 up to 1 day; factors of 2.8 (one event in four) and 0.4; missed events with `G` = 3.5; ETAS with `α` = 0.55, `c` = 0.15 day, `p` = 1.5; ETAS with `α` = 0.3, `c` = 0.5 day, `p` = 1.8; and a law in which events below magnitude 3.5 have no aftershocks.

## The contract of a file

Plain Python, `numpy` and `math` only, no other import, no file or network access, nothing random but the generator it is handed. It defines:

- `SAYS`: one or two sentences, what is true in this world.
- `KIND`: `"little"`, `"lot"` or `"kind"`.
- `OUTSIDE`: one sentence, in which numbers or in what respect the law lies outside the range.
- `BACKGROUND_FACTOR = globals().get("BACKGROUND_FACTOR", 1.0)` as its first statement after the imports. Whoever loads the file sets it to a number between 0.8 and 1.25 that nobody knows yet. **Your law's background rate is your own figure times this factor**, everywhere it is used.
- `draw(rng, wanted)` returns `(times, bins, hidden)`: the first `wanted` recorded events of a catalogue that begins empty on day 0. `times` in days, float64, strictly increasing, the first above 0; `bins` int64 from 0 to 49 (magnitude 2.5 + 0.1 × bin); `hidden` whatever the true law knows beyond the recorded events (or `None`), as numpy arrays or plain Python numbers.
- `log_density(times, bins, hidden, first)` returns an array: the exact log density, under the true law told `hidden`, of the wait before each of the events `first`, `first + 1`, …, given everything before it. That is `log(rate at the event) − (integral of the rate over the wait)`.
- `integrals(times, bins, hidden, first)` returns the integral of the true rate over each of those waits.

Catalogues of 625 to 2,500 events will be drawn. `draw` of 2,500 events must take under a second on average and `log_density` of them under two.

## What you check, for each law, with the factor at 0.8 and at 1.25

1. The integrals of the true rate over the waits of 100 catalogues of 1,000 events are exponential with mean 1 (Kolmogorov-Smirnov p > 0.01 on all of them together; mean within 3 standard errors of 1).
2. No wait in 200 catalogues of 2,500 events reaches 1,000 days, and the mean rate of events lies between 0.05 and 20 a day.
3. The times are strictly increasing and the same seed gives the same catalogue.
4. **For the law wrong in kind only:** the true law scores 0.01 to 0.3 nats an event above the best ETAS, on the last 500 events of 40 catalogues of 1,500. The best ETAS is the one fitted to those 500 events of all 40 catalogues together:

```python
from rupture.pipelines.practice_entrants import fit_etas
from rupture.pipelines.practice_worlds import etas_jumps, sweep

fit = fit_etas(times_2d, bins_2d, 1000)          # one catalogue a row, all of one length
mu, n, alpha, c, p = fit.values
rate, whole = sweep(times, etas_jumps(n, alpha, c, p)[bins])      # for one catalogue
score = (np.log(mu + rate) - mu * np.diff(times, prepend=0.0) - whole)[1000:]
```

If a law fails a check, change it or write another, and count how many laws you tried.

## How you work

- In the empty folder you are given, outside the repository. From the repository you may import `rupture.pipelines.practice_entrants` and `rupture.pipelines.practice_worlds` through the Python you are given, and you may read those two files. **Open nothing else in the repository**, and in particular nothing under `experiments/_told-beforehand/`.
- Every Python run goes through the wrapper you are given, one at a time. Nine processor minutes in all.
- When the three laws pass: write one file of notes with the figures of your checks; make a pass phrase with `openssl rand -hex 32 > pass-phrase` and never print it; encrypt each law and the notes with `openssl enc -aes-256-cbc -pbkdf2 -salt -in FILE -out FILE.enc -pass file:pass-phrase`; take the sha256 of every plain file and every encrypted file; delete the plain files and your scratch files.
- **Report only:** the two hashes of `world-a`, `world-b`, `world-c` and of the notes; "checks passed"; how many laws you tried; the processor seconds you used; and a list of every file you read. Not a word about what the laws are.
