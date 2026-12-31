"""Recreate changed fields of a public 1.7.1 result for receipt comparison."""

from math import isclose

import numpy as np

from .._provenance import sanitize_inputs
from ._verify_tolerance import RELATIVE_TOLERANCE


def historical_fields(prov, fresh, inputs):
    """Derive the old fields from the current calculation and checked inputs."""
    if prov.get("versions", {}).get("scitex-stats") != "1.7.1":
        return {}

    test = prov["test"]
    function = test.get("function")
    if function in {
        "test_brunner_munzel",
        "test_kruskal",
        "test_mannwhitneyu",
        "test_wilcoxon",
    }:
        return _rank_fields(function, test["parameters"], fresh)

    if prov["api"] != "mcp.run_test" or inputs is None:
        return {}
    if function in {"test_anova_rm", "test_anova_2way", "test_fisher"}:
        _, used, _ = sanitize_inputs(
            inputs,
            paired=function != "test_fisher",
            table=function == "test_fisher",
            nan_policy=test["parameters"].get("nan_policy", "omit"),
        )
        groups = [used[f"data[{i}]"] for i in range(len(used))]
        if function == "test_anova_rm":
            prior = _anova_rm(groups, fresh["alpha"])
            return _agree_after_centering(prior, fresh)
        if function == "test_anova_2way":
            return _anova_2way(groups, fresh["effects"])
        a, b, c, d = np.asarray(groups).ravel()
        if not all((a + b, c + d, a + c, b + d)):
            return _undefined_fisher(a, b, c, d, fresh["alpha"])
    return {}


def _rank_fields(function, parameters, fresh):
    from ._apa._render import apa_render

    direction = parameters.get("alternative", "two-sided")
    relation = {"two-sided": "=", "greater": "≤", "less": "≥"}[direction]
    x, y = fresh.get("var_x", "x"), fresh.get("var_y", "y")
    if function == "test_brunner_munzel":
        fields = {"H0": f"P({x} > {y}) {relation} 0.5"}
    elif function == "test_kruskal":
        fields = {
            "H0": "All groups have the same population median",
            "effect_size_metric": "epsilon-squared",
        }
        if "formatted" in fresh:
            fields["formatted"] = fresh["formatted"].replace(
                "eta-squared =", "epsilon-squared ="
            )
    elif function == "test_mannwhitneyu":
        fields = {"H0": f"Distributions of {x} and {y} have equal medians"}
        if "recommendation" in fresh:
            fields["recommendation"] = (
                f"{x} and {y} have significantly different medians."
                if fresh["significant"]
                else "No significant difference in medians detected."
            )
    else:
        x, y = fresh.get("var_x", "before"), fresh.get("var_y", "after")
        fields = {"H0": f"median({x} - {y}) {relation} 0"}

    if "apa" in fresh:
        fields["apa"] = apa_render({**fresh, **fields})
    return fields


def _agree_after_centering(prior, fresh):
    """Match the exact old numbers only where both ANOVA calculations agree."""
    return {
        key: value
        for key, value in prior.items()
        if isinstance(fresh.get(key), (float, np.floating))
        and isclose(value, fresh[key], rel_tol=RELATIVE_TOLERANCE)
    }


def _anova_rm(groups, alpha):
    from scipy.stats import f

    from ..tests.parametric._anova_helpers import partial_eta_squared
    from ..tests.parametric._test_anova_rm import _epsilons, mauchly_sphericity

    order = sorted(range(len(groups)), key=lambda i: f"cond_{i}")
    data = np.column_stack([groups[i] for i in order])
    n_subjects, n_conditions = data.shape
    grand_mean = data.mean()
    ss_total = np.sum((data - grand_mean) ** 2)
    ss_subjects = n_conditions * np.sum((data.mean(axis=1) - grand_mean) ** 2)
    ss_conditions = n_subjects * np.sum((data.mean(axis=0) - grand_mean) ** 2)
    ss_error = ss_total - ss_subjects - ss_conditions
    if ss_error <= 0:
        return {}

    df_conditions = n_conditions - 1
    df_error = df_conditions * (n_subjects - 1)
    statistic = (ss_conditions / df_conditions) / (ss_error / df_error)
    epsilon = 1.0
    if n_conditions > 2:
        gg, _, _ = _epsilons(data)
        if gg is not None:
            p = mauchly_sphericity(data)[2] if n_subjects >= n_conditions else np.nan
            if np.isnan(p) or p < alpha:
                epsilon = gg
    return {
        "statistic": float(statistic),
        "p_value": float(f.sf(statistic, df_conditions * epsilon, df_error * epsilon)),
        "effect_size": float(partial_eta_squared(ss_conditions, ss_error)),
    }


def _anova_2way(groups, effects):
    from scipy.stats import f

    from ..tests.parametric._anova_helpers import (
        partial_eta_squared,
        two_way_sums_of_squares,
    )

    y, a, b = groups
    _, ai = np.unique(a, return_inverse=True)
    _, bi = np.unique(b, return_inverse=True)
    cell = ai, bi
    counts = np.zeros((ai.max() + 1, bi.max() + 1))
    np.add.at(counts, cell, 1)
    grand = np.average(y)
    sums = np.zeros_like(counts)
    np.add.at(sums, cell, y - grand)
    means = grand + sums / counts
    ss_error = np.sum((y - means[cell]) ** 2)
    if ss_error <= 0:
        return {}
    sums_of_squares = two_way_sums_of_squares(means, counts)
    prior = []
    for effect, ss in zip(effects, sums_of_squares, strict=True):
        df_effect, df_error = effect["df_effect"], effect["df_error"]
        statistic = (ss / df_effect) / (ss_error / df_error)
        numbers = {
            "statistic": float(statistic),
            "p_value": float(f.sf(statistic, df_effect, df_error)),
            "effect_size": float(partial_eta_squared(ss, ss_error)),
        }
        prior.append({**effect, **_agree_after_centering(numbers, effect)})
    return {"effects": prior}


def _undefined_fisher(a, b, c, d, alpha):
    from scipy.stats import norm

    a, b, c, d = a + 0.5, b + 0.5, c + 0.5, d + 0.5
    log_odds = np.log((a * d) / (b * c))
    width = norm.ppf(1 - alpha / 2) * np.sqrt(1 / a + 1 / b + 1 / c + 1 / d)
    return {
        "ci_lower": float(np.exp(log_odds - width)),
        "ci_upper": float(np.exp(log_odds + width)),
    }
