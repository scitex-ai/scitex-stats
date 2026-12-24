"""Dunn's test with tied values, against FSA::dunnTest's printout and the formula.

Up to 1.3.0 ``posthoc_test(method="dunn")`` had no correction for ties, so that its
p-values were too large. ``run_posthoc`` was right.
"""

from itertools import combinations

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from scitex_stats.posthoc import posthoc_test, run_posthoc

# S. Mangiafico, Summary and Analysis of Extension Program Evaluation in R,
# "Kruskal-Wallis Test", https://rcompanion.org/handbook/F_08.html: Likert scores of
# three speakers, with the Z and P.unadj printed by FSA::dunnTest.
POOH = [3, 5, 4, 4, 4, 4, 4, 4, 5, 5]
PIGLET = [2, 4, 2, 2, 1, 2, 3, 2, 2, 3]
TIGGER = [4, 4, 4, 4, 5, 3, 5, 4, 4, 3]
SPEAKERS = [PIGLET, POOH, TIGGER]
SPEAKERS_Z = [-3.7702412, -3.2889338, 0.4813074]
SPEAKERS_P = [0.0001630898, 0.0010056766, 0.6302980448]


def _z_by_hand(groups):
    """The variance of the tied ranks themselves, which is Dunn's with its correction."""
    pooled = pd.Series(np.concatenate(groups), dtype=float)
    label = np.repeat(range(len(groups)), [len(g) for g in groups])
    ranks = pooled.rank()
    mean = ranks.groupby(label).mean()
    return [
        (mean[i] - mean[j]) / np.sqrt(ranks.var(ddof=1) * (1 / len(a) + 1 / len(b)))
        for (i, a), (j, b) in combinations(enumerate(groups), 2)
    ]


def _column(groups, key):
    return [row[key] for row in posthoc_test(groups, method="dunn")["comparisons"]]


def test_z_is_that_printed_by_fsa():
    # Arrange
    groups = SPEAKERS
    # Act
    z = _column(groups, "z_statistic")
    # Assert
    assert z == pytest.approx(SPEAKERS_Z, abs=5.1e-8)


def test_p_values_are_those_printed_by_fsa():
    # Arrange
    groups = SPEAKERS
    # Act
    p = _column(groups, "p_value")
    # Assert
    assert p == pytest.approx(SPEAKERS_P, abs=5.1e-11)


def test_adjusted_p_values_are_bonferronis():
    # Arrange
    groups = SPEAKERS
    # Act
    p = _column(groups, "p_adj")
    # Assert
    assert p == pytest.approx([3 * SPEAKERS_P[0], 3 * SPEAKERS_P[1], 1.0], abs=2e-10)


def test_smallest_case_of_the_audit():
    """The p-value of group 1 against 3 was .078."""
    # Arrange
    groups = [[1, 1, 1, 2], [1, 2, 2, 2], [2, 2, 2, 2]]
    # Act
    p = _column(groups, "p_value")[1]
    # Assert
    assert p == pytest.approx(0.031, abs=5e-4)


@pytest.mark.parametrize("levels", [3, 5, 1000000])
@pytest.mark.parametrize("seed", range(10))
def test_p_values_are_those_of_the_formula_with_and_without_ties(levels, seed):
    # Arrange
    rng = np.random.default_rng(seed)
    groups = [rng.integers(1, levels + 1, n) for n in (6, 9, 5, 7)]
    # Act
    p = _column(groups, "p_value")
    # Assert
    assert p == pytest.approx(
        list(2 * stats.norm.sf(np.abs(_z_by_hand(groups)))), rel=1e-9
    )


def test_both_ways_to_call_the_test_agree():
    # Arrange
    other = run_posthoc(SPEAKERS, "kruskal", when="always")["comparisons"]
    # Act
    p = _column(SPEAKERS, "p_value")
    # Assert
    assert p == [row["p_unadjusted"] for row in other]
