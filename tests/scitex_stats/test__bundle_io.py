#!/usr/bin/env python3
# File: tests/scitex_stats/test__bundle_io.py

"""Tests for scitex_stats._bundle_io (stats ↔ SciTeX bundle I/O).

Mirrors ``src/scitex_stats/_bundle_io.py``. Two layers:

1. Integration (scitex-io present) — round-trips a run_test-shaped
   result dict through ``save_stats`` / ``load_stats`` and exercises
   ``test_result_to_stats`` directly. Skipped when scitex-io's bundle
   subpackage is unavailable.
2. Graceful degradation (scitex-io absent) — hides ``scitex_io`` from
   ``sys.modules`` (reversibly), reloads the module so its top-level
   bundle import fails, and asserts each public function raises the
   documented ImportError. No monkeypatch / mocker.

Each test covers exactly one observable contract.
"""

from __future__ import annotations

import importlib
import re
import sys

import pytest

# Integration layer requires scitex-io's bundle subpackage.
pytest.importorskip("scitex_io.bundle")

import scitex_stats  # noqa: E402
from scitex_stats import _bundle_io, posthoc  # noqa: E402


# ---------------------------------------------------------------------------
# Shared result-dict builders
# ---------------------------------------------------------------------------
def _flat_result():
    """A legacy flat-format run_test-shaped result dict."""
    return {
        "name": "control vs treatment",
        "method": "t-test",
        "statistic": 2.5,
        "statistic_name": "t",
        "p_value": 0.003,
        "df": 18,
        "effect_size": 1.21,
        "ci95": [0.5, 1.8],
    }


def _nested_result():
    """A new nested-format result dict (as produced by test functions)."""
    return {
        "name": "nested comparison",
        "method": {"name": "t-test", "variant": "independent"},
        "results": {
            "statistic": 2.5,
            "statistic_name": "t",
            "p_value": 0.01,
            "df": 18,
            "significant": True,
            "alpha": 0.05,
            "effect_size": {
                "name": "d",
                "value": -0.83,
                "ci_lower": -1.4,
                "ci_upper": -0.2,
            },
        },
    }


# ---------------------------------------------------------------------------
# test_result_to_stats — flat format
# ---------------------------------------------------------------------------
def test_flat_result_produces_single_analysis():
    # Arrange
    result = _flat_result()

    # Act
    stats = _bundle_io.test_result_to_stats(result)

    # Assert
    assert len(stats.analyses) == 1


def test_flat_result_preserves_method_name():
    # Arrange
    result = _flat_result()

    # Act
    ad = _bundle_io.test_result_to_stats(result).analyses[0].to_dict()

    # Assert
    assert ad["method"]["name"] == "t-test"


def test_flat_result_preserves_p_value():
    # Arrange
    result = _flat_result()

    # Act
    ad = _bundle_io.test_result_to_stats(result).analyses[0].to_dict()

    # Assert
    assert ad["results"]["p_value"] == 0.003


def test_flat_result_preserves_effect_size():
    # Arrange
    result = _flat_result()

    # Act
    ad = _bundle_io.test_result_to_stats(result).analyses[0].to_dict()

    # Assert
    assert ad["results"]["effect_size"]["value"] == 1.21


def test_flat_result_records_comparison_name():
    # Arrange
    result = _flat_result()

    # Act
    ad = _bundle_io.test_result_to_stats(result).analyses[0].to_dict()

    # Assert
    assert ad["inputs"]["comparison_name"] == "control vs treatment"


# ---------------------------------------------------------------------------
# test_result_to_stats — nested format
# ---------------------------------------------------------------------------
def test_nested_result_preserves_method_variant():
    # Arrange
    result = _nested_result()

    # Act
    ad = _bundle_io.test_result_to_stats(result).analyses[0].to_dict()

    # Assert
    assert ad["method"]["variant"] == "independent"


def test_nested_result_preserves_p_value():
    # Arrange
    result = _nested_result()

    # Act
    ad = _bundle_io.test_result_to_stats(result).analyses[0].to_dict()

    # Assert
    assert ad["results"]["p_value"] == 0.01


def test_nested_result_preserves_effect_size():
    # Arrange
    result = _nested_result()

    # Act
    ad = _bundle_io.test_result_to_stats(result).analyses[0].to_dict()

    # Assert
    assert ad["results"]["effect_size"]["value"] == -0.83


# ---------------------------------------------------------------------------
# test_result_to_stats — results of this package's own tests
# ---------------------------------------------------------------------------
_X = [4.1, 5.0, 4.6, 5.3, 4.8, 4.4, 5.1, 4.9]
_Y = [5.6, 6.1, 5.2, 6.4, 5.9, 5.5, 6.0, 5.7]


def _own_result():
    from scitex_stats.tests.parametric import test_ttest_ind

    return test_ttest_ind(_X, _Y)


def _stored(result):
    return _bundle_io.test_result_to_stats(result).analyses[0].to_dict()


def test_own_result_keeps_its_p_value():
    """It was stored as p = 1.0: only the key ``p_value`` was read, the tests say ``pvalue``."""
    # Arrange
    result = _own_result()

    # Act
    stored = _stored(result)

    # Assert
    assert stored["results"]["p_value"] == result["pvalue"]


def test_own_result_keeps_its_statistic():
    # Arrange
    result = _own_result()

    # Act
    stored = _stored(result)

    # Assert
    assert stored["results"]["statistic"] == result["statistic"]


def test_own_result_keeps_the_name_of_the_test():
    # Arrange
    result = _own_result()

    # Act
    stored = _stored(result)

    # Assert
    assert stored["method"]["name"] == result["test_method"]


def test_own_result_keeps_the_name_of_its_effect_size():
    # Arrange
    result = _own_result()

    # Act
    stored = _stored(result)

    # Assert
    assert stored["results"]["effect_size"]["name"] == result["effect_size_metric"]


def _corrected_result():
    """Below .05 alone, not after the correction for five tests."""
    from scitex_stats.correct import correct_bonferroni

    single = {"test_method": "t-test", "statistic": 2.2, "pvalue": 0.04}
    return correct_bonferroni([dict(single) for _ in range(5)])[0]


def test_corrected_result_is_judged_by_its_corrected_p_value():
    # Arrange
    result = _corrected_result()

    # Act
    stored = _stored(result)

    # Assert
    assert stored["results"]["significant"] is False


def test_corrected_result_gets_the_stars_of_its_corrected_p_value(tmp_path):
    # Arrange
    out = _bundle_io.save_stats([_corrected_result()], tmp_path / "corrected")

    # Act
    [loaded] = _bundle_io.load_stats(out)["comparisons"]

    # Assert
    assert (loaded["formatted"], loaded["pvalue_adjusted"]) == ("ns", 0.2)


@pytest.mark.parametrize("key", ["statistic", "p_value"])
@pytest.mark.parametrize("value", [None, float("nan")])
def test_a_number_the_test_did_not_give_is_not_made_up(key, value):
    # Arrange
    result = {**_flat_result(), key: value}

    # Act
    stored = _stored(result)

    # Assert
    assert stored["results"][key] is None


def _saved(tmp_path, **changed):
    return _bundle_io.save_stats([{**_flat_result(), **changed}], tmp_path / "saved")


def test_numbers_an_older_version_made_up_are_named_on_loading(tmp_path):
    # Arrange
    out = _saved(tmp_path, p_value=1.0, statistic=0.0, statistic_name="")

    # Act
    # Assert
    with pytest.warns(UserWarning, match="1 of 1 results have p = 1.0"):
        _bundle_io.load_stats(out)


def test_a_true_p_value_of_one_loads_without_a_warning(tmp_path, recwarn):
    # Arrange
    out = _saved(tmp_path, p_value=1.0, statistic=0.0, statistic_name="t")

    # Act
    _bundle_io.load_stats(out)

    # Assert
    assert [
        w for w in recwarn if "made" in str(w.message) or "p = 1.0" in str(w.message)
    ] == []


def _loaded(tmp_path, result):
    """The one comparison that comes back after saving *result*."""
    out = _bundle_io.save_stats([result], tmp_path / "again.stats")
    [comparison] = _bundle_io.load_stats(out)["comparisons"]
    return comparison


_GROUPS = [[1.0, 2.0, 3.0, 5.0], [2.0, 4.0, 5.0, 7.0], [6.0, 7.0, 9.0, 9.5]]
_NAMES = ["A", "B", "C"]


@pytest.mark.parametrize(
    "stored",
    [
        {"statistic": 2.5, "statistic_name": ""},
        {"statistic": 2.5, "statistic_name": "t"},
        {"statistic": 4.0, "statistic_name": "F"},
        {"statistic": -0.6, "statistic_name": "r"},
    ],
    ids=["no name", "t", "F", "r"],
)
def test_a_p_value_of_one_beside_a_statistic_that_cannot_give_it_is_named(
    tmp_path, stored
):
    # Arrange
    out = _saved(tmp_path, p_value=1.0, **stored)
    # Act
    load = _bundle_io.load_stats
    # Assert
    with pytest.warns(UserWarning, match="1 of 1 results have p = 1.0"):
        load(out)


@pytest.mark.parametrize(
    "result",
    [
        {"statistic": 12.5, "statistic_name": "U", "p_value": 1.0},
        {"statistic": 0.2, "statistic_name": "F", "p_value": 1.0},
        {
            "statistic": -40.0,
            "stat_symbol": "t",
            "pvalue": 1.0,
            "alternative": "greater",
        },
        {"p_value": 1.0},
    ],
    ids=["U", "small F", "one-sided t", "no statistic"],
)
def test_a_p_value_of_one_that_can_be_true_gives_no_warning(tmp_path, recwarn, result):
    # Arrange
    out = _bundle_io.save_stats([result], tmp_path / "true.stats")
    # Act
    _bundle_io.load_stats(out)
    # Assert
    assert [w for w in recwarn if "p = 1.0" in str(w.message)] == []


def test_the_statistic_comes_back_with_its_name(tmp_path):
    # Arrange
    result = scitex_stats.test_ttest_ind(_GROUPS[0], _GROUPS[1])
    # Act
    loaded = _loaded(tmp_path, result)
    # Assert
    assert (loaded["statistic"], loaded["statistic_name"], loaded["df"]) == (
        pytest.approx(result["statistic"]),
        "t",
        6,
    )


def test_an_anova_comes_back_with_both_degrees_of_freedom(tmp_path):
    # Arrange
    result = scitex_stats.test_anova(_GROUPS)
    # Act
    loaded = _loaded(tmp_path, result)
    # Assert
    assert (loaded["df1"], loaded["df2"], loaded["df"]) == (2, 9, None)


def test_a_pearson_correlation_comes_back_with_its_interval(tmp_path):
    # Arrange
    result = scitex_stats.test_pearson(_GROUPS[0], _GROUPS[1])
    # Act
    loaded = _loaded(tmp_path, result)
    # Assert
    assert loaded["ci95"] == pytest.approx([result["ci_lower"], result["ci_upper"]])


@pytest.mark.parametrize(
    "pair, key, name, groups",
    [
        (
            lambda: posthoc.posthoc_tukey(_GROUPS, _NAMES, return_as="dict"),
            "q_statistic",
            "q",
            ["A", "B"],
        ),
        (
            lambda: posthoc.posthoc_games_howell(_GROUPS, _NAMES, return_as="dict"),
            "t_statistic",
            "t",
            ["A", "B"],
        ),
        (
            lambda: posthoc.posthoc_dunnett(
                _GROUPS[0], _GROUPS[1:], ["B", "C"], control_name="A", return_as="dict"
            ),
            "t_statistic",
            "t",
            ["B", "A"],
        ),
    ],
    ids=["tukey", "games-howell", "dunnett"],
)
def test_a_post_hoc_pair_comes_back_with_its_groups_and_statistic(
    tmp_path, pair, key, name, groups
):
    # Arrange
    first = pair()[0]
    # Act
    loaded = _loaded(tmp_path, first)
    # Assert
    assert (
        loaded["groups"],
        loaded["name"],
        loaded["statistic_name"],
        loaded["statistic"],
    ) == (
        groups,
        " vs ".join(groups),
        name,
        pytest.approx(first[key]),
    )


@pytest.mark.parametrize(
    "method, groups", [("tukey", ["A", "B"]), ("dunnett", ["B", "A"])]
)
def test_a_pair_of_posthoc_test_comes_back_with_its_groups(tmp_path, method, groups):
    # Arrange
    first = posthoc.posthoc_test(_GROUPS, _NAMES, method=method)["comparisons"][0]
    # Act
    loaded = _loaded(tmp_path, first)
    # Assert
    assert loaded["groups"] == groups


def test_a_pair_of_run_posthoc_comes_back_with_its_p_value_and_interval(tmp_path):
    # Arrange
    first = posthoc.run_posthoc(_GROUPS, "kruskal", group_names=_NAMES)["comparisons"][
        0
    ]
    # Act
    loaded = _loaded(tmp_path, first)
    # Assert
    assert (loaded["p_value"], loaded["ci95"]) == (
        pytest.approx(first["p_unadjusted"]),
        [first["effect_ci_lower"], first["effect_ci_upper"]],
    )


@pytest.mark.parametrize(
    "pair",
    [
        lambda: posthoc.posthoc_tukey(_GROUPS, _NAMES, alpha=0.01, return_as="dict"),
        lambda: posthoc.posthoc_games_howell(
            _GROUPS, _NAMES, alpha=0.01, return_as="dict"
        ),
        lambda: posthoc.posthoc_dunnett(
            _GROUPS[0], _GROUPS[1:], ["B", "C"], alpha=0.01, return_as="dict"
        ),
    ],
    ids=["tukey", "games-howell", "dunnett"],
)
def test_the_interval_of_a_difference_comes_back_with_its_level(tmp_path, pair):
    # Arrange
    first = pair()[0]
    # Act
    loaded = _loaded(tmp_path, first)
    # Assert
    assert (loaded["mean_diff_ci"], loaded["mean_diff_ci_level"]) == (
        [first["ci_lower"], first["ci_upper"]],
        0.99,
    )


def test_the_interval_of_a_difference_of_run_posthoc_comes_back(tmp_path):
    # Arrange
    first = posthoc.run_posthoc(_GROUPS, "anova", group_names=_NAMES)["comparisons"][0]
    # Act
    loaded = _loaded(tmp_path, first)
    # Assert
    assert (loaded["mean_diff_ci"], loaded["mean_diff_ci_level"]) == (
        [first["mean_diff_ci_lower"], first["mean_diff_ci_upper"]],
        first["ci_level"],
    )


def test_an_open_end_of_a_one_sided_interval_comes_back(tmp_path):
    # Arrange
    first = posthoc.posthoc_dunnett(
        _GROUPS[0], _GROUPS[1:], ["B", "C"], alternative="greater", return_as="dict"
    )[0]
    # Act
    loaded = _loaded(tmp_path, first)
    # Assert
    assert loaded["mean_diff_ci"] == [first["ci_lower"], "inf"]


def test_the_interval_of_a_correlation_is_not_given_to_a_difference(tmp_path):
    # Arrange
    result = {**_own_result(), "ci_lower": 0.1, "ci_upper": 0.9}
    # Act
    loaded = _loaded(tmp_path, result)
    # Assert
    assert loaded["mean_diff_ci"] is None


def test_the_sample_sizes_come_back_under_their_names(tmp_path):
    # Arrange
    result = scitex_stats.run_test("ttest_ind", data=[1, 2, 3, 5], data2=[4, 6, 7])
    # Act
    loaded = _loaded(tmp_path, result)
    # Assert
    assert loaded["sample_sizes"] == {"n_x": 4, "n_y": 3}


def test_the_sample_sizes_of_several_groups_come_back(tmp_path):
    # Arrange
    result = scitex_stats.run_test(
        "anova", groups=[[1, 2, 3, 5], [4, 6, 7], [5, 9, 8, 7, 6]]
    )
    # Act
    loaded = _loaded(tmp_path, result)
    # Assert
    assert loaded["sample_sizes"] == {"n_samples": [4, 3, 5], "n_total": 12}


def test_a_result_without_sample_sizes_has_none(tmp_path):
    # Arrange
    result = {"name": "A vs B", "method": "t-test", "p_value": 0.02}
    # Act
    loaded = _loaded(tmp_path, result)
    # Assert
    assert loaded["sample_sizes"] is None


def test_the_effect_size_comes_back_with_its_name(tmp_path):
    # Arrange
    result = _own_result()
    # Act
    loaded = _loaded(tmp_path, result)
    # Assert
    assert loaded["effect_size_name"] == result["effect_size_metric"]


def test_a_missing_verdict_is_not_read_as_significant():
    # Arrange
    result = {**_flat_result(), "p_value": None, "rejected": float("nan")}

    # Act
    stored = _stored(result)

    # Assert
    assert "significant" not in stored["results"]


def test_a_result_without_a_p_value_comes_back_without_stars(tmp_path):
    # Arrange
    result = {**_flat_result(), "p_value": None}
    out = _bundle_io.save_stats([result], tmp_path / "no-p")

    # Act
    [loaded] = _bundle_io.load_stats(out)["comparisons"]

    # Assert
    assert (loaded["p_value"], loaded["formatted"], loaded["significant"]) == (
        None,
        "",
        None,
    )


# ---------------------------------------------------------------------------
# save_stats / load_stats round-trip
# ---------------------------------------------------------------------------
@pytest.fixture
def round_tripped(tmp_path):
    """Save a single flat result then load it back."""
    out = _bundle_io.save_stats([_flat_result()], tmp_path / "mystats")
    loaded = _bundle_io.load_stats(out)
    return out, loaded


def test_one_result_is_saved_without_a_list_around_it(tmp_path):
    # Arrange
    path = tmp_path / "one.zip"
    # Act
    _bundle_io.save_stats(_own_result(), path)
    # Assert
    assert len(_bundle_io.load_stats(path)["comparisons"]) == 1


@pytest.mark.parametrize(
    "not_results",
    ["t = 2.5, p = 0.01", ["t = 2.5"], {"comparisons": [], "metadata": {}}],
    ids=["text", "list of text", "what load_stats returned"],
)
def test_what_is_no_result_is_refused(tmp_path, not_results):
    # Arrange
    path = tmp_path / "refused.zip"
    # Act
    # Assert
    with pytest.raises(TypeError, match="a list of results"):
        _bundle_io.save_stats(not_results, path)


def test_a_refused_save_writes_nothing(tmp_path):
    # Arrange
    path = tmp_path / "refused.zip"
    # Act
    try:
        _bundle_io.save_stats("t = 2.5", path)
    except TypeError:
        pass
    # Assert
    assert not path.exists()


def test_save_stats_creates_bundle_on_disk(round_tripped):
    # Arrange
    out, _ = round_tripped

    # Act
    exists = out.exists()

    # Assert
    assert exists


def test_round_trip_recovers_single_comparison(round_tripped):
    # Arrange
    _, loaded = round_tripped

    # Act
    n = len(loaded["comparisons"])

    # Assert
    assert n == 1


def test_round_trip_recovers_comparison_name(round_tripped):
    # Arrange
    _, loaded = round_tripped

    # Act
    name = loaded["comparisons"][0]["name"]

    # Assert
    assert name == "control vs treatment"


def test_round_trip_recovers_method(round_tripped):
    # Arrange
    _, loaded = round_tripped

    # Act
    method = loaded["comparisons"][0]["method"]

    # Assert
    assert method == "t-test"


def test_round_trip_recovers_the_test_alternative(tmp_path):
    # Arrange
    result = scitex_stats.run_test(
        "ttest_welch", [1, 2, 3, 4], [2, 3, 4, 5], alternative="less"
    )
    out = _bundle_io.save_stats([result], tmp_path / "direction.stats")
    # Act
    loaded = _bundle_io.load_stats(out)["comparisons"][0]
    # Assert
    assert loaded["alternative"] == "less"


def test_reexport_preserves_the_canonical_comparison_id(tmp_path):
    # Arrange
    stats = _bundle_io.test_result_to_stats(_flat_result())
    expected_id = stats.analyses[0].result_id
    path = _bundle_io.save_stats(stats, tmp_path / "first.stats")
    # Act
    comparisons = _bundle_io.load_stats(path)["comparisons"]
    copy = _bundle_io.save_stats(comparisons, tmp_path / "second.stats", as_zip=True)
    identity = _bundle_io.load_stats(copy)["comparisons"][0]
    # Assert
    assert identity["result_id"] == expected_id


@pytest.mark.parametrize("parameters", [{}, ["legacy"]])
def test_loading_older_bundles_keeps_unrecorded_identity_and_direction_unknown(
    tmp_path,
    parameters,
):
    # Arrange
    stats = _bundle_io.test_result_to_stats(_flat_result())
    stats.analyses[0].result_id = ""
    stats.analyses[0].method.parameters = parameters
    out = _bundle_io.save_stats(stats, tmp_path / "legacy.stats")
    # Act
    [loaded] = _bundle_io.load_stats(out)["comparisons"]
    # Assert
    assert (loaded["result_id"], loaded["alternative"]) == (None, None)


def test_bundle_reexport_preserves_only_the_provenance_fingerprints(tmp_path):
    # Arrange
    result = scitex_stats.run_test(
        "ttest_welch", [1, 2, 3, 4], [2, 3, 4, 5], embed_inputs=True
    )
    receipt = result["provenance"]
    embedded = any("values" in item for item in receipt["inputs"].values())
    expected = {
        key: receipt[key] for key in ("input_sha256", "receipt_sha256", "result_sha256")
    }
    canonical = _bundle_io.test_result_to_stats(result)
    path = _bundle_io.save_stats(canonical, tmp_path / "source.stats")
    # Act
    first = _bundle_io.load_stats(path)["comparisons"]
    exported = _bundle_io.save_stats(
        first, tmp_path / "reexport.stats.zip", as_zip=True
    )
    [loaded] = _bundle_io.load_stats(exported)["comparisons"]
    # Assert
    assert (embedded, canonical.analyses[0].inputs, loaded["provenance_ref"]) == (
        True,
        {
            "comparison_name": "comparison",
            "provenance_ref": expected,
            "sample_sizes": {"n_x": 4, "n_y": 4},
        },
        expected,
    )


def test_bundle_does_not_copy_invalid_receipt_fingerprints(tmp_path):
    # Arrange
    result = {**_flat_result(), "provenance": {"input_sha256": [1, 2, 3]}}
    path = _bundle_io.save_stats([result], tmp_path / "invalid.stats")
    # Act
    [loaded] = _bundle_io.load_stats(path)["comparisons"]
    # Assert
    assert loaded["provenance_ref"] is None


def test_bundle_filters_nested_fingerprints_when_the_full_receipt_is_invalid():
    # Arrange
    digest = "a" * 64
    result = {
        **_flat_result(),
        "provenance": {"input_sha256": "invalid"},
        "inputs": {"provenance_ref": {"input_sha256": digest, "values": [1, 2, 3]}},
    }
    # Act
    inputs = _bundle_io.test_result_to_stats(result).analyses[0].inputs
    # Assert
    assert inputs["provenance_ref"] == {"input_sha256": digest}


def test_round_trip_recovers_p_value(round_tripped):
    # Arrange
    _, loaded = round_tripped

    # Act
    p_value = loaded["comparisons"][0]["p_value"]

    # Assert
    assert p_value == 0.003


def test_round_trip_recovers_effect_size(round_tripped):
    # Arrange
    _, loaded = round_tripped

    # Act
    es = loaded["comparisons"][0]["effect_size"]

    # Assert
    assert es == 1.21


def test_round_trip_recovers_ci95(round_tripped):
    # Arrange
    _, loaded = round_tripped

    # Act
    ci = loaded["comparisons"][0]["ci95"]

    # Assert
    assert ci == [0.5, 1.8]


def test_round_trip_computes_significance_band(round_tripped):
    # Arrange: p=0.003 falls in the 0.001 <= p < 0.01 band ("**").
    _, loaded = round_tripped

    # Act
    formatted = loaded["comparisons"][0]["formatted"]

    # Assert
    assert formatted == "**"


def test_round_trip_returns_metadata_dict(round_tripped):
    # Arrange
    _, loaded = round_tripped

    # Act
    metadata = loaded["metadata"]

    # Assert
    assert isinstance(metadata, dict)


def test_save_multiple_comparisons_round_trips_all(tmp_path):
    # Arrange
    out = _bundle_io.save_stats([_flat_result(), _nested_result()], tmp_path / "multi")

    # Act
    names = {c["name"] for c in _bundle_io.load_stats(out)["comparisons"]}

    # Assert
    assert names == {"control vs treatment", "nested comparison"}


def test_save_as_zip_uses_zip_suffix(tmp_path):
    # Arrange
    out = _bundle_io.save_stats([_flat_result()], tmp_path / "zipped", as_zip=True)

    # Act
    suffix = out.suffix

    # Assert
    assert suffix == ".zip"


def test_save_as_zip_round_trips(tmp_path):
    # Arrange
    out = _bundle_io.save_stats([_flat_result()], tmp_path / "zipped2", as_zip=True)

    # Act
    n = len(_bundle_io.load_stats(out)["comparisons"])

    # Assert
    assert n == 1


# ---------------------------------------------------------------------------
# Public API exposure
# ---------------------------------------------------------------------------
def test_test_result_to_stats_reachable_from_package_root():
    # Arrange
    import scitex_stats

    # Act
    fn = getattr(scitex_stats, "test_result_to_stats", None)

    # Assert
    assert callable(fn)


def test_save_stats_reachable_from_package_root():
    # Arrange
    import scitex_stats

    # Act
    fn = getattr(scitex_stats, "save_stats", None)

    # Assert
    assert callable(fn)


def test_load_stats_reachable_from_package_root():
    # Arrange
    import scitex_stats

    # Act
    fn = getattr(scitex_stats, "load_stats", None)

    # Assert
    assert callable(fn)


def test_bundle_io_names_listed_in_dunder_all():
    # Arrange
    import scitex_stats

    names = {"test_result_to_stats", "save_stats", "load_stats"}

    # Act
    present = names.issubset(set(scitex_stats.__all__))

    # Assert
    assert present


# ---------------------------------------------------------------------------
# Graceful degradation (scitex-io absent)
# ---------------------------------------------------------------------------
_MSG = "scitex-io is required for stats bundle I/O; install scitex-stats[bundle]"


@pytest.fixture
def degraded_module():
    """Reload ``_bundle_io`` with ``scitex_io`` hidden, then restore.

    A ``None`` entry in ``sys.modules`` makes ``import scitex_io`` raise
    ImportError without touching the filesystem. Everything is restored in
    teardown so subsequent tests see the genuine bundle-backed module.
    """
    hidden = {
        name: sys.modules.get(name)
        for name in list(sys.modules)
        if name == "scitex_io" or name.startswith("scitex_io.")
    }
    hidden["scitex_stats._bundle_io"] = sys.modules.get("scitex_stats._bundle_io")
    try:
        for name in hidden:
            sys.modules.pop(name, None)
        sys.modules["scitex_io"] = None  # type: ignore[assignment]
        sys.modules["scitex_io.bundle"] = None  # type: ignore[assignment]
        yield importlib.import_module("scitex_stats._bundle_io")
    finally:
        for name in list(sys.modules):
            if name == "scitex_io" or name.startswith("scitex_io."):
                sys.modules.pop(name, None)
        sys.modules.pop("scitex_stats._bundle_io", None)
        for name, mod in hidden.items():
            if mod is not None:
                sys.modules[name] = mod
        importlib.import_module("scitex_stats._bundle_io")


def test_module_imports_cleanly_without_scitex_io(degraded_module):
    # Arrange
    module = degraded_module

    # Act
    available = module.BUNDLE_AVAILABLE

    # Assert
    assert available is False


def test_test_result_to_stats_raises_clear_importerror(degraded_module):
    # Arrange
    result = {"method": "t-test", "p_value": 0.5}

    # Act
    raises_ctx = pytest.raises(ImportError, match=re.escape(_MSG))

    # Assert
    with raises_ctx:
        degraded_module.test_result_to_stats(result)


def test_save_stats_raises_clear_importerror(degraded_module):
    # Arrange
    comparisons = [{"method": "t-test", "p_value": 0.5}]

    # Act
    raises_ctx = pytest.raises(ImportError, match=re.escape(_MSG))

    # Assert
    with raises_ctx:
        degraded_module.save_stats(comparisons, "x")


def test_load_stats_raises_clear_importerror(degraded_module):
    # Arrange
    path = "x"

    # Act
    raises_ctx = pytest.raises(ImportError, match=re.escape(_MSG))

    # Assert
    with raises_ctx:
        degraded_module.load_stats(path)


@pytest.mark.parametrize("key", ["difference", "mean_diff"])
def test_a_saved_pair_keeps_its_difference(tmp_path, key):
    # Arrange
    groups = [[1.0, 2.0, 3.0], [4.0, 5.5, 6.0], [7.0, 8.0, 9.5]]
    rows = posthoc.posthoc_test(groups, group_names=["A", "B", "C"])["comparisons"]
    # Act
    path = scitex_stats.save_stats(rows, tmp_path / "pairs.zip", as_zip=True)
    back = scitex_stats.load_stats(path)["comparisons"]
    # Assert
    assert [row[key] for row in back] == [row[key] for row in rows]


def test_a_difference_that_is_not_a_number_is_not_stored():
    # Arrange
    row = {"group1": "A", "group2": "B", "p_value": None, "mean_diff": float("nan")}
    # Act
    inputs = scitex_stats.test_result_to_stats(row).analyses[0].inputs
    # Assert
    assert "mean_diff" not in inputs


def test_a_saved_result_keeps_the_name_of_its_correction(tmp_path):
    # Arrange
    rows = scitex_stats.correct.correct_holm(
        [{**_flat_result(), "pvalue": p} for p in (0.003, 0.03)]
    )
    # Act
    path = scitex_stats.save_stats(rows, tmp_path / "holm.zip", as_zip=True)
    back = scitex_stats.load_stats(path)["comparisons"]
    # Assert
    assert [row["correction_method"] for row in back] == ["holm", "holm"]


@pytest.mark.parametrize(
    ("method", "name"),
    [
        ("tukey", "Tukey HSD"),
        ("games_howell", "Games-Howell"),
        ("dunn", "Dunn's test"),
        ("dunnett", "Dunnett's test"),
    ],
)
def test_a_saved_pair_keeps_the_name_of_its_test(tmp_path, method, name):
    # Arrange
    groups = [[1.0, 2.0, 3.0], [4.0, 5.5, 6.0], [7.0, 8.0, 9.5]]
    rows = posthoc.posthoc_test(groups, method=method)["comparisons"]
    # Act
    path = scitex_stats.save_stats(rows, tmp_path / "pairs.zip", as_zip=True)
    # Assert
    assert {row["method"] for row in scitex_stats.load_stats(path)["comparisons"]} == {name}


@pytest.mark.parametrize(
    "rows",
    [
        lambda a, b: posthoc.posthoc_tukey([a, b, b], ["A", "B", "C"], return_as="dict"),
        lambda a, b: posthoc.posthoc_games_howell([a, b, b], ["A", "B", "C"], return_as="dict"),
        lambda a, b: posthoc.posthoc_dunnett(b, [a], ["A"], control_name="B", return_as="dict"),
    ],
    ids=["tukey", "games_howell", "dunnett"],
)
def test_a_saved_row_of_a_single_function_says_its_direction(rows):
    # Arrange: A is lower than B, so A - B is below zero
    row = rows([1.0, 2.0, 3.0], [7.0, 8.0, 9.5])[0]
    # Act
    inputs = scitex_stats.test_result_to_stats(row).analyses[0].inputs
    # Assert
    assert (inputs["difference"], inputs["mean_diff"] < 0) == ("A - B", True)


# EOF
