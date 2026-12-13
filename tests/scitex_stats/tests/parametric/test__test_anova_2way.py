#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for test_anova_2way."""

import numpy as np
import pandas as pd

from scitex_stats.tests.parametric import test_anova_2way as anova_2way


def test_main_effect_pvalues_are_nonzero_for_large_effects():
    # Arrange
    rng = np.random.default_rng(2)
    rows = [
        {"a": a, "b": b, "y": rng.normal(10.0 * ia + 10.0 * ib, 1.0)}
        for ia, a in enumerate("xy")
        for ib, b in enumerate("uv")
        for _ in range(30)
    ]
    # Act
    res = anova_2way(pd.DataFrame(rows), factor_a="a", factor_b="b", value="y")
    # Assert
    assert all(r["pvalue"] > 0.0 for r in res[:2])


# EOF
