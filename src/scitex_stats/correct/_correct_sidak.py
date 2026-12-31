#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Timestamp: "2025-10-01 20:29:45 (ywatanabe)"
# File: scitex_stats/correct/_correct_sidak.py
# ----------------------------------------
from __future__ import annotations

import os

__FILE__ = __file__
__DIR__ = os.path.dirname(__FILE__)
# ----------------------------------------

"""
Functionalities:
  - Apply Šidák correction for multiple comparisons
  - Adjust p-values and significance thresholds assuming independence
  - Support both dict and DataFrame inputs
  - More powerful than Bonferroni under independence assumption

Dependencies:
  - packages: numpy, pandas

IO:
  - input: Test results with p-values (dict, list of dicts, or DataFrame)
  - output: Results with adjusted p-values and significance (same format as input)
"""

"""Imports"""
from typing import Any, Dict, List, Optional, Union

import matplotlib
import matplotlib.axes
import numpy as np
import pandas as pd

from scitex_stats._logging import getLogger
from scitex_stats._utils._apa._numbers import format_alpha, format_p_text  # noqa: E402

logger = getLogger(__name__)

"""Functions"""


def correct_sidak(
    results: Union[Dict[str, Any], List[Dict[str, Any]], pd.DataFrame],
    alpha: float = 0.05,
    return_as: str = None,
    verbose: bool = True,
    plot: bool = False,
    ax: Optional[matplotlib.axes.Axes] = None,
) -> Union[Dict[str, Any], List[Dict[str, Any]], pd.DataFrame]:
    """
    Apply Šidák correction for multiple comparisons.

    Parameters
    ----------
    results : dict, list of dict, or DataFrame
        Test results containing 'pvalue' field(s)
    alpha : float, default 0.05
        Family-wise error rate (FWER) to control
    return_as : {'dict', 'dataframe', None}, optional
        Force specific return format. If None, matches input format.
    verbose : bool, default True
        Whether to log progress information
    plot : bool, default False
        Whether to generate visualization
    ax : matplotlib.axes.Axes, optional
        Axes object to plot on. If None and plot=True, creates new figure.
        If provided, automatically enables plotting.

    Returns
    -------
    results : dict, list of dict, or DataFrame
        Results with added fields:
        - pvalue_adjusted: Šidák-adjusted p-value
        - alpha_adjusted: Šidák-adjusted alpha threshold
        - rejected: Whether null hypothesis is rejected (using adjusted values)
        - significant: the same as ``rejected``
        - pstars, stars: Significance stars (using adjusted p-value)
        - correction_method: Name of the correction
        The texts of a result (``formatted``, ``apa``, ``plot_spec``) are written
        again with the adjusted p-value.

    Notes
    -----
    The Šidák correction is less conservative than Bonferroni and assumes
    independence between tests. It controls the family-wise error rate (FWER).
    A missing p-value (NaN) stays NaN, is not rejected and is not counted in m.

    For m tests with family-wise error rate α:

    .. math::
        \\alpha_{adj} = 1 - (1 - \\alpha)^{1/m}

    .. math::
        p_{adj,i} = 1 - (1 - p_i)^m

    See Also
    --------
    correct_bonferroni : More conservative alternative
    correct_holm : Sequential Bonferroni method
    correct_fdr : FDR control (less conservative)

    References
    ----------
    .. [1] Šidák, Z. (1967). "Rectangular Confidence Regions for the Means of
           Multivariate Normal Distributions". Journal of the American Statistical
           Association, 62(318), 626-633.
    """
    from scitex_stats._utils._formatters import p2stars

    from ._adjust import adjust_pvalues, check_alpha, is_below, settled
    from ._lines import refreshed_lines

    check_alpha(alpha)

    if verbose:
        logger.info("Applying Šidák correction")

    # Determine input format
    single_result = False
    index = results.index if isinstance(results, pd.DataFrame) else None
    if isinstance(results, dict):
        results = [results]
        single_result = True
    elif isinstance(results, pd.DataFrame):
        results_list = results.to_dict("records")
    else:
        results_list = results

    if isinstance(results, list):
        results_list = results

    # Number of tests
    adjusted = adjust_pvalues([r["pvalue"] for r in results_list], "sidak")
    m = int(np.sum(~np.isnan(adjusted)))
    if verbose:
        logger.info(f"Number of tests: {m}, alpha: {alpha}")

    # Widen low-precision inputs without narrowing long doubles.
    threshold = np.float64(0) + alpha
    if m > 1 and threshold < 1:
        threshold = -np.expm1(np.log1p(-threshold) / m)
    alpha_adj = threshold.item()

    # Apply correction to each result
    corrected_results = []
    for r, pval_adj in zip(results_list, adjusted.tolist()):
        r_copy = r.copy()
        r_copy["pvalue_adjusted"] = pval_adj
        r_copy["alpha"] = alpha
        r_copy["alpha_adjusted"] = alpha_adj
        r_copy["rejected"] = is_below(pval_adj, alpha)
        r_copy["significant"] = r_copy["rejected"]
        r_copy["pstars"] = r_copy["stars"] = p2stars(settled(pval_adj))
        r_copy["correction_method"] = "sidak"
        r_copy.update(refreshed_lines(r, r_copy))

        corrected_results.append(r_copy)

    # Log results summary
    if verbose:
        rejections = sum(r["rejected"] for r in corrected_results)
        logger.info(f"Šidák correction complete: {rejections}/{m} hypotheses rejected")
        logger.info(f"Adjusted alpha threshold: {alpha_adj:.6g}")

        if m <= 10:
            logger.info("\nDetailed results:")
            for r in corrected_results:
                comparison = ""
                if "var_x" in r and "var_y" in r:
                    comparison = f"{r['var_x']} vs {r['var_y']}: "
                elif "test_method" in r:
                    comparison = f"{r['test_method']}: "
                elif "comparison" in r:
                    comparison = f"{r['comparison']}: "

                logger.info(
                    f"  {comparison}"
                    f"{format_p_text(r['pvalue'])} → {format_p_text(r['pvalue_adjusted'], 'p_adj')} "
                    f"{r['pstars']}, rejected = {r['rejected']}"
                )

    # Auto-enable plotting if ax is provided
    if ax is not None:
        plot = True

    if plot:
        if ax is None:
            import matplotlib.pyplot as plt

            fig, ax = plt.subplots(figsize=(10, 6))
        _plot_sidak(corrected_results, alpha, alpha_adj, m, ax)

    # Format output
    if single_result:
        return corrected_results[0]

    if return_as == "dataframe" or (return_as is None and index is not None):
        return pd.DataFrame(corrected_results, index=index)

    return corrected_results


def _plot_sidak(corrected_results, alpha, alpha_adj, m, ax):
    """Create visualization for Šidák correction on given axes."""
    row_count = len(corrected_results)
    x = np.arange(row_count)
    pvalues = np.asarray([r["pvalue"] for r in corrected_results], dtype=float)
    pvalues_adj = [r["pvalue_adjusted"] for r in corrected_results]

    ax.scatter(x, pvalues, label="Original p-values", alpha=0.7, s=100, color="C0")
    ax.scatter(
        x,
        pvalues_adj,
        label="Adjusted p-values",
        alpha=0.7,
        s=100,
        color="C1",
        marker="s",
    )

    for i in x:
        ax.plot(
            [i, i],
            [pvalues[i], pvalues_adj[i]],
            "k-",
            alpha=0.3,
            linewidth=0.5,
        )

    ax.axhline(
        alpha,
        color="red",
        linestyle="--",
        linewidth=2,
        alpha=0.5,
        label=f"α = {alpha}",
    )
    ax.axhline(
        alpha_adj,
        color="orange",
        linestyle="--",
        linewidth=2,
        alpha=0.5,
        label=f"α_adj = {format_alpha(alpha_adj)}",
    )

    ax.set_xlabel("Test Index")
    ax.set_ylabel("P-value")
    rejections = sum(r["rejected"] for r in corrected_results)
    ax.set_title(
        f"Šidák Correction (m={m} tests)\n{rejections}/{m} hypotheses rejected"
    )
    ax.set_yscale("log" if alpha > 0 or np.any(pvalues > 0) else "linear")
    ax.grid(True, alpha=0.3)
    ax.legend()

    if row_count <= 20:
        labels = []
        for r in corrected_results:
            if "var_x" in r and "var_y" in r:
                labels.append(f"{r['var_x']}\nvs\n{r['var_y']}")
            elif "test_method" in r:
                labels.append(r["test_method"])
            elif "comparison" in r:
                labels.append(r["comparison"])
            else:
                labels.append(f"Test {len(labels) + 1}")
        ax.set_xticks(x)
        ax.set_xticklabels(labels, rotation=45, ha="right", fontsize=8)
    else:
        ax.set_xlim(-0.5, row_count - 0.5)
        ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
        ax.set_xlabel(f"Test Index (0-{row_count - 1})")


# Demo lives in _demo_correct_sidak.py.

# EOF
