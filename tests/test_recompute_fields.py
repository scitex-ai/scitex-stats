"""Recompute must independently catch altered claims even after both hashes match."""

import copy
import json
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
    old = json.loads((Path(__file__).parent / "old171.json").read_text(encoding="utf-8"))
    groups = list(old["mcp_anova_rm"]["provenance"]["inputs"].values())
    rm = ss.run_test("anova_rm", groups=[s["values"] for s in groups])
    assert ss.verify(rm)["verified"]
    assert ss.verify(old["mcp_anova_rm"])["verified"]
    return {**old, "python_rm": rm}


def _must_fail(record, field):
    answer = ss.verify(_reseal(record))
    checks = {c["name"]: c["status"] for c in answer["checks"]}
    assert checks["result"] == checks["receipt"] == checks["inputs"] == "pass"
    assert not answer["verified"], answer["summary"]
    assert checks["recompute"] == "fail"
    assert field in [d["field"] for d in answer["checks"][-1]["differences"]]


@pytest.mark.parametrize("case", ["py_ttest_welch", "python_rm", "py_ttest_ind"])
@pytest.mark.parametrize("field", ["statistic", "df", "p_value", "test"])
def test_reissued_receipt_with_a_false_claim(saved, case, field):
    forged = copy.deepcopy(saved[case])
    if field == "test":
        forged["test"] = "Unrelated test"
        _must_fail(forged, field)
    else:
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
        assert count == 1 and apa["plain"] != text
        _must_fail(forged, "apa")


@pytest.mark.parametrize("field", ["plain", "html", "latex", "segments", "table"])
def test_only_the_original_welch_power_row_is_allowed(saved, field):
    forged = copy.deepcopy(saved["py_ttest_welch"])
    part = forged["apa"][field]
    if field in ("table", "segments"):
        part[0]["text"] = "wrong"
    else:
        forged["apa"][field] += " p = .999"
    _must_fail(forged, "apa")


@pytest.mark.parametrize("field", ["test", "version", "effect_size_ci_method", "method_note"])
def test_no_descriptive_field_can_hide_a_new_claim(saved, field):
    record = dict(saved["mcp_anova_rm"])
    record[field] = "p = .0001, significant"
    _must_fail(record, field)


def test_a_swapped_mcp_name_is_not_a_version_note(saved):
    record = dict(saved["mcp_anova_rm"], test="One-way ANOVA")
    _must_fail(record, "test")


@pytest.mark.parametrize("field", ["power", "p", "statistic", "df", "significance", "n_1"])
def test_other_cells_of_original_welch_table_are_strict(saved, field):
    record = copy.deepcopy(saved["py_ttest_welch"])
    row = next(r for r in record["apa"]["table"] if r["key"] == field)
    row["value_plain"] = "0.999"
    row["value"][0]["text"] = "0.999"
    _must_fail(record, "apa")


def test_only_the_previous_pooled_power_value_can_be_retired(saved):
    record = copy.deepcopy(saved["py_ttest_welch"])
    record["power"] = 0.01
    _must_fail(record, "power")


def test_previous_label_is_specific_to_the_repeated_measures_test(saved):
    record = dict(saved["mcp_ttest_ind"], test=saved["mcp_anova_rm"]["test"])
    _must_fail(record, "test")


def test_changed_interval_description_with_a_number_fails():
    result = ss.run_test("ttest_ind", [1.0, 2.0, 4.0, 7.0], [4.0, 8.0, 9.0, 11.0])
    result["effect_size_ci_method"] = "The reported effect is 10 with p = .750"
    _must_fail(result, "effect_size_ci_method")


def test_existing_method_note_must_match():
    from scitex_stats._mcp._handlers._run_test import run_test_sync

    answer = run_test_sync("ttest_ind", [[1, 2, 3], [2, 4, 9]])
    answer["method_note"] = "Significant at p = .001"
    _must_fail(answer, "method_note")
