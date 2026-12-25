# infra/ledger: how the forecast ledger would be switched on

**Research, not an alert. Nothing here is running.** ADR-0081 is `proposed`, and it takes the
repository owner's agreement to change that. `ledger.workflow.yml.disabled` is an example, not a
workflow: wrong folder, wrong suffix, and its actions are deliberately unpinned.

## Try it locally, offline

```bash
uv run python -m rupture.prospective dry-run /tmp/ledger --simulations 100
python3 /tmp/ledger/verify-c01.py /tmp/ledger          # standard library only
uv run python -m rupture.prospective reproduce /tmp/ledger 0
```

The dry run replays 2019 windows from a committed catalogue. It proves the machinery and nothing
about foresight.

## Before it can start

1. Refit every model on ComCat-only history and re-estimate completeness for that definition. The
   committed Nepal and Türkiye fits were made on a merged catalogue with different magnitudes.
2. Decide the models, claims, controls and number of region-months, and write them as a `Plan`
   (`src/rupture/prospective/ledger.py`). `dryrun.py` shows two complete ones.
3. Run three slots with `mode="dry-run"` on live snapshots and check that `reproduce` passes in the
   container that will be registered.
4. Show that somebody else can list the public log for this workflow's identity. Nobody has done
   this yet, and without it no slot can ever be `on_time`.

## Switching on

1. Create a public repository for the ledger. Put the ledger directory in `ledger/`.
2. Download the timestamp authority's certificates into `ledger/witness/` as `tsa-ca.pem` and
   `tsa.crt`, and compare their sha256 with the ones the authority publishes.
3. Register with `Ledger("ledger").register(plan, clock)`, at least 14 days before the first
   window. Then stamp entry 1 with `rupture.prospective.seal.stamp`, commit and push.
4. Copy the example to `.github/workflows/ledger.yml` in that repository. Replace `OWNER`, the
   container digest and every `PIN_A_COMMIT_SHA`.
5. Run it once by hand. Check that entry 1 has a token and appears in the public log, both dated
   at least 14 days before the first window.

## Keeping it alive

- `ledger/STATUS.md` is rewritten from the calendar. A missing month shows as `missing` even if
  every job has stopped, once anybody runs the verifier.
- GitHub disables schedules in public repositories after 60 days without activity. Two missing
  months in a row usually mean this.
- To stop, run `Ledger("ledger").close("reason", clock)` and push. Going quiet is also visible.
