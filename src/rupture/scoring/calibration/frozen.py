"""The frozen stage 1 file, read once and typed. Constants come from it, not from this package."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from rupture.scoring.calibration.bed_i import CountLaw, ScheduleLaw, YieldLaw, law_of_mean

FROZEN_PATH = "experiments/_inference-calibration/2026-12-24-stage-1.yaml"
LATTICE = 20
"""Rate factors are ``10^(j / LATTICE)``."""


def factor(j: int) -> float:
    return float(10.0 ** (j / LATTICE))


@dataclass(frozen=True)
class Frozen:
    """``raw`` is the parsed file; ``blob`` its git blob hash, which seeds every stream."""

    raw: Mapping[str, Any]
    blob: str

    # ------------------------------------------------------------ laws
    def base_yield(self, exponents: str) -> YieldLaw:
        fit, base = self.raw["exponents"][exponents], self.raw["count_law"]["base"]
        return YieldLaw(fit["alpha"], fit["beta"], base["cap"], base["y"])

    def yield_named(self, exponents: str, name: str) -> YieldLaw:
        """A named truth, or the base law, from the file's table of constants."""
        row = self.raw["count_law"]["must_reproduce"][exponents][name]
        base = self.base_yield(exponents)
        match = re.fullmatch(r"yield_x([0-9.]+)", name)
        y = base.mean_yield * (float(match.group(1)) if match else 1.0)
        return YieldLaw(row["alpha"], base.beta, row["cap"], y)

    def truth(self, exponents: str, name: str, mean: float) -> CountLaw:
        return law_of_mean(self.yield_named(exponents, name), mean)

    @property
    def wrong_tail_truths(self) -> tuple[str, ...]:
        return tuple(self.raw["wrong_tail_truths"])

    # ------------------------------------------------------------ beds
    def window_means(self, bed: str, n_windows: int) -> tuple[float, ...]:
        spec = self.raw["beds"]["bed_I"]
        if bed != "concentrated":
            return (float(spec["homogeneous_means"][bed]),) * n_windows
        text = spec["concentrated"]["means"]
        match = re.fullmatch(
            r"([0-9.]+) in (\d+) windows; ([\d, ]+) in windows (\d+) to (\d+) .*", text
        )
        if match is None:
            msg = f"cannot read the concentrated bed from {text!r}"
            raise ValueError(msg)
        active = [float(m) for m in match.group(3).split(",")]
        first = int(match.group(4)) - 1
        means = [float(match.group(1))] * (int(match.group(2)) + len(active))
        means[first : first + len(active)] = active
        if len(means) != n_windows or first + len(active) != int(match.group(5)):
            msg = f"the concentrated bed {text!r} does not have {n_windows} windows"
            raise ValueError(msg)
        return tuple(means)

    def schedule(self, exponents: str, name: str, means: tuple[float, ...]) -> ScheduleLaw:
        return ScheduleLaw(tuple(self.truth(exponents, name, m) for m in means))

    def reference_size(self, level: str, n_windows: int) -> int:
        levels = self.raw["reference_sets"]["J_levels"]
        if level == "J999":
            return int(levels["J999"])
        key = "single_window_rows" if n_windows == 1 else f"W{n_windows}"
        return int(levels["J0"][key])

    def extended_size(self, n_windows: int) -> int:
        return int(self.raw["reference_sets"]["extension"]["J1"][f"W{n_windows}"])

    # ------------------------------------------------------------ rows
    def row(self, row: str) -> Mapping[str, Any]:
        found: Mapping[str, Any] = self.raw["rows"][row]
        return found

    def control(self, control: str) -> Mapping[str, Any]:
        found: Mapping[str, Any] = self.raw["positive_controls"][control]
        return found

    # ------------------------------------------------------------ seeds
    def generator(self, row: str, config: str, batch: int, purpose: str) -> np.random.Generator:
        text = f"{self.blob}|{row}|{config}|{batch}|{purpose}"
        seed = int.from_bytes(hashlib.sha256(text.encode("utf-8")).digest(), "big")
        return np.random.Generator(np.random.PCG64(np.random.SeedSequence(seed)))


def git_blob_hash(content: bytes) -> str:
    """What ``git hash-object`` prints for a file with this content."""
    header = f"blob {len(content)}\0".encode()
    return hashlib.sha1(header + content, usedforsecurity=False).hexdigest()


def load_frozen(repo_root: Path) -> Frozen:
    content = (repo_root / FROZEN_PATH).read_bytes()
    return Frozen(raw=yaml.safe_load(content), blob=git_blob_hash(content))
