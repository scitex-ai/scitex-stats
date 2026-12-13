#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for test_friedman."""

import numpy as np

from scitex_stats.tests.nonparametric import test_friedman as friedman


def test_tiny_pvalue_is_kept_nonzero():
    # Arrange
    rng = np.random.default_rng(3)
    data = np.column_stack([rng.normal(loc, 0.1, 60) for loc in (0, 1, 2)])
    # Act
    res = friedman(data)
    # Assert
    assert 0.0 < res["pvalue"] < 1e-10


# EOF
