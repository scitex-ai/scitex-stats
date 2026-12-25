"""The plot of the Bonferroni correction names the level it draws."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402

from scitex_stats.correct import correct_bonferroni  # noqa: E402


def test_the_line_of_a_strict_level_is_not_called_zero():
    # Arrange
    _, ax = plt.subplots()
    results = [{"pvalue": p, "var_x": str(n)} for n, p in enumerate([0.0001, 0.02, 0.3, 0.4])]
    # Act
    correct_bonferroni(results, alpha=0.0001, ax=ax, plot=True, verbose=False)
    labels = [line.get_label() for line in ax.lines]
    plt.close("all")
    # Assert
    assert "α_adj = .000025" in labels
