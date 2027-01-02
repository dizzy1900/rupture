# The judged run was started twice: a note, not an amendment

**SYNTHETIC catalogues only.** Written before the second start, with no judged score seen.

The first start of the judged run (commit `470bcf0`) worked through index 0 of the 43 cells and stopped when it came to write them: a row of *home* records which parts its law has, and one of those flags was a numpy truth value, which the JSON writer refuses. **Nothing was written and nothing was printed: no score, mean or sign of any entrant on a judged catalogue was seen.** The rehearsal had run the same code but kept only processor times, so the fault did not show there. It cost 177 processor seconds, which are counted in the ledger and come off the judged run's time.

`told_run.py` is frozen and has not been changed: hashes A, B and C are those of [freeze.json](freeze.json) and [the amendment](amendment.md). The run is started again through [`launch.py`](launch.py), which wraps the one function that makes a row and turns numpy numbers and flags into plain ones before the row is written. It changes no seed, catalogue, entrant, score, cut or verdict. Index 0 is made again from the same seeds and gives the same catalogues.

"Run the held-back seeds once" therefore reads: scored once; drawn twice for index 0, the first time without a result being kept or seen.
