#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for test_anova_rm."""

import numpy as np
import pytest
from scipy import stats

from scitex_stats.tests.parametric import test_anova_rm as anova_rm


def test_pvalue_equals_f_survival_function_exactly():
    # Arrange
    rng = np.random.default_rng(1)
    data = np.column_stack([rng.normal(loc, 1.0, 40) for loc in (0.0, 5.0, 10.0)])
    # Act
    res = anova_rm(data, correction="none")
    # Assert
    assert res["pvalue"] == float(
        stats.f.sf(res["statistic"], res["df_effect"], res["df_error"])
    )


_UNEQUAL = np.array(
    [[1.0, 2.0, 9.0], [2.0, 2.5, 3.0], [1.5, 3.0, 12.0], [2.5, 2.0, 1.0], [1.0, 1.5, 15.0], [2.0, 3.5, 4.0]]
)


@pytest.mark.parametrize("asked, applied", [("auto", "greenhouse-geisser"), ("none", "none")])
def test_without_the_sphericity_test_auto_is_the_cautious_choice(asked, applied):
    # Arrange
    options = {"correction": asked, "check_sphericity": False}
    # Act
    result = anova_rm(_UNEQUAL, **options)
    # Assert
    assert result["correction_applied"] == applied
