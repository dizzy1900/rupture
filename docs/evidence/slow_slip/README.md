# Evidence for the slow-slip feasibility study

Every count and every SYNTHETIC figure in
[`docs/SLOW_SLIP_FEASIBILITY.md`](../../SLOW_SLIP_FEASIBILITY.md) comes from one script with two
commands. The outputs are committed; do not edit them by hand.

| Command | Output | What it is |
|---|---|---|
| `python slow_slip.py catalogue <dir>` | [`catalogue.md`](catalogue.md) | Intervals, counts, distances and onset lags from published slow-slip lists. ALREADY SEEN |
| `python slow_slip.py simulate` | [`simulations.md`](simulations.md) | SYNTHETIC power, false-positive and stop-rule rates, and the correlation a clock reaches. About a minute on one core |

Run both from this directory with the repository's environment (`uv run python ...`) and redirect
into the output file. Seeds are fixed, so the same numpy and scipy versions give the same file.

**What `<dir>` must hold.** The files `sse_catalogue_thresh_0.07.txt`, `_0.3.txt` and `_0.5.txt` from
the `catalogues/` directory of <https://github.com/gcostantino/sse-cascadia> (Costantino et al.,
2026, doi 10.1029/2025GL117446). They are not committed: the repository is GPL-3.0 and states no data
licence (ADR-0062). For the same reason the output prints derived figures and a few onset dates, not
the rows. The script checks each file's sha256 and stops if it differs. It also holds twelve
month-level dates from the University of Washington list (Schmidt and Gao; CC BY-SA 4.0).

**What this is not.** The simulated worlds are invented, and they say nothing about any real signal.
No waveform or spectrum is read and nothing is fitted to data. This is a design calculation, not a
scorer: it is outside the `rupture` package and no test covers it. If a test is ever registered from
these figures, the calculation moves into the package with tests first.
