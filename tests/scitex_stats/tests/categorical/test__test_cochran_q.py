#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for test_cochran_q."""

import numpy as np

from scitex_stats.tests.categorical import test_cochran_q as cochran_q


def test_tiny_pvalue_is_kept_nonzero():
    # Arrange
    binary = np.column_stack([np.zeros(80), np.ones(80), np.ones(80)])
    binary[::7, 0] = 1
    # Act
    res = cochran_q(binary)
    # Assert
    assert 0.0 < res["pvalue"] < 1e-10


# EOF
