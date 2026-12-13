#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Returned p-values and statistics keep full floating-point precision.

Regression: ``correct_holm`` stored ``round(p_adj, 6)``, so a corrected
p-value of 1.56e-10 came back as 0.0. Several test result objects and
post-hoc tables rounded the same way, and some computed upper-tail
p-values as ``1 - cdf`` (exactly 0.0 below ~1e-16). Rounding belongs in
formatters only.
"""

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from scitex_stats.correct import (
    correct_bonferroni,
    correct_fdr,
    correct_holm,
    correct_pvalues,
    correct_sidak,
)
from scitex_stats.posthoc import posthoc_dunnett, posthoc_games_howell, posthoc_tukey
from scitex_stats.tests.categorical import test_cochran_q as cochran_q
from scitex_stats.tests.categorical import test_mcnemar as mcnemar
from scitex_stats.tests.nonparametric import test_friedman as friedman
from scitex_stats.tests.parametric import test_anova_2way as anova_2way
from scitex_stats.tests.parametric import test_anova_rm as anova_rm

RAW = [5.2e-11, 1e-20, 3e-8, 0.04]


def _adjusted(out):
    if isinstance(out, dict):
        out = [out]
    return list(pd.DataFrame(out)["pvalue_adjusted"])


def _holm_reference(pvalues):
    m = len(pvalues)
    order = np.argsort(pvalues)
    adjusted = [0.0] * m
    running = 0.0
    for rank, idx in enumerate(order):
        running = min(max(running, (m - rank) * pvalues[idx]), 1.0)
        adjusted[idx] = running
    return adjusted


def _bh_reference(pvalues):
    m = len(pvalues)
    order = np.argsort(pvalues)
    adjusted = [0.0] * m
    running = 1.0
    for rank in range(m, 0, -1):
        idx = order[rank - 1]
        running = min(running, pvalues[idx] * m / rank, 1.0)
        adjusted[idx] = running
    return adjusted


def _separated_groups():
    rng = np.random.default_rng(0)
    return [rng.normal(loc, 1.0, 30) for loc in (0.0, 10.0, 20.0)]


class TestCorrectionsKeepFullPrecision:
    def test_holm_small_pvalues_equal_formula_exactly(self):
        # Arrange
        results = [{"pvalue": p} for p in RAW]
        # Act
        adjusted = _adjusted(correct_holm(results, verbose=False))
        # Assert
        assert adjusted == _holm_reference(RAW)

    def test_holm_reported_example_is_nonzero(self):
        # Arrange: the reported case, 5.2e-11 among four tests
        results = [{"pvalue": p} for p in RAW]
        # Act
        adjusted = _adjusted(correct_holm(results, verbose=False))
        # Assert
        assert adjusted[0] == 3 * 5.2e-11

    def test_holm_alpha_adjusted_is_not_rounded(self):
        # Arrange
        results = [{"pvalue": p} for p in RAW]
        # Act
        out = pd.DataFrame(correct_holm(results, alpha=0.05, verbose=False))
        # Assert
        assert sorted(out["alpha_adjusted"]) == sorted(0.05 / k for k in (4, 3, 2, 1))

    def test_bonferroni_small_pvalues_equal_formula_exactly(self):
        # Arrange
        results = [{"pvalue": p} for p in RAW]
        # Act
        adjusted = _adjusted(correct_bonferroni(results, verbose=False))
        # Assert
        assert adjusted == [min(p * len(RAW), 1.0) for p in RAW]

    def test_fdr_bh_small_pvalues_equal_formula(self):
        # Arrange
        results = [{"pvalue": p} for p in RAW]
        # Act
        adjusted = _adjusted(correct_fdr(results, method="bh", verbose=False))
        # Assert
        assert adjusted == pytest.approx(_bh_reference(RAW), rel=1e-15, abs=0)

    def test_sidak_small_pvalues_equal_stable_formula_exactly(self):
        # Arrange
        results = [{"pvalue": p} for p in RAW]
        # Act
        adjusted = _adjusted(correct_sidak(results, verbose=False))
        # Assert
        assert adjusted == [float(-np.expm1(len(RAW) * np.log1p(-p))) for p in RAW]

    def test_sidak_tiny_pvalue_is_not_zero(self):
        # Arrange: 1 - (1 - 1e-20)**4 is exactly 0.0 in floating point
        results = [{"pvalue": p} for p in RAW]
        # Act
        adjusted = _adjusted(correct_sidak(results, verbose=False))
        # Assert
        assert adjusted[1] == pytest.approx(4e-20, rel=1e-12, abs=0)

    @pytest.mark.parametrize("method", ["bonferroni", "holm", "fdr_bh", "sidak"])
    def test_correct_pvalues_keeps_small_values(self, method):
        # Arrange
        pvalues = list(RAW)
        # Act
        out = correct_pvalues(pvalues, method=method)
        # Assert
        assert all(c > 0.0 for c in out["corrected_pvalues"])


class TestPosthocKeepFullPrecision:
    @pytest.mark.parametrize("func", [posthoc_tukey, posthoc_games_howell])
    def test_pairwise_pvalues_are_nonzero(self, func):
        # Arrange
        groups = _separated_groups()
        # Act
        out = func(groups, return_as="dataframe")
        # Assert
        assert (out["pvalue"] > 0.0).all()

    @pytest.mark.parametrize("func", [posthoc_tukey, posthoc_games_howell])
    def test_pairwise_means_are_unrounded(self, func):
        # Arrange
        groups = _separated_groups()
        # Act
        out = func(groups, return_as="dataframe")
        # Assert
        assert out.loc[0, "mean_i"] == float(np.mean(groups[0]))

    def test_dunnett_pvalues_are_nonzero(self):
        # Arrange
        control, *treatments = _separated_groups()
        # Act
        out = posthoc_dunnett(control, treatments, return_as="dataframe")
        # Assert
        assert (out["pvalue"] > 0.0).all()

    def test_dunnett_means_are_unrounded(self):
        # Arrange
        control, *treatments = _separated_groups()
        # Act
        out = posthoc_dunnett(control, treatments, return_as="dataframe")
        # Assert
        assert out.loc[0, "mean_control"] == float(np.mean(control))


class TestResultObjectsKeepFullPrecision:
    def test_anova_rm_pvalue_equals_f_survival_exactly(self):
        # Arrange
        rng = np.random.default_rng(1)
        data = np.column_stack([rng.normal(loc, 1.0, 40) for loc in (0.0, 5.0, 10.0)])
        # Act
        res = anova_rm(data, correction="none")
        # Assert
        assert res["pvalue"] == float(
            stats.f.sf(res["statistic"], res["df_effect"], res["df_error"])
        )

    def test_anova_2way_main_effect_pvalues_nonzero(self):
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

    def test_mcnemar_tiny_pvalue_nonzero(self):
        # Arrange
        table = [[50, 0], [200, 50]]
        # Act
        res = mcnemar(table)
        # Assert
        assert 0.0 < res["pvalue"] < 1e-10

    def test_cochran_q_tiny_pvalue_nonzero(self):
        # Arrange
        binary = np.column_stack([np.zeros(80), np.ones(80), np.ones(80)])
        binary[::7, 0] = 1
        # Act
        res = cochran_q(binary)
        # Assert
        assert 0.0 < res["pvalue"] < 1e-10

    def test_friedman_tiny_pvalue_nonzero(self):
        # Arrange
        rng = np.random.default_rng(3)
        data = np.column_stack([rng.normal(loc, 0.1, 60) for loc in (0, 1, 2)])
        # Act
        res = friedman(data)
        # Assert
        assert 0.0 < res["pvalue"] < 1e-10


# EOF
