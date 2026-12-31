"""Valid boundary cases of the public MCP test registry."""

import json
import warnings

import pytest
from scipy import stats
from scitex_stats import verify
from scitex_stats._mcp._handlers._run_test import run_test_sync

METHODS = ["fdr", "holm"]


def test_unbounded_odds_ratio_has_a_json_representation():
    # Arrange
    data = [[8, 2], [0, 9]]
    # Act
    result = run_test_sync("fisher_exact", data)
    saved = json.loads(json.dumps(result, allow_nan=False))
    # Assert
    assert (
        result["p_value"],
        result["statistic"],
        "infinite" in result["warning"].lower(),
        bool(verify(saved)["verified"]),
    ) == (pytest.approx(stats.fisher_exact(data).pvalue), "Infinity", True, True)


@pytest.mark.parametrize(
    "name,observations,reference",
    [
        ("ttest_ind", [[3.2], [1, 2, 3, 4, 9]], stats.ttest_ind),
        ("mannwhitneyu", [[3.2], [1, 2, 3, 4, 9]], stats.mannwhitneyu),
        ("kruskal", [[3.2], [1, 2, 3, 4, 9], [2, 5, 6]], stats.kruskal),
        ("levene", [[3.2], [1, 2, 3, 4, 9]], stats.levene),
        ("anova", [[3.2], [1, 2, 3, 4, 9], [2, 5, 6]], stats.f_oneway),
        ("ks_1samp", [[1.0]], lambda a: stats.ks_1samp(a, stats.norm.cdf)),
        ("ks_2samp", [[3.2], [1, 2, 3, 4, 9]], stats.ks_2samp),
        ("wilcoxon", [[1.0], [2.0]], stats.wilcoxon),
        ("kendall", [[1, 2], [3, 4]], stats.kendalltau),
        ("pearson", [[1, 2], [3, 4]], stats.pearsonr),
    ],
)
def test_small_sample_matches_scipy(name, observations, reference):
    # Arrange
    expected = reference(*observations)
    # Act
    result = run_test_sync(name, observations)
    json.dumps(result, allow_nan=False)
    # Assert
    assert (
        result["p_value"],
        result["statistic"],
        bool(result["warning"]),
        bool(verify(result)["verified"]),
    ) == (
        pytest.approx(expected.pvalue),
        pytest.approx(expected.statistic),
        True,
        True,
    )


def test_small_student_sample_has_no_power():
    # Arrange
    observations = [[3.2], [1, 2, 3, 4, 9]]
    # Act
    result = run_test_sync("ttest_ind", observations)
    # Assert
    assert result["power"] is None


def _corrector(method):
    from scitex_stats.correct import correct_fdr, correct_holm

    return correct_fdr if method == "fdr" else correct_holm


def _corrected(method, table):
    """The corrected family and the warnings it came with."""
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        out = _corrector(method)(table, verbose=False)
    return out, seen


def _rows():
    return [{"pvalue": p} for p in [0.001, 0.02, 0.03, float("nan"), 0.04]]


def _frame():
    import pandas as pd

    return pd.DataFrame({"pvalue": [0.03, float("nan"), 0.04]})


def _named(seen, family):
    """For each warning: is it a UserWarning that names the family?"""
    return [
        issubclass(w.category, UserWarning) and family in str(w.message) for w in seen
    ]


@pytest.mark.parametrize("method", METHODS)
def test_missing_row_warns_once_naming_family(method):
    # Arrange
    rows = _rows()
    # Act
    _, seen = _corrected(method, rows)
    # Assert
    assert _named(seen, "1 of 5") == [True]


@pytest.mark.parametrize("method", METHODS)
def test_missing_row_keeps_its_position(method):
    # Arrange
    adjusted = 0.04 if method == "fdr" else 0.06
    expected = [0.004, adjusted, adjusted, float("nan"), adjusted]
    # Act
    out, _ = _corrected(method, _rows())
    # Assert
    assert (
        [row["n_tests"] for row in out],
        [row["pvalue_adjusted"] for row in out],
    ) == ([4] * len(out), pytest.approx(expected, nan_ok=True))


@pytest.mark.parametrize(
    "name,values",
    [
        ("fisher_exact", [[0, 0], [1, 5]]),
        ("ttest_ind", [[1], [2]]),
        ("ttest_welch", [[3], [1, 2, 3, 4]]),
        ("brunner_munzel", [[1, 2, 3], [6, 7, 8]]),
    ],
)
def test_undefined_statistics_are_rejected(name, values):
    # Arrange
    observations = values
    # Act
    call = lambda: run_test_sync(name, observations)  # noqa: E731
    # Assert
    with pytest.raises(ValueError):
        call()


@pytest.mark.parametrize("method", METHODS)
def test_missing_family_dataframe_warns_once(method):
    # Arrange
    table = _frame()
    # Act
    _, seen = _corrected(method, table)
    # Assert
    assert _named(seen, "1 of 3") == [True]


@pytest.mark.parametrize("method", METHODS)
def test_missing_family_dataframe_keeps_the_gap(method):
    # Arrange
    import pandas as pd

    table = _frame()
    # Act
    out, _ = _corrected(method, table)
    # Assert
    assert (out.n_tests.tolist(), bool(pd.isna(out.pvalue_adjusted.iloc[1]))) == (
        [2, 2, 2],
        True,
    )
