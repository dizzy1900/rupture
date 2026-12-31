"""Version 2 as a whole, on a fresh seed: marks V1 to V3 of the committed plan (ADR-0090).

SYNTHETIC catalogues only. Version 2 kept version 1's rule for Mc and T0, so V1 and V2 look at
that rule again with a seed it has not seen. V3 asks whether the two versions decide the same
inputs on version 1's 32 recovery catalogues. Where they do, the fit is the same fit and version
1's committed row stands for it. The map marks are run again too, which the plan did not ask for.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

from rupture.pipelines import repaired_recovery, repaired_rule_check
from rupture.pipelines import repaired_v2_map_check as map_check
from rupture.pipelines import repaired_v2_rule_check as rule_check
from rupture.pipelines.baseline_recipe import decide
from rupture.pipelines.repaired_baseline import run_pending, say, write_json
from rupture.pipelines.repaired_v2 import decide_v2

LABEL = "SYNTHETIC: simulated catalogues with declared parameters; no observation enters"
SEED = 20261231
# what one version's recipe states and the other's does not
ONLY_V2 = {"name", "map_events", "lowest_bin_alarm", "recent_step_alarm", "switches"}
COMMITTED = Path("reports/repaired-baseline/synthetic-recovery.json")


def same_decision(bed: repaired_recovery.Bed, replicate: int) -> bool:
    _complete, seen = repaired_recovery.catalogues(bed, replicate)
    region = repaired_recovery.bed_region(bed)
    old = decide(seen, region, bed.cutoff).model_dump(exclude=ONLY_V2)
    return decide_v2(seen, region, bed.cutoff).model_dump(exclude=ONLY_V2) == old


def _v1_bed_path(work: Path, index: int) -> Path:
    return work / "v2-whole" / f"{SEED}-{index:02d}.json"


def pending(work: Path) -> Iterator[Callable[[float], None]]:
    yield from rule_check.pending(work, SEED, rule_check.CATALOGUES)
    yield from map_check.pending(work, SEED, map_check.CATALOGUES)
    for i, (name, cutoff, kind) in enumerate(repaired_rule_check.bed_list()):
        path = _v1_bed_path(work, i)
        if not path.exists():

            def task(
                _left: float,
                path: Path = path,
                name: str = name,
                cutoff: float = cutoff,
                kind: str = kind,
            ) -> None:
                write_json(path, repaired_rule_check.run_bed(name, cutoff, 400, kind, SEED))
                say(f"SYNTHETIC version 1's bed {name} {kind} to {cutoff:.0f}")

            yield task


def _read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def summarise(work: Path) -> dict[str, Any]:
    rules = [
        _read(rule_check._path(work, SEED, rule_check.CATALOGUES, i, cutoff))
        for i in range(len(rule_check.CASES))
        for cutoff in rule_check.CUTOFFS
    ]
    maps = [
        _read(map_check._path(work, SEED, map_check.CATALOGUES, name, variant))
        for name in repaired_recovery.BEDS
        for variant in map_check.VARIANTS
    ]
    v1_beds = [_read(_v1_bed_path(work, i)) for i in range(len(repaired_rule_check.bed_list()))]
    first = rule_check.judge(rules, "v1")
    second = repaired_rule_check.judge(v1_beds)
    committed = _read(COMMITTED)["beds"]
    third: dict[str, dict[str, Any]] = {
        name: {
            "same_decision": sum(
                same_decision(bed, i) for i in range(repaired_recovery.REPLICATES)
            ),
            "catalogues": repaired_recovery.REPLICATES,
            "version_1_marks": {k[:2]: m["passed"] for k, m in committed[name]["marks"].items()},
        }
        for name, bed in repaired_recovery.BEDS.items()
    }
    needed = ("D1", "D2", "D3", "D4", "D7")
    return {
        "label": LABEL,
        "seed": SEED,
        "V1": {
            "passed": all(first[k]["passed"] for k in ("N1", "N2", "N3", "N4")),
            "marks": {k: first[k] for k in ("N1", "N2", "N3", "N4")},
        },
        "V2": {
            "passed": second["A1"]["largest_share"] <= 0.10
            and second["A2"]["passed"]
            and second["A3"]["passed"],
            "marks": second,
        },
        "V3": {
            "passed": all(
                b["same_decision"] == b["catalogues"]
                and all(b["version_1_marks"][k] for k in needed)
                for b in third.values()
            ),
            "beds": third,
        },
        "map_again": map_check.judge(maps),
        "dropped_changes_again": {
            rule: v["failed"] for rule, v in rule_check.verdict(rules).items()
        },
        "alarms": [
            {
                "case": r["case"],
                "group": r["group"],
                "cutoff": r["cutoff"],
                **r["alarms"],
                "incomplete_era_admitted": r["rules"]["v1"]["incomplete_era_admitted"],
            }
            for r in rules
        ],
        "rules": rules,
        "maps": maps,
        "version_1_beds": v1_beds,
    }


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m rupture.pipelines.repaired_v2_whole_check")
    parser.add_argument("command", choices=("run", "judge"))
    parser.add_argument("--work", type=Path, default=Path(".scratch/repaired-v2"))
    parser.add_argument("--budget", type=float, default=50.0, help="seconds before stopping")
    parser.add_argument(
        "--out", type=Path, default=Path("reports/repaired-baseline-v2/synthetic-whole.json")
    )
    args = parser.parse_args()
    if args.command == "run":
        sys.exit(run_pending(pending(args.work), args.budget))
    found = summarise(args.work)
    say(json.dumps({k: found[k]["passed"] for k in ("V1", "V2", "V3")}))
    write_json(args.out, found)


if __name__ == "__main__":
    main()
