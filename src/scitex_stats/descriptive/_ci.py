#!/usr/bin/env python3
# Timestamp: 2026-01-26
# File: scitex_stats/descriptive/_ci.py

"""Confidence interval computation."""

import numpy as np


def ci(xx, axis=None):
    """Half-width of an approximate 95% confidence interval of the mean.

    CI = 1.96 * std / sqrt(n), with the population standard deviation (ddof=0)
    and the normal quantile: for small samples it is narrower than the t interval
    (for 1, 2, 3: 0.92 instead of 2.48). NaN values are left out.

    Parameters
    ----------
    xx : array-like
        Input data array
    axis : int or tuple of int, optional
        Axis along which to compute CI (default: None, compute over entire array)

    Returns
    -------
    float or array
        The half-width, one per position left by `axis`

    Example
    -------
    >>> import numpy as np
    >>> data = np.array([1, 2, 3, 4, 5])
    >>> ci(data)
    1.2389...
    """
    xx = np.asarray(xx, dtype=float)
    return 1.96 * np.nanstd(xx, axis=axis) / np.sqrt(np.sum(~np.isnan(xx), axis=axis))


# EOF
