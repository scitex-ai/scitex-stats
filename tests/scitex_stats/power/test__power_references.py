"""Power and sample size against printed output of G*Power and R, and statsmodels.

Up to 1.3.0 a one-sided t-test reported the power for the opposite direction, and a sample
size beyond the search range (10,000 per group; ANOVA 1,000; chi-square 10,000) was
answered with the end of the range.
"""

from math import ceil, sqrt

import numpy as np
import pytest
from scipy import stats
from statsmodels.stats.power import (
    FTestAnovaPower,
    GofChisquarePower,
    TTestIndPower,
    TTestPower,
)

import scitex_stats as ss
from scitex_stats.power import power_analysis, power_ttest, sample_size_ttest

TYPES = {"one-sample": TTestPower(), "paired": TTestPower(), "two-sample": TTestIndPower()}
STATSMODELS_SIDE = {"two-sided": "two-sided", "greater": "larger", "less": "smaller"}

# ----------------------------------------------------------- printed examples
UCLA = "https://stats.oarc.ucla.edu/gpower/"
R_PWR = "https://cran.r-project.org/web/packages/pwr/vignettes/pwr-vignette.html"
D_DIET = 10 / sqrt((15**2 + 17**2) / 2)

G_POWER = [
    # power-analysis-for-two-group-independent-sample-t-test: means 0 and 10, SD 15 and 17
    (dict(effect_size=D_DIET, n1=30, n2=30), 0.661223),
    (dict(effect_size=D_DIET, n1=40, n2=20), 0.610252),
    # power-analysis-for-one-sample-t-test: means 850 and 810, SD 50, n = 10
    (dict(effect_size=0.8, n=10, test_type="one-sample"), 0.616233),
    # power-analysis-for-paired-sample-t-test: difference 5, SD 10, n = 35; two tails, one tail
    (dict(effect_size=0.5, n=35, test_type="paired"), 0.819536),
    (dict(effect_size=0.5, n=35, test_type="paired", alternative="greater"), 0.894991),
    (dict(effect_size=-0.5, n=35, test_type="paired", alternative="less"), 0.894991),
]
R_POWER = [
    (dict(effect_size=0.5, n1=30, n2=30), 0.4778965),
    (dict(effect_size=0.32, n=24, test_type="paired", alternative="greater"), 0.4508691),
]
R_SIZE = [
    # (call, n printed by pwr.t.test before rounding up)
    (dict(effect_size=0.5), 63.76561),
    (dict(effect_size=0.75 / 2.25), 142.2462),
    (dict(effect_size=0.5 / 2.25, power=0.9, test_type="one-sample", alternative="greater"), 174.7796),
    (dict(effect_size=0.32, test_type="paired", alternative="greater"), 61.75209),
    (dict(effect_size=0.08 / (0.1 * sqrt(2)), test_type="paired", alternative="greater"), 20.74232),
]
W_COINS = 0.2886751
R_ANALYSIS = [
    # pwr.anova.test and pwr.chisq.test (df = n_groups - 1)
    (dict(test_type="anova", effect_size=0.25, n_groups=3, alpha=0.01, power=0.9), 94.48714),
    (dict(test_type="anova", effect_size=5 / 3, n_groups=3, alpha=0.01, power=0.9), 3.842228),
    (dict(test_type="chi2", effect_size=W_COINS, n_groups=4), 130.8308),
    (dict(test_type="chi2", effect_size=0.2182179, n_groups=2, alpha=0.01, power=0.9), 312.4671),
    (dict(test_type="chi2", effect_size=0.1, n_groups=2, alpha=0.01, power=0.9), 1487.939),
]


@pytest.mark.parametrize("call, printed", G_POWER, ids=lambda v: str(v)[:60])
def test_power_is_the_printed_output_of_g_power(call, printed):
    # Arrange: the tutorials below UCLA
    expected = pytest.approx(printed, abs=1e-6)
    # Act
    power = power_ttest(**call)
    # Assert
    assert power == expected


@pytest.mark.parametrize("call, printed", R_POWER, ids=lambda v: str(v)[:60])
def test_power_is_the_printed_output_of_r(call, printed):
    # Arrange: the vignette R_PWR
    expected = pytest.approx(printed, abs=1e-7)
    # Act
    power = power_ttest(**call)
    # Assert
    assert power == expected


@pytest.mark.parametrize("call, printed", R_SIZE, ids=lambda v: str(v)[:60])
def test_sample_size_is_the_printed_output_of_r_rounded_up(call, printed):
    # Arrange: the vignette R_PWR
    expected = ceil(printed)
    # Act
    n = sample_size_ttest(**call)
    # Assert
    assert (n[0] if isinstance(n, tuple) else n) == expected


@pytest.mark.parametrize("call, printed", R_ANALYSIS, ids=lambda v: str(v)[:60])
def test_anova_and_chi2_sample_size_is_the_printed_output_of_r_rounded_up(call, printed):
    # Arrange: the vignette R_PWR
    key = "required_n_per_group" if call["test_type"] == "anova" else "required_n"
    # Act
    out = power_analysis(**call)
    # Assert
    assert out[key] == ceil(printed)


@pytest.mark.parametrize(
    "means, per_group", [((550, 598, 598, 646), 17), ((-30, 0, 0, 30), 40)]
)
def test_anova_sample_size_is_uclas_g_power_example(means, per_group):
    # Arrange: UCLA one-way-anova-power-analysis, SD 80, ranges 1.2 and .75 SD
    effect = float(np.std(means)) / 80
    # Act
    out = power_analysis("anova", effect, n_groups=4)
    # Assert
    assert out["required_n_per_group"] == per_group


# ------------------------------------------------- beyond the old search range


@pytest.mark.parametrize("effect", [0.02, 0.01, 0.001])
def test_t_test_sample_size_has_no_upper_limit(effect):
    # Arrange
    solver = TTestIndPower()
    expected = solver.solve_power(effect_size=effect, alpha=0.05, power=0.8)
    # Act
    n1, n2 = sample_size_ttest(effect)
    # Assert
    assert (n1, n2) == (pytest.approx(expected, rel=1e-5, abs=1), n1)


def test_smallest_case_of_the_audit():
    # Arrange: 2 (z.975 + z.8)^2 / d^2, the normal approximation, 39,244 per group
    expected = 2 * (stats.norm.isf(0.025) + stats.norm.isf(0.2)) ** 2 / 0.02**2
    # Act
    n1, _ = sample_size_ttest(0.02)
    # Assert: 1.3.0 gave 10000, whose power is .29
    assert (n1, power_ttest(0.02, n1=n1, n2=n1) >= 0.8, power_ttest(0.02, n1=n1 - 1, n2=n1 - 1) < 0.8) == (
        pytest.approx(expected, abs=2),
        True,
        True,
    )


@pytest.mark.parametrize("effect, groups", [(0.03, 3), (0.01, 5), (0.002, 4)])
def test_anova_sample_size_has_no_upper_limit(effect, groups):
    # Arrange
    solver = FTestAnovaPower()
    # Act
    n = power_analysis("anova", effect, n_groups=groups)["required_n_per_group"]
    # Assert: the smallest n that reaches the target
    assert [solver.power(effect, size * groups, 0.05, k_groups=groups) >= 0.8 for size in (n - 1, n)] == [False, True]


@pytest.mark.parametrize("effect, groups", [(0.01, 2), (0.003, 5), (1.5, 2), (0.5, 3)])
def test_chi2_sample_size_is_the_smallest_that_reaches_the_target(effect, groups):
    # Arrange
    solver = GofChisquarePower()
    # Act
    n = power_analysis("chi2", effect, n_groups=groups)["required_n"]
    # Assert
    assert [solver.power(effect, size, 0.05, n_bins=groups) >= 0.8 for size in (n - 1, n)] == [False, True]


@pytest.mark.parametrize("ratio", [0.1, 0.29, 0.5, 1.5, 3])
def test_unequal_groups_reach_the_target_with_the_smallest_n1(ratio):
    # Arrange
    solver = TTestIndPower()
    # Act
    n1, n2 = sample_size_ttest(0.4, ratio=ratio)
    smaller = int(round((n1 - 1) * ratio, 9))
    powers = [solver.power(0.4, a, 0.05, ratio=b / a) for a, b in ((n1 - 1, smaller), (n1, n2))]
    # Assert: n2 is ratio * n1 rounded down, and one less in the first group is too few
    assert (n2, [p >= 0.8 for p in powers]) == (int(round(n1 * ratio, 9)), [False, True])


def test_a_huge_effect_needs_two_per_group_at_least():
    # Arrange
    effect = 60.0
    # Act
    n = sample_size_ttest(effect)
    # Assert
    assert n == (2, 2)


# ----------------------------------------------------------------- refusals


@pytest.mark.parametrize("effect", [0.0, float("nan"), float("inf"), 1e-12])
def test_no_sample_size_for_no_effect(effect):
    # Arrange
    calls = [lambda: sample_size_ttest(effect)] + [
        lambda t=t: power_analysis(t, effect) for t in ("ttest", "anova", "correlation", "chi2")
    ]
    if effect == 1e-12:  # a real effect: refused only where n exceeds 2**53
        calls = calls[:3]
    raised = []
    # Act
    for call in calls:
        try:
            call()
        except ValueError:
            raised.append(True)
    # Assert
    assert len(raised) == len(calls)


@pytest.mark.parametrize("effect, side", [(0.5, "less"), (-0.5, "greater")])
def test_an_effect_away_from_the_side_tested_has_no_sample_size(effect, side):
    # Arrange
    message = "points away"
    # Act
    call = lambda: sample_size_ttest(effect, alternative=side)  # noqa: E731
    # Assert
    with pytest.raises(ValueError, match=message):
        call()


@pytest.mark.parametrize("target", [0.0, 1.0, 1.2, float("nan")])
@pytest.mark.parametrize("test_type", ["ttest", "anova", "correlation", "chi2"])
def test_a_target_power_out_of_range_is_refused(test_type, target):
    # Arrange
    message = "power must lie strictly between 0 and 1"
    # Act
    call = lambda: power_analysis(test_type, 0.3, power=target)  # noqa: E731
    # Assert
    with pytest.raises(ValueError, match=message):
        call()


# ------------------------------------------------- one-sided power (row 12)


@pytest.mark.parametrize("side", ["two-sided", "greater", "less"])
@pytest.mark.parametrize("effect", [-0.9, -0.2, 0.3, 1.1])
@pytest.mark.parametrize("test_type", list(TYPES))
def test_power_is_statsmodels(test_type, effect, side):
    # Arrange
    if test_type == "two-sample":
        sizes = dict(n1=14, n2=21)
        expected = TYPES[test_type].power(effect, 14, 0.05, ratio=1.5, alternative=STATSMODELS_SIDE[side])
    else:
        sizes = dict(n=14)
        expected = TYPES[test_type].power(effect, 14, 0.05, alternative=STATSMODELS_SIDE[side])
    # Act
    power = power_ttest(effect, test_type=test_type, alternative=side, **sizes)
    # Assert
    assert power == pytest.approx(expected, abs=1e-9)


@pytest.mark.parametrize("ncp_sign, side", [(1, "greater"), (-1, "less"), (1, "two-sided"), (-1, "greater")])
def test_power_of_a_very_large_effect_is_the_simulated_one(ncp_sign, side):
    # Arrange: 1.3.0 answered 1.0 for every noncentrality above 37; here n = 2, one df
    rng = np.random.default_rng(0)
    effect, n = ncp_sign * 40 / sqrt(2), 2
    t = (rng.normal(size=400_000) + effect * sqrt(n)) / np.abs(rng.normal(size=400_000))
    p = {
        "greater": stats.t.sf(t, 1),
        "less": stats.t.cdf(t, 1),
        "two-sided": 2 * stats.t.sf(np.abs(t), 1),
    }[side]
    # Act
    power = power_ttest(effect, n=n, alpha=0.01, test_type="one-sample", alternative=side)
    # Assert
    assert power == pytest.approx(np.mean(p < 0.01), abs=0.004)


LOW, HIGH = [0.0, 1, 2, 1, 0], [2.0, 3, 4, 3, 3]


@pytest.mark.parametrize(
    "name, first, second, side",
    [
        ("ttest_ind", LOW, HIGH, "less"),
        ("ttest_ind", HIGH, LOW, "greater"),
        ("ttest_ind", HIGH, LOW, "less"),
        ("ttest_ind", LOW, HIGH, "greater"),
        ("ttest_rel", LOW, [2.0, 3, 5, 3, 3], "less"),
        ("ttest_rel", LOW, [2.0, 3, 5, 3, 3], "greater"),
    ],
)
def test_two_sample_results_report_the_power_of_the_side_tested(name, first, second, side):
    # Arrange: noncentral t with the signed effect, written out
    x, y = np.array(first), np.array(second)
    if name == "ttest_ind":
        d = (x.mean() - y.mean()) / sqrt((x.var(ddof=1) + y.var(ddof=1)) / 2)
        df, ncp = 8, d * sqrt(5 / 2)
    else:
        d = (x - y).mean() / (x - y).std(ddof=1)
        df, ncp = 4, d * sqrt(5)
    crit = stats.t.isf(0.05, df)
    expected = stats.nct.sf(crit, df, ncp) if side == "greater" else stats.nct.cdf(-crit, df, ncp)
    # Act
    result = ss.run_test(name, x, y, alternative=side)
    # Assert
    assert result["power"] == pytest.approx(expected, abs=1e-9)


@pytest.mark.parametrize("side", ["less", "greater"])
def test_one_sample_result_reports_the_power_of_the_side_tested(side):
    # Arrange
    x = np.array([-1.2, -0.4, -0.9, -1.6, -0.7, -1.1])
    ncp, crit = x.mean() / x.std(ddof=1) * sqrt(6), stats.t.isf(0.05, 5)
    expected = stats.nct.sf(crit, 5, ncp) if side == "greater" else stats.nct.cdf(-crit, 5, ncp)
    # Act
    result = ss.test_ttest_1samp(x, alternative=side)
    # Assert
    assert result["power"] == pytest.approx(expected, abs=1e-9)


@pytest.mark.parametrize("sign", [1, -1])
@pytest.mark.parametrize("d, n", [(0.2, 9), (0.7, 12), (1.9, 30)])
def test_power_of_a_two_sided_test_has_the_digits_of_earlier_releases(d, n, sign):
    """`verify` compares every digit: a stored t-test that was right stays verified."""
    # Arrange
    df, ncp = n - 1, d * np.sqrt(n)
    t = stats.t.ppf(1 - 0.05 / 2, df)
    earlier = 1 - stats.nct.cdf(t, df, ncp) + stats.nct.cdf(-t, df, ncp)
    # Act
    power = power_ttest(sign * d, n=n, test_type="one-sample")
    # Assert
    assert power == float(earlier)

