#!/usr/bin/env python3
# File: src/scitex_stats/power/_power_analysis.py

"""Test-type-dispatched power or required-sample-size calculation."""

from __future__ import annotations

from typing import Optional

import numpy as np

from ._power import (
    _check_effect,
    check_finite,
    check_power_input,
    plain_n,
    power_ttest,
    sample_size_ttest,
    second_n,
    smallest_n,
)

__all__ = ["power_analysis"]


def power_analysis(
    test_type: str = "ttest",
    effect_size: Optional[float] = None,
    alpha: float = 0.05,
    power: float = 0.8,
    n: Optional[int] = None,
    n_groups: int = 2,
    ratio: float = 1.0,
) -> dict:
    """Statistical power (given `n`) or required sample size (given `power`).

    Parameters
    ----------
    test_type
        ``"ttest"`` (two-sample; Cohen's d), ``"anova"`` (Cohen's f),
        ``"correlation"`` (r) or ``"chi2"`` (Cohen's w, ``n_groups - 1``
        df). Anything else raises ``ValueError``.
    effect_size
        Required for every test type. Zero (or a value that is not finite) raises
        ``ValueError`` when a sample size is asked for.
    alpha, power
        Significance level, strictly between 0 and 1, and target power, above
        `alpha` and below 1. Anything else raises ``ValueError``.
    n
        Sample size (per group for t-test / ANOVA). Given → power is
        computed; omitted → the required sample size is computed: the
        smallest one that reaches `power`, without an upper limit. A whole
        number: at least 2 per group (t-test, ANOVA), at least 4
        (correlation), at least 1 (chi2); anything else raises ``ValueError``.
    n_groups, ratio
        Number of groups (ANOVA / chi2; a whole number of at least 2) and
        n2/n1 ratio (t-test).

    Returns
    -------
    dict
        JSON-native: ``test_type``, ``mode`` (``"power_calculation"`` or
        ``"sample_size_calculation"``) and the computed quantities.
    """
    n, n_groups = plain_n(n), plain_n(n_groups)
    if test_type == "ttest":
        result = _power_ttest_mode(effect_size, alpha, power, n, ratio)
    elif test_type == "anova":
        result = _power_anova(effect_size, alpha, power, n, n_groups)
    elif test_type == "correlation":
        result = _power_correlation(effect_size, alpha, power, n)
    elif test_type == "chi2":
        result = _power_chi2(effect_size, alpha, power, n, n_groups)
    else:
        raise ValueError(f"Unknown test_type: {test_type}")
    return {"test_type": test_type, **result}


def _power_ttest_mode(
    effect_size: Optional[float],
    alpha: float,
    power: float,
    n: Optional[int],
    ratio: float,
) -> dict:
    """Two-sample t-test power (given n) or sample size (given power)."""
    if n is not None and effect_size is not None:
        check_power_input(alpha, counts=[("n", n, 2)])
        if not (np.isfinite(ratio) and ratio > 0):
            raise ValueError(f"ratio must be positive, got {ratio}")
        calculated_power = power_ttest(
            effect_size=effect_size,
            n1=n,
            n2=second_n(n, ratio),
            alpha=alpha,
            test_type="two-sample",
        )
        return {
            "mode": "power_calculation",
            "power": calculated_power,
            "n1": n,
            "n2": second_n(n, ratio),
            "effect_size": effect_size,
            "alpha": alpha,
        }
    if effect_size is not None:
        n1, n2 = sample_size_ttest(
            effect_size=effect_size,
            power=power,
            alpha=alpha,
            ratio=ratio,
        )
        return {
            "mode": "sample_size_calculation",
            "required_n1": n1,
            "required_n2": n2,
            "total_n": n1 + n2,
            "effect_size": effect_size,
            "target_power": power,
            "alpha": alpha,
        }
    raise ValueError("Either n or effect_size must be provided")


def _power_anova(
    effect_size: float | None,
    alpha: float,
    power: float,
    n: int | None,
    n_groups: int,
) -> dict:
    """ANOVA power calculation."""
    from scipy import stats as scipy_stats

    if effect_size is None:
        raise ValueError("effect_size required for ANOVA power")

    def power_at(n_per_group: int) -> float:
        df1 = n_groups - 1
        df2 = n_groups * n_per_group - n_groups
        nc = effect_size**2 * n_per_group * n_groups
        f_crit = scipy_stats.f.isf(alpha, df1, df2)
        if nc == 0:  # SciPy's non-central F gives alpha - 1 here (1.18.1)
            return float(scipy_stats.f.sf(f_crit, df1, df2))
        return float(scipy_stats.ncf.sf(f_crit, df1, df2, nc))

    if n is not None:
        check_finite(effect_size, "effect_size (f)")
        check_power_input(alpha, counts=[("n", n, 2), ("n_groups", n_groups, 2)])
        return {
            "mode": "power_calculation",
            "power": power_at(n),
            "n_per_group": n,
            "n_groups": n_groups,
            "effect_size_f": effect_size,
            "alpha": alpha,
        }
    else:
        _check_effect(effect_size, "effect_size (f)")
        check_power_input(alpha, power=power, counts=[("n_groups", n_groups, 2)])
        required = smallest_n(lambda size: power_at(size) >= power, 2)

        return {
            "mode": "sample_size_calculation",
            "required_n_per_group": required,
            "total_n": required * n_groups,
            "n_groups": n_groups,
            "effect_size_f": effect_size,
            "target_power": power,
            "alpha": alpha,
        }


def _power_correlation(
    effect_size: float | None,
    alpha: float,
    power: float,
    n: int | None,
) -> dict:
    """Correlation power calculation."""
    from scipy import optimize
    from scipy import stats as scipy_stats

    if effect_size is None:
        raise ValueError("effect_size (r) required for correlation power")
    if not -1 < effect_size < 1:
        raise ValueError(
            f"effect_size (r) must lie strictly between -1 and 1, got {effect_size}"
        )

    def power_at(size: int) -> float:
        """Power of the two-sided test at this n: both tails (Fisher z)."""
        shift = np.arctanh(effect_size) * np.sqrt(size - 3)
        cutoff_alpha = float(alpha)
        if cutoff_alpha >= 2 * np.finfo(float).tiny:
            z_crit = scipy_stats.norm.isf(cutoff_alpha / 2)
        else:
            # A subnormal alpha / 2 can lose precision or round to zero.
            log_tail = np.log(cutoff_alpha) - np.log(2)
            lower = scipy_stats.norm.isf(cutoff_alpha)
            z_crit = optimize.brentq(
                lambda z: scipy_stats.norm.logsf(z) - log_tail, lower, lower + 1
            )
        log_right = scipy_stats.norm.logsf(z_crit - shift)
        log_left = scipy_stats.norm.logsf(z_crit + shift)
        return float(np.exp(np.logaddexp(log_right, log_left)))

    if n is not None:
        check_power_input(alpha, counts=[("n", n, 4)])
        return {
            "mode": "power_calculation",
            "power": power_at(n),
            "n": n,
            "effect_size_r": effect_size,
            "alpha": alpha,
        }
    else:
        _check_effect(effect_size, "effect_size (r)")
        check_power_input(alpha, power=power)
        # The smallest n whose power, counted over both tails as above, reaches
        # the target. The closed form with one tail asks for too many where the
        # other tail counts (r = .05, power .1: 187 where 173 are enough).
        required_n = smallest_n(lambda size: power_at(size) >= power, 4)
        return {
            "mode": "sample_size_calculation",
            "required_n": required_n,
            "effect_size_r": effect_size,
            "target_power": power,
            "alpha": alpha,
        }


def _power_chi2(
    effect_size: float | None,
    alpha: float,
    power: float,
    n: int | None,
    n_groups: int,
) -> dict:
    """Chi-square power calculation."""
    from scipy import stats as scipy_stats

    if effect_size is None:
        raise ValueError("effect_size (w) required for chi2 power")

    df = n_groups - 1  # Simplified: using n_groups as number of cells

    def power_at(total: int) -> float:
        chi2_crit = scipy_stats.chi2.isf(alpha, df)
        return float(scipy_stats.ncx2.sf(chi2_crit, df, effect_size**2 * total))

    if n is not None:
        check_finite(effect_size, "effect_size (w)")
        check_power_input(alpha, counts=[("n", n, 1), ("n_groups", n_groups, 2)])
        return {
            "mode": "power_calculation",
            "power": power_at(n),
            "n": n,
            "df": df,
            "effect_size_w": effect_size,
            "alpha": alpha,
        }
    else:
        _check_effect(effect_size, "effect_size (w)")
        check_power_input(alpha, power=power, counts=[("n_groups", n_groups, 2)])
        required = smallest_n(lambda size: power_at(size) >= power, 1)

        return {
            "mode": "sample_size_calculation",
            "required_n": required,
            "df": df,
            "effect_size_w": effect_size,
            "target_power": power,
            "alpha": alpha,
        }


# EOF
