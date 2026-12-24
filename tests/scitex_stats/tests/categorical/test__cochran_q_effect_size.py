"""Effect size of Cochran's Q, against a published formula, statsmodels and SciPy.

Up to 1.3.0 the effect size had a wrong denominator and was then cut off at 1, so that
it was nearly always too large. Q and p were right.
"""

import numpy as np
import pytest
from scipy import stats
from statsmodels.stats.contingency_tables import cochrans_q

from scitex_stats.tests.categorical import test_cochran_q as cochran_q

# W. J. Conover (1999), Practical Nonparametric Statistics, three sportsmen predicting the
# results of 12 games, as printed with Q = 2.8, df = 2, P = 0.2466 in the help of
# StatsDirect, https://www.statsdirect.com/help/nonparametric_methods/friedman.htm
SPORTSMEN = np.array(
    [
        [1, 1, 1],
        [1, 1, 1],
        [0, 1, 0],
        [1, 1, 0],
        [0, 0, 0],
        [1, 1, 1],
        [1, 1, 1],
        [1, 1, 0],
        [0, 0, 1],
        [0, 1, 0],
        [1, 1, 1],
        [1, 1, 1],
    ]
)
# S. Mangiafico, Summary and Analysis of Extension Program Evaluation in R, "Cochran's Q
# Test for Paired Nominal Data", https://rcompanion.org/handbook/H_07.html: four practices
# (rows) of 14 students, with RVAideMemoire::cochran.qtest's Q = 16.9535, df = 3,
# p-value = 0.0007225.
PRACTICES = np.array(
    [
        [1, 0, 1, 1, 0, 1, 1, 1, 0, 1, 1, 1, 1, 1],
        [1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0],
        [1, 0, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1],
        [1, 0, 0, 1, 1, 0, 0, 1, 1, 1, 1, 0, 1, 0],
    ]
).T


def _binary(seed):
    return (np.random.default_rng(seed).random((8, 4)) < [0.2, 0.4, 0.6, 0.7]) * 1


@pytest.mark.parametrize(
    "data, q, p", [(SPORTSMEN, 2.8, 0.2466), (PRACTICES, 16.9535, 0.0007225)]
)
def test_the_test_itself_is_that_of_the_published_examples(data, q, p):
    # Arrange
    decimals = {2.8: (5e-5, 5.1e-5), 16.9535: (5.1e-5, 5.1e-8)}[q]
    # Act
    res = cochran_q(data)
    # Assert
    assert (res["statistic"], res["pvalue"]) == (
        pytest.approx(q, abs=decimals[0]),
        pytest.approx(p, abs=decimals[1]),
    )


@pytest.mark.parametrize("data, q", [(SPORTSMEN, 2.8), (PRACTICES, 16.9535)])
def test_effect_size_of_the_published_examples(data, q):
    """No published example prints this effect size with its data: the published Q in
    the published formula of Serlin, Carr and Marascuilo, see below."""
    # Arrange
    n, k = data.shape
    # Act
    res = cochran_q(data)
    # Assert
    assert res["effect_size"] == pytest.approx(q / (n * (k - 1)), abs=2e-6)


@pytest.mark.parametrize("seed", range(20))
def test_effect_size_is_q_over_its_largest_value(seed):
    """Serlin, Carr and Marascuilo's Q / (b (k - 1)), as in the help of Dinno's
    cochranq for Stata, https://web.pdx.edu/~adinno/stata/cochranq.txt"""
    # Arrange
    data = _binary(seed)
    # Act
    res = cochran_q(data)
    # Assert
    assert res["effect_size"] == pytest.approx(
        cochrans_q(data).statistic / (8 * 3), rel=1e-9
    )


@pytest.mark.parametrize("seed", range(5))
def test_effect_size_is_kendalls_w_of_the_same_data(seed):
    # Arrange
    data = _binary(seed)
    chi2 = stats.friedmanchisquare(*data.T).statistic
    # Act
    res = cochran_q(data)
    # Assert
    assert res["effect_size"] == pytest.approx(chi2 / (8 * 3), rel=1e-9)


def test_effect_size_of_the_smallest_case():
    """The smallest case of the audit: the effect size was 1.0. Q = 9/2 by hand."""
    # Arrange
    data = np.array([[1, 0, 0], [1, 1, 0], [1, 0, 0], [1, 0, 1]])
    # Act
    res = cochran_q(data)
    # Assert
    assert res["effect_size"] == pytest.approx(4.5 / 8, rel=1e-12)
