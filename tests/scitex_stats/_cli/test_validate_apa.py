"""First-run input and result-file checks for the APA validation CLI."""

import json

import pytest
from click.testing import CliRunner

from scitex_stats._cli import main


def test_validate_apa_requires_text_or_html():
    # Arrange
    runner = CliRunner()
    # Act
    result = runner.invoke(main, ["validate-apa"], input="\n")
    # Assert
    assert result.exit_code == 2 and "Supply results text" in result.stderr


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ("{", "Cannot read"),
        ("[1]", "JSON object"),
        ("null", "JSON object"),
        ("{}", "no APA line"),
        (
            '{"statistic":1,"pvalue":0.05,"descriptives":[1]}',
            "Invalid test result fields",
        ),
    ],
)
def test_validate_apa_reports_invalid_result_files(tmp_path, content, message):
    # Arrange
    path = tmp_path / "result.json"
    path.write_text(content)
    args = ["validate-apa", "p = .017", "--result", str(path)]
    # Act
    result = CliRunner().invoke(main, args)
    # Assert
    assert (
        result.exit_code != 0 and "Error:" in result.stderr and message in result.stderr
    )


def test_validate_apa_compares_a_saved_test_result(tmp_path):
    # Arrange
    runner = CliRunner()
    csv = tmp_path / "samples.csv"
    csv.write_text("a,b\n1,4\n2,8\n3,5\n4,10\n5,11\n")
    tested = runner.invoke(
        main,
        ["tests", "execute", "ttest_ind", str(csv), "--x", "a", "--y", "b"],
    )
    text = json.loads(tested.stdout)["apa"]["plain"]
    path = tmp_path / "result.json"
    path.write_text(tested.stdout)
    # Act
    checked = runner.invoke(
        main, ["validate-apa", "--result", str(path), "--json"], input=text
    )
    # Assert
    assert json.loads(checked.stdout) == {
        "ok": True,
        "violations": [],
        "expected": text,
    }
