#!/usr/bin/env python3
# File: src/scitex_stats/correct/_correct_pvalues.py

"""Method-dispatched multiple-comparison correction of a p-value list."""

from __future__ import annotations

from typing import Sequence

import numpy as np
from pandas import NA

from scitex_stats._schema import _to_native

from ._adjust import METHODS as _METHODS  # noqa: F401 - earlier name
from ._adjust import adjust_pvalues, check_alpha, is_below, resolve_method

__all__ = ["correct_pvalues"]


def correct_pvalues(
    pvalues: Sequence[float | None],
    method: str = "fdr_bh",
    alpha: float = 0.05,
) -> dict:
    """Correct `pvalues` for multiple comparisons with one named method.

    Parameters
    ----------
    pvalues
        Raw p-values, one per test. A missing value (None, NaN or pandas.NA) returns
        an adjusted NaN, is not rejected and does not count as a test.
        One outside 0 to 1 raises
        ``ValueError``.
    method
        ``"bonferroni"``, ``"holm"``, ``"sidak"``, ``"fdr_bh"`` (or ``"bh"``)
        or ``"fdr_by"`` (or ``"by"``). Any other name raises ``ValueError``.
    alpha
        Family-wise (or false-discovery) level for ``reject_null``, 0 to 1.

    Returns
    -------
    dict
        Python values: ``method`` (the canonical name), ``alpha``,
        ``original_pvalues``, ``corrected_pvalues``, ``reject_null``,
        ``n_significant``, ``n_tests`` (the p-values corrected for).
        pandas.NA appears as None in the original values. Missing corrected
        p-values remain NaN.
    """
    method = resolve_method(method)
    check_alpha(alpha)
    pvalues = [None if p is NA else p for p in pvalues]
    corrected = adjust_pvalues(pvalues, method)
    # Strict, as everywhere in the package: significant means p < alpha.
    reject = np.array([is_below(p, alpha) for p in corrected], dtype=bool)
    return {
        "method": method,
        "alpha": _to_native(alpha),
        "original_pvalues": _to_native(pvalues),
        "corrected_pvalues": corrected.tolist(),
        "reject_null": reject.tolist(),
        "n_significant": int(reject.sum()),
        "n_tests": int(np.sum(~np.isnan(corrected))),
    }


def _correct_without_statsmodels(pvalues, method: str, alpha: float) -> dict:
    """Earlier name of the NumPy path, which is the only one now."""
    return correct_pvalues(pvalues, method, alpha)


# EOF
