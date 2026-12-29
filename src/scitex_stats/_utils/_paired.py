#!/usr/bin/env python3
# File: src/scitex_stats/_utils/_paired.py
"""Paired values are matched by position; labelled Series must agree on who is where."""

from __future__ import annotations

__all__ = ["require_same_labels"]


def require_same_labels(*samples) -> None:
    """Refuse pandas Series whose labels differ in order or content.

    Anything that is not a Series is left alone, and so are Series that all have
    the plain index 0..n-1.
    """
    import pandas as pd

    series = [s for s in samples if isinstance(s, pd.Series)]
    if len(series) < 2 or all(s.index.equals(pd.RangeIndex(len(s))) for s in series):
        return
    if any(not series[0].index.equals(other.index) for other in series[1:]):
        raise ValueError(
            "The paired Series have different labels or another order of them: pass "
            "b.loc[a.index] to pair by label, or a.to_numpy() and b.to_numpy() to pair by position."
        )


# EOF
