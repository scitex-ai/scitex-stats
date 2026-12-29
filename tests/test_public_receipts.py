"""Frozen, invented inputs and unmodified results from the public 1.7.1 wheel."""

import importlib
import json
from pathlib import Path

import pytest
import scitex_stats as stats

BUNDLES = json.loads((Path(__file__).parent / "old171.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", sorted(BUNDLES))
def test_public_receipt(name):
    stored = BUNDLES[name]
    assert stored["provenance"]["versions"]["scitex-stats"] == "1.7.1"
    check = stats.verify(stored)
    assert check["verified"], check["summary"]
    assert not check["checks"][-1]["differences"]
    notes = check["checks"][-1].get("notes", [])
    if name.startswith("mcp_"):
        assert "version" in {n["field"] for n in notes}
    if name == "py_ttest_welch":
        power = next(n for n in notes if n["field"] == "power")
        assert power["stored"] == stored["power"] and power["recomputed"] is None
        assert "pooled" in power["reason"] and str(stored["power"]) in check["summary"]


@pytest.mark.parametrize(
    "name,field",
    [("py_ttest_ind", "power"), ("py_ttest_welch", "pvalue"), ("mcp_pearson", "statistic")],
)
def test_number_changed_during_recomputation(monkeypatch, name, field):
    module = importlib.import_module("scitex_stats._verify")
    original = module._recompute

    def different(*a, **k):
        result = original(*a, **k)
        result[field] += 0.001
        return result

    monkeypatch.setattr(module, "_recompute", different)
    report = stats.verify(BUNDLES[name])
    assert not report["verified"]
    # The old Welch power row is reconstructed from the freshly computed
    # numbers. A changed p also invalidates the old row-by-row comparison.
    expected = ["apa", field] if name == "py_ttest_welch" else [field]
    assert [d["field"] for d in report["checks"][-1]["differences"]] == expected


def test_notes_are_still_covered_by_the_original_receipt():
    edited = dict(BUNDLES["mcp_pearson"], version="edited")
    result = stats.verify(edited)
    assert not result["verified"]
    assert result["checks"][1]["status"] == "fail"


@pytest.mark.parametrize("method,field", [
    ("py_student", "power"),
    ("py_ttest_welch", "statistic"),
    ("mcp_anova_2way", "effects"),
])
def test_only_a_withdrawn_welch_estimate_can_disappear(method, field):
    module = importlib.import_module("scitex_stats._verify")
    stored = BUNDLES[method]
    assert stored[field] is not None
    fresh = dict(stored, **{field: None})
    check = module._comparison(stored, fresh)
    assert check["status"] == "fail"
    assert [d["field"] for d in check["differences"]] == [field]
