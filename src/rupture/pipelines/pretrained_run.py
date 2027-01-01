"""The experiment on a network trained beforehand: marks, freeze, rehearsal, judged run. SYNTHETIC.

``experiments/_pretrained-network/plan.md`` declared sizes, seeds, marks and verdicts before this
code (ADR-0113, proposed)::

    python -m rupture.pipelines.pretrained_run settings --out FILE      # step sizes of (a) and (c)
    python -m rupture.pipelines.pretrained_run marks --work DIR --out FILE
    python -m rupture.pipelines.pretrained_run freeze --out FILE
    python -m rupture.pipelines.pretrained_run references --out FILE    # etas-best of far and blind
    python -m rupture.pipelines.pretrained_run rehearse --world NAME --out FILE
    python -m rupture.pipelines.pretrained_run run --work DIR --seconds 540
    python -m rupture.pipelines.pretrained_run combine --work DIR --out FILE

``rehearse`` keeps its scores to itself and writes processor times and scatters. ``run`` draws the
judged seeds, makes one file an index, prints no score, and exits 3 while any remain. It refuses
until the amendment is committed. No earthquake catalogue is read.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from functools import cache, partial
from pathlib import Path
from typing import Any

import numpy as np
import torch
from scipy import stats

from rupture.domain.common import sha256_hex
from rupture.models.challengers.ntpp import kernels
from rupture.models.challengers.ntpp import model as older_network
from rupture.pipelines import (
    etas_prior,
    practice_entrants,
    practice_run,
    practice_worlds,
    pretrained_network,
    pretrained_worlds,
    sequence_worlds,
)
from rupture.pipelines.practice_entrants import Adaptive, Etas, Network, best_etas, fit_etas
from rupture.pipelines.practice_run import clearly, halves, summary
from rupture.pipelines.practice_worlds import (
    LABEL,
    STATEMENT,
    TEST_EVENTS,
    Catalogue,
    Decaying,
    FloatArray,
    Model,
    ModelError,
    etas_jumps,
    filtered,
    fit_and_score,
    refused,
)
from rupture.pipelines.pretrained_network import Fitted, Net, Reader, pretrained, weights_hash
from rupture.pipelines.pretrained_worlds import (
    CENTRE,
    CHECKS,
    JUDGING,
    REFERENCE,
    REHEARSAL,
    SIZES,
    VALIDATION,
    WORLDS,
    generator,
    judged,
    random_law,
    simulate,
)

# Declared in the plan. Do not edit after the judged run.
CATALOGUES = dict.fromkeys(SIZES, 200) | {8000: 100}
NETWORKS = ("single", "pretrained", "pretrained-fit")
TOLD = ("etas-prior", "form-prior", "adaptive-prior")
STILL = ("pretrained-still", "etas-prior-still", "form-prior-still")
PATTERN, EMPTY = ("clock", "hidden", "blind"), ("nothing", "far")
DEEP_LOSS, DEEP_SHARE, BAD = 0.1, 0.02, 0.01
ROOT = Path(__file__).resolve().parents[3]
FOLDER = ROOT / "experiments" / "_pretrained-network"
BLIND = ROOT / "docs" / "evidence" / "pretrained_blind_world.py"
Row = dict[str, Any]


@cache
def _blind() -> Row:
    return pretrained_worlds.blind_law(BLIND)


@cache
def _references() -> Row:
    made: Row = json.loads((FOLDER / "references.json").read_text(encoding="utf-8"))
    return made


def reference(world: str, training: int) -> Decaying:
    """``etas-best``: the committed one of ADR-0111, or the same made for a new world."""
    if world not in {"far", "blind"}:
        return best_etas(world, training)
    values = _references()[world][str(training)]
    return Decaying(values[0], etas_jumps(*values[1:]))


def references() -> Row:
    """The best ETAS of the new worlds, as ``practice_run.reference`` makes it for the others."""
    out: Row = {}
    for world in ("far", "blind"):
        out[world] = {}
        for n in SIZES:
            made = [judged(REFERENCE, world, n, i, _blind())[0] for i in range(100)]
            times, bins = np.stack([m.times for m in made]), np.stack([m.bins for m in made])
            out[world][str(n)] = [float(f"{v:.6g}") for v in fit_etas(times, bins, n).values]
    return out


def entrants() -> dict[str, Model]:
    """New objects for one catalogue, in the order in which they have to be fitted."""
    etas, net = Etas(), pretrained()
    prior, form = etas_prior.EtasPrior(), etas_prior.FormPrior()
    return {
        "etas": etas,
        "learned": Network(practice_entrants.CHOSEN),
        "adaptive": Adaptive(etas),
        "centre": Decaying(CENTRE.background, CENTRE.jumps()),
        "etas-prior": prior,
        "etas-prior-still": etas_prior.EtasPrior(still=True, fitted=prior),
        "form-prior": form,
        "form-prior-still": etas_prior.FormPrior(still=True, fitted=form),
        "adaptive-prior": etas_prior.AdaptivePrior(form),
        "pretrained": Reader(net),
        "pretrained-still": Reader(net, still=True),
        "single": Fitted(Net(), pretrained_network.SINGLE),
        "pretrained-fit": Fitted(net, pretrained_network.PRETRAINED_FIT),
    }


def score_all(made: Catalogue, models: dict[str, Model]) -> tuple[Row, Row]:
    """Mean score of every model in each half of the test, and the processor time each took."""
    row: Row = {}
    took: Row = {}
    for label, model in models.items():
        began = time.process_time()
        try:
            row[label] = halves(fit_and_score(partial(_same, model), made))
        except ModelError as error:
            row[label], row["failed " + label] = None, str(error)
        took[label] = round(time.process_time() - began, 3)
    return row, took


def _same(model: Model) -> Model:
    return model


def one(world: str, training: int, purpose: int, index: int) -> tuple[Row, Row]:
    """Every entrant on one catalogue of a judged world."""
    made, truth = judged(purpose, world, training, index, _blind() if world == "blind" else None)
    models = entrants()
    row, took = score_all(made, {"etas-best": reference(world, training), **models})
    row["truth"] = halves(truth())
    if world == "hidden":
        row["filter"] = halves(filtered(made))
    steps = {k: m.steps for k, m in models.items() if isinstance(m, Fitted)}
    row["fits"] = {"steps": steps, "etas": [float(f"{v:.4g}") for v in _numbers(models["etas"])]}
    return row, took


def _numbers(model: Model) -> tuple[float, ...]:
    assert isinstance(model, Etas)
    return model.found.values if model.found is not None else ()


# ------------------------------------------------------------------- settings, and the marks
def drawn(purpose: int, training: int, index: int, *, plain: bool) -> Catalogue:
    """A catalogue of a law of the training range."""
    rng = generator(purpose, None, training, index)
    return simulate(rng, random_law(rng, plain=plain), training)


def settings(catalogues: int = 12) -> Row:
    """Each step size and penalty for (a) and (c): mean score over fitted ETAS, whole range."""
    out: Row = {}
    for label, start in (("single", Net()), ("pretrained-fit", pretrained())):
        for tried in pretrained_network.TRIED:
            gains: Row = {}
            for n in (125, 500, 2000):
                found = []
                for i in range(catalogues):
                    made = drawn(VALIDATION, n, 20_000 + i, plain=i % 2 == 0)
                    etas = fit_and_score(Etas, made).mean()
                    model = partial(Fitted, start, {n: tried})
                    found.append(float(fit_and_score(model, made).mean() - etas))
                gains[str(n)] = float(np.mean(found))
            name = f"{label}: step {tried.step:g}, penalty {tried.decay:g}"
            out[name] = gains | {"mean": float(np.mean(list(gains.values())))}
            print(LABEL, name, {k: round(v, 4) for k, v in out[name].items()}, flush=True)  # noqa: T201
    return out


def mark_simulator(catalogues: int = 200, training: int = 500) -> Row:
    """P1: direct aftershocks, smallest events, and integrals that are exponential."""
    nothing = pretrained_worlds.Law(0.2, 0.7, 1.3, 0.01, 1.2)
    laws = {
        "nothing": nothing,
        "factors": pretrained_worlds.Law(0.2, 0.7, 1.3, 0.01, 1.2, scatter=0.86),
        "slope": pretrained_worlds.Law(0.2, 0.7, 1.3, 0.001, 1.2, slope=1.0),
        "far": pretrained_worlds.FAR,
    }
    out: Row = {}
    for k, (name, law) in enumerate(laws.items()):
        whole, children, smallest = [], [], []
        for i in range(catalogues):
            made = simulate(generator(CHECKS, None, training, 1000 * k + i), law, training)
            jumps = law.jumps()[made.bins] * made.factor[:, None]
            between = practice_worlds.sweep(made.times, jumps)[1]
            whole.append(between + law.background * np.diff(made.times, prepend=0.0))
            children.append(made.children)
            smallest.append(float(np.mean(made.bins == 0)))
        means = np.array([w.mean() for w in whole])
        found: Row = {
            "mean_integral": [float(means.mean()), float(stats.sem(means))],
            "exponential_p": float(stats.kstest(np.concatenate(whole), "expon").pvalue),
            "direct_aftershocks": practice_run.totals(*np.array(children, dtype=np.float64).T),
            "smallest_bin": [float(np.mean(smallest)), float(stats.sem(smallest))],
        }
        near = all(
            abs(found[key][0] - value) <= 3.0 * found[key][1]
            for key, value in (("mean_integral", 1.0), ("direct_aftershocks", law.branching),
                               ("smallest_bin", float(practice_worlds.SHARES[0])))
        )  # fmt: skip
        out[name] = {"passed": near and found["exponential_p"] > 1e-3, **found}
    return out


def mark_blind(catalogues: int = 100, training: int = 500) -> Row:
    """P1 for the blind world, by its author's own integrals."""
    law = _blind()
    whole = []
    for i in range(catalogues):
        rng = generator(CHECKS, "blind", training, i)
        times, bins, hidden = law["draw"](rng, training + TEST_EVENTS)
        whole.append(np.asarray(law["integrals"](times, bins, hidden, 0)))
    means = np.array([w.mean() for w in whole])
    p = float(stats.kstest(np.concatenate(whole), "expon").pvalue)
    near = abs(means.mean() - 1.0) <= 3.0 * stats.sem(means)
    return {"passed": bool(near and p > 1e-3), "exponential_p": p,
            "mean_integral": [float(means.mean()), float(stats.sem(means))]}  # fmt: skip


def mark_answers(catalogues: int = 40) -> Row:
    """P2: event by event the same rates as the training code; slots cost little."""
    net, apart, slots = pretrained(), 0.0, []
    for i in range(catalogues):
        training = (125, 250, 500, 1000, 2000)[i % 5]
        made = drawn(CHECKS, training, 5000 + i, plain=i % 2 == 0)
        score = fit_and_score(partial(Reader, net), made)
        h = pretrained_network.Histories.of(made.times[None], made.bins[None])
        later = range(training + 25, training + TEST_EVENTS, 25)
        with torch.no_grad():
            answer = net(h, [*pretrained_network.halvings(training), *later])
            exact = pretrained_network.log_density(answer.amounts, answer.background, h.gaps)
        model = Reader(net)
        model.fit(made.times[:training], made.magnitudes[:training])
        for n in range(training, training + 200, 7):
            rates = model.rates(made.times[:n], made.magnitudes[:n], practice_worlds.EDGES)
            a = answer.amounts[0, n - 1].double().numpy()
            other = float(answer.background[0, n - 1]) + a @ pretrained_network.IN_SLOT
            apart = max(apart, float(np.max(np.abs(rates / other - 1.0))))
        slots.append(float(np.mean(score - exact[0, training - 1 :].numpy())))
    cost = float(np.mean(slots))
    return {"passed": apart < 1e-3 and abs(cost) < 1e-3, "rates_apart": apart, "slots_cost": cost}


def _answers(made: Catalogue, upto: int) -> dict[str, list[FloatArray]]:
    n, out = made.training, {}
    for label, model in entrants().items():
        model.fit(made.times[:n].copy(), made.magnitudes[:n].copy())
        out[label] = [
            model.rates(made.times[: n + i].copy(), made.magnitudes[: n + i].copy(),
                        practice_worlds.EDGES.copy())
            for i in range(upto)
        ]  # fmt: skip
    return out


def mark_nothing_carried(training: int = 250) -> Row:
    """P3: no later event, no other catalogue and no order of catalogues changes an answer."""
    before = weights_hash(pretrained())
    made = [drawn(CHECKS, training, 6000 + i, plain=False) for i in range(5)]
    first = [_answers(m, 60) for m in made]
    backward = [_answers(m, 60) for m in reversed(made)][::-1]
    times = made[0].times.copy()
    times[training + 60 :] += 50.0
    changed = Catalogue(made[0].world, training, times, made[0].bins, made[0].factor,
                        made[0].everything, made[0].children)  # fmt: skip
    later = _answers(changed, 60)
    alone = []
    for i in range(5):
        code = (
            "import sys, torch, hashlib, numpy as np; torch.set_num_threads(1);"
            "from rupture.pipelines import pretrained_run as r;"
            f"a = r._answers(r.drawn(r.CHECKS, {training}, {6000 + i}, plain=False), 60);"
            "print(r.fingerprint(a))"
        )
        done = subprocess.run(
            [sys.executable, "-c", code], capture_output=True, text=True, check=True
        )
        alone.append(done.stdout.strip().splitlines()[-1] == fingerprint(first[i]))
    same = [fingerprint(a) == fingerprint(b) for a, b in zip(first, backward, strict=True)]
    kept = fingerprint(later) == fingerprint(first[0])
    weights = weights_hash(pretrained()) == before
    return {"passed": all(same) and all(alone) and kept and weights, "in_reverse": same,
            "in_a_fresh_program": alone, "later_events_changed": kept,
            "weights_kept": weights}  # fmt: skip


def fingerprint(answers: dict[str, list[FloatArray]]) -> str:
    return sha256_hex(b"".join(a.tobytes() for rows in answers.values() for a in rows))


def mark_plain(catalogues: int, first: int, *, sizes: Sequence[int] = SIZES[:5]) -> Row:
    """P4, its scores: plain ETAS laws of the range at five sizes, and the whole range at 2,000."""
    chosen = ("etas", "etas-prior", "form-prior", "adaptive-prior", *NETWORKS)
    out: Row = {}
    for kind, plain, at in (("plain", True, sizes), ("whole", False, (2000,))):
        for n in at:
            rows = []
            for i in range(first, first + catalogues):
                models = {k: m for k, m in entrants().items() if k in chosen}
                if not plain:
                    models = {k: m for k, m in models.items() if k not in NETWORKS}
                made = drawn(CHECKS, n, i, plain=plain)
                row, _ = score_all(made, models)
                rows.append({k: float(np.mean(v)) for k, v in row.items()})
            out[f"{kind}-{n}"] = {k: [round(r[k], 6) for r in rows] for k in rows[0]}
    return out


def judge_plain(scores: Row) -> Row:
    """P4, its verdict."""
    out: Row = {}
    good = True
    for k, (cell, held) in enumerate(scores.items()):
        x = {label: np.array(v) for label, v in held.items()}
        over = clearly(x["etas-prior"] - x["etas"], 7000 + k)
        found: Row = {label: summary(v - x["etas"]) for label, v in x.items() if label != "etas"}
        found["etas_prior_over_etas"] = over
        below = [p for p in ("etas-prior", "form-prior")
                 if clearly(x["etas"] - x[p], 7100 + k) == "yes"]  # fmt: skip
        above = [m for m in NETWORKS
                 if m in x and clearly(x[m] - x["etas-prior"], 7200 + k) == "yes"]  # fmt: skip
        found |= {"plain_models_clearly_below_etas": below, "networks_clearly_above": above}
        good &= (
            not below and not above and (over == "yes" or cell not in {"plain-125", "plain-250"})
        )
        out[cell] = found
    return {"passed": bool(good), **out}


# ------------------------------------------------------------------------ freeze, rehearse, run
def code_hashes() -> Row:
    """A: weights, prior, settings and the code of the models. B: what feeds and scores them."""
    models = (pretrained_network, etas_prior, pretrained_worlds)
    feeding = (practice_worlds, practice_entrants, practice_run, sequence_worlds, kernels,
               older_network)  # fmt: skip
    a = [Path(str(m.__file__)) for m in models] + [pretrained_network.WEIGHTS, etas_prior.FILE]
    b = [Path(str(m.__file__)) for m in feeding] + [Path(__file__)]
    out: Row = {}
    for name, files in (("A", a), ("B", b)):
        each = {str(f.resolve().relative_to(ROOT)): sha256_hex(f.read_bytes()) for f in files}
        out[name] = {"hash": sha256_hex("".join(each.values()).encode()), "files": each}
    return out


def rehearse(world: str, catalogues: int) -> Row:
    """Processor times, and the scatter of the differences that verdicts need. No mean, no sign."""
    out: Row = {}
    for n in SIZES:
        rows, times = zip(*(one(world, n, REHEARSAL, i) for i in range(catalogues)), strict=True)
        x = {k: np.array([np.mean(r[k]) for r in rows]) for k in rows[0]
             if k != "fits" and not k.startswith("failed")}  # fmt: skip
        scatter = {
            f"{a} less {b}": round(float(np.std(x[a] - x[b], ddof=1)), 5)
            for a in (*NETWORKS, *TOLD) for b in ("etas", "etas-best", *TOLD) if a != b
        }  # fmt: skip
        out[str(n)] = {
            "seconds": {k: round(float(np.mean([t[k] for t in times])), 3) for k in times[0]},
            "scatter": scatter,
            "failed": sum(k.startswith("failed") for r in rows for k in r),
        }
    return out


def may_judge() -> None:
    def git(*args: str) -> str:
        return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True,
                              check=True).stdout  # fmt: skip

    if git("status", "--porcelain", "--", "src", "experiments", "docs/evidence").strip():
        msg = "commit first: the tree is not clean"
        raise RuntimeError(msg)
    git("cat-file", "-e", "HEAD:experiments/_pretrained-network/amendment.md")
    frozen = json.loads((FOLDER / "freeze.json").read_text(encoding="utf-8"))
    now = code_hashes()
    if now["A"]["hash"] != frozen["A"]["hash"]:
        msg = "the networks are not the frozen ones"
        raise RuntimeError(msg)


def run(work: Path, seconds: float, catalogues: dict[int, int]) -> int:
    """Index after index until the time is up: 0 when all are made, 3 if not."""
    may_judge()
    work.mkdir(parents=True, exist_ok=True)
    began, code, weights = time.monotonic(), code_hashes(), weights_hash(pretrained())
    for index in range(max(catalogues.values())):
        path = work / f"judged-{index:03d}.json"
        if path.exists():
            if json.loads(path.read_text(encoding="utf-8"))["code"] != _short(code):
                msg = f"{path.name} was made by other code"
                raise RuntimeError(msg)
            continue
        if time.monotonic() - began > seconds:
            return 3
        start = time.process_time()
        cells = {
            f"{world}-{n}": one(world, n, JUDGING, index)[0]
            for world in WORLDS for n in SIZES if index < catalogues[n]
        }  # fmt: skip
        if weights_hash(pretrained()) != weights:
            msg = "the weights learned beforehand were changed"
            raise RuntimeError(msg)
        used = round(time.process_time() - start, 1)
        body = {"data": LABEL, "statement": STATEMENT, "code": _short(code), "index": index,
                "processor_seconds": used, "cells": cells}  # fmt: skip
        unfinished = path.with_suffix(".partial")
        unfinished.write_text(json.dumps(body), encoding="utf-8")
        unfinished.replace(path)
        print(f"{LABEL} {path.stem}: {used} s", flush=True)  # noqa: T201
    return 0


def _short(code: Row) -> Row:
    return {k: v["hash"] for k, v in code.items()}


# ---------------------------------------------------------------------------------- the verdicts
def judge_cell(rows: Sequence[Row], world: str, seed: int) -> Row:
    labels = [k for k in rows[0] if k != "fits" and not k.startswith("failed")]
    raw = {k: np.array([r[k] if r[k] is not None else [np.nan] * 2 for r in rows]) for k in labels}
    x = {k: v.mean(axis=1) for k, v in raw.items()}
    bad = {k: np.isnan(v) for k, v in x.items()}
    numbers = {k: i for i, k in enumerate(sorted(labels))}

    def gain(a: str, b: str, *, lowest: bool = False) -> FloatArray:
        d = np.asarray(x[a] - x[b])
        if bad[a].any():
            d[bad[a]] = np.nanmin(d) if lowest else (x["etas"] - x[b])[bad[a]]
        return d

    def clear(a: str, b: str, sign: float = 1.0) -> str:
        at = 10_000 * seed + 100 * numbers[a] + numbers[b]
        found = {clearly(sign * gain(a, b, lowest=low), at) for low in (False, True)}
        return found.pop() if len(found) == 1 else "unclear"

    def all_clear(a: str, others: Sequence[str]) -> str:
        each = [clear(a, b) for b in others]
        return "yes" if set(each) == {"yes"} else "no" if "no" in each else "unclear"

    visible = 0.28 * math.sqrt(200.0 / len(rows))
    out: Row = {"catalogues": len(rows)}
    for a in labels:
        out[a] = {"failed": int(bad[a].sum())}
        for b in ("etas", "etas-best", "truth", *TOLD):
            if a != b:
                d = gain(a, b)
                out[a][f"over {b}"] = summary(d) | {
                    "lower_95": 2.0 * float(d.mean()) - summary(d)["upper_95"],
                    "visible": visible * float(d.std(ddof=1)),
                }
        if a not in {"truth", "filter"}:
            out[a]["refused"] = refused(gain(a, "truth"))
    for a in (*NETWORKS, *TOLD, *STILL, "learned", "adaptive"):
        over_etas, over_best = clear(a, "etas"), clear(a, "etas-best")
        both = all_clear(a, ("etas", "etas-best"))
        loss = gain(a, "etas")
        deep = float(np.mean(loss < -DEEP_LOSS))
        below = clear(a, "etas", -1.0)
        floor = out[a]["over etas"]["lower_95"]
        out[a] |= {
            "clearly_over_etas": over_etas, "clearly_over_etas_best": over_best,
            "both": both, "share_deep_below_etas": deep, "worst": float(loss.min()),
            "harm": "yes" if below == "yes" or deep >= DEEP_SHARE else "no",
            "harm_by_mean": below, "bad": floor < -BAD,
        }  # fmt: skip
        if a not in NETWORKS and a != "pretrained-still":
            continue
        best = max(TOLD, key=lambda k: float(x[k].mean()))
        more = all_clear(a, TOLD)
        edge = out[a][f"over {best}"]
        out[a] |= {
            "more_than_etas_prior": clear(a, "etas-prior"), "more_than_told": more,
            "best_of_the_told": best,
            "only_what_it_was_told": over_etas == "yes" and more != "yes"
            and edge["upper_95"] < edge["visible"],
        }  # fmt: skip
    if world in PATTERN:
        top = "filter" if world == "hidden" else "truth"
        room = float((x[top] - x["etas-best"]).mean())
        out["to_be_found"] = room
        for a in (*NETWORKS, *TOLD, *STILL, "learned", "adaptive"):
            out[a]["share"] = float(gain(a, "etas-best").mean()) / room
        plain = max(("single", "learned", "adaptive"), key=lambda k: float(np.nanmean(x[k])))
        for a in ("pretrained", "pretrained-fit"):
            none = all(out[k]["both"] != "yes" for k in ("single", "learned", "adaptive"))
            ahead = clear(a, plain)
            out[a] |= {
                "best_without_beforehand": plain, "clearly_ahead_of_it": ahead,
                "ahead": summary(gain(a, plain)),
                "earlier": out[a]["both"] == "yes" and none and ahead == "yes"
                and out["pretrained-still"]["both"] == "yes",
            }  # fmt: skip
    return out


def combine(work: Path) -> Row:
    units = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(work.glob("judged-*.json"))]
    if not units or any(u["code"] != units[0]["code"] for u in units):
        msg = "no units, or units made by different code"
        raise RuntimeError(msg)
    if [u["index"] for u in units] != list(range(len(units))):
        msg = "the units are not the first catalogues without a gap"
        raise RuntimeError(msg)
    cells: Row = {}
    for k, cell in enumerate(units[0]["cells"]):
        rows = [u["cells"][cell] for u in units if cell in u["cells"]]
        cells[cell] = judge_cell(rows, cell.split("-")[0], k)
    return {
        "data": LABEL, "statement": STATEMENT, "code": units[0]["code"],
        "processor_seconds": round(sum(u["processor_seconds"] for u in units), 1),
        "cells": cells,
        "scores": {
            c: {k: [[round(v, 5) for v in u["cells"][c][k] or []] for u in units if c in u["cells"]]
                for k in units[0]["cells"][c] if k != "fits" and not k.startswith("failed")}
            for c in cells
        },
        "steps": {c: {k: [u["cells"][c]["fits"]["steps"][k] for u in units if c in u["cells"]]
                      for k in ("single", "pretrained-fit")} for c in cells},
    }  # fmt: skip


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("verb", choices=(
        "settings", "marks", "plain", "blind-mark", "freeze", "references", "rehearse", "run",
        "combine",
    ))  # fmt: skip
    parser.add_argument("--work", type=Path)
    parser.add_argument("--world", choices=WORLDS)
    parser.add_argument("--first", type=int, default=0)
    parser.add_argument("--catalogues", type=int, default=20)
    parser.add_argument("--size", type=int, choices=SIZES)
    parser.add_argument("--seconds", type=float, default=540.0)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    torch.set_num_threads(1)
    if args.verb == "run":
        return run(args.work, args.seconds, CATALOGUES)
    sizes = (args.size,) if args.size else SIZES[:5]
    verbs: dict[str, Callable[[], Row]] = {
        "settings": settings,
        "marks": lambda: {"P1": mark_simulator(), "P2": mark_answers(),
                          "P3": mark_nothing_carried()},
        "plain": lambda: mark_plain(args.catalogues, args.first, sizes=sizes),
        "blind-mark": mark_blind,
        "freeze": code_hashes,
        "references": references,
        "rehearse": lambda: rehearse(args.world, args.catalogues),
        "combine": lambda: combine(args.work),
    }  # fmt: skip
    text = json.dumps({"data": LABEL, "statement": STATEMENT} | verbs[args.verb](), sort_keys=True)
    if args.out:
        args.out.write_text(text + "\n", encoding="utf-8")
    else:
        print(text)  # noqa: T201
    return 0


if __name__ == "__main__":
    sys.exit(main())
