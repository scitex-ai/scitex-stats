#!/usr/bin/env python3
"""One shared answer to the question "do these values have any spread?".

Floating point leaves a spread of about 1e-16 of the size of the values in
data that are constant on paper: [1.1, 2.1] - [1, 2] has a standard deviation
of 2e-16, not 0. A test for ``sd == 0`` lets that noise pass, and a t of 9e14
with p = 2.5e-59 comes out instead of "undefined".
"""

from __future__ import annotations

from decimal import Context, Decimal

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

    Compare the observed values directly. The computed standard deviation can
    be nonzero even for identical values because their mean is rounded. Also,
    a common offset does not erase differences already represented in the data.
    A singleton contributes no spread, but spread is unknown if all groups
    are singletons.
    """
    if not any(len(g) > 1 for g in groups) or not all(len(g) for g in groups):
        return False
    return all(np.all(values == values.flat[0]) for values in map(np.asarray, groups))


def common_offset(*samples: np.ndarray) -> float:
    """Return a shared origin only when spread is close to float resolution."""
    if not samples or not samples[0].size:
        return 0.0
    origin = float(samples[0].flat[0])
    if not np.isfinite(origin) or not origin:
        return 0.0
    tolerance = RELATIVE_TOLERANCE * abs(origin)
    if all(np.all(np.abs(sample - origin) <= tolerance) for sample in samples):
        return origin
    return 0.0


def paired_differences(x, y) -> np.ndarray:
    """Subtract pairs while preserving ties before ranking.

    At a shared offset near float resolution, shortest decimal representations
    can split a tie between exact binary differences. Use those differences
    directly. Otherwise decimal subtraction keeps literal ties such as
    ``0.2 - 0.1`` and ``0.3 - 0.2``.
    """
    x, y = np.broadcast_arrays(np.asarray(x, dtype=float), np.asarray(y, dtype=float))
    if not (np.isfinite(x).all() and np.isfinite(y).all()) or common_offset(x, y):
        return x - y

    # Twice the significant digits of a float preserve the result before the
    # conversion back to float and avoid depending on the caller's context.
    context = Context(prec=34)
    differences = (
        float(context.subtract(Decimal(str(a)), Decimal(str(b))))
        for a, b in zip(x.flat, y.flat)
    )
    return np.fromiter(differences, dtype=float, count=x.size).reshape(x.shape)


def paired_reason(x, y):
    """Why a paired t-test of ``x`` and ``y`` is undefined; None when it is not."""
    difference = np.asarray(x, dtype=float) - np.asarray(y, dtype=float)
    if difference.size < 2 or not has_no_spread(np.std(difference, ddof=1), x, y):
        return None
    difference = paired_differences(x, y)
    if not has_no_spread(np.std(difference, ddof=1), difference):
        return None
    if has_no_spread(abs(np.mean(difference)), difference):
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
