"""Games-Howell against two implementations that share no code with ours.

* R: the example printed on the page of ``rstatix::games_howell_test`` (rstatix 1.1.0),
  https://rpkgs.datanovia.com/rstatix/reference/games_howell_test.html, read 2026-12-24.
* SciPy >= 1.16: ``tukey_hsd(equal_var=False)``.

Up to 1.3.0 the p-values were those of single Welch t-tests: too small.
"""

import numpy as np
import pytest
from scipy import stats

from scitex_stats.posthoc import posthoc_games_howell

#: R's data set ToothGrowth: length of odontoblasts by supplement and dose.
VC = {
    "0.5": [4.2, 11.5, 7.3, 5.8, 6.4, 10, 11.2, 11.2, 5.2, 7],
    "1": [16.5, 16.5, 15.2, 17.3, 22.5, 17.3, 13.6, 14.5, 18.8, 15.5],
    "2": [23.6, 18.5, 33.9, 25.5, 26.4, 32.5, 26.7, 21.5, 23.3, 29.5],
}
OJ = {
    "0.5": [15.2, 21.5, 17.6, 9.7, 14.5, 10, 8.2, 9.4, 16.5, 9.7],
    "1": [19.7, 23.3, 23.6, 26.4, 20, 25.2, 25.8, 21.2, 14.5, 27.3],
    "2": [25.5, 26.4, 22.4, 24.5, 24.8, 30.9, 26.4, 27.3, 29.4, 23],
}
BOTH = {dose: VC[dose] + OJ[dose] for dose in VC}

#: As printed: data, pair, estimate, conf.low, conf.high, p.adj.
PRINTED = [
    (BOTH, 0, "9.13", "5.69", "12.6", "3.76e-07"),
    (BOTH, 2, "6.37", "3.19", "9.54", "5.57e-05"),
    (OJ, 0, "9.47", "4.68", "14.3", "2.47e-04"),
    (OJ, 1, "12.8", "8.56", "17.1", "3.76e-06"),
    (OJ, 2, "3.36", "-0.501", "7.22", "9.35e-02"),
    (VC, 0, "8.79", "5.78", "11.8", "1.96e-06"),
    (VC, 1, "18.2", "13.6", "22.7", "1.34e-07"),
    (VC, 2, "9.37", "4.87", "13.9", "2.53e-04"),
]


def three_digits(value):
    return float(f"{value:.2e}")


@pytest.mark.parametrize("data, pair, estimate, low, high, p", PRINTED)
def test_every_number_r_prints_comes_out(data, pair, estimate, low, high, p):
    # Arrange
    expected = [float(x) for x in (estimate, low, high, p)]
    # Act
    row = posthoc_games_howell(list(data.values()), return_as="dict")[pair]
    # Assert
    # R subtracts the first group from the second, we the second from the first.
    assert [
        three_digits(-row["mean_diff"]),
        three_digits(-row["ci_upper"]),
        three_digits(-row["ci_lower"]),
        three_digits(row["pvalue"]),
    ] == pytest.approx(expected, rel=5e-3)


def test_a_difference_r_calls_not_significant_is_not_significant():
    # Arrange
    groups = list(OJ.values())
    # Act
    row = posthoc_games_howell(groups, return_as="dict")[2]
    # Assert
    assert (row["significant"], row["pstars"]) == (False, "ns")


@pytest.mark.skipif(
    "equal_var" not in (stats.tukey_hsd.__doc__ or ""),
    reason="SciPy before 1.16 has no Games-Howell",
)
@pytest.mark.parametrize("seed", range(20))
def test_the_p_values_are_scipys(seed):
    # Arrange
    rng = np.random.default_rng(seed)
    groups = [rng.normal(m, s, n) for m, s, n in ((0, 1, 8), (1, 2, 15), (1.5, 4, 25))]
    reference = stats.tukey_hsd(*groups, equal_var=False).pvalue
    # Act
    rows = posthoc_games_howell(groups, return_as="dict")
    # Assert
    assert [row["pvalue"] for row in rows] == pytest.approx(
        [reference[0, 1], reference[0, 2], reference[1, 2]], abs=1e-6
    )


@pytest.mark.parametrize("pair", [1, 2])
def test_a_pair_without_spread_does_not_stop_the_other_pairs(pair):
    # Arrange
    groups = [[1.0] * 4, [2.0] * 4, [1.0, 2.0, 3.0, 5.0]]
    # With one constant group Welch's t is the one-sample t with n - 1 df.
    t = stats.ttest_1samp(groups[2], groups[pair - 1][0]).statistic
    expected = stats.studentized_range.sf(abs(t) * np.sqrt(2), 3, 3)
    # Act
    rows = posthoc_games_howell(groups, return_as="dict")
    # Assert
    assert (rows[0]["pvalue"], rows[pair]["pvalue"]) == (None, pytest.approx(expected, abs=1e-6))
