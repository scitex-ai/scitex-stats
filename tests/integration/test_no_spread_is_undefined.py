"""Without any spread there is no statistic and no p-value: both are None.

[1.1, 2.1, ...] - [1, 2, ...] has a standard deviation of 2e-16 instead of 0. Up to
1.5.2 that rounding noise passed for spread, and the paired t-test answered
t = 9.2e14, p = 8.4e-60. The same data in whole numbers gave p = 0.0.
"""

import numpy as np
import pytest
from scipy import stats

import scitex_stats as ss
from scitex_stats._mcp._handlers._run_test import run_test_sync
from scitex_stats.posthoc import posthoc_dunnett, posthoc_games_howell, posthoc_test, posthoc_tukey, run_posthoc
from scitex_stats.tests import test_anova_rm as anova_rm
from scitex_stats.tests import test_ttest_1samp as ttest_1samp
from scitex_stats.tests import test_ttest_ind as ttest_ind
from scitex_stats.tests import test_ttest_rel as ttest_rel
from scitex_stats.tests import test_wilcoxon as wilcoxon

X = np.arange(1.0, 6.0)
NOISE = [[0.1] * 3, [0.3] * 3, [0.7] * 3]  # np.std([0.1] * 3) is 1.4e-17, not 0
WHOLE = [[1.0] * 3, [3.0] * 3, [7.0] * 3]
SAME = [[0.1] * 3, [0.1] * 3, [0.1] * 3]
CASES = {
    "paired, noise": ("ttest_rel", dict(data=X + 0.1, data2=X)),
    "paired, whole": ("ttest_rel", dict(data=X + 1, data2=X)),
    "paired, equal": ("ttest_rel", dict(data=X, data2=X)),
    "student, noise": ("ttest_ind", dict(data=NOISE[0], data2=NOISE[1])),
    "student, whole": ("ttest_ind", dict(data=WHOLE[0], data2=WHOLE[1])),
    "welch, noise": ("ttest_welch", dict(data=NOISE[0], data2=NOISE[1])),
    "welch, whole": ("ttest_welch", dict(data=WHOLE[0], data2=WHOLE[1])),
    "one sample, noise": ("ttest_1samp", dict(data=NOISE[0], popmean=0.3)),
    "one sample, whole": ("ttest_1samp", dict(data=WHOLE[0], popmean=3)),
    "anova, noise": ("anova", dict(groups=NOISE)),
    "anova, whole": ("anova", dict(groups=WHOLE)),
    "anova, equal": ("anova", dict(groups=SAME)),
}
pytestmark = pytest.mark.filterwarnings("ignore")


@pytest.mark.parametrize("json_safe", [True, False])
@pytest.mark.parametrize("test, data", CASES.values(), ids=CASES)
def test_a_test_without_spread_has_no_statistic_and_no_p(test, data, json_safe):
    # Arrange
    keys = ("statistic", "pvalue", "effect_size", "power", "stars", "significant")
    # Act
    result = ss.run_test(test, json_safe=json_safe, **data)
    # Assert
    assert [result.get(k) for k in keys] == [None, None, None, None, "", False]


@pytest.mark.parametrize("test, data", CASES.values(), ids=CASES)
def test_the_result_says_why_nothing_was_tested(test, data):
    # Arrange
    expected = "undefined"
    # Act
    notes = [r["value_plain"] for r in ss.run_test(test, **data)["apa"]["table"]]
    # Assert
    assert any(expected in note for note in notes)


@pytest.mark.parametrize("groups", [NOISE, WHOLE, SAME], ids=["noise", "whole", "equal"])
@pytest.mark.parametrize("equal_variances", [True, None], ids=["tukey", "games_howell"])
def test_run_posthoc_gives_neither_statistic_nor_p_nor_effect(groups, equal_variances):
    # Arrange
    keys = ("statistic", "p_adjusted", "effect_size", "mean_diff_ci_lower")
    # Act
    report = run_posthoc(groups, "anova", equal_variances=equal_variances)
    # Assert
    assert [[c[k] for k in keys] for c in report["comparisons"]] == [[None] * 4] * 3


@pytest.mark.parametrize("step", [0.1, 1.0])
def test_run_posthoc_after_repeated_measures_gives_neither(step):
    # Arrange
    groups = [X, X + step, X + 2 * step]
    # Act
    report = run_posthoc(groups, "anova_rm")
    # Assert
    assert [(c["statistic"], c["p_adjusted"], c["effect_size"]) for c in report["comparisons"]] == [(None,) * 3] * 3


@pytest.mark.parametrize("omnibus, groups", [("anova", NOISE), ("welch_anova", NOISE), ("anova_rm", [X, X + 0.1, X + 0.2])])
def test_the_omnibus_of_run_posthoc_has_neither(omnibus, groups):
    # Arrange
    keys = ("statistic", "pvalue", "significant")
    # Act
    found = run_posthoc(groups, omnibus)["omnibus"]
    # Assert
    assert [found[k] for k in keys] == [None, None, False]


def test_repeated_measures_anova_of_constant_differences_has_neither():
    # Arrange
    data = np.column_stack([X, X + 0.1, X + 0.2])  # was F = -4.3e13, p = 1.0
    # Act
    result = anova_rm(data)
    # Assert
    assert (result["statistic"], result["pvalue"]) == (None, None)


@pytest.mark.parametrize("groups", [NOISE, WHOLE], ids=["noise", "whole"])
def test_posthoc_tukey_gives_neither(groups):
    # Arrange
    keys = ("q_statistic", "pvalue", "ci_lower", "ci_upper", "significant")
    # Act
    rows = posthoc_tukey(groups, return_as="dict")
    # Assert
    assert [[r[k] for k in keys] for r in rows] == [[None] * 4 + [False]] * 3


@pytest.mark.parametrize("groups", [NOISE, WHOLE], ids=["noise", "whole"])
def test_posthoc_dunnett_gives_neither(groups):
    # Arrange
    keys = ("t_statistic", "pvalue", "ci_lower", "ci_upper", "significant")
    # Act
    rows = posthoc_dunnett(groups[0], groups[1:], return_as="dict")
    # Assert
    assert [[r[k] for k in keys] for r in rows] == [[None] * 4 + [False]] * 2


@pytest.mark.parametrize("groups", [NOISE, WHOLE], ids=["noise", "whole"])
def test_posthoc_games_howell_gives_neither(groups):
    # Arrange
    keys = ("t_statistic", "df", "pvalue", "ci_lower", "ci_upper", "significant")
    # Act
    rows = posthoc_games_howell(groups, return_as="dict")
    # Assert
    assert [[r[k] for k in keys] for r in rows] == [[None] * 5 + [False]] * 3


@pytest.mark.parametrize("method", ["tukey", "dunnett"])
def test_posthoc_test_says_why(method):
    # Arrange
    groups = NOISE
    # Act
    row = posthoc_test(groups, method=method)["comparisons"][0]
    # Assert
    assert (row["p_adj"], row["p_value"], "every group is constant" in row["undefined"]) == (None, None, True)


def test_a_missing_number_in_a_table_of_tukey_can_be_compared():
    # Arrange
    table = posthoc_tukey(NOISE)
    # Act
    below = table["pvalue"] < 0.05
    # Assert
    assert not below.any()


def test_posthoc_test_says_why_a_games_howell_pair_has_no_p():
    # Arrange
    groups = NOISE
    # Act
    row = posthoc_test(groups, method="games_howell")["comparisons"][0]
    # Assert
    assert (row["p_adj"], row["pstars"], "both groups are constant" in row["undefined"]) == (None, "", True)


@pytest.mark.parametrize(
    "call",
    [
        lambda: ttest_rel(X + 0.1, X, plot=True),
        lambda: ttest_ind(NOISE[0], NOISE[1], verbose=True),
        lambda: ttest_1samp(NOISE[0], popmean=0.3, plot=True),
        lambda: anova_rm(np.column_stack([X, X + 0.1, X + 0.2]), plot=True, verbose=True)[0],
    ],
    ids=["paired", "independent", "one sample", "repeated measures"],
)
def test_an_undefined_test_can_be_drawn_and_logged(call):
    # Arrange
    import matplotlib.pyplot as plt

    # Act
    result = call()
    plt.close("all")
    # Assert
    assert result["pvalue"] is None


def test_a_table_row_of_an_undefined_test_has_no_p():
    # Arrange
    x, y = X + 0.1, X
    # Act
    row = ttest_rel(x, y, return_as="dataframe").iloc[0]
    # Assert
    assert np.isnan(row["pvalue"])


@pytest.mark.parametrize("shift", [0.0, 1.0], ids=["equal", "constant difference"])
@pytest.mark.parametrize("test", ["ttest_paired", "ttest_ind", "ttest_1samp"])
def test_the_mcp_tool_answers_as_python_does(test, shift):
    # Arrange
    x = [1.0, 1.0, 1.0]
    data = [x] if test == "ttest_1samp" else [[v + shift for v in x], x]
    # Act
    result = run_test_sync(test, data)
    # Assert
    assert (result["statistic"], result["p_value"], result["power"]) == (None, None, None)


@pytest.mark.parametrize(
    "name, groups",
    [
        ("ttest_paired", [X + 0.1, X]),
        ("ttest_1samp", [[0.0] * 3]),
        ("ttest_welch", WHOLE[:2]),
        ("anova", WHOLE),
        ("anova_rm", WHOLE),
        ("anova_rm", [X, X + 1, X + 2]),
        ("welch_anova", SAME),
    ],
)
def test_mcp_keeps_the_reason_for_an_undefined_test(name, groups):
    # Arrange
    data = [list(sample) for sample in groups]
    # Act
    report = run_test_sync(name, data)
    # Assert
    assert (
        report["statistic"],
        report["p_value"],
        bool(report["undefined"]),
    ) == (None, None, True)


def test_mcp_wilcoxon_preserves_the_all_ties_result():
    # Arrange
    values = X.tolist()
    # Act
    result = run_test_sync("wilcoxon", [values, values])
    # Assert
    assert (result["statistic"], result["p_value"]) == (0, 1)


def test_a_group_of_one_value_beside_a_larger_one_is_still_tested():
    # Arrange: Student's test needs no variance of each group, only a pooled one
    x, y = [1.0], [1.0, 2.0, 3.0, 4.0, 5.0, 6.0]
    # Act
    result = ss.run_test("ttest_ind", data=x, data2=y)
    # Assert
    assert result["pvalue"] == pytest.approx(stats.ttest_ind(x, y).pvalue, rel=1e-12)


def test_a_small_but_real_spread_is_still_tested_as_scipy_does():
    # Arrange
    x = X + 0.1 + np.array([0, 1, -1, 2, 0]) * 1e-6
    # Act
    result = ttest_rel(x, X)
    # Assert
    assert result["pvalue"] == pytest.approx(stats.ttest_rel(x, X).pvalue, rel=1e-12)


def test_milliseconds_in_unix_seconds_are_a_real_spread():
    # Arrange
    times = 1.7e9 + np.array([0.0, 1.0, -1.0, 2.0, 0.5]) * 1e-3
    # Act
    result = ttest_1samp(times, popmean=1.7e9)
    # Assert
    assert result["pvalue"] == pytest.approx(stats.ttest_1samp(times, 1.7e9).pvalue, rel=1e-9)


# --- ranks: differences that are equal on paper are ties ---------------------------
STEPS = np.array([1, 1, -1, 1, 1, 1, 2])
BASE = np.arange(1, 8)


def test_wilcoxon_on_tenths_gives_the_p_of_scipy_on_whole_numbers():
    # Arrange
    x, y = (BASE + STEPS) / 10, BASE / 10
    # Act
    result = wilcoxon(x, y)
    # Assert
    assert result["pvalue"] == pytest.approx(stats.wilcoxon(STEPS).pvalue, rel=1e-12)


def test_pairwise_wilcoxon_on_tenths_gives_the_p_of_scipy_on_whole_numbers():
    # Arrange
    groups = [(BASE + STEPS) / 10, BASE / 10, BASE / 10 + 0.5]
    # Act
    report = run_posthoc(groups, "friedman", friedman_method="wilcoxon", when="always")
    # Assert
    assert report["comparisons"][0]["p_unadjusted"] == pytest.approx(stats.wilcoxon(STEPS).pvalue, rel=1e-12)


def test_pairwise_rank_biserial_on_tenths_is_that_of_whole_numbers():
    # Arrange: |d| = 1 six times (rank 3.5 each) and 2 once (rank 7); one of the six is
    # negative, so r = (5 * 3.5 + 7 - 3.5) / 28 = 0.75.
    groups = [(BASE + STEPS) / 10, BASE / 10, BASE / 10 + 0.5]
    # Act
    report = run_posthoc(groups, "friedman", friedman_method="wilcoxon", when="always")
    # Assert
    assert report["comparisons"][0]["effect_size"] == pytest.approx(0.75, rel=1e-12)
