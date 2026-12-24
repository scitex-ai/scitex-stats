#!/usr/bin/env python3
"""Shared helper functions for ANOVA test modules."""

from __future__ import annotations

from typing import Tuple

import numpy as np
from scipy import stats


def partial_eta_squared(ss_effect: float, ss_error: float) -> float:
    """Compute partial eta-squared."""
    return ss_effect / (ss_effect + ss_error)


def interpret_eta_squared(eta2: float) -> str:
    """Interpret eta-squared effect size."""
    if eta2 < 0.01:
        return "negligible"
    elif eta2 < 0.06:
        return "small"
    elif eta2 < 0.14:
        return "medium"
    else:
        return "large"


def two_way_sums_of_squares(
    cell_means: np.ndarray, cell_counts: np.ndarray
) -> Tuple[float, float, float]:
    """
    Type II sums of squares of A, B and A x B from the means and sizes of the cells.

    Parameters
    ----------
    cell_means, cell_counts : array, shape (levels of A, levels of B)
        Every cell must hold at least one observation.

    Returns
    -------
    ss_a, ss_b, ss_ab : float

    Notes
    -----
    Least squares on the design matrix. A is what its columns explain after those
    of B, B after A, and A x B after both. With equal cell sizes this is the
    textbook formula from the marginal means.
    """
    n_a, n_b = cell_means.shape

    def codes(n):
        return np.vstack([np.eye(n - 1), -np.ones(n - 1)])

    # Observations of one cell share their row, so a row per cell weighted by the
    # root of its size gives the same sums of squares as a row per observation.
    weight = np.sqrt(cell_counts.ravel())
    one_a, one_b = np.ones((n_a, 1)), np.ones((n_b, 1))
    mean = weight[:, None] * np.kron(one_a, one_b)
    a = weight[:, None] * np.kron(codes(n_a), one_b)
    b = weight[:, None] * np.kron(one_a, codes(n_b))
    ab = weight[:, None] * np.kron(codes(n_a), codes(n_b))
    y = weight * (cell_means - np.average(cell_means, weights=cell_counts)).ravel()

    def explained(effect, *others):
        q_others, _ = np.linalg.qr(np.hstack(others))
        q_own, _ = np.linalg.qr(effect - q_others @ (q_others.T @ effect))
        return float(np.sum((q_own.T @ y) ** 2))

    return explained(a, mean, b), explained(b, mean, a), explained(ab, mean, a, b)


def mauchly_sphericity(data: np.ndarray) -> Tuple[float, float, float]:
    """
    Compute Mauchly's test of sphericity.

    Parameters
    ----------
    data : array, shape (n_subjects, n_conditions)
        Data matrix

    Returns
    -------
    W : float
        Mauchly's W statistic
    chi2 : float
        Chi-square statistic
    pvalue : float
        p-value

    Notes
    -----
    Tests whether the variances of differences between conditions are equal.
    If p < 0.05, sphericity is violated.
    """
    n, k = data.shape

    # Compute difference matrix
    diffs = []
    for i in range(k):
        for j in range(i + 1, k):
            diffs.append(data[:, i] - data[:, j])

    diff_matrix = np.array(diffs).T  # shape: (n_subjects, n_pairs)

    # Covariance matrix of differences
    S = np.cov(diff_matrix, rowvar=False)

    # Mauchly's W statistic
    W = np.linalg.det(S) / (np.trace(S) / S.shape[0]) ** S.shape[0]

    # Chi-square approximation
    df = k * (k - 1) / 2 - 1
    chi2 = -(n - 1 - (2 * k**2 - 3 * k + 3) / (6 * (k - 1))) * np.log(W)
    pvalue = stats.chi2.sf(chi2, df)

    return float(W), float(chi2), float(pvalue)


def greenhouse_geisser_epsilon(data: np.ndarray) -> float:
    """
    Compute Greenhouse-Geisser epsilon correction factor.

    Parameters
    ----------
    data : array, shape (n_subjects, n_conditions)
        Data matrix

    Returns
    -------
    epsilon : float
        GG epsilon (between 1/(k-1) and 1.0)

    Notes
    -----
    Used to correct degrees of freedom when sphericity is violated.
    epsilon = 1.0 indicates perfect sphericity.
    """
    n, k = data.shape

    # Compute covariance matrix
    centered = data - data.mean(axis=1, keepdims=True)
    S = np.dot(centered.T, centered) / (n - 1)

    # Compute epsilon
    trace_S = np.trace(S)
    trace_S2 = np.trace(np.dot(S, S))

    numerator = (k * trace_S) ** 2
    denominator = (k - 1) * (k * trace_S2 - trace_S**2)

    if denominator == 0:
        return 1.0

    epsilon = numerator / denominator

    # Bound epsilon
    epsilon = max(1.0 / (k - 1), min(epsilon, 1.0))

    return float(epsilon)


# EOF
