"""The plot of the Holm correction names the level it draws."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402

from scitex_stats.correct import correct_holm  # noqa: E402


def test_the_line_of_a_strict_level_is_not_called_zero():
    # Arrange
    _, ax = plt.subplots()
    results = [{"pvalue": p, "var_x": str(n)} for n, p in enumerate([0.0001, 0.02, 0.3, 0.4])]
    # Act
    correct_holm(results, alpha=0.0001, ax=ax, plot=True, verbose=False)
    labels = [line.get_label() for line in ax.lines]
    plt.close("all")
    # Assert
    assert "α_min = .000025" in labels


def test_all_missing_p_values_draw_zero_tests_without_a_minimum_threshold():
    # Arrange
    fig, ax = plt.subplots()
    results = [{"pvalue": float("nan")} for _ in range(21)]
    # Act
    try:
        correct_holm(results, alpha=0.0, ax=ax, verbose=False)
        fig.canvas.draw()
        labels = ax.get_legend_handles_labels()[1]
        observed = (ax.get_title(), ax.get_xlim(), ax.get_yscale(), labels)
    finally:
        plt.close(fig)
    # Assert
    assert observed == (
        "Holm Correction (m=0 tests)\n0/0 hypotheses rejected",
        (-0.5, 20.5),
        "linear",
        ["Original p-values", "Adjusted p-values", "α = 0.0"],
    )


def test_none_keeps_a_gap_and_the_minimum_uses_only_observed_p_values():
    # Arrange
    fig, ax = plt.subplots()
    results = [
        {"pvalue": 0.01, "comparison": "First"},
        {"pvalue": None, "comparison": "Missing"},
        {"pvalue": 0.03, "comparison": "Last"},
    ]
    # Act
    try:
        correct_holm(results, ax=ax, verbose=False)
        fig.canvas.draw()
        points = [
            series.get_offsets()[:, 0].compressed().tolist()
            for series in ax.collections
        ]
        labels = [label.get_text() for label in ax.get_xticklabels()]
        minimum = ax.lines[-1].get_label()
    finally:
        plt.close(fig)
    # Assert
    assert (points, labels, minimum) == (
        [[0, 2], [0, 2]],
        ["First", "Missing", "Last"],
        "α_min = .025",
    )
