"""Project analysis and figure saves through the offline calculator browser."""

from scitex_stats import Stats

from .test_calculator_sensitivity_browser import (
    HOST,
    _at_path,
    _held_response,
    _projects_root,
    browser_api,
)
from .test_calculator_sensitivity_browser import calculator as calculator
from .test_calculator_sensitivity_browser import pytestmark as pytestmark
from tests.scitex_stats._django.test_views import client as client


def _save(page, button):
    with page.expect_response(
        lambda response: _at_path(response, "/api/project-save")
    ) as saved:
        page.get_by_role("button", name=button).click()
    path = saved.value.json()["path"]
    browser_api.expect(page.locator("#statsSaveStatus")).to_contain_text(path)
    return path


def test_project_analysis_links_latest_saved_plot_only_for_its_result(
    calculator, tmp_path
):
    # Arrange
    page, _, _ = calculator
    project = tmp_path / "cohort"
    project.mkdir()
    with _projects_root(tmp_path):
        page.goto(f"http://{HOST}/?project=cohort")
        page.locator("#statsSample").click()
        browser_api.expect(page.locator("#statsPlotPng")).to_be_visible()
        first_plot = _save(page, "Save plot")
        second_plot = _save(page, "Save plot")
        # Act
        linked = _save(page, "Save analysis")
        page.get_by_role("radio", name="Mann–Whitney U").check()
        browser_api.expect(page.locator("#statsResultTitle")).to_contain_text("Mann")
        unlinked = _save(page, "Save analysis")
        page.locator("#statsSaveStatus").screenshot(
            path=tmp_path / "plot-link-status.png"
        )
    references = [
        Stats.from_json((project / name).read_text())
        .analyses[0]
        .inputs.get("plot_path")
        for name in (linked, unlinked)
    ]
    # Assert
    assert (first_plot != second_plot, references) == (True, [second_plot, None])


def test_plot_save_finishing_after_an_analysis_can_link_to_the_next_save(
    calculator, tmp_path
):
    # Arrange
    page, _, held = calculator
    project = tmp_path / "cohort"
    project.mkdir()
    path = "/api/project-save"
    with _projects_root(tmp_path):
        page.goto(f"http://{HOST}/?project=cohort")
        page.locator("#statsSample").click()
        browser_api.expect(page.locator("#statsPlotPng")).to_be_visible()
        held[path] = []
        page.get_by_role("button", name="Save plot").click()
        pending, reply = _held_response(page, held[path])
        held.pop(path)
        # Act
        before = _save(page, "Save analysis")
        with page.expect_response(lambda response: _at_path(response, path)) as plot:
            pending.fulfill(**reply)
        page.wait_for_load_state("networkidle")
        after = _save(page, "Save analysis")
    references = [
        Stats.from_json((project / name).read_text())
        .analyses[0]
        .inputs.get("plot_path")
        for name in (before, after)
    ]
    # Assert
    assert references == [None, plot.value.json()["path"]]
