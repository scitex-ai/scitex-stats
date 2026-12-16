#!/usr/bin/env python3
# Timestamp: 2026-01-25
# File: src/scitex/stats/_mcp/_handlers/_stars.py

"""P-value to stars conversion handler."""

from __future__ import annotations

from datetime import datetime

__all__ = ["p_to_stars_handler"]


async def p_to_stars_handler(
    p_value: float,
    thresholds: list[float] | None = None,
) -> dict:
    """Convert p-value to significance stars (strict "<" at each threshold)."""
    try:
        from scitex_stats._utils._formatters import p2stars

        thresh = list(thresholds or [0.001, 0.01, 0.05])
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
