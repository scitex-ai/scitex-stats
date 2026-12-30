"""Tests for `scitex_stats.normality_test` (method-dispatched normality)."""

import warnings
from inspect import signature

import numpy as np
import pytest
from scipy import stats as scipy_stats

from scitex_stats.tests.normality import normality_test

NORMAL = np.random.default_rng(0).normal(0, 1, 50).tolist()


def test_shapiro_matches_scipy():
    # Arrange
    _, expected_p = scipy_stats.shapiro(NORMAL)
    # Act
    result = normality_test(NORMAL, method="shapiro")
    # Assert
    assert result["p_value"] == pytest.approx(expected_p)


@pytest.mark.parametrize("data", [[2, 2, 2, 2], [1, 2, np.inf, 4]])
def test_shapiro_does_not_interpret_an_undefined_result_as_rejection(data):
    # Arrange
    # Act
    result = normality_test(data, method="shapiro")
    # Assert
    assert (result["is_normal"], "cannot be assessed" in result["interpretation"]) == (
        False,
        True,
    )


def test_anderson_reports_five_percent_decision():
    # Arrange
    method = "anderson"
    # Act
    result = normality_test(NORMAL, method=method)
    # Assert
    assert set(result) >= {"critical_value_5pct", "normal"}


def _anderson_reference(data, critical_value):
    clean = np.asarray(data)[~np.isnan(data)]
    if "method" in signature(scipy_stats.anderson).parameters:
        result = scipy_stats.anderson(clean, method="interpolate")
        return result.statistic, critical_value
    result = scipy_stats.anderson(clean)
    return result.statistic, result.critical_values[2]


@pytest.mark.parametrize(
    ("data", "expected_critical", "expected_normal"),
    [
        (NORMAL, 0.740, True),
        ([0.0] * 49 + [10.0], 0.740, False),
        ([1.0, 2.0, 3.0, np.nan], 0.501, True),
    ],
)
def test_anderson_matches_existing_threshold_contract_without_future_warning(
    data, expected_critical, expected_normal
):
    # Arrange
    expected_statistic, expected_critical = _anderson_reference(data, expected_critical)
    # Act
    with warnings.catch_warnings():
        warnings.simplefilter("error", FutureWarning)
        result = normality_test(data, method="anderson")
    # Assert
    assert (result["statistic"], result["critical_value_5pct"], result["normal"]) == (
        pytest.approx(expected_statistic),
        expected_critical,
        expected_normal,
    )


def test_too_few_values_raise():
    # Arrange
    data = [1.0, 2.0]
    # Act
    call = lambda: normality_test(data)  # noqa: E731
    # Assert
    with pytest.raises(ValueError, match="at least 3"):
        call()


def test_dagostino_needs_eight_values():
    # Arrange
    data = [1.0, 2.0, 3.0, 4.0]
    # Act
    call = lambda: normality_test(data, method="dagostino")  # noqa: E731
    # Assert
    with pytest.raises(ValueError, match="8 samples"):
        call()
