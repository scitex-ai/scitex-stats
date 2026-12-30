"""A long table must not be read as a wide one."""

from __future__ import annotations

import warnings
from itertools import combinations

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


#: From here on rows count in any order. Ratings on a scale of three to five points can hold
#: every pair of two columns exactly once by chance: 0.8 % of tables of 6 rows, 0.09 % of 9
#: rows, below 0.002 % from 10 rows on (for two columns of independent, even ratings).
ANY_ORDER_ROWS = 10

#: More columns than this are measurements, not the few that name a value.
MOST_COLUMNS = 6


def _crossed(a: np.ndarray, b: np.ndarray) -> bool:
    """Whether every label of ``a`` meets every label of ``b`` exactly once."""
    if pd.isna(a).any() or pd.isna(b).any():
        return False
    a, b = pd.factorize(a)[0], pd.factorize(b)[0]
    n_a, n_b = a.max() + 1, b.max() + 1
    return bool(
        min(n_a, n_b) >= 2
        and n_a * n_b == len(a)
        and len(np.unique(a.astype(np.int64) * n_b + b)) == len(a)
    )


def one_text_one_number(table: pd.DataFrame):
    """(text column, number column) of a table of just these two, else None."""
    if table.shape[1] != 2:
        return None
    text, number = [], []
    for name in table.columns:
        cells = table[name]
        if pd.to_numeric(cells, errors="coerce").notna().any():
            number.append(name)
        elif (cells.notna() & (cells.astype(str).str.strip() != "")).any():
            text.append(name)
    return (str(text[0]), str(number[0])) if len(text) == len(number) == 1 else None


def looks_long(table: pd.DataFrame) -> bool:
    """Whether two columns of ``table`` name a subject and a condition, one row for each value."""
    n_rows, n_columns = table.shape
    if not 3 <= n_columns <= MOST_COLUMNS or n_rows < 6:
        return False
    columns = [table.iloc[:, i].to_numpy() for i in range(n_columns)]
    if n_rows >= ANY_ORDER_ROWS:
        return any(_crossed(a, b) for a, b in combinations(columns, 2))
    return any(_blocks(a, b) or _blocks(b, a) for a, b in combinations(columns, 2))


def names_given(data: pd.DataFrame, **names: str | None) -> bool:
    """Whether the columns of a long table are named: all of them, and all in ``data``.

    ``ValueError`` when only some are given or one is not a column. The table was read as
    a wide one then, without a word, and its labels counted as measurements.
    """
    missing = [name for name, column in names.items() if column is None]
    if len(missing) == len(names):
        return False
    if missing:
        raise ValueError(
            f"A long table needs {', '.join(names)}; missing: {', '.join(missing)}"
        )
    unknown = [f"{name}={column!r}" for name, column in names.items() if column not in data.columns]
    if unknown:
        raise ValueError(f"No such column: {', '.join(unknown)}. The table has {list(data.columns)}")
    return True


def _small_named_long_table(data: pd.DataFrame, names: tuple[str, str, str]) -> bool:
    """Check named roles when a small numeric table is ambiguous by shape alone."""
    if (
        not 4 <= len(data) < ANY_ORDER_ROWS
        or data.shape[1] > MOST_COLUMNS
        or not data.columns.is_unique
    ):
        return False
    subject, condition, value = (name.removesuffix("_col") for name in names)
    if not {subject, condition, value}.issubset(data.columns):
        return False
    return _crossed(data[subject].to_numpy(), data[condition].to_numpy())


def refuse_long_table(
    data,
    names: tuple[str, str, str] = ("subject_col", "condition_col", "value_col"),
) -> None:
    """Raise if the table ``data`` has one row for each value; warn if it is an array.

    Read as a wide table its subject numbers would count as measurements. A long table is
    known by two columns whose labels meet each other exactly once, in any order of the
    rows. Below ten rows this requires consecutive blocks or columns named for their
    long-table roles, since a few ratings can otherwise match by chance. An array is read
    as it stands, which leaves a way for a wide table that looks long.
    """
    is_table = isinstance(data, pd.DataFrame)
    if not is_table and np.ndim(data) != 2:
        return
    table = data if is_table else pd.DataFrame(np.asarray(data))
    if not (looks_long(table) or (is_table and _small_named_long_table(table, names))):
        return
    says = "This looks like a long table (one row for each value). "
    if is_table:
        raise ValueError(
            f"{says}Name its columns with {names[0]}, {names[1]} and {names[2]}, or give a wide "
            "table with one row for each subject and one column for each condition. If it "
            "is a wide table, give it as an array: data.to_numpy()"
        )
    warnings.warn(
        f"{says}It is read as a wide one: every column counts as a condition. For a long table "
        f"give a DataFrame and name its columns with {names[0]}, {names[1]} and {names[2]}",
        UserWarning,
        stacklevel=3,
    )


# EOF
