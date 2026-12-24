"""Friedman's test with tied values, against R's printout, SciPy and pandas.

Up to 1.3.0 Kendall's W had no correction for ties, and data given as integers lost
their half ranks, so that W could exceed 1. The chi-square and p were right.
"""

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from scitex_stats.tests.nonparametric import test_friedman as friedman

# S. Mangiafico, Summary and Analysis of Extension Program Evaluation in R, "Friedman
# Test", https://rcompanion.org/handbook/F_10.html: scores by 8 raters (rows) of 5
# instructors, with the output of friedman.test and DescTools::KendallW(correct = TRUE).
SCORES = np.array(
    [
        [4, 8, 7, 6, 8],
        [5, 6, 5, 4, 7],
        [4, 8, 7, 5, 8],
        [6, 8, 8, 5, 8],
        [6, 8, 8, 6, 9],
        [6, 7, 9, 6, 9],
        [10, 10, 10, 5, 8],
        [6, 9, 9, 5, 10],
    ]
)


@pytest.mark.parametrize("dtype", [int, float])
def test_w_of_scores_with_ties_is_that_of_desctools(dtype):
    # Arrange
    data = SCORES.astype(dtype)
    # Act
    res = friedman(data)
    # Assert
    assert res["kendall_w"] == pytest.approx(0.7230903, abs=5.1e-8)


def test_the_test_itself_is_that_of_r():
    # Arrange
    chi2, p = 23.139, 0.0001188
    # Act
    res = friedman(SCORES)
    # Assert
    assert (res["statistic"], res["pvalue"]) == (
        pytest.approx(chi2, abs=5.1e-4),
        pytest.approx(p, abs=5.1e-8),
    )


def test_smallest_case_has_half_ranks_and_complete_agreement():
    """The smallest case of the audit: W was 1.33 and the mean ranks 1, 1, 3."""
    # Arrange
    data = np.array([[1, 1, 2]] * 3)
    # Act
    res = friedman(data)
    # Assert
    assert (res["mean_ranks"], res["kendall_w"]) == ([1.5, 1.5, 3.0], pytest.approx(1))


@pytest.mark.parametrize("seed", range(20))
def test_w_is_scipys_chi_square_over_its_largest_value(seed):
    # Arrange
    data = np.random.default_rng(seed).integers(1, 6, (9, 4))
    # Act
    res = friedman(data)
    # Assert
    assert res["effect_size"] == pytest.approx(
        stats.friedmanchisquare(*data.T).statistic / (9 * 3), rel=1e-9
    )


@pytest.mark.parametrize("seed", range(5))
def test_mean_ranks_of_integers_are_pandas_ranks(seed):
    # Arrange
    data = np.random.default_rng(seed).integers(1, 4, (6, 4))
    # Act
    res = friedman(data)
    # Assert
    assert res["mean_ranks"] == pytest.approx(
        list(pd.DataFrame(data).rank(axis=1).mean()), rel=1e-12
    )


def test_a_subject_with_a_missing_value_is_left_out_and_counted():
    # Arrange
    complete = np.array([[1.0, 2.5, 3.0], [2.0, 2.2, 1.0], [1.0, 4.0, 5.0], [0.5, 1.0, 2.0]])
    data = np.vstack([complete, [1.0, np.nan, 2.0]])
    expected = stats.friedmanchisquare(*complete.T).pvalue
    # Act
    result = friedman(data)
    # Assert
    assert (result["pvalue"], result["n_subjects"], result["n_dropped"]) == (
        pytest.approx(expected, rel=1e-12),
        4,
        1,
    )
