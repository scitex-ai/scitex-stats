"""Effect sizes leave missing values out the way the design requires.

Up to 1.3.0 ``cohens_d(paired=True)`` dropped them per sample and so paired the wrong
values, and ``effect_size`` counted them in the group sizes (Hedges' g, the intervals) and
gave a Glass's delta of NaN labelled "large".
"""

import numpy as np
import pytest
from scipy import stats

from scitex_stats._utils import _effect_size as internal
from scitex_stats.effect_sizes import cohens_d, effect_size, interpret_cohens_d

NAN = float("nan")
G1, G2 = [1.0, 2.0, 3.0, 2.5], [2.0, 3.0, 5.0, 4.0]


@pytest.mark.parametrize("function", [cohens_d, internal.cohens_d])
def test_paired_smallest_case_of_the_audit(function):
    # Arrange: the complete pairs are (2, 2.5) and (3, 3); differences -.5 and 0
    x, y = np.array([NAN, 2, 3, 5]), np.array([1, 2.5, 3, NAN])
    # Act
    d = function(x, y, paired=True)
    # Assert: -.25 / sqrt(.125); 1.3.0 gave 1.53
    assert d == pytest.approx(-0.25 / np.sqrt(0.125))


@pytest.mark.parametrize("seed", range(10))
def test_paired_d_is_scipys_t_over_root_n_of_the_complete_pairs(seed):
    # Arrange
    rng = np.random.default_rng(seed)
    x, y = rng.normal(size=15), rng.normal(0.4, 1, size=15)
    x[rng.choice(15, 3, replace=False)] = NAN
    y[rng.choice(15, 3, replace=False)] = NAN
    t = stats.ttest_rel(x, y, nan_policy="omit")
    # Act
    d = cohens_d(x, y, paired=True)
    # Assert
    assert d == pytest.approx(t.statistic / np.sqrt(t.df + 1))


def test_paired_samples_of_different_length_are_refused():
    # Arrange: equal only after dropping the missing value
    x, y = np.array([1.0, 2, 3, NAN]), np.array([1.0, 2, 4])
    # Act
    call = lambda: cohens_d(x, y, paired=True)  # noqa: E731
    # Assert
    with pytest.raises(ValueError, match="same length"):
        call()


@pytest.mark.parametrize("measure", ["cohens_d", "hedges_g", "glass_delta", "cliffs_delta"])
def test_missing_values_change_nothing(measure):
    # Arrange
    expected = effect_size(G1, G2, measure)
    # Act
    result = effect_size([NAN, *G1, NAN, NAN], [*G2, NAN], measure)
    # Assert
    assert result == expected


def test_hedges_g_and_interval_by_the_formula():
    # Arrange: n = 4 and 4, not 7 and 4; Hedges & Olkin (1985), eq. 5.14
    d = (np.mean(G1) - np.mean(G2)) / np.sqrt((np.var(G1, ddof=1) + np.var(G2, ddof=1)) / 2)
    g = d * (1 - 3 / (4 * 8 - 9))
    half = 1.96 * np.sqrt(8 / 16 + g**2 / 16)
    # Act
    out = effect_size([NAN, *G1, NAN, NAN], G2, "hedges_g")
    # Assert
    assert (out["value"], out["ci_lower"], out["ci_upper"], out["group1_n"]) == (
        pytest.approx(g),
        pytest.approx(g - half),
        pytest.approx(g + half),
        4,
    )


def test_glass_delta_smallest_case_of_the_audit():
    # Arrange: 1.3.0 gave NaN and called it "large"
    expected = (2 - 3.5) / np.std([2, 3, 5, 4], ddof=1)
    # Act
    out = effect_size([1, 2, 3, NAN], [2, 3, 5, 4], "glass_delta")
    # Assert
    assert (out["value"], out["interpretation"]) == (pytest.approx(expected), "large")


@pytest.mark.parametrize("measure", ["cohens_d", "hedges_g", "glass_delta"])
def test_one_value_left_is_not_a_standard_deviation(measure):
    # Arrange
    group = [1.0, NAN, NAN]
    # Act
    call = lambda: effect_size(group, G2, measure)  # noqa: E731
    # Assert
    with pytest.raises(ValueError, match="at least 2"):
        call()


def test_a_d_that_is_not_a_number_has_no_size():
    # Arrange
    d = NAN
    # Act
    word = interpret_cohens_d(d)
    # Assert
    assert word == "undefined"
