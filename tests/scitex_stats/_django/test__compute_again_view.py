#!/usr/bin/env python3
# File: tests/scitex_stats/_django/test__compute_again_view.py
"""``api/compute-again`` reads the results the page saved, and only those."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

pytest.importorskip("django")
pytest.importorskip("scitex_sdk")

from scitex_stats._django import _projects  # noqa: E402
from scitex_stats._django._figure_version import with_version  # noqa: E402

from .test__projects import _projects_root  # noqa: E402
from .test_views import client  # noqa: E402,F401

OLD = Path(__file__).resolve().parents[1] / "fixtures_1_3_0"
ADDRESS = "/api/compute-again?project=cohort"
PNG = b"\x89PNG\r\n\x1a\n" + bytes(25) + b"the picture"


@pytest.fixture
def saved(tmp_path):
    folder = tmp_path / "cohort/stats/results"
    folder.mkdir(parents=True)
    with _projects_root(tmp_path):
        yield folder


def test_the_page_is_told_which_results_to_compute_again(saved, client):  # noqa: F811
    # Arrange
    shutil.copy(OLD / "three_conditions.json", saved / "result.json")
    shutil.copy(OLD / "welch.json", saved / "result.v2.json")
    # Act
    answer = client.get(ADDRESS).json()
    # Assert
    assert answer["results"] == [
        {
            "name": "result.json",
            "version": "1.3.0",
            "tests": ["Repeated-measures ANOVA", "Friedman test"],
        }
    ]


def test_what_is_no_result_is_passed_over(saved, client):  # noqa: F811
    # Arrange
    (saved / "result.json").write_text("{not json")
    # Act
    answer = client.get(ADDRESS)
    # Assert
    assert (answer.status_code, answer.json()) == (
        200,
        {"results": [], "pairs": False},
    )


@pytest.mark.parametrize(
    "name, pairs", [("friedman_with_ties", True), ("welch", False)]
)
def test_the_page_is_told_of_comparisons_it_never_saved(
    saved, client, name, pairs  # noqa: F811
):
    # Arrange
    shutil.copy(OLD / f"{name}.json", saved / "result.json")
    # Act
    answer = client.get(ADDRESS).json()
    # Assert
    assert answer["pairs"] is pairs


@pytest.mark.parametrize(
    "version, pairs", [(None, True), ("1.4.2", True), ("1.4.3", False)]
)
def test_a_figure_may_be_old_unless_it_says_a_corrected_version(
    saved, client, version, pairs  # noqa: F811
):
    # Arrange
    figure = saved.parent / "plots/plot.png"
    figure.parent.mkdir()
    figure.write_bytes(PNG if version is None else with_version(PNG, version))
    # Act
    answer = client.get(ADDRESS).json()
    # Assert
    assert answer == {"results": [], "pairs": pairs}


def test_a_link_is_not_followed(saved, client):  # noqa: F811
    # Arrange
    (saved / "result.json").symlink_to(OLD / "three_conditions.json")
    # Act
    answer = client.get(ADDRESS).json()
    # Assert
    assert answer["results"] == []


def test_the_saved_file_is_not_changed(saved, client):  # noqa: F811
    # Arrange
    shutil.copy(OLD / "three_conditions.json", saved / "result.json")
    # Act
    client.get(ADDRESS)
    # Assert
    assert (saved / "result.json").read_bytes() == (
        OLD / "three_conditions.json"
    ).read_bytes()


def test_a_project_without_results_has_none(tmp_path):
    # Arrange
    (tmp_path / "cohort").mkdir()
    # Act
    with _projects_root(tmp_path):
        found = _projects.saved_results("cohort")
    # Assert
    assert found == []


# EOF
