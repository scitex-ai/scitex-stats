"""The level printed beside an interval is the level it was computed for.

Up to 1.3.0 ``full_report(confidence=.99)`` printed the 95% interval of a Pearson or Fisher
result as "99% CI" (and a result tested at alpha = .01 as "95% CI"), and the text of
``test_pearson`` said "95% CI" at any alpha.
"""

import numpy as np
import pytest
from scipy import stats

import scitex_stats as ss
from scitex_stats import full_report

X, Y = [1, 2, 3, 4, 5, 6], [2, 1, 4, 3, 6, 5]
TABLE = [[8, 2], [1, 5]]


def _odds_ratio_interval(table, level):
    (a, b), (c, d) = table
    centre, se = np.log(a * d / (b * c)), np.sqrt(1 / a + 1 / b + 1 / c + 1 / d)
    half = stats.norm.isf((1 - level) / 2) * se
    return np.exp(centre - half), np.exp(centre + half)


@pytest.mark.parametrize("confidence", [0.8, 0.9, 0.95, 0.99])
@pytest.mark.parametrize("alpha", [0.01, 0.05])
def test_pearson_interval_is_scipys_at_the_level_asked_for(alpha, confidence):
    # Arrange
    expected = stats.pearsonr(X, Y).confidence_interval(confidence)
    result = ss.test_pearson(X, Y, alpha=alpha)
    # Act
    report = full_report(result, confidence=confidence)
    # Assert
    assert (report["ci"], report["ci_level"]) == (pytest.approx(tuple(expected)), confidence)


def test_smallest_case_of_the_audit():
    # Arrange
    result = ss.test_pearson(X, Y)
    # Act
    wide = full_report(result, confidence=0.99)["ci"]
    usual = full_report(result, confidence=0.95)["ci"]
    # Assert: 1.3.0 gave (.05, .98) both times
    assert (np.round(usual, 2).tolist(), np.round(wide, 2).tolist()) == ([0.05, 0.98], [-0.29, 0.99])


@pytest.mark.parametrize("confidence", [0.9, 0.95, 0.99])
@pytest.mark.parametrize("alpha", [0.01, 0.05])
def test_odds_ratio_interval_is_the_one_of_the_level_asked_for(alpha, confidence):
    # Arrange
    result = ss.test_fisher(TABLE, alpha=alpha)
    # Act
    report = full_report(result, confidence=confidence)
    # Assert
    assert report["ci"] == pytest.approx(_odds_ratio_interval(TABLE, confidence))


@pytest.mark.parametrize("confidence, method", [(0.95, "result"), (0.99, "fisher_z")])
def test_report_says_where_the_interval_comes_from(confidence, method):
    # Arrange
    result = ss.test_pearson(X, Y)
    # Act
    report = full_report(result, confidence=confidence)
    # Assert
    assert report["ci_method"] == method


def test_an_interval_that_cannot_be_recomputed_counts_as_missing():
    # Arrange: a result of unknown form, with an interval at 95%
    result = {
        **ss.test_pearson(X, Y),
        "test_method": "Some other coefficient",
    }
    # Act
    report = full_report(result, confidence=0.99, strict=False)
    # Assert
    assert (report["ci"], report["missing_fields"]) == (None, ["ci"])


def test_a_perfect_correlation_has_no_width_at_any_level():
    # Arrange
    result = ss.test_pearson(X, X)
    # Act
    report = full_report(result, confidence=0.99)
    # Assert
    assert report["ci"] == pytest.approx((1.0, 1.0))


@pytest.mark.parametrize("alpha, text", [(0.05, "95% CI"), (0.01, "99% CI"), (0.1, "90% CI")])
def test_pearson_text_names_the_level(alpha, text):
    # Arrange
    y = [1, 2.1, 3, 4.1, 5, 6]
    interval = stats.pearsonr(X, y).confidence_interval(1 - alpha)
    # Act
    sentence = ss.test_pearson(X, y, alpha=alpha)["interpretation"]
    # Assert
    assert f"{text} [{interval.low:.3f}, {interval.high:.3f}]" in sentence


def test_pearson_figure_names_the_level():
    # Arrange
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots()
    # Act
    ss.test_pearson(X, Y, alpha=0.01, ax=ax)
    texts = " ".join(t.get_text() for t in ax.texts)
    plt.close(fig)
    # Assert
    assert ("99% CI" in texts, "95% CI" in texts) == (True, False)
