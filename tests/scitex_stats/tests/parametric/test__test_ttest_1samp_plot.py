"""The plot of the one-sample t test names the level of the interval it draws."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import pytest  # noqa: E402

from scitex_stats import test_ttest_1samp as one_sample  # noqa: E402


@pytest.mark.parametrize("alpha, label", [(0.05, "95% CI"), (0.025, "97.5% CI"), (0.001, "99.9% CI")])
def test_the_interval_is_named_by_its_own_level(alpha, label):
    # Arrange
    _, ax = plt.subplots()
    # Act
    one_sample([1.0, 2.0, 3.0, 4.5], popmean=0, alpha=alpha, ax=ax, plot=True)
    labels = [line.get_label() for line in ax.lines]
    plt.close("all")
    # Assert
    assert label in labels
