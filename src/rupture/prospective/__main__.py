"""``python -m rupture.prospective``: not mounted on ``rupture`` and never run by a schedule."""

from __future__ import annotations

import sys
import tempfile
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path
from typing import Annotated, Any

import typer

from rupture.domain import Region, utc_now
from rupture.prospective import dryrun, seal
from rupture.prospective import verifier as v
from rupture.prospective.ledger import CSEP_NOTICE, Ledger, export_csep
from rupture.prospective.snapshot import Snapshot, fetch_comcat

app = typer.Typer(add_completion=False, no_args_is_help=True, help=v.NOTICE)
LedgerDir = Annotated[Path, typer.Argument(help="ledger directory")]


def _fetch(
    reg: Mapping[str, Any], start: dict[str, datetime], end: datetime
) -> dict[str, Snapshot]:
    out = {}
    for r, spec in reg["regions"].items():
        region = Region.model_validate(spec["region"])
        out[r] = fetch_comcat(region, start[r], end, spec["snapshot_min_magnitude"])
    return out


def _only_prospective(ledger: Ledger) -> None:
    if ledger.registration()["mode"] != "prospective":
        typer.echo("this is a dry-run ledger; live commands do not touch it", err=True)
        raise typer.Exit(2)


@app.command("dry-run")
def dry_run(
    out: LedgerDir,
    repo: Annotated[Path, typer.Option()] = Path(),
    case: Annotated[str, typer.Option(help="california | turkiye")] = "california",
    simulations: Annotated[int, typer.Option()] = 1000,
    max_slots: Annotated[int | None, typer.Option()] = None,
) -> None:
    """Replay on committed real catalogues, offline. A rehearsal, not a result."""
    got = dryrun.run(repo, out, case=case, n_simulations=simulations, max_slots=max_slots)
    typer.echo(dryrun.to_json(got))


@app.command()
def evidence(
    out: Annotated[Path, typer.Argument()] = Path("docs/evidence/ledger_dry_run.json"),
    repo: Annotated[Path, typer.Option()] = Path(),
) -> None:
    """Replay every dry-run case in full and write the evidence file. Offline; a few minutes."""
    try:
        with tempfile.TemporaryDirectory() as work:
            got = dryrun.evidence(repo, Path(work))
    except RuntimeError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(2) from exc
    out.write_text(dryrun.to_json(got), encoding="utf-8")
    typer.echo(f"wrote {out}")


@app.command()
def issue(ledger_dir: LedgerDir) -> None:
    """LIVE: snapshot ComCat, issue the next slot and timestamp it, if one opens soon."""
    ledger = Ledger(ledger_dir)
    _only_prospective(ledger)
    reg, now = ledger.registration(), utc_now()
    slot = ledger.next_slot(now)
    if slot is None or (slot.start - now).total_seconds() > reg["max_snapshot_age_hours"] * 3600:
        typer.echo(f"no window opens soon; gaps recorded: {ledger.record_gaps(now)}")
    elif slot.index in ledger.issued():  # by an earlier attempt, perhaps without its timestamp
        typer.echo(f"slot {slot.index} is already filled")
    else:
        start = {r: v.when(s["base_end"]) for r, s in reg["regions"].items()}
        ledger.issue(_fetch(reg, start, now), utc_now())
        typer.echo(f"slot {slot.index} is filled")
    typer.echo(f"timestamped: {seal.stamp_missing(ledger_dir, ledger.entries(), reg['tsa_url'])}")


@app.command()
def score(ledger_dir: LedgerDir) -> None:
    """LIVE: seal the scoring catalogue of every window that is due, in every cohort."""
    ledger = Ledger(ledger_dir)
    _only_prospective(ledger)
    for reg in [e.body for e in ledger.entries() if e.kind == "registration"]:
        if reg["mode"] != "prospective":
            continue
        c = reg["cohort"]
        done = len([e for e in ledger.entries()
                    if e.kind == "score" and e.body["cohort"] == c])  # fmt: skip
        for s in v.calendar(reg)[done:]:
            if (utc_now() - s.end).days < reg["score_lag_days"]:
                break
            start = dict.fromkeys(reg["regions"], s.start)
            ledger.score(s.index, _fetch(reg, start, s.end), utc_now(), cohort=c)
            seal.stamp_missing(ledger_dir, ledger.entries(), reg["tsa_url"])
            typer.echo(f"scored cohort {c} slot {s.index}")
    seal.stamp_missing(ledger_dir, ledger.entries(), ledger.registration()["tsa_url"])


@app.command()
def reproduce(
    ledger_dir: LedgerDir, slot: int, cohort: Annotated[int | None, typer.Option()] = None
) -> None:
    """Re-run a sealed slot from its sealed inputs. Exit 1 if any forecast differs."""
    got = Ledger(ledger_dir).reproduce(slot, cohort=cohort)
    for k, d in got.items():
        typer.echo(f"{k}: {'reproduced' if d == 0 else f'DIFFERS by {d:.3g}'}")
    raise typer.Exit(1 if any(got.values()) else 0)


@app.command("export-csep")
def export(ledger_dir: LedgerDir, seq: int, region: str, model: str, out: Path) -> None:
    """Write one sealed grid in pyCSEP's ASCII format, and the notice in a file beside it."""
    ledger = Ledger(ledger_dir)
    body = ledger.entries()[seq - 1].body
    ref, reg = body["forecasts"][region][model], ledger.registration(body["cohort"])
    out.with_name(out.name + ".NOTICE.txt").write_text(CSEP_NOTICE, encoding="utf-8")
    out.write_text(export_csep(ledger_dir, ref, reg["regions"][region]), encoding="utf-8")


@app.command()
def verify(
    ledger_dir: LedgerDir,
    public_log: Annotated[Path | None, typer.Option()] = None,
    tsa_ca: Annotated[Path | None, typer.Option()] = None,
    scoring_catalog: Annotated[list[str] | None, typer.Option(help="REGION=FILE")] = None,
) -> None:
    """The check an outsider runs with ``python3 src/rupture/prospective/verifier.py``."""
    args = [str(ledger_dir)]
    args += [x for item in scoring_catalog or [] for x in ("--scoring-catalog", item)]
    args += ["--public-log", str(public_log)] if public_log else []
    args += ["--tsa-ca", str(tsa_ca)] if tsa_ca else []
    sys.exit(v.main(args))


if __name__ == "__main__":
    app()
