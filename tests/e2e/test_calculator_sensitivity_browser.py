"""Browser coverage with the real Django and static-file handlers in process."""

import mimetypes
import os
from pathlib import Path
from time import monotonic
from urllib.parse import urlsplit

import pytest

from scitex_stats import Stats

from tests.scitex_stats._django.test__projects import _projects_root
from tests.scitex_stats._django.test_views import client  # noqa: F401

browser_api = pytest.importorskip("playwright.sync_api")
pytestmark = [
    pytest.mark.e2e,
    pytest.mark.skipif(
        os.environ.get("RUN_E2E") != "1", reason="browser tests are opt-in"
    ),
]

HOST = "stats.test"
RUN_ALL = "/api/run-all"


@pytest.fixture
def calculator(client):  # noqa: F811
    from django.contrib.staticfiles import finders
    from django.test import override_settings

    with (
        override_settings(
            ROOT_URLCONF="scitex_stats._django._standalone_urls",
            ALLOWED_HOSTS=[HOST],
            SCITEX_API_CALLER="scitex_stats._django._api_host.local_caller",
        ),
        browser_api.sync_playwright() as playwright,
    ):
        executable = os.environ.get("SCITEX_STATS_TEST_CHROMIUM")
        launch_options = {"executable_path": executable} if executable else {}
        browser = playwright.chromium.launch(
            args=["--disable-background-networking"], **launch_options
        )
        try:
            page = browser.new_page(viewport={"width": 1_440, "height": 1_000})
            page.set_default_timeout(8_000)
            events = []
            held = {}

            def handle(route):
                request = route.request
                url = urlsplit(request.url)
                if url.netloc != HOST:
                    route.abort()
                    return
                if url.path.startswith("/static/"):
                    asset = finders.find(url.path.removeprefix("/static/"))
                    if asset is None:
                        route.fulfill(status=404, body="")
                        return
                    content_type = (
                        mimetypes.guess_type(asset)[0] or "application/octet-stream"
                    )
                    route.fulfill(
                        body=Path(asset).read_bytes(), content_type=content_type
                    )
                    return
                target = url.path + ("?" + url.query if url.query else "")
                headers = {
                    key: request.headers[key]
                    for key in ("x-scitex-stats-project",)
                    if key in request.headers
                }
                response = client.generic(
                    request.method,
                    target,
                    data=request.post_data or "",
                    content_type=request.headers.get(
                        "content-type", "application/json"
                    ),
                    HTTP_HOST=HOST,
                    headers=headers,
                )
                if request.method == "POST":
                    events.append((url.path, request.post_data_json))
                reply = {
                    "status": response.status_code,
                    "body": response.content,
                    "content_type": response.headers.get(
                        "Content-Type", "application/octet-stream"
                    ),
                }
                for suffix, queued in held.items():
                    if url.path.endswith(suffix):
                        queued.append((route, reply))
                        return
                route.fulfill(**reply)

            page.route("**/*", handle)
            page.goto(f"http://{HOST}/")
            page.locator('[data-stats-ready="1"]').wait_for()
            yield page, events, held
        finally:
            browser.close()


def _held_response(page, queue):
    deadline = monotonic() + 5
    while not queue and monotonic() < deadline:
        page.wait_for_timeout(25)
    if not queue:
        pytest.fail("Expected request did not reach the local Django handler.")
    return queue.pop(0)


def _at_path(request_or_response, path):
    return urlsplit(request_or_response.url).path == path


def test_completed_primary_automatically_runs_sensitivity(calculator, tmp_path):
    # Arrange
    page, events, held = calculator
    primary_path = "/api/v1/stats/tests/ttest_welch/run"
    held[primary_path] = []
    # Act
    page.locator("#statsSample").click()
    route, reply = _held_response(page, held[primary_path])
    held.pop(primary_path)
    before_primary = [event for event in events if event[0] == RUN_ALL]
    route.fulfill(**reply)
    browser_api.expect(page.locator("#statsResult")).to_be_visible()
    browser_api.expect(page.locator("#statsRunAllOut")).to_contain_text(
        "Sensitivity analyses"
    )
    page.locator("#statsRunAllOut").screenshot(
        path=tmp_path / "automatic-sensitivity.png"
    )
    # Assert
    assert (
        before_primary,
        [payload["primary"] for path, payload in events if path == RUN_ALL],
    ) == ([], ["ttest_welch"])


def test_methods_include_sensitivity_only_after_it_completes(calculator, tmp_path):
    # Arrange
    page, events, held = calculator
    held[RUN_ALL] = []
    page.locator("#statsSample").click()
    route, reply = _held_response(page, held[RUN_ALL])
    held.pop(RUN_ALL)
    methods = page.locator("#statsMethodsText")
    browser_api.expect(methods).to_contain_text("chosen by a rule")
    before = methods.inner_text()
    # Act
    route.fulfill(**reply)
    browser_api.expect(methods).to_contain_text("As sensitivity analyses,")
    page.locator("#statsMethods").screenshot(path=tmp_path / "methods-sensitivity.png")
    requested = [
        body["sensitivity"] for path, body in events if path == "/api/methods-text"
    ]
    # Assert
    assert ("As sensitivity analyses," in before, requested) == (
        False,
        [[], ["ttest_ind", "mannwhitneyu"]],
    )


def test_late_primary_methods_do_not_replace_completed_sensitivity(calculator):
    # Arrange
    page, _, held = calculator
    methods_path = "/api/methods-text"
    held[methods_path] = []
    held[RUN_ALL] = []
    page.locator("#statsSample").click()
    initial, initial_reply = _held_response(page, held[methods_path])
    sensitivity, sensitivity_reply = _held_response(page, held[RUN_ALL])
    held.pop(methods_path)
    held.pop(RUN_ALL)
    sensitivity.fulfill(**sensitivity_reply)
    methods = page.locator("#statsMethodsText")
    browser_api.expect(methods).to_contain_text("As sensitivity analyses,")
    # Act
    with page.expect_request_finished(lambda request: _at_path(request, methods_path)):
        initial.fulfill(**initial_reply)
    page.evaluate("() => new Promise(resolve => setTimeout(resolve, 0))")
    # Assert
    assert "As sensitivity analyses," in methods.inner_text()


def test_manual_sensitivity_can_retry_a_failed_methods_refresh(calculator):
    # Arrange
    page, _, held = calculator
    held[RUN_ALL] = []
    page.locator("#statsSample").click()
    sensitivity, sensitivity_reply = _held_response(page, held[RUN_ALL])
    held.pop(RUN_ALL)
    methods = page.locator("#statsMethodsText")
    browser_api.expect(methods).to_contain_text("chosen by a rule")
    methods_path = "/api/methods-text"
    held[methods_path] = []
    sensitivity.fulfill(**sensitivity_reply)
    refresh, _ = _held_response(page, held[methods_path])
    held.pop(methods_path)
    with page.expect_event(
        "requestfailed", lambda request: _at_path(request, methods_path)
    ):
        refresh.abort()
    # Act
    page.locator("#statsRunAll").click()
    browser_api.expect(methods).to_contain_text("As sensitivity analyses,")
    # Assert
    assert "Mann–Whitney" in methods.inner_text()


def test_project_page_saves_a_primary_analysis(calculator, tmp_path):
    # Arrange
    page, _, _ = calculator
    project = tmp_path / "cohort"
    project.mkdir()
    # Act
    with _projects_root(tmp_path):
        page.goto(f"http://{HOST}/?project=cohort")
        page.locator("#statsSample").click()
        with page.expect_response(
            lambda reply: _at_path(reply, "/api/project-save")
        ) as save:
            page.get_by_role("button", name="Save analysis").click()
        browser_api.expect(page.locator("#statsSaveStatus")).to_contain_text(
            "analysis.json"
        )
        page.locator("#statsSaveRow").screenshot(
            path=tmp_path / "project-analysis-save.png"
        )
    result = save.value.json()
    # Assert
    assert (bool(result["analysis_id"]), (project / result["path"]).is_file()) == (
        True,
        True,
    )


def test_project_analysis_includes_only_completed_sensitivity(calculator, tmp_path):
    # Arrange
    page, _, held = calculator
    project = tmp_path / "cohort"
    project.mkdir()
    held[RUN_ALL] = []
    save_path = "/api/project-save"
    # Act
    with _projects_root(tmp_path):
        page.goto(f"http://{HOST}/?project=cohort")
        page.locator("#statsSample").click()
        pending, reply = _held_response(page, held[RUN_ALL])
        held.pop(RUN_ALL)
        button = page.get_by_role("button", name="Save analysis")
        with page.expect_response(
            lambda response: _at_path(response, save_path)
        ) as first:
            button.click()
        with page.expect_response(
            lambda response: _at_path(response, RUN_ALL)
        ) as completed:
            pending.fulfill(**reply)
        browser_api.expect(page.locator("#statsRunAllOut")).to_be_visible()
        with page.expect_response(
            lambda response: _at_path(response, save_path)
        ) as second:
            button.click()
        browser_api.expect(page.locator("#statsSaveStatus")).to_contain_text(
            "analysis.v"
        )
        page.locator("#statsSaveRow").screenshot(
            path=tmp_path / "analysis-with-sensitivity.png"
        )
    before, after = (
        Stats.from_json((project / saved.value.json()["path"]).read_text()).analyses
        for saved in (first, second)
    )
    expected = {
        row["test_id"]: row["pvalue"]
        for row in completed.value.json()["results"]
        if row["role"] == "sensitivity" and row["pvalue"] is not None
    }
    # Assert
    assert (
        len(before),
        after[0].inputs["role"],
        after[0].results.p_value,
        {
            row.inputs["test_id"]: (row.inputs["role"], row.results.p_value)
            for row in after[1:]
        },
    ) == (
        1,
        "primary",
        before[0].results.p_value,
        {test_id: ("sensitivity", pvalue) for test_id, pvalue in expected.items()},
    )


def test_sensitivity_keeps_the_primary_alternative_for_automatic_and_manual_runs(
    calculator,
):
    # Arrange
    page, events, _ = calculator
    page.locator("#statsAlt").select_option("less")
    # Act
    with page.expect_response(lambda reply: _at_path(reply, RUN_ALL)) as automatic:
        page.locator("#statsSample").click()
    shown_p = page.locator("#statsJson").evaluate(
        "(node) => JSON.parse(node.textContent).pvalue"
    )
    with page.expect_response(lambda reply: _at_path(reply, RUN_ALL)) as manual:
        page.locator("#statsRunAll").click()
    # Assert
    assert (
        [payload["alternative"] for path, payload in events if path == RUN_ALL],
        automatic.value.json()["results"][0]["pvalue"],
        manual.value.json()["results"][0]["pvalue"],
    ) == (["less", "less"], pytest.approx(shown_p), pytest.approx(shown_p))


@pytest.mark.parametrize("alternative", ["less", "greater"])
def test_methods_describe_the_one_sided_primary(calculator, tmp_path, alternative):
    # Arrange
    page, _, _ = calculator
    page.locator("#statsAlt").select_option(alternative)
    # Act
    page.locator("#statsSample").click()
    methods = page.locator("#statsMethods")
    methods.wait_for(state="visible")
    methods.screenshot(path=tmp_path / "one-sided-methods.png")
    # Assert
    assert (
        f"one-sided ({alternative})"
        in methods.locator("#statsMethodsText").inner_text()
    )


def test_clearing_data_discards_a_pending_automatic_sensitivity_result(calculator):
    # Arrange
    page, _, held = calculator
    held[RUN_ALL] = []
    page.locator("#statsSample").click()
    route, reply = _held_response(page, held[RUN_ALL])
    held.pop(RUN_ALL)
    # Act
    page.locator("#statsClear").click()
    with page.expect_request_finished(lambda request: _at_path(request, RUN_ALL)):
        route.fulfill(**reply)
    browser_api.expect(page.locator("#statsRunAll")).to_be_enabled()
    # Assert
    assert page.locator("#statsRunAllOut").text_content() == ""


def test_calculating_a_manual_non_primary_does_not_run_sensitivity(calculator):
    # Arrange
    page, events, _ = calculator
    page.locator("#statsSample").click()
    browser_api.expect(page.locator("#statsRunAllOut")).to_be_visible()
    # Act
    page.get_by_role("radio", name="Mann–Whitney U").check()
    browser_api.expect(page.locator("#statsResultTitle")).to_contain_text("Mann")
    # Assert
    assert [payload["primary"] for path, payload in events if path == RUN_ALL] == [
        "ttest_welch"
    ]


def test_methods_describe_manual_selection_without_the_recommendation(
    calculator, tmp_path
):
    # Arrange
    page, _, _ = calculator
    page.locator("#statsSample").click()
    methods = page.locator("#statsMethodsText")
    browser_api.expect(methods).to_contain_text("chosen by a rule")
    # Act
    page.get_by_role("radio", name="Mann–Whitney U").check()
    browser_api.expect(methods).to_contain_text("Mann–Whitney")
    text = methods.inner_text()
    page.locator("#statsMethods").screenshot(path=tmp_path / "manual-methods.png")
    # Assert
    assert (
        "selected manually" in text,
        "chosen by a rule" in text,
        "Welch" in text,
    ) == (True, False, False)


def test_methods_describe_recommended_fallback_after_manual_test_is_disabled(
    calculator,
):
    # Arrange
    page, _, _ = calculator
    page.locator("#statsSample").click()
    browser_api.expect(page.locator("#statsMethods")).to_be_visible()
    manual = page.get_by_role("radio", name="Mann–Whitney U")
    manual.check()
    methods = page.locator("#statsMethodsText")
    browser_api.expect(methods).to_contain_text("selected manually")
    # Act
    page.locator("#statsDesign").select_option("paired")
    browser_api.expect(manual).to_be_disabled()
    browser_api.expect(methods).to_contain_text("chosen by a rule")
    # Assert
    assert "selected manually" not in methods.inner_text()


def _enter_three_groups(page, groups):
    page.locator("#statsAddGroup").click()
    page.locator(".stats-group__input").evaluate_all(
        """(groups, data) => {
            data.forEach((values, i) => {
                groups[i].value = values;
            });
            groups[2].dispatchEvent(new Event('input', { bubbles: true }));
        }""",
        groups,
    )


def test_saved_project_analysis_includes_completed_posthoc(calculator, tmp_path):
    # Arrange
    page, _, held = calculator
    project = tmp_path / "cohort"
    project.mkdir()
    posthoc_path = "/api/v1/stats/tests/posthoc_auto/run"
    held[posthoc_path] = []
    save_path = "/api/project-save"
    with _projects_root(tmp_path):
        page.goto(f"http://{HOST}/?project=cohort")
        _enter_three_groups(page, ["1 2 3 4 5", "11 12 13 14 15", "21 22 23 24 25"])
        pending, reply = _held_response(page, held[posthoc_path])
        held.pop(posthoc_path)
        button = page.get_by_role("button", name="Save analysis")
        browser_api.expect(page.locator("#statsRunAllOut")).to_be_visible()
        # Act
        with page.expect_response(
            lambda response: _at_path(response, save_path)
        ) as first:
            button.click()
        with page.expect_response(
            lambda response: _at_path(response, posthoc_path)
        ) as completed:
            pending.fulfill(**reply)
        browser_api.expect(page.locator("#statsPhOut tr")).to_have_count(3)
        with page.expect_response(
            lambda response: _at_path(response, save_path)
        ) as second:
            button.click()
    before, after = (
        Stats.from_json((project / saved.value.json()["path"]).read_text()).analyses
        for saved in (first, second)
    )
    expected = {
        (row["group_i"], row["group_j"]): (
            row["p_unadjusted"],
            row["p_adjusted"],
            False,
        )
        for row in completed.value.json()["data"]["comparisons"]
    }
    # Assert
    assert (
        [row.inputs["role"] for row in before],
        [row.inputs["role"] for row in after if row.inputs["role"] != "posthoc"],
        {
            tuple(row.inputs["groups"]): (
                row.results.p_value,
                row.results.pvalue_adjusted,
                row.inputs["exploratory"],
            )
            for row in after
            if row.inputs["role"] == "posthoc"
        },
    ) == (
        ["primary", "sensitivity", "sensitivity"],
        ["primary", "sensitivity", "sensitivity"],
        expected,
    )


def test_methods_include_automatic_posthoc_and_sensitivity(calculator, tmp_path):
    # Arrange
    page, _, held = calculator
    posthoc_path = "/api/v1/stats/tests/posthoc_auto/run"
    held[posthoc_path] = []
    _enter_three_groups(page, ["1 2 3 4 5", "11 12 13 14 15", "21 22 23 24 25"])
    pending, reply = _held_response(page, held[posthoc_path])
    held.pop(posthoc_path)
    methods = page.locator("#statsMethodsText")
    browser_api.expect(methods).to_contain_text("As sensitivity analyses,")
    # Act
    pending.fulfill(**reply)
    browser_api.expect(page.locator("#statsPhOut tr")).to_have_count(3)
    browser_api.expect(methods).to_contain_text("Pairwise comparisons used")
    page.locator("#statsMethods").screenshot(path=tmp_path / "methods-posthoc.png")
    # Assert
    assert (
        "Games–Howell procedure" in methods.inner_text(),
        "As sensitivity analyses," in methods.inner_text(),
    ) == (True, True)


def test_sensitivity_refresh_keeps_already_published_posthoc_methods(calculator):
    # Arrange
    page, _, held = calculator
    held[RUN_ALL] = []
    _enter_three_groups(page, ["1 2 3 4 5", "11 12 13 14 15", "21 22 23 24 25"])
    pending, reply = _held_response(page, held[RUN_ALL])
    held.pop(RUN_ALL)
    methods = page.locator("#statsMethodsText")
    browser_api.expect(methods).to_contain_text("Games–Howell procedure")
    # Act
    pending.fulfill(**reply)
    browser_api.expect(methods).to_contain_text("As sensitivity analyses,")
    # Assert
    assert "Games–Howell procedure" in methods.inner_text()


def test_methods_omit_posthoc_when_the_omnibus_is_not_significant(calculator):
    # Arrange
    page, _, _ = calculator
    path = "/api/v1/stats/tests/posthoc_auto/run"
    # Act
    with page.expect_response(lambda response: _at_path(response, path)) as comparison:
        _enter_three_groups(page, ["1 2 3 4 5", "1 2 3 4 5.1", "1 2 3 4 6"])
    methods = page.locator("#statsMethodsText")
    browser_api.expect(methods).to_contain_text("As sensitivity analyses,")
    browser_api.expect(page.locator("#statsPhInfo")).to_contain_text("not significant")
    # Assert
    assert (
        comparison.value.json()["data"]["ran"],
        "Pairwise comparisons used" in methods.inner_text(),
    ) == (False, False)


def test_failed_primary_does_not_start_sensitivity(calculator):
    # Arrange
    page, events, _ = calculator
    page.locator("#statsAlt").select_option("less")
    page.locator("#statsAddGroup").click()
    # Act
    page.locator(".stats-group__input").evaluate_all(
        """(groups) => {
            ['1 2 3 4', '2 4 5 7', '7 8 10 11'].forEach((values, i) => {
                groups[i].value = values;
            });
            groups[2].dispatchEvent(new Event('input', { bubbles: true }));
        }"""
    )
    browser_api.expect(page.locator("#statsError")).to_contain_text("alternative")
    # Assert
    assert [payload for path, payload in events if path == RUN_ALL] == []


def test_same_inputs_recalculated_discard_the_previous_sensitivity_response(calculator):
    # Arrange
    page, _, held = calculator
    held[RUN_ALL] = []
    page.locator("#statsSample").click()
    old_run, old_reply = _held_response(page, held[RUN_ALL])
    held.pop(RUN_ALL)
    primary_path = "/api/v1/stats/tests/ttest_welch/run"
    held[primary_path] = []
    # Act
    page.evaluate("document.dispatchEvent(new CustomEvent('stats:auto-calculate'))")
    primary_run, primary_reply = _held_response(page, held[primary_path])
    held.pop(primary_path)
    with page.expect_request_finished(lambda request: _at_path(request, RUN_ALL)):
        old_run.fulfill(**old_reply)
    browser_api.expect(page.locator("#statsRunAll")).to_be_enabled()
    old_text = page.locator("#statsRunAllOut").text_content()
    primary_run.fulfill(**primary_reply)
    browser_api.expect(page.locator("#statsRunAllOut")).to_be_visible()
    # Assert
    assert old_text == ""
