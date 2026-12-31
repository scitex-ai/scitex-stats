#!/usr/bin/env python3
# File: src/scitex_stats/correct/_adjust.py

"""Adjusted p-values: the one implementation every correction in the package uses.

A missing p-value (NaN) is not a test: it stays NaN, is never rejected and does
not count in the number of tests (as R's ``p.adjust`` does it).
"""

from __future__ import annotations

from typing import Optional, Sequence

import numpy as np

METHODS = ("bonferroni", "holm", "sidak", "fdr_bh", "fdr_by")
_ALIASES = {"bh": "fdr_bh", "by": "fdr_by"}
#: How far a computed probability may lie outside 0 to 1 by rounding alone.
_ROUNDING = 1e-9


def resolve_method(method: str) -> str:
    """The canonical name of a correction; ``ValueError`` for a name without one."""
    name = _ALIASES.get(method, method)
    if name not in METHODS:
        raise ValueError(
            f"Unknown correction method: {method!r}. Use one of {', '.join(METHODS)} "
            "(also 'bh' and 'by')."
        )
    return name


def check_alpha(alpha: float) -> float:
    """*alpha* itself; ``ValueError`` when it is no probability."""
    if alpha < 0 or alpha > 1 or np.isnan(alpha):
        raise ValueError(f"alpha must lie between 0 and 1, got {alpha!r}")
    return alpha


def settled(value: float) -> float:
    """*value* to 13 digits, for a comparison: without the rounding of the correction.

    0.03 * 5 / 3 is 0.049999999999999996 and not 0.05. Such a last digit must not
    decide whether a test is significant. The adjusted p-values stay as computed.
    """
    return float(f"{value:.13g}")


def is_below(p: float, alpha: float) -> bool:
    """Whether an adjusted p-value lies below *alpha*; one on the line does not."""
    return settled(p) < settled(alpha)


def adjusted_stars(p: Optional[float]) -> str:
    """The stars of an adjusted p-value, by the same rule as :func:`is_below`; none without a p-value."""
    from .._utils._formatters import p2stars

    return "" if p is None or np.isnan(p) else str(p2stars(settled(p)))


def harmonic(m: int) -> float:
    """c(m) = 1 + 1/2 + ... + 1/m, the Benjamini-Yekutieli factor."""
    if m > 10000:
        # A declared family need not fit in memory. The next term of the
        # Euler-Maclaurin expansion is below floating point precision here.
        return float(np.log(m) + np.euler_gamma + 0.5 / m - 1.0 / (12 * m**2))
    return float(np.sum(1.0 / np.arange(1, m + 1)))


def observed_family(ranks):
    """Count usable tests and give a single notice for the whole table."""
    import warnings

    size = int(np.sum(~np.isnan(ranks)))
    if size != len(ranks):
        warnings.warn(
            f"{len(ranks) - size} of {len(ranks)} p values missing, corrected for {size}.",
            UserWarning,
            stacklevel=3,
        )
    return size


def ascending_ranks(pvalues: Sequence[float]) -> np.ndarray:
    """Rank 1..m of each valid p-value (ties in input order); NaN for a missing one."""
    p = np.asarray(pvalues, dtype=float)
    valid = np.flatnonzero(~np.isnan(p))
    ranks = np.full(p.shape, np.nan)
    ranks[valid[np.argsort(p[valid], kind="stable")]] = np.arange(1, valid.size + 1)
    return ranks


def adjust_pvalues(
    pvalues: Sequence[Optional[float]], method: str, n_tests: Optional[int] = None
) -> np.ndarray:
    """Adjusted p-values in the order given; ``ValueError`` for one outside 0 to 1."""
    method = resolve_method(method)
    p = np.asarray(pvalues, dtype=float)
    adjusted = np.full(p.shape, np.nan)
    valid = ~np.isnan(p)
    p = p[valid]
    outside = p[(p < -_ROUNDING) | (p > 1 + _ROUNDING)]
    if outside.size:
        raise ValueError(f"p-values must lie between 0 and 1, got {float(outside[0])!r}")
    p = np.clip(p, 0.0, 1.0)
    if n_tests is not None:
        if (isinstance(n_tests, (bool, np.bool_))
                or not isinstance(n_tests, (int, np.integer))
                or n_tests < max(1, p.size)):
            raise ValueError("n_tests must be a positive integer at least as large as the observed count")
    m = int(n_tests) if n_tests is not None else int(p.size)
    if p.size == 0:
        return adjusted

    if method == "bonferroni":
        out = p * m
    elif method == "sidak":
        # -expm1(m log1p(-p)) == 1 - (1 - p)**m, without cancellation for tiny p
        with np.errstate(divide="ignore"):
            out = -np.expm1(m * np.log1p(-p))
    else:
        order = np.argsort(p, kind="stable")
        rank = np.arange(1, p.size + 1)
        if method == "holm":
            steps = np.maximum.accumulate((m - rank + 1) * p[order])
        else:
            factor = harmonic(m) if method == "fdr_by" else 1.0
            steps = np.minimum.accumulate((p[order] * m * factor / rank)[::-1])[::-1]
        out = np.empty_like(p)
        out[order] = steps
    adjusted[valid] = np.minimum(out, 1.0)
    return adjusted


# EOF
