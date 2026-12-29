#!/usr/bin/env python3
# File: tests/integration/test_readme.py
"""README.md against the real API: its Python blocks run, their documented
printed output appears, and every count and test name it states matches the
code. A README claim that drifts from the package fails here, not in a user's
session."""

from __future__ import annotations

import contextlib
import io
import re
from pathlib import Path

import pytest

import scitex_stats
import scitex_stats.tests as stats_tests
from scitex_stats import _dispatch

ROOT = Path(__file__).resolve().parents[2]
README = (ROOT / "README.md").read_text(encoding="utf-8")
LINTER = (ROOT / "src/scitex_stats/_linter_plugin.py").read_text(encoding="utf-8")


def _python_blocks() -> list:
    return re.findall(r"```python\n(.*?)```", README, re.S)


@pytest.fixture
def executed() -> list:
    """(block, stdout) for every Python example, each in a fresh namespace."""
    out = []
    for block in _python_blocks():
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            exec(compile(block, "README.md", "exec"), {})  # noqa: S102
        out.append((block, buffer.getvalue()))
    return out


def _documented_prints(block: str) -> list:
    """Each `# → text` comment that directly follows a print(...) line."""
    lines = block.splitlines()
    return [
        lines[i + 1].split("# → ", 1)[1].strip()
        for i, line in enumerate(lines[:-1])
        if line.lstrip().startswith("print(")
        and lines[i + 1].lstrip().startswith("# → ")
    ]


def _test_functions() -> set:
    return {name for name in stats_tests.__all__ if name.startswith("test_")}


def test_documented_printed_output_matches(executed):
    # Arrange
    pairs = [
        (_documented_prints(block), stdout.splitlines()) for block, stdout in executed
    ]
    # Act
    missing = [
        text
        for documented, printed in pairs
        for text in documented
        if text not in printed
    ]
    # Assert
    assert missing == []


def test_documented_test_function_count_matches():
    # Arrange
    stated = {int(n) for n in re.findall(r"(\d+) test functions", README)}
    # Act
    actual = len(_test_functions())
    # Assert
    assert stated == {actual}


def test_documented_dispatched_function_count_matches():
    # Arrange
    stated = {int(n) for n in re.findall(r"dispatches (\d+) of the", README)}
    # Act
    actual = len(set(_dispatch._ALIASES.values()))
    # Assert
    assert stated == {actual}


def test_documented_available_test_name_count_matches():
    # Arrange
    stated = {int(n) for n in re.findall(r"lists (\d+) names", README)}
    # Act
    actual = len(scitex_stats.available_tests())
    # Assert
    assert stated == {actual}


def test_every_test_function_outside_run_test_is_named():
    # Arrange
    direct = _test_functions() - set(_dispatch._ALIASES.values())
    # Act
    unnamed = sorted(name for name in direct if f"`{name}`" not in README)
    # Assert
    assert unnamed == []


def test_every_run_test_name_in_the_docs_is_registered():
    # Arrange
    named = set(re.findall(r"run_test\([\"'](\w+)[\"']", README + LINTER))
    # Act
    unknown = sorted(named - set(scitex_stats.available_tests()))
    # Assert
    assert unknown == []


# EOF
