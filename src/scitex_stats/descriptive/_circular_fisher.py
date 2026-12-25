#!/usr/bin/env python3
# File: src/scitex_stats/descriptive/_circular_fisher.py

r"""Fisher's sample circular skewness and kurtosis.

Both are built from the first two trigonometric moments: :math:`\bar R_p` is the
mean resultant length and :math:`T_p` the direction of the p-th one. They do not
depend on the origin of the angles, unlike ``circular_skewness`` and
``circular_kurtosis`` in :mod:`._circular`.

Source: N. I. Fisher (1993), Statistical Analysis of Circular Data, Cambridge
University Press; formulas as printed in NCSS Statistical Software, chapter 230
"Circular Data Analysis", pages 230-2 and 230-3, and as coded in the CircStat
toolbox (circ_skewness.m, "formula 2.29").
"""

from __future__ import annotations

import numpy as np

from ._backend import get_torch_backend as _get_torch_backend
from ._backend import is_torch_tensor as _is_torch_tensor
from ._circular import _check_angle_units, _ensure_more_than_2d, _without_reduced
from ._nan import _normalize_axis, _wide


def _moments(angles, values, axis, dim):
    """(module, dim, R1, R2, T2 - 2 T1), reduced dimensions kept.

    T2 - 2 T1 stays the same when all angles are rotated by one amount.
    """
    _ensure_more_than_2d(angles)
    _check_angle_units(angles)
    dim = _normalize_axis(axis, dim)
    if _is_torch_tensor(angles):
        lib, keep = _get_torch_backend(), {"dim": dim, "keepdim": True}
    else:
        lib, keep = np, {"axis": dim, "keepdims": True}
        angles, values = _wide(angles), _wide(values)
    assert angles.shape == values.shape, (
        f"angles shape {angles.shape} must match values shape {values.shape}"
    )
    total = lib.sum(values, **keep)
    c1 = lib.sum(values * lib.cos(angles), **keep) / total
    s1 = lib.sum(values * lib.sin(angles), **keep) / total
    c2 = lib.sum(values * lib.cos(2 * angles), **keep) / total
    s2 = lib.sum(values * lib.sin(2 * angles), **keep) / total
    r1, r2 = lib.sqrt(c1**2 + s1**2), lib.sqrt(c2**2 + s2**2)
    return lib, dim, r1, r2, lib.arctan2(s2, c2) - 2 * lib.arctan2(s1, c1)


def circular_skewness_fisher(
    angles,
    values,
    axis: int = -1,
    dim: int = None,
    batch_size: int = None,
    keepdims: bool = False,
):
    r"""Fisher's sample circular skewness.

    .. math::
        s = \frac{\bar R_2 \sin(T_2 - 2 T_1)}{(1 - \bar R_1)^{3/2}}

    Near zero for a symmetric unimodal sample; the same whatever the origin of
    the angles.

    Parameters
    ----------
    angles : array-like
        Input angles in radians with batch dimension as first axis
    values : array-like
        Weight of each angle, e.g. histogram counts (must match angles shape);
        ones for a plain sample
    axis : int, default=-1
        Axis along which to compute (deprecated, use dim)
    dim : int or tuple of int, optional
        Dimension(s) along which to compute
    batch_size : int, optional
        Currently unused
    keepdims : bool, default=False
        Whether to keep reduced dimensions

    Returns
    -------
    ndarray or Tensor
        Fisher's circular skewness

    References
    ----------
    Fisher, N. I. (1993). Statistical Analysis of Circular Data. Cambridge
    University Press. Formula as printed in NCSS, chapter 230, page 230-2.
    """
    lib, dim, r1, r2, turn = _moments(angles, values, axis, dim)
    skewness = r2 * lib.sin(turn) / (1 - r1) ** (3 / 2)
    return skewness if keepdims else _without_reduced(skewness, dim)


def circular_kurtosis_fisher(
    angles,
    values,
    axis: int = -1,
    dim: int = None,
    batch_size: int = None,
    keepdims: bool = False,
):
    r"""Fisher's sample circular kurtosis.

    .. math::
        k = \frac{\bar R_2 \cos(T_2 - 2 T_1) - \bar R_1^4}{(1 - \bar R_1)^2}

    The same whatever the origin of the angles.

    Parameters
    ----------
    angles : array-like
        Input angles in radians with batch dimension as first axis
    values : array-like
        Weight of each angle, e.g. histogram counts (must match angles shape);
        ones for a plain sample
    axis : int, default=-1
        Axis along which to compute (deprecated, use dim)
    dim : int or tuple of int, optional
        Dimension(s) along which to compute
    batch_size : int, optional
        Currently unused
    keepdims : bool, default=False
        Whether to keep reduced dimensions

    Returns
    -------
    ndarray or Tensor
        Fisher's circular kurtosis

    References
    ----------
    Fisher, N. I. (1993). Statistical Analysis of Circular Data. Cambridge
    University Press. Formula as printed in NCSS, chapter 230, page 230-3.
    """
    lib, dim, r1, r2, turn = _moments(angles, values, axis, dim)
    kurtosis = (r2 * lib.cos(turn) - r1**4) / (1 - r1) ** 2
    return kurtosis if keepdims else _without_reduced(kurtosis, dim)


# EOF
