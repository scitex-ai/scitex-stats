"""A completed tool call needs a valid statistical result for the supplied data."""

import asyncio
import json
import math

import pytest

from scitex_stats._mcp._handlers._run_test import _TEST_DISPATCH, run_test_handler

CASES = sorted(_TEST_DISPATCH)
MINIMUM = "Student's t-test needs two nonempty groups and positive residual degrees of freedom. Add observations before running the test."
# These must not report success for a degenerate sample.
NEED_SPREAD = {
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


def request(name, data):
    return asyncio.run(run_test_handler(name, data=data))


def _degenerate_data(name, sample):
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
    return data


def _value_faults(report):
    """What is wrong with the numbers of a successful answer."""
    faults = []
    statistic, p = report.get("statistic"), report["p_value"]
    if (statistic is None) != (p is None):
        faults.append("only one of statistic and p_value is None")
    if any(isinstance(v, float) and math.isnan(v) for v in (statistic, p)):
        faults.append("NaN")
    elif p is None and statistic is None:
        faults.append("no statistic and no p_value, without a reason")
    elif p is not None and not 0 <= p <= 1:
        faults.append("p_value outside 0..1")
    return faults


def _is_explained_absence(report):
    """No statistic and no p-value, said openly with the reason."""
    reason = report.get("undefined")
    return (
        {"statistic", "p_value"} <= report.keys()
        and report["statistic"] is None
        and report["p_value"] is None
        and isinstance(reason, str)
        and bool(reason.strip())
    )


def _outcome_faults(name, report):
    """Three answers are allowed: a number, a refusal, an explained absence."""
    faults = []
    if not report["success"]:
        if not report["error"].strip():
            faults.append("rejected without a reason")
        if "p_value" in report:
            faults.append("rejected, but has a p_value")
        return faults
    if _is_explained_absence(report):
        return faults
    # Equal cell counts, or an exact rank test on a small sample, can be legitimate.
    if "p_value" in report:
        faults += _value_faults(report)
    if name in NEED_SPREAD:
        faults.append("succeeded on a degenerate sample")
    return faults


def _invented(statistic, p_value, undefined=None):
    return dict(
        success=True, statistic=statistic, p_value=p_value, undefined=undefined
    )


@pytest.mark.parametrize(
    "report,fault",
    [
        (_invented(1.0, float("nan")), "NaN"),
        (_invented(None, None, " "), "no statistic and no p_value, without a reason"),
        (
            _invented(None, 0.5, "constant"),
            "only one of statistic and p_value is None",
        ),
        (_invented(1.0, 1.5), "p_value outside 0..1"),
    ],
    ids=["nan", "none without reason", "one none", "p out of range"],
)
def test_a_wrong_answer_is_faulted(report, fault):
    # Arrange: "levene" may succeed, so only the numbers are at fault
    name = "levene"
    # Act
    faults = _outcome_faults(name, report)
    # Assert
    assert faults == [fault]


def test_an_explained_absence_is_accepted():
    # Arrange
    report = _invented(None, None, "both groups are constant")
    # Act
    faults = _outcome_faults("ttest_ind", report)
    # Assert
    assert faults == []


@pytest.mark.parametrize("name", CASES)
@pytest.mark.parametrize("sample", ["one", "constant", "nan"])
def test_result_is_defined_or_rejected(name, sample):
    """Use every registered test, including degenerate two-way layouts."""
    # Arrange
    data = _degenerate_data(name, sample)
    # Act
    report = request(name, data)
    faults = _outcome_faults(name, report)
    # Assert: the report must also be strict JSON
    assert (faults, bool(json.dumps(report, allow_nan=False))) == ([], True)


def test_one_row_csv_is_rejected_with_the_minimum(tmp_path):
    # Arrange
    csv = tmp_path / "tiny.csv"
    csv.write_text("x,y\n1,10\n", encoding="utf-8")
    # Act
    report = asyncio.run(
        run_test_handler("ttest_ind", data_file=str(csv), columns=["x", "y"])
    )
    # Assert
    assert (
        report["success"] is False,
        report["error"],
        "p_value" not in report,
    ) == (True, MINIMUM, True)


def test_paired_omission_preserves_valid_pairs():
    # Arrange
    data = [[1.0, 2.0, float("nan"), 5.0], [2.0, 4.0, 8.0, 6.0]]
    # Act
    report = request("ttest_paired", data)
    # Assert
    assert (
        report["success"] is True,
        0 <= report["p_value"] <= 1,
        "input_integrity" in report,
    ) == (True, True, True)


def test_independent_samples_with_spread():
    # Arrange
    data = [[2, 4, 7], [9, 11, 12]]
    # Act
    answer = request("ttest_ind", data)
    # Assert
    assert (answer["success"] is True, 0 <= answer["p_value"] <= 1) == (True, True)


def test_equal_counts_are_valid_fisher_data():
    # Arrange
    data = [[2, 2], [2, 2]]
    # Act
    result = request("fisher_exact", data)
    # Assert
    assert (result["success"] is True, result["p_value"]) == (True, 1.0)


def test_recheck_after_nan_omission():
    # Arrange
    data = [[1.0, float("nan")], [3.0, 4.0]]
    # Act
    result = request("ttest_ind", data)
    # Assert
    assert (
        result["success"] is True,
        result["input_integrity"]["n_excluded_total"],
        bool(result["warning"]),
        0.0 <= result["p_value"] <= 1.0,
    ) == (True, 1, True, True)
