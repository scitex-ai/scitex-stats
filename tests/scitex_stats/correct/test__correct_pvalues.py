"""Tests for `scitex_stats.correct_pvalues` (method-dispatched correction)."""

import json

import numpy as np
import pandas as pd
import pytest
from statsmodels.stats.multitest import multipletests

from scitex_stats.correct import correct_pvalues

PVALUES = [0.01, 0.04, 0.03, 0.002]


@pytest.mark.parametrize("method", ["bonferroni", "holm", "sidak", "fdr_bh", "fdr_by"])
def test_corrected_values_match_statsmodels(method):
    # Arrange
    _, expected, _, _ = multipletests(PVALUES, alpha=0.05, method=method)
    # Act
    result = correct_pvalues(PVALUES, method=method)
    # Assert
    assert np.allclose(result["corrected_pvalues"], expected, rtol=1e-12, atol=0)


def test_unknown_method_is_refused_and_named():
    # Arrange
    name = "unknown"
    # Act
    call = lambda: correct_pvalues(PVALUES, method=name)  # noqa: E731
    # Assert
    with pytest.raises(ValueError, match="'unknown'.*bonferroni, holm, sidak, fdr_bh, fdr_by"):
        call()


def test_counts_significant_after_bonferroni():
    # Arrange
    pvalues = [0.001, 0.02, 0.5]
    # Act
    result = correct_pvalues(pvalues, method="bonferroni", alpha=0.05)
    # Assert
    assert (result["n_tests"], result["n_significant"]) == (3, 1)


@pytest.mark.parametrize("method", ["bonferroni", "holm", "sidak", "fdr_bh", "fdr_by"])
def test_nullable_pandas_pvalues_keep_missing_positions(method):
    # Arrange
    pvalues = pd.Series([0.01, pd.NA, 0.03], dtype="Float64", index=["a", "b", "c"])
    reject, adjusted, _, _ = multipletests([0.01, 0.03], method=method)
    # Act
    result = correct_pvalues(pvalues, method=method)
    # Assert
    assert (
        result["original_pvalues"],
        result["corrected_pvalues"],
        result["reject_null"],
        result["n_tests"],
    ) == (
        [0.01, None, 0.03],
        pytest.approx([adjusted[0], np.nan, adjusted[1]], nan_ok=True),
        [bool(reject[0]), False, bool(reject[1])],
        2,
    )


def test_all_missing_nullable_pvalues():
    # Arrange
    pvalues = pd.array([pd.NA, pd.NA], dtype="Float64")
    # Act
    result = correct_pvalues(pvalues)
    # Assert
    assert (
        result["original_pvalues"],
        result["corrected_pvalues"],
        result["reject_null"],
        result["n_tests"],
    ) == ([None, None], pytest.approx([np.nan, np.nan], nan_ok=True), [False, False], 0)


@pytest.mark.parametrize("dtype", [np.float32, np.longdouble, np.int64, np.bool_])
def test_numpy_probabilities_serialize_as_native_numbers(dtype):
    # Arrange
    pvalues = np.asarray([0.01, 0.04, 0.1], dtype=dtype)
    alpha = dtype(0.05)
    expected = multipletests(pvalues.astype(float), alpha=float(alpha), method="holm")[
        1
    ]
    # Act
    result = correct_pvalues(pvalues, method="holm", alpha=alpha)
    payload = json.loads(json.dumps(result, allow_nan=False))
    # Assert
    assert (
        payload["original_pvalues"],
        payload["alpha"],
        payload["corrected_pvalues"],
    ) == (
        pvalues.tolist() if dtype != np.longdouble else pvalues.astype(float).tolist(),
        float(alpha),
        pytest.approx(expected.tolist(), rel=1e-12),
    )


def test_is_exported_at_top_level():
    # Arrange
    import scitex_stats
    # Act
    exported = scitex_stats.correct_pvalues
    # Assert
    assert exported is correct_pvalues


@pytest.mark.parametrize("method", ["bonferroni", "holm", "fdr_bh", "sidak"])
def test_correct_pvalues_keeps_small_values_nonzero(method):
    # Arrange
    pvalues = [5.2e-11, 1e-20, 3e-8, 0.04]
    # Act
    out = correct_pvalues(pvalues, method=method)
    # Assert
    assert all(c > 0.0 for c in out["corrected_pvalues"])
