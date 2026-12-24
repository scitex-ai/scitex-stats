"""Kendall's W with tied scores, against R's printout and SciPy's Friedman test.

Up to 1.3.0 neither W nor its chi-square was corrected for ties, so that both were too
small and p too large.
"""

import numpy as np
import pytest
from scipy import stats

from scitex_stats.tests.agreement import test_kendalls_w as kendalls_w

# S. Mangiafico, Summary and Analysis of Extension Program Evaluation in R, "Friedman
# Test", https://rcompanion.org/handbook/F_10.html: scores of 5 instructors (rows) by 8
# raters, with the output of DescTools::KendallW(correct = TRUE, test = TRUE).
SCORES = np.array(
    [
        [4, 5, 4, 6, 6, 6, 10, 6],
        [8, 6, 8, 8, 8, 7, 10, 9],
        [7, 5, 7, 8, 8, 9, 10, 9],
        [6, 4, 5, 5, 6, 6, 5, 5],
        [8, 7, 8, 8, 9, 9, 8, 10],
    ]
)


def test_w_with_ties_is_that_of_desctools():
    # Arrange
    expected = 0.7230903
    # Act
    out = kendalls_w(SCORES)
    # Assert
    assert out["W"] == pytest.approx(expected, abs=5.1e-8)


def test_chi_square_with_ties_is_that_of_desctools():
    # Arrange
    chi2, p = 23.139, 0.0001188
    # Act
    out = kendalls_w(SCORES)
    # Assert
    assert (out["chi2"], out["pvalue"]) == (
        pytest.approx(chi2, abs=5.1e-4),
        pytest.approx(p, abs=5.1e-8),
    )


def test_identical_raters_with_ties_agree_completely():
    """The smallest case of the audit: W was .8 and p .066."""
    # Arrange
    ratings = np.array([[1, 1, 1], [1, 1, 1], [2, 2, 2], [2, 2, 2]])
    # Act
    out = kendalls_w(ratings)
    # Assert
    assert (out["W"], out["pvalue"]) == (
        pytest.approx(1.0, abs=1e-12),
        pytest.approx(stats.chi2.sf(9, 3), rel=1e-9),
    )


@pytest.mark.parametrize("seed", range(20))
def test_ratings_on_a_five_point_scale_agree_with_scipys_friedman(seed):
    # Arrange
    ratings = np.random.default_rng(seed).integers(1, 6, (7, 4))
    chi2, pvalue = stats.friedmanchisquare(*ratings)
    # Act
    out = kendalls_w(ratings)
    # Assert
    assert [out["W"], out["chi2"], out["pvalue"]] == pytest.approx(
        [chi2 / (4 * 6), chi2, pvalue], rel=1e-9
    )


def test_without_ties_w_is_the_plain_formula():
    # Arrange
    ranks = np.array([[1, 2, 1], [2, 1, 3], [3, 4, 2], [4, 3, 4]])
    s = np.sum((ranks.sum(axis=1) - 7.5) ** 2)
    # Act
    out = kendalls_w(ranks)
    # Assert
    assert out["W"] == pytest.approx(12 * s / (9 * (64 - 4)), rel=1e-12)


def test_equal_scores_for_every_subject_are_no_agreement_to_measure():
    # Arrange
    ratings = np.full((4, 3), 2)
    # Act
    out = kendalls_w(ratings)
    # Assert
    assert (np.isnan(out["W"]), out["significant"], out["interpretation"]) == (
        True,
        False,
        "undefined",
    )
