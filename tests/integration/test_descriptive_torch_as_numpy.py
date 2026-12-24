"""Tensors get the numbers that arrays get, with and without missing values.

Up to 1.3.0 a missing value counted as infinity in the quantiles of a tensor.
"""

import numpy as np
import pytest

from scitex_stats.descriptive import _nan, _real

torch = pytest.importorskip("torch")

NAN = [
    n
    for n in ("nanmax", "nanmin", "nansum", "nanmean", "nanvar", "nanstd", "nanq25", "nanq50", "nanq75", "nanprod")
    if hasattr(_nan, n)
]
REAL = [n for n in ("mean", "min", "max", "q25", "q50", "q75") if hasattr(_real, n)]
#: An array is divided by n, a tensor by n - 1, as documented: tensor over array.
RATIO = {
    "std": lambda n: np.sqrt(n / (n - 1)),
    "var": lambda n: n / (n - 1),
    "zscore": lambda n: np.sqrt((n - 1) / n),
    "skewness": lambda n: ((n - 1) / n) ** 1.5,
}
AXES = [-1, 1, (1, 2)]


def _data(missing):
    x = np.random.default_rng(5).normal(size=(3, 7, 8))
    if missing:
        x[:, 1, 3] = x[0, 4, 5] = x[2, 6, 0] = np.nan
    return x


def _agree(tensor, array):
    """Same shape and same numbers, missing ones in the same places."""
    return tensor.shape == array.shape and np.allclose(
        tensor, array, rtol=1e-9, atol=0, equal_nan=True
    )


def _both(function, x, **options):
    tensor = function(torch.tensor(x), **options)
    return np.asarray(tensor), np.asarray(function(x, **options))


@pytest.mark.parametrize("keepdims", [False, True])
@pytest.mark.parametrize("dim", AXES, ids=str)
@pytest.mark.parametrize("name", NAN)
def test_functions_for_missing_values(name, dim, keepdims):
    # Arrange
    x = _data(missing=True)
    # Act
    tensor, array = _both(getattr(_nan, name), x, dim=dim, keepdims=keepdims)
    # Assert
    assert _agree(tensor, array)


@pytest.mark.parametrize("dim", AXES, ids=str)
@pytest.mark.parametrize("name", REAL)
def test_functions_for_complete_values(name, dim):
    # Arrange
    x = _data(missing=False)
    # Act
    tensor, array = _both(getattr(_real, name), x, dim=dim)
    # Assert
    assert _agree(tensor, array)


@pytest.mark.parametrize("dim, n", [(-1, 8), (1, 7), ((1, 2), 56)], ids=str)
@pytest.mark.parametrize("name", RATIO)
def test_functions_with_two_divisors_differ_as_documented(name, dim, n):
    # Arrange
    x = _data(missing=False)
    # Act
    tensor, array = _both(getattr(_real, name), x, dim=dim)
    # Assert
    assert _agree(tensor, array * RATIO[name](n))


@pytest.mark.parametrize("dim, n", [(-1, 8), ((1, 2), 56)], ids=str)
def test_kurtosis_differs_as_documented(dim, n):
    # Arrange
    x = _data(missing=False)
    # Act
    tensor, array = _both(_real.kurtosis, x, dim=dim)
    # Assert
    assert _agree(tensor + 3, (array + 3) * ((n - 1) / n) ** 2)


@pytest.mark.parametrize("name", ["nanargmin", "nanargmax"])
def test_positions_along_one_dimension(name):
    # Arrange
    x = _data(missing=True)
    # Act
    tensor, array = _both(getattr(_nan, name), x, dim=1)
    # Assert
    assert tensor.tolist() == array.tolist()


@pytest.mark.parametrize("make", [np.asarray, torch.tensor], ids=["array", "tensor"])
def test_a_position_over_two_dimensions_is_refused(make):
    # Arrange
    x = make(_data(missing=True))
    # Act
    # Assert
    with pytest.raises(ValueError, match="one dimension"):
        _nan.nanargmin(x, dim=(1, 2))
