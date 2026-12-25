#!/usr/bin/env python3
"""No spread = undefined: rounding noise must not pass for spread."""

import numpy as np

from scitex_stats._utils._no_spread import (
    groups_have_no_spread,
    has_no_spread,
    paired_differences,
)


def test_rounding_noise_of_a_constant_difference_is_no_spread():
    # Arrange
    x = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    y = x + 0.1
    sd = np.std(y - x, ddof=1)
    # Act
    answer = has_no_spread(sd, x, y)
    # Assert
    assert answer is True


def test_a_real_spread_is_kept():
    # Arrange
    x = np.array([1.0, 2.0, 3.0])
    sd = np.std(x, ddof=1)
    # Act
    answer = has_no_spread(sd, x)
    # Assert
    assert answer is False


def test_a_small_spread_of_small_values_is_kept():
    # Arrange
    x = np.array([1e-9, 2e-9, 3e-9])
    sd = np.std(x, ddof=1)
    # Act
    answer = has_no_spread(sd, x)
    # Assert
    assert answer is False


def test_a_missing_spread_is_not_called_no_spread():
    # Arrange
    x = np.array([1.0, np.nan])
    # Act
    answer = has_no_spread(np.nan, x)
    # Assert
    assert answer is False


def test_a_large_constant_group_does_not_hide_the_spread_of_a_small_one():
    # Arrange
    groups = [np.full(4, 1e15), np.array([1.0, 2.0, 3.0])]
    # Act
    answer = groups_have_no_spread(groups)
    # Assert
    assert answer is False


def test_groups_of_one_value_have_an_unknown_spread_not_none():
    # Arrange
    groups = [np.array([1.0]), np.array([2.0])]
    # Act
    answer = groups_have_no_spread(groups)
    # Assert
    assert answer is False


def test_differences_equal_on_paper_are_equal():
    # Arrange
    x, y = np.array([0.2, 0.3, 0.8]), np.array([0.1, 0.2, 0.7])
    # Act
    distinct = np.unique(paired_differences(x, y))
    # Assert
    assert distinct.size == 1


def test_differences_of_tiny_and_huge_values_are_kept():
    # Arrange
    x, y = np.array([3.0, 5.0]), np.array([1.0, 2.0])
    # Act
    ratios = [paired_differences(x * k, y * k) / k for k in (1e-300, 1e-9, 1.0, 1e200)]
    # Assert
    assert np.allclose(ratios, [2.0, 3.0], rtol=1e-11)
