# infra/ledger: how the forecast ledger would be switched on

**Research, not an alert. Nothing here is running.** ADR-0081 is `proposed`, and it takes the
repository owner's agreement to change that. `ledger.workflow.yml.disabled` is an example, not a
workflow: wrong folder, wrong suffix, and its actions are deliberately unpinned.

## Try it locally, offline

```bash
uv run python -m rupture.prospective dry-run /tmp/ledger --simulations 100
python3 src/rupture/prospective/verifier.py /tmp/ledger    # standard library, Python 3.9+
uv run python -m rupture.prospective reproduce /tmp/ledger 0
```

The dry run replays 2019 windows from a committed catalogue. It proves the machinery and nothing
about foresight. From a clean checkout, `uv run python -m rupture.prospective evidence` replays both
cases and writes `docs/evidence/ledger_dry_run.json`, with the commit and the hash of the rule.

## Checking somebody's ledger

Run `verifier.py` from the Rupture repository at the commit the registration names. Do not run
`rule-c01.py.txt` from inside the ledger: it is the operator's file. Bring three things of your own.

```bash
python3 src/rupture/prospective/verifier.py LEDGER \
  --tsa-ca cacert.pem \
  --public-log listing.jsonl \
  --scoring-catalog REGION=comcat.geojson
```

- `cacert.pem`: from the authority's own site. Compare its sha256 with the one published there.
- `listing.jsonl`: every entry logged under the registered identity, from your own watch of the log
  since before the registration. One `{"digest": ..., "logged_at": ...}` per line, with the log's
  signed `integratedTime`, as Unix seconds or as an ISO time with its zone. Any digest in it that the ledger does not hold voids every verdict.
  A file that lies in `chain/` without following validly there counts as not held, also with `--before N` (ADR-0116).
- `comcat.geojson`: your own query over every scored window. The page prints the box and the magnitude
  that it must cover; the box can be wider than the region's polygon. Repeat the option for more files.

The exit status is 0 when the files hold together, 1 when they do not, and 2 when something you brought
cannot be used. The verdict is on the page, not in the status.

**`INTEGRITY FAILED` means failed, not untested.** The operator can cause it at any time, for example by
appending one bad entry after losing a claim. First rule out a bad copy by fetching the ledger again. The
page names the first entry at fault, and says so if a claim had already been lost before it. `--before N`
shows how the ledger stood before entry N, what it leaves out and how the whole ledger reads. Without your
own listing of the log, no page can show that there is no second version.

On a Mac install OpenSSL and name it with `--openssl`; the system one is LibreSSL and refuses valid
tokens.

## Before it can start

1. Refit every model on ComCat-only history and re-estimate completeness for that definition. The
   committed Nepal and Türkiye fits were made on a merged catalogue with different magnitudes.
2. Decide the models, claims, controls and number of region-months, and write them as a `Plan`
   (`src/rupture/prospective/ledger.py`). `dryrun.py` shows two complete ones. Say with
   `stop_before_look` what quitting reads as: `"undecided"` (the default, which can hide a loss) or
   `"not supported"`. The page prints the choice.
3. Set the machine's clock by a time server. If it runs more than 5 minutes ahead of the authority's, every
   slot is lost, and nothing warns you. Put `* -text` into the ledger's `.gitattributes`. Run three slots with `mode="dry-run"` on live snapshots and check that `reproduce` passes in the
   container that will be registered.
4. Have somebody else start watching the public log for this workflow's identity, and show on a
   throwaway entry that their listing is complete and carries the log's signed time. Nobody has done
   this yet. Without it no slot can ever be `on_time`, and a watch that starts later is too late.

## Switching on

1. Create a public repository for the ledger. Put the ledger directory in `ledger/`.
2. Download the timestamp authority's certificates into `ledger/witness/` as `tsa-ca.pem` and
   `tsa.crt`, and compare their sha256 with the ones the authority publishes.
3. Register with `Ledger("ledger").register(plan, clock)`, at least 14 days before the first
   window. State the certificates' expiry with `rupture.prospective.seal.expires`; a term that
   outlasts them is refused. Then stamp entry 1 with `rupture.prospective.seal.stamp`, commit and push.
4. Copy the example to `.github/workflows/ledger.yml` in that repository. Replace `OWNER`, the
   container digest and every `PIN_A_COMMIT_SHA`.
5. Run it once by hand. Check that entry 1 has a token, and that the observer's listing holds it with an
   `integratedTime` (not 0), both at least 14 days before the first window.

## One writer at a time

Each step locks the ledger directory, and a second process is refused while the first one writes. The
lock works on one machine only. Two clones can still each fill the same slot; the push of the second
one then fails, and its entry, if already logged, voids the ledger. So run the steps in one place.

## After a step that was cut short

A step that fails or is interrupted removes the payloads it had stored, and can be repeated. A process
that is killed outright cannot, and the verifier then reports "payload ... is in the directory but not
in the chain". No entry names such a file, so nothing sealed depends on it: delete exactly the files
the verifier lists, and run the step again if its slot is still open. Never delete a payload that the
chain names, and never edit or delete a chain entry.

## Keeping it alive

- `ledger/STATUS.md` is rewritten from the calendar. A missing month shows as `missing` even if
  every job has stopped, once anybody runs the verifier.
- GitHub disables schedules in public repositories after 60 days without activity. Two missing
  months in a row usually mean this.
- Never attest anything else under this workflow, and never log an entry that was not pushed. One
  logged digest that the ledger does not hold voids every verdict for good.
- A score has 30 days after its due date to be sealed and logged. Later than that, the slot is lost. So is
  a logged score without its token, so keep the files in `witness/`.
- If the last forecast of a cohort fails, record its gap before you register the next cohort. Otherwise the
  page calls the old one abandoned until its scores are complete.
- A cohort that has been replaced is still scored to its end by the same `score` command.
- To stop, run `Ledger("ledger").close("reason", clock)` and push. Going quiet is also visible.
