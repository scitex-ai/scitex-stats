#!/usr/bin/env python3
# File: src/scitex_stats/_utils/_no_group.py
"""One rule for every long table: a row whose group cell is blank has no group."""

from __future__ import annotations

import warnings

__all__ = ["RowsWithoutGroupWarning", "blank", "left_out_sentence", "leave_out_unnamed"]


class RowsWithoutGroupWarning(UserWarning):
    """Rows were left out because their group cell is missing or blank."""


def blank(cell) -> bool:
    """True for None, NaN and text of spaces only."""
    import pandas as pd

    if isinstance(cell, str):
        return not cell.strip()
    return bool(pd.api.types.is_scalar(cell) and pd.isna(cell))


def left_out_sentence(left: int, total: int) -> str:
    rows = "1 row without a group was" if left == 1 else f"{left} rows without a group were"
    return f"{rows} left out (N = {total - left} of {total})"


def leave_out_unnamed(frame, columns):
    """(rows of *frame* with a group in every one of *columns*, number left out)."""
    named = [not any(blank(c) for c in cells) for cells in zip(*(frame[n] for n in columns))]
    left = len(named) - sum(named)
    if not left:
        return frame, 0
    warnings.warn(left_out_sentence(left, len(named)) + ".", RowsWithoutGroupWarning, stacklevel=3)
    return frame[named], left


# EOF
