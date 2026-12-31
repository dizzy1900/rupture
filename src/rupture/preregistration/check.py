"""One decision about one registration, shared by the gate and the scoring path (ADR-0056).

``validate-prereg`` reports on every registration in the tree; an experiment's scoring run needs
the same verdict on one of them before it computes anything. Both call :func:`check_registration`,
so the gate cannot pass a file that the runner would refuse, or the reverse.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from rupture.domain.hypothesis import HypothesisArm
from rupture.domain.preregistration import Preregistration, PrimaryMetric
from rupture.preregistration.ancestry import (
    SHALLOW_REMEDY,
    AncestryClass,
    GitError,
    add_commits,
    blob_at,
    classify,
    commits_after,
    is_shallow_repository,
)
from rupture.preregistration.load import (
    EXPERIMENTS_DIRNAME,
    REGISTRATION_FILENAME,
    file_sha256,
    parse_preregistration_yaml,
)
from rupture.scoring.refusals import (
    USE_INSTEAD,
    metrics_named_in_registration,
    names_no_baseline,
    reason_for,
)

FROZEN_WITHOUT_A_METRIC = frozenset(
    {
        "one-neuron-gorkha-2015",
        "one-neuron-kahramanmaras-2023",
        "simulation-noise-nepal-himalaya",
        "simulation-noise-turkiye-eaf",
        "vintage-replay-etas-california-1d",
        "vintage-replay-etas-california-30d",
        "vintage-replay-etas-nepal-1d",
        "vintage-replay-etas-nepal-30d",
        "vintage-replay-etas-turkiye-1d",
        "vintage-replay-etas-turkiye-30d",
    }
)
"""Registered before ``primary_metric`` existed. A registration is never edited, so this list is how
they stay valid. It is closed: a new registration names its metric (ADR-0095)."""

VACUOUS = "vacuous (no test data in git at registration)"
STRONG = "strong"
WEAK = "weak (data predates registration)"
UNVERIFIED = "unverified (the scored catalogue is not in git)"


class RegistrationRefusedError(RuntimeError):
    """An experiment cannot be scored: its registration is missing, fails, or does not match."""


@dataclass(frozen=True, slots=True)
class RegistrationCheck:
    """Everything the check found. ``failures`` empty is the only pass."""

    path: str
    record: Preregistration | None
    sha256: str | None
    registration_commit: str | None
    ancestry: str | None
    findings: tuple[str, ...]
    failures: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class PassedRegistration:
    """A registration that passed, and what a score must carry to be traced back to it."""

    record: Preregistration
    path: str
    sha256: str
    registration_commit: str
    ancestry: str


def unique_add_commit(repo_root: Path, git_path: str) -> str:
    """The one commit that added ``git_path``; more than one is refused, not resolved."""
    added = add_commits(repo_root, git_path)
    if len(added) != 1:
        listed = ", ".join(added) or "(none)"
        raise GitError(
            f"expected exactly one add-commit for {git_path}, got {len(added)}: {listed}"
        )
    return added[0]


def check_registration(repo_root: Path, path: Path) -> RegistrationCheck:
    """Check one ``preregistration.yaml``. The caller has already refused a shallow clone."""
    rel = path.relative_to(repo_root).as_posix()
    findings: list[str] = []
    failures: list[str] = []
    try:
        record = parse_preregistration_yaml(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        failure = f"{rel}: invalid preregistration: {exc}"
        return RegistrationCheck(rel, None, None, None, None, (), (failure,))

    sha256 = file_sha256(path)
    commit: str | None = None
    ancestry: str | None = None
    if record.experiment_id != path.parent.name:
        failures.append(
            f"{rel}: experiment_id {record.experiment_id!r} does not match directory "
            f"{path.parent.name!r}"
        )
    else:
        findings.append(f"{record.experiment_id}: sha256={sha256}")
        if record.arm is HypothesisArm.ALARM_SET and record.alarm_run is None:
            findings.append(
                f"{record.experiment_id}: no alarm_run block, so `rupture alarm score` refuses it"
            )
        failures.extend(f"{rel}: {problem}" for problem in metric_problems(record))
        try:
            commit = unique_add_commit(repo_root, rel)
            findings.append(f"{record.experiment_id}: C_P={commit}")
            problem = _not_frozen(repo_root, rel, path, record, commit)
        except GitError as exc:
            problem = f"{rel}: {exc}"
        if problem is not None:
            failures.append(problem)
        elif commit is not None:
            ancestry = _check_data(repo_root, record, commit, findings, failures)
    return RegistrationCheck(
        rel, record, sha256, commit, ancestry, tuple(findings), tuple(failures)
    )


def metric_problems(record: Preregistration) -> list[str]:
    """Why the registration's metric or baseline could not support a claim (ADR-0095)."""
    problems: list[str] = []
    judged_by = {
        "hypothesis": record.hypothesis,
        "scoring_rule": record.scoring_rule,
        "failure_criterion": record.failure_criterion,
        "statistical_power.effect": record.statistical_power.effect,
        "data_vintage": record.data_vintage,
        "rate_run.judging_rule": record.rate_run.judging_rule if record.rate_run else "",
        "recipe_run.judging_rule": record.recipe_run.judging_rule if record.recipe_run else "",
    }
    for field, text in judged_by.items():
        problems.extend(
            f"{field} names the refused metric {name!r}: {reason_for(name)} {USE_INSTEAD} "
            "(To say that it is not used, write a YAML comment.)"
            for name in metrics_named_in_registration(text)
        )
    claims_skill = record.primary_metric is not PrimaryMetric.NO_SKILL_CLAIM
    if claims_skill and names_no_baseline(record.reference_baseline):
        problems.append(
            f"reference_baseline {record.reference_baseline!r} is no baseline: any map of where "
            "earthquakes usually happen beats chance or a uniform rate. Name the fitted reference "
            "(ADR-0059: ETAS, or a clustering-aware one for an alarm)"
        )
    if (
        record.alarm_run is None
        and record.rate_run is None
        and record.recipe_run is None
        and record.primary_metric is None
        and record.experiment_id not in FROZEN_WITHOUT_A_METRIC
    ):
        problems.append(
            "no alarm_run, rate_run or recipe_run block, so no scorer is fixed, and no "
            f"primary_metric. Declare one of {', '.join(PrimaryMetric)}. Another metric joins that "
            "list by passing rupture.scoring.metric_probe, which refuses one that a forecast "
            f"without skill can score well on. {USE_INSTEAD}"
        )
    return problems


def _not_frozen(
    repo_root: Path, rel: str, path: Path, record: Preregistration, commit: str
) -> str | None:
    """Why the file is not the one that was registered, or ``None`` when it is."""
    if record.preregistration_commit is not None and record.preregistration_commit != commit:
        return (
            f"{rel}: preregistration_commit {record.preregistration_commit!r} does not "
            f"match add-commit {commit}"
        )
    later = commits_after(repo_root, commit, rel)
    if later:
        return (
            f"{rel}: amended after C_P={commit} by {', '.join(later)}; amendments are new "
            "files (ADR-0056 decision 4)"
        )
    if path.read_bytes() != blob_at(repo_root, commit, rel):
        return (
            f"{rel}: the working copy differs from the file registered at C_P={commit}; an "
            "uncommitted edit is an amendment too (ADR-0056 decision 4)"
        )
    return None


def _check_data(
    repo_root: Path,
    record: Preregistration,
    commit: str,
    findings: list[str],
    failures: list[str],
) -> str:
    """Classify every data path, the scored catalogue included; the label is the weakest one's.

    The catalogue counts even when ``test_data_paths`` leaves it out. Otherwise it could predate
    the registration under a label that says the opposite.
    """
    run = record.alarm_run
    undeclared = run.catalog if run and run.catalog not in record.test_data_paths else None
    paths = (*record.test_data_paths, undeclared) if undeclared else record.test_data_paths
    if not paths:
        findings.append(
            f"{record.experiment_id}: no test_data_paths; ancestry is vacuous "
            "(prospective, or the data is not in git yet)"
        )
        return VACUOUS
    labels = {STRONG}
    for data_path in paths:
        try:
            if data_path == undeclared and not add_commits(repo_root, data_path):
                findings.append(
                    f"{record.experiment_id}: the scored catalogue {data_path} is not in git, so "
                    "nothing shows whether it predates the registration"
                )
                labels.add(UNVERIFIED)
                continue
            data_commit = unique_add_commit(repo_root, data_path)
        except GitError as exc:
            failures.append(f"{record.experiment_id}: {data_path}: {exc}")
            continue
        verdict = classify(repo_root, commit, data_commit)
        line = (
            f"{record.experiment_id}: {data_path} C_D={data_commit} "
            f"{verdict.classification.value}: {verdict.detail}"
        )
        (failures if verdict.blocks else findings).append(line)
        if verdict.classification is AncestryClass.WEAK_DATA_PREDATES:
            labels.add(WEAK)
    return next(label for label in (WEAK, UNVERIFIED, STRONG) if label in labels)


def require_passing(repo_root: Path, experiment_id: str) -> PassedRegistration:
    """The registration of ``experiment_id``, or a refusal saying what is wrong with it."""
    root = Path(repo_root)
    path = root / EXPERIMENTS_DIRNAME / experiment_id / REGISTRATION_FILENAME
    if Path(experiment_id).name != experiment_id or not path.is_file():
        msg = (
            f"no pre-registration at {EXPERIMENTS_DIRNAME}/{experiment_id}/"
            f"{REGISTRATION_FILENAME}. Register and commit the experiment before scoring it "
            "(ADR-0056; format in experiments/README.md)"
        )
        raise RegistrationRefusedError(msg)
    try:
        shallow = is_shallow_repository(root)
    except GitError as exc:
        msg = f"{experiment_id}: git could not verify the registration: {exc}"
        raise RegistrationRefusedError(msg) from exc
    if shallow:
        raise RegistrationRefusedError(f"{experiment_id}: {SHALLOW_REMEDY}")
    check = check_registration(root, path)
    if (
        check.failures
        or check.record is None
        or check.sha256 is None
        or check.registration_commit is None
        or check.ancestry is None
    ):
        msg = f"{experiment_id}: the pre-registration does not pass: " + "; ".join(check.failures)
        raise RegistrationRefusedError(msg)
    return PassedRegistration(
        record=check.record,
        path=check.path,
        sha256=check.sha256,
        registration_commit=check.registration_commit,
        ancestry=check.ancestry,
    )
