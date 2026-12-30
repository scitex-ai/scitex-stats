"""Offline browser coverage for generated project reports."""

import pytest

from scitex_stats.reporting._pdf import pdf_renderer

from .test_calculator_sensitivity_browser import (
    HOST,
    _at_path,
    _projects_root,
    browser_api,
)
from .test_calculator_sensitivity_browser import calculator as calculator
from .test_calculator_sensitivity_browser import pytestmark as browser_marks
from .test_views import client as client

pytestmark = [
    *browser_marks,
    pytest.mark.skipif(pdf_renderer() is None, reason="PDF renderer unavailable"),
]


def test_project_report_button_saves_a_pdf_and_stays_hidden_in_quick_mode(
    calculator, tmp_path
):
    # Arrange
    page, _, _ = calculator
    project = tmp_path / "cohort"
    project.mkdir()
    button = page.get_by_role("button", name="Save report to project")
    browser_api.expect(button).to_be_hidden()
    with _projects_root(tmp_path):
        page.goto(f"http://{HOST}/?project=cohort")
        browser_api.expect(button).to_be_visible()
        page.locator("#statsSample").click()
        browser_api.expect(page.locator("#statsResultTitle")).to_contain_text("Welch")
        # Act
        with page.expect_response(
            lambda response: _at_path(response, "/api/report/project-save"),
            timeout=30000,
        ) as saved:
            button.click()
        path = saved.value.json()["path"]
        status = page.locator("#statsReportStatus")
        browser_api.expect(status).to_contain_text(path)
        page.locator(".stats-report").screenshot(path=tmp_path / "project-report.png")
        page.goto(f"http://{HOST}/?quick=1")
        browser_api.expect(button).to_be_hidden()
    # Assert
    assert (saved.value.status, path, (project / path).read_bytes()[:5]) == (
        201,
        "stats/reports/report.pdf",
        b"%PDF-",
    )
