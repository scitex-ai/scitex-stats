"""A quantile over two axes is that of all values, not a quantile of quantiles.

Up to 1.3.0 ``quantile`` (and ``q25``, ``q50``, ``q75``, and ``describe`` with these over
several dimensions) reduced one axis after the other.
"""

import numpy as np
import pytest

from scitex_stats.descriptive import q50, quantile

SMALL = np.array([[1.0, 2, 9], [3, 4, 5], [6, 7, 8]])
CUBE = np.random.default_rng(0).normal(size=(3, 4, 5))
DIMS = [(0, 1), (1, 2), (0, 2), (-1, 0), [1, 2], (0, 1, 2)]


def test_smallest_case_of_the_audit():
    # Arrange: the values 1 ... 9
    everything = (0, 1)
    # Act
    value = quantile(SMALL, 25, dim=everything)
    # Assert
    assert value == 3.0


@pytest.mark.parametrize("dim", DIMS)
@pytest.mark.parametrize("q", [10, 25, 50, 90])
@pytest.mark.parametrize("keepdims", [False, True])
def test_numpy_is_the_quantile_of_the_values_together(dim, q, keepdims):
    # Arrange
    expected = np.percentile(CUBE, q, axis=tuple(dim), keepdims=keepdims)
    # Act
    value = quantile(CUBE, q, dim=dim, keepdims=keepdims)
    # Assert
    assert (np.shape(value), np.allclose(value, expected)) == (np.shape(expected), True)


@pytest.mark.parametrize("dim", DIMS)
@pytest.mark.parametrize("keepdims", [False, True])
def test_torch_gives_the_numpy_value(dim, keepdims):
    # Arrange
    torch = pytest.importorskip("torch")
    expected = np.percentile(CUBE, 25, axis=tuple(dim), keepdims=keepdims)
    # Act
    value = quantile(torch.tensor(CUBE), 25, dim=dim, keepdims=keepdims).numpy()
    # Assert
    assert (value.shape, np.allclose(value, expected)) == (np.shape(expected), True)


def test_median_over_two_axes():
    # Arrange
    values = np.array([[0.0, 0, 10], [0, 9, 9], [1, 1, 1]])
    # Act
    value = q50(values, dim=(0, 1))
    # Assert
    assert value == np.median(values)
