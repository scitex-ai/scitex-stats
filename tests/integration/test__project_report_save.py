"""PDF report saves through the active project capability."""

from hashlib import sha256

import pytest
from django.test import Client, override_settings

from scitex_stats import load_stats, run_test
from scitex_stats._django import _projects
from scitex_stats.reporting._pdf import pdf_renderer

from tests.scitex_stats._django.test__projects import (
    HOST_PROVIDER_PATH,
    HOST_STORAGE_PATH,
    _host_root,
    _projects_root,
    _write_capability,
)
from tests.scitex_stats._django.test__report_views import SAMPLE
from tests.scitex_stats._django.test_views import client as client

SAVE = "/api/report/project-save"


@pytest.mark.skipif(pdf_renderer() is None, reason="PDF renderer unavailable")
def test_project_report_saves_a_pdf_under_the_active_project(tmp_path, client):
    # Arrange
    project = tmp_path / "cohort"
    project.mkdir()
    body = {**SAMPLE, "project": "cohort"}
    test = "welch_anova"
    receipt = run_test(
        test,
        groups=SAMPLE["groups"],
        group_names=SAMPLE["group_names"],
        embed_inputs=False,
    )["provenance"]
    # Act
    with _projects_root(tmp_path):
        response = client.post(
            f"{SAVE}?project=cohort", body, content_type="application/json"
        )
    saved = response.json() if response.status_code == 201 else {}
    pdf = project / saved.get("path", "missing.pdf")
    # Assert
    assert (
        response.status_code,
        pdf.parent,
        pdf.is_file() and pdf.read_bytes().startswith(b"%PDF-"),
        saved.get("primary_test"),
        saved.get("primary_provenance"),
    ) == (
        201,
        project / "stats/reports",
        True,
        test,
        {key: receipt[key] for key in ("input_sha256", "result_sha256")},
    )


@pytest.mark.skipif(pdf_renderer() is None, reason="PDF renderer unavailable")
def test_analysis_reopens_with_only_the_verified_project_report(tmp_path, client):
    # Arrange
    project = tmp_path / "cohort"
    project.mkdir()
    other = tmp_path / "other"
    other.mkdir()
    body = {
        "project": "cohort",
        "groups": SAMPLE["groups"][:2],
        "group_names": SAMPLE["group_names"][:2],
    }
    samples = body["groups"]
    names = body["group_names"]
    result = run_test("ttest_welch", *samples, group_names=names)
    one_sided = run_test("ttest_welch", *samples, group_names=names, alternative="less")

    def save_analysis(project, result, proof):
        response = client.post(
            f"/api/project-save?project={project.name}",
            {
                "project": project.name,
                "kind": "analysis",
                "payload": {**result, "report_ref": proof},
            },
            content_type="application/json",
        )
        [analysis] = load_stats(project / response.json()["path"])["comparisons"]
        return (
            response.status_code,
            analysis.get("report_path"),
            analysis.get("report_sha256"),
        )

    # Act
    with _projects_root(tmp_path):
        saved = client.post(
            f"{SAVE}?project=cohort", body, content_type="application/json"
        )
        path = saved.json()["path"]
        digest = sha256((project / path).read_bytes()).hexdigest()
        proof = saved.json()["report_ref"]
        observed = {
            "match": save_analysis(project, result, proof),
            "alternative": save_analysis(project, one_sided, proof),
            "test": save_analysis(
                project,
                {
                    **result,
                    "provenance": {
                        **result["provenance"],
                        "test": {"name": "ttest_ind"},
                    },
                },
                proof,
            ),
            "edited p-value": save_analysis(project, {**result, "pvalue": 0.9}, proof),
            "tampered reference": save_analysis(project, result, proof + "x"),
        }
        (other / path).parent.mkdir(parents=True)
        (other / path).write_bytes((project / path).read_bytes())
        observed["other project"] = save_analysis(other, result, proof)
        (project / path).write_bytes(b"%PDF- changed")
        observed["replaced file"] = save_analysis(project, result, proof)
    # Assert
    assert (saved.status_code, observed) == (
        201,
        {
            "match": (201, path, digest),
            "alternative": (201, None, None),
            "test": (201, None, None),
            "edited p-value": (201, None, None),
            "tampered reference": (201, None, None),
            "other project": (201, None, None),
            "replaced file": (201, None, None),
        },
    )


@pytest.mark.parametrize(
    "query", ["?quick=1&project=cohort", "?project=other", "?project=missing"]
)
def test_project_report_refuses_an_unbound_destination(tmp_path, client, query):
    # Arrange
    for name in ("cohort", "other"):
        (tmp_path / name).mkdir()
    # Act
    with _projects_root(tmp_path):
        response = client.post(
            f"{SAVE}{query}", {"project": "cohort"}, content_type="application/json"
        )
    # Assert
    assert (response.status_code, list(tmp_path.glob("*/stats"))) == (403, [])


def test_pdf_report_refuses_a_json_array(client):
    # Arrange
    body = "[]"
    # Act
    response = client.post("/api/report/pdf", body, content_type="application/json")
    # Assert
    assert response.status_code == 400


@pytest.mark.parametrize(
    ("query", "writable"),
    [
        ("?project=second", True),
        ("?project=%20", False),
        ("?project=second&quick=1", False),
    ],
)
def test_report_capabilities_do_not_change_the_remembered_project(
    tmp_path, client, query, writable
):
    # Arrange
    for name in ("first", "second"):
        (tmp_path / name).mkdir()
    with _projects_root(tmp_path):
        _projects.provider().remember(None, "first")
        # Act
        response = client.get("/api/report/capabilities" + query)
        remembered = _projects.provider().last_visited()
    # Assert
    assert (response.json()["save_to_project"], remembered) == (
        writable and pdf_renderer() is not None,
        "first",
    )


def test_read_only_project_cannot_save_a_report(tmp_path, client):
    # Arrange
    query = "?project=host-cohort"
    # Act
    with (
        override_settings(
            SCITEX_PROJECT_PROVIDER=HOST_PROVIDER_PATH,
            SCITEX_PROJECT_STORAGE=HOST_STORAGE_PATH,
        ),
        _host_root(tmp_path),
        _write_capability("no"),
    ):
        caps = client.get("/api/report/capabilities" + query).json()
        response = client.post(
            SAVE + query,
            {**SAMPLE, "project": "host-cohort"},
            content_type="application/json",
        )
    # Assert
    assert (
        caps["save_to_project"],
        response.status_code,
        (tmp_path / "stats").exists(),
    ) == (False, 403, False)


def test_project_report_requires_a_csrf_token(tmp_path, client):
    # Arrange
    project = tmp_path / "cohort"
    project.mkdir()
    enforcing = Client(enforce_csrf_checks=True)
    # Act
    with _projects_root(tmp_path):
        response = enforcing.post(
            f"{SAVE}?project=cohort",
            {**SAMPLE, "project": "cohort"},
            content_type="application/json",
        )
    # Assert
    assert (response.status_code, (project / "stats").exists()) == (403, False)
