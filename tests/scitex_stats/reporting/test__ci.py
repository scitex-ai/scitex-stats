"""The level printed beside an interval is the level it was computed for.

Up to 1.3.0 ``full_report(confidence=.99)`` printed the 95% interval of a Pearson or Fisher
result as "99% CI" (and a result tested at alpha = .01 as "95% CI"), and the text of
``test_pearson`` said "95% CI" at any alpha.

The interval counts the pairs the test counted. Up to 1.5.1 the interval that ``full_report``
derives for a correlation (Spearman, or Pearson without an interval of its own) was computed
with the length of the arrays, the pairs with a missing value included, and so too narrow.
"""

import numpy as np
import pytest
from scipy import stats

import scitex_stats as ss
from scitex_stats import full_report

X, Y = [1, 2, 3, 4, 5, 6], [2, 1, 4, 3, 6, 5]
TABLE = [[8, 2], [1, 5]]


def _forty_pairs_twelve_complete(gaps="first"):
    """The case of the second reading; the complete pairs are the last 12 either way."""
    rng = np.random.default_rng(5)
    u = rng.normal(size=40)
    v = u * 0.4 + rng.normal(size=40)
    if gaps == "first":
        u[:28] = np.nan
    else:
        u[:14], v[14:28] = np.nan, np.nan
    return u, v


def _fisher_z_interval(r, n, level=0.95):
    half = stats.norm.isf((1 - level) / 2) / np.sqrt(n - 3)
    return np.tanh(np.arctanh(r) - half), np.tanh(np.arctanh(r) + half)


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


@pytest.mark.parametrize("gaps", ["first", "both"])
def test_spearman_interval_with_missing_pairs_is_that_of_the_complete_pairs(gaps):
    # Arrange
    u, v = _forty_pairs_twelve_complete(gaps)
    alone = full_report(ss.test_spearman(u[28:], v[28:]), data=u[28:], data2=v[28:])
    # Act
    report = full_report(ss.test_spearman(u, v), data=u, data2=v)
    # Assert
    assert report["ci"] == pytest.approx(alone["ci"])


def test_spearman_interval_counts_the_n_of_the_result():
    # Arrange
    u, v = _forty_pairs_twelve_complete()
    result = ss.test_spearman(u, v)
    # Act
    report = full_report(result, data=u, data2=v)
    # Assert
    assert report["ci"] == pytest.approx(_fisher_z_interval(result["statistic"], result["n"]))


def test_case_of_the_second_reading():
    # Arrange
    u, v = _forty_pairs_twelve_complete()
    # Act
    report = full_report(ss.run_test("spearman", data=u, data2=v), data=u, data2=v)
    # Assert: 1.5.1 gave [0.38, 0.78], the interval of 40 pairs
    assert np.round(report["ci"], 2).tolist() == [0.06, 0.88]


def test_pearson_without_its_own_interval_counts_the_complete_pairs():
    # Arrange
    u, v = _forty_pairs_twelve_complete()
    expected = stats.pearsonr(u[28:], v[28:]).confidence_interval(0.95)
    own = ("ci_lower", "ci_upper")
    result = {key: x for key, x in ss.test_pearson(u, v).items() if key not in own}
    # Act
    report = full_report(result, data=u, data2=v)
    # Assert
    assert report["ci"] == pytest.approx(tuple(expected))


def test_three_complete_pairs_are_too_few_for_the_closed_form():
    # Arrange: 3 complete pairs of 40; the Fisher z interval needs 4
    u = np.r_[1.0, 2.0, 3.0, np.full(37, np.nan)]
    v = np.r_[1.0, 3.0, 2.0, np.arange(37.0)]
    # Act
    report = full_report(ss.test_spearman(u, v), data=u, data2=v)
    # Assert
    assert report["ci_method"] == "bootstrap"
