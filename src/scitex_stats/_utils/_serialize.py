#!/usr/bin/env python3
# Timestamp: "2026-02-17"
# File: scitex/stats/_utils/_serialize.py
"""JSON-safe serialization for statistical test results.

Converts numpy types to Python natives, handles inf/nan,
adds key aliases and formatted summary strings.
"""

from __future__ import annotations

import math
import os
from typing import Any, Dict, Optional

import numpy as np
from scitex_stats._utils._apa._corrected import shown_p  # noqa: E402
from scitex_stats._utils._apa._numbers import format_p_text  # noqa: E402

__FILE__ = __file__
__DIR__ = os.path.dirname(__FILE__)


def finite_json_values(value: Any) -> Any:
    """Replace nonfinite floats with JSON null, including in nested results."""
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {key: finite_json_values(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [finite_json_values(item) for item in value]
    return value


def summary_line(result: Dict[str, Any]) -> Optional[str]:
    """``t = 2.450, p = .023, Cohen's d = 0.850, *``, or ``None`` without statistic or p.

    After a correction the p is the corrected one: ``p_adj = .069 (Bonferroni)``.
    """
    if "statistic" not in result or not {"pvalue", "p_value"} & set(result):
        return None
    symbol = result.get("stat_symbol", "stat")
    stat_val = result["statistic"]
    p = shown_p(result)
    name = "p_adj" if p.corrected else "p"
    parts = [
        f"{symbol} = {stat_val:.3f}" if stat_val is not None else f"{symbol} = N/A",
        format_p_text(p.value, name) + p.note if p.value is not None else "p = N/A",
    ]
    if result.get("effect_size") is not None:
        metric = result.get("effect_size_metric", "d")
        parts.append(f"{metric} = {result['effect_size']:.3f}")
    if result.get("stars"):
        parts.append(result["stars"])
    return ", ".join(parts)


def to_json_safe(result: Dict[str, Any]) -> Dict[str, Any]:
    """Convert a test result dict to JSON-serializable Python types.

    Handles numpy scalar/array conversion, inf/nan to None, key aliases
    for common frontend expectations, and builds a formatted summary string.

    Parameters
    ----------
    result : dict
        Raw test result dictionary from any ``stx.stats.test_*()`` function.

    Returns
    -------
    dict
        JSON-safe dict with consistent keys, a ``formatted`` summary and an
        ``apa`` rendering (see :func:`scitex_stats._utils._apa.apa_render`).

    Examples
    --------
    >>> import numpy as np
    >>> raw = {"pvalue": np.float64(0.023), "statistic": np.float64(2.45),
    ...        "stat_symbol": "t", "effect_size": np.float64(0.85),
    ...        "effect_size_metric": "Cohen's d", "stars": "*"}
    >>> safe = to_json_safe(raw)
    >>> type(safe["pvalue"])
    <class 'float'>
    >>> "p_value" in safe
    True
    >>> "formatted" in safe
    True
    """
    # Guard: only dicts go through key-by-key conversion. DataFrame /
    # other return_as types are passed through unchanged so run_test with
    # return_as="dataframe" / "latex" does not blow up on Series values.
    if not isinstance(result, dict):
        return result

    out: Dict[str, Any] = {}
    for k, v in result.items():
        if isinstance(v, np.bool_):
            out[k] = bool(v)
        elif isinstance(v, (np.floating, np.integer)):
            fv = float(v)
            out[k] = None if (np.isinf(fv) or np.isnan(fv)) else fv
        elif isinstance(v, float) and (np.isinf(v) or np.isnan(v)):
            out[k] = None
        elif isinstance(v, np.ndarray):
            out[k] = v.tolist()
        else:
            out[k] = v

    # Key aliases for frontend compatibility
    if "pvalue" in out and "p_value" not in out:
        out["p_value"] = out["pvalue"]
    if "test_method" in out and "test" not in out:
        out["test"] = out["test_method"]

    # Build formatted summary string
    line = summary_line(out)
    if "formatted" not in out and line is not None:
        out["formatted"] = line

    # Additive: the same summary as APA segments + plain/HTML/LaTeX.
    if "apa" not in out and "statistic" in out and "p_value" in out:
        from ._apa import apa_render

        apa = apa_render(out)
        if apa is not None:
            out["apa"] = apa

    return out


__all__ = ["summary_line", "to_json_safe"]

# EOF
