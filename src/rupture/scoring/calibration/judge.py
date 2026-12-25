"""SYNTHETIC. Turn finished batches into cells, apply the frozen integer limits, state consequences.

Nothing is chosen here: limits, re-run limits and consequences are read from the frozen file. A
cell whose batches are not all present is ``not_run`` and no partial rate is quoted for it.
"""

from __future__ import annotations

import base64
import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from rupture.scoring.calibration import plan, rows
from rupture.scoring.calibration.candidates import Preference
from rupture.scoring.calibration.frozen import Frozen
from rupture.scoring.calibration.plan import Work
from rupture.scoring.calibration.rows import Config, Counts, Pair

Batches = Mapping[int, Counts]
Load = Callable[[Work], Batches]
"""Finished batches of a piece of work, by batch number."""

Cell = dict[str, Any]

PASS, FAIL, REPORTED, NOT_RUN = "pass", "fail", "reported", "not_run"
A_PREFERRED = int(Preference.A_PREFERRED_IN_FAMILY)
B_PREFERRED = int(Preference.B_PREFERRED_IN_FAMILY)


@dataclass(frozen=True)
class Measured:
    """One count over all batches of a cell, with both standard errors."""

    count: int
    replicates: int
    batch_se: float

    @classmethod
    def of(cls, per_batch: Sequence[int], batch_size: int) -> Measured:
        values = np.asarray(per_batch, dtype=np.float64)
        n = values.size * batch_size
        spread = float(values.std(ddof=1)) if values.size > 1 else math.nan
        return cls(int(values.sum()), n, spread / math.sqrt(values.size) / batch_size)

    def cell(self) -> Cell:
        rate = self.count / self.replicates
        return {
            "replicates": self.replicates,
            "count": self.count,
            "rate": round(rate, 6),
            "binomial_se": round(math.sqrt(rate * (1 - rate) / self.replicates), 6),
            "batch_se": round(self.batch_se, 6),
        }


@dataclass
class RowResult:
    """A judged row (or part of one): its cells, its re-run if it had one, and its status."""

    status: str
    cells: list[Cell]
    rerun: Cell | None = None
    needs: Work | None = None
    extra: dict[str, Any] = field(default_factory=dict)


def factors(config: Config, **more: Any) -> Cell:
    return {
        "exponents": config.exponents,
        "bed": config.bed,
        "W": config.n_windows,
        "J": config.level,
        **more,
    }


def complete(work: Work, batches: Batches) -> bool:
    return all(b in batches for b in range(work.n_batches))


def series(work: Work, batches: Batches, metric: str, index: int | None = None) -> list[int]:
    out: list[int] = []
    for b in range(work.n_batches):
        value: Any = batches[b][metric]
        out.append(int(value if index is None else value[index]))
    return out


@dataclass(frozen=True)
class Judged:
    """One judged count: where it lives and what identifies its cell."""

    work: Work
    metric: str
    index: int | None
    factors: Cell
    pair: Pair | None = None
    extra: Callable[[Work, Batches], Cell] | None = None


def judge_maximum(
    row: str, judged: list[Judged], limit: int, rerun_limit: int, load: Load
) -> RowResult:
    """The "maximum over cells" rule with its single re-run."""
    cells: list[Cell] = []
    failing: list[Judged] = []
    for item in judged:
        batches = load(item.work)
        if not complete(item.work, batches):
            cells.append({**item.factors, "limit": limit, "status": NOT_RUN})
            continue
        measured = Measured.of(series(item.work, batches, item.metric, item.index), rows.BATCH)
        ok = measured.count <= limit
        extra = item.extra(item.work, batches) if item.extra else {}
        cells.append(
            {**item.factors, **measured.cell(), "limit": limit, "status": PASS if ok else FAIL}
            | extra
        )
        if not ok:
            failing.append(item)
    if any(cell["status"] == NOT_RUN for cell in cells):
        return RowResult(NOT_RUN, cells)
    if not failing:
        return RowResult(PASS, cells)
    if len(failing) > 1:
        return RowResult(FAIL, cells)
    item = failing[0]
    work = plan.rerun(row, item.work.config, item.pair)
    batches = load(work)
    base = {**item.factors, "limit": rerun_limit}
    if not complete(work, batches):
        return RowResult(NOT_RUN, cells, rerun={**base, "status": NOT_RUN}, needs=work)
    measured = Measured.of(series(work, batches, item.metric, item.index), rows.BATCH)
    status = PASS if measured.count <= rerun_limit else FAIL
    return RowResult(status, cells, rerun={**base, **measured.cell(), "status": status})


def reported(work: Work, load: Load, metrics: Sequence[str], **more: Any) -> Cell:
    """Counts published without a limit."""
    batches = load(work)
    if not complete(work, batches):
        return {**factors(work.config, **more), "status": NOT_RUN}
    first = Measured.of(series(work, batches, metrics[0]), rows.BATCH)
    counts = {metric: sum(series(work, batches, metric)) for metric in metrics}
    return {
        **factors(work.config, **more),
        "replicates": first.replicates,
        "counts": counts,
        "status": REPORTED,
    }


# ---------------------------------------------------------------- IMP-1
def _imp_1_cell(frozen: Frozen, work: Work, batches: Batches) -> Cell:
    if not complete(work, batches):
        return {**factors(work.config), "status": NOT_RUN}
    limits = frozen.row("IMP-1")["pass_if"]
    size = rows.WINDOWS_PER_IMP1_BATCH
    randomised = Measured.of(series(work, batches, "randomised_two_sided"), size)
    conservative = Measured.of(series(work, batches, "conservative_p_two"), size)
    encoded = [str(batches[b]["u"]) for b in range(work.n_batches)]
    u = np.sort(np.concatenate([np.frombuffer(base64.b64decode(t), dtype="<f8") for t in encoded]))
    steps = np.arange(1, u.size + 1) / u.size
    distance = float(max((steps - u).max(), (u - steps + 1.0 / u.size).max()))
    band = limits["randomised_two_sided_at_0.05"]
    ok = (
        band["min_count"] <= randomised.count <= band["max_count"]
        and conservative.count <= limits["conservative_p_two_at_0.05"]["max_count"]
        and distance <= limits["kolmogorov_distance_of_u"]["max"]
    )
    return {
        **factors(work.config),
        "replicates": randomised.replicates,
        "randomised_two_sided": randomised.count,
        "conservative_p_two": conservative.count,
        "kolmogorov_distance": round(distance, 6),
        "status": PASS if ok else FAIL,
    }


def imp_1(frozen: Frozen, load: Load) -> RowResult:
    works = plan.first_runs(frozen, "IMP-1")
    cells = [_imp_1_cell(frozen, work, load(work)) for work in works]
    states = [cell["status"] for cell in cells]
    if NOT_RUN in states:
        return RowResult(NOT_RUN, cells)
    if states.count(FAIL) != 1:
        return RowResult(PASS if FAIL not in states else FAIL, cells)
    work = plan.rerun("IMP-1", works[states.index(FAIL)].config)
    again = _imp_1_cell(frozen, work, load(work))
    needs = work if again["status"] == NOT_RUN else None
    return RowResult(again["status"], cells, rerun=again, needs=needs)


# ---------------------------------------------------------------- CAL-A
CAL_A_REPORTED = (
    "single",
    "location_low",
    "location_high",
    "dispersion_low",
    "dispersion_high",
    "windows_extended",
    "randomised_total",
    "randomised_location",
    "randomised_dispersion",
    "randomised_b_law:-6",
    "randomised_b_law:6",
)


def cal_a(frozen: Frozen, load: Load) -> dict[str, RowResult]:
    spec = frozen.row("CAL-A")
    works = plan.first_runs(frozen, "CAL-A")
    out: dict[str, RowResult] = {}
    for name in ("total", "location", "dispersion", "test_of_B_law"):
        judged: list[Judged] = []
        for work in works:
            if name != "test_of_B_law":
                judged.append(Judged(work, name, None, factors(work.config)))
                continue
            challengers = ["-6", "6"] + ["pooled"] * (work.config.bed == "concentrated")
            judged += [
                Judged(work, f"b_law:{c}", None, factors(work.config, challenger=c))
                for c in challengers
            ]
        limits = spec["pass_if"][name]["max_count"], spec["rerun_max_count"][name]
        out[name] = judge_maximum("CAL-A", judged, *limits, load)
    cells = [reported(work, load, CAL_A_REPORTED) for work in works]
    out["reported"] = RowResult(REPORTED, cells)
    return out


# ---------------------------------------------------------------- CAL-B
CAL_B_METHODS = (
    "t",
    "diebold_mariano",
    "moving_block_1",
    "moving_block_2",
    "moving_block_3",
    "moving_block_5",
    "moving_block_8",
    "subsampling",
)
CAL_B_JUDGED_BEDS = ("quiet", "active", "concentrated")


def cal_b(frozen: Frozen, load: Load) -> RowResult:
    """Judged per method and per schedule length; no re-run."""
    limits = frozen.row("CAL-B")["accept_if"]
    low, high = limits["misses"]["min_count"], limits["misses"]["max_count"]
    side = limits["misses_on_either_side"]["max_count"]
    cells: list[Cell] = []
    for work in plan.first_runs(frozen, "CAL-B"):
        batches = load(work)
        judged = work.config.bed in CAL_B_JUDGED_BEDS
        for method in CAL_B_METHODS:
            head = factors(work.config, method=method, judged=judged)
            if not complete(work, batches):
                cells.append({**head, "status": NOT_RUN})
                continue
            above = series(work, batches, f"{method}:high")
            below = series(work, batches, f"{method}:low")
            both = [a + b for a, b in zip(above, below, strict=True)]
            measured = Measured.of(both, rows.BATCH)
            ok = low <= measured.count <= high and max(sum(above), sum(below)) <= side
            cells.append(
                head
                | measured.cell()
                | {"high_side": sum(above), "low_side": sum(below), "limit": [low, high, side]}
                | {"status": (PASS if ok else FAIL) if judged else REPORTED}
            )
    verdicts: dict[str, dict[str, str]] = {}
    for method in CAL_B_METHODS:
        for w in (55, 110):
            states = [
                c["status"] for c in cells if c["method"] == method and c["W"] == w and c["judged"]
            ]
            verdict = NOT_RUN if NOT_RUN in states else FAIL if FAIL in states else PASS
            verdicts.setdefault(method, {})[f"W{w}"] = verdict
    overall = NOT_RUN if any(c["status"] == NOT_RUN for c in cells) else REPORTED
    return RowResult(overall, cells, extra={"by_method": verdicts})


# ---------------------------------------------------------------- CAL-E
def _cal_e_extra(name: str, count: str) -> Callable[[Work, Batches], Cell]:
    alternatives = (*rows.GATE, "doubled_yield")

    def extra(work: Work, batches: Batches) -> Cell:
        out: Cell = {"rejected": sum(series(work, batches, f"{name}|rejected"))}
        out["mean_power"] = {
            alt: round(
                float(np.mean(series(work, batches, f"{name}|power:{alt}"))) / rows.POWER_SCHEDULES,
                4,
            )
            for alt in alternatives
        }
        if count == "not_rejected":
            other = Measured.of(
                series(work, batches, f"{name}|not_rejected_doubled_gate"), rows.BATCH
            )
            out["not_rejected_doubled_gate"] = other.count
        return out

    return extra


CAL_E_EMPTY_PASS = (
    "A pass in which the true law also never earns support: not_rejected was issued for the true "
    "law in none of its schedules. This is not protection."
)
"""The words the frozen file's ``caution`` on CAL-E requires beside such a pass."""


def cal_e(frozen: Frozen, load: Load) -> RowResult:
    spec = frozen.row("CAL-E")
    judged: list[Judged] = []
    others: list[Cell] = []
    for work in plan.first_runs(frozen, "CAL-E"):
        decided = spec["judged_forecasts"][work.config.exponents]
        for name in ("base", *frozen.wrong_tail_truths):
            head = factors(work.config, forecast=name)
            extra = _cal_e_extra(name, "not_rejected")
            if name in decided:
                judged.append(Judged(work, f"{name}|not_rejected", None, head, extra=extra))
                continue
            batches = load(work)
            if not complete(work, batches):
                others.append({**head, "status": NOT_RUN})
                continue
            measured = Measured.of(series(work, batches, f"{name}|not_rejected"), rows.BATCH)
            others.append(head | measured.cell() | {"status": REPORTED} | extra(work, batches))
    limits = spec["accept_if"]["max_count"], spec["rerun_max_count"]
    result = judge_maximum("CAL-E", judged, *limits, load)
    result.extra["reported_cells"] = others
    true_law = [c for c in others if c["forecast"] == "base"]
    if result.status == PASS and all(c.get("count") == 0 for c in true_law):
        result.extra["reading"] = CAL_E_EMPTY_PASS
    limit = limits[0]
    doubled = [
        c["not_rejected_doubled_gate"] for c in result.cells if "not_rejected_doubled_gate" in c
    ]
    result.extra["doubled_yield_gate"] = {
        "decides": "nothing",
        "limit": limit,
        "judged_cells_over_the_limit": sum(count > limit for count in doubled),
        "largest_judged_count": max(doubled, default=None),
    }
    return result


# ---------------------------------------------------------------- CAL-C and CAL-D
def _outcomes(key: str) -> Callable[[Work, Batches], Cell]:
    def extra(work: Work, batches: Batches) -> Cell:
        return {
            "outcomes": {
                p.name.lower(): sum(series(work, batches, key, int(p))) for p in Preference
            }
        }

    return extra


def _pair_factors(work: Work, pair: Pair) -> Cell:
    part, first, second = pair.key.split("|")
    if part == "D":
        return factors(work.config, truth=first, A=int(second))
    return factors(
        work.config, part=part[-1], B=int(first), A=second if second == "tie" else int(second)
    )


def _family_row(row: str, limits: tuple[int, int], items: list[Judged], load: Load) -> RowResult:
    judged = [item for item in items if item.factors["judged"]]
    result = judge_maximum(row, judged, *limits, load)
    others: list[Cell] = []
    for item in items:
        if item.factors["judged"]:
            continue
        batches = load(item.work)
        if not complete(item.work, batches):
            others.append({**item.factors, "status": NOT_RUN})
            continue
        measured = Measured.of(series(item.work, batches, item.metric, item.index), rows.BATCH)
        extra = item.extra(item.work, batches) if item.extra else {}
        others.append({**item.factors, **measured.cell(), "status": REPORTED} | extra)
    result.extra["reported_cells"] = others
    return result


def cal_c(frozen: Frozen, load: Load) -> dict[str, RowResult]:
    spec = frozen.row("CAL-C")
    items: list[Judged] = []
    for work in plan.first_runs(frozen, "CAL-CD"):
        for pair in work.pairs:
            if not pair.key.startswith("C-"):
                continue
            head = _pair_factors(work, pair)
            decides = head["part"] == "b" and plan.challenger_is_worse(pair)
            count_b = head["part"] == "b" and not decides
            head |= {"counted": "B_preferred" if count_b else "A_preferred", "judged": decides}
            index = B_PREFERRED if count_b else A_PREFERRED
            items.append(Judged(work, pair.key, index, head, pair, _outcomes(pair.key)))
    limits = spec["b_accept_if"]["max_count"], spec["b_rerun_max_count"]
    grid = _family_row("CAL-C", limits, items, load)
    three = spec["e_three_regions"]
    claims = [
        Judged(work, f"claim:{j}", None, factors(work.config, challenger=j))
        for work in plan.first_runs(frozen, "CAL-C-e")
        for j in rows.THREE_REGION_CHALLENGERS
    ]
    regions = judge_maximum(
        "CAL-C-e", claims, three["accept_if"]["max_count"], three["rerun_max_count"], load
    )
    return {"b": grid, "e": regions}


def cal_d(frozen: Frozen, load: Load) -> RowResult:
    spec = frozen.row("CAL-D")
    items: list[Judged] = []
    for work in plan.first_runs(frozen, "CAL-CD"):
        for pair in work.pairs:
            if pair.key.startswith("D|"):
                head = _pair_factors(work, pair) | {"judged": pair.truth != "base"}
                items.append(Judged(work, pair.key, A_PREFERRED, head, pair, _outcomes(pair.key)))
    limits = spec["accept_if"]["max_count"], spec["rerun_max_count"]
    return _family_row("CAL-D", limits, items, load)


# ---------------------------------------------------------------- positive controls
def control(frozen: Frozen, name: str, load: Load) -> RowResult:
    spec = frozen.control(name)
    needed = int(spec["fires_if_count_at_least"])
    metric = {"PC-2": "", "PC-3": "prefers_worse", "PC-4": "support"}[name]
    cells: list[Cell] = []
    decided = NOT_RUN
    for work in plan.first_runs(frozen, name):
        batches = load(work)
        judged = work.config.exponents == "turkiye" and work.config.level in ("J0", "Jnone")
        head = factors(work.config, judged=judged)
        if not complete(work, batches):
            cells.append({**head, "status": NOT_RUN})
            continue
        if metric:
            per_batch = series(work, batches, metric)
        else:
            sides = [series(work, batches, f"t:{s}") for s in ("high", "low")]
            per_batch = [a + b for a, b in zip(*sides, strict=True)]
        measured = Measured.of(per_batch, rows.BATCH)
        fired = "fired" if measured.count >= needed else "did_not_fire"
        everything = {m: sum(series(work, batches, m)) for m in batches[0] if m != metric}
        cells.append(
            head
            | measured.cell()
            | {"fires_at": needed, "also": everything, "status": fired if judged else REPORTED}
        )
        if judged:
            decided = fired
    return RowResult(decided, cells)
