#!/usr/bin/env python3
"""Number formatting for APA lines: p-value bounds and decimal places."""

import pytest

from scitex_stats._utils._apa import MINUS, format_number, format_p


@pytest.mark.parametrize(
    "p, expected",
    [(0.0, "< .001"), (0.00001, "< .001"), (0.0421, "= .042"), (1.0, "> .999")],
)
def test_format_p_never_prints_zero_or_leading_zero(p, expected):
    # Arrange
    value = p
    # Act
    text = format_p(value)
    # Assert
    assert text == expected


@pytest.mark.parametrize(
    "alpha, expected",
    [
        (0.05, ".05"),
        (0.01, ".01"),
        (0.10, ".10"),
        (0.001, ".001"),
        (0.025, ".025"),
        (0.005, ".005"),
        (0.0001, ".0001"),
        (5e-8, ".00000005"),
        (0.05 / 3, ".0166667"),
        (None, "—"),
    ],
)
def test_format_alpha_keeps_the_digits_the_level_has(alpha, expected):
    # Arrange
    from scitex_stats._utils._apa import format_alpha

    # Act
    text = format_alpha(alpha)
    # Assert
    assert text == expected


@pytest.mark.parametrize(
    "value, leading_zero, expected",
    [(-6.3542, True, MINUS + "6.35"), (-0.001, True, "0.00"), (0.239, False, ".24")],
)
def test_format_number_two_decimals_real_minus_optional_zero(
    value, leading_zero, expected
):
    # Arrange
    kwargs = {"leading_zero": leading_zero}
    # Act
    text = format_number(value, **kwargs)
    # Assert
    assert text == expected


@pytest.mark.parametrize(
    "p, kwargs, expected",
    [
        (1.88e-122, {}, "< .001"),
        (1.88e-122, {"leading_zero": True}, "< 0.001"),
        (0.00042, {"decimals": 4, "leading_zero": True}, "= 0.0004"),
        (0.00004, {"decimals": 4, "leading_zero": True}, "< 0.0001"),
        (0.023, {"leading_zero": True}, "= 0.023"),
        (0.99999, {"leading_zero": True}, "> 0.999"),
    ],
)
def test_format_p_shows_a_bound_below_the_last_decimal(p, kwargs, expected):
    # Arrange
    value = p
    # Act
    text = format_p(value, **kwargs)
    # Assert
    assert text == expected


def test_format_p_text_prefixes_the_symbol():
    # Arrange
    from scitex_stats._utils._apa import format_p_text

    # Act
    text = format_p_text(1.88e-122, "p_adj")
    # Assert
    assert text == "p_adj < .001"


@pytest.mark.parametrize("p", [0.9995, 0.9996, 0.99999, 1 - 1e-12])
def test_format_p_exact_says_above_999_for_a_p_that_rounds_to_one(p):
    # Arrange
    from scitex_stats._utils._apa import format_p_exact

    # Act
    text = format_p_exact(p)
    # Assert
    assert text == "> .999"


@pytest.mark.parametrize(
    "p, expected",
    [
        (None, "—"),
        (0.0, "0"),
        (1.79e-5, "1.79 × 10⁻⁵"),
        (0.001, ".001"),
        (0.0421, ".0421"),
        (0.5, ".5"),
        (0.9994, ".999"),
        (1.0, "1"),
    ],
)
def test_format_p_exact_keeps_every_other_text(p, expected):
    # Arrange
    from scitex_stats._utils._apa import format_p_exact

    # Act
    text = format_p_exact(p)
    # Assert
    assert text == expected


@pytest.mark.parametrize(
    "level, expected",
    [
        (0.9, "90"),
        (0.95, "95"),
        (0.975, "97.5"),
        (0.99, "99"),
        (0.995, "99.5"),
        (0.999, "99.9"),
        (1 - 0.001, "99.9"),
    ],
)
def test_format_level_keeps_the_digits_of_the_percent(level, expected):
    # Arrange
    from scitex_stats._utils._apa._numbers import format_level

    # Act
    text = format_level(level)
    # Assert
    assert text == expected


@pytest.mark.parametrize(
    "level, expected",
    [
        (0.95, "95% CI [0.10, 1.30]"),
        (0.975, "97.5% CI [0.10, 1.30]"),
        (0.995, "99.5% CI [0.10, 1.30]"),
        (0.999, "99.9% CI [0.10, 1.30]"),
        (None, "95% CI [0.10, 1.30]"),
    ],
)
def test_format_ci_names_the_level_it_was_given(level, expected):
    # Arrange
    from scitex_stats._utils._apa import format_ci

    # Act
    text = format_ci(0.1, 1.3, level)
    # Assert
    assert text == expected
