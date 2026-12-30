"""Two-way ANOVA with cells of unequal size, against R's printout and statsmodels.

Up to 1.3.0 the sums of squares of the main effects and the interaction overlapped
when the cells differed in size, and one missing value made every F 0 and every p 1.
"""

import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy import stats

from scitex_stats.tests.parametric import test_anova_2way as anova_2way

# D. Navarro, Learning Statistics with R, section 16.10 "Factorial ANOVA 3:
# unbalanced designs", the coffee data, with the output of Anova(mod, type = 2) and
# etaSquared(mod, type = 2): https://learningstatisticswithr.com/16-anova2.html
# The edition prints 10 random rows; https://bookdown.org/ekothe/navarro26/anova2.html
# prints 10 others. Rows 3 and 16, in neither, follow from the printed cell means
# (no milk, no sugar: 5.550 of 2; no milk, fake sugar: 4.650 of 4).
COFFEE = pd.DataFrame(
    [
        ("yes", "real", 4.6),
        ("no", "fake", 4.4),
        ("no", "fake", 3.9),
        ("yes", "real", 5.6),
        ("yes", "real", 5.1),
        ("no", "real", 5.5),
        ("yes", "none", 3.9),
        ("yes", "none", 3.5),
        ("yes", "none", 3.7),
        ("no", "fake", 5.6),
        ("no", "fake", 4.7),
        ("yes", "fake", 5.9),
        ("no", "real", 6.0),
        ("no", "real", 5.4),
        ("no", "real", 6.6),
        ("no", "none", 5.8),
        ("no", "none", 5.3),
        ("yes", "fake", 5.7),
    ],
    columns=["milk", "sugar", "babble"],
)
# sugar, milk, sugar:milk
COFFEE_F = [5.8238, 3.6279, 11.2769]
COFFEE_P = [0.017075, 0.081061, 0.001754]
COFFEE_PARTIAL_ETA2 = [0.4925493, 0.2321436, 0.6527155]

COUNTS = {
    "mild": [[5, 4], [6, 5]],
    "strong": [[12, 3], [3, 12]],
    "three by two": [[2, 7], [5, 3], [4, 9]],
    "two by four": [[3, 8, 2, 5], [6, 2, 9, 3]],
}


def _coffee(data=COFFEE):
    return anova_2way(data, factor_a="sugar", factor_b="milk", value="babble")


def _column(result, key):
    return [row[key] for row in result]


def _sample(counts, seed=0):
    rng = np.random.default_rng(seed)
    rows = [
        (f"a{i}", f"b{j}", rng.normal(0.8 * i - 0.5 * j + 0.4 * i * j, 1.0))
        for i, line in enumerate(counts)
        for j, n in enumerate(line)
        for _ in range(n)
    ]
    return pd.DataFrame(rows, columns=["a", "b", "y"])


def _run(data, **kwargs):
    return anova_2way(data, factor_a="a", factor_b="b", value="y", **kwargs)


def _statsmodels(data):
    return sm.stats.anova_lm(smf.ols("y ~ C(a) * C(b)", data).fit(), typ=2)


def test_f_values_are_those_printed_in_navarros_book():
    # Arrange
    expected = COFFEE_F
    # Act
    result = _coffee()
    # Assert
    assert _column(result, "statistic") == pytest.approx(expected, abs=5.1e-5)


def test_p_values_are_those_printed_in_navarros_book():
    # Arrange
    expected = COFFEE_P
    # Act
    result = _coffee()
    # Assert
    assert _column(result, "pvalue") == pytest.approx(expected, abs=5.1e-7)


def test_partial_eta_squared_is_that_printed_in_navarros_book():
    # Arrange
    expected = COFFEE_PARTIAL_ETA2
    # Act
    result = _coffee()
    # Assert
    assert _column(result, "effect_size") == pytest.approx(expected, abs=5.1e-8)


@pytest.mark.parametrize(
    "missing", [("yes", "real", np.nan), (None, "real", 5.0), ("yes", np.nan, 5.0)]
)
def test_a_row_with_a_missing_entry_leaves_the_printed_p_values(missing):
    # Arrange
    row = pd.DataFrame([missing], columns=COFFEE.columns)
    data = pd.concat([row, COFFEE], ignore_index=True)
    # Act
    result = _coffee(data)
    # Assert
    assert _column(result, "pvalue") == pytest.approx(COFFEE_P, abs=5.1e-7)


def test_the_result_says_how_many_rows_were_left_out():
    # Arrange
    row = pd.DataFrame([("yes", "real", np.nan)], columns=COFFEE.columns)
    # Act
    result = _coffee(pd.concat([COFFEE, row, row], ignore_index=True))
    # Assert
    assert {(r["n_obs"], r["n_dropped"]) for r in result} == {(18, 2)}


def test_missing_level_in_a_plain_list_is_not_a_level_of_its_own():
    # Arrange
    a = ["a", "a", "a", "b", "b", "b", None]
    b = ["x", "x", "y", "x", "y", "y", "x"]
    # Act
    result = anova_2way([1, 2, 4, 3, 7, 5, 9.0], factor_a=a, factor_b=b)
    # Assert
    assert (result[0]["df_effect"], result[0]["n_dropped"]) == (1, 1)


def test_the_result_names_the_type_of_the_sums_of_squares():
    # Arrange
    data = COFFEE
    # Act
    result = _coffee(data)
    # Assert
    assert _column(result, "ss_type") == [2, 2, 2]


def test_additive_cells_of_unequal_size_have_no_interaction():
    """The smallest case of the audit: F was 36, p was 6e-5."""
    # Arrange
    rows = [
        (a, b, mean + (1 if i % 2 else -1))
        for a, b, n, mean in [
            ("a", "x", 6, 0),
            ("a", "y", 2, 4),
            ("b", "x", 2, 4),
            ("b", "y", 6, 8),
        ]
        for i in range(n)
    ]
    # Act
    interaction = _run(pd.DataFrame(rows, columns=["a", "b", "y"]))[2]
    # Assert
    assert (interaction["statistic"], interaction["pvalue"]) == pytest.approx(
        (0, 1), abs=1e-12
    )


@pytest.mark.parametrize("name", COUNTS)
@pytest.mark.parametrize("seed", range(10))
def test_unequal_cells_agree_with_statsmodels(name, seed):
    # Arrange
    data = _sample(COUNTS[name], seed)
    table = _statsmodels(data)
    # Act
    result = _run(data)
    # Assert
    assert _column(result, "statistic") + _column(result, "pvalue") == pytest.approx(
        [*table["F"][:3], *table["PR(>F)"][:3]], rel=1e-7, abs=1e-12
    )


def test_one_missing_value_agrees_with_statsmodels():
    """The smallest case of the audit: every p was 1."""
    # Arrange
    data = pd.DataFrame(
        {
            "a": list("aabb" * 2),
            "b": list("xyxy" * 2),
            "y": [1, 2, 9, 10, 1.5, 2.5, 9.5, np.nan],
        }
    )
    table = _statsmodels(data.dropna())
    # Act
    result = _run(data)
    # Assert
    assert _column(result, "pvalue") == pytest.approx(
        list(table["PR(>F)"][:3]), rel=1e-7
    )


@pytest.mark.parametrize("shape", [(2, 2), (3, 2), (2, 4)])
def test_equal_cells_agree_with_the_textbook_formula(shape):
    # Arrange
    n = 5
    y = np.random.default_rng(3).normal(10, 2, (*shape, n))
    a, b = np.indices((*shape, n))[:2]
    grand, cell = y.mean(), y.mean(axis=2)
    ss = [
        n * shape[1] * np.sum((y.mean(axis=(1, 2)) - grand) ** 2),
        n * shape[0] * np.sum((y.mean(axis=(0, 2)) - grand) ** 2),
        n
        * np.sum(
            (cell - cell.mean(1, keepdims=True) - cell.mean(0, keepdims=True) + grand)
            ** 2
        ),
    ]
    df = [shape[0] - 1, shape[1] - 1, (shape[0] - 1) * (shape[1] - 1)]
    df_error = shape[0] * shape[1] * (n - 1)
    ms_error = np.sum((y - cell[..., None]) ** 2) / df_error
    # Act
    result = anova_2way(y, factor_a=a, factor_b=b)
    # Assert
    assert _column(result, "pvalue") == pytest.approx(
        [stats.f.sf(s / d / ms_error, d, df_error) for s, d in zip(ss, df)], rel=1e-9
    )


def test_a_large_constant_does_not_change_the_result():
    # Arrange
    data = _sample(COUNTS["strong"])
    moved = data.assign(y=data["y"].round(3) + 1e6)
    # Act
    result = _run(moved)
    # Assert
    assert _column(result, "pvalue") == pytest.approx(
        _column(_run(data.assign(y=data["y"].round(3))), "pvalue"), rel=1e-6
    )


def test_type_ii_inference_is_unchanged_by_a_large_offset_with_unequal_cells():
    # Arrange
    cells = {"ax": [0, 0, 1], "ay": [1, 1], "bx": [2, 2, 4, 4], "by": [2, 3, 3]}
    rows = [(a, b, value) for (a, b), values in cells.items() for value in values]
    data = pd.DataFrame([*rows, ("a", "y", np.nan)], columns=["a", "b", "y"])
    reference = _statsmodels(data.dropna())
    effects = reference.iloc[:3]
    eta_squared = effects["sum_sq"] / (effects["sum_sq"] + reference.iloc[-1]["sum_sq"])
    # Act
    results = _run(data.assign(y=data["y"] + 2**50), check_assumptions=False)
    # Assert
    assert [
        (row["statistic"], row["pvalue"], row["effect_size"]) for row in results
    ] == [
        pytest.approx(expected, rel=1e-12)
        for expected in zip(effects["F"], effects["PR(>F)"], eta_squared)
    ]


@pytest.mark.parametrize("shift", [0, -3])
def test_type_ii_keeps_residual_spread_when_cell_means_are_far_apart(shift):
    # Arrange
    a = np.repeat([0, 0, 1, 1], 3)
    b = np.repeat([0, 1, 0, 1], 3)
    y = np.array([1e17] * 3 + [1, 2, 3, 2, 3, 4, 3, 4, 5])
    # Each nonconstant cell contributes SSE=2. All three effect sums of
    # squares round to 3*(1e17 / 2)**2, with 1 effect and 8 residual df.
    expected_f = 3 * (1e17 / 2) ** 2 / (6 / 8)
    expected_p = stats.f.sf(expected_f, 1, 8)
    # Act
    result = anova_2way(
        np.roll(y, shift),
        factor_a=np.roll(a, shift),
        factor_b=np.roll(b, shift),
        check_assumptions=False,
    )
    # Assert
    assert [(row["statistic"], row["pvalue"]) for row in result] == [
        pytest.approx((expected_f, expected_p), rel=1e-12, abs=0)
    ] * 3


@pytest.mark.parametrize(
    "y, a, b, message",
    [
        ([1, 2, 3, 4], [0] * 4, [0, 0, 1, 1], "at least two levels"),
        ([1, 2, 3, 4], [0, 0, 1, 1], [0] * 4, "at least two levels"),
        ([1, 2, np.nan], [0, 0, 1], [0, 1, 1], "at least two levels"),
        ([1, 2, 3, 4, 5], [0, 0, 1, 1, 1], [0, 1, 1, 1, 1], "Empty cells"),
        ([1, 2, 3, 4], [0, 0, 1, 1], [0, 1, 0, 1], "residual degrees of freedom"),
        ([0.1] * 6 + [3, 3], [0] * 4 + [1] * 4, [0, 0, 1, 1] * 2, "spread within"),
        ([1, 2, 3, 4, 5, 6, 7, np.inf], [0] * 4 + [1] * 4, [0, 0, 1, 1] * 2, "finite"),
    ],
)
def test_a_design_without_an_f_test_is_refused(y, a, b, message):
    # Arrange
    # Act
    # Assert
    with pytest.raises(ValueError, match=message):
        anova_2way(y, factor_a=a, factor_b=b)
