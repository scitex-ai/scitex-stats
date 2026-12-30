"""Offline browser coverage for generated project reports."""

import json
from hashlib import sha256

import pytest

from scitex_stats._dataclasses import Stats
from scitex_stats._django._calculation_proof import verify_saved_primary
from scitex_stats.reporting._pdf import pdf_renderer

from .test_calculator_sensitivity_browser import (
    HOST,
    _at_path,
    _held_response,
    _projects_root,
    browser_api,
)
from .test_calculator_sensitivity_browser import calculator as calculator
from .test_calculator_sensitivity_browser import pytestmark as browser_marks
from tests.scitex_stats._django.test_views import client as client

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
        with page.expect_response(
            lambda response: _at_path(response, "/api/project-save"),
        ) as analysis_saved:
            page.locator("#statsSaveAnalysis").click()
        analysis_path = analysis_saved.value.json()["path"]
        raw_analysis = (project / analysis_path).read_text()
        analysis = Stats.from_json(raw_analysis).analyses[0]
        page.locator(".stats-report").screenshot(path=tmp_path / "project-report.png")
        page.goto(f"http://{HOST}/?quick=1")
        browser_api.expect(button).to_be_hidden()
    # Assert
    report_bytes = (project / path).read_bytes()
    assert (
        saved.value.status,
        path,
        report_bytes[:5],
        analysis.inputs.get("report_path"),
        analysis.inputs.get("report_sha256"),
        verify_saved_primary("cohort", json.loads(raw_analysis)["analyses"][0]),
    ) == (
        201,
        "stats/reports/report.pdf",
        b"%PDF-",
        path,
        sha256(report_bytes).hexdigest(),
        True,
    )


def test_report_save_response_cannot_attach_after_same_input_recalculation(
    calculator, tmp_path
):
    # Arrange
    page, events, held = calculator
    project = tmp_path / "cohort"
    project.mkdir()
    report_route = "/api/report/project-save"
    held[report_route] = []
    with _projects_root(tmp_path):
        page.goto(f"http://{HOST}/?project=cohort")
        page.locator("#statsSample").click()
        browser_api.expect(page.locator("#statsResultTitle")).to_contain_text("Welch")
        owner = page.evaluate("window.stxStatsApp.resultOwner().sequence")
        page.locator("#statsReportSaveProject").click()
        route, reply = _held_response(page, held[report_route])
        held.pop(report_route)
        # Act
        page.evaluate('document.dispatchEvent(new Event("stats:auto-calculate"))')
        page.wait_for_function(
            "(sequence) => window.stxStatsApp.resultOwner()?.sequence > sequence",
            arg=owner,
        )
        route.fulfill(**reply)
        browser_api.expect(page.locator("#statsReportStatus")).to_contain_text(
            "stats/reports/report.pdf"
        )
        with page.expect_response(
            lambda response: _at_path(response, "/api/project-save"),
        ) as analysis_saved:
            page.locator("#statsSaveAnalysis").click()
    payload = next(
        body["payload"] for url, body in events if url == "/api/project-save"
    )
    # Assert
    assert (analysis_saved.value.status, "report_ref" in payload) == (201, False)
