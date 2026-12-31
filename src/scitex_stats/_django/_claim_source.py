"""Read a verified primary p-value for a project-aware host."""

import hashlib
import json
import re

from . import _projects
from ._calculation_proof import verify_saved_primary

_ANALYSIS_PATH = re.compile(
    rf"{_projects.ARTIFACT_DIR}/results/"
    r"(analysis(?:\.v(?:[2-9]|[1-9][0-9]{1,2}))?\.json)"
)


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def saved_primary_p_value(*, request, project: str, path: str, analysis_id: str):
    """Return the signed primary p-value and its source bytes, or None on refusal.

    Resolve the host's explicit project through the caller's storage access.
    Use the path and analysis ID from the project's save response and a stable
    Django signing key. The host can stage `snapshot_bytes` in its protected
    project storage and use the returned locator and SHA-256 for the claim.
    Only the primary row is attested. Keep the snapshot bytes server-side.
    """
    match = _ANALYSIS_PATH.fullmatch(path) if isinstance(path, str) else None
    if request is None or not match or not analysis_id:
        return None

    cap = _projects.KIND_POLICY["results"][".json"]
    files = _projects._saved(
        project, request, "results", ".json", cap + 1, filename=match[1]
    )
    if not files or len(files[0][1]) > cap:
        return None
    _, body = files[0]
    try:
        snapshot = json.loads(body.decode("utf-8"), object_pairs_hook=_unique_object)
        primary = snapshot["analyses"][0]
        value = primary["results"]["p_value"]
        if (
            primary["result_id"] != analysis_id
            or type(value) not in (int, float)
            or not 0 <= value <= 1
            or not verify_saved_primary(project, primary)
        ):
            return None
    except (IndexError, KeyError, TypeError, ValueError, RecursionError):
        return None

    return {
        "path": path,
        "sha256": hashlib.sha256(body).hexdigest(),
        "locator": {"pointer": "/analyses/0/results/p_value"},
        "value": value,
        "snapshot_bytes": body,
    }
