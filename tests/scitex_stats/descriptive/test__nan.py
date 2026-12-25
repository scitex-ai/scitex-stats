#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Time-stamp: "2025-11-11"

"""Tests for scitex.stats.descriptive._nan module."""

import numpy as np
import pytest

torch = pytest.importorskip("torch")
from scitex_stats.descriptive._nan import (
    nanargmax,
    nanargmin,
    nancount,
    nancumprod,
    nancumsum,
    nankurtosis,
    nanmax,
    nanmean,
    nanmin,
    nanprod,
    nanq25,
    nanq50,
    nanq75,
    nanskewness,
    nanstd,
    nanvar,
    nanzscore,
)


class TestNanMean:
    """Test nanmean function."""

    def test_basic_nanmean_numel(self):
        """Test basic NaN-aware mean."""
        # Arrange
        x = torch.tensor([[1.0, 2.0, float("nan"), 4.0, 5.0]])
        # Act
        result = nanmean(x, dim=1)
        # Assert
        assert result.numel() == 1

    def test_basic_nanmean_isclose_torch_tensor(self):
        """Test basic NaN-aware mean."""
        # Arrange
        x = torch.tensor([[1.0, 2.0, float("nan"), 4.0, 5.0]])
        # Act
        result = nanmean(x, dim=1)
        # Assert
        assert torch.isclose(result, torch.tensor(3.0)), f"Expected 3.0, got {result}"

    def test_all_nan_any_isnan_torch(self):
        """Test with all NaN values."""
        # Arrange
        x = torch.full((1, 5), float("nan"))
        # Act
        result = nanmean(x, dim=1)
        # Assert
        assert torch.isnan(result).any(), "All NaN should return NaN"

    def test_no_nan_isclose_torch_tensor(self):
        """Test with no NaN values."""
        # Arrange
        x = torch.tensor([[1.0, 2.0, 3.0, 4.0, 5.0]])
        # Act
        result = nanmean(x, dim=1)
        # Assert
        assert torch.isclose(result, torch.tensor(3.0)), "Should work like regular mean"

    def test_2d_tensor_shape(self):
        """Test with 2D tensor."""
        # Arrange
        x = torch.randn(1, 5, 10)
        x[0, 0, 3] = float("nan")
        x[0, 2, 7] = float("nan")
        # Act
        result = nanmean(x, dim=2)
        # Assert
        assert result.shape == (1, 5)

    def test_2d_tensor_all_isnan_torch(self):
        """Test with 2D tensor."""
        # Arrange
        x = torch.randn(1, 5, 10)
        x[0, 0, 3] = float("nan")
        x[0, 2, 7] = float("nan")
        # Act
        result = nanmean(x, dim=2)
        # Assert
        assert not torch.isnan(result).all()


class TestNanStd:
    """Test nanstd function."""

    def test_basic_nanstd_item(self):
        """Test basic NaN-aware std."""
        # Arrange
        x = torch.tensor([[1.0, 2.0, float("nan"), 4.0, 5.0]])
        # Act
        result = nanstd(x, dim=1)
        # Assert
        assert result.item() > 0

    def test_constant_values_isclose_torch_tensor(self):
        """Test with constant values."""
        # Arrange
        x = torch.tensor([[2.0, float("nan"), 2.0, 2.0]])
        # Act
        result = nanstd(x, dim=1)
        # Assert
        assert torch.isclose(result, torch.tensor(0.0), atol=1e-6)


class TestNanQuantiles:
    """Test NaN-aware quantile functions."""

    def test_nanq50_abs_item(self):
        """Test NaN-aware median."""
        # Arrange
        x = torch.tensor([[1.0, 2.0, float("nan"), 3.0, 4.0, 5.0]])
        # Act
        result = nanq50(x, dim=1)
        # Assert
        assert abs(result.item() - 3.0) < 0.6

    def test_nanq25_case_case(self):
        """Test NaN-aware 25th percentile."""
        # Arrange
        x = torch.tensor([[1.0, 2.0, float("nan"), 3.0, 4.0, 5.0]])
        result = nanq25(x, dim=1)
        # Act
        val = result.item()
        # Assert
        assert 1.5 < val < 2.5

    def test_nanq75_case_case(self):
        """Test NaN-aware 75th percentile."""
        # Arrange
        x = torch.tensor([[1.0, 2.0, float("nan"), 3.0, 4.0, 5.0]])
        result = nanq75(x, dim=1)
        # Act
        val = result.item()
        # Assert
        assert 3.5 < val < 5.0


class TestNanMaxMin:
    """Test NaN-aware max and min."""

    def test_nanmax_isclose_torch_tensor(self):
        """Test NaN-aware max."""
        # Arrange
        x = torch.tensor([1.0, float("nan"), 5.0, 3.0])
        # Act
        result = nanmax(x, dim=0)
        # Assert
        assert torch.isclose(result, torch.tensor(5.0))

    def test_nanmin_isclose_torch_tensor(self):
        """Test NaN-aware min."""
        # Arrange
        x = torch.tensor([1.0, float("nan"), 5.0, 3.0])
        # Act
        result = nanmin(x, dim=0)
        # Assert
        assert torch.isclose(result, torch.tensor(1.0))


class TestNanSkewnessKurtosis:
    """Test NaN-aware skewness and kurtosis."""

    def test_nanskewness_item_case(self):
        """Test NaN-aware skewness."""
        # Arrange
        x = torch.tensor([[1.0, 2.0, float("nan"), 3.0, 4.0, 5.0, 100.0]])
        # Act
        result = nanskewness(x, dim=1)
        # Assert
        assert result.item() > 0

    def test_nankurtosis_item_case(self):
        """Test NaN-aware kurtosis."""
        # Arrange
        x = torch.tensor([[1.0, 2.0, float("nan"), 3.0, 4.0, 5.0, 100.0]])
        # Act
        result = nankurtosis(x, dim=1)
        # Assert
        assert result.item() > 0


class TestNanCount:
    """Test nancount function."""

    def test_nancount_basic_item(self):
        """Test basic NaN counting."""
        # Arrange
        x = torch.tensor([[1.0, float("nan"), 3.0, float("nan"), 5.0]])
        # Act
        result = nancount(x, dim=1)
        # Assert
        assert result.item() == 3

    def test_nancount_2d_shape(self):
        """Test NaN counting on 2D tensor."""
        # Arrange
        x = torch.randn(1, 5, 10)
        x[0, 0, [1, 3, 5]] = float("nan")
        x[0, 2, [2, 4]] = float("nan")
        # Act
        result = nancount(x, dim=2)
        # Assert
        assert result.shape == (1, 5)

    def test_nancount_2d_case_2(self):
        """Test NaN counting on 2D tensor."""
        # Arrange
        x = torch.randn(1, 5, 10)
        x[0, 0, [1, 3, 5]] = float("nan")
        x[0, 2, [2, 4]] = float("nan")
        # Act
        result = nancount(x, dim=2)
        # Assert
        assert result[0, 0] == 7  # 10 - 3 NaN

    def test_nancount_2d_case_3(self):
        """Test NaN counting on 2D tensor."""
        # Arrange
        x = torch.randn(1, 5, 10)
        x[0, 0, [1, 3, 5]] = float("nan")
        x[0, 2, [2, 4]] = float("nan")
        # Act
        result = nancount(x, dim=2)
        # Assert
        assert result[0, 2] == 8  # 10 - 2 NaN


NAN, INF = float("nan"), float("inf")


@pytest.mark.parametrize("function", [nanmax, nanmin])
@pytest.mark.parametrize("axis", [-1, (0, 1)])
def test_an_extreme_of_nothing_but_nan_is_nan(function, axis):
    # Arrange
    x = torch.full((2, 3), NAN)
    # Act
    result = function(x, axis=axis)
    # Assert
    assert torch.isnan(result).all()


@pytest.mark.parametrize("function", [nanmax, nanmin])
def test_a_row_without_a_number_leaves_the_other_rows_alone(function):
    # Arrange
    x = torch.tensor([[NAN, NAN], [NAN, 4.0]])
    # Act
    result = function(x)
    # Assert
    assert np.array_equal(result.numpy(), [NAN, 4.0], equal_nan=True)


@pytest.mark.parametrize("function", [nanargmax, nanargmin])
def test_a_position_among_nothing_but_nan_is_refused(function):
    # Arrange
    x = torch.tensor([[NAN, NAN], [NAN, 4.0]])
    # Act
    call = lambda: function(x)  # noqa: E731
    # Assert
    with pytest.raises(ValueError, match="All-NaN slice"):
        call()


ROWS = [[1.0, INF, NAN], [NAN, 2.0, -INF], [-INF, NAN, -INF], [INF, INF, NAN]]


@pytest.mark.parametrize(
    "function",
    [nanmax, nanmin, nanprod, nancumprod, nancumsum, nanargmax, nanargmin],
    ids=lambda f: f.__name__,
)
def test_infinity_in_a_tensor_stays_infinity_as_in_an_array(function):
    # Arrange
    expected = function(np.array(ROWS))
    # Act
    result = function(torch.tensor(ROWS))
    # Assert
    assert np.array_equal(result.numpy(), expected)


@pytest.mark.parametrize(
    "function, expected",
    [(nanmax, 7), (nanmin, 3), (nanargmax, 1), (nanargmin, 0), (nancumsum, [3, 10, 15])],
)
def test_a_tensor_of_whole_numbers_has_nothing_to_leave_out(function, expected):
    # Arrange
    x = torch.tensor([3, 7, 5])
    # Act
    result = function(x)
    # Assert
    assert result.tolist() == expected


# A tensor reduced over several axes, some of them counted from the end ----------

UNEVEN = [
    [[1.0, NAN, 3.0, 2.0], [2.0, 3.0, NAN, 1.0], [NAN, 1.0, 2.0, 3.0]],
    [[3.0, 2.0, 1.0, NAN], [NAN, NAN, 2.0, 3.0], [1.0, 3.0, 2.0, 2.0]],
]  # 2 x 3 x 4: no two sides are equal, so a wrong axis shows in the shape
FROM_THE_END = {
    (-2, -1): (1, 2),
    (-1, -2): (2, 1),
    (-3, -1): (0, 2),
    (-3, -2): (0, 1),
    (-1, -3): (2, 0),
    (-3, -2, -1): (0, 1, 2),
    (0, -1): (0, 2),
    (-2, 2): (1, 2),
}


@pytest.mark.parametrize(
    "function, expected", [(nancount, [0, 12]), (nanprod, [1.0, 4096.0])]
)
def test_the_last_two_axes_of_a_tensor_give_one_number_for_each_block(
    function, expected
):
    # Arrange
    x = torch.full((2, 3, 4), 2.0, dtype=torch.float64)
    x[0] = NAN
    # Act
    result = function(x, dim=(-2, -1))
    # Assert
    assert result.tolist() == expected


@pytest.mark.parametrize("function", [nancount, nanprod], ids=lambda f: f.__name__)
@pytest.mark.parametrize("keepdims", [False, True])
@pytest.mark.parametrize("from_the_end", list(FROM_THE_END), ids=str)
def test_axes_counted_from_the_end_are_those_counted_from_the_front(
    function, keepdims, from_the_end
):
    # Arrange
    x = torch.tensor(UNEVEN, dtype=torch.float64)
    expected = function(x, dim=FROM_THE_END[from_the_end], keepdims=keepdims)
    # Act
    result = function(x, dim=from_the_end, keepdims=keepdims)
    # Assert
    assert result.tolist() == expected.tolist()


@pytest.mark.parametrize("function", [nancount, nanprod], ids=lambda f: f.__name__)
@pytest.mark.parametrize("keepdims", [False, True])
@pytest.mark.parametrize("axes", list(FROM_THE_END), ids=str)
def test_a_tensor_is_reduced_over_axes_from_the_end_as_an_array_is(
    function, keepdims, axes
):
    # Arrange
    expected = function(np.array(UNEVEN), axis=axes, keepdims=keepdims)
    # Act
    result = function(
        torch.tensor(UNEVEN, dtype=torch.float64), dim=axes, keepdims=keepdims
    )
    # Assert
    assert result.tolist() == expected.tolist()


@pytest.mark.parametrize("function", [nancount, nanprod], ids=lambda f: f.__name__)
@pytest.mark.parametrize("axes", [(1, -2), (-1, 2), (1, 1), (-3, 0)], ids=str)
def test_one_axis_of_a_tensor_named_twice_is_refused_as_for_an_array(function, axes):
    # Arrange
    x = torch.tensor(UNEVEN, dtype=torch.float64)
    # Act
    call = lambda: function(x, dim=axes)  # noqa: E731
    # Assert
    with pytest.raises(ValueError, match="twice"):
        call()


@pytest.mark.parametrize("function", [nancount, nanprod], ids=lambda f: f.__name__)
@pytest.mark.parametrize("axes", [(-4, -1), (-1, -4), (0, 3), (3, -3)], ids=str)
def test_an_axis_a_tensor_does_not_have_is_refused(function, axes):
    # Arrange
    x = torch.tensor(UNEVEN, dtype=torch.float64)
    # Act
    call = lambda: function(x, dim=axes)  # noqa: E731
    # Assert
    with pytest.raises(IndexError):
        call()


if __name__ == "__main__":
    import os

    import pytest

    pytest.main([os.path.abspath(__file__)])

# --------------------------------------------------------------------------------
# Start of Source Code from: /home/ywatanabe/proj/scitex-code/src/scitex/stats/descriptive/_nan.py
# --------------------------------------------------------------------------------
# #!/usr/bin/env python3
# # Timestamp: "2025-12-27 (refactored)"
# # File: scitex/stats/descriptive/_nan.py
# """
# NaN-aware descriptive statistics.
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
# # NaN-aware Functions
# # =============================================================================
#
#
# def nanmax(x, axis=-1, dim=None, batch_size=None, keepdims=False):
#     """Compute maximum ignoring NaN values."""
#     dim = _normalize_axis(axis, dim)
#     if _is_torch_tensor(x):
#         min_value = torch.finfo(x.dtype).min
#         if isinstance(dim, (tuple, list)):
#             for d in sorted(dim, reverse=True):
#                 x = x.nan_to_num(min_value).max(dim=d, keepdim=keepdims)[0]
#             return x
#         return x.nan_to_num(min_value).max(dim=dim, keepdim=keepdims)[0]
#     else:
#         x = np.asarray(x)
#         return np.nanmax(x, axis=dim, keepdims=keepdims)
#
#
# def nanmin(x, axis=-1, dim=None, batch_size=None, keepdims=False):
#     """Compute minimum ignoring NaN values."""
#     dim = _normalize_axis(axis, dim)
#     if _is_torch_tensor(x):
#         max_value = torch.finfo(x.dtype).max
#         if isinstance(dim, (tuple, list)):
#             for d in sorted(dim, reverse=True):
#                 x = x.nan_to_num(max_value).min(dim=d, keepdim=keepdims)[0]
#             return x
#         return x.nan_to_num(max_value).min(dim=dim, keepdim=keepdims)[0]
#     else:
#         x = np.asarray(x)
#         return np.nanmin(x, axis=dim, keepdims=keepdims)
#
#
# def nansum(x, axis=-1, dim=None, batch_size=None, keepdims=False):
#     """Compute sum ignoring NaN values."""
#     dim = _normalize_axis(axis, dim)
#     if _is_torch_tensor(x):
#         return torch.nansum(x, dim=dim, keepdim=keepdims)
#     return np.nansum(np.asarray(x), axis=dim, keepdims=keepdims)
#
#
# def nanmean(x, axis=-1, dim=None, batch_size=None, keepdims=False):
#     """Compute mean ignoring NaN values."""
#     dim = _normalize_axis(axis, dim)
#     if _is_torch_tensor(x):
#         return torch.nanmean(x, dim=dim, keepdim=keepdims)
#     return np.nanmean(np.asarray(x), axis=dim, keepdims=keepdims)
#
#
# def nanvar(x, axis=-1, dim=None, batch_size=None, keepdims=False):
#     """Compute variance ignoring NaN values."""
#     dim = _normalize_axis(axis, dim)
#     if _is_torch_tensor(x):
#         tensor_mean = torch.nanmean(x, dim=dim, keepdim=True)
#         return (x - tensor_mean).square().nanmean(dim=dim, keepdim=keepdims)
#     else:
#         x = np.asarray(x)
#         return np.nanvar(x, axis=dim, keepdims=keepdims)
#
#
# def nanstd(x, axis=-1, dim=None, batch_size=None, keepdims=False):
#     """Compute standard deviation ignoring NaN values."""
#     dim = _normalize_axis(axis, dim)
#     if _is_torch_tensor(x):
#         return torch.sqrt(nanvar(x, dim=dim, keepdims=keepdims))
#     return np.nanstd(np.asarray(x), axis=dim, keepdims=keepdims)
#
#
# def nanzscore(x, axis=-1, dim=None, batch_size=None, keepdims=True):
#     """Compute z-scores ignoring NaN values."""
#     dim = _normalize_axis(axis, dim)
#     if _is_torch_tensor(x):
#         _mean = torch.nanmean(x, dim=dim, keepdim=True)
#         _std = nanstd(x, dim=dim, keepdims=True)
#         zscores = (x - _mean) / _std
#         return zscores if keepdims else zscores.squeeze(dim)
#     else:
#         x = np.asarray(x)
#         _mean = np.nanmean(x, axis=dim, keepdims=True)
#         _std = np.nanstd(x, axis=dim, keepdims=True)
#         zscores = (x - _mean) / _std
#         if not keepdims and dim is not None:
#             zscores = np.squeeze(zscores, axis=dim)
#         return zscores
#
#
# def nankurtosis(x, axis=-1, dim=None, batch_size=None, keepdims=False):
#     """Compute excess kurtosis ignoring NaN values."""
#     dim = _normalize_axis(axis, dim)
#     zscores = nanzscore(x, dim=dim, keepdims=True)
#     if _is_torch_tensor(x):
#         return torch.nanmean(torch.pow(zscores, 4.0), dim=dim, keepdim=keepdims) - 3.0
#     return np.nanmean(np.power(zscores, 4.0), axis=dim, keepdims=keepdims) - 3.0
#
#
# def nanskewness(x, axis=-1, dim=None, batch_size=None, keepdims=False):
#     """Compute skewness ignoring NaN values."""
#     dim = _normalize_axis(axis, dim)
#     zscores = nanzscore(x, dim=dim, keepdims=True)
#     if _is_torch_tensor(x):
#         return torch.nanmean(torch.pow(zscores, 3.0), dim=dim, keepdim=keepdims)
#     return np.nanmean(np.power(zscores, 3.0), axis=dim, keepdims=keepdims)
#
#
# def nanprod(x, axis=-1, dim=None, batch_size=None, keepdims=False):
#     """Compute product ignoring NaN values (treated as 1)."""
#     dim = _normalize_axis(axis, dim)
#     if _is_torch_tensor(x):
#         if isinstance(dim, (tuple, list)):
#             for d in sorted(dim, reverse=True):
#                 x = x.nan_to_num(1).prod(dim=d, keepdim=keepdims)
#             return x
#         return x.nan_to_num(1).prod(dim=dim, keepdim=keepdims)
#     else:
#         x = np.asarray(x)
#         return np.nanprod(x, axis=dim, keepdims=keepdims)
#
#
# def nancumprod(x, axis=-1, dim=None, batch_size=None, keepdims=False):
#     """Compute cumulative product ignoring NaN values."""
#     dim = _normalize_axis(axis, dim)
#     if isinstance(dim, (tuple, list)):
#         raise ValueError("cumprod does not support multiple dimensions")
#     if _is_torch_tensor(x):
#         return x.nan_to_num(1).cumprod(dim=dim)
#     return np.nancumprod(np.asarray(x), axis=dim)
#
#
# def nancumsum(x, axis=-1, dim=None, batch_size=None, keepdims=False):
#     """Compute cumulative sum ignoring NaN values."""
#     dim = _normalize_axis(axis, dim)
#     if isinstance(dim, (tuple, list)):
#         raise ValueError("cumsum does not support multiple dimensions")
#     if _is_torch_tensor(x):
#         return x.nan_to_num(0).cumsum(dim=dim)
#     return np.nancumsum(np.asarray(x), axis=dim)
#
#
# def nanargmin(x, axis=-1, dim=None, batch_size=None, keepdims=False):
#     """Compute argmin ignoring NaN values."""
#     dim = _normalize_axis(axis, dim)
#     if _is_torch_tensor(x):
#         max_value = torch.finfo(x.dtype).max
#         if isinstance(dim, (tuple, list)):
#             for d in sorted(dim, reverse=True):
#                 x = x.nan_to_num(max_value).argmin(dim=d, keepdim=keepdims)
#             return x
#         return x.nan_to_num(max_value).argmin(dim=dim, keepdim=keepdims)
#     else:
#         x = np.asarray(x)
#         return (
#             np.nanargmin(x, axis=dim, keepdims=keepdims)
#             if keepdims
#             else np.nanargmin(x, axis=dim)
#         )
#
#
# def nanargmax(x, axis=-1, dim=None, batch_size=None, keepdims=False):
#     """Compute argmax ignoring NaN values."""
#     dim = _normalize_axis(axis, dim)
#     if _is_torch_tensor(x):
#         min_value = torch.finfo(x.dtype).min
#         if isinstance(dim, (tuple, list)):
#             for d in sorted(dim, reverse=True):
#                 x = x.nan_to_num(min_value).argmax(dim=d, keepdim=keepdims)
#             return x
#         return x.nan_to_num(min_value).argmax(dim=dim, keepdim=keepdims)
#     else:
#         x = np.asarray(x)
#         return (
#             np.nanargmax(x, axis=dim, keepdims=keepdims)
#             if keepdims
#             else np.nanargmax(x, axis=dim)
#         )
#
#
# def nanquantile(x, q, axis=-1, dim=None, batch_size=None, keepdims=False):
#     """Compute quantile ignoring NaN values.
#
#     Parameters
#     ----------
#     x : array-like
#         Input data
#     q : float
#         Quantile to compute (0-100)
#     """
#     dim = _normalize_axis(axis, dim)
#
#     if _is_torch_tensor(x):
#         if isinstance(dim, (tuple, list)):
#             original_shape = x.shape
#             dim_list = list(dim) if isinstance(dim, tuple) else dim
#             dim_list = [d if d >= 0 else len(original_shape) + d for d in dim_list]
#             keep_dims = [i for i in range(len(original_shape)) if i not in dim_list]
#             perm_dims = keep_dims + dim_list
#             x_perm = x.permute(perm_dims)
#             new_shape = [original_shape[i] for i in keep_dims] + [-1]
#             x_flat = x_perm.reshape(new_shape)
#             mask = ~torch.isnan(x_flat)
#             x_filtered = torch.where(mask, x_flat, torch.tensor(float("inf")))
#             result = torch.quantile(x_filtered, q / 100, dim=-1, keepdim=keepdims)
#             if keepdims:
#                 final_shape = list(original_shape)
#                 for d in dim_list:
#                     final_shape[d] = 1
#                 result = result.reshape(final_shape)
#             return result
#         else:
#             mask = ~torch.isnan(x)
#             x_filtered = torch.where(mask, x, torch.tensor(float("inf")))
#             return torch.quantile(x_filtered, q / 100, dim=dim, keepdim=keepdims)
#     else:
#         x = np.asarray(x)
#         return np.nanquantile(x, q / 100, axis=dim, keepdims=keepdims)
#
#
# def nanq25(x, axis=-1, dim=None, batch_size=None, keepdims=False):
#     """Compute 25th percentile ignoring NaN values."""
#     return nanquantile(x, 25, axis=axis, dim=dim, keepdims=keepdims)
#
#
# def nanq50(x, axis=-1, dim=None, batch_size=None, keepdims=False):
#     """Compute 50th percentile (median) ignoring NaN values."""
#     return nanquantile(x, 50, axis=axis, dim=dim, keepdims=keepdims)
#
#
# def nanq75(x, axis=-1, dim=None, batch_size=None, keepdims=False):
#     """Compute 75th percentile ignoring NaN values."""
#     return nanquantile(x, 75, axis=axis, dim=dim, keepdims=keepdims)
#
#
# def nancount(x, axis=-1, dim=None, batch_size=None, keepdims=False):
#     """Count non-NaN values along specified dimensions."""
#     dim = _normalize_axis(axis, dim)
#     if _is_torch_tensor(x):
#         mask = ~torch.isnan(x)
#         if isinstance(dim, (tuple, list)):
#             for d in sorted(dim, reverse=True):
#                 mask = mask.sum(dim=d, keepdim=keepdims)
#             return mask
#         return mask.sum(dim=dim, keepdim=keepdims)
#     else:
#         x = np.asarray(x)
#         mask = ~np.isnan(x)
#         return np.sum(mask, axis=dim, keepdims=keepdims)
#
#
# # EOF

# --------------------------------------------------------------------------------
# End of Source Code from: /home/ywatanabe/proj/scitex-code/src/scitex/stats/descriptive/_nan.py
# --------------------------------------------------------------------------------


# --- constant values with a gap: the z-scores were -1, the skewness -1, the kurtosis -2 ---
GAPPED = [[0.1, 0.1, np.nan, 0.1], [0.7, np.nan, 0.7, 0.7], [1.0, 1.0, np.nan], [0.0, 0.0, np.nan]]
MAKERS = [np.array, lambda v: torch.tensor(v, dtype=torch.float64), torch.tensor]


@pytest.mark.parametrize("make", MAKERS, ids=["numpy", "tensor64", "tensor32"])
@pytest.mark.parametrize("function", [nanzscore, nanskewness, nankurtosis])
@pytest.mark.parametrize("values", GAPPED, ids=str)
def test_constant_values_with_a_gap_have_no_shape(values, function, make):
    # Arrange
    x = make(values)
    # Act
    result = np.asarray(function(x))
    # Assert
    assert np.isnan(result).all()


@pytest.mark.parametrize("make", MAKERS, ids=["numpy", "tensor64", "tensor32"])
def test_only_the_constant_row_with_a_gap_is_undefined(make):
    # Arrange
    table = make([[0.1, 0.1, 0.1, np.nan], [1.0, 2.0, 6.0, np.nan]])
    # Act
    result = np.asarray(nanskewness(table))
    # Assert
    assert np.isnan(result).tolist() == [True, False]


@pytest.mark.parametrize("function, plain", [(nanskewness, "skew"), (nankurtosis, "kurtosis")])
def test_the_shape_of_values_with_a_gap_is_that_of_scipy(function, plain):
    # Arrange
    from scipy import stats

    values = [1.0, 2.0, 6.0, 4.5, 3.0]
    # Act
    result = function(np.array([*values, np.nan]))
    # Assert
    assert result == pytest.approx(getattr(stats, plain)(values))
