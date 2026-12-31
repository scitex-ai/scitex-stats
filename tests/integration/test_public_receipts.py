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


def _verify_with_shifted_recomputation(stored, field, shift_by=0.001):
    """Run the real verify and shift one number of what it recomputes."""
    code = importlib.import_module("scitex_stats._verify")._recompute.__code__

    def shift(frame, event, result):
        # The returned dict is the very object verify goes on to compare.
        if event == "return" and frame.f_code is code:
            result[field] += shift_by

    previous = sys.getprofile()
    sys.setprofile(shift)
    try:
        return stats.verify(stored)
    finally:
        sys.setprofile(previous)


def test_small_recomputation_drift_is_reported_without_failing_verification():
    # Arrange
    stored = BUNDLES["mcp_pearson"]
    # Act
    report = _verify_with_shifted_recomputation(stored, "ci_upper", 5e-12)
    check = report["checks"][-1]
    # Assert
    noted = any(
        note["field"] == "ci_upper" and "tolerance" in note["reason"]
        for note in check["notes"]
    )
    assert (report["verified"], check["differences"], noted) == (True, [], True)


@pytest.mark.parametrize("df_change", [0, 1])
def test_small_nested_recomputation_drift_preserves_exact_counts(df_change):
    # Arrange
    module = importlib.import_module("scitex_stats._verify")
    stored = BUNDLES["mcp_anova_2way"]
    effects = [dict(effect) for effect in stored["effects"]]
    effects[0]["statistic"] *= 1 + 5e-11
    effects[0]["df_error"] += df_change
    # Act
    check = module._comparison(stored, {**stored, "effects": effects})
    # Assert
    assert check["status"] == ("fail" if df_change else "pass")


def test_small_edit_to_a_saved_result_still_fails_the_exact_hash():
    # Arrange
    stored = BUNDLES["mcp_pearson"]
    edited = {**stored, "ci_upper": stored["ci_upper"] + 5e-12}
    # Act
    report = stats.verify(edited)
    # Assert
    assert (
        report["verified"],
        report["checks"][1]["status"],
        report["checks"][-1]["status"],
    ) == (False, "fail", "pass")


@pytest.mark.parametrize("field", ["df", "df_effect", "df_error"])
@pytest.mark.parametrize(
    "before,after,status",
    [
        (1.5045169443972182, 1.504516944397218, "pass"),
        (1.5045169443972182, 1.504516945, "fail"),
        (1e11, 1e11 + 1, "fail"),
    ],
)
def test_recomputation_compares_fractional_degrees_of_freedom(
    field, before, after, status
):
    # Arrange
    module = importlib.import_module("scitex_stats._verify")
    stored = {**BUNDLES["mcp_anova_rm"], field: before}
    # Act
    check = module._comparison(stored, {**stored, field: after})
    # Assert
    assert check["status"] == status


@pytest.mark.parametrize(
    "field,after,status",
    [
        ("statistic", 6e-31, "pass"),
        ("effect_size", 6e-31, "pass"),
        ("statistic", 1.01e-12, "fail"),
        ("effect_size", 1.01e-12, "fail"),
        ("p_value", 6e-31, "fail"),
    ],
)
def test_two_way_anova_effects_allow_only_near_zero_statistic_and_size_drift(
    field, after, status
):
    # Arrange
    module = importlib.import_module("scitex_stats._verify")
    original = BUNDLES["mcp_anova_2way"]
    effect, *rest = original["effects"]
    stored = {**original, "effects": [{**effect, field: 2e-31}, *rest]}
    fresh = {**original, "effects": [{**effect, field: after}, *rest]}
    # Act
    check = module._comparison(stored, fresh)
    # Assert
    assert check["status"] == status


def test_edited_receipt_function_does_not_select_a_wider_p_value_tolerance():
    # Arrange
    from scitex_stats._mcp._handlers._run_test import run_test_sync
    from scitex_stats._provenance import hash_result, receipt_hash

    stored = run_test_sync("pearson", [[1, 2, 3, 4, 5], [1, 4, 3, 2, 5]])
    stored["p_value"] *= 1 + 5e-7
    receipt = stored["provenance"]
    receipt["test"]["function"] = "test_shapiro"
    receipt["result_sha256"] = hash_result(stored)
    receipt["receipt_sha256"] = receipt_hash(receipt)
    # Act
    report = stats.verify(stored)
    # Assert
    assert [(check["name"], check["status"]) for check in report["checks"]] == [
        ("receipt", "pass"),
        ("result", "pass"),
        ("inputs", "pass"),
        ("recompute", "fail"),
    ]


@pytest.mark.parametrize("value", [0.0, -1e-230, 2e-230])
def test_recomputation_does_not_ignore_relative_changes_in_tiny_p_values(value):
    # Arrange
    module = importlib.import_module("scitex_stats._verify")
    stored = {**BUNDLES["mcp_pearson"], "p_value": 1e-230}
    # Act
    check = module._comparison(stored, {**stored, "p_value": value})
    # Assert
    assert [d["field"] for d in check["differences"]] == ["p_value"]


@pytest.mark.parametrize(
    "name,field,limit",
    [
        ("mcp_pearson", "statistic", 1e-10),
        ("mcp_pearson", "p_value", 1e-10),
        ("mcp_pearson", "effect_size", 1e-10),
        ("mcp_shapiro", "statistic", 1e-8),
        ("mcp_normality", "p_value", 1e-6),
    ],
)
@pytest.mark.parametrize("factor", [0.99, 1.01])
def test_recomputation_uses_the_documented_relative_limit(name, field, limit, factor):
    # Arrange
    module = importlib.import_module("scitex_stats._verify")
    stored = BUNDLES[name]
    changed = stored[field] * (1 + limit * factor)
    # Act
    check = module._comparison(stored, {**stored, field: changed})
    # Assert
    assert [d["field"] for d in check["differences"]] == ([field] if factor > 1 else [])


@pytest.mark.parametrize("factor", [0.99, 1.01])
def test_nested_anova_statistic_uses_the_documented_relative_limit(factor):
    # Arrange
    module = importlib.import_module("scitex_stats._verify")
    stored = BUNDLES["mcp_anova_2way"]
    effects = [dict(effect) for effect in stored["effects"]]
    effects[0]["statistic"] *= 1 + 1e-10 * factor
    # Act
    check = module._comparison(stored, {**stored, "effects": effects})
    # Assert
    assert [d["field"] for d in check["differences"]] == (
        ["effects"] if factor > 1 else []
    )


def test_p_value_drift_across_alpha_fails_inside_the_relative_limit():
    # Arrange
    module = importlib.import_module("scitex_stats._verify")
    stored = {**BUNDLES["mcp_shapiro"], "p_value": 0.05 - 1e-10}
    # Act
    check = module._comparison(stored, {**stored, "p_value": 0.05 + 1e-10})
    # Assert
    assert [d["field"] for d in check["differences"]] == ["p_value"]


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


@pytest.mark.parametrize(
    "method,field",
    [
        ("py_student", "power"),
        ("py_ttest_welch", "statistic"),
        ("mcp_anova_2way", "effects"),
    ],
)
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


@pytest.mark.parametrize(
    "field,value",
    [
        ("statistic", "-Infinity"),
        ("statistic", 12.5),
        ("effect_size", "NaN"),
        ("warning", "something else"),
        ("p_value", 0.5),
    ],
)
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
