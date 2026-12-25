"""A very small p of ``run_posthoc`` is the p, not the last digit of SciPy's integral.

``scipy.stats.studentized_range.sf`` is 1 minus an integral: below 1e-14 it gives
2.2e-16, 2.2e-15 or 0. Up to 1.5.2 ``run_posthoc`` passed that on, so that p = 0 came
out of data for which ``posthoc_tukey`` said 4e-31.
"""

import numpy as np
import pytest
from scipy import special, stats

from scitex_stats.posthoc import posthoc_games_howell, posthoc_tukey, run_posthoc

RNG = np.random.default_rng(1)
FAR = [RNG.normal(mean, 1, 30) for mean in (0, 4, 9)]
ORDERED = [RNG.normal(mean, 0.1, 80) for mean in (0, 4, 9)]  # the same order in 80 rows
X, W = np.polynomial.legendre.leggauss(400)


def _tail(t, df):
    """P(range of 3 normals / s > sqrt(2) |t|), written so that nothing cancels.

    For a true sd of 1 the range exceeds r with 3 * int phi(z) a (2 Phi(z) - a) dz,
    a = Phi(z - r); s is the estimated sd, chi(df) / sqrt(df).
    """
    q = abs(t) * np.sqrt(2)
    peak = 1 / np.sqrt(1 + t * t / df)
    low, high = 0.2 * peak, min(3 * peak, 3)
    s, ws = (high - low) / 2 * X + (high + low) / 2, (high - low) / 2 * W
    r = (q * s)[:, None]
    z, wz = r / 2 + 9 * X, 9 * W
    a = special.ndtr(z - r)
    inner = (3 * stats.norm.pdf(z) * a * (2 * special.ndtr(z) - a)) @ wz
    return float((np.sqrt(df) * stats.chi.pdf(s * np.sqrt(df), df) * ws) @ inner)


def test_the_reference_is_scipy_where_scipy_has_digits():
    # Arrange
    t, df = 5.0, 87
    # Act
    p = _tail(t, df)
    # Assert
    assert p == pytest.approx(stats.studentized_range.sf(t * np.sqrt(2), 3, df), rel=1e-6)


@pytest.mark.parametrize("equal_variances", [True, None], ids=["tukey", "games_howell"])
def test_a_tiny_p_is_that_of_the_integral(equal_variances):
    # Arrange: the bound of Bonferroni is given there, which is never the smaller one
    rows = run_posthoc(FAR, "anova", equal_variances=equal_variances)["comparisons"]
    # Act
    ratios = [r["p_adjusted"] / _tail(r["statistic"] / np.sqrt(2), r["df"]) for r in rows]
    # Assert
    assert ratios == pytest.approx([1.001] * 3, abs=0.001)


@pytest.mark.parametrize(
    "equal_variances, posthoc", [(True, posthoc_tukey), (None, posthoc_games_howell)]
)
def test_both_routes_give_one_p(equal_variances, posthoc):
    # Arrange
    expected = [row["pvalue"] for row in posthoc(FAR, return_as="dict")]
    # Act
    rows = run_posthoc(FAR, "anova", equal_variances=equal_variances)["comparisons"]
    # Assert
    assert [r["p_adjusted"] for r in rows] == pytest.approx(expected, rel=1e-6, abs=0)


def test_nemenyi_is_not_zero():
    # Arrange: mean ranks 1 and 3 in 80 rows, so z = 2 / sqrt(3 * 4 / (6 * 80)) = 12.65;
    # Bonferroni's bound is 3 * 2 * P(Z > z)
    expected = 6 * stats.norm.sf(2 / np.sqrt(12 / 480))
    # Act
    rows = run_posthoc(ORDERED, "friedman")["comparisons"]
    # Assert
    assert rows[1]["p_adjusted"] == pytest.approx(expected, rel=1e-3, abs=0)
