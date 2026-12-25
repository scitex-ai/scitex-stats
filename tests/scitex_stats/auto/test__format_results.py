"""Tests for `scitex_stats.format_results` (journal-style result line)."""

import asyncio

import pytest
from click.testing import CliRunner

from scitex_stats._cli import main
from scitex_stats._mcp._handlers._format import format_results_handler
from scitex_stats._schema import create_stat_result
from scitex_stats.auto import format_test_line
from scitex_stats.auto._format_results import format_results


def test_returns_line_and_stars_for_significant_result():
    # Arrange
    p_value = 0.003
    # Act
    result = format_results("t-test", 3.2, p_value, df=18)
    # Assert
    assert (result["style"], result["stars"], bool(result["formatted"])) == (
        "apa",
        "**",
        True,
    )


def test_effect_size_appears_in_formatted_line():
    # Arrange
    kwargs = dict(effect_size=0.81, effect_size_name="d")
    # Act
    result = format_results("t-test", 3.2, 0.003, df=18, **kwargs)
    # Assert
    assert "0.81" in result["formatted"]


@pytest.mark.parametrize("style", ["nature", "science", "brief", "unknown-journal"])
def test_a_style_that_does_not_exist_is_an_error(style):
    # Arrange
    message = f"Style '{style}' is not implemented. Styles: apa."
    # Act
    # Assert
    with pytest.raises(ValueError, match=message):
        format_results("t-test", 1.0, 0.5, style=style)


@pytest.mark.parametrize("style", ["nature", "science", "brief"])
def test_the_mcp_tool_answers_with_the_same_error(style):
    # Arrange
    call = format_results_handler("ttest_ind", 2.31, 0.028, df=28, style=style)
    # Act
    answer = asyncio.run(call)
    # Assert
    assert answer == {
        "success": False,
        "error": f"Style '{style}' is not implemented. Styles: apa.",
    }


def test_a_line_in_an_unknown_style_is_an_error():
    # Arrange
    test = {"test_name": "ttest_ind", "stat": 2.31, "p_raw": 0.028}
    # Act
    # Assert
    with pytest.raises(ValueError, match="Unknown style: 'nature'"):
        format_test_line(test, style="nature")


def test_the_command_line_names_the_styles():
    # Arrange
    arguments = ["format-pvalue", "0.03", "--style", "nature"]
    # Act
    result = CliRunner().invoke(main, arguments)
    # Assert
    assert (result.exit_code, "apa_latex" in result.output) == (2, True)


def test_a_stat_result_refuses_an_unknown_style():
    # Arrange
    result = create_stat_result("t-test", "t", 2.31, 0.028)
    # Act
    # Assert
    with pytest.raises(ValueError, match="Unknown style: 'nature'"):
        result.format_text("nature")
