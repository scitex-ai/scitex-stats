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


#: The first two groups differ below 0.05 as a single pair, and above it after the correction.
CLOSE = [[1.0, 2.0, 3.0, 4.0, 5.0], [3.5, 4.5, 5.5, 6.5, 7.6], [2.0, 3.0, 4.1, 5.0, 6.0], [2.3, 3.3, 4.3, 5.2, 6.3]]


@pytest.mark.parametrize("method", ["tukey", "games_howell", "dunn", "dunnett"])
def test_the_common_names_hold_the_adjusted_p_value_and_its_verdict(method):
    # Arrange
    result = posthoc_test(CLOSE, method=method)
    # Act
    common = [(r["pvalue_adjusted"], r["significant"]) for r in result["comparisons"]]
    # Assert
    assert common == [(r["p_adj"], r["reject"]) for r in result["comparisons"]]


@pytest.mark.parametrize("groups", [GROUPS, CLOSE], ids=["apart", "close"])
@pytest.mark.parametrize("method", ["tukey", "games_howell", "dunn", "dunnett"])
def test_a_pair_has_stars_only_when_it_is_significant_after_the_correction(method, groups):
    # Arrange
    result = posthoc_test(groups, method=method)
    # Act
    starred = ["*" in r["pstars"] for r in result["comparisons"]]
    # Assert
    assert starred == [r["reject"] for r in result["comparisons"]]


def test_the_close_example_would_get_a_star_from_the_p_value_of_the_pair_alone():
    # Arrange
    result = posthoc_test(CLOSE, method="tukey")
    # Act
    lost = [r for r in result["comparisons"] if r["p_value"] < 0.05 <= r["pvalue_adjusted"]]
    # Assert
    assert lost


_LOW_TO_HIGH = {"A": [1.0, 2.0, 3.0, 2.5], "B": [5.0, 6.0, 7.0, 5.5], "C": [9.0, 8.0, 9.5, 10.0]}


@pytest.mark.parametrize("method", ["tukey", "games_howell", "dunn", "dunnett"])
def test_each_pair_says_what_was_subtracted_from_what(method):
    """Tukey counts the other way round than the others; without a word the higher group is guessed wrong."""
    # Arrange
    mean = {name: sum(values) / len(values) for name, values in _LOW_TO_HIGH.items()}
    # Act
    rows = posthoc_test(list(_LOW_TO_HIGH.values()), group_names=list("ABC"), method=method)["comparisons"]
    said = [row["difference"].split(" - ") for row in rows]
    # Assert
    assert [row.get("mean_diff", row.get("mean_rank_diff")) > 0 for row in rows] == [
        mean[first] > mean[second] for first, second in said
    ]


# EOF
