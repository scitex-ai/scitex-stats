"""A tie counts one half in the probability of superiority.

Up to 1.3.0 ``prob_superiority`` counted a tie as "not greater", so that two identical
samples gave less than .5 and the value was too small whenever there were ties.
"""

import numpy as np
import pytest
from scipy import stats

from scitex_stats._utils import _effect_size as internal
from scitex_stats.effect_sizes import cliffs_delta, prob_superiority

BOTH = [prob_superiority, internal.prob_superiority]


@pytest.mark.parametrize("function", BOTH)
def test_identical_samples_give_one_half(function):
    # Arrange
    x = [1, 1, 2, 2, 3, 3, 2, 2]
    # Act
    value = function(x, x)
    # Assert: 1.3.0 gave .31
    assert value == 0.5


@pytest.mark.parametrize("seed", range(10))
def test_value_is_scipys_mann_whitney_u_over_the_number_of_pairs(seed):
    # Arrange
    rng = np.random.default_rng(seed)
    x, y = rng.integers(1, 6, 15), rng.integers(2, 6, 12)
    expected = stats.mannwhitneyu(x, y).statistic / (15 * 12)
    # Act
    value = prob_superiority(x, y)
    # Assert
    assert value == pytest.approx(expected)


def test_value_agrees_with_cliffs_delta_as_documented():
    # Arrange
    x, y = [1, 2, 3, 4, 5], [2, 3, 4, 5, 6]
    # Act
    value = prob_superiority(x, y)
    # Assert
    assert value == pytest.approx((1 + cliffs_delta(x, y)) / 2) == pytest.approx(0.32)
