"""The commands scitex-stats takes from scitex-dev are really there."""

from __future__ import annotations

import json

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
