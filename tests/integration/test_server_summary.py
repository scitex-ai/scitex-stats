"""A short answer must preserve the evidence for a decision."""

import asyncio
import importlib
import inspect
import json
import sys
from statistics import NormalDist

import pytest

GROUPS = [[1, 2, 3, 4, 6], [3, 5, 11, 15, 19]]
EFFECT_KEYS = (
    "effect_size",
    "effect_size_metric",
    "effect_size_ci_lower",
    "effect_size_ci_upper",
    "ci_level",
)
TTEST = "scitex_stats.tests.parametric._test_ttest_ind"


def answer(name, **params):
    from scitex_stats import _server

    tool = getattr(_server, name)
    result = asyncio.run(getattr(tool, "fn", tool)(**params))
    reply = json.loads(result)
    assert reply["success"], reply.get("error")
    return reply


def _ttest(groups=GROUPS, **options):
    return importlib.import_module(TTEST).test_ttest_ind(*groups, **options)


@pytest.mark.parametrize(
    "groups, test_id, cause",
    [
        (GROUPS, "ttest_rel", "paired"),
        ([[1, 2, 3, 4, 80], [1, 1, 2, 2, 136]], "ttest_ind", "normality rejected"),
        (GROUPS, "brunner_munzel", "small samples"),
    ],
)
def test_explanation_uses_deciding_checks(groups, test_id, cause):
    # Arrange
    def row(detail):
        reply = answer(
            "check_applicability", groups=groups, design="independent", detail=detail
        )
        return next(r for r in reply["applicability"] if r["test_id"] == test_id)

    # Act
    short, full = row("summary"), row("full")
    target = "note" if full["applicable"] else "fail"
    deciding = [r["text"] for r in full["reason_items"] if r["status"] == target]
    # Assert
    assert (
        short["applicable"] == full["applicable"],
        bool(deciding),
        cause in short["reason"].lower(),
        short["reason"],
    ) == (True, True, True, " | ".join(deciding))


def test_all_reasons_survive_and_success_needs_no_filler():
    # Arrange
    from scitex_stats._mcp._handlers._recommend import _brief_results

    def synthetic(passes, *statuses):
        items = [{"status": status, "text": text} for status, text in statuses]
        return dict(
            test_id="example",
            applicable=passes,
            reason_items=items,
            reasons=[item["text"] for item in items],
        )

    rows = [
        synthetic(False, ("ok", "Scale"), ("fail", "Design"), ("fail", "Groups")),
        synthetic(True, ("ok", "Scale")),
    ]
    # Act
    reply = _brief_results({"applicability": rows})
    # Assert
    assert [r["reason"] for r in reply["applicability"]] == ["Design | Groups", None]


def _primary_reports():
    """The short and the full report, and the primary row of each."""
    params = dict(groups=GROUPS, design="independent", primary="ttest_welch")
    short = answer("run_all_applicable", **params)
    full = answer("run_all_applicable", detail="full", **params)
    row = next(r for r in short["results"] if r["role"] == "primary")
    ref = next(r for r in full["results"] if r["role"] == "primary")
    return short, row, ref


def test_primary_row_is_the_asked_test_with_counts():
    # Arrange
    expected = ("ttest_welch", [5, 5])
    # Act
    _, row, _ = _primary_reports()
    # Assert
    assert (row["test_id"], row["n_per_group"]) == expected


def test_primary_row_keeps_the_reportable_line():
    # Arrange
    interval = "95% CI"
    # Act
    _, row, ref = _primary_reports()
    # Assert
    assert (
        row["apa_plain"] == ref["apa_plain"],
        bool(row["apa_plain"]),
        interval in row["apa_plain"],
    ) == (True, True, True)


def test_primary_row_keeps_the_effect_and_interval():
    # Arrange
    keys = EFFECT_KEYS
    # Act
    _, row, ref = _primary_reports()
    # Assert
    assert [(row[k] == ref[k], ref[k] is not None) for k in keys] == [
        (True, True)
    ] * len(keys)


def test_primary_effect_lies_inside_its_interval():
    # Arrange
    level = pytest.approx(0.95)
    # Act
    _, row, _ = _primary_reports()
    # Assert
    assert (
        row["effect_size_ci_lower"] < row["effect_size"] < row["effect_size_ci_upper"],
        row["ci_level"],
    ) == (True, level)


def test_short_report_points_to_the_full_one():
    # Arrange
    pointer = 'detail="full"'
    # Act
    short, _, _ = _primary_reports()
    others = [r for r in short["results"] if r["role"] != "primary"]
    # Assert
    assert (pointer in short["hint"], all("apa_plain" not in r for r in others)) == (
        True,
        True,
    )


def test_welch_has_no_pooled_power():
    # Arrange
    name = "run_test"
    # Act
    student = answer(name, test_name="ttest_ind", data=GROUPS)
    welch = answer(name, test_name="ttest_welch", data=GROUPS)
    # Assert
    assert (
        0 < student["power"] < 1,
        welch["power"],
        "power" in welch["method_note"].lower(),
    ) == (True, None, True)


def test_compact_text_preserves_quotes_and_unicode():
    # Arrange
    from scitex_stats._server import _json

    obj = {"label": 'Welch’s "t"\n値', "values": [1, None, 3]}
    # Act
    text = _json(obj)
    # Assert
    assert (isinstance(text, str), json.loads(text), text) == (
        True,
        obj,
        json.dumps(obj, ensure_ascii=False, separators=(",", ":")),
    )


def test_counts_are_observed_group_sizes():
    # Arrange
    groups = [[1, 2, float("nan"), 3, 4, 6], [3, 5, 11, 15, 19, 21, 22]]
    # Act
    out = answer(
        "run_all_applicable",
        groups=groups,
        design="independent",
        primary="ttest_welch",
    )
    # Assert
    assert out["results"][0]["n_per_group"] == [5, 7]


def test_python_welch_does_not_report_pooled_power(capsys):
    # Arrange
    opts = dict(equal_var=False, return_as="dict", plot=False, verbose=True)
    # Act
    welch = _ttest(**opts)
    printed = capsys.readouterr().out.lower()
    # Assert
    assert (welch["power"], "power =" in printed) == (None, False)


def test_python_welch_rendering_names_its_method():
    # Arrange
    from scitex_stats._utils._apa._render import apa_render

    welch = _ttest(equal_var=False, return_as="dict", plot=False, verbose=True)
    # Act
    rendered = apa_render(welch)
    # Assert
    assert (
        bool(rendered),
        "Power" in str(rendered),
        "normal approximation" in welch["effect_size_ci_method"].lower(),
    ) == (True, False, True)


def test_python_student_still_reports_power():
    # Arrange
    opts = dict(equal_var=True, return_as="dict", plot=False, verbose=True)
    # Act
    student = _ttest(**opts)
    # Assert
    assert 0 < student["power"] < 1


def _watched_power_calls(**options):
    """Run the t-test and note each real call of the power estimator."""
    from scitex_stats._utils._power import power_ttest

    code = inspect.unwrap(power_ttest).__code__
    calls = []

    def watch(frame, event, arg):
        if frame.f_code is code and event == "call":
            calls.append([frame.f_locals["test_type"], None])
        elif frame.f_code is code and event == "return":
            calls[-1][1] = arg

    previous = sys.getprofile()
    sys.setprofile(watch)
    try:
        result = _ttest(return_as="dict", **options)
    finally:
        sys.setprofile(previous)
    return result, calls


def test_welch_never_invokes_equal_variance_power():
    # Arrange
    _ttest(return_as="dict")  # import everything before watching
    # Act
    _, welch_calls = _watched_power_calls(equal_var=False)
    student, student_calls = _watched_power_calls(equal_var=True)
    # Assert: the Student run shows that the watch does see the estimator
    assert (
        welch_calls,
        [kind for kind, _ in student_calls],
        student["power"],
    ) == ([], ["two-sample"], student_calls[0][1])


def test_method_is_on_the_tool_and_the_primary():
    # Arrange
    params = dict(groups=GROUPS, design="independent", primary="ttest_welch")
    # Act
    single = answer("run_test", test_name="ttest_welch", data=GROUPS)
    report = answer("run_all_applicable", **params)
    # Assert
    assert (
        "normal approximation" in single["effect_size_ci_method"].lower(),
        report["results"][0]["effect_size_ci_method"],
        "normal approximation" in report["hint"].lower(),
    ) == (True, single["effect_size_ci_method"], True)


def _separated_groups():
    quantiles = [NormalDist().inv_cdf((i + 0.5) / 120) for i in range(120)]
    return [quantiles, [10000.0 + value for value in quantiles]]


def test_underflow_is_labeled_in_python():
    # Arrange
    groups = _separated_groups()
    # Act
    direct = _ttest(groups, equal_var=False, plot=False, return_as="dict")
    # Assert
    assert (direct["pvalue"], direct["p_value_text"]) == (0, "< 1e-300")


def test_underflow_is_labeled_on_the_wire():
    # Arrange
    groups = _separated_groups()
    # Act
    one = answer("run_test", test_name="ttest_welch", data=groups)
    # Assert
    assert (one["p_value"], one["p_value_text"]) == (0.0, "< 1e-300")


@pytest.mark.parametrize("detail", ["summary", "full"])
def test_underflow_is_labeled_in_the_report(detail):
    # Arrange
    groups = _separated_groups()
    # Act
    all_tests = answer(
        "run_all_applicable",
        groups=groups,
        design="independent",
        primary="ttest_welch",
        detail=detail,
    )
    row = all_tests["results"][0]
    # Assert
    assert (row["pvalue"], row["p_value_text"]) == (0.0, "< 1e-300")


def test_nonzero_and_undefined_are_not_underflow():
    # Arrange
    from scitex_stats._utils._p_value_text import p_value_text

    values = [None, float("nan"), 0.0, 0.00053, 4.2e-309]
    # Act
    texts = [p_value_text(value) for value in values]
    # Assert
    assert texts == [None, None, "< 1e-300", None, "4.2e-309"]
