"""Tests for `scitex_stats.posthoc_test` (method-dispatched pairwise post-hoc)."""

import pytest

from scitex_stats.posthoc import posthoc_test

GROUPS = [[1.0, 2.0, 3.0, 2.5, 1.5], [4.0, 5.0, 6.0, 5.5, 4.5], [7.0, 8.0, 9.0, 8.5, 7.5]]


@pytest.mark.parametrize(("method", "n_pairs"), [("tukey", 3), ("games_howell", 3), ("dunn", 3), ("dunnett", 2)])
def test_number_of_comparisons_per_method(method, n_pairs):
    # Arrange
    groups = GROUPS
    # Act
    result = posthoc_test(groups, method=method)
    # Assert
    assert result["n_comparisons"] == n_pairs


def test_default_group_names_are_numbered():
    # Arrange
    groups = GROUPS
    # Act
    result = posthoc_test(groups, method="games_howell")
    # Assert
    assert result["comparisons"][0]["group1"] == "Group_1"


def test_unknown_method_raises():
    # Arrange
    method = "bogus"
    # Act
    call = lambda: posthoc_test(GROUPS, method=method)  # noqa: E731
    # Assert
    with pytest.raises(ValueError, match="Unknown method"):
        call()


@pytest.mark.parametrize("names", [[], ["A", "B"], ["A", "A", "B"]], ids=str)
@pytest.mark.parametrize("method", ["tukey", "dunnett", "games_howell", "dunn"])
def test_names_that_do_not_tell_the_groups_apart_are_refused(method, names):
    # Arrange
    groups = [[1, 2, 4, 5, 7], [0, 3, 6, 9, 12, 15], [2, 3, 4, 6, 8]]
    # Act
    # Assert
    with pytest.raises(ValueError, match="group_names must hold 3 different names"):
        posthoc_test(groups, names, method=method)


@pytest.mark.parametrize("index", [-1, 3])
def test_a_control_that_does_not_exist_is_refused(index):
    """-1 compared the last group with itself."""
    # Arrange
    groups = [[1, 2, 4, 5, 7], [0, 3, 6, 9, 12, 15], [2, 3, 4, 6, 8]]
    # Act
    # Assert
    with pytest.raises(ValueError, match="control_group must be between 0 and 2"):
        posthoc_test(groups, method="dunnett", control_group=index)
