"""Tukey, Dunnett and Games-Howell against SciPy, by both ways to call them.

Up to 1.3.0 ``posthoc_tukey`` gave the p-value of a single t-test, so that about one
pair in eight was called significant wrongly in simulated data.
"""

import numpy as np
import pytest
from scipy import stats

from scitex_stats.posthoc import posthoc_dunnett, posthoc_test, posthoc_tukey
from scitex_stats.posthoc._simultaneous import dunnett_loadings, dunnett_pvalue

SEEDS = range(15)
PAIRS = [(i, j) for i in range(4) for j in range(i + 1, 4)]
needs_scipy_dunnett = pytest.mark.skipif(
    not hasattr(stats, "dunnett"), reason="SciPy before 1.11 has no Dunnett"
)
needs_scipy_games_howell = pytest.mark.skipif(
    "equal_var" not in (stats.tukey_hsd.__doc__ or ""),
    reason="SciPy before 1.16 has no Games-Howell",
)


def _groups(seed):
    rng = np.random.default_rng(seed)
    means = [0, *rng.uniform(0, 2, 3)]
    return [rng.normal(m, 1.5, n) for m, n in zip(means, (10, 12, 9, 14))]


def _scipy_dunnett(groups, alternative="two-sided"):
    runs = [
        stats.dunnett(
            *groups[1:],
            control=groups[0],
            alternative=alternative,
            random_state=np.random.default_rng(seed),
        ).pvalue
        for seed in range(5)
    ]
    return np.mean(runs, axis=0)


@pytest.mark.parametrize("seed", SEEDS)
def test_tukey_p_values_are_scipys(seed):
    # Arrange
    groups = _groups(seed)
    reference = stats.tukey_hsd(*groups).pvalue
    # Act
    rows = posthoc_tukey(groups, return_as="dict")
    # Assert
    assert [r["pvalue"] for r in rows] == pytest.approx(
        [reference[p] for p in PAIRS], abs=1e-6
    )


@pytest.mark.parametrize("alpha", [0.05, 0.10])
def test_tukey_intervals_are_scipys(alpha):
    # Arrange
    groups = _groups(1)
    ci = stats.tukey_hsd(*groups).confidence_interval(1 - alpha)
    # Act
    rows = posthoc_tukey(groups, alpha=alpha, return_as="dict")
    # Assert
    assert [x for r in rows for x in (r["ci_lower"], r["ci_upper"])] == pytest.approx(
        [x for p in PAIRS for x in (ci.low[p], ci.high[p])], abs=1e-6
    )


@needs_scipy_dunnett
@pytest.mark.parametrize("alternative", ["two-sided", "less", "greater"])
@pytest.mark.parametrize("seed", SEEDS)
def test_dunnett_p_values_are_scipys(seed, alternative):
    # Arrange
    groups = _groups(seed)
    reference = _scipy_dunnett(groups, alternative)
    # Act
    rows = posthoc_dunnett(
        groups[0], groups[1:], alternative=alternative, return_as="dict"
    )
    # Assert
    # SciPy draws random points: its own runs differ in the fourth digit.
    assert [r["pvalue"] for r in rows] == pytest.approx(list(reference), abs=1e-3)


def test_dunnett_with_one_treatment_is_the_t_test():
    # Arrange
    control, treated = _groups(2)[:2]
    # Act
    row = posthoc_dunnett(control, [treated], return_as="dict")[0]
    # Assert
    assert row["pvalue"] == pytest.approx(
        stats.ttest_ind(treated, control).pvalue, rel=1e-6
    )


def test_the_integral_agrees_with_the_t_distribution_for_one_comparison():
    # Arrange
    from scitex_stats.posthoc._simultaneous import _dunnett_cdf

    t = [0.1, 1.0, 2.5, 6.0]
    # Act
    p = [1 - _dunnett_cdf(x, [0.7], df, True) for df in (2, 15, 200) for x in t]
    # Assert
    assert p == pytest.approx(
        [2 * stats.t.sf(x, df) for df in (2, 15, 200) for x in t], abs=1e-9
    )


def test_dunnett_gives_the_same_digits_every_time():
    # Arrange
    loadings = dunnett_loadings(10, [12, 9, 14])
    # Act
    values = {dunnett_pvalue(2.2, loadings, 41) for _ in range(3)}
    # Assert
    assert len(values) == 1


@pytest.mark.parametrize("make", ["tukey", "dunnett"])
def test_the_decision_is_that_of_the_interval(make):
    # Arrange
    data = [_groups(seed) for seed in SEEDS]
    # Act
    rows = [
        row
        for g in data
        for row in (
            posthoc_tukey(g, return_as="dict")
            if make == "tukey"
            else posthoc_dunnett(g[0], g[1:], return_as="dict")
        )
    ]
    # Assert
    assert [r["significant"] for r in rows] == [
        not r["ci_lower"] <= 0 <= r["ci_upper"] for r in rows
    ]


@pytest.mark.parametrize("seed", SEEDS)
def test_the_shared_entry_point_gives_scipys_tukey(seed):
    # Arrange
    groups = _groups(seed)
    reference = stats.tukey_hsd(*groups).pvalue
    # Act
    rows = posthoc_test([list(g) for g in groups], method="tukey")["comparisons"]
    # Assert
    assert [r["p_adj"] for r in rows] == pytest.approx(
        [reference[p] for p in PAIRS], abs=1e-6
    )


@needs_scipy_games_howell
@pytest.mark.parametrize("seed", SEEDS)
def test_the_shared_entry_point_gives_scipys_games_howell(seed):
    # Arrange
    groups = _groups(seed)
    reference = stats.tukey_hsd(*groups, equal_var=False).pvalue
    # Act
    rows = posthoc_test([list(g) for g in groups], method="games_howell")["comparisons"]
    # Assert
    assert [r["p_adj"] for r in rows] == pytest.approx(
        [reference[p] for p in PAIRS], abs=1e-6
    )


@needs_scipy_dunnett
def test_the_shared_entry_point_knows_the_control():
    # Arrange
    groups = _groups(3)
    reference = _scipy_dunnett(groups)
    order = [groups[1], groups[0], groups[2], groups[3]]
    # Act
    result = posthoc_test([list(g) for g in order], method="dunnett", control_group=1)
    # Assert
    assert [r["p_adj"] for r in result["comparisons"]] == pytest.approx(
        list(reference), abs=1e-3
    )


def test_games_howell_refuses_groups_without_any_spread():
    # Arrange
    groups = [[0.0] * 4, [1.0] * 4, [2.0] * 4]
    # Act
    # Assert
    with pytest.raises(ValueError, match="requires finite positive"):
        posthoc_test(groups, method="games_howell")


@pytest.mark.parametrize("method", ["tukey", "dunnett"])
def test_different_groups_without_any_spread_are_different(method):
    # Arrange
    groups = [[0.0] * 4, [1.0] * 4, [2.0] * 4]
    # Act
    rows = posthoc_test(groups, method=method)["comparisons"]
    # Assert
    assert [r["p_adj"] for r in rows] == [0.0] * len(rows)


@pytest.mark.parametrize("method", ["tukey", "dunnett", "games_howell", "dunn"])
@pytest.mark.parametrize(
    "bad", [[], [1.0, float("nan"), 3.0], [1.0, float("inf"), 3.0]], ids=str
)
def test_groups_that_cannot_be_compared_are_refused(method, bad):
    # Arrange
    groups = [[1.0, 2.0, 4.0], bad, [3.0, 5.0, 9.0]]
    # Act
    # Assert
    with pytest.raises(ValueError, match="Group [12] must be a list"):
        posthoc_test(groups, method=method)


@pytest.mark.parametrize("method", ["tukey", "dunnett"])
def test_one_value_in_every_group_is_refused(method):
    # Arrange
    groups = [[1.0], [2.0], [4.0]]
    # Act
    # Assert
    with pytest.raises(ValueError, match="more values than there are groups"):
        posthoc_test(groups, method=method)
