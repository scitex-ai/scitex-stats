#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for test_cochran_q."""

import numpy as np
import pandas as pd
import pytest

from scitex_stats.tests.categorical import test_cochran_q as cochran_q


def test_binary_long_table_without_column_arguments_is_refused():
    # Arrange
    data = pd.DataFrame(
        {"subject": [1, 0, 1, 0], "condition": [0, 1, 1, 0], "value": [1, 0, 1, 0]}
    )
    # Act
    # Assert
    with pytest.raises(ValueError, match="subject_col, condition_col and value_col"):
        cochran_q(data)


def test_tiny_pvalue_is_kept_nonzero():
    # Arrange
    binary = np.column_stack([np.zeros(80), np.ones(80), np.ones(80)])
    binary[::7, 0] = 1
    # Act
    res = cochran_q(binary)
    # Assert
    assert 0.0 < res["pvalue"] < 1e-10


# EOF
