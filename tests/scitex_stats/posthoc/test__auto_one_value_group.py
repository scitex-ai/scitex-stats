#!/usr/bin/env python3
# File: tests/scitex_stats/posthoc/test__auto_one_value_group.py

"""A group with one value in the Games-Howell rows of run_posthoc.

Groups [1, 2, 3, 2.5] and [5]: the first group is not constant, so the reason
for the missing q and p must name the single value, not "both groups are constant".
"""

import numpy as np

from scitex_stats.posthoc._auto import _games_howell


def _reason_for_one_value_group():
    groups = [np.array([1.0, 2.0, 3.0, 2.5]), np.array([5.0])]
    return _games_howell(groups, 0.05, 0.95)[0]["undefined"]


def test_one_value_group_is_not_called_constant():
    # Arrange
    word = "constant"
    # Act
    reason = _reason_for_one_value_group()
    # Assert
    assert word not in reason


def test_one_value_group_reason_names_the_single_value():
    # Arrange
    words = "only one value"
    # Act
    reason = _reason_for_one_value_group()
    # Assert
    assert words in reason
