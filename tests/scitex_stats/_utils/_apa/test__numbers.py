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
