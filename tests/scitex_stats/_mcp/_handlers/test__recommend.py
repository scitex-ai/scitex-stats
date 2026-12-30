"""The recommending MCP tool names tests as the running MCP tool takes them."""

from __future__ import annotations

import asyncio

import pytest

from scitex_stats._mcp._handlers._recommend import recommend_tests_handler
from scitex_stats._mcp._handlers._run_test import _TEST_DISPATCH, tool_name

CASES = [
    (n_groups, outcome, design)
    for n_groups in (1, 2, 3, 4)
    for outcome in ("continuous", "ordinal", "categorical", "binary")
    for design in ("between", "within")
]


def _recommended(n_groups, outcome, design):
    answer = asyncio.run(
        recommend_tests_handler(
            n_groups=n_groups, outcome_type=outcome, design=design, top_k=50
        )
    )
    return answer["recommendations"]


@pytest.mark.parametrize("n_groups, outcome, design", CASES)
def test_every_recommended_name_is_one_the_run_test_tool_takes(n_groups, outcome, design):
    # Arrange
    case = (n_groups, outcome, design)
    # Act
    names = {item["name"] for item in _recommended(*case)}
    # Assert
    assert names - set(_TEST_DISPATCH) == set()


@pytest.mark.parametrize("n_groups, outcome, design", CASES)
def test_every_recommended_test_comes_with_its_own_reason(n_groups, outcome, design):
    # Arrange
    case = (n_groups, outcome, design)
    # Act
    bare = [i["name"] for i in _recommended(*case) if i["rationale"] == "Applicable to the given context"]
    # Assert
    assert bare == []


def test_tool_name_keeps_a_name_the_tool_already_has():
    # Arrange
    name = "fisher_exact"
    # Act
    result = tool_name(name)
    # Assert
    assert result == "fisher_exact"
