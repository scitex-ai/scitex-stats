#!/usr/bin/env python3
"""Tests for `scitex_stats.verify`: tamper detection and recompute."""

from __future__ import annotations

import asyncio
import copy
import json

import numpy as np
import pytest
from click.testing import CliRunner

import scitex_stats as ss
from scitex_stats._cli import main
from scitex_stats._cli.verify import verify as verify_cmd
from scitex_stats._mcp.handlers import run_test_handler, verify_result_handler
from scitex_stats._provenance import receipt_hash

X = [5.1, 4.9, 6.2, 5.8, 6.0, 5.5, 5.3, 6.1]
Y = [6.3, 6.9, 7.1, 6.5, 7.4, 6.8, 7.0, 6.6]


def test_cli_execute_and_verify_the_same_columns(tmp_path):
    # Arrange
    data = tmp_path / "example-groups.csv"
    data.write_text("a,b\n1,4\n2,8\n3,5\n4,10\n5,11\n")
    result_file = tmp_path / "example-result.json"
    runner = CliRunner()
    columns = ["--x", "a", "--y", "b"]
    result = runner.invoke(main, ["tests", "execute", "ttest_ind", str(data), *columns])
    result_file.write_text(result.stdout)
    # Act
    verified = runner.invoke(main, ["verify", str(result_file), str(data), *columns])
    # Assert
    assert verified.exit_code == 0 and json.loads(verified.stdout)["verified"]


@pytest.mark.parametrize(
    ("data_args", "message"),
    [
        (["missing.csv"], "missing.csv"),
        (["groups.csv", "--groups", "a,missing"], "missing"),
        (["groups.csv", "--y", "b"], "--y requires --x"),
        (["-", "--x", "a"], "CSV or TSV"),
        (["--x", "a"], "require DATA"),
    ],
)
def test_cli_verify_reports_invalid_data_arguments(tmp_path, data_args, message):
    # Arrange
    runner = CliRunner()
    result_file = tmp_path / "result.json"
    result_file.write_text("{}")
    (tmp_path / "groups.csv").write_text("a,b\n1,4\n2,8\n")
    args = [str(tmp_path / arg) if arg.endswith(".csv") else arg for arg in data_args]
    # Act
    result = runner.invoke(main, ["verify", str(result_file), *args], input="[1,2]")
    # Assert
    assert (
        result.exit_code > 0 and "Error:" in result.output and message in result.output
    )


def test_cli_verify_plain_result_without_receipt(tmp_path):
    # Arrange
    result_file = tmp_path / "result.json"
    result_file.write_text("{}")
    # Act
    result = CliRunner().invoke(main, ["verify", str(result_file), "--no-json"])
    # Assert
    assert (
        result.exit_code == 1
        and isinstance(result.exception, SystemExit)
        and "no provenance receipt" in result.stdout
    )


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ("{", "Expecting property name"),
        (
            '{"provenance":{"schema":"scitex-stats/provenance@1"}}',
            "Invalid provenance receipt",
        ),
    ],
)
def test_cli_verify_reports_malformed_result(tmp_path, content, message):
    # Arrange
    result_file = tmp_path / "result.json"
    result_file.write_text(content)
    # Act
    result = CliRunner().invoke(main, ["verify", str(result_file)])
    # Assert
    assert (
        result.exit_code == 1
        and "Error:" in result.stderr
        and "result.json" in result.stderr
        and message in result.stderr
    )


def _status(report):
    return {c["name"]: c["status"] for c in report["checks"]}


@pytest.fixture(scope="module")
def ttest_result():
    return ss.run_test("ttest_ind", data=X, data2=Y)


def test_verify_passes_every_check_for_untouched_result(ttest_result):
    # Arrange
    result = copy.deepcopy(ttest_result)
    # Act
    report = ss.verify(result, data=X, data2=Y)
    # Assert
    assert _status(report) == {"receipt": "pass", "result": "pass", "inputs": "pass", "recompute": "pass"}


def test_verify_uses_embedded_data_when_none_supplied():
    # Arrange
    r = ss.run_test("anova", groups=[X, Y, [5.9, 6.4, 6.1, 5.7]])
    # Act
    report = ss.verify(r)
    # Assert
    assert report["verified"] is True


def test_verify_detects_tampered_statistic_hash(ttest_result):
    # Arrange
    forged = copy.deepcopy(ttest_result)
    forged["pvalue"] = 0.001
    # Act
    report = ss.verify(forged, data=X, data2=Y)
    # Assert
    assert (report["verified"], _status(report)["result"]) == (False, "fail")


def test_verify_names_the_tampered_field(ttest_result):
    # Arrange
    forged = copy.deepcopy(ttest_result)
    forged["pvalue"] = 0.001
    # Act
    report = ss.verify(forged, data=X, data2=Y)
    # Assert
    assert [d["field"] for d in report["checks"][3]["differences"]] == ["pvalue"]


def test_verify_detects_tampered_data(ttest_result):
    # Arrange
    other = list(X)
    other[0] += 1e-12
    # Act
    report = ss.verify(ttest_result, data=other, data2=Y)
    # Assert
    assert (_status(report)["inputs"], _status(report)["recompute"]) == ("fail", "skip")


def test_verify_detects_tampered_embedded_values(ttest_result):
    # Arrange
    forged = copy.deepcopy(ttest_result)
    forged["provenance"]["inputs"]["data"]["values"][0] = 9.9
    # Act
    report = ss.verify(forged)
    # Assert
    assert (_status(report)["receipt"], _status(report)["inputs"]) == ("fail", "fail")


def test_verify_detects_edited_parameters_even_with_rehashed_receipt(ttest_result):
    # Arrange
    forged = copy.deepcopy(ttest_result)
    forged["provenance"]["test"]["parameters"]["alternative"] = "less"
    forged["provenance"]["receipt_sha256"] = receipt_hash(forged["provenance"])
    # Act
    report = ss.verify(forged, data=X, data2=Y)
    # Assert
    assert (_status(report)["receipt"], _status(report)["recompute"]) == ("pass", "fail")


def test_verify_rejects_result_without_receipt():
    # Arrange
    bare = {"statistic": 1.0, "pvalue": 0.5}
    # Act
    report = ss.verify(bare)
    # Assert
    assert (report["verified"], report["summary"]) == (False, "no provenance receipt")


def test_verify_round_trips_through_json_file(tmp_path, ttest_result):
    # Arrange
    path = tmp_path / "result.json"
    path.write_text(json.dumps(ttest_result))
    # Act
    report = ss.verify(path)
    # Assert
    assert report["verified"] is True


def test_verify_full_report_without_source_result_fails_recompute():
    # Arrange
    rep = ss.full_report(ss.run_test("mannwhitneyu", data=X, data2=Y), data=X, data2=Y, n_bootstrap=400)
    # Act
    report = ss.verify(rep)
    # Assert
    assert _status(report)["recompute"] == "fail"


def test_verify_full_report_with_source_result_passes():
    # Arrange
    base = ss.run_test("mannwhitneyu", data=X, data2=Y)
    rep = ss.full_report(base, data=X, data2=Y, n_bootstrap=400)
    # Act
    report = ss.verify(rep, source_result=base)
    # Assert
    assert report["verified"] is True


@pytest.fixture(scope="module")
def mcp_nan_result():
    return asyncio.run(run_test_handler(test_name="ttest_ind", data=[X + [float("nan")], Y]))


def test_mcp_run_test_reports_nan_exclusion(mcp_nan_result):
    # Arrange
    ii = mcp_nan_result["input_integrity"]
    # Act
    excluded = ii["inputs"]["data[0]"]["n_excluded"]
    # Assert
    assert excluded == 1


def test_mcp_verify_result_passes_for_mcp_result(mcp_nan_result):
    # Arrange
    data = [X + [float("nan")], Y]
    # Act
    report = asyncio.run(verify_result_handler(result=mcp_nan_result, data=data))
    # Assert
    assert (report["success"], report["verified"]) == (True, True)


def test_mcp_verify_result_detects_tampering():
    # Arrange
    r = asyncio.run(run_test_handler(test_name="pearson", data=[X, Y]))
    r["statistic"] = 0.99
    # Act
    report = asyncio.run(verify_result_handler(result=r))
    # Assert
    assert report["verified"] is False


def test_cli_verify_exits_zero_when_verified(tmp_path, ttest_result):
    # Arrange
    path = tmp_path / "good.json"
    path.write_text(json.dumps(ttest_result))
    # Act
    out = CliRunner().invoke(verify_cmd, [str(path)])
    # Assert
    assert (out.exit_code, json.loads(out.stdout)["verified"]) == (0, True)


def test_cli_verify_exits_one_when_tampered(tmp_path, ttest_result):
    # Arrange
    forged = copy.deepcopy(ttest_result)
    forged["statistic"] = 0.0
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(forged))
    # Act
    out = CliRunner().invoke(verify_cmd, [str(path), "--no-json"])
    # Assert
    assert (out.exit_code, "NOT verified" in out.output) == (1, True)


@pytest.mark.parametrize(
    "name,kwargs",
    [
        ("ttest_rel", {"data": X, "data2": Y}),
        ("kendall", {"data": X, "data2": Y}),
        ("friedman", {"groups": [X, Y, [6.0, 5.2, 6.6, 6.1, 7.0, 6.2, 5.9, 6.8]]}),
        ("fisher", {"groups": [[8, 2], [1, 5]]}),
        ("shapiro", {"data": X + Y}),
        ("ttest_1samp", {"data": X, "popmean": 5.0}),
    ],
)
def test_verify_covers_each_dispatch_family(name, kwargs):
    # Arrange
    r = ss.run_test(name, **kwargs)
    # Act
    report = ss.verify(r)
    # Assert
    assert report["verified"] is True, report


GROUPS = [[1.0, 2.0, 4.0, 5.0], [3.0, 5.0, 7.0, 9.0]]


@pytest.mark.parametrize("slot", ["data2", "groups"])
def test_data_the_receipt_does_not_know_are_not_verified(slot):
    """The check passed over them and said "verified"."""
    # Arrange
    from scitex_stats._mcp._handlers._run_test import run_test_sync

    result = run_test_sync("ttest_ind", data=GROUPS)
    # Act
    report = ss.verify(result, **{slot: [[99.0, 101.0], [104.0, 110.0]]})
    # Assert
    assert report["verified"] is False


def test_groups_as_an_array_are_verified():
    # Arrange
    result = ss.run_test("anova", groups=GROUPS)
    # Act
    report = ss.verify(result, groups=np.asarray(GROUPS))
    # Assert
    assert report["verified"] is True


def _report_and_its_source():
    x, y = [5.1, 4.9, 6.2, 5.8, 6.0, 5.5], [6.3, 6.9, 7.1, 6.5, 7.4, 6.8]
    source = ss.run_test("mannwhitneyu", data=x, data2=y)
    return ss.full_report(source, data=x, data2=y, n_bootstrap=200), source


def test_a_report_is_verified_with_its_own_source():
    # Arrange
    report, source = _report_and_its_source()
    # Act
    result = ss.verify(report, source_result=source)
    # Assert
    assert result["verified"] is True


def test_a_report_is_not_verified_with_another_source():
    # Arrange
    report, source = _report_and_its_source()
    other = {**source, "note": "not what the report was made from"}
    # Act
    result = ss.verify(report, source_result=other)
    # Assert
    assert result["verified"] is False


# ----- a result that carries its plot ------------------------------------- #

WITH_PLOT = {
    "ttest_ind": dict(data=X, data2=Y),
    "ttest_1samp": dict(data=X, popmean=5),
    "pearson": dict(data=X, data2=Y),
    "chi2": dict(data=[[12, 5], [4, 9]]),
}


@pytest.mark.parametrize("name", WITH_PLOT)
def test_a_result_with_its_plot_is_verified(name):
    # Arrange
    result = ss.run_test(name, plot_spec=True, **WITH_PLOT[name])
    # Act
    report = ss.verify(result)
    # Assert
    assert report["verified"], report["summary"]


def test_a_result_with_its_plot_is_verified_from_a_file(tmp_path):
    # Arrange
    path = tmp_path / "result.json"
    path.write_text(json.dumps(ss.run_test("ttest_ind", data=X, data2=Y, plot_spec=True)))
    # Act
    report = ss.verify(str(path))
    # Assert
    assert report["verified"], report["summary"]


def test_a_changed_plot_is_not_verified():
    # Arrange
    result = copy.deepcopy(ss.run_test("ttest_ind", data=X, data2=Y, plot_spec=True))
    result["plot_spec"]["annotations"]["statistic"] = "p < .001"
    # Act
    report = ss.verify(result)
    # Assert
    assert not report["verified"]
