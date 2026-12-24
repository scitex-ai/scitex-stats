"""Tests for test_fisher."""

from math import comb

import numpy as np
import pytest

from scitex_stats.tests.categorical import test_fisher as fisher


def test_an_odds_ratio_of_zero_is_the_result_printed_by_r():
    """r-statistics.co, "Fisher's Exact Test in R", the table with an empty cell:
    fisher.test prints the odds ratio 0 and p = 0.003497.
    https://r-statistics.co/Fishers-Exact-Test-in-R.html

    Up to 1.3.0 a ZeroDivisionError."""
    # Arrange
    table = [[0, 6], [7, 3]]
    # Act
    result = fisher(table)
    # Assert
    assert (result["statistic"], result["pvalue"]) == (
        0,
        pytest.approx(0.003497, abs=5.1e-7),
    )


def test_smallest_case_of_the_audit():
    # Arrange: of the tables with these margins, the one given has comb(6, 5) of the
    # comb(11, 5) arrangements, and only the opposite one, with 1, has as few.
    table = [[0, 5], [5, 1]]
    # Act
    result = fisher(table)
    # Assert
    assert result["pvalue"] == pytest.approx((comb(6, 5) + 1) / comb(11, 5), rel=1e-9)


@pytest.mark.parametrize(
    "table, label",
    [
        ([[0, 6], [7, 3]], "very strong negative association"),
        ([[7, 3], [0, 6]], "very strong positive association"),
        ([[0, 0], [3, 4]], "undefined"),
    ],
)
def test_odds_ratios_at_the_ends_of_the_scale_are_named(table, label):
    # Arrange
    observed = np.array(table)
    # Act
    result = fisher(observed)
    # Assert
    assert result["effect_size_interpretation"] == label
