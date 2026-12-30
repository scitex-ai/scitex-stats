#!/usr/bin/env python3
# Timestamp: "2025-10-01 17:00:00 (ywatanabe)"
# File: scitex_stats/tests/parametric/_test_anova_rm.py
# ----------------------------------------
from __future__ import annotations

r"""
Functionalities:
  - Perform repeated measures ANOVA for within-subjects designs
  - Test sphericity assumption (Mauchly's test)
  - Apply Greenhouse-Geisser or Huynh-Feldt correction when sphericity violated
  - Compute partial eta-squared effect size
  - Generate profile plots and distribution visualizations

Dependencies:
  - packages: numpy, pandas, scipy, matplotlib

IO:
  - input: Data in wide or long format (subjects × conditions)
  - output: Test results (dict or DataFrame) and optional figure
"""

"""Imports"""
import os  # noqa: E402
from typing import List, Literal, Optional, Tuple, Union  # noqa: E402

import matplotlib.axes  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats  # noqa: E402

from scitex_stats._utils._formatters import p2stars  # noqa: E402
from scitex_stats._utils._no_spread import paired_reason, without_spread  # noqa: E402
from scitex_stats._utils._long_table import names_given, refuse_long_table  # noqa: E402

from ._anova_helpers import (  # noqa: E402
    greenhouse_geisser_epsilon,
    huynh_feldt_epsilon,
    interpret_eta_squared,
    mauchly_sphericity,
)
from ._anova_helpers import partial_eta_squared as partial_eta_squared_rm  # noqa: E402
from scitex_stats._utils._apa._numbers import format_p, format_p_text  # noqa: E402

__FILE__ = __file__
__DIR__ = os.path.dirname(__FILE__)

HAS_PLT = True


def test_anova_rm(  # noqa: C901
    data: Union[np.ndarray, pd.DataFrame],
    subject_col: Optional[str] = None,
    condition_col: Optional[str] = None,
    value_col: Optional[str] = None,
    condition_names: Optional[List[str]] = None,
    alpha: float = 0.05,
    correction: Literal["auto", "none", "gg", "hf"] = "auto",
    check_sphericity: bool = True,
    plot: bool = False,
    ax: Optional[matplotlib.axes.Axes] = None,
    return_as: Literal["dict", "dataframe"] = "dict",
    decimals: int = 3,
    verbose: bool = False,
) -> Union[dict, pd.DataFrame, Tuple]:
    r"""
    Perform repeated measures ANOVA for within-subjects designs.

    Parameters
    ----------
    data : array or DataFrame
        - If array: shape (n_subjects, n_conditions), wide format
        - If DataFrame with subject_col/condition_col: long format
        - If DataFrame without: wide format (rows=subjects, cols=conditions)
    subject_col : str, optional
        Column name for subject IDs (long format)
    condition_col : str, optional
        Column name for conditions (long format)
    value_col : str, optional
        Column name for values (long format)
    condition_names : list of str, optional
        Names for conditions (wide format)
    alpha : float, default 0.05
        Significance level
    correction : {'auto', 'none', 'gg', 'hf'}, default 'auto'
        Correction method:

        - 'auto': Apply GG correction unless Mauchly's test finds no violation of
          sphericity (p >= alpha). So it is also applied when that test was not
          asked for, or does not exist (fewer subjects than conditions)
        - 'none': No correction
        - 'gg': Always apply Greenhouse-Geisser correction
        - 'hf': Always apply Huynh-Feldt correction
    check_sphericity : bool, default True
        Whether to test sphericity assumption. Without the test, 'auto' applies
        the GG correction; for uncorrected degrees of freedom ask for 'none'.

        .. versionchanged:: 1.4.0
           Without the test, 'auto' applied no correction and did not say so.
    plot : bool, default False
        Whether to generate profile plot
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
        Test results including:

        - statistic: F-statistic
        - pvalue: p-value (possibly corrected)
        - df_effect: Degrees of freedom for effect
        - df_error: Degrees of freedom for error
        - effect_size: Partial eta-squared
        - sphericity_W: Mauchly's W (if checked)
        - sphericity_pvalue: Sphericity test p-value
        - sphericity_met: Whether sphericity assumption met
        - epsilon_gg: Greenhouse-Geisser epsilon
        - epsilon_hf: Huynh-Feldt epsilon
        - correction_applied: Which correction was applied ('none',
          'greenhouse-geisser' or 'huynh-feldt')
        - n_subjects: Number of subjects used
        - n_dropped: Number of subjects left out because a value was missing
        - significant: Whether to reject null hypothesis

    With 2 conditions sphericity always holds and is not tested. The values of
    the test, and the epsilons, are None where they do not exist.

    If plot=True, returns tuple of (result, figure)

    Raises
    ------
    ValueError
        If the correction asked for by name cannot be computed, or fewer than two
        subjects are complete.

    Notes
    -----
    See [#anova-rm-ref1]_, [#anova-rm-ref2]_, [#anova-rm-ref3]_.

    Repeated measures ANOVA tests whether the means differ across multiple
    conditions measured on the same subjects (within-subjects factor).

    **Null Hypothesis (H0)**: All condition means are equal

    **Assumptions**:

    1. **Independence of subjects**: Different subjects are independent
    2. **Normality**: Differences between conditions are normally distributed
    3. **Sphericity**: Variances of differences between all pairs of conditions
       are equal (tested with Mauchly's test)

    **Sphericity**:
    The sphericity assumption is unique to repeated measures ANOVA. If violated:

    - Greenhouse-Geisser correction: More conservative, use when ε < 0.75
    - Huynh-Feldt correction: Less conservative
    - Multivariate approach: MANOVA (not implemented)

    **Greenhouse-Geisser Correction**:
    Adjusts degrees of freedom by multiplying by epsilon (ε):

    - df_effect_adj = ε × df_effect
    - df_error_adj = ε × df_error

    With S the covariance matrix of k - 1 orthonormal contrasts between the k
    conditions,

    .. math::
        \epsilon_{GG} = \frac{(\mathrm{tr} S)^2}{(k - 1) \mathrm{tr}(S^2)}, \quad
        \epsilon_{HF} = \frac{n (k - 1) \epsilon_{GG} - 2}{(k - 1)(n - 1 - (k - 1) \epsilon_{GG})}

    **Effect Size (Partial η²)**:

    .. math::
        \\eta_p^2 = \\frac{SS_{effect}}{SS_{effect} + SS_{error}}

    Interpretation same as regular eta-squared:

    - < 0.01: negligible
    - < 0.06: small
    - < 0.14: medium
    - ≥ 0.14: large

    **Post-hoc tests**:
    If significant, use pairwise t-tests with correction:

    - test_ttest_rel() for all pairs
    - correct_bonferroni() or correct_holm() for multiple comparisons

    Examples
    --------
    >>> import numpy as np
    >>> from scitex_stats.tests.parametric import test_anova_rm
    >>>
    >>> # Wide format: subjects × conditions
    >>> data = np.array([
    ...     [5.2, 6.1, 7.3, 6.8],  # Subject 1
    ...     [4.8, 5.9, 6.7, 6.2],  # Subject 2
    ...     [5.5, 6.4, 7.1, 7.0],  # Subject 3
    ...     [4.9, 5.7, 6.9, 6.5],  # Subject 4
    ... ])
    >>>
    >>> result = test_anova_rm(
    ...     data,
    ...     condition_names=['Baseline', 'Week 1', 'Week 2', 'Week 3'],
    ...     plot=True
    ... )
    >>>
    >>> print(f"F = {result['statistic']:.2f}, {format_p_text(result['pvalue'])}")
    >>> print(f"Sphericity met: {result['sphericity_met']}")
    >>> print(f"Partial η² = {result['effect_size']:.3f}")

    References
    ----------
    .. [#anova-rm-ref1] Greenhouse, S. W., & Geisser, S. (1959). "On methods in the analysis
           of profile data". Psychometrika, 24(2), 95-112.
    .. [#anova-rm-ref2] Mauchly, J. W. (1940). "Significance test for sphericity of a normal
           n-variate distribution". The Annals of Mathematical Statistics,
           11(2), 204-209.
    .. [#anova-rm-ref3] Huynh, H., & Feldt, L. S. (1976). "Estimation of the Box correction
           for degrees of freedom from sample data in randomized block and
           split-plot designs". Journal of Educational Statistics, 1(1), 69-82.

    See Also
    --------
    test_anova : One-way ANOVA for independent samples
    test_friedman : Non-parametric alternative (no sphericity assumption)
    """
    if correction not in ("auto", "none", "gg", "hf"):
        raise ValueError(
            f"correction must be 'auto', 'none', 'gg' or 'hf', got {correction!r}"
        )

    left_out = {}
    # Convert data to wide format array
    if isinstance(data, pd.DataFrame):
        if names_given(
            data,
            subject_col=subject_col,
            condition_col=condition_col,
            value_col=value_col,
        ):
            from scitex_stats._utils._no_group import leave_out_unnamed

            data, left = leave_out_unnamed(data, [condition_col])
            if left:
                left_out["rows_without_group"] = left
            # Long format - pivot to wide
            data_wide = data.pivot(
                index=subject_col, columns=condition_col, values=value_col
            )
            data_array = data_wide.values
            if condition_names is None:
                condition_names = list(data_wide.columns)
        else:
            # Already wide format
            refuse_long_table(data)
            data_array = data.values
            if condition_names is None:
                condition_names = list(data.columns)
    else:
        if isinstance(data, (list, tuple)):
            from scitex_stats._utils._paired import require_same_labels

            require_same_labels(*data)
        data_array = np.asarray(data)
        if data_array.ndim != 2:
            raise ValueError("Data must be 2D (subjects × conditions)")
        refuse_long_table(data_array)

    # Leave out subjects with a missing value
    data_array = np.asarray(data_array, dtype=float)
    complete = ~np.isnan(data_array).any(axis=1)
    n_dropped = int(len(complete) - complete.sum())
    data_array = data_array[complete]

    n_subjects, n_conditions = data_array.shape

    if n_conditions < 2:
        raise ValueError("Need at least 2 conditions for repeated measures ANOVA")
    if n_subjects < 2:
        raise ValueError(
            "Need at least 2 subjects without missing values for repeated measures "
            f"ANOVA (got {n_subjects})"
        )

    if not np.all(np.isfinite(data_array)):
        raise ValueError(
            "Repeated measures ANOVA needs finite values; the data hold infinity."
        )

    if condition_names is None:
        condition_names = [f"Condition {i + 1}" for i in range(n_conditions)]

    undefined = all(
        paired_reason(data_array[:, 0], data_array[:, i])
        for i in range(1, n_conditions)
    )

    # Subject intercepts do not enter the within-subject F test. Remove each
    # row's origin before taking means so that a large intercept cannot mask
    # a small condition contrast or residual.
    contrasts = data_array - data_array[:, :1]
    within = contrasts - contrasts.mean(axis=1, keepdims=True)
    condition_means = within.mean(axis=0)
    ss_conditions = n_subjects * np.sum((condition_means - condition_means.mean()) ** 2)
    ss_error = np.sum((within - condition_means) ** 2)

    # Degrees of freedom
    df_conditions = n_conditions - 1
    df_subjects = n_subjects - 1
    df_error = df_conditions * df_subjects

    # Mean squares
    ms_conditions = ss_conditions / df_conditions
    ms_error = ss_error / df_error

    # F-statistic
    F_stat = float("nan") if undefined else ms_conditions / ms_error

    # Test sphericity; it always holds for 2 conditions
    sphericity_W = sphericity_chi2 = sphericity_pvalue = sphericity_met = None
    test_sphericity = check_sphericity and n_conditions > 2
    # Retain the original scale for the roundoff diagnostic on constant
    # contrasts. Otherwise evaluate sphericity on the rebased contrasts.
    sphericity_data = data_array if undefined else contrasts
    epsilon_gg, epsilon_hf, no_epsilon = _epsilons(sphericity_data)
    if test_sphericity and epsilon_gg is not None and n_subjects >= n_conditions:
        sphericity_W, sphericity_chi2, sphericity_pvalue = mauchly_sphericity(
            sphericity_data
        )
        sphericity_met = bool(sphericity_pvalue >= alpha)

    # Correct the degrees of freedom. Without any variance of the differences, F is
    # infinite and its p-value the same for every epsilon, so "auto" has nothing to do.
    apply_auto = correction == "auto" and n_conditions > 2 and not sphericity_met
    if correction == "gg" or (apply_auto and epsilon_gg is not None):
        epsilon, correction_applied = epsilon_gg, "greenhouse-geisser"
    elif correction == "hf":
        epsilon, correction_applied = epsilon_hf, "huynh-feldt"
    else:
        epsilon, correction_applied = 1.0, "none"
    if epsilon is None:
        raise ValueError(f"correction={correction!r} cannot be applied. {no_epsilon}")
    df_conditions = df_conditions * epsilon
    df_error = df_error * epsilon
    pvalue = stats.f.sf(F_stat, df_conditions, df_error)

    # Compute effect size (partial eta-squared)
    partial_eta2 = (
        float("nan") if undefined else partial_eta_squared_rm(ss_conditions, ss_error)
    )
    eta2_interpretation = interpret_eta_squared(partial_eta2)

    # Build result dictionary
    result = {
        "test": "Repeated Measures ANOVA",
        "test_method": "Repeated-measures ANOVA",
        "stat_symbol": "F",
        "statistic": float(F_stat),
        "pvalue": float(pvalue),
        "df_effect": float(df_conditions),
        "df_error": float(df_error),
        "n_subjects": int(n_subjects),
        "n_dropped": n_dropped,
        "n_conditions": int(n_conditions),
        "condition_names": condition_names,
        "effect_size": float(partial_eta2),
        "effect_size_metric": "partial_eta_squared",
        "effect_size_interpretation": eta2_interpretation,
        "alpha": alpha,
        "significant": pvalue < alpha,
        "stars": p2stars(pvalue),
        "H0": "All condition means are equal",
    }

    # Add sphericity results
    if test_sphericity:
        result["sphericity_W"] = sphericity_W
        result["sphericity_chi2"] = sphericity_chi2
        result["sphericity_pvalue"] = sphericity_pvalue
        result["sphericity_met"] = sphericity_met
    result["epsilon_gg"] = epsilon_gg
    result["epsilon_hf"] = epsilon_hf
    result["correction_applied"] = correction_applied

    if undefined:
        without_spread(
            result,
            "the differences between the conditions are the same in every subject: the "
            "repeated-measures ANOVA is undefined (there is no error variance), so no F "
            "and no p exist",
        )

    # Log results if verbose
    if verbose and not undefined:
        from scitex_stats._logging import getLogger

        logger = getLogger(__name__)
        logger.info(
            f"Repeated Measures ANOVA: F({result['df_effect']:.1f}, {result['df_error']:.1f}) = {result['statistic']:.3f}, {format_p_text(result['pvalue'])} {result['stars']}"
        )
        logger.info(
            f"Partial η² = {result['effect_size']:.3f} ({result['effect_size_interpretation']})"
        )
        if "sphericity_met" in result:
            logger.info(f"Sphericity met: {result['sphericity_met']}")
        logger.info(f"Correction applied: {correction_applied}")
        if n_dropped:
            logger.info(f"{n_dropped} subjects with a missing value left out")

    # Auto-enable plotting if ax is provided
    if ax is not None:
        plot = True

    # Generate plot if requested
    fig = None
    if plot and HAS_PLT:
        if ax is None:
            fig = _plot_anova_rm(data_array, condition_names, result)
        else:
            # Use provided axes (not fully implemented for 1x3 layout)
            fig = _plot_anova_rm(data_array, condition_names, result)

    # Return based on format
    result.update(left_out)
    if return_as == "dataframe":
        result_df = pd.DataFrame([result])
        if plot and fig is not None:
            return result_df, fig
        return result_df
    else:
        if plot and fig is not None:
            return result, fig
        return result


def _epsilons(data):
    """Greenhouse-Geisser and Huynh-Feldt epsilon, and why one is None."""
    epsilon_gg = None
    try:
        epsilon_gg = greenhouse_geisser_epsilon(data)
        return epsilon_gg, huynh_feldt_epsilon(data), None
    except ValueError as reason:
        return epsilon_gg, None, str(reason)


def _shown(value):
    """A number to three decimals; "NA" for one that does not exist."""
    return "NA" if value is None else f"{value:.3f}"


def _plot_anova_rm(data, condition_names, result):
    """Create visualization for repeated measures ANOVA."""
    fig, axes = plt.subplots(1, 3, figsize=(15, 5))

    n_subjects, n_conditions = data.shape
    conditions = np.arange(n_conditions)

    # Panel 1: Profile plot (individual subjects)
    ax = axes[0]
    for i in range(n_subjects):
        ax.plot(
            conditions,
            data[i, :],
            marker="o",
            alpha=0.3,
            color="gray",
            linewidth=0.5,
        )

    # Add mean profile
    means = data.mean(axis=0)
    sems = data.std(axis=0) / np.sqrt(n_subjects)
    ax.plot(
        conditions,
        means,
        marker="o",
        color="red",
        linewidth=2.5,
        markersize=8,
        label="Mean",
        zorder=10,
    )
    ax.fill_between(
        conditions,
        means - sems,
        means + sems,
        alpha=0.3,
        color="red",
        label="±SEM",
    )

    ax.set_xticks(conditions)
    ax.set_xticklabels(condition_names, rotation=45, ha="right")
    ax.set_xlabel("Condition", fontsize=12)
    ax.set_ylabel("Value", fontsize=12)
    ax.set_title("Repeated Measures ANOVA", fontsize=12, fontweight="bold")
    ax.legend(loc="best")
    ax.grid(True, alpha=0.3)

    # Stats text box - top-left corner
    stars_text = result["stars"].replace("ns", "$n$s")
    text_str = (
        f"$F$({result['df_effect']:.1f}, {result['df_error']:.1f}) = {_shown(result['statistic'])} {stars_text}\n"
        f"$p$ {format_p(result['pvalue'])}\n"
        f"$\\eta_p^2$ = {_shown(result['effect_size'])}\n"
        f"$n$ = {result['n_subjects']}"
    )
    ax.text(
        0.02,
        0.98,
        text_str,
        transform=ax.transAxes,
        verticalalignment="top",
        color="black",
        fontsize=6,
    )

    # Panel 2: Box plots
    ax = axes[1]
    positions = np.arange(1, n_conditions + 1)
    _ = ax.boxplot(
        [data[:, i] for i in range(n_conditions)],
        positions=positions,
        widths=0.6,
        patch_artist=True,
    )

    # Color boxes
    for patch in _["boxes"]:
        patch.set_facecolor("lightblue")
        patch.set_alpha(0.7)

    ax.set_xticks(positions)
    ax.set_xticklabels(condition_names, rotation=45, ha="right")
    ax.set_xlabel("Condition", fontsize=12)
    ax.set_ylabel("Value", fontsize=12)
    ax.set_title("Distribution by Condition", fontsize=12, fontweight="bold")
    ax.grid(True, alpha=0.3, axis="y")

    # Panel 3: Results summary
    ax = axes[2]
    ax.axis("off")

    result_text = "Repeated Measures ANOVA\n"
    result_text += "=" * 35 + "\n\n"
    result_text += f"F({result['df_effect']:.1f}, {result['df_error']:.1f}) = {_shown(result['statistic'])}\n"
    result_text += f"{format_p_text(result['pvalue'])} {result['stars']}\n\n"
    result_text += f"Partial η² = {_shown(result['effect_size'])}\n"
    result_text += f"Interpretation: {result['effect_size_interpretation']}\n\n"

    if result.get("sphericity_W") is not None:
        result_text += "Sphericity Test:\n"
        result_text += f"  Mauchly's W = {result['sphericity_W']:.3f}\n"
        result_text += f"  {format_p_text(result['sphericity_pvalue'])}\n"
        result_text += f"  Met: {'Yes' if result['sphericity_met'] else 'No'}\n\n"
    if result["correction_applied"] != "none":
        is_gg = result["correction_applied"] == "greenhouse-geisser"
        name, key = ("GG", "epsilon_gg") if is_gg else ("HF", "epsilon_hf")
        result_text += f"  ε_{name} = {result[key]:.3f}\n"
        result_text += f"  Correction: {result['correction_applied']}\n\n"

    result_text += f"Subjects: {result['n_subjects']}\n"
    result_text += f"Conditions: {result['n_conditions']}\n"
    result_text += f"Significant (α={result['alpha']}): "
    result_text += "Yes" if result["significant"] else "No"

    ax.text(
        0.1,
        0.5,
        result_text,
        transform=ax.transAxes,
        fontsize=10,
        verticalalignment="center",
        fontfamily="monospace",
        bbox=dict(boxstyle="round", facecolor="wheat", alpha=0.3),
    )

    plt.tight_layout()

    return fig


# Demo: python -m scitex_stats.tests.parametric._demo_anova_rm

# EOF
