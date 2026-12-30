"""Cross-surface checks for common parametric tests on small, incomplete samples."""

import csv
import json
from functools import partial

import numpy as np
import pytest
from click.testing import CliRunner
from scipy import stats

import scitex_stats as ss
from scitex_stats._cli import main

X = [1.0, 1.0, None, 2.0, 3.0]
Y = [0.0, 9.0, 2.0, 14.0, None]
Z = [5.0, 6.0, None, 5.0, 4.0]
PAIR_FLAGS = ("--x", "x", "--y", "y")
OFFSET = float(2**50)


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
    ("test", "direct", "reference", "samples", "options", "flags"),
    [
        (
            "ttest_ind",
            ss.test_ttest_ind,
            stats.ttest_ind,
            (X, Y),
            {"equal_var": True},
            PAIR_FLAGS,
        ),
        (
            "ttest_welch",
            ss.test_ttest_ind,
            stats.ttest_ind,
            (X, Y),
            {"equal_var": False},
            PAIR_FLAGS,
        ),
        ("ttest_rel", ss.test_ttest_rel, stats.ttest_rel, (X, Y), {}, PAIR_FLAGS),
        (
            "ttest_1samp",
            ss.test_ttest_1samp,
            stats.ttest_1samp,
            (X,),
            {"popmean": 2},
            ("--x", "x", "--popmean", "2"),
        ),
    ],
)
def test_t_tests_agree_with_scipy_on_ties_and_missing_values(
    tmp_path, test, direct, reference, samples, options, flags
):
    # Arrange
    kwargs = {"alternative": "less", **options}
    ref = reference(*np.asarray(samples, dtype=float), nan_policy="omit", **kwargs)
    # Act
    results = [
        direct(*samples, **kwargs),
        ss.run_test(test, *samples, **kwargs),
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


@pytest.mark.parametrize(
    (
        "test",
        "direct",
        "reference",
        "sample_names",
        "options",
        "reference_options",
        "flags",
    ),
    [
        (
            "ttest_ind",
            ss.test_ttest_ind,
            stats.ttest_ind,
            ("x", "y"),
            {"equal_var": True},
            {"equal_var": True},
            PAIR_FLAGS,
        ),
        (
            "ttest_welch",
            ss.test_ttest_ind,
            stats.ttest_ind,
            ("x", "y"),
            {"equal_var": False},
            {"equal_var": False},
            PAIR_FLAGS,
        ),
        (
            "ttest_1samp",
            ss.test_ttest_1samp,
            stats.ttest_1samp,
            ("x",),
            {"popmean": OFFSET},
            {"popmean": 0},
            ("--x", "x", "--popmean", str(OFFSET)),
        ),
    ],
)
def test_resolved_spread_is_retained_with_a_large_offset(
    tmp_path, test, direct, reference, sample_names, options, reference_options, flags
):
    # Arrange
    centered = {
        "x": np.array([0.0, 1.0, 3.0, 4.0]),
        "y": np.array([0.0, 2.0, 5.0, 5.0]),
    }
    columns = {key: values + OFFSET for key, values in centered.items()}
    ref = reference(*(centered[key] for key in sample_names), **reference_options)
    # Act
    result = direct(*(columns[key] for key in sample_names), **options)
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


def _standardized_mean(sample):
    return np.mean(sample) / np.std(sample, ddof=1)


def _paired_effect(x, y):
    return _standardized_mean(x - y)


def _pooled_effect(x, y):
    return (np.mean(x) - np.mean(y)) / np.sqrt(
        (np.var(x, ddof=1) + np.var(y, ddof=1)) / 2
    )


@pytest.mark.parametrize(
    ("test", "reference", "effect_fn", "n_samples", "options", "flags"),
    [
        (
            "ttest_ind",
            partial(stats.ttest_ind, equal_var=True),
            _pooled_effect,
            2,
            {},
            PAIR_FLAGS,
        ),
        (
            "ttest_welch",
            partial(stats.ttest_ind, equal_var=False),
            _pooled_effect,
            2,
            {},
            PAIR_FLAGS,
        ),
        ("ttest_rel", stats.ttest_rel, _paired_effect, 2, {}, PAIR_FLAGS),
        (
            "ttest_1samp",
            partial(stats.ttest_1samp, popmean=0),
            _standardized_mean,
            1,
            {"popmean": OFFSET},
            ("--x", "x", "--popmean", str(int(OFFSET))),
        ),
    ],
)
def test_t_test_and_effect_agree_after_removing_common_offset(
    tmp_path, test, reference, effect_fn, n_samples, options, flags
):
    # Arrange
    x, y = np.array([0.0, 0.0, 1.0]), np.array([0.0, 1.0, 1.0])
    columns = {"x": x + OFFSET, "y": y + OFFSET}
    samples = tuple(columns.values())[:n_samples]
    centered = (x, y)[:n_samples]
    ref = reference(*centered)
    effect = effect_fn(*centered)
    # Act
    results = [
        ss.run_test(test, *samples, **options),
        _csv_result(tmp_path, test, columns, *flags),
    ]
    # Assert
    assert [(r["statistic"], r["pvalue"], r["effect_size"]) for r in results] == [
        pytest.approx((ref.statistic, ref.pvalue, effect), rel=1e-12)
    ] * 2


@pytest.mark.parametrize(
    ("test", "reference", "n_samples", "flags"),
    [
        ("brunner_munzel", stats.brunnermunzel, 2, PAIR_FLAGS),
        ("ks_1samp", partial(stats.ks_1samp, cdf=stats.norm.cdf), 1, ("--x", "x")),
        ("ks_2samp", stats.ks_2samp, 2, PAIR_FLAGS),
    ],
)
def test_distribution_tests_match_reference_after_missing_value_omission(
    tmp_path, test, reference, n_samples, flags
):
    # Arrange
    x = [0.0, 0.0, None, 2.0, 3.0]
    y = [0.0, 1.0, 4.0, None, 5.0]
    clean_x, clean_y = [v for v in x if v is not None], [v for v in y if v is not None]
    samples = (x, y)[:n_samples]
    ref = reference(*(clean_x, clean_y)[:n_samples])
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


def _repeated_measures_results(tmp_path, matrix, test, direct):
    dispatched = ss.run_test(test, groups=list(matrix.T))
    cli = _csv_result(
        tmp_path, test, dict(zip(("x", "y", "z"), matrix.T)), "--groups", "x,y,z"
    )
    fields = ("statistic", "pvalue", "n_subjects", "n_dropped")
    return [
        tuple(row[key] for key in fields) for row in (direct(matrix), dispatched, cli)
    ]


@pytest.fixture
def repeated_measures_matrix():
    return np.array([[1, 2, 3], [2, 1, 5], [1, 2, 2], [np.nan, 3, 2], [5, 4, 6]])


def test_friedman_matches_reference_and_counts_dropped_rows(
    tmp_path, repeated_measures_matrix
):
    # Arrange
    complete = repeated_measures_matrix[[0, 1, 2, 4]]
    expected = stats.friedmanchisquare(*complete.T)
    # Act
    results = _repeated_measures_results(
        tmp_path, repeated_measures_matrix, "friedman", ss.test_friedman
    )
    # Assert
    assert results == [pytest.approx((*expected, 4, 1))] * 3


def test_repeated_measures_anova_matches_reference_and_counts_dropped_rows(
    tmp_path, repeated_measures_matrix
):
    # Arrange
    # Hand fixed-block partition of these 4 × 3 observations:
    # SS(condition) = 49/6, SS(error) = 31/6, df = (2, 6).
    statistic = (49 / 6 / 2) / (31 / 6 / 6)
    expected = statistic, stats.f.sf(statistic, 2, 6)
    # Act
    results = _repeated_measures_results(
        tmp_path, repeated_measures_matrix, "anova_rm", ss.test_anova_rm
    )
    # Assert
    assert results == [pytest.approx((*expected, 4, 1))] * 3
