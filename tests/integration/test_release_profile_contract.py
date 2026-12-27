"""The release installs from fixed lists; a failure stops it before any test runs."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _run_install(tmp_path, version, refused):
    """Run the actual install stanza; the installer stops at a call that contains *refused*."""
    source = (ROOT / ".github/ci/run-in-sif.sh").read_text()
    start = source.index("# Install scitex-stats + its [all,dev] extras")
    end = source.index("export PYTHONPATH=", start)
    tools = tmp_path / "bin"
    tools.mkdir()
    recorded = tmp_path / "calls"
    for name in ("uv", "pip"):
        tool = tools / name
        tool.write_text(
            '#!/bin/bash\nprintf "%s\\n" "$*" >> "$INSTALL_CALLS"\n'
            f'case "$*" in *"{refused}"*) exit 37;; esac\nexit 0\n'
        )
        tool.chmod(0o755)
    env = dict(os.environ, PATH=f"{tools}:{os.environ['PATH']}")
    env.update(INSTALL_CALLS=str(recorded), VENV=str(tmp_path), TMPDIR=str(tmp_path), V=version)
    recorded.touch()
    result = subprocess.run(
        [
            "bash",
            "-c",
            "set -euo pipefail\n" + source[start:end] + "echo TESTS_REACHED",
        ],
        env=env,
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    return result, recorded.read_text().splitlines()


@pytest.fixture
def failed_dependency_install(tmp_path):
    """The list of dependencies is refused, for example by a wrong checksum."""
    return _run_install(tmp_path, "3.12", refused="--require-hashes")


@pytest.fixture
def install_without_a_list(tmp_path):
    """There is no list for this Python version."""
    return _run_install(tmp_path, "3.99", refused="nothing is refused")


@pytest.fixture
def good_install(tmp_path):
    return _run_install(tmp_path, "3.12", refused="nothing is refused")


def test_dependency_failure_stops_the_release_job(failed_dependency_install):
    # Arrange
    result, _ = failed_dependency_install
    # Act
    code = result.returncode
    # Assert
    assert code == 37


def test_dependency_failure_does_not_start_tests(failed_dependency_install):
    # Arrange
    result, _ = failed_dependency_install
    # Act
    output = result.stdout
    # Assert
    assert "TESTS_REACHED" not in output


def test_dependency_failure_never_retries_a_reduced_profile(failed_dependency_install):
    # Arrange
    _, calls = failed_dependency_install
    # Act
    attempts = len(calls)
    # Assert
    assert attempts == 1


def test_a_missing_list_stops_the_release_job(install_without_a_list):
    # Arrange
    result, _ = install_without_a_list
    # Act
    code = result.returncode
    # Assert
    assert code == 1


def test_a_missing_list_installs_nothing(install_without_a_list):
    # Arrange
    _, calls = install_without_a_list
    # Act
    attempts = len(calls)
    # Assert
    assert attempts == 0


def test_no_install_step_looks_for_newer_packages(good_install):
    # Arrange
    _, calls = good_install
    # Act
    open_ended = [c for c in calls if "--require-hashes" not in c and "--no-deps" not in c]
    # Assert
    assert (len(calls), open_ended) == (2, [])


@pytest.mark.parametrize("kind", ["test", "build"])
@pytest.mark.parametrize("version", ["311", "312", "313"])
def test_every_release_list_is_in_the_repository(kind, version):
    # Arrange
    name = f".github/ci/locks/{kind}-py{version}.txt"
    # Act
    ignored = subprocess.run(["git", "check-ignore", "-q", name], cwd=ROOT, check=False).returncode
    # Assert
    assert ((ROOT / name).stat().st_size > 0, ignored) == (True, 1)
