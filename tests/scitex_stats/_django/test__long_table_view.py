#!/usr/bin/env python3
# File: tests/scitex_stats/_django/test__long_table_view.py
"""``api/split-groups`` splits a long table with the package's own function."""

from __future__ import annotations

import json

import pytest

pytest.importorskip("django")
pytest.importorskip("scitex_sdk")

import pandas as pd  # noqa: E402

from scitex_stats._django import _long_table_view as view  # noqa: E402
from scitex_stats._utils._csv_support import resolve_groups  # noqa: E402
from .test_views import client  # noqa: E402,F401

VALUES = ["425.0", "427.4", "", "430.1", "n/a", "441.9", "inf"]
LABELS = ["A", "A", "A", "B", "B", " B ", "B"]


def _post(client, body):  # noqa: F811
    return client.post(
        "/api/split-groups", data=json.dumps(body), content_type="application/json"
    )


def test_the_groups_are_those_of_the_package():
    # Arrange
    frame = pd.DataFrame({"v": [1.5, 2.5, 3.5, 4.5], "g": ["b", "a", "b", "a"]})
    arrays, names = resolve_groups(frame, "v", "g")
    # Act
    said = view.split_groups(["1.5", "2.5", "3.5", "4.5"], ["b", "a", "b", "a"])
    # Assert
    assert said["groups"] == [
        {"name": n, "values": a.tolist()} for n, a in zip(names, arrays)
    ]


def test_every_row_without_a_usable_value_is_named():
    # Arrange
    values, labels = VALUES, LABELS
    # Act
    said = view.split_groups(values, labels)["left_out"]
    # Assert
    assert said == [
        {"row": 2, "reason": "no-value"},
        {"row": 4, "reason": "not-a-number"},
        {"row": 6, "reason": "not-a-number"},
    ]


def test_a_value_without_a_group_is_named():
    # Arrange
    values, labels = ["1", "2", "3"], ["A", "", "A"]
    # Act
    said = view.split_groups(values, labels)
    # Assert
    assert (said["left_out"], said["groups"][0]["values"]) == (
        [{"row": 1, "reason": "no-group"}],
        [1.0, 3.0],
    )


def test_the_route_answers_the_groups(client):  # noqa: F811
    # Arrange
    body = {"values": VALUES, "groups": LABELS}
    # Act
    said = _post(client, body).json()
    # Assert
    assert said["groups"] == [
        {"name": "A", "values": [425.0, 427.4]},
        {"name": "B", "values": [430.1, 441.9]},
    ]


@pytest.mark.parametrize(
    "body",
    [{}, {"values": "1", "groups": ["A"]}, {"values": ["1", "2"], "groups": ["A"]}, []],
)
def test_a_request_that_does_not_fit_is_a_400(client, body):  # noqa: F811
    # Arrange
    sent = body
    # Act
    response = _post(client, sent)
    # Assert
    assert response.status_code == 400


def test_the_figure_names_its_axis_after_the_value_column(client):  # noqa: F811
    # Arrange
    body = {
        "test_name": "ttest_ind",
        "data": [425.0, 427.4, 419.0],
        "data2": [430.1, 441.9, 436.2],
        "group_names": ["A", "B"],
        "y_label": "引張強さ (MPa)",
    }
    # Act
    spec = client.post(
        "/api/plot", data=json.dumps(body), content_type="application/json"
    ).json()["plot_spec"]
    # Assert
    assert spec["axes"]["y"]["label"] == "引張強さ (MPa)"


# EOF
