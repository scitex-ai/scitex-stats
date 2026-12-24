"""MCP tools for Fisher's circular skewness and kurtosis: the Python values, or an error."""

import asyncio
import json

import numpy as np
import pytest

from scitex_stats import _server, descriptive

ANGLES = [0.2, 0.9, 1.4, 2.5, 4.0]
WEIGHTS = [1.0, 3.0, 2.0, 2.0, 1.0]
NAMES = ["circular_skewness_fisher", "circular_kurtosis_fisher"]


def _call(name, **arguments):
    tool = getattr(_server, f"descriptive_{name}")
    return json.loads(asyncio.run(getattr(tool, "fn", tool)(**arguments)))


@pytest.mark.parametrize("name", NAMES)
def test_tool_gives_the_python_value_with_weights(name):
    # Arrange
    expected = getattr(descriptive, name)(np.array([ANGLES]), np.array([WEIGHTS]))[0]
    # Act
    out = _call(name, angles=ANGLES, values=WEIGHTS)
    # Assert
    assert (out["success"], out["statistic"], out["n"], out["value"]) == (True, name, 5, expected)


@pytest.mark.parametrize("name", NAMES)
def test_tool_counts_every_angle_once_without_weights(name):
    # Arrange
    expected = _call(name, angles=ANGLES, values=[1.0] * 5)["value"]
    # Act
    out = _call(name, angles=ANGLES)
    # Assert
    assert out["value"] == expected


@pytest.mark.parametrize(
    "arguments, reason",
    [
        ({"angles": []}, "non-empty"),
        ({"angles": ANGLES, "values": [1.0]}, "one weight per angle"),
        ({"angles": [0.1, float("nan")]}, "finite"),
        ({"angles": ANGLES, "values": [0.0] * 5}, "not all zero"),
        ({"angles": [1.0, 1.0, 1.0]}, "same direction"),
    ],
)
@pytest.mark.parametrize("name", NAMES)
def test_tool_reports_input_without_a_statistic_as_an_error(name, arguments, reason):
    # Arrange
    call = arguments
    # Act
    out = _call(name, **call)
    # Assert
    assert (out["success"], "value" in out, reason in out["error"]) == (False, False, True)
