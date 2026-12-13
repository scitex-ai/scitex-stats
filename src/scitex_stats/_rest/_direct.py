#!/usr/bin/env python3
# File: src/scitex_stats/_rest/_direct.py

"""Handlers of the direct-call operations: one input shape per function family.

``run_test`` (``tests.run``) only routes samples (``data`` / ``data2`` /
``groups``) or a single contingency table. The eight functions below take
factor designs, repeated-measures matrices, paired tables, rating matrices,
regressor pairs or sample lists instead, so each family gets its own
``ApiOperation`` with a typed body schema — never an overload of ``run_test``.

Every handler reads only closed enums / validated arrays, calls the package
function with ``plot=False`` and ``return_as="dict"``, and returns JSON-native
data with NaN/Inf as ``null``.
"""

from __future__ import annotations

from typing import Dict

try:  # PS-233: scitex-sdk is the [server] extra
    from scitex_sdk.app.api_exec import ApiProblem
except ImportError as exc:
    raise ImportError(
        "scitex_stats._rest needs scitex-sdk, which is not installed. "
        "Install the optional stack: pip install 'scitex-stats[server]'"
    ) from exc

from ._handlers import INPUT_ERRORS, finite, input_error, only
from ._inputs import (
    MAX_GROUPS,
    Budget,
    binary_list,
    binary_matrix_of,
    finite_json,
    groups_of,
    in_range,
    invalid,
    matrix_of,
    names_of,
    numbers,
    value_cap,
)

#: Snake_case ICC forms (the contract allows no commas): model_direction.
ICC_FORMS = {
    "one_way_random_single": "1,1",
    "two_way_random_single": "2,1",
    "two_way_mixed_single": "3,1",
    "one_way_random_average": "1,k",
    "two_way_random_average": "3,k",
    "two_way_mixed_average": "3,k",
}
_DEFAULT_ICC_FORM = "two_way_random_average"
ANOVA_RM_CORRECTIONS = ("auto", "none", "gg")
MCNEMAR_ALLOWED = (
    "table",
    "before",
    "after",
    "correction",
    "var_before",
    "var_after",
    "alpha",
)

ALPHA = "alpha"


def _alpha(params: Dict) -> float:
    return in_range(
        params.get("alpha", 0.05), "alpha", 0, 1, open_low=True, open_high=True
    )


def run_factorial_anovas(call) -> Dict:
    """Two-way ANOVA on long-form values + factor levels."""
    from scitex_stats.tests.parametric import test_anova_2way

    params = call.params
    only(params, ("values", "factor_a", "factor_b", "factor_a_name",
                  "factor_b_name", ALPHA), "by factorial-anovas")
    budget = Budget(value_cap(call))
    values = numbers(params.get("values"), "values", budget, min_len=4)
    factor_a = params.get("factor_a")
    factor_b = params.get("factor_b")
    if not isinstance(factor_a, list) or not isinstance(factor_b, list):
        raise invalid("factor_a and factor_b must be arrays of level labels", "factor_a")
    if not (len(factor_a) == len(factor_b) == len(values)):
        raise invalid(
            "values, factor_a and factor_b must have equal lengths", "factor_a"
        )
    budget.take(0, "factor_a")  # labels are not numeric values
    for i, label in enumerate(list(factor_a) + list(factor_b)):
        if not isinstance(label, str) or not label:
            raise invalid("factor levels must be non-empty strings", "factor_a")
    names_a = sorted(set(factor_a))
    names_b = sorted(set(factor_b))
    if len(names_a) < 2 or len(names_b) < 2:
        raise invalid("each factor needs at least 2 levels", "factor_a")
    if len(names_a) * len(names_b) > MAX_GROUPS:
        raise invalid("the factor design has too many cells", "factor_a")
    factor_a_name = params.get("factor_a_name", "Factor A")
    factor_b_name = params.get("factor_b_name", "Factor B")
    if not isinstance(factor_a_name, str) or not isinstance(factor_b_name, str):
        raise invalid("factor names must be strings", "factor_a_name")
    try:
        out = test_anova_2way(
            values,
            factor_a=factor_a,
            factor_b=factor_b,
            factor_a_name=factor_a_name,
            factor_b_name=factor_b_name,
            alpha=_alpha(params),
            plot=False,
            return_as="dict",
        )
    except INPUT_ERRORS as exc:
        raise input_error(exc) from None
    return finite_json(out if isinstance(out, (dict, list)) else {"result": out})


def run_repeated_measures(call) -> Dict:
    """Repeated-measures ANOVA or Cochran's Q on a subjects x conditions matrix."""
    from scitex_stats.tests.categorical import test_cochran_q
    from scitex_stats.tests.parametric import test_anova_rm

    params = call.params
    test = params.get("test", "anova_rm")
    if test not in ("anova_rm", "cochran_q"):
        raise invalid("test must be anova_rm or cochran_q", "test")
    only(
        params,
        ("test", "matrix", "condition_names", "correction", ALPHA),
        f"by repeated-measures ({test})",
    )
    budget = Budget(value_cap(call))
    if test == "cochran_q":
        matrix = binary_matrix_of(params.get("matrix"), "matrix", budget)
    else:
        matrix = matrix_of(params.get("matrix"), "matrix", budget, min_rows=2, min_cols=2)
    cond_names = names_of(params.get("condition_names"), "condition_names", len(matrix[0]))
    if cond_names is not None and len(cond_names) != len(matrix[0]):
        raise invalid(
            "condition_names must name every condition, each name once",
            "condition_names",
        )
    if cond_names is not None and len(set(cond_names)) != len(cond_names):
        raise invalid(
            "condition_names must name every condition, each name once",
            "condition_names",
        )
    kwargs = dict(
        alpha=_alpha(params),
        plot=False,
        return_as="dict",
    )
    if cond_names is not None:
        kwargs["condition_names"] = cond_names
    try:
        if test == "cochran_q":
            out = test_cochran_q(matrix, **kwargs)
        else:
            correction = params.get("correction", "auto")
            if correction not in ANOVA_RM_CORRECTIONS:
                raise invalid(
                    "correction must be auto, none or gg", "correction"
                )
            out = test_anova_rm(matrix, correction=correction, **kwargs)
    except INPUT_ERRORS as exc:
        raise input_error(exc) from None
    return finite_json(out)


def run_paired_tables(call) -> Dict:
    """McNemar's test on a 2x2 table or paired before/after outcomes."""
    from scitex_stats.tests.categorical import test_mcnemar

    params = call.params
    only(params, MCNEMAR_ALLOWED, "by paired-tables")
    budget = Budget(value_cap(call))
    given = set(params)
    if "table" in given and ("before" in given or "after" in given):
        raise invalid("send either table or before/after, never both", "table")
    var_before = params.get("var_before", "before")
    var_after = params.get("var_after", "after")
    if not isinstance(var_before, str) or not isinstance(var_after, str):
        raise invalid("var_before and var_after must be strings", "var_before")
    if "table" in given:
        table = params["table"]
        if (
            not isinstance(table, list)
            or len(table) != 2
            or any(not isinstance(row, list) or len(row) != 2 for row in table)
        ):
            raise invalid("table must be [[a, b], [c, d]]", "table")
        flat = [v for row in table for v in row]
        budget.take(len(flat), "table")
        for v in flat:
            if isinstance(v, bool) or not isinstance(v, (int, float)) or int(v) != v or v < 0:
                raise invalid(
                    "table must hold non-negative integers", "table"
                )
        observed = [[int(v) for v in row] for row in table]
    elif {"before", "after"} <= given:
        before = binary_list(params["before"], "before", budget)
        after = binary_list(params["after"], "after", budget)
        if len(before) != len(after):
            raise invalid("before and after must have equal lengths", "before")
        a = sum(1 for b, x in zip(before, after) if b == 0 and x == 0)
        b = sum(1 for b, x in zip(before, after) if b == 0 and x == 1)
        c = sum(1 for b, x in zip(before, after) if b == 1 and x == 0)
        d = sum(1 for b, x in zip(before, after) if b == 1 and x == 1)
        observed = [[a, b], [c, d]]
    else:
        raise invalid("paired-tables needs table or before and after", "table")
    correction = params.get("correction", True)
    if not isinstance(correction, bool):
        raise invalid("correction must be a boolean", "correction")
    try:
        out = test_mcnemar(
            observed,
            var_before=var_before,
            var_after=var_after,
            correction=correction,
            alpha=_alpha(params),
            plot=False,
            return_as="dict",
        )
    except INPUT_ERRORS as exc:
        raise input_error(exc) from None
    return finite_json(out)


def run_agreements(call) -> Dict:
    """ICC or Kendall's W on a subjects x raters rating matrix."""
    from scitex_stats.tests.agreement import test_icc, test_kendalls_w

    params = call.params
    test = params.get("test", "icc")
    if test not in ("icc", "kendalls_w"):
        raise invalid("test must be icc or kendalls_w", "test")
    only(
        params,
        ("test", "ratings", "form", "use_abs", ALPHA),
        f"by agreements ({test})",
    )
    budget = Budget(value_cap(call))
    ratings = matrix_of(
        params.get("ratings"), "ratings", budget, min_rows=2, min_cols=2
    )
    kwargs = dict(alpha=_alpha(params), return_as="dict")
    if test == "icc":
        form = params.get("form", _DEFAULT_ICC_FORM)
        if form not in ICC_FORMS:
            raise invalid(
                "form must be one of " + ", ".join(sorted(ICC_FORMS)), "form"
            )
        kwargs["form"] = ICC_FORMS[form]
        fn = test_icc
    else:
        use_abs = params.get("use_abs", False)
        if not isinstance(use_abs, bool):
            raise invalid("use_abs must be a boolean", "use_abs")
        kwargs["use_abs"] = use_abs
        fn = test_kendalls_w
    try:
        out = fn(ratings, **kwargs)
    except INPUT_ERRORS as exc:
        raise input_error(exc) from None
    return finite_json(out)


def run_robust_regressions(call) -> Dict:
    """Theil-Sen robust regression of y on x."""
    from scitex_stats.tests.correlation import test_theilsen

    params = call.params
    only(
        params, ("x", "y", "var_x", "var_y"),
        "by robust-regressions",
    )
    budget = Budget(value_cap(call))
    x = numbers(params.get("x"), "x", budget, min_len=2)
    y = numbers(params.get("y"), "y", budget, min_len=2)
    if len(x) != len(y):
        raise invalid("x and y must have equal length", "x")
    var_x = params.get("var_x", "x")
    var_y = params.get("var_y", "y")
    if not isinstance(var_x, str) or not isinstance(var_y, str):
        raise invalid("var_x and var_y must be strings", "var_x")
    try:
        out = test_theilsen(x, y, var_x=var_x, var_y=var_y, return_as="dict")
    except INPUT_ERRORS as exc:
        raise input_error(exc) from None
    return finite_json(out)


def run_normality_checks(call) -> Dict:
    """Shapiro-Wilk normality check of one sample per array."""
    from scitex_stats.tests.normality import test_normality

    params = call.params
    only(params, ("samples", "names", ALPHA), "by normality-checks")
    budget = Budget(value_cap(call))
    samples = groups_of(params.get("samples"), "samples", budget, min_groups=1)
    var_names = names_of(params.get("names"), "names", len(samples))
    if var_names is not None and len(var_names) != len(samples):
        raise invalid("names must name every sample", "names")
    try:
        out = test_normality(
            *samples,
            var_names=var_names,
            alpha=_alpha(params),
        )
    except INPUT_ERRORS as exc:
        raise input_error(exc) from None
    return finite_json(out)


# EOF
