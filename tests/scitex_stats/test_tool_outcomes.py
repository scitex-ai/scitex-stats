"""A completed tool call needs a valid statistical result for the supplied data."""

import asyncio
import json

import pytest

from scitex_stats._mcp._handlers._run_test import _TEST_DISPATCH, run_test_handler

CASES = sorted(_TEST_DISPATCH)
MINIMUM = "Student's t-test needs two nonempty groups and positive residual degrees of freedom. Add observations before running the test."


def request(name, data):
    return asyncio.run(run_test_handler(name, data=data))


def test_one_row_csv(tmp_path):
    csv = tmp_path / "tiny.csv"
    csv.write_text("x,y\n1,10\n", encoding="utf-8")
    report = asyncio.run(
        run_test_handler("ttest_ind", data_file=str(csv), columns=["x", "y"])
    )
    assert report["success"] is False
    assert report["error"] == MINIMUM
    assert "p_value" not in report


@pytest.mark.parametrize("name", CASES)
@pytest.mark.parametrize("sample", ["one", "constant", "nan"])
def test_result_is_defined_or_rejected(name, sample):
    """Use every registered test, including degenerate two-way layouts."""
    count = {"anova_2way": 3, "friedman": 3, "cochran_q": 3}.get(name, 2)
    if name in {"ttest_1samp", "shapiro", "normality", "ks_1samp"}:
        count = 1
    rows = {"one": [1.0], "constant": [2.0] * 6, "nan": [float("nan"), 1.0]}[sample]
    data = [list(rows) for _ in range(count)]
    if name == "anova_2way":
        data[1:] = [
            [i % 2 for i in range(len(rows))],
            [(i // 2) % 2 for i in range(len(rows))],
        ]
    report = request(name, data)
    if not report["success"]:
        assert report["error"].strip()
        assert "p_value" not in report
    else:
        # Equal cell counts, or an exact rank test on a small sample, can be legitimate.
        if "p_value" in report:
            assert 0 <= report["p_value"] <= 1
        assert name not in {
            "ttest_ind",
            "ttest_paired",
            "ttest_1samp",
            "pearson",
            "spearman",
            "kendall",
            "theilsen",
            "shapiro",
            "normality",
            "welch_anova",
            "anova",
            "anova_rm",
            "anova_2way",
        }
    json.dumps(report, allow_nan=False)


def test_paired_omission_preserves_valid_pairs():
    report = request(
        "ttest_paired", [[1.0, 2.0, float("nan"), 5.0], [2.0, 4.0, 8.0, 6.0]]
    )
    assert report["success"] is True
    assert 0 <= report["p_value"] <= 1
    assert "input_integrity" in report


def test_independent_samples_with_spread():
    answer = request("ttest_ind", [[2, 4, 7], [9, 11, 12]])
    assert answer["success"] is True
    assert 0 <= answer["p_value"] <= 1


def test_equal_counts_are_valid_fisher_data():
    result = request("fisher_exact", [[2, 2], [2, 2]])
    assert result["success"] is True
    assert result["p_value"] == 1.0


def test_recheck_after_nan_omission():
    result = request("ttest_ind", [[1.0, float("nan")], [3.0, 4.0]])
    assert result["success"] is True
    assert result["input_integrity"]["n_excluded_total"] == 1
    assert result["warning"]
    assert 0.0 <= result["p_value"] <= 1.0
