"""``python -m rupture.prospective``: not mounted on ``rupture`` and never run by a schedule."""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path
from typing import Annotated

import typer

from rupture.domain import Region, utc_now
from rupture.prospective import dryrun, seal
from rupture.prospective import verifier as v
from rupture.prospective.ledger import Ledger, export_csep
from rupture.prospective.snapshot import Snapshot, fetch_comcat

app = typer.Typer(add_completion=False, no_args_is_help=True, help=v.NOTICE)
LedgerDir = Annotated[Path, typer.Argument(help="ledger directory")]


def _fetch(ledger: Ledger, start: dict[str, datetime], end: datetime) -> dict[str, Snapshot]:
    out = {}
    for r, spec in ledger.registration()["regions"].items():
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
def issue(ledger_dir: LedgerDir) -> None:
    """LIVE: snapshot ComCat, issue the next slot and timestamp it, if one opens soon."""
    ledger = Ledger(ledger_dir)
    _only_prospective(ledger)
    reg, now = ledger.registration(), utc_now()
    slot = ledger.next_slot(now)
    if slot is None or (slot.start - now).total_seconds() > reg["max_snapshot_age_hours"] * 3600:
        gaps = ledger.record_gaps(now)
        typer.echo(f"no window opens soon; gaps recorded: {gaps}")
        return
    waiting = ledger.issued().get(slot.index)
    if waiting is not None:  # sealed by an earlier attempt, perhaps without its timestamp
        if not (ledger_dir / "witness" / f"{waiting.seq:06d}.tsr").exists():
            seal.stamp(ledger_dir, waiting, reg["tsa_url"])
        typer.echo(f"slot {slot.index} is already filled")
        return
    start = {r: v.when(s["base_end"]) for r, s in reg["regions"].items()}
    entry = ledger.issue(_fetch(ledger, start, now), utc_now())
    typer.echo(f"sealed at {seal.stamp(ledger_dir, entry, reg['tsa_url']).isoformat()}")


@app.command()
def score(ledger_dir: LedgerDir) -> None:
    """LIVE: seal the scoring catalogue of every window that is due."""
    ledger = Ledger(ledger_dir)
    _only_prospective(ledger)
    reg = ledger.registration()
    done = len([e for e in ledger.entries()
                if e.kind == "score" and e.body["cohort"] == reg["cohort"]])  # fmt: skip
    for s in v.calendar(reg)[done:]:
        if (utc_now() - s.end).days < reg["score_lag_days"]:
            break
        start = dict.fromkeys(reg["regions"], s.start)
        ledger.score(s.index, _fetch(ledger, start, s.end), utc_now())
        typer.echo(f"scored slot {s.index}")


@app.command()
def reproduce(ledger_dir: LedgerDir, slot: int) -> None:
    """Re-run a sealed slot from its sealed inputs. Exit 1 if any forecast differs."""
    got = Ledger(ledger_dir).reproduce(slot)
    for k, d in got.items():
        typer.echo(f"{k}: {'reproduced' if d == 0 else f'DIFFERS by {d:.3g}'}")
    raise typer.Exit(1 if any(got.values()) else 0)


@app.command("export-csep")
def export(ledger_dir: LedgerDir, seq: int, region: str, model: str, out: Path) -> None:
    """Write one sealed grid in pyCSEP's ASCII format."""
    ledger = Ledger(ledger_dir)
    ref = ledger.entries()[seq - 1].body["forecasts"][region][model]
    spec = ledger.registration()["regions"][region]
    out.write_text(export_csep(ledger_dir, ref, spec), encoding="utf-8")


@app.command()
def verify(
    ledger_dir: LedgerDir,
    public_log: Annotated[Path | None, typer.Option()] = None,
    tsa_ca: Annotated[Path | None, typer.Option()] = None,
) -> None:
    """The same check an outsider runs with the copy of the rule inside the ledger."""
    args = [str(ledger_dir)]
    args += ["--public-log", str(public_log)] if public_log else []
    args += ["--tsa-ca", str(tsa_ca)] if tsa_ca else []
    sys.exit(v.main(args))


if __name__ == "__main__":
    app()
