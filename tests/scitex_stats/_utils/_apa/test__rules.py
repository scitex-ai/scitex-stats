#!/usr/bin/env python3
"""The APA rule table: every rule carries the line it renders, and all are covered."""

from pathlib import Path

import pytest

from scitex_stats._utils._apa import RULES, rule_by_key

from .conftest import CASES


@pytest.mark.parametrize("name", [name for name in CASES if name != "mcnemar_exact"])
def test_apa_guide_examples_match_rendered_output(results, name):
    # Arrange
    root = Path(__file__).resolve().parents[4]
    guide = root / "src/scitex_stats/_skills/scitex-stats/16_apa7-reporting.md"
    prefix = f"| `{name}` |"
    # Act
    lines = [
        line.split("|")[3].strip()
        for line in guide.read_text(encoding="utf-8").splitlines()
        if line.startswith(prefix)
    ]
    # Assert
    assert lines == [results[name]["apa"]["plain"]]


@pytest.mark.parametrize("name", list(CASES))
def test_rule_table_example_is_the_rendered_line(results, name):
    # Arrange
    rule = rule_by_key(results[name]["apa"]["rule"])
    # Act
    example = rule.example
    # Assert
    assert example == results[name]["apa"]["plain"]


def test_every_rule_is_exercised_by_a_case(results):
    # Arrange
    keys = {r.key for r in RULES}
    # Act
    covered = {res["apa"]["rule"] for res in results.values()}
    # Assert
    assert keys == covered
