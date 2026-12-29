"""`scitex-stats tests` group registration."""

from __future__ import annotations

import json
import shlex

import pytest
from click.testing import CliRunner

from scitex_stats._cli import main
from scitex_stats._cli.tests_group import tests_group as group_under_check


def test_tests_group_is_mounted_on_main():
    # Arrange
    # Act
    group = main.commands.get("tests")
    # Assert
    assert group is group_under_check


def test_tests_group_has_recommend_commands():
    # Arrange
    # Act
    names = set(group_under_check.commands)
    # Assert
    assert {
        "list",
        "execute",
        "describe",
        "recommend",
        "check-applicability",
        "recommend-test",
        "execute-all",
    } <= names


def test_renamed_noun_leaves_stay_hidden_aliases():
    # Arrange
    renamed = {"applicability": "check-applicability", "run-all": "execute-all"}
    # Act
    aliases = {
        name: (
            group_under_check.commands[name].hidden,
            group_under_check.commands[name]._deprecated_alias["target"],
        )
        for name in renamed
    }
    # Assert
    assert aliases == {name: (True, target) for name, target in renamed.items()}


def test_direct_commands_are_mounted():
    # Arrange
    # Act
    names = set(group_under_check.commands)
    # Assert
    assert {
        "execute-factorial-anovas",
        "execute-repeated-measures",
        "execute-paired-tables",
        "execute-agreements",
        "execute-robust-regressions",
        "execute-normality-checks",
    } <= names


def test_execute_exits_nonzero_for_a_test_error():
    # Arrange
    args = ["tests", "execute", "mcnemar", "-"]
    # Act
    result = CliRunner().invoke(main, args, input="[1, 2, 3]")
    # Assert
    assert (result.exit_code, json.loads(result.output)["test"]) == (1, "mcnemar")


@pytest.mark.parametrize(
    "operation",
    [
        "execute-factorial-anovas",
        "execute-repeated-measures",
        "execute-paired-tables",
        "execute-agreements",
        "execute-robust-regressions",
        "execute-normality-checks",
    ],
)
def test_direct_operation_help_example_runs(operation):
    # Arrange
    pytest.importorskip("scitex_sdk")
    runner = CliRunner()
    help_text = runner.invoke(main, ["tests", operation, "--help"]).stdout
    example = next(
        line.strip().removeprefix("$ ")
        for line in help_text.splitlines()
        if line.lstrip().startswith("$ ")
    )
    # Act
    result = runner.invoke(main, shlex.split(example)[1:])
    # Assert
    assert result.exit_code == 0, result.output


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["--body-file", "missing.json"], "missing.json"),
        (["--body", '{"table":[1,2,3]}'], "table must be"),
    ],
)
def test_direct_operation_reports_input_errors(args, message):
    # Arrange
    pytest.importorskip("scitex_sdk")
    runner = CliRunner()
    # Act
    result = runner.invoke(main, ["tests", "execute-paired-tables", *args])
    # Assert
    assert (
        result.exit_code != 0 and "Error:" in result.stderr and message in result.stderr
    )


@pytest.mark.parametrize(
    ("args", "hint"),
    [
        (["describe", "missing.csv"], "missing.csv"),
        (["execute", "ttest_ind", "missing.csv"], "missing.csv"),
        (["check-applicability", "missing.csv"], "missing.csv"),
        (["recommend-test", "missing.csv"], "missing.csv"),
        (["execute-all", "missing.csv"], "missing.csv"),
        (["execute", "shapiro", "-", "--y", "right"], "--y"),
        (["execute", "shapiro", "-", "--x", "left"], "CSV or TSV"),
        (["describe", "-", "--column", "left"], "CSV or TSV"),
        (["recommend-test", "-", "--groups", "left,right"], "CSV or TSV"),
        (["check-applicability", "-", "--groups", "left,right"], "CSV or TSV"),
        (["execute-all", "-", "--groups", "left,right"], "CSV or TSV"),
        (
            ["execute", "anova", "-", "--groups", "left,right", "--x", "left"],
            "cannot be combined",
        ),
        (["describe", "-", "--funcs", "bogus"], "bogus"),
        (["recommend", "--n-groups", "0", "--sample-sizes", "30"], "--n-groups"),
        (["recommend", "--n-groups", "2", "--sample-sizes=-30,28"], "--sample-sizes"),
        (
            ["recommend", "--n-groups", "2", "--sample-sizes", "30,abc"],
            "--sample-sizes",
        ),
        (["recommend", "--n-groups", "2", "--sample-sizes", "30"], "--sample-sizes"),
        (
            [
                "recommend",
                "--n-groups",
                "2",
                "--sample-sizes",
                "30,28",
                "--top-k",
                "-1",
            ],
            "--top-k",
        ),
    ],
)
def test_invalid_input_reports_a_cli_error(args, hint):
    # Arrange
    runner = CliRunner()
    # Act
    result = runner.invoke(main, ["tests", *args], input="[1, 2, 3]")
    # Assert
    assert (
        result.exit_code > 0
        and hint in result.output
        and "Traceback" not in result.output
    )


def test_recommend_within_design_infers_pairing():
    # Arrange
    args = ["tests", "recommend", "--n-groups", "2", "--sample-sizes", "30,30"]
    runner = CliRunner()
    # Act
    within = runner.invoke(main, [*args, "--design", "within"])
    paired = runner.invoke(main, [*args, "--paired"])
    # Assert
    assert (
        json.loads(within.output)
        == json.loads(paired.output)
        == ["ttest_rel", "wilcoxon"]
    )


def test_describe_summarizes_each_numeric_column(tmp_path):
    # Arrange
    path = tmp_path / "samples.tsv"
    path.write_text("label\ta\tb\nfirst\t1\t20\nsecond\t3\t30\nthird\t5\t40\n")
    args = ["tests", "describe", str(path), "--funcs", "mean, median"]
    # Act
    result = CliRunner().invoke(main, args)
    # Assert
    assert json.loads(result.stdout) == {"mean": [3.0, 30.0], "median": [3.0, 30.0]}


def test_recursive_help_uses_public_command_names():
    # Arrange
    runner = CliRunner()
    # Act
    output = runner.invoke(main, ["--help-recursive"]).output
    # Assert
    assert (
        "Command: tests execute-all\n" in output
        and "Command: tests run-all\n" not in output
    )
