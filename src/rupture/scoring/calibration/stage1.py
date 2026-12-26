"""SYNTHETIC. Run stage 1 in resumable chunks and assemble its result file.

    python -m rupture.scoring.calibration.stage1 run --chunks DIR [--seconds 55] [--rows IMP-1 ...]
    python -m rupture.scoring.calibration.stage1 pilot --rows CAL-A
    python -m rupture.scoring.calibration.stage1 assemble --chunks DIR

``run`` works through the frozen order until its time is spent, writing one chunk file atomically
every ``--chunk-seconds`` or so; call it again to go on. It exits 3 while work remains and 0 when
none does. Batches already stored for the same frozen file and the same code are skipped. It
refuses to run code that is not committed, because the result names the commit that produced it.
``pilot`` prints timings and never a count, on seeds of its own.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
from collections import defaultdict
from collections.abc import Callable, Iterator, Sequence
from dataclasses import replace
from importlib import metadata
from pathlib import Path
from typing import Any

from rupture.scoring.calibration import identities, judge, plan
from rupture.scoring.calibration.frozen import FROZEN_PATH, Frozen, load_frozen
from rupture.scoring.calibration.plan import Work
from rupture.scoring.calibration.rows import Counts

ENGINE = (
    "src/rupture/scoring/rank.py",
    "src/rupture/scoring/calibration/bed_i.py",
    "src/rupture/scoring/calibration/candidates.py",
    "src/rupture/scoring/calibration/frozen.py",
    "src/rupture/scoring/calibration/rows.py",
    "src/rupture/scoring/calibration/plan.py",
)
"""The files a count depends on. Their hash, comments and docstrings aside, is in every chunk."""

JUDGING = (
    "src/rupture/scoring/calibration/judge.py",
    "src/rupture/scoring/calibration/identities.py",
    "src/rupture/scoring/calibration/stage1.py",
)
PACKAGES = ("numpy", "scipy", "pycsep", "pyyaml")
WORK_REMAINS = 3


def engine_hash(root: Path) -> str:
    """Hash of what the engine does. Rewording a docstring does not call for a re-run."""
    digest = hashlib.sha256()
    for name in ENGINE:
        tree = ast.parse((root / name).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            body = getattr(node, "body", None)
            if isinstance(body, list):
                node.body = [n for n in body if not _is_prose(n)]  # type: ignore[attr-defined]
        digest.update(name.encode() + b"\0" + ast.dump(tree).encode() + b"\0")
    return digest.hexdigest()


def _is_prose(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, str)
    )


def _git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, text=True, check=True
    ).stdout.strip()


def committed_code(root: Path, files: Sequence[str]) -> str:
    """The last commit that touched ``files``; raises if any differs from what is committed."""
    dirty = _git(root, "status", "--porcelain", "--", *files, FROZEN_PATH)
    if dirty:
        msg = f"commit the code before a run whose result is kept:\n{dirty}"
        raise RuntimeError(msg)
    return _git(root, "log", "-1", "--format=%H", "--", *files)


# ---------------------------------------------------------------- chunks
class Store:
    """Finished batches on disk, outside the repository."""

    def __init__(self, directory: Path, frozen: Frozen, engine: str, commit: str) -> None:
        self.directory, self.blob, self.engine = directory, frozen.blob, engine
        self.commit = commit
        self.commits: set[str] = set()
        self._cache: dict[tuple[str, str], dict[int, Counts]] = {}
        self.seconds: dict[str, float] = defaultdict(float)
        for path in sorted(directory.glob("*.json")):
            self._read(path)

    def _read(self, path: Path) -> None:
        chunk = json.loads(path.read_text(encoding="utf-8"))
        if chunk["blob"] != self.blob or chunk["engine"] != self.engine:
            return
        held = self._cache.setdefault((chunk["row"], chunk["config"]), {})
        held.update({chunk["start"] + i: counts for i, counts in enumerate(chunk["batches"])})
        self.seconds[chunk["row"]] += chunk["seconds"]
        self.commits.add(chunk["commit"])

    def load(self, work: Work) -> dict[int, Counts]:
        return self._cache.get((work.row, _config_key(work)), {})

    def write(self, work: Work, start: int, batches: list[Counts], seconds: float) -> None:
        chunk = {
            "label": "SYNTHETIC",
            "blob": self.blob,
            "engine": self.engine,
            "commit": self.commit,
            "row": work.row,
            "config": _config_key(work),
            "start": start,
            "seconds": round(seconds, 2),
            "batches": batches,
        }
        name = f"{work.row}~{_config_key(work)}~{start:04d}~{self.engine[:8]}.json"
        path = self.directory / name.replace("/", "_").replace(":", "-").replace("|", "_")
        partial = path.with_suffix(".partial")
        partial.write_text(json.dumps(chunk, separators=(",", ":")), encoding="utf-8")
        os.replace(partial, path)
        self._read(path)


def _config_key(work: Work) -> str:
    """A re-run of a family row covers one pair only, so the pair is part of its identity."""
    pair = work.pairs[0].key if work.row.endswith(":rerun") and work.pairs else ""
    return work.config.slug + (f"#{pair}" if pair else "")


# ---------------------------------------------------------------- run
def _reruns(frozen: Frozen, row: str, load: judge.Load) -> list[Work]:
    """The re-runs a finished seed row calls for."""
    results: list[judge.RowResult] = []
    if row == "IMP-1":
        results = [judge.imp_1(frozen, load)]
    elif row == "CAL-A":
        results = list(judge.cal_a(frozen, load).values())
    elif row == "CAL-E":
        results = [judge.cal_e(frozen, load)]
    elif row == "CAL-CD":
        results = [judge.cal_c(frozen, load)["b"], judge.cal_d(frozen, load)]
    elif row == "CAL-C-e":
        results = [judge.cal_c(frozen, load)["e"]]
    return [result.needs for result in results if result.needs is not None]


def pending(frozen: Frozen, store: Store, chosen: Sequence[str]) -> Iterator[tuple[Work, int]]:
    """``(work, first missing batch)`` in the frozen order, first runs before their re-runs."""
    for row in plan.STAGE_ORDER:
        if row not in chosen:
            continue
        for work in plan.first_runs(frozen, row):
            yield from _missing(work, store)
        for work in _reruns(frozen, row, store.load):
            yield from _missing(work, store)


def _missing(work: Work, store: Store) -> Iterator[tuple[Work, int]]:
    while True:
        held = store.load(work)
        absent = [b for b in range(work.n_batches) if b not in held]
        if not absent:
            return
        yield work, absent[0]


def run(
    root: Path, chunks: Path, chosen: Sequence[str], seconds: float, chunk_seconds: float
) -> int:
    commit = committed_code(root, ENGINE)
    chunks.mkdir(parents=True, exist_ok=True)
    frozen = load_frozen(root)
    store = Store(chunks, frozen, engine_hash(root), commit)
    began = time.monotonic()
    for work, start in pending(frozen, store, chosen):
        done: list[Counts] = []
        chunk_began = time.monotonic()
        held = store.load(work)
        batch = start
        while batch < work.n_batches and batch not in held:
            done.append(work.run(frozen, batch))
            batch += 1
            now = time.monotonic()
            if now - began >= seconds or now - chunk_began >= chunk_seconds:
                break
        store.write(work, start, done, time.monotonic() - chunk_began)
        _say(f"{work.row} {work.config.slug} batches {start}-{batch - 1} of {work.n_batches}")
        if time.monotonic() - began >= seconds:
            return WORK_REMAINS
    _say("complete: " + " ".join(chosen))
    return 0


def pilot(root: Path, chosen: Sequence[str]) -> int:
    """Seconds per batch on throwaway seeds. Prints no count."""
    frozen = replace(load_frozen(root), blob="pilot")
    for row in chosen:
        for work in plan.first_runs(frozen, row):
            began = time.monotonic()
            work.run(frozen, 0)
            took = time.monotonic() - began
            _say(f"{row} {work.config.slug}: {took:.2f} s a batch, {work.n_batches} batches")
    return 0


def _say(line: str) -> None:
    sys.stdout.write(line + "\n")
    sys.stdout.flush()


# ---------------------------------------------------------------- result
def _entry(result: judge.RowResult, consequence: str | None = None) -> dict[str, Any]:
    out: dict[str, Any] = {"label": "SYNTHETIC", "status": result.status}
    if result.status == judge.FAIL and consequence is not None:
        out["consequence"] = " ".join(consequence.split())
    if result.rerun is not None:
        out["rerun"] = result.rerun
    return out | result.extra | {"cells": result.cells}


def assemble(root: Path, chunks: Path) -> dict[str, Any]:
    """The result file, from the chunks and the frozen limits."""
    frozen = load_frozen(root)
    store = Store(chunks, frozen, engine_hash(root), committed_code(root, ENGINE))
    load = store.load
    cal_a, cal_c = judge.cal_a(frozen, load), judge.cal_c(frozen, load)
    a_row, b_row, c_row = frozen.row("CAL-A"), frozen.row("CAL-B"), frozen.row("CAL-C")
    results: dict[str, Any] = {
        "IMP-ID": identities.check(frozen),
        "IMP-1": _entry(judge.imp_1(frozen, load), frozen.row("IMP-1")["if_it_fails"]),
    }
    for name, result in cal_a.items():
        results[f"CAL-A {name}"] = _entry(result, a_row["if_it_fails"])
    results["CAL-B"] = _entry(judge.cal_b(frozen, load)) | {
        "if_met": " ".join(b_row["if_met"].split()),
        "if_not_met": " ".join(b_row["if_not_met"].split()),
    }
    results["CAL-C b"] = _entry(cal_c["b"], c_row["b_if_it_fails"])
    results["CAL-C e"] = _entry(cal_c["e"], c_row["e_three_regions"]["if_it_fails"])
    results["CAL-D"] = _entry(judge.cal_d(frozen, load), frozen.row("CAL-D")["if_it_fails"])
    results["CAL-E"] = _entry(judge.cal_e(frozen, load), frozen.row("CAL-E")["if_it_fails"])
    results["CAL-G"] = {
        "label": "SYNTHETIC",
        "status": judge.NOT_RUN,
        "reason": " ".join(frozen.row("CAL-G")["status"].split()),
        "cells": [],
    }
    return {
        "label": "SYNTHETIC",
        "file_id": frozen.raw["file_id"],
        "frozen_file": {
            "path": FROZEN_PATH,
            "git_blob": frozen.blob,
            "commit": _git(root, "log", "--diff-filter=A", "--format=%H", "--", FROZEN_PATH),
        },
        "code": {
            "engine_commits": sorted(store.commits),
            "engine_sha256": engine_hash(root),
            "engine_files": list(ENGINE),
            "judging_commit": committed_code(root, JUDGING),
        },
        "versions": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            **{name: metadata.version(name) for name in PACKAGES},
        },
        "versions_describe": (
            "the environment that assembled this file; batches record their code and frozen file, "
            "not their package versions"
        ),
        "seconds_by_row": {row: round(s, 1) for row, s in sorted(store.seconds.items())},
        "superseded": [],
        "rows": results,
        "positive_controls": {
            name: _entry(judge.control(frozen, name, load)) for name in ("PC-2", "PC-3", "PC-4")
        },
    }


def render(result: Any, depth: int = 0) -> str:
    """JSON with one cell to a line, so that a diff of the result file can be read."""
    pad = " " * depth
    if isinstance(result, dict) and result and depth < 4:
        body = [f"{pad} {json.dumps(k)}: {render(v, depth + 1)}" for k, v in result.items()]
        return "{\n" + ",\n".join(body) + f"\n{pad}}}"
    if isinstance(result, list) and result and isinstance(result[0], dict):
        lines = [f"{pad} {json.dumps(item)}" for item in result]
        return "[\n" + ",\n".join(lines) + f"\n{pad}]"
    return json.dumps(result, ensure_ascii=False)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="stage1", description="SYNTHETIC calibration, stage 1")
    parser.add_argument("action", choices=("run", "pilot", "assemble"))
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--chunks", type=Path)
    parser.add_argument("--seconds", type=float, default=55.0)
    parser.add_argument("--chunk-seconds", type=float, default=55.0)
    parser.add_argument("--rows", nargs="+", choices=plan.STAGE_ORDER, default=plan.STAGE_ORDER)
    options = parser.parse_args(argv)
    if options.action == "pilot":
        return pilot(options.root, options.rows)
    if options.chunks is None:
        parser.error("--chunks is required")
    actions: dict[str, Callable[[], int]] = {
        "run": lambda: run(
            options.root, options.chunks, options.rows, options.seconds, options.chunk_seconds
        ),
        "assemble": lambda: _write_result(options.root, options.chunks),
    }
    return actions[options.action]()


def _write_result(root: Path, chunks: Path) -> int:
    result = assemble(root, chunks)
    path = root / load_frozen(root).raw["result_file"]
    path.write_text(render(result) + "\n", encoding="utf-8")
    _say(str(path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
