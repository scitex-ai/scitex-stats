"""Valid boundary cases of the public MCP test registry."""

import json

import pytest
from scipy import stats
from scitex_stats import verify
from scitex_stats._mcp._handlers._run_test import run_test_sync


def test_unbounded_odds_ratio_has_a_json_representation():
    data = [[8, 2], [0, 9]]
    result = run_test_sync("fisher_exact", data)
    assert result["p_value"] == pytest.approx(stats.fisher_exact(data).pvalue)
    assert result["statistic"] == "Infinity"
    assert "infinite" in result["warning"].lower()
    saved = json.loads(json.dumps(result, allow_nan=False))
    assert verify(saved)["verified"]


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
def test_small_sample(name, observations, reference):
    result = run_test_sync(name, observations)
    expected = reference(*observations)
    assert result["p_value"] == pytest.approx(expected.pvalue)
    assert result["statistic"] == pytest.approx(expected.statistic)
    assert result["warning"]
    if name == "ttest_ind":
        assert result["power"] is None
    json.dumps(result, allow_nan=False)
    assert verify(result)["verified"]


@pytest.mark.parametrize("method", ["fdr", "holm"])
def test_missing_row_keeps_its_position_and_names_the_family(method):
    from scitex_stats.correct import correct_fdr, correct_holm

    func = correct_fdr if method == "fdr" else correct_holm
    rows = [{"pvalue": p} for p in [0.001, 0.02, 0.03, float("nan"), 0.04]]
    with pytest.warns(UserWarning, match="1 of 5") as seen:
        out = func(rows, verbose=False)
    assert len(seen) == 1
    assert all(row["n_tests"] == 4 for row in out)
    expected = 0.04 if method == "fdr" else 0.06
    assert [row["pvalue_adjusted"] for row in out] == pytest.approx(
        [0.004, expected, expected, float("nan"), expected], nan_ok=True
    )


def test_undefined_statistics_are_rejected():
    for name, values in (
        ("fisher_exact", [[0, 0], [1, 5]]),
        ("ttest_ind", [[1], [2]]),
        ("ttest_welch", [[3], [1, 2, 3, 4]]),
        ("brunner_munzel", [[1, 2, 3], [6, 7, 8]]),
    ):
        with pytest.raises(ValueError):
            run_test_sync(name, values)


@pytest.mark.parametrize("method", ["holm", "fdr"])
def test_missing_family_dataframe(method):
    import pandas as pd
    from scitex_stats.correct import correct_fdr, correct_holm

    table = pd.DataFrame({"pvalue": [0.03, float("nan"), 0.04]})
    func = correct_fdr if method == "fdr" else correct_holm
    with pytest.warns(UserWarning, match="1 of 3") as reported:
        out = func(table, verbose=False)
    assert len(reported) == 1
    assert out.n_tests.tolist() == [2, 2, 2]
    assert pd.isna(out.pvalue_adjusted.iloc[1])
