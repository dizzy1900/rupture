"""What is audited: the published values, the fits that used them, the windows and the seed."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

BIN_WIDTH = 0.1
MIN_EVENTS = 30
N_BOOT = 1000
SEED = 20220101
START = "1976-01-01"
CUTOFFS = ("2022-01-01", "2023-01-01", "2024-01-01", "2025-01-01", "2026-01-01")
PUBLISHED_END = "2026-08-01"
EPOCHS = ("1976-01-01", "1985-01-01", "1995-01-01", "2005-01-01", "2022-01-01")


@dataclass(frozen=True, slots=True)
class PublishedFit:
    """One column of docs/ETAS_BASELINE.md: what is needed to redo its magnitude arithmetic."""

    beta: float
    a: float
    rho: float
    gamma: float
    branching_ratio: float
    targets: int
    primary_start: str

    @property
    def alpha(self) -> float:
        return self.a - self.rho * self.gamma

    def branching_ratio_at(self, beta: float) -> float:
        """The published ratio at another ``beta``, every other parameter held fixed. No refit."""

        def factor(b: float) -> float:
            return b / (b - self.alpha)

        return self.branching_ratio * factor(beta) / factor(self.beta)


@dataclass(frozen=True, slots=True)
class AuditedRegion:
    """The published values of one region.

    ``era_split`` was chosen after seeing the counts in ``EPOCHS``. ``sequence`` is the mainshock
    the aftershock service was validated on; that service takes b and Mc from the region record.
    """

    id: str
    mc: float
    target: float
    query_floor: float
    stability: float
    era_split: str
    fit: PublishedFit
    sequence: tuple[str, str] | None = None

    @property
    def split_year(self) -> int:
        return int(self.era_split[:4])

    @property
    def bin_edge(self) -> float:
        """Where the fits and forecasts start their magnitude law."""
        return self.mc - BIN_WIDTH / 2


REGIONS: dict[str, AuditedRegion] = {
    r.id: r
    for r in (
        AuditedRegion(
            id="nepal-himalaya",
            mc=4.4,
            target=4.7,
            query_floor=3.2,
            stability=4.7,
            era_split="1995-01-01",
            fit=PublishedFit(
                beta=2.3549,
                a=2.4577,
                rho=1.5855,
                gamma=0.7240,
                branching_ratio=0.689,
                targets=761,
                primary_start="1978-05-11T06:43:53.913",
            ),
            sequence=("Gorkha 2015", "2015-04-25T06:11:25.95"),
        ),
        AuditedRegion(
            id="turkiye-eaf",
            mc=4.3,
            target=4.6,
            query_floor=3.1,
            stability=4.6,
            era_split="1995-01-01",
            fit=PublishedFit(
                beta=2.0895,
                a=2.2663,
                rho=1.3948,
                gamma=0.4475,
                branching_ratio=1.044,
                targets=389,
                primary_start="1978-01-07T01:58:59.307",
            ),
            sequence=("Kahramanmaras 2023", "2023-02-06T01:17:34.34"),
        ),
        AuditedRegion(
            id="california",
            mc=2.7,
            target=3.95,
            query_floor=2.45,
            stability=2.6,
            era_split="1985-01-01",
            fit=PublishedFit(
                beta=2.1374,
                a=1.8227,
                rho=0.6419,
                gamma=1.5036,
                branching_ratio=0.953,
                targets=54201,
                primary_start="1978-01-01",
            ),
        ),
    )
}


def utc(text: str) -> pd.Timestamp:
    return pd.Timestamp(text, tz="UTC")
