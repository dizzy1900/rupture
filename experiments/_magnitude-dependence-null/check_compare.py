"""Compare the study program's answers with the slow reference's (mark K1). SYNTHETIC cases only.

Reads check.npz, which holds the study's answers, and the folder of answers check_reference.py
wrote. Prints for each case and quantity the largest difference, the tolerance and PASS or FAIL.
NOTE marks a quantity the frozen pages give no tolerance for, or leave open; it is printed and does
not decide. A quantity missing on either side is a FAIL. Exit 0 only if nothing fails.

    python check_compare.py CHECK_NPZ ANSWERS_DIR [--out RESULT.json] [--cases A1 R5 ...]
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np

CASES = ("A1", "A3", "A6", "A7", "R2b", "R5", "PA39", "PR39b", "A1full")
ARM_O_CASES = ("A1", "PA39")
FINE_CASES = ("R5",)
CUTS = ("C0", "C1", "C2", "C3a", "C3b")
GAINS = ("G_SM", "G_SEP", "G_S0")

WEIGHT = 1e-9  # formats.md 7
SCORE = 1e-9  # formats.md 7, each d_j
SHAPE = 0.002  # formats.md 7, delta and g
GAIN = 0.05  # formats.md 7, G with each program's own fit
PRUNING = 0.01  # formats.md 7
LOGLIK = 1e-6  # formats.md 7, relative; printed for the full clock, used for the short one too
TOTAL = 1e-6  # formats.md 7, full-clock gains in nats; used for the other sums of d_j too
RISE = 0.02  # check-format.md


@dataclass(frozen=True)
class Line:
    """One comparison. `difference` is null where there was nothing to compare."""

    case: str
    quantity: str
    difference: float | None
    tolerance: float | None
    status: str
    remark: str = ""


def dig(tree: Any, path: str) -> Any:
    """The value at a slash-separated path, or None."""
    for step in path.split("/"):
        if isinstance(tree, list):
            tree = tree[int(step)] if int(step) < len(tree) else None
        elif isinstance(tree, dict):
            tree = tree.get(step)
        else:
            return None
    return tree


def largest(a: Any, b: Any) -> float | None:
    """Largest absolute difference of two numbers or lists; None if they cannot be compared."""
    if a is None or b is None:
        return None
    try:
        left, right = np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)
    except (TypeError, ValueError):
        return None
    if left.shape != right.shape:
        return None
    if left.size == 0:
        return 0.0
    value = float(np.max(np.abs(left - right)))
    return value if math.isfinite(value) else None


class Comparison:
    """Collects the lines of one case."""

    def __init__(self, case: str, study: Any, reference: Any) -> None:
        self.case = case
        self.study = study
        self.reference = reference
        self.lines: list[Line] = []

    def add(
        self,
        name: str,
        value: float | None,
        limit: float | None,
        remark: str = "",
        note: bool = False,
    ) -> None:
        """Judge one difference; with `note` it is printed and decides nothing."""
        if note:
            status = "NOTE"
        else:
            status = (
                "PASS" if value is not None and limit is not None and value <= limit else "FAIL"
            )
        if value is None and not remark:
            remark = "missing, null or of another length"
        self.lines.append(Line(self.case, name, value, limit, status, remark))

    def both(self, path: str, limit: float | None, name: str = "", note: bool = False) -> None:
        """Compare the same path on both sides."""
        value = largest(dig(self.study, path), dig(self.reference, path))
        self.add(name or path, value, limit, note=note)

    def relative(self, path: str, limit: float) -> None:
        """Compare one number relative to the reference's."""
        mine = dig(self.reference, path)
        value = largest(dig(self.study, path), mine)
        self.add(f"{path} (relative)", None if value is None else value / abs(mine), limit)


def compare_observation(c: Comparison) -> None:
    """Flags and integers, event by event, and the counts."""
    for name in ("detected", "k", "kept"):
        differs = dig(c.reference, f"observation/differs/{name}")
        count = None if differs is None else float(len(differs))
        remark = f"first at {differs[:5]}" if differs else ""
        c.add(f"observation, events whose {name} differs", count, 0, remark)
    for path in ("observation/detected", "observation/kept", "n_kept", "n_train", "n_test"):
        c.both(path, 0)


def compare_occurrence(c: Comparison) -> None:
    """The log-likelihood at the stored constants, and whether a 1 % move raises it."""
    c.relative("occ_loglik", LOGLIK)
    base = dig(c.reference, "occ_loglik")
    moved = dig(c.reference, "occ_loglik_moved") or {}
    if base is None or len(moved) != 10:
        c.add("occ_loglik, rise at a 1 % move", None, RISE)
        return
    for inside in (True, False):
        some = {k: v["loglik"] - base for k, v in moved.items() if v["inside_box"] is inside}
        if not some:
            continue
        worst = max(some, key=lambda key: some[key])
        where = "inside the box" if inside else "to a point outside the box"
        name = f"occ_loglik, rise at a 1 % move {where}"
        c.add(name, max(some[worst], 0.0), RISE, f"worst {worst} {some[worst]:+.3g}", not inside)


def compare_training(c: Comparison, arm: str, cut: str) -> None:
    """Where the reference's fit lies above the study's, the study's search missed the maximum."""
    for law in ("2B", "SM", "SEP"):
        own = dig(c.reference, f"convergence/{arm}_{cut}/{law}/loglik")
        study = dig(c.reference, f"arms/{arm}/cuts/{cut}/at_study_fit/train_loglik/{law}")
        value = None if own is None or study is None else own - study
        name = f"arms/{arm}/cuts/{cut} {law} training log-likelihood, own less study"
        c.add(name, value, None, "" if value is None else "signed", note=True)


def compare_fit(c: Comparison, path: str) -> None:
    """Two programs' own fits of one variant."""
    c.both(f"{path}/2B/2", SHAPE, f"{path} delta")
    c.both(f"{path}/SM/2", SHAPE, f"{path} g")
    for gain in GAINS:
        c.both(f"{path}/{gain}", GAIN)
    for law in ("2B", "SM", "SEP"):
        pair = [dig(side, f"{path}/{law}") for side in (c.study, c.reference)]
        value = largest(*[None if p is None else p[:2] for p in pair])
        c.add(f"{path} {law} eta", value, None, "no tolerance printed", note=True)


def compare_scores(c: Comparison, path: str, extras: bool, classes: bool) -> None:
    """Scores at the study program's parameters."""
    here = f"{path}/at_study_fit"
    for name in ("d_sm", "d_sep"):
        c.both(f"{here}/{name}", SCORE)
    for name in (*GAINS, "SE_SM"):
        c.both(f"{here}/{name}", TOTAL)
    c.both(f"{here}/L", 0)
    c.both(f"{here}/shift_loss", TOTAL, note=not extras)
    if classes:
        for name in ("near", "hour", "later"):
            c.both(f"{here}/classes/{name}/0", TOTAL, f"{here} G_SM {name}", note=not extras)
            c.both(f"{here}/classes/{name}/1", 0, f"{here} targets {name}", note=not extras)
    for name in ("G_SM", "G_SEP"):
        for who, side in (("study", c.study), ("reference", c.reference)):
            value = largest(dig(side, f"{path}/pruned/{name}"), dig(side, f"{here}/{name}"))
            unasked = who == "reference" or not extras
            c.add(f"{path} {name}, pruned against not, {who}", value, PRUNING, note=unasked)


def compare_cut(c: Comparison, arm: str, cut: str) -> None:
    """One cut of arm F or O."""
    path = f"arms/{arm}/cuts/{cut}"
    c.both(f"{path}/n_train", 0, note=cut == "C2")
    for name in ("test", "C_k"):
        c.both(f"{path}/{name}", 0)
    if cut != "C2":
        compare_fit(c, f"{path}/fit/free")
        compare_training(c, arm, cut)
        if arm == "F":
            compare_fit(c, f"{path}/fit/pos")
    if arm == "F" and cut == "C0" and c.case in FINE_CASES:
        compare_fit(c, f"{path}/fit/fine")
    compare_scores(c, path, extras=arm == "F", classes=cut == "C0")


def compare_short(c: Comparison) -> None:
    """A shortened case."""
    compare_observation(c)
    c.both("beta_tilde", WEIGHT)
    compare_occurrence(c)
    for arm in ("F", "O") if c.case in ARM_O_CASES else ("F",):
        for name in ("w0", "wmax", "wsq"):
            c.both(f"arms/{arm}/{name}", WEIGHT)
        for cut in CUTS if arm == "F" else ("C0",):
            compare_cut(c, arm, cut)
    compare_fit(c, "arms/T/cuts/C0/fit/free")


def compare_case(npz: Any, folder: Path, case: str) -> list[Line]:
    """All lines of one case."""
    path = folder / f"{case}.json"
    if f"{case}/study" not in npz.files or not path.is_file():
        where = "check file" if path.is_file() else "answers folder"
        return [Line(case, "the case itself", None, None, "FAIL", f"not in the {where}")]
    study = json.loads(str(npz[f"{case}/study"]))
    c = Comparison(case, study, json.loads(path.read_text(encoding="utf-8")))
    if case == "A1full":
        c.relative("loglik", LOGLIK)
        for name in ("G_SM", "G_SEP"):
            c.both(name, TOTAL)
    else:
        compare_short(c)
    return c.lines


def show(line: Line) -> str:
    """One printed line."""
    value = "-" if line.difference is None else f"{line.difference:.3g}"
    limit = "-" if line.tolerance is None else f"{line.tolerance:g}"
    tail = f"  ({line.remark})" if line.remark else ""
    return f"{line.status:4}  {line.case:7} {line.quantity:62} {value:>10} {limit:>7}{tail}"


def main() -> int:
    """Command line."""
    parser = argparse.ArgumentParser(description="Mark K1, SYNTHETIC check cases only.")
    parser.add_argument("check", type=Path)
    parser.add_argument("answers", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--cases", nargs="+", default=list(CASES))
    args = parser.parse_args()
    lines: list[Line] = []
    with np.load(args.check, allow_pickle=False) as npz:
        for case in args.cases:
            lines += compare_case(npz, args.answers, case)
    failed = [line for line in lines if line.status == "FAIL"]
    passed = bool(lines) and not failed
    count = {s: sum(line.status == s for line in lines) for s in ("PASS", "FAIL", "NOTE")}
    missing = [case for case in CASES if case not in args.cases]
    sys.stdout.write("\n".join(show(line) for line in lines) + "\n")
    sys.stdout.write(f"{'PASS' if passed else 'FAIL'}: {count}; cases not asked for: {missing}\n")
    if args.out is not None:
        result = {
            "synthetic": True,
            "passed": passed,
            "counts": count,
            "cases_not_asked_for": missing,
            "lines": [asdict(line) for line in lines],
        }
        args.out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
