"""A long table without the names of its columns is refused, a wide one never."""

import numpy as np
import pandas as pd
import pytest

from scitex_stats._utils._long_table import refuse_long_table
from scitex_stats.tests.nonparametric import test_friedman as friedman
from scitex_stats.tests.parametric import test_anova_rm as anova_rm

_VALUES = np.random.default_rng(4).normal(size=(5, 4))
_LONG = pd.DataFrame(
    {"s": np.repeat(range(5), 4), "c": np.tile(range(4), 5), "v": _VALUES.ravel()}
)


@pytest.mark.parametrize("test", [anova_rm, friedman])
@pytest.mark.parametrize("columns", [["s", "c", "v"], ["c", "s", "v"], ["v", "s", "c"]])
@pytest.mark.parametrize("order", ["s", "c"])
def test_a_long_table_without_column_names_is_refused(test, columns, order):
    # Arrange
    table = _LONG.sort_values([order, "c" if order == "s" else "s"])[columns]
    says = "subject_col, condition_col and value_col"
    # Act
    refused = pytest.raises(ValueError, match=says)
    # Assert
    with refused:
        test(table)


@pytest.mark.parametrize("test", [anova_rm, friedman])
def test_the_same_table_with_its_column_names_gives_the_wide_result(test):
    # Arrange
    names = {"subject_col": "s", "condition_col": "c", "value_col": "v"}
    # Act
    long, wide = test(_LONG, **names), test(_VALUES)
    # Assert
    assert long["pvalue"] == pytest.approx(wide["pvalue"], rel=1e-12)


@pytest.mark.parametrize(
    "rows",
    [
        [[1, 2, 3], [2, 3, 4], [1, 1, 5], [2, 4, 4], [3, 3, 5], [1, 2, 2]],
        [[1, 1, 2]] * 6,
        [[1, 1, 3], [1, 2, 3], [2, 1, 4], [2, 2, 5]],
        [[3, 3, 3], [3, 4, 5], [3, 5, 5], [4, 4, 5], [4, 5, 5], [5, 5, 5]],
    ],
)
def test_ratings_in_a_wide_table_are_read_as_before(rows):
    # Arrange
    table = pd.DataFrame(rows)
    # Act
    refused = refuse_long_table(table)
    # Assert
    assert refused is None
