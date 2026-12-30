#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Time-stamp: "2025-11-11"

"""Tests for scitex.stats._utils._formatters module."""

import ast
import asyncio
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from scitex_stats._utils._formatters import _p2stars_scalar, fmt_stat, fmt_sym_md, p2stars


@pytest.mark.parametrize(
    "options, shown",
    [
        ({"fmt": ".4f"}, "= 0.0123"),
        ({"fmt": ".3f"}, "= 0.012"),
        ({"fmt": ".1e", "stars": "*"}, "= 1.2e\u221202 *"),
        ({}, "= .012"),
    ],
)
def test_fmt_stat_writes_p_in_the_format_asked_for(options, shown):
    # Arrange
    p = 0.0123
    # Act
    line = fmt_stat("p", p, **options)
    # Assert
    assert line.split("$ ")[-1] == shown


def test_fmt_sym_md_italicizes_plain_symbol():
    # Arrange
    symbol = "t"
    # Act
    out = fmt_sym_md(symbol)
    # Assert
    assert out == "*t*"


def test_fmt_sym_md_keeps_lowercase_n_subscript_verbatim():
    # Arrange
    symbol = "n_x"
    # Act
    out = fmt_sym_md(symbol)
    # Assert
    assert out == "*n*_x"


def test_fmt_sym_md_keeps_uppercase_n_subscript_verbatim():
    # Arrange
    symbol = "N_subjects"
    # Act
    out = fmt_sym_md(symbol)
    # Assert
    assert out == "*N*_subjects"


def test_fmt_sym_md_does_not_conflate_upper_and_lower_n():
    # Arrange
    lower = fmt_sym_md("n_windows")
    # Act
    upper = fmt_sym_md("N_subjects")
    # Assert
    assert lower != upper


class TestP2stars:
    """Test p2stars function."""

    def test_highly_significant_p2stars(self):
        """Test p < 0.001."""
        # Arrange
        # Act
        # Assert
        assert p2stars(0.0001) == "***"

    def test_highly_significant_p2stars_2(self):
        """Test p < 0.001."""
        # Arrange
        # Act
        # Assert
        assert p2stars(0.0005) == "***"

    def test_very_significant_p2stars(self):
        """Test 0.001 <= p < 0.01."""
        # Arrange
        # Act
        # Assert
        assert p2stars(0.005) == "**"

    def test_very_significant_p2stars_2(self):
        """Test 0.001 <= p < 0.01."""
        # Arrange
        # Act
        # Assert
        assert p2stars(0.009) == "**"

    def test_significant_p2stars_1(self):
        """Test 0.01 <= p < 0.05."""
        # Arrange
        # Act
        # Assert
        assert p2stars(0.023) == "*"

    def test_significant_p2stars_2(self):
        """Test 0.01 <= p < 0.05."""
        # Arrange
        # Act
        # Assert
        assert p2stars(0.049) == "*"

    def test_not_significant_ns_p2stars(self):
        """Test p >= 0.05."""
        # Arrange
        # Act
        # Assert
        assert p2stars(0.051) == "ns"

    def test_not_significant_ns_p2stars_2(self):
        """Test p >= 0.05."""
        # Arrange
        # Act
        # Assert
        assert p2stars(0.15) == "ns"

    def test_not_significant_ns_p2stars_3(self):
        """Test p >= 0.05."""
        # Arrange
        # Act
        # Assert
        assert p2stars(0.999) == "ns"

    def test_exact_thresholds_p2stars(self):
        """Test at exact threshold values."""
        # Arrange
        # Act
        # Assert
        assert p2stars(0.05) == "ns"  # strict: 0.05 < 0.05 is False

    def test_exact_thresholds_p2stars_2(self):
        """Test at exact threshold values."""
        # Arrange
        # Act
        # Assert
        assert p2stars(0.01) == "*"  # strict: 0.01 < 0.01 is False

    def test_exact_thresholds_p2stars_3(self):
        """Test at exact threshold values."""
        # Arrange
        # Act
        # Assert
        assert p2stars(0.001) == "**"  # strict: 0.001 < 0.001 is False

    def test_exact_thresholds_p2stars_4(self):
        """Test at exact threshold values."""
        # Arrange
        # Act
        # Assert
        assert p2stars(0.049) == "*"  # 0.049 < 0.05

    def test_exact_thresholds_p2stars_5(self):
        """Test at exact threshold values."""
        # Arrange
        # Act
        # Assert
        assert p2stars(0.0099) == "**"  # 0.0099 < 0.01

    def test_exact_thresholds_p2stars_6(self):
        """Test at exact threshold values."""
        # Arrange
        # Act
        # Assert
        assert p2stars(0.0009) == "***"  # 0.0009 < 0.001

    def test_boundary_cases_p2stars(self):
        """Test boundary p-values."""
        # Arrange
        # Act
        # Assert
        assert p2stars(0.0) == "***"

    def test_boundary_cases_ns_p2stars(self):
        """Test boundary p-values."""
        # Arrange
        # Act
        # Assert
        assert p2stars(1.0) == "ns"

    def test_no_ns_symbol_p2stars(self):
        """Test without ns symbol."""
        # Arrange
        # Act
        # Assert
        assert p2stars(0.15, ns_symbol=False) == ""

    def test_no_ns_symbol_p2stars_2(self):
        """Test without ns symbol."""
        # Arrange
        # Act
        # Assert
        assert p2stars(0.001, ns_symbol=False) == "**"  # 0.001 < 0.001 is False

    def test_array_input_case_1(self):
        """Test with numpy array."""
        # Arrange
        pvals = np.array([0.0001, 0.005, 0.045, 0.15])
        # Act
        result = p2stars(pvals)
        # Assert
        assert result[0] == "***"

    def test_array_input_case_2(self):
        """Test with numpy array."""
        # Arrange
        pvals = np.array([0.0001, 0.005, 0.045, 0.15])
        # Act
        result = p2stars(pvals)
        # Assert
        assert result[1] == "**"

    def test_array_input_case_3(self):
        """Test with numpy array."""
        # Arrange
        pvals = np.array([0.0001, 0.005, 0.045, 0.15])
        # Act
        result = p2stars(pvals)
        # Assert
        assert result[2] == "*"

    def test_array_input_ns(self):
        """Test with numpy array."""
        # Arrange
        pvals = np.array([0.0001, 0.005, 0.045, 0.15])
        # Act
        result = p2stars(pvals)
        # Assert
        assert result[3] == "ns"

    def test_series_input_case_1(self):
        """Test with pandas Series."""
        # Arrange
        pvals = pd.Series([0.001, 0.02, 0.08])
        # Act
        result = p2stars(pvals)
        # Assert
        assert isinstance(result, pd.Series)

    def test_series_input_iloc(self):
        """Test with pandas Series."""
        # Arrange
        pvals = pd.Series([0.001, 0.02, 0.08])
        # Act
        result = p2stars(pvals)
        # Assert
        assert result.iloc[0] == "**"  # 0.001 < 0.001 is False

    def test_series_input_iloc_2(self):
        """Test with pandas Series."""
        # Arrange
        pvals = pd.Series([0.001, 0.02, 0.08])
        # Act
        result = p2stars(pvals)
        # Assert
        assert result.iloc[1] == "*"

    def test_series_input_ns_iloc(self):
        """Test with pandas Series."""
        # Arrange
        pvals = pd.Series([0.001, 0.02, 0.08])
        # Act
        result = p2stars(pvals)
        # Assert
        assert result.iloc[2] == "ns"

    def test_dataframe_input_series(self):
        """Test with pandas DataFrame."""
        # Arrange
        df = pd.DataFrame({"pvalue": [0.001, 0.05, 0.15]})
        # Act
        result = p2stars(df["pvalue"])
        # Assert
        assert isinstance(result, pd.Series)

    def test_dataframe_input_case_2(self):
        """Test with pandas DataFrame."""
        # Arrange
        df = pd.DataFrame({"pvalue": [0.001, 0.05, 0.15]})
        # Act
        result = p2stars(df["pvalue"])
        # Assert
        assert len(result) == 3

    def test_custom_thresholds_stars(self):
        """Test with custom thresholds."""
        # Arrange
        # Act
        stars = p2stars(
            0.005,  # 0.005 < 0.001 is False, 0.005 < 0.01 is True → '**'
            thresholds=(0.0001, 0.001, 0.01),
            symbols=("****", "***", "**", "ns"),
        )
        # Assert
        assert stars == "**"

    def test_invalid_pvalue_case_1(self):
        """Test with invalid p-value (should warn but not crash)."""
        # Arrange
        # Act
        result = p2stars(-0.1)
        # Assert
        assert result == "invalid"
        result = p2stars(1.5)

    def test_invalid_pvalue_case_2(self):
        """Test with invalid p-value (should warn but not crash)."""
        # Arrange
        result = p2stars(-0.1)
        # Act
        result = p2stars(1.5)
        # Assert
        assert result == "invalid"

    def test_nan_pvalue_case(self):
        """Test with NaN p-value."""
        # Arrange
        # Act
        result = p2stars(np.nan)
        # Assert
        assert result == "NaN"

    def test_invalid_threshold_order(self):
        """Test error with unordered thresholds."""
        # Arrange
        # Act
        # Assert
        with pytest.raises(ValueError, match="ascending order"):
            p2stars(0.05, thresholds=(0.05, 0.01, 0.001))

    def test_invalid_symbols_length(self):
        """Test error with wrong number of symbols."""
        # Arrange
        # Act
        # Assert
        with pytest.raises(ValueError, match="one more than thresholds"):
            p2stars(0.05, thresholds=(0.001, 0.01, 0.05), symbols=("***", "**"))


class TestP2starsScalar:
    """Test _p2stars_scalar helper function."""

    def test_scalar_basic_p2stars_scalar_thresholds_symbols(self):
        """Test basic scalar conversion."""
        # Arrange
        thresholds = (0.001, 0.01, 0.05)
        symbols = ("***", "**", "*", "ns")
        # Act
        # Assert
        assert _p2stars_scalar(0.0001, thresholds, symbols, True) == "***"

    def test_scalar_basic_p2stars_scalar_thresholds_symbols_2(self):
        """Test basic scalar conversion."""
        # Arrange
        thresholds = (0.001, 0.01, 0.05)
        symbols = ("***", "**", "*", "ns")
        # Act
        # Assert
        assert _p2stars_scalar(0.005, thresholds, symbols, True) == "**"

    def test_scalar_basic_p2stars_scalar_thresholds_symbols_3(self):
        """Test basic scalar conversion."""
        # Arrange
        thresholds = (0.001, 0.01, 0.05)
        symbols = ("***", "**", "*", "ns")
        # Act
        # Assert
        assert _p2stars_scalar(0.02, thresholds, symbols, True) == "*"

    def test_scalar_basic_ns_p2stars_scalar_thresholds_symbols(self):
        """Test basic scalar conversion."""
        # Arrange
        thresholds = (0.001, 0.01, 0.05)
        symbols = ("***", "**", "*", "ns")
        # Act
        # Assert
        assert _p2stars_scalar(0.1, thresholds, symbols, True) == "ns"

    def test_scalar_no_ns(self):
        """Test scalar without ns."""
        # Arrange
        thresholds = (0.001, 0.01, 0.05)
        symbols = ("***", "**", "*", "")
        # Act
        # Assert
        assert _p2stars_scalar(0.1, thresholds, symbols, False) == ""



# ---------------------------------------------------------------------------
# Strict "p < threshold" for stars and significance flags; one implementation.
# ---------------------------------------------------------------------------

SRC = Path(__file__).resolve().parents[3] / "src" / "scitex_stats"

# (p, expected stars) at and around each threshold.
BOUNDARY_CASES = [
    (0.0, "***"),
    (0.000999, "***"),
    (0.001, "**"),
    (0.001001, "**"),
    (0.009999, "**"),
    (0.01, "*"),
    (0.010001, "*"),
    (0.049999, "*"),
    (0.05, "ns"),
    (0.050001, "ns"),
    (1.0, "ns"),
]
BOUNDARY_P = [p for p, _ in BOUNDARY_CASES]
BOUNDARY_STARS = [e for _, e in BOUNDARY_CASES]


@pytest.mark.parametrize(("p", "expected"), BOUNDARY_CASES)
def test_p2stars_scalar_boundaries(p, expected):
    # Arrange
    value = p
    # Act
    out = p2stars(value)
    # Assert
    assert out == expected


def test_p2stars_numpy_array_boundaries():
    # Arrange
    ps = np.array(BOUNDARY_P)
    # Act
    out = p2stars(ps)
    # Assert
    assert out.tolist() == BOUNDARY_STARS


def test_p2stars_numpy_2d_array_keeps_shape():
    # Arrange
    ps = np.array([[0.001, 0.01], [0.05, 0.0005]])
    # Act
    out = p2stars(ps)
    # Assert
    assert out.tolist() == [["**", "*"], ["ns", "***"]]


def test_p2stars_series_boundaries():
    # Arrange
    s = pd.Series(BOUNDARY_P)
    # Act
    out = p2stars(s)
    # Assert
    assert out.tolist() == BOUNDARY_STARS


def test_p2stars_series_keeps_index():
    # Arrange
    s = pd.Series([0.05, 0.01], index=["a", "b"])
    # Act
    out = p2stars(s)
    # Assert
    assert out.to_dict() == {"a": "ns", "b": "*"}


def test_p2stars_dataframe_is_elementwise():
    # Arrange
    df = pd.DataFrame({"a": [0.001, 0.05], "b": [0.01, 0.0001]})
    # Act
    out = p2stars(df)
    # Assert
    assert out.to_dict("list") == {"a": ["**", "ns"], "b": ["*", "***"]}


def test_p2stars_dataframe_returns_dataframe():
    # Arrange
    df = pd.DataFrame({"a": [0.001, 0.05]})
    # Act
    out = p2stars(df)
    # Assert
    assert isinstance(out, pd.DataFrame)


def test_p2stars_nan_in_series():
    # Arrange
    s = pd.Series([0.05, np.nan])
    # Act
    out = p2stars(s)
    # Assert
    assert out.tolist() == ["ns", "NaN"]


def test_p2stars_custom_thresholds_are_strict_too():
    # Arrange
    thresholds = (0.0001, 0.001, 0.01, 0.05)
    symbols = ("****", "***", "**", "*", "ns")
    # Act
    out = p2stars(0.0001, thresholds=thresholds, symbols=symbols)
    # Assert
    assert out == "***"


@pytest.mark.parametrize(("p", "expected"), BOUNDARY_CASES)
def test_public_p_to_stars_matches_p2stars(p, expected):
    # Arrange
    import scitex_stats as ss

    # Act
    out = ss.p_to_stars(p)
    # Assert
    assert out == expected


@pytest.mark.parametrize(
    ("p", "expected"), [(0.0001, "***"), (0.00009, "****"), (0.001, "**"), (0.05, "ns")]
)
def test_statstyle_four_level_style_is_strict(p, expected):
    # Arrange
    from scitex_stats.auto._style_definitions import CELL_LATEX_STYLE

    # Act
    out = CELL_LATEX_STYLE.p_to_stars(p)
    # Assert
    assert out == expected


@pytest.mark.parametrize(
    ("p", "expected"), [(0.05, "ns"), (0.01, "*"), (0.001, "**"), (0.0009, "***")]
)
def test_mcp_handler_boundaries(p, expected):
    # Arrange
    from scitex_stats._mcp._handlers._stars import p_to_stars_handler

    # Act
    out = asyncio.run(p_to_stars_handler(p_value=p))
    # Assert
    assert out["stars"] == expected


def test_mcp_handler_significance_text_at_boundary():
    # Arrange
    from scitex_stats._mcp._handlers._stars import p_to_stars_handler

    # Act
    out = asyncio.run(p_to_stars_handler(p_value=0.01))
    # Assert
    assert out["significance"] == "p < 0.05"


@pytest.mark.parametrize(("p", "expected"), [(0.05, "ns"), (0.01, "*"), (0.001, "**")])
def test_create_stat_result_boundaries(p, expected):
    # Arrange
    from scitex_stats._schema import create_stat_result

    # Act
    r = create_stat_result("ttest_ind", "t", 2.0, p)
    # Assert
    assert r.stars == expected


@pytest.mark.parametrize(
    ("p", "expected"), [(0.05, "n.s."), (0.01, "*"), (0.001, "**"), (float("nan"), "")]
)
def test_plot_bracket_stars_boundaries(p, expected):
    # Arrange
    from scitex_stats._plot._spec import _stars

    # Act
    out = _stars(p)
    # Assert
    assert out == expected


@pytest.mark.parametrize("name", ["ttest_ind", "mannwhitneyu", "brunner_munzel"])
def test_result_significant_and_stars_agree(name):
    # Arrange
    import scitex_stats as ss

    rng = np.random.default_rng(0)
    x, y = rng.normal(0, 1, 20), rng.normal(0.8, 1, 20)
    # Act
    r = ss.run_test(name, data=x, data2=y)
    # Assert
    assert bool(r["significant"]) == (r["stars"] != "ns")


def test_correct_bonferroni_rejects_at_nominal_alpha():
    # Arrange
    from scitex_stats.correct import correct_bonferroni

    results = [{"pvalue": p} for p in (0.001, 0.005, 0.01, 0.02, 0.05)]
    # Act
    out = correct_bonferroni(results, alpha=0.05, verbose=False)
    # Assert: adjusted p = .005, .025, .05, .10, .25 -> two below .05
    assert [bool(r["rejected"]) for r in out] == [True, True, False, False, False]


def test_correct_holm_does_not_reject_adjusted_p_equal_to_alpha():
    # Arrange
    from scitex_stats.correct import correct_holm

    results = [{"pvalue": 0.025}, {"pvalue": 0.5}]  # Holm adjusted: .05, .5
    # Act
    out = correct_holm(results, alpha=0.05, verbose=False)
    # Assert
    assert [bool(r["rejected"]) for r in out] == [False, False]


def test_correct_fdr_does_not_reject_adjusted_p_equal_to_alpha():
    # Arrange
    from scitex_stats.correct import correct_fdr

    results = [{"pvalue": 0.025}, {"pvalue": 0.5}]  # BH adjusted: .05, .5
    # Act
    out = correct_fdr(results, alpha=0.05, verbose=False)
    # Assert
    assert [bool(r["rejected"]) for r in out] == [False, False]


def test_correct_fdr_rejects_just_below_threshold():
    # Arrange
    from scitex_stats.correct import correct_fdr

    results = [{"pvalue": 0.0249}, {"pvalue": 0.5}]
    # Act
    out = correct_fdr(results, alpha=0.05, verbose=False)
    # Assert
    assert [bool(r["rejected"]) for r in out] == [True, False]


@pytest.mark.parametrize("method", ["bonferroni", "holm", "fdr_bh"])
def test_correct_pvalues_reject_is_strict(method):
    # Arrange
    from scitex_stats.correct._correct_pvalues import correct_pvalues

    # Act
    out = correct_pvalues([0.025, 0.5], method=method, alpha=0.05)
    # Assert: the first adjusted p is exactly .05 for all three methods
    assert [bool(r) for r in out["reject_null"]] == [False, False]


# ---------------------------------------------------------------------------
# Guards: one star implementation, no "<= alpha" significance decisions.
# ---------------------------------------------------------------------------

# The only functions allowed to compare p-values against star thresholds.
_ALLOWED_STAR_IMPLEMENTATIONS = {
    ("_utils/_formatters.py", "p2stars"),
    ("_utils/_formatters.py", "_p2stars_scalar"),
}


def _is_star_literal(node):
    return (
        isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and node.value
        and set(node.value) == {"*"}
    )


def _src_trees():
    for path in sorted(SRC.rglob("*.py")):
        rel = path.relative_to(SRC).as_posix()
        if rel.startswith("_sphinx_html/"):
            continue
        yield rel, ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def _star_implementations():
    """Functions that both compare numbers and produce star strings.

    A function counts as a star implementation when its body (docstring
    excluded) contains an ordering comparison (<, <=, >, >=) and either a
    string literal made only of asterisks or "star" in the function name.
    """
    found = set()
    for rel, tree in _src_trees():
        for fn in ast.walk(tree):
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            body = fn.body[1:] if ast.get_docstring(fn) is not None else fn.body
            nodes = [n for stmt in body for n in ast.walk(stmt)]
            has_order = any(
                isinstance(n, ast.Compare)
                and any(
                    isinstance(op, (ast.Lt, ast.LtE, ast.Gt, ast.GtE)) for op in n.ops
                )
                for n in nodes
            )
            has_star = (
                any(_is_star_literal(n) for n in nodes) or "star" in fn.name.lower()
            )
            if has_order and has_star:
                found.add((rel, fn.name))
    return found


def test_guard_single_star_implementation():
    # Arrange
    allowed = _ALLOWED_STAR_IMPLEMENTATIONS
    # Act
    extra = sorted(_star_implementations() - allowed)
    # Assert
    assert not extra, (
        f"stars must come from scitex_stats._utils._formatters.p2stars; other implementations: {extra}"
    )


def test_guard_detects_the_canonical_implementation():
    # Arrange: positive control, the scan must see p2stars itself
    expected = ("_utils/_formatters.py", "_p2stars_scalar")
    # Act
    found = _star_implementations()
    # Assert
    assert expected in found


def _mentions_alpha(node):
    for n in ast.walk(node):
        if isinstance(n, ast.Name) and "alpha" in n.id.lower():
            return True
        if isinstance(n, ast.Attribute) and "alpha" in n.attr.lower():
            return True
    return False


def _less_equal_alpha_sites():
    sites = []
    for rel, tree in _src_trees():
        for n in ast.walk(tree):
            if not isinstance(n, ast.Compare):
                continue
            operands = [n.left, *n.comparators]
            for op, lhs, rhs in zip(n.ops, operands, operands[1:]):
                if (isinstance(op, ast.LtE) and _mentions_alpha(rhs)) or (
                    isinstance(op, ast.GtE) and _mentions_alpha(lhs)
                ):
                    sites.append(f"{rel}:{n.lineno}")
    return sites


def test_guard_no_less_equal_alpha_decisions():
    # Arrange
    rule = 'significance is "p < alpha"'
    # Act
    sites = _less_equal_alpha_sites()
    # Assert
    assert not sites, f'{rule}; found "<= alpha" at {sites}'


if __name__ == "__main__":
    import os

    import pytest

    pytest.main([os.path.abspath(__file__)])

# --------------------------------------------------------------------------------
# Start of Source Code from: /home/ywatanabe/proj/scitex-code/src/scitex/stats/utils/_formatters.py
# --------------------------------------------------------------------------------
# #!/usr/bin/env python3
# # -*- coding: utf-8 -*-
# # Timestamp: "2025-10-01 14:45:00 (ywatanabe)"
# # File: /home/ywatanabe/proj/scitex_repo/src/scitex/stats/utils/_formatters.py
#
# """
# Functionalities:
#   - Convert p-values to significance stars for scientific reporting
#   - Format p-values according to publication standards
#   - Support pandas DataFrames and numpy arrays
#
# Dependencies:
#   - packages: numpy, pandas
#
# IO:
#   - input: p-values (float, array, or DataFrame)
#   - output: formatted strings with significance indicators
# """
#
# """Imports"""
# import sys
# import argparse
# import numpy as np
# import pandas as pd
# from typing import Union
# import scitex as stx
# from scitex.logging import getLogger
#
# logger = getLogger(__name__)
#
# """Functions"""
#
#
# def p2stars(
#     pvalue: Union[float, np.ndarray, pd.Series, pd.DataFrame],
#     thresholds: tuple = (0.001, 0.01, 0.05),
#     symbols: tuple = ("***", "**", "*", "ns"),
#     ns_symbol: bool = True,
# ) -> Union[str, np.ndarray, pd.Series, pd.DataFrame]:
#     """
#     Convert p-values to significance stars.
#
#     Parameters
#     ----------
#     pvalue : float, array, Series, or DataFrame
#         P-value(s) to convert to stars
#     thresholds : tuple of float, default (0.001, 0.01, 0.05)
#         Significance thresholds (must be in ascending order)
#     symbols : tuple of str, default ('***', '**', '*', 'ns')
#         Symbols for each threshold level
#         Length must be len(thresholds) + 1
#     ns_symbol : bool, default True
#         Whether to include 'ns' for non-significant results
#         If False, returns empty string for non-significant
#
#     Returns
#     -------
#     str, array, Series, or DataFrame
#         Significance symbols matching input type
#
#     Notes
#     -----
#     Default thresholds and symbols:
#     - p < 0.001: '***' (highly significant)
#     - p < 0.01:  '**'  (very significant)
#     - p < 0.05:  '*'   (significant)
#     - p >= 0.05: 'ns'  (not significant)
#
#     Examples
#     --------
#     >>> p2stars(0.001)
#     '***'
#
#     >>> p2stars(0.023)
#     '*'
#
#     >>> p2stars(0.15)
#     'ns'
#
#     >>> p2stars(0.15, ns_symbol=False)
#     ''
#
#     >>> # Works with arrays
#     >>> pvals = np.array([0.0001, 0.005, 0.045, 0.15])
#     >>> p2stars(pvals)
#     array(['***', '**', '*', 'ns'], dtype='<U3')
#
#     >>> # Works with DataFrames
#     >>> df = pd.DataFrame({'pvalue': [0.001, 0.05, 0.15]})
#     >>> df['pstars'] = p2stars(df['pvalue'])
#     """
#     # Validate inputs
#     if len(symbols) != len(thresholds) + 1:
#         raise ValueError(
#             f"symbols must have {len(thresholds) + 1} elements "
#             f"(one more than thresholds)"
#         )
#
#     if not all(thresholds[i] < thresholds[i + 1] for i in range(len(thresholds) - 1)):
#         raise ValueError("thresholds must be in ascending order")
#
#     # Handle different input types
#     if isinstance(pvalue, (pd.DataFrame, pd.Series)):
#         # Apply to DataFrame/Series
#         return pvalue.apply(
#             lambda p: _p2stars_scalar(p, thresholds, symbols, ns_symbol)
#         )
#     elif isinstance(pvalue, np.ndarray):
#         # Vectorized for numpy arrays
#         return np.vectorize(
#             lambda p: _p2stars_scalar(p, thresholds, symbols, ns_symbol)
#         )(pvalue)
#     else:
#         # Single value
#         return _p2stars_scalar(pvalue, thresholds, symbols, ns_symbol)
#
#
# def _p2stars_scalar(
#     pvalue: float, thresholds: tuple, symbols: tuple, ns_symbol: bool
# ) -> str:
#     """Convert single p-value to stars (internal function)."""
#     # Handle NaN
#     if pd.isna(pvalue):
#         return "NaN"
#
#     # Handle invalid p-values
#     if pvalue < 0 or pvalue > 1:
#         logger.warning(f"Invalid p-value: {pvalue}. Should be between 0 and 1.")
#         return "invalid"
#
#     # Find appropriate symbol (use <= to include boundary values)
#     for i, threshold in enumerate(thresholds):
#         if pvalue <= threshold:
#             return symbols[i]
#
#     # Non-significant
#     return symbols[-1] if ns_symbol else ""
#
#
# """Main function"""
#
#
# def main(args):
#     """Demonstrate p2stars functionality."""
#     logger.info("Demonstrating p2stars functionality")
#
#     # Example 1: Single p-values
#     logger.info("\n=== Example 1: Single p-values ===")
#     test_pvalues = [0.0001, 0.005, 0.023, 0.049, 0.051, 0.15]
#
#     for p in test_pvalues:
#         stars = p2stars(p)
#         logger.info(f"p = {p:6.4f} → {stars:3s}")
#
#     # Example 2: Array of p-values
#     logger.info("\n=== Example 2: Array of p-values ===")
#     pvals_array = np.array([0.0001, 0.005, 0.023, 0.049, 0.051, 0.15])
#     stars_array = p2stars(pvals_array)
#
#     logger.info(f"P-values: {pvals_array}")
#     logger.info(f"Stars:    {stars_array}")
#
#     # Example 3: DataFrame
#     logger.info("\n=== Example 3: DataFrame ===")
#     df = pd.DataFrame(
#         {
#             "test": ["Test 1", "Test 2", "Test 3", "Test 4"],
#             "pvalue": [0.0001, 0.023, 0.051, 0.15],
#         }
#     )
#
#     df["pstars"] = p2stars(df["pvalue"])
#     logger.info(f"\n{df}")
#
#     # Example 4: Custom thresholds
#     logger.info("\n=== Example 4: Custom thresholds (more stringent) ===")
#     custom_stars = p2stars(
#         0.01, thresholds=(0.0001, 0.001, 0.01), symbols=("****", "***", "**", "ns")
#     )
#     logger.info(f"p = 0.01 with custom thresholds → {custom_stars}")
#
#     # Example 5: Without 'ns' symbol
#     logger.info("\n=== Example 5: Without 'ns' symbol ===")
#     for p in [0.001, 0.05, 0.15]:
#         stars = p2stars(p, ns_symbol=False)
#         logger.info(f"p = {p:6.4f} → '{stars}'")
#
#     # Create visualization
#     logger.info("\n=== Creating visualization ===")
#     fig, ax = stx.plt.subplots(figsize=(10, 6))
#
#     # Generate range of p-values
#     pvals = np.logspace(-4, 0, 100)  # 0.0001 to 1.0
#     stars = p2stars(pvals)
#
#     # Color map for stars
#     color_map = {"***": "red", "**": "orange", "*": "yellow", "ns": "lightgray"}
#     colors = [color_map.get(s, "gray") for s in stars]
#
#     # Plot
#     ax.scatter(pvals, range(len(pvals)), c=colors, alpha=0.6, s=50)
#     ax.set_xscale("log")
#     ax.set_xlabel("P-value")
#     ax.set_ylabel("Test index")
#     ax.set_title("P-value to Stars Conversion")
#
#     # Add vertical lines for thresholds
#     for threshold in [0.001, 0.01, 0.05]:
#         ax.axvline(threshold, color="black", linestyle="--", alpha=0.3)
#         ax.text(
#             threshold,
#             len(pvals) * 0.95,
#             f"{threshold}",
#             ha="center",
#             va="bottom",
#             fontsize=10,
#         )
#
#     # Add legend
#     from matplotlib.patches import Patch
#
#     legend_elements = [
#         Patch(facecolor="red", label="p < 0.001 (***)"),
#         Patch(facecolor="orange", label="p < 0.01 (**)"),
#         Patch(facecolor="yellow", label="p < 0.05 (*)"),
#         Patch(facecolor="lightgray", label="p ≥ 0.05 (ns)"),
#     ]
#     ax.legend(handles=legend_elements, loc="upper left")
#
#     # Save
#     stx.io.save(fig, "./p2stars_demo.jpg")
#     logger.info("Visualization saved")
#
#     return 0
#
#
# def parse_args():
#     """Parse command line arguments."""
#     parser = argparse.ArgumentParser(
#         description="Demonstrate p-value to stars conversion"
#     )
#     parser.add_argument("--verbose", action="store_true", help="Enable verbose output")
#     return parser.parse_args()
#
#
# def run_main():
#     """Initialize SciTeX framework and run main."""
#     global CONFIG, sys, plt, rng
#
#     import sys
#     import matplotlib.pyplot as plt
#
#     args = parse_args()
#
#     CONFIG, sys.stdout, sys.stderr, plt, CC, rng = stx.session.start(
#         sys,
#         plt,
#         args=args,
#         file=__file__,
#         verbose=args.verbose,
#         agg=True,
#     )
#
#     exit_status = main(args)
#
#     stx.session.close(
#         CONFIG,
#         verbose=args.verbose,
#         exit_status=exit_status,
#     )
#
#
# if __name__ == "__main__":
#     run_main()
#
# # EOF

# --------------------------------------------------------------------------------
# End of Source Code from: /home/ywatanabe/proj/scitex-code/src/scitex/stats/utils/_formatters.py
# --------------------------------------------------------------------------------
