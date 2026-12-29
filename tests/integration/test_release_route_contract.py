"""The leaf keeps approvals and publication outside shared qualification."""

from pathlib import Path

import yaml

WORKFLOW = (
    Path(__file__).resolve().parents[2]
    / ".github/workflows/pypi-publish-and-github-release-on-tag.yml"
)


def workflow():
    return yaml.safe_load(WORKFLOW.read_text())


def test_the_existing_release_triggers_and_dry_run_default_are_kept():
    data = workflow()
    triggers = data.get("on", data.get(True))
    assert triggers["push"]["tags"] == ["v*"]
    assert triggers["workflow_dispatch"]["inputs"]["publish"]["default"] is False


def test_qualified_hosted_source_and_admitted_native_fallback_are_distinct():
    jobs = workflow()["jobs"]
    hosted = jobs["hosted-qualify"]
    assert "scitex-ai/.github/.github/workflows/release-qualify.yml@" in hosted["uses"]
    assert hosted["with"]["source_commit"] == "${{ needs.preflight.outputs.commit }}"
    assert hosted["with"]["tag"] == "${{ needs.preflight.outputs.tag }}"
    assert hosted["if"] == "needs.preflight.outputs.runner == 'github'"
    assert jobs["admission"]["with"]["runs_on"] == "${{ vars.CI_RUNS_ON }}"
    assert jobs["admission"]["permissions"] == {}
    assert jobs["build-native"]["if"] == "needs.preflight.outputs.runner == 'organization'"
    assert "test-native" in jobs["build-native"]["needs"]


def test_failed_or_skipped_selected_build_cannot_feed_publication():
    jobs = workflow()["jobs"]
    verify = jobs["verify"]
    assert set(verify["needs"]) == {"preflight", "route", "hosted-qualify", "build-native"}
    assert "!cancelled()" in verify["if"]
    for name in ("hosted-qualify", "build-native"):
        assert f"needs.{name}.result == 'success'" in verify["if"]
        assert f"needs.{name}.result == 'skipped'" in verify["if"]
    assert set(jobs["publish"]["needs"]) == {"preflight", "verify"}
    assert jobs["publish"]["if"] == "needs.preflight.outputs.publish == 'true'"
    assert "publish" in jobs["release"]["needs"]


def test_only_approved_leaf_receives_oidc_and_its_input_is_the_verified_artifact():
    data = workflow()
    jobs = data["jobs"]
    publish = jobs["publish"]
    assert data["permissions"] == {"contents": "read"}
    assert [name for name, job in jobs.items()
            if job.get("permissions", {}).get("id-token") == "write"] == ["publish"]
    assert publish["environment"]["name"] == "pypi"
    assert publish["runs-on"] == "ubuntu-24.04"
    approved, download, identity, upload = publish["steps"]
    assert approved["with"]["operation"] == "approved"
    assert download["with"]["artifact-ids"] == "${{ needs.verify.outputs.artifact_id }}"
    assert identity["with"]["operation"] == "verify"
    assert upload["uses"].startswith("pypa/gh-action-pypi-publish@")
    assert upload["with"] == {"packages-dir": "release-bundle/dist/", "skip-existing": False}


def test_fallback_keeps_both_operations_on_the_pinned_native_executor():
    jobs = workflow()["jobs"]
    for name, mode in (("test-native", "test"), ("build-native", "build")):
        job = jobs[name]
        assert job["uses"] == "scitex-ai/.github/.github/workflows/leaf-release-sif.yml@49c5ad4d8905e8cbd0fabfbb6219ec810616c95b"
        assert job["with"]["operation"] == mode
        assert job["with"]["source_commit"] == "${{ needs.preflight.outputs.commit }}"
        assert job["with"]["release_tag"] == "${{ needs.preflight.outputs.tag }}"


def test_artifact_proof_is_verified_without_publishing_credentials():
    job = workflow()["jobs"]["verify"]
    verify = next(s for s in job["steps"] if s.get("name") == "Verify the existing archive identity proof")
    assert ".github/ci/release-identity.py verify-proof" in verify["run"]
    assert "--dist incoming" in verify["run"]
    assert "permissions" not in job
