#!/usr/bin/env python3
# File: tests/scitex_stats/_django/test__api_host.py
"""The standalone server serves /api/v1/stats/ with a local, stats-only caller."""

import json

import pytest

pytest.importorskip("scitex_sdk.app.api_tier")

from .test_views import client  # noqa: E402,F401  (shared Django bootstrap + fixture)


def _standalone(client):  # noqa: F811
    from django.test import override_settings

    return override_settings(
        ROOT_URLCONF="scitex_stats._django._standalone_urls",
        SCITEX_API_CALLER="scitex_stats._django._api_host.local_caller",
        SCITEX_API_RATE_LIMITER=None,
        SCITEX_API_METER=None,
        SCITEX_API_PUBLIC_TIER={},
    )


def test_the_local_caller_reads_stats_only():
    # Arrange
    from scitex_stats._django._api_host import local_caller

    # Act
    caller = local_caller(None)
    # Assert
    assert caller.scopes == ("stats:*:read",)


def test_standalone_serves_the_test_catalogue(client):  # noqa: F811
    # Arrange
    # Act
    with _standalone(client):
        response = client.get("/api/v1/stats/tests?limit=100")
    # Assert
    assert response.json()["total"] > 0


def test_standalone_runs_a_test_for_the_page(client):  # noqa: F811
    # Arrange
    body = json.dumps({"data": [5.1, 4.9, 5.6, 5.8], "data2": [6.3, 6.8, 6.1, 7.0]})
    # Act
    with _standalone(client):
        response = client.post(
            "/api/v1/stats/tests/ttest_ind/run", body, content_type="application/json"
        )
    # Assert
    assert response.status_code == 200


def test_standalone_keeps_the_page_at_the_root(client):  # noqa: F811
    # Arrange
    # Act
    with _standalone(client):
        response = client.get("/api/health")
    # Assert
    assert response.json()["status"] == "ok"


# EOF
