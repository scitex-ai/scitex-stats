#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for test_anova_rm."""

import numpy as np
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


# EOF
