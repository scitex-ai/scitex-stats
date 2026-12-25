"""A group with one value has no variance: that is the reason, and its sd is missing.

Up to 1.5.2 the groups [1, 2, 3, 2.5] and [5] were answered with "both groups are
constant", and the summary of [5] had a standard deviation of 0.0.
"""

import asyncio

import numpy as np
import pytest

from scitex_stats._mcp.handlers import describe_handler
from scitex_stats.auto._summary import compute_summary_from_groups, compute_summary_stats
from scitex_stats.posthoc import run_posthoc
from scitex_stats.posthoc._auto import _games_howell

GROUPS = [np.array([1.0, 2.0, 3.0, 2.5]), np.array([5.0])]


@pytest.mark.parametrize("word, present", [("constant", False), ("only one value", True)])
def test_the_reason_names_the_single_value(word, present):
    # Arrange
    groups = GROUPS
    # Act
    reason = _games_howell(groups, 0.05, 0.95)[0]["undefined"]
    # Assert
    assert (word in reason) is present


def test_the_pairs_without_the_single_value_are_tested():
    # Arrange
    groups = [*GROUPS, np.array([4.0, 6.0, 5.5, 7.0])]
    # Act
    rows = run_posthoc(groups, "anova", when="always")["comparisons"]
    # Assert
    assert [row["p_adjusted"] is None for row in rows] == [True, False, True]


@pytest.mark.parametrize("key", ["sd", "sem"])
@pytest.mark.parametrize(
    "summarise",
    [
        lambda: compute_summary_from_groups(GROUPS, ["a", "b"])[1],
        lambda: compute_summary_stats(np.array([1.0, 2.0, 5.0]), np.array(["a", "a", "b"]))[1],
    ],
    ids=["from groups", "from a column"],
)
def test_the_spread_of_one_value_is_missing(summarise, key):
    # Arrange
    # Act
    row = summarise()
    # Assert
    assert row[key] is None


def test_the_spread_of_two_values_is_that_of_the_formula():
    # Arrange: sd of 1 and 3 is sqrt(2); divided by sqrt(2) that is 1
    groups = [np.array([1.0, 3.0])]
    # Act
    row = compute_summary_from_groups(groups)[0]
    # Assert
    assert (row["sd"], row["sem"]) == pytest.approx((np.sqrt(2), 1.0))


def test_the_mcp_description_of_one_value_has_no_spread():
    # Arrange
    call = describe_handler(data=[5.0])
    # Act
    out = asyncio.run(call)
    # Assert
    assert (out["std"], out["var"], out["sem"]) == (None, None, None)
