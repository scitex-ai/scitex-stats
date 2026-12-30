"""Project-mode saving of a primary analysis record."""

import pytest

pytest.importorskip("django")
pytest.importorskip("scitex_sdk")

from scitex_stats import Stats, run_test  # noqa: E402

from .test__projects import _projects_root  # noqa: E402
from .test_views import client  # noqa: E402,F401

SAVE = "/api/project-save?project=cohort"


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
    [analysis] = Stats.from_json((project / saved["path"]).read_text()).analyses
    # Assert
    assert (
        response.status_code,
        saved["analysis_id"],
        analysis.method.parameters["alternative"],
        analysis.results.p_value,
        analysis.inputs["provenance_ref"]["receipt_sha256"],
    ) == (
        201,
        analysis.result_id,
        "less",
        result["pvalue"],
        result["provenance"]["receipt_sha256"],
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
