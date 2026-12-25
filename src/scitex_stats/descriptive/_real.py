#!/usr/bin/env python3
# Timestamp: "2025-12-27 (refactored)"
# File: scitex/stats/descriptive/_real.py
"""
Descriptive statistics for real-valued data.

Uses Torch for tensor inputs and NumPy otherwise. API discovery and NumPy
operations do not initialize the optional tensor engine.
"""

from __future__ import annotations

import os

import numpy as np

from scitex_stats._logging import getLogger
from scitex_stats._utils._no_spread import RELATIVE_TOLERANCE

from ._backend import get_torch_backend as _get_torch_backend
from ._backend import is_torch_tensor as _is_torch_tensor
from ._nan import _wide

logger = getLogger(__name__)

__FILE__ = __file__
__DIR__ = os.path.dirname(__FILE__)


def _normalize_axis(axis, dim):
    """Normalize axis/dim parameter."""
    return dim if dim is not None else axis


# =============================================================================
# Core Functions - Use torch when input is tensor, numpy otherwise
# =============================================================================


def mean(x, axis=-1, dim=None, keepdims=False):
    """Compute mean along specified axis.

    Parameters
    ----------
    x : array-like
        Input data (numpy array or torch tensor)
    axis : int, default=-1
        Axis along which to compute (deprecated, use dim)
    dim : int or tuple, optional
        Dimension(s) along which to compute
    keepdims : bool, default=False
        Keep reduced dimensions

    Returns
    -------
    ndarray or Tensor
        Mean values; float64 for integers, booleans, half precision and,
        in a NumPy array, single precision
    """
    dim = _normalize_axis(axis, dim)
    x = _wide(x)
    if _is_torch_tensor(x):
        return x.mean(dim=dim, keepdim=keepdims)
    return np.mean(np.asarray(x), axis=dim, keepdims=keepdims)


def std(x, axis=-1, dim=None, keepdims=False):
    """Compute standard deviation along specified axis.

    A NumPy array is divided by n, a Torch tensor by n - 1 (the default of each
    library), so the two differ for the same data: by the factor sqrt(n / (n - 1)). Do not mix them in one
    analysis.
    """
    dim = _normalize_axis(axis, dim)
    x = _wide(x)
    if _is_torch_tensor(x):
        return x.std(dim=dim, keepdim=keepdims)
    return np.std(np.asarray(x), axis=dim, keepdims=keepdims)


def var(x, axis=-1, dim=None, keepdims=False):
    """Compute variance along specified axis.

    A NumPy array is divided by n, a Torch tensor by n - 1 (the default of each
    library), so the two differ for the same data: by the factor n / (n - 1). Do not mix them in one
    analysis.
    """
    dim = _normalize_axis(axis, dim)
    x = _wide(x)
    if _is_torch_tensor(x):
        return x.var(dim=dim, keepdim=keepdims)
    return np.var(np.asarray(x), axis=dim, keepdims=keepdims)


def _nan_without_spread(spread, x, dim):
    """``spread`` (dimensions kept) with NaN where it is only the rounding noise of ``x``.

    The standard deviation of [0.1, 0.1, 0.1] is 1.4e-17, not 0. A tensor of single
    precision has coarser noise, so its tolerance is a few steps of its own type.
    """
    if _is_torch_tensor(x):
        torch = _get_torch_backend()
        if x.numel() == 0:
            return spread
        tolerance = max(RELATIVE_TOLERANCE, 4 * torch.finfo(x.dtype).eps)
        size = x.abs().amax(dim=() if dim is None else dim, keepdim=True)
        none = spread <= tolerance * size
        found = bool(none.any())
        spread = torch.where(none, torch.full_like(spread, float("nan")), spread)
    else:
        size = np.max(np.abs(x), axis=dim, keepdims=True, initial=0.0)
        none = spread <= RELATIVE_TOLERANCE * size
        found = bool(np.any(none))
        spread = np.where(none, np.nan, spread)
    if found:
        logger.warning(
            "constant values have no spread: their z-scores, skewness and kurtosis "
            "are undefined (NaN)"
        )
    return spread


def zscore(x, axis=-1, dim=None, keepdims=True):
    """Compute z-scores along specified axis.

    A NumPy array is divided by n, a Torch tensor by n - 1 (the default of each
    library), so the two differ for the same data: the z-scores of a tensor
    are smaller by the factor sqrt((n - 1) / n). Do not mix them in one
    analysis.

    Constant values have no spread: the result is NaN, with a warning.
    """
    dim = _normalize_axis(axis, dim)
    x = _wide(x)
    if _is_torch_tensor(x):
        _mean = x.mean(dim=dim, keepdim=True)
        _std = _nan_without_spread(x.std(dim=dim, keepdim=True), x, dim)
        zscores = (x - _mean) / _std
        return zscores if keepdims else zscores.squeeze(dim)
    else:
        x = np.asarray(x)
        _mean = np.mean(x, axis=dim, keepdims=True)
        _std = _nan_without_spread(np.std(x, axis=dim, keepdims=True), x, dim)
        zscores = (x - _mean) / _std
        if not keepdims and dim is not None:
            zscores = np.squeeze(zscores, axis=dim)
        return zscores


def skewness(x, axis=-1, dim=None, keepdims=False):
    """Compute skewness along specified axis.

    A NumPy array is divided by n, a Torch tensor by n - 1 (the default of each
    library), so the two differ for the same data: the skewness of a tensor
    is smaller by the factor ((n - 1) / n)**1.5. Do not mix them in one
    analysis.
    """
    dim = _normalize_axis(axis, dim)
    zscores = zscore(x, dim=dim, keepdims=True)
    if _is_torch_tensor(x):
        torch = _get_torch_backend()

        return torch.mean(torch.pow(zscores, 3.0), dim=dim, keepdim=keepdims)
    return np.mean(np.power(zscores, 3.0), axis=dim, keepdims=keepdims)


def kurtosis(x, axis=-1, dim=None, keepdims=False):
    """Compute excess kurtosis along specified axis.

    It is made from `zscore`, which divides by n for a NumPy array and by n - 1 for a
    Torch tensor: kurtosis + 3 of a tensor is smaller by the factor ((n - 1) / n)**2.
    Do not mix them in one analysis.
    """
    dim = _normalize_axis(axis, dim)
    zscores = zscore(x, dim=dim, keepdims=True)
    if _is_torch_tensor(x):
        torch = _get_torch_backend()

        return torch.mean(torch.pow(zscores, 4.0), dim=dim, keepdim=keepdims) - 3.0
    return np.mean(np.power(zscores, 4.0), axis=dim, keepdims=keepdims) - 3.0


def quantile(x, q, axis=-1, dim=None, keepdims=False):
    """Compute quantile along specified axis.

    Parameters
    ----------
    x : array-like
        Input data
    q : float
        Quantile to compute (0-100)
    axis : int, default=-1
        Axis along which to compute
    dim : int or tuple, optional
        Dimension(s) along which to compute; over several, the quantile of
        all their values together
    keepdims : bool, default=False
        Keep reduced dimensions

    Returns
    -------
    ndarray or Tensor
        Quantile values
    """
    dim = _normalize_axis(axis, dim)
    x = _wide(x)

    if _is_torch_tensor(x):
        torch = _get_torch_backend()

        if isinstance(dim, (tuple, list)):
            dims = [d % x.ndim for d in dim]
            kept = [d for d in range(x.ndim) if d not in dims]
            flat = x.permute(*kept, *dims).flatten(start_dim=len(kept))
            result = torch.quantile(flat, q / 100, dim=-1)
            if keepdims:
                result = result.reshape([1 if d in dims else n for d, n in enumerate(x.shape)])
            return result
        return torch.quantile(x, q / 100, dim=dim, keepdim=keepdims)
    else:
        x = np.asarray(x)
        if isinstance(dim, list):
            dim = tuple(dim)
        return np.quantile(x, q / 100, axis=dim, keepdims=keepdims)


def q25(x, axis=-1, dim=None, keepdims=False):
    """Compute 25th percentile."""
    return quantile(x, 25, axis=axis, dim=dim, keepdims=keepdims)


def q50(x, axis=-1, dim=None, keepdims=False):
    """Compute 50th percentile (median)."""
    return quantile(x, 50, axis=axis, dim=dim, keepdims=keepdims)


def q75(x, axis=-1, dim=None, keepdims=False):
    """Compute 75th percentile."""
    return quantile(x, 75, axis=axis, dim=dim, keepdims=keepdims)


# EOF
