#!/usr/bin/env python3
# File: src/scitex_stats/auto/_format_results.py

"""Format one test result as a journal-style line plus significance stars."""

from __future__ import annotations

from typing import Optional

from ._formatting import (
    EffectResultDict,
    TestResultDict,
    format_test_line,
    p_to_stars,
)

__all__ = ["format_results"]

_STYLE_IDS = {
    "apa": "apa_latex",
}


def format_results(
    test_name: str,
    statistic: float,
    p_value: float,
    df: Optional[float] = None,
    effect_size: Optional[float] = None,
    effect_size_name: Optional[str] = None,
    style: str = "apa",
    ci_lower: Optional[float] = None,
    ci_upper: Optional[float] = None,
    ci_level: Optional[float] = None,
) -> dict:
    """Format a statistic, p-value and optional effect size as one line.

    Parameters
    ----------
    test_name, statistic, p_value, df
        The test and its result.
    effect_size, effect_size_name, ci_lower, ci_upper
        Optional effect size (default label "Cohen's d") and its CI. The CI
        needs both bounds and the effect size it belongs to.
    ci_level
        Confidence level of that CI, e.g. 0.95. Without it the line says
        ``CI [...]`` with no percentage.
    style
        ``"apa"``, the only one there is. Any other name raises ``ValueError``.
        Up to 1.5.3 ``"nature"``, ``"science"`` and ``"brief"`` were accepted and
        printed the APA line.

    Returns
    -------
    dict
        ``style`` (as requested), ``formatted`` (the line) and ``stars``.
    """
    if style not in _STYLE_IDS:
        raise ValueError(
            f"Style {style!r} is not implemented. Styles: {', '.join(_STYLE_IDS)}."
        )

    test_result: TestResultDict = {
        "test_name": test_name,
        "stat": statistic,
        "p_raw": p_value,
    }
    if df is not None:
        test_result["df"] = df

    if effect_size is None and (ci_lower, ci_upper, ci_level) != (None, None, None):
        raise ValueError(
            "ci_lower, ci_upper and ci_level belong to an effect size; give effect_size too"
        )
    if ci_level is not None and None in (ci_lower, ci_upper):
        raise ValueError("ci_level needs both ci_lower and ci_upper")

    effects = None
    if effect_size is not None:
        effects = [
            EffectResultDict(
                name=effect_size_name or "d",
                label=effect_size_name or "Cohen's d",
                value=effect_size,
                ci_lower=ci_lower,
                ci_upper=ci_upper,
                ci_level=ci_level,
            )
        ]

    formatted = format_test_line(
        test_result,
        effects=effects,
        style=_STYLE_IDS[style],
        include_n=False,
    )
    return {"style": style, "formatted": formatted, "stars": p_to_stars(p_value)}


# EOF
