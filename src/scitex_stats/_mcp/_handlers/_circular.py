#!/usr/bin/env python3
# File: src/scitex_stats/_mcp/_handlers/_circular.py

"""Fisher's circular skewness and kurtosis of one sample of angles."""

from __future__ import annotations

import asyncio
from datetime import datetime

import numpy as np

__all__ = ["circular_kurtosis_fisher_handler", "circular_skewness_fisher_handler"]


def _one_sample(function, angles: list[float], values: list[float] | None) -> dict:
    """The statistic of one sample, or ``ValueError`` when it has none."""
    theta = np.asarray(angles, dtype=float)
    weights = np.ones_like(theta) if values is None else np.asarray(values, dtype=float)
    if theta.ndim != 1 or theta.size == 0:
        raise ValueError("angles must be a non-empty list of numbers")
    if weights.shape != theta.shape:
        raise ValueError(
            f"values must have one weight per angle, got {weights.size} for {theta.size}"
        )
    if not (np.isfinite(theta).all() and np.isfinite(weights).all()):
        raise ValueError("angles and values must be finite")
    if (weights < 0).any() or weights.sum() == 0:
        raise ValueError("values must be weights: not negative, and not all zero")
    if abs(np.average(np.exp(1j * theta), weights=weights)) > 1 - 1e-12:
        raise ValueError("undefined: all angles are the same direction")
    return {"n": int(theta.size), "value": float(function(theta[None], weights[None])[0])}


async def _handle(name: str, angles, values) -> dict:
    from scitex_stats import descriptive

    function = getattr(descriptive, name)
    try:
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None, lambda: _one_sample(function, angles, values)
        )
        return {
            "success": True,
            "statistic": name,
            **result,
            "timestamp": datetime.now().isoformat(),
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


async def circular_skewness_fisher_handler(
    angles: list[float], values: list[float] | None = None
) -> dict:
    """MCP shape over :func:`scitex_stats.descriptive.circular_skewness_fisher`."""
    return await _handle("circular_skewness_fisher", angles, values)


async def circular_kurtosis_fisher_handler(
    angles: list[float], values: list[float] | None = None
) -> dict:
    """MCP shape over :func:`scitex_stats.descriptive.circular_kurtosis_fisher`."""
    return await _handle("circular_kurtosis_fisher", angles, values)


# EOF
