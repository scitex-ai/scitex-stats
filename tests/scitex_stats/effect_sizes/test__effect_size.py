"""Tests for `scitex_stats.effect_size` (measure-dispatched effect size)."""

import numpy as np
import pytest

from scitex_stats.effect_sizes import cliffs_delta, cohens_d, effect_size

G1 = [5.1, 5.5, 6.0, 6.2, 6.8, 7.1]
G2 = [4.0, 4.4, 4.9, 5.0, 5.3, 5.6]


def test_cohens_d_value_matches_primitive():
    # Arrange
    expected = cohens_d(np.array(G1), np.array(G2))
    # Act
    result = effect_size(G1, G2, measure="cohens_d")
    # Assert
    assert result["value"] == pytest.approx(expected)


def test_hedges_g_is_smaller_than_d_for_small_samples():
    # Arrange
    d = effect_size(G1, G2, measure="cohens_d")["value"]
    # Act
    g = effect_size(G1, G2, measure="hedges_g")["value"]
    # Assert
    assert abs(g) < abs(d)


def test_cliffs_delta_matches_primitive_and_has_no_ci():
    # Arrange
    expected = cliffs_delta(np.array(G1), np.array(G2))
    # Act
    result = effect_size(G1, G2, measure="cliffs_delta")
    # Assert
    assert (result["value"], "ci_lower" in result) == (pytest.approx(expected), False)


def test_unknown_measure_raises():
    # Arrange
    measure = "bogus"
    # Act
    call = lambda: effect_size(G1, G2, measure=measure)  # noqa: E731
    # Assert
    with pytest.raises(ValueError, match="Unknown measure"):
        call()


#: Constant on paper; the last two leave rounding noise as a standard deviation.
CONSTANT = [([1.0] * 3, [2.0] * 3), ([0.1] * 3, [0.3] * 3), ([0.1] * 3, [0.1] * 3)]


@pytest.mark.parametrize("measure", ["cohens_d", "hedges_g", "glass_delta"])
@pytest.mark.parametrize("groups", CONSTANT, ids=str)
def test_constant_groups_have_no_standardized_difference(measure, groups):
    # Arrange
    empty = (None, None, None, "undefined")
    # Act
    result = effect_size(*groups, measure=measure)
    # Assert
    assert (result["value"], result["ci_lower"], result["ci_upper"], result["interpretation"]) == empty


def test_constant_groups_say_why_nothing_came_out():
    # Arrange
    groups = CONSTANT[1]
    # Act
    result = effect_size(*groups)
    # Assert
    assert "no spread" in result["undefined"]


def test_glass_delta_needs_the_spread_of_the_control_group_alone():
    # Arrange
    treated, control = [2.0, 2.0, 2.0], [0.0, 1.0, 2.0]
    # Act
    result = effect_size(treated, control, measure="glass_delta")
    # Assert
    assert result["value"] == 1.0


def test_one_group_with_spread_is_enough_for_cohens_d():
    # Arrange: pooled variance (0 + 1) / 2
    constant, varied = [0.1, 0.1, 0.1], [1.0, 2.0, 3.0]
    # Act
    result = effect_size(constant, varied)
    # Assert
    assert result["value"] == pytest.approx(-1.9 / 0.5**0.5)


@pytest.mark.parametrize("scale", [1e-12, 1.0, 1e12])
def test_a_small_real_spread_keeps_its_effect_size(scale):
    # Arrange
    x, y = np.array([1.0, 2.0, 3.0]) * scale, np.array([2.0, 3.0, 4.0]) * scale
    # Act
    result = effect_size(x, y)
    # Assert
    assert result["value"] == pytest.approx(-1.0)


@pytest.mark.parametrize("y", [[2.1, 2.2, 2.3], [1.1, 1.2, 1.3]], ids=["shifted", "equal"])
def test_pairs_with_one_difference_have_no_effect_size(y):
    # Arrange
    x = np.array([1.1, 1.2, 1.3])
    # Act
    d = cohens_d(x, np.array(y), paired=True)
    # Assert
    assert np.isnan(d)


def test_one_constant_sample_has_no_effect_size():
    # Arrange
    x = np.array([0.1, 0.1, 0.1])
    # Act
    d = cohens_d(x)
    # Assert
    assert np.isnan(d)
