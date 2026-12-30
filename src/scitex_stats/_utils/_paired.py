#!/usr/bin/env python3
# File: src/scitex_stats/_utils/_paired.py
"""Paired values are matched by position; labelled Series must agree on who is where."""

from __future__ import annotations

import warnings
from typing import Optional

__all__ = ["BY_POSITION", "PairedByPositionWarning", "require_same_labels"]

#: Said in the warning and, where a result has notes, in the notes.
BY_POSITION = (
    "The Series have no label in common, so they were paired by position, first with first; "
    "a subject column in the table, or .to_numpy() on each Series, makes the pairing explicit."
)


class PairedByPositionWarning(UserWarning):
    """Series without a common label were paired by their position."""


def require_same_labels(*samples) -> Optional[str]:
    """Check that pandas Series may be paired by position.

    Equal labels in equal order, and the plain index 0..n-1, may. Series of equal
    length without any common label (groups cut from one long table) may as well,
    with a warning; its text is returned for the notes of a result. Any other labels
    raise ``ValueError``. Anything that is not a Series is left alone.
    """
    import pandas as pd

    series = [s for s in samples if isinstance(s, pd.Series)]
    if len(series) < 2 or all(s.index.equals(pd.RangeIndex(len(s))) for s in series):
        return None
    if all(series[0].index.equals(other.index) for other in series[1:]):
        return None

    lengths = [len(s) for s in series]
    equal_length = len(set(lengths)) == 1
    labels = [_label_set(s.index) for s in series]
    if len(set().union(*labels)) == sum(map(len, labels)):
        if equal_length:
            warnings.warn(BY_POSITION, PairedByPositionWarning, stacklevel=3)
            return BY_POSITION
        raise ValueError(
            "The paired Series have no label in common and different lengths "
            f"({' and '.join(map(str, lengths))}): a subject column in the table shows which "
            "value has no partner."
        )
    raise ValueError(_other_labels(series, equal_length))


def _label_set(index) -> set:
    """The labels of *index*; every missing one counts as the same label."""
    import pandas as pd

    return {None if pd.api.types.is_scalar(x) and pd.isna(x) else x for x in index}


def _other_labels(series, equal_length: bool) -> str:
    """The error for labels that overlap but differ, with the ways that work here."""
    ways = []
    if not all(s.index.is_unique for s in series):
        ways.append("some labels occur more than once, so pair with a subject column in the table")
    elif len(series) == 2:
        ways.append('to pair by label pass a and b of `a, b = a.align(b, join="inner")`')
    else:
        ways.append(
            "to pair by label pass the columns of "
            f'`pandas.concat([...], axis=1, join="inner", keys=range({len(series)}))`'
        )
    if equal_length:
        ways.append("to pair by position pass .to_numpy() of each")
    return (
        "The paired Series have different labels or another order of them: "
        f"{'; '.join(ways)}."
    )


# EOF
