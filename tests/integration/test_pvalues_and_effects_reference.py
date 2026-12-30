"""Small-data effect and p-value checks against external implementations."""

import json

import numpy as np
import pandas as pd
import pingouin
import pytest
import statsmodels.api as sm
from click.testing import CliRunner
from scipy import stats

import scitex_stats as ss
from scitex_stats._cli import main
from scitex_stats._provenance import InputIntegrityError, as_float

X = [0, 0, 1, 3, 4]
Y = [2, 3, 5, 4, 7]


@pytest.mark.parametrize(
    "convert",
    [
        np.asarray,
        list,
        lambda x: [*x, None],
        lambda x: [*x, np.nan],
        lambda x: pd.Series([*x, None], dtype="Int64"),
    ],
)
def test_kendall_rejects_integer_conversion_that_would_create_ties(convert):
    # Arrange
    x = convert([2**53 + offset for offset in range(6)])
    y = [2, 1, 4, 3, 6, 5, 0][: len(x)]

    # Act
    def compare():
        return ss.run_test("kendall", x, y)

    # Assert
    with pytest.raises(
        InputIntegrityError, match="cannot be represented exactly as float64"
    ):
        compare()


def test_kendall_accepts_exactly_representable_large_integers():
    # Arrange
    x = 2 * np.arange(6)
    y = [2, 1, 4, 3, 6, 5]
    expected = stats.kendalltau(x, y)
    # Act
    result = ss.run_test("kendall", 2**53 + x, y)
    # Assert
    assert (result["statistic"], result["pvalue"]) == pytest.approx(expected)


def test_integer_outside_float_range_raises_input_integrity_error():
    # Arrange
    x = [1, 2, 10**400]

    # Act
    def compare():
        return ss.run_test("kendall", x, [1, 2, 3])

    # Assert
    with pytest.raises(
        InputIntegrityError, match="cannot be represented exactly as float64"
    ):
        compare()


def test_mixed_data_frame_rejects_integer_precision_loss():
    # Arrange
    data = pd.DataFrame({"integer": [2**53 + 1, 2], "float": [1.0, 3.0]})

    # Act
    def convert():
        return as_float(data)

    # Assert
    with pytest.raises(
        InputIntegrityError, match="cannot be represented exactly as float64"
    ):
        convert()


@pytest.mark.parametrize("method", ["pearson", "spearman", "kendall"])
def test_reported_coefficients_and_p_match_pingouin_with_ties(method):
    # Arrange
    ref = pingouin.corr(X, Y, method=method).iloc[0]
    p_key = "p_val" if "p_val" in ref else "p-val"
    # Act
    result = ss.run_test(method, data=X, data2=Y)
    # Assert
    assert (result["effect_size"], result["pvalue"]) == pytest.approx(
        (ref["r"], ref[p_key])
    )


def test_pearson_effect_and_p_preserve_separate_large_offsets(tmp_path):
    # Arrange
    # Both columns are translated, without changing the exact represented gaps.
    offset = 2**50
    a = [offset + v for v in X]
    b = [v - offset for v in Y]
    path = tmp_path / "offsets.csv"
    path.write_text("x,y\n" + "".join(f"{x},{y}\n" for x, y in zip(a, b)))
    ols = sm.OLS(Y, sm.add_constant(X)).fit()
    expected = (np.sqrt(ols.rsquared), ols.pvalues[1])
    # Act
    direct = ss.test_pearson(a, b)
    invoked = CliRunner().invoke(
        main, ["tests", "execute", "pearson", str(path), "--x", "x", "--y", "y"]
    )
    cli = json.loads(invoked.stdout)
    # Assert
    assert [(r["effect_size"], r["pvalue"]) for r in (direct, cli)] == [
        pytest.approx(expected, rel=1e-12)
    ] * 2


def test_one_sample_ks_forwards_parameters_to_a_callable():
    # Arrange
    x = [3.1, 3.8, 4.2, 4.5, 4.9]
    args = (4, 0.75)
    ref = stats.ks_1samp(x, stats.norm.cdf, args=args)
    # Act
    direct = ss.test_ks_1samp(x, cdf=stats.norm.cdf, args=args)
    dispatched = ss.run_test("ks_1samp", data=x, cdf="norm", args=args)
    # Assert
    assert [(r["statistic"], r["pvalue"]) for r in (direct, dispatched)] == [
        pytest.approx((ref.statistic, ref.pvalue), rel=1e-12)
    ] * 2


def test_two_sample_ks_reports_reference_distribution_distance_and_p():
    # Arrange
    ref = stats.ks_2samp(X, Y)
    # Act
    result = ss.run_test("ks_2samp", data=X, data2=Y)
    # Assert
    assert (result["statistic"], result["pvalue"]) == pytest.approx(
        (ref.statistic, ref.pvalue)
    )


def test_shapiro_reports_reference_w_and_p_on_small_tied_data():
    # Arrange
    x = [1, 1, 2, 3, 8]
    ref = stats.shapiro(x)
    # Act
    result = ss.run_test("shapiro", data=x)
    # Assert
    assert (result["statistic"], result["pvalue"]) == pytest.approx(
        (ref.statistic, ref.pvalue)
    )


def test_theil_sen_slope_and_interval_match_scipy_with_ties():
    # Arrange
    ref = stats.theilslopes(Y, X)
    # Act
    result = ss.test_theilsen(X, Y, verbose=False)
    # Assert
    assert (
        result["slope"],
        result["low_slope"],
        result["high_slope"],
    ) == pytest.approx((ref.slope, ref.low_slope, ref.high_slope))
