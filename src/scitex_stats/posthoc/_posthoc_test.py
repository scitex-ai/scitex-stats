#!/usr/bin/env python3
# File: src/scitex_stats/posthoc/_posthoc_test.py

"""Method-dispatched pairwise post-hoc comparisons over raw group lists."""

from __future__ import annotations

from typing import Optional, Sequence

import numpy as np

__all__ = ["posthoc_test"]

_NAMES = {
    "tukey": "Tukey HSD",
    "dunnett": "Dunnett's test",
    "games_howell": "Games-Howell",
    "dunn": "Dunn's test",
}


def posthoc_test(
    groups: Sequence[Sequence[float]],
    group_names: Optional[Sequence[str]] = None,
    method: str = "tukey",
    control_group: int = 0,
) -> dict:
    """Pairwise comparisons after a significant ANOVA / Kruskal-Wallis.

    Parameters
    ----------
    groups
        One sample per group.
    group_names
        Labels; default ``Group_1``, ``Group_2``, ...
    method
        ``"tukey"`` (Tukey HSD),
        ``"dunnett"`` (each group vs `control_group`),
        ``"games_howell"`` (unequal variances) or ``"dunn"`` (rank z
        corrected for ties, Bonferroni). Anything else raises ``ValueError``.
    control_group
        Index of the control for ``"dunnett"``.

    Returns
    -------
    dict
        JSON-native: ``method``, ``n_groups``, ``n_comparisons`` and
        ``comparisons``: one dict per pair with the adjusted p-value
        ``pvalue_adjusted``, the verdict ``significant`` at 0.05 and the stars
        ``pstars``, both from the adjusted p-value. ``p_adj`` and ``reject``
        are older names of the first two. ``p_value`` is the p-value of the
        pair alone; do not judge by it.
        ``test_method`` names the test.
        ``difference`` says what was subtracted from what, e.g. ``"B - A"``. It is not
        the same for every method: ``"tukey"`` gives the second group minus the first
        (as statsmodels does), ``"games_howell"`` and ``"dunn"`` the first minus the
        second, ``"dunnett"`` the group minus the control.

    See Also
    --------
    run_posthoc : assumption-driven post-hoc on a result's raw groups.
    """
    from ..correct._adjust import adjusted_stars

    group_arrays = [np.array(g, dtype=float) for g in groups]
    if group_names is None:
        group_names = [f"Group_{i + 1}" for i in range(len(groups))]
    names = list(group_names)
    if len(names) != len(groups) or len({str(name) for name in names}) != len(names):
        raise ValueError(
            f"group_names must hold {len(groups)} different names, got {names}"
        )
    if method == "dunnett" and control_group not in range(len(groups)):
        raise ValueError(
            f"control_group must be between 0 and {len(groups) - 1}, got {control_group}"
        )

    if method == "tukey":
        comparisons = _tukey_hsd(group_arrays, names)
    elif method == "dunnett":
        comparisons = _dunnett(group_arrays, names, control_group)
    elif method == "games_howell":
        comparisons = _games_howell(group_arrays, names)
    elif method == "dunn":
        comparisons = _dunn(group_arrays, names)
    else:
        raise ValueError(f"Unknown method: {method}")

    for row in comparisons:
        row["test_method"] = _NAMES[method]
        row["pvalue_adjusted"] = row["p_adj"]
        row["significant"] = row["reject"]
        row["pstars"] = adjusted_stars(row["p_adj"])

    return {
        "method": method,
        "n_groups": len(groups),
        "n_comparisons": len(comparisons),
        "comparisons": comparisons,
    }


def _reason(row):
    """Why a comparison has no p-value, for a row that has none."""
    return {"undefined": row["undefined"]} if row.get("undefined") else {}


def _tukey_hsd(group_arrays, names):
    """Tukey HSD; each difference is the second group minus the first."""
    from scipy import stats as scipy_stats

    from ._tukey_hsd import posthoc_tukey

    df = sum(len(g) for g in group_arrays) - len(group_arrays)
    # The order of the pairs is that of the names, as statsmodels gives it.
    order = sorted(range(len(names)), key=lambda i: str(names[i]))
    rows = posthoc_tukey(
        [group_arrays[i] for i in order],
        [names[i] for i in order],
        return_as="dict",
    )
    return [
        {
            "group1": str(row["group_i"]),
            "group2": str(row["group_j"]),
            "difference": f"{row['group_j']} - {row['group_i']}",
            "mean_diff": -row["mean_diff"],
            "p_value": None
            if row.get("undefined")
            else float(2 * scipy_stats.t.sf(row["q_statistic"] / np.sqrt(2), df)),
            "p_adj": row["pvalue"],
            "ci_lower": None if row.get("undefined") else -row["ci_upper"],
            "ci_upper": None if row.get("undefined") else -row["ci_lower"],
            "reject": bool(row["significant"]),
            **_reason(row),
        }
        for row in rows
    ]


def _dunnett(group_arrays, names, control_group):
    """Dunnett's test (compare all to control)."""
    from scipy import stats as scipy_stats

    from ._dunnett import posthoc_dunnett

    others = [i for i in range(len(group_arrays)) if i != control_group]
    df = sum(len(g) for g in group_arrays) - len(group_arrays)
    rows = posthoc_dunnett(
        group_arrays[control_group],
        [group_arrays[i] for i in others],
        [names[i] for i in others],
        control_name=names[control_group],
        return_as="dict",
    )
    return [
        {
            "group": row["treatment"],
            "vs_control": row["control"],
            "difference": f"{row['treatment']} - {row['control']}",
            "mean_diff": row["mean_diff"],
            "t_statistic": row["t_statistic"],
            "p_value": None
            if row.get("undefined")
            else float(2 * scipy_stats.t.sf(abs(row["t_statistic"]), df)),
            "p_adj": row["pvalue"],
            "reject": bool(row["significant"]),
            **_reason(row),
        }
        for row in rows
    ]


def _games_howell(group_arrays, names):
    """Games-Howell test (doesn't assume equal variances)."""
    from ._games_howell import _games_howell_pair
    from ._simultaneous import checked_groups

    group_arrays = checked_groups(group_arrays, each_needs=2)
    k = len(group_arrays)
    shown = ("mean_diff", "t_statistic", "df", "p_value", "p_adj", "reject")
    comparisons = []
    for i in range(k):
        for j in range(i + 1, k):
            g1, g2 = group_arrays[i], group_arrays[j]
            pair = _games_howell_pair(
                np.mean(g1),
                np.var(g1, ddof=1),
                len(g1),
                np.mean(g2),
                np.var(g2, ddof=1),
                len(g2),
                k,
                0.05,
            )
            comparisons.append(
                {
                    "group1": names[i],
                    "group2": names[j],
                    "difference": f"{names[i]} - {names[j]}",
                    **{key: pair[key] for key in shown},
                    **_reason(pair),
                }
            )
    return comparisons


def _dunn(group_arrays, names):
    """Dunn's test for Kruskal-Wallis post-hoc, corrected for ties (Dunn, 1964)."""
    from ..correct._adjust import is_below
    from ._auto import _dunn as dunn_pairs
    from ._simultaneous import checked_groups

    rows = dunn_pairs(checked_groups(group_arrays), 0.05, 0.95)
    comparisons = []
    for row in rows:
        p_adj = min(row["p_unadjusted"] * len(rows), 1.0)
        comparisons.append(
            {
                "group1": names[row["i"]],
                "group2": names[row["j"]],
                "difference": f"{names[row['i']]} - {names[row['j']]}",
                "mean_rank_diff": row["mean_rank_diff"],
                "z_statistic": row["statistic"],
                "p_value": row["p_unadjusted"],
                "p_adj": p_adj,
                "reject": is_below(p_adj, 0.05),
            }
        )
    return comparisons
