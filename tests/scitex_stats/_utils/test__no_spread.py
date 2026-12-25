#!/usr/bin/env python3
"""No spread = undefined: rounding noise must not pass for spread."""

import numpy as np

from scitex_stats._utils._no_spread import has_no_spread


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


def test_skewness_of_constant_data_is_not_a_number():
    # Arrange
    from scitex_stats.descriptive import skewness

    constant = np.array([0.1] * 3)
    # Act
    answer = skewness(constant)
    # Assert
    assert np.isnan(answer)
