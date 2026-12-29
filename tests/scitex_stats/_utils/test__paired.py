"""Paired data as two pandas Series: their labels say who is who.

With the same labels in another order the values were paired by position, without
a word: t = -0.36, p = .742 where by label it is t = -2.37, p = .099.
"""

import numpy as np
import pandas as pd
import pytest

import scitex_stats as ss
from scitex_stats.descriptive import bootstrap_ci
from scitex_stats.effect_sizes import cohens_d
from scitex_stats.reporting._pdf import build_report

A = pd.Series([1.0, 2.0, 3.0, 4.0], index=["s1", "s2", "s3", "s4"])
B = pd.Series([4.5, 1.2, 3.9, 2.1], index=["s4", "s1", "s3", "s2"])
C = pd.Series([2.0, 2.5, 5.0, 4.0], index=A.index)
SENTENCE = r"by label.*join=\"inner\".*by position.*to_numpy\(\)"


def _difference(x, y):
    return float(np.mean(x) - np.mean(y))


def _direct(name):
    return lambda a, b: getattr(ss.tests, name)(a, b)


def _wide(name):
    return lambda a, b: getattr(ss.tests, name)([a, b, a])


PAIRS = ["ttest_rel", "wilcoxon", "pearson", "spearman", "kendall"]
CALLS = {
    **{f"run_test {n}": (lambda n: lambda a, b: ss.run_test(n, data=a, data2=b))(n) for n in PAIRS},
    "run_test groups": lambda a, b: ss.run_test("friedman", groups=[a, b, a]),
    **{f"test_{n}": _direct(f"test_{n}") for n in [*PAIRS, "theilsen"]},
    **{f"test_{n}": _wide(f"test_{n}") for n in ["friedman", "anova_rm", "cochran_q", "icc", "kendalls_w"]},
    "cohens_d": lambda a, b: cohens_d(a, b, paired=True),
    "bootstrap_ci": lambda a, b: bootstrap_ci(a, _difference, data2=b, paired=True),
    "report dict": lambda a, b: build_report({"a": a, "b": b}, "within"),
    "report list": lambda a, b: build_report([a, b], "paired"),
    "recommend_test": lambda a, b: ss.recommend_test({"a": a, "b": b}, design="paired"),
    "run_all_applicable": lambda a, b: ss.run_all_applicable({"a": a, "b": b}, design="paired"),
    "check_applicability": lambda a, b: ss.check_applicability({"a": a, "b": b}, design="paired"),
}


@pytest.mark.parametrize("name", CALLS)
@pytest.mark.parametrize("other", [B, B.set_axis(["s1", "s2", "s3", "s9"])], ids=["order", "content"])
def test_other_labels_are_refused_with_both_ways_named(name, other):
    # Arrange
    call = CALLS[name]
    # Act
    pairing = lambda: call(A, other)  # noqa: E731
    # Assert
    with pytest.raises(ValueError, match=SENTENCE):
        pairing()


@pytest.mark.parametrize(
    "first, second",
    [
        (A, C),
        (A.reset_index(drop=True), C.reset_index(drop=True)),
        (A, C.to_numpy()),
        (A.to_numpy(), B.to_numpy()),
    ],
    ids=["equal labels", "plain index", "one array", "two arrays"],
)
def test_pairs_by_position_stay_as_they_were(first, second):
    # Arrange
    expected = ss.run_test("ttest_rel", data=list(first), data2=list(second))["statistic"]
    # Act
    out = ss.run_test("ttest_rel", data=first, data2=second)
    # Assert
    assert out["statistic"] == expected


def test_pairing_by_label_as_the_message_says():
    # Arrange
    a, b = A.align(B, join="inner")
    # Act
    out = ss.run_test("ttest_rel", data=a, data2=b)
    # Assert
    assert round(out["statistic"], 2) == -2.37


def test_the_way_by_label_works_when_a_label_is_missing():
    # Arrange
    a, b = A.align(B.drop("s2"), join="inner")
    # Act
    out = ss.run_test("ttest_rel", data=a, data2=b)
    # Assert
    assert out["n_pairs"] == 3


def test_the_way_by_label_works_for_three_series():
    # Arrange
    table = pd.concat([A, B, C.drop("s2")], axis=1, join="inner", keys=range(3))
    # Act
    out = ss.run_test("friedman", groups=[table[i] for i in table])
    # Assert
    assert out["n_subjects"] == 3


def test_independent_groups_may_have_any_labels():
    # Arrange
    a, b = A, B
    # Act
    out = ss.run_test("ttest_ind", data=a, data2=b)
    # Assert
    assert np.isfinite(out["statistic"])
