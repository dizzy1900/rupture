"""SYNTHETIC. What one chunk of the spatial calibration computes. Nothing here judges a count.

The frozen file is ``experiments/_inference-calibration/2026-12-31-spatial-v2.yaml``. This module
and what it imports are the engine: a stored chunk counts only for the engine that made it. The
runner and the judge are in ``spatial_calibration``.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import Any

import numpy as np

from rupture.pipelines.spatial_bed_s import BedS, divergence
from rupture.pipelines.spatial_sizes import Schedule, cell_rates, schedules, setting
from rupture.scoring.calibration import spatial_votes as votes
from rupture.scoring.calibration.spatial_votes import Places, Spatial

SIZES = "reports/inference/spatial-comparison-sizes"
EXPONENTS = ("turkiye", "nepal")
BEDS = ("quiet", "mean6", "active", "concentrated")
SIZE_PAIRS = ("nepal_etas_i", "turkiye_refit", "nepal_no_memory", "turkiye_no_memory")
VARIANTS = ("quiet", "aftershock_1h")
LEVEL_PAIRS = (
    "turkiye_refit/aftershock_1h",
    "nepal_no_memory/aftershock_1h",
    "turkiye_no_memory/quiet",
)
LEVEL_LADDER = ("normal/0.1", "normal/1.0")
TRUTHS = {"nepal": ("nepal_etas", "nepal_etas_i"), "turkiye": ("turkiye_2022", "turkiye_2024")}
CANDIDATES = ("CLUSTER-BET", "WINDOW-BET")
REPLICATES, REPLICATES_S = 10_000, 4_000


# ---------------------------------------------------------------- the work
@dataclass(frozen=True)
class Chunk:
    kind: str
    config: str
    batch: int = 0

    @property
    def name(self) -> str:
        return f"{self.kind}__{self.config.replace('/', '_')}__{self.batch:03d}.json"


def is_config(exponents: str, bed: str, n_windows: int, clustering: str = "base") -> str:
    return f"{exponents}/{bed}/W{n_windows}/{clustering}"


def all_chunks(frozen: Spatial) -> list[Chunk]:
    """In the frozen order."""
    clusterings = frozen.raw["beds"]["bed_IS"]["clusterings"]
    lengths = frozen.raw["beds"]["bed_IS"]["W"]
    base = [is_config(e, b, w) for e in EXPONENTS for b in BEDS for w in lengths]
    level = [is_config(e, b, 55, c) for e in EXPONENTS for b in BEDS for c in clusterings]
    level += [is_config(e, b, 110) for e in EXPONENTS for b in BEDS]
    configurations = frozen.raw["beds"]["bed_S"]["configurations"]
    size = frozen.raw["seeds"]["batch"]["SP-BED-S"]
    return [
        *(Chunk("ceil", c) for c in base),
        *(Chunk("level", c) for c in level),
        *(Chunk("power", c) for c in base),
        *(Chunk("order", is_config(e, "concentrated", 55)) for e in EXPONENTS),
        *(Chunk("grid", c) for c in configurations),
        *(Chunk("truth", c, k) for c in configurations for k in range(REPLICATES_S // size)),
    ]


class Engine:
    """Everything a chunk needs, built once per process."""

    def __init__(self, repo_root: Path) -> None:
        self.root = repo_root
        self.frozen = votes.load_spatial(repo_root)
        self._beds: dict[str, BedS] = {}

    @cached_property
    def laws(self) -> dict[str, Places]:
        """Every location law by its name, A being right. A hole is a tie already."""
        out = {}
        for pair in SIZE_PAIRS:
            for variant in VARIANTS:
                held = json.loads((self.root / SIZES / f"{pair}-{variant}.json").read_text())
                out[f"{pair}/{variant}"] = votes.from_sizes(held)
        spec = self.frozen.raw["beds"]["location_laws"]
        out.update({f"normal/{d}": votes.ladder(d) for d in spec["ladder_nats"]})
        return out

    @cached_property
    def ties(self) -> dict[str, Places]:
        out = {k: self.laws[k].tie(self.frozen.clip) for k in (*LEVEL_PAIRS, *LEVEL_LADDER)}
        spec = self.frozen.raw["beds"]["location_laws"]
        out.update({f"hole/{e}": votes.hole(e) for e in spec["hole_probabilities"]})
        return out

    def clusters(self, config: str) -> votes.Clusters:
        exponents, bed, length, clustering = config.split("/")
        means = self.frozen.means(bed, int(length[1:]))
        return votes.clusters(self.frozen, exponents, clustering, means)

    def bed_s(self, config: str) -> BedS:
        region = config.partition("/")[0]
        if region not in self._beds:
            truth, refit = (setting(self.root, name) for name in TRUTHS[region])
            self._beds[region] = BedS(self.frozen, truth, refit)
        return self._beds[region]

    def run(self, chunk: Chunk) -> dict[str, Any]:
        makers: dict[str, Callable[[Chunk], dict[str, Any]]] = {
            "ceil": self._ceil,
            "level": self._level,
            "power": self._power,
            "order": self._order,
            "grid": self._grid,
            "truth": self._truth,
        }
        return makers[chunk.kind](chunk)

    # ------------------------------------------------------------ Bed IS
    def _ceil(self, chunk: Chunk) -> dict[str, Any]:
        held = self.clusters(chunk.config)
        limits = self.frozen.raw["limits"]["ceiling"]
        out = {}
        for name, law in self.laws.items():
            for label, rate in (("", held.rate), (":roots", held.roots)):
                streams = [
                    self.frozen.generator("SP-CEIL-S", chunk.config, 0, f"{name}:{world}{label}")
                    for world in ("world0", "world1")
                ]
                out[name + label] = votes.ceiling(law, float(rate.sum()), limits, streams)
        return out

    def _bed_is(
        self, config: str, purpose: str, laws: Sequence[Places], which: votes.IntArray | None = None
    ) -> dict[str, Any]:
        held = self.clusters(config)
        counts = votes.run_bed_is(
            self.frozen,
            held,
            laws,
            np.zeros(held.rate.size, dtype=np.int64) if which is None else which,
            n_schedules=REPLICATES,
            rng=self.frozen.generator("SP-BED-IS", config, 0, purpose),
        )
        return {
            "CLUSTER-BET": counts.cluster,
            "WINDOW-BET": counts.window,
            "events_z": counts.events_z,
            "clusters_z": counts.clusters_z,
            "window_log_mean": counts.window_log_mean,
            "window_log_variance": counts.window_log_variance,
        }

    def _level(self, chunk: Chunk) -> dict[str, Any]:
        return {k: self._bed_is(chunk.config, f"tie:{k}", [v]) for k, v in self.ties.items()}

    def _power(self, chunk: Chunk) -> dict[str, Any]:
        return {k: self._bed_is(chunk.config, f"right:{k}", [v]) for k, v in self.laws.items()}

    def _order(self, chunk: Chunk) -> dict[str, Any]:
        right = self.laws["normal/0.3"]
        means = self.frozen.means("concentrated", 55)
        busy = (means != means[0]).astype(np.int64)
        return self._bed_is(chunk.config, "order", [right, right.under_b()], busy)

    # ------------------------------------------------------------ Bed S
    def _histories(self, config: str, batch: int) -> list[Schedule]:
        size = self.frozen.raw["seeds"]["batch"]["SP-BED-S"]
        seed = self.frozen.simulator_seed("SP-BED-S", config, batch, "history")
        return schedules(self.bed_s(config).truth, config.partition("/")[2], size, seed)

    def _grid(self, chunk: Chunk) -> dict[str, Any]:
        bed = self.bed_s(chunk.config)
        out: dict[str, Any] = {"true": [], "refit": []}
        for events in self._histories(chunk.config, 0)[:2]:
            for w in range(0, 55, 5):
                for name, fast in (("true", bed.true), ("refit", bed.refit)):
                    exact = cell_rates(fast.grid.where, events, w)
                    out[name].append(divergence(exact / exact.sum(), fast.window(events, w)[0]))
        return out

    def _truth(self, chunk: Chunk) -> dict[str, Any]:
        rng = self.frozen.generator("SP-BED-S", chunk.config, chunk.batch, "blocks")
        got = self.bed_s(chunk.config).run(self._histories(chunk.config, chunk.batch), rng)
        return {
            "claims": got.claims.astype(int).tolist(),
            "lean": np.round(got.lean, 6).tolist(),
            "dominated": got.dominated.astype(int).tolist(),
            "no_tie": got.no_tie.tolist(),
            "windows_with_targets": got.windows_with_targets.tolist(),
        }
