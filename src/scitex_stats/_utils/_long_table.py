"""A long table must not be read as a wide one."""

from __future__ import annotations

import numpy as np
import pandas as pd


def _blocks(outer: np.ndarray, inner: np.ndarray) -> bool:
    """Whether ``outer`` stands in equal runs and ``inner`` repeats the same labels in each."""
    m = 1
    while m < len(outer) and outer[m] == outer[0]:
        m += 1
    if m < 2 or m == len(outer) or len(outer) % m:
        return False
    runs, labels = outer.reshape(-1, m), inner.reshape(-1, m)
    return bool(
        (runs == runs[:, :1]).all()
        and len(set(runs[:, 0])) == len(runs)
        and (labels == labels[0]).all()
        and len(set(labels[0])) == m
    )


def refuse_long_table(data: pd.DataFrame) -> None:
    """Raise if ``data`` has the form subject, condition, value, one row for each value.

    Read as a wide table its subject numbers would count as measurements. Only the
    unmistakable form is refused: three columns, at least six rows, one label column in
    equal runs and the other repeating the same labels in every run.
    """
    if data.shape[1] != 3 or len(data) < 6:
        return
    columns = [data.iloc[:, i].to_numpy() for i in range(3)]
    for i in range(3):
        for j in range(3):
            if i != j and _blocks(columns[i], columns[j]):
                raise ValueError(
                    "This looks like a long table (one row for each value). Name its "
                    "columns with subject_col, condition_col and value_col, or give a wide "
                    "table with one row for each subject and one column for each condition"
                )


# EOF
