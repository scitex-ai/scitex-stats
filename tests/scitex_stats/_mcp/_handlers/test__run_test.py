"""MCP ``run_test``: tests whose result has another shape than one statistic and one p.

Up to 1.3.0 ``normality`` always answered p = 1 "not significant" (no p was found, so 1.0
was reported), and ``theilsen`` and ``anova_2way`` always failed with a ``TypeError``.
"""

import asyncio

import numpy as np
import pandas as pd
import pytest
from scipy import stats
from statsmodels.formula.api import ols
from statsmodels.stats.anova import anova_lm

import scitex_stats as ss
from scitex_stats._mcp._handlers._run_test import (
    _convert_to_mcp_format,
    run_test_handler,
    run_test_sync,
)

SAMPLES = [[1.0] * 9 + [50.0], list(np.random.default_rng(3).normal(size=20))]
SLOPE = ["slope", "intercept", "low_slope", "high_slope"]


def _balanced():
    a = np.repeat([0, 1, 2], 8)
    b = np.tile(np.repeat([0, 1], 4), 3)
    noise = np.tile([-1.3, -0.4, 0.2, 1.5], 6)
    return 2 * a + 1.2 * b + 1.7 * a * b + noise, a, b


def _reference(y, a, b):
    table = anova_lm(ols("y ~ C(a) * C(b)", pd.DataFrame({"y": y, "a": a, "b": b})).fit())
    return table["PR(>F)"].iloc[:3].tolist()


@pytest.mark.parametrize("sample", SAMPLES)
def test_normality_is_scipys_shapiro(sample):
    # Arrange
    expected = stats.shapiro(sample)
    # Act
    out = run_test_sync("normality", [sample])
    # Assert
    assert (out["statistic"], out["p_value"], out["significant"], out["all_normal"]) == (
        pytest.approx(expected.statistic),
        pytest.approx(expected.pvalue),
        expected.pvalue < 0.05,
        expected.pvalue >= 0.05,
    )


@pytest.mark.parametrize("missing", ["pvalue", "statistic"])
def test_a_result_without_a_number_never_gets_a_placeholder(missing):
    # Arrange
    result = {"statistic": 2.0, "pvalue": 0.03}
    del result[missing]
    # Act
    call = lambda: _convert_to_mcp_format(result)  # noqa: E731
    # Assert
    with pytest.raises(ValueError, match=f"no {missing}"):
        call()


@pytest.mark.parametrize(
    "x, y",
    [
        ([1, 2, 3, 4], [1, 2, 3, 5]),
        ([0, 1, 2, 4, 7, 9, 11], [2, 3, 8, 9, 11, 20, 21]),
        ([1, 2, np.nan, 4, 5, 6], [1, np.nan, 3, 4, 5, 60]),
    ],
)
def test_theilsen_is_scipys_slope_and_interval(x, y):
    # Arrange
    keep = np.isfinite(x) & np.isfinite(y)
    expected = stats.theilslopes(np.array(y)[keep], np.array(x)[keep], alpha=0.95)
    # Act
    out = run_test_sync("theilsen", [x, y])
    # Assert
    assert [out[k] for k in SLOPE] == pytest.approx(list(expected))


def test_theilsen_reports_no_p_value():
    # Arrange
    x, y = [1, 2, 3, 4], [1, 2, 3, 5]
    # Act
    out = run_test_sync("theilsen", [x, y])
    # Assert
    assert {"p_value", "statistic", "significant", "stars"} & set(out) == set()


def test_anova_2way_is_statsmodels():
    # Arrange
    y, a, b = _balanced()
    # Act
    out = run_test_sync("anova_2way", [y.tolist(), a.tolist(), b.tolist()])
    # Assert
    assert [e["p_value"] for e in out["effects"]] == pytest.approx(_reference(y, a, b))


def test_anova_2way_from_a_file_takes_text_levels(tmp_path):
    # Arrange
    y, a, b = _balanced()
    source = tmp_path / "two_way.csv"
    pd.DataFrame(
        {"y": y, "drug": np.array(["none", "low", "high"])[a], "sex": np.array(["m", "f"])[b]}
    ).to_csv(source, index=False)
    # Act
    out = asyncio.run(
        run_test_handler("anova_2way", data_file=str(source), columns=["y", "drug", "sex"])
    )
    # Assert
    assert (
        [e["p_value"] for e in out["effects"]],
        out["provenance"]["source"]["factor_levels"],
    ) == (
        pytest.approx(_reference(y, a, b)),
        {"drug": ["high", "low", "none"], "sex": ["f", "m"]},
    )


def test_anova_2way_from_a_file_keeps_a_level_named_none(tmp_path):
    # Arrange
    y, a, b = _balanced()
    source = tmp_path / "long.csv"
    pd.DataFrame(
        {"y": y, "drug": np.take(["None", "low", "high"], a), "sex": np.take(["f", "m"], b)}
    ).to_csv(source, index=False)
    # Act
    out = asyncio.run(
        run_test_handler("anova_2way", data_file=str(source), columns=["y", "drug", "sex"])
    )
    # Assert
    assert out["provenance"]["source"]["factor_levels"]["drug"] == ["None", "high", "low"]


@pytest.mark.parametrize(
    "name, data",
    [
        ("normality", [SAMPLES[1]]),
        ("theilsen", [[1, 2, 3, 4], [1, 2, 3, 5]]),
        ("anova_2way", [v.tolist() for v in _balanced()]),
    ],
)
def test_receipt_recomputes_to_the_same_result(name, data):
    # Arrange
    out = run_test_sync(name, data)
    # Act
    report = ss.verify(out)
    # Assert
    assert report["verified"] is True, report


LONG = "group,response_ms\nweb,120\napp,101\nweb,131\napp,99\nweb,125\napp,104\nweb,140\n"
WEB, APP = [120, 131, 125, 140], [101, 99, 104]


def _long_file(tmp_path, text=LONG):
    source = tmp_path / "long.csv"
    source.write_text(text)
    return str(source)


def _run(name, **kwargs):
    return asyncio.run(run_test_handler(name, **kwargs))


def test_group_col_splits_in_order_of_first_appearance(tmp_path):
    # Arrange
    source = _long_file(tmp_path)
    expected = run_test_sync("ttest_welch", [WEB, APP])
    # Act
    out = _run("ttest_welch", data_file=source, group_col="group", value_col="response_ms")
    # Assert
    assert (out.get("statistic"), out["provenance"]["source"]["groups"]) == (
        expected["statistic"],
        ["web", "app"],
    ), out


def test_a_result_from_group_col_verifies(tmp_path):
    # Arrange
    source = _long_file(tmp_path)
    out = _run("mannwhitneyu", data_file=source, group_col="group", value_col="response_ms")
    out.pop("timestamp", None)
    # Act
    report = ss.verify(out)
    # Assert
    assert report["verified"] is True, report


@pytest.mark.parametrize("columns", [["response_ms", "group"], None])
def test_a_long_file_without_group_col_says_what_to_pass(tmp_path, columns):
    # Arrange
    source = _long_file(tmp_path)
    # Act
    out = _run("ttest_ind", data_file=source, columns=columns)
    # Assert
    assert "pass group_col='group' and value_col='response_ms'" in out["error"]


@pytest.mark.parametrize("name", ["ttest_paired", "wilcoxon", "pearson", "chi2"])
def test_group_col_is_refused_where_rows_would_have_to_match(tmp_path, name):
    # Arrange
    source = _long_file(tmp_path)
    # Act
    out = _run(name, data_file=source, group_col="group", value_col="response_ms")
    # Assert
    assert "does not take group_col" in out.get("error", ""), out


@pytest.mark.parametrize(
    "kwargs",
    [{"group_col": "group"}, {"group_col": "group", "value_col": "response_ms", "columns": ["x"]}],
)
def test_half_or_doubled_column_arguments_are_refused(tmp_path, kwargs):
    # Arrange
    source = _long_file(tmp_path)
    # Act
    out = _run("ttest_ind", data_file=source, **kwargs)
    # Assert
    assert "Pass group_col and value_col together" in out.get("error", ""), out


def test_group_col_that_does_not_exist_names_the_columns(tmp_path):
    # Arrange
    source = _long_file(tmp_path)
    # Act
    out = _run("ttest_ind", data_file=source, group_col="arm", value_col="response_ms")
    # Assert
    assert "Available: ['group', 'response_ms']" in out.get("error", ""), out


@pytest.mark.parametrize("argument", ["group_col", "value_col"])
def test_both_descriptions_of_run_test_have_the_argument(argument):
    # Arrange
    from scitex_stats import _server
    from scitex_stats._mcp.tool_schemas import get_tool_schemas

    listed = next(t for t in get_tool_schemas() if t.name == "run_test")
    # Act
    served = asyncio.run(_server.mcp.get_tool("run_test")).parameters
    # Assert
    assert argument in served["properties"] and argument in listed.inputSchema["properties"]


@pytest.mark.parametrize("cell", ["", "   "])
def test_a_row_without_a_group_is_left_out_and_counted(tmp_path, cell):
    # Arrange
    source = _long_file(tmp_path, LONG + f"{cell},500\n{cell},501\n")
    # Act
    out = _run("ttest_welch", data_file=source, group_col="group", value_col="response_ms")
    # Assert
    assert (out.get("rows_without_group"), out["provenance"]["source"]["groups"]) == (2, ["web", "app"]), out


def test_a_result_with_rows_left_out_verifies(tmp_path):
    # Arrange
    source = _long_file(tmp_path, LONG + ",500\n")
    out = _run("ttest_welch", data_file=source, group_col="group", value_col="response_ms")
    out.pop("timestamp", None)
    # Act
    report = ss.verify(out)
    # Assert
    assert report["verified"] is True, report


@pytest.mark.parametrize(
    "name, instead",
    [("ttest_paired", "subject_col"), ("pearson", "one per variable"), ("chi2", "counts")],
)
def test_the_refusal_names_what_works_instead(tmp_path, name, instead):
    # Arrange
    source = _long_file(tmp_path)
    # Act
    out = _run(name, data_file=source, group_col="group", value_col="response_ms")
    # Assert
    assert instead in out.get("error", ""), out
