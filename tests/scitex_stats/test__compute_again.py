#!/usr/bin/env python3
# File: tests/scitex_stats/test__compute_again.py
"""Stored results of 1.3.0: which tests have to be computed again.

The files in ``fixtures_1_3_0`` were written by scitex-stats 1.3.0 itself.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import scitex_stats as ss
from scitex_stats._compute_again import compared_groups, compute_again

OLD = Path(__file__).parent / "fixtures_1_3_0"


def _old(name):
    return json.loads((OLD / f"{name}.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    "name, tests",
    [
        ("three_conditions", ["Repeated-measures ANOVA", "Friedman test"]),
        ("friedman_with_ties", ["Friedman test"]),
    ],
)
def test_a_corrected_test_is_named_with_its_version(name, tests):
    # Arrange
    stored = _old(name)
    # Act
    said = compute_again(stored)
    # Assert
    assert said == {"version": "1.3.0", "tests": tests}


@pytest.mark.parametrize("name", ["two_groups", "welch"])
def test_a_result_that_was_right_is_not_named(name):
    # Arrange
    stored = _old(name)
    # Act
    said = compute_again(stored)
    # Assert
    assert said is None


@pytest.mark.parametrize(
    "name, compared",
    [
        ("three_conditions", True),
        ("friedman_with_ties", True),
        ("two_groups", False),
        ("welch", False),
    ],
)
def test_an_old_analysis_of_three_groups_is_recognised(name, compared):
    # Arrange
    stored = _old(name)
    # Act
    said = compared_groups(stored)
    # Assert
    assert said is compared


@pytest.mark.parametrize("test, version, compared", [
    ("anova", "1.3.0", True),
    ("anova", "1.4.2", False),
    ("kruskal", "1.4.2", True),
    ("kruskal", "1.4.3", False),
])
def test_groups_are_recognised_when_the_test_itself_was_right(test, version, compared):
    # Arrange: the tests were right in 1.3.0, the comparisons of the pairs were not,
    # and up to 1.4.2 the figure drew Tukey also after Kruskal-Wallis.
    groups = [[1.0, 2.0, 3.0], [2.0, 3.0, 5.0], [4.0, 5.0, 7.0]]
    stored = ss.run_test(test, groups=groups)
    stored["provenance"]["versions"]["scitex-stats"] = version
    # Act
    said = (compute_again(stored), compared_groups(stored))
    # Assert
    assert said == (None, compared)


def test_a_corrected_test_without_its_data_is_named():
    # Arrange: the page saves single results without the values.
    stored = _old("friedman_with_ties")
    for given in stored["provenance"]["inputs"].values():
        del given["values"]
    # Act
    said = compute_again(stored)
    # Assert
    assert said["tests"] == ["Friedman test"]


def test_another_test_without_its_data_is_not_named():
    # Arrange
    stored = _old("welch")
    for given in stored["provenance"]["inputs"].values():
        del given["values"]
    # Act
    said = compute_again(stored)
    # Assert
    assert said is None


def test_a_result_of_this_version_is_not_named():
    # Arrange
    groups = [[1.0, 1.0, 2.0], [2.0, 2.0, 2.0], [1.0, 3.0, 3.0]]
    stored = ss.run_test("friedman", groups=groups)
    # Act
    said = compute_again(stored)
    # Assert
    assert said is None


@pytest.mark.parametrize("stored", [None, [], "text", {}, {"results": [1, None]}])
def test_what_is_no_result_is_not_named(stored):
    # Arrange
    given = stored
    # Act
    said = compute_again(given)
    # Assert
    assert said is None


# EOF
