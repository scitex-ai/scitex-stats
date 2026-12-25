#!/usr/bin/env python3
"""One shared answer to the question "do these values have any spread?".

Floating point leaves a spread of about 1e-16 of the size of the values in
data that are constant on paper: [1.1, 2.1] - [1, 2] has a standard deviation
of 2e-16, not 0. A test for ``sd == 0`` lets that noise pass, and a t of 9e14
with p = 2.5e-59 comes out instead of "undefined".
"""

from __future__ import annotations

import numpy as np

from scitex_stats._logging import getLogger

logger = getLogger(__name__)

#: A spread at or below this share of the size of the values is rounding noise.
#: Measured on constant data and constant differences of 2 to 100,000 values, the
#: noise stays below 1e-15. A real spread of 1 ms in Unix seconds is 6e-13.
RELATIVE_TOLERANCE = 1e-14

#: Said for every comparison that needs an error variance when there is none.
NO_ERROR_VARIANCE = (
    "every group is constant: {test} is undefined (there is no error variance), "
    "so no {symbol} and no p exist"
)


def has_no_spread(spread, *values) -> bool:
    """Tell whether ``spread`` is only the rounding noise of ``values``.

    Parameters
    ----------
    spread : float
        A standard deviation or a standard error.
    *values : array-like
        The values the spread was computed from. For a difference pass the
        two ORIGINAL columns, not the difference: the noise of (x + 0.1) - x
        has the size of x, not of 0.1.

    Returns
    -------
    bool
        True for a spread of exactly zero and for a spread at or below
        RELATIVE_TOLERANCE times the largest absolute value. False for a
        spread that is not finite: missing is not the same as none.
    """
    spread = float(spread)
    if not np.isfinite(spread):
        return False
    if spread == 0:
        return True
    sizes = [np.abs(np.asarray(v, dtype=float)).ravel() for v in values]
    merged = np.concatenate(sizes) if sizes else np.empty(0)
    merged = merged[np.isfinite(merged)]
    scale = float(merged.max()) if merged.size else 0.0
    return spread <= RELATIVE_TOLERANCE * scale


def groups_have_no_spread(groups) -> bool:
    """Tell whether every group is constant, so that no error variance exists.

    Each group is compared with its own values: a large constant group does not
    hide the spread of a small one. A group of one value has no spread to add,
    but as long as no group has a second value the answer is False: then the
    spread is unknown, not absent.
    """
    if not any(len(g) > 1 for g in groups) or not all(len(g) for g in groups):
        return False
    return all(has_no_spread(np.std(g), g) for g in groups)


def paired_differences(x, y) -> np.ndarray:
    """``x - y`` without the rounding noise of the subtraction, for ranking.

    (0.2 - 0.1) and (0.3 - 0.2) are the same difference on paper but not in
    floating point, so that they would get two ranks instead of a tie.
    """
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    difference = x - y
    scale = max((float(np.abs(v).max()) for v in (x, y) if v.size), default=0.0)
    if not np.isfinite(scale) or scale == 0:
        return difference
    digits = int(-np.log10(RELATIVE_TOLERANCE) - np.ceil(np.log10(scale)))
    if digits > 300:  # 10**digits would overflow
        return difference
    return np.round(difference, digits)


def paired_reason(x, y):
    """Why a paired t-test of ``x`` and ``y`` is undefined; None when it is not."""
    difference = np.asarray(x, dtype=float) - np.asarray(y, dtype=float)
    if difference.size < 2 or not has_no_spread(np.std(difference, ddof=1), x, y):
        return None
    if has_no_spread(abs(np.mean(difference)), x, y):
        return (
            "every paired difference is zero: the paired test is undefined "
            "(there is no variability to test)"
        )
    return (
        "the paired difference is constant and non-zero: the paired test is "
        "undefined (zero standard error), so no t and no p exist"
    )


def without_spread(result: dict, reason: str) -> dict:
    """``result`` of a test for which the data hold no spread, with the ``reason``.

    The statistic and the p-value are None, never 0 or NaN: neither exists. The
    effect size is divided by the same missing spread and goes with them.
    """
    logger.warning(reason)
    for key in ("statistic", "pvalue", "effect_size", "power"):
        if key in result:
            result[key] = None
    for key in ("effect_size_ci_lower", "effect_size_ci_upper", "ci_level"):
        result.pop(key, None)
    result.update(
        stars="",
        significant=False,
        effect_size_interpretation="undefined",
        undefined=reason,
        warnings=reason,
    )
    return result


# EOF
