#!/usr/bin/env python3
"""End-to-end: the page without a project, as somebody uses it the first time.

Type numbers and read the result, load an own CSV file, download the report.
Gated by `RUN_E2E=1` like the project journey beside it; the report needs the
`report` extra as well.
"""

from __future__ import annotations

import pathlib

import pytest

pytest.importorskip("playwright.sync_api", reason="e2e layer needs playwright + Chromium")

from .test_project_default_mode import _e2e_enabled, _start_server, _wait_for_http  # noqa: E402

pytestmark = [pytest.mark.e2e]

BEFORE = "5.1 4.9 5.6 5.8 6.0 5.4 5.2 5.7"
AFTER = "6.3 6.8 6.1 7.0 6.6 6.9 6.4 7.2"


@pytest.fixture
def quick_page(tmp_path):
    """The page of a real server, ready for a click, without a project."""
    if not _e2e_enabled():
        pytest.skip("set RUN_E2E=1 to run the browser e2e layer")
    from playwright.sync_api import sync_playwright

    root = tmp_path / "projects"
    root.mkdir()
    proc, base = _start_server(root)
    try:
        if not _wait_for_http(f"{base}/"):
            pytest.fail(f"standalone server never answered on {base}")
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_context(viewport={"width": 1440, "height": 900}).new_page()
            page.goto(f"{base}/?quick=1", wait_until="load")
            page.wait_for_selector('[data-stats-app][data-stats-ready="1"]', timeout=30_000)
            yield page
            browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=15)


def _type_two_groups(page) -> None:
    boxes = page.locator(".stats-group__input")
    boxes.nth(0).fill(BEFORE)
    boxes.nth(1).fill(AFTER)


def test_typed_numbers_give_the_result_without_a_button(quick_page):
    # Arrange
    _type_two_groups(quick_page)
    # Act
    quick_page.wait_for_selector("#statsResult:not([hidden])", timeout=60_000)
    line = quick_page.locator("#statsFormatted").inner_text()
    # Assert: Welch's t of these numbers, computed with SciPy
    assert line.startswith("t(14) = −6.35, p < .001")


def test_an_own_csv_file_fills_the_groups(quick_page):
    # Arrange
    rows = "\n".join(";".join(pair) for pair in zip(BEFORE.split(), AFTER.split()))
    own = {"name": "own.csv", "mimeType": "text/csv", "buffer": f"before;after\n{rows}\n".encode()}
    quick_page.locator("#statsOpenImport").click()
    with quick_page.expect_file_chooser() as chooser:
        quick_page.locator("#statsChooseFile").click()
    chooser.value.set_files(own)
    # Act
    quick_page.locator("#statsColPickImport").click()
    quick_page.wait_for_selector("#statsResult:not([hidden])", timeout=60_000)
    line = quick_page.locator("#statsFormatted").inner_text()
    # Assert
    assert line.startswith("t(14) = −6.35, p < .001")


def test_the_report_is_downloaded_as_a_pdf(quick_page):
    # Arrange
    _type_two_groups(quick_page)
    quick_page.wait_for_selector("#statsResult:not([hidden])", timeout=60_000)
    # Act
    with quick_page.expect_download(timeout=120_000) as download:
        quick_page.locator("#statsReportPdf").click()
    # Assert
    assert pathlib.Path(download.value.path()).read_bytes().startswith(b"%PDF-")
