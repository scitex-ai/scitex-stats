#!/usr/bin/env python3
"""P-values and critical values for many comparisons at once.

The one place where the post-hoc tests get their distributions:

* all pairs (Tukey, Games-Howell): the studentized range distribution;
* each group against a control (Dunnett): the largest of ``k`` correlated t
  statistics, integrated numerically. SciPy's ``dunnett`` draws random points, so
  its last digits change from call to call; these do not.
"""

from __future__ import annotations

from functools import lru_cache

import numpy as np
from scipy import optimize, special, stats

#: Below this the integrals carry no reliable digits; Bonferroni's bound is given.
_SMALLEST_INTEGRATED = 1e-9


def checked_groups(groups, each_needs=1):
    """The groups as arrays of numbers; refused when no comparison can be made.

    A missing value would make the comparison "not significant" without a word.
    """
    arrays = [np.asarray(g, dtype=float) for g in groups]
    for i, g in enumerate(arrays, 1):
        if g.ndim != 1 or len(g) < each_needs or not np.isfinite(g).all():
            raise ValueError(
                f"Group {i} must be a list of at least {each_needs} finite numbers; "
                "take missing values out first"
            )
    if sum(map(len, arrays)) <= len(arrays):
        raise ValueError("The groups need more values than there are groups")
    return arrays


def _between_bounds(p, one, n_comparisons):
    """``p`` kept between the single p-value and Bonferroni's, as it must be."""
    bonferroni = min(one * n_comparisons, 1.0)
    if not p > _SMALLEST_INTEGRATED:
        return float(bonferroni)
    return float(min(max(p, one), bonferroni))


def all_pairs_pvalue(t_stat, k, df):
    """P-value of one of all pairs of ``k`` groups, from its two-sided t statistic."""
    t_stat = abs(t_stat)
    p = stats.studentized_range.sf(np.sqrt(2) * t_stat, k, df)
    return _between_bounds(p, 2 * stats.t.sf(t_stat, df), k * (k - 1) / 2)


def all_pairs_critical(k, df, alpha):
    """Critical value of the studentized range (``sqrt(2)`` times that of ``t``)."""
    return float(stats.studentized_range.ppf(1 - alpha, k, df))


@lru_cache(maxsize=4)
def _nodes(n):
    return np.polynomial.legendre.leggauss(n)


def _dunnett_cdf(c, loadings, df, two_sided):
    """P(no statistic beyond ``c``); correlations are ``loadings[i] * loadings[j]``."""
    x, w = _nodes(300)
    # The control group's share, a standard normal.
    z, wz = 9 * x, 9 * w * stats.norm.pdf(9 * x)
    # The estimated standard deviation over the true one, on a log scale.
    low, high = np.log(np.sqrt(stats.chi2.ppf([1e-15, 1 - 1e-15], df) / df))
    log_s = (high - low) / 2 * x + (high + low) / 2
    s = np.exp(log_s)
    ws = (high - low) / 2 * w * s * np.sqrt(df) * stats.chi.pdf(s * np.sqrt(df), df)
    inside = np.ones((len(s), len(z)))
    for loading in loadings:
        rest = np.sqrt(1 - loading**2)
        upper = special.ndtr((c * s[:, None] - loading * z) / rest)
        if two_sided:
            upper = upper - special.ndtr((-c * s[:, None] - loading * z) / rest)
        inside *= upper
    return float(ws @ inside @ wz)


def dunnett_loadings(n_control, n_treatments):
    """Loadings of the correlations between the comparisons with one control."""
    n = np.asarray(n_treatments, dtype=float)
    return np.sqrt(n / (n + n_control))


def dunnett_pvalue(t_stat, loadings, df, alternative="two-sided"):
    """P-value of one treatment against the control among ``len(loadings)``."""
    if alternative == "two-sided":
        t_stat, one = abs(t_stat), 2 * stats.t.sf(abs(t_stat), df)
    else:
        t_stat = t_stat if alternative == "greater" else -t_stat
        one = stats.t.sf(t_stat, df)
    p = 1 - _dunnett_cdf(t_stat, loadings, df, alternative == "two-sided")
    return _between_bounds(p, one, len(loadings))


def dunnett_critical(loadings, df, alpha, alternative="two-sided"):
    """The value the largest statistic exceeds with probability ``alpha``."""
    two_sided = alternative == "two-sided"
    tail = alpha / 2 if two_sided else alpha
    low, high = stats.t.isf(tail, df), stats.t.isf(tail / len(loadings), df)
    if len(loadings) == 1:
        return float(low)
    return float(
        optimize.brentq(
            lambda c: _dunnett_cdf(c, loadings, df, two_sided) - (1 - alpha),
            low - 1e-6,
            high + 1e-6,
            xtol=1e-10,
        )
    )
