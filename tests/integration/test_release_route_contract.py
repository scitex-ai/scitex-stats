"""Check the hosted release workflow's identity and publication gates."""

import os
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/pypi-publish-and-github-release-on-tag.yml"
GIT_ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


@pytest.fixture(scope="module")
def jobs():
    return yaml.load(WORKFLOW.read_text(), Loader=yaml.BaseLoader)["jobs"]


def _git(repo, *args):
    return subprocess.check_output(
        ["git", "-C", str(repo), *args], text=True, env=GIT_ENV
    ).strip()


@pytest.fixture
def candidate(tmp_path):
    repo = tmp_path / "candidate"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "release@example.invalid")
    _git(repo, "config", "user.name", "Release Fixture")
    (repo / "pyproject.toml").write_text('[project]\nversion = "1.10.0"\n')
    return repo


@pytest.mark.parametrize(
    "tag,notes,promoted,status,diagnostic",
    [
        ("v1.10.0", "Candidate notes.", True, 0, ""),
        ("v1.10.0", "Candidate notes.", False, 1, "is not a step of main"),
        ("v1.10.1", "Candidate notes.", True, 1, "pyproject.toml says 1.10.0"),
        ("v1.10.0", "", True, 1, "says nothing about 1.10.0"),
    ],
)
def test_prove_checks_main_version_and_notes(
    jobs, candidate, tmp_path, tag, notes, promoted, status, diagnostic
):
    # Arrange
    changelog = candidate / "CHANGELOG.md"
    changelog.write_text(f"## [1.10.0]\n\n{notes}\n\n## [1.9.0]\n\nOlder notes.\n")
    _git(candidate, "add", "pyproject.toml", "CHANGELOG.md")
    _git(candidate, "commit", "-qm", "candidate")
    _git(
        candidate,
        "update-ref",
        "refs/remotes/origin/main",
        _git(candidate, "rev-parse", "HEAD"),
    )
    _git(candidate, "commit", "--allow-empty", "-qm", "side commit")
    _git(candidate, "checkout", "-q", "origin/main" if promoted else "HEAD")
    step = next(s for s in jobs["prove"]["steps"] if s.get("id") == "commit")
    output = tmp_path / "github-output"
    output.touch()
    expected_identity = (
        f"commit={_git(candidate, 'rev-parse', 'HEAD')}\n" if status == 0 else ""
    )
    # Act
    result = subprocess.run(
        ["bash", "-c", step["run"]],
        cwd=candidate,
        capture_output=True,
        text=True,
        check=False,
        env={
            **{k: v for k, v in GIT_ENV.items() if k != "BASH_ENV"},
            "TAG": tag,
            "RUNNER_TEMP": str(tmp_path),
            "GITHUB_OUTPUT": str(output),
        },
    )
    # Assert
    assert (
        result.returncode,
        output.read_text(),
        diagnostic in result.stdout + result.stderr,
    ) == (
        status,
        expected_identity,
        True,
    )


def test_build_checks_out_the_proved_commit(jobs):
    # Arrange
    steps = jobs["build"]["steps"]
    # Act
    checkout = next(
        s for s in steps if s.get("uses", "").startswith("actions/checkout@")
    )
    # Assert
    assert checkout["with"]["ref"] == "${{ needs.prove.outputs.commit }}"


def test_publish_requires_inspection_and_install_with_scoped_oidc(jobs):
    # Arrange
    publish = jobs["publish"]
    # Act
    scope = (publish["needs"], publish["environment"]["name"], publish["permissions"])
    # Assert
    assert scope == (
        ["prove", "build", "inspect", "install"],
        "pypi",
        {"contents": "read", "id-token": "write"},
    )


def test_publish_rechecks_artifact_sums_and_tag_before_trusted_upload(jobs):
    # Arrange
    *_, verify, upload = jobs["publish"]["steps"]
    # Act
    checks = (
        'test "$(cd dist && sha256sum -- *)" = "$SUMS"' in verify["run"],
        "commits/refs/tags/$TAG" in verify["run"] and '= "$COMMIT"' in verify["run"],
        upload["uses"].startswith("pypa/gh-action-pypi-publish@"),
    )
    # Assert
    assert checks == (True, True, True)


def test_github_release_requires_successful_publication(jobs):
    # Arrange
    release = jobs["github-release"]
    # Act
    prerequisites = set(release["needs"])
    # Assert
    assert "publish" in prerequisites
