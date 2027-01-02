"""`rupture practice ...` — score a model of your own on made-up catalogues. SYNTHETIC.

Nothing here reads a catalogue, and no option takes one: the worlds are drawn on the spot
(``docs/PRACTICE_WORLDS.md``, ADR-0111; with ``--map``, ``docs/PRACTICE_WORLDS_MAP.md``, ADR-0119,
proposed). What is printed says how a method behaves. It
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
from collections.abc import Callable, Mapping
from functools import partial
from pathlib import Path
from typing import Annotated, Any, cast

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

An event is a time and a magnitude; there are no places. Times are in days from 0, rates in events a
day, magnitudes start at 2.5. Now is times[-1].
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
        first = 50  # learn from the waits that have this much history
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


WithMap = Annotated[bool, typer.Option("--map", help="The worlds where a model also says where.")]


@app.command("worlds")
def worlds(with_map: WithMap = False) -> None:
    """List the made-up worlds and what is true in each."""
    _say(STATEMENT)
    if with_map:
        from rupture.commands import practice_map  # noqa: PLC0415 - torch takes seconds

        for place in practice_map.MAP_WORLDS.values():
            _say(f"{place.name:9} {place.says}")
        return
    for world in WORLDS.values():
        _say(f"{world.name:8} {world.says}")


@app.command("example")
def example(with_map: WithMap = False) -> None:
    """Print a small model to start from: `rupture practice example > my_model.py`."""
    if with_map:
        from rupture.commands import practice_map  # noqa: PLC0415 - torch takes seconds

        typer.echo(practice_map.EXAMPLE_MAP, nl=False)
        return
    typer.echo(EXAMPLE, nl=False)


def _maker(model: str) -> Callable[[], Model]:
    """What makes a fresh model for each catalogue."""
    return cast(Callable[[], Model], made_from(model, _built_in(), EXAMPLE))


def _built_in() -> dict[str, Callable[[], Model]]:
    from rupture.pipelines import etas_prior, pretrained_network  # noqa: PLC0415 - seconds
    from rupture.pipelines import practice_entrants as own  # noqa: PLC0415 - torch takes seconds

    return {
        "learned": partial(own.Network, own.CHOSEN), "adaptive": own.Adaptive, "etas": own.Etas,
        "pretrained": lambda: pretrained_network.Reader(pretrained_network.pretrained()),
        "reacting-prior": etas_prior.ReactingPrior,
    }  # fmt: skip


def made_from(
    model: str, built_in: Mapping[str, Callable[[], Any]], example: str
) -> Callable[[], Any]:
    """A built-in model, the example, or a class from a file."""
    if model in built_in:
        return built_in[model]
    space: dict[str, Any] = {}
    if model == "example":
        exec(compile(example, "example", "exec"), space)
        made: Callable[[], Any] = space["MyModel"]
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
        heads = ("your model", "best ETAS", "ceiling", "you - best ETAS")
        _say(f"{'world':8} {'catalogues':>10} " + " ".join(f"{h:>16}" for h in heads))
        notes, result = [], {}
        for name, held in self.scores.items():
            etas = np.array(held["etas"])
            best, top = (np.array(held[k]) - etas for k in ("best ETAS", "ceiling"))
            above = {"best ETAS": best.tolist(), "ceiling": top.tolist()}
            verdict, cell, new = self.failed.get(name), "failed", ""
            if verdict is None:
                mine = np.array(held["model"]) - etas
                above["model"], cell, new = (
                    mine.tolist(),
                    _plus_minus(mine),
                    _plus_minus(mine - best),
                )
                over = mine - top
                if refused(over):
                    verdict = (
                        f"REFUSED: {over.mean():+.3f} above the best possible, so it is a leak"
                    )
                else:
                    notes.append(f"{name} {smallest_refused(over) - over.mean():.3f}")
            cells = (cell, _plus_minus(best), _plus_minus(top), new)
            shown = " ".join(f"{c:>16}" for c in cells)
            _say(f"{name:8} {etas.size:>10} {shown}  {verdict or ''}")
            result[name] = {"above_fitted_etas": above, "verdict": verdict}
        _say("best ETAS: the one ETAS that does best in that world. Only the last column says "
             "whether a model found something ETAS cannot.")  # fmt: skip
        _say("ceiling: the true law; nothing beats it on average. In hidden and missing it is told "
             "what no catalogue shows.")  # fmt: skip
        _say("±: one standard error over catalogues. Below about three of them, call it luck.")
        if notes:
            _say("leak check: only a leak worth at least this much would have been refused: "
                 + ", ".join(notes))  # fmt: skip
        return result


class _Arena:
    """The worlds without places, and what scores a model there."""

    worlds, sizes, table = tuple(WORLDS), SIZES, _Table

    @staticmethod
    def maker(model: str) -> Callable[[], Model]:
        return _maker(model)

    @staticmethod
    def catalogue(name: str, training: int, index: int, number: int | None) -> Catalogue:
        """From the public seeds, or from those of a ``--fresh`` run."""
        rng = generator(PRACTICE, name, training, index)
        if number is not None:
            rng = np.random.default_rng([SEED, number, 2**40, list(WORLDS).index(name), index])
        return draw(rng, name, training)


@app.command("score")
def score(  # noqa: PLR0917 - one option each
    model: Annotated[
        str,
        typer.Argument(
            help="FILE.py:CLASS, or one of example, learned, adaptive, pretrained, reacting-prior; "
            "with --map: example, learned, learned-own-map, etas, line, classes, recent, spot, "
            "error."
        ),
    ] = "example",
    world: Annotated[
        list[str] | None, typer.Option("--world", help="Only this world (may be repeated).")
    ] = None,
    training: Annotated[
        int,
        typer.Option(
            "--training",
            help="Training events a catalogue: 125, ... 8000; with --map 250, 500, 1000.",
        ),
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
    repeat: Annotated[
        int | None, typer.Option("--repeat", min=0, help="The number an earlier --fresh printed.")
    ] = None,
    out: Annotated[
        Path | None, typer.Option("--out", help="Also write the scores to this JSON file.")
    ] = None,
    with_map: WithMap = False,
) -> None:
    """Fit and score a model in made-up worlds, beside fitted ETAS and the best possible score."""
    began = time.monotonic()
    arena: Any = _Arena
    if with_map:
        from rupture.commands import practice_map  # noqa: PLC0415 - torch takes seconds

        arena = practice_map.MapArena
    names = list(dict.fromkeys(world or arena.worlds))
    for wrong, msg in (
        (set(names) - set(arena.worlds), f"the worlds are {', '.join(arena.worlds)}"),
        (
            training not in arena.sizes,
            f"--training must be one of {', '.join(map(str, arena.sizes))}",
        ),
        (not minutes >= 0.0, "--minutes must be 0 or more"),
        (fresh and repeat is not None, "--fresh draws new seeds and --repeat old ones; give one"),
        (
            out and (out.exists() or not out.parent.is_dir()),
            f"{out} exists, or its folder does not",
        ),
    ):
        if wrong:
            raise typer.BadParameter(msg)
    make = arena.maker(model)
    number = secrets.randbits(40) if fresh else repeat
    _say(STATEMENT)
    seeds = "public practice seeds" if number is None else f"seeds of --repeat {number}"
    _say(f"model {model}; {training} training, {TEST_EVENTS} test events a catalogue; {seeds}")
    table = arena.table(names)
    try:
        for index, name in itertools.product(range(catalogues), names):
            if index > 1 and time.monotonic() - began > 60.0 * minutes:
                break
            table.add(make, name, arena.catalogue(name, training, index, number))
            if name == names[-1]:
                typer.echo(f"{LABEL}  {index + 1} of {catalogues} catalogues a world, "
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
                "repeat": number, "worlds": result}  # fmt: skip
        if with_map:
            body["map"] = True
        out.write_text(json.dumps(body, indent=1) + "\n", encoding="utf-8")
    if any(r["verdict"] for r in result.values()):
        raise typer.Exit(1)
