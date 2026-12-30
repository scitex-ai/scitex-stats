"""A long table without the names of its columns is refused, a wide one never."""

import numpy as np
import pandas as pd
import pytest

from scitex_stats._utils._long_table import looks_long, refuse_long_table
from scitex_stats.tests.agreement import test_icc as icc
from scitex_stats.tests.agreement import test_kendalls_w as kendalls_w
from scitex_stats.tests.categorical import test_cochran_q as cochran_q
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


_SHUFFLED = _LONG.sample(frac=1, random_state=2)
_BY_NAME = {
    anova_rm: ("subject_col", "condition_col", "value_col"),
    friedman: ("subject_col", "condition_col", "value_col"),
    cochran_q: ("subject_col", "condition_col", "value_col"),
    icc: ("subj_col", "rater_col", "score_col"),
    kendalls_w: ("subj_col", "rater_col", "score_col"),
}


@pytest.mark.parametrize("test", [anova_rm, friedman, icc, kendalls_w])
def test_small_shuffled_long_table_with_role_names_is_refused(test):
    # Arrange
    names = [name.removesuffix("_col") for name in _BY_NAME[test]]
    values = np.array([[4, 5, 8], [6, 8, 9], [7, 8, 12]])
    table = pd.DataFrame(
        {
            names[0]: np.repeat([1, 2, 3], 3),
            names[1]: np.tile([1, 2, 3], 3),
            names[2]: values.ravel(),
        }
    ).iloc[[0, 4, 8, 3, 7, 2, 6, 1, 5]]
    # Act
    # Assert
    with pytest.raises(ValueError, match="looks like a long table"):
        test(table)


def test_small_wide_table_can_have_columns_with_role_names():
    # Arrange
    values = np.array(
        [
            [1, 3, 5, 2, 4, 3, 4],
            [2, 3, 2, 4, 1, 3, 5],
            [1, 4, 4, 2, 3, 5, 2],
            [2, 4, 2, 5, 3, 1, 4],
        ]
    )
    table = pd.DataFrame(
        values, columns=["subject", "condition", "value", "d", "e", "f", "g"]
    )
    # Act
    result = friedman(table)
    # Assert
    assert result["pvalue"] == pytest.approx(friedman(values)["pvalue"])


@pytest.mark.parametrize("test", [anova_rm, friedman, icc, kendalls_w])
@pytest.mark.parametrize(
    "table",
    [
        _SHUFFLED,
        _LONG.assign(age=np.repeat([31, 45, 28, 60, 52], 4)),
        _SHUFFLED.assign(site=1)[["site", "v", "c", "s"]],
    ],
    ids=["shuffled", "a fourth column", "both"],
)
def test_a_long_table_is_refused_in_any_order_and_beside_other_columns(test, table):
    # Arrange
    says = f"long table .* {_BY_NAME[test][0]}, "
    # Act
    # Assert
    with pytest.raises(ValueError, match=says):
        test(table)


@pytest.mark.parametrize("test", [anova_rm, friedman, icc, kendalls_w])
def test_a_long_table_as_an_array_gives_a_warning(test):
    # Arrange
    array = _SHUFFLED.to_numpy()
    # Act
    # Assert
    with pytest.warns(UserWarning, match="looks like a long table"):
        test(array)


@pytest.mark.parametrize("test", list(_BY_NAME))
def test_a_mistyped_column_is_named(test):
    # Arrange
    names = dict(zip(_BY_NAME[test], ["s", "c", "score"]))
    # Act
    # Assert
    with pytest.raises(ValueError, match="No such column: .*_col='score'"):
        test(_LONG, **names)


@pytest.mark.parametrize("test", list(_BY_NAME))
def test_two_names_of_three_are_not_enough(test):
    # Arrange
    names = dict(zip(_BY_NAME[test][:2], ["s", "c"]))
    # Act
    # Assert
    with pytest.raises(ValueError, match=f"missing: {_BY_NAME[test][2]}"):
        test(_LONG, **names)


def test_ratings_of_genuine_wide_tables_are_not_taken_for_labels():
    # Arrange
    rng = np.random.default_rng(6)
    tables = [
        pd.DataFrame(rng.integers(1, points + 1, (rows, columns)))
        for points in (2, 3, 4, 5, 7)
        for rows in (10, 12, 16, 20, 25)
        for columns in (3, 5)
        for _ in range(12)
    ]
    # Act
    taken = [table for table in tables if looks_long(table)]
    # Assert
    assert taken == []


# EOF
