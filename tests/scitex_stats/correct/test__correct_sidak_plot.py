"""The plot of the Šidák correction names the level it draws."""

from __future__ import annotations

from math import isnan

import matplotlib
import pytest

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402

from scitex_stats.correct import correct_sidak  # noqa: E402


def test_the_line_of_a_strict_level_is_not_called_zero():
    # Arrange
    _, ax = plt.subplots()
    results = [{"pvalue": p, "var_x": str(n)} for n, p in enumerate([0.0001, 0.02, 0.3, 0.4])]
    # Act
    correct_sidak(results, alpha=0.0001, ax=ax, plot=True, verbose=False)
    labels = [line.get_label() for line in ax.lines]
    plt.close("all")
    # Assert
    assert "α_adj = .0000250009" in labels


@pytest.mark.parametrize("missing", [float("nan"), None])
def test_missing_p_keeps_its_plot_position_without_counting_as_a_test(missing):
    # Arrange
    fig, ax = plt.subplots()
    results = [
        {"pvalue": 0.01, "comparison": "First"},
        {"pvalue": missing, "comparison": "Missing"},
        {"pvalue": 0.03, "comparison": "Last"},
    ]
    # Act
    try:
        corrected = correct_sidak(results, ax=ax, verbose=False)
        fig.canvas.draw()
        points = [
            series.get_offsets()[:, 0].compressed().tolist()
            for series in ax.collections
        ]
        labels = [label.get_text() for label in ax.get_xticklabels()]
        title = ax.get_title()
    finally:
        plt.close(fig)
    # Assert
    assert (points, labels, title, isnan(corrected[1]["pvalue_adjusted"])) == (
        [[0, 2], [0, 2]],
        ["First", "Missing", "Last"],
        "Šidák Correction (m=2 tests)\n1/2 hypotheses rejected",
        True,
    )


def test_all_missing_p_values_keep_the_full_plot_domain():
    # Arrange
    fig, ax = plt.subplots()
    results = [{"pvalue": float("nan")} for _ in range(21)]
    # Act
    try:
        correct_sidak(results, alpha=0.0, ax=ax, verbose=False)
        fig.canvas.draw()
        domain = (ax.get_xlim(), ax.get_xlabel(), ax.get_yscale())
    finally:
        plt.close(fig)
    # Assert
    assert domain == ((-0.5, 20.5), "Test Index (0-20)", "linear")
