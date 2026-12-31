"""Compare floating-point outputs from independent recomputations."""

from math import isfinite

from .._provenance import _jsonable

RELATIVE_TOLERANCE = 1e-10
_SHAPIRO_TESTS = {"test_shapiro", "test_normality"}
_P_FIELDS = {"p", "pvalue", "p_value"}
_DF_FIELDS = {"df", "df_effect", "df_error"}
_ANOVA_EFFECT_FIELDS = {"statistic", "effect_size"}
_EXACT_FIELDS = {
    "alpha",
    "ci_level",
    "n",
    "n_x",
    "n_y",
    "n_obs",
    "n_dropped",
}


def recompute_error(before, after, *, field, function, alpha):
    """Return the largest accepted relative error, or None for a mismatch."""
    anova_effects = function == "test_anova_2way" and field == "effects"
    return _relative_error(
        _jsonable(before), _jsonable(after), field, function, alpha, anova_effects
    )


def _relative_error(before, after, field, function, alpha, anova_effects):
    if type(before) is not type(after):
        return None
    if isinstance(before, dict):
        if before.keys() != after.keys():
            return None
        threshold = before.get("alpha", alpha)
        return _largest(
            _relative_error(value, after[key], key, function, threshold, anova_effects)
            for key, value in before.items()
        )
    if isinstance(before, list):
        if len(before) != len(after):
            return None
        return _largest(
            _relative_error(a, b, field, function, alpha, anova_effects)
            for a, b in zip(before, after)
        )
    if before == after:
        return 0.0
    if (
        not isinstance(before, float)
        or field in _EXACT_FIELDS
        or not (isfinite(before) and isfinite(after))
        or (field in _DF_FIELDS and before.is_integer() and after.is_integer())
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
    difference = abs(before - after)
    error = difference / max(abs(before), abs(after))
    if error <= limit:
        return error
    if anova_effects and field in _ANOVA_EFFECT_FIELDS and difference <= 1e-12:
        return error
    return None


def _largest(errors):
    maximum = 0.0
    for error in errors:
        if error is None:
            return None
        maximum = max(maximum, error)
    return maximum
