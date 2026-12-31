"""The figure of a test writes a tiny p-value as "< .001", never as "= 0.0000"."""

import re

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pytest

import scitex_stats as ss

RNG = np.random.default_rng(3)
X = RNG.normal(0, 1, 60)
Y = X + 3 + RNG.normal(0, 0.3, 60)
GROUPS = [X, X + 4, X + RNG.normal(8, 1, 60)]
SKEWED = RNG.exponential(1, 300) ** 2
ROW, COLUMN = np.repeat([0, 1], 30), np.tile([0, 1], 30)
TWO_WAY = X + 4 * ROW + 4 * COLUMN + 6 * ROW * COLUMN
CALLS = {
    "ttest_ind": lambda: ss.test_ttest_ind(X, Y, plot=True),
    "ttest_rel": lambda: ss.test_ttest_rel(X, Y, plot=True),
    "ttest_1samp": lambda: ss.test_ttest_1samp(Y, 0, plot=True),
    "anova": lambda: ss.test_anova(GROUPS, plot=True),
    "welch_anova": lambda: ss.test_welch_anova(GROUPS, plot=True),
    "anova_rm": lambda: ss.test_anova_rm(np.column_stack(GROUPS), plot=True),
    "anova_2way": lambda: ss.test_anova_2way(TWO_WAY, factor_a=ROW, factor_b=COLUMN, plot=True),
    "kruskal": lambda: ss.test_kruskal(GROUPS, plot=True),
    "friedman": lambda: ss.test_friedman(np.column_stack(GROUPS), plot=True),
    "mannwhitneyu": lambda: ss.test_mannwhitneyu(X, Y, plot=True),
    "wilcoxon": lambda: ss.test_wilcoxon(X, Y, plot=True),
    "brunner_munzel": lambda: ss.test_brunner_munzel(X, X + 1.5, plot=True),
    "pearson": lambda: ss.test_pearson(X, Y, plot=True),
    "spearman": lambda: ss.test_spearman(X, Y, plot=True),
    "kendall": lambda: ss.test_kendall(X, Y, plot=True),
    "shapiro": lambda: ss.test_shapiro(SKEWED, plot=True),
    "ks_1samp": lambda: ss.test_ks_1samp(SKEWED, plot=True),
    "ks_2samp": lambda: ss.test_ks_2samp(X, Y, plot=True),
}


@pytest.fixture
def texts():
    def draw(name):
        plt.close("all")
        CALLS[name]()
        return "\n".join(
            t.get_text()
            for number in plt.get_fignums()
            for t in plt.figure(number).findobj(matplotlib.text.Text)
        )

    yield draw
    plt.close("all")


@pytest.mark.parametrize("name", CALLS)
def test_a_tiny_p_value_is_written_as_below_001(texts, name):
    # Arrange
    shown = texts(name)
    # Act
    p_values = re.findall(r"(?<![a-z])p\}?\$? ?([<=>] ?[\d.]+)", shown)
    # Assert
    assert p_values and set(p_values) == {"< .001"}, shown


@pytest.mark.parametrize("name", CALLS)
def test_every_greek_letter_is_drawn_as_a_letter(texts, name):
    # Arrange
    shown = texts(name)
    # Act
    as_word = re.findall(r"(?<!\\)\b(?:eta|tau|rho|chi|epsilon|delta)", shown)
    # Assert
    assert as_word == [], shown


def test_brunner_munzel_figure_labels_half_credit_for_ties():
    # Arrange
    figure, axes = plt.subplots()
    x, y = [1, 1, 2, 6], [1, 3, 4, 5, 5]
    # Act
    try:
        ss.test_brunner_munzel(x, y, ax=axes)
        effect_lines = [
            line
            for artist in axes.texts
            for line in artist.get_text().splitlines()
            if "P(" in line
        ]
    finally:
        plt.close(figure)
    # Assert
    assert effect_lines == [
        r"P($\mathit{X}$ > $\mathit{Y}$)",
        r"+ ½ P($\mathit{X}$ = $\mathit{Y}$) = 0.350",
    ]


# EOF
