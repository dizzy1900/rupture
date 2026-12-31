"""``validate-prereg``: pre-registration is a check that runs, not a promise.

ADR-0056. For each ``experiments/<id>/preregistration.yaml`` the gate validates the schema,
records the file's sha256, requires a unique add-commit C_P, refuses in-place amendments
(decision 4: amendments are new files), and classifies git ancestry of each declared
``test_data_paths`` entry, and of the ``alarm_run`` catalogue, against C_P. The check itself is
:func:`rupture.preregistration.check.check_registration`, which the scoring path also calls.

A committed ``experiments/<id>/result.json`` must name the registration it was scored under, by
commit and by sha256. A result with no registration beside it, or with another file's, fails, and
so does one whose run differs from the ``alarm_run``, ``rate_run`` or ``recipe_run`` its
registration declares. The
vintage replays write to ``reports/replay/<id>.json`` instead, and those are held to the same rule.

A shallow clone **errors**, it does not skip. CI checks out with ``fetch-depth: 0`` (a
blobless filter clone is fine; depth 1 is not); reverting that makes the gate fail, which is
the intended failure rather than a silent skip.

This module is the gate. Git subprocesses live in :mod:`rupture.preregistration`, not in
:mod:`rupture.scoring` (import-linter: scoring imports only domain). It is registered in
``registry.GATES`` as ``prereg``, wired by ``mk/prereg.mk``, and has its own CI step.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from rupture.preregistration.ancestry import SHALLOW_REMEDY, GitError, is_shallow_repository
from rupture.preregistration.check import RegistrationCheck, check_registration
from rupture.preregistration.load import (
    EXPERIMENTS_DIRNAME,
    REPLAY_NOT_RESULTS,
    REPLAY_REPORTS,
    RESULT_FILENAME,
    discover,
)
from rupture.validation.result import GateResult, GateStatus


def run(repo_root: Path) -> GateResult:
    findings: list[str] = []
    failures: list[str] = []

    try:
        shallow = is_shallow_repository(repo_root)
    except GitError as exc:
        return GateResult(
            name="validate-prereg",
            status=GateStatus.FAILED,
            findings=[f"git failed before ancestry could run: {exc}"],
        )
    if shallow:
        return GateResult(
            name="validate-prereg",
            status=GateStatus.FAILED,
            findings=[SHALLOW_REMEDY],
        )

    checks: dict[str, RegistrationCheck] = {}
    for path in discover(repo_root):
        check = check_registration(repo_root, path)
        checks[path.parent.name] = check
        findings.extend(check.findings)
        failures.extend(check.failures)
    if not checks:
        findings.append("no experiments registered")

    for path in sorted((repo_root / EXPERIMENTS_DIRNAME).glob(f"*/{RESULT_FILENAME}")):
        problem = _result_problem(path, checks.get(path.parent.name))
        if problem is None:
            findings.append(f"{path.parent.name}: result.json was scored under this registration")
        else:
            failures.append(f"{path.relative_to(repo_root).as_posix()}: {problem}")

    for path in sorted((repo_root / REPLAY_REPORTS).glob("*.json")):
        if path.name in REPLAY_NOT_RESULTS:
            continue
        problem = _replay_problem(path, checks.get(path.stem))
        if problem is None:
            findings.append(f"{path.stem}: the replay report names this registration")
        else:
            failures.append(f"{path.relative_to(repo_root).as_posix()}: {problem}")

    return GateResult(
        name="validate-prereg",
        status=GateStatus.FAILED if failures else GateStatus.PASSED,
        findings=[*findings, *failures],
    )


def _replay_problem(path: Path, check: RegistrationCheck | None) -> str | None:
    if check is None:
        return "a replay report with no pre-registration of that name"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        named = (payload["experiment_id"], payload["preregistration_commit"])
        sha256 = payload.get("preregistration_sha256", check.sha256)  # 1.0.0 did not record it
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        return f"does not name the registration it was scored under ({exc!r})"
    if named != (path.stem, check.registration_commit) or sha256 != check.sha256:
        return "was scored under a different registration from the one of its name"
    return _rate_run_problem(payload, check)


def _rate_run_problem(payload: dict[str, Any], check: RegistrationCheck) -> str | None:
    """A result scored under a registered ``rate_run`` must carry that very block."""
    declared = None if check.record is None else check.record.rate_run
    if declared is not None and payload.get("rate_run") != declared.model_dump(mode="json"):
        return "was not scored with the registered rate_run"
    if declared is None:
        return None
    parts = list(payload["clocks"].values()) if "clocks" in payload else [payload]
    if not parts:
        return "holds no scored clock"
    for part in parts:
        counts = part.get("counts", {})
        for name, value in (
            ("method", declared.count_method),
            ("background_parents", declared.background_parents),
            ("maximum_magnitude", declared.maximum_magnitude),
        ):
            if counts.get(name) != value:
                return f"made its counts with {name} {counts.get(name)!r}, registered {value!r}"
    return None


def _result_problem(path: Path, check: RegistrationCheck | None) -> str | None:
    if check is None:
        return "a result with no pre-registration beside it"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        recorded = payload["registration"]
        named = (recorded["registration_commit"], recorded["sha256"])
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return f"does not name the registration it was scored under ({exc!r})"
    if named != (check.registration_commit, check.sha256):
        return "was scored under a different registration from the one beside it"
    declared = None if check.record is None else check.record.alarm_run
    if declared is not None and payload.get("alarm_run") != json.loads(declared.model_dump_json()):
        return "was not scored with the registered alarm_run"
    return _recipe_run_problem(payload, check) or _rate_run_problem(payload, check)


def _recipe_run_problem(payload: dict[str, Any], check: RegistrationCheck) -> str | None:
    """A result scored under a registered ``recipe_run`` must carry that very block (ADR-0094)."""
    declared = None if check.record is None else check.record.recipe_run
    if declared is None:
        return None
    if payload.get("recipe_run") != declared.model_dump(mode="json"):
        return "was not scored with the registered recipe_run"
    counts = payload.get("counts", {})
    for name, value in (
        ("method", declared.count_method),
        ("background_parents", declared.background_parents),
    ):
        if counts.get(name) != value:
            return f"made its counts with {name} {counts.get(name)!r}, registered {value!r}"
    return None
