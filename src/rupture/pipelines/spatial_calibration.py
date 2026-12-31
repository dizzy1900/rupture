"""SYNTHETIC. Run the spatial calibration in resumable chunks, and judge it.

    python -m rupture.pipelines.spatial_calibration time --chunks DIR
    python -m rupture.pipelines.spatial_calibration run --chunks DIR --seconds N --part 1/2
    python -m rupture.pipelines.spatial_calibration assemble --chunks DIR

The frozen file is ``experiments/_inference-calibration/2026-12-31-spatial-v2.yaml``. ``time`` runs
the first Bed S batch of every configuration, keeps it and projects the total. ``run`` starts no
chunk after ``N`` seconds and exits 3 while work remains; ``--part i/n`` takes every n-th chunk, so
that two processes can share the work. Until ``assemble`` only times are printed. A chunk counts
only for the same frozen file and the same code.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from importlib import metadata
from pathlib import Path
from typing import Any

import numpy as np
from scipy.stats import beta

from rupture.pipelines.inference_stage2 import clean_commit, modules_used
from rupture.pipelines.spatial_bed_s import PAIRS, RIVALS
from rupture.pipelines.spatial_units import (
    BEDS,
    CANDIDATES,
    EXPONENTS,
    REPLICATES,
    REPLICATES_S,
    VARIANTS,
    Chunk,
    Engine,
    all_chunks,
    is_config,
)
from rupture.scoring.calibration import spatial_votes as votes

WORK_REMAINS = 3
YEAR = 365.25


# ---------------------------------------------------------------- chunks on disk
def engine_hash() -> str:
    """Of every rupture module the units import; the judge is not among them."""
    digest = hashlib.sha256()
    for name, path in modules_used("rupture.pipelines.spatial_units").items():
        digest.update(f"{name}\0".encode() + path.read_bytes() + b"\0")
    return digest.hexdigest()


class Store:
    def __init__(self, folder: Path, blob: str, engine: str, commit: str = "") -> None:
        self.folder, self.blob, self.engine, self.commit = folder, blob, engine, commit

    def load(self, chunk: Chunk) -> dict[str, Any] | None:
        """A finished chunk of this file and code, or nothing."""
        path = self.folder / chunk.name
        if not path.exists():
            return None
        held: dict[str, Any] = json.loads(path.read_text())
        return held if (held["blob"], held["engine"]) == (self.blob, self.engine) else None

    def save(self, chunk: Chunk, data: Mapping[str, Any], cpu: float) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        path = self.folder / chunk.name
        partial = path.with_suffix(f".{os.getpid()}.partial")
        head = {"label": "SYNTHETIC", "blob": self.blob, "engine": self.engine}
        body = {**head, "commit": self.commit, "cpu_seconds": round(cpu, 2), "data": data}
        partial.write_text(json.dumps(body))
        os.replace(partial, path)


def _do(engine: Engine, store: Store, chunk: Chunk) -> float:
    began = time.process_time()
    data = engine.run(chunk)
    cpu = time.process_time() - began
    store.save(chunk, data, cpu)
    return cpu


# ---------------------------------------------------------------- judging
def interval(count: int, n: int, level: float = 0.998) -> tuple[float, float]:
    """Exact (Clopper-Pearson) two-sided interval."""
    tail = (1.0 - level) / 2.0
    low = 0.0 if count == 0 else float(beta.ppf(tail, count, n - count + 1))
    high = 1.0 if count == n else float(beta.ppf(1.0 - tail, count + 1, n - count))
    return low, high


class Judge:
    """Every row of the frozen file from the counts alone."""

    def __init__(self, engine: Engine, load: Callable[[Chunk], dict[str, Any] | None]) -> None:
        self.engine, self.frozen = engine, engine.frozen
        self.held: dict[Chunk, dict[str, Any]] = {}
        self.missing: list[str] = []
        for chunk in all_chunks(self.frozen):
            got = load(chunk)
            if got is None:
                self.missing.append(chunk.name)
            else:
                self.held[chunk] = got["data"]

    def _of(self, kind: str) -> dict[str, dict[str, Any]]:
        return {c.config: d for c, d in self.held.items() if c.kind == kind}

    def _complete(self, kind: str) -> bool:
        return not any(name.startswith(f"{kind}__") for name in self.missing)

    # ------------------------------------------------------------ rows
    def ceil_s(self) -> dict[str, Any]:
        most = self.frozen.raw["limits"]["ceiling"]["closed_at_most"]
        cells = {
            config: {
                law: {"upper": u, "lower": low, "closed": u <= most}
                for law, (u, low) in data.items()
            }
            for config, data in self._of("ceil").items()
        }
        summary: dict[str, dict[str, bool]] = {}
        for length in (55, 110):
            for bed in BEDS:
                asked = [
                    cells[is_config(e, bed, length)][f"nepal_etas_i/{v}"]["closed"]
                    for e in EXPONENTS
                    for v in VARIANTS
                ]
                summary.setdefault(f"W{length}", {})[bed] = all(asked)
        return {
            "cells": cells,
            "etas_i_closed_at_both_exponents_and_variants": summary,
            "etas_i_closed_on_every_bed": {k: all(v.values()) for k, v in summary.items()},
            "windows_needed": self._needed_by_best(),
        }

    def _needed_by_best(self) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for e in EXPONENTS:
            for bed in ("quiet", "mean6", "active"):
                per_window = float(self.engine.clusters(is_config(e, bed, 55)).rate[0])
                for name, law in self.engine.laws.items():
                    w = votes.clusters_needed_by_best_test(law) / per_window
                    out.setdefault(f"{e}/{bed}", {})[name] = _length(w)
        return out

    def level_i(self) -> dict[str, Any]:
        most = self.frozen.raw["limits"]["level"]["n10000"]
        out: dict[str, Any] = {"limit": most, "replicates": REPLICATES}
        for candidate in CANDIDATES:
            cells = {
                f"{config}|{law}|{side}": counts[candidate][k]
                for config, data in self._of("level").items()
                for law, counts in data.items()
                for k, side in enumerate("AB")
            }
            out[candidate] = self._verdict(cells, most, self._complete("level"))
        return out

    @staticmethod
    def _verdict(cells: Mapping[str, int], most: int, complete: bool) -> dict[str, Any]:
        failed = {k: v for k, v in cells.items() if v > most}
        status = "fail" if failed else ("pass" if complete else "not_run")
        worst = max(cells, key=lambda k: cells[k]) if cells else None
        return {
            "status": status,
            "cells": len(cells),
            "failed_cells": failed,
            "highest": None if worst is None else {worst: cells[worst]},
            "counts": dict(cells),
        }

    def power_i(self) -> dict[str, Any]:
        need = self.frozen.raw["limits"]["detection"]["n10000"]
        ceil = self._of("ceil")
        out: dict[str, Any] = {"informative_at_least": need, "replicates": REPLICATES}
        above = []
        for candidate in CANDIDATES:
            cells = {}
            for config, data in self._of("power").items():
                for law, counts in data.items():
                    n = counts[candidate][0]
                    cells[f"{config}|{law}"] = n
                    if config in ceil:
                        top = ceil[config][law][0] / 20_000
                        noise = 3.0 * math.sqrt(top * (1 - top) * (1 / 20_000 + 1 / REPLICATES))
                        if n / REPLICATES > top + noise + 1e-9:
                            above.append(f"{candidate}|{config}|{law}")
            out[candidate] = {
                "informative": sorted(k for k, n in cells.items() if n >= need),
                "claims_for_the_right_forecast": cells,
            }
        out["above_the_ceiling"] = above
        out["windows_needed"] = self._needed_by_candidates()
        return out

    def _needed_by_candidates(self) -> dict[str, Any]:
        f, out = self.frozen, {}
        for config, data in self._of("power").items():
            exponents, bed, length, _ = config.split("/")
            if bed == "concentrated" or length != "W110":
                continue
            per_window = float(self.engine.clusters(config).rate[0])
            for name, law in self.engine.laws.items():
                logs = np.log1p(f.bet * np.clip(law.r, -f.clip, f.clip))
                mean = float(law.p @ logs)
                variance = float(law.p @ logs**2)  # of a Poisson number of votes
                counts = data[name]
                out[f"{exponents}/{bed}|{name}"] = {
                    "CLUSTER-BET": _length(
                        votes.units_needed(mean, variance, f.log_threshold) / per_window
                    ),
                    "WINDOW-BET": _length(
                        votes.units_needed(
                            counts["window_log_mean"],
                            counts["window_log_variance"],
                            f.log_threshold,
                        )
                    ),
                }
        return out

    def imp_grid(self) -> dict[str, Any]:
        marks = self.frozen.raw["rows"]["IMP-GRID"]["pass_if"]
        cells = {
            f"{config}|{name}": {"median": float(np.median(x)), "largest": max(x)}
            for config, data in self._of("grid").items()
            for name, x in data.items()
        }
        good = all(
            c["median"] <= marks["median_at_most"] and c["largest"] <= marks["largest_at_most"]
            for c in cells.values()
        )
        complete = self._complete("grid")
        return {"status": "fail" if not good else "pass" if complete else "not_run", "cells": cells}

    def truth_s(self) -> dict[str, Any]:
        raw = self.frozen.raw
        most, need = raw["limits"]["level"]["n4000"], raw["limits"]["detection"]["n4000"]
        judged: dict[str, dict[str, int]] = {c: {} for c in CANDIDATES}
        out: dict[str, Any] = {"limit": most, "replicates": REPLICATES_S, "leaning": {}}
        detections, lean_of, no_tie, dominated = {}, {}, {}, {}
        for config in raw["beds"]["bed_S"]["configurations"]:
            parts = [d for c, d in self.held.items() if c.kind == "truth" and c.config == config]
            if not parts:
                continue
            claims = np.concatenate([np.array(p["claims"]) for p in parts])
            lean = np.concatenate([np.array(p["lean"]) for p in parts])
            big = np.concatenate([np.array(p["dominated"]) for p in parts]).astype(bool)
            absent = np.concatenate([np.array(p["no_tie"]) for p in parts]).sum(axis=0)
            windows = int(np.concatenate([p["windows_with_targets"] for p in parts]).sum())
            no_tie[config] = {
                "windows_with_targets": windows,
                "tie_width": int(absent[0]),
                "tie_block": int(absent[1]),
            }
            dom: dict[str, Any] = {"schedules": int(big.sum()), "counts": {}}
            for p, pair in enumerate(PAIRS):
                for c, candidate in enumerate(CANDIDATES):
                    counts = claims[:, p, c].sum(axis=0)
                    key = f"{config}|{pair}"
                    lean_of[f"{candidate}|{key}"] = float(lean[:, p, c].mean())
                    sides = "B" if pair in RIVALS else "AB"
                    if pair in RIVALS:
                        detections[f"{candidate}|{key}"] = int(counts[0])
                    for side in sides:
                        k = "AB".index(side)
                        n = int(counts[k])
                        if big.sum() and config.endswith("quiet"):
                            hits = int(claims[big, p, c, k].sum())
                            dom["counts"][f"{candidate}|{pair}|{side}"] = hits
                        easier = lean_of[f"{candidate}|{key}"] * (1 if side == "A" else -1) < -0.5
                        if pair not in RIVALS and easier and n <= most:
                            out["leaning"][f"{candidate}|{key}|{side}"] = n
                        else:
                            judged[candidate][f"{key}|{side}"] = n
            if config.endswith("quiet"):
                dominated[config] = _dominated(dom)
        blocked = self.imp_grid()["status"] != "pass"
        for candidate in CANDIDATES:
            verdict = self._verdict(judged[candidate], most, self._complete("truth"))
            out[candidate] = {**verdict, "status": "blocked" if blocked else verdict["status"]}
        out["claims_for_true"] = {
            k: {"count": n, "informative": n >= need} for k, n in detections.items()
        }
        out["mean_lean"] = lean_of
        out["windows_without_a_tie"] = no_tie
        out["DOM-S"] = dominated
        return out

    def controls(self) -> dict[str, Any]:
        level = self._of("level")
        out = {}
        for name, config, law, key in (
            ("PC-E", is_config("turkiye", "concentrated", 55), "normal/0.1", "events_z"),
            ("PC-Z", is_config("turkiye", "quiet", 55), "hole/0.03", "clusters_z"),
        ):
            least = self.frozen.raw["positive_controls"][name]["fires_if_count_at_least"]
            count = level[config][law][key]
            out[name] = {"count": count, "replicates": REPLICATES, "fired": count >= least}
        return out

    def rows(self) -> dict[str, Any]:
        level, truth = self.level_i(), self.truth_s()
        passed = {
            c: level[c]["status"] == "pass" and truth[c]["status"] == "pass" for c in CANDIDATES
        }
        return {
            "CEIL-S": self.ceil_s(),
            "LEVEL-I": level,
            "POWER-I": self.power_i(),
            "ORDER-I": self._of("order"),
            "controls": self.controls(),
            "IMP-GRID": self.imp_grid(),
            "TRUTH-S": truth,
            "outcome": {
                c: "not ruled out at 55 windows" if ok else "not adopted at 55 windows"
                for c, ok in passed.items()
            },
        }


def _length(windows: float) -> dict[str, float | None]:
    if not math.isfinite(windows):
        return {"windows": None, "years": None}
    return {"windows": round(windows, 1), "years": round(windows * 30.0 / YEAR, 1)}


def _dominated(dom: Mapping[str, Any]) -> dict[str, Any]:
    n = dom["schedules"]
    if n < 100:
        return {"schedules": n, "status": "not measured"}
    return {
        "schedules": n,
        "status": "measured",
        "counts": {
            k: {
                "count": hits,
                "rate": round(hits / n, 4),
                "interval_99.8": [round(x, 4) for x in interval(hits, n)],
                "above_nominal": interval(hits, n)[0] > 0.025,
            }
            for k, hits in dom["counts"].items()
        },
    }


def render(result: Mapping[str, Any]) -> str:
    return json.dumps(result, indent=1, sort_keys=True) + "\n"


# ---------------------------------------------------------------- the program
def _time(engine: Engine, store: Store) -> str:
    total, lines = 0.0, []
    for config in engine.frozen.raw["beds"]["bed_S"]["configurations"]:
        chunk = Chunk("truth", config)
        held = store.load(chunk)
        cpu = _do(engine, store, chunk) if held is None else 0.0
        if held is not None:
            path = store.folder / chunk.name
            cpu = float(json.loads(path.read_text())["cpu_seconds"])
        total += cpu * REPLICATES_S / engine.frozen.raw["seeds"]["batch"]["SP-BED-S"]
        lines.append(f"{config}: {cpu:.1f} s a batch")
    return "\n".join([*lines, f"Bed S in all: {total / 3600.0:.2f} CPU-hours"]) + "\n"


def _assemble(engine: Engine, store: Store) -> int:
    judge = Judge(engine, store.load)
    if judge.missing:
        sys.stdout.write(f"{len(judge.missing)} chunk(s) missing\n")
        return WORK_REMAINS
    cpu = sum(
        float(json.loads((store.folder / c.name).read_text())["cpu_seconds"]) for c in judge.held
    )
    result = {
        "label": "SYNTHETIC",
        "frozen_file": {"path": votes.SPATIAL_PATH, "git_blob": engine.frozen.blob},
        "code": {
            "engine_sha256": store.engine,
            "commit_of_assembly": store.commit,
            "versions": {p: metadata.version(p) for p in ("numpy", "scipy", "shapely")},
        },
        "cpu_hours": round(cpu / 3600.0, 2),
        "rows": judge.rows(),
    }
    (engine.root / engine.frozen.raw["result_file"]).write_text(render(result))
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("time", "run", "status", "assemble"))
    parser.add_argument("--chunks", type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=50.0)
    parser.add_argument("--part", default="1/1")
    parser.add_argument("--repo", type=Path, default=Path())
    args = parser.parse_args(argv)
    engine = Engine(args.repo)
    commit = "" if args.action == "status" else clean_commit(args.repo.resolve())
    store = Store(args.chunks, engine.frozen.blob, engine_hash(), commit)
    if args.action == "time":
        sys.stdout.write(_time(engine, store))
        return 0
    if args.action == "assemble":
        return _assemble(engine, store)
    chunks = all_chunks(engine.frozen)
    waiting = [c for c in chunks if store.load(c) is None]
    if args.action == "status":
        sys.stdout.write(f"{len(waiting)} of {len(chunks)} chunks remain\n")
        return WORK_REMAINS if waiting else 0
    mine, parts = (int(x) for x in args.part.split("/"))
    began, spent = time.monotonic(), 0.0
    left = [c for c in waiting if chunks.index(c) % parts == mine - 1]
    while left and time.monotonic() - began < args.seconds:
        spent += _do(engine, store, left.pop(0))
    sys.stdout.write(f"part {args.part}: {spent:.0f} CPU s, {len(left)} left\n")
    return WORK_REMAINS if left else 0


if __name__ == "__main__":
    raise SystemExit(main())
