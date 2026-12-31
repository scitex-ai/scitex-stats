#!/usr/bin/env python3
# File: tests/scitex_stats/_rest/test__handlers.py
"""``tests`` resource through the SDK serving path: catalogue, run, recommend."""

import json

import pytest

from scitex_stats import available_tests, run_test
from scitex_stats.posthoc import posthoc_games_howell

from ._host import MEMBER, get, post

A = [5.1, 4.9, 5.6, 5.8, 6.0, 5.4]
B = [6.3, 6.8, 6.1, 7.0, 6.6, 6.9]


# ------------------------------------------------------------------ catalogue


def test_anonymous_callers_list_every_test():
    # Arrange
    # Act
    response = get("tests?limit=100")
    # Assert
    assert response.json()["total"] == len(available_tests()) + 4


def test_an_alias_resolves_to_its_function():
    # Arrange
    # Act
    response = get("tests/ttest")
    # Assert
    assert response.json()["data"]["function"] == "test_ttest_ind"


def test_a_catalogue_entry_names_the_fields_it_reads():
    # Arrange
    # Act
    response = get("tests/ttest_1samp")
    # Assert
    assert response.json()["data"]["required"] == ["data"]


def test_an_unknown_test_is_a_404():
    # Arrange
    # Act
    response = get("tests/no_such_test")
    # Assert
    assert (response.status_code, response.json()["code"]) == (
        404,
        "stats.test_not_found",
    )


# ------------------------------------------------------------------ run


def test_an_anonymous_run_matches_the_python_api():
    # Arrange
    expected = run_test("ttest_ind", data=A, data2=B)["pvalue"]
    # Act
    response = post("tests/ttest_ind/run", {"data": A, "data2": B})
    # Assert
    assert response.json()["data"]["pvalue"] == expected


@pytest.mark.filterwarnings("ignore")
@pytest.mark.parametrize(
    "test, body",
    [
        ("ttest_rel", {"data": [2.0, 3.0, 4.0], "data2": [1.0, 2.0, 3.0]}),
        ("ttest_rel", {"data": [1.0, 2.0, 3.0], "data2": [1.0, 2.0, 3.0]}),
        ("ttest_ind", {"data": [1.0] * 3, "data2": [3.0] * 3}),
        ("ttest_welch", {"data": [1.0] * 3, "data2": [3.0] * 3}),
        ("ttest_1samp", {"data": [1.0] * 3}),
    ],
)
def test_data_without_spread_get_an_answer_without_a_p(test, body):
    # Arrange
    keys = ("statistic", "pvalue", "power")
    # Act
    data = post(f"tests/{test}/run", body).json().get("data", {})
    # Assert
    assert [data.get(k, "no answer") for k in keys] == [None, None, None]


def test_running_an_unknown_test_is_a_404():
    # Arrange
    # Act
    response = post("tests/os.system/run", {"data": A})
    # Assert
    assert response.json()["code"] == "stats.test_not_found"


def test_the_receipt_carries_hashes_not_the_values():
    # Arrange
    # Act
    response = post("tests/ttest_ind/run", {"data": A, "data2": B})
    # Assert
    assert "values" not in response.json()["data"]["provenance"]["inputs"]["data"]


def test_a_nan_literal_is_refused():
    # Arrange
    raw = '{"data": [1, 2, NaN], "data2": [1, 2, 3]}'
    # Act
    response = post("tests/ttest_ind/run", None, raw=raw)
    # Assert
    assert (response.status_code, response.json()["code"]) == (
        400,
        "stats.invalid_input",
    )


def test_an_infinity_literal_is_refused():
    # Arrange
    raw = '{"data": [1, 2, Infinity], "data2": [1, 2, 3]}'
    # Act
    response = post("tests/ttest_ind/run", None, raw=raw)
    # Assert
    assert response.json()["code"] == "stats.invalid_input"


def test_a_string_value_is_refused():
    # Arrange
    body = {"data": [1, "2", 3], "data2": B}
    # Act
    response = post("tests/ttest_ind/run", body)
    # Assert
    assert response.json()["code"] == "stats.invalid_input"


def test_a_boolean_value_is_refused():
    # Arrange
    body = {"data": [1, True, 3], "data2": B}
    # Act
    response = post("tests/ttest_ind/run", body)
    # Assert
    assert response.json()["code"] == "stats.invalid_input"


def test_a_nested_array_in_data_is_refused():
    # Arrange
    body = {"data": [[1, 2], [3, 4]], "data2": B}
    # Act
    response = post("tests/ttest_ind/run", body)
    # Assert
    assert response.json()["code"] == "stats.invalid_input"


def test_an_unknown_key_is_refused():
    # Arrange
    body = {"data": A, "data2": B, "__class__": "x"}
    # Act
    response = post("tests/ttest_ind/run", body)
    # Assert
    assert response.json()["code"] == "api.unknown_parameter"


def test_a_field_the_test_does_not_read_is_refused():
    # Arrange
    body = {"data": A, "data2": B, "popmean": 3}
    # Act
    response = post("tests/ttest_ind/run", body)
    # Assert
    assert response.json()["code"] == "stats.invalid_input"


def test_a_missing_second_sample_is_refused():
    # Arrange
    body = {"data": A}
    # Act
    response = post("tests/mannwhitneyu/run", body)
    # Assert
    assert response.json()["errors"][0]["field"] == "data2"


def test_an_unknown_alternative_is_refused():
    # Arrange
    body = {"data": A, "data2": B, "alternative": "sideways"}
    # Act
    response = post("tests/ttest_ind/run", body)
    # Assert
    assert response.json()["code"] == "api.invalid_parameter"


def test_the_alternative_reaches_the_test():
    # Arrange
    expected = run_test("ttest_ind", data=A, data2=B, alternative="less")["pvalue"]
    # Act
    response = post(
        "tests/ttest_ind/run", {"data": A, "data2": B, "alternative": "less"}
    )
    # Assert
    assert response.json()["data"]["pvalue"] == expected


def test_a_contingency_table_runs_from_groups():
    # Arrange
    table = [[10, 20], [30, 5]]
    # Act
    response = post("tests/chi2/run", {"groups": table})
    # Assert
    assert response.json()["data"]["pvalue"] == run_test("chi2", groups=table)["pvalue"]


def test_values_are_counted_across_every_field():
    # Arrange
    body = {"data": [0.0] * 50_001, "data2": [1.0] * 50_000}
    # Act
    response = post("tests/ttest_ind/run", body)
    # Assert
    assert (response.status_code, response.json()["code"]) == (
        413,
        "stats.too_many_values",
    )


def test_a_member_key_lifts_the_public_value_cap():
    # Arrange
    body = {"data": [float(i % 7) for i in range(50_001)], "data2": [1.5] * 50_000}
    # Act
    response = post("tests/ttest_ind/run", body, token=MEMBER)
    # Assert
    assert response.status_code == 200


def test_members_are_held_to_the_hard_cap():
    # Arrange
    body = {"data": [0] * 1_000_001, "data2": [1, 2]}
    # Act
    response = post("tests/ttest_ind/run", body, token=MEMBER)
    # Assert
    assert response.json()["code"] == "stats.too_many_values"


def test_inputs_that_do_not_fit_the_test_are_a_400():
    # Arrange
    body = {"groups": [[1, 2, 3], [4, 5]]}
    # Act
    response = post("tests/friedman/run", body)
    # Assert
    assert response.status_code == 400


# ------------------------------------------------------------------ recommend


def test_recommend_from_data_picks_welch():
    # Arrange
    body = {"groups": [A, B], "design": "independent"}
    # Act
    response = post("tests/recommend", body)
    # Assert
    assert response.json()["data"]["recommendation"]["primary"]["test_id"] == (
        "ttest_welch"
    )


def test_recommend_from_data_omits_per_value_plot_coordinates():
    # Arrange
    body = {"groups": [A, B]}
    # Act
    response = post("tests/recommend", body)
    # Assert
    assert '"qq"' not in json.dumps(response.json())


def test_recommend_from_a_design_lists_test_names():
    # Arrange
    body = {"n_groups": 2, "sample_sizes": [30, 32], "design": "between"}
    # Act
    response = post("tests/recommend", body)
    # Assert
    assert "brunner_munzel" in response.json()["data"]["recommendations"]


def test_recommend_refuses_both_forms_at_once():
    # Arrange
    body = {"groups": [A, B], "n_groups": 2}
    # Act
    response = post("tests/recommend", body)
    # Assert
    assert response.json()["code"] == "stats.invalid_input"


def test_recommend_refuses_a_mixed_design_for_data():
    # Arrange
    body = {"groups": [A, B], "design": "mixed"}
    # Act
    response = post("tests/recommend", body)
    # Assert
    assert response.json()["errors"][0]["field"] == "design"


def test_recommend_refuses_sizes_that_disagree_with_n_groups():
    # Arrange
    body = {"n_groups": 3, "sample_sizes": [10, 10]}
    # Act
    response = post("tests/recommend", body)
    # Assert
    assert response.json()["errors"][0]["field"] == "sample_sizes"


# ------------------------------------------------------------------ post-hoc

C = [7.1, 7.4, 6.9, 7.8, 7.5, 7.2]


def test_a_posthoc_test_is_in_the_catalogue():
    # Arrange
    # Act
    response = get("tests/posthoc_dunnett")
    # Assert
    assert response.json()["data"]["optional"] == ["group_names", "control_group"]


def test_a_posthoc_run_matches_the_python_api():
    # Arrange
    expected = posthoc_games_howell([A, B, C], return_as="list")[0]["pvalue"]
    # Act
    response = post("tests/posthoc_games_howell/run", {"groups": [A, B, C]})
    # Assert
    assert response.json()["data"]["comparisons"][0]["pvalue"] == expected


def test_every_posthoc_comparison_carries_an_apa_p():
    # Arrange
    body = {"groups": [A, B, C]}
    # Act
    response = post("tests/posthoc_tukey/run", body)
    # Assert
    assert all(c["p_apa"] for c in response.json()["data"]["comparisons"])


def test_dunnett_compares_against_the_named_control():
    # Arrange
    body = {"groups": [A, B, C], "group_names": ["a", "b", "c"], "control_group": 2}
    # Act
    response = post("tests/posthoc_dunnett/run", body)
    # Assert
    assert {c["control"] for c in response.json()["data"]["comparisons"]} == {"c"}


def test_control_group_is_refused_outside_dunnett():
    # Arrange
    body = {"groups": [A, B, C], "control_group": 1}
    # Act
    response = post("tests/posthoc_tukey/run", body)
    # Assert
    assert response.json()["code"] == "stats.invalid_input"


def test_a_control_group_out_of_range_is_refused():
    # Arrange
    body = {"groups": [A, B], "control_group": 2}
    # Act
    response = post("tests/posthoc_dunnett/run", body)
    # Assert
    assert response.json()["errors"][0]["field"] == "control_group"


def test_posthoc_refuses_duplicate_group_names():
    # Arrange
    body = {"groups": [A, B], "group_names": ["x", "x"]}
    # Act
    response = post("tests/posthoc_tukey/run", body)
    # Assert
    assert response.json()["errors"][0]["field"] == "group_names"


def test_posthoc_caps_the_number_of_groups():
    # Arrange
    body = {"groups": [[float(i), float(i) + 1.0] for i in range(51)]}
    # Act
    response = post("tests/posthoc_tukey/run", body)
    # Assert
    assert response.json()["errors"][0]["field"] == "groups"


# ------------------------------------------------- what the calculator page needs


def test_a_run_carries_apa_segments_with_italic_symbols():
    # Arrange
    body = {"data": A, "data2": B}
    # Act
    response = post("tests/ttest_ind/run", body)
    # Assert
    assert {"text": "t", "kind": "sym"} in response.json()["data"]["apa"]["segments"]


def test_recommend_lists_every_test_with_its_applicability():
    # Arrange
    from scitex_stats._recommend import CATALOG

    body = {"groups": [A, B]}
    # Act
    response = post("tests/recommend", body)
    # Assert
    listed = [t["test_id"] for t in response.json()["data"]["recommendation"]["applicability"]]
    assert listed == [spec.test_id for spec in CATALOG]


def test_recommend_explains_why_a_test_does_not_apply_to_one_group():
    # Arrange
    body = {"groups": [A], "design": "independent"}
    # Act
    response = post("tests/recommend", body)
    # Assert
    rows = response.json()["data"]["recommendation"]["applicability"]
    assert [r for r in rows if not r["applicable"] and r["reason_items"]]


def test_recommend_accepts_categorical_counts():
    # Arrange
    body = {"groups": [[12, 7, 14, 9], [8, 13, 6, 12]], "scale": "categorical"}
    # Act
    response = post("tests/recommend", body)
    # Assert
    rows = response.json()["data"]["recommendation"]["applicability"]
    assert any(r["applicable"] for r in rows)


def test_recommend_refuses_decimals_as_categorical_counts():
    # Arrange
    body = {"groups": [[5.1, 4.9, 5.6], [6.3, 6.8, 6.1]], "scale": "categorical"}
    # Act
    response = post("tests/recommend", body)
    # Assert
    assert "counts" in response.json()["detail"]


def test_include_qq_returns_the_qq_points_once():
    # Arrange
    body = {"groups": [A, B], "include_qq": True}
    # Act
    response = post("tests/recommend", body)
    # Assert
    assert json.dumps(response.json()).count('"qq"') == 1


def test_include_qq_points_sit_under_the_assumption_checks():
    # Arrange
    body = {"groups": [A, B], "include_qq": True}
    # Act
    response = post("tests/recommend", body)
    # Assert
    qq = response.json()["data"]["recommendation"]["assumption_checks"]["qq"]
    assert len(qq[0]["observed"]) == len(A)


def test_include_qq_is_capped():
    # Arrange
    body = {"groups": [[float(i % 13) for i in range(20_001)]], "include_qq": True}
    # Act
    response = post("tests/recommend", body, token=MEMBER)
    # Assert
    assert response.json()["limit"] == "max_qq_values"


# ------------------------------------------------- automatic post-hoc


def test_posthoc_auto_needs_the_omnibus_test():
    # Arrange
    # Act
    response = get("tests/posthoc_auto")
    # Assert
    assert response.json()["data"]["required"] == ["groups", "omnibus"]


def test_posthoc_auto_follows_kruskal_with_dunn():
    # Arrange
    body = {"groups": [A, B, C], "omnibus": "kruskal"}
    # Act
    response = post("tests/posthoc_auto/run", body)
    # Assert
    assert response.json()["data"]["method"] == "dunn"


def test_posthoc_auto_states_its_correction():
    # Arrange
    body = {"groups": [A, B, C], "omnibus": "kruskal"}
    # Act
    response = post("tests/posthoc_auto/run", body)
    # Assert
    assert response.json()["data"]["correction"] == "Holm"


def test_posthoc_auto_follows_anova_with_games_howell_unless_declared():
    # Arrange
    body = {"groups": [A, B, C], "omnibus": "anova"}
    # Act
    response = post("tests/posthoc_auto/run", body)
    # Assert
    assert response.json()["data"]["method"] == "games_howell"


def test_posthoc_auto_uses_tukey_when_equal_variances_are_declared():
    # Arrange
    body = {"groups": [A, B, C], "omnibus": "anova", "equal_variances": True}
    # Act
    response = post("tests/posthoc_auto/run", body)
    # Assert
    assert response.json()["data"]["method"] == "tukey"


def test_posthoc_auto_does_not_run_after_a_non_significant_test():
    # Arrange
    same = [5.1, 4.9, 5.6, 5.8, 6.0, 5.4]
    body = {"groups": [same, same[::-1], same[1:] + same[:1]], "omnibus": "anova"}
    # Act
    response = post("tests/posthoc_auto/run", body)
    # Assert
    assert response.json()["data"]["ran"] is False


@pytest.mark.parametrize(
    "omnibus, design, ran",
    [
        ("anova", "within", False),
        ("kruskal", "within", False),
        ("anova", "between", True),
        ("friedman", "within", True),
    ],
)
def test_posthoc_auto_compares_only_what_fits_the_design(omnibus, design, ran):
    # Arrange
    people = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0]
    groups = [[value + step for value in people] for step in (0, 10, 20)]
    body = {"groups": groups, "omnibus": omnibus, "design": design}
    # Act
    data = post("tests/posthoc_auto/run", body).json()["data"]
    # Assert
    assert (data["ran"], "The data are paired" in data["reason"]) == (ran, not ran)


def test_posthoc_auto_refuses_an_unknown_design():
    # Arrange
    body = {"groups": [A, B, C], "omnibus": "anova", "design": "crossed"}
    # Act
    response = post("tests/posthoc_auto/run", body)
    # Assert
    assert response.status_code == 400


def test_posthoc_auto_refuses_a_control_group():
    # Arrange
    body = {"groups": [A, B, C], "omnibus": "anova", "control_group": 0}
    # Act
    response = post("tests/posthoc_auto/run", body)
    # Assert
    assert response.json()["code"] == "stats.invalid_input"


def test_an_omnibus_field_is_refused_outside_posthoc_auto():
    # Arrange
    body = {"data": A, "data2": B, "omnibus": "anova"}
    # Act
    response = post("tests/ttest_ind/run", body)
    # Assert
    assert response.json()["code"] == "stats.invalid_input"


def test_posthoc_auto_caps_the_number_of_groups():
    # Arrange
    body = {"groups": [[float(i), float(i) + 1.0] for i in range(21)], "omnibus": "anova"}
    # Act
    response = post("tests/posthoc_auto/run", body)
    # Assert
    assert response.json()["errors"][0]["field"] == "groups"


ONE_SIDED_BODIES = {
    "ttest_1samp": {"data": A},
    "ks_1samp": {"data": A},
    "fisher": {"groups": [[8, 2], [1, 5]]},
}


@pytest.mark.parametrize("test_id", ONE_SIDED_BODIES)
def test_one_sided_request_reaches_every_test_that_has_it(test_id):
    # Arrange
    body = ONE_SIDED_BODIES[test_id]
    expected = run_test(test_id, alternative="greater", **body)["pvalue"]
    # Act
    response = post(f"tests/{test_id}/run", {**body, "alternative": "greater"})
    # Assert
    assert response.json()["data"]["pvalue"] == pytest.approx(expected)


@pytest.mark.parametrize("test_id", ["anova", "chi2", "shapiro"])
def test_one_sided_request_is_refused_by_a_test_without_it(test_id):
    # Arrange
    body = {"data": A} if test_id == "shapiro" else {"groups": [[8, 2, 4], [1, 5, 9]]}
    # Act
    response = post(f"tests/{test_id}/run", {**body, "alternative": "greater"})
    # Assert
    assert response.status_code == 400


# EOF
