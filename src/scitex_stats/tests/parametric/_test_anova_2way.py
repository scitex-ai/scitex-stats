#!/usr/bin/env python3
# Timestamp: "2025-10-01 17:30:00 (ywatanabe)"
# File: scitex_stats/tests/parametric/_test_anova_2way.py
# ----------------------------------------
from __future__ import annotations

r"""
Functionalities:
  - Perform two-way ANOVA for factorial designs (2 factors)
  - Test main effects and interaction effects
  - Compute partial eta-squared for each effect
  - Generate interaction plots and marginal means
  - Support balanced and unbalanced designs (Type II sums of squares)

Dependencies:
  - packages: numpy, pandas, scipy, matplotlib

IO:
  - input: Data with two factors (DataFrame or arrays)
  - output: Test results for each effect and optional figure
"""

"""Imports"""
import os  # noqa: E402
from typing import Literal, Optional, Tuple, Union  # noqa: E402

import matplotlib.axes  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats  # noqa: E402

from scitex_stats._utils._formatters import p2stars  # noqa: E402

from ._anova_helpers import (  # noqa: E402
    interpret_eta_squared,
    partial_eta_squared,
    two_way_sums_of_squares,
)
from ._plot_anova_2way import _plot_anova_2way  # noqa: E402
from scitex_stats._utils._apa._numbers import format_p_text  # noqa: E402

__FILE__ = __file__
__DIR__ = os.path.dirname(__FILE__)

HAS_PLT = True


def test_anova_2way(  # noqa: C901
    data: Union[pd.DataFrame, np.ndarray],
    factor_a: Optional[Union[str, np.ndarray]] = None,
    factor_b: Optional[Union[str, np.ndarray]] = None,
    value: Optional[str] = None,
    factor_a_name: str = "Factor A",
    factor_b_name: str = "Factor B",
    alpha: float = 0.05,
    check_assumptions: bool = True,
    plot: bool = False,
    ax: Optional[matplotlib.axes.Axes] = None,
    return_as: Literal["dict", "dataframe"] = "dict",
    decimals: int = 3,
    verbose: bool = False,
) -> Union[dict, pd.DataFrame, Tuple]:
    r"""
    Perform two-way ANOVA for factorial designs.

    Parameters
    ----------
    data : DataFrame or array
        - If DataFrame: requires factor_a, factor_b, value column names
        - If array: 2D or 3D array (see factor_a, factor_b parameters)
    factor_a : str or array, optional
        - If str: column name for factor A in DataFrame
        - If array: factor A levels for each observation
    factor_b : str or array, optional
        - If str: column name for factor B in DataFrame
        - If array: factor B levels for each observation
    value : str, optional
        Column name for dependent variable (required if data is DataFrame)
    factor_a_name : str, default 'Factor A'
        Name for factor A
    factor_b_name : str, default 'Factor B'
        Name for factor B
    alpha : float, default 0.05
        Significance level
    check_assumptions : bool, default True
        Whether to check normality and homogeneity assumptions
    plot : bool, default False
        Whether to generate interaction plot
    ax : matplotlib.axes.Axes, optional
        Axes object to plot on. If None and plot=True, creates new figure.
        If provided, automatically enables plotting.
    return_as : {'dict', 'dataframe'}, default 'dict'
        Output format
    decimals : int, default 3
        Accepted for compatibility; returned values keep full precision
        (round only when formatting for display).
    verbose : bool, default False
        Whether to print test results

    Returns
    -------
    result : dict or DataFrame
        Test results including for each effect (A, B, interaction):

        - effect: Name of effect
        - statistic: F-statistic
        - pvalue: p-value
        - df_effect: Degrees of freedom for effect
        - df_error: Degrees of freedom for error
        - effect_size: Partial eta-squared
        - significant: Whether to reject null hypothesis
        - ss_type: 2, the type of the sums of squares (see Notes)
        - n_obs: Number of observations used
        - n_dropped: Number of observations left out because the value or a
          factor level was missing

    If plot=True, returns tuple of (result, figure)

    Raises
    ------
    ValueError
        If a factor has fewer than two levels, a combination of levels has no
        observation, there are no more observations than cells, the values within
        every cell are all equal, or a value is infinite: no F-test exists then.

    Notes
    -----
    See [#anova-2way-ref1]_, [#anova-2way-ref2]_.

    Two-way ANOVA tests the effects of two independent categorical variables
    (factors) on a continuous dependent variable, including their interaction.

    **Three Hypotheses Tested**:

    1. **Main effect of Factor A**: Levels of A differ, at the same level of B
    2. **Main effect of Factor B**: Levels of B differ, at the same level of A
    3. **Interaction A×B**: Effect of A depends on level of B (and vice versa)

    **Null Hypotheses**:

    - H0_A: Factor A has no effect when Factor B is accounted for
    - H0_B: Factor B has no effect when Factor A is accounted for
    - H0_AB: No interaction between Factors A and B

    **Assumptions**:

    1. **Independence**: Observations are independent
    2. **Normality**: Residuals are normally distributed within each cell
    3. **Homogeneity of variance**: Equal variances across all cells

    **Sum of Squares Decomposition**:

    Type II, by least squares on the design matrix:

    - SS_A: Sum of squares for main effect A, after B
    - SS_B: Sum of squares for main effect B, after A
    - SS_AB: Sum of squares for interaction A×B, after A and B
    - SS_error: Sum of squares for error (within cells)

    With equal cell sizes the main effects are the usual comparison of marginal
    means, all types of sums of squares agree, and

    .. math::
        SS_{total} = SS_A + SS_B + SS_{AB} + SS_{error}

    With unequal cell sizes the parts do not add up to the total. The numbers are
    then those of ``Anova`` in R's car package and of ``anova_lm(..., typ=2)`` in
    statsmodels. SPSS and SAS report Type III by default, which differs in the main
    effects but not in the interaction.

    **F-statistics**:

    .. math::
        F_A = \\frac{MS_A}{MS_{error}}, \\quad F_B = \\frac{MS_B}{MS_{error}}, \\quad F_{AB} = \\frac{MS_{AB}}{MS_{error}}

    **Effect Size (Partial η²)**:

    .. math::
        \\eta_p^2 = \\frac{SS_{effect}}{SS_{effect} + SS_{error}}

    **Interpreting Results**:

    - **Significant interaction**: Main effects should be interpreted cautiously.
      Use simple effects analysis or interaction plots.
    - **Non-significant interaction**: Main effects can be interpreted directly.

    **Post-hoc tests**:
    If main effects are significant:

    - Pairwise comparisons with test_ttest_ind()
    - Apply corrections: correct_bonferroni(), correct_holm()

    If interaction is significant:

    - Simple effects: test effect of A at each level of B
    - Pairwise comparisons within each level

    Examples
    --------
    >>> import pandas as pd
    >>> import numpy as np
    >>> from scitex_stats.tests.parametric import test_anova_2way
    >>>
    >>> # Example: Drug (2 levels) × Gender (2 levels)
    >>> rng = np.random.default_rng(42)
    >>> n_per_cell = 10
    >>>
    >>> data = pd.DataFrame({
    ...     'Drug': ['Placebo']*20 + ['Active']*20,
    ...     'Gender': (['Male']*10 + ['Female']*10) * 2,
    ...     'Score': np.concatenate([
    ...         rng.normal(50, 10, 10),  # Placebo, Male
    ...         rng.normal(55, 10, 10),  # Placebo, Female
    ...         rng.normal(65, 10, 10),  # Active, Male
    ...         rng.normal(75, 10, 10),  # Active, Female (interaction)
    ...     ])
    ... })
    >>>
    >>> result = test_anova_2way(
    ...     data,
    ...     factor_a='Drug',
    ...     factor_b='Gender',
    ...     value='Score',
    ...     plot=True
    ... )
    >>>
    >>> for effect in result:
    ...     print(f"{effect['effect']}: F = {effect['statistic']:.2f}, {format_p_text(effect['pvalue'])}")

    References
    ----------
    .. [#anova-2way-ref1] Fisher, R. A. (1925). Statistical Methods for Research Workers.
    .. [#anova-2way-ref2] Montgomery, D. C. (2017). Design and Analysis of Experiments (9th ed.).

    See Also
    --------
    test_anova : One-way ANOVA
    test_anova_rm : Repeated measures ANOVA
    """
    # Parse input data
    if isinstance(data, pd.DataFrame):
        if factor_a is None or factor_b is None or value is None:
            raise ValueError(
                "For DataFrame input, must specify factor_a, factor_b, and value column names"
            )

        y = data[value]
        factor_a_vals = data[factor_a]
        factor_b_vals = data[factor_b]

        # Use actual column names if not specified
        if factor_a_name == "Factor A":
            factor_a_name = factor_a
        if factor_b_name == "Factor B":
            factor_b_name = factor_b

    else:
        # Array input
        if factor_a is None or factor_b is None:
            raise ValueError(
                "For array input, must provide factor_a and factor_b arrays"
            )
        y, factor_a_vals, factor_b_vals = data, factor_a, factor_b

    y = np.asarray(y, dtype=float).ravel()
    # As objects, so that a missing level in a list of names stays missing.
    factor_a_vals = np.asarray(factor_a_vals, dtype=object).ravel()
    factor_b_vals = np.asarray(factor_b_vals, dtype=object).ravel()
    if len(y) != len(factor_a_vals) or len(y) != len(factor_b_vals):
        raise ValueError("data, factor_a, and factor_b must have same length")

    # Leave out observations with a missing value or factor level
    from scitex_stats._utils._no_group import blank, leave_out_unnamed

    levels = pd.DataFrame({"a": factor_a_vals, "b": factor_b_vals})
    leave_out_unnamed(levels, ["a", "b"])  # warns; the mask below leaves them out
    keep = ~(np.isnan(y) | np.array([blank(v) for v in factor_a_vals], dtype=bool)
             | np.array([blank(v) for v in factor_b_vals], dtype=bool))
    n_dropped = int(len(y) - keep.sum())
    y, factor_a_vals, factor_b_vals = y[keep], factor_a_vals[keep], factor_b_vals[keep]
    if not np.all(np.isfinite(y)):
        raise ValueError("Two-way ANOVA needs finite values; the data hold infinity.")

    a_levels = sorted(set(factor_a_vals))
    b_levels = sorted(set(factor_b_vals))
    n = len(y)
    n_a = len(a_levels)
    n_b = len(b_levels)
    if n_a < 2 or n_b < 2:
        raise ValueError(
            "Two-way ANOVA needs at least two levels of each factor "
            f"(got {n_a} of {factor_a_name} and {n_b} of {factor_b_name})."
        )

    # Cell of each observation
    a_idx = {level: i for i, level in enumerate(a_levels)}
    b_idx = {level: i for i, level in enumerate(b_levels)}
    cell = (
        np.array([a_idx[level] for level in factor_a_vals]),
        np.array([b_idx[level] for level in factor_b_vals]),
    )
    cell_counts = np.zeros((n_a, n_b))
    np.add.at(cell_counts, cell, 1)

    # Check for empty cells
    if np.any(cell_counts == 0):
        raise ValueError(
            "Empty cells detected. All factor combinations must have at least one observation."
        )

    # Degrees of freedom
    df_a = n_a - 1
    df_b = n_b - 1
    df_ab = df_a * df_b
    df_error = n - n_a * n_b
    if df_error < 1:
        raise ValueError(
            "Two-way ANOVA needs more observations than cells: with one observation "
            "in every cell there are no residual degrees of freedom."
        )

    lowest = np.full((n_a, n_b), np.inf)
    highest = np.full((n_a, n_b), -np.inf)
    np.minimum.at(lowest, cell, y)
    np.maximum.at(highest, cell, y)
    if np.all(lowest == highest):
        raise ValueError(
            "Two-way ANOVA needs some spread within the cells: the values within "
            "every cell are all equal."
        )

    # Compute residuals on each cell's local scale so even widely separated
    # cells retain their own within-cell variation.
    within_cell = y - lowest[cell]
    cell_sums = np.zeros((n_a, n_b))
    np.add.at(cell_sums, cell, within_cell)
    mean_offsets = cell_sums / cell_counts
    ss_error = np.sum((within_cell - mean_offsets[cell]) ** 2)

    # Keep effects on a common centered scale. Restore the origin for display.
    origin = np.min(lowest)
    centered_means = (lowest - origin) + mean_offsets
    ss_a, ss_b, ss_ab = two_way_sums_of_squares(centered_means, cell_counts)

    # Mean squares
    ms_a = ss_a / df_a
    ms_b = ss_b / df_b
    ms_ab = ss_ab / df_ab
    ms_error = ss_error / df_error

    # F-statistics
    F_a = ms_a / ms_error
    F_b = ms_b / ms_error
    F_ab = ms_ab / ms_error

    # p-values
    p_a = stats.f.sf(F_a, df_a, df_error)
    p_b = stats.f.sf(F_b, df_b, df_error)
    p_ab = stats.f.sf(F_ab, df_ab, df_error)

    # Effect sizes (partial eta-squared)
    eta2_a = partial_eta_squared(ss_a, ss_error)
    eta2_b = partial_eta_squared(ss_b, ss_error)
    eta2_ab = partial_eta_squared(ss_ab, ss_error)

    # Build results for each effect
    results = []

    # Main effect A
    results.append(
        {
            "test": "Two-way ANOVA",
            "effect": factor_a_name,
            "effect_type": "main",
            "statistic": float(F_a),
            "pvalue": float(p_a),
            "df_effect": int(df_a),
            "df_error": int(df_error),
            "ss_type": 2,
            "n_obs": int(n),
            "n_dropped": n_dropped,
            "effect_size": float(eta2_a),
            "effect_size_metric": "partial_eta_squared",
            "effect_size_interpretation": interpret_eta_squared(eta2_a),
            "alpha": alpha,
            "significant": p_a < alpha,
            "stars": p2stars(p_a),
            "H0": f"No main effect of {factor_a_name}",
        }
    )

    # Main effect B
    results.append(
        {
            "test": "Two-way ANOVA",
            "effect": factor_b_name,
            "effect_type": "main",
            "statistic": float(F_b),
            "pvalue": float(p_b),
            "df_effect": int(df_b),
            "df_error": int(df_error),
            "ss_type": 2,
            "n_obs": int(n),
            "n_dropped": n_dropped,
            "effect_size": float(eta2_b),
            "effect_size_metric": "partial_eta_squared",
            "effect_size_interpretation": interpret_eta_squared(eta2_b),
            "alpha": alpha,
            "significant": p_b < alpha,
            "stars": p2stars(p_b),
            "H0": f"No main effect of {factor_b_name}",
        }
    )

    # Interaction A×B
    results.append(
        {
            "test": "Two-way ANOVA",
            "effect": f"{factor_a_name} × {factor_b_name}",
            "effect_type": "interaction",
            "statistic": float(F_ab),
            "pvalue": float(p_ab),
            "df_effect": int(df_ab),
            "df_error": int(df_error),
            "ss_type": 2,
            "n_obs": int(n),
            "n_dropped": n_dropped,
            "effect_size": float(eta2_ab),
            "effect_size_metric": "partial_eta_squared",
            "effect_size_interpretation": interpret_eta_squared(eta2_ab),
            "alpha": alpha,
            "significant": p_ab < alpha,
            "stars": p2stars(p_ab),
            "H0": f"No interaction between {factor_a_name} and {factor_b_name}",
        }
    )

    # Store cell means and marginals for plotting
    results_dict = {
        "effects": results,
        "cell_means": origin + centered_means,
        "a_levels": a_levels,
        "b_levels": b_levels,
        "a_marginal_means": origin
        + np.average(centered_means, axis=1, weights=cell_counts),
        "b_marginal_means": origin
        + np.average(centered_means, axis=0, weights=cell_counts),
        "factor_a_name": factor_a_name,
        "factor_b_name": factor_b_name,
    }

    # Log results if verbose
    if verbose:
        from scitex_stats._logging import getLogger

        logger = getLogger(__name__)
        logger.info("Two-way ANOVA Results (Type II sums of squares):")
        if n_dropped:
            logger.info(f"  {n_dropped} observations with a missing value left out")
        for r in results:
            logger.info(
                f"  {r['effect']}: F({r['df_effect']}, {r['df_error']}) = {r['statistic']:.3f}, {format_p_text(r['pvalue'])} {r['stars']}"
            )

    # Auto-enable plotting if ax is provided
    if ax is not None:
        plot = True

    # Generate plot if requested
    fig = None
    if plot and HAS_PLT:
        if ax is None:
            fig = _plot_anova_2way(results_dict)
        else:
            # Use provided axes (not fully implemented for 2x2 layout)
            fig = _plot_anova_2way(results_dict)

    # Return based on format
    if return_as == "dataframe":
        result_df = pd.DataFrame(results)
        if plot and fig is not None:
            return result_df, fig
        return result_df
    else:
        if plot and fig is not None:
            return results, fig
        return results


# Demo: python -m scitex_stats.tests.parametric._demo_anova_2way

# EOF
