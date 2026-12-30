"""The plot of the Bonferroni correction names the level it draws."""

from __future__ import annotations

import matplotlib
import pandas as pd
import pytest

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


def test_all_missing_p_values_draw_zero_tests_and_no_adjusted_threshold():
    # Arrange
    fig, ax = plt.subplots()
    results = [{"pvalue": float("nan")} for _ in range(21)]
    # Act
    try:
        correct_bonferroni(results, alpha=0.0, ax=ax, verbose=False)
        fig.canvas.draw()
        observed = (
            ax.get_title(),
            ax.get_xlim(),
            ax.get_yscale(),
            ax.get_legend_handles_labels()[1],
        )
    finally:
        plt.close(fig)
    # Assert
    assert observed == (
        "Bonferroni Correction (m=0 tests)\n0/0 hypotheses rejected",
        (-0.5, 20.5),
        "linear",
        ["Original p-values", "Adjusted p-values", "α = 0.0"],
    )


@pytest.mark.parametrize("missing", [None, "nan"])
def test_dataframe_indexes_keep_their_row_order_and_missing_points(missing):
    # Arrange
    fig, ax = plt.subplots()
    results = pd.DataFrame({"pvalue": [0.01, missing, 0.03]}, index=["a", "b", "c"])
    # Act
    try:
        corrected = correct_bonferroni(results, ax=ax, verbose=False)
        fig.canvas.draw()
        points = [
            series.get_offsets()[:, 0].compressed().tolist()
            for series in ax.collections
        ]
        labels = [label.get_text() for label in ax.get_xticklabels()]
        threshold = ax.lines[-1].get_ydata()[0]
    finally:
        plt.close(fig)
    # Assert
    assert (
        points,
        labels,
        threshold,
        corrected["alpha_adjusted"].tolist(),
        corrected.index.tolist(),
    ) == (
        [[0, 2], [0, 2]],
        ["Test 1", "Test 2", "Test 3"],
        0.025,
        [0.025, 0.025, 0.025],
        ["a", "b", "c"],
    )
