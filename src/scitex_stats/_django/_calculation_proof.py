"""Bind a calculator result to a project and attest the saved primary row."""

from urllib.parse import unquote

try:
    from django.core import signing
except ImportError as exc:
    raise ImportError("Calculator proofs require scitex-stats[server].") from exc

from .._bundle_io import _result_to_stats
from ..reporting._pdf._identity import primary_digest
from . import _project_access

_RUN_SALT = "scitex-stats.primary-calculation.v1"
_SAVE_SALT = "scitex-stats.saved-primary.v1"
_ATTESTATION = "calculation_attestation"


def _primary_fields(primary):
    row = primary.to_dict()
    row.pop("result_id")
    return row


def _matches(proof, project, digest, *, salt):
    if not isinstance(proof, str) or len(proof) > 2048:
        return False
    try:
        payload = signing.loads(proof, salt=salt)
    except signing.BadSignature:
        return False
    return payload == [project, digest]


def issue_for_request(request, project, result):
    project = unquote(project).strip()
    if not _project_access.can_write(project, request):
        return None
    try:
        primary = _result_to_stats(result).analyses[0]
    except (TypeError, ValueError, OverflowError):
        return None
    return signing.dumps(
        [project, primary_digest(_primary_fields(primary))], salt=_RUN_SALT
    )


def matches_calculation(project, primary, proof):
    return _matches(
        proof, project, primary_digest(_primary_fields(primary)), salt=_RUN_SALT
    )


def attest_saved_primary(project, primary):
    digest = primary_digest(primary.to_dict())
    primary.inputs[_ATTESTATION] = signing.dumps([project, digest], salt=_SAVE_SALT)


def verify_saved_primary(project, row):
    """Verify a saved primary from a project the host has already authorized.

    The host must load the exact versioned snapshot. A stable Django signing
    key is required to verify across processes and restarts.
    """
    inputs = row.get("inputs") if isinstance(row, dict) else None
    if not isinstance(inputs, dict) or inputs.get("role") != "primary":
        return False
    unsigned = {
        **row,
        "inputs": {key: value for key, value in inputs.items() if key != _ATTESTATION},
    }
    return _matches(
        inputs.get(_ATTESTATION), project, primary_digest(unsigned), salt=_SAVE_SALT
    )
