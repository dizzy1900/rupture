"""`rupture practice ...` — score a model of your own on made-up catalogues. SYNTHETIC.

Nothing here reads a catalogue, and no option takes one: the worlds are drawn on the spot
(``docs/PRACTICE_WORLDS.md``, ADR-0111, proposed). What is printed says how a method behaves. It
says nothing about real earthquakes.
"""

from __future__ import annotations

import importlib.util
import itertools
import json
import math
import secrets
import sys
import time
from collections.abc import Callable
from functools import partial
from pathlib import Path
from typing import Annotated, Any

import numpy as np
import typer

from rupture.pipelines.practice_worlds import (
    LABEL,
    PRACTICE,
    SEED,
    SIZES,
    STATEMENT,
    TEST_EVENTS,
    WORLDS,
    Catalogue,
    FloatArray,
    Model,
    ModelError,
    ceiling,
    draw,
    fit_and_score,
    generator,
    refused,
    smallest_refused,
)

EXAMPLE = '''"""A practice model: a steady rate, plus aftershocks that fade as one over time. SYNTHETIC use only.

Times are in days and rates in events a day. Now is times[-1].
"""

import numpy as np
from scipy.optimize import minimize

from rupture.pipelines.practice_worlds import EDGES, waits_in_slots


def aftershocks(times, magnitudes, edges):
    """Mean of (size of each past event) / (its age + 0.01), in each slot from now."""
    size = 10.0 ** (0.6 * (magnitudes - 2.5))
    upto = np.log1p((times[-1] - times[:, None] + edges) / 0.01)
    return size @ np.diff(upto, axis=1) / np.diff(edges)


class MyModel:
    def fit(self, times, magnitudes):
        """Called once for each catalogue, with the training events."""
        first = 50  # each later event is a wait to learn from
        x = np.array([aftershocks(times[:i], magnitudes[:i], EDGES) for i in range(first, len(times))])
        spent, slot = waits_in_slots(np.diff(times[first - 1 :]))

        def loss(p):  # minus the practice score, summed
            rates = np.exp(p[0]) + np.exp(p[1]) * x
            return (rates * spent).sum() - np.log(rates[np.arange(len(slot)), slot]).sum()

        self.steady, self.amount = np.exp(minimize(loss, [-1.0, -3.0]).x)

    def rates(self, times, magnitudes, edges):
        """Called before each test event, with everything so far. One rate a slot."""
        return self.steady + self.amount * aftershocks(times, magnitudes, edges)
'''  # noqa: E501 - printed for the reader

app = typer.Typer(
    help="Practice worlds: score a model of your own on made-up catalogues. SYNTHETIC, no data.",
    no_args_is_help=True,
)


def _say(text: str = "") -> None:
    typer.echo(f"{LABEL}  {text}".rstrip())


@app.command("worlds")
def worlds() -> None:
    """List the made-up worlds and what is true in each."""
    _say(STATEMENT)
    for world in WORLDS.values():
        _say(f"{world.name:8} {world.says}")


@app.command("example")
def example() -> None:
    """Print a small model to start from: `rupture practice example > my_model.py`."""
    typer.echo(EXAMPLE, nl=False)


def _maker(model: str) -> Callable[[], Model]:
    """What makes a fresh model for each catalogue."""
    from rupture.pipelines import practice_entrants as own  # noqa: PLC0415 - torch takes seconds

    built_in: dict[str, Callable[[], Model]] = {
        "learned": partial(own.Network, own.CHOSEN), "adaptive": own.Adaptive, "etas": own.Etas,
    }  # fmt: skip
    if model in built_in:
        return built_in[model]
    space: dict[str, Any] = {}
    if model == "example":
        exec(compile(EXAMPLE, "example", "exec"), space)
        made: Callable[[], Model] = space["MyModel"]
        return made
    path, _, name = model.rpartition(":")
    if not path or not name.isidentifier():
        msg = f"{model!r} is not FILE.py:CLASS, nor one of example, {', '.join(built_in)}"
        raise typer.BadParameter(msg)
    file = Path(path)
    if not file.is_file():
        msg = f"there is no file {path}"
        raise typer.BadParameter(msg)
    spec = importlib.util.spec_from_file_location("practice_model", file)
    if spec is None or spec.loader is None:
        msg = f"{path} is not a Python file"
        raise typer.BadParameter(msg)
    module = importlib.util.module_from_spec(spec)
    sys.modules["practice_model"] = module
    sys.path.insert(0, str(file.resolve().parent))
    spec.loader.exec_module(module)
    found = getattr(module, name, None)
    if not isinstance(found, type) or not (hasattr(found, "fit") and hasattr(found, "rates")):
        msg = f"{path} has no class {name} with the methods fit and rates"
        raise typer.BadParameter(msg)
    return found


def _plus_minus(x: FloatArray) -> str:
    error = float(np.std(x, ddof=1)) / math.sqrt(len(x)) if len(x) > 1 else float("nan")
    return f"{np.mean(x):+.3f} ±{error:.3f}"


class _Table:
    """Scores by world, one a catalogue, and why a model has none."""

    def __init__(self, names: list[str]) -> None:
        self.scores: dict[str, dict[str, list[float]]] = {
            n: {"model": [], "best ETAS": [], "ceiling": [], "etas": []} for n in names
        }
        self.failed: dict[str, str] = {}

    def add(self, make: Callable[[], Model], name: str, made: Catalogue) -> None:
        from rupture.pipelines.practice_entrants import Etas, best_etas  # noqa: PLC0415 - torch

        row = {
            "etas": fit_and_score(Etas, made),
            "best ETAS": fit_and_score(partial(best_etas, name, made.training), made),
            "ceiling": ceiling(made),
        }
        if name not in self.failed:
            try:
                row["model"] = fit_and_score(make, made)
            except ModelError as error:
                here = len(self.scores[name]["etas"]) + 1
                self.failed[name] = f"failed on catalogue {here}: {error}"
        for label, score in row.items():
            self.scores[name][label].append(float(score.mean()))

    def show(self) -> dict[str, Any]:
        """Prints the table and returns what it holds."""
        _say("practice score above ETAS fitted to the same events, nats an event")  # fmt: skip
        _say(f"{'world':8} {'catalogues':>10} {'your model':>14} {'best ETAS':>14} {'ceiling':>14}")
        notes, result = [], {}
        for name, held in self.scores.items():
            etas = np.array(held["etas"])
            best, top = (np.array(held[k]) - etas for k in ("best ETAS", "ceiling"))
            above = {"best ETAS": best.tolist(), "ceiling": top.tolist()}
            verdict, cell = self.failed.get(name), "failed"
            if verdict is None:
                mine = np.array(held["model"]) - etas
                above["model"], cell = mine.tolist(), _plus_minus(mine)
                over = mine - top
                if refused(over):
                    verdict = (
                        f"REFUSED: {over.mean():+.3f} above the best possible, so it is a leak"
                    )
                else:
                    notes.append(f"{name} {smallest_refused(over) - over.mean():.3f}")
            cells = (cell, _plus_minus(best), _plus_minus(top))
            shown = " ".join(f"{c:>14}" for c in cells)
            _say(f"{name:8} {etas.size:>10} {shown}  {verdict or ''}")
            result[name] = {"above_fitted_etas": above, "verdict": verdict}
        if notes:
            _say(
                "a leak that added less than this would not have been noticed: " + ", ".join(notes)
            )
        _say("± is one standard error over catalogues. Nothing beats the ceiling on average; in "
             "hidden and missing it is told what no catalogue shows.")  # fmt: skip
        return result


@app.command("score")
def score(  # noqa: PLR0917 - one option each
    model: Annotated[
        str,
        typer.Argument(help="FILE.py:CLASS, or one of example, learned, adaptive."),
    ] = "example",
    world: Annotated[
        list[str] | None, typer.Option("--world", help="Only this world (may be repeated).")
    ] = None,
    training: Annotated[
        int, typer.Option("--training", help="Training events a catalogue: 125, 250, ... 8000.")
    ] = 1000,
    catalogues: Annotated[
        int, typer.Option("--catalogues", min=2, max=1000, help="Catalogues a world.")
    ] = 10,
    minutes: Annotated[
        float,
        typer.Option(
            "--minutes", help="Start no new catalogue after this, once each world has two."
        ),
    ] = 8.0,
    fresh: Annotated[
        bool, typer.Option("--fresh", help="Draw seeds now that no model can have seen.")
    ] = False,
    out: Annotated[
        Path | None, typer.Option("--out", help="Also write the scores to this JSON file.")
    ] = None,
) -> None:
    """Fit and score a model in made-up worlds, beside fitted ETAS and the best possible score."""
    began = time.monotonic()
    names = list(dict.fromkeys(world or WORLDS))
    if unknown := [n for n in names if n not in WORLDS]:
        msg = f"no world {unknown[0]!r}; there are {', '.join(WORLDS)}"
        raise typer.BadParameter(msg)
    make = _maker(model)
    if training not in SIZES:
        msg = f"--training must be one of {', '.join(map(str, SIZES))}"
        raise typer.BadParameter(msg)
    if out and (out.exists() or not out.parent.is_dir()):
        msg = f"{out} exists already, or its folder does not"
        raise typer.BadParameter(msg)
    entropy = secrets.randbits(60) if fresh else None
    _say(STATEMENT)
    _say(f"model {model}; {training} training and {TEST_EVENTS} test events a catalogue; "
         f"{'fresh' if fresh else 'public practice'} seeds")  # fmt: skip
    table = _Table(names)
    try:
        for index, name in itertools.product(range(catalogues), names):
            if index > 1 and time.monotonic() - began > 60.0 * minutes:
                break
            rng = generator(PRACTICE, name, training, index)
            if entropy is not None:
                rng = np.random.default_rng([SEED, entropy, list(WORLDS).index(name), index])
            table.add(make, name, draw(rng, name, training))
            typer.echo(f"{LABEL}  {name}, catalogue {index + 1} of {catalogues}, "
                       f"{time.monotonic() - began:.0f} s", err=True)  # fmt: skip
    except KeyboardInterrupt:
        if min(len(row["etas"]) for row in table.scores.values()) < 2:
            raise
        _say("stopped early")
    result = table.show()
    if not fresh:
        _say("Choices made by looking at this table fit these seeds: use --fresh for the last word")
    if out:
        body = {"data": LABEL, "statement": STATEMENT, "model": model, "training": training,
                "fresh_entropy": entropy, "worlds": result}  # fmt: skip
        out.write_text(json.dumps(body, indent=1) + "\n", encoding="utf-8")
    if any(r["verdict"] for r in result.values()):
        raise typer.Exit(1)
