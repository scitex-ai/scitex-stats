"""Tests for test_brunner_munzel."""

import numpy as np
import pytest
from scipy import stats

from scitex_stats.tests.nonparametric import test_brunner_munzel as brunner_munzel

# Pain scores of Brunner & Munzel (2000), with the output of two R packages:
# lawstat::brunner.munzel.test, statistic 3.1375, df 17.683, p-value 0.005786,
# https://www.rdocumentation.org/packages/lawstat/versions/3.4/topics/brunner.munzel.test
# brunnermunzel::brunnermunzel.permutation.test, P(X<Y)+.5*P(X=Y) = 0.788961,
# https://rdrr.io/cran/brunnermunzel/man/brunnermunzel.permutation.test.html
Y = [1, 2, 1, 1, 1, 1, 1, 1, 1, 1, 2, 4, 1, 1]
N = [3, 3, 4, 3, 1, 2, 3, 1, 1, 5, 4]


def test_the_effect_size_with_ties_is_that_of_the_r_package():
    """Up to 1.3.0 ties counted against X."""
    # Arrange: R gives P(X<Y), the effect size here is P(X>Y).
    x, y = N, Y
    # Act
    result = brunner_munzel(x, y)
    # Assert
    assert result["effect_size"] == pytest.approx(0.788961, abs=5.1e-7)


def test_the_test_itself_is_that_of_the_r_package():
    # Arrange
    x, y = Y, N
    # Act
    result = brunner_munzel(x, y)
    # Assert
    assert [result["statistic"], result["df"], result["pvalue"]] == [
        pytest.approx(3.1375, abs=5.1e-5),
        pytest.approx(17.683, abs=5.1e-4),
        pytest.approx(0.005786, abs=5.1e-7),
    ]


def test_identical_samples_have_no_effect():
    """The smallest case of the audit: the effect size was .31, "medium"."""
    # Arrange
    x = [1, 1, 2, 2, 3, 3, 2, 2]
    # Act
    result = brunner_munzel(x, x)
    # Assert
    assert (result["effect_size"], result["effect_size_interpretation"]) == (
        0.5,
        "negligible",
    )


@pytest.mark.parametrize(
    ("alternative", "relation"), [("two-sided", "="), ("greater", "≤"), ("less", "≥")]
)
def test_null_hypothesis_matches_the_tie_adjusted_effect(alternative, relation):
    # Arrange
    x, y = np.array([1, 1, 2, 4, 4, 8]), np.array([1, 2, 3, 3, 7])
    differences = x[:, None] - y
    superiority = np.mean((differences > 0) + 0.5 * (differences == 0))
    # Act
    result = brunner_munzel(x, y, alternative=alternative, var_x="A", var_y="B")
    # Assert
    assert (result["H0"], result["effect_size"]) == (
        f"P(A > B) + ½ P(A = B) {relation} 0.5",
        pytest.approx(superiority),
    )


@pytest.mark.parametrize("seed", range(20))
def test_the_effect_size_is_scipys_u_over_the_number_of_pairs(seed):
    # Arrange
    rng = np.random.default_rng(seed)
    x, y = rng.integers(1, 6, 9), rng.integers(2, 7, 12)
    # Act
    result = brunner_munzel(x, y)
    # Assert
    assert result["effect_size"] == pytest.approx(
        stats.mannwhitneyu(x, y).statistic / (9 * 12), rel=1e-12
    )


def test_the_example_of_the_docstring_is_right():
    # Arrange
    x, y = np.array([1, 2, 3, 4, 5]), np.array([2, 3, 4, 5, 6])
    # Act
    result = brunner_munzel(x, y)
    # Assert
    assert [
        result[key] for key in ("pvalue", "effect_size", "effect_size_secondary")
    ] == pytest.approx([0.3494, 0.32, -0.36], abs=1e-4)
