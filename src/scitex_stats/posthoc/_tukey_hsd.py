#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Timestamp: "2025-10-01 19:30:00 (ywatanabe)"
# File: scitex_stats/posthoc/_tukey_hsd.py
# ----------------------------------------
from __future__ import annotations

import os

__FILE__ = __file__
__DIR__ = os.path.dirname(__FILE__)
# ----------------------------------------

"""
Functionalities:
  - Perform Tukey HSD (Honestly Significant Difference) post-hoc test
  - All pairwise comparisons after ANOVA
  - Control family-wise error rate
  - Assumes equal variances and balanced/unbalanced designs

Dependencies:
  - packages: numpy, pandas, scipy

IO:
  - input: Multiple groups data
  - output: Pairwise comparison results (DataFrame)
"""

"""Imports"""
from typing import List, Optional, Union

import numpy as np
import pandas as pd
from scipy import stats

from scitex_stats._utils._formatters import p2stars
from scitex_stats._utils._no_spread import NO_ERROR_VARIANCE, groups_have_no_spread, logger
from scitex_stats.posthoc._simultaneous import (
    all_pairs_critical,
    all_pairs_pvalue,
    checked_groups,
)
from scitex_stats._utils._apa._numbers import format_p_text  # noqa: E402


def studentized_range_critical(k: int, df: int, alpha: float = 0.05) -> float:
    """
    Get critical value from studentized range distribution.

    Parameters
    ----------
    k : int
        Number of groups
    df : int
        Degrees of freedom for error
    alpha : float
        Significance level

    Returns
    -------
    q_crit : float
        Critical value

    Notes
    -----
    .. versionchanged:: 1.4.0
       The exact value. Up to 1.3.0 it was Bonferroni's, which is larger.
    """
    return all_pairs_critical(k, df, alpha)


def posthoc_tukey(
    groups: List[Union[np.ndarray, pd.Series]],
    group_names: Optional[List[str]] = None,
    alpha: float = 0.05,
    return_as: str = "dataframe",
) -> Union[pd.DataFrame, List[dict]]:
    """
    Perform Tukey HSD post-hoc test for pairwise comparisons.

    Conducts all pairwise comparisons between groups after ANOVA,
    controlling the family-wise error rate.

    Parameters
    ----------
    groups : list of arrays
        List of sample arrays for each group
    group_names : list of str, optional
        Names for each group. If None, uses 'Group 1', 'Group 2', etc.
    alpha : float, default 0.05
        Family-wise error rate
    return_as : {'dataframe', 'dict'}, default 'dataframe'
        Output format

    Returns
    -------
    results : DataFrame or list of dict
        Pairwise comparison results including:
        - group_i: First group name
        - group_j: Second group name
        - mean_i: Mean of group i
        - mean_j: Mean of group j
        - mean_diff: Difference in means (i - j)
        - std_error: Standard error of difference
        - q_statistic: Studentized range statistic
        - q_critical: Critical value
        - pvalue: P-value, adjusted for all pairs
        - significant: Whether difference is significant
        - ci_lower: Lower bound of the (1 - alpha) CI
        - ci_upper: Upper bound of the (1 - alpha) CI
        - undefined: only when no group has any spread: the reason why the
          statistic, the p-value and the interval are missing

    Notes
    -----
    Tukey's Honestly Significant Difference (HSD) test is used for all
    pairwise comparisons between group means after a significant ANOVA.

    **Test Statistic (Studentized Range)**:

    .. math::
        q = \\frac{|\\bar{x}_i - \\bar{x}_j|}{\\sqrt{MS_{error}/n}}

    Where:
    - MS_error: Mean square error from ANOVA
    - n: Harmonic mean of sample sizes (for unbalanced designs)

    **Assumptions**:
    1. Independence of observations
    2. Normality within each group
    3. Homogeneity of variance across groups (same as ANOVA)

    **Advantages**:
    - Controls family-wise error rate exactly at α
    - More powerful than Bonferroni correction
    - Provides confidence intervals for differences

    **Disadvantages**:
    - Assumes equal variances (use Games-Howell if violated)
    - Less powerful than Bonferroni for small number of comparisons
    - Requires significant ANOVA first (recommended practice)

    **When to use**:
    - After significant one-way ANOVA
    - When variances are approximately equal
    - For all pairwise comparisons (not subset)

    Examples
    --------
    >>> import numpy as np
    >>> from scitex_stats.posthoc import posthoc_tukey
    >>>
    >>> # Example: Compare 4 treatment groups
    >>> rng = np.random.default_rng(42)
    >>> control = rng.normal(10, 2, 20)
    >>> treatment1 = rng.normal(12, 2, 20)
    >>> treatment2 = rng.normal(11, 2, 20)
    >>> treatment3 = rng.normal(13, 2, 20)
    >>>
    >>> results = posthoc_tukey(
    ...     [control, treatment1, treatment2, treatment3],
    ...     group_names=['Control', 'Treat1', 'Treat2', 'Treat3']
    ... )
    >>>
    >>> print(results[['group_i', 'group_j', 'mean_diff', 'pvalue', 'significant']])

    References
    ----------
    .. [1] Tukey, J. W. (1949). "Comparing individual means in the analysis
           of variance". Biometrics, 5(2), 99-114.
    .. [2] Kramer, C. Y. (1956). "Extension of multiple range tests to group
           means with unequal numbers of replications". Biometrics, 12(3),
           307-310.

    See Also
    --------
    posthoc_games_howell : For unequal variances
    posthoc_dunnett : For comparisons vs control
    correct_bonferroni : Simple but conservative alternative
    """
    # Convert to list of arrays
    groups = checked_groups(groups)

    k = len(groups)

    if k < 2:
        raise ValueError("Need at least 2 groups for pairwise comparisons")

    # Group names
    if group_names is None:
        group_names = [f"Group {i + 1}" for i in range(k)]

    if len(group_names) != k:
        raise ValueError(f"Expected {k} group names, got {len(group_names)}")

    # Compute group statistics
    n_groups = [len(g) for g in groups]
    means = [np.mean(g) for g in groups]

    # Total sample size and degrees of freedom
    N = sum(n_groups)
    df_error = N - k

    # Pooled variance (MS_error from ANOVA)
    ss_error = 0
    for g in groups:
        ss_error += np.sum((g - np.mean(g)) ** 2)

    ms_error = ss_error / df_error

    # Get critical value
    q_crit = studentized_range_critical(k, df_error, alpha)

    # Without any spread there is no error variance, so no q and no p
    undefined = None
    if groups_have_no_spread(groups):
        undefined = NO_ERROR_VARIANCE.format(test="the Tukey test", symbol="q")
        logger.warning(undefined)

    # Perform all pairwise comparisons
    results = []

    for i in range(k):
        for j in range(i + 1, k):
            n_i = n_groups[i]
            n_j = n_groups[j]
            mean_i = means[i]
            mean_j = means[j]

            # Mean difference
            mean_diff = mean_i - mean_j

            if undefined:
                results.append(
                    {
                        "group_i": group_names[i],
                        "group_j": group_names[j],
                        "n_i": n_i,
                        "n_j": n_j,
                        "mean_i": float(mean_i),
                        "mean_j": float(mean_j),
                        "mean_diff": float(mean_diff),
                        "std_error": 0.0,
                        "q_statistic": None,
                        "q_critical": float(q_crit),
                        "pvalue": None,
                        "significant": False,
                        "pstars": "",
                        "ci_lower": None,
                        "ci_upper": None,
                        "alpha": alpha,
                        "undefined": undefined,
                    }
                )
                continue

            # Standard error for unequal sample sizes (Tukey-Kramer)
            se = np.sqrt(ms_error * (1 / n_i + 1 / n_j) / 2)

            # Studentized range statistic
            q_stat = abs(mean_diff) / se

            # Studentized range distribution; the decision follows the p-value
            pvalue = all_pairs_pvalue(q_stat / np.sqrt(2), k, df_error)
            significant = pvalue < alpha

            # Confidence interval
            margin = q_crit * se
            ci_lower = mean_diff - margin
            ci_upper = mean_diff + margin

            results.append(
                {
                    "group_i": group_names[i],
                    "group_j": group_names[j],
                    "n_i": n_i,
                    "n_j": n_j,
                    "mean_i": float(mean_i),
                    "mean_j": float(mean_j),
                    "mean_diff": float(mean_diff),
                    "std_error": float(se),
                    "q_statistic": float(q_stat),
                    "q_critical": float(q_crit),
                    "pvalue": float(pvalue),
                    "significant": bool(significant),
                    "pstars": p2stars(pvalue),
                    "ci_lower": float(ci_lower),
                    "ci_upper": float(ci_upper),
                    "alpha": alpha,
                }
            )

    # Return format
    if return_as == "dataframe":
        table = pd.DataFrame(results)
        # A missing number in a column of numbers is NaN, as pandas has it.
        numbers = ["q_statistic", "pvalue", "ci_lower", "ci_upper"]
        return table.astype(dict.fromkeys(numbers, float)) if undefined else table
    else:
        return results


if __name__ == "__main__":
    import argparse

    import matplotlib

    matplotlib.use("Agg")

    parser = argparse.ArgumentParser()
    args = parser.parse_args([])

    from scitex_stats._logging import getLogger as _getLogger

    logger = _getLogger(__name__)

    logger.info("=" * 70)
    logger.info("Tukey HSD Post-hoc Test Examples")
    logger.info("=" * 70)

    # Example 1: Basic usage after ANOVA
    logger.info("\n[Example 1] Basic Tukey HSD after significant ANOVA")
    logger.info("-" * 70)

    rng = np.random.default_rng(42)
    control = rng.normal(10, 2, 20)
    treatment1 = rng.normal(12, 2, 20)
    treatment2 = rng.normal(11, 2, 20)
    treatment3 = rng.normal(13, 2, 20)

    # First run ANOVA
    from ..tests.parametric import test_anova

    anova_result = test_anova(
        [control, treatment1, treatment2, treatment3],
        var_names=["Control", "Treat1", "Treat2", "Treat3"],
    )

    logger.info(
        f"ANOVA: F = {anova_result['statistic']:.3f}, {format_p_text(anova_result['pvalue'])}"
    )

    if anova_result["significant"]:
        logger.info("\nANOVA significant, conducting Tukey HSD...")

        results = posthoc_tukey(
            [control, treatment1, treatment2, treatment3],
            group_names=["Control", "Treat1", "Treat2", "Treat3"],
        )

        logger.info(
            f"\n{results[['group_i', 'group_j', 'mean_diff', 'pvalue', 'significant']].to_string()}"
        )

    # Example 2: Unbalanced design (Tukey-Kramer)
    logger.info("\n[Example 2] Unbalanced design (different sample sizes)")
    logger.info("-" * 70)

    group_a = rng.normal(50, 10, 15)
    group_b = rng.normal(60, 10, 25)
    group_c = rng.normal(55, 10, 20)

    results_unbalanced = posthoc_tukey(
        [group_a, group_b, group_c], group_names=["A", "B", "C"]
    )

    logger.info(f"Sample sizes: A={len(group_a)}, B={len(group_b)}, C={len(group_c)}")
    logger.info(f"\n{results_unbalanced.to_string()}")

    # Example 3: With confidence intervals
    logger.info("\n[Example 3] Confidence intervals for differences")
    logger.info("-" * 70)

    for _, row in results.iterrows():
        if row["significant"]:
            logger.info(
                f"{row['group_i']} vs {row['group_j']}: "
                f"Diff = {row['mean_diff']:.2f}, "
                f"95% CI [{row['ci_lower']:.2f}, {row['ci_upper']:.2f}] {row['pstars']}"
            )

    # Example 4: Export results
    logger.info("\n[Example 4] Export results")
    logger.info("-" * 70)

    pd.DataFrame(results).to_excel("./tukey_hsd_results.xlsx", index=False)
    logger.info("Saved to: ./tukey_hsd_results.xlsx")

# EOF
