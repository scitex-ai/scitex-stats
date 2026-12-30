"""MCP ``run_test``: tests whose result has another shape than one statistic and one p.

Up to 1.3.0 ``normality`` always answered p = 1 "not significant" (no p was found, so 1.0
was reported), and ``theilsen`` and ``anova_2way`` always failed with a ``TypeError``.
"""

import asyncio
import json

import numpy as np
import pandas as pd
import pytest
from fastmcp import Client
from scipy import stats
from statsmodels.formula.api import ols
from statsmodels.stats.anova import anova_lm

import scitex_stats as ss
from scitex_stats._mcp._handlers._recommend import recommend_tests_handler
from scitex_stats._mcp._handlers._run_test import (
    _convert_to_mcp_format,
    run_test_handler,
    run_test_sync,
)
from scitex_stats._server import mcp

SAMPLES = [[1.0] * 9 + [50.0], list(np.random.default_rng(3).normal(size=20))]
SLOPE = ["slope", "intercept", "low_slope", "high_slope"]


def _balanced():
    a = np.repeat([0, 1, 2], 8)
    b = np.tile(np.repeat([0, 1], 4), 3)
    noise = np.tile([-1.3, -0.4, 0.2, 1.5], 6)
    return 2 * a + 1.2 * b + 1.7 * a * b + noise, a, b


def _reference(y, a, b):
    table = anova_lm(
        ols("y ~ C(a) * C(b)", pd.DataFrame({"y": y, "a": a, "b": b})).fit()
    )
    return table["PR(>F)"].iloc[:3].tolist()


def test_mcp_can_run_its_default_recommendation():
    # Arrange
    groups = [[1, 2, 3, 4, 5], [4, 8, 5, 10, 11]]
    expected = stats.ttest_ind(*groups, equal_var=False)
    # Act
    recommendation = asyncio.run(recommend_tests_handler(top_k=1))
    name = recommendation["recommendations"][0]["name"]
    result = run_test_sync(name, groups)
    # Assert
    assert (name, result["p_value"]) == ("ttest_welch", pytest.approx(expected.pvalue))


@pytest.mark.parametrize(
    ("tool", "arguments"),
    [
        ("normality_test", {"data": [1, 1, 1]}),
        ("run_test", {"test_name": "shapiro", "data": [[1, 1, 1]]}),
    ],
)
def test_mcp_shapiro_serializes_undefined_statistics_as_json_null(tool, arguments):
    # Arrange
    def reject_non_json_number(number):
        raise ValueError(number)

    async def run():
        async with Client(mcp) as client:
            result = await client.call_tool(tool, arguments)
        return json.loads(result.content[0].text, parse_constant=reject_non_json_number)

    # Act
    payload = asyncio.run(run())
    # Assert
    assert (payload["success"], payload["statistic"], payload["p_value"]) == (
        True,
        None,
        None,
    )


def test_mcp_preserves_a_stated_mixed_design():
    # Arrange
    design = "mixed"
    # Act
    result = asyncio.run(recommend_tests_handler(design=design, paired=True))
    # Assert
    assert result["context"]["design"] == design


@pytest.mark.parametrize("design_options", [{"design": "within"}, {"paired": True}])
def test_mcp_runs_the_paired_recommendation(design_options):
    # Arrange
    groups = [[1, 2, 3, 4], [2, 4, 3, 7]]
    expected = stats.ttest_rel(*groups).pvalue

    async def recommend_and_run():
        async with Client(mcp) as client:
            recommendation = await client.call_tool(
                "recommend_tests", {**design_options, "top_k": 1}
            )
            payload = json.loads(recommendation.content[0].text)
            name = next(iter(payload["recommendations"]), {}).get("name")
            if name is None:
                return payload["context"], None, None
            execution = await client.call_tool(
                "run_test", {"test_name": name, "data": groups}
            )
            return (
                payload["context"],
                name,
                json.loads(execution.content[0].text).get("p_value"),
            )

    # Act
    context, name, p_value = asyncio.run(recommend_and_run())
    # Assert
    assert (context["design"], context["paired"], name, p_value) == (
        "within",
        True,
        "ttest_rel",
        pytest.approx(expected),
    )


@pytest.mark.parametrize("sample", SAMPLES)
def test_normality_is_scipys_shapiro(sample):
    # Arrange
    expected = stats.shapiro(sample)
    # Act
    out = run_test_sync("normality", [sample])
    # Assert
    assert (
        out["statistic"],
        out["p_value"],
        out["significant"],
        out["all_normal"],
    ) == (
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
        {
            "y": y,
            "drug": np.array(["none", "low", "high"])[a],
            "sex": np.array(["m", "f"])[b],
        }
    ).to_csv(source, index=False)
    # Act
    out = asyncio.run(
        run_test_handler(
            "anova_2way", data_file=str(source), columns=["y", "drug", "sex"]
        )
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
        {
            "y": y,
            "drug": np.take(["None", "low", "high"], a),
            "sex": np.take(["f", "m"], b),
        }
    ).to_csv(source, index=False)
    # Act
    out = asyncio.run(
        run_test_handler(
            "anova_2way", data_file=str(source), columns=["y", "drug", "sex"]
        )
    )
    # Assert
    assert out["provenance"]["source"]["factor_levels"]["drug"] == [
        "None",
        "high",
        "low",
    ]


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
