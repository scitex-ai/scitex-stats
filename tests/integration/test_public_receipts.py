"""Frozen, invented inputs and unmodified results from the public 1.7.1 wheel."""

import importlib
import json
import sys
from pathlib import Path

import pytest

import scitex_stats as stats

BUNDLES = json.loads(
    (Path(__file__).parent.parent / "old171.json").read_text(encoding="utf-8")
)
MCP_NAMES = [name for name in sorted(BUNDLES) if name.startswith("mcp_")]
CHANGED = [
    ("py_ttest_ind", "power"),
    ("py_ttest_welch", "pvalue"),
    ("mcp_pearson", "statistic"),
    ("mcp_anova_rm", "statistic"),
]


@pytest.mark.parametrize("name", sorted(BUNDLES))
def test_public_receipt_still_verifies(name):
    # Arrange
    stored = BUNDLES[name]
    # Act
    check = stats.verify(stored)
    # Assert
    assert (
        stored["provenance"]["versions"]["scitex-stats"],
        bool(check["verified"]),
        list(check["checks"][-1]["differences"]),
    ) == ("1.7.1", True, []), check["summary"]


@pytest.mark.parametrize("name", MCP_NAMES)
def test_mcp_receipt_notes_the_version(name):
    # Arrange
    stored = BUNDLES[name]
    # Act
    notes = stats.verify(stored)["checks"][-1].get("notes", [])
    # Assert
    assert "version" in {n["field"] for n in notes}


def test_welch_receipt_notes_the_withdrawn_power():
    # Arrange
    stored = BUNDLES["py_ttest_welch"]
    # Act
    check = stats.verify(stored)
    notes = check["checks"][-1].get("notes", [])
    power = next(n for n in notes if n["field"] == "power")
    # Assert
    assert (
        power["stored"] == stored["power"],
        power["recomputed"],
        "pooled" in power["reason"],
        str(stored["power"]) in check["summary"],
    ) == (True, None, True, True)


def _verify_with_shifted_recomputation(stored, field):
    """Run the real verify and shift one number of what it recomputes."""
    code = importlib.import_module("scitex_stats._verify")._recompute.__code__

    def shift(frame, event, result):
        # The returned dict is the very object verify goes on to compare.
        if event == "return" and frame.f_code is code:
            result[field] += 0.001

    previous = sys.getprofile()
    sys.setprofile(shift)
    try:
        return stats.verify(stored)
    finally:
        sys.setprofile(previous)


@pytest.mark.parametrize("name,field", CHANGED)
def test_number_changed_during_recomputation(name, field):
    # Arrange
    stored = BUNDLES[name]
    # The old Welch power row is reconstructed from the freshly computed
    # numbers. A changed p also invalidates the old row-by-row comparison.
    expected = ["apa", field] if name == "py_ttest_welch" else [field]
    # Act
    report = _verify_with_shifted_recomputation(stored, field)
    # Assert
    assert (
        report["verified"],
        [d["field"] for d in report["checks"][-1]["differences"]],
    ) == (False, expected)


def test_notes_are_still_covered_by_the_original_receipt():
    # Arrange
    edited = dict(BUNDLES["mcp_pearson"], version="edited")
    # Act
    result = stats.verify(edited)
    # Assert
    assert (not result["verified"], result["checks"][1]["status"]) == (True, "fail")


@pytest.mark.parametrize("method,field", [
    ("py_student", "power"),
    ("py_ttest_welch", "statistic"),
    ("mcp_anova_2way", "effects"),
])
def test_only_a_withdrawn_welch_estimate_can_disappear(method, field):
    # Arrange
    module = importlib.import_module("scitex_stats._verify")
    stored = BUNDLES[method]
    fresh = dict(stored, **{field: None})
    # Act
    check = module._comparison(stored, fresh)
    # Assert
    assert (
        stored[field] is not None,
        check["status"],
        [d["field"] for d in check["differences"]],
    ) == (True, "fail", [field])


def _infinite_with(**changes):
    """The result with an infinite odds ratio beside a changed recomputation."""
    from scitex_stats._mcp._handlers._run_test import run_test_sync

    module = importlib.import_module("scitex_stats._verify")
    fresh = run_test_sync("fisher_exact", [[8, 2], [0, 9]])
    return module._comparison(BUNDLES["mcp_fisher_infinite"], {**fresh, **changes})


@pytest.mark.parametrize("field,value", [
    ("statistic", "-Infinity"),
    ("statistic", 12.5),
    ("effect_size", "NaN"),
    ("warning", "something else"),
    ("p_value", 0.5),
])
def test_an_infinite_ratio_equals_only_the_same_infinity(field, value):
    # Arrange
    changes = {field: value}
    # Act
    check = _infinite_with(**changes)
    # Assert
    assert [d["field"] for d in check["differences"]] == [field]


def test_an_undefined_odds_ratio_stays_an_error_for_new_calls():
    # Arrange
    from scitex_stats._mcp._handlers._run_test import run_test_sync

    # Act
    call = lambda: run_test_sync("fisher_exact", [[0, 0], [1, 5]])  # noqa: E731
    # Assert
    with pytest.raises(ValueError, match="finite statistic"):
        call()
