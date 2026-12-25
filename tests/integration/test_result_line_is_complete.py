"""The result line prints the interval it is given and names an adjusted p-value.

Up to 1.5.2 ``format_results`` took ``ci_lower`` and ``ci_upper`` and dropped them, and
a p of .01 corrected to .03 was printed as "p = 0.030", as if it were the raw one.
"""

import asyncio

import pytest

from scitex_stats import format_results
from scitex_stats._mcp._handlers._format import format_results_handler
from scitex_stats.auto import apply_multiple_correction, format_test_line

TEST = dict(test_name="ttest_ind", statistic=2.31, p_value=0.028, df=28)
EFFECT = dict(effect_size=0.72, effect_size_name="d")
LINE = r"\mathit{t}(28.0) = 2.31, \mathit{p} = 0.028, d = 0.72"


@pytest.mark.parametrize(
    "level, shown",
    [
        (None, "CI [-0.02, 1.46]"),
        (0.95, r"95\% CI [-0.02, 1.46]"),
        (0.999, r"99.9\% CI [-0.02, 1.46]"),
    ],
)
def test_the_interval_follows_the_effect_size(level, shown):
    # Arrange
    interval = dict(ci_lower=-0.02, ci_upper=1.46, ci_level=level)
    # Act
    line = format_results(**TEST, **EFFECT, **interval)["formatted"]
    # Assert
    assert line == f"{LINE}, {shown}"


@pytest.mark.parametrize(
    "arguments",
    [
        dict(**EFFECT, ci_lower=-0.02),
        dict(**EFFECT, ci_upper=1.46),
        dict(**EFFECT, ci_level=0.95),
        dict(ci_lower=-0.02, ci_upper=1.46),
        dict(**EFFECT, ci_lower=-0.02, ci_upper=1.46, ci_level=95),
    ],
    ids=["lower alone", "upper alone", "level alone", "no effect size", "level in percent"],
)
def test_an_interval_that_cannot_be_printed_is_refused(arguments):
    # Arrange
    call = lambda: format_results(**TEST, **arguments)  # noqa: E731
    # Act
    # Assert
    with pytest.raises(ValueError, match="ci_l"):
        call()


def test_the_mcp_tool_prints_the_interval():
    # Arrange
    call = format_results_handler(**TEST, **EFFECT, ci_lower=-0.02, ci_upper=1.46, ci_level=0.95)
    # Act
    line = asyncio.run(call)["formatted"]
    # Assert
    assert line == LINE + r", 95\% CI [-0.02, 1.46]"


@pytest.mark.parametrize(
    "style, shown",
    [
        ("plain", "p_adj = 0.030 (Bonferroni)"),
        ("apa_latex", r"\mathit{p}_{\mathrm{adj}} = 0.030 (Bonferroni)"),
        ("apa_html", "<i>p</i><sub>adj</sub> = 0.030 (Bonferroni)"),
    ],
)
def test_a_corrected_p_is_named_as_such(style, shown):
    # Arrange: Bonferroni, 3 * .01 = .03
    rows = [{"test_name": "ttest_ind", "p_raw": p} for p in (0.01, 0.2, 0.3)]
    # Act
    line = format_test_line(apply_multiple_correction(rows, "bonferroni")[0], style=style)
    # Assert
    assert line == shown


def test_a_p_that_no_method_corrected_keeps_its_name():
    # Arrange
    rows = [{"test_name": "ttest_ind", "p_raw": 0.01}]
    # Act
    line = format_test_line(apply_multiple_correction(rows, "none")[0], style="plain")
    # Assert
    assert line == "p = 0.010"
