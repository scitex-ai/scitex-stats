"""Failure responses for unusable descriptive-statistics input."""

import asyncio
import json
import math
from decimal import Decimal, localcontext

import pytest
from fastmcp import Client

from scitex_stats._mcp import mcp
from scitex_stats._mcp.handlers import describe_handler


@pytest.mark.parametrize("data", [[], [float("nan")], [float("nan"), float("nan")]])
def test_describe_unusable_data_reports_failure(data):
    # Arrange
    # Act
    result = asyncio.run(describe_handler(data=data))
    # Assert
    assert result["success"] is False


@pytest.mark.parametrize("data", [[], [float("nan")], [float("nan"), float("nan")]])
def test_describe_unusable_data_keeps_error_message(data):
    # Arrange
    # Act
    result = asyncio.run(describe_handler(data=data))
    # Assert
    assert result.get("error") == "No valid data points"


def test_describe_refuses_infinite_values_and_counts_them():
    # Arrange
    data = [1.0, 2.0, float("inf"), float("nan")]
    # Act
    result = asyncio.run(describe_handler(data=data))
    # Assert
    assert result == {"success": False, "error": "1 of 3 values are infinite"}


def test_describe_mcp_preserves_distinct_fractional_percentiles():
    # Arrange
    # For [0, 100], linear interpolation at percentile p gives p itself.
    expected = {
        "0": 0,
        "25": 25,
        "25.000001": 25.000001,
        "25.000002": 25.000002,
        "100": 100,
    }

    async def describe():
        async with Client(mcp) as client:
            result = await client.call_tool(
                "describe_data",
                {"data": [0, 100], "percentiles": list(expected.values())},
            )
        return json.loads(result.content[0].text)

    # Act
    payload = asyncio.run(describe())
    # Assert
    assert payload["percentiles"] == pytest.approx(expected, rel=1e-12)


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        ([1, None, 3], (True, 2, 2.0, None)),
        ([None, None], (False, None, None, "No valid data points")),
    ],
)
def test_describe_mcp_accepts_json_null_as_missing(data, expected):
    # Arrange
    async def describe():
        async with Client(mcp) as client:
            return await client.call_tool("describe_data", {"data": data})

    # Act
    result = asyncio.run(describe())
    payload = json.loads(result.content[0].text)
    # Assert
    assert (
        payload["success"],
        payload.get("n"),
        payload.get("mean"),
        payload.get("error"),
    ) == expected


@pytest.mark.parametrize(
    "data",
    [
        [-1e200, 1e200],
        [-1e-200, 1e-200],
        [-1.5e308, 1.5e308],
        [-8e153, -8e153, 8e153, 8e153],
        [-1e-160, 1e-160],
        [1e200, math.nextafter(1e200, math.inf)],
        pytest.param([1e150, math.nextafter(1e150, math.inf)], id="nearby-pair"),
        pytest.param(
            [1e150, 1e150, math.nextafter(1e150, math.inf)],
            id="nearby-repeated",
        ),
        pytest.param(
            [math.nextafter(1e150, math.inf), 1e150, 1e150],
            id="nearby-permuted",
        ),
        pytest.param([-1e150, math.nextafter(-1e150, -math.inf)], id="nearby-negative"),
        pytest.param([1e150] * 7, id="nearby-constant"),
    ],
)
def test_describe_mcp_preserves_representable_spread(data):
    # Arrange
    with localcontext() as context:
        context.prec = 400
        values = [Decimal.from_float(value) for value in data]
        mean = sum(values) / len(values)
        variance = sum((value - mean) ** 2 for value in values) / (len(values) - 1)
        expected = {
            "std": float(variance.sqrt()),
            "var": float(variance),
            "sem": float((variance / len(values)).sqrt()),
        }

    async def describe():
        async with Client(mcp) as client:
            result = await client.call_tool("describe_data", {"data": data})
        return json.loads(result.content[0].text)

    # Act
    payload = asyncio.run(describe())
    # Assert
    assert {key: payload[key] for key in expected} == {
        key: None if math.isinf(value) else pytest.approx(value, rel=1e-15, abs=0)
        for key, value in expected.items()
    }


def test_describe_rounds_subnormal_sem_to_even_at_the_midpoint():
    # Arrange
    unit = math.ulp(0.0)
    data = [0.0, 3 * unit]

    # Act
    payload = asyncio.run(describe_handler(data=data))

    # Assert: the SEM of two observations is half their distance.
    assert payload["sem"] == 2 * unit
