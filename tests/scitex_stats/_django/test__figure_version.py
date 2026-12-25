#!/usr/bin/env python3
# File: tests/scitex_stats/_django/test__figure_version.py
"""The version in a PNG file, written and read."""

from __future__ import annotations

import pytest

pytest.importorskip("django")

from scitex_stats._django._figure_version import (  # noqa: E402
    ENOUGH,
    version_of,
    with_version,
)

PNG = b"\x89PNG\r\n\x1a\n" + bytes(25) + b"the picture"


def test_the_version_is_read_back_from_the_start_of_the_file():
    # Arrange
    marked = with_version(PNG, "1.4.3.dev2+local")
    # Act
    said = version_of(marked[:ENOUGH])
    # Assert
    assert said == "1.4.3.dev2+local"


def test_nothing_else_of_the_file_changes():
    # Arrange
    marked = with_version(PNG, "1.4.3")
    # Act
    around = marked[:33] + marked[-len(b"the picture") :]
    # Assert
    assert around == PNG


@pytest.mark.parametrize("start", [PNG, b"", PNG[:20]])
def test_a_file_without_a_version_says_none(start):
    # Arrange
    given = start
    # Act
    said = version_of(given)
    # Assert
    assert said is None


# EOF
