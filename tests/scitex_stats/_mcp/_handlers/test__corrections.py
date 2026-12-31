"""Tests for ``scitex_stats._mcp._handlers._corrections.correct_pvalues_handler``.

The handler is async; we wrap each call in ``asyncio.run`` so the suite
doesn't depend on pytest-asyncio (CI test envs without that plugin
otherwise see "async def functions are not natively supported").
"""

from __future__ import annotations

import asyncio
import json

import pytest
from fastmcp import Client

from scitex_stats._mcp._handlers._corrections import correct_pvalues_handler
from scitex_stats._server import mcp


def _run(**kwargs):
    return asyncio.run(correct_pvalues_handler(**kwargs))


def test_returns_success_with_required_keys_case_1():
    # Arrange
    # Act
    out = _run(pvalues=[0.01, 0.02, 0.03, 0.04])
    # Assert
    assert out["success"] is True

def test_returns_success_with_required_keys_original_pvalues_corrected_reject():
    # Arrange
    # Act
    out = _run(pvalues=[0.01, 0.02, 0.03, 0.04])
    # Assert
    for k in (
        "original_pvalues",
        "corrected_pvalues",
        "reject_null",
        "n_significant",
        "n_tests",
    ):
        assert k in out, f"missing: {k}"


def test_n_tests_matches_input():
    # Arrange
    pv = [0.01, 0.05, 0.1, 0.5, 0.9]
    # Act
    out = _run(pvalues=pv)
    # Assert
    assert out["n_tests"] == 5


def test_corrected_array_same_length_as_input_pvalues():
    # Arrange
    pv = [0.01, 0.02, 0.03]
    # Act
    out = _run(pvalues=pv)
    # Assert
    assert len(out["corrected_pvalues"]) == 3

def test_corrected_array_same_length_as_input_reject_null():
    # Arrange
    pv = [0.01, 0.02, 0.03]
    # Act
    out = _run(pvalues=pv)
    # Assert
    assert len(out["reject_null"]) == 3


def test_bonferroni_multiplies_by_n():
    """Bonferroni correction: corrected = min(1, p × n)."""
    # Arrange
    pv = [0.01, 0.02, 0.03]
    # Act
    out = _run(pvalues=pv, method="bonferroni")
    # Assert
    assert abs(out["corrected_pvalues"][0] - 0.03) < 1e-9


def test_corrected_pvalues_at_least_originals():
    """Any correction must be ≥ the raw p-value (more conservative)."""
    # Arrange
    pv = [0.001, 0.05, 0.5, 0.9]
    # Act
    out = _run(pvalues=pv, method="bonferroni")
    # Assert
    for raw, corr in zip(pv, out["corrected_pvalues"]):
        assert corr >= raw - 1e-12


def test_n_significant_counts_rejections_case_1():
    # Arrange
    pv = [0.001, 0.001, 0.5, 0.9]
    # Act
    out = _run(pvalues=pv, method="bonferroni", alpha=0.05)
    # Assert
    assert out["n_significant"] == 2

def test_n_significant_counts_rejections_reject_null():
    # Arrange
    pv = [0.001, 0.001, 0.5, 0.9]
    # Act
    out = _run(pvalues=pv, method="bonferroni", alpha=0.05)
    # Assert
    assert out["reject_null"] == [True, True, False, False]


def test_fdr_bh_default():
    # Arrange
    # Act
    out = _run(pvalues=[0.01, 0.02, 0.03])
    # Assert
    assert out["success"] is True


@pytest.mark.parametrize(
    "method",
    ["bonferroni", "fdr_bh", "fdr_by", "holm", "sidak"],
)
def test_supported_methods_success(method):
    # Arrange
    # Act
    out = _run(pvalues=[0.001, 0.01, 0.05, 0.5], method=method)
    # Assert
    assert out["success"] is True


def test_alpha_changes_n_significant():
    # Arrange
    pv = [0.01, 0.02, 0.04, 0.08]
    out_loose = _run(pvalues=pv, alpha=0.10)
    # Act
    out_strict = _run(pvalues=pv, alpha=0.001)
    # Assert
    assert out_strict["n_significant"] <= out_loose["n_significant"]


def test_unknown_method_is_an_error():
    """A name the package does not have is never answered with another method."""
    # Arrange
    pv = [0.01, 0.02, 0.03]
    # Act
    out = _run(pvalues=pv, method="not-a-method")
    # Assert
    assert (out["success"], "not-a-method" in out["error"]) == (False, True)


def test_original_pvalues_echoed():
    # Arrange
    pv = [0.012, 0.034]
    # Act
    out = _run(pvalues=pv)
    # Assert
    assert out["original_pvalues"] == pv


@pytest.mark.parametrize(
    ("pvalues", "corrected", "rejected", "n_tests"),
    [
        ([0.01, None, 0.03], [0.02, None, 0.06], [True, False, False], 2),
        ([None, None], [None, None], [False, False], 0),
    ],
)
def test_mcp_correction_round_trips_missing_values_as_json_null(
    pvalues, corrected, rejected, n_tests
):
    # Arrange
    def reject_non_json_number(number):
        raise ValueError(number)

    async def call():
        async with Client(mcp) as client:
            return await client.call_tool(
                "correct_pvalues", {"pvalues": pvalues, "method": "bonferroni"}
            )

    # Act
    response = asyncio.run(call())
    result = json.loads(response.content[0].text, parse_constant=reject_non_json_number)
    # Assert
    assert (
        result["success"],
        result["original_pvalues"],
        result["corrected_pvalues"],
        result["reject_null"],
        result["n_tests"],
        result["n_significant"],
    ) == (True, pvalues, corrected, rejected, n_tests, sum(rejected))
