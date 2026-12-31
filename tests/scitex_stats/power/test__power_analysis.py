"""Tests for `scitex_stats.power_analysis` (test-type-dispatched power)."""

import numpy as np
import pytest

from scitex_stats.power import power_analysis, power_ttest


def test_ttest_power_matches_primitive():
    # Arrange
    expected = power_ttest(effect_size=0.5, n1=64, n2=64, alpha=0.05, test_type="two-sample")
    # Act
    result = power_analysis("ttest", effect_size=0.5, n=64)
    # Assert
    assert result["power"] == pytest.approx(expected)


def test_ttest_without_n_computes_sample_size():
    # Arrange
    effect = 0.5
    # Act
    result = power_analysis("ttest", effect_size=effect, power=0.8)
    # Assert
    assert result["mode"] == "sample_size_calculation"


@pytest.mark.parametrize("test_type", ["anova", "correlation", "chi2"])
def test_other_test_types_compute_power_given_n(test_type):
    # Arrange
    kwargs = dict(effect_size=0.3, n=100)
    # Act
    result = power_analysis(test_type, **kwargs)
    # Assert
    assert 0.0 < result["power"] <= 1.0


def test_unknown_test_type_raises():
    # Arrange
    test_type = "bogus"
    # Act
    call = lambda: power_analysis(test_type, effect_size=0.5)  # noqa: E731
    # Assert
    with pytest.raises(ValueError, match="Unknown test_type"):
        call()


# ----- impossible input is refused at the door ----------------------------- #

ALL_TEST_TYPES = ["ttest", "anova", "correlation", "chi2"]


@pytest.mark.parametrize("test_type", ["ttest", "anova"])
@pytest.mark.parametrize("n", [-5, 0, 1, 10.7, float("nan"), float("inf")])
def test_group_size_that_is_no_whole_number_of_at_least_two_is_refused(test_type, n):
    # Arrange
    effect = 0.5
    # Act
    call = lambda: power_analysis(test_type, effect_size=effect, n=n)  # noqa: E731
    # Assert
    with pytest.raises(ValueError, match="n must be a whole number of at least 2, got"):
        call()


@pytest.mark.parametrize("n", [-5, 0, 10.7, float("nan")])
def test_chi2_total_that_is_no_whole_number_of_at_least_one_is_refused(n):
    # Arrange
    effect = 0.3
    # Act
    call = lambda: power_analysis("chi2", effect_size=effect, n=n)  # noqa: E731
    # Assert
    with pytest.raises(ValueError, match="n must be a whole number of at least 1, got"):
        call()


@pytest.mark.parametrize("n", [-5, 3, 10.7, float("nan")])
def test_correlation_size_that_is_no_whole_number_of_at_least_four_is_refused(n):
    # Arrange
    effect = 0.3
    # Act
    call = lambda: power_analysis("correlation", effect_size=effect, n=n)  # noqa: E731
    # Assert
    with pytest.raises(ValueError, match="n must be a whole number of at least 4, got"):
        call()


@pytest.mark.parametrize("test_type", ALL_TEST_TYPES)
@pytest.mark.parametrize("alpha", [5, 1, 0, -0.1, float("nan")])
def test_alpha_outside_zero_to_one_is_refused_when_power_is_asked(test_type, alpha):
    # Arrange
    kwargs = dict(effect_size=0.3, n=100, alpha=alpha)
    # Act
    call = lambda: power_analysis(test_type, **kwargs)  # noqa: E731
    # Assert
    with pytest.raises(ValueError, match="alpha must lie strictly between 0 and 1, got"):
        call()


@pytest.mark.parametrize("test_type", ALL_TEST_TYPES)
@pytest.mark.parametrize("alpha", [5, 1, 0, -0.1, float("nan")])
def test_alpha_outside_zero_to_one_is_refused_when_a_size_is_asked(test_type, alpha):
    # Arrange
    kwargs = dict(effect_size=0.3, power=0.8, alpha=alpha)
    # Act
    call = lambda: power_analysis(test_type, **kwargs)  # noqa: E731
    # Assert
    with pytest.raises(ValueError, match="alpha must lie strictly between 0 and 1, got"):
        call()


@pytest.mark.parametrize("test_type", ALL_TEST_TYPES)
@pytest.mark.parametrize("power", [0.01, 0.05])
def test_target_power_not_above_alpha_is_refused(test_type, power):
    # Arrange
    kwargs = dict(effect_size=0.05, power=power, alpha=0.05)
    # Act
    call = lambda: power_analysis(test_type, **kwargs)  # noqa: E731
    # Assert
    with pytest.raises(ValueError, match=r"power must lie above alpha \(0.05\) and below 1, got"):
        call()


@pytest.mark.parametrize("test_type", ["anova", "chi2"])
@pytest.mark.parametrize("n_groups", [1, 0, -3, 2.5])
@pytest.mark.parametrize("n", [20, None])
def test_fewer_than_two_groups_is_refused(test_type, n_groups, n):
    # Arrange
    kwargs = dict(effect_size=0.3, n=n, n_groups=n_groups)
    # Act
    call = lambda: power_analysis(test_type, **kwargs)  # noqa: E731
    # Assert
    with pytest.raises(ValueError, match="n_groups must be a whole number of at least 2, got"):
        call()


@pytest.mark.parametrize(
    "test_type, kwargs, key, expected",
    [
        ("ttest", dict(effect_size=0.5, n=64), "power", 0.8014595579222541),
        ("ttest", dict(effect_size=0.5, n=2), "power", 0.061507856556025094),
        ("ttest", dict(effect_size=0.5, power=0.8), "required_n1", 64),
        ("anova", dict(effect_size=0.25, n=2, n_groups=3), "power", 0.062240501274642604),
        ("correlation", dict(effect_size=0.3, power=0.8), "required_n", 85),
        ("chi2", dict(effect_size=0.3, n=1), "power", 0.06037259213268346),
    ],
)
def test_possible_input_is_answered_as_before(test_type, kwargs, key, expected):
    # Arrange
    call = lambda: power_analysis(test_type, **kwargs)  # noqa: E731
    # Act
    result = call()
    # Assert
    assert result[key] == expected


# ----- correlation: the needed n counts both tails -------------------------- #


@pytest.mark.parametrize("effect", [0.4, -0.4])
def test_correlation_power_at_small_alpha_retains_both_tails(effect):
    # Arrange
    expected = 0.0019328757821089535
    # Act
    result = power_analysis("correlation", effect_size=effect, alpha=1e-18, n=200)
    # Assert
    assert result["power"] == pytest.approx(expected, rel=1e-12)


@pytest.mark.parametrize(
    "effect, expected",
    [(0.0, float.fromhex("0x0.0000000000001p-1022")), (0.4, 1.4877251113574536e-232)],
)
def test_correlation_power_at_smallest_positive_alpha(effect, expected):
    # Arrange
    alpha = float.fromhex("0x0.0000000000001p-1022")
    # Act
    result = power_analysis("correlation", effect_size=effect, alpha=alpha, n=200)
    # Assert
    assert result["power"] == pytest.approx(expected, rel=1e-11, abs=0)


@pytest.mark.parametrize(
    "alpha, expected", [(1e-18, 525), (float.fromhex("0x0.0000000000001p-1022"), 8621)]
)
def test_correlation_sample_size_at_small_alpha_reaches_target(alpha, expected):
    # Arrange
    kwargs = dict(effect_size=0.4, alpha=alpha, power=0.8)
    # Act
    result = power_analysis("correlation", **kwargs)
    # Assert
    assert result["required_n"] == expected


def test_correlation_power_accepts_smallest_positive_float32_alpha():
    # Arrange
    alpha = np.nextafter(np.float32(0), np.float32(1))
    expected = 9.842173365241893e-17
    # Act
    result = power_analysis("correlation", effect_size=0.4, alpha=alpha, n=200)
    # Assert
    assert result["power"] == pytest.approx(expected, rel=1e-12, abs=0)


@pytest.mark.parametrize(
    "effect, power, expected",
    [(0.05, 0.1, 173), (0.05, 0.06, 38), (0.1, 0.1, 46), (0.3, 0.8, 85), (0.1, 0.8, 783)],
)
def test_correlation_needs_the_smallest_n_that_reaches_the_power(effect, power, expected):
    # Arrange
    kwargs = dict(effect_size=effect, power=power)
    # Act
    result = power_analysis("correlation", **kwargs)
    # Assert
    assert result["required_n"] == expected


@pytest.mark.parametrize("effect, power", [(0.05, 0.1), (0.05, 0.06), (0.1, 0.1), (-0.05, 0.1)])
def test_one_fewer_than_the_needed_correlation_n_misses_the_power(effect, power):
    # Arrange
    needed = power_analysis("correlation", effect_size=effect, power=power)["required_n"]
    # Act
    below = power_analysis("correlation", effect_size=effect, n=needed - 1)["power"]
    # Assert
    assert below < power


@pytest.mark.parametrize("effect", [float("nan"), float("inf"), float("-inf")])
@pytest.mark.parametrize("test_type", ["ttest", "anova", "correlation", "chi2"])
def test_the_power_for_an_effect_that_is_no_number_is_refused(test_type, effect):
    # Arrange
    kwargs = dict(effect_size=effect, n=20)
    # Act
    # Assert
    with pytest.raises(ValueError, match="effect_size"):
        power_analysis(test_type, **kwargs)


@pytest.mark.parametrize("ratio", [0, -1, float("nan"), float("inf")])
def test_a_ratio_of_the_groups_that_is_not_positive_is_named(ratio):
    # Arrange
    kwargs = dict(effect_size=0.5, n=10, ratio=ratio)
    # Act
    # Assert
    with pytest.raises(ValueError, match="ratio must be positive"):
        power_analysis("ttest", **kwargs)


@pytest.mark.parametrize("test_type", ["anova", "chi2"])
def test_the_power_for_an_effect_of_zero_is_alpha(test_type):
    # Arrange
    kwargs = dict(effect_size=0.0, n=20, alpha=0.05)
    # Act
    result = power_analysis(test_type, **kwargs)
    # Assert
    assert result["power"] == pytest.approx(0.05)


def test_a_size_given_as_text_is_shown_as_text():
    # Arrange
    kwargs = dict(effect_size=0.5, n="20")
    # Act
    # Assert
    with pytest.raises(ValueError, match="got '20'"):
        power_analysis("ttest", **kwargs)
