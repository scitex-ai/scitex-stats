import json

import pytest

from scitex_stats import run_all_applicable, run_test
from scitex_stats.result_preview import comparison_artifact, preview_result


def _native_and_preview():
    data = {"A": [1, 8, 2, 7, 4, 9, 5, 10], "B": [4, 3, 9, 2, 6, 1, 14, 15]}
    native = run_all_applicable(data, "independent", scale="continuous")
    return native, preview_result(json.dumps(native))["comparisons"]["analysis"]


def test_preview_result_preserves_native_comparison_results():
    # Arrange
    native, preview = _native_and_preview()
    # Act
    shown = preview["results"]
    # Assert
    assert shown == json.loads(json.dumps(native["results"]))


def test_preview_result_preserves_the_native_normality_check():
    # Arrange
    native, preview = _native_and_preview()
    # Act
    shown = preview["checks"]["normality"]
    # Assert
    assert shown == native["recommendation"]["checks"]["normality"]


def test_preview_result_shows_more_than_one_test():
    # Arrange
    _, preview = _native_and_preview()
    # Act
    count = len(preview["results"])
    # Assert
    assert count > 1


def test_preview_result_reuses_the_native_publication_line():
    # Arrange
    native = run_test("chi2", groups=[[10, 20], [21, 11]])
    # Act
    preview = preview_result(json.dumps(native))["comparisons"]["result"]
    # Assert
    assert preview["results"][0]["apa"]["plain"] == native["apa"]["plain"]


def test_preview_result_recognizes_canonical_stats():
    # Arrange
    canonical = {"analyses": [{
        "result_id": "a", "method": {"name": "t-test"},
        "results": {"statistic": 2.1, "p_value": 0.04, "effect_size": {"name": "d", "value": 0.5}},
    }]}
    # Act
    preview = preview_result(json.dumps(canonical))["comparisons"]["analysis"]["results"][0]
    # Assert
    assert (preview["effect_size_metric"], preview["effect_size"]) == ("d", 0.5)


def test_preview_result_recognizes_comparison_artifacts():
    # Arrange
    bundle = comparison_artifact({"named": {"results": [{"test": "chi2", "effect_size": .3, "effect_size_metric": "V"}]}})
    # Act
    preview = preview_result(json.dumps(bundle))
    # Assert
    assert preview["comparisons"] == bundle["comparisons"]


def test_preview_result_leaves_other_json_alone():
    # Arrange
    other = '{"result": 1}'
    # Act
    preview = preview_result(other)
    # Assert
    assert preview is None


def test_comparison_artifact_rejects_a_result_without_effect_size():
    # Arrange
    from scitex_stats.reporting import IncompleteReportError

    comparisons = {"named": {"results": [{"test": "chi2", "p_value": .003}]}}
    # Act
    call = lambda: comparison_artifact(comparisons)  # noqa: E731
    # Assert
    with pytest.raises(IncompleteReportError, match="Effect size required for chi2"):
        call()
