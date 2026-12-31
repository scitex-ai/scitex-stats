#!/usr/bin/env python3
# File: scitex_stats/tests/parametric/_test_welch_anova.py
"""Welch's one-way ANOVA: independent groups whose variances may differ."""

from __future__ import annotations

from typing import List, Literal, Optional, Union

import matplotlib.axes
import matplotlib.pyplot as _mpl_plt
import numpy as np
import pandas as pd
from scipy import stats

from scitex_stats._logging import getLogger
from scitex_stats._provenance import as_float
from scitex_stats._utils._apa._numbers import format_p_text
from scitex_stats._utils._formatters import fmt_stat, fmt_sym
from scitex_stats._utils._no_spread import common_offset

logger = getLogger(__name__)

CONSTANT_GROUP = (
    "a group is constant: Welch's ANOVA is undefined (it divides by the variance "
    "of every group), so no F and no p exist"
)


def welch_f(groups: List[np.ndarray]) -> tuple:
    """F, its two degrees of freedom and p of Welch (1951)."""
    origin = common_offset(*groups)
    if origin:
        groups = [group - origin for group in groups]
    k = len(groups)
    n = np.array([len(g) for g in groups], dtype=float)
    m = np.array([np.mean(g) for g in groups])
    v = np.array([np.var(g, ddof=1) for g in groups])
    w = n / v
    sw = w.sum()
    grand = (w * m).sum() / sw
    a = (w * (m - grand) ** 2).sum() / (k - 1)
    lam = (((1 - w / sw) ** 2) / (n - 1)).sum()
    f = a / (1 + 2 * (k - 2) * lam / (k**2 - 1))
    df2 = (k**2 - 1) / (3 * lam)
    return float(f), float(k - 1), float(df2), float(stats.f.sf(f, k - 1, df2))


def test_welch_anova(
    groups: Optional[List[Union[np.ndarray, pd.Series]]] = None,
    var_names: Optional[List[str]] = None,
    alpha: float = 0.05,
    plot: bool = False,
    ax: Optional[matplotlib.axes.Axes] = None,
    data: Union[pd.DataFrame, str, None] = None,
    value_col: Optional[str] = None,
    group_col: Optional[str] = None,
    return_as: Literal["dict", "dataframe"] = "dict",
    verbose: bool = False,
) -> Union[dict, pd.DataFrame]:
    r"""
    Perform Welch's one-way ANOVA for independent samples with unequal variances.

    Parameters
    ----------
    groups : list of arrays
        Two or more independent samples, each with at least two values.
        Missing values are left out.
    var_names : list of str, optional
        Names of the groups. Default: 'Group 1', 'Group 2', ...
    alpha : float, default 0.05
        Significance level
    plot : bool, default False
        Whether to draw the groups
    ax : matplotlib.axes.Axes, optional
        Axes to draw on; draws also without ``plot=True``.
    data, value_col, group_col : optional
        A long table (DataFrame or CSV path) with its column of values and
        its column of groups, instead of ``groups``.
    return_as : {'dict', 'dataframe'}, default 'dict'
        Output format
    verbose : bool, default False
        Whether to log the result

    Returns
    -------
    results : dict or DataFrame
        With ``statistic`` (F), ``df_between``, ``df_within`` (not whole in
        general), ``pvalue`` and eta squared as ``effect_size``. If a group is
        constant, ``undefined`` says why there is no F and no p.

    Notes
    -----
    The null hypothesis is that all groups have the same mean, as in the
    one-way ANOVA, without the assumption of equal variances. Each group is
    weighted with :math:`w_i = n_i / s_i^2` [1]_. For two groups F is the square
    of Welch's t. Eta squared is the one of the one-way ANOVA: the share of the
    sum of squares that lies between the groups.

    The comparison of pairs that fits is Games–Howell:
    ``posthoc_games_howell(groups)``.

    References
    ----------
    .. [1] Welch, B. L. (1951). On the comparison of several mean values: An
           alternative approach. Biometrika, 38(3–4), 330–336.

    Examples
    --------
    >>> result = test_welch_anova([[1, 2, 3, 4, 5], [3, 5, 7, 9, 11], [5, 6, 7, 8, 9]])
    >>> round(result["statistic"], 3), round(result["df_within"], 2)
    (8.17, 7.58)

    See Also
    --------
    test_anova : assumes equal variances
    test_kruskal : compares ranks, not means
    """
    from scitex_stats._utils._effect_size import eta_squared, interpret_eta_squared
    from scitex_stats._utils._formatters import p2stars
    from scitex_stats._utils._no_spread import groups_have_no_spread, without_spread
    from scitex_stats._utils._normalizers import convert_results, force_dataframe

    left_out = {}
    if data is not None and value_col is not None and group_col is not None:
        from scitex_stats._utils._csv_support import resolve_groups

        groups, names = resolve_groups(data, value_col, group_col, info=left_out)
        var_names = names if var_names is None else var_names
    if groups is None or len(groups) < 2:
        raise ValueError("Welch's ANOVA requires at least 2 groups")
    groups = [as_float(g, "groups") for g in groups]
    groups = [g[~np.isnan(g)] for g in groups]
    if min(len(g) for g in groups) < 2:
        raise ValueError(
            "Welch's ANOVA needs at least 2 values in every group (it uses the variance of each)"
        )
    if var_names is None:
        var_names = [f"Group {i + 1}" for i in range(len(groups))]
    if len(var_names) != len(groups):
        raise ValueError("Number of var_names must match number of groups")

    constant = any(groups_have_no_spread([g]) for g in groups)
    f, df1, df2, p = (np.nan,) * 4 if constant else welch_f(groups)
    effect = float(eta_squared(groups))
    result = {
        "test_method": "Welch's ANOVA",
        "statistic": f,
        "stat_symbol": "F",
        "n_groups": len(groups),
        "n_samples": [len(g) for g in groups],
        "df_between": float(len(groups) - 1),
        "df_within": None if constant else df2,
        "n_total": sum(len(g) for g in groups),
        "var_names": list(var_names),
        "pvalue": p,
        "stars": p2stars(p) if not constant else "ns",
        "alpha": alpha,
        "significant": bool(p < alpha),
        "effect_size": effect,
        "effect_size_metric": "eta-squared",
        "effect_size_interpretation": interpret_eta_squared(effect),
        "H0": "All groups have equal population means",
    }
    if constant:
        without_spread(result, CONSTANT_GROUP)
    if verbose and not constant:
        logger.info(f"Welch's ANOVA: F({df1:.0f}, {df2:.2f}) = {f:.3f}, {format_p_text(p)}")
    if plot or ax is not None:
        _plot(groups, var_names, result, ax if ax is not None else _mpl_plt.subplots()[1])
    result.update(left_out)
    if return_as == "dataframe":
        return force_dataframe(result)
    if return_as != "dict":
        return convert_results(result, return_as=return_as)
    return result


def _plot(groups, var_names, result, ax) -> None:
    from scitex_stats._plot_helpers import stats_text_box, violin_swarm

    violin_swarm(ax, groups, list(np.arange(1, len(groups) + 1)), var_names)
    ax.set_title("Welch's ANOVA")
    if result.get("undefined"):
        return
    stats_text_box(ax, [
        fmt_stat("F", result["statistic"], df=f"{result['df_between']:.0f}, {result['df_within']:.2f}"),
        fmt_stat("p", result["pvalue"], stars=result["stars"]),
        fmt_stat("eta^2", result["effect_size"]),
        f"{fmt_sym('n')} = {result['n_total']}",
    ])


# EOF
