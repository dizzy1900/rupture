# Simulation-noise audit: paused, not finished

Paused on 2026-12-26 at the owner's request. **There is no result, and nobody has looked at the scores in
these files.** Do not summarise them: the registered figures are computed once, by the run, when all
windows are done. Method: [ADR-0085](../../docs/adr/0085-simulation-noise-audit.md).

| Region | Folder in `work/` | Main schedule | Matched schedule (100 continuations) |
|---|---|---|---|
| `turkiye-eaf` | `913dfdf1a508` | 55 of 55 | 9 of 55 |
| `nepal-himalaya` | `68bf746faaee` | 50 of 55 | 0 of 55 |

114 of 220 windows are done; 106 remain. A folder is named after the first 12 characters of its
registration's sha256. It holds one JSON file per finished window (forecast totals, scores, pass or fail, and
the commit that computed it) and the five refits. There are no earthquake rows.

## Resume

It needs the registered catalogues, which may not be published and are not in git. They are in
`data/catalogs/` of the main checkout on the original machine. The run refuses any other catalogue, and
rebuilding one is unlikely to match, because providers keep revising their records. So this can be finished
only where those files are. **Do not delete or rebuild them.**

From a clean checkout of this branch, one command per region. They can run at the same time.

```bash
rupture evaluate simulation-noise --region turkiye-eaf --work-dir reports/simulation-noise/work --catalogs <main checkout>/data/catalogs --workers 3
```

```bash
rupture evaluate simulation-noise --region nepal-himalaya --work-dir reports/simulation-noise/work --catalogs <main checkout>/data/catalogs --workers 2
```

- Finished windows are read, not recomputed. Stopping loses only the windows in progress.
- Set `OMP_NUM_THREADS=1`. With five workers on a busy laptop, the last 65 windows took two hours. The
  remaining ones are mostly the shorter kind.
- `src`, `data/regions`, `reports/protocol` and `reports/challenger` must have no uncommitted changes.
- It writes `experiments/simulation-noise-<region>/result.json` once, and never overwrites it.

## Then

1. Run `python reports/simulation-noise/check_result.py .`. It recomputes the main figures from the windows
   and the published schedules, and shares no code with the audit. It must end with `DISAGREEMENTS 0`. It has
   not yet been run on a result.
2. Read `windows_not_reproduced` first. The Türkiye registration says the figure is mostly the 2023-01-26
   window, which holds only if that window was reproduced. A null score means a target fell where the
   forecast had no rate; explain any.
3. If a mistake that affects the numbers turns up, record it openly. Do not quietly run again.
4. Fill in "Results" and "Consequences" in ADR-0085. Print the new figures beside the published ones in
   `docs/BASELINE_RESULTS.md` and `reports/CHALLENGER_EVALUATION.md`, and leave the published ones as they are.
   Update `RELEASE_STATUS.md` and `docs/HANDOVER.md`, which call this draft and paused.
5. Have someone who did not write it check it. Merge with a merge commit when CI is green on that commit.
