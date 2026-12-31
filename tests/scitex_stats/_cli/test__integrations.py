"""The commands scitex-stats takes from scitex-dev are really there."""

from __future__ import annotations

import json
import shlex

import pytest
from click.testing import CliRunner

from scitex_stats._cli import main


def test_docs_group_has_list_and_get():
    # Arrange
    docs = main.commands["docs"]
    # Act
    names = sorted(docs.commands)
    # Assert
    assert names == ["get", "list"]


def test_docs_list_exits_with_zero():
    # Arrange
    runner = CliRunner()
    # Act
    result = runner.invoke(main, ["docs", "list"])
    # Assert
    assert result.exit_code == 0


def test_docs_list_json_is_json():
    # Arrange
    result = CliRunner().invoke(main, ["docs", "list", "--json"])
    # Act
    payload = json.loads(result.stdout)
    # Assert
    assert payload


@pytest.mark.parametrize("command", [["docs"], ["docs", "get"]])
def test_docs_help_api_page_example_runs(command):
    # Arrange
    runner = CliRunner()
    help_text = runner.invoke(main, [*command, "--help"]).stdout
    example = next(
        line.strip().removeprefix("$ ")
        for line in help_text.splitlines()
        if line.lstrip().startswith("$ ") and "docs get api/" in line
    )
    # Act
    result = runner.invoke(main, shlex.split(example)[1:])
    # Assert
    assert result.exit_code == 0 and "<!DOCTYPE html>" in result.stdout
