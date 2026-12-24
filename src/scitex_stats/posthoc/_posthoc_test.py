#!/usr/bin/env python3
# File: src/scitex_stats/posthoc/_posthoc_test.py

"""Method-dispatched pairwise post-hoc comparisons over raw group lists."""

from __future__ import annotations

from typing import Optional, Sequence

import numpy as np

__all__ = ["posthoc_test"]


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
        ``"games_howell"`` (unequal variances) or ``"dunn"`` (rank z,
        Bonferroni). Anything else raises ``ValueError``.
    control_group
        Index of the control for ``"dunnett"``.

    Returns
    -------
    dict
        JSON-native: ``method``, ``n_groups``, ``n_comparisons`` and
        ``comparisons`` (one dict per pair with adjusted ``p_adj`` and
        ``reject`` at 0.05).

    See Also
    --------
    run_posthoc : assumption-driven post-hoc on a result's raw groups.
    """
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

    return {
        "method": method,
        "n_groups": len(groups),
        "n_comparisons": len(comparisons),
        "comparisons": comparisons,
    }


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
            "mean_diff": -row["mean_diff"],
            "p_value": float(
                2 * scipy_stats.t.sf(row["q_statistic"] / np.sqrt(2), df)
            ),
            "p_adj": row["pvalue"],
            "ci_lower": -row["ci_upper"],
            "ci_upper": -row["ci_lower"],
            "reject": bool(row["significant"]),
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
            "mean_diff": row["mean_diff"],
            "t_statistic": row["t_statistic"],
            "p_value": float(2 * scipy_stats.t.sf(abs(row["t_statistic"]), df)),
            "p_adj": row["pvalue"],
            "reject": bool(row["significant"]),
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
                    **{key: pair[key] for key in shown},
                }
            )
    return comparisons


def _dunn(group_arrays, names):
    """Dunn's test for Kruskal-Wallis post-hoc."""
    from scipy import stats as scipy_stats

    all_data = np.concatenate(group_arrays)
    ranks = scipy_stats.rankdata(all_data)

    # Assign ranks to groups
    idx = 0
    group_ranks = []
    for g in group_arrays:
        group_ranks.append(ranks[idx : idx + len(g)])
        idx += len(g)

    n_total = len(all_data)
    n_comparisons = len(group_arrays) * (len(group_arrays) - 1) // 2

    comparisons = []
    for i in range(len(group_arrays)):
        for j in range(i + 1, len(group_arrays)):
            n_i, n_j = len(group_arrays[i]), len(group_arrays[j])
            r_i, r_j = np.mean(group_ranks[i]), np.mean(group_ranks[j])

            se = np.sqrt(n_total * (n_total + 1) / 12 * (1 / n_i + 1 / n_j))
            z = (r_i - r_j) / se
            p = 2 * scipy_stats.norm.sf(abs(z))
            p_adj = min(p * n_comparisons, 1.0)

            comparisons.append(
                {
                    "group1": names[i],
                    "group2": names[j],
                    "mean_rank_diff": float(r_i - r_j),
                    "z_statistic": float(z),
                    "p_value": float(p),
                    "p_adj": float(p_adj),
                    "reject": p_adj < 0.05,
                }
            )

    return comparisons


# EOF
