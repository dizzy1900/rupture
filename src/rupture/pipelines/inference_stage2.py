"""SYNTHETIC. Run stage 2 of the inference calibration in resumable chunks, and assemble its result.

    python -m rupture.pipelines.inference_stage2 time --chunks DIR
    python -m rupture.pipelines.inference_stage2 run --chunks DIR --seconds N --workers K
    python -m rupture.pipelines.inference_stage2 status --chunks DIR
    python -m rupture.pipelines.inference_stage2 assemble --chunks DIR

``time`` runs the first batch of every Bed T configuration, keeps it, and projects the total;
``run`` refuses to start before that. It works in the frozen order and starts no chunk after ``N``
seconds. It exits 0 when nothing is left, 3 while work remains and 4 when the frozen CPU budget is
used up, after which nothing runs again. Until ``assemble`` nothing but times and sizes is printed.
Two pieces of work exist only if a result calls for them. They are printed as "further work" without
their size, but how long the run lasts, and the names of the files in DIR, can still give them away.

Real runs need a clean tree: every chunk names the commit it came from. A chunk counts only for the
same frozen file and the same engine, which is every rupture module the units import.

Keep one DIR for as long as the frozen file is in use: superseded counts and the CPU time they took
are known from it alone. If a bug is found after ``assemble``, commit the result and the fix, then
use the same DIR for ``time``, ``run`` and ``assemble --superseded-reason "KIND: WHAT"``, where KIND
is one of the four kinds of evidence the frozen file accepts for a change of code
(:func:`evidence_kinds`). The new result keeps the rows of the old one.
"""

from __future__ import annotations

import argparse
import ast
import fcntl
import hashlib
import json
import multiprocessing
import os
import platform
import subprocess
import sys
import time
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from concurrent.futures import FIRST_COMPLETED, Future, ProcessPoolExecutor, wait
from contextlib import contextmanager
from dataclasses import dataclass, field
from functools import lru_cache
from importlib import metadata
from pathlib import Path
from typing import Any

import rupture
from rupture.pipelines import inference_stage2_units as units
from rupture.scoring.calibration import stage2_plan as plan
from rupture.scoring.calibration.judge import FAIL
from rupture.scoring.calibration.rows import Counts
from rupture.scoring.calibration.stage1 import render
from rupture.scoring.calibration.stage2_frozen import (
    STAGE2_PATH,
    Stage2,
    find,
    load_stage2,
    number,
)
from rupture.scoring.calibration.stage2_judge import Judge
from rupture.scoring.calibration.stage2_plan import Work

SOURCE = Path(rupture.__file__).resolve().parents[1]
ENGINE_ROOT = "rupture.pipelines.inference_stage2_units"
RUNNER_ROOT = "rupture.pipelines.inference_stage2"
PACKAGES = ("numpy", "scipy", "shapely", "pyyaml", "pydantic")
THREADS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")
DONE, WORK_REMAINS, BUDGET_USED, ASK_THE_OWNER = 0, 3, 4, 5


class RunError(RuntimeError):
    """The run may not start, or its result may not be written."""


# ---------------------------------------------------------------- what code ran
def _module_file(name: str) -> Path | None:
    path = SOURCE.joinpath(*name.split("."))
    for candidate in (path.with_suffix(".py"), path / "__init__.py"):
        # `exists` alone would take the class rupture.domain.Catalog for catalog.py on a Mac
        if candidate.exists() and _spelled(candidate):
            return candidate
    return None


def _spelled(path: Path) -> bool:
    """Whether every folder below the source tree lists the name exactly as written."""
    below = path.relative_to(SOURCE).parts
    return all(
        part in os.listdir(SOURCE.joinpath(*below[:depth])) for depth, part in enumerate(below)
    )


class _Imports(ast.NodeVisitor):
    """Rupture modules a file names in its imports, those for type checkers left out."""

    def __init__(self) -> None:
        self.names: set[str] = set()

    def visit_If(self, node: ast.If) -> None:
        if not (isinstance(node.test, ast.Name) and node.test.id == "TYPE_CHECKING"):
            self.generic_visit(node)

    def visit_Import(self, node: ast.Import) -> None:
        self.names.update(alias.name for alias in node.names)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        if node.level:
            msg = "a relative import cannot be followed here"
            raise RunError(msg)
        base = node.module or ""
        self.names.add(base)
        self.names.update(f"{base}.{alias.name}" for alias in node.names)


def modules_used(start: str) -> dict[str, Path]:
    """``start`` and every rupture module it imports by name, directly or not."""
    found: dict[str, Path] = {}
    waiting = [start]
    while waiting:
        name = waiting.pop()
        path = _module_file(name) if name.partition(".")[0] == "rupture" else None
        if path is None or name in found:
            continue
        found[name] = path
        visitor = _Imports()
        visitor.visit(ast.parse(path.read_text(encoding="utf-8")))
        waiting.extend(visitor.names)
    return dict(sorted(found.items()))


def engine_hash() -> str:
    """Hash of what the engine does. Rewording a docstring does not call for a re-run."""
    digest = hashlib.sha256()
    for name, path in modules_used(ENGINE_ROOT).items():
        tree = ast.parse(path.read_text(encoding="utf-8"))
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


def clean_commit(root: Path) -> str:
    """The commit that is checked out, if the tree is exactly it and it is the code that runs."""
    if (root / "src").resolve() != SOURCE:
        msg = f"the code that runs is in {SOURCE}, not in {root / 'src'}"
        raise RunError(msg)
    dirty = _git(root, "status", "--porcelain")
    if dirty:
        msg = f"the tree must be clean for a run whose counts are kept:\n{dirty}"
        raise RunError(msg)
    frozen_file_commit(root)
    return _git(root, "rev-parse", "HEAD")


def frozen_file_commit(root: Path) -> str:
    """The commit that added the frozen file; an error if any other commit touched it."""
    commits = _git(root, "log", "--format=%H", "--", STAGE2_PATH).split()
    if len(commits) != 1:
        msg = f"{STAGE2_PATH} must have been committed once and never edited, found {commits}"
        raise RunError(msg)
    return commits[0]


@lru_cache(maxsize=1)
def versions() -> dict[str, str]:
    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        **{name: metadata.version(name) for name in PACKAGES},
    }


# ---------------------------------------------------------------- one chunk
@dataclass(frozen=True)
class Finished:
    counts: list[Counts]
    cpu_seconds: float
    seconds: float


@lru_cache(maxsize=1)
def _frozen(root: Path) -> Stage2:
    return load_stage2(root)


def run_chunk(root: Path, paths: Path, code: str, work: Work, chunk: int) -> Finished:
    """Every unit of one chunk, with the CPU time this process spent on it."""
    cpu, wall = time.process_time(), time.monotonic()
    frozen = _frozen(root)
    counts = [
        units.compute(frozen, work.part, work.config, unit, paths=paths, code=code)
        for unit in work.units(chunk)
    ]
    return Finished(counts, time.process_time() - cpu, time.monotonic() - wall)


# ---------------------------------------------------------------- chunks on disk
class Store:
    """Finished chunks of one engine, outside the repository, and what every chunk has cost."""

    def __init__(self, directory: Path, blob: str, engine: str, commit: str) -> None:
        self.directory, self.blob, self.engine, self.commit = directory, blob, engine, commit
        self.held: dict[tuple[str, str], dict[int, Counts]] = defaultdict(dict)
        self.cpu: dict[tuple[str, str], list[float]] = defaultdict(list)
        self.commits: set[str] = set()
        self.versions: Counter[str] = Counter()
        self.other_engines: set[str] = set()
        self.cpu_used = 0.0
        """Every chunk of this frozen file, superseded ones too: they used the machine as well."""
        for path in sorted(directory.glob("*.json")):
            self._read(json.loads(path.read_text(encoding="utf-8")))

    def _read(self, chunk: Mapping[str, Any]) -> None:
        if chunk["blob"] != self.blob:
            return
        self.cpu_used += chunk["cpu_seconds"]
        if chunk["engine"] != self.engine:
            self.other_engines.add(chunk["engine"])
            return
        key = (chunk["part"], chunk["config"])
        self.held[key].update(zip(chunk["units"], chunk["counts"], strict=True))
        self.cpu[key].append(chunk["cpu_seconds"])
        self.commits.add(chunk["commit"])
        self.versions[json.dumps(chunk["versions"], sort_keys=True)] += 1

    def load(self, work: Work) -> Mapping[int, Counts]:
        return self.held.get((work.part, work.config.slug), {})

    def missing(self, work: Work) -> list[int]:
        """Chunks still to be run."""
        held = self.load(work)
        return [
            chunk
            for chunk in range(work.n_chunks)
            if any(unit not in held for unit in work.units(chunk))
        ]

    def write(self, work: Work, chunk: int, done: Finished) -> None:
        content = {
            "label": "SYNTHETIC",
            "blob": self.blob,
            "engine": self.engine,
            "commit": self.commit,
            "versions": versions(),
            "part": work.part,
            "config": work.config.slug,
            "units": list(work.units(chunk)),
            "cpu_seconds": round(done.cpu_seconds, 3),
            "seconds": round(done.seconds, 3),
            "counts": done.counts,
        }
        slug = work.config.slug.replace("/", "_")
        path = self.directory / f"{work.part}~{slug}~{chunk:04d}~{self.engine[:8]}.json"
        partial = path.with_suffix(f".{os.getpid()}.partial")
        partial.write_text(json.dumps(content, separators=(",", ":")), encoding="utf-8")
        os.replace(partial, path)
        self._read(content)


# ---------------------------------------------------------------- a session
@dataclass
class Session:
    root: Path
    chunks: Path
    frozen: Stage2
    store: Store
    say: Callable[[str], None]
    began: float = field(default_factory=time.monotonic)

    @classmethod
    def open(cls, root: Path, chunks: Path, commit: str) -> Session:
        place = chunks.resolve()
        if any((parent / ".git").exists() for parent in (place, *place.parents)):
            msg = f"{chunks} lies inside a git repository; chunks are kept outside"
            raise RunError(msg)
        place.mkdir(parents=True, exist_ok=True)
        frozen = load_stage2(root)
        return cls(root, place, frozen, Store(place, frozen.blob, engine_hash(), commit), _say)

    @property
    def budget(self) -> float:
        return plan.budget_seconds(self.frozen)

    @property
    def budget_is_used(self) -> bool:
        return self.store.cpu_used >= self.budget

    # ------------------------------------------------------------ order
    def stages(self) -> Iterator[list[Work]]:
        """The frozen order. Only two follow-ups are decided from finished counts."""
        yield plan.before_the_gate_is_read(self.frozen)
        judge = Judge(self.frozen, self.store.load)
        yield [*judge.follow_up_after_gate(), *plan.after_the_gate_is_read(self.frozen)]
        yield Judge(self.frozen, self.store.load).follow_up_after_ranks()

    def needed(self) -> list[Work]:
        """Everything the file asks for, as far as finished counts can tell."""
        judge = Judge(self.frozen, self.store.load)
        return [
            *plan.first_runs(self.frozen),
            *judge.follow_up_after_gate(),
            *judge.follow_up_after_ranks(),
        ]

    # ------------------------------------------------------------ running
    def execute(self, works: Iterable[Work], seconds: float, workers: int) -> int:
        """Run what is missing. No chunk starts once the time or the budget is spent."""
        todo = ((work, chunk) for work in works for chunk in self.store.missing(work))
        code = DONE

        def next_chunk() -> tuple[Work, int] | None:
            nonlocal code
            following = next(todo, None)
            if following is None:
                return None
            if self.budget_is_used:
                code = BUDGET_USED
            elif time.monotonic() - self.began >= seconds:
                code = WORK_REMAINS
            return following if code == DONE else None

        if workers == 1:
            while (following := next_chunk()) is not None:
                self._keep(*following, run_chunk(*self._place, *following))
            return code
        for name in THREADS:
            os.environ.setdefault(name, "1")  # inherited by the workers, which import numpy anew
        context = multiprocessing.get_context("spawn")
        running: dict[Future[Finished], tuple[Work, int]] = {}
        with ProcessPoolExecutor(workers, mp_context=context) as pool:
            while True:
                while len(running) < workers and (following := next_chunk()) is not None:
                    running[pool.submit(run_chunk, *self._place, *following)] = following
                if not running:
                    return code
                for future in wait(running, return_when=FIRST_COMPLETED).done:
                    self._keep(*running.pop(future), future.result())

    @property
    def _place(self) -> tuple[Path, Path, str]:
        return self.root, self.chunks / "histories", self.store.engine

    def _keep(self, work: Work, chunk: int, done: Finished) -> None:
        self.store.write(work, chunk, done)
        name = f"{work.part} {work.config.slug}: chunk {chunk + 1} of {work.n_chunks}"
        if work.part in plan.FOLLOW_UPS:  # its size would say which one it is
            name = "further work"
        self.say(
            f"{name}, {done.cpu_seconds:.1f} s of CPU, "
            f"{done.seconds:.1f} s; {self.store.cpu_used / 3600:.2f} CPU-hours used"
        )

    # ------------------------------------------------------------ projection
    def timing_chunks(self) -> list[Work]:
        """The first batch of every Bed T configuration, as work of one unit each."""
        works = [*plan.bed_t(self.frozen, plan.PATHS), *plan.bed_t(self.frozen, plan.RANKS)]
        return [Work(work.part, work.config, 1) for work in works]

    @property
    def timed(self) -> bool:
        return not any(self.store.missing(work) for work in self.timing_chunks())

    @property
    def launched(self) -> bool:
        """Whether this engine has run anything beyond the timing chunks."""
        timing = {(work.part, work.config.slug): {0} for work in self.timing_chunks()}
        return any(set(units) - timing.get(key, set()) for key, units in self.store.held.items())

    def projection(self) -> tuple[float, float]:
        """CPU seconds in all: without a further re-run, and with one of the dearest configuration.

        What a re-run has already used is in the first figure and is not allowed for twice.
        """
        total, untimed, dearest = self.store.cpu_used, False, 0.0
        for work in plan.first_runs(self.frozen):
            left = len(self.store.missing(work))
            spent = self.store.cpu[(work.part, work.config.slug)]
            untimed |= bool(left) and not spent
            each = sum(spent) / len(spent) if spent else 0.0
            total += left * each
            if work.part == plan.RANKS:
                dearest = max(dearest, each * plan.rerun(self.frozen, work.config).n_chunks)
        if untimed:  # the rows that need counts alone are not timed beforehand
            text = self.frozen.raw["execution"]["compute_estimate"]
            hours = number(text, r"CEIL-I [\d.]+ to ([\d.]+)")
            hours += number(text, r"INT on Bed I about ([\d.]+)\.?;")
            total += 3600.0 * hours
        rerun = sum(sum(spent) for (part, _), spent in self.store.cpu.items() if part == plan.RERUN)
        return total, total + max(0.0, dearest - rerun)

    def say_projection(self) -> bool:
        """Print it, and answer whether it fits the budget."""
        without, with_one = self.projection()
        self.say(
            f"projected total: {without / 3600:.1f} CPU-hours, {with_one / 3600:.1f} if one Bed T "
            f"configuration has to be run again; the budget is {self.budget / 3600:g}"
        )
        return with_one <= self.budget


# ---------------------------------------------------------------- actions
@contextmanager
def _alone(chunks: Path) -> Iterator[None]:
    """One program at a time on a folder of chunks. The lock dies with the program."""
    chunks.mkdir(parents=True, exist_ok=True)
    with (chunks / ".lock").open("w") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            msg = f"another run is using {chunks}"
            raise RunError(msg) from error
        yield


def time_first_batches(root: Path, chunks: Path, workers: int = 1) -> int:
    with _alone(chunks):
        session = Session.open(root, chunks, clean_commit(root))
        earlier_result(session)
        code = session.execute(session.timing_chunks(), float("inf"), workers)
        if code == DONE and not session.say_projection():
            session.say("above the budget: ask the owner before launch")
            return ASK_THE_OWNER
        return code


def run(
    root: Path, chunks: Path, seconds: float, workers: int, *, owner_was_asked: bool = False
) -> int:
    with _alone(chunks):
        session = Session.open(root, chunks, clean_commit(root))
        earlier_result(session)
        if not session.timed:
            msg = "time the first batch of every Bed T configuration before launch"
            raise RunError(msg)
        # The owner is asked before launch. After it only the budget itself ends the run.
        if not session.say_projection() and not session.launched and not owner_was_asked:
            session.say("above the budget: ask the owner, then add --owner-was-asked")
            return ASK_THE_OWNER
        for stage in session.stages():
            code = session.execute(stage, seconds, workers)
            if code != DONE:
                session.say("the CPU budget is used up" if code == BUDGET_USED else "work remains")
                return code
        session.say("nothing is left to run")
        return DONE


def status(root: Path, chunks: Path) -> int:
    """Chunks and CPU time. Whether anything beyond the first runs exists is not said."""
    session = Session.open(root, chunks, "")
    for work in plan.first_runs(session.frozen):
        done = work.n_chunks - len(session.store.missing(work))
        cpu = sum(session.store.cpu[(work.part, work.config.slug)])
        session.say(
            f"{work.part} {work.config.slug}: {done} of {work.n_chunks} chunks, {cpu:.0f} s of CPU"
        )
    session.say(f"{session.store.cpu_used / 3600:.2f} CPU-hours used")
    if session.timed:
        session.say_projection()
    else:
        session.say("not every Bed T configuration has been timed")
    return DONE


def earlier_result(session: Session) -> dict[str, Any] | None:
    """The result file, if there is one. An error if its chunks are not in this folder."""
    path = session.root / str(session.frozen.raw["result_file"])
    if not path.exists():
        return None
    result: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    if result["code"]["engine_sha256"] not in {session.store.engine, *session.store.other_engines}:
        msg = (
            f"{path} was assembled from chunks that are not in {session.chunks}; use their folder, "
            "or their counts and CPU time would be lost"
        )
        raise RunError(msg)
    return result


def evidence_kinds(frozen: Stage2) -> tuple[str, ...]:
    """What the file lets code be changed for after a run."""
    text = " ".join(frozen.raw["judging_rules"]["bugs"].split())
    (listed,) = find(text, r"other than a merit result: ([^.]+)\.")
    return tuple(listed.replace(" or ", ", ").split(", "))


def _reason(frozen: Stage2, text: str | None) -> tuple[str, str]:
    """``(kind of evidence, what it showed)``."""
    kinds = evidence_kinds(frozen)
    kind, _, what = (text or "").partition(":")
    if kind not in kinds or not what.strip():
        msg = (
            "there are counts of superseded code; give --superseded-reason 'KIND: WHAT', "
            f"KIND being one of {', '.join(kinds)}"
        )
        raise RunError(msg)
    return kind, what.strip()


def assemble(root: Path, chunks: Path, superseded_reason: str | None = None) -> Path:
    """Judge everything and write the result file.

    It is written once, unless the code has been changed since. Then the new file holds the rows of
    the old one too, with the evidence that called for the change.
    """
    with _alone(chunks):
        commit = clean_commit(root)
        session = Session.open(root, chunks, commit)
        frozen, store = session.frozen, session.store
        path = root / str(frozen.raw["result_file"])
        used = {name: _sha256(file) for name, file in modules_used(RUNNER_ROOT).items()}
        earlier = earlier_result(session)
        if earlier is not None and (store.engine, used) == (
            earlier["code"]["engine_sha256"],
            earlier["code"]["module_sha256"],
        ):
            msg = f"{path} exists and the code is the same; a result is written once"
            raise RunError(msg)
        unfinished = [work for work in session.needed() if store.missing(work)]
        if unfinished and not session.budget_is_used:
            msg = "chunks are missing and the budget is not used up: nothing is judged"
            raise RunError(msg)
        superseded = _superseded(session, earlier, superseded_reason)
        judge = Judge(frozen, store.load)
        result = {
            "label": "SYNTHETIC",
            "file_id": frozen.raw["file_id"],
            "frozen_file": {
                "path": STAGE2_PATH,
                "git_blob": frozen.blob,
                "commit": frozen_file_commit(root),
            },
            "code": {
                "run_commits": sorted(store.commits),
                "assembled_at_commit": commit,
                "engine_sha256": store.engine,
                "engine_modules": list(modules_used(ENGINE_ROOT)),
                "module_sha256": used,
            },
            "versions_recorded_by_chunks": [
                {"chunks": n, **json.loads(text)} for text, n in sorted(store.versions.items())
            ],
            "cpu_hours": {
                "used": round(store.cpu_used / 3600, 3),
                "budget": session.budget / 3600,
                "by_part": _by_part(store),
            },
            "ended_early": bool(unfinished),
            "not_finished": [f"{work.part} {work.config.slug}" for work in unfinished],
            "a_pass_means": " ".join(frozen.raw["provenance_and_scope"]["a_pass_means"].split()),
            "rows": judge.rows(),
            "positive_controls": judge.controls,
            "predictions": judge.predictions(),
            "superseded": superseded,
        }
        partial = path.with_suffix(".partial")
        partial.write_text(render(result) + "\n", encoding="utf-8")
        os.replace(partial, path)
        return path


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _by_part(store: Store) -> dict[str, float]:
    seconds: dict[str, float] = defaultdict(float)
    for (part, _), spent in store.cpu.items():
        seconds[part] += sum(spent)
    return {part: round(s / 3600, 3) for part, s in sorted(seconds.items())}


def _superseded(
    session: Session, earlier: Mapping[str, Any] | None, reason: str | None
) -> list[dict[str, Any]]:
    """What earlier code gave: as a result file has it, else from the chunks it left."""
    told = list(earlier["superseded"]) if earlier else []
    new: list[dict[str, Any]] = []
    if earlier:
        code = ("engine_sha256", "run_commits", "assembled_at_commit")
        kept = {key: earlier[key] for key in ("rows", "positive_controls")}
        new.append({key: earlier["code"][key] for key in code} | kept)
    known = {entry["engine_sha256"] for entry in (*told, *new)}
    for engine in sorted(session.store.other_engines - known):
        old = Store(session.chunks, session.frozen.blob, engine, "")
        judge = Judge(session.frozen, old.load)
        new.append(
            {
                "engine_sha256": engine,
                "run_commits": sorted(old.commits),
                "rows": judge.rows(),
                "positive_controls": judge.controls,
            }
        )
    if not new:
        return told
    kind, what = _reason(session.frozen, reason)
    if all(kind in entry["rows"] and entry["rows"][kind]["status"] != FAIL for entry in new):
        msg = f"{kind} did not fail in the superseded counts, so it is no evidence of a bug"
        raise RunError(msg)
    head = {"label": "SYNTHETIC", "shown_by": kind, "reason": what}
    return [*told, *({**head, **entry} for entry in new)]


def _say(line: str) -> None:
    sys.stdout.write(line + "\n")
    sys.stdout.flush()


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="inference_stage2", description="SYNTHETIC calibration, stage 2"
    )
    parser.add_argument("action", choices=("time", "run", "status", "assemble"))
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--chunks", type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=55.0)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--owner-was-asked", action="store_true")
    parser.add_argument("--superseded-reason", metavar="'KIND: WHAT'")
    options = parser.parse_args(argv)
    root, chunks = options.root.resolve(), options.chunks
    try:
        if options.action == "time":
            return time_first_batches(root, chunks, options.workers)
        if options.action == "run":
            asked = options.owner_was_asked
            return run(root, chunks, options.seconds, options.workers, owner_was_asked=asked)
        if options.action == "status":
            return status(root, chunks)
        _say(str(assemble(root, chunks, options.superseded_reason)))
    except RunError as error:
        sys.stderr.write(f"{error}\n")
        return 1
    return DONE


if __name__ == "__main__":
    raise SystemExit(main())
