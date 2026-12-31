#!/usr/bin/env python3
# Timestamp: "2026-02-17"
# File: scitex/stats/_dispatch.py
"""Unified statistical test dispatcher.

Provides ``run_test()`` — a single entry-point that routes a test name
to the corresponding ``stx.stats.test_*()`` function, normalises the
result for JSON serialisation, and optionally captures a plot.
"""

from __future__ import annotations

import inspect
import os
from typing import Any, Dict, List, Literal, Optional, Union

import numpy as np

__FILE__ = __file__
__DIR__ = os.path.dirname(__FILE__)

# ---------------------------------------------------------------------------
# Test categories — determines how arguments are routed
# ---------------------------------------------------------------------------

# Which tests take ``alternative`` is read from their signatures, never listed
# here: see ``check_alternative``.

# Tests that accept (x, y)
_TWO_SAMPLE = {
    "ttest",
    "ttest_ind",
    "ttest_welch",
    "brunnermunzel",
    "brunner_munzel",
    "mannwhitneyu",
    "mann_whitney",
    "ks_2samp",
    "pearson",
    "spearman",
    "kendall",
}

# Paired tests that accept (x, y)
_PAIRED = {"ttest_rel", "ttest_paired", "wilcoxon"}

# Tests that accept (data,) only
_ONE_SAMPLE = {"shapiro", "ks_1samp"}

# Tests that accept (data, popmean=...)
_ONE_SAMPLE_MEAN = {"ttest_1samp"}

# Tests that accept (groups,)
_GROUP = {"anova", "welch_anova", "kruskal"}

# Tests that accept np.column_stack(groups) as first positional
_STACKED_GROUP = {"friedman", "anova_rm"}

# Contingency-table tests
_CONTINGENCY = {"chi2", "fisher", "mcnemar"}

# NaN must be excluded position-wise across all inputs for these
_NAN_PAIRWISE = _PAIRED | _STACKED_GROUP | {"pearson", "spearman", "kendall"}

# Canonical name mapping — aliases to the function name in stx.stats
_ALIASES = {
    "ttest": "test_ttest_ind",
    "ttest_ind": "test_ttest_ind",
    "ttest_welch": "test_ttest_ind",
    "ttest_rel": "test_ttest_rel",
    "ttest_paired": "test_ttest_rel",
    "ttest_1samp": "test_ttest_1samp",
    "anova": "test_anova",
    "welch_anova": "test_welch_anova",
    "anova_rm": "test_anova_rm",
    "brunnermunzel": "test_brunner_munzel",
    "brunner_munzel": "test_brunner_munzel",
    "mannwhitneyu": "test_mannwhitneyu",
    "mann_whitney": "test_mannwhitneyu",
    "wilcoxon": "test_wilcoxon",
    "kruskal": "test_kruskal",
    "friedman": "test_friedman",
    "chi2": "test_chi2",
    "fisher": "test_fisher",
    "mcnemar": "test_mcnemar",
    "shapiro": "test_shapiro",
    "ks_1samp": "test_ks_1samp",
    "ks_2samp": "test_ks_2samp",
    "pearson": "test_pearson",
    "spearman": "test_spearman",
    "kendall": "test_kendall",
}

# Names given by ``recommend_tests`` where they differ from the names above
_RECOMMENDED = {
    "anova_oneway": "anova",
    "anova_rm_oneway": "anova_rm",
    "anova_twoway": "anova_2way",
    "chi2_independence": "chi2",
    "fisher_exact": "fisher",
    "pearsonr": "pearson",
    "spearmanr": "spearman",
}


def _short_name(test_name: str) -> str:
    """The name used here for a test, also when it was named as ``recommend_tests`` does."""
    return _RECOMMENDED.get(test_name, test_name)


def _unknown_test(test_name: str) -> str:
    """The words of the refusal; a test that has its own function is told by name."""
    import scitex_stats

    function = f"test_{_short_name(test_name)}"
    if function in scitex_stats.__all__:
        return f"run_test does not run {test_name}; call scitex_stats.{function}() directly."
    if test_name == "anova_twoway_mixed":
        return "scitex-stats has no mixed-design ANOVA; run it with another program."
    return f"Unknown test: {test_name}. Available: {', '.join(sorted(_ALIASES))}"


ALTERNATIVES = ("two-sided", "greater", "less")


def has_alternative(func) -> bool:
    """Whether a test function takes ``alternative`` (a one-sided form exists)."""
    return "alternative" in inspect.signature(func).parameters


def check_alternative(func, test_name: str, alternative: str) -> Dict[str, str]:
    """The keyword to pass to *func*, or a ``ValueError`` if it cannot be honoured.

    A test without a one-sided form refuses ``"greater"`` and ``"less"``; it
    must never answer such a request with its ordinary p-value.
    """
    if alternative not in ALTERNATIVES:
        raise ValueError(
            f"Unknown alternative: {alternative!r}. Use one of {', '.join(ALTERNATIVES)}."
        )
    if has_alternative(func):
        return {"alternative": alternative}
    if alternative != "two-sided":
        raise ValueError(
            f"{test_name} has no one-sided form; alternative={alternative!r} is not "
            "supported. Use alternative='two-sided'."
        )
    return {}


def check_count(
    test_name: str, given: int, least: int, most: Optional[int] = None, what: str = "group"
) -> None:
    """Refuse a number of samples the test cannot use; none is ever left out silently."""
    if given >= least and (most is None or given <= most):
        return
    needed = f"exactly {least}" if most == least else f"at least {least}"
    plural = "" if most == least == 1 else "s"
    raise ValueError(f"{test_name} needs {needed} {what}{plural}, got {given}")


def _check_slots(test_name: str, data, data2, groups) -> None:
    """Every sample given must be one the test reads, and none may be missing."""
    n_data = sum(x is not None for x in (data, data2))
    n_groups = 0 if groups is None else len(groups)
    if test_name in _CONTINGENCY:
        if n_data and n_groups:
            raise ValueError(
                f"{test_name} takes its table either as groups or as data, got both"
            )
        if data is not None and data2 is None:  # the whole table as one array
            return
        check_count(test_name, n_data + n_groups, 2, what="table row")
    elif test_name in _TWO_SAMPLE | _PAIRED:
        check_count(test_name, n_data + n_groups, 2, 2, what="sample")
        if n_groups:
            raise ValueError(f"{test_name} takes its two samples as data and data2, not as groups")
    elif test_name in _ONE_SAMPLE | _ONE_SAMPLE_MEAN:
        check_count(test_name, n_data + n_groups, 1, 1, what="sample")
        if data is None:
            raise ValueError(f"{test_name} takes its sample as data")
    else:
        if n_data:
            raise ValueError(f"{test_name} takes its samples as groups, not as data or data2")
        check_count(test_name, n_groups, 3 if test_name in _STACKED_GROUP else 2)


def available_tests() -> List[str]:
    """Return sorted list of canonical test names accepted by ``run_test``.

    Returns
    -------
    list of str
        Accepted test name strings (including aliases).
    """
    return sorted(_ALIASES.keys())


def run_test(
    test_name: str,
    data: Optional[Union[np.ndarray, list]] = None,
    data2: Optional[Union[np.ndarray, list]] = None,
    groups: Optional[List[Union[np.ndarray, list]]] = None,
    alternative: Literal["two-sided", "greater", "less"] = "two-sided",
    plot: bool = False,
    popmean: float = 0,
    return_as: str = "dict",
    json_safe: bool = True,
    group_names: Optional[List[str]] = None,
    nan_policy: Literal["omit", "raise"] = "omit",
    plot_spec: bool = False,
    embed_inputs: bool = True,
    **kwargs: Any,
) -> Dict[str, Any]:
    """Run a statistical test by name and return a normalised result dict.

    Parameters
    ----------
    test_name : str
        Name of the test (e.g. ``"ttest_ind"``, ``"anova"``).
        See :func:`available_tests` for the full list including aliases.
        The names given by ``recommend_tests`` are accepted too.
    data : array-like, optional
        Primary data array, or the complete two-dimensional contingency table
        for the chi-square, Fisher and McNemar tests.
    data2 : array-like, optional
        Second data array (for two-sample / paired tests).
    groups : list of array-like, optional
        List of group arrays (for ANOVA, Kruskal, etc.). A sample that the
        test does not use, or one missing, raises ``ValueError``.
    alternative : str, default ``"two-sided"``
        Alternative hypothesis. A test without a one-sided form (ANOVA,
        chi-square, Shapiro-Wilk, ...) raises ``ValueError`` for
        ``"greater"`` or ``"less"``.
    plot : bool, default ``False``
        Whether to generate a plot.
    popmean : float, default ``0``
        Population mean for one-sample t-test.
    return_as : str, default ``"dict"``
        Passed through to the underlying test function.
    json_safe : bool, default ``True``
        If True, apply :func:`to_json_safe` to the result.
    group_names : list of str, optional
        Labels for the per-group descriptives (default: the test's variable
        names, else "Group 1", "Group 2", ...).
    nan_policy : {"omit", "raise"}, default ``"omit"``
        ``"omit"`` excludes NaN (pairwise for paired / correlation / Friedman
        designs) and reports every exclusion in ``result["input_integrity"]``;
        ``"raise"`` rejects NaN. Infinite, non-numeric and empty inputs always
        raise :class:`~scitex_stats._provenance.InputIntegrityError`.
    plot_spec : bool, default ``False``
        Attach ``result["plot_spec"]``, the neutral plot spec (see
        :func:`scitex_stats.plot_spec`), including the raw data.
    embed_inputs : bool, default ``True``
        Embed the input values in ``result["provenance"]`` (up to
        ``EMBED_MAX_VALUES``) so :func:`scitex_stats.verify` can recompute
        alone. ``False`` keeps only their hashes; pass the data to ``verify``.
    **kwargs
        Additional keyword arguments forwarded to the test function.

    Returns
    -------
    dict
        Test result dictionary. When *json_safe* is True, all numpy
        scalars are converted to Python types and a ``formatted`` key
        is added. Dict results also carry ``input_integrity`` and a
        ``provenance`` receipt checkable with :func:`scitex_stats.verify`.

    Raises
    ------
    ValueError
        If *test_name* is not recognised, or *alternative* is not one the test has.
    """
    import scitex_stats.tests as _tests
    from scitex_stats import _provenance

    if _short_name(test_name) not in _ALIASES:
        raise ValueError(_unknown_test(test_name))
    test_name = _short_name(test_name)

    _check_slots(test_name, data, data2, groups)
    func_name = _ALIASES[test_name]
    func = getattr(_tests, func_name)
    if test_name == "ttest_welch":
        kwargs.setdefault("equal_var", False)

    if test_name in _NAN_PAIRWISE:
        from scitex_stats._utils._paired import require_same_labels

        require_same_labels(data, data2, *(groups or []))

    slots = _provenance.input_names(groups)
    raw, used, integrity = _provenance.sanitize_inputs(
        {"data": data, "data2": data2, **dict(zip(slots, groups or []))},
        paired=test_name in _NAN_PAIRWISE,
        table=test_name in _CONTINGENCY,
        nan_policy=nan_policy,
    )

    used_groups = [used[k] for k in slots] if groups is not None else None

    # Route arguments based on test category
    result = _call_test(
        func,
        test_name,
        data=used.get("data"),
        data2=used.get("data2"),
        groups=used_groups,
        alternative=alternative,
        plot=plot,
        popmean=popmean,
        return_as=return_as,
        **kwargs,
    )

    # Some test functions return (result, fig) tuples
    if isinstance(result, tuple):
        result = result[0]

    if test_name in _STACKED_GROUP and "n_dropped" in result:
        # Every condition loses the same rows. Count each excluded subject once.
        result["n_dropped"] += integrity["inputs"][slots[0]]["n_excluded"]

    if isinstance(result, dict) and "descriptives" not in result:
        from scitex_stats._utils._group_descriptives import group_descriptives

        desc = group_descriptives(
            test_name, used.get("data"), used.get("data2"), used_groups, result, group_names
        )
        if desc:
            result["descriptives"] = desc

    if plot_spec and isinstance(result, dict):
        from scitex_stats._plot import build_plot_spec

        result["plot_spec"] = build_plot_spec(
            result, data=used.get("data"), data2=used.get("data2"), groups=used_groups,
            group_names=group_names, popmean=popmean if test_name == "ttest_1samp" else None,
        )

    if json_safe:
        from scitex_stats._utils._serialize import to_json_safe

        result = to_json_safe(result)

    if isinstance(result, dict):
        result["input_integrity"] = integrity
    return _provenance.attach(
        result,
        api="run_test",
        test_name=test_name,
        function=func_name,
        parameters={
            "alternative": alternative,
            "popmean": popmean,
            "return_as": return_as,
            "json_safe": json_safe,
            "nan_policy": nan_policy,
            "group_names": group_names,
            **kwargs,
        },
        raw_inputs=raw,
        embed_inputs=embed_inputs,
    )


def _call_test(
    func,
    test_name: str,
    *,
    data,
    data2,
    groups,
    alternative,
    plot,
    popmean,
    return_as,
    **kwargs,
):
    """Dispatch to the correct test function with proper arguments."""
    common = {"plot": plot, "return_as": return_as}
    common.update(kwargs)
    common.update(check_alternative(func, test_name, alternative))

    if test_name in _TWO_SAMPLE:
        return func(data, data2, **common)

    if test_name in _PAIRED:
        return func(data, data2, **common)

    if test_name in _ONE_SAMPLE:
        return func(data, **common)

    if test_name in _ONE_SAMPLE_MEAN:
        return func(data, popmean=popmean, **common)

    if test_name in _GROUP:
        return func(groups, **common)

    if test_name in _STACKED_GROUP:
        return func(np.column_stack(groups), **common)

    if test_name in _CONTINGENCY:
        if groups is not None:
            table = np.array(groups, dtype=float)
        elif data2 is None:
            table = data
        else:
            table = np.vstack([data, data2])
        return func(table, **common)

    raise ValueError(f"No dispatch rule for test: {test_name}")


__all__ = ["run_test", "available_tests"]

# EOF
