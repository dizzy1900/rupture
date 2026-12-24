"""Git-ancestry machinery for mechanical pre-registration (ADR-0056).

This package is deliberately *not* :mod:`rupture.scoring`. Scoring import-linter-imports only
domain, so that the alarm scorer can be offered upstream; git subprocesses would pin it to
this repository. Validation calls here; scoring never should. The refusal to score without a
passing registration is therefore one layer out, in :mod:`rupture.pipelines.experiment`.
"""

from rupture.preregistration.ancestry import (
    SHALLOW_REMEDY,
    AncestryClass,
    AncestryVerdict,
    GitError,
    add_commits,
    blob_at,
    classify,
    commits_after,
    earliest_add_commit,
    is_ancestor,
    is_shallow_repository,
    parse_is_shallow_output,
)
from rupture.preregistration.check import (
    PassedRegistration,
    RegistrationCheck,
    RegistrationRefusedError,
    check_registration,
    require_passing,
)
from rupture.preregistration.load import (
    discover,
    file_sha256,
    parse_preregistration_yaml,
)

__all__ = [
    "SHALLOW_REMEDY",
    "AncestryClass",
    "AncestryVerdict",
    "GitError",
    "PassedRegistration",
    "RegistrationCheck",
    "RegistrationRefusedError",
    "add_commits",
    "blob_at",
    "check_registration",
    "classify",
    "commits_after",
    "discover",
    "earliest_add_commit",
    "file_sha256",
    "is_ancestor",
    "is_shallow_repository",
    "parse_is_shallow_output",
    "parse_preregistration_yaml",
    "require_passing",
]
