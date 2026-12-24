"""Tests for `scitex_stats.descriptive._ci.ci` (95 % CI helper)."""

from __future__ import annotations

import numpy as np

from scitex_stats.descriptive._ci import ci


def test_ci_matches_analytical_formula_on_clean_data():
    # Arrange
    data = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    # Act
    expected = 1.96 * data.std() / np.sqrt(5)
    # Assert
    assert np.isclose(ci(data), expected, atol=1e-9)


def test_ci_ignores_nans():
    # Arrange
    data = np.array([1.0, 2.0, np.nan, 4.0, 5.0])
    finite = data[~np.isnan(data)]
    # Act
    expected = 1.96 * finite.std() / np.sqrt(len(finite))
    # Assert
    assert np.isclose(ci(data), expected, atol=1e-9)


def test_ci_returns_zero_for_constant_data():
    # Arrange
    # Act
    data = np.array([3.0, 3.0, 3.0, 3.0])
    # Assert
    assert ci(data) == 0.0


def test_ci_axis_argument_accepted_for_flat_input():
    """`axis=None` gives one number for the whole array."""
    # Arrange
    data = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    # Act
    out = ci(data, axis=None)
    # Assert
    assert isinstance(out, float) or np.ndim(out) == 0


def test_ci_along_an_axis_is_the_formula_per_column():
    # Arrange: up to 1.3.0 `axis` was ignored and one number for the whole array returned
    data = np.array([[1.0, 2.0, 9.0], [3.0, np.nan, 5.0], [6.0, 7.0, 8.0], [2.0, 2.0, 1.0]])
    columns = [c[~np.isnan(c)] for c in data.T]
    # Act
    out = ci(data, axis=0)
    # Assert
    assert np.allclose(out, [1.96 * c.std() / np.sqrt(len(c)) for c in columns])


def test_ci_takes_a_list():
    # Arrange
    data = [1.0, 2.0, 3.0]
    # Act
    out = ci(data)
    # Assert
    assert np.isclose(out, 1.96 * np.sqrt(2 / 3) / np.sqrt(3))
