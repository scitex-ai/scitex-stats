"""Check the hosted release workflow's identity and publication gates."""

import os
import re
import subprocess
from html import unescape
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/pypi-publish-and-github-release-on-tag.yml"
GUIDE = ROOT / "src/scitex_stats/_sphinx_html"
GUIDE_STATIC_SOURCE = ROOT / "docs/sphinx/_static"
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
    "tag,promoted,status,diagnostic",
    [
        ("v1.10.0", True, 0, ""),
        ("v1.10.0", False, 1, "is not a step of main"),
        ("v1.10.1", True, 1, "pyproject.toml has another version than the tag"),
    ],
)
def test_prove_checks_main_and_version(
    jobs, candidate, tmp_path, tag, promoted, status, diagnostic
):
    # Arrange
    _git(candidate, "add", "pyproject.toml")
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


@pytest.mark.parametrize(
    "notes,status,diagnostic",
    [("Candidate notes.", 0, ""), ("", 1, "says nothing about 1.10.0")],
)
def test_release_notes_only_include_the_tagged_version(
    jobs, tmp_path, notes, status, diagnostic
):
    # Arrange
    source = tmp_path / "source"
    source.mkdir()
    (source / "CHANGELOG.md").write_text(
        f"## [1.10.0]\n\n{notes}\n\n## [1.9.0]\n\nOlder notes.\n"
    )
    step = next(
        s
        for s in jobs["build"]["steps"]
        if s.get("name") == "The notes of this version"
    )
    # Act
    result = subprocess.run(
        ["bash", "-c", step["run"]],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
        env={**GIT_ENV, "TAG": "v1.10.0"},
    )
    # Assert
    extracted = (tmp_path / "notes" / "notes.md").read_text().strip()
    assert (result.returncode, extracted, diagnostic in result.stdout) == (
        status,
        notes,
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
        'test "$(for f in dist/*.whl dist/*.tar.gz notes/notes.md; '
        'do sha256sum < "$f"; done)" = "$SUMS"' in verify["run"],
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


def test_bundled_guide_has_the_project_version_in_its_title():
    # Arrange
    project = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    project_table = project.split("[project]\n", 1)[1].split("\n[", 1)[0]
    version = re.search(r'^version\s*=\s*"([^"]+)"', project_table, re.MULTILINE)[1]
    # Act
    html = (GUIDE / "index.html").read_text(encoding="utf-8")
    title = unescape(re.search(r"<title>([^<]+)</title>", html)[1])
    # Assert
    assert title.endswith(f"SciTeX Stats v{version}")


def test_bundled_guide_has_no_sphinx_cache():
    # Arrange
    bundled_guide = GUIDE
    # Act
    caches = list(bundled_guide.rglob(".doctrees"))
    # Assert
    assert caches == []


@pytest.mark.parametrize(
    "relative_path,license_marker",
    [
        ("css/fonts/NOTICE.txt", "Font data copyright Google 2013"),
        ("css/fonts/Roboto-Slab-Apache-2.0.txt", "END OF TERMS AND CONDITIONS"),
        ("css/fonts/Lato-OFL.txt", "SIL OPEN FONT LICENSE"),
        ("css/fonts/Font-Awesome-OFL.txt", "SIL OPEN FONT LICENSE"),
        ("licenses/NOTICE.txt", "Third-party assets"),
        ("licenses/sphinx.txt", "Redistribution and use"),
        ("licenses/snowball.txt", "Redistribution and use"),
        ("licenses/sphinx-rtd-theme.txt", "Permission is hereby granted"),
        ("licenses/font-awesome-css.txt", "Permission is hereby granted"),
        ("licenses/jquery.txt", "Permission is hereby granted"),
        ("licenses/sphinx-copybutton.txt", "Permission is hereby granted"),
        ("licenses/tabler-icons.txt", "Permission is hereby granted"),
        ("licenses/clipboard.txt", "Permission is hereby granted"),
        ("licenses/tiny-emitter.txt", "Permission is hereby granted"),
        ("licenses/sphinx-autodoc-typehints.txt", "Permission is hereby granted"),
        ("licenses/pygments.txt", "Redistribution and use"),
    ],
)
def test_bundled_guide_keeps_asset_licenses(relative_path, license_marker):
    # Arrange
    original = GUIDE_STATIC_SOURCE / relative_path
    bundled = GUIDE / "_static" / relative_path
    # Act
    original_text = original.read_bytes()
    bundled_text = bundled.read_bytes()
    # Assert
    assert (bundled_text == original_text, license_marker.encode() in bundled_text) == (
        True,
        True,
    )
