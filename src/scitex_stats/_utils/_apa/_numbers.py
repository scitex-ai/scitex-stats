#!/usr/bin/env python3
# File: scitex_stats/_utils/_apa/_numbers.py
"""APA 7 number formatting (§6.36 decimals and leading zeros, §6.43 p and CI)."""

from __future__ import annotations

import math
from typing import Any, Optional

from ._segments import MINUS

STAT_DECIMALS = 2
P_DECIMALS = 3
MISSING = "—"


def is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def format_number(value: Any, digits: int = STAT_DECIMALS, leading_zero: bool = True) -> str:
    """Round to ``digits``; real minus sign; ``.45`` when ``leading_zero`` is False."""
    if not is_num(value):
        return MISSING
    s = f"{abs(float(value)):.{digits}f}"
    if not leading_zero and s.startswith("0."):
        s = s[1:]
    negative = float(value) < 0 and s.strip("0.") != ""
    return (MINUS if negative else "") + s


def format_p(p: Any, decimals: int = P_DECIMALS, leading_zero: bool = False) -> str:
    """Display form of a p-value: relation plus value, e.g. ``< .001``, ``= .042``, ``> .999``.

    This is the single source of truth for showing a p-value to a reader (logs,
    summaries, plot labels, reports). It never rounds a small p to ``= .000``:
    anything below ``10**-decimals`` is shown as ``< .001`` (APA 7 §6.36). The
    stored p-value is untouched; format only at the point of display.
    """
    if not is_num(p):
        return "= " + MISSING
    floor = 10.0 ** -decimals
    if p < floor:
        return "< " + format_number(floor, decimals, leading_zero)
    if p >= 1.0 - floor / 2:
        return "> " + format_number(1.0 - floor, decimals, leading_zero)
    return "= " + format_number(p, decimals, leading_zero)


def format_p_text(p: Any, symbol: str = "p", decimals: int = P_DECIMALS,
                  leading_zero: bool = False) -> str:
    """``format_p`` with the symbol in front: ``p < .001``, ``p = .042``."""
    return f"{symbol} {format_p(p, decimals, leading_zero)}"


def format_p_exact(p: Any) -> str:
    """Exact p for tables: three significant digits, no leading zero; ``1.79 × 10⁻⁵`` below .001.

    A p below 1 that rounds to 1 is written ``> .999``: it is not 1, and it has no leading zero.
    """
    if not is_num(p):
        return MISSING
    if p == 0:
        return "0"
    if p < 0.001:
        mant, exp = f"{p:.2e}".split("e")
        sup = str(int(exp)).translate(str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹"))
        return f"{mant} × 10{sup}"
    if p >= 1:
        return "1"
    text = f"{p:.3g}"
    if not text.startswith("0"):
        return "> .999"
    return text[1:]


def format_df(df: Any) -> Optional[str]:
    """Integer df as integers; fractional (Welch, Brunner–Munzel) to two decimals."""
    if not is_num(df):
        return None
    return str(int(df)) if float(df).is_integer() else format_number(df, STAT_DECIMALS)


def format_level(level: Any) -> str:
    """Level of an interval in percent, its digits kept: ``95``, ``97.5``, ``99.9``."""
    return f"{100 * float(level):g}"


def format_ci(lo: Any, hi: Any, level: Any = 0.95, leading_zero: bool = True) -> Optional[str]:
    """``95% CI [−4.12, −2.24]`` (APA 7 §6.43)."""
    if not (is_num(lo) and is_num(hi)):
        return None
    pct = format_level(level) if is_num(level) else "95"
    lo_s = format_number(lo, STAT_DECIMALS, leading_zero)
    hi_s = format_number(hi, STAT_DECIMALS, leading_zero)
    return f"{pct}% CI [{lo_s}, {hi_s}]"


ALPHA_SIGNIFICANT = 6


def format_alpha(alpha: Any) -> str:
    """Significance level with the digits it has, no leading zero: ``.05``, ``.001``, ``.025``.

    Two decimals at least (``.10``), then as many as the level needs, so a
    stricter level is never printed as ``.00`` or as its neighbour (``.005``
    as ``.01``). A level with no short decimal form (``.05 / 3``) stops at
    ``ALPHA_SIGNIFICANT`` significant digits, as ``%g`` does.
    """
    if not is_num(alpha):
        return MISSING
    value = float(alpha)
    zeros = max(0, -int(f"{abs(value):e}".split("e")[1]) - 1) if value else 0
    digits = STAT_DECIMALS
    while digits < zeros + ALPHA_SIGNIFICANT and float(f"{value:.{digits}f}") != value:
        digits += 1
    return format_number(value, digits, leading_zero=False)


__all__ = [
    "STAT_DECIMALS", "P_DECIMALS", "MISSING", "is_num", "format_number",
    "format_p", "format_p_text", "format_p_exact", "format_df", "format_level", "format_ci",
    "ALPHA_SIGNIFICANT", "format_alpha",
]

# EOF
