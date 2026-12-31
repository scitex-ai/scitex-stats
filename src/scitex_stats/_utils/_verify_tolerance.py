"""Relative error allowed when independently recomputing floating-point results."""

from math import isfinite

from .._provenance import _jsonable

RELATIVE_TOLERANCE = 1e-10
_SHAPIRO_TESTS = {"test_shapiro", "test_normality"}
_P_FIELDS = {"p", "pvalue", "p_value"}
_EXACT_FIELDS = {
    "alpha",
    "ci_level",
    "df",
    "df_effect",
    "df_error",
    "n",
    "n_x",
    "n_y",
    "n_obs",
    "n_dropped",
}


def recompute_error(before, after, *, field, function, alpha):
    """Return the largest accepted relative error, or None for a mismatch."""
    return _relative_error(_jsonable(before), _jsonable(after), field, function, alpha)


def _relative_error(before, after, field, function, alpha):
    if type(before) is not type(after):
        return None
    if isinstance(before, dict):
        if before.keys() != after.keys():
            return None
        threshold = before.get("alpha", alpha)
        return _largest(
            _relative_error(value, after[key], key, function, threshold)
            for key, value in before.items()
        )
    if isinstance(before, list):
        if len(before) != len(after):
            return None
        return _largest(
            _relative_error(a, b, field, function, alpha) for a, b in zip(before, after)
        )
    if before == after:
        return 0.0
    if (
        not isinstance(before, float)
        or field in _EXACT_FIELDS
        or not (isfinite(before) and isfinite(after))
    ):
        return None
    if field in _P_FIELDS and isinstance(alpha, (float, int)):
        if (before < alpha, before == alpha) != (after < alpha, after == alpha):
            return None

    limit = RELATIVE_TOLERANCE
    if function in _SHAPIRO_TESTS:
        if field in _P_FIELDS:
            limit = 1e-6
        elif field in {"statistic", "W"}:
            limit = 1e-8
    error = abs(before - after) / max(abs(before), abs(after))
    return error if error <= limit else None


def _largest(errors):
    maximum = 0.0
    for error in errors:
        if error is None:
            return None
        maximum = max(maximum, error)
    return maximum
