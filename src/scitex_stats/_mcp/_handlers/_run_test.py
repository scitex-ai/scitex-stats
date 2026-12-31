#!/usr/bin/env python3
# Timestamp: 2026-02-11
# File: src/scitex/stats/_mcp/_handlers/_run_test.py

"""Statistical test execution handler.

Delegates to scitex.stats.tests functions (single source of truth)
and converts their rich output to MCP format.
"""

from __future__ import annotations

import asyncio
from datetime import datetime

import numpy as np

__all__ = ["run_test_handler", "run_test_sync"]

# =============================================================================
# Test Dispatch Registry - Maps MCP test names to (category, function_name)
# =============================================================================

_TEST_DISPATCH = {
    # Parametric tests
    "ttest_ind": ("parametric", "test_ttest_ind"),
    "ttest_welch": ("parametric", "test_ttest_ind"),
    "levene": ("scipy", "levene"),
    "ttest_paired": ("parametric", "test_ttest_rel"),
    "ttest_rel": ("parametric", "test_ttest_rel"),
    "ttest_1samp": ("parametric", "test_ttest_1samp"),
    "anova": ("parametric", "test_anova"),
    "anova_rm": ("parametric", "test_anova_rm"),
    "welch_anova": ("parametric", "test_welch_anova"),
    "anova_2way": ("parametric", "test_anova_2way"),
    # Nonparametric tests
    "brunner_munzel": ("nonparametric", "test_brunner_munzel"),
    "mannwhitneyu": ("nonparametric", "test_mannwhitneyu"),
    "wilcoxon": ("nonparametric", "test_wilcoxon"),
    "kruskal": ("nonparametric", "test_kruskal"),
    "friedman": ("nonparametric", "test_friedman"),
    # Correlation tests
    "pearson": ("correlation", "test_pearson"),
    "spearman": ("correlation", "test_spearman"),
    "kendall": ("correlation", "test_kendall"),
    "theilsen": ("correlation", "test_theilsen"),
    # Categorical tests
    "chi2": ("categorical", "test_chi2"),
    "fisher_exact": ("categorical", "test_fisher"),
    "mcnemar": ("categorical", "test_mcnemar"),
    "cochran_q": ("categorical", "test_cochran_q"),
    # Normality tests
    "shapiro": ("normality", "test_shapiro"),
    "normality": ("normality", "test_normality"),
    "ks_1samp": ("normality", "test_ks_1samp"),
    "ks_2samp": ("normality", "test_ks_2samp"),
}


def tool_name(test_name: str) -> str:
    """The name this tool runs a test by, given that name or the one ``recommend_tests`` uses."""
    from scitex_stats._dispatch import _short_name

    return test_name if test_name in _TEST_DISPATCH else _short_name(test_name)


# Tests that need special input handling
_TWO_GROUP = {
    "ttest_ind",
    "ttest_welch",
    "ttest_paired",
    "ttest_rel",
    "brunner_munzel",
    "mannwhitneyu",
    "wilcoxon",
    "pearson",
    "spearman",
    "kendall",
    "theilsen",
    "ks_2samp",
}
_ONE_SAMPLE = {"ttest_1samp", "shapiro", "normality", "ks_1samp"}
_MULTI_GROUP = {"anova", "welch_anova", "kruskal"}
_CONTINGENCY = {"chi2", "fisher_exact", "mcnemar"}
_DATAFRAME_REQUIRED = {"anova_rm", "friedman", "cochran_q"}
#: Data arrays per test: (least, most); None = no upper limit.
_COUNTS = {
    "levene": (2, None),
    **dict.fromkeys(_TWO_GROUP, (2, 2)),
    **dict.fromkeys(_ONE_SAMPLE, (1, 1)),
    **dict.fromkeys(_MULTI_GROUP, (2, None)),
    "chi2": (2, None),
    "fisher_exact": (2, 2),
    "mcnemar": (2, 2),
    "anova_rm": (2, None),
    "friedman": (3, None),
    "cochran_q": (3, None),
    "anova_2way": (3, 3),
}
# NaN excluded position-wise across every column for these designs
_NAN_PAIRWISE = {
    "ttest_paired",
    "ttest_rel",
    "wilcoxon",
    "pearson",
    "spearman",
    "kendall",
    "theilsen",
    "anova_rm",
    "anova_2way",
    "friedman",
    "cochran_q",
}


async def run_test_handler(  # noqa: C901
    test_name: str,
    data: list[list[float]] | None = None,
    data_file: str | None = None,
    columns: list[str] | None = None,
    alternative: str = "two-sided",
    sep: str | None = None,
    group_col: str | None = None,
    value_col: str | None = None,
) -> dict:
    """Execute a statistical test by delegating to scitex.stats.tests.

    Parameters
    ----------
    test_name : str
        MCP test name (e.g., "ttest_ind", "pearson", "fisher_exact").
    data : list[list[float]], optional
        Data arrays. Interpretation depends on test type:
        - Two-group tests: [[group1...], [group2...]]
        - One-sample tests: [[sample...]]
        - Multi-group tests: [[g1...], [g2...], [g3...], ...]
        - Contingency: [[row1...], [row2...]] (2D table)
        - Repeated measures: [[condition1...], [condition2...], ...] (wide format)
        - anova_2way: [[values...], [level of factor A...], [level of factor B...]],
          one entry per observation, the levels as numeric codes; from a file,
          ``columns=[value, factor_a, factor_b]`` and the levels may be text
        A number of arrays (or columns) the test does not use is an error.
    data_file : str, optional
        Path to CSV file. Use with ``columns`` instead of ``data``.
    columns : list[str], optional
        Column names to extract from ``data_file``.
    group_col, value_col : str, optional
        For a ``data_file`` with one row per value, instead of ``columns``: one
        data array per group, in order of first appearance (as in the report).
        Refused for paired tests and tables of counts.
    sep : str or None, optional
        Hard file separator (``" "`` = whitespace runs); None estimates
        (tab/comma/semicolon/pipe/space, ``.tsv`` keeps tab).
    alternative : str
        Alternative hypothesis: "two-sided", "less", or "greater". A test
        without a one-sided form returns an error for the last two.
    """
    try:
        test_name = tool_name(test_name)
        source = None
        # Resolve data from CSV if needed
        if group_col or value_col:
            if (
                data is not None
                or columns
                or not data_file
                or not (group_col and value_col)
            ):
                raise ValueError(
                    "Pass group_col and value_col together with data_file, without data or columns."
                )
            data, source = _split_by_group(
                test_name, data_file, group_col, value_col, sep
            )
        elif data_file and columns:
            from scitex_stats._utils._csv_support import _load_file

            factors = columns[1:] if test_name == "anova_2way" else ()
            df = _load_file(data_file, sep=sep, labels=factors)
            missing = [c for c in columns if c not in df.columns]
            if missing:
                raise ValueError(
                    f"Columns not found: {missing}. Available: {list(df.columns)}"
                )
            _refuse_one_row_per_value(test_name, df, columns)
            # NaN is kept so the integrity report can say what was excluded.
            source = {"data_file": str(data_file), "columns": list(columns)}
            if test_name == "anova_2way":
                df, source["factor_levels"] = _code_factor_levels(df, columns[1:])
                source["rows_without_group"] = int(
                    df[columns[1:]].isna().any(axis=1).sum()
                )
            data = [df[col].tolist() for col in columns]
        elif data is None:
            if data_file:
                from scitex_stats._utils._csv_support import _load_file

                _refuse_one_row_per_value(
                    test_name, _load_file(data_file, sep=sep), None
                )
            raise ValueError("Provide 'data' or 'data_file'+'columns'")

        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None,
            lambda: run_test_sync(
                test_name,
                data=data,
                alternative=alternative,
                source=source,
                rows_without_group=(source or {}).get("rows_without_group") or None,
            ),
        )
        return {**result, "timestamp": datetime.now().isoformat()}

    except Exception as e:
        return {"success": False, "error": str(e)}


def _refuse_one_row_per_value(test_name, df, columns):
    """Say what to pass when the file is one group column and one number column."""
    from scitex_stats._utils._long_table import one_text_one_number

    if test_name in _NAN_PAIRWISE or test_name in _CONTINGENCY:
        return
    found = one_text_one_number(df)
    if found and (columns is None or found[0] in columns):
        raise ValueError(
            f"This file has one row per value: pass group_col={found[0]!r} and "
            f"value_col={found[1]!r} instead of columns."
        )


def _split_by_group(test_name, data_file, group_col, value_col, sep):
    """One array per group, split and ordered as the report does it."""
    from scitex_stats._utils._csv_support import _load_file
    from scitex_stats.reporting._pdf._inputs import _columns

    if test_name in _NAN_PAIRWISE or test_name in _CONTINGENCY:
        if test_name in _CONTINGENCY:
            instead = "it takes counts: pass columns of counts or the table as data"
        elif test_name in {"pearson", "spearman", "kendall", "theilsen"}:
            instead = "pass columns, one per variable"
        elif test_name == "anova_2way":
            instead = "pass columns=[value, factor_a, factor_b]"
        else:
            instead = (
                "pass columns, one per condition, or use generate_report with design='within', "
                "group_col, value_col and subject_col"
            )
        raise ValueError(
            f"{test_name} does not take group_col and value_col, because rows cannot be "
            f"matched without a subject: {instead}."
        )
    df = _load_file(data_file, sep=sep, labels=[group_col])
    missing = [c for c in (group_col, value_col) if c not in df.columns]
    if missing:
        raise ValueError(f"Columns not found: {missing}. Available: {list(df.columns)}")
    from scitex_stats._utils._no_group import leave_out_unnamed, left_out_sentence

    named, left = leave_out_unnamed(df, [group_col])
    groups = _columns(named, {"group_col": group_col, "value_col": value_col})
    if left and len(groups) < 2 and test_name not in _ONE_SAMPLE:
        raise ValueError(
            f"Fewer than two groups remain: {left_out_sentence(left, len(df))}."
        )
    source = {
        "data_file": str(data_file),
        "group_col": group_col,
        "value_col": value_col,
        "groups": list(groups),
        "rows_without_group": left,
    }
    return list(groups.values()), source


def _check_samples(name, samples):
    """Validate the observations left after the requested omission policy."""
    if name in _CONTINGENCY:
        # Rows are contingency counts, not a list of independent samples.
        return
    if name == "anova_2way":
        # The two factor columns are labels, not measurements.
        samples = samples[:1]
    smallest = min(map(len, samples))
    if name == "ttest_welch" and smallest < 2:
        raise ValueError(f"{name} needs at least two observations per group.")
    if name == "ttest_ind" and (smallest == 0 or sum(map(len, samples)) <= 2):
        raise ValueError(
            "Student's t-test needs two nonempty groups and positive residual degrees of freedom."
            " Add observations before running the test."
        )
    if name in {"shapiro", "normality"}:
        minimum = 3
    elif name in {
        "ttest_ind",
        "mannwhitneyu",
        "kruskal",
        "ks_1samp",
        "ks_2samp",
        "wilcoxon",
        "anova",
        "levene",
    }:
        minimum = 1
    else:
        minimum = 2
    if smallest < minimum:
        raise ValueError(
            f"{name} needs at least {minimum} usable observations per sample. "
            "Add observations or check for missing values."
        )
    if name in {"pearson", "spearman", "kendall"} and any(
        np.ptp(s) == 0 for s in samples
    ):
        raise ValueError(
            f"{name} needs variation in each column. Check the input columns."
        )
    if name == "theilsen" and np.ptp(samples[0]) == 0:
        raise ValueError("Theil-Sen needs distinct x values. Check the first column.")
    # The t and F tests with an explicit undefined result explain it themselves.
    needs_spread = {"levene", "shapiro", "normality", "anova_2way"}
    if name in needs_spread and not any(np.ptp(s) for s in samples):
        raise ValueError(
            f"{name} needs variation in the measurements. Check the input data."
        )


# Exact boundary cases where the ordinary report also tries to estimate
# quantities (for example, within-group variances) the data cannot support.
def _small_result(name, samples, options):
    """Use a direct reference test if a secondary estimate needs more data."""
    from scipy import stats

    smallest = min(map(len, samples))
    if (
        name in {"ttest_ind", "anova"}
        and smallest < 3
        and all(np.ptp(s) == 0 for s in samples)
    ):
        # Let the ordinary test explain why the error variance is zero.
        return None
    if name == "ks_1samp" and smallest < 3:
        answer = stats.ks_1samp(samples[0], stats.norm.cdf, **options)
        label, symbol = "One-sample Kolmogorov-Smirnov vs standard normal", "D"
    elif name == "pearson" and smallest == 2:
        answer = stats.pearsonr(*samples, **options)
        label, symbol = "Pearson correlation", "r"
    elif name == "anova" and smallest < 3:
        answer = stats.f_oneway(*samples, **options)
        label, symbol = "One-way ANOVA", "F"
    elif name == "ttest_ind" and smallest == 1:
        answer = stats.ttest_ind(*samples, **options)
        return {
            "test_method": "Student's t-test (independent samples)",
            "statistic": float(answer.statistic),
            "statistic_name": "t",
            "pvalue": float(answer.pvalue),
            "df": int(answer.df),
            "power": None,
        }
    else:
        return None
    return {
        "test_method": label,
        "statistic": float(answer.statistic),
        "statistic_name": symbol,
        "pvalue": float(answer.pvalue),
    }


#: Added to a result whose odds ratio has no finite value.
INFINITE_ODDS = "Infinite odds ratio because the denominator is zero."


def _check_outcome(name, report, undefined_odds=False):
    """Accept an explained absence, but reject an invalid numerical result.

    ``undefined_odds`` keeps the NaN odds ratio of a table with an empty row or column,
    as :func:`scitex_stats.verify` needs it for results saved by 1.7.1.
    """
    if name == "theilsen":
        # This estimate has a slope and confidence interval rather than a p-value.
        if not all(
            np.isfinite(report[x])
            for x in ("slope", "intercept", "low_slope", "high_slope")
        ):
            raise ValueError(
                "Theil-Sen returned incomplete estimates. Check the distinct x values and sample size."
            )
        return
    if "effects" in report and not report["effects"]:
        raise ValueError(
            "No ANOVA effects were estimable. Check the observations in each cell."
        )
    # Only a backend explanation and two explicit nulls count as undefined.
    if (
        report.get("undefined")
        and report["statistic"] is None
        and report["p_value"] is None
    ):
        return
    for row in report.get("effects", [report]):
        p = row.get("p_value")
        statistic = row.get("statistic")
        if p is None or not np.isfinite(p) or not 0 <= p <= 1:
            raise ValueError(
                f"{name} could not compute a finite p-value. Check sample sizes and variation."
            )
        # An infinite sample odds ratio can have a valid exact p-value.
        # Use a string in both fields so strict JSON preserves the direction.
        if name == "fisher_exact" and statistic is not None and np.isposinf(statistic):
            row["statistic"] = "Infinity"
            if row.get("effect_size") == np.inf:
                row["effect_size"] = "Infinity"
            row["warning"] = INFINITE_ODDS
            continue
        if (
            name == "fisher_exact"
            and undefined_odds
            and statistic is not None
            and np.isnan(statistic)
        ):
            continue
        if statistic is None or not np.isfinite(statistic):
            raise ValueError(
                f"{name} could not compute a finite statistic. Check sample sizes and tied observations."
            )


def run_test_sync(
    test_name: str,
    data: list,
    alternative: str = "two-sided",
    nan_policy: str = "omit",
    source: dict | None = None,
    rows_without_group: int | None = None,
    undefined_odds: bool = False,
) -> dict:
    """Synchronous core of the MCP ``run_test`` tool, with integrity report and receipt.

    ``undefined_odds`` is for ``verify`` only, see :func:`_check_outcome`.
    """
    from scitex_stats import _provenance, tests
    from scitex_stats._dispatch import check_alternative, check_count
    from scitex_stats._utils._serialize import finite_json_values

    test_name = tool_name(test_name)
    if test_name not in _TEST_DISPATCH:
        raise ValueError(
            f"Unknown test: {test_name}. "
            f"Available: {', '.join(sorted(_TEST_DISPATCH.keys()))}"
        )

    category, func_name = _TEST_DISPATCH[test_name]
    if test_name == "levene":
        from scipy.stats import levene as test_func
    else:
        test_func = getattr(getattr(tests, category), func_name)
    check_count(test_name, len(data), *_COUNTS[test_name], what="data array")
    names = [f"data[{i}]" for i in range(len(data))]
    raw, used, integrity = _provenance.sanitize_inputs(
        dict(zip(names, data)),
        paired=test_name in _NAN_PAIRWISE,
        table=test_name in _CONTINGENCY,
        nan_policy=nan_policy,
    )
    groups = [used[n] for n in names]
    _check_samples(test_name, groups)

    # {"alternative": ...} for a test that has it; any other refuses a one-sided request.
    direction = check_alternative(test_func, test_name, alternative)

    # Call the test function with appropriate arguments
    if test_name in {"ttest_ind", "ttest_welch"}:
        direction["equal_var"] = test_name == "ttest_ind"

    boundary = _small_result(test_name, groups, direction)
    if boundary is not None:
        result = boundary
    elif test_name == "levene":
        direction["center"] = "median"
        stat, pvalue = test_func(*groups, **direction)
        result = {
            "test_method": "Brown-Forsythe (median-centered Levene)",
            "statistic": float(stat),
            "statistic_name": "F",
            "pvalue": float(pvalue),
            "significant": bool(pvalue < 0.05),
        }
    elif test_name == "anova_2way":
        result = _call_two_way(test_func, groups)
    elif test_name in _TWO_GROUP:
        result = test_func(groups[0], groups[1], **direction)
    elif test_name in _ONE_SAMPLE:
        result = test_func(groups[0], **direction)
    elif test_name in _MULTI_GROUP:
        result = test_func(groups, **direction)
    elif test_name in _CONTINGENCY:
        result = test_func(np.array(groups), **direction)
    elif test_name in _DATAFRAME_REQUIRED:
        result = _call_dataframe_test(test_func, groups, test_name)
    else:
        raise ValueError(f"No dispatch rule for test: {test_name}")

    out = {
        "success": True,
        "test_name": test_name,
        "alternative": alternative,
        **_to_mcp(test_name, result),
        "input_integrity": integrity,
    }
    _check_outcome(test_name, out, undefined_odds)
    if test_name not in _CONTINGENCY and min(map(len, groups)) < 3:
        # A return value can contain NumPy count and significance scalars.
        for field, value in out.items():
            if isinstance(value, np.generic):
                out[field] = value.item()
        out["warning"] = (
            f"Very small sample (minimum n={min(map(len, groups))}). "
            "Check the assumptions and prefer an exact test "
            "where available. Some interval or power estimates may be unavailable."
        )
    if test_name in {"ttest_ind", "ttest_welch"}:
        out["equal_var"] = direction["equal_var"]
        out["method_note"] = (
            "Student’s independent two-sample t-test ran. It assumes equal "
            "population variances. Without that assumption, use ttest_welch."
            if direction["equal_var"]
            else "Welch’s independent two-sample t-test ran. It does not assume "
            "equal population variances. "
            "Power is omitted because the available estimate assumes equal variances."
        )
    elif test_name == "levene":
        out["center"] = direction["center"]
    extra = None
    if source:
        extra = {"source": {**source, "file_sha256": _file_sha256(source["data_file"])}}
    from scitex_stats import __version__

    parameters = {"alternative": alternative, "nan_policy": nan_policy}
    if rows_without_group:
        # A parameter too, so that verify() recomputes the same answer.
        parameters["rows_without_group"] = out["rows_without_group"] = (
            rows_without_group
        )
    # Include the version before hashing the result so verification sees the same data.
    out["version"] = __version__
    return _provenance.attach(
        out if undefined_odds else finite_json_values(out),
        api="mcp.run_test",
        test_name=test_name,
        function=func_name,
        parameters=parameters,
        raw_inputs=raw,
        extra=extra,
    )


def _file_sha256(path: str) -> str:
    """Same digest scitex-clew records for a loaded file, so the receipt joins its DAG."""
    import hashlib

    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def _code_factor_levels(df, factors):
    """Text factor levels as numeric codes (0, 1, ... in sorted order), with the key."""
    import pandas as pd

    df, levels = df.copy(), {}
    for col in factors:
        if pd.api.types.is_numeric_dtype(df[col]):
            continue
        df[col] = df[col].where(df[col].astype(str).str.strip() != "")
        codes, labels = pd.factorize(df[col], sort=True)
        df[col] = np.where(codes < 0, np.nan, codes)
        levels[col] = [str(label) for label in labels]
    return df, levels


def _call_two_way(test_func, groups):
    """groups: the values, the level of factor A and that of factor B of each value."""
    values, factor_a, factor_b = groups
    return test_func(values, factor_a=factor_a, factor_b=factor_b)


def _call_dataframe_test(test_func, groups, test_name):
    """Construct DataFrame for repeated-measures tests from wide-format groups."""
    import pandas as pd

    # Convert list of conditions to long-format DataFrame
    records = []
    for subj_idx in range(len(groups[0])):
        for cond_idx, group in enumerate(groups):
            if subj_idx < len(group):
                records.append(
                    {
                        "subject": subj_idx,
                        "condition": f"cond_{cond_idx}",
                        "value": group[subj_idx],
                    }
                )
    df = pd.DataFrame(records)
    return test_func(
        df,
        subject_col="subject",
        condition_col="condition",
        value_col="value",
    )


def _to_mcp(test_name: str, result) -> dict:
    """MCP fields of a result; tests with no single p-value say what they have instead."""
    if test_name == "theilsen":
        # An estimate with a confidence interval of the slope: there is no p-value.
        return {
            "test": "Theil-Sen regression",
            "result_type": "regression_estimate",
            "confidence_level": 0.95,
            **result,
        }
    if test_name == "anova_2way":
        return {
            "test": "Two-way ANOVA",
            "effects": [
                {
                    "effect": r["effect"],
                    "effect_type": r["effect_type"],
                    **_convert_to_mcp_format(r),
                }
                for r in result
            ],
        }
    if test_name == "normality":
        (sample,) = result["results"]
        return {
            **_convert_to_mcp_format(sample),
            "all_normal": result["all_normal"],
            "recommendation": result["recommendation"],
        }
    return _convert_to_mcp_format(result)


def _convert_to_mcp_format(test_result: dict) -> dict:
    """Convert rich test function output to MCP format.

    A result without a statistic or a p-value raises; no placeholder is reported.
    """
    absent = [key for key in ("statistic", "pvalue") if key not in test_result]
    if absent:
        raise ValueError(f"the test returned no {' and no '.join(absent)}")
    from scitex_stats._utils._p_value_text import p_value_text

    mcp_result = {
        "test": test_result.get("test_method") or test_result.get("test", ""),
        "statistic": test_result["statistic"],
        "statistic_name": test_result.get("statistic_name", ""),
        "p_value": test_result["pvalue"],
        "stars": test_result.get("stars", "ns"),
        "significant": test_result.get("significant", False),
        "alpha": test_result.get("alpha", 0.05),
    }

    text = p_value_text(test_result["pvalue"])
    if text is not None:
        mcp_result["p_value_text"] = text

    for key in (
        "undefined",
        "effect_size",
        "effect_size_metric",
        "effect_size_ci_lower",
        "effect_size_ci_upper",
        "ci_level",
        "effect_size_ci_method",
        "effect_size_interpretation",
        "power",
        "H0",
        "r_squared",
        "ci_lower",
        "ci_upper",
        "expected_frequencies",
    ):
        if key in test_result:
            mcp_result[key] = test_result[key]

    # Pass through df_* and n_* fields
    for key, val in test_result.items():
        if key.startswith(("df", "n_")):
            # Strict JSON has no numpy integers, and str() would make a text of them.
            mcp_result[key] = int(val) if isinstance(val, np.integer) else val

    return mcp_result


# EOF
