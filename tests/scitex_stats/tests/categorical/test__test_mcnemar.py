#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for test_mcnemar."""

import logging
import math

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pytest  # noqa: E402
from scipy import stats  # noqa: E402

from scitex_stats import run_test, verify  # noqa: E402
from scitex_stats.tests.categorical import test_mcnemar as mcnemar  # noqa: E402

# A real-sized discordance: b = 687, c = 48 (continuity-corrected chi2 ~ 553.8).
LARGE_DISCORDANCE = [[9000, 687], [48, 265]]


def test_tiny_pvalue_is_kept_nonzero():
    # Arrange
    table = [[50, 0], [200, 50]]
    # Act
    res = mcnemar(table)
    # Assert
    assert 0.0 < res["pvalue"] < 1e-10


def test_stored_pvalue_is_the_exact_float_for_large_discordance():
    # Arrange
    expected = stats.chi2.sf((abs(687 - 48) - 1.0) ** 2 / (687 + 48), df=1)
    # Act
    res = mcnemar(LARGE_DISCORDANCE)
    # Assert
    assert (
        res["pvalue"] == pytest.approx(expected, rel=1e-12)
        and 1e-123 < res["pvalue"] < 1e-121
    )


def test_verbose_log_shows_threshold_not_zero(caplog):
    # Arrange
    caplog.set_level(logging.INFO)
    # Act
    mcnemar(LARGE_DISCORDANCE, verbose=True)
    # Assert
    assert "p < .001" in caplog.text and "0.0000" not in caplog.text


def test_plot_label_uses_the_shared_formatter():
    # Arrange
    fig, ax = plt.subplots()
    # Act
    mcnemar(LARGE_DISCORDANCE, ax=ax)
    labels = " ".join(t.get_text() for t in ax.texts)
    plt.close(fig)
    # Assert
    assert "$p$ < .001" in labels and "0.0000" not in labels


@pytest.mark.parametrize(
    "options_factory",
    [
        pytest.param(lambda: {"ax": plt.subplots()[1]}, id="provided-axes"),
        pytest.param(lambda: {"plot": True}, id="full-plot"),
    ],
)
def test_plot_labels_odds_as_undefined_without_discordance(options_factory):
    # Arrange
    figures_before = set(plt.get_fignums())
    options = options_factory()
    # Act
    mcnemar([[10, 0], [0, 20]], **options)
    figures = [plt.figure(n) for n in set(plt.get_fignums()) - figures_before]
    labels = " ".join(
        t.get_text() for fig in figures for ax in fig.axes for t in ax.texts
    )
    for fig in figures:
        plt.close(fig)
    # Assert
    assert "$OR$ is undefined" in labels


@pytest.mark.parametrize("changed", [1, 3, 10, 50])
def test_equal_changes_in_both_directions_give_p_of_one(changed):
    # Arrange
    table = [[10, changed], [changed, 20]]
    # Act
    result = mcnemar(table)
    # Assert
    assert result["pvalue"] == 1.0


@pytest.mark.parametrize("b, c", [(2, 9), (9, 2), (6, 1), (3, 3), (0, 5), (0, 0)])
def test_exact_p_is_the_two_sided_binomial_sum(b, c):
    # Arrange
    n = b + c
    tail = sum(math.comb(n, k) for k in range(min(b, c) + 1)) / 2**n
    # Act
    result = mcnemar([[10, b], [c, 20]], exact=True)
    # Assert
    assert result["pvalue"] == pytest.approx(min(1.0, 2 * tail), rel=1e-12)


def test_exact_result_through_run_test_is_verified():
    # Arrange
    result = run_test("mcnemar", data=[[10, 2], [9, 20]], exact=True)
    # Act
    check = verify(result)
    # Assert
    assert check["verified"], check["summary"]


def test_exact_result_is_written_without_a_chi_square():
    # Arrange
    table = [[10, 2], [9, 20]]
    # Act
    line = run_test("mcnemar", data=table, exact=True)["apa"]["plain"]
    # Assert
    assert line == "p = .065, OR = 0.22, N = 41"


# EOF
