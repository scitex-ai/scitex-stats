#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for test_mcnemar."""

from scitex_stats.tests.categorical import test_mcnemar as mcnemar


def test_tiny_pvalue_is_kept_nonzero():
    # Arrange
    table = [[50, 0], [200, 50]]
    # Act
    res = mcnemar(table)
    # Assert
    assert 0.0 < res["pvalue"] < 1e-10


# EOF
