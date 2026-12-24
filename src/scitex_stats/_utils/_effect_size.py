#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Timestamp: "2025-10-01 14:50:00 (ywatanabe)"
# File: scitex_stats/utils/_effect_size.py

"""
Functionalities:
  - Compute Cohen's d effect size for t-tests
  - Support both independent and paired samples
  - Handle various pooling methods
  - Provide interpretation guidelines

Dependencies:
  - packages: numpy, pandas, scipy

IO:
  - input: Two samples (arrays or Series)
  - output: Effect size value (float)
"""

"""Imports"""
import argparse
import sys
from typing import List, Literal, Optional, Union

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from scitex_stats._logging import getLogger
from scitex_stats.effect_sizes._cliffs_delta import cliffs_delta, interpret_cliffs_delta
from scitex_stats.effect_sizes._cohens_d import cohens_d, interpret_cohens_d
from scitex_stats.effect_sizes._epsilon_squared import (  # noqa: F401
    epsilon_squared,
    interpret_epsilon_squared,
)
from scitex_stats.effect_sizes._eta_squared import (  # noqa: F401
    eta_squared,
    interpret_eta_squared,
)
from scitex_stats.effect_sizes._prob_superiority import (
    interpret_prob_superiority,
    prob_superiority,
)

logger = getLogger(__name__)

"""Functions"""


"""Main function"""


def main(args):
    """Demonstrate effect size computation (Cohen's d, Cliff's delta, eta-squared)."""
    logger.info("Demonstrating effect size calculations")

    # Set random seed for reproducibility
    rng = np.random.default_rng(42)

    # Example 1: Different effect sizes
    logger.info("\n=== Example 1: Different effect sizes ===")

    n = 50
    control = rng.normal(0, 1, n)

    effect_sizes = [0.0, 0.2, 0.5, 0.8, 1.2]
    results = []

    for true_d in effect_sizes:
        # Generate treatment group with specified effect size
        treatment = rng.normal(true_d, 1, n)

        # Compute Cohen's d
        computed_d = cohens_d(control, treatment)
        interpretation = interpret_cohens_d(computed_d)

        logger.info(
            f"True d = {true_d:.1f}, "
            f"Computed d = {computed_d:.3f}, "
            f"Interpretation: {interpretation}"
        )

        results.append(
            {
                "true_d": true_d,
                "computed_d": computed_d,
                "interpretation": interpretation,
            }
        )

    # Example 2: Paired vs independent
    logger.info("\n=== Example 2: Paired vs Independent ===")

    # Generate correlated paired samples
    n_pairs = 30
    baseline = rng.normal(0, 1, n_pairs)
    noise = rng.normal(0, 0.3, n_pairs)
    followup = baseline + 0.5 + noise  # Effect size ~0.5

    d_independent = cohens_d(baseline, followup, paired=False)
    d_paired = cohens_d(baseline, followup, paired=True)

    logger.info(f"Independent samples d = {d_independent:.3f}")
    logger.info(f"Paired samples d = {d_paired:.3f}")
    logger.info(f"Paired is more sensitive due to correlation")

    # Example 3: Correction methods
    logger.info("\n=== Example 3: Correction methods ===")

    small_n = 10
    x_small = rng.normal(0, 1, small_n)
    y_small = rng.normal(0.5, 1, small_n)

    d_standard = cohens_d(x_small, y_small)
    d_hedges = cohens_d(x_small, y_small, correction="hedges")
    d_glass = cohens_d(x_small, y_small, correction="glass")

    logger.info(f"Standard Cohen's d = {d_standard:.3f}")
    logger.info(f"Hedges' g = {d_hedges:.3f} (corrected for small n)")
    logger.info(f"Glass's delta = {d_glass:.3f} (uses control SD only)")

    # Example 4: Cliff's delta and P(X>Y) (non-parametric)
    logger.info("\n=== Example 4: Non-parametric effect sizes ===")

    x_cliff = np.array([1, 2, 3, 4, 5, 6, 7, 8])
    y_cliff = np.array([3, 4, 5, 6, 7, 8, 9, 10])

    delta = cliffs_delta(x_cliff, y_cliff)
    prob = prob_superiority(x_cliff, y_cliff)
    d_cohen = cohens_d(x_cliff, y_cliff)

    logger.info(f"Cliff's delta:       {delta:.3f} ({interpret_cliffs_delta(delta)})")
    logger.info(f"P(X > Y):            {prob:.3f} ({interpret_prob_superiority(prob)})")
    logger.info(f"Cohen's d:           {d_cohen:.3f}")
    logger.info(f"Relationship: P(X>Y) = (1 + δ) / 2 = {(1 + delta) / 2:.3f}")
    logger.info("Non-parametric measures are robust to outliers and distribution shape")

    # Example 5: Cliff's delta with outliers
    logger.info("\n=== Example 5: Cliff's delta robustness to outliers ===")

    x_normal = np.array([1, 2, 3, 4, 5])
    y_normal = np.array([3, 4, 5, 6, 7])
    x_outlier = np.array([1, 2, 3, 4, 100])  # Extreme outlier
    y_outlier = np.array([3, 4, 5, 6, 7])

    delta_normal = cliffs_delta(x_normal, y_normal)
    delta_outlier = cliffs_delta(x_outlier, y_outlier)
    d_normal = cohens_d(x_normal, y_normal)
    d_outlier = cohens_d(x_outlier, y_outlier)

    logger.info(
        f"Without outlier: Cliff's δ = {delta_normal:.3f}, Cohen's d = {d_normal:.3f}"
    )
    logger.info(
        f"With outlier:    Cliff's δ = {delta_outlier:.3f}, Cohen's d = {d_outlier:.3f}"
    )
    logger.info("Cliff's delta is stable, Cohen's d is inflated by outlier")

    # Example 6: Eta-squared for ANOVA
    logger.info("\n=== Example 6: Eta-squared for ANOVA ===")

    group1 = rng.normal(0, 1, 30)
    group2 = rng.normal(0.5, 1, 30)
    group3 = rng.normal(1.0, 1, 30)

    eta2 = eta_squared([group1, group2, group3])
    eta2_interp = interpret_eta_squared(eta2)

    logger.info(f"Eta-squared = {eta2:.3f} ({eta2_interp})")
    logger.info(f"{eta2:.1%} of variance explained by group membership")

    # Example 7: Eta-squared with different group variances
    logger.info("\n=== Example 7: Effect size comparison across methods ===")

    control = rng.normal(0, 1, 40)
    treatment = rng.normal(0.6, 1, 40)

    d = cohens_d(control, treatment)
    delta = cliffs_delta(control, treatment)
    eta2_groups = eta_squared([control, treatment])

    prob = prob_superiority(control, treatment)

    logger.info(f"Cohen's d:     {d:.3f} ({interpret_cohens_d(d)})")
    logger.info(f"Cliff's delta: {delta:.3f} ({interpret_cliffs_delta(delta)})")
    logger.info(f"P(X > Y):      {prob:.3f} ({interpret_prob_superiority(prob)})")
    logger.info(
        f"Eta-squared:   {eta2_groups:.3f} ({interpret_eta_squared(eta2_groups)})"
    )

    # Create visualization
    logger.info("\n=== Creating visualization ===")

    fig, axes = plt.subplots(2, 2, figsize=(12, 10))

    # Plot 1: Effect size comparison
    ax = axes[0, 0]
    df_results = pd.DataFrame(results)
    ax.scatter(df_results["true_d"], df_results["computed_d"], s=100)
    ax.plot([-0.5, 1.5], [-0.5, 1.5], "k--", alpha=0.5, label="Perfect agreement")
    ax.set_xlabel("True Effect Size")
    ax.set_ylabel("Computed Cohen's d")
    ax.set_title("True vs Computed Effect Sizes")
    ax.legend()
    ax.grid(True, alpha=0.3)

    # Plot 2: Distribution visualization
    ax = axes[0, 1]
    control_demo = rng.normal(0, 1, 1000)
    treatment_demo = rng.normal(0.8, 1, 1000)

    ax.hist(control_demo, bins=30, alpha=0.5, label="Control", density=True)
    ax.hist(treatment_demo, bins=30, alpha=0.5, label="Treatment", density=True)

    d_demo = cohens_d(control_demo, treatment_demo)
    ax.axvline(np.mean(control_demo), color="blue", linestyle="--", alpha=0.7)
    ax.axvline(np.mean(treatment_demo), color="orange", linestyle="--", alpha=0.7)

    ax.set_xlabel("Value")
    ax.set_ylabel("Density")
    ax.set_title(f"Distributions (Cohen's d = {d_demo:.2f})")
    ax.legend()

    # Plot 3: Effect size interpretation
    ax = axes[1, 0]
    d_values = np.linspace(-1.5, 1.5, 100)
    interpretations = [interpret_cohens_d(d) for d in d_values]

    # Color map
    color_map = {
        "negligible": "lightgray",
        "small": "yellow",
        "medium": "orange",
        "large": "red",
    }
    colors = [color_map[i] for i in interpretations]

    ax.scatter(d_values, [0] * len(d_values), c=colors, s=50, alpha=0.7)
    ax.set_xlabel("Cohen's d")
    ax.set_yticks([])
    ax.set_title("Effect Size Interpretation")
    ax.axvline(0, color="black", linestyle="-", alpha=0.3)
    ax.axvline(0.2, color="black", linestyle="--", alpha=0.3)
    ax.axvline(0.5, color="black", linestyle="--", alpha=0.3)
    ax.axvline(0.8, color="black", linestyle="--", alpha=0.3)

    # Add labels
    ax.text(0.1, 0.5, "Negligible", ha="center", fontsize=9)
    ax.text(0.35, 0.5, "Small", ha="center", fontsize=9)
    ax.text(0.65, 0.5, "Medium", ha="center", fontsize=9)
    ax.text(1.15, 0.5, "Large", ha="center", fontsize=9)

    # Plot 4: Sample size vs precision
    ax = axes[1, 1]
    sample_sizes = [10, 20, 30, 50, 100, 200]
    precisions = []

    for n in sample_sizes:
        # Simulate multiple experiments
        ds = []
        for _ in range(100):
            x = rng.normal(0, 1, n)
            y = rng.normal(0.5, 1, n)  # True d = 0.5
            ds.append(cohens_d(x, y))

        precisions.append(np.std(ds))

    ax.plot(sample_sizes, precisions, "o-", linewidth=2)
    ax.set_xlabel("Sample Size (per group)")
    ax.set_ylabel("Std Dev of Cohen's d")
    ax.set_title("Effect Size Precision vs Sample Size")
    ax.grid(True, alpha=0.3)
    ax.set_xscale("log")

    plt.tight_layout()

    # Save
    fig.savefig("./cohens_d_demo.jpg")
    plt.close(fig)
    logger.info("Visualization saved")

    return 0


def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Demonstrate Cohen's d effect size calculation"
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
