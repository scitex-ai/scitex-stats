"""What is printed for a p-value: zero is a value, and a number that is no p is refused.

Up to 1.3.0 ``format_test_line`` printed the raw p-value when the adjusted one was exactly
0.0, and ``p_to_stars`` answered "invalid" or "NaN" as if they were symbols.
"""

import asyncio

import pytest

import scitex_stats as ss
from scitex_stats._mcp._handlers._stars import p_to_stars_handler
from scitex_stats.auto._formatting import format_test_line, format_test_line_compact

NAN, INF = float("nan"), float("inf")
NO_PROBABILITY = [-0.001, 1.001, NAN, INF, -INF]


@pytest.mark.parametrize("line", [format_test_line, format_test_line_compact])
@pytest.mark.parametrize(
    "adjusted, raw, shown",
    [
        (0.0, 0.04, "p_adj < 0.001"),
        (0.0, None, "p_adj < 0.001"),
        (None, 0.04, "p = 0.040"),
        (0.03, 0.04, "p_adj = 0.030"),
        (None, 0.0, "p < 0.001"),
    ],
)
def test_the_adjusted_p_is_shown_even_when_it_is_zero(line, adjusted, raw, shown):
    # Arrange
    test = {"test_name": "ttest_ind", "stat": 2.0, "p_raw": raw, "p_adj": adjusted}
    # Act
    text = line(test, style="plain")
    # Assert
    assert text == f"t = 2.00, {shown}"


@pytest.mark.parametrize("value", NO_PROBABILITY)
def test_python_gives_no_stars_for_a_number_that_is_no_probability(value):
    # Arrange
    message = "between 0 and 1"
    # Act
    call = lambda: ss.p_to_stars(value)  # noqa: E731
    # Assert
    with pytest.raises(ValueError, match=message):
        call()


@pytest.mark.parametrize("value", NO_PROBABILITY)
def test_mcp_gives_no_stars_for_a_number_that_is_no_probability(value):
    # Arrange
    call = p_to_stars_handler(p_value=value)
    # Act
    out = asyncio.run(call)
    # Assert
    assert (out["success"], "stars" in out, "p_value" in out["error"]) == (False, False, True)


@pytest.mark.parametrize(
    "cutoffs",
    [
        [],
        [0.01],
        [0.001, 0.01, 0.05, 0.1],
        [0.05, 0.01, 0.001],
        [0.001, 0.001, 0.05],
        [0.0, 0.01, 0.05],
        [0.001, 0.01, 1.01],
        [NAN, 0.01, 0.05],
    ],
)
def test_mcp_refuses_cutoffs_that_make_no_three_bands(cutoffs):
    # Arrange
    call = p_to_stars_handler(p_value=0.0001, thresholds=cutoffs)
    # Act
    out = asyncio.run(call)
    # Assert
    assert (out["success"], "stars" in out, "thresholds" in out["error"]) == (False, False, True)


@pytest.mark.parametrize(
    "value, stars", [(0.0, "***"), (0.001, "**"), (0.01, "*"), (0.05, "ns"), (1.0, "ns")]
)
def test_the_ends_of_the_range_are_probabilities(value, stars):
    # Arrange
    call = p_to_stars_handler(p_value=value)
    # Act
    out = asyncio.run(call)
    # Assert
    assert (out["stars"], ss.p_to_stars(value)) == (stars, stars)
