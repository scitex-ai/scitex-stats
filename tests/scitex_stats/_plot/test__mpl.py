"""The table plot: no part of it covers another."""

from __future__ import annotations

import pytest

from scitex_stats import run_test
from scitex_stats._plot._mpl import render_matplotlib

TABLES = {
    "two rows": [[10, 60], [5, 25]],
    "six rows": [[3, 40], [5, 42], [4, 38], [6, 41], [5, 39], [7, 45]],
}


def _boxes(table):
    """The boxes of the axes, of the legend and of the figure, as drawn."""
    spec = run_test("chi2", data=table, plot_spec=True)["plot_spec"]
    fig = render_matplotlib(spec)
    fig.draw_without_rendering()
    ax = fig.axes[0]
    return ax.get_window_extent(), ax.get_legend().get_window_extent(), fig.bbox


@pytest.mark.parametrize("table", TABLES.values(), ids=TABLES.keys())
def test_the_legend_covers_no_bar(table):
    # Arrange
    axes, legend, _ = _boxes(table)
    # Act
    gap = legend.x0 - axes.x1
    # Assert
    assert gap >= 0


@pytest.mark.parametrize("table", TABLES.values(), ids=TABLES.keys())
def test_the_legend_is_inside_the_picture(table):
    # Arrange
    _, legend, figure = _boxes(table)
    # Act
    room = figure.x1 - legend.x1
    # Assert
    assert room >= 0


# EOF
