#!/usr/bin/env python3
# File: tests/scitex_stats/_django/test__plot_views.py
"""Plot view + FigRecipe discovery (mirrors src/scitex_stats/_django/_plot_views.py).

Shares the Django bootstrap of test_views.py (settings configure once per process).
"""

from __future__ import annotations

import importlib
import json

import numpy as np
import pytest

pytest.importorskip("django")
pytest.importorskip("scitex_sdk")
importlib.import_module("scitex_sdk.app")
importlib.import_module("scitex_sdk.ui")

import scitex_stats as ss  # noqa: E402
from scitex_stats._django import _plot_views  # noqa: E402
from scitex_stats.posthoc._shown import bracket_note, bracket_pairs  # noqa: E402
from scitex_stats.reporting._pdf import build_report  # noqa: E402

from . import test_views  # noqa: E402,F401  (configures settings + django.setup)

A = [5.1, 4.9, 5.6, 5.8, 6.0, 5.4, 5.2, 5.7]
B = [6.3, 6.8, 6.1, 7.0, 6.6, 6.9, 6.4, 7.2]
C = [5.5, 6.0, 5.9, 6.2, 5.8, 6.1, 5.7, 6.0]


@pytest.fixture
def client():
    # Arrange
    from django.test import Client

    # Act
    return Client()
    # Assert: n/a — fixture, not a test


def _post(client, payload):
    return client.post(
        "/api/plot", data=json.dumps(payload), content_type="application/json"
    )


def _hub_urls(names):
    return {
        "figrecipe_app:figrecipe_editor": "/apps/figrecipe/figrecipe/",
        "figrecipe_app:figure_editor": "/apps/figrecipe/",
    }.get(names[0])


def test_plot_ttest_returns_http_200(client):
    # Arrange
    payload = {"test_name": "ttest_ind", "data": A, "data2": B}
    # Act
    response = _post(client, payload)
    # Assert
    assert response.status_code == 200


def test_plot_returns_svg_data_uri(client):
    # Arrange
    payload = {"test_name": "ttest_ind", "data": A, "data2": B}
    # Act
    body = _post(client, payload).json()
    # Assert
    assert body["svg"].startswith("data:image/svg+xml;base64,")


def test_plot_returns_png_data_uri(client):
    # Arrange
    payload = {"test_name": "ttest_ind", "data": A, "data2": B}
    # Act
    body = _post(client, payload).json()
    # Assert
    assert body["png"].startswith("data:image/png;base64,")


def _png(client):
    import base64

    body = _post(client, {"test_name": "ttest_ind", "data": A, "data2": B}).json()
    return base64.b64decode(body["png"].partition(",")[2])


def test_the_png_says_which_version_made_it(client):
    # Arrange
    import scitex_stats
    from scitex_stats._django._figure_version import ENOUGH, version_of

    # Act
    said = version_of(_png(client)[:ENOUGH])
    # Assert
    assert said == scitex_stats.__version__


def test_the_png_with_its_version_is_a_whole_picture(client):
    # Arrange
    import io

    from PIL import Image

    # Act
    picture = Image.open(io.BytesIO(_png(client)))
    picture.load()
    # Assert
    assert "scitex-stats" in picture.text


def test_plot_returns_versioned_spec(client):
    # Arrange
    payload = {"test_name": "ttest_ind", "data": A, "data2": B}
    # Act
    spec = _post(client, payload).json()["plot_spec"]
    # Assert
    assert (spec["schema"], spec["version"]) == ("scitex-stats.plot-spec", 1)


@pytest.mark.parametrize(
    "asked, note",
    [
        ({"test_name": "kruskal", "posthoc": "tukey"}, "Dunn's test, Holm-adjusted"),
        ({"test_name": "friedman", "design": "within"}, "Nemenyi test"),
        (
            {"test_name": "anova", "design": "within"},
            "No brackets: The data are paired",
        ),
        (
            {"test_name": "anova", "groups": [A, B, C] * 7},
            "No brackets: Pairs are compared for at most 20 groups",
        ),
    ],
)
def test_plot_names_the_comparison_or_the_reason_in_the_figure(client, asked, note):
    # Arrange
    payload = {"groups": [A, B, C], **asked}
    # Act
    label = _post(client, payload).json()["plot_spec"]["axes"]["x"]["label"]
    # Assert
    assert note in label.replace("\n", " ")


#: Equal spread, the third group a little higher: the methods agree on which pairs, not on p.
SHIFTED = [[4.8, 5.1, 5.0, 5.3, 4.7, 5.2], [4.9, 5.2, 5.1, 5.35, 4.75, 5.15], [5.3, 5.6, 5.5, 5.8, 5.2, 5.7]]


@pytest.mark.parametrize("method, said", [("tukey", "Tukey HSD"), ("games_howell", "Games–Howell"), ("dunnett", "Dunnett")])
def test_a_comparison_chosen_by_hand_after_anova_is_named_in_the_figure(client, method, said):
    # Arrange
    payload = {"test_name": "anova", "groups": SHIFTED, "design": "between", "posthoc": method}
    # Act
    label = _post(client, payload).json()["plot_spec"]["axes"]["x"]["label"]
    # Assert
    assert f"({said}" in label.replace("\n", " ")


@pytest.mark.parametrize("method", ["tukey", "games_howell", "dunnett"])
def test_the_brackets_hold_the_p_values_of_the_table(client, method):
    # Arrange
    from scitex_stats.posthoc._shown import compare_chosen

    table = sorted(row["pvalue"] for row in compare_chosen(method, SHIFTED, ["a", "b", "c"]) if row["significant"])
    payload = {"test_name": "anova", "groups": SHIFTED, "design": "between", "posthoc": method}
    # Act
    brackets = _post(client, payload).json()["plot_spec"]["annotations"]["brackets"]
    # Assert
    assert table and sorted(b["p_value"] for b in brackets) == pytest.approx(table)


def test_the_brackets_of_dunnett_all_start_at_the_control(client):
    # Arrange
    payload = {"test_name": "anova", "groups": [SHIFTED[2], SHIFTED[0], SHIFTED[1]], "design": "between", "posthoc": "dunnett"}
    # Act
    brackets = _post(client, payload).json()["plot_spec"]["annotations"]["brackets"]
    # Assert
    assert [(b["group1"], b["group2"]) for b in brackets] == [(0, 1), (0, 2)]


def test_a_method_nobody_knows_is_refused(client):
    # Arrange
    payload = {"test_name": "anova", "groups": SHIFTED, "posthoc": "scheffe"}
    # Act
    response = _post(client, payload)
    # Assert
    assert response.status_code == 400


def test_plot_without_a_comparison_draws_no_other(client):
    # Arrange
    payload = {"test_name": "anova", "groups": [A, B, C], "design": "within"}
    # Act
    spec = _post(client, payload).json()["plot_spec"]
    # Assert
    assert spec["annotations"]["brackets"] == []


def test_a_comparison_that_fails_says_why():
    # Arrange: Friedman's test needs the same people in every group.
    asked = {"test_name": "friedman", "design": "within"}
    # Act
    compared = _plot_views._compared(asked, [A, B, C[:-1]], {})
    # Assert
    assert (compared["ran"], "equal-length" in compared["reason"]) == (False, True)


def test_plot_of_a_table_has_no_note_on_pairs(client):
    # Arrange
    payload = {"test_name": "chi2", "groups": [[10, 20], [20, 10], [15, 15]]}
    # Act
    spec = _post(client, payload).json()["plot_spec"]
    # Assert
    assert "note" not in spec["annotations"]


def test_plot_matplotlib_backend_is_honoured(client):
    # Arrange
    payload = {"test_name": "pearson", "data": A, "data2": B, "backend": "matplotlib"}
    # Act
    body = _post(client, payload).json()
    # Assert
    assert body["backend"] == "matplotlib"


def test_plot_missing_test_name_returns_400(client):
    # Arrange
    payload = {"data": A}
    # Act
    response = _post(client, payload)
    # Assert
    assert response.status_code == 400


def test_figrecipe_hidden_when_not_installed():
    # Arrange
    def discover():
        return ["stats"]

    # Act
    info = _plot_views.figrecipe_integration(discover=discover, resolve=_hub_urls)
    # Assert
    assert info == {"available": False}


def test_figrecipe_hidden_when_installed_but_not_mounted():
    # Arrange
    def discover():
        return ["stats", "figrecipe"]

    # Act
    info = _plot_views.figrecipe_integration(
        discover=discover, resolve=lambda names: None
    )
    # Assert
    assert info["available"] is False


def test_figrecipe_shown_when_installed_and_mounted():
    # Arrange
    def discover():
        return ["stats", "figrecipe"]

    # Act
    info = _plot_views.figrecipe_integration(discover=discover, resolve=_hub_urls)
    # Assert
    assert info == {
        "available": True,
        "import_url": "/apps/figrecipe/figrecipe/api/import/stats-plot-spec",
        "open_url": "/apps/figrecipe/",
    }


def test_integrations_endpoint_hides_figrecipe_in_standalone(client):
    # Arrange
    url = "/api/integrations"
    # Act
    body = client.get(url).json()
    # Assert
    assert body["figrecipe"]["available"] is False


def test_template_ships_open_in_figrecipe_button_hidden():
    # Arrange
    from pathlib import Path

    template = Path(_plot_views.__file__).parent / "templates" / "stats" / "stats.html"
    # Act
    html = template.read_text(encoding="utf-8")
    # Assert
    assert 'id="statsOpenFigrecipe" hidden' in html


# The figure of the page and the report say the same about the same pairs.
# The two outputs are compared with each other, not with numbers written here.
NAMES = ["Before", "During", "After"]


def _data(kind):
    draw = np.random.default_rng(3)
    if kind == "equal variances":
        groups = [draw.normal(mean, 1, 14) for mean in (0, 1.5, 3)]
    elif kind == "unequal variances":
        spread = ((0, 0.5), (1.5, 1), (5, 2.5))
        groups = [draw.normal(mean, sd, 14) for mean, sd in spread]
    elif kind == "ranks":
        groups = [np.exp(draw.normal(mean, 1.2, 16)) for mean in (0, 1.2, 2.6)]
    else:
        person = draw.normal(0, 3, 16)
        noise = draw.normal(0, 0.5, (3, 16))
        if kind == "repeated ranks":
            noise = np.exp(draw.normal(0, 1.3, (3, 16)))
        groups = [person + mean + n for mean, n in zip((0, 1.5, 4), noise)]
    return [np.round(group, 3).tolist() for group in groups]


#: The data: the design, and the test the report chooses.
CASES = {
    "equal variances": ("between", "welch_anova"),
    "unequal variances": ("between", "welch_anova"),
    "ranks": ("between", "kruskal"),
    "repeated measures": ("within", "anova_rm"),
    "repeated ranks": ("within", "friedman"),
}


def _shown(spec):
    keys = ("group1", "group2", "p_value", "stars")
    return [tuple(b[key] for key in keys) for b in spec["annotations"]["brackets"]]


def _report(kind):
    data = dict(zip(NAMES, _data(kind)))
    model = build_report(data, CASES[kind][0])
    block = next(s for s in model["sections"] if s["id"] == "figures")["blocks"][0]
    return model["summary"]["primary_test"], block


@pytest.mark.parametrize("kind", list(CASES))
def test_the_figure_shows_the_brackets_of_the_report(kind):
    # Arrange
    chosen, block = _report(kind)
    groups = _data(kind)
    design, expected = CASES[kind]
    asked = {"test_name": chosen, "design": design}
    # Act
    compared = _plot_views._compared(asked, groups, {})
    drawn = ss.plot_spec(
        {"test_method": chosen},
        groups=groups,
        group_names=NAMES,
        posthoc=bracket_pairs(compared),
        note=bracket_note(compared),
    )
    # Assert: the report chose the test of this case, and there is something to compare.
    assert (chosen, bool(_shown(drawn)), _shown(drawn)) == (
        expected,
        True,
        _shown(block["spec"]),
    )


# The page offers no Welch and no repeated-measures ANOVA. After its one-way
# ANOVA it compares the pairs as the report does after Welch's.
@pytest.mark.parametrize(
    "kind, test",
    [
        ("equal variances", "anova"),
        ("unequal variances", "anova"),
        ("ranks", "kruskal"),
        ("repeated ranks", "friedman"),
    ],
)
def test_the_page_gets_the_brackets_and_the_note_of_the_report(client, kind, test):
    # Arrange
    _chosen, block = _report(kind)
    asked = {
        "test_name": test,
        "groups": _data(kind),
        "group_names": NAMES,
        "design": CASES[kind][0],
    }
    # Act
    answer = client.post("/api/plot", json.dumps(asked), "application/json").json()
    drawn = answer["plot_spec"]
    # Assert
    caption = "".join(part["text"] for part in block["caption"])
    assert (_shown(drawn), drawn["annotations"]["note"] in caption) == (
        _shown(block["spec"]),
        True,
    )


# EOF
