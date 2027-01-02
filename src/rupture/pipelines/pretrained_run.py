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
import itertools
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
from rupture.models.data import normalise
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
CEILING_SECONDS = 3.0 * 3600.0
NETWORKS = ("single", "pretrained", "pretrained-fit")
TOLD = ("etas-prior", "form-prior", "adaptive-prior", "reacting-prior")
STILL = ("pretrained-still", "etas-prior-still", "form-prior-still")
PATTERN = ("clock", "hidden", "blind")
DEEP_LOSS, DEEP_SHARE, BAD = 0.1, 0.02, 0.01
CHAIN = SIZES[:5]
"""The sizes on which the answer about events needed rests."""
ROOT = Path(__file__).resolve().parents[3]
FOLDER = ROOT / "experiments" / "_pretrained-network"
BLIND = ROOT / "docs" / "evidence" / "pretrained_blind_world.py"
Row = dict[str, Any]


@cache
def _blind() -> Row:
    """The opened world, if it is the file whose hash was pushed before any training."""
    sealed = (FOLDER / "blind-world.sha256").read_text(encoding="utf-8")
    if f"{sha256_hex(BLIND.read_bytes())}  law.py" not in sealed.splitlines():
        msg = "this is not the sealed blind world"
        raise RuntimeError(msg)
    return pretrained_worlds.blind_law(BLIND)


@cache
def _cuts() -> Row:
    """What the amendment cut, by the plan's list: fewer catalogues, and entrants left out."""
    file = FOLDER / "cuts.json"
    return json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}


def catalogues_at(size: int) -> int:
    return int(_cuts().get("catalogues", {}).get(str(size), CATALOGUES[size]))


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
    must_be_frozen()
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
        "reacting-prior": etas_prior.ReactingPrior(fitted=form),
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
    must_be_frozen()
    if purpose == JUDGING:
        may_judge()
    made, truth = judged(purpose, world, training, index, _blind() if world == "blind" else None)
    out = _cuts().get("left_out", {}).get(str(training), [])
    models = {k: m for k, m in entrants().items() if k not in out}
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


def _means(row: Row) -> dict[str, float]:
    """Mean scores, nan for a failed answer."""
    return {k: float(np.mean(v)) if v is not None else float("nan")
            for k, v in row.items() if k != "fits" and not k.startswith("failed")}  # fmt: skip


def mark_plain(catalogues: int, first: int, training: int, *, plain: bool, fitted: int) -> Row:
    """P4, its scores in one cell. Only the first ``fitted`` catalogues have (a) and (c)."""
    rows = []
    for i in range(first, first + catalogues):
        chosen = {"etas", *TOLD, "pretrained"}
        if i < first + fitted:
            chosen |= set(NETWORKS)
        models = {k: m for k, m in entrants().items() if k in chosen}
        rows.append(_means(score_all(drawn(CHECKS, training, i, plain=plain), models)[0]))
    labels = [k for k in ("etas", *TOLD, *NETWORKS) if k in rows[0]]
    return {"plain": plain, "training": training, "first": first,
            "scores": {k: [round(r[k], 6) for r in rows if k in r] for k in labels}}  # fmt: skip


def judge_plain(files: Sequence[Path]) -> Row:
    """P4, its verdict, from the files of its cells."""
    out: Row = {}
    good = True
    for k, file in enumerate(files):
        held = json.loads(file.read_text(encoding="utf-8"))
        x = {label: np.array(v, dtype=np.float64) for label, v in held["scores"].items()}
        if any(np.isnan(v).any() for v in x.values()):
            msg = f"a model failed in {file.name}"
            raise RuntimeError(msg)
        n = {label: v.size for label, v in x.items()}
        found: Row = {m: summary(v - x["etas"][: n[m]]) for m, v in x.items() if m != "etas"}
        over = clearly(x["etas-prior"] - x["etas"], 7000 + k)
        below = [p for p in ("etas-prior", "form-prior")
                 if clearly(x["etas"] - x[p], 7100 + k) == "yes"]  # fmt: skip
        over_prior = {m: x[m] - x["etas-prior"][: n[m]] for m in NETWORKS if m in x}
        above = [m for m, d in over_prior.items() if clearly(d, 7200 + k) == "yes"]
        found["pretrained less etas-prior"] = summary(x["pretrained"] - x["etas-prior"])
        found |= {"etas_prior_clearly_over_etas": over, "clearly_below_etas": below}
        good &= not below
        if held["plain"]:
            found["networks_clearly_above_etas_prior"] = above
            good &= not above and (over == "yes" or held["training"] > 250)
        out[f"{'plain' if held['plain'] else 'whole'}-{held['training']}"] = found
    return {"passed": bool(good), **out}


def mark_ranks(catalogues: int = 200) -> Row:
    """P4: on laws drawn from the prior, each true number's rank in its posterior is even."""
    out: Row = {}
    for f, (family, make) in enumerate(
        (("etas", etas_prior.EtasPrior), ("form", etas_prior.FormPrior))
    ):
        for n in (125, 500, 2000):
            ranks = []
            for i in range(catalogues):
                rng = generator(CHECKS, None, n, 50_000 + 10_000 * f + i)
                x, made = etas_prior.from_prior(rng, family, n)
                model = make()
                model.fit(made.times[:n], made.magnitudes[:n])
                ranks.append(model.rank(x))
            out[f"{family}-{n}"] = [float(stats.kstest(r, "uniform").pvalue)
                                    for r in np.array(ranks).T]  # fmt: skip
    return {"passed": all(p > 1e-3 for v in out.values() for p in v), "p": out}


# ------------------------------------------------------------------------ freeze, rehearse, run
def _hashes(files: Sequence[Path]) -> Row:
    each = {str(f.resolve().relative_to(ROOT)): sha256_hex(f.read_bytes()) for f in files}
    return {"hash": sha256_hex("".join(each.values()).encode()), "files": each}


def code_hashes() -> Row:
    """A: weights, prior, settings and all code the models stand on. B: what feeds and scores them.

    C, made after the freeze: the opened blind world, its references and the amendment's cuts.
    """
    models = (pretrained_network, etas_prior, pretrained_worlds, practice_worlds,
              practice_entrants, sequence_worlds)  # fmt: skip
    feeding = (practice_run, kernels, older_network, normalise)
    later = (BLIND, FOLDER / "references.json", FOLDER / "cuts.json")
    return {
        "A": _hashes([*(Path(str(m.__file__)) for m in models), pretrained_network.WEIGHTS,
                      etas_prior.FILE]),
        "B": _hashes([*(Path(str(m.__file__)) for m in feeding), Path(__file__)]),
        "C": _hashes([f for f in later if f.exists()]),
    }  # fmt: skip


def _git(*args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=True
    ).stdout


@cache
def must_be_frozen() -> None:
    """No judged world is run before the freeze is committed, nor with other models."""
    frozen = json.loads(_git("show", "HEAD:experiments/_pretrained-network/freeze.json"))
    if code_hashes()["A"]["hash"] != frozen["A"]["hash"]:
        msg = "these are not the frozen models"
        raise RuntimeError(msg)


@cache
def may_judge() -> None:
    """The judged seeds are drawn only from a clean tree that holds the amendment."""
    must_be_frozen()
    if _git("status", "--porcelain", "--", "src", "experiments", "docs/evidence").strip():
        msg = "commit first: the tree is not clean"
        raise RuntimeError(msg)
    amendment = _git("show", "HEAD:experiments/_pretrained-network/amendment.md")
    if code_hashes()["B"]["hash"] not in amendment:
        msg = "the amendment does not name this code"
        raise RuntimeError(msg)


def rehearse(world: str, catalogues: int) -> Row:
    """Processor times, and the scatter of the differences that verdicts need. No mean, no sign."""
    out: Row = {}
    for n in SIZES:
        rows, times = zip(*(one(world, n, REHEARSAL, i) for i in range(catalogues)), strict=True)
        means = [_means(r) for r in rows]
        x = {k: np.array([m[k] for m in means]) for k in means[0]}
        scatter = {
            f"{a} less {b}": round(float(np.nanstd(x[a] - x[b], ddof=1)), 5)
            for a in (*NETWORKS, *TOLD) for b in ("etas", "etas-best", *TOLD) if a != b and a in x
        }  # fmt: skip
        out[str(n)] = {
            "seconds": {k: round(float(np.mean([t[k] for t in times])), 3) for k in times[0]},
            "scatter": scatter,
            "failed": sum(k.startswith("failed") for r in rows for k in r),
        }
    return out


def run(work: Path, seconds: float) -> int:
    """Index after index: 0 when all are made, 3 when the time is up, 4 at the ceiling."""
    may_judge()
    work.mkdir(parents=True, exist_ok=True)
    began, code, weights = time.monotonic(), code_hashes(), weights_hash(pretrained())
    spent, wanted = 0.0, {n: catalogues_at(n) for n in SIZES}
    for index in range(max(wanted.values())):
        path = work / f"judged-{index:03d}.json"
        if path.exists():
            held = json.loads(path.read_text(encoding="utf-8"))
            if held["code"] != _short(code):
                msg = f"{path.name} was made by other code"
                raise RuntimeError(msg)
            spent += held["processor_seconds"]
            continue
        if spent >= CEILING_SECONDS:
            return 4
        if time.monotonic() - began > seconds:
            return 3
        start = time.process_time()
        cells = {
            f"{world}-{n}": one(world, n, JUDGING, index)[0]
            for world in WORLDS for n in SIZES if index < wanted[n]
        }  # fmt: skip
        if weights_hash(pretrained()) != weights:
            msg = "the weights learned beforehand were changed"
            raise RuntimeError(msg)
        used = round(time.process_time() - start, 1)
        spent += used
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
SAYS = {"clock": "found", "hidden": "found", "blind": "found", "missing": "learned the gap",
        "nothing": "false pattern", "far": "false pattern"}  # fmt: skip
"""What being clearly above fitted ETAS and the best ETAS is called in each world."""
WITHOUT = ("single", "learned", "adaptive")
"""The entrants that were told nothing beforehand."""


class Cell:
    """The scores of one cell, with every failed answer filled in by both of the plan's rules."""

    def __init__(self, rows: Sequence[Row], seed: int) -> None:
        raw = [_means(r) for r in rows]
        self.seed, self.labels = seed, sorted(raw[0])
        x = {k: np.array([r[k] for r in raw]) for k in self.labels}
        if any(np.isnan(x[k]).any() for k in ("etas", "etas-best", "truth")):
            msg = "a reference failed: there is no rule for that, so no verdict"
            raise RuntimeError(msg)
        self.failed = {k: int(np.isnan(v).sum()) for k, v in x.items()}
        self.tables = []
        for lowest in (False, True):
            filled = {}
            for k, v in x.items():
                gain = v - x["etas"]
                worst = float(np.nanmin(gain)) if np.isfinite(gain).any() else -math.inf
                filled[k] = np.where(np.isnan(v), x["etas"] + (min(worst, 0.0) if lowest else 0), v)
            self.tables.append(filled)
        self.refused = [k for k in self.labels if k not in {"etas", "etas-best", "truth", "filter"}
                        and refused(self.gain(k, "truth"))]  # fmt: skip

    def gain(self, a: str, b: str, table: int = 0) -> FloatArray:
        return np.asarray(self.tables[table][a] - self.tables[table][b])

    def clear(self, a: str, b: str, sign: float = 1.0) -> str:
        """Whether ``a`` is clearly above ``b``, or below it with ``sign`` -1, both ways."""
        at = 10_000 * self.seed + 100 * self.labels.index(a) + self.labels.index(b)
        both = (0, 1) if self.failed[a] or self.failed[b] else (0,)
        found = {clearly(sign * self.gain(a, b, t), at) for t in both}
        return found.pop() if len(found) == 1 else "unclear"

    def above_all(self, a: str, others: Sequence[str]) -> str:
        each = {self.clear(a, b) for b in others}
        return "yes" if each == {"yes"} else "no" if "no" in each else "unclear"

    def harm(self, a: str) -> Row:
        below, found, floors, shares = self.clear(a, "etas", -1.0), set(), [], []
        for t in (0, 1):
            loss = self.gain(a, "etas", t)
            shares.append(float(np.mean(loss < -DEEP_LOSS)))
            floors.append(_limits(loss)["lower_95"])
            deep = shares[-1] >= DEEP_SHARE
            found.add("yes" if below == "yes" or deep else below)
        return {"harm": found.pop() if len(found) == 1 else "unclear", "harm_by_mean": below,
                "share_deep_below_etas": max(shares), "worst": float(self.gain(a, "etas", 1).min()),
                "floor": min(floors), "bad": min(floors) < -BAD}  # fmt: skip


def _limits(x: FloatArray) -> Row:
    found = summary(x)
    return found | {"lower_95": 2.0 * found["mean"] - found["upper_95"]}


def judge_cell(rows: Sequence[Row], world: str, size: int, seed: int) -> Row:
    cell = Cell(rows, seed)
    visible = 0.28 * math.sqrt(200.0 / len(rows))
    out: Row = {"catalogues": len(rows), "refused": cell.refused}
    for a in cell.labels:
        out[a] = {"failed": cell.failed[a]}
        for b in ("etas", "etas-best", "truth", *TOLD):
            if a != b and b in cell.labels:
                d = cell.gain(a, b)
                out[a][f"over {b}"] = _limits(d) | {"visible": visible * float(d.std(ddof=1))}
    entrants_here = [a for a in (*NETWORKS, *TOLD, *STILL, *WITHOUT[1:]) if a in cell.labels]
    good = [a for a in entrants_here if a not in cell.refused]
    told = [b for b in TOLD if b in good]
    for a in entrants_here:
        if a in cell.refused:
            out[a]["verdict"] = "refused as a leak"
            continue
        both = cell.above_all(a, ("etas", "etas-best"))
        out[a] |= {"clearly_over_etas": cell.clear(a, "etas"), "both": both,
                   "clearly_over_etas_best": cell.clear(a, "etas-best"),
                   "verdict": SAYS[world] if both == "yes" else f"not {SAYS[world]}" if both == "no"
                   else "unclear"} | cell.harm(a)  # fmt: skip
        if a in NETWORKS or a == "pretrained-still":
            best = max(told, key=lambda k: float(cell.tables[0][k].mean()))
            more, edge = cell.above_all(a, told), out[a][f"over {best}"]
            out[a] |= {
                "clearly_over": {b: cell.clear(a, b) for b in told}, "more_than_told": more,
                "best_of_the_told": best,
                "only_what_it_was_told": out[a]["clearly_over_etas"] == "yes" and more != "yes"
                and edge["upper_95"] < edge["visible"],
            }  # fmt: skip
    if world in PATTERN:
        top = "filter" if world == "hidden" else "truth"
        out["to_be_found"] = room = float(cell.gain(top, "etas-best").mean())
        for a in good:
            out[a]["share"] = float(cell.gain(a, "etas-best").mean()) / room
        plain = [k for k in WITHOUT if k in good]
        for a in ("pretrained", "pretrained-fit"):
            if a not in good or not plain or world == "blind" or size not in CHAIN:
                continue
            best = max(plain, key=lambda k: float(cell.tables[0][k].mean()))
            ahead = cell.clear(a, best)
            out[a] |= {
                "best_without_beforehand": best, "clearly_ahead_of_it": ahead,
                "ahead": _limits(cell.gain(a, best)),
                "earlier": out[a]["both"] == ahead == out["pretrained-still"].get("both") == "yes"
                and all(out[k]["both"] != "yes" for k in plain),
            }  # fmt: skip
    return out


def events_for(cells: Row, world: str, label: str) -> float | str:
    """How many training events fitted ETAS needs to lie as near the truth as another at 125."""
    near = cells[f"{world}-{SIZES[0]}"][label]["over truth"]["mean"]
    line = [(math.log(n), cells[f"{world}-{n}"]["etas"]["over truth"]["mean"]) for n in SIZES]
    if near <= line[0][1]:
        return f"{SIZES[0]} or fewer"
    for (n0, a), (n1, b) in itertools.pairwise(line):
        if a < near <= b:
            return round(math.exp(n0 + (n1 - n0) * (near - a) / (b - a)))
    return f"more than {SIZES[-1]}"


def answers(cells: Row) -> Row:
    """The three answers of the plan's section 5, in its own words."""
    found: Row = {
        f"{a} in {w}": [n for n in SIZES if cells[f"{w}-{n}"].get(a, {}).get("both") == "yes"]
        for w in WORLDS for a in (*NETWORKS, *TOLD, *STILL, *WITHOUT[1:])
    }  # fmt: skip
    events: Row = {}
    for w in ("clock", "hidden"):
        for a in ("pretrained", "pretrained-fit"):
            at = [n for n in CHAIN if cells[f"{w}-{n}"].get(a, {}).get("earlier")]
            more = [n for n in at if cells[f"{w}-{n}"][a]["more_than_told"] == "yes"]
            says = (
                "yes, more than being told" if more
                else "yes, and a plain model told the same does it too" if at else "not shown"
            )  # fmt: skip
            limits = {n: cells[f"{w}-{n}"][a]["ahead"]["upper_95"] for n in CHAIN
                      if "ahead" in cells[f"{w}-{n}"].get(a, {})}  # fmt: skip
            events[f"{a} in {w}"] = {
                "says": says, "earlier_at": at, "more_than_told_at": more,
                "largest_lead_not_excluded": limits,
            }  # fmt: skip
    outside = {
        f"{a} in {w}-{n}": {k: cells[f"{w}-{n}"][a].get(k) for k in ("harm", "floor", "bad")}
        for w in ("far", "blind") for n in SIZES for a in (*NETWORKS, *TOLD)
        if a in cells[f"{w}-{n}"]
    }  # fmt: skip
    as_good = {
        w: {a: events_for(cells, w, a) for a in ("pretrained", *TOLD, "centre")}
        | {"centre_does_as_well": bool(
            cells[f"{w}-125"]["centre"]["over truth"]["mean"]
            >= cells[f"{w}-125"]["pretrained"]["over truth"]["mean"])}
        for w in WORLDS
    }  # fmt: skip
    return {"1 above fitted and best ETAS at": found, "2 fewer events": events,
            "2 etas needs as many events to score as it does at 125": as_good,
            "3 outside the range": outside}  # fmt: skip


def combine(work: Path, *, short: bool = False) -> Row:
    """All verdicts. Refused while catalogues are missing, unless the run is declared cut short."""
    units = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(work.glob("judged-*.json"))]
    if not units or any(u["code"] != units[0]["code"] for u in units):
        msg = "no units, or units made by different code"
        raise RuntimeError(msg)
    wanted = max(catalogues_at(n) for n in SIZES)
    if [u["index"] for u in units] != list(range(len(units) if short else wanted)):
        msg = "the units are not the declared catalogues"
        raise RuntimeError(msg)
    names = list(units[0]["cells"])
    held = {c: [u["cells"][c] for u in units if c in u["cells"]] for c in names}
    cells = {
        c: judge_cell(rows, c.split("-")[0], int(c.split("-")[1]), k)
        for k, (c, rows) in enumerate(held.items())
    }
    return {
        "data": LABEL, "statement": STATEMENT, "code": units[0]["code"], "cut_short": short,
        "processor_seconds": round(sum(u["processor_seconds"] for u in units), 1),
        "answers": answers(cells), "cells": cells,
        "scores": {
            c: {k: [[round(v, 5) for v in r[k] or []] for r in rows]
                for k in rows[0] if k != "fits" and not k.startswith("failed")}
            for c, rows in held.items()
        },
        "steps": {c: {k: [r["fits"]["steps"][k] for r in rows] for k in rows[0]["fits"]["steps"]}
                  for c, rows in held.items()},
    }  # fmt: skip


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("verb", choices=(
        "settings", "marks", "plain", "ranks", "judge-plain", "blind-mark", "freeze",
        "references", "rehearse", "run", "combine",
    ))  # fmt: skip
    parser.add_argument("--work", type=Path)
    parser.add_argument("--world", choices=WORLDS)
    parser.add_argument("--first", type=int, default=0)
    parser.add_argument("--fitted", type=int, default=50)
    parser.add_argument("--catalogues", type=int, default=20)
    parser.add_argument("--whole", action="store_true", help="of P4: laws of the whole range")
    parser.add_argument("--cut-short", action="store_true")
    parser.add_argument("--size", type=int, choices=SIZES)
    parser.add_argument("--seconds", type=float, default=540.0)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    torch.set_num_threads(1)
    if args.verb == "run":
        return run(args.work, args.seconds)
    verbs: dict[str, Callable[[], Row]] = {
        "settings": settings,
        "marks": lambda: {"P1": mark_simulator(), "P2": mark_answers(),
                          "P3": mark_nothing_carried()},
        "plain": lambda: mark_plain(args.catalogues, args.first, args.size, plain=not args.whole,
                                    fitted=args.fitted),
        "ranks": mark_ranks,
        "judge-plain": lambda: judge_plain(sorted(args.work.glob("plain-*.json"))),
        "blind-mark": mark_blind,
        "freeze": code_hashes,
        "references": references,
        "rehearse": lambda: rehearse(args.world, args.catalogues),
        "combine": lambda: combine(args.work, short=args.cut_short),
    }  # fmt: skip
    text = json.dumps({"data": LABEL, "statement": STATEMENT} | verbs[args.verb](), sort_keys=True)
    if args.out:
        args.out.write_text(text + "\n", encoding="utf-8")
    else:
        print(text)  # noqa: T201
    return 0


if __name__ == "__main__":
    sys.exit(main())
