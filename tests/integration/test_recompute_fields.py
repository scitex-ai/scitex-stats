"""Recompute must independently catch altered claims even after both hashes match."""

import copy
import json
import math
import re
from pathlib import Path

import pytest

import scitex_stats as ss
from scitex_stats._provenance import hash_result, receipt_hash


def _reseal(result):
    prov = result["provenance"]
    prov["result_sha256"] = hash_result(result)
    prov["receipt_sha256"] = receipt_hash(prov)
    return result


@pytest.fixture(scope="module")
def saved():
    old = json.loads((Path(__file__).parent.parent / "old171.json").read_text(encoding="utf-8"))
    groups = list(old["mcp_anova_rm"]["provenance"]["inputs"].values())
    rm = ss.run_test("anova_rm", groups=[s["values"] for s in groups])
    assert ss.verify(rm)["verified"]
    assert ss.verify(old["mcp_anova_rm"])["verified"]
    return {**old, "python_rm": rm}


def _verdict(record, field):
    """How a reissued record is judged, with ``field`` as the altered claim."""
    answer = ss.verify(_reseal(record))
    checks = {c["name"]: c["status"] for c in answer["checks"]}
    return (
        checks["result"],
        checks["receipt"],
        checks["inputs"],
        bool(answer["verified"]),
        checks["recompute"],
        field in [d["field"] for d in answer["checks"][-1].get("differences", [])],
    )


# Both hashes and the inputs pass; only the recomputation objects, to that field.
REFUSED = ("pass", "pass", "pass", False, "fail", True)
CASES = ["py_ttest_welch", "python_rm", "py_ttest_ind"]


@pytest.mark.parametrize("case", CASES)
def test_reissued_receipt_with_another_test_name(saved, case):
    # Arrange
    forged = copy.deepcopy(saved[case])
    forged["test"] = "Unrelated test"
    # Act
    verdict = _verdict(forged, "test")
    # Assert
    assert verdict == REFUSED


@pytest.mark.parametrize("case", CASES)
@pytest.mark.parametrize("field", ["statistic", "df", "p_value"])
def test_reissued_receipt_with_a_false_claim(saved, case, field):
    # Arrange
    forged = copy.deepcopy(saved[case])
    apa = forged["apa"]
    text = apa["plain"]
    # Change one number, leaving the numerical result itself untouched.
    patterns = {
        "statistic": (r"[)] = [^,]+", ") = 99.91"),
        "df": (r"[(][0-9., ]+[)]", "(999)"),
        "p_value": (r"p [=<>] [0-9.]+", "p = .750"),
    }
    expression, replacement = patterns[field]
    apa["plain"], count = re.subn(expression, replacement, text, count=1)
    altered = apa["plain"] != text
    # Act
    verdict = _verdict(forged, "apa")
    # Assert
    assert (count, altered, verdict) == (1, True, REFUSED)


@pytest.mark.parametrize("field", ["plain", "html", "latex", "segments", "table"])
def test_only_the_original_welch_power_row_is_allowed(saved, field):
    # Arrange
    forged = copy.deepcopy(saved["py_ttest_welch"])
    part = forged["apa"][field]
    # A list of cells is altered in its first cell, a rendering at its end.
    target, key, value = (
        (part[0], "text", "wrong")
        if field in ("table", "segments")
        else (forged["apa"], field, part + " p = .999")
    )
    target[key] = value
    # Act
    verdict = _verdict(forged, "apa")
    # Assert
    assert verdict == REFUSED


@pytest.mark.parametrize("field", ["test", "version", "effect_size_ci_method", "method_note"])
def test_no_descriptive_field_can_hide_a_new_claim(saved, field):
    # Arrange
    record = dict(saved["mcp_anova_rm"])
    record[field] = "p = .0001, significant"
    # Act
    verdict = _verdict(record, field)
    # Assert
    assert verdict == REFUSED


def test_a_swapped_mcp_name_is_not_a_version_note(saved):
    # Arrange
    record = dict(saved["mcp_anova_rm"], test="One-way ANOVA")
    # Act
    verdict = _verdict(record, "test")
    # Assert
    assert verdict == REFUSED


@pytest.mark.parametrize("field", ["power", "p", "statistic", "df", "significance", "n_1"])
def test_other_cells_of_original_welch_table_are_strict(saved, field):
    # Arrange
    record = copy.deepcopy(saved["py_ttest_welch"])
    row = next(r for r in record["apa"]["table"] if r["key"] == field)
    row["value_plain"] = "0.999"
    row["value"][0]["text"] = "0.999"
    # Act
    verdict = _verdict(record, "apa")
    # Assert
    assert verdict == REFUSED


def test_only_the_previous_pooled_power_value_can_be_retired(saved):
    # Arrange
    record = copy.deepcopy(saved["py_ttest_welch"])
    record["power"] = 0.01
    # Act
    verdict = _verdict(record, "power")
    # Assert
    assert verdict == REFUSED


def test_previous_label_is_specific_to_the_repeated_measures_test(saved):
    # Arrange
    record = dict(saved["mcp_ttest_ind"], test=saved["mcp_anova_rm"]["test"])
    # Act
    verdict = _verdict(record, "test")
    # Assert
    assert verdict == REFUSED


def test_changed_interval_description_with_a_number_fails():
    # Arrange
    result = ss.run_test("ttest_ind", [1.0, 2.0, 4.0, 7.0], [4.0, 8.0, 9.0, 11.0])
    result["effect_size_ci_method"] = "The reported effect is 10 with p = .750"
    # Act
    verdict = _verdict(result, "effect_size_ci_method")
    # Assert
    assert verdict == REFUSED


def test_existing_method_note_must_match():
    # Arrange
    from scitex_stats._mcp._handlers._run_test import run_test_sync

    answer = run_test_sync("ttest_ind", [[1, 2, 3], [2, 4, 9]])
    answer["method_note"] = "Significant at p = .001"
    # Act
    verdict = _verdict(answer, "method_note")
    # Assert
    assert verdict == REFUSED


@pytest.mark.parametrize(
    ("case", "field", "value"),
    [
        ("mcp_fisher_undefined", "ci_lower", 0.5),
        ("mcp_brunner_munzel", "H0", "p = .001"),
    ],
)
def test_historical_fields_still_require_the_original_value(saved, case, field, value):
    # Arrange
    record = copy.deepcopy(saved[case])
    record[field] = value

    # Act
    verdict = _verdict(record, field)

    # Assert
    assert verdict == REFUSED


def test_historical_anova_requires_an_exact_match(saved):
    # Arrange
    record = copy.deepcopy(saved["mcp_anova_rm"])
    record["statistic"] = math.nextafter(record["statistic"], -math.inf)

    # Act
    verdict = _verdict(record, "statistic")

    # Assert
    assert verdict == REFUSED
