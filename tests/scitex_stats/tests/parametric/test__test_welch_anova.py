"""Welch's ANOVA against SciPy, its limits, and the way through run_test."""

import numpy as np
import pytest
from scipy import stats

import scitex_stats
from scitex_stats.tests import test_welch_anova as welch_anova

GROUPS = [[4.1, 5.0, 5.9, 4.6, 5.2], [6.0, 9.5, 3.1, 12.2, 7.7, 8.4], [6.9, 7.1, 7.0, 7.3]]


@pytest.mark.parametrize("k", [2, 3, 5])
def test_statistic_and_p_equal_scipy(k):
    # Arrange
    rng = np.random.default_rng(k)
    groups = [rng.normal(i, 1 + i, 6 + 3 * i) for i in range(k)]
    expected = stats.f_oneway(*groups, equal_var=False)
    # Act
    result = welch_anova(groups)
    # Assert
    assert (result["statistic"], result["pvalue"]) == pytest.approx((expected.statistic, expected.pvalue), rel=1e-10)


def test_two_groups_give_the_square_of_welchs_t():
    # Arrange
    t = stats.ttest_ind(GROUPS[0], GROUPS[1], equal_var=False)
    # Act
    result = welch_anova(GROUPS[:2])
    # Assert
    assert (result["statistic"], result["df_within"], result["pvalue"]) == pytest.approx((t.statistic**2, t.df, t.pvalue))


def test_missing_values_are_left_out():
    # Arrange
    with_gap = [GROUPS[0] + [np.nan], *GROUPS[1:]]
    # Act
    result = welch_anova(with_gap)
    # Assert
    assert result["pvalue"] == welch_anova(GROUPS)["pvalue"]


def test_a_constant_group_has_no_f_and_says_why():
    # Arrange
    groups = [[2, 2, 2], *GROUPS[1:]]
    # Act
    result = welch_anova(groups)
    # Assert
    assert (result["statistic"], result["pvalue"], "a group is constant" in result["undefined"]) == (None, None, True)


def test_a_group_of_one_value_is_refused():
    # Arrange
    groups = [[2.0], *GROUPS[1:]]
    # Act
    error = pytest.raises(ValueError, welch_anova, groups)
    # Assert
    assert "at least 2 values in every group" in str(error.value)


def test_the_apa_line_has_both_degrees_of_freedom():
    # Arrange
    from scitex_stats import apa_format

    result = scitex_stats.run_test("welch_anova", groups=GROUPS)
    # Act
    line = apa_format(result)["plain"]
    # Assert
    assert line.startswith(f"F(2, {result['df_within']:.2f}) = ")


def test_run_test_gives_the_repeated_measures_anova_of_the_conditions():
    # Arrange
    conditions = [[5.2, 4.8, 5.5, 4.9], [6.1, 5.9, 6.4, 5.7], [7.3, 6.7, 7.1, 6.9]]
    expected = scitex_stats.test_anova_rm(np.column_stack(conditions))
    # Act
    result = scitex_stats.run_test("anova_rm", groups=conditions)
    # Assert
    assert (result["pvalue"], result["df_error"]) == (expected["pvalue"], expected["df_error"])


def test_run_test_refuses_conditions_of_different_length():
    # Arrange
    conditions = [[1.0, 2.0, 3.0], [2.0, 3.0], [4.0, 5.0, 6.0]]
    # Act
    error = pytest.raises(ValueError, scitex_stats.run_test, "anova_rm", groups=conditions)
    # Assert
    assert str(error.value)


def test_every_test_recommended_first_can_be_run_by_name():
    # Arrange
    from scitex_stats._recommend._decide import DECISION_RULES

    # Act
    missing = {rule["primary"] for rule in DECISION_RULES} - set(scitex_stats.available_tests())
    # Assert
    assert missing == set()


# EOF
