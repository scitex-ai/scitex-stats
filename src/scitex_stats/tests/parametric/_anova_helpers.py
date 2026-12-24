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


def _contrast_covariance(data: np.ndarray) -> np.ndarray:
    """Covariance matrix of ``k - 1`` orthonormal contrasts between ``k`` conditions."""
    k = data.shape[1]
    # The columns after the first are orthonormal and orthogonal to the constant.
    q, _ = np.linalg.qr(np.column_stack([np.ones(k), np.eye(k)[:, : k - 1]]))
    centered = data - data.mean(axis=0)
    return np.atleast_2d(np.cov(centered @ q[:, 1:], rowvar=False))


def mauchly_sphericity(data: np.ndarray) -> Tuple[float, float, float]:
    """
    Compute Mauchly's test of sphericity.

    Parameters
    ----------
    data : array, shape (n_subjects, n_conditions)
        Data matrix without missing values, with at least 3 conditions and at
        least as many subjects as conditions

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
    With S the covariance matrix of p = k - 1 orthonormal contrasts,
    W = det(S) / (trace(S) / p)**p. The p-value has the second-order term of the
    chi-square approximation (Box); its coefficient follows from the moments of W.
    If p < 0.05, sphericity is violated.
    """
    n, k = data.shape
    p = k - 1
    if p < 2:
        raise ValueError("Mauchly's test needs at least 3 conditions")
    if n < k:
        raise ValueError(
            "Mauchly's test needs at least as many subjects as conditions "
            f"(got {n} subjects and {k} conditions)"
        )
    S = _contrast_covariance(data)
    sign, log_det = np.linalg.slogdet(S)
    log_w = log_det - p * np.log(np.trace(S) / p) if sign > 0 else -np.inf

    df = p * (p + 1) / 2 - 1
    rho = 1 - (2 * p**2 + p + 2) / (6 * p * (n - 1))
    chi2 = -(n - 1) * rho * log_w
    second = (
        (p + 2)
        * (p - 1)
        * (p - 2)
        * (2 * p**3 + 6 * p**2 + 3 * p + 2)
        / (288 * ((n - 1) * p * rho) ** 2)
    )
    p1, p2 = stats.chi2.sf(chi2, df), stats.chi2.sf(chi2, df + 4)
    pvalue = min(max(p1 + second * (p2 - p1), 0.0), 1.0)

    return float(np.exp(log_w)), float(chi2), float(pvalue)


def greenhouse_geisser_epsilon(data: np.ndarray) -> float:
    """
    Compute Greenhouse-Geisser epsilon correction factor.

    Parameters
    ----------
    data : array, shape (n_subjects, n_conditions)
        Data matrix without missing values

    Returns
    -------
    epsilon : float
        GG epsilon (between 1/(k-1) and 1.0)

    Notes
    -----
    Used to correct degrees of freedom when sphericity is violated.
    epsilon = 1.0 indicates perfect sphericity. With S the covariance matrix of
    p = k - 1 orthonormal contrasts, epsilon = trace(S)**2 / (p * trace(S @ S)).
    """
    p = data.shape[1] - 1
    if p == 1:
        return 1.0
    S = _contrast_covariance(data)
    # Differences that are equal but for the rounding of the data carry no variance.
    rounding = 8 * np.finfo(float).eps * np.max(np.abs(data))
    if np.trace(S) <= rounding**2:
        raise ValueError(
            "The Greenhouse-Geisser epsilon is undefined: the differences between "
            "the conditions are the same in every subject"
        )
    epsilon = np.trace(S) ** 2 / (p * np.sum(S * S))
    return float(max(1.0 / p, min(epsilon, 1.0)))


def huynh_feldt_epsilon(data: np.ndarray) -> float:
    """
    Compute Huynh-Feldt epsilon correction factor.

    Parameters
    ----------
    data : array, shape (n_subjects, n_conditions)
        Data matrix without missing values, with at least 3 subjects

    Returns
    -------
    epsilon : float
        HF epsilon, between the Greenhouse-Geisser epsilon and 1.0

    Notes
    -----
    With n subjects, p = k - 1 and the Greenhouse-Geisser epsilon e:
    (n * p * e - 2) / (p * (n - 1 - p * e)), at most 1.
    """
    n, p = data.shape[0], data.shape[1] - 1
    if p == 1:
        return 1.0
    if n < 3:
        raise ValueError("The Huynh-Feldt epsilon needs at least 3 subjects")
    gg = greenhouse_geisser_epsilon(data)
    numerator, denominator = n * p * gg - 2, p * (n - 1 - p * gg)
    if numerator >= denominator:
        return 1.0
    return float(numerator / denominator)


# EOF
