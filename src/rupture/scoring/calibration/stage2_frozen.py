"""SYNTHETIC. The frozen stage 2 file, read once and typed.

Its count-law, bed and reference-set keys are those of the stage 1 file, so :class:`Stage2` is stage
1's :class:`Frozen` with stage 2's additions, and the stage 1 row code accepts it. Many constants
stand in the file's sentences. They are read from there with a pattern that must match, so an edited
sentence stops the program instead of leaving a stale copy here.
"""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from rupture.scoring.calibration.frozen import Frozen, git_blob_hash
from rupture.scoring.calibration.rows import Config

STAGE2_PATH = "experiments/_inference-calibration/2026-12-26-stage-2.yaml"

CEIL_I, GATE_110, INT_I = "S2-CEIL-I", "S2-GATE-110", "S2-INT-I"
BED_T, BED_T_RERUN = "S2-BED-T", "S2-BED-T:rerun"
"""Seed rows."""

BED_T_VARIANTS = ("quiet", "aftershock_1h")


def find(text: str, pattern: str) -> tuple[str, ...]:
    """The groups of ``pattern`` in a sentence of the file; an error if it is not there."""
    match = re.search(pattern, text)
    if match is None:
        msg = f"the frozen file no longer says {pattern!r}: {text[:80]!r}"
        raise ValueError(msg)
    return match.groups()


def number(text: str, pattern: str) -> float:
    """One number, written with or without spaces between thousands."""
    return float(find(text, pattern)[0].replace(" ", ""))


def names(text: str, pattern: str) -> tuple[str, ...]:
    """One comma-separated list."""
    return tuple(name.strip() for name in find(text, pattern)[0].split(","))


@dataclass(frozen=True, slots=True)
class TemporalLaw:
    """Bed T's constants for one exponent set, in days and magnitudes; ``amplitude`` is ``A``."""

    amplitude: float
    alpha: float
    beta: float
    c: float
    omega: float
    tau: float
    mu_per_day: float
    m0: float
    m_max: float
    target_edge: float
    planted_magnitude: float


@dataclass(frozen=True, slots=True)
class Clock:
    """Bed T's time axis. Window ``w`` (from 1) is ``[start(w), start(w) + window_days)``."""

    burn_in_days: float
    window_days: float
    n_windows: int
    planted_day: float
    planted_gap_days: float
    """A planted source is this old when its continuation starts."""

    def start(self, w: int) -> float:
        return self.burn_in_days + self.window_days * (w - 1)

    @property
    def end(self) -> float:
        return self.start(self.n_windows + 1)


@dataclass(frozen=True)
class Stage2(Frozen):
    """``raw`` is the parsed stage 2 file; ``blob`` its git blob hash, which seeds every stream."""

    # ------------------------------------------------------------ seeds
    def _digest(self, row: str, config: str, batch: int, purpose: str) -> bytes:
        if row not in self.raw["seeds"]["rows"]:
            msg = f"{row!r} is not a seed row of the stage 2 file"
            raise ValueError(msg)
        return hashlib.sha256(f"{self.blob}|{row}|{config}|{batch}|{purpose}".encode()).digest()

    def seed(self, row: str, config: str, batch: int, purpose: str) -> int:
        """The whole digest, for numpy's ``SeedSequence``."""
        return int.from_bytes(self._digest(row, config, batch, purpose), "big")

    def simulator_seed(self, row: str, config: str, batch: int, purpose: str) -> int:
        """The first eight bytes of the digest, for the batched simulator."""
        return int.from_bytes(self._digest(row, config, batch, purpose)[:8], "big")

    def generator(self, row: str, config: str, batch: int, purpose: str) -> np.random.Generator:
        seed = self.seed(row, config, batch, purpose)
        return np.random.Generator(np.random.PCG64(np.random.SeedSequence(seed)))

    def batch_size(self, row: str) -> int:
        label = {CEIL_I: "CEIL-I:", INT_I: "INT on Bed I and IU:"}.get(row, "GATE-110 and Bed T:")
        return int(number(self.raw["seeds"]["batch"], rf"{label} ([\d ]+) schedules"))

    # ------------------------------------------------------------ Bed T
    def temporal_law(self, exponents: str) -> TemporalLaw:
        spec = self.raw["beds"]["bed_T"]
        row = spec["constants"][exponents]
        return TemporalLaw(
            amplitude=row["A"],
            alpha=row["alpha"],
            beta=row["beta"],
            c=10.0 ** row["log10_c"],
            omega=row["omega"],
            tau=10.0 ** row["log10_tau"],
            mu_per_day=row["mu_per_day"],
            m0=row["m0"],
            m_max=spec["m_max"],
            target_edge=row["target_edge"],
            planted_magnitude=row["planted_magnitude"],
        )

    @property
    def clock(self) -> Clock:
        spec = self.raw["beds"]["bed_T"]
        burn_in = number(spec["clock"], r"Burn-in ([\d ]+) days")
        planted = spec["variants"]["aftershock_1h"]
        return Clock(
            burn_in_days=burn_in,
            window_days=number(spec["clock"], r"\+ (\d+)\(w-1\)"),
            n_windows=int(number(spec["clock"], r"W = (\d+) half-open")),
            planted_day=burn_in - number(planted, r"at day 7305 - ([\d.]+)\."),
            planted_gap_days=number(planted, r"starting (\S+) days after it"),
        )

    def bed_t_config(self, exponents: str, variant: str) -> Config:
        return Config(exponents, f"bedT-{variant}", self.clock.n_windows, "J0")

    def pooled_total(self, exponents: str) -> float:
        """``C`` of RANK-T, which INT also uses on Bed T."""
        text = self.row("RANK-T")["challengers_for_test_of_B_law"]
        turkiye, nepal = find(text, r"C = ([\d.]+) \(Türkiye\) and ([\d.]+) \(Nepal\)")
        return float({"turkiye": turkiye, "nepal": nepal}[exponents])

    @property
    def rerun_replicates(self) -> int:
        """Schedules in the one re-run IMP-RANK may have."""
        return int(number(self.raw["judging_rules"]["rerun"], r"run again at ([\d ]+) schedules"))

    # ------------------------------------------------------------ INT
    @property
    def confidence(self) -> float:
        """The one-sided level, 0.975."""
        return number(self.row("INT")["candidates"]["INT-TS"], r"t\(([\d.]+), W-1\)")

    @property
    def betting_fractions(self) -> tuple[float, ...]:
        text = self.row("INT")["candidates"]["INT-BET"]
        return tuple(float(g) for g in names(text, r"g in \{([^}]*)\}"))

    @property
    def betting_threshold(self) -> float:
        return number(self.row("INT")["candidates"]["INT-BET"], r"E\(k\) >= (\d+)")

    @property
    def tie_multipliers(self) -> tuple[float, float]:
        """``(B, A)`` of the tie pair, as multiples of the true expected count."""
        text = self.row("INT")["level"]["pairs"]["tie"]
        b, a = find(text, r"B_w = ([\d.]+) mu_w, A_w = ([\d.]+) mu_w")
        return float(b), float(a)

    @property
    def int_truths(self) -> tuple[str, ...]:
        return names(self.row("INT")["level"]["judged_cells_bed_I"], r"truths \{([^}]*)\}")

    # ------------------------------------------------------------ which batches to run
    def _configs(self, beds: list[tuple[str, int]], level: str) -> list[Config]:
        return [Config(e, bed, w, level) for e in ("turkiye", "nepal") for bed, w in beds]

    def configurations(self, row: str) -> list[Config]:
        """Every configuration of a seed row that reads counts alone, in the file's order."""
        if row == CEIL_I:
            groups = re.findall(r"([\w, ]+) at W (\d+)", self.row("CEIL-I")["cells"])
            beds = [(b.strip(), int(w)) for listed, w in groups for b in listed.split(",")]
            return self._configs(beds, "Jnone")
        if row == GATE_110:
            bed, w = find(self.row("GATE-110")["cells"], r"bed_I (\w+), W (\d+)")
            return self._configs([(bed, int(w))], "J0")
        if row == INT_I:
            level = self.row("INT")["level"]
            text = level["judged_cells_bed_I"]
            listed = names(text, r"exponents x \{([^}]*)\}")
            n_windows = int(number(text, r"x W (\d+) x"))
            uncapped = find(level["judged_cell_bed_IU"], r"exponents x (\w+) x W")[0]
            beds = [(bed, n_windows) for bed in (*listed, f"uncapped-{uncapped}")]
            return self._configs(beds, "Jnone")
        msg = f"{row!r} is not a row of counts alone"
        raise ValueError(msg)

    def n_batches(self, row: str, config: Config) -> int:
        """GATE-110 and INT on Bed I. CEIL-I's batches belong to its two worlds (``ceil_i``)."""
        if row == GATE_110:
            replicates = int(self.row("GATE-110")["replicates"])
        elif row == INT_I:
            bed = "bed_IU" if config.bed.startswith("uncapped-") else "bed_I"
            replicates = int(self.row("INT")["level"]["replicates"][bed])
        else:
            msg = f"{row!r} has no single number of batches here"
            raise ValueError(msg)
        return math.ceil(replicates / self.batch_size(row))


def load_stage2(repo_root: Path) -> Stage2:
    content = (repo_root / STAGE2_PATH).read_bytes()
    raw: Mapping[str, Any] = yaml.safe_load(content)
    return Stage2(raw=raw, blob=git_blob_hash(content))
