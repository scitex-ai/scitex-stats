"""Report the files the selected formats actually overwrite."""

import asyncio

from scitex_stats._mcp._handlers._report import generate_report_handler


def _html_report(target):
    return asyncio.run(
        generate_report_handler(
            data=[[1, 2, 3, 4], [3, 5, 6, 9]], output=str(target), formats=["html"]
        )
    )


def test_first_report_replaces_nothing(tmp_path):
    # Arrange: a file of a format that is not asked for is already there
    target = tmp_path / "report.pdf"
    target.write_text("unchanged")
    # Act
    first = _html_report(target)
    # Assert
    assert (first["success"], bool(first.get("replaced"))) == (True, False)


def test_second_report_names_only_the_rewritten_file(tmp_path):
    # Arrange
    target = tmp_path / "report.pdf"
    target.write_text("unchanged")
    _html_report(target)
    # Act
    second = _html_report(target)
    # Assert
    assert (
        second["replaced"] is True,
        second["replaced_paths"],
        target.read_text(),
    ) == (True, [str(tmp_path / "report.html")], "unchanged")
