#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Timestamp: "2025-10-01 21:00:01 (ywatanabe)"
# File: scitex_stats/correct/_correct_holm.py
# ----------------------------------------
from __future__ import annotations

import os

__FILE__ = __file__
__DIR__ = os.path.dirname(__FILE__)
# ----------------------------------------

"""
Functionalities:
  - Perform Holm-Bonferroni correction for multiple comparisons
  - More powerful than standard Bonferroni while controlling FWER
  - Sequential rejection procedure
  - Support dict, list, or DataFrame inputs

Dependencies:
  - packages: numpy, pandas

IO:
  - input: Test results (dict, list of dicts, or DataFrame)
  - output: Corrected results with adjusted p-values
"""

"""Imports"""
from typing import Dict, List, Optional, Union

import matplotlib
import matplotlib.axes
import numpy as np
import pandas as pd

from scitex_stats._logging import getLogger
from scitex_stats._utils._apa._numbers import format_alpha, format_p_text  # noqa: E402

logger = getLogger(__name__)

"""Functions"""


def correct_holm(
    results: Union[Dict, List[Dict], pd.DataFrame],
    alpha: float = 0.05,
    verbose: bool = True,
    plot: bool = False,
    ax: Optional[matplotlib.axes.Axes] = None,
) -> Union[List[Dict], pd.DataFrame]:
    """
    Apply Holm-Bonferroni correction for multiple comparisons.

    Parameters
    ----------
    results : dict, list of dicts, or DataFrame
        Statistical test results containing 'pvalue' field
    alpha : float, default 0.05
        Family-wise error rate (FWER)
    verbose : bool, default True
        Whether to log progress information
    plot : bool, default False
        Whether to generate visualization
    ax : matplotlib.axes.Axes, optional
        Axes object to plot on. If None and plot=True, creates new figure.
        If provided, automatically enables plotting.

    Returns
    -------
    corrected_results : list of dicts or DataFrame
        Results with added fields:
        - n_tests: number of observed tests in the correction. A single warning
          counts any missing p-values, whose rows keep their original positions.
        - pvalue_adjusted: Adjusted p-value
        - alpha_adjusted: Adjusted alpha threshold (for reference)
        - rejected: Whether null hypothesis is rejected after correction
        - significant: the same as ``rejected``
        - pstars, stars: Significance stars (using adjusted p-value)
        - correction_method: Name of the correction
        The texts of a result (``formatted``, ``apa``, ``plot_spec``) are written
        again with the adjusted p-value.

    Notes
    -----
    The Holm-Bonferroni method (Holm, 1979) is a sequentially rejective
    multiple testing procedure that controls the family-wise error rate (FWER).
    It is uniformly more powerful than the standard Bonferroni correction.
    A missing p-value (NaN) stays NaN, is not rejected and is not counted in m.

    **Procedure**:
    1. Order p-values from smallest to largest: p₁ ≤ p₂ ≤ ... ≤ pₘ
    2. For each i = 1, 2, ..., m:
       - Compare pᵢ with α/(m - i + 1)
       - Reject H₀ᵢ if pᵢ < α/(m - i + 1)  (strict, as "p < α")
       - Stop at the first i where pᵢ ≥ α/(m - i + 1)
       - Reject all H₀₁, ..., H₀ᵢ₋₁; accept all others

    **Adjusted p-values**:
    For reporting, adjusted p-values are computed as:

    .. math::
        \\tilde{p}_i = \\max_{j \\leq i} \\{(m - j + 1) p_j\\}

    Ensuring monotonicity: p̃₁ ≤ p̃₂ ≤ ... ≤ p̃ₘ

    **Advantages over Bonferroni**:
    - More powerful (detects more true positives)
    - Still controls FWER at level α
    - Simple step-down procedure
    - No independence assumption required

    **When to use**:
    - Multiple pairwise comparisons (e.g., post-hoc tests after ANOVA)
    - Want stronger control than FDR but more power than Bonferroni
    - Number of tests is moderate (m < 100)

    **Comparison with other methods**:
    - **Bonferroni**: More conservative, less powerful
    - **FDR (Benjamini-Hochberg)**: More powerful, controls different error rate
    - **Šidák**: Similar to Bonferroni, assumes independence

    References
    ----------
    .. [1] Holm, S. (1979). "A simple sequentially rejective multiple test
           procedure". Scandinavian Journal of Statistics, 6(2), 65-70.
    .. [2] Aickin, M., & Gensler, H. (1996). "Adjusting for multiple testing
           when reporting research results: the Bonferroni vs Holm methods".
           American Journal of Public Health, 86(5), 726-728.

    Examples
    --------
    >>> # Single test result
    >>> result = {'pvalue': 0.01, 'test_method': 'test'}
    >>> corrected = correct_holm(result)
    >>> corrected[0]['pvalue_adjusted']
    0.01

    >>> # Multiple tests
    >>> results = [
    ...     {'pvalue': 0.001, 'test_method': 't-test'},
    ...     {'pvalue': 0.04, 'test_method': 't-test'},
    ...     {'pvalue': 0.03, 'test_method': 't-test'}
    ... ]
    >>> corrected = correct_holm(results, alpha=0.05)
    >>> [r['rejected'] for r in corrected]
    [True, False, True]

    >>> # As DataFrame
    >>> import pandas as pd
    >>> df = pd.DataFrame(results)
    >>> df_corrected = correct_holm(df)
    """
    from scitex_stats._utils._formatters import p2stars
    from scitex_stats._utils._normalizers import force_dataframe

    from ._adjust import adjust_pvalues, ascending_ranks, check_alpha, is_below, observed_family, settled
    from ._lines import refreshed_lines

    check_alpha(alpha)

    if verbose:
        logger.info("Applying Holm-Bonferroni correction")

    # Convert to list of dicts if needed
    index = results.index if isinstance(results, pd.DataFrame) else None

    if isinstance(results, dict):
        results = [results]
    elif isinstance(results, pd.DataFrame):
        results = results.to_dict("records")

    # Extract p-values
    if not results:
        raise ValueError("Empty results provided")

    if "pvalue" not in results[0]:
        raise ValueError("Results must contain 'pvalue' field")

    pvalues = [r["pvalue"] for r in results]
    adjusted = adjust_pvalues(pvalues, "holm")
    ranks = ascending_ranks(pvalues)
    m = observed_family(ranks)
    if verbose:
        logger.info(f"Number of tests: {m}, alpha: {alpha}")

    corrected_results = []
    for result, p_adj, rank in zip(results, adjusted, ranks):
        corrected = result.copy()
        corrected["n_tests"] = m
        corrected["pvalue_adjusted"] = float(p_adj)
        corrected["alpha"] = alpha
        corrected["alpha_adjusted"] = float(alpha / (m - rank + 1))  # For reference
        corrected["rejected"] = is_below(p_adj, alpha)
        corrected["significant"] = corrected["rejected"]
        corrected["pstars"] = corrected["stars"] = p2stars(settled(p_adj))
        corrected["correction_method"] = "holm"
        corrected.update(refreshed_lines(result, corrected))
        corrected_results.append(corrected)

    # Log results summary
    if verbose:
        rejections = sum(r["rejected"] for r in corrected_results)
        logger.info(f"Holm correction complete: {rejections}/{m} hypotheses rejected")
        if m:
            logger.info(f"Adjusted alpha range: {alpha / m:.6f} to {alpha:.6f}")

        # Log detailed results if not too many tests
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
                    f"{format_p_text(r['pvalue'])} → {format_p_text(r['pvalue_adjusted'], 'p_adj')}, "
                    f"rejected = {r['rejected']}"
                )

    # Auto-enable plotting if ax is provided
    if ax is not None:
        plot = True

    # Generate plot if requested
    if plot:
        if ax is None:
            import matplotlib.pyplot as plt

            fig, ax = plt.subplots(figsize=(10, 6))
        _plot_holm(corrected_results, alpha, m, ax)

    # Convert to DataFrame if input was DataFrame
    if index is not None:
        return force_dataframe(corrected_results).set_axis(index)

    return corrected_results


def _plot_holm(corrected_results, alpha, m, ax):
    """Create visualization for Holm correction on given axes."""
    row_count = len(corrected_results)
    x = np.arange(row_count)
    pvalues = np.asarray([r["pvalue"] for r in corrected_results], dtype=float)
    pvalues_adj = [r["pvalue_adjusted"] for r in corrected_results]

    # Plot original and adjusted p-values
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

    # Connect original to adjusted with lines
    for i in x:
        ax.plot(
            [i, i],
            [pvalues[i], pvalues_adj[i]],
            "k-",
            alpha=0.3,
            linewidth=0.5,
        )

    # Add significance thresholds
    ax.axhline(
        alpha,
        color="red",
        linestyle="--",
        linewidth=2,
        alpha=0.5,
        label=f"α = {alpha}",
    )
    if m:
        alpha_min = alpha / m
        ax.axhline(
            alpha_min,
            color="orange",
            linestyle="--",
            linewidth=2,
            alpha=0.5,
            label=f"α_min = {format_alpha(alpha_min)}",
        )

    # Formatting
    ax.set_xlabel("Test Index")
    ax.set_ylabel("P-value")
    rejections = sum(r["rejected"] for r in corrected_results)
    ax.set_title(f"Holm Correction (m={m} tests)\n{rejections}/{m} hypotheses rejected")
    ax.set_yscale("log" if alpha > 0 or np.any(pvalues > 0) else "linear")
    ax.grid(True, alpha=0.3)
    ax.legend()

    # Set x-axis labels if there are comparison names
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


# Demo lives in _demo_correct_holm.py.

# EOF
