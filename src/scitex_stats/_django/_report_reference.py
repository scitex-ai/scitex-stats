"""Validate links from calculator analyses to generated project PDFs."""

from hashlib import sha256

try:
    from django.core import signing
except ImportError as exc:
    raise ImportError(
        "Project report references require scitex-stats[server]."
    ) from exc

from ..reporting._pdf._identity import primary_digest
from ._projects import saved_report_bytes

_SALT = "scitex-stats.project-report.v1"


def issue(project, path, data, summary):
    return signing.dumps(
        {
            "project": project,
            "path": path,
            "pdf_sha256": sha256(data).hexdigest(),
            "test": summary["primary_test"],
            "fingerprints": summary["primary_provenance"],
            "primary_digest": summary["primary_digest"],
        },
        salt=_SALT,
    )


def verified_report(project, result, request):
    proof = result.get("report_ref")
    if not isinstance(proof, str) or len(proof) > 2048:
        return None
    try:
        reference = signing.loads(proof, salt=_SALT)
    except signing.BadSignature:
        return None
    receipt = result.get("provenance")
    test = receipt.get("test") if isinstance(receipt, dict) else None
    if not isinstance(test, dict):
        return None
    fingerprints = {key: receipt.get(key) for key in reference["fingerprints"]}
    if (
        reference["project"] != project
        or reference["test"] != test.get("name")
        or reference["fingerprints"] != fingerprints
        or reference["primary_digest"] != primary_digest(result)
    ):
        return None
    path = reference["path"]
    data = saved_report_bytes(project, path, request)
    if data is not None and sha256(data).hexdigest() == reference["pdf_sha256"]:
        return {"report_path": path, "report_sha256": reference["pdf_sha256"]}
    return None
