"""Cross-surface checks for common parametric tests on small, incomplete samples."""

import csv
import json

import numpy as np
import pytest
from click.testing import CliRunner
from scipy import stats

import scitex_stats as ss
from scitex_stats._cli import main

X = [1.0, 1.0, None, 2.0, 3.0]
Y = [0.0, 9.0, 2.0, 14.0, None]
Z = [5.0, 6.0, None, 5.0, 4.0]


def _csv_result(tmp_path, name, columns, *flags):
    path = tmp_path / "samples.csv"
    with path.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        writer.writerows(zip(*columns.values()))
    result = CliRunner().invoke(main, ["tests", "execute", name, str(path), *flags])
    if result.exit_code:
        raise RuntimeError(result.output)
    return json.loads(result.stdout)


@pytest.mark.parametrize(
    "test", ["ttest_ind", "ttest_welch", "ttest_rel", "ttest_1samp"]
)
def test_t_tests_agree_with_scipy_on_ties_and_missing_values(tmp_path, test):
    # Arrange
    x, y = np.asarray([X, Y], dtype=float)
    kwargs = {"alternative": "less"}
    if test == "ttest_1samp":
        samples = (X,)
        direct = ss.test_ttest_1samp
        opts = {"popmean": 2}
        flags = ["--x", "x", "--popmean", "2"]
        ref = stats.ttest_1samp(x, 2, alternative="less", nan_policy="omit")
    elif test == "ttest_rel":
        samples = (X, Y)
        direct = ss.test_ttest_rel
        opts = {}
        flags = ["--x", "x", "--y", "y"]
        ref = stats.ttest_rel(x, y, alternative="less", nan_policy="omit")
    else:
        samples = (X, Y)
        direct = ss.test_ttest_ind
        opts = {"equal_var": test == "ttest_ind"}
        flags = ["--x", "x", "--y", "y"]
        ref = stats.ttest_ind(x, y, alternative="less", nan_policy="omit", **opts)
    # Act
    results = [
        direct(*samples, **kwargs, **opts),
        ss.run_test(test, *samples, **kwargs, **opts),
        _csv_result(tmp_path, test, {"x": X, "y": Y}, *flags, "--alternative", "less"),
    ]
    # Assert
    assert [
        tuple(row[key] for key in ("statistic", "pvalue", "df")) for row in results
    ] == [pytest.approx((ref.statistic, ref.pvalue, ref.df))] * 3


@pytest.mark.parametrize(
    ("test", "fn", "reference"),
    [
        ("anova", ss.test_anova, (1.5, 0.2740158504161702, 2, 9)),
        (
            "welch_anova",
            ss.test_welch_anova,
            (12.14721769339157, 0.010382887170748471, 2, 5.322094303571183),
        ),
    ],
)
def test_omnibus_tests_match_reference_with_unequal_variances(
    tmp_path, test, fn, reference
):
    # Arrange
    # SciPy f_oneway(..., nan_policy="omit") with equal_var=True or False.
    # Welch's denominator df is (k² − 1) / (3 * sum((1 − w_i/sum(w))²/(n_i − 1))).
    groups = [X, Y, Z]
    keys = ("statistic", "pvalue", "df_between", "df_within")
    # Act
    results = [
        fn(groups),
        ss.run_test(test, groups=groups),
        _csv_result(tmp_path, test, {"x": X, "y": Y, "z": Z}, "--groups", "x,y,z"),
    ]
    # Assert
    assert [tuple(row[key] for key in keys) for row in results] == [
        pytest.approx(reference)
    ] * 3


@pytest.mark.parametrize("test", ["ttest_ind", "ttest_welch", "ttest_1samp"])
def test_resolved_spread_is_retained_with_a_large_offset(tmp_path, test):
    # Arrange
    offset = float(2**50)
    x, y = np.array([0.0, 1.0, 3.0, 4.0]), np.array([0.0, 2.0, 5.0, 5.0])
    columns = {"x": x + offset, "y": y + offset}
    if test == "ttest_1samp":
        ref = stats.ttest_1samp(x, 0)
        result = ss.test_ttest_1samp(columns["x"], popmean=offset)
        flags = ["--x", "x", "--popmean", str(offset)]
    else:
        equal_var = test == "ttest_ind"
        ref = stats.ttest_ind(x, y, equal_var=equal_var)
        result = ss.test_ttest_ind(columns["x"], columns["y"], equal_var=equal_var)
        flags = ["--x", "x", "--y", "y"]
    # Act
    cli = _csv_result(tmp_path, test, columns, *flags)
    # Assert
    assert [(row["statistic"], row["pvalue"]) for row in (result, cli)] == [
        pytest.approx((ref.statistic, ref.pvalue))
    ] * 2


def test_pooled_cohens_d_exists_when_one_group_is_a_singleton(tmp_path):
    # Arrange
    x, y = [1.0, None, None], [2.0, 3.0, 4.0]
    # The mean difference is −2 and all 2 pooled residual df come from y, SD 1.
    # Act
    direct = ss.test_ttest_ind(x, y, verbose=True)
    dispatched = ss.run_test("ttest_ind", x, y)
    cli = _csv_result(tmp_path, "ttest_ind", {"x": x, "y": y}, "--x", "x", "--y", "y")
    # Assert
    assert [row["effect_size"] for row in (direct, dispatched, cli)] == [-2.0] * 3


@pytest.mark.parametrize(
    "test", ["ttest_ind", "ttest_welch", "ttest_rel", "ttest_1samp"]
)
def test_t_test_and_effect_agree_after_removing_common_offset(tmp_path, test):
    # Arrange
    x, y = np.array([0.0, 0.0, 1.0]), np.array([0.0, 1.0, 1.0])
    origin = 2**50
    columns = {"x": x + origin, "y": y + origin}
    samples = tuple(columns.values())
    options = {}
    if test == "ttest_1samp":
        ref = stats.ttest_1samp(x, 0)
        effect = np.mean(x) / np.std(x, ddof=1)
        samples = samples[:1]
        options = {"popmean": origin}
        flags = ["--x", "x", "--popmean", str(origin)]
    elif test == "ttest_rel":
        ref = stats.ttest_rel(x, y)
        effect = np.mean(x - y) / np.std(x - y, ddof=1)
        flags = ["--x", "x", "--y", "y"]
    else:
        ref = stats.ttest_ind(x, y, equal_var=test == "ttest_ind")
        effect = (np.mean(x) - np.mean(y)) / np.sqrt(
            (np.var(x, ddof=1) + np.var(y, ddof=1)) / 2
        )
        flags = ["--x", "x", "--y", "y"]
    # Act
    results = [
        ss.run_test(test, *samples, **options),
        _csv_result(tmp_path, test, columns, *flags),
    ]
    # Assert
    assert [(r["statistic"], r["pvalue"], r["effect_size"]) for r in results] == [
        pytest.approx((ref.statistic, ref.pvalue, effect), rel=1e-12)
    ] * 2


@pytest.mark.parametrize("test", ["brunner_munzel", "ks_1samp", "ks_2samp"])
def test_distribution_tests_match_reference_after_missing_value_omission(
    tmp_path, test
):
    # Arrange
    x = [0.0, 0.0, None, 2.0, 3.0]
    y = [0.0, 1.0, 4.0, None, 5.0]
    clean_x, clean_y = [v for v in x if v is not None], [v for v in y if v is not None]
    samples, flags = (x, y), ["--x", "x", "--y", "y"]
    if test == "ks_1samp":
        ref = stats.ks_1samp(clean_x, stats.norm.cdf)
        samples, flags = (x,), ["--x", "x"]
    elif test == "ks_2samp":
        ref = stats.ks_2samp(clean_x, clean_y)
    else:
        ref = stats.brunnermunzel(clean_x, clean_y)
    # Act
    results = [
        getattr(ss, f"test_{test}")(*samples),
        ss.run_test(test, *samples),
        _csv_result(tmp_path, test, {"x": x, "y": y}, *flags),
    ]
    # Assert
    assert [(r["statistic"], r["pvalue"]) for r in results] == [
        pytest.approx((ref.statistic, ref.pvalue))
    ] * 3


@pytest.mark.parametrize(
    ("test", "reference"),
    [
        ("anova", (13 / 9, 0.307546875)),
        ("welch_anova", (0.903954802259887, 0.47895163347718994)),
    ],
)
def test_large_offset_does_not_change_anova_or_eta_squared(tmp_path, test, reference):
    # Arrange
    # SciPy f_oneway on the original groups before adding a common origin.
    groups = np.array([[0.0, 0.0, 1.0], [0.0, 1.0, 1.0], [0.0, 2.0, 3.0]]) + 2**50
    columns = dict(zip(("x", "y", "z"), groups))
    # Classical SS(between) / SS(total), also the reported Welch effect.
    eta_squared = (13 / 9 * 2) / (13 / 9 * 2 + 6)
    # Act
    results = [
        getattr(ss, f"test_{test}")(groups),
        ss.run_test(test, groups=list(groups)),
        _csv_result(tmp_path, test, columns, "--groups", "x,y,z"),
    ]
    # Assert
    assert [(r["statistic"], r["pvalue"], r["effect_size"]) for r in results] == [
        pytest.approx((*reference, eta_squared), rel=1e-12)
    ] * 3


@pytest.mark.parametrize(
    ("test", "fn", "samples", "flags", "message"),
    [
        (
            "ttest_1samp",
            ss.test_ttest_1samp,
            ([1, None],),
            ("--x", "x"),
            "at least two observations",
        ),
        (
            "ttest_rel",
            ss.test_ttest_rel,
            ([1, None], [2, 3]),
            ("--x", "x", "--y", "y"),
            "at least two complete pairs",
        ),
        (
            "ttest_welch",
            ss.test_ttest_ind,
            ([1, None], [2, 3]),
            ("--x", "x", "--y", "y"),
            "at least two observations per sample",
        ),
        (
            "ttest_ind",
            ss.test_ttest_ind,
            ([1, None], [None, 3]),
            ("--x", "x", "--y", "y"),
            "at least three observations",
        ),
    ],
)
def test_t_test_with_no_error_degrees_of_freedom_has_a_clear_error(
    tmp_path, test, fn, samples, flags, message
):
    # Arrange
    columns = dict(zip(("x", "y"), samples))
    options = {"equal_var": False} if test == "ttest_welch" else {}
    errors = []
    # Act
    for call in (
        lambda: fn(*samples, **options),
        lambda: _csv_result(tmp_path, test, columns, *flags),
    ):
        try:
            call()
        except (ValueError, RuntimeError) as exc:
            errors.append(str(exc))
    # Assert
    assert [message in error for error in errors] == [True, True]


@pytest.mark.parametrize("test", ["friedman", "anova_rm"])
def test_repeated_measures_matches_reference_and_counts_dropped_rows(tmp_path, test):
    # Arrange
    matrix = np.array([[1, 2, 3], [2, 1, 5], [1, 2, 2], [np.nan, 3, 2], [5, 4, 6]])
    complete = matrix[[0, 1, 2, 4]]
    if test == "friedman":
        statistic, pvalue = stats.friedmanchisquare(*complete.T)
        direct = ss.test_friedman(matrix)
    else:
        # Hand fixed-block partition of these 4 × 3 observations:
        # SS(condition) = 49/6, SS(error) = 31/6, df = (2, 6).
        statistic = (49 / 6 / 2) / (31 / 6 / 6)
        pvalue = stats.f.sf(statistic, 2, 6)
        direct = ss.test_anova_rm(matrix)
    # Act
    dispatched = ss.run_test(test, groups=list(matrix.T))
    cli = _csv_result(
        tmp_path, test, dict(zip(("x", "y", "z"), matrix.T)), "--groups", "x,y,z"
    )
    fields = ("statistic", "pvalue", "n_subjects", "n_dropped")
    # Assert
    assert [tuple(row[key] for key in fields) for row in (direct, dispatched, cli)] == [
        pytest.approx((statistic, pvalue, 4, 1))
    ] * 3
