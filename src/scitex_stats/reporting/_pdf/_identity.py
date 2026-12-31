"""A stable comparison of report and calculator results after browser JSON."""

from math import isfinite

from ..._provenance import hash_json


def _normalize_numbers(value):
    if isinstance(value, dict):
        return {key: _normalize_numbers(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_normalize_numbers(item) for item in value]
    if hasattr(value, "tolist"):
        return _normalize_numbers(value.tolist())
    if isinstance(value, float):
        if not isfinite(value):
            return None
        if value.is_integer():
            return int(value)
    return value


def primary_digest(result):
    """Fingerprint flat result fields with JSON number and null semantics."""
    fields = {
        key: value
        for key, value in result.items()
        if key
        not in {
            "apa",
            "provenance",
            "timestamp",
            "sensitivity_results",
            "posthoc_results",
            "plot_path",
            "report_ref",
        }
    }
    return hash_json(_normalize_numbers(fields))
