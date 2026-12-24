#!/usr/bin/env python3
# Timestamp: 2026-01-25
# File: src/scitex/stats/_mcp/_handlers/_stars.py

"""P-value to stars conversion handler."""

from __future__ import annotations

from datetime import datetime

__all__ = ["p_to_stars_handler"]


def _cutoffs(thresholds: list[float] | None) -> list[float]:
    """The three band limits; ``ValueError`` unless ascending in (0, 1]."""
    if thresholds is None:
        return [0.001, 0.01, 0.05]
    cutoffs = list(thresholds)
    if len(cutoffs) != 3 or not 0 < cutoffs[0] < cutoffs[1] < cutoffs[2] <= 1:
        raise ValueError(
            f"thresholds must be three ascending numbers above 0 and up to 1, got {cutoffs}"
        )
    return cutoffs


async def p_to_stars_handler(
    p_value: float,
    thresholds: list[float] | None = None,
) -> dict:
    """Convert p-value to significance stars (strict "<" at each threshold).

    A p-value outside [0, 1], or cutoffs other than three ascending probabilities
    above zero, are an error, never a symbol.
    """
    try:
        from scitex_stats._utils._formatters import p2stars, require_probability

        require_probability(p_value)
        thresh = _cutoffs(thresholds)
        symbols = ("***", "**", "*", "ns")
        stars = p2stars(p_value, thresholds=tuple(thresh), symbols=symbols)
        bands = {sym: f"p < {t}" for sym, t in zip(symbols, thresh)}
        significance = bands.get(stars, f"p >= {thresh[-1]} (not significant)")

        return {
            "success": True,
            "p_value": p_value,
            "stars": stars,
            "significance": significance,
            "thresholds": thresh,
            "timestamp": datetime.now().isoformat(),
        }

    except Exception as e:
        return {"success": False, "error": str(e)}


# EOF
