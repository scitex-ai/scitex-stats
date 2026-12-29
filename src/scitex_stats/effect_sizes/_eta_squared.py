#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Timestamp: "2025-10-01 21:05:00 (ywatanabe)"
# File: scitex_stats/effect_sizes/_eta_squared.py
# ----------------------------------------
from __future__ import annotations

import os

__FILE__ = "./src/scitex/stats/effect_sizes/_eta_squared.py"
__DIR__ = os.path.dirname(__FILE__)
# ----------------------------------------

"""
Functionalities:
  - Compute eta-squared (η²) effect size for ANOVA
  - Measure proportion of variance explained by group membership
  - Provide interpretation guidelines
  - Support multiple groups

Dependencies:
  - packages: numpy, pandas

IO:
  - input: List of sample arrays (one per group)
  - output: Effect size value (float, ranges from 0 to 1)
"""

"""Imports"""
import argparse
from typing import List, Union

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from scitex_stats._logging import getLogger
from scitex_stats._provenance import as_float  # noqa: E402

logger = getLogger(__name__)

"""Functions"""


def eta_squared(groups: List[Union[np.ndarray, pd.Series]], ddof: int = 1) -> float:
    """
    Compute eta-squared (η²) effect size for ANOVA.

    Parameters
    ----------
    groups : list of arrays or Series
        List of samples, one per group
    ddof : int, default 1
        Degrees of freedom correction for variance

    Returns
    -------
    float
        Eta-squared value (ranges from 0 to 1)

    Notes
    -----
    Eta-squared (η²) measures the proportion of total variance explained
    by group membership in ANOVA designs.

    .. math::
        \\eta^2 = \\frac{SS_{between}}{SS_{total}}

    Where:
    - SS_between: Sum of squares between groups
    - SS_total: Total sum of squares

    Interpretation (Cohen, 1988):
    - η² < 0.01:  negligible
    - η² < 0.06:  small
    - η² < 0.14:  medium
    - η² ≥ 0.14:  large

    **Variants:**
    - η²: Biased, overestimates population effect
    - ω² (omega-squared): Less biased estimate
    - partial η²: Used in factorial designs

    Relationship to F-statistic:

    .. math::
        \\eta^2 = \\frac{F \\cdot df_{between}}{F \\cdot df_{between} + df_{within}}

    References
    ----------
    .. [1] Cohen, J. (1988). Statistical Power Analysis for the Behavioral
           Sciences (2nd ed.). Routledge.
    .. [2] Richardson, J. T. E. (2011). "Eta squared and partial eta squared
           as measures of effect size in educational research". Educational
           Research Review, 6(2), 135-147.

    Examples
    --------
    >>> group1 = np.array([1, 2, 3, 4, 5])
    >>> group2 = np.array([3, 4, 5, 6, 7])
    >>> group3 = np.array([5, 6, 7, 8, 9])
    >>> eta_squared([group1, group2, group3])
    0.857...

    >>> # No effect
    >>> group1 = np.array([1, 2, 3, 4, 5])
    >>> group2 = np.array([1, 2, 3, 4, 5])
    >>> eta_squared([group1, group2])
    0.0
    """
    # Convert all groups to numpy arrays and remove NaN
    from scitex_stats._utils._no_spread import common_offset

    groups = [as_float(g, "groups") for g in groups]
    groups = [g[~np.isnan(g)] for g in groups]
    origin = common_offset(*groups)
    if origin:
        groups = [group - origin for group in groups]

    # Compute grand mean
    all_data = np.concatenate(groups)
    grand_mean = np.mean(all_data)

    # Compute total sum of squares
    ss_total = np.sum((all_data - grand_mean) ** 2)

    # Compute between-group sum of squares
    ss_between = 0
    for group in groups:
        group_mean = np.mean(group)
        n_group = len(group)
        ss_between += n_group * (group_mean - grand_mean) ** 2

    # Compute eta-squared
    if ss_total == 0:
        return 0.0

    eta2 = ss_between / ss_total

    return float(eta2)


def interpret_eta_squared(eta2: float) -> str:
    """
    Interpret eta-squared effect size.

    Parameters
    ----------
    eta2 : float
        Eta-squared value

    Returns
    -------
    str
        Interpretation string

    Examples
    --------
    >>> interpret_eta_squared(0.005)
    'negligible'
    >>> interpret_eta_squared(0.03)
    'small'
    >>> interpret_eta_squared(0.10)
    'medium'
    >>> interpret_eta_squared(0.20)
    'large'
    """
    if np.isnan(eta2):
        return "undefined"
    if eta2 < 0.01:
        return "negligible"
    elif eta2 < 0.06:
        return "small"
    elif eta2 < 0.14:
        return "medium"
    else:
        return "large"


"""Main function"""


def main(args):
    """Demonstrate eta-squared computation."""
    logger.info("Demonstrating eta-squared effect size for ANOVA")

    # Set random seed
    rng = np.random.default_rng(42)

    # Example 1: Three groups with clear differences
    logger.info("\n=== Example 1: Three groups with differences ===")

    group1 = rng.normal(0, 1, 30)
    group2 = rng.normal(0.5, 1, 30)
    group3 = rng.normal(1.0, 1, 30)

    eta2 = eta_squared([group1, group2, group3])
    interpretation = interpret_eta_squared(eta2)

    logger.info(f"Eta-squared = {eta2:.3f} ({interpretation})")
    logger.info(f"{eta2:.1%} of variance explained by group membership")

    # Example 2: Different effect sizes
    logger.info("\n=== Example 2: Different effect sizes ===")

    control = rng.normal(0, 1, 40)

    for shift in [0.0, 0.3, 0.6, 1.0]:
        treatment1 = rng.normal(shift, 1, 40)
        treatment2 = rng.normal(shift * 1.5, 1, 40)

        eta2 = eta_squared([control, treatment1, treatment2])
        interpretation = interpret_eta_squared(eta2)

        logger.info(f"Shift = {shift:.1f}: η² = {eta2:.3f} ({interpretation})")

    # Example 3: Many groups
    logger.info("\n=== Example 3: Five groups ===")

    groups = [rng.normal(i * 0.3, 1, 25) for i in range(5)]
    eta2_many = eta_squared(groups)

    logger.info(
        f"Five groups: η² = {eta2_many:.3f} ({interpret_eta_squared(eta2_many)})"
    )

    # Visualization
    logger.info("\n=== Creating visualization ===")

    fig, axes = plt.subplots(1, 2, figsize=(12, 5))

    # Plot 1: Group distributions
    ax = axes[0]
    positions = [0, 1, 2]
    data_viz = [group1, group2, group3]

    bp = ax.boxplot(data_viz, positions=positions, widths=0.6, patch_artist=True)
    for patch in bp["boxes"]:
        patch.set_facecolor("lightblue")

    ax.set_xlabel("Group")
    ax.set_ylabel("Value")
    ax.set_title(f"Three Groups (η² = {eta2:.2f})")
    ax.set_xticklabels(["Group 1", "Group 2", "Group 3"])
    ax.grid(True, alpha=0.3, axis="y")

    # Plot 2: Effect size vs number of groups
    ax = axes[1]
    n_groups_list = [2, 3, 4, 5, 6]
    eta2_values = []

    for n_groups in n_groups_list:
        groups_test = [rng.normal(i * 0.4, 1, 30) for i in range(n_groups)]
        eta2_values.append(eta_squared(groups_test))

    ax.plot(n_groups_list, eta2_values, "o-", linewidth=2, markersize=8)
    ax.set_xlabel("Number of Groups")
    ax.set_ylabel("Eta-squared")
    ax.set_title("Effect Size vs Number of Groups")
    ax.grid(True, alpha=0.3)

    plt.tight_layout()
    fig.savefig("./eta_squared_demo.jpg")
    plt.close(fig)
    logger.info("Visualization saved")

    return 0


def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Demonstrate eta-squared effect size calculation"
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
