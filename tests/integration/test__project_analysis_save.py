"""Project-mode saving of a primary analysis record."""

import base64
import hashlib
import json

import pytest

pytest.importorskip("django")
pytest.importorskip("scitex_sdk")

from scitex_stats import Stats, load_stats, run_test  # noqa: E402

from tests.scitex_stats._django.test__projects import PNG_BYTES, _projects_root  # noqa: E402
from tests.scitex_stats._django.test_views import client as client  # noqa: E402

SAVE = "/api/project-save?project=cohort"


@pytest.mark.parametrize(
    "ref", ["saved", "missing", "other_project", "symlink", "spec", "traversal"]
)
def test_saved_analysis_preserves_only_its_project_plot_reference(
    tmp_path, client, ref
):
    # Arrange
    project = tmp_path / "cohort"
    project.mkdir()
    (tmp_path / "other").mkdir()
    plot_project = "other" if ref == "other_project" else "cohort"
    plot_body = {
        "project": plot_project,
        "kind": "plots",
        "name": "plot.png",
        "payload_base64": base64.b64encode(PNG_BYTES).decode(),
    }
    with _projects_root(tmp_path):
        plot_url = f"/api/project-save?project={plot_project}"
        plot = client.post(plot_url, plot_body, content_type="application/json")
        second = client.post(plot_url, plot_body, content_type="application/json")
        path = second.json()["path"]
        if ref == "symlink":
            (project / "stats/plots/alias.png").symlink_to(project / path)
        if ref == "spec":
            (project / "stats/plots/plot-spec.json").write_text("{}")
        paths = {
            "symlink": "stats/plots/alias.png",
            "spec": "stats/plots/plot-spec.json",
            "missing": "stats/plots/missing.png",
            "traversal": "stats/plots/../../plot.png",
        }
        result = run_test("ttest_welch", [1, 2, 3, 4], [2, 3, 4, 5])
        result["plot_path"] = paths.get(ref, path)
        body = {"project": "cohort", "kind": "analysis", "payload": result}
        # Act
        response = client.post(SAVE, body, content_type="application/json")
    [analysis] = Stats.from_json(
        (project / response.json()["path"]).read_text()
    ).analyses
    # Assert
    assert (
        response.status_code,
        path != plot.json()["path"],
        analysis.inputs.get("plot_path"),
    ) == (201, True, path if ref == "saved" else None)


def test_saved_primary_analysis_reopens_with_the_returned_reference(tmp_path, client):
    # Arrange
    project = tmp_path / "cohort"
    project.mkdir()
    result = run_test("ttest_welch", [1, 2, 3, 4], [2, 3, 4, 5], alternative="less")
    body = {"project": "cohort", "kind": "analysis", "payload": result}
    # Act
    with _projects_root(tmp_path):
        response = client.post(SAVE, body, content_type="application/json")
    saved = response.json()
    [analysis] = load_stats(project / saved["path"])["comparisons"]
    # Assert
    assert (
        response.status_code,
        saved["analysis_id"],
        analysis["alternative"],
        analysis["p_value"],
        analysis["provenance_ref"]["receipt_sha256"],
        analysis["role"],
    ) == (
        201,
        analysis["result_id"],
        "less",
        result["pvalue"],
        result["provenance"]["receipt_sha256"],
        "primary",
    )


def test_analysis_save_requires_an_active_project(tmp_path, client):
    # Arrange
    (tmp_path / "cohort").mkdir()
    body = {"project": "cohort", "kind": "analysis", "payload": {}}
    # Act
    with _projects_root(tmp_path):
        response = client.post(
            "/api/project-save", body, content_type="application/json"
        )
    # Assert
    assert response.status_code == 403


def test_server_calculation_proof_rejects_an_edited_primary(tmp_path, client):
    # Arrange
    from django.test import override_settings

    from scitex_stats._django._calculation_proof import verify_saved_primary

    project = tmp_path / "cohort"
    project.mkdir()
    (tmp_path / "other").mkdir()
    with (
        _projects_root(tmp_path),
        override_settings(
            ROOT_URLCONF="scitex_stats._django._standalone_urls",
            SCITEX_API_CALLER="scitex_stats._django._api_host.local_caller",
        ),
    ):
        result = client.post(
            "/api/v1/stats/tests/ttest_welch/run",
            {"data": [1, 2, 4, 7, 8], "data2": [2, 4, 5, 6, 9, 12]},
            content_type="application/json",
            HTTP_X_SCITEX_STATS_PROJECT="co%68ort",
        ).json()["data"]
        body = {"project": "cohort", "kind": "analysis"}
        # Act
        edited = {**result, "p_value": 0.125, "pvalue": 0.125}
        changed = client.post(
            SAVE, {**body, "payload": edited}, content_type="application/json"
        )
        original = client.post(
            SAVE, {**body, "payload": result}, content_type="application/json"
        )
        foreign = client.post(
            "/api/project-save?project=other",
            {**body, "project": "other", "payload": result},
            content_type="application/json",
        )
    [primary] = json.loads((project / original.json()["path"]).read_text())["analyses"]
    changed_row = {**primary, "results": {**primary["results"], "p_value": 0.125}}
    # Assert
    assert (
        changed.status_code,
        original.status_code,
        foreign.status_code,
        verify_saved_primary("cohort", primary),
        verify_saved_primary("cohort", changed_row),
        verify_saved_primary("other", primary),
    ) == (400, 201, 400, True, False, False)


def test_analysis_save_rejects_malformed_result_fields(tmp_path, client):
    # Arrange
    project = tmp_path / "cohort"
    project.mkdir()
    payload = {"test_method": "t-test", "pvalue": 0.04, "alpha": "bad"}
    body = {"project": "cohort", "kind": "analysis", "payload": payload}
    # Act
    with _projects_root(tmp_path):
        response = client.post(SAVE, body, content_type="application/json")
    # Assert
    assert (response.status_code, (project / "stats").exists()) == (400, False)


def test_claim_source_checks_the_exact_saved_primary(tmp_path, client):
    # Arrange
    from django.test import RequestFactory, override_settings

    from scitex_stats._django._claim_source import saved_primary_p_value

    project = tmp_path / "cohort"
    project.mkdir()
    (tmp_path / "other").mkdir()
    with (
        _projects_root(tmp_path),
        override_settings(
            ROOT_URLCONF="scitex_stats._django._standalone_urls",
            SCITEX_API_CALLER="scitex_stats._django._api_host.local_caller",
        ),
    ):
        saves = []
        for second_group in ([2, 3, 4, 5], [6, 7, 8, 9]):
            result = client.post(
                "/api/v1/stats/tests/ttest_welch/run",
                {"data": [1, 2, 3, 4], "data2": second_group},
                content_type="application/json",
                HTTP_X_SCITEX_STATS_PROJECT="cohort",
            ).json()["data"]
            body = {"project": "cohort", "kind": "analysis", "payload": result}
            response = client.post(SAVE, body, content_type="application/json")
            saves.append((response.json(), result["p_value"]))
        unsigned = {**body, "payload": run_test("ttest_welch", [1, 2, 3], [2, 3, 4])}
        manual = client.post(SAVE, unsigned, content_type="application/json").json()
        (first, first_p), (second, second_p) = saves
        request = RequestFactory().get(SAVE)

        def read(saved, **overrides):
            args = {
                "request": request,
                "project": "cohort",
                "path": saved["path"],
                "analysis_id": saved["analysis_id"],
            }
            return saved_primary_p_value(**{**args, **overrides})

        first_bytes = (project / first["path"]).read_bytes()
        alias = "stats/results/analysis.v4.json"
        (project / alias).symlink_to(project / first["path"])
        altered = json.loads(first_bytes)
        altered["analyses"][0]["results"]["p_value"] = 0.125
        edited = "stats/results/analysis.v5.json"
        (project / edited).write_text(json.dumps(altered))
        duplicate = "stats/results/analysis.v6.json"
        (project / duplicate).write_bytes(
            first_bytes.replace(b'"p_value":', b'"p_value": 0.125, "p_value":', 1)
        )
        malformed = "stats/results/analysis.v7.json"
        (project / malformed).write_text('{"analyses": [null]}')
        nonfinite = "stats/results/analysis.v8.json"
        altered["analyses"][0]["results"]["p_value"] = float("nan")
        (project / nonfinite).write_text(json.dumps(altered))
        (tmp_path / "other/stats/results").mkdir(parents=True)
        (tmp_path / "other" / first["path"]).write_bytes(first_bytes)

        # Act
        observed = {
            "first": read(first),
            "second": read(second)["value"],
            "wrong_id": read(first, path=second["path"]),
            "wrong_project": read(first, project="other"),
            "missing_request": read(first, request=None),
            "traversal": read(first, path="stats/results/../results/analysis.json"),
            "symlink": read(first, path=alias),
            "edited": read(first, path=edited),
            "duplicate": read(first, path=duplicate),
            "malformed": read(first, path=malformed),
            "nonfinite": read(first, path=nonfinite),
            "unsigned": read(manual),
        }
        first_file = project / first["path"]
        replacement = first_file.with_name("next-snapshot.json")
        replacement.write_bytes((project / second["path"]).read_bytes())
        replacement.replace(first_file)
        observed["after_replacement"] = read(first)
    # Assert
    assert observed == {
        "first": {
            "path": first["path"],
            "sha256": hashlib.sha256(first_bytes).hexdigest(),
            "locator": {"pointer": "/analyses/0/results/p_value"},
            "value": first_p,
            "snapshot_bytes": first_bytes,
        },
        "second": second_p,
        "wrong_id": None,
        "wrong_project": None,
        "missing_request": None,
        "traversal": None,
        "symlink": None,
        "edited": None,
        "duplicate": None,
        "malformed": None,
        "nonfinite": None,
        "unsigned": None,
        "after_replacement": None,
    }


@pytest.mark.parametrize(
    "invalid",
    [
        {"pvalue": None},
        {"df": {"values": [1, 2]}},
        {"stat_symbol": {"values": [3]}},
        {"effect_size_metric": {"values": [4]}},
    ],
)
def test_analysis_save_rejects_invalid_sensitivity_fields(tmp_path, client, invalid):
    # Arrange
    project = tmp_path / "cohort"
    project.mkdir()
    result = run_test("ttest_welch", [1, 2, 3, 4], [2, 3, 4, 5])
    result["sensitivity_results"] = [
        {"test_id": "mannwhitneyu", "pvalue": 0.04, **invalid}
    ]
    body = {"project": "cohort", "kind": "analysis", "payload": result}
    # Act
    with _projects_root(tmp_path):
        response = client.post(SAVE, body, content_type="application/json")
    # Assert
    assert (response.status_code, (project / "stats").exists()) == (400, False)


@pytest.mark.parametrize(
    "invalid",
    [{"p_adjusted": None}, {"group_i": ["Group 1"]}, {"df": {"values": [1]}}],
)
def test_analysis_save_rejects_invalid_posthoc_fields(tmp_path, client, invalid):
    # Arrange
    project = tmp_path / "cohort"
    project.mkdir()
    result = run_test("ttest_welch", [1, 2, 3, 4], [2, 3, 4, 5])
    comparison = {
        "group_i": "Group 1",
        "group_j": "Group 2",
        "p_adjusted": 0.04,
        **invalid,
    }
    result["posthoc_results"] = {
        "method": "games_howell",
        "alpha": 0.05,
        "comparisons": [comparison],
    }
    body = {"project": "cohort", "kind": "analysis", "payload": result}
    # Act
    with _projects_root(tmp_path):
        response = client.post(SAVE, body, content_type="application/json")
    # Assert
    assert (response.status_code, (project / "stats").exists()) == (400, False)


def test_saved_exploratory_posthoc_keeps_raw_and_adjusted_p_values_separate(
    tmp_path, client
):
    # Arrange
    project = tmp_path / "cohort"
    project.mkdir()
    result = run_test("ttest_welch", [1, 2, 3, 4], [2, 3, 4, 5])
    result["posthoc_results"] = {
        "method": "games_howell",
        "alpha": 0.05,
        "exploratory": True,
        "comparisons": [{"group_i": "A", "group_j": "B", "p_adjusted": 0.04}],
    }
    # Act
    with _projects_root(tmp_path):
        response = client.post(
            SAVE,
            {"project": "cohort", "kind": "analysis", "payload": result},
            content_type="application/json",
        )
    [_, pair] = Stats.from_json(
        (project / response.json()["path"]).read_text()
    ).analyses
    # Assert
    assert (
        pair.inputs["exploratory"],
        pair.results.p_value,
        pair.results.pvalue_adjusted,
    ) == (True, None, 0.04)
