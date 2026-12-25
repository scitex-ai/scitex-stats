#!/usr/bin/env python3
# Timestamp: "2025-12-27 (refactored)"
# File: scitex/stats/descriptive/_nan.py
"""
NaN-aware descriptive statistics.

Uses Torch for tensor inputs and NumPy otherwise. API discovery and NumPy
operations do not initialize the optional tensor engine.
"""

from __future__ import annotations

import os

import numpy as np

from ._backend import get_torch_backend as _get_torch_backend
from ._backend import is_torch_tensor as _is_torch_tensor

__FILE__ = __file__
__DIR__ = os.path.dirname(__FILE__)


def _normalize_axis(axis, dim):
    """The axis asked for: ``dim`` before ``axis``, a list as a tuple; None is the whole array.

    Hand the result on as ``axis=``. As ``dim=`` a None would be taken for "not given",
    and the default, the last axis, would be used in its place.
    """
    chosen = dim if dim is not None else axis
    return tuple(chosen) if isinstance(chosen, list) else chosen


# =============================================================================
# NaN-aware Functions
# =============================================================================


def _fill_nan(x, value):
    """The tensor with *value* for NaN alone; ``nan_to_num`` replaces infinity too."""
    return x.masked_fill(x.isnan(), value) if x.is_floating_point() else x


def _only_nan(x, dim, keepdims):
    """Where a slice of the tensor holds nothing but NaN."""
    return x.isnan().byte().amin(dim=dim, keepdim=keepdims) > 0


def nanmax(x, axis=-1, dim=None, batch_size=None, keepdims=False):
    """Compute maximum ignoring NaN values; NaN where there is nothing else."""
    dim = _normalize_axis(axis, dim)
    if _is_torch_tensor(x):
        out = _fill_nan(x, -np.inf).amax(dim=dim, keepdim=keepdims)
        if not x.is_floating_point():
            return out
        return out.masked_fill(_only_nan(x, dim, keepdims), np.nan)
    else:
        x = np.asarray(x)
        return np.nanmax(x, axis=dim, keepdims=keepdims)


def nanmin(x, axis=-1, dim=None, batch_size=None, keepdims=False):
    """Compute minimum ignoring NaN values; NaN where there is nothing else."""
    dim = _normalize_axis(axis, dim)
    if _is_torch_tensor(x):
        out = _fill_nan(x, np.inf).amin(dim=dim, keepdim=keepdims)
        if not x.is_floating_point():
            return out
        return out.masked_fill(_only_nan(x, dim, keepdims), np.nan)
    else:
        x = np.asarray(x)
        return np.nanmin(x, axis=dim, keepdims=keepdims)


def nansum(x, axis=-1, dim=None, batch_size=None, keepdims=False):
    """Compute sum ignoring NaN values."""
    dim = _normalize_axis(axis, dim)
    x = _wide(x, integers=False)
    if _is_torch_tensor(x):
        torch = _get_torch_backend()

        return torch.nansum(x, dim=dim, keepdim=keepdims)
    return np.nansum(np.asarray(x), axis=dim, keepdims=keepdims)


def nanmean(x, axis=-1, dim=None, batch_size=None, keepdims=False):
    """Compute mean ignoring NaN values."""
    dim = _normalize_axis(axis, dim)
    x = _wide(x)
    if _is_torch_tensor(x):
        torch = _get_torch_backend()

        return torch.nanmean(x, dim=dim, keepdim=keepdims)
    return np.nanmean(np.asarray(x), axis=dim, keepdims=keepdims)


def nanvar(x, axis=-1, dim=None, batch_size=None, keepdims=False):
    """Compute variance ignoring NaN values."""
    dim = _normalize_axis(axis, dim)
    x = _wide(x)
    if _is_torch_tensor(x):
        torch = _get_torch_backend()

        tensor_mean = torch.nanmean(x, dim=dim, keepdim=True)
        return (x - tensor_mean).square().nanmean(dim=dim, keepdim=keepdims)
    else:
        x = np.asarray(x)
        return np.nanvar(x, axis=dim, keepdims=keepdims)


def nanstd(x, axis=-1, dim=None, batch_size=None, keepdims=False):
    """Compute standard deviation ignoring NaN values."""
    dim = _normalize_axis(axis, dim)
    x = _wide(x)
    if _is_torch_tensor(x):
        torch = _get_torch_backend()

        return torch.sqrt(nanvar(x, axis=dim, keepdims=keepdims))
    return np.nanstd(np.asarray(x), axis=dim, keepdims=keepdims)


def nanzscore(x, axis=-1, dim=None, batch_size=None, keepdims=True):
    """Compute z-scores ignoring NaN values, in the shape of ``x``.

    ``keepdims`` has no effect: no dimension is reduced.

    Constant values have no spread: the result is NaN, with a warning.
    """
    from ._real import _nan_without_spread  # _real imports this module

    dim = _normalize_axis(axis, dim)
    x = _wide(x)
    if _is_torch_tensor(x):
        torch = _get_torch_backend()

        _mean = torch.nanmean(x, dim=dim, keepdim=True)
        _std = _nan_without_spread(nanstd(x, axis=dim, keepdims=True), _fill_nan(x, 0), dim)
        return (x - _mean) / _std
    else:
        x = np.asarray(x)
        _mean = np.nanmean(x, axis=dim, keepdims=True)
        _std = np.nanstd(x, axis=dim, keepdims=True)
        _std = _nan_without_spread(_std, np.where(np.isnan(x), 0.0, x), dim)
        return (x - _mean) / _std


def nankurtosis(x, axis=-1, dim=None, batch_size=None, keepdims=False):
    """Compute excess kurtosis ignoring NaN values."""
    dim = _normalize_axis(axis, dim)
    zscores = nanzscore(x, axis=dim, keepdims=True)
    if _is_torch_tensor(x):
        torch = _get_torch_backend()

        return torch.nanmean(torch.pow(zscores, 4.0), dim=dim, keepdim=keepdims) - 3.0
    return np.nanmean(np.power(zscores, 4.0), axis=dim, keepdims=keepdims) - 3.0


def nanskewness(x, axis=-1, dim=None, batch_size=None, keepdims=False):
    """Compute skewness ignoring NaN values."""
    dim = _normalize_axis(axis, dim)
    zscores = nanzscore(x, axis=dim, keepdims=True)
    if _is_torch_tensor(x):
        torch = _get_torch_backend()

        return torch.nanmean(torch.pow(zscores, 3.0), dim=dim, keepdim=keepdims)
    return np.nanmean(np.power(zscores, 3.0), axis=dim, keepdims=keepdims)


def _wide(x, integers=True):
    """Integers, booleans and narrow floats as float64: products and sums run over.

    A NumPy array of single precision is converted as well as one of half precision:
    down the rows of a table NumPy adds one value after the other in the type of the
    input, and 2 000 000 values around 100 had a mean of 98.68. A float32 tensor of
    Torch stays as it is: its mean and std were measured right at 10 000 000 rows.

    ``integers=False`` leaves integers and booleans as they are: NumPy and Torch add
    them up in 64 bits, and their sum stays an integer.
    """
    if _is_torch_tensor(x):
        torch = _get_torch_backend()
        whole = not (x.is_floating_point() or x.is_complex())
        half = x.dtype in (torch.float16, torch.bfloat16)
        return x.to(torch.float64) if half or (whole and integers) else x
    x = np.asarray(x)
    whole = x.dtype.kind in "iub"
    narrow = x.dtype.kind == "f" and x.dtype.itemsize < 8
    return x.astype(float) if narrow or (whole and integers) else x


def _last_first(dim, ndim):
    """The axes of *dim* counted from the front, the last first.

    Reduced one by one in this order, no axis has moved when its turn comes. Sorting
    the numbers as given does that for positive ones alone: ``(-2, -1)`` came out as
    ``-1, -2``, and the second pass met an axis that had moved. An axis the tensor
    does not have keeps its number, so that Torch refuses it.
    """
    axes = [d + ndim if -ndim <= d < 0 else d for d in dim]
    if len(set(axes)) != len(axes):
        raise ValueError(f"an axis is named twice in {tuple(dim)}")
    return sorted(axes, reverse=True)


def nanprod(x, axis=-1, dim=None, batch_size=None, keepdims=False):
    """Compute product ignoring NaN values (treated as 1). Integers give a float."""
    dim = _normalize_axis(axis, dim)
    x = _wide(x)
    if _is_torch_tensor(x):
        if isinstance(dim, (tuple, list)):
            for d in _last_first(dim, x.ndim):
                x = _fill_nan(x, 1).prod(dim=d, keepdim=keepdims)
            return x
        if dim is None:
            whole = _fill_nan(x, 1).prod()
            return whole.reshape((1,) * x.ndim) if keepdims else whole
        return _fill_nan(x, 1).prod(dim=dim, keepdim=keepdims)
    else:
        return np.nanprod(x, axis=dim, keepdims=keepdims)


def nancumprod(x, axis=-1, dim=None, batch_size=None, keepdims=False):
    """Compute cumulative product ignoring NaN values. Integers give floats."""
    dim = _normalize_axis(axis, dim)
    if isinstance(dim, (tuple, list)):
        raise ValueError("cumprod does not support multiple dimensions")
    x = _wide(x)
    if _is_torch_tensor(x):
        x = _fill_nan(x, 1)
        return x.flatten().cumprod(dim=0) if dim is None else x.cumprod(dim=dim)
    return np.nancumprod(x, axis=dim)


def nancumsum(x, axis=-1, dim=None, batch_size=None, keepdims=False):
    """Compute cumulative sum ignoring NaN values."""
    dim = _normalize_axis(axis, dim)
    x = _wide(x, integers=False)
    if isinstance(dim, (tuple, list)):
        raise ValueError("cumsum does not support multiple dimensions")
    if _is_torch_tensor(x):
        x = _fill_nan(x, 0)
        return x.flatten().cumsum(dim=0) if dim is None else x.cumsum(dim=dim)
    return np.nancumsum(np.asarray(x), axis=dim)


def _one_dimension(dim, name):
    """The dimension; over several there is no single position along an axis."""
    if isinstance(dim, (tuple, list)):
        if len(dim) != 1:
            raise ValueError(f"{name} works along one dimension, got {tuple(dim)}")
        return dim[0]
    return dim


def nanargmin(x, axis=-1, dim=None, batch_size=None, keepdims=False):
    """Compute argmin ignoring NaN values, along one dimension.

    Nothing but NaN along it raises ``ValueError``, for an array and a tensor.
    """
    dim = _one_dimension(_normalize_axis(axis, dim), "nanargmin")
    if _is_torch_tensor(x):
        if _only_nan(x, dim, keepdims).any():
            raise ValueError("All-NaN slice encountered")  # as NumPy
        return _fill_nan(x, np.inf).argmin(dim=dim, keepdim=keepdims)
    else:
        x = np.asarray(x)
        return (
            np.nanargmin(x, axis=dim, keepdims=keepdims)
            if keepdims
            else np.nanargmin(x, axis=dim)
        )


def nanargmax(x, axis=-1, dim=None, batch_size=None, keepdims=False):
    """Compute argmax ignoring NaN values, along one dimension.

    Nothing but NaN along it raises ``ValueError``, for an array and a tensor.
    """
    dim = _one_dimension(_normalize_axis(axis, dim), "nanargmax")
    if _is_torch_tensor(x):
        if _only_nan(x, dim, keepdims).any():
            raise ValueError("All-NaN slice encountered")  # as NumPy
        return _fill_nan(x, -np.inf).argmax(dim=dim, keepdim=keepdims)
    else:
        x = np.asarray(x)
        return (
            np.nanargmax(x, axis=dim, keepdims=keepdims)
            if keepdims
            else np.nanargmax(x, axis=dim)
        )


def nanquantile(x, q, axis=-1, dim=None, batch_size=None, keepdims=False):
    """Compute quantile ignoring NaN values.

    Parameters
    ----------
    x : array-like
        Input data
    q : float
        Quantile to compute (0-100)
    """
    dim = _normalize_axis(axis, dim)
    x = _wide(x)

    if _is_torch_tensor(x):
        torch = _get_torch_backend()

        if isinstance(dim, (tuple, list)):
            dims = [d % x.ndim for d in dim]
            kept = [d for d in range(x.ndim) if d not in dims]
            flat = x.permute(*kept, *dims).flatten(start_dim=len(kept))
            result = torch.nanquantile(flat, q / 100, dim=-1)
            if keepdims:
                shape = [1 if d in dims else n for d, n in enumerate(x.shape)]
                result = result.reshape(shape)
            return result
        return torch.nanquantile(x, q / 100, dim=dim, keepdim=keepdims)
    else:
        x = np.asarray(x)
        return np.nanquantile(x, q / 100, axis=dim, keepdims=keepdims)


def nanq25(x, axis=-1, dim=None, batch_size=None, keepdims=False):
    """Compute 25th percentile ignoring NaN values."""
    return nanquantile(x, 25, axis=axis, dim=dim, keepdims=keepdims)


def nanq50(x, axis=-1, dim=None, batch_size=None, keepdims=False):
    """Compute 50th percentile (median) ignoring NaN values."""
    return nanquantile(x, 50, axis=axis, dim=dim, keepdims=keepdims)


def nanq75(x, axis=-1, dim=None, batch_size=None, keepdims=False):
    """Compute 75th percentile ignoring NaN values."""
    return nanquantile(x, 75, axis=axis, dim=dim, keepdims=keepdims)


def nancount(x, axis=-1, dim=None, batch_size=None, keepdims=False):
    """Count non-NaN values along specified dimensions."""
    dim = _normalize_axis(axis, dim)
    if _is_torch_tensor(x):
        torch = _get_torch_backend()

        mask = ~torch.isnan(x)
        if isinstance(dim, (tuple, list)):
            for d in _last_first(dim, mask.ndim):
                mask = mask.sum(dim=d, keepdim=keepdims)
            return mask
        return mask.sum(dim=dim, keepdim=keepdims)
    else:
        x = np.asarray(x)
        mask = ~np.isnan(x)
        return np.sum(mask, axis=dim, keepdims=keepdims)


# EOF
