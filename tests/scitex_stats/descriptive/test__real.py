#!/usr/bin/env python3
# Time-stamp: "2025-11-11"

"""Tests for scitex.stats.descriptive._real module."""

import numpy as np
import pytest
from scipy import stats

torch = pytest.importorskip("torch")

from scitex_stats.descriptive._real import (
    kurtosis,
    mean,
    q25,
    q50,
    q75,
    skewness,
    std,
    var,
    zscore,
)


class TestMean:
    """Test mean function."""

    def test_basic_mean_isclose_torch_tensor(self):
        """Test basic mean calculation."""
        # Arrange
        x = torch.tensor([1.0, 2.0, 3.0, 4.0, 5.0])
        # Act
        result = mean(x, dim=0)
        # Assert
        assert torch.isclose(result, torch.tensor(3.0))

    def test_2d_mean_shape(self):
        """Test mean on 2D tensor."""
        # Arrange
        x = torch.randn(5, 10)
        # Act
        result = mean(x, dim=1)
        # Assert
        assert result.shape == (5,)


class TestStd:
    """Test std function."""

    def test_basic_std_case(self):
        """Test basic std calculation."""
        # Arrange
        x = torch.tensor([1.0, 2.0, 3.0, 4.0, 5.0])
        # Act
        result = std(x, dim=0)
        # Assert
        assert result > 0

    def test_constant_std_isclose_torch_tensor(self):
        """Test std of constant values."""
        # Arrange
        x = torch.tensor([2.0, 2.0, 2.0, 2.0])
        # Act
        result = std(x, dim=0)
        # Assert
        assert torch.isclose(result, torch.tensor(0.0), atol=1e-6)


class TestZscore:
    """Test zscore function."""

    def test_basic_zscore_isclose_torch_mean_tensor(self):
        """Test basic z-score calculation."""
        # Arrange
        x = torch.tensor([1.0, 2.0, 3.0, 4.0, 5.0])
        # Act
        result = zscore(x, dim=0, keepdims=False)
        # Assert
        assert torch.isclose(result.mean(), torch.tensor(0.0), atol=1e-5)

    def test_basic_zscore_isclose_torch_std_tensor(self):
        """Test basic z-score calculation."""
        # Arrange
        x = torch.tensor([1.0, 2.0, 3.0, 4.0, 5.0])
        # Act
        result = zscore(x, dim=0, keepdims=False)
        # Assert
        assert torch.isclose(result.std(), torch.tensor(1.0), atol=1e-1)

    def test_zscore_keepdims_shape(self):
        """Test z-score with keepdims."""
        # Arrange
        x = torch.randn(5, 10)
        # Act
        result = zscore(x, dim=1, keepdims=True)
        # Assert
        assert result.shape == (5, 10)


class TestSkewnessKurtosis:
    """Test skewness and kurtosis."""

    def test_symmetric_zero_skewness(self):
        """Test that symmetric distribution has ~0 skewness."""
        # Arrange
        torch.manual_seed(42)
        x = torch.randn(1000)
        # Act
        result = skewness(x, dim=0)
        # Assert
        assert abs(result) < 0.5

    def test_kurtosis_abs_case(self):
        """Test kurtosis calculation."""
        # Arrange
        torch.manual_seed(42)
        x = torch.randn(1000)
        # Act
        result = kurtosis(x, dim=0)
        # Assert
        assert abs(result) < 1.0


class TestQuantiles:
    """Test quantile functions."""

    def test_q50_median_isclose_torch_tensor(self):
        """Test that q50 equals median."""
        # Arrange
        x = torch.tensor([1.0, 2.0, 3.0, 4.0, 5.0])
        # Act
        result = q50(x, dim=0)
        # Assert
        assert torch.isclose(result, torch.tensor(3.0), atol=0.1)

    def test_q25_case_case(self):
        """Test 25th percentile."""
        # Arrange
        x = torch.tensor([1.0, 2.0, 3.0, 4.0, 5.0])
        # Act
        result = q25(x, dim=0)
        # Assert
        assert 1.5 < result < 2.5

    def test_q75_case_case(self):
        """Test 75th percentile."""
        # Arrange
        x = torch.tensor([1.0, 2.0, 3.0, 4.0, 5.0])
        # Act
        result = q75(x, dim=0)
        # Assert
        assert 3.5 < result < 4.5


class TestNumpyInput:
    """Test with numpy inputs."""

    def test_mean_numpy_ndarray_floating(self):
        """Test mean with numpy input."""
        # Arrange
        x = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
        # Act
        result = mean(x, dim=0)
        # Assert
        assert isinstance(result, (np.ndarray, np.floating))

    def test_mean_numpy_isclose(self):
        """Test mean with numpy input."""
        # Arrange
        x = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
        # Act
        result = mean(x, dim=0)
        # Assert
        assert np.isclose(result, 3.0)

    def test_mean_numpy_2d_ndarray(self):
        """Test mean with 2D numpy input."""
        # Arrange
        x = np.random.randn(5, 10)
        # Act
        result = mean(x, dim=1)
        # Assert
        assert isinstance(result, np.ndarray)

    def test_mean_numpy_2d_shape(self):
        """Test mean with 2D numpy input."""
        # Arrange
        x = np.random.randn(5, 10)
        # Act
        result = mean(x, dim=1)
        # Assert
        assert result.shape == (5,)


if __name__ == "__main__":
    import os

    import pytest

    pytest.main([os.path.abspath(__file__)])

# --------------------------------------------------------------------------------
# Start of Source Code from: /home/ywatanabe/proj/scitex-code/src/scitex/stats/descriptive/_real.py
# --------------------------------------------------------------------------------
# #!/usr/bin/env python3
# # Timestamp: "2025-12-27 (refactored)"
# # File: scitex/stats/descriptive/_real.py
# """
# Descriptive statistics for real-valued data.
#
# Uses torch when available (preserves tensor type), falls back to numpy.
# """
#
# from __future__ import annotations
#
# import os
#
# import numpy as np
#
# __FILE__ = __file__
# __DIR__ = os.path.dirname(__FILE__)
#
# # Optional torch support
# try:
#     import torch
#
#     HAS_TORCH = True
# except ImportError:
#     torch = None
#     HAS_TORCH = False
#
#
# def _is_torch_tensor(x):
#     """Check if x is a torch tensor."""
#     return HAS_TORCH and isinstance(x, torch.Tensor)
#
#
# def _normalize_axis(axis, dim):
#     """Normalize axis/dim parameter."""
#     return dim if dim is not None else axis
#
#
# # =============================================================================
# # Core Functions - Use torch when input is tensor, numpy otherwise
# # =============================================================================
#
#
# def mean(x, axis=-1, dim=None, keepdims=False):
#     """Compute mean along specified axis.
#
#     Parameters
#     ----------
#     x : array-like
#         Input data (numpy array or torch tensor)
#     axis : int, default=-1
#         Axis along which to compute (deprecated, use dim)
#     dim : int or tuple, optional
#         Dimension(s) along which to compute
#     keepdims : bool, default=False
#         Keep reduced dimensions
#
#     Returns
#     -------
#     ndarray or Tensor
#         Mean values (same type as input)
#     """
#     dim = _normalize_axis(axis, dim)
#     if _is_torch_tensor(x):
#         return x.mean(dim=dim, keepdim=keepdims)
#     return np.mean(np.asarray(x), axis=dim, keepdims=keepdims)
#
#
# def std(x, axis=-1, dim=None, keepdims=False):
#     """Compute standard deviation along specified axis."""
#     dim = _normalize_axis(axis, dim)
#     if _is_torch_tensor(x):
#         return x.std(dim=dim, keepdim=keepdims)
#     return np.std(np.asarray(x), axis=dim, keepdims=keepdims)
#
#
# def var(x, axis=-1, dim=None, keepdims=False):
#     """Compute variance along specified axis."""
#     dim = _normalize_axis(axis, dim)
#     if _is_torch_tensor(x):
#         return x.var(dim=dim, keepdim=keepdims)
#     return np.var(np.asarray(x), axis=dim, keepdims=keepdims)
#
#
# def zscore(x, axis=-1, dim=None, keepdims=True):
#     """Compute z-scores along specified axis."""
#     dim = _normalize_axis(axis, dim)
#     if _is_torch_tensor(x):
#         _mean = x.mean(dim=dim, keepdim=True)
#         _std = x.std(dim=dim, keepdim=True)
#         zscores = (x - _mean) / _std
#         return zscores if keepdims else zscores.squeeze(dim)
#     else:
#         x = np.asarray(x)
#         _mean = np.mean(x, axis=dim, keepdims=True)
#         _std = np.std(x, axis=dim, keepdims=True)
#         zscores = (x - _mean) / _std
#         if not keepdims and dim is not None:
#             zscores = np.squeeze(zscores, axis=dim)
#         return zscores
#
#
# def skewness(x, axis=-1, dim=None, keepdims=False):
#     """Compute skewness along specified axis."""
#     dim = _normalize_axis(axis, dim)
#     zscores = zscore(x, dim=dim, keepdims=True)
#     if _is_torch_tensor(x):
#         return torch.mean(torch.pow(zscores, 3.0), dim=dim, keepdim=keepdims)
#     return np.mean(np.power(zscores, 3.0), axis=dim, keepdims=keepdims)
#
#
# def kurtosis(x, axis=-1, dim=None, keepdims=False):
#     """Compute excess kurtosis along specified axis."""
#     dim = _normalize_axis(axis, dim)
#     zscores = zscore(x, dim=dim, keepdims=True)
#     if _is_torch_tensor(x):
#         return torch.mean(torch.pow(zscores, 4.0), dim=dim, keepdim=keepdims) - 3.0
#     return np.mean(np.power(zscores, 4.0), axis=dim, keepdims=keepdims) - 3.0
#
#
# def quantile(x, q, axis=-1, dim=None, keepdims=False):
#     """Compute quantile along specified axis.
#
#     Parameters
#     ----------
#     x : array-like
#         Input data
#     q : float
#         Quantile to compute (0-100)
#     axis : int, default=-1
#         Axis along which to compute
#     dim : int or tuple, optional
#         Dimension(s) along which to compute
#     keepdims : bool, default=False
#         Keep reduced dimensions
#
#     Returns
#     -------
#     ndarray or Tensor
#         Quantile values
#     """
#     dim = _normalize_axis(axis, dim)
#
#     if _is_torch_tensor(x):
#         if isinstance(dim, (tuple, list)):
#             result = x
#             for d in sorted(dim, reverse=True):
#                 result = torch.quantile(result, q / 100, dim=d, keepdim=keepdims)
#             return result
#         return torch.quantile(x, q / 100, dim=dim, keepdim=keepdims)
#     else:
#         x = np.asarray(x)
#         if isinstance(dim, (tuple, list)):
#             result = x
#             for d in sorted(dim, reverse=True):
#                 result = np.quantile(result, q / 100, axis=d, keepdims=keepdims)
#             return result
#         return np.quantile(x, q / 100, axis=dim, keepdims=keepdims)
#
#
# def q25(x, axis=-1, dim=None, keepdims=False):
#     """Compute 25th percentile."""
#     return quantile(x, 25, axis=axis, dim=dim, keepdims=keepdims)
#
#
# def q50(x, axis=-1, dim=None, keepdims=False):
#     """Compute 50th percentile (median)."""
#     return quantile(x, 50, axis=axis, dim=dim, keepdims=keepdims)
#
#
# def q75(x, axis=-1, dim=None, keepdims=False):
#     """Compute 75th percentile."""
#     return quantile(x, 75, axis=axis, dim=dim, keepdims=keepdims)
#
#
# # EOF

# --------------------------------------------------------------------------------
# End of Source Code from: /home/ywatanabe/proj/scitex-code/src/scitex/stats/descriptive/_real.py
# --------------------------------------------------------------------------------


# --- constant values: np.std([0.1] * 3) is 1.4e-17, and that noise passed for spread ---
CONSTANTS = [[0.1] * 3, [0.7] * 3, [0.1] * 10, [1.0] * 3, [0.0] * 3, [1e9 + 0.1] * 7]


@pytest.mark.filterwarnings("ignore")
@pytest.mark.parametrize("make", [np.array, torch.tensor], ids=["numpy", "torch float32"])
@pytest.mark.parametrize("function", [zscore, skewness, kurtosis])
@pytest.mark.parametrize("values", CONSTANTS, ids=str)
def test_constant_values_have_no_shape(function, values, make):
    # Arrange
    x = make(values)
    # Act
    result = np.asarray(function(x))
    # Assert
    assert np.isnan(result).all()


@pytest.mark.filterwarnings("ignore")
@pytest.mark.parametrize("values", CONSTANTS, ids=str)
def test_skewness_of_constant_values_is_that_of_scipy(values):
    # Arrange
    expected = stats.skew(values)
    # Act
    result = skewness(np.array(values))
    # Assert
    assert result == pytest.approx(expected, nan_ok=True)


@pytest.mark.filterwarnings("ignore")
@pytest.mark.parametrize("make", [np.array, torch.tensor], ids=["numpy", "torch"])
def test_only_the_constant_row_of_a_table_is_undefined(make):
    # Arrange
    table = make([[0.1, 0.1, 0.1], [1.0, 2.0, 4.0]])
    # Act
    result = np.asarray(skewness(table, axis=1))
    # Assert
    assert np.isnan(result).tolist() == [True, False]


def test_a_small_but_real_spread_keeps_its_skewness():
    # Arrange
    x = 1000 + np.array([1.0, 2.0, 4.0, 8.0]) * 1e-6
    # Act
    result = skewness(x)
    # Assert
    assert result == pytest.approx(stats.skew(x), rel=1e-12)


@pytest.mark.parametrize("dim", [None, (0, 1)])
@pytest.mark.parametrize("make", [np.array, torch.tensor], ids=["numpy", "torch"])
def test_zscores_over_several_axes_keep_the_shape(make, dim):
    # Arrange
    table = make([[1.0, 2.0], [3.0, 5.0]])
    # Act
    result = zscore(table, axis=dim, dim=dim)
    # Assert
    assert tuple(result.shape) == (2, 2)
