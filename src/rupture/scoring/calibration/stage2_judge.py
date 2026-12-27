"""SYNTHETIC. Turn finished stage 2 units into cells, apply the frozen limits, state what follows.

Nothing is chosen here. Limits, blocking rules and wordings are read from the frozen file. A cell
that is unfinished is ``not_run``, and one on a Bed T configuration whose implementation checks are
not passed is ``blocked``; neither quotes a count.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from functools import cached_property
from typing import Any

import numpy as np
from scipy import stats

from rupture.scoring import rank
from rupture.scoring.calibration import stage2_plan as plan
from rupture.scoring.calibration.judge import FAIL, NOT_RUN, PASS, REPORTED, Measured, factors
from rupture.scoring.calibration.rows import POWER_SCHEDULES, Config, Counts
from rupture.scoring.calibration.stage2_bounds import (
    CHALLENGER_RIGHT,
    OVERREACH_PAIRS,
    TIE,
    detection_steps,
)
from rupture.scoring.calibration.stage2_counts import (
    GATE,
    ceil_i_effects,
    gate_110_step_1,
    gate_110_step_2_forecasts,
)
from rupture.scoring.calibration.stage2_frozen import (
    BED_T_VARIANTS,
    CEIL_I,
    GATE_110,
    INT_I,
    Stage2,
    find,
    number,
)
from rupture.scoring.calibration.stage2_plan import Load, Work
from rupture.scoring.calibration.stage2_rank import (
    DOM_PLANTED,
    DOM_RULES,
    POOLED,
    b_law_levels,
    b_law_steps,
)

Cell = dict[str, Any]
Row = dict[str, Any]

BLOCKED = "blocked"
CLOSED, NOT_CLOSED = "CLOSED", "NOT CLOSED"
NOT_MEASURED = "not measured"
REACHABLE = "REACHABLE"
INT_TS, INT_BET = "INT-TS", "INT-BET"
QUIET = BED_T_VARIANTS[0]
STANDARD_ERRORS = 3.0
"""The design's Monte Carlo allowance, for the one comparison the file gives no number for."""


def said(text: str) -> str:
    """A sentence of the file on one line."""
    return " ".join(text.split())


def row(status: str, **more: Any) -> Row:
    return {"label": "SYNTHETIC", "status": status, **more}


def combined(states: Iterable[str]) -> str:
    """A failed cell decides; otherwise an unfinished or blocked one leaves the row ``not_run``."""
    found = set(states)
    if FAIL in found:
        return FAIL
    return NOT_RUN if found & {NOT_RUN, BLOCKED} else PASS


def lower_bound(count: int, n: int, confidence: float) -> float:
    """One-sided Clopper-Pearson."""
    return float(stats.beta.ppf(1.0 - confidence, count, n - count + 1)) if count else 0.0


def upper_bound(count: int, n: int, confidence: float) -> float:
    return float(stats.beta.ppf(confidence, count + 1, n - count)) if count < n else 1.0


def ratio_cell(hits: Sequence[int], sizes: Sequence[int]) -> Cell:
    """A rate whose denominator was counted too, batch by batch, with both standard errors.

    The batch error is that of a ratio of two totals. It is :class:`Measured`'s where all batches
    have the same size.
    """
    k, n, m = sum(hits), sum(sizes), len(sizes)
    if n == 0:
        return {"count": k, "out_of": n}
    rate = k / n
    left = math.fsum((h - rate * size) ** 2 for h, size in zip(hits, sizes, strict=True))
    batch_se = math.sqrt(m / (m - 1) * left) / n if m > 1 else math.nan
    return {
        "count": k,
        "out_of": n,
        "rate": round(rate, 6),
        "binomial_se": round(math.sqrt(rate * (1 - rate) / n), 6),
        "batch_se": round(batch_se, 6),
    }


class Judge:
    """Every row of the file, from the finished units that ``load`` returns."""

    def __init__(self, frozen: Stage2, load: Load) -> None:
        self.frozen, self.load = frozen, load
        self.limits: Mapping[str, str] = frozen.raw["judging_rules"]["limits"]

    # ------------------------------------------------------------ reading units
    def units(self, work: Work) -> list[Counts] | None:
        """All units in order, or nothing at all."""
        held = self.load(work)
        if any(unit not in held for unit in range(work.n_units)):
            return None
        return [held[unit] for unit in range(work.n_units)]

    def _batch_size(self, work: Work) -> int:
        row_of = {plan.CEILING: CEIL_I, plan.INT: INT_I, plan.PC_5: INT_I}
        return self.frozen.batch_size(row_of.get(work.part, GATE_110))

    def measured(self, work: Work, metric: str) -> Measured | None:
        units = self.units(work)
        if units is None:
            return None
        return Measured.of(_series(units, metric), self._batch_size(work))

    def cell(
        self,
        work: Work,
        metric: str,
        *,
        most: int | None = None,
        least: int | None = None,
        **more: Any,
    ) -> Cell:
        """One count. It is judged if a limit is given, and hidden if its configuration waits."""
        head = factors(work.config, **more)
        limit = {k: v for k, v in (("max_count", most), ("min_count", least)) if v is not None}
        if limit:
            head["limit"] = limit
        if work.part in (plan.PATHS, plan.RANKS) and self.blocks[work.config] is not None:
            return {**head, "status": BLOCKED, "reason": self.blocks[work.config]}
        found = self.measured(work, metric)
        if found is None:
            return {**head, "status": NOT_RUN}
        ok = (most is None or found.count <= most) and (least is None or found.count >= least)
        status = REPORTED if not limit else PASS if ok else FAIL
        return {**head, **found.cell(), "status": status}

    # ------------------------------------------------------------ CEIL-I
    @cached_property
    def ceil_i(self) -> Row:
        spec = self.frozen.row("CEIL-I")
        most = int(number(self.limits["detection"], r"most ([\d ]+) of 20 000"))
        high, low, w = find(spec["decisive"], r"j = (-?\d+) and (-?\d+) at W = (\d+)")
        steps, cells = ceil_i_effects(self.frozen), []
        for work in plan.ceiling(self.frozen):
            units = self.units(work)
            for index, j in enumerate(steps):
                decisive = j in (int(high), int(low)) and work.config.n_windows == int(w)
                head = factors(work.config, j=j, decisive=decisive, limit={"max_count": most})
                if units is None:
                    cells.append({**head, "status": NOT_RUN})
                    continue
                cells.append({**head, **self._rung(units[index], most), "status": REPORTED})
        decisive_cells = [cell for cell in cells if cell["decisive"]]
        return row(
            NOT_RUN if _unfinished(cells) else REPORTED,
            reading=said(spec["reading"]),
            published=[self._closed_words(cell) for cell in decisive_cells if _is_closed(cell)],
            bars=self._bars(decisive_cells),
            if_not_closed=said(spec["if_not_closed"]),
            limits_of_the_argument=said(spec["limits_of_the_argument"]),
            rep_win=self._rep_win(),
            cells=cells,
        )

    def _rung(self, unit: Counts, most: int) -> Cell:
        size = self.frozen.batch_size(CEIL_I)
        by_clustering: dict[str, Cell] = {}
        for name in self.frozen.row("CEIL-I")["world_0_clusterings"]:
            upper = Measured.of(_integers(unit[f"{name}|upper"]), size)
            by_clustering[name] = {
                "upper": upper.cell(),
                "lower": Measured.of(_integers(unit[f"{name}|lower"]), size).cell(),
                "critical_values_in_2^-30": [unit[f"{name}|c_high"], unit[f"{name}|c_low"]],
                "reading": CLOSED if upper.count <= most else NOT_CLOSED,
            }
        readings = [cell["reading"] for cell in by_clustering.values()]
        return {
            "clustering_known": by_clustering["base"]["reading"],
            "clustering_known_within_a_factor_of_two": CLOSED if CLOSED in readings else NOT_CLOSED,
            "world_0": by_clustering,
        }

    def _closed_words(self, cell: Cell) -> Cell:
        text = said(self.frozen.row("CEIL-I")["if_closed"])
        sentence = find(text, r'in these words: "([^"]+)"')[0]
        known, unknown = find(text, r'Add "([^"]+)" if .*; otherwise "([^"]+)"')
        added = known if cell["clustering_known"] == CLOSED else unknown
        joined = f"{sentence}, {added}" if added == known else f"{sentence} {added}"
        return {
            "exponents": cell["exponents"],
            "bed": cell["bed"],
            "direction": "too high" if cell["j"] > 0 else "too low",
            "words": f"{joined}.",
        }

    def _bars(self, decisive: Sequence[Cell]) -> list[Cell]:
        """What rungs closed at both exponent sets rule out for a later file."""
        text = said(self.frozen.row("CEIL-I")["what_it_bars"])
        rule = find(text, r"(a later file then proposes .* window counts alone): ")[0]
        always, sometimes = find(text, r": (none at all) if .*; otherwise (none that .*?)\. If")
        out = []
        for bed, j in dict.fromkeys((cell["bed"], cell["j"]) for cell in decisive):
            both = [cell for cell in decisive if (cell["bed"], cell["j"]) == (bed, j)]
            if not all(_is_closed(cell) for cell in both):
                continue
            known = all(cell["clustering_known"] == CLOSED for cell in both)
            direction = "too high" if j > 0 else "too low"
            words = f"{rule}: {always if known else sometimes}"
            out.append({"bed": bed, "direction": direction, "words": words})
        return out

    def _rep_win(self) -> Row:
        cells: list[Cell] = []
        for work in plan.rep_win(self.frozen):
            units = self.units(work)
            head = factors(work.config)
            if units is None:
                cells.append({**head, "status": NOT_RUN})
            else:
                cells.append({**head, "probability_by_j": units[0], "status": REPORTED})
        if _unfinished(cells):
            return row(NOT_RUN, cells=cells)
        found = [p for cell in cells for p in cell["probability_by_j"].values()]
        return row(REPORTED, range=[min(found), max(found)], cells=cells)

    # ------------------------------------------------------------ GATE-110
    @cached_property
    def gate_step_1(self) -> str:
        """The one answer that decides whether step 2 runs."""
        opened, issued = {}, {}
        for work in plan.gate(self.frozen, plan.GATE_STEP_1):
            is_open = self.measured(work, "base|gate_open")
            verdicts = self.measured(work, "base|not_rejected")
            if is_open is None or verdicts is None:
                return NOT_RUN
            opened[work.config.exponents] = is_open.count
            issued[work.config.exponents] = verdicts.count
        return gate_110_step_1(self.frozen, opened, issued)

    @cached_property
    def gate_110(self) -> Row:
        spec, step_1 = self.frozen.row("GATE-110"), self.gate_step_1
        first = [
            self._gate_cell(work, "base", None) for work in plan.gate(self.frozen, plan.GATE_STEP_1)
        ]
        out = row(step_1, step_1={"verdict": step_1, "cells": first})
        keys = {"NOT REACHABLE": "if_not_reachable", "UNDECIDED": "if_undecided"}
        if step_1 in keys:
            out["consequence"] = said(spec[keys[step_1]])
        if step_1 != REACHABLE:
            return out
        most = int(number(spec["step_2_only_if_reachable"], r"Limit (\d+) of"))
        cells = []
        for work in plan.gate(self.frozen, plan.GATE_STEP_2):
            judged, reported = gate_110_step_2_forecasts(self.frozen, work.config.exponents)
            cells += [self._gate_cell(work, name, most) for name in judged]
            cells += [self._gate_cell(work, name, None) for name in reported]
        verdict = combined(cell["status"] for cell in cells)
        out["step_2"] = {"verdict": verdict, "cells": cells}
        keys = {PASS: "if_both_pass", FAIL: "if_step_2_fails"}
        if verdict in keys:
            out["consequence"] = said(spec[keys[verdict]])
        return out

    def _gate_cell(self, work: Work, name: str, most: int | None) -> Cell:
        cell = self.cell(work, f"{name}|not_rejected", most=most, forecast=name)
        units = self.units(work)
        if units is None:
            return cell
        prefix = f"{name}|"
        others = [
            key.removeprefix(prefix)
            for key in units[0]
            if key.startswith(prefix) and "power:" not in key and key != f"{name}|not_rejected"
        ]
        size = self._batch_size(work)
        cell["also"] = {  # the gate opens or not for a whole batch, the rest counts schedules
            key: Measured.of(_series(units, prefix + key), 1 if key == "gate_open" else size).cell()
            for key in others
        }
        cell["power"] = {}
        cell["power_is"] = self._power_is
        for alternative in (*GATE, "grouped_2"):
            hits = _series(units, f"{name}|power:{alternative}")
            mean = float(np.mean(hits)) / POWER_SCHEDULES
            cell["power"][alternative] = {"mean": round(mean, 4), "hits_by_batch": hits}
        return cell

    @property
    def _power_is(self) -> str:
        """What the file has every power figure printed as until CAL-F is run."""
        text = said(self.frozen.raw["not_in_this_file"]["CAL-F"])
        return find(text, r'every power figure is printed as "([^"]+)"')[0]

    # ------------------------------------------------------------ INT
    @cached_property
    def int_cells(self) -> dict[str, list[Cell]]:
        """Every judged miss count, by candidate, in the file's order."""
        level = self.frozen.row("INT")["level"]
        limit = {bed: int(spec["max_count"]) for bed, spec in level["pass_if"].items()}
        shapes = [pair for pair in level["pairs"] if pair != TIE]
        out: dict[str, list[Cell]] = {INT_TS: [], INT_BET: []}

        def add(candidate: str, work: Work, bed: str, pair: str, truth: str | None) -> None:
            metric = f"{candidate}|{pair}|miss"
            more: Cell = {"pair": pair} | ({} if truth is None else {"truth": truth})
            metric = metric if truth is None else f"{truth}|{metric}"
            cell = self.cell(work, metric, most=limit[bed], **more)
            out[candidate].append(self._with_upper_bound(cell))

        for work in plan.intervals(self.frozen):
            if work.config.bed.startswith("uncapped-"):
                add(INT_BET, work, "bed_IU", TIE, "base")
                continue
            for truth in self.frozen.int_truths:
                add(INT_TS, work, "bed_I", TIE, truth)
                add(INT_BET, work, "bed_I", TIE, truth)
                for pair in shapes if work.config.bed == "concentrated" else ():
                    add(INT_TS, work, "bed_I", pair, truth)
        for work in plan.bed_t(self.frozen, plan.PATHS):
            add(INT_TS, work, "bed_T", TIE, None)
            add(INT_BET, work, "bed_T", TIE, None)
            for pair in shapes:
                add(INT_TS, work, "bed_T", pair, None)
        return out

    @property
    def _confidence(self) -> float:
        text = self.limits["detection"]
        return number(text, r"one-sided ([\d.]+) % Clopper-Pearson") / 100.0

    def _with_upper_bound(self, cell: Cell) -> Cell:
        if "count" in cell:
            bound = upper_bound(cell["count"], cell["replicates"], self._confidence)
            cell["upper_99.9"] = round(bound, 6)
        return cell

    @cached_property
    def int_row(self) -> Row:
        spec = self.frozen.row("INT")
        candidates = {name: self._candidate(name) for name in (INT_TS, INT_BET)}
        out = row(
            REPORTED if all(c["status"] != NOT_RUN for c in candidates.values()) else NOT_RUN,
            applies_only_if=said(spec["applies_only_if"]),
            candidates=candidates,
            crosscheck=self._crosscheck(),
            reported_only=self._int_reported(),
            label_uninformative=said(spec["outcomes"]["label_uninformative"]),
            what_it_can_never_do=said(spec["outcomes"]["what_it_can_never_do"]),
            never_said=said(spec["outcomes"]["wording_if_adopted_later"]["neither"]),
        )
        states = [candidate["status"] for candidate in candidates.values()]
        if states == [FAIL, FAIL]:
            text = said(spec["outcomes"]["level_fails_in_any_judged_cell"])
            out["consequence"] = find(text, r"(If both fail, .*)$")[0]
        elif states == [PASS, PASS]:
            out["consequence"] = said(spec["one_candidate_is_named"])
        return out

    def _candidate(self, name: str) -> Row:
        outcomes, cells = self.frozen.row("INT")["outcomes"], self.int_cells[name]
        status = combined(cell["status"] for cell in cells)
        out = row(status)
        if status == FAIL:
            text = said(outcomes["level_fails_in_any_judged_cell"])
            out["consequence"] = find(text, r"^(.*?\.) If both fail")[0]
        if status == PASS:
            out["consequence"] = said(outcomes["level_holds"])
            out["wording_if_adopted_later"] = said(outcomes["wording_if_adopted_later"][name])
            out["called"] = "conservative" if self._conservative(cells) else "nominal 97.5 %"
        if not _unfinished(cells):
            worst = max(cells, key=lambda cell: float(cell["upper_99.9"]))
            rates = [cell["rate"] for cell in cells]
            out["measured_miss_rate"] = {
                "lowest": min(rates),
                "highest": max(rates),
                "highest_upper_99.9": worst["upper_99.9"],
                "in": {k: worst[k] for k in ("exponents", "bed", "pair", "truth") if k in worst},
            }
        out["detection"] = self._detections(name)
        out["cells"] = cells
        return out

    def _conservative(self, cells: Sequence[Cell]) -> bool:
        """Every judged cell, not one of them."""
        text = self.frozen.row("INT")["outcomes"]["label_conservative"]
        many, n_many, few, n_few = (
            int(part.replace(" ", ""))
            for part in find(text, r"below ([\d ]+) of ([\d ]+) and ([\d ]+) of ([\d ]+) \(")
        )
        share = {"bed_I": many / n_many, "bed_T": few / n_few}
        return all(
            cell["count"]
            <= round(share["bed_T" if _on_bed_t(cell) else "bed_I"] * cell["replicates"])
            for cell in cells
        )

    def _detections(self, name: str) -> list[Cell]:
        spec = self.frozen.row("INT")
        needed = {b: int(s["min_count"]) for b, s in spec["detection"]["informative_if"].items()}
        label = find(said(spec["outcomes"]["label_uninformative"]), r'"([^"]+)"')[0]
        marked, *others = detection_steps(self.frozen)
        cells = []
        works = [w for w in plan.intervals(self.frozen) if not w.config.bed.startswith("uncapped")]
        for work in [*works, *plan.bed_t(self.frozen, plan.PATHS)]:
            on_bed_t = work.part == plan.PATHS
            prefix = "" if on_bed_t else "base|"
            least = needed["bed_T" if on_bed_t else "bed_I"]
            more: Cell = {"pair": CHALLENGER_RIGHT}
            cell = self.cell(work, f"{prefix}{name}|detected@{marked}", least=least, **more)
            if cell["status"] in (PASS, FAIL):
                cell["called"] = "informative" if cell["status"] == PASS else label
                cell["status"] = REPORTED
            cells.append({**cell, "j": marked})
            for j in others:
                other = self.cell(work, f"{prefix}{name}|detected@{j}", **more)
                cells.append({**other, "j": j})
        return cells

    def _crosscheck(self) -> Row:
        """Detections on Bed I that the likelihood-ratio bound says no valid method can reach."""
        marked = detection_steps(self.frozen)[0]
        ceilings = {
            (cell["exponents"], cell["bed"], cell["W"]): cell["world_0"]["base"]["upper"]
            for cell in self.ceil_i["cells"]
            if cell["j"] == marked and "world_0" in cell
        }
        above, compared = [], 0
        for name in (INT_TS, INT_BET):
            for cell in self._detections(name):
                key = (cell["exponents"], cell["bed"], cell["W"])
                if cell["j"] != marked or "rate" not in cell or key not in ceilings:
                    continue
                compared += 1
                ceiling = ceilings[key]
                error = math.hypot(cell["binomial_se"], ceiling["binomial_se"])
                if cell["rate"] - ceiling["rate"] > STANDARD_ERRORS * error:
                    head = {"candidate": name, "exponents": key[0], "bed": key[1]}
                    above.append({**head, "rate": cell["rate"], "ceiling": ceiling["rate"]})
        text = said(self.frozen.row("INT")["detection"]["crosscheck"])
        return row(REPORTED, rule=text, compared=compared, above_the_ceiling=above)

    def _int_reported(self) -> dict[str, list[Cell]]:
        uncapped, overreach, selected = [], [], []
        for work in plan.intervals(self.frozen):
            if work.config.bed.startswith("uncapped-"):
                metric = f"base|{INT_TS}|{TIE}|miss"
                uncapped.append(self.cell(work, metric, pair=TIE, truth="base"))
            if work.config.bed == "concentrated":
                for truth in self.frozen.int_truths:
                    for pair in OVERREACH_PAIRS:
                        metric = f"{truth}|{INT_BET}|{pair}|theta_at_k_L_above_theta"
                        overreach.append(self.cell(work, metric, pair=pair, truth=truth))
        for work in plan.bed_t(self.frozen, plan.PATHS):
            for pair in OVERREACH_PAIRS:
                metric = f"{INT_BET}|{pair}|theta_at_k_L_above_theta"
                overreach.append(self.cell(work, metric, pair=pair))
            if work.config.bed.endswith(QUIET):
                selected.append(self._selected_misses(work))
        return {
            "INT-TS on bed_IU": uncapped,
            "theta(k_L) above theta": overreach,
            "misses among the schedules DOM-T selects": selected,
        }

    def _selected_misses(self, work: Work) -> Cell:
        cell = self.cell(work, "selected|schedules")
        head = factors(work.config)
        units = self.units(work)
        if units is None or cell["status"] == BLOCKED:
            return {**head, "status": cell["status"]}
        prefix = "selected|"
        keys = [k for k in units[0] if k.startswith(prefix) and k.endswith("|miss")]
        chosen = _series(units, "selected|schedules")
        misses = {k.removeprefix(prefix): ratio_cell(_series(units, k), chosen) for k in keys}
        if cell["count"] < self._dom_t_minimum:  # DOM-T quotes no rate on so few schedules
            misses = {k: {"count": found["count"]} for k, found in misses.items()}
        return {**head, "schedules": cell["count"], "misses": misses, "status": REPORTED}

    # ------------------------------------------------------------ IMP-MEAN
    @cached_property
    def imp_mean(self) -> dict[Config, Cell]:
        text = said(self.frozen.row("IMP-MEAN")["pass_if"])
        errors = number(text, r"<= (\d+) times the square root")
        share = number(text, r"in at least (\d+) % of") / 100.0
        out = {}
        for work in plan.bed_t(self.frozen, plan.RANKS):
            head = factors(work.config)
            units = self.units(work)
            if units is None:
                out[work.config] = {**head, "status": NOT_RUN}
                continue

            def total(key: str, units: list[Counts] = units) -> float:
                return math.fsum(float(u.get(f"imp_mean|{key}", 0)) for u in units)  # type: ignore[arg-type]

            windows, within = int(total("windows")), int(total("windows_within"))
            difference = total("sum_of_set_means") - total("sum_of_mu")
            error = math.sqrt(total("sum_of_squared_errors"))
            least = math.ceil(round(share * windows, 6))
            ok = windows > 0 and abs(difference) <= errors * error and within >= least
            out[work.config] = {
                **head,
                "windows": windows,
                "sum_of_set_means_less_sum_of_mu": round(difference, 6),
                "standard_error": round(error, 6),
                "limit_in_standard_errors": errors,
                "windows_within": within,
                "limit": {"min_count": least},
                "status": PASS if ok else FAIL,
            }
        return out

    # ------------------------------------------------------------ IMP-RANK
    @cached_property
    def imp_rank_first(self) -> dict[Config, Cell]:
        given = self.frozen.row("IMP-RANK")["pass_if"]
        lag = given["lag_one_autocorrelation"]["max_abs"]
        bands = {
            name: (int(limit.get("min_count", 0)), int(limit["max_count"]))
            for name, limit in given.items()
            if "max_count" in limit
        }
        works = plan.bed_t(self.frozen, plan.RANKS)
        return {work.config: self._imp_rank_cell(work, bands, lag) for work in works}

    @cached_property
    def _failed_alone(self) -> Config | None:
        """The one configuration that failed so far. Only its re-run can show that it is a bug."""
        failed = [c for c, cell in self.imp_rank_first.items() if cell["status"] == FAIL]
        return failed[0] if len(failed) == 1 else None

    @cached_property
    def rerun_needed(self) -> Work | None:
        """The one re-run: all four configurations are finished and exactly one of them failed."""
        if self._failed_alone is None or _unfinished(self.imp_rank_first.values()):
            return None
        return plan.rerun(self.frozen, self._failed_alone)

    @cached_property
    def imp_rank_rerun(self) -> Cell | None:
        """The re-run, or why there is none yet; None if the first runs call for none."""
        if self._failed_alone is None:
            return None
        if self.rerun_needed is None:
            reason = "re-run not reached: whether another configuration fails is not known"
            return {**factors(self._failed_alone), "status": NOT_RUN, "reason": reason}
        given = self.frozen.row("IMP-RANK")["rerun_limits"]
        bands = {name: (v[0], v[1]) for name, v in given.items() if isinstance(v, list)}
        return self._imp_rank_cell(self.rerun_needed, bands, given["lag_one_autocorrelation"])

    @cached_property
    def imp_rank(self) -> dict[Config, str]:
        """The status that decides each configuration, the re-run included."""
        out = {config: str(cell["status"]) for config, cell in self.imp_rank_first.items()}
        if self._failed_alone is not None and self.imp_rank_rerun is not None:
            out[self._failed_alone] = str(self.imp_rank_rerun["status"])
        return out

    def _imp_rank_cell(self, work: Work, bands: Mapping[str, tuple[int, int]], lag: float) -> Cell:
        head = factors(work.config)
        units = self.units(work)
        if units is None:
            return {**head, "status": NOT_RUN}
        counts: dict[str, Cell] = {}
        for name, (least, most) in bands.items():
            for label, metric in self._metrics(name):
                found = self.measured(work, f"randomised|{metric}")
                if found is None:  # pragma: no cover - the units are complete
                    raise AssertionError
                ok = least <= found.count <= most
                limit = {"min_count": least, "max_count": most}
                counts[label] = {**found.cell(), "limit": limit, "status": PASS if ok else FAIL}
        pairs = work.n_units * self._batch_size(work) * (work.config.n_windows - 1)
        total = math.fsum(float(unit["randomised|lag_one_sum"]) for unit in units)  # type: ignore[arg-type]
        counts["lag_one_autocorrelation"] = {
            "pairs": pairs,
            "value": round(total / pairs, 7),
            "standard_error": round(1.0 / math.sqrt(pairs), 7),
            "limit": {"max_abs": lag},
            "status": PASS if abs(total / pairs) <= lag else FAIL,
        }
        return {
            **head,
            "replicates": work.n_units * self._batch_size(work),
            "checks": counts,
            "status": combined(check["status"] for check in counts.values()),
        }

    def _metrics(self, name: str, suffix: str = "") -> list[tuple[str, str]]:
        """``(label, metric)`` of one named limit: one for a component, three for B's law."""
        if name.startswith("test_of_B_law"):
            challengers = [*map(str, b_law_steps(self.frozen)), POOLED]
            return [(f"{name}:{c}", f"b_law:{c}{suffix}") for c in challengers]
        return [(name, "single" if name == "single_window" else name)]

    # ------------------------------------------------------------ blocking
    @cached_property
    def blocks(self) -> dict[Config, str | None]:
        """Why a Bed T configuration may not be read yet, or None if it may."""
        states = {
            config: {str(cell["status"]), self.imp_rank[config]}
            for config, cell in self.imp_mean.items()
        }
        if any(FAIL in found for found in states.values()):
            reason = "an implementation check failed: there is a bug, and all four wait for it"
            return dict.fromkeys(states, reason)
        waiting = "its implementation checks are unfinished"
        return {c: waiting if NOT_RUN in found else None for c, found in states.items()}

    def _check_row(self, name: str, cells: list[Cell], states: Iterable[str]) -> Row:
        status = combined(states)
        out = row(status, cells=cells)
        if status == FAIL:
            out["consequence"] = said(self.frozen.row(name)["if_it_fails"])
        return out

    # ------------------------------------------------------------ RANK-T
    @cached_property
    def rank_t(self) -> Row:
        spec, works = self.frozen.row("RANK-T"), plan.bed_t(self.frozen, plan.RANKS)
        usual = b_law_levels(self.frozen)[0]
        parts: dict[str, Row] = {}
        for name, limit in spec["pass_if"].items():
            level = float(name.rpartition("_")[2]) if "_at_" in name else usual
            cells = [
                self.cell(work, metric, most=int(limit["max_count"]), statistic=label)
                for label, metric in self._metrics(name, f"@{level:g}")
                for work in works
            ]
            parts[name] = {"status": combined(c["status"] for c in cells), "cells": cells}
        states = {name: part["status"] for name, part in parts.items()}
        return row(
            combined(states.values()),
            by_component=parts,
            consequence=self._rank_t_words(states),
            reported=[self._rank_t_reported(work) for work in works],
        )

    def _rank_t_words(self, states: Mapping[str, str]) -> dict[str, str]:
        """What the file says follows for each component."""
        passed = said(self.frozen.row("RANK-T")["if_it_passes"])
        text = said(self.frozen.row("RANK-T")["if_it_fails"])
        reverts = find(text, r"^(.*?) If `total` fails")[0]
        both = find(text, r"(If `total` fails .*?judged it\.)")[0]
        b_law = find(text, r"(If a test of B's law fails .*?reverts\.)")[0]
        no_claim = find(text, r"(If only the 0.025 line fails, .*)$")[0]
        out = {}
        for name in ("total", "location", "dispersion", "test_of_B_law"):
            words = {PASS: passed, FAIL: b_law if name == "test_of_B_law" else reverts}
            out[name] = words.get(states[name], NOT_RUN)
        if [states[name] for name in ("total", "location", "dispersion")] == [FAIL, PASS, PASS]:
            out |= dict.fromkeys(("total", "location", "dispersion"), both)
        line = "test_of_B_law_at_0.025"
        if states[line] == FAIL:
            out[line] = no_claim if states["test_of_B_law"] == PASS else out["test_of_B_law"]
        else:
            out[line] = "within its limit" if states[line] == PASS else NOT_RUN
        return out

    def _rank_t_reported(self, work: Work) -> Cell:
        cell = self.cell(work, "single")
        units = self.units(work)
        if units is None or cell["status"] == BLOCKED:
            return cell
        sides = ("location_low", "location_high", "dispersion_low", "dispersion_high")
        size = self._batch_size(work)
        counted = {name: Measured.of(_series(units, name), size) for name in ("single", *sides)}
        kish = np.array([value for unit in units for value in unit["kish"]], dtype=np.float64)  # type: ignore[union-attr]
        return {
            **factors(work.config),
            "single_window": counted["single"].cell(),
            "sides": {side: counted[side].cell() for side in sides},
            "windows_extended": sum(_series(units, "windows_extended")),
            "kish_effective_windows": {
                "mean": round(float(kish.mean()), 3),
                "quantiles_05_50_95": [
                    round(float(q), 3) for q in np.quantile(kish, (0.05, 0.5, 0.95))
                ],
            },
            "status": REPORTED,
        }

    # ------------------------------------------------------------ DOM-T
    def _dom_t_kinds(self) -> dict[str, tuple[str, float]]:
        """The seven rejections: their metric and nominal rate."""
        at = b_law_levels(self.frozen)[0]
        share = at / rank.N_COMPONENTS
        names = {"total": at, "location": share, "dispersion": share, "single_window": share}
        out = {name: (self._metrics(name)[0][1], rate) for name, rate in names.items()}
        return out | {
            label: (metric, at) for label, metric in self._metrics("test_of_B_law", f"@{at:g}")
        }

    @cached_property
    def dom_t(self) -> Row:
        spec = self.frozen.row("DOM-T")
        works = [w for w in plan.bed_t(self.frozen, plan.RANKS) if w.config.bed.endswith(QUIET)]
        by_rule = {rule: [self._dom_t_cell(work, rule) for work in works] for rule in DOM_RULES}
        cells = by_rule[DOM_PLANTED]
        measured = [cell for cell in cells if "rejections" in cell]
        consequence = said(spec["consequence"])
        words = find(consequence, r'the words "([^"]+)"')[0]
        kinds: dict[str, Cell] = {}
        for name in self._dom_t_kinds() if measured else ():
            found = [cell["rejections"][name] for cell in measured]
            above = any(f["above_nominal"] for f in found)
            kinds[name] = {
                "rate": max(f["rate"] for f in found),
                "above_nominal": above,
                "consequence": (
                    f'printed with the measured rate and the words "{words}"; no condition in any '
                    "comparison or promotion rule unless the schedule was fixed before its period "
                    "began"
                    if above
                    else "keeps its standing, and the rate is printed"
                ),
            }
        unfinished = _unfinished(cells)
        out = row(NOT_RUN if unfinished else REPORTED if measured else NOT_MEASURED, cells=cells)
        if kinds:
            out |= {"by_rejection": kinds, "rule": consequence}
        elif not unfinished:
            out["consequence"] = find(
                consequence, r"(If neither set was measured, .*?else changes)"
            )[0]
        out["published_without_consequence"] = {
            "rules": said(spec["also_published_without_consequence"]),
            **{rule: by_rule[rule] for rule in DOM_RULES if rule != DOM_PLANTED},
        }
        return out

    @property
    def _dom_t_minimum(self) -> int:
        """Qualifying schedules below which no rate is quoted."""
        return int(number(self.frozen.row("DOM-T")["minimum"], r"Fewer than (\d+) qualify"))

    def _dom_t_cell(self, work: Work, rule: str) -> Cell:
        spec = self.frozen.row("DOM-T")
        cell = self.cell(work, f"{rule}|schedules", rule=rule)
        units = self.units(work)
        if units is None or cell["status"] == BLOCKED:
            return cell
        n = cell["count"]
        out = {**factors(work.config, rule=rule), "of": cell["replicates"], "qualify": n}
        out["qualify_se"] = {"binomial": cell["binomial_se"], "batch": cell["batch_se"]}
        if n < self._dom_t_minimum:
            return {**out, "status": NOT_MEASURED}
        level = number(spec["published"], r"exact ([\d.]+) % intervals") / 100.0
        one_sided = 0.5 + level / 2.0
        qualify = _series(units, f"{rule}|schedules")
        rejections: dict[str, Cell] = {}
        for name, (metric, nominal) in self._dom_t_kinds().items():
            found = ratio_cell(_series(units, f"{rule}|{metric}"), qualify)
            count = found["count"]
            low, high = lower_bound(count, n, one_sided), upper_bound(count, n, one_sided)
            rejections[name] = {
                **found,
                "interval": [round(low, 6), round(high, 6)],
                "nominal": round(nominal, 6),
                "above_nominal": low > nominal,
            }
        return {**out, "rejections": rejections, "status": REPORTED}

    # ------------------------------------------------------------ positive controls
    @cached_property
    def controls(self) -> dict[str, Row]:
        return {"PC-1": self._pc_1(), "PC-5": self._pc_5()}

    @property
    def _did_not_fire(self) -> str:
        text = said(self.frozen.raw["positive_controls"]["rule"])
        return find(text, r'recorded as "([^"]+)"')[0]

    def _pc_1(self) -> Row:
        spec = self.frozen.control("PC-1")
        share = number(spec["fires_if"], r"at least (\d+) %") / 100.0
        exponents, variant = find(spec["bed"], r"bed_T (\w+) (\w+)")
        cells, decided = [], NOT_RUN
        for work in plan.bed_t(self.frozen, plan.PATHS):
            decides = work.config == self.frozen.bed_t_config(exponents, variant)
            head = {**factors(work.config), "decides": decides}
            if self.blocks[work.config] is not None:
                cells.append({**head, "status": BLOCKED})
                continue
            units = self.units(work)
            if units is None:
                cells.append({**head, "status": NOT_RUN})
                continue
            # windows of one schedule move together, so the batch error is the one to read
            rate = ratio_cell(_series(units, "PC-1|rejected"), _series(units, "PC-1|windows"))
            rejected, windows = rate.pop("count"), rate.pop("out_of")
            fired = windows > 0 and rejected >= share * windows
            status = ("fired" if fired else "did_not_fire") if decides else REPORTED
            cells.append(
                {**head, "windows": windows, "rejected": rejected, **rate, "status": status}
            )
            decided = status if decides else decided
        return self._control_row(decided, cells)

    def _pc_5(self) -> Row:
        least = int(self.frozen.control("PC-5")["fires_if_count_at_least"])
        cell = self.cell(plan.pc_5(self.frozen), "misses", least=least)
        named = {PASS: "fired", FAIL: "did_not_fire"}
        cell["status"] = named.get(cell["status"], cell["status"])
        return self._control_row(cell["status"], [cell])

    def _control_row(self, status: str, cells: list[Cell]) -> Row:
        out = row(status, cells=cells)
        if status == "did_not_fire":
            out["consequence"] = self._did_not_fire
        return out

    # ------------------------------------------------------------ predictions
    def predictions(self) -> list[Cell]:
        """Each prediction of the file beside what happened. They decide nothing."""
        happened = [
            self._happened_ceiling(),
            self._happened_gate(),
            self._happened_ranks(),
            self._happened_intervals(),
            self._happened_dom_t(),
        ]
        written = self.frozen.raw["provenance_and_scope"]["predictions"]
        return [
            {"prediction": said(text), **what} for text, what in zip(written, happened, strict=True)
        ]

    def _happened_ceiling(self) -> Cell:
        cells = [c for c in self.ceil_i["cells"] if c["decisive"] and c["bed"] == "quiet"]
        if _unfinished(cells):
            return _outcome(None, NOT_RUN)
        readings = ("clustering_known", "clustering_known_within_a_factor_of_two")
        found = {f"{c['exponents']} j={c['j']}": {k: c[k] for k in readings} for c in cells}
        return _outcome(all(_is_closed(c) for c in cells), found)

    def _happened_gate(self) -> Cell:
        cells = self.gate_110["step_1"]["cells"]
        if _unfinished(cells):
            return _outcome(None, NOT_RUN)
        found = {c["exponents"]: f"{c['count']} of {c['replicates']}" for c in cells}
        return _outcome(all(2 * c["count"] < c["replicates"] for c in cells), found)

    def _happened_ranks(self) -> Cell:
        found = {name: part["status"] for name, part in self.rank_t["by_component"].items()}
        status = combined(found.values())
        return _outcome(None if status == NOT_RUN else status == PASS, found)

    def _happened_intervals(self) -> Cell:
        found: Cell = {}
        verdicts: list[bool | None] = []
        marked = detection_steps(self.frozen)[0]
        for name, candidate in self.int_row["candidates"].items():
            level = candidate["status"]
            quiet = {
                f"{c['exponents']}/{c['bed']}": c.get("called", c["status"])
                for c in candidate["detection"]
                if c["j"] == marked and c["bed"] in (QUIET, f"bedT-{QUIET}")
            }
            found[name] = {"level": level, "quiet beds": quiet}
            labels = set(quiet.values())
            if level == FAIL or "informative" in labels:
                verdicts.append(False)
            else:
                verdicts.append(None if level == NOT_RUN or len(labels) != 1 else True)
        verdict = False if False in verdicts else None if None in verdicts else True
        return _outcome(verdict, found)

    def _happened_dom_t(self) -> Cell:
        found: Cell = {}
        parts: dict[str, bool | None] = {}
        for cell in self.dom_t["cells"]:
            exponents, status = cell["exponents"], cell["status"]
            single = cell.get("rejections", {}).get("single_window")
            found[exponents] = {"qualify": cell.get("qualify"), "single_window": single or status}
            if status in (NOT_RUN, BLOCKED):
                parts[exponents] = None
            elif exponents == "nepal":
                parts[exponents] = status == NOT_MEASURED
            elif single is None:
                parts[exponents] = None
            elif single["above_nominal"]:
                parts[exponents] = True
            else:  # a rate above nominal that the interval does not separate from it is undecided
                parts[exponents] = None if single["rate"] > single["nominal"] else False
        verdict = False if False in parts.values() else None if None in parts.values() else True
        return _outcome(verdict, found)

    # ------------------------------------------------------------ everything
    def follow_up_after_gate(self) -> list[Work]:
        """GATE-110 step 2, only if step 1 says so."""
        return plan.gate(self.frozen, plan.GATE_STEP_2) if self.gate_step_1 == REACHABLE else []

    def follow_up_after_ranks(self) -> list[Work]:
        """The re-run of IMP-RANK, only if exactly one configuration failed."""
        return [] if self.rerun_needed is None else [self.rerun_needed]

    def rows(self) -> dict[str, Row]:
        rank_cells = list(self.imp_rank_first.values())
        imp_rank = self._check_row("IMP-RANK", rank_cells, self.imp_rank.values())
        if self.imp_rank_rerun is not None:
            imp_rank["rerun"] = self.imp_rank_rerun
        mean_cells = list(self.imp_mean.values())
        support = self.frozen.raw["support_rule"]
        return {
            "CEIL-I": self.ceil_i,
            "GATE-110": self.gate_110,
            "INT": self.int_row,
            "IMP-MEAN": self._check_row("IMP-MEAN", mean_cells, (c["status"] for c in mean_cells)),
            "IMP-RANK": imp_rank,
            "RANK-T": self.rank_t,
            "DOM-T": self.dom_t,
            "support_rule": row(
                "applied, not tested",
                applied_here_as=said(support["applied_here_as"]),
                at_any_other_length=said(support["at_any_other_length"]),
            ),
        }


# ---------------------------------------------------------------- helpers
def _integer(value: object) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        msg = f"expected a count, got {value!r}"
        raise TypeError(msg)
    return value


def _series(units: Iterable[Counts], metric: str) -> list[int]:
    """One count, unit by unit."""
    return [_integer(unit[metric]) for unit in units]


def _integers(value: object) -> list[int]:
    if not isinstance(value, list):
        msg = f"expected counts by batch, got {value!r}"
        raise TypeError(msg)
    return [_integer(v) for v in value]


def _unfinished(cells: Iterable[Cell]) -> bool:
    return any(cell["status"] in (NOT_RUN, BLOCKED) for cell in cells)


def _is_closed(cell: Cell) -> bool:
    return bool(cell.get("clustering_known_within_a_factor_of_two") == CLOSED)


def _on_bed_t(cell: Cell) -> bool:
    return str(cell["bed"]).startswith("bedT-")


def _outcome(as_predicted: bool | None, happened: object) -> Cell:
    """``None``: unfinished, or the measurement does not settle it."""
    return {"happened": happened, "as_predicted": as_predicted}
