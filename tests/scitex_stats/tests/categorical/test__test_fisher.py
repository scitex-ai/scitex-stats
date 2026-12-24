"""Tests for test_fisher."""

from math import comb

import numpy as np
import pytest

from scitex_stats.tests.categorical import test_fisher as fisher


def test_an_odds_ratio_of_zero_has_the_published_p_value():
    """Wikipedia, "Fisher's exact test", section "Example": the most extreme table, with
    none of the 12 men and 10 of the 12 women studying, has p = 0.000033652.
    https://en.wikipedia.org/wiki/Fisher%27s_exact_test

    Up to 1.3.0 a ZeroDivisionError."""
    # Arrange
    table = [[0, 10], [12, 2]]
    # Act
    result = fisher(table, alternative="less")
    # Assert
    assert (result["statistic"], result["pvalue"]) == (
        0,
        pytest.approx(0.000033652, abs=5.1e-10),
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
