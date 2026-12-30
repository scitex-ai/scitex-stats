"""Tests for test_fisher."""

from math import comb

import numpy as np
import pytest

from scitex_stats import run_test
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


@pytest.mark.parametrize("table", [[[0, 0], [3, 4]], [[0, 3], [0, 4]]])
def test_fisher_has_no_odds_ratio_interval_with_an_empty_margin(table):
    # Arrange
    # Act
    result = fisher(table)
    # Assert
    assert np.isnan([result["ci_lower"], result["ci_upper"]]).all()


@pytest.mark.parametrize("count", [-0.1, 1.9, float("inf")])
@pytest.mark.parametrize("surface", ["direct", "dispatch"])
def test_fisher_rejects_invalid_counts(count, surface):
    # Arrange
    table = [[count, 2], [3, 1]]

    # Act
    def call():
        return fisher(table) if surface == "direct" else run_test("fisher", table)

    # Assert
    with pytest.raises(ValueError, match="integer|infinite"):
        call()


def test_fisher_accepts_integral_float_counts():
    # Arrange
    table = [[0.0, 2.0], [3.0, 1.0]]
    # Act
    result = run_test("fisher", table)
    # Assert
    assert (result["statistic"], result["pvalue"], result["n"]) == (
        0.0,
        pytest.approx(2 * comb(3, 2) / comb(6, 2)),
        6,
    )
