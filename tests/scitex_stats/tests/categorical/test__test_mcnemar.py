#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for test_mcnemar."""

import logging

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pytest  # noqa: E402
from scipy import stats  # noqa: E402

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


# EOF
