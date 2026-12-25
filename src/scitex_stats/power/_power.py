#!/usr/bin/env python3
# Timestamp: "2025-10-01 14:55:00 (ywatanabe)"
# File: scitex_stats/utils/_power.py

"""
Functionalities:
  - Compute statistical power for t-tests
  - Perform power analysis for sample size determination
  - Support both a priori and post-hoc power analysis
  - Handle various test types (one-sample, two-sample, paired)

Dependencies:
  - packages: numpy, scipy

IO:
  - input: Effect size, sample sizes, alpha level
  - output: Statistical power (float between 0 and 1)
"""

"""Imports"""
import argparse
from typing import Callable, Iterable, Literal, Optional, Tuple, Union

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

from scitex_stats._logging import getLogger

logger = getLogger(__name__)

"""Functions"""


def _t_upper_tail(t: float, df: float, ncp: float) -> float:
    """P(T > t) of the noncentral t distribution for |ncp| > 37.

    SciPy's noncentral t fails there. The probability is computed from the definition T = (Z + ncp) / sqrt(V / df), as the mean over Z
    of the chi-square probability of V (Gauss-Hermite, Z standard normal).
    """
    nodes, weights = np.polynomial.hermite_e.hermegauss(60)
    top = nodes + ncp
    if t > 0:
        inside = np.where(top > 0, stats.chi2.cdf(df * (top / t) ** 2, df), 0.0)
    elif t < 0:
        inside = np.where(top < 0, stats.chi2.sf(df * (top / t) ** 2, df), 1.0)
    else:
        inside = (top > 0).astype(float)
    return float(np.sum(weights * inside) / np.sum(weights))


def _check_probability(value: float, name: str) -> None:
    if not 0 < value < 1:
        raise ValueError(f"{name} must lie strictly between 0 and 1, got {value}")


def check_power_input(
    alpha: float,
    power: Optional[float] = None,
    counts: Iterable[Tuple[str, object, int]] = (),
) -> None:
    """Refuse input that no power and no sample size exists for.

    `alpha` lies strictly between 0 and 1. A target `power` (given when a
    sample size is asked for) lies above alpha and below 1: every sample size
    has more power than alpha, so a lower target would be met by any n. Each of
    `counts`, as (name, value, least), is a whole number of at least `least`.
    """
    if power is not None:
        _check_probability(power, "power")
    _check_probability(alpha, "alpha")
    if power is not None and not power > alpha:
        raise ValueError(
            f"power must lie above alpha ({alpha}) and below 1, got {power}: "
            "no sample size has less power than alpha"
        )
    for name, value, least in counts:
        if not _is_whole(value) or value < least:
            raise ValueError(
                f"{name} must be a whole number of at least {least}, "
                f"got {value!r}" if isinstance(value, str) else
                f"{name} must be a whole number of at least {least}, got {value}"
            )


def _is_whole(value: object) -> bool:
    """A count: 10 and 10.0, not 10.7, not NaN, not True, not a text."""
    try:
        return (
            not isinstance(value, bool)
            and bool(np.isfinite(value))
            and value == int(value)
        )
    except (TypeError, ValueError, OverflowError):
        return False


def check_finite(value: Optional[float], name: str = "effect_size") -> None:
    """An effect a power can be calculated for; zero is one (its power is alpha)."""
    if value is None or not np.isfinite(value):
        raise ValueError(f"{name} must be a finite number, got {value}")


def _check_effect(value: Optional[float], name: str = "effect_size") -> None:
    """An effect a sample size can be found for: finite and not zero."""
    check_finite(value, name)
    if value == 0:
        raise ValueError(
            f"{name} is zero: no sample size gives power for an effect of zero"
        )


def smallest_n(reaches: Callable[[int], bool], start: int) -> int:
    """The smallest n >= start for which `reaches(n)` holds.

    `reaches` must turn from False to True once. The answer is bracketed by
    doubling and then bisected, so it is never the bound of a search range.
    """
    if reaches(start):
        return start
    low, high = start, 2 * start
    while not reaches(high):
        low, high = high, 2 * high
        if high > 2**53:
            raise ValueError(
                "the effect is too small: the required sample size exceeds 2**53"
            )
    while high - low > 1:
        middle = (low + high) // 2
        if reaches(middle):
            high = middle
        else:
            low = middle
    return high


def second_n(n1: int, ratio: float) -> int:
    """Size of the second group, ratio * n1 rounded down (0.29 * 100 is 29, not 28)."""
    return int(np.floor(n1 * ratio * (1 + 1e-12)))


def plain_n(n: Optional[int]) -> Optional[int]:
    """A sample size as a Python number: n1 * n2 runs over in a NumPy int8."""
    return n.item() if isinstance(n, (np.generic, np.ndarray)) else n


def power_ttest(
    effect_size: float,
    n: Optional[int] = None,
    n1: Optional[int] = None,
    n2: Optional[int] = None,
    alpha: float = 0.05,
    alternative: Literal["two-sided", "greater", "less"] = "two-sided",
    test_type: Literal["one-sample", "two-sample", "paired"] = "two-sample",
) -> float:
    """
    Compute statistical power for t-test.

    Parameters
    ----------
    effect_size : float
        Cohen's d effect size, with its sign: a one-sided test has power only
        for an effect in the direction it tests ("greater": d > 0, "less": d < 0)
    n : int, optional
        Sample size (for one-sample or paired tests), a whole number of at least 2
    n1 : int, optional
        Sample size for first group (two-sample tests), a whole number of at least 2
    n2 : int, optional
        Sample size for second group (two-sample tests), a whole number of at least 2
    alpha : float, default 0.05
        Significance level, strictly between 0 and 1
    alternative : {'two-sided', 'greater', 'less'}, default 'two-sided'
        Alternative hypothesis type
    test_type : {'one-sample', 'two-sample', 'paired'}, default 'two-sample'
        Type of t-test

    Returns
    -------
    float
        Statistical power (probability of detecting effect if it exists)

    Notes
    -----
    Statistical power is the probability of rejecting the null hypothesis
    when the alternative hypothesis is true. In other words, it's the
    probability of correctly detecting an effect when it exists.

    Power = P(reject H0 | H1 is true)

    Common power benchmarks:
    - 0.80 (80%): Minimum acceptable power (Cohen, 1988)
    - 0.90 (90%): High power
    - 0.95 (95%): Very high power

    For two-sample tests, this function assumes equal sample sizes by default.
    If n1 and n2 differ, the harmonic mean is used:

    .. math::
        n_{eff} = \\frac{2 n_1 n_2}{n_1 + n_2}

    References
    ----------
    .. [1] Cohen, J. (1988). Statistical Power Analysis for the Behavioral
           Sciences (2nd ed.). Routledge.
    .. [2] Faul, F., Erdfelder, E., Lang, A. G., & Buchner, A. (2007).
           G*Power 3: A flexible statistical power analysis program for the
           social, behavioral, and biomedical sciences. Behavior Research
           Methods, 39(2), 175-191.

    Examples
    --------
    >>> # Two-sample t-test with n=30 per group, d=0.5
    >>> power_ttest(effect_size=0.5, n1=30, n2=30)
    0.477...

    >>> # One-sample t-test with n=50, d=0.5
    >>> power_ttest(effect_size=0.5, n=50, test_type='one-sample')
    0.696...

    >>> # Paired t-test with n=25 pairs, d=0.8
    >>> power_ttest(effect_size=0.8, n=25, test_type='paired')
    0.927...

    >>> # One-sided test has higher power
    >>> power_ttest(effect_size=0.5, n1=30, n2=30, alternative='greater')
    0.628...
    """
    n, n1, n2 = plain_n(n), plain_n(n1), plain_n(n2)

    # Validate inputs
    check_finite(effect_size)
    if test_type in ["one-sample", "paired"]:
        if n is None:
            raise ValueError(f"n must be specified for {test_type} test")
        check_power_input(alpha, counts=[("n", n, 2)])
        sample_size = n
    elif test_type == "two-sample":
        if n1 is None or n2 is None:
            raise ValueError("n1 and n2 must be specified for two-sample test")
        check_power_input(alpha, counts=[("n1", n1, 2), ("n2", n2, 2)])
        # Use harmonic mean for unequal sample sizes
        sample_size = 2 * n1 * n2 / (n1 + n2)
    else:
        raise ValueError(f"Unknown test_type: {test_type}")

    # Determine degrees of freedom
    if test_type == "two-sample":
        df = n1 + n2 - 2
    else:
        df = sample_size - 1

    # Non-centrality: d * sqrt(n_eff / 2) for two samples, d * sqrt(n) otherwise
    if test_type == "two-sample":
        ncp = effect_size * np.sqrt(sample_size / 2)
    else:
        ncp = effect_size * np.sqrt(sample_size)

    if alternative not in ("two-sided", "greater", "less"):
        raise ValueError(f"Unknown alternative: {alternative}")
    if abs(ncp) <= 37:
        # The same steps as in earlier releases, to the last digit: stored results
        # of a t-test stay verifiable (`scitex_stats.verify` compares every digit).
        if alternative == "two-sided":
            t_crit, size = stats.t.ppf(1 - alpha / 2, df), abs(ncp)  # either sign
            power = 1 - stats.nct.cdf(t_crit, df, size) + stats.nct.cdf(-t_crit, df, size)
        elif alternative == "greater":
            power = 1 - stats.nct.cdf(stats.t.ppf(1 - alpha, df), df, ncp)
        else:
            power = stats.nct.cdf(stats.t.ppf(alpha, df), df, ncp)
    elif alternative == "two-sided":
        t_crit = stats.t.isf(alpha / 2, df)
        power = _t_upper_tail(t_crit, df, ncp) + _t_upper_tail(t_crit, df, -ncp)
    else:
        # P(T < -t | ncp) = P(T > t | -ncp)
        toward = ncp if alternative == "greater" else -ncp
        power = _t_upper_tail(stats.t.isf(alpha, df), df, toward)

    return float(power)


def sample_size_ttest(
    effect_size: float,
    power: float = 0.80,
    alpha: float = 0.05,
    alternative: Literal["two-sided", "greater", "less"] = "two-sided",
    test_type: Literal["one-sample", "two-sample", "paired"] = "two-sample",
    ratio: float = 1.0,
) -> Union[int, tuple]:
    """
    Determine required sample size for t-test with desired power.

    Parameters
    ----------
    effect_size : float
        Expected Cohen's d effect size, not zero. For a one-sided test its sign
        must agree with ``alternative``: positive for "greater", negative for "less"
    power : float, default 0.80
        Desired statistical power (0.80 = 80%), above `alpha` and below 1
    alpha : float, default 0.05
        Significance level
    alternative : {'two-sided', 'greater', 'less'}, default 'two-sided'
        Alternative hypothesis type
    test_type : {'one-sample', 'two-sample', 'paired'}, default 'two-sample'
        Type of t-test
    ratio : float, default 1.0
        Ratio of n2 to n1 for two-sample tests (n2 = ratio * n1)

    Returns
    -------
    int or tuple of int
        Required sample size(s)
        - For one-sample/paired: single integer n
        - For two-sample: tuple (n1, n2)

        The smallest n whose power reaches `power`, however large; at least 2
        per group.

    Raises
    ------
    ValueError
        If the effect is zero or not finite, if it points away from the
        direction tested, or if `power`, `alpha` or `ratio` is out of range.

    Examples
    --------
    >>> # Sample size for two-sample test with d=0.5, power=0.80
    >>> sample_size_ttest(effect_size=0.5, power=0.80)
    (64, 64)

    >>> # Sample size for one-sample test with d=0.5
    >>> sample_size_ttest(effect_size=0.5, test_type='one-sample')
    27

    >>> # Unequal allocation ratio
    >>> sample_size_ttest(effect_size=0.5, ratio=2.0)
    (51, 102)
    """
    _check_effect(effect_size)
    check_power_input(alpha, power=power)
    if not (np.isfinite(ratio) and ratio > 0):
        raise ValueError(f"ratio must be positive, got {ratio}")
    if (alternative == "greater" and effect_size < 0) or (
        alternative == "less" and effect_size > 0
    ):
        raise ValueError(
            f"effect_size {effect_size} points away from alternative={alternative!r}: "
            "no sample size reaches the requested power"
        )

    if test_type == "two-sample":

        def reaches(n1: int) -> bool:
            n2 = second_n(n1, ratio)
            if n2 < 2:
                return False
            achieved = power_ttest(
                effect_size=effect_size,
                n1=n1,
                n2=n2,
                alpha=alpha,
                alternative=alternative,
                test_type=test_type,
            )
            return achieved >= power

        n1_required = smallest_n(reaches, 2)
        return (n1_required, second_n(n1_required, ratio))

    def reaches_one(n: int) -> bool:
        achieved = power_ttest(
            effect_size=effect_size,
            n=n,
            alpha=alpha,
            alternative=alternative,
            test_type=test_type,
        )
        return achieved >= power

    return smallest_n(reaches_one, 2)


"""Main function"""


def main(args):
    """Demonstrate power analysis functionality."""
    logger.info("Demonstrating statistical power analysis")

    # Example 1: Effect size vs power
    logger.info("\n=== Example 1: Effect Size vs Power ===")

    effect_sizes = [0.2, 0.5, 0.8, 1.0, 1.2]
    n_per_group = 30

    results = []
    for d in effect_sizes:
        power = power_ttest(effect_size=d, n1=n_per_group, n2=n_per_group)
        logger.info(f"d = {d:.1f}, n = {n_per_group} per group → Power = {power:.3f}")
        results.append({"effect_size": d, "power": power})

    # Example 2: Sample size vs power
    logger.info("\n=== Example 2: Sample Size vs Power ===")

    d = 0.5  # Medium effect
    sample_sizes = [10, 20, 30, 50, 100, 200]

    power_results = []
    for n in sample_sizes:
        power = power_ttest(effect_size=d, n1=n, n2=n)
        logger.info(f"n = {n} per group, d = {d} → Power = {power:.3f}")
        power_results.append({"n": n, "power": power})

    # Example 3: Required sample size
    logger.info("\n=== Example 3: Required Sample Size ===")

    target_power = 0.80
    for d in [0.2, 0.5, 0.8]:
        n1, n2 = sample_size_ttest(effect_size=d, power=target_power)
        logger.info(
            f"d = {d:.1f}, target power = {target_power:.0%} "
            f"→ Required n = {n1} per group"
        )

    # Example 4: One-sided vs two-sided
    logger.info("\n=== Example 4: One-sided vs Two-sided ===")

    d = 0.5
    n = 30
    power_two = power_ttest(effect_size=d, n1=n, n2=n, alternative="two-sided")
    power_one = power_ttest(effect_size=d, n1=n, n2=n, alternative="greater")

    logger.info(f"Two-sided test: Power = {power_two:.3f}")
    logger.info(f"One-sided test:  Power = {power_one:.3f}")
    logger.info(f"One-sided power is {power_one / power_two:.2f}x higher")

    # Create visualizations
    logger.info("\n=== Creating visualizations ===")

    fig, axes = plt.subplots(2, 2, figsize=(12, 10))

    # Plot 1: Effect size vs power
    ax = axes[0, 0]
    df_es = pd.DataFrame(results)
    ax.plot(df_es["effect_size"], df_es["power"], "o-", linewidth=2, markersize=8)
    ax.axhline(0.80, color="red", linestyle="--", alpha=0.5, label="80% power")
    ax.set_xlabel("Effect Size (Cohen's d)")
    ax.set_ylabel("Statistical Power")
    ax.set_title(f"Effect Size vs Power (n={n_per_group}/group)")
    ax.legend()
    ax.grid(True, alpha=0.3)
    ax.set_ylim(0, 1)

    # Plot 2: Sample size vs power
    ax = axes[0, 1]
    df_ss = pd.DataFrame(power_results)
    ax.plot(df_ss["n"], df_ss["power"], "o-", linewidth=2, markersize=8)
    ax.axhline(0.80, color="red", linestyle="--", alpha=0.5, label="80% power")
    ax.set_xlabel("Sample Size (per group)")
    ax.set_ylabel("Statistical Power")
    ax.set_title(f"Sample Size vs Power (d={d})")
    ax.legend()
    ax.grid(True, alpha=0.3)
    ax.set_xscale("log")
    ax.set_ylim(0, 1)

    # Plot 3: Power curves for different effect sizes
    ax = axes[1, 0]
    ns = np.arange(5, 201, 5)
    for d_val in [0.2, 0.5, 0.8]:
        powers = [power_ttest(effect_size=d_val, n1=n, n2=n) for n in ns]
        ax.plot(ns, powers, linewidth=2, label=f"d = {d_val}")

    ax.axhline(0.80, color="black", linestyle="--", alpha=0.3)
    ax.set_xlabel("Sample Size (per group)")
    ax.set_ylabel("Statistical Power")
    ax.set_title("Power Curves for Different Effect Sizes")
    ax.legend()
    ax.grid(True, alpha=0.3)
    ax.set_ylim(0, 1)

    # Plot 4: Required sample size for different effect sizes
    ax = axes[1, 1]
    effect_sizes_range = np.linspace(0.1, 1.5, 30)
    required_ns = []

    for d_val in effect_sizes_range:
        n1, n2 = sample_size_ttest(effect_size=d_val, power=0.80)
        required_ns.append(n1)

    ax.plot(effect_sizes_range, required_ns, linewidth=2)
    ax.set_xlabel("Effect Size (Cohen's d)")
    ax.set_ylabel("Required Sample Size (per group)")
    ax.set_title("Sample Size Required for 80% Power")
    ax.grid(True, alpha=0.3)
    ax.set_yscale("log")

    # Add reference lines
    ax.axvline(0.2, color="gray", linestyle="--", alpha=0.3)
    ax.axvline(0.5, color="gray", linestyle="--", alpha=0.3)
    ax.axvline(0.8, color="gray", linestyle="--", alpha=0.3)
    ax.text(0.2, ax.get_ylim()[1] * 0.9, "Small", ha="center", fontsize=9)
    ax.text(0.5, ax.get_ylim()[1] * 0.9, "Medium", ha="center", fontsize=9)
    ax.text(0.8, ax.get_ylim()[1] * 0.9, "Large", ha="center", fontsize=9)

    plt.tight_layout()

    # Save
    fig.savefig("./power_analysis_demo.jpg")
    plt.close(fig)
    logger.info("Visualization saved")

    return 0


def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Demonstrate statistical power analysis for t-tests"
    )
    parser.add_argument("--verbose", action="store_true", help="Enable verbose output")
    return parser.parse_args()


def run_main():
    """Run main without the scitex umbrella session helpers."""
    import matplotlib

    matplotlib.use("Agg")

    args = parse_args()
    return main(args)


if __name__ == "__main__":
    run_main()

# EOF
