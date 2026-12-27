# Simulation-noise audit

**Finished 2026-12-26.** The published ETAS forecasts for Türkiye and Nepal are averages of 1,000 simulated
catalogues. This asks how much of their score is noise from that averaging. The registered answer is that it
matters in both regions: +1.12 nats per target event in Türkiye, nearly all from one window, and +0.06 in Nepal,
just over the 0.05 threshold. Nepal's published run was a favourable draw: fresh runs of the same size average
+0.31 on these windows (post hoc). Results, limits and what may be concluded:
[ADR-0085](../../docs/adr/0085-simulation-noise-audit.md).

| File | What it is |
|---|---|
| `../../experiments/simulation-noise-<region>/preregistration.yaml` | What was declared first |
| `../../experiments/simulation-noise-<region>/result.json` | The registered result, written once |
| `work/<hash>/` | One file per window and the refits. The folder is named after the registration's sha256: `913dfdf1a508` is Türkiye, `68bf746faaee` Nepal |
| `check_result.py` | Recomputes the main figures and shares no code with the audit |
| `convergence-check.py`, `.json` | A later, **unregistered** check that the gap is noise |

There are no earthquake rows in any of them.

## Check it

This needs no data beyond the repository. It must end with `DISAGREEMENTS 0`.

```bash
uv run python reports/simulation-noise/check_result.py .
```

## Run it again

The run needs the registered catalogues, which may not be published and are not in git. They are in
`data/catalogs/` on the original machine: **do not delete or rebuild them.** Any other catalogue is refused, and a
rebuilt one is unlikely to match, because providers keep revising their records.

```bash
uv run rupture evaluate simulation-noise --region turkiye-eaf --work-dir reports/simulation-noise/work --catalogs <main checkout>/data/catalogs --workers 3
```

- Finished windows are read, not recomputed, and an existing `result.json` is never overwritten. To repeat the
  computation, use an empty work folder in a separate checkout.
- `src`, `data/regions`, `reports/protocol` and `reports/challenger` must have no uncommitted changes.
- The windows were computed at three commits, listed in `result.json`: the code changed once (faster repeats) and the run was
  paused once.
- The later check takes several hours on one core. Its header says how to run it.
