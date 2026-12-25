#!/usr/bin/env python3
# File: src/scitex_stats/correct/_lines.py

"""The texts of a result after a correction: they were written with the raw p-value."""

from __future__ import annotations

from typing import Any, Dict, List

import pandas as pd


def _present(result: Dict[str, Any]) -> Dict[str, Any]:
    """*result* without the empty cells that a table has for the fields of other tests."""
    return {k: v for k, v in result.items() if not (isinstance(v, float) and v != v)}


def refreshed_lines(before: Dict[str, Any], after: Dict[str, Any]) -> Dict[str, Any]:
    """``formatted``, ``apa`` and ``plot_spec`` of *before*, written for *after*.

    Only those that the result has. A ``formatted`` that this package did not write
    is left out, so it stays as it is.
    """
    from scitex_stats._utils._apa import apa_render
    from scitex_stats._utils._serialize import summary_line

    before = _present(before)
    after = _present({**before, **after})
    out: Dict[str, Any] = {}
    has_apa = isinstance(before.get("apa"), dict) and "segments" in before["apa"]
    if "formatted" in before and (
        has_apa or before["formatted"] == summary_line(before)
    ):
        out["formatted"] = summary_line(after)
    if has_apa:
        out["apa"] = apa_render(after)
    if isinstance(before.get("plot_spec"), dict):
        from scitex_stats._plot._spec import relabel

        out["plot_spec"] = relabel(before["plot_spec"], after)
    return out


#: What a correction sets, and what its texts are written from.
_SET = ("pvalue_adjusted", "correction_method", "alpha", "significant", "stars")


def refresh_table(before: List[Dict[str, Any]], df: pd.DataFrame) -> None:
    """:func:`refreshed_lines` for each row of the corrected *df*, in place."""
    corrected = df[list(_SET)].to_dict("records")
    lines = [refreshed_lines(b, a) for b, a in zip(before, corrected)]
    for key in ("formatted", "apa", "plot_spec"):
        if any(key in line for line in lines):
            old = df[key].tolist()
            new = [line.get(key, value) for line, value in zip(lines, old)]
            df[key] = pd.Series(new, index=df.index, dtype=object)


__all__ = ["refresh_table", "refreshed_lines"]

# EOF
