#!/usr/bin/env python3
# Timestamp: 2026-01-25
# File: src/scitex/stats/_mcp/_handlers/_descriptive.py

"""Descriptive statistics handler."""

from __future__ import annotations

import asyncio
from datetime import datetime

import numpy as np

__all__ = ["describe_handler"]


def _sample_spread(arr: np.ndarray) -> tuple[float | None, ...]:
    """Return sample standard deviation, variance, and standard error."""
    if len(arr) < 2:
        return None, None, None

    low, high = np.min(arr), np.max(arr)
    _, exponent = np.frexp(max(abs(low), abs(high)))
    with np.errstate(over="ignore", under="ignore"):
        # Scale before squaring and subtract any common offset before averaging.
        scaled = np.ldexp(arr, -exponent)
        if low > 0:
            scaled -= np.ldexp(low, -exponent)
        elif high < 0:
            scaled -= np.ldexp(high, -exponent)
        scaled_variance = np.var(scaled, ddof=1)
        scaled_std = np.sqrt(scaled_variance)
        return (
            float(np.ldexp(scaled_std, exponent)),
            float(np.ldexp(scaled_variance, 2 * exponent)),
            float(np.ldexp(np.sqrt(scaled_variance / len(arr)), exponent)),
        )


async def describe_handler(
    data: list[float | None],
    percentiles: list[float] | None = None,
) -> dict:
    """Calculate descriptive statistics for data."""
    try:
        loop = asyncio.get_event_loop()

        def do_describe():
            arr = np.array(data, dtype=float)
            arr = arr[~np.isnan(arr)]  # Float conversion maps None to NaN.

            if len(arr) == 0:
                raise ValueError("No valid data points")
            infinite = int(np.isinf(arr).sum())
            if infinite:  # mean, spread and percentiles would contradict each other
                raise ValueError(f"{infinite} of {len(arr)} values are infinite")

            percs = percentiles or [25, 50, 75]
            percentile_values = np.percentile(arr, percs)
            std, variance, sem = _sample_spread(arr)

            result = {
                "n": int(len(arr)),
                "mean": float(np.mean(arr)),
                "std": std,
                "var": variance,
                "sem": sem,
                "min": float(np.min(arr)),
                "max": float(np.max(arr)),
                "range": float(np.max(arr) - np.min(arr)),
                "median": float(np.median(arr)),
                # Use round-trip float text and retain integer keys such as "25".
                "percentiles": {
                    repr(float(p)).removesuffix(".0"): float(v)
                    for p, v in zip(percs, percentile_values)
                },
                "iqr": float(np.percentile(arr, 75) - np.percentile(arr, 25)),
            }

            # Add skewness and kurtosis if scipy available
            try:
                from scipy import stats as scipy_stats

                result["skewness"] = float(scipy_stats.skew(arr))
                result["kurtosis"] = float(scipy_stats.kurtosis(arr))
            except ImportError:
                pass

            return result

        result = await loop.run_in_executor(None, do_describe)

        return {
            "success": True,
            **result,
            "timestamp": datetime.now().isoformat(),
        }

    except Exception as e:
        return {"success": False, "error": str(e)}


# EOF
